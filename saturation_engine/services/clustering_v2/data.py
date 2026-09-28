"""Database loaders for clustering v2 (read-only; raw SQL, numpy arrays).

Tables owned by other branches (``pair_judgments`` from ``feat/pair-judge``,
``product_concepts``/``concepts`` from ``feat/concept-v2``) are read with raw SQL
guarded by ``to_regclass`` (same convention as D-104 / D-112): if a table is
missing the loader returns nothing and the pipeline degrades gracefully.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass

import numpy as np
from django.db import connection

from saturation_engine.services import labels_common
from saturation_engine.services.saturation_metrics import ELIGIBLE_LISTING_KINDS

from .bands import PairTable

log = logging.getLogger(__name__)


def table_exists(name: str) -> bool:
    with connection.cursor() as cur:
        cur.execute("SELECT to_regclass(%s) IS NOT NULL", [name])
        return bool(cur.fetchone()[0])


def _raw_connection():
    connection.ensure_connection()
    return connection.connection


# =============================================================================
# Catalog (the node universe)
# =============================================================================
@dataclass
class Catalog:
    """Active, sellable listings (``is_active`` and ``listing_kind`` in ELIGIBLE_LISTING_KINDS),
    sorted by product_id; the row index is the graph node id."""

    pids: np.ndarray  # int64 sorted
    suppliers: np.ndarray  # int64, -1 = NULL
    title: np.ndarray  # object
    title_clean: np.ndarray
    title_core: np.ndarray
    price: np.ndarray  # float64, NaN = NULL / <= 0
    has_image_url: np.ndarray  # bool
    has_visual: np.ndarray  # bool
    n_images: np.ndarray  # int64
    sellable: np.ndarray  # bool (always True for the default universe)
    #: supplier identity per node (``supplier_groups.group_id``; -1 = NULL). Defaults to ``suppliers`` (every
    #: account is its own identity) until :func:`apply_supplier_identity` maps it (D-221).
    identities: np.ndarray | None = None
    identity_version: str | None = None
    #: the main photo of the listing is a placeholder ("PRODUCTO PRIVADO", "imagen no disponible", a logo; bool per
    #: node). None = not loaded; only bands-v3 needs it (:func:`attach_placeholder_images`, D-331)
    placeholder_image: np.ndarray | None = None

    def __post_init__(self) -> None:
        if self.identities is None:
            self.identities = np.asarray(self.suppliers, dtype=np.int64).copy()

    def __len__(self) -> int:
        return len(self.pids)

    def node_of(self, ids) -> np.ndarray:
        ids = np.asarray(ids, dtype=np.int64)
        if len(self.pids) == 0:
            return np.full(len(ids), -1, dtype=np.int64)
        pos = np.searchsorted(self.pids, ids)
        pos = np.clip(pos, 0, len(self.pids) - 1)
        return np.where(self.pids[pos] == ids, pos, -1).astype(np.int64)

    @classmethod
    def from_records(cls, rows: list[dict]) -> "Catalog":
        rows = sorted(rows, key=lambda r: r["product_id"])

        def col(key, default=None):
            return [r.get(key, default) for r in rows]

        price = np.array([np.nan if (p is None or float(p) <= 0) else float(p) for p in col("price")], dtype=float)
        return cls(
            pids=np.array(col("product_id"), dtype=np.int64),
            suppliers=np.array([-1 if s is None else int(s) for s in col("supplier_id")], dtype=np.int64),
            title=np.array([t or "" for t in col("title", "")], dtype=object),
            title_clean=np.array([t or r.get("title") or "" for t, r in zip(col("title_clean"), rows)], dtype=object),
            title_core=np.array([t or "" for t in col("title_core", "")], dtype=object),
            price=price,
            has_image_url=np.array([bool(x) for x in col("has_image_url", True)], dtype=bool),
            has_visual=np.array([bool(x) for x in col("has_visual", True)], dtype=bool),
            n_images=np.array([int(x or 0) for x in col("n_images", 1)], dtype=np.int64),
            sellable=np.ones(len(rows), dtype=bool),
            # optional "identity" per row (supplier identity, D-221); default: the account itself
            identities=np.array([-1 if r.get("supplier_id") is None else int(r.get("identity", r["supplier_id"]))
                                 for r in rows], dtype=np.int64),
            placeholder_image=(np.array([bool(r.get("placeholder_image", False)) for r in rows], dtype=bool)
                               if any("placeholder_image" in r for r in rows) else None),
        )


def load_catalog(limit: int | None = None, created_before=None) -> Catalog:
    """Active sellable listings; ``created_before`` (aware datetime) keeps only the listings loaded up to
    that instant, so a build over a catalogue that the loader keeps growing is a consistent snapshot: the
    listings loaded after the visual embeddings, title embeddings and ``candidate_pairs`` would otherwise
    enter as unpaired singletons without visual (H-270, D-240)."""
    lim = f"LIMIT {int(limit)}" if limit else ""
    cutoff = "AND p.created_at <= %s" if created_before is not None else ""
    params: list = [list(ELIGIBLE_LISTING_KINDS)] + ([created_before] if created_before is not None else [])
    sql = f"""
        SELECT p.product_id, p.supplier_id, COALESCE(p.title, ''), COALESCE(p.title_clean, p.title, ''),
               COALESCE(p.title_core, ''),
               CASE WHEN p.sale_price > 0 THEN p.sale_price::float8 END,
               (p.url_image_s3 IS NOT NULL AND p.url_image_s3 <> ''),
               (e.embedding_visual IS NOT NULL),
               COALESCE(i.n, 0)
        FROM products p
        LEFT JOIN product_embeddings e ON e.product_id = p.product_id
        LEFT JOIN (SELECT product_id, count(*) AS n FROM product_images GROUP BY product_id) i
               ON i.product_id = p.product_id
        WHERE p.is_active AND p.listing_kind = ANY(%s) {cutoff}
        ORDER BY p.product_id {lim}
    """
    with connection.cursor() as cur:
        cur.execute(sql, params)
        rows = cur.fetchall()
    return Catalog(
        pids=np.array([r[0] for r in rows], dtype=np.int64),
        suppliers=np.array([-1 if r[1] is None else r[1] for r in rows], dtype=np.int64),
        title=np.array([r[2] for r in rows], dtype=object),
        title_clean=np.array([r[3] for r in rows], dtype=object),
        title_core=np.array([r[4] for r in rows], dtype=object),
        price=np.array([np.nan if r[5] is None else r[5] for r in rows], dtype=np.float64),
        has_image_url=np.array([bool(r[6]) for r in rows], dtype=bool),
        has_visual=np.array([bool(r[7]) for r in rows], dtype=bool),
        n_images=np.array([int(r[8]) for r in rows], dtype=np.int64),
        sellable=np.ones(len(rows), dtype=bool),
    )


def attach_placeholder_images(cat: Catalog, placeholders: dict[int, str] | None = None) -> dict:
    """Fill ``cat.placeholder_image`` (the main photo of the listing is a placeholder) with
    ``image_duplicates.placeholder_main_images`` — the H-150/H-152 detection of the review queue: ``PRIVADO.png`` and
    the other placeholder file names, a flat pHash, a known placeholder pHash, or a pHash shared by >= 6 products with
    incoherent titles; without the under-3-KB rule of the queue (H-361). Read-only. Returns counters by reason
    (bands-v3, D-331)."""
    from saturation_engine.services import image_duplicates as dup

    # small_files=False: a main photo under 3 KB is usually a real thumbnail (H-361)
    found = (dup.placeholder_main_images(cat.pids.tolist(), small_files=False) if placeholders is None
             else placeholders)
    flag = np.zeros(len(cat), dtype=bool)
    if found and len(cat):
        ids = np.array(sorted(found), dtype=np.int64)
        nodes = cat.node_of(ids)
        flag[nodes[nodes >= 0]] = True
    cat.placeholder_image = flag
    by_reason: dict[str, int] = {}
    for pid, why in found.items():
        by_reason[why] = by_reason.get(why, 0) + 1
    return {"placeholder_images": int(flag.sum()), "by_reason": dict(sorted(by_reason.items()))}


def map_identities(suppliers: np.ndarray, group_of: dict[int, int]) -> np.ndarray:
    """``suppliers`` (int64, -1 = NULL) mapped to their identity (``group_of``; unmapped = the account). Pure."""
    s = np.asarray(suppliers, dtype=np.int64)
    if not group_of or not len(s):
        return s.copy()
    keys = np.array(sorted(group_of), dtype=np.int64)
    vals = np.array([group_of[int(k)] for k in keys.tolist()], dtype=np.int64)
    pos = np.clip(np.searchsorted(keys, s), 0, len(keys) - 1)
    hit = (keys[pos] == s) & (s >= 0)
    return np.where(hit, vals[pos], s)


def apply_supplier_identity(cat: Catalog, version: str | None, group_of: dict[int, int] | None = None) -> dict:
    """Map ``cat.identities`` with ``supplier_groups`` of ``version`` (None = accounts). Returns counters."""
    from saturation_engine.services import supplier_identity as si

    group_of = si.load_group_map(version) if group_of is None and version else (group_of or {})
    cat.identities = map_identities(cat.suppliers, group_of)
    cat.identity_version = version
    ok = cat.suppliers >= 0
    accounts = np.unique(cat.suppliers[ok])
    idents = np.unique(cat.identities[ok])
    return {"version": version, "accounts_in_universe": int(len(accounts)),
            "identities_in_universe": int(len(idents)),
            "accounts_grouped_in_universe": int(sum(1 for s in accounts.tolist() if s in group_of))}


# =============================================================================
# Candidate pairs
# =============================================================================
_PAIR_COLS = (
    "pid_a", "pid_b", "COALESCE(supplier_a, -1)", "COALESCE(supplier_b, -1)", "same_supplier::int",
    "COALESCE(visual_cos, 'NaN')", "COALESCE(title_cos_minilm, 'NaN')", "COALESCE(title_cos_bge, 'NaN')",
    "title_core_equal::int", "COALESCE(token_jaccard, 'NaN')", "COALESCE(price_ratio, 'NaN')",
    "COALESCE(phash_min_hamming::float8, 'NaN')", "COALESCE(rank_visual, 0)",
)


def load_pair_table(catalog: Catalog | None = None, build_version: str | None = None,
                    chunk: int = 100_000) -> tuple[PairTable, dict]:
    """All ``candidate_pairs`` (optionally of one build) whose both ends are in the catalog."""
    where = []
    params: list = []
    if build_version:
        where.append("build_version = %s")
        params.append(build_version)
    sql = (f"SELECT {', '.join(c + '::float8' for c in _PAIR_COLS)} FROM candidate_pairs "
           + (("WHERE " + " AND ".join(where)) if where else "") + " ORDER BY pid_a, pid_b")
    parts: list[np.ndarray] = []
    raw = _raw_connection()
    import psycopg

    with psycopg.Cursor(raw) as cur:
        cur.execute(sql, params or None)
        while True:
            rows = cur.fetchmany(chunk)
            if not rows:
                break
            parts.append(np.array(rows, dtype=np.float64))
    arr = np.concatenate(parts) if parts else np.zeros((0, len(_PAIR_COLS)), dtype=np.float64)
    del parts
    info = {"n_loaded": int(len(arr))}
    if catalog is not None and len(arr):
        keep = (catalog.node_of(arr[:, 0].astype(np.int64)) >= 0) & (catalog.node_of(arr[:, 1].astype(np.int64)) >= 0)
        arr = arr[keep]
    info["n_in_universe"] = int(len(arr))
    pt = PairTable(
        pid_a=arr[:, 0].astype(np.int64), pid_b=arr[:, 1].astype(np.int64),
        supplier_a=arr[:, 2].astype(np.int64), supplier_b=arr[:, 3].astype(np.int64),
        same_supplier=arr[:, 4] > 0.5,
        visual_cos=arr[:, 5].copy(), title_cos_minilm=arr[:, 6].copy(), title_cos_bge=arr[:, 7].copy(),
        title_core_equal=arr[:, 8] > 0.5, token_jaccard=arr[:, 9].copy(), price_ratio=arr[:, 10].copy(),
        phash_min_hamming=arr[:, 11].copy(), rank_visual=arr[:, 12].astype(np.int32),
    )
    return pt, info


def _pair_keys(a: np.ndarray, b: np.ndarray, base: int) -> np.ndarray:
    return np.asarray(a, dtype=np.int64) * np.int64(base) + np.asarray(b, dtype=np.int64)


def match_pair_scores(pt: PairTable, pid_a: np.ndarray, pid_b: np.ndarray, p_same: np.ndarray) -> np.ndarray:
    """``p_same`` aligned to the rows of ``pt`` (NaN where the pair has no score). Pure."""
    out = np.full(len(pt), np.nan)
    if not len(pt) or not len(pid_a):
        return out
    base = int(max(int(pt.pid_b.max()), int(np.max(pid_b)), int(pt.pid_a.max()), int(np.max(pid_a)))) + 1
    if base > 3_000_000_000:  # int64 key would overflow: fall back to a dict
        look = {(int(x), int(y)): float(p) for x, y, p in zip(pid_a.tolist(), pid_b.tolist(), p_same.tolist())}
        return np.array([look.get((int(x), int(y)), np.nan) for x, y in zip(pt.pid_a.tolist(), pt.pid_b.tolist())])
    ks = _pair_keys(pid_a, pid_b, base)
    order = np.argsort(ks, kind="stable")
    ks, ps = ks[order], np.asarray(p_same, dtype=np.float64)[order]
    kq = _pair_keys(pt.pid_a, pt.pid_b, base)
    pos = np.clip(np.searchsorted(ks, kq), 0, len(ks) - 1)
    hit = ks[pos] == kq
    out[hit] = ps[pos[hit]]
    return out


def load_pair_scores(pt: PairTable, model_version: str, features_version: str | None = None,
                     chunk: int = 200_000, pairs_build: str | None = None) -> tuple[np.ndarray, dict]:
    """``pair_scores.p_same`` of one scorer version aligned to ``pt`` (D-145 (5)).

    Rows whose ``features_version`` differs from ``features_version`` (when given) are ignored and
    counted: a score computed from other features is not the calibrated probability of this
    version. Missing table / version -> all NaN and the reason in the info dict.

    Provenance (D-164, D-172): among the matched rows, those computed on another
    ``candidate_pairs`` build (``pairs_build_version``) or without provenance are counted
    (``n_rows_other_pairs_build`` / ``n_rows_unknown_pairs_build``) for a warning; they are used.
    """
    from saturation_engine.services.pair_scorer import provenance

    info: dict = {"model_version": model_version, "features_version_expected": features_version,
                  "available": table_exists("pair_scores"), "n_rows": 0, "n_rows_other_features": 0,
                  "n_matched": 0}
    if not info["available"] or not len(pt):
        return np.full(len(pt), np.nan), info
    has_prov = provenance.available()
    prov_col = "pairs_build_version" if has_prov else "NULL::text"
    raw = _raw_connection()
    import psycopg

    parts: list[np.ndarray] = []
    builds: list[str | None] = []
    with psycopg.Cursor(raw) as cur:
        cur.execute(
            "SELECT pid_a::float8, pid_b::float8, p_same::float8, "
            "(CASE WHEN %s::text IS NULL OR features_version = %s::text THEN 1 ELSE 0 END)::float8, "
            f"{prov_col} FROM pair_scores WHERE model_version = %s",
            [features_version, features_version, model_version],
        )
        while True:
            rows = cur.fetchmany(chunk)
            if not rows:
                break
            parts.append(np.array([r[:4] for r in rows], dtype=np.float64))
            builds.extend(r[4] for r in rows)
    arr = np.concatenate(parts) if parts else np.zeros((0, 4), dtype=np.float64)
    info["n_rows"] = int(len(arr))
    ok = arr[:, 3] > 0.5
    info["n_rows_other_features"] = int((~ok).sum())
    arr = arr[ok]
    builds_ok = [b for b, keep in zip(builds, ok.tolist()) if keep]
    p = match_pair_scores(pt, arr[:, 0].astype(np.int64), arr[:, 1].astype(np.int64), arr[:, 2])
    info["n_matched"] = int((~np.isnan(p)).sum())
    info["provenance_available"] = has_prov
    if has_prov:
        # which rows were matched: align a row index the same way as p_same
        pos = match_pair_scores(pt, arr[:, 0].astype(np.int64), arr[:, 1].astype(np.int64),
                                np.arange(len(arr), dtype=np.float64))
        used = [builds_ok[int(i)] for i in pos[~np.isnan(pos)].tolist()]
        info.update(provenance.summarize(used, provenance.current_pairs_builds(pairs_build)))
    return p, info


# =============================================================================
# Human labels, cached judge verdicts, concepts, bge vectors
# =============================================================================
def load_trusted_labels() -> dict[tuple[int, int], tuple[str, str]]:
    """``{(a, b): (etiqueta, fuente)}`` de ``pair_labels`` con las fuentes de confianza HUMAN y CLAUDE.

    Precedencia HUMAN > CLAUDE (no «la más reciente»); dentro de cada fuente, la etiqueta más
    reciente del par; UNSURE no tapa una etiqueta decisiva de la otra fuente (D-190, D-191).
    """
    return labels_common.load_trusted_labels()


def load_human_labels() -> dict[tuple[int, int], str]:
    """Etiqueta de confianza por par (HUMAN > CLAUDE, :func:`load_trusted_labels`); UNSURE se conserva
    si ninguna fuente decide (las bandas la ignoran). El nombre se mantiene por compatibilidad."""
    return {k: lab for k, (lab, _src) in load_trusted_labels().items()}


def load_judgment_rows() -> list[dict]:
    """All rows of ``pair_judgments`` (any model / mode / prompt) — the judge cache (with ``input_hash``)."""
    if not table_exists("pair_judgments"):
        return []
    with connection.cursor() as cur:
        cur.execute(
            "SELECT pid_a, pid_b, mode, model, prompt_version, relation, confidence, evidence, latency_s, "
            "EXTRACT(EPOCH FROM created_at), input_hash FROM pair_judgments ORDER BY id"
        )
        rows = cur.fetchall()
    out = []
    for r in rows:
        ev = r[7]
        if isinstance(ev, str):
            import json

            try:
                ev = json.loads(ev)
            except ValueError:
                ev = {}
        out.append({"pid_a": r[0], "pid_b": r[1], "mode": r[2], "model": r[3], "prompt_version": r[4],
                    "relation": r[5], "confidence": r[6], "evidence": ev or {}, "latency_s": r[8],
                    "created_ts": float(r[9] or 0.0), "input_hash": r[10] or None})
    return out


def fresh_judgment_rows(rows: list[dict]) -> tuple[list[dict], dict]:
    """Keep the cached verdicts whose ``input_hash`` matches the listings as they are now (H-193).

    The hash is recomputed from the current products (``pair_judge.judge_input_hash`` over the two
    ``ListingView`` + prompt version + mode + model, D-171). A row without hash (NULL: written
    before migration 0022 and not verifiable) or with another hash (a title, price, description,
    image... changed after the verdict) is dropped: the pair stays GRAY and a live run asks the
    judge again, which overwrites the row. Returns ``(fresh_rows, counters)``.
    """
    info = {"n_checked": len(rows), "n_fresh": 0, "n_stale": 0, "n_no_hash": 0, "n_product_missing": 0}
    if not rows:
        return [], info
    from saturation_engine.services import pair_judge as pj

    views = pj.listing_views({int(r["pid_a"]) for r in rows} | {int(r["pid_b"]) for r in rows})
    fresh: list[dict] = []
    for r in rows:
        if not r.get("input_hash"):
            info["n_no_hash"] += 1
            continue
        va, vb = views.get(int(r["pid_a"])), views.get(int(r["pid_b"]))
        if va is None or vb is None:
            info["n_product_missing"] += 1
            continue
        if pj.judge_input_hash(va, vb, r["prompt_version"], r["mode"], r["model"]) != r["input_hash"]:
            info["n_stale"] += 1
            continue
        fresh.append(r)
    info["n_fresh"] = len(fresh)
    return fresh, info


@dataclass
class ConceptInfo:
    key: str  # grouping key: real concept_key or "dominio:concepto"
    real_key: str | None  # concepts.concept_key when it exists
    dominio_uso: str | None
    name: str | None


def load_concepts(pids: np.ndarray) -> dict[int, ConceptInfo]:
    """Concept of each product from ``product_concepts`` (feat/concept-v2), if the table exists."""
    if not table_exists("product_concepts"):
        return {}
    has_concepts = table_exists("concepts")
    join = "LEFT JOIN concepts c ON c.concept_key = pc.concept_key" if has_concepts else ""
    canon = "c.nombre_canonico" if has_concepts else "NULL"
    real = "c.concept_key" if has_concepts else "NULL"
    with connection.cursor() as cur:
        cur.execute(
            f"""
            SELECT pc.product_id, {real}, pc.dominio_uso, COALESCE({canon}, pc.concepto)
            FROM product_concepts pc {join}
            WHERE pc.product_id = ANY(%s) AND COALESCE(pc.es_producto_vendible, true)
            """,
            [[int(x) for x in pids]],
        )
        rows = cur.fetchall()
    from saturation_engine.services.concept_extractor import CONCEPTO_SIN_IDENTIFICAR
    from saturation_engine.services.concept_taxonomy import DOMINIO_FALLBACK

    out = {}
    for pid, real_key, dom, name in rows:
        name = (name or "").strip().lower() or None
        if not real_key and (name == CONCEPTO_SIN_IDENTIFICAR or dom == DOMINIO_FALLBACK):
            # "no concept" for canonicalize_concepts (it unlinks both): a shared key
            # "dominio:sin identificar" forced every unidentified product of a domain into one
            # family (review 2, H-182)
            continue
        if real_key:
            key = str(real_key)
        elif name:
            key = f"{dom or '?'}:{name}"
        else:
            continue
        out[int(pid)] = ConceptInfo(key=key, real_key=real_key, dominio_uso=dom, name=name)
    return out


def load_bge(pids: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """bge-m3 title vectors of ``pids`` (L2-normalised) -> (ids, matrix)."""
    from saturation_engine.services.retrieval import fetch_vectors, l2_normalize

    if not len(pids) or not table_exists("product_title_embeddings"):
        return np.zeros(0, dtype=np.int64), np.zeros((0, 1024), dtype=np.float32)
    ids, mat = fetch_vectors(
        "SELECT product_id, emb_bge FROM product_title_embeddings "
        "WHERE emb_bge IS NOT NULL AND product_id = ANY(%s) ORDER BY product_id",
        [[int(x) for x in pids]],
        1024,
    )
    return ids, l2_normalize(mat) if len(ids) else mat
