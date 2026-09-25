"""Concept-v2 extractor: *what a product is* and *what it is for*, via a local LLM.

Replaces the v1 ``TaxonomistAI`` (H-013, H-020). One call returns a flat JSON
"concept card" constrained by a JSON schema passed in Ollama's ``format``. The
LLM uses short keys (mapped to the ``ProductConcept`` fields)::

    tipo->tipo_objeto · funcion->funcion_principal · usuario->usuario_objetivo (enum)
    · dominio->dominio_uso (enum) · concepto · variante{color,talla,personaje,cantidad,otro}
    ->atributos_variante · combo->es_combo · vendible->es_producto_vendible
    · marca->marca_modelo (optional) · motivo->motivo_no_vendible (optional)

Design (research 03 §5, plan-v2 fase 1):

* Spanish system prompt with explicit rules + few-shot examples as chat turns.
  The static part goes first and never changes, so Ollama reuses its KV prefix.
* ``think: false`` (qwen3), temperature 0, ``num_predict`` <= 250, timeout 180 s
  (a cold qwen3:8b load takes ~28 s), ``keep_alive`` 30 min.
* Robust parsing: JSON (also inside code fences) -> schema checks -> enum
  coercion. The domain is never guessed: anything unparseable ends as
  ``no_clasificado`` with the reason (``parse`` / ``schema`` / ``timeout`` /
  ``unreachable`` / ``http``), never as a made-up label.
* One retry for a bad answer (temperature 0.3), transport retries with backoff
  and re-resolution of the Ollama URL on connection errors (v1 cached a failed
  lookup forever).
* :meth:`ConceptExtractor.extract_batch` sends up to ``k`` numbered products in
  one prompt and parses an ``items`` array; broken items fall back to a single call.
"""

from __future__ import annotations

import json
import os
import re
import time
from dataclasses import dataclass, field
from typing import Any

import requests

from saturation_engine.services.concept_taxonomy import (
    DOMINIO_CODES,
    DOMINIO_FALLBACK,
    USUARIOS,
    coerce_dominio,
    coerce_usuario,
    dominio_prompt_lines,
)
from saturation_engine.services.concept_text import format_variations, product_categories, strip_html

PROMPT_VERSION = "concept-v2.4"
DEFAULT_MODEL = "qwen3:8b"
DEFAULT_TIMEOUT_S = 180
DEFAULT_NUM_PREDICT = 250
BATCH_ITEM_NUM_PREDICT = 200
# 8 few-shot turns (~2.9k tokens) + one product + answer fit in 4k; a 5-product
# batch needs ~5k. One value for both modes avoids a model reload when switching.
DEFAULT_NUM_CTX = 6144
DEFAULT_KEEP_ALIVE = "30m"
RETRY_TEMPERATURE = 0.3
DESCRIPTION_CHARS = 300
# Sentinel for listings whose title/description do not say what the product is
# (e.g. "A053" with no description). Never canonicalised; candidates for a VLM pass.
CONCEPTO_SIN_IDENTIFICAR = "sin identificar"
VARIANT_KEYS = ("color", "talla", "personaje", "cantidad", "otro")
_TRANSPORT_BACKOFF_S = (2.0, 5.0, 10.0)
_NULLISH = {"", "null", "none", "n/a", "na", "ninguno", "ninguna", "no aplica", "-", "sin"}


# --------------------------------------------------------------------------- inputs
@dataclass(frozen=True)
class ProductInput:
    product_id: int
    title: str | None
    price: float | None
    categories: list[str]
    description: str  # plain text (HTML already stripped)
    variations: str  # "Color: Negro, Azul; Talla: S"


def product_input_from_values(row: dict[str, Any]) -> ProductInput:
    """Build the LLM input from a ``Product.objects.values(...)`` row."""
    price = row.get("sale_price")
    return ProductInput(
        product_id=int(row["product_id"]),
        title=row.get("title") or "",
        price=float(price) if price is not None else None,
        categories=product_categories(row.get("raw_data")),
        description=strip_html(row.get("description")),
        variations=format_variations(row.get("variations")),
    )


def _fmt_price(price: float | None) -> str:
    if price is None:
        return "(sin precio)"
    return f"{int(price)} COP" if float(price).is_integer() else f"{price:.2f} COP"


def format_product(p: ProductInput) -> str:
    desc = (p.description or "").strip()[:DESCRIPTION_CHARS]
    return "\n".join(
        [
            f"Título: {(p.title or '').strip() or '(sin título)'}",
            f"Precio: {_fmt_price(p.price)}",
            f"Categorías del marketplace: {', '.join(p.categories) or '(sin categorías)'}",
            f"Variantes: {p.variations or '(sin variantes)'}",
            f"Descripción: {desc or '(sin descripción)'}",
        ]
    )


# --------------------------------------------------------------------------- schema
# The LLM answers with SHORT keys and omits empty optional ones: generation (not
# the prompt) dominates latency, and v2.0's long keys + explicit nulls cost ~130
# output tokens per product (see docs/evidencia/2026-09-24-concept-v2.md).
# ``result_from_obj`` maps them to the ``ProductConcept`` field names.
LLM_KEYS = {
    "tipo": "tipo_objeto",
    "funcion": "funcion_principal",
    "usuario": "usuario_objetivo",
    "dominio": "dominio_uso",
    "concepto": "concepto",
    "variante": "atributos_variante",
    "combo": "es_combo",
    "vendible": "es_producto_vendible",
    "marca": "marca_modelo",
    "motivo": "motivo_no_vendible",
}
OPTIONAL_LLM_KEYS = ("marca", "motivo")


def _concept_properties() -> dict[str, Any]:
    return {
        "tipo": {"type": "string"},
        "funcion": {"type": "string"},
        "usuario": {"type": "string", "enum": list(USUARIOS)},
        "dominio": {"type": "string", "enum": list(DOMINIO_CODES)},
        "concepto": {"type": "string"},
        "variante": {
            "type": "object",
            "properties": {key: {"type": "string"} for key in VARIANT_KEYS},
        },
        "combo": {"type": "boolean"},
        "vendible": {"type": "boolean"},
        "marca": {"type": "string"},
        "motivo": {"type": "string"},
    }


def _required(props: dict[str, Any]) -> list[str]:
    return [key for key in props if key not in OPTIONAL_LLM_KEYS]


def concept_json_schema() -> dict[str, Any]:
    props = _concept_properties()
    return {"type": "object", "properties": props, "required": _required(props)}


def batch_json_schema(k: int) -> dict[str, Any]:
    props = {"n": {"type": "integer"}, **_concept_properties()}
    item = {"type": "object", "properties": props, "required": _required(props)}
    return {
        "type": "object",
        "properties": {"items": {"type": "array", "items": item, "minItems": k, "maxItems": k}},
        "required": ["items"],
    }


# --------------------------------------------------------------------------- prompt
SYSTEM_PROMPT = f"""Eres un catalogador experto de productos de e-commerce en Colombia (dropshipping). Para cada aviso identificas QUÉ ES el producto y PARA QUÉ SE COMPRA. Respondes solo con el JSON pedido, en español.

Campos (claves cortas):
- tipo: el objeto físico, sustantivo genérico en singular y sin marca (ej. "peluche", "cepillo secador", "camiseta").
- funcion: para qué se usa, en pocas palabras (ej. "aliviar cólicos con calor").
- usuario: ninos, bebes, adultos, mujeres, hombres, mascotas o general.
- dominio: el dominio de USO (no la forma ni el material). Exactamente uno de la lista de abajo.
- concepto: nombre canónico de la LÍNEA de producto, en minúsculas y singular: tipo + el calificador funcional mínimo. SIN marca, color, talla, medida, personaje, forma, cantidad ni palabras de venta (oferta, original, premium, nuevo).
- variante: solo los atributos de variante que aparecen en el aviso: color; talla (talla, tamaño o medida); personaje (personaje, animal o forma); cantidad (pack, x2, kit de N); otro (sabor, aroma, modelo compatible, voltaje). Omite las claves que no apliquen ({{}} si no hay ninguna).
- combo: true solo si el aviso junta DOS O MÁS productos distintos (ej. reloj + audífonos). Varias unidades del mismo producto NO son combo (van en variante.cantidad).
- vendible: false si el aviso no es un producto físico (cobro de envío, flete, seguro, servicio, prueba); en ese caso dominio = no_producto y agrega motivo.
- marca: marca o referencia de modelo solo si aparece (ej. "W26 Pro Max"); si no, omítela.
- motivo: solo cuando vendible = false: por qué no es un producto.

Reglas:
1. La FUNCIÓN separa conceptos: un peluche térmico para cólicos (salud_bienestar) no es un peluche de juguete (juguetes_juegos), ni un juguete de peluche para perro (mascotas), ni una mochila de peluche (bolsos_accesorios_moda).
2. Las VARIANTES no separan conceptos: un oso, un conejo y una jirafa de peluche para jugar son el mismo concepto "peluche de juguete"; una camiseta negra talla M y una blanca talla L son "camiseta básica". Personajes con licencia (Stitch, Labubu, Baby Yoda, Mickey) y formas (oso, astronauta, unicornio) van en variante.personaje, nunca en el concepto.
3. En el concepto conserva solo lo que cambia para qué se compra: térmico, que respira, antiestrés, recargable, para perro, para cólicos, inalámbrico.
4. Usa título, categorías, descripción y variantes. Si se contradicen, manda el título. Las categorías del marketplace son ruidosas: úsalas solo como pista. Ignora en la descripción los textos de garantía, envío, stock o políticas: no dicen qué es el producto.
5. No inventes datos: si algo no aparece, omite la clave opcional.
6. "sin identificar" es solo para títulos que NO nombran ningún objeto (un código como "A053" o "REF B-217", un nombre propio suelto) y cuya descripción tampoco dice qué es: entonces tipo, funcion y concepto = "sin identificar" y el dominio más probable según las categorías. Si el título nombra el objeto (jogger, bolso, peluche, cepillo…), identifícalo aunque no haya descripción.

Dominios de uso:
{dominio_prompt_lines()}"""

BATCH_NOTE = (
    "\n\nCuando recibas varios productos numerados, devuelve {\"items\": [...]} con un "
    "elemento por producto, en el mismo orden, y n = número del producto. Cada producto "
    "se analiza por separado."
)


@dataclass(frozen=True)
class FewShot:
    product: ProductInput
    answer: dict[str, Any]


def _ans(tipo, funcion, usuario, dominio, concepto, *, color=None, talla=None, personaje=None,
         cantidad=None, otro=None, marca=None, combo=False, vendible=True, motivo=None):
    variante = {k: v for k, v in (("color", color), ("talla", talla), ("personaje", personaje),
                                  ("cantidad", cantidad), ("otro", otro)) if v}
    answer: dict[str, Any] = {
        "tipo": tipo,
        "funcion": funcion,
        "usuario": usuario,
        "dominio": dominio,
        "concepto": concepto,
        "variante": variante,
        "combo": combo,
        "vendible": vendible,
    }
    if marca:
        answer["marca"] = marca
    if motivo:
        answer["motivo"] = motivo
    return answer


FEW_SHOT_EXAMPLES: list[FewShot] = [
    FewShot(
        ProductInput(0, "Peluche Térmico Osito Semillas Lavanda Cólicos", 38000,
                     ["Salud", "Bienestar", "Jugueteria"],
                     "Peluche que se calienta en el microondas, relleno de semillas y lavanda. "
                     "Alivia cólicos menstruales y dolores musculares con calor.",
                     "Figura: Oso, Conejo, Unicornio"),
        _ans("peluche térmico", "aliviar cólicos y dolores con calor", "mujeres", "salud_bienestar",
             "peluche térmico de semillas para cólicos", personaje="oso", otro="lavanda"),
    ),
    FewShot(
        ProductInput(0, "OSO TEDDY DE PELUCHE 40CM CAFE", 35000, ["Jugueteria", "Piñateria"],
                     "Oso de peluche suave y abrazable, ideal para regalar en cumpleaños y fechas "
                     "especiales.", ""),
        _ans("peluche", "juguete suave para abrazar y regalar", "general", "juguetes_juegos",
             "peluche de juguete", color="café", talla="40 cm", personaje="oso teddy"),
    ),
    FewShot(
        ProductInput(0, "Peluche Jirafa Suave Para Niños 30 cm", 29000, ["Jugueteria", "Bebé"],
                     "Jirafa de peluche con textura suave para jugar y decorar el cuarto de los niños.",
                     ""),
        _ans("peluche", "juguete suave para jugar y abrazar", "ninos", "juguetes_juegos",
             "peluche de juguete", talla="30 cm", personaje="jirafa"),
    ),
    FewShot(
        ProductInput(0, "Peluche Gigante Gato Dormilón 1 m", 120000, ["Jugueteria", "Piñateria"],
                     "Peluche gigante y suave con forma de gato, ideal para regalar y decorar la "
                     "habitación.", ""),
        _ans("peluche", "juguete suave para abrazar y regalar", "general", "juguetes_juegos",
             "peluche de juguete", talla="1 m", personaje="gato"),
    ),
    FewShot(
        ProductInput(0, "Juguete Peluche Hueso Con Chillón Para Perro", 15000, ["Mascotas"],
                     "Peluche resistente con sonido chillón para que tu perro muerda y juegue.", ""),
        _ans("juguete de peluche para perro", "que el perro muerda y juegue", "mascotas", "mascotas",
             "juguete de peluche para perro", personaje="hueso"),
    ),
    FewShot(
        ProductInput(0, "Mochila Peluche Stitch Para Niña", 42000, ["Moda", "Jugueteria"],
                     "Morral de peluche con correas ajustables y cremallera, para llevar útiles o "
                     "juguetes.", "Color: Azul, Rosado"),
        _ans("mochila de peluche", "cargar objetos personales", "ninos", "bolsos_accesorios_moda",
             "mochila de peluche infantil", color="azul", personaje="stitch"),
    ),
    FewShot(
        ProductInput(0, "COMBO W26 PRO MAX + AIRPODS", 55000, ["Tecnologia"],
                     "Reloj inteligente W26 Pro Max con llamadas y notificaciones más audífonos "
                     "inalámbricos con estuche de carga.", ""),
        _ans("combo reloj inteligente y audífonos", "reloj inteligente con audífonos inalámbricos",
             "general", "electronica_accesorios", "combo reloj inteligente + audífonos inalámbricos",
             marca="W26 Pro Max", combo=True),
    ),
    FewShot(
        ProductInput(0, "ENVIO PRIORITARIO", 1, ["Otro"], "envio prioritario", ""),
        _ans("cobro de envío", "pagar un envío prioritario", "general", "no_producto",
             "cobro de envío", vendible=False, motivo="es un cobro de envío, no un producto"),
    ),
    FewShot(
        ProductInput(0, "REF B-217", 42000, ["Moda", "Otro"], "", ""),
        _ans("sin identificar", "sin identificar", "general", "ropa_calzado", "sin identificar"),
    ),
    FewShot(
        ProductInput(0, "Camiseta Básica Hombre Algodón Negra Talla M", 25000, ["Moda"],
                     "Camiseta cuello redondo 100% algodón, horma clásica.",
                     "Color: Negro, Blanco, Gris; Talla: S, M, L, XL"),
        _ans("camiseta", "prenda de vestir de uso diario", "hombres", "ropa_calzado",
             "camiseta básica", color="negro", talla="M"),
    ),
]


def _dumps(obj: Any) -> str:
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":"))


def build_messages(product: ProductInput) -> list[dict[str, str]]:
    msgs = [{"role": "system", "content": SYSTEM_PROMPT}]
    for shot in FEW_SHOT_EXAMPLES:
        msgs.append({"role": "user", "content": format_product(shot.product)})
        msgs.append({"role": "assistant", "content": _dumps(shot.answer)})
    msgs.append({"role": "user", "content": format_product(product)})
    return msgs


def _numbered(products: list[ProductInput]) -> str:
    return "\n\n".join(f"Producto {i}:\n{format_product(p)}" for i, p in enumerate(products, 1))


def build_batch_messages(products: list[ProductInput]) -> list[dict[str, str]]:
    msgs = [{"role": "system", "content": SYSTEM_PROMPT + BATCH_NOTE}]
    half = (len(FEW_SHOT_EXAMPLES) + 1) // 2
    for chunk in (FEW_SHOT_EXAMPLES[:half], FEW_SHOT_EXAMPLES[half:]):
        msgs.append({"role": "user", "content": _numbered([s.product for s in chunk])})
        items = [{"n": i, **s.answer} for i, s in enumerate(chunk, 1)]
        msgs.append({"role": "assistant", "content": _dumps({"items": items})})
    msgs.append({"role": "user", "content": _numbered(products)})
    return msgs


# --------------------------------------------------------------------------- results
@dataclass
class ConceptResult:
    ok: bool
    dominio_uso: str
    tipo_objeto: str
    funcion_principal: str
    usuario_objetivo: str
    concepto: str
    atributos_variante: dict[str, str | None]
    marca_modelo: str | None
    es_combo: bool
    es_producto_vendible: bool
    motivo_no_vendible: str | None
    model: str
    prompt_version: str = PROMPT_VERSION
    error: str | None = None
    raw: Any = None
    stats: dict[str, Any] = field(default_factory=dict)

    def to_model_fields(self) -> dict[str, Any]:
        """Field values for ``ProductConcept`` (JSON-serialisable)."""
        if isinstance(self.raw, dict):
            raw_json: dict[str, Any] = dict(self.raw)
        else:
            raw_json = {"_text": None if self.raw is None else str(self.raw)[:2000]}
        raw_json["_meta"] = {"error": self.error, "stats": self.stats}
        return {
            "dominio_uso": self.dominio_uso,
            "tipo_objeto": self.tipo_objeto[:255],
            "funcion_principal": self.funcion_principal[:255],
            "usuario_objetivo": self.usuario_objetivo[:64],
            "concepto": self.concepto[:255],
            "atributos_variante": dict(self.atributos_variante),
            "marca_modelo": (self.marca_modelo or None) and self.marca_modelo[:255],
            "es_combo": self.es_combo,
            "es_producto_vendible": self.es_producto_vendible,
            "motivo_no_vendible": (self.motivo_no_vendible or None) and self.motivo_no_vendible[:255],
            "model": self.model[:64],
            "prompt_version": self.prompt_version,
            "raw_json": raw_json,
        }


def failed_result(error: str, model: str, raw: Any = None) -> ConceptResult:
    return ConceptResult(
        ok=False,
        dominio_uso=DOMINIO_FALLBACK,
        tipo_objeto="",
        funcion_principal="",
        usuario_objetivo="general",
        concepto="",
        atributos_variante={key: None for key in VARIANT_KEYS},
        marca_modelo=None,
        es_combo=False,
        es_producto_vendible=True,
        motivo_no_vendible=None,
        model=model,
        error=error,
        raw=raw,
    )


def _clean_text(value: Any) -> str:
    if value is None:
        return ""
    return re.sub(r"\s+", " ", str(value)).strip()


def _clean_optional(value: Any) -> str | None:
    text = _clean_text(value)
    return None if text.casefold() in _NULLISH else text


def normalize_concepto(value: Any) -> str:
    text = _clean_text(value).casefold()
    return text.strip(" .,:;\"'`«»")


def _as_bool(value: Any, default: bool) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        low = value.strip().casefold()
        if low in {"true", "si", "sí", "yes", "1"}:
            return True
        if low in {"false", "no", "0"}:
            return False
    return default


def result_from_obj(obj: Any, model: str, raw: Any = None) -> ConceptResult:
    """Validate/normalise one parsed answer. Never invents a domain."""
    raw = obj if raw is None else raw
    if not isinstance(obj, dict):
        return failed_result("schema", model, raw)
    obj = {LLM_KEYS.get(key, key): value for key, value in obj.items()}
    dominio = coerce_dominio(obj.get("dominio_uso"))
    tipo = _clean_text(obj.get("tipo_objeto")).casefold()
    concepto = normalize_concepto(obj.get("concepto")) or normalize_concepto(tipo)
    if dominio == DOMINIO_FALLBACK or not concepto:
        return failed_result("schema", model, raw)
    variants_in = obj.get("atributos_variante") if isinstance(obj.get("atributos_variante"), dict) else {}
    variants = {key: _clean_optional(variants_in.get(key)) for key in VARIANT_KEYS}
    vendible = _as_bool(obj.get("es_producto_vendible"), True)
    motivo = _clean_optional(obj.get("motivo_no_vendible"))
    if dominio == "no_producto" or not vendible:
        dominio, vendible = "no_producto", False
        motivo = motivo or "no es un producto físico"
    else:
        motivo = None
    return ConceptResult(
        ok=True,
        dominio_uso=dominio,
        tipo_objeto=tipo or concepto,
        funcion_principal=_clean_text(obj.get("funcion_principal")),
        usuario_objetivo=coerce_usuario(obj.get("usuario_objetivo")),
        concepto=concepto,
        atributos_variante=variants,
        marca_modelo=_clean_optional(obj.get("marca_modelo")),
        es_combo=_as_bool(obj.get("es_combo"), False),
        es_producto_vendible=vendible,
        motivo_no_vendible=motivo,
        model=model,
        raw=raw,
    )


_FENCE = re.compile(r"^```(?:json)?\s*|\s*```$", re.IGNORECASE)


def parse_json_text(text: str | None) -> Any:
    """Parse an LLM answer; tolerate code fences and leading/trailing prose. None if invalid."""
    if not text:
        return None
    body = _FENCE.sub("", text.strip())
    try:
        return json.loads(body)
    except (TypeError, ValueError):
        pass
    start, end = body.find("{"), body.rfind("}")
    if start != -1 and end > start:
        try:
            return json.loads(body[start : end + 1])
        except ValueError:
            return None
    return None


def result_from_text(text: str | None, model: str) -> ConceptResult:
    obj = parse_json_text(text)
    if obj is None:
        return failed_result("parse", model, text)
    return result_from_obj(obj, model)


# --------------------------------------------------------------------------- client
class ExtractionError(Exception):
    def __init__(self, kind: str, detail: str = ""):
        super().__init__(f"{kind}: {detail}")
        self.kind = kind
        self.detail = detail


def _ns_to_s(value: Any) -> float:
    try:
        return round(float(value) / 1e9, 3)
    except (TypeError, ValueError):
        return 0.0


def items_by_position(items: Any, k: int) -> dict[int, Any]:
    """``{1-based product position: item}`` of a batch answer.

    The model-typed ``n`` is trusted only when it is a unique numbering 1..k (items may be
    missing: those products fall back to a single call); a 0-based numbering 0..k-1 is
    shifted; duplicated, out-of-range or non-integer ``n`` fall back to the item position,
    which the grammar fixes (``minItems = maxItems = k``, in order). Before this, ``n = 0..k-1``
    gave every product the next product's card without any error — the same defect as the
    listwise judge (review H-121; review 2, H-183).
    """
    if not isinstance(items, list):
        return {}
    ns = [it.get("n") if isinstance(it, dict) else None for it in items]
    if ns and all(isinstance(n, int) and not isinstance(n, bool) for n in ns) and len(set(ns)) == len(ns):
        if all(1 <= n <= k for n in ns):
            return {n: it for n, it in zip(ns, items)}
        if all(0 <= n < k for n in ns):
            return {n + 1: it for n, it in zip(ns, items)}
    return {pos: it for pos, it in enumerate(items, 1) if pos <= k}


class ConceptExtractor:
    """Ollama ``/api/chat`` client for concept cards (single and batched)."""

    def __init__(
        self,
        model: str | None = None,
        base_url: str | None = None,
        *,
        session: Any = None,
        timeout: float = DEFAULT_TIMEOUT_S,
        num_predict: int = DEFAULT_NUM_PREDICT,
        batch_item_num_predict: int = BATCH_ITEM_NUM_PREDICT,
        num_ctx: int = DEFAULT_NUM_CTX,
        keep_alive: str = DEFAULT_KEEP_ALIVE,
        transport_retries: int = 2,
    ):
        self.model = model or os.environ.get("CONCEPT_OLLAMA_MODEL") or DEFAULT_MODEL
        self.base_url = (base_url or os.environ.get("OLLAMA_BASE_URL") or "http://localhost:11434").rstrip("/")
        self.session = session or requests.Session()
        self.timeout = timeout
        self.num_predict = min(int(num_predict), 250)
        self.batch_item_num_predict = int(batch_item_num_predict)
        self.num_ctx = int(num_ctx)
        self.keep_alive = keep_alive
        self.transport_retries = int(transport_retries)
        self._no_think: set[str] = set()

    # -- transport --------------------------------------------------------------
    def _payload(self, messages, schema, num_predict: int, temperature: float) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "model": self.model,
            "messages": messages,
            "stream": False,
            "keep_alive": self.keep_alive,
            "options": {
                "temperature": temperature,
                "num_predict": num_predict,
                "num_ctx": self.num_ctx,
                "seed": 42,
            },
        }
        if schema is not None:
            payload["format"] = schema
        if self.model not in self._no_think:
            payload["think"] = False
        return payload

    def _post_chat(self, messages, schema, num_predict: int, temperature: float) -> tuple[str, dict[str, Any]]:
        for _ in range(2):  # second pass only when the model rejects `think`
            payload = self._payload(messages, schema, num_predict, temperature)
            try:
                resp = self.session.post(f"{self.base_url}/api/chat", json=payload, timeout=self.timeout)
            except requests.Timeout as exc:
                raise ExtractionError("timeout", str(exc)) from exc
            except requests.ConnectionError as exc:
                self._reresolve()
                raise ExtractionError("unreachable", str(exc)) from exc
            if resp.status_code == 400 and "think" in (resp.text or "").lower() and "think" in payload:
                self._no_think.add(self.model)
                continue
            if resp.status_code != 200:
                raise ExtractionError("http", f"{resp.status_code} {str(resp.text)[:200]}")
            try:
                data = resp.json()
                content = data["message"]["content"]
            except (ValueError, KeyError, TypeError) as exc:
                raise ExtractionError("http", f"bad body: {exc}") from exc
            stats = {
                "eval_count": int(data.get("eval_count") or 0),
                "prompt_eval_count": int(data.get("prompt_eval_count") or 0),
                "total_duration_s": _ns_to_s(data.get("total_duration")),
                "load_duration_s": _ns_to_s(data.get("load_duration")),
                "eval_duration_s": _ns_to_s(data.get("eval_duration")),
                "prompt_eval_duration_s": _ns_to_s(data.get("prompt_eval_duration")),
            }
            return content, stats
        raise ExtractionError("http", "model rejected the think flag twice")

    def _reresolve(self) -> None:
        try:
            from saturation_engine.services.ollama_client import resolve_ollama_base_url

            found = resolve_ollama_base_url()
        except Exception:  # pragma: no cover - defensive
            found = None
        if found:
            self.base_url = found.rstrip("/")

    def _call_with_retries(self, messages, schema, num_predict: int, temperature: float):
        last: ExtractionError | None = None
        for attempt in range(self.transport_retries + 1):
            try:
                return self._post_chat(messages, schema, num_predict, temperature)
            except ExtractionError as exc:
                last = exc
                if attempt < self.transport_retries:
                    time.sleep(_TRANSPORT_BACKOFF_S[min(attempt, len(_TRANSPORT_BACKOFF_S) - 1)])
        assert last is not None
        raise last

    def unload_other_models(self) -> list[str]:
        """Unload every model other than ``self.model`` (``keep_alive: 0``).

        Ollama evicts a loaded model only when its in-flight requests end *and* its
        keep-alive expires; a busy or recently used model can block a switch for up
        to its keep-alive (H-054). Opt-in: only when this run owns the GPU.
        """
        try:
            resp = self.session.get(f"{self.base_url}/api/ps", timeout=10)
            loaded = [m.get("name") or m.get("model") for m in resp.json().get("models", [])]
        except Exception:
            return []
        unloaded = []
        for name in loaded:
            if not name or name == self.model:
                continue
            try:
                self.session.post(
                    f"{self.base_url}/api/generate", json={"model": name, "keep_alive": 0}, timeout=60
                )
                unloaded.append(name)
            except requests.RequestException:
                continue
        return unloaded

    def warm_up(self) -> float:
        """Load the model (not counted in throughput); one attempt. Returns seconds taken.

        Raises :class:`ExtractionError` when the model cannot be loaded within the
        timeout, e.g. because another client keeps a different model busy on the GPU
        (Ollama never gets to swap it out).
        """
        started = time.perf_counter()
        self._post_chat([{"role": "user", "content": "ok"}], None, 1, 0.0)
        return time.perf_counter() - started

    # -- public API -------------------------------------------------------------
    def extract(self, product: ProductInput) -> ConceptResult:
        messages = build_messages(product)
        schema = concept_json_schema()
        totals = {"eval_count": 0, "prompt_eval_count": 0, "total_duration_s": 0.0, "load_duration_s": 0.0,
                  "eval_duration_s": 0.0, "prompt_eval_duration_s": 0.0}
        first_error: str | None = None
        attempts = 0
        result: ConceptResult | None = None
        for try_no in range(2):
            temperature = 0.0 if try_no == 0 else RETRY_TEMPERATURE
            try:
                content, stats = self._call_with_retries(messages, schema, self.num_predict, temperature)
            except ExtractionError as exc:
                result = failed_result(exc.kind, self.model, exc.detail)
                first_error = first_error or exc.kind
                break
            attempts += 1
            for key in totals:
                totals[key] += stats.get(key, 0)
            result = result_from_text(content, self.model)
            if result.ok:
                break
            first_error = first_error or result.error
        assert result is not None
        result.stats = {
            **{k: (round(v, 3) if isinstance(v, float) else v) for k, v in totals.items()},
            "attempts": attempts,
            "first_attempt_error": first_error,
            "batch_size": 1,
            "batch_fallback": False,
        }
        return result

    def extract_batch(self, products: list[ProductInput]) -> list[ConceptResult]:
        if len(products) <= 1:
            return [self.extract(p) for p in products]
        k = len(products)
        messages = build_batch_messages(products)
        try:
            content, stats = self._call_with_retries(
                messages, batch_json_schema(k), self.batch_item_num_predict * k, 0.0
            )
            obj = parse_json_text(content)
        except ExtractionError as exc:
            obj, stats = None, {"error": exc.kind}
        items = obj.get("items") if isinstance(obj, dict) else None
        batch_error = None if isinstance(items, list) else "parse"
        items = items if isinstance(items, list) else []
        by_n = items_by_position(items, k)
        share = {
            "eval_count": round(stats.get("eval_count", 0) / k, 1),
            "prompt_eval_count": round(stats.get("prompt_eval_count", 0) / k, 1),
            "total_duration_s": round(stats.get("total_duration_s", 0.0) / k, 3),
            "load_duration_s": round(stats.get("load_duration_s", 0.0) / k, 3),
            "eval_duration_s": round(stats.get("eval_duration_s", 0.0) / k, 3),
            "prompt_eval_duration_s": round(stats.get("prompt_eval_duration_s", 0.0) / k, 3),
        }
        results: list[ConceptResult] = []
        for idx, product in enumerate(products, 1):
            item = by_n.get(idx)
            if isinstance(item, dict):
                answer = {key: value for key, value in item.items() if key != "n"}
                result = result_from_obj(answer, self.model)
            else:
                result = failed_result(batch_error or "schema", self.model, item)
            if result.ok:
                result.stats = {**share, "attempts": 1, "first_attempt_error": None,
                                "batch_size": k, "batch_fallback": False}
            else:
                item_error = result.error
                result = self.extract(product)
                result.stats.update({"batch_size": k, "batch_fallback": True,
                                     "first_attempt_error": item_error,
                                     "batch_share": share})
            results.append(result)
        return results
