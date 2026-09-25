"""
Juez LLM/VLM para la zona gris del emparejamiento de productos ("pair judge").

Decide si dos publicaciones de Dropi (normalmente de proveedores distintos)
venden el MISMO PRODUCTO FÍSICO. Las variantes de color / talla / personaje /
cantidad de la misma línea cuentan como el mismo producto; otro modelo, otra
función, otro usuario, otra clase de capacidad o combo frente a artículo suelto
NO. Diseño (docs/research/01 §2.2, §4; 02 §3, §5; auditoría §3.4):

- **Atributos primero, decisión al final** ("explicar y luego decidir"): el
  esquema JSON obliga a extraer atributos de A y B, listar coincidencias y
  conflictos, razonar y solo entonces emitir `relacion` y `confianza`.
- **Reglas explícitas** (a los modelos abiertos de 7–8B les suben el F1) y sin
  contradicciones: variante = mismo producto; combo = otro producto; título
  genérico no basta; ratio de precio > 3 es sospechoso; dato ausente ≠ evidencia.
- **Lista de comprobación** (`comparacion`: mismo tipo / función / modelo /
  capacidad, combo frente a suelto, solo variantes) antes de decidir, y una
  **regla de coherencia** determinista: si el modelo dice SAME/VARIANT pero su
  propia comparación marca otro modelo, capacidad, tipo, función o combo, la
  relación baja (se conserva `relation_raw`). Desactivable con
  `JUDGE_CONSISTENCY_GUARD=0`.
- **Salida estructurada** con esquema JSON de Ollama (maxLength/maxItems acotan
  la salida y la latencia) y parseo tolerante: texto extra se ignora; claves
  ausentes o valores fuera del enum ⇒ `UNSURE`.
- **Modo visión**: envía la foto principal de ambos (≤512 px, JPEG).
- **Modo lista** (`judge_listwise`): objetivo + hasta 8 candidatas en un prompt
  (ComEM: "select" > "match" en modelos de 7–8B).
- **Caché** en `pair_judgments` (pid_a < pid_b, modo, modelo, versión de
  prompt). Los fallos nunca se cachean; si la publicación cambia, el
  `input_hash` (las dos `ListingView` + versión + modo + modelo,
  `judge_input_hash`, H-193/D-171) deja de coincidir y el veredicto se vuelve a
  pedir y se sobrescribe. Una fila sin hash (NULL) cuenta como obsoleta.
- La confianza es la verbalizada por el modelo: NO está calibrada.

Errores de infraestructura (Ollama caído, modelo ausente) se propagan como
excepciones `OllamaError`: el llamador decide, nunca se convierten en "no match".
"""

from __future__ import annotations

import hashlib
import html as html_lib
import io
import json
import logging
import os
import re
import time
import unicodedata
from dataclasses import asdict, dataclass, field, replace
from functools import lru_cache
from pathlib import Path
from typing import Any, Callable, Iterable

import requests

from saturation_engine.services import ollama_llm
from saturation_engine.services.image_urls import image_url_candidates, resolve_image_url  # noqa: F401 (API: pj.resolve_image_url)
from saturation_engine.services.ollama_llm import LLMResult

log = logging.getLogger(__name__)

PROMPT_VERSIONS = ("pj-v1", "pj-v2")
# Versión por defecto; ver docs/evidencia/2026-09-24-judge-benchmark.md §14 para por qué es esta.
PROMPT_VERSION = os.getenv("JUDGE_PROMPT_VERSION", "pj-v1")
LISTWISE_PROMPT_VERSION = "pjl-v1"
RELATIONS = ("SAME", "VARIANT", "DIFFERENT_MODEL", "DIFFERENT", "UNSURE")
SAME_RELATIONS = frozenset({"SAME", "VARIANT"})
MODES = ("text", "vision")
MODE_LISTWISE = "listwise"
MAX_LISTWISE = 8

DEFAULT_TEXT_MODEL = os.getenv("JUDGE_TEXT_MODEL", "qwen3:8b")
DEFAULT_VISION_MODEL = os.getenv("JUDGE_VISION_MODEL", "qwen2.5vl:7b")
DESCRIPTION_MAX_CHARS = 400
PRICE_RATIO_SUSPICIOUS = 3.0
IMAGE_MAX_SIDE = 512
# Mismo num_ctx que el extractor de conceptos (concept-v2): si dos procesos comparten
# modelo con distinto num_ctx, Ollama recarga el modelo en cada alternancia.
DEFAULT_NUM_CTX = int(os.getenv("JUDGE_NUM_CTX", "6144"))

LLMCallable = Callable[..., LLMResult]


# =========================================================================== #
# Limpieza de texto
# =========================================================================== #
_SCRIPT_RE = re.compile(r"<(script|style)\b.*?</\1\s*>", re.IGNORECASE | re.DOTALL)
_BLOCK_TAG_RE = re.compile(r"<\s*/?\s*(br|p|div|li|ul|ol|tr|h[1-6])\b[^>]*>", re.IGNORECASE)
_TAG_RE = re.compile(r"<[^>]+>")
_WS_RE = re.compile(r"\s+")
_DROP_CATEGORIES = {"So", "Cs", "Co", "Cn"}  # símbolos (emojis, ✅, 💯), sustitutos, privados


def strip_html(text: str | None) -> str:
    """HTML → texto plano de una línea: sin etiquetas, entidades ni emojis."""
    if not text:
        return ""
    s = _SCRIPT_RE.sub(" ", str(text))
    s = _BLOCK_TAG_RE.sub("\n", s)
    s = _TAG_RE.sub(" ", s)
    s = html_lib.unescape(s)
    s = "".join(
        ch for ch in s
        if unicodedata.category(ch) not in _DROP_CATEGORIES and ch not in "️‍"
    )
    out = ""
    for line in s.split("\n"):
        line = _WS_RE.sub(" ", line).strip()
        if not line:
            continue
        if not out:
            out = line
        elif out[-1] in ".!?:;,":
            out += " " + line
        else:
            out += ". " + line
    return out


def clean_description(text: str | None, max_chars: int = DESCRIPTION_MAX_CHARS) -> str:
    s = strip_html(text)
    if len(s) <= max_chars:
        return s
    cut = s[: max_chars - 1]
    space = cut.rfind(" ")
    if space > max_chars * 0.6:
        cut = cut[:space]
    return cut.rstrip(" ,.;:-") + "…"


def _strip_accents(s: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", s) if not unicodedata.combining(c))


# =========================================================================== #
# Vista de una publicación
# =========================================================================== #
def _num(value: Any) -> float | None:
    if value is None or value == "":
        return None
    try:
        x = float(value)
    except (TypeError, ValueError):
        return None
    return x if x == x else None  # NaN → None


def _real_weight(value: Any) -> float | None:
    x = _num(value)
    if x is None or x <= 0 or x == 1.0:  # 1.00 = placeholder de Dropi (92 % de filas)
        return None
    return x


def _real_dims(length: Any, width: Any, height: Any) -> tuple[float, float, float] | None:
    vals = [_num(length), _num(width), _num(height)]
    if any(v is None or v <= 0 for v in vals):
        return None
    if vals[0] == vals[1] == vals[2] and vals[0] in (1.0, 10.0):  # cubos placeholder
        return None
    return (vals[0], vals[1], vals[2])  # type: ignore[return-value]


def _variation_summary(variations: Any, max_attrs: int = 4, max_values: int = 6) -> list[str]:
    if not isinstance(variations, list):
        return []
    groups: dict[str, list[str]] = {}
    for var in variations:
        if not isinstance(var, dict):
            continue
        for av in var.get("attribute_values") or []:
            if not isinstance(av, dict):
                continue
            name = str(av.get("attribute_name") or "").strip().capitalize()
            value = str(av.get("value") or "").strip()
            if not name or not value:
                continue
            vals = groups.setdefault(name, [])
            if value not in vals:
                vals.append(value)
    out = []
    for name, vals in list(groups.items())[:max_attrs]:
        shown = vals[:max_values]
        suffix = ", …" if len(vals) > max_values else ""
        out.append(f"{name}: {', '.join(shown)}{suffix}")
    return out


def _gallery_main(raw: dict) -> str | None:
    gallery = raw.get("gallery") if isinstance(raw, dict) else None
    if not isinstance(gallery, list):
        return None
    items = [g for g in gallery if isinstance(g, dict)]
    items.sort(key=lambda g: not g.get("main"))
    for g in items:
        url = resolve_image_url(g.get("urlS3") or g.get("url"))
        if url:
            return url
    return None


def _fmt_money(x: float | None) -> str:
    return "desconocido" if x is None else f"${int(round(x)):,}".replace(",", ".")


def _fmt_num(x: float) -> str:
    return str(int(x)) if float(x).is_integer() else f"{x:g}"


@dataclass
class ListingView:
    """Lo que el juez ve de una publicación (texto limpio, sin placeholders)."""

    product_id: int
    title: str
    description: str = ""
    categories: list[str] = field(default_factory=list)
    sale_price: float | None = None
    suggested_price: float | None = None
    weight: float | None = None
    dims: tuple[float, float, float] | None = None
    variations: list[str] = field(default_factory=list)
    supplier_id: int | None = None
    image_url: str | None = None

    @classmethod
    def from_product(cls, p: Any, image_url: str | None = None) -> "ListingView":
        raw = p.raw_data if isinstance(getattr(p, "raw_data", None), dict) else {}
        cats: list[str] = []
        for c in raw.get("categories") or []:
            name = c.get("name") if isinstance(c, dict) else None
            if name and name not in cats:
                cats.append(str(name).strip())
        variations = _variation_summary(getattr(p, "variations", None)) or _variation_summary(
            raw.get("variations")
        )
        description = getattr(p, "description", None) or getattr(p, "app_description", None)
        img = image_url or resolve_image_url(getattr(p, "url_image_s3", None)) or _gallery_main(raw)
        return cls(
            product_id=int(p.product_id),
            title=(p.title or "").strip(),
            description=clean_description(description),
            categories=cats,
            sale_price=_num(getattr(p, "sale_price", None)),
            suggested_price=_num(getattr(p, "suggested_price", None)),
            weight=_real_weight(getattr(p, "weight", None)),
            dims=_real_dims(getattr(p, "length", None), getattr(p, "width", None), getattr(p, "height", None)),
            variations=variations,
            supplier_id=getattr(p, "supplier_id", None),
            image_url=img,
        )

    def to_prompt(self) -> str:
        lines = [f"Título: {self.title or '(sin título)'}"]
        if self.categories:
            lines.append("Categorías: " + ", ".join(self.categories))
        price = f"Precio proveedor: {_fmt_money(self.sale_price)} COP"
        if self.suggested_price:
            price += f" | precio sugerido: {_fmt_money(self.suggested_price)} COP"
        lines.append(price)
        if self.variations:
            lines.append("Variaciones: " + " | ".join(self.variations))
        if self.weight is not None:
            lines.append(f"Peso declarado: {_fmt_num(self.weight)} (poco fiable)")
        if self.dims is not None:
            lines.append("Medidas declaradas: " + " x ".join(_fmt_num(d) for d in self.dims) + " (poco fiables)")
        lines.append("Descripción: " + (self.description or "(sin descripción)"))
        return "\n".join(lines)


def as_listing(x: Any) -> ListingView:
    if isinstance(x, ListingView):
        return x
    if isinstance(x, bool):
        raise TypeError("product_id inválido")
    if isinstance(x, int):
        from saturation_engine.models import Product

        return ListingView.from_product(Product.objects.get(pk=x))
    if isinstance(x, dict):
        return ListingView(**x)
    if hasattr(x, "product_id") and hasattr(x, "title"):
        return ListingView.from_product(x)
    raise TypeError(f"No sé convertir {type(x).__name__} en ListingView")


def listing_views(product_ids: Iterable[int]) -> dict[int, ListingView]:
    """Carga varias publicaciones de la BD en una consulta."""
    from saturation_engine.models import Product

    return {pid: ListingView.from_product(p) for pid, p in Product.objects.in_bulk(list(product_ids)).items()}


def price_ratio(a: ListingView, b: ListingView) -> float | None:
    if a.sale_price and b.sale_price and a.sale_price > 0 and b.sale_price > 0:
        return max(a.sale_price, b.sale_price) / min(a.sale_price, b.sale_price)
    return None


def _ratio_line(a: ListingView, b: ListingView, label: str) -> str:
    r = price_ratio(a, b)
    if r is None:
        return f"{label}: desconocida"
    flag = f" (> {PRICE_RATIO_SUSPICIOUS:g}: sospechoso)" if r > PRICE_RATIO_SUSPICIOUS else ""
    return f"{label}: {r:.2f}{flag}"


# =========================================================================== #
# Prompts y esquemas
# =========================================================================== #
RELATIONS_TEXT = """RELACIONES (elige una):
- SAME: el mismo artículo (mismo tipo, modelo, forma, función y capacidad). Pueden cambiar el título, las fotos, la descripción, el precio o el proveedor.
- VARIANT: la misma línea de producto, pero cambia solo el color, la talla, el estampado, el personaje o animal, el sabor o aroma, o el número de unidades del MISMO artículo (x1 frente a pack x2). Cuenta como el mismo producto.
- DIFFERENT_MODEL: el mismo tipo de producto pero otro modelo: referencia o número de modelo distinto ("T500" frente a "T800", "Pro" frente a "Max"), otra generación, otra capacidad o clase de tamaño (1 L frente a 5 L; 10000 frente a 20000 mAh), otro mecanismo o funciones distintas.
- DIFFERENT: otro tipo de objeto, otra función u otro usuario objetivo (para perro frente a para bebé; masajeador de cuello frente a masajeador de pies).
- UNSURE: la información no alcanza para decidir."""

RULES_TEXT = """REGLAS:
1. Un combo o kit que añade OTRO artículo ("reloj + audífonos", "kit 3 en 1" frente al artículo suelto) es un producto distinto del artículo solo: usa DIFFERENT_MODEL (o DIFFERENT si cambia el tipo de objeto).
2. Un título genérico ("Reloj inteligente", "Audífonos bluetooth", "Organizador") NO basta para decir SAME o VARIANT: necesitas al menos un detalle específico que coincida (modelo, forma, capacidad, piezas, rasgo distintivo). Si solo coincide la categoría general, responde UNSURE o DIFFERENT_MODEL.
3. Un dato que falta en una publicación es desconocido, no evidencia en contra.
4. Si el precio de una publicación es más de 3 veces el de la otra, sospecha otro modelo, un pack o un combo. El precio solo no decide, y precios parecidos no prueban nada.
5. El peso y las medidas declarados por los proveedores son poco fiables: úsalos solo ante contradicciones enormes.
6. Ignora palabras de marketing ("original", "premium", "oferta", "envío gratis") y diferencias de redacción u ortografía."""

COMPARISON_TEXT = """COMPARACIÓN (responde "si", "no" o "desconocido"; usa "desconocido" cuando alguna de las dos publicaciones no menciona el dato; "no" solo cuando ambas lo mencionan y es distinto):
- mismo_tipo / misma_funcion: ¿es el mismo tipo de objeto? ¿sirve para lo mismo y para el mismo usuario?
- mismo_modelo: "no" solo si hay referencias o números de modelo distintos, o diseños claramente distintos; el color, la talla, el personaje o la cantidad NO cuentan.
- misma_capacidad: capacidad, potencia, volumen o número de piezas de un set (L, ml, mAh, W, GB, piezas); la talla de ropa o calzado NO cuenta.
- combo_vs_suelto: "si" cuando una publicación es un combo o kit con OTRO artículo y la otra no.
- solo_variantes: "si" cuando las únicas diferencias son de color, talla, estampado, personaje, sabor o cantidad."""

PAIR_SYSTEM = (
    "Eres un auditor experto de catálogos de dropshipping en Colombia. Recibes dos publicaciones, "
    "A y B, normalmente de proveedores distintos, y decides si venden el MISMO PRODUCTO FÍSICO.\n\n"
    + RELATIONS_TEXT + "\n\n" + RULES_TEXT + "\n\n" + COMPARISON_TEXT + "\n\n"
    "PROCEDIMIENTO: (1) extrae los atributos de A y de B; (2) llena la comparación; (3) lista coincidencias "
    "y conflictos; (4) explica en una o dos frases; (5) al final decide la relación, coherente con la "
    "comparación, y tu confianza (de 0 a 1). Responde solo con el JSON pedido, en español, con valores "
    'de máximo 4 palabras; usa "" cuando un atributo no aparezca.'
)

VISION_ADDENDUM = (
    "\n\nIMÁGENES: recibes dos imágenes; la primera es la foto principal de A y la segunda la de B. "
    "Compara forma, diseño, piezas, botones, estampados y accesorios visibles. La misma foto (o casi) en "
    "dos proveedores es evidencia fuerte de SAME o VARIANT, salvo que el texto indique un combo u otra "
    "capacidad. Fotos distintas NO implican productos distintos: cada proveedor toma sus propias fotos. "
    "Ignora fondos, marcas de agua, logos de tienda y textos promocionales sobre la foto."
)

LISTWISE_SYSTEM = (
    "Eres un auditor experto de catálogos de dropshipping en Colombia. Recibes una publicación OBJETIVO (T) "
    "y una lista numerada de CANDIDATAS de otros proveedores. Para CADA candidata decides su relación con T "
    "(no entre candidatas): ¿vende el MISMO PRODUCTO FÍSICO que T? Puede haber varias candidatas iguales a T "
    "o ninguna.\n\n"
    + RELATIONS_TEXT + "\n\n" + RULES_TEXT + "\n\n" + COMPARISON_TEXT + "\n\n"
    "PROCEDIMIENTO: primero extrae los atributos de T; luego, para cada candidata en orden (n = 1, 2, …), "
    "anota sus atributos clave, llena la comparación con T, resume qué coincide y qué difiere, y al final "
    "decide la relación, coherente con la comparación, y tu confianza (de 0 a 1). Responde solo con el "
    'JSON pedido, en español y con valores cortos; usa "" cuando un atributo no aparezca.'
)


def _s(max_len: int) -> dict:
    return {"type": "string", "maxLength": max_len}


# Los maxLength/maxItems los impone la gramática de Ollama: acotan la salida (y la latencia).
ATTR_LIMITS = {
    "tipo": 30, "marca_modelo": 30, "funcion": 30, "usuario": 20, "capacidad": 20,
    "material": 20, "cantidad": 15, "variantes": 30,
}
ATTR_KEYS = tuple(ATTR_LIMITS)
ATTR_SCHEMA: dict = {
    "type": "object",
    "properties": {**{k: _s(n) for k, n in ATTR_LIMITS.items()}, "es_combo": {"type": "boolean"}},
    "required": [*ATTR_KEYS, "es_combo"],
}
_YND = {"type": "string", "enum": ["si", "no", "desconocido"]}
_YN = {"type": "string", "enum": ["si", "no"]}
COMPARISON_KEYS = ("mismo_tipo", "misma_funcion", "mismo_modelo", "misma_capacidad", "combo_vs_suelto", "solo_variantes")
COMPARISON_SCHEMA: dict = {
    "type": "object",
    "properties": {
        "mismo_tipo": _YND, "misma_funcion": _YND, "mismo_modelo": _YND, "misma_capacidad": _YND,
        "combo_vs_suelto": _YN, "solo_variantes": _YND,
    },
    "required": list(COMPARISON_KEYS),
}
PAIR_SCHEMA: dict = {
    "type": "object",
    "properties": {
        "atributos_a": ATTR_SCHEMA,
        "atributos_b": ATTR_SCHEMA,
        "comparacion": COMPARISON_SCHEMA,
        "coincidencias": {"type": "array", "items": _s(40), "maxItems": 3},
        "conflictos": {"type": "array", "items": _s(40), "maxItems": 3},
        "razonamiento": _s(200),
        "relacion": {"type": "string", "enum": list(RELATIONS)},
        "confianza": {"type": "number"},
    },
    "required": [
        "atributos_a", "atributos_b", "comparacion", "coincidencias", "conflictos", "razonamiento",
        "relacion", "confianza",
    ],
}
CAND_LIMITS = {"tipo": 30, "marca_modelo": 30, "capacidad": 20, "variantes": 30}
CAND_KEYS = tuple(CAND_LIMITS)
CAND_COMPARISON_KEYS = ("mismo_tipo", "mismo_modelo", "misma_capacidad", "combo_vs_suelto")
CANDIDATE_SCHEMA: dict = {
    "type": "object",
    "properties": {
        "n": {"type": "integer"},
        **{k: _s(n) for k, n in CAND_LIMITS.items()},
        "es_combo": {"type": "boolean"},
        **{k: COMPARISON_SCHEMA["properties"][k] for k in CAND_COMPARISON_KEYS},
        "coincidencias": _s(60),
        "diferencias": _s(60),
        "relacion": {"type": "string", "enum": list(RELATIONS)},
        "confianza": {"type": "number"},
    },
    "required": [
        "n", *CAND_KEYS, "es_combo", *CAND_COMPARISON_KEYS, "coincidencias", "diferencias", "relacion",
        "confianza",
    ],
}


def listwise_schema(k: int) -> dict:
    return {
        "type": "object",
        "properties": {
            "atributos_objetivo": ATTR_SCHEMA,
            "candidatas": {"type": "array", "items": CANDIDATE_SCHEMA, "minItems": k, "maxItems": k},
        },
        "required": ["atributos_objetivo", "candidatas"],
    }


def build_pair_prompt(a: ListingView, b: ListingView, vision: bool = False) -> tuple[str, str]:
    system = PAIR_SYSTEM + (VISION_ADDENDUM if vision else "")
    prompt = (
        "PUBLICACIÓN A\n" + a.to_prompt() + "\n\n"
        "PUBLICACIÓN B\n" + b.to_prompt() + "\n\n"
        "DATOS CALCULADOS\n- " + _ratio_line(a, b, "Relación de precios de venta (mayor/menor)") + "\n\n"
        "Responde con el JSON."
    )
    return system, prompt


# --------------------------------------------------------------------------- #
# pj-v2 (D-083): la duda va a UNSURE, "distinto" exige un conflicto concreto,
# señales numéricas ya calculadas como dato, regla de coherencia ligera.
# Los textos de pj-v1 no se tocan (su caché depende del hash del prompt).
# --------------------------------------------------------------------------- #
RELATIONS_TEXT_V2 = """RELACIONES (elige una):
- SAME: el mismo artículo (mismo tipo, modelo, forma, función y capacidad). Pueden cambiar el título, las fotos, la descripción, el precio o el proveedor.
- VARIANT: la misma línea de producto, pero cambia solo el color, la talla, el estampado, el personaje o animal, el sabor o aroma, o el número de unidades del MISMO artículo (x1 frente a pack x2). Cuenta como el mismo producto.
- DIFFERENT_MODEL: el mismo tipo de producto pero otro modelo, SOLO si puedes nombrar la diferencia concreta: referencia distinta que aparece en ambas ("NF9246" frente a "NF5045"), otra capacidad o clase de tamaño (1 L frente a 5 L), combo frente a artículo suelto, piezas o funciones distintas.
- DIFFERENT: otro tipo de objeto, otra función u otro usuario objetivo, nombrando la diferencia (para perro frente a para bebé).
- UNSURE: no hay evidencia suficiente para afirmar ni para negar. Es la respuesta correcta cuando los títulos son genéricos o falta información."""

RULES_TEXT_V2 = """REGLAS:
1. Un combo o kit que añade OTRO artículo ("reloj + audífonos") es un producto distinto del artículo solo (DIFFERENT_MODEL; conflicto: "combo con …").
2. Un título genérico ("Reloj inteligente", "Organizador") no basta para SAME/VARIANT ni para DIFFERENT_MODEL/DIFFERENT: si no hay más evidencia, responde UNSURE.
3. Para DIFFERENT_MODEL o DIFFERENT debes escribir en "conflicto" la diferencia concreta que se ve en los textos (ej. "NF9246 vs NF5045", "1 L vs 5 L", "combo con reloj", "para perro vs para bebé"). Un dato que solo aparece en una publicación NO es un conflicto. Si no puedes nombrar una diferencia concreta, NO respondas DIFFERENT_MODEL ni DIFFERENT.
4. Un dato que falta en una publicación es desconocido, no evidencia en contra.
5. Si el precio de una publicación es más de 3 veces el de la otra, sospecha otro modelo, pack o combo; el precio solo no decide.
6. El peso y las medidas declarados son poco fiables. Ignora palabras de marketing y diferencias de redacción u ortografía.
7. SEÑALES CALCULADAS: una similitud visual ≥ 0.95 o una distancia pHash ≤ 6 indican casi siempre la misma foto o el mismo producto fotografiado: son evidencia fuerte a favor de SAME/VARIANT, salvo que el texto muestre un conflicto concreto (combo, otra capacidad, otra referencia). Una similitud baja NO prueba que sean distintos (cada proveedor toma sus fotos)."""

COMPARISON_TEXT_V2 = """COMPARACIÓN (responde "si", "no" o "desconocido"; "desconocido" cuando alguna publicación no menciona el dato; "no" solo cuando ambas lo mencionan y es distinto):
- mismo_tipo / misma_funcion: ¿es el mismo tipo de objeto? ¿sirve para lo mismo y para el mismo usuario?
- mismo_modelo: "no" solo si hay referencias o números de modelo distintos en ambas, o diseños claramente distintos.
- misma_capacidad: capacidad, potencia, volumen o número de piezas de un set; la talla de ropa o calzado NO cuenta.
- combo_vs_suelto: "si" cuando una publicación es un combo o kit con OTRO artículo y la otra no."""

PAIR_SYSTEM_V2 = (
    "Eres un auditor experto de catálogos de dropshipping en Colombia. Recibes dos publicaciones, "
    "A y B, normalmente de proveedores distintos, y decides si venden el MISMO PRODUCTO FÍSICO.\n\n"
    + RELATIONS_TEXT_V2 + "\n\n" + RULES_TEXT_V2 + "\n\n" + COMPARISON_TEXT_V2 + "\n\n"
    "PROCEDIMIENTO: (1) extrae los atributos de A y de B; (2) llena la comparación; (3) lista coincidencias "
    "y conflictos; (4) explica en una o dos frases; (5) escribe en \"conflicto\" la diferencia concreta y "
    "decisiva, o \"\" si no hay ninguna; (6) al final decide la relación y tu confianza (de 0 a 1). "
    "Responde solo con el JSON pedido, en español, con valores de máximo 4 palabras; "
    'usa "" cuando un atributo no aparezca.'
)

COMPARISON_KEYS_V2 = ("mismo_tipo", "misma_funcion", "mismo_modelo", "misma_capacidad", "combo_vs_suelto")
COMPARISON_SCHEMA_V2: dict = {
    "type": "object",
    "properties": {k: COMPARISON_SCHEMA["properties"][k] for k in COMPARISON_KEYS_V2},
    "required": list(COMPARISON_KEYS_V2),
}
PAIR_SCHEMA_V2: dict = {
    "type": "object",
    "properties": {
        "atributos_a": ATTR_SCHEMA,
        "atributos_b": ATTR_SCHEMA,
        "comparacion": COMPARISON_SCHEMA_V2,
        "coincidencias": {"type": "array", "items": _s(40), "maxItems": 3},
        "conflictos": {"type": "array", "items": _s(40), "maxItems": 3},
        "razonamiento": _s(200),
        "conflicto": _s(80),
        "relacion": {"type": "string", "enum": list(RELATIONS)},
        "confianza": {"type": "number"},
    },
    "required": [
        "atributos_a", "atributos_b", "comparacion", "coincidencias", "conflictos", "razonamiento",
        "conflicto", "relacion", "confianza",
    ],
}


def is_v2(version: str | None) -> bool:
    return bool(version) and str(version).startswith("pj-v2")


def title_jaccard(a: str, b: str) -> float | None:
    ta = set(re.sub(r"[^a-z0-9]+", " ", _strip_accents(a or "").lower()).split())
    tb = set(re.sub(r"[^a-z0-9]+", " ", _strip_accents(b or "").lower()).split())
    if not ta or not tb:
        return None
    return len(ta & tb) / len(ta | tb)


def pair_signals(a: ListingView, b: ListingView) -> dict:
    """Señales numéricas del par: coseno visual SigLIP (BD), pHash mínimo (BD) y Jaccard de título.

    Nunca lanza: si la BD o una tabla no está disponible, la señal queda en None.
    """
    out: dict = {"visual_cos": None, "phash_min": None, "title_jaccard": title_jaccard(a.title, b.title)}
    try:
        from django.db import connection

        with connection.cursor() as cur:
            cur.execute(
                "select 1 - (x.embedding_visual <=> y.embedding_visual) from product_embeddings x, "
                "product_embeddings y where x.product_id = %s and y.product_id = %s "
                "and x.embedding_visual is not null and y.embedding_visual is not null",
                [a.product_id, b.product_id],
            )
            row = cur.fetchone()
            out["visual_cos"] = float(row[0]) if row and row[0] is not None else None
            cur.execute(
                "select min(bit_count((x.phash_int # y.phash_int)::bit(64))) from image_hashes x, image_hashes y "
                "where x.product_id = %s and y.product_id = %s and x.status = 'OK' and y.status = 'OK' "
                "and x.phash_int is not null and y.phash_int is not null",
                [a.product_id, b.product_id],
            )
            row = cur.fetchone()
            out["phash_min"] = int(row[0]) if row and row[0] is not None else None
    except Exception as exc:  # noqa: BLE001 - señales opcionales
        log.warning("pair_signals(%s, %s): %s", a.product_id, b.product_id, exc)
    return out


def _signal_lines(signals: dict | None) -> list[str]:
    s = signals or {}
    vc, ph, tj = s.get("visual_cos"), s.get("phash_min"), s.get("title_jaccard")
    lines = []
    if vc is None:
        lines.append("Similitud visual de las fotos principales (coseno SigLIP, 0–1): desconocida")
    else:
        tag = " (≥ 0.95: casi idénticas)" if vc >= 0.95 else ""
        lines.append(f"Similitud visual de las fotos principales (coseno SigLIP, 0–1): {vc:.3f}{tag}")
    if ph is None:
        lines.append("Distancia pHash mínima entre fotos (0 = idénticas, ≤ 6 = casi idénticas, máx. 64): desconocida")
    else:
        tag = " (foto prácticamente idéntica)" if ph <= 6 else ""
        lines.append(f"Distancia pHash mínima entre fotos (0 = idénticas, ≤ 6 = casi idénticas, máx. 64): {ph}{tag}")
    lines.append("Jaccard de palabras del título (0–1): " + ("desconocido" if tj is None else f"{tj:.2f}"))
    return lines


def build_pair_prompt_v2(a: ListingView, b: ListingView, signals: dict | None = None,
                         vision: bool = False) -> tuple[str, str]:
    system = PAIR_SYSTEM_V2 + (VISION_ADDENDUM if vision else "")
    data = [_ratio_line(a, b, "Relación de precios de venta (mayor/menor)"), *_signal_lines(signals)]
    prompt = (
        "PUBLICACIÓN A\n" + a.to_prompt() + "\n\n"
        "PUBLICACIÓN B\n" + b.to_prompt() + "\n\n"
        "DATOS CALCULADOS\n" + "\n".join("- " + x for x in data) + "\n\n"
        "Responde con el JSON."
    )
    return system, prompt


_NO_CONFLICT = {"", "ninguno", "ninguna", "no", "n/a", "na", "-", "sin conflicto", "no hay", "ningun", "none",
                "desconocido", "no aplica", "sin conflictos", "ninguno concreto"}


def has_concrete_conflict(value: Any) -> bool:
    if value is None:
        return False
    s = _strip_accents(str(value)).strip().lower().strip(".\"' ")
    return s not in _NO_CONFLICT and len(s) >= 3


def build_listwise_prompt(target: ListingView, candidates: list[ListingView]) -> tuple[str, str]:
    parts = ["OBJETIVO (T)\n" + target.to_prompt()]
    for i, c in enumerate(candidates, 1):
        parts.append(
            f"CANDIDATA {i}\n" + c.to_prompt() + "\n- " + _ratio_line(target, c, "Relación de precios con T (mayor/menor)")
        )
    parts.append(
        f"Responde con el JSON: atributos de T y exactamente {len(candidates)} entradas en 'candidatas' "
        f"(n = 1..{len(candidates)}, en orden)."
    )
    return LISTWISE_SYSTEM, "\n\n".join(parts)


# =========================================================================== #
# Veredicto y parseo tolerante
# =========================================================================== #
@dataclass
class Verdict:
    same_product: bool
    confidence: float
    relation: str
    reasoning: str
    attributes_a: dict
    attributes_b: dict
    model: str
    latency_s: float
    mode: str = "text"
    prompt_version: str = PROMPT_VERSION
    json_ok: bool = True
    cached: bool = False
    error: str | None = None
    matches: list[str] = field(default_factory=list)
    conflicts: list[str] = field(default_factory=list)
    pid_a: int | None = None
    pid_b: int | None = None
    output_tokens: int | None = None
    prompt_tokens: int | None = None
    compute_s: float | None = None  # cómputo del modelo según Ollama (sin carga ni cola)
    load_s: float | None = None  # carga del modelo en esta llamada (≫0 ⇒ recarga)
    relation_raw: str | None = None  # decisión del modelo antes de la regla de coherencia
    guard: str | None = None  # motivo si la regla de coherencia cambió la relación
    comparison: dict = field(default_factory=dict)
    conflict: str = ""  # pj-v2: diferencia concreta que justifica DIFFERENT_*
    signals: dict = field(default_factory=dict)  # pj-v2: señales numéricas enviadas al modelo
    raw: str = ""

    def to_dict(self, include_raw: bool = False) -> dict:
        d = asdict(self)
        if not include_raw:
            d.pop("raw", None)
        return d


_RELATION_SYNONYMS = {
    "SAME": "SAME", "MISMO": "SAME", "MISMO_PRODUCTO": "SAME", "IGUAL": "SAME", "MATCH": "SAME",
    "SAME_PRODUCT": "SAME", "IDENTICO": "SAME",
    "VARIANT": "VARIANT", "VARIANTE": "VARIANT", "VARIANTES": "VARIANT",
    "DIFFERENT_MODEL": "DIFFERENT_MODEL", "OTRO_MODELO": "DIFFERENT_MODEL", "MODELO_DIFERENTE": "DIFFERENT_MODEL",
    "MODELO_DISTINTO": "DIFFERENT_MODEL", "DIFERENTE_MODELO": "DIFFERENT_MODEL",
    "DIFFERENT": "DIFFERENT", "DIFERENTE": "DIFFERENT", "DISTINTO": "DIFFERENT", "NO_MATCH": "DIFFERENT",
    "DIFFERENT_PRODUCT": "DIFFERENT", "PRODUCTO_DIFERENTE": "DIFFERENT", "OTRO_PRODUCTO": "DIFFERENT",
    "UNSURE": "UNSURE", "INCIERTO": "UNSURE", "DUDOSO": "UNSURE", "UNKNOWN": "UNSURE", "NO_SE": "UNSURE",
    "INDETERMINADO": "UNSURE",
}


def normalize_relation(value: Any) -> str | None:
    if value is None or isinstance(value, (dict, list)):
        return None
    s = _strip_accents(str(value)).upper().strip().strip(".\"'")
    s = re.sub(r"[\s\-]+", "_", s)
    return _RELATION_SYNONYMS.get(s)


def parse_confidence(value: Any) -> float | None:
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        x = float(value)
    else:
        s = str(value).strip().replace(",", ".")
        pct = s.endswith("%")
        s = s.rstrip("%").strip()
        try:
            x = float(s)
        except ValueError:
            return None
        if pct:
            x /= 100.0
    if x != x:  # NaN
        return None
    if x > 1.0:
        x = x / 100.0 if x <= 100.0 else 1.0
    return max(0.0, min(1.0, x))


def _first_key(d: dict, keys: Iterable[str]) -> Any:
    for k in keys:
        if k in d:
            return d[k]
    return None


def _clean_attrs(value: Any) -> dict:
    if not isinstance(value, dict):
        return {}
    out = {}
    for k, v in value.items():
        out[str(k)] = v.strip() if isinstance(v, str) else v
    return out


def _as_str_list(value: Any) -> list[str]:
    if value is None:
        return []
    if isinstance(value, str):
        return [value.strip()] if value.strip() else []
    if isinstance(value, list):
        return [str(x).strip() for x in value if str(x).strip()]
    return [str(value)]


def interpret_decision(data: Any) -> dict:
    """relacion/confianza/razonamiento de un dict del modelo, con degradación a UNSURE."""
    if not isinstance(data, dict):
        return {"relation": "UNSURE", "confidence": 0.0, "json_ok": False, "error": "json_invalido",
                "reasoning": ""}
    rel_raw = _first_key(data, ("relacion", "relación", "relation", "decision", "decisión", "veredicto"))
    relation = normalize_relation(rel_raw)
    error = None
    if relation is None:
        error = "falta_relacion" if rel_raw is None else f"relacion_invalida:{str(rel_raw)[:40]}"
        relation = "UNSURE"
    conf = parse_confidence(_first_key(data, ("confianza", "confidence", "certeza")))
    if conf is None:
        conf = 0.5 if error is None else 0.0
    if relation == "UNSURE":
        conf = min(conf, 0.5)
    reasoning = _first_key(data, ("razonamiento", "reasoning", "razon", "razón", "explicacion"))
    return {"relation": relation, "confidence": conf, "json_ok": error is None, "error": error,
            "reasoning": str(reasoning).strip() if reasoning else ""}


GUARD_ENABLED = os.getenv("JUDGE_CONSISTENCY_GUARD", "1").strip().lower() not in ("0", "false", "no")
GUARD_MAX_CONFIDENCE = 0.6


def _yn(value: Any) -> str:
    return _strip_accents(str(value or "")).strip().lower()


def consistency_guard(relation: str, comparison: Any) -> tuple[str, str | None]:
    """Regla determinista: un SAME/VARIANT que contradice la propia comparación del modelo baja.

    - comparación dice otro tipo u otra función → DIFFERENT
    - otro modelo, otra capacidad, o combo frente a suelto → DIFFERENT_MODEL
    Solo corrige falsos positivos internos (el modelo marcó el conflicto y aun así dijo SAME);
    nunca convierte un "distinto" en "igual".
    """
    if relation not in SAME_RELATIONS or not isinstance(comparison, dict):
        return relation, None
    if _yn(comparison.get("mismo_tipo")) == "no" or _yn(comparison.get("misma_funcion")) == "no":
        return "DIFFERENT", "comparación: otro tipo o función"
    flags = [k for k in ("mismo_modelo", "misma_capacidad") if _yn(comparison.get(k)) == "no"]
    if _yn(comparison.get("combo_vs_suelto")) == "si":
        flags.append("combo_vs_suelto")
    if flags:
        return "DIFFERENT_MODEL", "comparación: " + ", ".join(flags)
    return relation, None


def consistency_guard_light(relation: str, comparison: Any) -> tuple[str, str | None]:
    """Regla ligera (pj-v2): solo otro tipo u otra función contradicen un SAME/VARIANT."""
    if relation not in SAME_RELATIONS or not isinstance(comparison, dict):
        return relation, None
    if _yn(comparison.get("mismo_tipo")) == "no" or _yn(comparison.get("misma_funcion")) == "no":
        return "DIFFERENT", "comparación: otro tipo o función"
    return relation, None


def _decide(data: Any, comparison: Any, version: str | None = None) -> dict:
    """interpret_decision + regla de coherencia (completa en pj-v1, ligera en pj-v2).

    pj-v2 además exige un conflicto concreto para DIFFERENT_MODEL/DIFFERENT: sin
    él, la relación pasa a UNSURE (confianza ≤ 0.5).
    """
    dec = interpret_decision(data)
    dec["relation_raw"] = dec["relation"] if dec["json_ok"] else None
    dec["guard"] = None
    dec["conflict"] = ""
    if not dec["json_ok"]:
        return dec
    if is_v2(version):
        conflict = _first_key(data, ("conflicto", "conflict")) if isinstance(data, dict) else None
        dec["conflict"] = str(conflict).strip() if has_concrete_conflict(conflict) else ""
        if dec["relation"] in ("DIFFERENT_MODEL", "DIFFERENT") and not dec["conflict"]:
            dec["relation"], dec["guard"] = "UNSURE", "sin conflicto concreto → UNSURE"
            dec["confidence"] = min(dec["confidence"], 0.5)
            return dec
        if GUARD_ENABLED:
            new_rel, why = consistency_guard_light(dec["relation"], comparison)
            if why:
                dec["relation"], dec["guard"] = new_rel, why
                dec["confidence"] = min(dec["confidence"], GUARD_MAX_CONFIDENCE)
        return dec
    if GUARD_ENABLED:
        new_rel, why = consistency_guard(dec["relation"], comparison)
        if why:
            dec["relation"], dec["guard"] = new_rel, why
            dec["confidence"] = min(dec["confidence"], GUARD_MAX_CONFIDENCE)
    return dec


# =========================================================================== #
# Imágenes
# =========================================================================== #
class ImageUnavailable(RuntimeError):
    """No se pudo obtener o decodificar la imagen de una publicación."""


def prepare_image(data: bytes, max_side: int = IMAGE_MAX_SIDE, quality: int = 85) -> bytes:
    """Bytes de imagen cualquiera → JPEG RGB con lado mayor ≤ max_side."""
    from PIL import Image, ImageOps

    try:
        im = Image.open(io.BytesIO(data))
        im.load()
    except Exception as exc:  # noqa: BLE001 - PIL lanza varios tipos
        raise ImageUnavailable(f"imagen ilegible: {exc}") from exc
    try:
        im = ImageOps.exif_transpose(im)
    except Exception:  # noqa: BLE001
        pass
    if im.mode in ("RGBA", "LA", "P", "PA"):
        im = im.convert("RGBA")
        bg = Image.new("RGB", im.size, (255, 255, 255))
        bg.paste(im, mask=im.split()[-1])
        im = bg
    else:
        im = im.convert("RGB")
    im.thumbnail((max_side, max_side), Image.Resampling.LANCZOS)
    out = io.BytesIO()
    im.save(out, "JPEG", quality=quality, optimize=True)
    return out.getvalue()


def download_image(url: str, timeout: float = 20.0, retries: int = 2) -> bytes:
    """Baja ``url`` probando sus formas en orden (``image_url_candidates``: la guardada tal cual y la clave S3
    codificada entera, H-220; dominio de relleno → ``IMAGE_CDN_BASE``, H-216). Un 4xx pasa a la siguiente forma."""
    last = ""
    for fetch_url in image_url_candidates(url) or [url]:
        for attempt in range(retries + 1):
            if attempt:
                time.sleep(1.0 * attempt)
            try:
                resp = requests.get(fetch_url, timeout=timeout, headers={"User-Agent": "mse-pair-judge/1.0"})
            except requests.RequestException as exc:
                last = f"{type(exc).__name__}: {exc}"
                continue
            if resp.status_code == 200 and resp.content:
                return resp.content
            last = f"HTTP {resp.status_code}"
            if resp.status_code < 500 and resp.status_code != 429:
                break
        if not last.startswith("HTTP 4") or last == "HTTP 429":
            break  # red o 5xx: otra forma de la misma URL no lo arregla
    raise ImageUnavailable(f"descarga fallida {url}: {last}")


def _disk_cache_path(url: str) -> Path | None:
    base = os.getenv("JUDGE_IMAGE_CACHE_DIR", "").strip()
    if not base:
        return None
    return Path(base) / (hashlib.sha1(url.encode("utf-8")).hexdigest() + f"_{IMAGE_MAX_SIDE}.jpg")


@lru_cache(maxsize=256)
def load_image(url: str) -> bytes:
    """Descarga + reescala (JPEG ≤512 px). Memoriza éxitos (nunca fallos); caché en disco opcional."""
    if not url:
        raise ImageUnavailable("sin URL de imagen")
    path = _disk_cache_path(url)
    if path is not None and path.exists():
        return path.read_bytes()
    data = prepare_image(download_image(url))
    if path is not None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    return data


# =========================================================================== #
# Caché en BD
# =========================================================================== #
def _input_hash(*parts: Any) -> str:
    """Hash anterior a la migración 0022 (system + prompt + URLs): solo sirve para verificar filas viejas."""
    h = hashlib.sha1()
    for p in parts:
        h.update(str(p).encode("utf-8"))
        h.update(b"\x1f")
    return h.hexdigest()


#: Versión de la definición de ``pair_judgments.input_hash`` (D-171). Cambiarla invalida la caché.
INPUT_HASH_VERSION = "ih2"


def judge_input_hash(a: ListingView, b: ListingView, prompt_version: str, mode: str, model: str) -> str:
    """SHA-1 de lo que el juez ve de un par: las dos ``ListingView`` (en orden de pid) + versión + modo + modelo.

    Es lo que ``_cache_get`` y el clusterizador comparan antes de reutilizar un veredicto (H-193):
    si cambia el título, la descripción, el precio, las variaciones, las medidas o la imagen de
    cualquiera de los dos listados, el veredicto guardado ya no vale. No depende de la plantilla
    del prompt (esa la fija ``prompt_version``) ni de las señales de ``candidate_pairs``.
    """
    first, second = (a, b) if a.product_id <= b.product_id else (b, a)
    payload = json.dumps(
        {"h": INPUT_HASH_VERSION, "a": asdict(first), "b": asdict(second), "prompt_version": prompt_version,
         "mode": mode, "model": model},
        sort_keys=True, ensure_ascii=False, default=str, separators=(",", ":"),
    )
    return hashlib.sha1(payload.encode("utf-8")).hexdigest()


def _legacy_input_hashes(mode: str, prompt_version: str, first: ListingView, second: ListingView,
                         signals: dict | None) -> set[str]:
    """Los hashes que el código anterior a 0022 habría guardado para estos listados (ambas orientaciones en lista)."""
    if mode == MODE_LISTWISE:
        return {_input_hash(LISTWISE_SYSTEM, first.to_prompt(), second.to_prompt()),
                _input_hash(LISTWISE_SYSTEM, second.to_prompt(), first.to_prompt())}
    vision = mode == "vision"
    if is_v2(prompt_version):
        system, prompt = build_pair_prompt_v2(first, second, signals or {}, vision=vision)
    else:
        system, prompt = build_pair_prompt(first, second, vision=vision)
    return {_input_hash(system, prompt, first.image_url if vision else "", second.image_url if vision else "")}


def backfill_input_hashes(judgment_model=None, product_model=None, *, dry_run: bool = False) -> dict:
    """Reescribe ``pair_judgments.input_hash`` con la definición ``ih2`` (migración 0022, D-171).

    Una fila recibe el hash nuevo solo si su hash viejo se reproduce con los productos **actuales**
    (el listado no cambió desde el juicio; para pj-v2 con las señales guardadas en
    ``evidence.senales``). Si no se reproduce (el producto cambió, falta, el hash estaba vacío o la
    plantilla del prompt cambió), queda NULL y el par se vuelve a juzgar la próxima vez. Idempotente:
    una fila que ya tiene el hash ``ih2`` correcto no se toca. ``judgment_model``/``product_model``
    permiten pasar los modelos históricos desde una migración.
    """
    if judgment_model is None or product_model is None:
        from saturation_engine.models import PairJudgment, Product

        judgment_model = judgment_model or PairJudgment
        product_model = product_model or Product
    rows = list(judgment_model.objects.order_by("id").values(
        "id", "pid_a", "pid_b", "mode", "model", "prompt_version", "evidence", "input_hash"))
    pids = {int(r["pid_a"]) for r in rows} | {int(r["pid_b"]) for r in rows}
    views = {pid: ListingView.from_product(p) for pid, p in product_model.objects.in_bulk(list(pids)).items()}
    stats = {"rows": len(rows), "verified": 0, "already_current": 0, "unverified": 0, "product_missing": 0,
             "updated": 0}
    updates: list[tuple[int, str | None]] = []
    for r in rows:
        va, vb = views.get(int(r["pid_a"])), views.get(int(r["pid_b"]))
        old = r["input_hash"] or None
        if va is None or vb is None:
            stats["product_missing"] += 1
            stats["unverified"] += 1
            new = None
        else:
            current = judge_input_hash(va, vb, r["prompt_version"], r["mode"], r["model"])
            ev = r["evidence"] if isinstance(r["evidence"], dict) else {}
            if old == current:
                stats["already_current"] += 1
                new = current
            elif old and old in _legacy_input_hashes(r["mode"], r["prompt_version"], va, vb, ev.get("senales")):
                stats["verified"] += 1
                new = current
            else:
                stats["unverified"] += 1
                new = None
        if new != r["input_hash"]:
            updates.append((r["id"], new))
    stats["updated"] = len(updates)
    if not dry_run:
        for pk, new in updates:
            judgment_model.objects.filter(pk=pk).update(input_hash=new)
    return stats


def _cache_get(pid_a: int, pid_b: int, mode: str, model: str, version: str, ihash: str) -> Verdict | None:
    from django.db import DatabaseError

    from saturation_engine.models import PairJudgment

    try:
        row = PairJudgment.objects.filter(
            pid_a=pid_a, pid_b=pid_b, mode=mode, model=model, prompt_version=version
        ).first()
    except DatabaseError as exc:
        log.warning("pair_judgments no disponible (¿migración 0005 sin aplicar?): %s", exc)
        return None
    # sin hash (NULL: procedencia desconocida) o con otro hash = obsoleto: se vuelve a juzgar (H-193)
    if row is None or not row.input_hash or row.input_hash != ihash:
        return None
    ev = row.evidence or {}
    return Verdict(
        same_product=row.same_product, confidence=row.confidence, relation=row.relation,
        reasoning=row.reasoning, attributes_a=row.attributes_a or {}, attributes_b=row.attributes_b or {},
        model=row.model, latency_s=row.latency_s or 0.0, mode=row.mode, prompt_version=row.prompt_version,
        json_ok=True, cached=True, matches=list(ev.get("coincidencias") or []),
        conflicts=list(ev.get("conflictos") or []), pid_a=row.pid_a, pid_b=row.pid_b,
        output_tokens=row.output_tokens, relation_raw=ev.get("relacion_modelo") or row.relation,
        guard=ev.get("regla"), comparison=ev.get("comparacion") or {},
        conflict=ev.get("conflicto") or "", signals=ev.get("senales") or {},
    )


def _cache_put(v: Verdict, ihash: str) -> None:
    """Guarda un veredicto ya orientado canónicamente (pid_a < pid_b)."""
    from django.db import DatabaseError
    from django.utils import timezone

    from saturation_engine.models import PairJudgment

    if not v.json_ok or v.pid_a is None or v.pid_b is None or v.pid_a >= v.pid_b:
        return
    try:
        PairJudgment.objects.update_or_create(
            pid_a=v.pid_a, pid_b=v.pid_b, mode=v.mode, model=v.model, prompt_version=v.prompt_version,
            defaults={
                "same_product": v.same_product, "confidence": v.confidence, "relation": v.relation,
                "reasoning": v.reasoning, "attributes_a": v.attributes_a, "attributes_b": v.attributes_b,
                "evidence": {
                    "coincidencias": v.matches, "conflictos": v.conflicts, "comparacion": v.comparison,
                    "relacion_modelo": v.relation_raw, "regla": v.guard,
                    "conflicto": v.conflict, "senales": v.signals,
                },
                "latency_s": v.latency_s, "output_tokens": v.output_tokens, "input_hash": ihash,
                # un re-juicio sobrescribe la fila: su fecha es la del juicio nuevo (H-139, «created_at viejo»)
                "created_at": timezone.now(),
            },
        )
    except DatabaseError as exc:
        log.warning("No se pudo guardar el veredicto en pair_judgments: %s", exc)


def _flip(v: Verdict) -> Verdict:
    return replace(v, attributes_a=v.attributes_b, attributes_b=v.attributes_a, pid_a=v.pid_b, pid_b=v.pid_a)


# =========================================================================== #
# API pública
# =========================================================================== #
def judge_pair(
    a: Any,
    b: Any,
    mode: str = "text",
    model: str | None = None,
    *,
    use_cache: bool = True,
    llm: LLMCallable | None = None,
    image_loader: Callable[[str], bytes] | None = None,
    num_predict: int = 700,
    timeout: float = 180.0,
    num_ctx: int | None = None,
    prompt_version: str | None = None,
    signals: dict | None = None,
) -> Verdict:
    """¿`a` y `b` son el mismo producto físico? (`a`/`b`: ListingView, Product o product_id).

    `prompt_version` (por defecto `PROMPT_VERSION` / `JUDGE_PROMPT_VERSION`): "pj-v1" o "pj-v2".
    En pj-v2, si no se pasan `signals`, se calculan con `pair_signals` (coseno visual, pHash, Jaccard).

    El prompt siempre presenta primero el pid menor (caché y resultado estables
    ante el orden); el Verdict devuelto está orientado como lo pidió el llamador.
    """
    if mode not in MODES:
        raise ValueError(f"mode debe ser uno de {MODES}, no {mode!r}")
    va, vb = as_listing(a), as_listing(b)
    if va.product_id == vb.product_id:
        raise ValueError("a y b son la misma publicación")
    model = model or (DEFAULT_VISION_MODEL if mode == "vision" else DEFAULT_TEXT_MODEL)
    version = prompt_version or PROMPT_VERSION
    swapped = va.product_id > vb.product_id
    first, second = (vb, va) if swapped else (va, vb)
    vision = mode == "vision"
    v2 = is_v2(version)
    if v2:
        if signals is None:
            signals = pair_signals(first, second)
        elif "title_jaccard" not in signals:
            signals = {**signals, "title_jaccard": title_jaccard(first.title, second.title)}
        system, prompt = build_pair_prompt_v2(first, second, signals, vision=vision)
    else:
        signals = {}
        system, prompt = build_pair_prompt(first, second, vision=vision)
    ihash = judge_input_hash(first, second, version, mode, model)

    if use_cache:
        hit = _cache_get(first.product_id, second.product_id, mode, model, version, ihash)
        if hit is not None:
            return _flip(hit) if swapped else hit

    def _fail(error: str, latency: float = 0.0, raw: str = "") -> Verdict:
        v = Verdict(
            same_product=False, confidence=0.0, relation="UNSURE", reasoning="", attributes_a={},
            attributes_b={}, model=model, latency_s=latency, mode=mode, prompt_version=version,
            json_ok=False, error=error, pid_a=first.product_id, pid_b=second.product_id, raw=raw,
        )
        return _flip(v) if swapped else v

    images = None
    if vision:
        loader = image_loader or load_image
        try:
            images = [loader(first.image_url or ""), loader(second.image_url or "")]
        except ImageUnavailable as exc:
            return _fail(f"imagen_no_disponible: {exc}")

    call = llm or ollama_llm.chat_json
    t0 = time.perf_counter()
    res = call(
        model, prompt, images=images, schema=PAIR_SCHEMA_V2 if v2 else PAIR_SCHEMA, system=system,
        temperature=0, num_predict=num_predict, timeout=timeout, think=False,
        num_ctx=num_ctx or DEFAULT_NUM_CTX,
    )
    latency = time.perf_counter() - t0
    data = res.data if res.data is not None else ollama_llm.parse_json_object(res.raw)
    data = data if isinstance(data, dict) else None
    comparison = _clean_attrs(_first_key(data, ("comparacion", "comparación", "comparison"))) if data else {}
    dec = _decide(data, comparison, version)
    if dec["error"] and res.done_reason == "length":
        dec["error"] += " (salida truncada por num_predict)"
    data = data or {}
    v = Verdict(
        same_product=dec["relation"] in SAME_RELATIONS,
        confidence=dec["confidence"],
        relation=dec["relation"],
        reasoning=dec["reasoning"],
        attributes_a=_clean_attrs(_first_key(data, ("atributos_a", "attributes_a"))),
        attributes_b=_clean_attrs(_first_key(data, ("atributos_b", "attributes_b"))),
        model=model,
        latency_s=latency,
        mode=mode,
        prompt_version=version,
        json_ok=dec["json_ok"],
        error=dec["error"],
        matches=_as_str_list(_first_key(data, ("coincidencias", "matches"))),
        conflicts=_as_str_list(_first_key(data, ("conflictos", "conflicts"))),
        pid_a=first.product_id,
        pid_b=second.product_id,
        output_tokens=res.output_tokens,
        prompt_tokens=res.prompt_tokens,
        compute_s=getattr(res, "compute_s", None),
        load_s=getattr(res, "load_s", None),
        relation_raw=dec["relation_raw"],
        guard=dec["guard"],
        comparison=comparison,
        conflict=dec.get("conflict", ""),
        signals=dict(signals or {}),
        raw=res.raw,
    )
    if use_cache and v.json_ok:
        _cache_put(v, ihash)
    return _flip(v) if swapped else v


def _entries_by_candidate(entries: Any, k: int) -> dict[int, dict]:
    """``{1-based candidate position: entry}`` of a listwise answer.

    The model-typed ``n`` is trusted only when it is a unique 1..k numbering
    (entries may be missing: those candidates get ``falta_candidata``). A
    0-based numbering (0..k-1) is shifted; duplicated, out-of-range or
    non-numeric ``n`` fall back to the entry position, which the grammar fixes
    (``minItems = maxItems = k``, in order). Before this, ``n = 0..k-1`` moved
    every verdict onto the next candidate without any error (review H-121).
    """
    if not isinstance(entries, list):
        return {}
    items = [(pos, e) for pos, e in enumerate(entries, 1) if isinstance(e, dict)]
    ns: list[int] = []
    for _, e in items:
        n = e.get("n")
        if isinstance(n, bool) or not isinstance(n, (int, float, str)):
            ns = []
            break
        try:
            ns.append(int(n))
        except (TypeError, ValueError):
            ns = []
            break
    if ns and len(set(ns)) == len(ns):
        if all(1 <= n <= k for n in ns):
            return {n: e for n, (_, e) in zip(ns, items)}
        if all(0 <= n < k for n in ns):
            return {n + 1: e for n, (_, e) in zip(ns, items)}
    return {pos: e for pos, e in items if pos <= k}


def judge_listwise(
    target: Any,
    candidates: Iterable[Any],
    model: str | None = None,
    *,
    use_cache: bool = True,
    llm: LLMCallable | None = None,
    max_per_prompt: int = MAX_LISTWISE,
    num_predict: int | None = None,
    timeout: float = 300.0,
    num_ctx: int | None = None,
) -> list[Verdict]:
    """¿Qué candidatas son el mismo producto que `target`? Un prompt por cada ≤8 candidatas.

    Devuelve un Verdict por candidata (en el orden recibido, sin el propio
    objetivo ni duplicados) con pid_a = objetivo y pid_b = candidata. La
    latencia de cada Verdict es la de su prompt dividida entre sus candidatas.
    El orden importa (sesgo de posición): pásalas ordenadas por similitud.
    """
    t = as_listing(target)
    cands: list[ListingView] = []
    seen = {t.product_id}
    for c in candidates:
        cv = as_listing(c)
        if cv.product_id in seen:
            continue
        seen.add(cv.product_id)
        cands.append(cv)
    model = model or DEFAULT_TEXT_MODEL
    version = LISTWISE_PROMPT_VERSION
    results: dict[int, Verdict] = {}
    hashes: dict[int, str] = {}
    pending: list[ListingView] = []
    for c in cands:
        hashes[c.product_id] = judge_input_hash(t, c, version, MODE_LISTWISE, model)
        if use_cache:
            lo, hi = sorted((t.product_id, c.product_id))
            hit = _cache_get(lo, hi, MODE_LISTWISE, model, version, hashes[c.product_id])
            if hit is not None:
                results[c.product_id] = hit if hit.pid_a == t.product_id else _flip(hit)
                continue
        pending.append(c)

    call = llm or ollama_llm.chat_json
    step = max(1, min(int(max_per_prompt), MAX_LISTWISE))
    for i in range(0, len(pending), step):
        chunk = pending[i : i + step]
        system, prompt = build_listwise_prompt(t, chunk)
        t0 = time.perf_counter()
        res = call(
            model, prompt, images=None, schema=listwise_schema(len(chunk)), system=system,
            temperature=0, num_predict=num_predict or (200 + 130 * len(chunk)), timeout=timeout, think=False,
            num_ctx=num_ctx or DEFAULT_NUM_CTX,
        )
        latency = (time.perf_counter() - t0) / len(chunk)
        data = res.data if res.data is not None else ollama_llm.parse_json_object(res.raw)
        data = data if isinstance(data, dict) else None
        target_attrs = _clean_attrs(_first_key(data, ("atributos_objetivo", "atributos_t"))) if data else {}
        entries = _first_key(data, ("candidatas", "candidatos", "candidates")) if data else None
        by_n = _entries_by_candidate(entries, len(chunk))
        tokens = None
        if res.output_tokens:
            tokens = int(round(res.output_tokens / len(chunk)))
        for n, c in enumerate(chunk, 1):
            entry = by_n.get(n)
            comparison = {k: entry[k] for k in CAND_COMPARISON_KEYS if k in entry} if entry else {}
            if data is None:
                dec = _decide(None, None)
            elif entry is None:
                dec = {"relation": "UNSURE", "confidence": 0.0, "json_ok": False,
                       "error": "falta_candidata", "reasoning": "", "relation_raw": None, "guard": None}
            else:
                dec = _decide(entry, comparison)
            entry = entry or {}
            coinc = _as_str_list(entry.get("coincidencias"))
            difs = _as_str_list(entry.get("diferencias"))
            reasoning = dec["reasoning"] or "; ".join(
                x for x in (
                    ("coincide: " + ", ".join(coinc)) if coinc else "",
                    ("difiere: " + ", ".join(difs)) if difs else "",
                ) if x
            )
            v = Verdict(
                same_product=dec["relation"] in SAME_RELATIONS,
                confidence=dec["confidence"],
                relation=dec["relation"],
                reasoning=reasoning,
                attributes_a=target_attrs,
                attributes_b={k: entry[k] for k in (*CAND_KEYS, "es_combo") if k in entry},
                model=model,
                latency_s=latency,
                mode=MODE_LISTWISE,
                prompt_version=version,
                json_ok=dec["json_ok"],
                error=dec["error"],
                matches=coinc,
                conflicts=difs,
                pid_a=t.product_id,
                pid_b=c.product_id,
                output_tokens=tokens,
                prompt_tokens=res.prompt_tokens,
                compute_s=(res.compute_s / len(chunk)) if getattr(res, "compute_s", None) else None,
                load_s=getattr(res, "load_s", None),
                relation_raw=dec["relation_raw"],
                guard=dec["guard"],
                comparison=comparison,
                raw=res.raw if n == 1 else "",
            )
            if use_cache and v.json_ok:
                _cache_put(v if t.product_id < c.product_id else _flip(v), hashes[c.product_id])
            results[c.product_id] = v
    return [results[c.product_id] for c in cands]
