"""Pair features of the calibrated pairwise scorer (Decider v2, ``feat/pair-scorer-v2``).

One row per candidate pair (``candidate_pairs``), one column per signal. The
first half of the module is pure numpy/pandas (unit-tested on synthetic frames);
the second half loads ``candidate_pairs``, ``products`` and (read-only)
``product_concepts`` from PostgreSQL.

Conventions (lesson of the audit §4: placeholders must never look like signal):

* a missing signal is ``NaN`` — never 0 or 1 (``price_ratio`` with a placeholder
  price below ``PRICE_FLOOR`` COP, a missing weight/volume, a pair without visual);
* booleans are 0.0 / 1.0;
* **graph features of same-supplier pairs are recomputed "as if cross-supplier"**
  (``pseudo_cross_ranks``). ``candidate_pairs`` ranks a same-supplier pair inside
  the supplier's own top-``k_same`` (10) list, a different and much shorter list
  than the top-50 among other suppliers that ranks every pair the scorer will
  score; the same-supplier negatives must carry the rank they WOULD have among
  other suppliers, or the model learns the list they came from (H-162).
"""

from __future__ import annotations

import json
import logging
import math
from dataclasses import dataclass

import numpy as np
import pandas as pd

log = logging.getLogger(__name__)

#: Bump when a feature's definition changes (stored in ``pair_scores.features_version``).
FEATURES_VERSION = "psf-v1"

#: A pair whose lower price is below this (COP) has a placeholder price (bands.price_floor, H-038).
PRICE_FLOOR = 1000.0

LANE_VISUAL = "visual_knn"
LANE_TITLE_MINILM = "title_knn_minilm"
LANE_TITLE_BGE = "title_knn_bge"
KNN_LANES = (LANE_VISUAL, LANE_TITLE_MINILM, LANE_TITLE_BGE)
#: pair column holding each kNN lane's cosine
LANE_COS = {LANE_VISUAL: "visual_cos", LANE_TITLE_MINILM: "title_cos_minilm", LANE_TITLE_BGE: "title_cos_bge"}
#: short prefix of the directed-rank columns (r_vis_ab, r_vis_ba, ...)
LANE_SHORT = {LANE_VISUAL: "vis", LANE_TITLE_MINILM: "mini", LANE_TITLE_BGE: "bge"}

ALL_FEATURES: tuple[str, ...] = (
    "visual_cos", "visual_max_img", "title_cos_minilm", "title_cos_bge", "token_jaccard",
    "title_core_equal", "price_ratio", "log_price_ratio", "phash_min_hamming", "mutual_visual",
    "mutual_title", "rank_visual", "rank_title", "n_lanes", "has_visual", "both_have_image",
    "weight_ratio", "volume_ratio", "same_dominio",
)
#: Features of the production model ``ps1``: ``same_dominio`` is excluded because the
#: concept coverage is not random (D-016 prioritised multi-supplier clusters, H-165).
MODEL_FEATURES_V1: tuple[str, ...] = tuple(f for f in ALL_FEATURES if f != "same_dominio")

#: Anti-leakage groups (E2 scheme, D-141). Every feature that is a deterministic
#: function of the signal that DEFINES a label is masked for the rows labelled by it.
#: ``rank_title``/``mutual_title`` derive from the title embeddings and ``n_lanes`` counts
#: the two title kNN lanes. ``n_lanes`` counts only the three kNN lanes (visual, MiniLM,
#: bge-m3): the ``title_core_exact`` lane is ``title_core_equal`` and the ``phash`` lane is
#: ``phash_min_hamming <= 6``, so counting them would put one feature in BOTH groups and make
#: its missingness a marker of the positives (H-161).
TITLE_GROUP: tuple[str, ...] = (
    "title_cos_minilm", "title_cos_bge", "token_jaccard", "title_core_equal", "rank_title",
    "mutual_title", "n_lanes",
)
PHASH_GROUP: tuple[str, ...] = ("phash_min_hamming",)

#: Columns of the pair frame (``load_pair_frame`` / tests).
PAIR_COLUMNS: tuple[str, ...] = (
    "pid_a", "pid_b", "supplier_a", "supplier_b", "same_supplier", "visual_cos", "visual_max_img",
    "title_cos_minilm", "title_cos_bge", "title_core_equal", "token_jaccard", "price_ratio",
    "phash_min_hamming", "mutual_visual", "mutual_title", "rank_visual", "rank_title", "n_lanes_raw",
    "lane_title_core", "lane_phash",
    "r_vis_ab", "r_vis_ba", "r_mini_ab", "r_mini_ba", "r_bge_ab", "r_bge_ba",
)
_FLAG_COLUMNS = frozenset({"same_supplier", "title_core_equal", "mutual_visual", "mutual_title",
                           "lane_title_core", "lane_phash"})
_INT_COLUMNS = frozenset({"n_lanes_raw", "r_vis_ab", "r_vis_ba", "r_mini_ab", "r_mini_ba", "r_bge_ab", "r_bge_ba"})


@dataclass(frozen=True)
class RetrievalParams:
    """kNN lane parameters of the ``candidate_pairs`` build (retrieval ``BuildParams``, rv2.1)."""

    k: int = 50
    visual_min: float = 0.78
    title_min: float = 0.70
    title_min_bge: float = 0.65

    def min_sim(self, lane: str) -> float:
        return {LANE_VISUAL: self.visual_min, LANE_TITLE_MINILM: self.title_min,
                LANE_TITLE_BGE: self.title_min_bge}[lane]

    @classmethod
    def from_retrieval(cls) -> "RetrievalParams":
        try:
            from saturation_engine.services.retrieval import BuildParams

            bp = BuildParams()
            return cls(k=int(min(bp.k_visual, bp.k_title)), visual_min=float(bp.visual_min),
                       title_min=float(bp.title_min),
                       title_min_bge=float(bp.title_min if bp.title_min_bge is None else bp.title_min_bge))
        except Exception:  # pragma: no cover - the retrieval module is part of this repo
            return cls()


# =============================================================================
# Products (node attributes)
# =============================================================================
@dataclass
class ProductTable:
    """Per-product attributes, sorted by product id (row = searchsorted position)."""

    pids: np.ndarray  # int64 sorted
    supplier: np.ndarray  # int64, -1 = NULL
    price: np.ndarray  # float64, NaN = NULL / <= 0
    title_core: np.ndarray  # object ("" = NULL)
    categories: list  # list[frozenset[str]] normalised category names (all of them)
    weight: np.ndarray  # float64 (weight_kg_norm, NaN = NULL / placeholder)
    volume: np.ndarray  # float64 (volume_cm3_norm)
    has_image: np.ndarray  # bool: image URL or product_images row
    dominio: np.ndarray  # object: product_concepts.dominio_uso or None

    def __len__(self) -> int:
        return len(self.pids)

    def rows(self, ids) -> np.ndarray:
        """Row of each id (-1 when unknown)."""
        ids = np.asarray(ids, dtype=np.int64)
        if not len(self.pids):
            return np.full(len(ids), -1, dtype=np.int64)
        pos = np.clip(np.searchsorted(self.pids, ids), 0, len(self.pids) - 1)
        return np.where(self.pids[pos] == ids, pos, -1).astype(np.int64)

    @classmethod
    def from_records(cls, rows: list[dict]) -> "ProductTable":
        rows = sorted(rows, key=lambda r: int(r["product_id"]))

        def num(key):
            out = []
            for r in rows:
                v = r.get(key)
                bad = v is None or (isinstance(v, float) and math.isnan(v)) or float(v) <= 0
                out.append(np.nan if bad else float(v))
            return np.array(out, dtype=np.float64)

        return cls(
            pids=np.array([int(r["product_id"]) for r in rows], dtype=np.int64),
            supplier=np.array([-1 if r.get("supplier_id") is None else int(r["supplier_id"]) for r in rows],
                              dtype=np.int64),
            price=num("price"),
            title_core=np.array([r.get("title_core") or "" for r in rows], dtype=object),
            categories=[frozenset(r.get("categories") or ()) for r in rows],
            weight=num("weight"),
            volume=num("volume"),
            has_image=np.array([bool(r.get("has_image", True)) for r in rows], dtype=bool),
            dominio=np.array([r.get("dominio") or None for r in rows], dtype=object),
        )


def pair_frame_from_records(rows: list[dict]) -> pd.DataFrame:
    """Pair frame from dicts (tests). Missing keys: NaN for signals, 0/False for flags and ranks."""
    data = {}
    for col in PAIR_COLUMNS:
        vals = [r.get(col) for r in rows]
        if col in ("pid_a", "pid_b"):
            data[col] = np.array(vals, dtype=np.int64)
        elif col in ("supplier_a", "supplier_b"):
            data[col] = np.array([-1 if v is None else int(v) for v in vals], dtype=np.int64)
        elif col in _FLAG_COLUMNS:
            data[col] = np.array([bool(v) for v in vals], dtype=bool)
        elif col in _INT_COLUMNS:
            data[col] = np.array([0 if v is None else int(v) for v in vals], dtype=np.int32)
        else:
            data[col] = np.array([np.nan if v is None else float(v) for v in vals], dtype=np.float64)
    df = pd.DataFrame(data)
    if (df["pid_a"].to_numpy() >= df["pid_b"].to_numpy()).any():
        raise ValueError("pair frame needs pid_a < pid_b")
    return df


# =============================================================================
# Pure feature computation
# =============================================================================
def _owner_counts(owner: np.ndarray, cos: np.ndarray, q_owner: np.ndarray, q_cos: np.ndarray) -> np.ndarray:
    """For each query, the number of entries of the same owner with a cosine strictly above it.

    Entries and queries are (owner id, cosine) pairs with cosines in [-1, 1]; vectorised with
    one sorted composite key ``owner_rank * 10 + (cos + 2)``.
    """
    if not len(q_owner):
        return np.zeros(0, dtype=np.int64)
    if not len(owner):
        return np.zeros(len(q_owner), dtype=np.int64)
    uniq = np.unique(np.concatenate([owner, q_owner]))
    o_rank = np.searchsorted(uniq, owner).astype(np.float64)
    q_rank = np.searchsorted(uniq, q_owner).astype(np.float64)
    keys = np.sort(o_rank * 10.0 + (np.clip(cos, -1.0, 1.0) + 2.0))
    hi = np.searchsorted(keys, q_rank * 10.0 + 3.5, side="left")
    lo = np.searchsorted(keys, q_rank * 10.0 + (np.clip(q_cos, -1.0, 1.0) + 2.0), side="right")
    return (hi - lo).astype(np.int64)


def pseudo_cross_ranks(pairs: pd.DataFrame, params: RetrievalParams | None = None) -> dict[str, np.ndarray]:
    """Directed kNN ranks of every pair, same-supplier pairs re-ranked "as if cross-supplier".

    For a cross-supplier pair the ranks of ``candidate_pairs.lane_ranks`` are kept. For a
    same-supplier pair (a, b) with cosine ``c`` in lane L, the rank of b in a's list is the
    position ``c`` would take among a's **cross-supplier** neighbours in that lane
    (``1 + #{cross neighbours of a with cosine > c}``); it is present only if ``c >= min_sim(L)``
    and the position is ``<= k`` — the rule that put cross-supplier pairs in the lane.

    Returns ``{"r_vis_ab": ..., "r_vis_ba": ..., ...}`` (int32, 0 = absent).
    """
    p = params or RetrievalParams.from_retrieval()
    same = pairs["same_supplier"].to_numpy(dtype=bool)
    cross = ~same
    pa = pairs["pid_a"].to_numpy(dtype=np.int64)
    pb = pairs["pid_b"].to_numpy(dtype=np.int64)
    out: dict[str, np.ndarray] = {}
    for lane in KNN_LANES:
        s = LANE_SHORT[lane]
        r_ab = pairs[f"r_{s}_ab"].to_numpy(dtype=np.int64).copy()
        r_ba = pairs[f"r_{s}_ba"].to_numpy(dtype=np.int64).copy()
        cos = pairs[LANE_COS[lane]].to_numpy(dtype=np.float64)
        # a's cross-supplier list holds b when r_ab > 0; b's list holds a when r_ba > 0
        m_ab = cross & (r_ab > 0) & np.isfinite(cos)
        m_ba = cross & (r_ba > 0) & np.isfinite(cos)
        owner = np.concatenate([pa[m_ab], pb[m_ba]])
        ocos = np.concatenate([cos[m_ab], cos[m_ba]])
        q = same & np.isfinite(cos)
        if q.any():
            qi = np.flatnonzero(q)
            qc = cos[q]
            ok_sim = qc >= p.min_sim(lane)
            for col_ranks, q_owner in ((r_ab, pa[q]), (r_ba, pb[q])):
                rank = 1 + _owner_counts(owner, ocos, q_owner, qc)
                col_ranks[qi] = np.where(ok_sim & (rank <= p.k), rank, 0)
        nq = same & ~np.isfinite(cos)  # same-supplier pair without a cosine in this lane: absent
        r_ab[nq] = 0
        r_ba[nq] = 0
        out[f"r_{s}_ab"] = r_ab.astype(np.int32)
        out[f"r_{s}_ba"] = r_ba.astype(np.int32)
    return out


def _min_rank(*ranks: np.ndarray) -> np.ndarray:
    big = np.iinfo(np.int32).max
    stacked = np.stack([np.where(r > 0, r, big) for r in ranks])
    m = stacked.min(axis=0).astype(np.float64)
    m[m == big] = np.nan
    return m


def _ratio(x: np.ndarray, y: np.ndarray) -> np.ndarray:
    with np.errstate(invalid="ignore", divide="ignore"):
        out = np.minimum(x, y) / np.maximum(x, y)
    bad = ~(np.isfinite(x) & np.isfinite(y) & (x > 0) & (y > 0))
    out[bad] = np.nan
    return out


def build_features(pairs: pd.DataFrame, products: ProductTable,
                   params: RetrievalParams | None = None) -> pd.DataFrame:
    """Feature frame (float32, ``ALL_FEATURES`` columns, same row order/index as ``pairs``)."""
    pa = pairs["pid_a"].to_numpy(dtype=np.int64)
    pb = pairs["pid_b"].to_numpy(dtype=np.int64)
    ra, rb = products.rows(pa), products.rows(pb)
    known = (ra >= 0) & (rb >= 0)
    ra_, rb_ = np.maximum(ra, 0), np.maximum(rb, 0)

    def node(arr, fill=np.nan):
        if not len(arr):
            return np.full(len(pa), fill), np.full(len(pa), fill)
        return np.where(known, arr[ra_], fill), np.where(known, arr[rb_], fill)

    f: dict[str, np.ndarray] = {}
    vis = pairs["visual_cos"].to_numpy(dtype=np.float64)
    f["visual_cos"] = vis
    f["visual_max_img"] = pairs["visual_max_img"].to_numpy(dtype=np.float64)
    f["title_cos_minilm"] = pairs["title_cos_minilm"].to_numpy(dtype=np.float64)
    f["title_cos_bge"] = pairs["title_cos_bge"].to_numpy(dtype=np.float64)
    f["token_jaccard"] = pairs["token_jaccard"].to_numpy(dtype=np.float64)
    f["title_core_equal"] = pairs["title_core_equal"].to_numpy(dtype=bool).astype(np.float64)

    # price: NaN when unknown or when the lower price is a placeholder (< PRICE_FLOOR COP)
    price_a, price_b = node(products.price)
    pr = pairs["price_ratio"].to_numpy(dtype=np.float64).copy()
    lo = np.fmin(price_a, price_b)
    placeholder = np.isfinite(lo) & (lo < PRICE_FLOOR)
    with np.errstate(invalid="ignore"):
        pr[placeholder | ~(pr > 0)] = np.nan
    f["price_ratio"] = pr
    with np.errstate(divide="ignore", invalid="ignore"):
        f["log_price_ratio"] = -np.log(pr)  # |log(p_a / p_b)| >= 0
    f["phash_min_hamming"] = pairs["phash_min_hamming"].to_numpy(dtype=np.float64)

    # graph features (same-supplier pairs re-ranked as if cross-supplier)
    rk = pseudo_cross_ranks(pairs, params)
    f["rank_visual"] = _min_rank(rk["r_vis_ab"], rk["r_vis_ba"])
    f["rank_title"] = _min_rank(rk["r_mini_ab"], rk["r_mini_ba"], rk["r_bge_ab"], rk["r_bge_ba"])
    f["mutual_visual"] = ((rk["r_vis_ab"] > 0) & (rk["r_vis_ba"] > 0)).astype(np.float64)
    f["mutual_title"] = (((rk["r_mini_ab"] > 0) & (rk["r_mini_ba"] > 0))
                         | ((rk["r_bge_ab"] > 0) & (rk["r_bge_ba"] > 0))).astype(np.float64)
    # number of kNN lanes (visual, MiniLM, bge-m3) holding the pair; cross-supplier ranks are the
    # stored ones, so for those pairs this equals the kNN part of ``candidate_pairs.lanes``
    f["n_lanes"] = (
        ((rk["r_vis_ab"] > 0) | (rk["r_vis_ba"] > 0)).astype(np.int64)
        + ((rk["r_mini_ab"] > 0) | (rk["r_mini_ba"] > 0)).astype(np.int64)
        + ((rk["r_bge_ab"] > 0) | (rk["r_bge_ba"] > 0)).astype(np.int64)
    ).astype(np.float64)

    f["has_visual"] = np.isfinite(vis).astype(np.float64)
    img_a, img_b = node(products.has_image.astype(np.float64), 0.0)
    f["both_have_image"] = ((img_a > 0) & (img_b > 0)).astype(np.float64)
    wa, wb = node(products.weight)
    va, vb = node(products.volume)
    f["weight_ratio"] = _ratio(wa, wb)
    f["volume_ratio"] = _ratio(va, vb)
    if len(products.dominio):
        da = np.where(known, products.dominio[ra_], None)
        db = np.where(known, products.dominio[rb_], None)
    else:
        da = db = np.full(len(pa), None, dtype=object)
    both = np.fromiter((x is not None and y is not None for x, y in zip(da, db)), dtype=bool, count=len(pa))
    eq = np.fromiter((x is not None and x == y for x, y in zip(da, db)), dtype=bool, count=len(pa))
    f["same_dominio"] = np.where(both, eq.astype(np.float64), np.nan)

    out = pd.DataFrame({k: f[k].astype(np.float32) for k in ALL_FEATURES})
    out.index = pairs.index
    return out


# =============================================================================
# Database loaders (read-only)
# =============================================================================
def table_exists(name: str) -> bool:
    from django.db import connection

    with connection.cursor() as cur:
        cur.execute("SELECT to_regclass(%s) IS NOT NULL", [name])
        return bool(cur.fetchone()[0])


_PAIR_SQL = """
SELECT pid_a, pid_b, COALESCE(supplier_a, -1), COALESCE(supplier_b, -1), same_supplier::int,
       COALESCE(visual_cos, 'NaN'), COALESCE(visual_max_img, 'NaN'), COALESCE(title_cos_minilm, 'NaN'),
       COALESCE(title_cos_bge, 'NaN'), title_core_equal::int, COALESCE(token_jaccard, 'NaN'),
       COALESCE(price_ratio, 'NaN'), COALESCE(phash_min_hamming::float8, 'NaN'), mutual_visual::int,
       mutual_title::int, COALESCE(rank_visual::float8, 'NaN'), COALESCE(rank_title::float8, 'NaN'),
       jsonb_array_length(lanes), (lanes ? 'title_core_exact')::int, (lanes ? 'phash')::int,
       COALESCE((lane_ranks->'visual_knn'->>0)::int, 0), COALESCE((lane_ranks->'visual_knn'->>1)::int, 0),
       COALESCE((lane_ranks->'title_knn_minilm'->>0)::int, 0),
       COALESCE((lane_ranks->'title_knn_minilm'->>1)::int, 0),
       COALESCE((lane_ranks->'title_knn_bge'->>0)::int, 0), COALESCE((lane_ranks->'title_knn_bge'->>1)::int, 0)
FROM candidate_pairs
{where}
ORDER BY pid_a, pid_b
"""


def load_pair_frame(build_version: str | None = None, chunk: int = 100_000) -> pd.DataFrame:
    """All ``candidate_pairs`` rows (optionally of one build) as a pair frame (``PAIR_COLUMNS``).

    Read through a server-side cursor, as ``retrieval.fetch_vectors``: with a client cursor libpq
    buffered the whole result on top of the numpy copies, and ``score_candidate_pairs`` ran out of
    commit memory on ``rv2.4`` (16.4 M pairs, 16.5 GB private; H-621). Each column is concatenated
    and its parts freed one at a time, and the frame is built without pandas' block consolidation
    (one more full copy). Same values, dtypes and row order as before.
    """
    import psycopg
    from django.db import connection, transaction

    where, params = "", None
    if build_version:
        where, params = "WHERE build_version = %s", [build_version]
    connection.ensure_connection()
    cols: dict[str, list] = {c: [] for c in PAIR_COLUMNS}
    # a named (server-side) cursor needs a transaction block
    with transaction.atomic(), psycopg.ServerCursor(connection.connection, "mse_pair_frame") as cur:
        cur.execute(_PAIR_SQL.format(where=where), params)
        while True:
            rows = cur.fetchmany(chunk)
            if not rows:
                break
            arr = np.array(rows, dtype=np.float64)
            for j, col in enumerate(PAIR_COLUMNS):
                v = arr[:, j]
                if col in ("pid_a", "pid_b", "supplier_a", "supplier_b"):
                    cols[col].append(v.astype(np.int64))
                elif col in _FLAG_COLUMNS:
                    cols[col].append(v > 0.5)
                elif col in _INT_COLUMNS:
                    cols[col].append(v.astype(np.int32))
                else:
                    cols[col].append(v.astype(np.float32))
            del arr, rows
    empty = {"pid_a": np.int64, "pid_b": np.int64, "supplier_a": np.int64, "supplier_b": np.int64}
    data = {}
    for col in PAIR_COLUMNS:
        parts = cols.pop(col)
        if parts:
            data[col] = np.concatenate(parts)
        else:
            dt = empty.get(col, bool if col in _FLAG_COLUMNS else (np.int32 if col in _INT_COLUMNS else np.float32))
            data[col] = np.zeros(0, dtype=dt)
        del parts
    return pd.DataFrame(data, copy=False)


def normalise_category(name) -> str:
    from saturation_engine.services.text_normalizer import fold_accents

    return fold_accents(str(name)).strip().lower()


def load_product_table() -> ProductTable:
    """Attributes of every product (active or not) used by the features and the labels."""
    from django.db import connection

    img_join = ""
    img_expr = "(p.url_image_s3 IS NOT NULL AND p.url_image_s3 <> '')"
    if table_exists("product_images"):
        img_join = "LEFT JOIN (SELECT DISTINCT product_id FROM product_images) i ON i.product_id = p.product_id"
        img_expr = f"({img_expr} OR i.product_id IS NOT NULL)"
    with connection.cursor() as cur:
        cur.execute(
            f"""
            SELECT p.product_id, p.supplier_id,
                   CASE WHEN p.sale_price > 0 THEN p.sale_price::float8 END,
                   COALESCE(p.title_core, ''), COALESCE(p.raw_data->'categories', '[]'::jsonb),
                   p.weight_kg_norm::float8, p.volume_cm3_norm::float8, {img_expr}
            FROM products p {img_join}
            ORDER BY p.product_id
            """
        )
        rows = cur.fetchall()
    dominio: dict[int, str] = {}
    if table_exists("product_concepts"):
        with connection.cursor() as cur:  # read-only: another job is filling this table
            cur.execute("SELECT product_id, dominio_uso FROM product_concepts "
                        "WHERE dominio_uso IS NOT NULL AND dominio_uso <> ''")
            dominio = {int(p): d for p, d in cur.fetchall()}
    recs = []
    for pid, sup, price, core, cats, w, v, img in rows:
        if isinstance(cats, (str, bytes)):  # Django's cursor hands jsonb over as text
            try:
                cats = json.loads(cats)
            except ValueError:
                cats = []
        names = set()
        for c in cats or []:
            if isinstance(c, dict) and c.get("name"):
                names.add(normalise_category(c["name"]))
        recs.append({"product_id": pid, "supplier_id": sup, "price": price, "title_core": core,
                     "categories": names, "weight": w, "volume": v, "has_image": bool(img),
                     "dominio": dominio.get(int(pid))})
    return ProductTable.from_records(recs)
