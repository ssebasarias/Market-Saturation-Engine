"""Orden «éxito» ``exito-v0`` (agente-exito, 2026-10-05; H-665…H-669, D-645…D-649, propuestas).

Estima, para cada clúster de un build, la probabilidad de que el dueño diga «sí, lo vendería» en el «Tinder de
productos» (votos del 2026-09-30 sobre ``docs/evidencia/muestra-votos/muestra-200.json``). Es **informativo y
opcional**: escribe columnas ``exito_*`` de ``winners_v2`` (migración 0036) y la API lo usa solo con
``?orden=exito`` (o ``?ordering=exito``), reordenando dentro de lo que ya pasa los filtros (1–4 proveedores,
compuerta de valor aprobada, sin catálogo ni insumos por defecto). El orden por defecto no cambia.

Los parámetros (``exito_params/<versión>.json``) los escribe ``scripts/analysis/exito_modelo.py`` a partir de los
votos. Dos formas, según pase o no el umbral de D-617 (AUC p5 ≥ 0.65 entre repeticiones y permutación p < 0.05):

- ``"kind": "logit"`` — regresión logística L2 sobre los rasgos de :func:`features` (estandarizados);
- ``"kind": "rules"`` — reglas transparentes: tasa de «sí» del dueño por categoría (suavizada hacia la global) y un
  factor por la banda de vendibilidad ``vend-v1``; ver :func:`score_rules`.

Solo lee columnas que todo el build ya tiene (categoría del clúster, costo, ``sellability_*``, ``type_kind``,
``concept_level``, nivel de saturación, ``brand_suppliers``, vigencia). Sin GPU, sin Ollama, sin embeddings.
Idempotente: cada corrida recalcula todo y reescribe solo ``exito_*`` de las filas del build pedido.
"""

from __future__ import annotations

import json
import math
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path
from typing import Mapping, Sequence

EXITO_VERSION = "exito-v0"
#: ``exito-v0.1`` (agente-invima, H-697, D-677, propuesta): ``exito-v0`` + un factor de razón de odds por la señal INVIMA
#: (``services/winners_v2/invima``, columnas ``invima_*``) solo para Belleza, Salud y Bienestar. Es opt-in
#: (``score_exito --version exito-v0.1``): el valor por defecto sigue siendo ``exito-v0`` y el orden por defecto de la
#: API no cambia. Los factores son un a priori del dueño («venden con menos riesgo, la pauta los rechaza menos»), no se
#: estiman con votos (no hay votos sobre INVIMA).
EXITO_VERSION_INVIMA = "exito-v0.1"
#: ``exito-v1`` (agente-exito, 2026-10-05 tarde; propuesta): reglas ajustadas a una etiqueta graduada (dueño como base,
#: dropshipper como confirmación: 0.75·dueño + 0.25·dropshipper, con su duda = 0.5), el factor INVIMA de
#: ``exito-v0.1`` y un factor a priori por ``concept_level`` (H-675: concepto lleno en Dropi). Es la versión por defecto
#: de ``score_exito`` (``EXITO_DEFAULT``); ``EXITO_VERSION`` sigue nombrando los parámetros de ``exito_modelo.py``.
EXITO_VERSION_V1 = "exito-v1"
EXITO_DEFAULT = EXITO_VERSION_V1
PARAMS_DIR = Path(__file__).resolve().parent.parent / "exito_params"
EXITO_FIELDS = ["exito_score", "exito_version", "exito_breakdown"]
#: Mezcla por categoría de ``?orden=exito`` (D-647, propuesta): la API ordena por ``exito_score / k^MIX_EXP``, con k
#: el puesto del clúster dentro de su grupo de categoría (``exito_breakdown.cat``) en el orden puro. Dentro de una
#: categoría el orden no cambia; entre categorías evita que la de mayor tasa (Bienestar, ≈ 2,400 empates en cv2.9)
#: llene decenas de páginas. 0 = orden puro (``?orden=exito_puro``). No validado con votos: es una regla de
#: presentación.
MIX_EXP = 0.5

# ── categorías: la misma agrupación que la muestra de votos (scripts/analysis/votos_muestra.py, CAT_GROUPS) ─────────
CAT_GROUPS = {
    "belleza": ["belleza", "capilar", "perfumes", "perfumeria", "belleza y cuidado personal", "corporal"],
    "bienestar": ["bienestar", "salud y bienestar", "suplementos", "aceites para masajes"],
    "salud": ["salud", "cuidado personal y salud", "salud y nutricion", "salud y belleza"],
    "hogar": ["hogar", "cocina", "aseo", "navidad", "halloween", "decoracion", "decoracion para el hogar",
              "hogar y accesorios", "higiene y limpieza", "limpieza y aseo", "electrodomesticos", "natural home",
              "textiles"],
    "tecnologia": ["tecnologia", "electronica", "electronicos", "gadgets", "tecnologia (tg)"],
    "herramientas": ["herramientas", "ferreteria y cacharro"],
    "vehiculos": ["vehiculos", "automovil", "accesorios para vehiculos", "automotriz", "motos", "lubricantes"],
    "jugueteria": ["jugueteria", "juguetes", "juguetes para ninos", "juegos", "piñateria", "pinateria"],
    "mascotas": ["mascotas"],
    "bebe": ["bebe", "bebes", "infantil"],
    "deportes": ["deportes", "ropa deportiva", "camping", "pesca", "fitness", "defensa personal"],
    "moda": ["moda", "bisuteria", "ropa", "calzado", "tenis", "gorras", "bolsos", "accesorios", "camisetas",
             "casual", "sandalias", "mocasines", "botines", "moda funcional", "accesorios de moda", "cadenas",
             "zapatos casuales mujer", "billeteras"],
}
CAT_OF = {name: g for g, names in CAT_GROUPS.items() for name in names}
#: Fuera de la muestra de votos (página compartida, votos_muestra.EXCLUDED_CATS): sin votos, toman la tasa global.
ADULT_CATS = frozenset({"sex shop", "cosmetologia erotica", "bienestar sexual"})
CATEGORIES = (*CAT_GROUPS, "otros", "adulto")
#: Costo del proveedor (COP): las bandas de la muestra de votos.
COST_BANDS = (("baja", 0, 25_000), ("media", 25_000, 60_000), ("alta", 60_000, float("inf")))
KINDS = ("hero", "catalog", "insumo", "none")
CONCEPTS = ("low", "mid", "high", "saturated", "unknown")
LEVELS = ("muy_baja", "baja", "media", "alta", "descartable")
BRAND_FLOOR_MEDIA, BRAND_FLOOR_ALTA = 3, 5   # marca-v1 (D-561), como views/v2/builders.py

CAT_LABEL = {"belleza": "Belleza", "bienestar": "Bienestar", "salud": "Salud", "hogar": "Hogar",
             "tecnologia": "Tecnología", "herramientas": "Herramientas", "vehiculos": "Vehículos",
             "jugueteria": "Juguetería", "mascotas": "Mascotas", "bebe": "Bebé", "deportes": "Deportes",
             "moda": "Moda", "otros": "otras categorías", "adulto": "Adulto"}


def fold(s: str | None) -> str:
    s = unicodedata.normalize("NFKD", (s or "").strip().lower())
    return "".join(ch for ch in s if not unicodedata.combining(ch))


def category_group(cat: str | None) -> str:
    """Grupo de la muestra de votos para una categoría de Dropi (``otros`` = el resto o sin categoría; ``adulto`` =
    las categorías que la muestra excluyó)."""
    f = fold(cat)
    if f in ADULT_CATS:
        return "adulto"
    return CAT_OF.get(f, "otros")


def cost_band(cost: float | None) -> str | None:
    if cost is None or cost <= 0:
        return None
    for name, lo, hi in COST_BANDS:
        if lo <= cost < hi:
            return name
    return COST_BANDS[-1][0]


def saturation_level(gate_passed, sat_view_m, brand_suppliers) -> str:
    """El nivel de la vista «todos» (``views/v2/builders.saturation_level``: sat-v1 + piso de marca)."""
    if gate_passed:
        lvl = ("muy_baja" if sat_view_m == 1 else "baja" if sat_view_m == 2
               else "media" if sat_view_m in (3, 4) else "alta")
    else:
        lvl = "descartable"
    if gate_passed and brand_suppliers is not None:
        floor = ("alta" if brand_suppliers >= BRAND_FLOOR_ALTA
                 else "media" if brand_suppliers >= BRAND_FLOOR_MEDIA else None)
        if floor and LEVELS.index(floor) > LEVELS.index(lvl):
            lvl = floor
    return lvl


def _f(v) -> float:
    return 0.0 if v is None else float(v)


def features(row: Mapping) -> dict[str, float]:
    """Rasgos de un clúster (fila de :data:`INPUT_SQL` o dict equivalente). Todos existen en todo el build.

    Claves de ``row``: ``category_primary``, ``cost``, ``sellability_score`` (0–100), ``sellability_stock``,
    ``sellability_private``, ``sellability_price``, ``sellability_category``, ``type_kind``, ``concept_level``,
    ``gate_passed``, ``sat_view_m``, ``brand_suppliers``, ``vigencia``."""
    out: dict[str, float] = {}
    cat = category_group(row.get("category_primary"))
    for c in CATEGORIES:
        out[f"cat_{c}"] = 1.0 if c == cat else 0.0
    band = cost_band(row.get("cost"))
    for name, _, _ in COST_BANDS:
        out[f"cost_{name}"] = 1.0 if band == name else 0.0
    out["sell_score"] = _f(row.get("sellability_score")) / 100.0
    for k in ("stock", "private", "price", "category"):
        out[f"sell_{k}"] = _f(row.get(f"sellability_{k}"))
    kind = row.get("type_kind") or "none"
    for k in KINDS:
        out[f"kind_{k}"] = 1.0 if kind == k else 0.0
    conc = row.get("concept_level") or "unknown"
    for k in CONCEPTS:
        out[f"concept_{k}"] = 1.0 if conc == k else 0.0
    lvl = saturation_level(row.get("gate_passed"), row.get("sat_view_m"), row.get("brand_suppliers"))
    for k in LEVELS:
        out[f"level_{k}"] = 1.0 if lvl == k else 0.0
    out["brand_log"] = math.log1p(max(0.0, _f(row.get("brand_suppliers"))))
    out["vista"] = 1.0 if row.get("vigencia") == "vista" else 0.0
    return out


FEATURE_NAMES: tuple[str, ...] = tuple(features({}).keys())


def load_params(version: str = EXITO_VERSION) -> dict:
    with open(PARAMS_DIR / f"{version}.json", encoding="utf-8") as fh:
        return json.load(fh)


def sell_band(score: float | None, edges: Sequence[float]) -> int:
    """Índice de banda de ``sellability_score`` (0 = sin medir o < primer corte)."""
    if score is None:
        return 0
    i = 0
    for e in edges:
        if score >= e:
            i += 1
    return i


# ── puntuación ───────────────────────────────────────────────────────────────────────────────────────────────────
def score_logit(feats: Mapping[str, float], params: Mapping) -> tuple[float, list[tuple[str, float]]]:
    """P(sí) del modelo logístico y la contribución (log-odds) de cada rasgo activo, de mayor a menor |valor|."""
    names, mean, scale, coef = params["features"], params["mean"], params["scale"], params["coef"]
    z = float(params["intercept"])
    contrib = []
    for n, mu, sd, b in zip(names, mean, scale, coef):
        c = b * ((feats.get(n, 0.0) - mu) / (sd or 1.0))
        z += c
        if feats.get(n, 0.0) != 0.0 or abs(c) > 1e-9:
            contrib.append((n, c))
    contrib.sort(key=lambda t: -abs(t[1]))
    return 1.0 / (1.0 + math.exp(-z)), contrib


def score_rules(row: Mapping, params: Mapping) -> tuple[float, dict]:
    """Reglas transparentes: odds(sí | categoría) × factor de la banda de vendibilidad × factor del tipo.

    ``params``: ``cat_rate`` (tasa suavizada por categoría), ``global_rate``, ``sell_edges`` (cortes de
    ``sellability_score``) y ``sell_factor`` (razón de odds por banda, suavizada), ``kind_factor`` (idem por
    ``type_kind``). Devuelve la probabilidad combinada y sus partes."""
    cat = category_group(row.get("category_primary"))
    voted = cat in params["cat_rate"] and int((params.get("counts", {}).get("cat", {}).get(cat) or [0, 1])[1]) > 0
    base = float(params["cat_rate"][cat]) if voted else float(params["global_rate"])
    band = sell_band(row.get("sellability_score"), params["sell_edges"])
    sf = float(params["sell_factor"][band])
    kind = row.get("type_kind") or "none"
    kf = float(params.get("kind_factor", {}).get(kind, 1.0))
    odds = base / max(1e-9, 1.0 - base) * sf * kf
    parts = {"cat": cat, "cat_rate": round(base, 4), "cat_votada": voted, "sell_band": band, "sell_factor": round(sf, 3),
             "type_kind": kind, "kind_factor": round(kf, 3)}
    if params.get("invima_factor"):   # exito-v0.1: factor INVIMA solo en las categorías de la lista
        from saturation_engine.services.winners_v2.invima import level_of

        lvl = level_of(row.get("invima_declared"), row.get("invima_verified"))
        invf = float(params["invima_factor"].get(lvl, 1.0)) if lvl and cat in params.get("invima_cats", ()) else 1.0
        odds *= invf
        parts.update({"invima": lvl if invf != 1.0 else None, "invima_factor": round(invf, 3)})
    if params.get("concept_factor"):   # exito-v1: a priori por la competencia del concepto (H-675)
        clvl = "mid" if row.get("concept_use_mismatch") else (row.get("concept_level") or "unknown")
        cf = float(params["concept_factor"].get(clvl, 1.0))
        odds *= cf
        parts.update({"concept_level": clvl, "concept_factor": round(cf, 3)})
    p = odds / (1.0 + odds)
    return p, parts


CONCEPT_TEXT = {"low": "con pocos proveedores", "mid": "con 4–6 proveedores", "high": "concurrido (7–12)",
                "saturated": "lleno (> 12 proveedores)"}

_FEATURE_TEXT = {
    "sell_score": "vendibilidad vend-v1", "sell_stock": "rotación de stock", "sell_private": "inventario privado",
    "sell_price": "costo en la banda de la pauta", "sell_category": "afinidad de la categoría con el dropshipping",
    "brand_log": "proveedores con la misma marca", "vista": "visto en el censo",
}


def _feature_text(name: str) -> str:
    if name in _FEATURE_TEXT:
        return _FEATURE_TEXT[name]
    pre, _, val = name.partition("_")
    if pre == "cat":
        return f"categoría {CAT_LABEL.get(val, val)}"
    if pre == "cost":
        return f"costo {val}"
    if pre == "kind":
        return {"hero": "producto héroe", "catalog": "tipo de catálogo", "insumo": "insumo o repuesto",
                "none": "tipo sin medir"}.get(val, val)
    if pre == "concept":
        return f"concepto {val}"
    if pre == "level":
        return f"saturación {name[6:]}"
    return name


def explain(row: Mapping, p: float, parts, params: Mapping) -> str:
    """Comentario corto («por qué está aquí») para la tarjeta y la evidencia."""
    if params["kind"] == "rules":
        cat = CAT_LABEL.get(parts["cat"], parts["cat"])
        if parts.get("cat_votada", True):
            txt = f"{cat}: {params.get('rate_text', 'el dueño dijo sí al')} {parts['cat_rate']:.0%} (suavizado)"
        else:
            txt = f"{cat}: sin votos en la categoría, tasa global {parts['cat_rate']:.0%}"
        if parts["sell_factor"] > 1.05:
            txt += f"; vendibilidad alta (×{parts['sell_factor']:.2f})"
        elif parts["sell_factor"] < 0.95:
            txt += f"; vendibilidad baja (×{parts['sell_factor']:.2f})"
        if parts["kind_factor"] < 0.95:
            txt += f"; {_feature_text('kind_' + parts['type_kind'])} (×{parts['kind_factor']:.2f})"
        if parts.get("concept_factor", 1.0) < 0.95:
            txt += f"; concepto {CONCEPT_TEXT.get(parts['concept_level'], parts['concept_level'])} "                    f"(×{parts['concept_factor']:.2f})"
        elif parts.get("concept_factor", 1.0) > 1.05:
            txt += f"; concepto con pocos proveedores (×{parts['concept_factor']:.2f})"
        if parts.get("invima"):
            txt += f"; INVIMA {parts['invima']} (×{parts['invima_factor']:.2f})"
        return txt
    pos = [(_feature_text(n), c) for n, c in parts if c > 0][:3]
    neg = [(_feature_text(n), c) for n, c in parts if c < 0][:2]
    txt = "a favor: " + ", ".join(t for t, _ in pos) if pos else "sin rasgos a favor"
    if neg:
        txt += "; en contra: " + ", ".join(t for t, _ in neg)
    return txt


@dataclass
class ExitoRow:
    cluster_id: int
    score: float          # 0–100 = 100·P(sí del dueño)
    breakdown: dict = field(default_factory=dict)


def score_row(row: Mapping, params: Mapping) -> ExitoRow:
    if params["kind"] == "logit":
        p, contrib = score_logit(features(row), params)
        bd = {"kind": "logit", "p": round(p, 4), "cat": category_group(row.get("category_primary")),
              "top": [[n, round(c, 3)] for n, c in contrib[:6]],
              "por_que": explain(row, p, contrib, params)}
    else:
        p, parts = score_rules(row, params)
        bd = {"kind": "rules", "p": round(p, 4), **parts, "por_que": explain(row, p, parts, params)}
    return ExitoRow(cluster_id=int(row["cluster_id"]), score=round(100.0 * p, 2), breakdown=bd)


# ── BD ───────────────────────────────────────────────────────────────────────────────────────────────────────────
INPUT_SQL = """
SELECT w.cluster_id, c.category_primary, COALESCE(w.value_sale_price, c.price_median::float8) AS cost,
       w.sellability_score, w.sellability_stock, w.sellability_private, w.sellability_price, w.sellability_category,
       w.type_kind, w.concept_level, COALESCE((w.concept_breakdown->>'use_mismatch')::boolean, false)
       AS concept_use_mismatch, w.gate_passed, w.sat_view_m, w.brand_suppliers, w.vigencia
FROM winners_v2 w JOIN clusters_v2 c ON c.cluster_id = w.cluster_id
WHERE w.build_version = %s
"""


#: ``exito-v0.1``: las mismas columnas más la señal INVIMA (migración 0037); ``exito-v0`` no las pide.
INPUT_SQL_INVIMA = INPUT_SQL.replace(
    "w.vigencia", "w.vigencia, w.invima_declared, w.invima_verified")


def load_inputs(build: str, *, invima: bool = False) -> list[dict]:
    from django.db import connection

    with connection.cursor() as cur:
        cur.execute(INPUT_SQL_INVIMA if invima else INPUT_SQL, [build])
        cols = [d[0] for d in cur.description]
        return [dict(zip(cols, r)) for r in cur.fetchall()]


def compute(build: str, params: Mapping) -> list[ExitoRow]:
    return [score_row(r, params) for r in load_inputs(build, invima=bool(params.get("invima_factor")))]


_UPDATE_SQL = """
UPDATE winners_v2 w
SET exito_score = v.score, exito_version = %s, exito_breakdown = v.bd::jsonb
FROM UNNEST(%s::bigint[], %s::float8[], %s::text[]) AS v(cluster_id, score, bd)
WHERE w.cluster_id = v.cluster_id AND w.build_version = %s
"""


def persist(build: str, rows: Sequence[ExitoRow], *, version: str = EXITO_VERSION, batch_size: int = 5000,
            progress=None) -> int:
    """Un ``UPDATE`` por lote; solo las columnas ``exito_*`` de las filas del build."""
    from django.db import connection, transaction

    say = progress or (lambda m: None)
    written = 0
    with connection.cursor() as cur:
        for start in range(0, len(rows), batch_size):
            b = rows[start:start + batch_size]
            with transaction.atomic():
                cur.execute(_UPDATE_SQL, [version, [r.cluster_id for r in b], [r.score for r in b],
                                          [json.dumps(r.breakdown, ensure_ascii=False) for r in b], build])
                written += cur.rowcount
            say(f"escritas {min(start + batch_size, len(rows)):,}/{len(rows):,}")
    return written


def clear(build: str) -> int:
    from saturation_engine.models import WinnerV2

    return WinnerV2.objects.filter(build_version=build).exclude(exito_version=None).update(
        **{f: None for f in EXITO_FIELDS})
