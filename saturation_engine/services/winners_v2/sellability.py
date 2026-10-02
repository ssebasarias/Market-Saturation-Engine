"""Vendibilidad ``vend-v1`` de los clústeres de un build (agente-senales; H-630…H-634, D-610…D-614, propuestas).

MSE ya encuentra productos con pocos proveedores; esta capa mide si el producto **se vende en dropshipping**, con
señales sacadas de Dropi. Medición y justificación: ``docs/evidencia/2026-09-30-senales-vendibilidad.md``. Solo
calcula columnas ``sellability_*`` de ``winners_v2`` (migración 0034); **no** cambia el orden ni los filtros de la
API (la integración la decide el orquestador cuando haya votos humanos).

Señales implementadas (las que la medición dio por confiables), cada una en 0–1:

1. ``sellability_stock`` — rotación de stock entre pasadas del scraper. Por producto, pares de observaciones
   consecutivas de los JSONL archivados (``raw_data/processed``) separadas ≥ ``MIN_GAP_H`` horas; baja = unidades
   vendidas (o corregidas a la baja), sin pares con stock de relleno ni caídas a 0 desde > 20 (retirada o pausa).
   Por clúster, Σ bajas de sus listados vendibles activos → ``min(1, log10(1 + u) / 2)`` (100 u → 1). NULL si ningún
   listado tiene dos observaciones medibles.
2. ``sellability_private`` — inventario privado de dropshippers (H-414): rotación Σ max(last_quantity_separed −
   stock, 0) de usuarios distintos del proveedor → ``min(1, log10(1 + rot) / 3)`` (1,000 u → 1), con piso
   ``PRIVATE_USER_FLOOR`` si hay algún usuario. Reutiliza ``ranking.load_demand_features`` (misma fórmula).
3. ``sellability_price`` — banda de costo que paga la pauta contraentrega (costo 15,000–60,000 COP → 1; bandas
   vecinas menos). Costo = ``value_sale_price`` (sat-v1) o, si falta, la mediana del precio del proveedor de sus
   listados vendibles. El precio sugerido no se usa (D-472 (a)).
4. ``sellability_category`` — afinidad de la categoría de Dropi con el dropshipping, **medida** (tasa de inventario
   privado y de bajas de stock por categoría frente a la global; ``sellability_params/vend-v1.json``, generado por
   ``docs/evidencia/senales-vendibilidad/afinidad_categoria.py``), por el factor de público B2B de ``tipo-v2``
   (``type_kind = insumo``).

Presentación del proveedor (fotos, video, descripción, insignias) **no** se implementa: el scraper ``deep`` no trae
galería ni descripción, el índice no trae video ni ``image_ia``, y el plan «SUPPLIER PREMIUM» lo tiene el 97.5 % de
los productos. Solo ``dropi_cup`` (título) queda como dato informativo en el desglose, sin peso.

Puntuación combinada (0–100, prior a recalibrar con votos humanos)::

    demanda = 1 − (1 − stock)(1 − privado)            # «o» ruidoso: las dos miden salidas de unidades
    sellability_score = 100 · (0.45·demanda + 0.30·categoría + 0.25·precio)

Una señal de demanda sin medir cuenta como 0 (sin evidencia) y el desglose lo dice. Idempotente: cada corrida
recalcula todo y reescribe solo las columnas ``sellability_*`` de las filas del build pedido.
"""

from __future__ import annotations

import json
import math
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Iterable, Mapping, Sequence

SELLABILITY_VERSION = "vend-v1"
PARAMS_DIR = Path(__file__).resolve().parent.parent / "sellability_params"

#: Pares de observaciones más cercanos que esto no cuentan (repetidos del orden aleatorio dentro de un tramo).
MIN_GAP_H = 6.0
#: Stock de relleno (H-630): ≥ 10,000 u o estos valores exactos; un par con relleno en algún lado no cuenta.
FILLER_MIN = 10_000
FILLER_VALUES = frozenset({999.0, 1000.0, 9999.0})
#: Una caída a 0 desde más de esto es retirada o pausa, no venta (el índice no lista productos sin stock).
DROP_TO_ZERO_FROM = 20

PRIVATE_USER_FLOOR = 0.2
WEIGHTS = {"demand": 0.45, "category": 0.30, "price": 0.25}
#: (costo mínimo, costo máximo, puntaje); el primero que contiene el costo gana. Fuera de todas: ``PRICE_OUTSIDE``.
PRICE_BANDS = ((15_000, 60_000, 1.0), (10_000, 100_000, 0.6), (5_000, 150_000, 0.3))
PRICE_OUTSIDE = 0.1
PRICE_UNKNOWN = 0.5
CATEGORY_UNKNOWN_AFFINITY = 1.0

SELLABILITY_FIELDS = ["sellability_score", "sellability_stock", "sellability_private", "sellability_price",
                      "sellability_category", "sellability_version", "sellability_breakdown"]


def load_params(version: str = SELLABILITY_VERSION) -> dict:
    with open(PARAMS_DIR / f"{version}.json", encoding="utf-8") as fh:
        return json.load(fh)


# ── stock history (señal 1) ──────────────────────────────────────────────────
def item_stock(item: Mapping) -> float | None:
    """Stock total de un ítem del scraper: Σ ``warehouse_product[].stock`` si trae bodegas; si no, Σ
    ``variations[].stock``. Mira ``raw_json`` cuando existe (formato ``deep``). None si no hay ningún número."""
    raw = item.get("raw_json") if isinstance(item.get("raw_json"), Mapping) else item
    wp = raw.get("warehouse_product")
    src = wp if isinstance(wp, list) and wp else raw.get("variations")
    if not isinstance(src, list):
        return None
    vals = []
    for e in src:
        if isinstance(e, Mapping):
            try:
                v = e.get("stock")
                if v is not None:
                    vals.append(float(v))
            except (TypeError, ValueError):
                continue
    return sum(vals) if vals else None


def is_filler(stock: float | None) -> bool:
    return stock is not None and (stock >= FILLER_MIN or stock in FILLER_VALUES)


@dataclass
class StockRotation:
    """Rotación medida de un listado o de un clúster (suma de listados)."""

    pairs: int = 0            # pares válidos (≥ MIN_GAP_H, sin relleno)
    units_down: float = 0.0   # Σ bajas (sin caídas a 0)
    units_up: float = 0.0     # Σ subidas (reposiciones)
    n_down: int = 0
    n_up: int = 0
    hours: float = 0.0        # horas cubiertas por los pares válidos
    listings: int = 0         # listados con ≥ 1 par válido

    def __add__(self, o: "StockRotation") -> "StockRotation":
        return StockRotation(self.pairs + o.pairs, self.units_down + o.units_down, self.units_up + o.units_up,
                             self.n_down + o.n_down, self.n_up + o.n_up, max(self.hours, o.hours),
                             self.listings + o.listings)


def rotation_from_observations(obs: Iterable[tuple[datetime, float | None]]) -> StockRotation:
    """Pure: ``[(hora, stock)]`` de un listado (cualquier orden) → :class:`StockRotation`."""
    seq = sorted((t, s) for t, s in obs if t is not None and s is not None)
    r = StockRotation()
    for (t0, s0), (t1, s1) in zip(seq, seq[1:]):
        gap_h = (t1 - t0).total_seconds() / 3600.0
        if gap_h < MIN_GAP_H or is_filler(s0) or is_filler(s1):
            continue
        r.pairs += 1
        r.hours += gap_h
        d = s1 - s0
        if d < 0 and not (s1 == 0 and s0 > DROP_TO_ZERO_FROM):
            r.units_down += -d
            r.n_down += 1
        elif d > 0:
            r.units_up += d
            r.n_up += 1
    r.listings = 1 if r.pairs else 0
    return r


def _parse_ts(raw) -> datetime | None:
    if not isinstance(raw, str) or not raw:
        return None
    try:
        return datetime.fromisoformat(raw.replace("Z", "+00:00"))
    except ValueError:
        return None


def load_stock_history(history_dir: str | Path, product_ids: Iterable[int] | None = None) -> dict[int, StockRotation]:
    """Rotación por listado desde los JSONL archivados (``raw_data/processed/*.jsonl[.gz]``), en streaming (una línea
    a la vez; solo guarda ``(hora, stock)`` de los ``product_ids`` pedidos). Hora = ``capture_timestamp`` del ítem."""
    from saturation_engine.services.embedding_freshness import iter_records

    wanted = None if product_ids is None else {int(p) for p in product_ids}
    obs: dict[int, list[tuple[datetime, float | None]]] = {}
    for path in sorted(Path(history_dir).glob("*.jsonl*")):
        for rec in iter_records(path):
            if not isinstance(rec, Mapping):
                continue
            try:
                pid = int(rec.get("id"))
            except (TypeError, ValueError):
                continue
            if wanted is not None and pid not in wanted:
                continue
            ts = _parse_ts(rec.get("capture_timestamp"))
            if ts is None:
                continue
            obs.setdefault(pid, []).append((ts, item_stock(rec)))
    return {pid: rotation_from_observations(o) for pid, o in obs.items()}


# ── component scores (pure) ──────────────────────────────────────────────────
def stock_score(rot: StockRotation | None) -> float | None:
    if rot is None or rot.pairs == 0:
        return None
    return min(1.0, math.log10(1.0 + rot.units_down) / 2.0)


def private_score(users: int, rotation: float) -> float:
    s = min(1.0, math.log10(1.0 + max(rotation, 0.0)) / 3.0)
    return max(s, PRIVATE_USER_FLOOR) if users > 0 else s


def price_score(cost: float | None) -> float:
    if cost is None or cost <= 0:
        return PRICE_UNKNOWN
    for lo, hi, s in PRICE_BANDS:
        if lo <= cost <= hi:
            return s
    return PRICE_OUTSIDE


def category_affinity(category: str | None, type_kind: str | None, params: Mapping) -> tuple[float, float, bool]:
    """``(afinidad de la categoría, factor de público, categoría conocida)``."""
    table = params.get("afinidad_categoria") or {}
    key = (category or "").strip()
    known = key in table
    aff = float(table[key]) if known else CATEGORY_UNKNOWN_AFFINITY
    factor = float((params.get("factor_publico") or {}).get(type_kind or "", 1.0))
    return aff, factor, known


def category_score(aff: float, factor: float, params: Mapping) -> float:
    lo, hi = float(params.get("afinidad_lo", 0.5)), float(params.get("afinidad_hi", 1.5))
    return min(1.0, max(0.0, (aff * factor - lo) / (hi - lo)))


def combine(stock: float | None, private: float, category: float, price: float) -> tuple[float, float]:
    """``(demanda, puntuación 0–100)``; una señal de demanda sin medir cuenta como 0."""
    demand = 1.0 - (1.0 - (stock or 0.0)) * (1.0 - private)
    score = 100.0 * (WEIGHTS["demand"] * demand + WEIGHTS["category"] * category + WEIGHTS["price"] * price)
    return demand, round(score, 1)


@dataclass
class SellabilityRow:
    cluster_id: int
    score: float
    stock: float | None
    private: float
    price: float
    category: float
    breakdown: dict = field(default_factory=dict)


def score_cluster(cluster_id: int, *, rot: StockRotation | None, users: int, rotation_private: float,
                  cost: float | None, cost_source: str | None, category: str | None, type_kind: str | None,
                  dropi_cup: bool, params: Mapping) -> SellabilityRow:
    s_stock = stock_score(rot)
    s_priv = private_score(users, rotation_private)
    s_price = price_score(cost)
    aff, factor, known = category_affinity(category, type_kind, params)
    s_cat = category_score(aff, factor, params)
    demand, score = combine(s_stock, s_priv, s_cat, s_price)
    bd = {
        "version": params.get("version", SELLABILITY_VERSION),
        "weights": dict(WEIGHTS),
        "demand": round(demand, 4),
        "stock": None if rot is None else {
            "measured": rot.pairs > 0, "pairs": rot.pairs, "listings": rot.listings,
            "units_down": round(rot.units_down, 1), "units_up": round(rot.units_up, 1), "n_down": rot.n_down,
            "n_up": rot.n_up, "days": round(rot.hours / 24.0, 2)},
        "private": {"users": int(users), "rotation": round(float(rotation_private), 1)},
        "price": {"cost": None if cost is None else round(float(cost), 2), "source": cost_source,
                  "band": "15000-60000" if s_price == 1.0 else None},
        "category": {"name": category, "known": known, "affinity": round(aff, 3), "type_kind": type_kind,
                     "public_factor": round(factor, 3)},
        "info": {"dropi_cup": bool(dropi_cup)},
    }
    return SellabilityRow(cluster_id, score, None if s_stock is None else round(s_stock, 4), round(s_priv, 4),
                          round(s_price, 4), round(s_cat, 4), bd)


# ── database ─────────────────────────────────────────────────────────────────
def _rows(sql: str, params: list) -> list[tuple]:
    from django.db import connection

    with connection.cursor() as cur:
        cur.execute(sql, params)
        return cur.fetchall()


def load_cluster_inputs(build: str) -> dict[int, dict]:
    """Por fila de ``winners_v2`` del build: categoría del clúster, ``type_kind``, costo (``value_sale_price`` o la
    mediana del precio del proveedor de sus listados vendibles activos) y si algún título lleva «Dropi Cup»."""
    from saturation_engine.services.saturation_metrics import ELIGIBLE_LISTING_KINDS

    out: dict[int, dict] = {}
    for cid, cat, tk, vsp in _rows(
            """SELECT w.cluster_id, c.category_primary, w.type_kind, w.value_sale_price
               FROM winners_v2 w JOIN clusters_v2 c ON c.cluster_id = w.cluster_id
               WHERE w.build_version = %s""", [build]):
        out[int(cid)] = {"category": cat, "type_kind": tk, "cost": None if vsp is None else float(vsp),
                         "cost_source": None if vsp is None else "value_sale_price", "dropi_cup": False}
    for cid, med, cup in _rows(
            """SELECT m.cluster_id,
                      percentile_cont(0.5) WITHIN GROUP (ORDER BY p.sale_price)
                          FILTER (WHERE p.sale_price >= 1000) AS med,
                      bool_or(p.title ~* 'dropi\\s*cup') AS cup
               FROM cluster_membership_v2 m JOIN products p ON p.product_id = m.product_id
               WHERE m.build_version = %s AND m.level = 'PRODUCT' AND p.is_active
                 AND p.listing_kind = ANY(%s)
               GROUP BY m.cluster_id""", [build, list(ELIGIBLE_LISTING_KINDS)]):
        row = out.get(int(cid))
        if row is None:
            continue
        row["dropi_cup"] = bool(cup)
        if row["cost"] is None and med is not None:
            row["cost"], row["cost_source"] = float(med), "median_sale_price"
    return out


def sellable_members(build: str) -> dict[int, list[int]]:
    """``{cluster_id: [product_id]}`` de los listados vendibles activos de cada clúster PRODUCT del build."""
    from saturation_engine.services.saturation_metrics import ELIGIBLE_LISTING_KINDS

    out: dict[int, list[int]] = {}
    for cid, pid in _rows(
            """SELECT m.cluster_id, m.product_id FROM cluster_membership_v2 m
               JOIN products p ON p.product_id = m.product_id
               WHERE m.build_version = %s AND m.level = 'PRODUCT' AND p.is_active AND p.listing_kind = ANY(%s)""",
            [build, list(ELIGIBLE_LISTING_KINDS)]):
        out.setdefault(int(cid), []).append(int(pid))
    return out


def cluster_rotation(members: Mapping[int, Sequence[int]],
                     by_product: Mapping[int, StockRotation]) -> dict[int, StockRotation]:
    out: dict[int, StockRotation] = {}
    for cid, pids in members.items():
        tot = StockRotation()
        for pid in pids:
            r = by_product.get(pid)
            if r is not None:
                tot = tot + r
        out[cid] = tot
    return out


def compute(build: str, *, history_dir: str | Path | None, params: Mapping | None = None,
            progress=None) -> tuple[list[SellabilityRow], dict]:
    """Todas las filas del build (solo lectura). ``history_dir`` None o inexistente → sin señal de stock."""
    from . import ranking as rk

    say = progress or (lambda m: None)
    params = params or load_params()
    inputs = load_cluster_inputs(build)
    say(f"entradas: {len(inputs):,} filas de winners_v2")
    demand = rk.load_demand_features(build)
    say(f"inventario privado: {len(demand):,} clústeres con entradas")
    rot_by_cluster: dict[int, StockRotation] = {}
    stock_meta = {"history_dir": None if history_dir is None else str(history_dir), "files": 0, "listings": 0}
    if history_dir is not None and Path(history_dir).is_dir():
        members = sellable_members(build)
        pids = {p for ps in members.values() for p in ps}
        stock_meta["files"] = sum(1 for _ in Path(history_dir).glob("*.jsonl*"))
        say(f"stock: leyendo {stock_meta['files']:,} JSONL para {len(pids):,} listados")
        by_product = load_stock_history(history_dir, pids)
        stock_meta["listings"] = sum(1 for r in by_product.values() if r.pairs)
        rot_by_cluster = cluster_rotation(members, by_product)
    rows = []
    for cid, inp in inputs.items():
        inv = demand.get(cid)
        rows.append(score_cluster(
            cid, rot=rot_by_cluster.get(cid) if rot_by_cluster else None,
            users=inv.n_users if inv is not None else 0,
            rotation_private=float(inv.rotation) if inv is not None else 0.0,
            cost=inp["cost"], cost_source=inp["cost_source"], category=inp["category"],
            type_kind=inp["type_kind"], dropi_cup=inp["dropi_cup"], params=params))
    return rows, stock_meta


_UPDATE_SQL = """
UPDATE winners_v2 w
SET sellability_score = v.score, sellability_stock = v.stock, sellability_private = v.private,
    sellability_price = v.price, sellability_category = v.category, sellability_version = %s,
    sellability_breakdown = v.bd::jsonb
FROM UNNEST(%s::bigint[], %s::float8[], %s::float8[], %s::float8[], %s::float8[], %s::float8[], %s::text[])
     AS v(cluster_id, score, stock, private, price, category, bd)
WHERE w.cluster_id = v.cluster_id AND w.build_version = %s
"""


def persist(build: str, rows: Sequence[SellabilityRow], *, version: str = SELLABILITY_VERSION,
            batch_size: int = 5000, progress=None) -> int:
    """Un ``UPDATE`` por lote; solo las columnas ``sellability_*`` de las filas del build."""
    from django.db import connection, transaction

    say = progress or (lambda m: None)
    written = 0
    with connection.cursor() as cur:
        for start in range(0, len(rows), batch_size):
            b = rows[start:start + batch_size]
            with transaction.atomic():
                cur.execute(_UPDATE_SQL, [
                    version, [r.cluster_id for r in b], [r.score for r in b], [r.stock for r in b],
                    [r.private for r in b], [r.price for r in b], [r.category for r in b],
                    [json.dumps(r.breakdown, ensure_ascii=False) for r in b], build])
                written += cur.rowcount
            say(f"escritas {min(start + batch_size, len(rows)):,}/{len(rows):,}")
    return written


def clear(build: str) -> int:
    from saturation_engine.models import WinnerV2

    return WinnerV2.objects.filter(build_version=build).exclude(sellability_version=None).update(
        **{f: None for f in SELLABILITY_FIELDS})


def summarize(rows: Sequence[SellabilityRow], deliverable: Mapping[int, bool] | None = None) -> dict:
    """Resumen para el informe: cobertura de cada señal y distribución de la puntuación (todo el build y entregables)."""

    def block(rs):
        n = len(rs)
        if not n:
            return {"n": 0}
        sc = sorted(r.score for r in rs)

        def q(p):
            return sc[min(n - 1, int(p * (n - 1) + 0.5))]

        return {"n": n,
                "stock_measured": sum(1 for r in rs if r.stock is not None),
                "stock_down": sum(1 for r in rs if (r.stock or 0) > 0),
                "private_any": sum(1 for r in rs if r.private > 0),
                "price_in_band": sum(1 for r in rs if r.price == 1.0),
                "category_known": sum(1 for r in rs if (r.breakdown.get("category") or {}).get("known")),
                "dropi_cup": sum(1 for r in rs if (r.breakdown.get("info") or {}).get("dropi_cup")),
                "score_p10_p50_p90_max": [q(0.1), q(0.5), q(0.9), sc[-1]]}

    out = {"version": SELLABILITY_VERSION, "total": block(list(rows))}
    if deliverable is not None:
        out["entregables"] = block([r for r in rows if deliverable.get(r.cluster_id)])
    return out
