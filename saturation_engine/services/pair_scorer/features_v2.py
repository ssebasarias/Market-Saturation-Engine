"""Features ``psf-v2`` del scorer por pares (E2 de la revisión 05, D-251; agente-experimentos). **Experimento.**

Señales de densidad y de especificidad que ``psf-v1`` no tiene (H-242: con ``psf-v1`` ningún umbral separa los errores
de ``VISUAL_TITLE``; H-244: más etiquetas no suben la AUC):

* **CSLS** (Conneau et al., 2018): ``2·cos(x, y) − r(x) − r(y)``, con ``r(x)`` = coseno medio de los K = 10 primeros
  vecinos de ``x`` en el carril (visual, MiniLM o bge-m3) según ``candidate_pairs.lane_ranks``. Los huecos de una
  lista de menos de K vecinos (coseno bajo el mínimo del carril) cuentan como el mínimo del carril: ``r`` es una cota
  superior. Baja la similitud en zonas densas (lámparas solares casi iguales) y la sube en productos raros.
* **k-ocurrencia** (*hubness*, Radovanović et al., 2010): en cuántas listas top-10 de otros productos aparece cada
  lado; por par, ``log1p`` del mayor y del menor.
* **TF-IDF coseno de títulos** (Sparkly / SoftTFIDF): n-gramas de caracteres 3–5 con IDF sobre el catálogo; «reloj»,
  «original» pesan poco, «nf9250» mucho.
* **Frecuencia del ``title_core``** en el catálogo (títulos plantilla, H-240): ``log1p`` del mayor y del menor.
* **Códigos de modelo** (``bands.model_codes``, H-246): conflicto (los dos tienen códigos y ninguno coincide) y
  código compartido.
* **Ráfaga de imágenes** (*burstiness*, Jégou et al., 2009): por producto, el mayor número de productos distintos que
  comparten exactamente un pHash de sus fotos; por par, ``log1p`` del mayor y del menor.

Piezas puras (``pair_features_v2``) y cargadores de solo lectura (agregados por producto en SQL: nunca se cargan los
8 M de pares en memoria).
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

FEATURES_V2: tuple[str, ...] = (
    "csls_visual", "csls_minilm", "csls_bge",
    "kocc_vis_max", "kocc_vis_min", "kocc_title_max", "kocc_title_min",
    "title_tfidf_cos", "tc_freq_max", "tc_freq_min",
    "model_code_conflict", "model_code_shared",
    "img_burst_max", "img_burst_min",
)
#: derived from the titles: masked with the title group of psf-v1 for the rows labelled by title_core (anti-leakage)
TITLE_GROUP_V2: tuple[str, ...] = ("csls_minilm", "csls_bge", "kocc_title_max", "kocc_title_min", "title_tfidf_cos",
                                   "tc_freq_max", "tc_freq_min", "model_code_conflict", "model_code_shared")
#: derived from the photo hashes: masked with the pHash group (the free pHash positives exclude bursty photos)
PHASH_GROUP_V2: tuple[str, ...] = ("img_burst_max", "img_burst_min")
#: blanked in the photo-less copies of the training rows (a pair without visual has none of them)
VISUAL_DROP_V2: tuple[str, ...] = ("csls_visual", "kocc_vis_max", "kocc_vis_min", "img_burst_max", "img_burst_min")
MONOTONE_V2: dict = {"csls_visual": 1, "csls_minilm": 1, "csls_bge": 1, "title_tfidf_cos": 1,
                     "model_code_conflict": -1, "model_code_shared": 1}

LANES = {"visual": ("visual_cos", "visual_knn", 0.78), "minilm": ("title_cos_minilm", "title_knn_minilm", 0.70),
         "bge": ("title_cos_bge", "title_knn_bge", 0.65)}
K = 10


@dataclass
class ProductStats:
    """Per-product aggregates, aligned with ``pids`` (sorted)."""

    pids: np.ndarray
    r_visual: np.ndarray  # r(x) of CSLS per lane (NaN = no neighbour in the lane)
    r_minilm: np.ndarray
    r_bge: np.ndarray
    kocc_visual: np.ndarray  # k-occurrence (float, 0 = never in a top-10 list)
    kocc_title: np.ndarray  # MiniLM + bge
    tc_freq: np.ndarray  # catalogue listings sharing the title_core (0 = no title_core)
    burst: np.ndarray  # max products sharing an exact pHash of the product's photos (NaN = no hash)
    codes: list  # frozenset of model codes of the raw title
    tfidf: object = None  # scipy.sparse CSR (L2-normalised rows) or None

    def rows(self, ids) -> np.ndarray:
        """Row of each id (-1 when unknown)."""
        ids = np.asarray(ids, dtype=np.int64)
        if not len(self.pids):
            return np.full(len(ids), -1, dtype=np.int64)
        pos = np.clip(np.searchsorted(self.pids, ids), 0, len(self.pids) - 1)
        return np.where(self.pids[pos] == ids, pos, -1).astype(np.int64)


def r_from_sums(n: np.ndarray, s: np.ndarray, floor: float, k: int = K) -> np.ndarray:
    """``r(x)`` from the count and sum of the cosines of x's top-k neighbours; missing slots count ``floor``.
    NaN when x has no neighbour at all. Pure."""
    n = np.asarray(n, dtype=np.float64)
    s = np.asarray(s, dtype=np.float64)
    with np.errstate(invalid="ignore"):
        r = (s + np.maximum(k - n, 0.0) * floor) / k
    return np.where(n > 0, r, np.nan)


def csls(cos, ra, rb) -> np.ndarray:
    """``2·cos − r(a) − r(b)``; NaN if any term is missing. Pure."""
    return 2.0 * np.asarray(cos, dtype=np.float64) - np.asarray(ra, dtype=np.float64) - np.asarray(rb, dtype=np.float64)


def _side(arr: np.ndarray, rows: np.ndarray) -> np.ndarray:
    a = np.r_[np.asarray(arr, dtype=np.float64), np.nan]
    return a[np.where(rows >= 0, rows, -1)]


def row_cosine(X, ia: np.ndarray, ib: np.ndarray, chunk: int = 200_000) -> np.ndarray:
    """Row-wise dot product of two sets of rows of an L2-normalised sparse matrix (NaN for -1 rows)."""
    out = np.full(len(ia), np.nan)
    ok = (ia >= 0) & (ib >= 0)
    idx = np.flatnonzero(ok)
    for s in range(0, len(idx), chunk):
        j = idx[s: s + chunk]
        out[j] = np.asarray(X[ia[j]].multiply(X[ib[j]]).sum(axis=1)).ravel()
    return out


def pair_features_v2(pairs: pd.DataFrame, ps: ProductStats) -> pd.DataFrame:
    """``FEATURES_V2`` for the rows of a ``features.PAIR_COLUMNS`` frame (same index). Pure given ``ps``."""
    pa = pairs["pid_a"].to_numpy(dtype=np.int64)
    pb = pairs["pid_b"].to_numpy(dtype=np.int64)
    ra, rb = ps.rows(pa), ps.rows(pb)
    f: dict[str, np.ndarray] = {}
    for lane, attr in (("visual", "r_visual"), ("minilm", "r_minilm"), ("bge", "r_bge")):
        cos = pairs[LANES[lane][0]].to_numpy(dtype=np.float64)
        f[f"csls_{lane}"] = csls(cos, _side(getattr(ps, attr), ra), _side(getattr(ps, attr), rb))
    has_vis = np.isfinite(pairs["visual_cos"].to_numpy(dtype=np.float64))
    kva, kvb = _side(ps.kocc_visual, ra), _side(ps.kocc_visual, rb)
    f["kocc_vis_max"] = np.where(has_vis, np.log1p(np.fmax(kva, kvb)), np.nan)
    f["kocc_vis_min"] = np.where(has_vis, np.log1p(np.fmin(kva, kvb)), np.nan)
    kta, ktb = _side(ps.kocc_title, ra), _side(ps.kocc_title, rb)
    f["kocc_title_max"] = np.log1p(np.fmax(kta, ktb))
    f["kocc_title_min"] = np.log1p(np.fmin(kta, ktb))
    if ps.tfidf is not None:
        f["title_tfidf_cos"] = row_cosine(ps.tfidf, ra, rb)
    else:
        f["title_tfidf_cos"] = np.full(len(pa), np.nan)
    fa, fb = _side(ps.tc_freq, ra), _side(ps.tc_freq, rb)
    f["tc_freq_max"] = np.log1p(np.fmax(fa, fb))
    f["tc_freq_min"] = np.log1p(np.fmin(fa, fb))
    empty = frozenset()
    ca = [ps.codes[i] if i >= 0 else empty for i in ra]
    cb = [ps.codes[i] if i >= 0 else empty for i in rb]
    f["model_code_conflict"] = np.array([float(bool(a) and bool(b) and not (a & b)) for a, b in zip(ca, cb)])
    f["model_code_shared"] = np.array([float(bool(a & b)) for a, b in zip(ca, cb)])
    ba, bb = _side(ps.burst, ra), _side(ps.burst, rb)
    f["img_burst_max"] = np.log1p(np.maximum(ba, bb))  # NaN unless both sides have a photo hash
    f["img_burst_min"] = np.log1p(np.minimum(ba, bb))
    out = pd.DataFrame({k: f[k].astype(np.float32) for k in FEATURES_V2})
    out.index = pairs.index
    return out


# =============================================================================
# Loaders (read-only; aggregates computed by Postgres)
# =============================================================================
def _q(sql: str, params=None):
    from django.db import connection

    with connection.cursor() as cur:
        cur.execute(sql, params or [])
        return cur.fetchall()


def load_lane_aggregates(build_version: str | None = None) -> dict[str, dict]:
    """Per lane: {pid: (n, sum)} of the owner's top-K neighbours and {pid: k-occurrence}."""
    where = "AND build_version = %s" if build_version else ""
    params = [build_version] if build_version else []
    out = {}
    for lane, (col, key, _floor) in LANES.items():
        own = _q(f"""
            SELECT x, count(*), sum(c) FROM (
              SELECT pid_a AS x, {col} AS c FROM candidate_pairs
               WHERE NOT same_supplier AND {col} IS NOT NULL
                 AND COALESCE((lane_ranks->'{key}'->>0)::int, 0) BETWEEN 1 AND {K} {where}
              UNION ALL
              SELECT pid_b, {col} FROM candidate_pairs
               WHERE NOT same_supplier AND {col} IS NOT NULL
                 AND COALESCE((lane_ranks->'{key}'->>1)::int, 0) BETWEEN 1 AND {K} {where}) e
            GROUP BY x""", params + params)
        occ = _q(f"""
            SELECT x, count(*) FROM (
              SELECT pid_b AS x FROM candidate_pairs
               WHERE NOT same_supplier AND COALESCE((lane_ranks->'{key}'->>0)::int, 0) BETWEEN 1 AND {K} {where}
              UNION ALL
              SELECT pid_a FROM candidate_pairs
               WHERE NOT same_supplier AND COALESCE((lane_ranks->'{key}'->>1)::int, 0) BETWEEN 1 AND {K} {where}) e
            GROUP BY x""", params + params)
        out[lane] = {"own": {int(x): (int(n), float(s)) for x, n, s in own}, "occ": {int(x): int(n) for x, n in occ}}
    return out


def load_product_stats(pids_needed, lane_aggs: dict | None = None, *, fit_tfidf: bool = True,
                       build_version: str | None = None) -> ProductStats:
    """``ProductStats`` for ``pids_needed`` (TF-IDF fitted on the titles of every active sellable listing)."""
    from saturation_engine.services.clustering_v2.bands import model_codes

    pids = np.array(sorted({int(p) for p in pids_needed}), dtype=np.int64)
    aggs = lane_aggs if lane_aggs is not None else load_lane_aggregates(build_version)

    def r_of(lane):
        own = aggs[lane]["own"]
        n = np.array([own.get(int(p), (0, 0.0))[0] for p in pids], dtype=np.float64)
        s = np.array([own.get(int(p), (0, 0.0))[1] for p in pids], dtype=np.float64)
        return r_from_sums(n, s, LANES[lane][2])

    kv = np.array([aggs["visual"]["occ"].get(int(p), 0) for p in pids], dtype=np.float64)
    kt = np.array([aggs["minilm"]["occ"].get(int(p), 0) + aggs["bge"]["occ"].get(int(p), 0) for p in pids],
                  dtype=np.float64)
    freq = dict(_q("""SELECT title_core, count(*) FROM products
                      WHERE is_active AND listing_kind = 'PRODUCT' AND COALESCE(title_core, '') <> ''
                      GROUP BY 1"""))
    info = {int(p): (t, c, tc) for p, t, c, tc in _q(
        "SELECT product_id, COALESCE(title, ''), COALESCE(title_clean, title, ''), COALESCE(title_core, '') "
        "FROM products WHERE product_id = ANY(%s)", [pids.tolist()])}
    tc_freq = np.array([float(freq.get(info.get(int(p), ("", "", ""))[2], 0)) if info.get(int(p), ("", "", ""))[2]
                        else 0.0 for p in pids], dtype=np.float64)
    codes = [model_codes(info.get(int(p), ("", "", ""))[0]) for p in pids]
    burst_rows = dict(_q("""
        WITH h AS (SELECT phash, count(DISTINCT product_id) AS n FROM image_hashes
                   WHERE status = 'OK' AND phash IS NOT NULL GROUP BY phash)
        SELECT ih.product_id, max(h.n) FROM image_hashes ih JOIN h ON h.phash = ih.phash
        WHERE ih.status = 'OK' AND ih.product_id = ANY(%s) GROUP BY ih.product_id""", [pids.tolist()]))
    burst = np.array([float(burst_rows[int(p)]) if int(p) in burst_rows else np.nan for p in pids], dtype=np.float64)
    tfidf = None
    if fit_tfidf:
        tfidf = fit_title_tfidf(pids, {int(p): v[1] for p, v in info.items()})
    return ProductStats(pids=pids, r_visual=r_of("visual"), r_minilm=r_of("minilm"), r_bge=r_of("bge"),
                        kocc_visual=kv, kocc_title=kt, tc_freq=tc_freq, burst=burst, codes=codes, tfidf=tfidf)


def fit_title_tfidf(pids: np.ndarray, titles_of: dict[int, str], n_features: int = 2 ** 20, chunk: int = 20_000):
    """Char 3–5-gram TF-IDF (hashing, sublinear tf, smooth idf as scikit-learn) with the document frequencies of every
    active sellable listing's title, accumulated in chunks (bounded memory); returns the L2-normalised rows of ``pids``
    (CSR)."""
    import scipy.sparse as sp
    from sklearn.feature_extraction.text import HashingVectorizer
    from sklearn.preprocessing import normalize

    hv = HashingVectorizer(analyzer="char_wb", ngram_range=(3, 5), n_features=n_features, alternate_sign=False,
                           norm=None, lowercase=True)
    df = np.zeros(n_features, dtype=np.int64)
    n_docs = 0
    from django.db import connection

    with connection.cursor() as cur:
        cur.execute("""SELECT COALESCE(title_clean, title, '') FROM products
                       WHERE is_active AND listing_kind = 'PRODUCT'""")
        while True:
            rows = cur.fetchmany(chunk)
            if not rows:
                break
            X = hv.transform([r[0] for r in rows]).tocsc()
            df += np.diff(X.indptr)
            n_docs += len(rows)
            del X, rows
    idf = np.log((1.0 + n_docs) / (1.0 + df)) + 1.0
    X = hv.transform([titles_of.get(int(p), "") for p in pids]).tocsr()
    X.data = 1.0 + np.log(X.data)  # sublinear tf
    X = X @ sp.diags(idf)
    return normalize(X, norm="l2", copy=False).tocsr()
