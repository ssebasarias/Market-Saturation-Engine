"""Candidatos y entregables de ``cv2.7`` con ``bands-v4`` sin reconstruir el build (agente-bandas-3, D-380…D-382).

    py scripts/analysis/bands_v4_impacto.py snapshot --build cv2.7     # 1) foto: universo, pares cambiados, aristas
    py scripts/analysis/bands_v4_impacto.py report --build cv2.7       # 2) particiones v3 (repetida) y v4
    py scripts/analysis/bands_v4_winners.py snapshot --build cv2.7     # 3) foto: pares del modelo de ganadores
    py scripts/analysis/bands_v4_winners.py report --build cv2.7       # 4) este informe

Repite el modelo de ganadores (``winners_v2.scoring.score_build``, ``wv2.4`` con los parámetros de ``cv2.7``: π 0.6897,
``--q-logit-shift 1.73``, ``p_same`` de ``ps2``) sobre las dos particiones de ``bands_v4_impacto.py``:

* ``bands-v3``: la partición de ``cv2.7`` repetida con sus aristas guardadas, con las bandas guardadas de sus pares;
* ``bands-v4``: la partición sin las aristas ``VISUAL_TITLE`` que ``bands-v4`` ya no acepta, con las bandas de ``bands-v4``
  en los pares que cambian (``VISUAL_TITLE`` → GRAY / ``SCORER_*`` / ``VISUAL_JACCARD``; ``PRICE_GAP`` misma foto →
  GRAY / ``SCORER_REJECT``).

Los dos lados usan los mismos datos de hoy (productos, etiquetas de confianza superpuestas como ``wv2.4``, caché del
juez), así que la diferencia es solo la de las bandas. Solo se puntúan los clústeres con k ≤ 2 que el cambio toca (su
composición difiere entre particiones o tienen un extremo de un par que cambia); los demás conservan su estado. Con el
prior ajustado a cada partición entera. Candidato = elegible y ``p_low`` ≥ 0.80 (el corte de ``cv2.7`` fue 0.80002: lo
fija ``lfdr_max`` 0.2, no el FDR). Entregable = candidato que pasa la puerta de ``ranking-v2m`` (representante
aproximado en las piezas nuevas, ver el informe).

Aproximaciones (dichas en el informe): el juez en vivo de un build nuevo no se simula; los clústeres no tocados
conservan su ``p_low`` aunque cambie el de sus vecinos (efecto de segundo orden); la ``join_method`` de un producto es la
de ``cv2.7``.
"""

from __future__ import annotations

import argparse
import json
import os
import pickle
import sys
import time
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

RAW = ROOT / "raw_data" / "bands-v4"
BANDS = ("ACCEPT", "SAME_SUPPLIER", "REJECT", "GRAY")
#: parámetros de ``score_winners_v2`` de ``cv2.7`` (docs/evidencia/2026-09-26-refresco-cv2.7.md §1)
WINNERS_ARGS = {"pi": 0.6897, "pair_scores_version": "ps2", "q_gray_logit_shift": 1.73}
P_CUT = 0.80


def _django():
    import django

    django.setup()
    from django.db import connection

    with connection.cursor() as cur:
        cur.execute("SET SESSION CHARACTERISTICS AS TRANSACTION READ ONLY")
    return connection


def _fetch_df(connection, sql, params, cols, chunk=200_000):
    import psycopg

    connection.ensure_connection()
    parts = []
    with psycopg.Cursor(connection.connection) as cur:
        cur.execute(sql, params)
        while True:
            rows = cur.fetchmany(chunk)
            if not rows:
                break
            parts.append(pd.DataFrame(rows, columns=cols))
    return pd.concat(parts, ignore_index=True) if parts else pd.DataFrame(columns=cols)


# =============================================================================
# snapshot (read-only)
# =============================================================================
def snapshot(build: str, out: Path) -> None:
    connection = _django()
    from saturation_engine.services.saturation_metrics import ELIGIBLE_LISTING_KINDS
    from saturation_engine.services.winners_v2 import config as wconfig
    from saturation_engine.services.winners_v2 import scoring as sc
    from saturation_engine.services.winners_v2.evidence import verdict_from_relation

    t0 = time.perf_counter()
    info = {"build": build, "taken_at": datetime.now().isoformat(timespec="seconds")}

    def say(msg):
        print(f"[{time.perf_counter() - t0:6.1f}s] {msg}", flush=True)

    # pairs of the winners model (the filter of scoring.load_build) with the signals of candidate_pairs, in slices of
    # pid_a so that libpq never holds more than ~0.4 M rows (the commit charge of the host is short, H-274)
    edges = [0, 150_000, 400_000, 700_000, 1_000_000, 1_300_000, 1_600_000, 1_850_000, 2_050_000, 10**12]
    parts = []
    for lo, hi in zip(edges[:-1], edges[1:]):
        p = _fetch_df(
            connection,
            """SELECT d.pid_a, d.pid_b, d.band, d.band_initial, d.reason, d.fused, d.band_source, d.p_same,
                      cp.visual_cos, cp.title_cos_minilm
               FROM pair_decisions d LEFT JOIN candidate_pairs cp ON cp.pid_a = d.pid_a AND cp.pid_b = d.pid_b
               WHERE d.build_version = %s AND d.pid_a >= %s AND d.pid_a < %s
                 AND NOT d.same_supplier AND d.band <> 'SAME_SUPPLIER'
                 AND (d.band <> 'REJECT' OR d.band_initial = 'GRAY' OR d.reason LIKE 'HUMAN%%')""",
            [build, lo, hi], ["pid_a", "pid_b", "band", "band_initial", "reason", "fused", "band_source", "p_same",
                              "visual_cos", "title_cos"])
        for c in ("band", "band_initial", "reason", "band_source"):
            p[c] = p[c].astype("category")
        for c in ("fused", "p_same", "visual_cos", "title_cos"):
            p[c] = pd.to_numeric(p[c], errors="coerce").astype("float64")
        p["pid_a"], p["pid_b"] = p["pid_a"].astype("int64"), p["pid_b"].astype("int64")
        parts.append(p)
        say(f"  pid_a en [{lo:,}, {hi:,}): {len(p):,} pares")
    w = pd.concat(parts, ignore_index=True)
    for c in ("band", "band_initial", "reason", "band_source"):
        w[c] = w[c].astype("category")
    del parts
    w.to_pickle(out / "winner_pairs.pkl")
    info["winner_pairs"] = {"n": len(w), "by_band": w["band"].value_counts().to_dict()}
    say(f"pares del modelo de ganadores: {info['winner_pairs']}")

    prod = _fetch_df(
        connection,
        f"""SELECT m.product_id, p.supplier_id, p.is_active, p.listing_kind, p.sale_price::float8,
                   p.suggested_price::float8, ({sc._STOCK_SQL})::float8 AS stock,
                   EXISTS (SELECT 1 FROM product_embeddings e WHERE e.product_id = p.product_id
                           AND e.embedding_visual IS NOT NULL), m.join_method, COALESCE(p.title_clean, p.title, ''),
                   (SELECT count(*) FROM product_images i WHERE i.product_id = p.product_id)
            FROM cluster_membership_v2 m JOIN products p ON p.product_id = m.product_id
            WHERE m.build_version = %s AND m.level = 'PRODUCT' ORDER BY m.product_id""",
        [build], ["pid", "supplier_id", "is_active", "listing_kind", "sale_price", "suggested_price", "stock",
                  "has_visual", "join_method", "title_clean", "n_images"])
    prod.to_pickle(out / "products.pkl")
    say(f"productos del universo: {len(prod):,}")
    sell = _fetch_df(connection,
                     "SELECT product_id, supplier_id FROM products WHERE is_active AND listing_kind = ANY(%s) "
                     "AND supplier_id IS NOT NULL", [list(ELIGIBLE_LISTING_KINDS)], ["pid", "supplier_id"])
    sell.to_pickle(out / "sellable.pkl")
    paired = _fetch_df(connection, "SELECT pid_a FROM candidate_pairs WHERE NOT same_supplier UNION "
                                   "SELECT pid_b FROM candidate_pairs WHERE NOT same_supplier", [], ["pid"])
    paired.to_pickle(out / "paired.pkl")
    say(f"vendibles hoy: {len(sell):,}; productos con algún par entre proveedores: {len(paired):,}")

    cfg = wconfig.merged(**WINNERS_ARGS)
    judged, seen = [], set()
    for a, b, bi, fz, rel, hv in sc._rows(
            """SELECT d.pid_a, d.pid_b, d.band_initial, d.fused, d.judge_relation, cp.visual_cos IS NOT NULL
               FROM pair_decisions d LEFT JOIN candidate_pairs cp ON cp.pid_a = d.pid_a AND cp.pid_b = d.pid_b
               WHERE d.build_version = %s AND NOT d.same_supplier AND d.judge_relation IS NOT NULL""", [build]):
        v = verdict_from_relation(rel, cfg)
        if v is not None:
            judged.append((bi, sc._f(fz), v, bool(hv)))
            seen.add((int(a), int(b)))
    judge = {k: v for k, v in sc._judge_verdicts(None, cfg).items() if v is not None and k not in seen}
    if judge:
        keys = list(judge)
        for a, b, bi, fz, hv in sc._rows(
                """SELECT d.pid_a, d.pid_b, d.band_initial, d.fused, cp.visual_cos IS NOT NULL FROM pair_decisions d
                   JOIN unnest(%s::bigint[], %s::bigint[]) AS k(a, b) ON d.pid_a = k.a AND d.pid_b = k.b
                   LEFT JOIN candidate_pairs cp ON cp.pid_a = d.pid_a AND cp.pid_b = d.pid_b
                   WHERE d.build_version = %s AND NOT d.same_supplier""",
                [[k[0] for k in keys], [k[1] for k in keys], build]):
            judged.append((bi, sc._f(fz), judge[(int(a), int(b))], bool(hv)))
    labels = {k: v for k, v in sc._trusted_verdicts(None).items() if v[0] is not None}
    with open(out / "winner_misc.pkl", "wb") as fh:
        pickle.dump({"judged": judged, "labels": labels}, fh)
    info["judged"] = len(judged)
    info["labels"] = dict(Counter(src for _v, src in labels.values()))
    say(f"pares juzgados para q: {len(judged)}; etiquetas de confianza decisivas: {info['labels']}")
    (out / "winners_snapshot.json").write_text(json.dumps(info, indent=2, ensure_ascii=False, default=str),
                                               encoding="utf-8")


def snapshot_value(build: str, out: Path, pids: list[int]) -> pd.DataFrame:
    """Listing rows of the value gate (``ranking.load_value_features`` without the cluster join) for ``pids``."""
    connection = _django()
    from saturation_engine.services.image_duplicates import placeholder_main_images
    from saturation_engine.services.winners_v2 import scoring as sc

    rows = _fetch_df(
        connection,
        f"""SELECT p.product_id, p.supplier_id, p.is_active, p.listing_kind, p.sale_price::float8,
                   p.suggested_price::float8, p.product_type,
                   CASE WHEN jsonb_typeof(p.raw_data->'variations') = 'array'
                        THEN jsonb_array_length(p.raw_data->'variations') ELSE 0 END,
                   ({sc._STOCK_SQL})::float8,
                   (SELECT COUNT(*) FROM product_images pi WHERE pi.product_id = p.product_id),
                   p.url_image_s3, p.raw_data->'gallery',
                   EXISTS (SELECT 1 FROM product_embeddings e WHERE e.product_id = p.product_id
                           AND e.embedding_visual IS NOT NULL),
                   (SELECT COUNT(*) FROM image_hashes h WHERE h.product_id = p.product_id AND h.status = 'OK'),
                   (SELECT COUNT(*) FROM image_hashes h WHERE h.product_id = p.product_id AND h.status <> 'OK'),
                   COALESCE(s.user_verified, FALSE), s.plan_name, p.title, p.hygiene_version,
                   (SELECT i.url FROM product_images i JOIN image_hashes hh ON hh.image_id = i.id
                    WHERE i.product_id = p.product_id AND hh.status = 'OK' ORDER BY i.is_main DESC, i.position LIMIT 1),
                   p.title_core, pc.product_id IS NOT NULL, pc.es_producto_vendible
            FROM unnest(%s::bigint[]) AS u(pid) JOIN products p ON p.product_id = u.pid
            LEFT JOIN suppliers s ON s.supplier_id = p.supplier_id
            LEFT JOIN product_concepts pc ON pc.product_id = p.product_id""",
        [sorted(int(p) for p in pids)],
        ["pid", "supplier_id", "is_active", "listing_kind", "sale", "sugg", "ptype", "nvar", "stock", "nimg", "url",
         "gallery", "vis", "h_ok", "h_bad", "verified", "plan", "title", "hyg", "good_url", "title_core", "has_concept",
         "concept_sellable"])
    marked = placeholder_main_images(rows["pid"].astype(int).tolist(), small_files=False)
    rows["placeholder"] = rows["pid"].map(lambda p: p in marked)
    rows.to_pickle(out / "value_rows.pkl")
    return rows


# =============================================================================
# report
# =============================================================================
class Partition:
    """One partition of the universe: cluster label per product, eligible identities and has_visual per cluster."""

    def __init__(self, name: str, pids: np.ndarray, labels: np.ndarray, prod: pd.DataFrame, ident: np.ndarray,
                 offset: int):
        self.name = name
        self.pids = pids
        self.labels = labels.astype(np.int64)
        self.offset = offset  # cluster ids of this partition = offset + label
        elig = prod["eligible"].to_numpy(dtype=bool)
        hv = prod["has_visual"].to_numpy(dtype=bool)
        df = pd.DataFrame({"l": self.labels, "id": ident, "e": elig, "hv": hv & elig})
        e = df[df["e"] & (df["id"] >= 0)]
        self.k = e.groupby("l")["id"].nunique().reindex(range(int(self.labels.max()) + 1), fill_value=0).to_numpy()
        self.hv = df.groupby("l")["hv"].any().reindex(range(int(self.labels.max()) + 1), fill_value=False).to_numpy()
        self.idents = {int(l): frozenset(int(x) for x in g["id"]) for l, g in e.groupby("l")}
        self.cluster_of = {int(p): offset + int(l) for p, l in zip(pids.tolist(), self.labels.tolist())}
        self.members = defaultdict(list)
        for i, l in enumerate(self.labels.tolist()):
            self.members[l].append(i)

    def population(self) -> list[tuple[int, bool]]:
        return [(int(k), bool(h)) for k, h in zip(self.k.tolist(), self.hv.tolist())]

    def visual_counts(self) -> list[int]:
        return [int(k) for k, h in zip(self.k.tolist(), self.hv.tolist()) if k >= 1 and h]

    def unit_suppliers(self) -> dict[int, frozenset]:
        return {self.offset + l: s for l, s in self.idents.items()}


def v4_overrides(ch: pd.DataFrame) -> dict[tuple[int, int], tuple]:
    """``{pair: (band, band_initial, reason)}`` of the pairs whose band bands-v4 changes."""
    out = {}
    for r in ch.itertuples(index=False):
        bi = r.rule_band_v4
        out[(int(r.pid_a), int(r.pid_b))] = (r.final_band_v4, bi, r.final_reason_v4)
    return out


def build_data(part: Partition, cids: list[int], prod: pd.DataFrame, pairs: pd.DataFrame, overrides: dict | None,
               extra: pd.DataFrame | None, sellable: dict, misc: dict, paired: frozenset, cfg: dict, pop, counts):
    """A ``BuildData`` for the clusters ``cids`` (labels of ``part``) as ``scoring.load_build`` builds it."""
    from saturation_engine.services.winners_v2 import scoring as sc
    from saturation_engine.services.winners_v2.evidence import GRAY, PairEvidence, fused_score

    pid_arr = part.pids
    clusters = {}
    member_pids = []
    for l in cids:
        cid = part.offset + l
        c = sc.ClusterRow(cluster_id=cid, canonical_title=None, representative_product_id=None, n_suppliers_stored=0,
                          n_listings_stored=len(part.members[l]))
        for i in part.members[l]:
            r = prod.iloc[i]
            sup = None if pd.isna(r.supplier_id) else int(r.supplier_id)
            c.members.append(sc.Member(int(r.pid), sup, bool(r.is_active), r.listing_kind,
                                       None if pd.isna(r.sale_price) else float(r.sale_price),
                                       None if pd.isna(r.suggested_price) else float(r.suggested_price),
                                       float(r.stock or 0), bool(r.has_visual), r.join_method,
                                       None if pd.isna(r.identity) else int(r.identity)))
            member_pids.append(int(r.pid))
        c.k, c.n_accounts = len(c.suppliers), len(c.accounts)
        prices = [m.sale_price for m in c.eligible_members if m.sale_price]
        c.price_min, c.price_max = (min(prices), max(prices)) if prices else (None, None)
        clusters[cid] = c
    mset = np.array(sorted(member_pids), dtype=np.int64)
    sel = pairs[np.isin(pairs["pid_a"].to_numpy(), mset) | np.isin(pairs["pid_b"].to_numpy(), mset)]
    raw = []
    for r in sel.itertuples(index=False):
        a, b = int(r.pid_a), int(r.pid_b)
        band, bi, reason = str(r.band), str(r.band_initial), str(r.reason)
        if overrides is not None and (a, b) in overrides:
            band, bi, reason = overrides[(a, b)]
        verdict = sc._decision_verdict(band, bi, reason)
        vis = None if pd.isna(r.visual_cos) else float(r.visual_cos)
        ttl = None if pd.isna(r.title_cos) else float(r.title_cos)
        fz = float(r.fused) if not pd.isna(r.fused) else fused_score(vis, ttl)
        bs = None if pd.isna(r.band_source) else str(r.band_source)
        raw.append((a, b, band, bi == GRAY, verdict, reason, vis, ttl, fz, sc._decision_source(verdict, reason, bs)))
    if extra is not None and len(extra):  # bands-v4: PRICE_GAP pairs that are no longer a rule REJECT
        ex = extra[np.isin(extra["pid_a"].to_numpy(), mset) | np.isin(extra["pid_b"].to_numpy(), mset)]
        for r in ex.itertuples(index=False):
            band, bi, reason = r.final_band_v4, r.rule_band_v4, r.final_reason_v4
            verdict = sc._decision_verdict(band, bi, reason)
            vis = None if pd.isna(r.visual_cos) else float(r.visual_cos)
            raw.append((int(r.pid_a), int(r.pid_b), band, bi == GRAY, verdict, reason, vis, None,
                        None if pd.isna(r.fused) else float(r.fused), sc._decision_source(verdict, reason, None)))
    # label overlay (wv2.4, D-321) from the snapshot of the trusted labels
    labels = misc["labels"]
    idx = {(x[0], x[1]): i for i, x in enumerate(raw)}
    mem = set(member_pids)
    for key, (verdict, src) in labels.items():
        if verdict not in ("SAME", "DIFFERENT") or not (key[0] in mem or key[1] in mem):
            continue
        i = idx.get(key)
        if i is None:
            # a labelled pair the loaded rows do not have (a rule REJECT): added as load_build does (its band_initial
            # is not in the snapshot: taken as not GRAY, which only changes the gray counters of the log)
            acct = misc["acct"]
            same = acct.get(key[0]) is not None and acct.get(key[0]) == acct.get(key[1])
            if not same:
                raw.append((key[0], key[1], "ACCEPT" if verdict == "SAME" else "REJECT", False, verdict,
                            "HUMAN_SAME" if verdict == "SAME" else "HUMAN_DIFFERENT", None, None, None, src))
            continue
        a, b, band, was_gray, v0, reason, vis, ttl, fz, s0 = raw[i]
        if (v0, s0) == (verdict, src):
            continue
        raw[i] = (a, b, "ACCEPT" if verdict == "SAME" else "REJECT", was_gray, verdict,
                  "HUMAN_SAME" if verdict == "SAME" else "HUMAN_DIFFERENT", vis, ttl, fz, src)
    for a, b, band, was_gray, verdict, reason, vis, ttl, fz, vsrc in raw:
        for inside, other in ((a, b), (b, a)):
            cid = part.cluster_of.get(inside)
            if cid is None or cid not in clusters or part.cluster_of.get(other) == cid:
                continue
            other_sup = sellable.get(other)
            if other_sup is None:
                continue
            clusters[cid].pairs.append(PairEvidence(inside, other, other_sup, band, was_gray, verdict, vis, ttl,
                                                    reason, fz, verdict_source=vsrc))
    judged = misc["judged"]
    q_same = sum(1 for bi, _, v, _h in judged if bi == GRAY and v == "SAME")
    q_diff = sum(1 for bi, _, v, _h in judged if bi == GRAY and v == "DIFFERENT")
    data = sc.BuildData(
        build=part.name, clusters=list(clusters.values()), cluster_of=part.cluster_of,
        unit_suppliers=part.unit_suppliers(), source=sc.SOURCE_DECISIONS, source_build="cv2.7",
        q_gray_counts=(q_same, q_diff), q_gray_source="snapshot", judged_samples=judged, prior_counts=counts,
        prior_source="build (estrato con embedding visual)", prior_visual_only=True, paired_pids=paired,
        supplier_identity_version="sg-v1", population=pop)
    # p_same of the pairs (pair_decisions.p_same = ps2 of the build) instead of reading pair_scores
    sc_arr = sel[["pid_a", "pid_b", "p_same"]].dropna().to_numpy(dtype=np.float64)
    if extra is not None and len(extra):
        e2 = extra[["pid_a", "pid_b", "p_same"]].dropna().to_numpy(dtype=np.float64)
        sc_arr = np.concatenate([sc_arr, e2]) if len(sc_arr) else e2
    return data, sc_arr


def rep_of(members: list[int], prod: pd.DataFrame, stored_rep: set[int]) -> int:
    """Representative of a cluster: the build's representative if it is a member, else the rule of
    ``products.describe_clusters`` without the join confidence (photo, image URL, images, title tokens; lowest id)."""
    rows = prod.iloc[members]
    for p in rows["pid"].tolist():
        if int(p) in stored_rep:
            return int(p)
    score = (rows["has_visual"].astype(float) * 2.0 + rows["has_image_url"].astype(float)
             + np.minimum(rows["n_images"].astype(float), 5) / 5 * 0.5
             + rows["title_clean"].map(lambda t: min(len(str(t).split()), 10) / 10))
    order = np.lexsort((rows["pid"].to_numpy(), -score.to_numpy()))
    return int(rows["pid"].iloc[order[0]])


def _setup(src: Path):
    """Everything both stages need: the snapshots, the two partitions, the clusters each one scores (k <= 2 and
    touched by the change) and the prior of each partition."""
    connection = _django()
    from saturation_engine.services import label_calibration as lcal
    from saturation_engine.services.image_urls import resolve_image_url
    from saturation_engine.services.winners_v2 import config as wconfig
    from saturation_engine.services.winners_v2 import ranking as rk
    from saturation_engine.services.winners_v2 import stats as st
    from saturation_engine.services.winners_v2.pair_scores import attach_pair_scores
    from saturation_engine.services.winners_v2.scoring import score_build

    t0 = time.perf_counter()
    uni = pd.read_pickle(src / "universe.pkl")
    parts = pd.read_pickle(src / "partitions.pkl")
    ch = pd.read_pickle(src / "changed_pairs_v4.pkl")
    pairs = pd.read_pickle(src / "winner_pairs.pkl")
    prod = pd.read_pickle(src / "products.pkl")
    sell = pd.read_pickle(src / "sellable.pkl")
    paired = frozenset(pd.read_pickle(src / "paired.pkl")["pid"].astype(int).tolist())
    win = pd.read_pickle(src / "winners.pkl")
    with open(src / "winner_misc.pkl", "rb") as fh:
        misc = pickle.load(fh)
    from saturation_engine.services import supplier_identity as si

    group_of = si.load_group_map("sg-v1")
    sellable = {int(p): si.identity_of(group_of, s) for p, s in zip(sell["pid"], sell["supplier_id"])}
    misc["acct"] = {int(p): int(s) for p, s in zip(sell["pid"], sell["supplier_id"])}
    assert (prod["pid"].to_numpy() == uni["pid"].to_numpy()).all()
    prod["identity"] = [si.identity_of(group_of, None if pd.isna(s) else int(s)) for s in prod["supplier_id"]]
    from saturation_engine.services.saturation_metrics import ELIGIBLE_LISTING_KINDS

    prod["eligible"] = prod["is_active"].astype(bool) & prod["listing_kind"].isin(ELIGIBLE_LISTING_KINDS) \
        & prod["supplier_id"].notna()
    prod["has_image_url"] = uni["has_image_url"].to_numpy(dtype=bool)
    ident = pd.to_numeric(prod["identity"], errors="coerce").fillna(-1).to_numpy(dtype=np.int64)
    ident = np.where(prod["eligible"].to_numpy(dtype=bool), ident, -1)
    pids = prod["pid"].to_numpy(dtype=np.int64)
    P3 = Partition("v3", pids, parts["l3"].to_numpy(), prod, ident, offset=10_000_000)
    P4 = Partition("v4", pids, parts["l4"].to_numpy(), prod, ident, offset=20_000_000)
    cfg = wconfig.merged(**WINNERS_ARGS)
    cfg["compute_p_low_lb"] = False

    # clusters touched: composition differs between partitions, or an end of a pair whose band changes
    changed = ch[(ch["final_band_v4"] != ch["band"]) | (ch["final_reason_v4"] != ch["reason"])]
    ends = set(changed["pid_a"].astype(int)) | set(changed["pid_b"].astype(int))
    node = {int(p): i for i, p in enumerate(pids.tolist())}
    ends_idx = np.array(sorted(node[p] for p in ends if p in node), dtype=np.int64)
    key3 = pd.Series(P3.labels).groupby(P3.labels).apply(lambda s: tuple(sorted(s.index)))
    key4 = pd.Series(P4.labels).groupby(P4.labels).apply(lambda s: tuple(sorted(s.index)))
    same_sets = set(key3.tolist()) & set(key4.tolist())
    T3 = sorted({l for l, m in key3.items() if m not in same_sets} | set(P3.labels[ends_idx].tolist()))
    T4 = sorted({l for l, m in key4.items() if m not in same_sets} | set(P4.labels[ends_idx].tolist()))
    T3 = [l for l in T3 if 1 <= P3.k[l] <= 2]
    T4 = [l for l in T4 if 1 <= P4.k[l] <= 2]
    print(f"clústeres a puntuar: v3 {len(T3):,}, v4 {len(T4):,}", flush=True)
    extra = changed[(changed["reason"] == "PRICE_GAP") & (changed["final_band_v4"] != "REJECT")
                    | (changed["reason"] == "PRICE_GAP") & (changed["final_reason_v4"] == "SCORER_REJECT")].merge(
        pd.read_pickle(src / "pairs.pkl")[["pid_a", "pid_b", "visual_cos"]].rename(columns={"visual_cos": "vc"}),
        on=["pid_a", "pid_b"], how="left")
    extra = extra.drop(columns=["visual_cos"]).rename(columns={"vc": "visual_cos"})
    over = v4_overrides(changed[changed["reason"] == "VISUAL_TITLE"])

    priors = {}
    for P in (P3, P4):
        pop, counts = P.population(), P.visual_counts()
        rhos = [cfg["rho_visual"] for k, hv in pop if k >= 1 and hv] or [cfg["rho_visual"]]
        lam = float(cfg["intruder_rate"]) * float(np.mean([k for k in counts if k >= 1]) - 1.0)
        prior = st.fit_prior(counts, rho=float(np.mean(rhos)), lam=lam, pi=float(cfg["pi"]))
        priors[P.name] = st.Prior(r=prior.r, mu=prior.mu, method=prior.method, n_obs=prior.n_obs, loglik=prior.loglik,
                                  fit_params={**prior.fit_params,
                                              "counts_source": "build (estrato con embedding visual)"})
    from types import SimpleNamespace

    return SimpleNamespace(**{k: v for k, v in locals().items() if k not in ("SimpleNamespace",)})


def _score(S, P, labels, prior, ov, ex, batch, t0, tag):
    """p_low, eligibility and candidate status of the clusters ``labels`` of ``P`` (``score_build`` in batches)."""
    from saturation_engine.services.winners_v2.pair_scores import attach_pair_scores
    from saturation_engine.services.winners_v2.scoring import score_build

    pop, counts = P.population(), P.visual_counts()
    rows = []
    for k in range(0, len(labels), batch):
        data, arr = build_data(P, labels[k:k + batch], S.prod, S.pairs, ov, ex, S.sellable, S.misc, S.paired, S.cfg,
                               pop, counts)
        attach_pair_scores(data, S.cfg, scores=arr)
        res = score_build(data, S.cfg, prior=prior)
        for r in res.rows:
            rows.append({"cid": r.cluster_id, "label": r.cluster_id - P.offset, "k": r.k, "p_low": r.p_low,
                         "eligible": r.eligible, "reason": r.ineligible_reason, "status": r.status,
                         "n_pending": r.evidence.n_gray_pending, "units": len(r.evidence.units)})
        print(f"  {tag}: {min(k + batch, len(labels)):,}/{len(labels):,} ({time.perf_counter() - t0:.0f} s)", flush=True)
    df = pd.DataFrame(rows)
    df["candidate"] = df["eligible"] & (df["p_low"].fillna(0) >= P_CUT)
    return df


def gate_of(S, P, l, vby: dict, reps: set[int]) -> list[str]:
    """Reasons of the ``ranking-v2m`` gate that exclude cluster ``l`` of ``P`` ([] = deliverable), from the listing rows
    ``vby`` (``snapshot_value``); representative = ``rep_of``."""
    from saturation_engine.services.image_urls import resolve_image_url
    from saturation_engine.services.winners_v2 import ranking as rk

    rcfg = rk.get_ranking("ranking-v2m")
    prod, pids, node, cfg = S.prod, S.pids, S.node, S.cfg
    mem = P.members[int(l)]
    rep = rep_of(mem, prod, reps)
    rr = vby.get(rep)
    f = rk.ValueFeatures(cluster_id=P.offset + int(l), canonical_title=str(prod.iloc[node[rep]].title_clean),
                         representative_product_id=rep, representative_kind=None if rr is None else rr.listing_kind,
                         representative_title_core=None if rr is None else rr.title_core,
                         has_concept=None if rr is None else bool(rr.has_concept),
                         concept_sellable=None if rr is None or rr.concept_sellable is None
                         else bool(rr.concept_sellable))
    for i in mem:
        x = vby.get(int(pids[i]))
        if x is None:
            continue
        image = resolve_image_url(x.good_url) if x.good_url else rk._main_url(x.url, x.gallery)
        f.listings.append(rk.Listing(
            product_id=int(x.pid), supplier_id=None if pd.isna(x.supplier_id) else int(x.supplier_id),
            is_active=bool(x.is_active), listing_kind=x.listing_kind,
            sale_price=None if pd.isna(x.sale) else float(x.sale),
            suggested_price=None if pd.isna(x.sugg) else float(x.sugg), product_type=x.ptype,
            n_variations=int(x.nvar or 0), stock=float(x.stock or 0),
            n_photos=max(int(x.nimg or 0), 1 if image else 0), image_url=image,
            photo_ok=int(x.h_ok or 0) > 0 or (bool(x.vis) and int(x.h_bad or 0) == 0),
            photo_failed=int(x.h_ok or 0) == 0 and int(x.h_bad or 0) > 0, supplier_verified=bool(x.verified),
            supplier_plan=x.plan, title=x.title, identity=None, hygiene_version=x.hyg,
            photo_placeholder=bool(x.placeholder)))
    f.finalize(rcfg, price_min_cop=cfg["price_min_cop"], margin_max_plausible=cfg["margin_max_plausible"])
    return rk.value_gate(f, rcfg)


def _reps(connection, build: str) -> set[int]:
    with connection.cursor() as cur:
        cur.execute("SELECT representative_product_id FROM clusters_v2 WHERE build_version = %s AND level = 'PRODUCT'",
                    [build])
        return {int(r[0]) for r in cur.fetchall() if r[0] is not None}


def untouched(build: str, src: Path, out_md: Path, n: int, batch: int, seed: int = 20260928) -> None:
    """The clusters with k <= 2 that the change does not touch (same members, no changed pair) still move: the prior of
    the winners model is refitted on the k of the whole partition. A random sample of them is scored three times:
    A = bands-v3 (its partition and prior), B = bands-v4 (its partition and prior), C = bands-v4 partition with the
    bands-v3 prior (B - C = the prior, C - A = the neighbours)."""
    from saturation_engine.services import label_calibration as lcal

    t0 = time.perf_counter()
    S = _setup(src)
    P3, P4 = S.P3, S.P4
    t3 = set(S.T3)
    cand3 = [l for l in range(len(P3.k)) if 1 <= P3.k[l] <= 2 and l not in t3]
    rng = np.random.default_rng(seed)
    sample3 = sorted(rng.choice(np.array(cand3), size=min(n, len(cand3)), replace=False).tolist())
    sample4 = [int(P4.labels[P3.members[l][0]]) for l in sample3]
    assert all(sorted(P3.members[a]) == sorted(P4.members[b]) for a, b in zip(sample3, sample4))
    A = _score(S, P3, sample3, S.priors["v3"], None, None, batch, t0, "A v3")
    B = _score(S, P4, sample4, S.priors["v4"], S.over, S.extra, batch, t0, "B v4")
    C = _score(S, P4, sample4, S.priors["v3"], S.over, S.extra, batch, t0, "C v4 + prior v3")
    A = A.set_index("label").loc[sample3].reset_index()
    B = B.set_index("label").loc[sample4].reset_index()
    C = C.set_index("label").loc[sample4].reset_index()
    ca, cb, cc = A["candidate"].to_numpy(), B["candidate"].to_numpy(), C["candidate"].to_numpy()
    # gate of the clusters that change status
    flip = (ca != cb) | (ca != cc)
    mem = sorted({int(S.pids[i]) for l, f in zip(sample3, flip) if f for i in P3.members[l]})
    vrows = snapshot_value(build, src, mem) if mem else pd.DataFrame()
    vby = {int(r.pid): r for r in vrows.itertuples(index=False)} if len(vrows) else {}
    reps = _reps(S.connection, build)
    deliv = {}
    for l3, f in zip(sample3, flip):
        if f:
            deliv[l3] = not gate_of(S, P3, l3, vby, reps)
    # stored cv2.7 status of the sampled clusters (control)
    old_of = dict(zip(S.uni["pid"].astype(int), S.uni["cluster_id"].astype(int)))
    wmap = S.win.set_index("cluster_id")
    stored = np.array([bool(wmap.loc[old_of[int(S.pids[P3.members[l][0]])], "is_candidate"])
                       for l in sample3], dtype=bool)
    U, m = len(cand3), len(sample3)

    def est(k: int) -> str:
        lo, hi = lcal.wilson(k, m)
        return f"{k} → {U * k / m:,.0f} [{U * lo:,.0f}–{U * hi:,.0f}]"

    new_b = cb & ~ca
    lost_b = ca & ~cb
    L = []
    L.append(f"# Clústeres no tocados por `bands-v4`: efecto del prior en `{build}` (muestra)")
    L.append("")
    L.append(f"- Generado: {datetime.now():%Y-%m-%d %H:%M} por `py scripts/analysis/bands_v4_winners.py untouched --build "
             f"{build} --n {n}` (semilla {seed}) sobre las fotos de `raw_data/bands-v4/{build}/`.")
    L.append(f"- Población: {U:,} clústeres con k ≤ 2 con los mismos miembros en las dos particiones y sin ningún par que "
             f"cambie; muestra al azar de {m:,}. Prior `bands-v3`: {S.priors['v3'].as_dict()['mean_S']:.3f} proveedores "
             f"medios; `bands-v4`: {S.priors['v4'].as_dict()['mean_S']:.3f}.")
    L.append(f"- Control: la repetición A coincide con `winners_v2` de `{build}` (candidato sí/no) en "
             f"{int((stored == ca).sum()):,} de {m:,}; candidatos guardados en la muestra {int(stored.sum()):,}, en A "
             f"{int(ca.sum()):,}.")
    L.append("")
    L.extend(lcal.md_table(
        ["escenario", "candidatos en la muestra", "estimado en la población [Wilson]"],
        [["A: `bands-v3` (partición y prior v3)", int(ca.sum()), est(int(ca.sum()))],
         ["B: `bands-v4` (partición y prior v4)", int(cb.sum()), est(int(cb.sum()))],
         ["C: partición v4 con el prior v3", int(cc.sum()), est(int(cc.sum()))]]))
    L.append("")
    L.extend(lcal.md_table(
        ["cambio A → B", "clústeres de la muestra", "estimado en la población [Wilson]", "de ellos entregables (muestra)"],
        [["nuevos candidatos", int(new_b.sum()), est(int(new_b.sum())),
          int(sum(deliv.get(l, False) for l, f in zip(sample3, new_b) if f))],
         ["candidatos que se pierden", int(lost_b.sum()), est(int(lost_b.sum())),
          int(sum(deliv.get(l, False) for l, f in zip(sample3, lost_b) if f))],
         ["solo por el prior (C → B nuevos)", int((cb & ~cc).sum()), est(int((cb & ~cc).sum())), "—"],
         ["solo por los vecinos (A → C nuevos)", int((cc & ~ca).sum()), est(int((cc & ~ca).sum())), "—"]]))
    L.append("")
    d = pd.DataFrame({"p3": A["p_low"], "p4": B["p_low"]}).dropna()
    L.append(f"`p_low` medio en la muestra: A {d['p3'].mean():.3f}, B {d['p4'].mean():.3f} (diferencia media "
             f"{(d['p4'] - d['p3']).mean():+.3f}; mediana {(d['p4'] - d['p3']).median():+.3f}).")
    L.append("")
    # ---- only the PRICE_GAP part of bands-v4 (bands-v3 partition and prior; VISUAL_TITLE untouched)
    pg_ends = set(S.extra["pid_a"].astype(int)) | set(S.extra["pid_b"].astype(int))
    pg_idx = np.array(sorted(S.node[p] for p in pg_ends if p in S.node), dtype=np.int64)
    Tpg = sorted(l for l in set(P3.labels[pg_idx].tolist()) if 1 <= P3.k[l] <= 2)
    D0 = _score(S, P3, Tpg, S.priors["v3"], None, None, batch, t0, "D v3")
    D1 = _score(S, P3, Tpg, S.priors["v3"], None, S.extra, batch, t0, "D v3 + PRICE_GAP v4")
    mem = sorted({int(S.pids[i]) for l in set(D0.loc[D0["candidate"], "label"]) | set(D1.loc[D1["candidate"], "label"])
                  for i in P3.members[int(l)]})
    vrows = snapshot_value(build, src, mem) if mem else pd.DataFrame()
    vby2 = {int(r.pid): r for r in vrows.itertuples(index=False)} if len(vrows) else {}
    dv0 = sum(1 for l in D0.loc[D0["candidate"], "label"] if not gate_of(S, P3, l, vby2, reps))
    dv1 = sum(1 for l in D1.loc[D1["candidate"], "label"] if not gate_of(S, P3, l, vby2, reps))
    L.append("## Solo la parte `PRICE_GAP` de `bands-v4` (partición y prior de `bands-v3`)")
    L.append("")
    L.append(f"Clústeres con k ≤ 2 que tocan los {len(S.extra):,} pares `PRICE_GAP` que dejan de ser REJECT de regla: "
             f"{len(Tpg):,}. Candidatos {int(D0['candidate'].sum()):,} → {int(D1['candidate'].sum()):,}; entregables "
             f"{dv0:,} → {dv1:,}. (Sin la parte `VISUAL_TITLE`, la partición y el prior no cambian.)")
    L.append("")
    L.append(f"Tiempo: {time.perf_counter() - t0:.0f} s.")
    out_md.write_text("\n".join(L) + "\n", encoding="utf-8")
    pd.DataFrame({"label3": sample3, "label4": sample4, "cand_A": ca, "cand_B": cb, "cand_C": cc,
                  "p_A": A["p_low"], "p_B": B["p_low"], "p_C": C["p_low"], "stored": stored}).to_pickle(
        src / "untouched_sample.pkl")
    print("\n".join(L))


def verif_list(build: str, src: Path, out_csv: Path, n: int, per: int = 6, seed: int = 20260928) -> None:
    """Pairs to label to know whether the candidates that only bands-v4 makes are real: for a random sample of ``n``
    of them (clusters that change between partitions), the VISUAL_TITLE pairs bands-v4 removed between the candidate and
    a listing of another identity (at most ``per``, one per identity first). No database; reads the snapshots."""
    uni = pd.read_pickle(src / "universe.pkl")
    parts = pd.read_pickle(src / "partitions.pkl")
    ch = pd.read_pickle(src / "changed_pairs_v4.pkl")
    r3 = pd.read_pickle(src / "winners_replay_v3.pkl")
    r4 = pd.read_pickle(src / "winners_replay_v4.pkl")
    l4_of = dict(zip(parts["pid"].astype(int), parts["l4"].astype(int)))
    l3_of = dict(zip(parts["pid"].astype(int), parts["l3"].astype(int)))
    title = dict(zip(uni["pid"].astype(int), uni["title"]))
    ident = dict(zip(uni["pid"].astype(int), uni["identity"]))
    cand3 = set(r3.loc[r3["candidate"], "label"].astype(int))
    k3 = parts.groupby("l3")["pid"].apply(lambda s: len({ident[int(p)] for p in s if ident.get(int(p)) is not None}))
    members4 = parts.groupby("l4")["pid"].apply(lambda s: [int(x) for x in s])
    # new candidates of bands-v4 whose cluster is not a bands-v3 candidate cluster with the same members
    new = []
    for l in r4.loc[r4["candidate"], "label"].astype(int).tolist():
        mem = members4[l]
        olds = {l3_of[p] for p in mem}
        if len(olds) == 1:
            o = next(iter(olds))
            if o in cand3 and len(parts[parts["l3"] == o]) == len(mem):
                continue
        new.append(l)
    rng = np.random.default_rng(seed)
    pick = sorted(rng.choice(np.array(new), size=min(n, len(new)), replace=False).tolist())
    vt = ch[(ch["reason"] == "VISUAL_TITLE") & (ch["final_band_v4"] != "ACCEPT")]
    rows = []
    for l in pick:
        mem = set(members4[l])
        own = {ident.get(p) for p in mem}
        e = vt[vt["pid_a"].isin(mem) ^ vt["pid_b"].isin(mem)].copy()
        e["inside"] = np.where(e["pid_a"].isin(mem), e["pid_a"], e["pid_b"])
        e["other"] = np.where(e["pid_a"].isin(mem), e["pid_b"], e["pid_a"])
        e["other_identity"] = e["other"].map(ident)
        e = e[~e["other_identity"].isin(own) & e["other_identity"].notna()]
        e = e.sort_values("p_same", ascending=False)
        first = e.drop_duplicates("other_identity")
        e = pd.concat([first, e.drop(first.index)]).head(per)
        old = {l3_of[p] for p in mem}
        for r in e.itertuples(index=False):
            rows.append({"candidate_v4": int(l), "old_clusters_v3": ";".join(str(x) for x in sorted(old)),
                         "k_v3": ";".join(str(int(k3[x])) for x in sorted(old)), "pid_a": int(r.pid_a),
                         "pid_b": int(r.pid_b), "title_a": title.get(int(r.pid_a)), "title_b": title.get(int(r.pid_b)),
                         "other_identity": int(r.other_identity), "p_same": round(float(r.p_same), 4),
                         "visual_cos": round(float(r.visual_cos), 4), "band_v4": r.final_reason_v4})
    out = pd.DataFrame(rows)
    out.to_csv(out_csv, index=False, encoding="utf-8")
    print(f"{len(new):,} candidatos nuevos de bands-v4 en clústeres que cambian; muestra {len(pick)}; "
          f"{len(out):,} pares (sin pares: {len(pick) - out['candidate_v4'].nunique() if len(out) else len(pick)}) -> "
          f"{out_csv}")


def report(build: str, src: Path, out_md: Path, batch: int) -> None:
    from saturation_engine.services import label_calibration as lcal
    from saturation_engine.services.image_urls import resolve_image_url
    from saturation_engine.services.winners_v2 import ranking as rk

    t0 = time.perf_counter()
    S = _setup(src)
    connection, uni, win, prod, pids, node = S.connection, S.uni, S.win, S.prod, S.pids, S.node
    P3, P4, T3, T4, cfg, priors = S.P3, S.P4, S.T3, S.T4, S.cfg, S.priors
    key3, key4, same_sets = S.key3, S.key4, S.same_sets
    results = {"v3": _score(S, P3, T3, priors["v3"], None, None, batch, t0, "v3"),
               "v4": _score(S, P4, T4, priors["v4"], S.over, S.extra, batch, t0, "v4")}

    # ---- value gate (ranking-v2m) of the candidates
    rcfg = rk.get_ranking("ranking-v2m")
    cand_members = set()
    for P in (P3, P4):
        df = results[P.name]
        for l in df.loc[df["candidate"], "label"].tolist():
            cand_members |= {int(pids[i]) for i in P.members[int(l)]}
    vrows = snapshot_value(build, src, sorted(cand_members))
    vby = {int(r.pid): r for r in vrows.itertuples(index=False)}
    reps = _reps(connection, build)

    for P in (P3, P4):
        df = results[P.name]
        gates = {}
        for l in df.loc[df["candidate"], "label"].tolist():
            gates[l] = gate_of(S, P, l, vby, reps)
        df["deliverable"] = df["label"].map(lambda l: l in gates and not gates[l])
        df["gate"] = df["label"].map(lambda l: ",".join(gates.get(l, [])))
        df.to_pickle(src / f"winners_replay_{P.name}.pkl")

    # ---- report
    L: list[str] = []

    def w(s=""):
        L.append(s)

    def table(h, rows):
        L.extend(lcal.md_table(h, rows))
        L.append("")

    r3, r4 = results["v3"], results["v4"]
    info = json.loads((src / "winners_snapshot.json").read_text(encoding="utf-8"))
    w(f"# Candidatos y entregables con `bands-v4` frente a `bands-v3` en `{build}` (modelo de ganadores repetido)")
    w()
    w(f"- Generado: {datetime.now():%Y-%m-%d %H:%M} por `py scripts/analysis/bands_v4_winners.py report --build {build}` "
      f"sobre las fotos de solo lectura de `raw_data/bands-v4/{build}/` (pares del modelo: {info['taken_at']}).")
    w(f"- Modelo: `wv2.4` con π {WINNERS_ARGS['pi']}, `q_gray_logit_shift` {WINNERS_ARGS['q_gray_logit_shift']}, "
      f"`p_same` de `ps2` (el guardado en `pair_decisions`), etiquetas de confianza de hoy superpuestas "
      f"({info['labels']}), {info['judged']} pares juzgados para `q`. Candidato = elegible y `p_low` ≥ {P_CUT}; "
      "entregable = candidato que pasa la puerta de `ranking-v2m`.")
    w(f"- Prior ajustado a cada partición entera: `bands-v3` {priors['v3'].as_dict()} · `bands-v4` "
      f"{priors['v4'].as_dict()}.")
    w(f"- Clústeres puntuados (k ≤ 2 tocados por el cambio): `bands-v3` {len(r3):,}, `bands-v4` {len(r4):,}. Los demás "
      "clústeres con k ≤ 2 tienen la misma composición y ningún par que cambie en las dos particiones.")
    w()
    rows = []
    for name, df in (("bands-v3", r3), ("bands-v4", r4)):
        rows.append([name, len(df), int(df["eligible"].sum()), int(df["candidate"].sum()),
                     int(df["deliverable"].sum()), f"{df.loc[df['candidate'], 'p_low'].mean():.3f}"
                     if df["candidate"].any() else "—"])
    table(["bandas", "clústeres puntuados", "elegibles", "candidatos", "entregables", "p_low medio de los candidatos"],
          rows)
    dc = int(r4["candidate"].sum()) - int(r3["candidate"].sum())
    dd = int(r4["deliverable"].sum()) - int(r3["deliverable"].sum())
    w(f"**Diferencia neta: {dc:+,} candidatos y {dd:+,} entregables** (sobre 49,802 / 22,710 de `cv2.7`).")
    w()
    # composition of the v4 candidates: new pieces vs same clusters
    same4 = {l for l, m in key4.items() if m in same_sets}
    same3 = {l for l, m in key3.items() if m in same_sets}
    rows = []
    for name, df, same in (("bands-v3", r3, same3), ("bands-v4", r4, same4)):
        c = df[df["candidate"]]
        rows.append([name, int(c["label"].isin(same).sum()), int((~c["label"].isin(same)).sum()),
                     int(c[c["label"].isin(same)]["deliverable"].sum()),
                     int(c[~c["label"].isin(same)]["deliverable"].sum())])
    table(["bandas", "candidatos en clústeres iguales en las dos", "candidatos en clústeres que cambian",
           "entregables (iguales)", "entregables (cambian)"], rows)
    # agreement of the v3 replay with the stored winners of cv2.7
    wmap = win.set_index("cluster_id")
    old_of = dict(zip(uni["pid"].astype(int), uni["cluster_id"].astype(int)))
    r3 = r3.copy()
    r3["old"] = r3["label"].map(lambda l: old_of[int(pids[P3.members[int(l)][0]])])
    r3["stored_cand"] = r3["old"].map(lambda c: bool(wmap.loc[c, "is_candidate"]) if c in wmap.index else False)
    agree = int((r3["stored_cand"] == r3["candidate"]).sum())
    w(f"Control: en los {len(r3):,} clústeres puntuados, la repetición con `bands-v3` coincide con `winners_v2` de `cv2.7` "
      f"(candidato sí/no) en {agree:,} ({agree / max(len(r3), 1):.1%}); las diferencias vienen de las etiquetas "
      "importadas después (b06–b08), de los productos que cambiaron y de los 147 nodos que la partición repetida no casa.")
    w()
    w("Motivos de exclusión de la puerta (candidatos no entregables):")
    w()
    rows = []
    for name, df in (("bands-v3", r3), ("bands-v4", r4)):
        c = Counter(g for s in df.loc[df["candidate"] & ~df["deliverable"], "gate"] for g in s.split(",") if g)
        rows.append([name] + [c.get(k, 0) for k in rk.GATE_REASONS])
    table(["bandas"] + list(rk.GATE_REASONS), rows)
    w(f"Tiempo: {time.perf_counter() - t0:.0f} s.")
    out_md.write_text("\n".join(L) + "\n", encoding="utf-8")
    print("\n".join(L))


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("stage", choices=["snapshot", "report", "untouched", "verif"])
    ap.add_argument("--build", default="cv2.7")
    ap.add_argument("--batch", type=int, default=3000)
    ap.add_argument("--out", default=None)
    ap.add_argument("--n", type=int, default=8000, help="untouched: tamaño de la muestra")
    args = ap.parse_args()
    src = RAW / args.build
    if args.stage == "snapshot":
        snapshot(args.build, src)
    elif args.stage == "verif":
        verif_list(args.build, src, Path(args.out) if args.out else
                   ROOT / "docs" / "evidencia" / "bands-v4" / f"verif-nuevos-candidatos-{args.build}.csv", args.n)
    elif args.stage == "untouched":
        untouched(args.build, src, Path(args.out) if args.out else
                  ROOT / "docs" / "evidencia" / "bands-v4" / f"ganadores-no-tocados-{args.build}.md", args.n, args.batch)
    else:
        report(args.build, src, Path(args.out) if args.out else
               ROOT / "docs" / "evidencia" / "bands-v4" / f"ganadores-{args.build}.md", args.batch)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
