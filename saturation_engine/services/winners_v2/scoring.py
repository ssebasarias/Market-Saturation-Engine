"""Score a PRODUCT-cluster build: load (SQL) → score (pure) → persist (``WinnerV2``).

``load_build`` reads everything the model needs in a handful of queries:

* members of every PRODUCT cluster of the build (supplier, active, listing
  kind, prices, stock from ``raw_data``, visual embedding present, join method);
* the recount of distinct active sellable suppliers per cluster over the loaded
  members (the rule of ``saturation_metrics.distinct_active_suppliers``; the
  stored ``n_suppliers`` is not trusted blindly: discrepancies are logged). With
  a supplier identity (``supplier_groups``, D-221) a supplier is an identity:
  ``k`` counts identities and ``n_accounts`` the accounts;
* the cross-supplier candidate pairs that touch the members, with their band
  and verdict: from ``pair_decisions`` (clusterizer v2, judge folded in) when
  it has rows, otherwise ``candidate_pairs`` + the D-041 fallback bands +
  ``pair_judgments`` (gray pairs) + trusted ``pair_labels`` (any pair; HUMAN > CLAUDE, D-191).
  Optional tables are read with raw SQL behind ``to_regclass`` (D-112);
* with ``cfg["label_overlay"]`` (wv2.4, D-321) the trusted labels in ``pair_labels`` **now** are laid
  over the decisions build: a label imported after the build (e.g. a ``verif`` batch) decides its pair
  for the winners without rebuilding the clusters, as in the fallback path. Every verdict keeps its
  source (JUDGE / HUMAN / CLAUDE) for ``verification_basis``.

``score_build`` is pure over the loaded ``BuildData`` so the report can rerun
it for the sensitivity analysis without touching the database.
"""

from __future__ import annotations

import logging
import statistics
from collections import Counter, defaultdict
from collections.abc import Callable, Collection, Mapping
from dataclasses import dataclass, field
from datetime import datetime, timezone as dt_tz

from django.db import connection, transaction
from django.utils import timezone

from saturation_engine.models import ClusterV2, WinnerV2
from saturation_engine.services import labels_common
from saturation_engine.services import supplier_identity as si
from saturation_engine.services.saturation_metrics import ELIGIBLE_LISTING_KINDS, competition_tier

from . import stats as st
from .config import WINNERS_V1

#: Maximum supplier counts of the saturation explorer (``explorer.M_VALUES``; D-420)
EXPLORER_M = (1, 2, 3, 4)
from .evidence import (
    ACCEPT,
    DIFFERENT,
    GRAY,
    REJECT,
    SAME,
    ClusterEvidence,
    PairEvidence,
    SRC_CLAUDE,
    SRC_HUMAN,
    SRC_JUDGE,
    classify_band,
    fused_score,
    gray_tier,
    q_gray_estimate,
    summarize_cluster,
    verdict_from_relation,
    verification_basis,
)

log = logging.getLogger(__name__)

SOURCE_DECISIONS = "pair_decisions"
SOURCE_FALLBACK = "candidate_pairs+D-041"
SOURCE_NONE = "none"


# ── data holders ──────────────────────────────────────────────────────────────
@dataclass(frozen=True)
class Member:
    product_id: int
    supplier_id: int | None
    is_active: bool
    listing_kind: str
    sale_price: float | None
    suggested_price: float | None
    stock: float
    has_visual: bool
    join_method: str | None
    identity_id: int | None = None  # supplier identity (supplier_groups.group_id); None = the account itself

    @property
    def eligible(self) -> bool:
        return bool(self.is_active) and self.listing_kind in ELIGIBLE_LISTING_KINDS and self.supplier_id is not None

    @property
    def identity(self) -> int | None:
        return self.supplier_id if self.identity_id is None else self.identity_id


@dataclass
class ClusterRow:
    cluster_id: int
    canonical_title: str | None
    representative_product_id: int | None
    n_suppliers_stored: int
    n_listings_stored: int
    members: list[Member] = field(default_factory=list)
    k: int = 0  # recount: distinct active sellable suppliers (identities when the build uses them, D-221)
    n_accounts: int = 0  # distinct active sellable accounts (supplier_id)
    pairs: list[PairEvidence] = field(default_factory=list)
    price_min: float | None = None
    price_max: float | None = None
    family_id: int | None = None

    @property
    def eligible_members(self) -> list[Member]:
        return [m for m in self.members if m.eligible]

    @property
    def suppliers(self) -> frozenset:
        """Eligible supplier identities (= accounts without an identity map)."""
        return frozenset(m.identity for m in self.eligible_members)

    @property
    def accounts(self) -> frozenset:
        return frozenset(m.supplier_id for m in self.eligible_members)


@dataclass
class BuildData:
    build: str
    clusters: list[ClusterRow]
    cluster_of: dict[int, int]  # product_id -> PRODUCT cluster of this build
    unit_suppliers: dict[int, frozenset]  # cluster_id -> eligible suppliers
    source: str  # SOURCE_DECISIONS / SOURCE_FALLBACK / SOURCE_NONE
    source_build: str | None
    q_gray_counts: tuple[int, int]  # judged gray pairs: (SAME, DIFFERENT)
    q_gray_source: str
    prior_counts: list[int]
    prior_source: str
    prior_visual_only: bool = False
    judged_samples: list = field(default_factory=list)  # (band before the judge, fused, SAME/DIFFERENT, has_visual)
    family_suppliers: dict = field(default_factory=dict)  # FAMILY cluster_id -> distinct suppliers of its products
    recount_mismatches: list[dict] = field(default_factory=list)
    loaded_at: str = ""
    #: products with at least one cross-supplier candidate pair (any band); None = no pair table
    paired_pids: frozenset | None = None
    #: supplier identity used to count (supplier_groups version; None = accounts) and where it came from
    supplier_identity_version: str | None = None
    supplier_identity_source: str = "none"
    #: trusted labels laid over the decisions build (D-321): enabled, labels read, pairs overridden / added
    label_overlay: dict = field(default_factory=dict)
    #: ``load_build(cluster_ids=...)``: (k, has_visual) of **every** PRODUCT cluster of the build, so a scored sample
    #: fits the same prior as the whole build (``score_build``); None = ``clusters`` is the whole build
    population: list[tuple[int, bool]] | None = None

    @property
    def has_candidate_data(self) -> bool:
        return self.source != SOURCE_NONE

    def unit_of(self, pid: int, supplier: int) -> tuple[tuple, frozenset]:
        cid = self.cluster_of.get(pid)
        if cid is not None:
            sups = self.unit_suppliers.get(cid) or frozenset({supplier})
            return ("cluster", cid), sups
        return ("supplier", supplier), frozenset({supplier})


@dataclass
class ClusterScore:
    cluster_id: int
    canonical_title: str | None
    k: int
    k_stored: int
    n_listings_eligible: int
    has_visual: bool
    rho: float
    lam: float
    evidence: ClusterEvidence
    p_low: float | None
    p_low_lb: float | None
    s_upper90: float | None
    e_s: float | None
    margin: float | None
    in_stock: bool
    status: str
    eligible: bool
    ineligible_reason: str | None
    winner_score: float = 0.0
    is_candidate: bool = False
    rank: int | None = None
    tier: str = "NONE"
    breakdown: dict = field(default_factory=dict)
    log: list = field(default_factory=list)
    price_min: float | None = None
    price_max: float | None = None
    n_accounts: int | None = None  # distinct accounts behind the k identities (D-221)
    # saturation explorer (D-420): P(S <= m) for m = 1..4 from the same posterior, the 90 % credible interval of S and
    # whether some sellable listing sells at >= price_min_cop (v1 hides that check behind "k > 2" / REJECTED)
    p_le: dict | None = None
    s_ci90: tuple | None = None
    price_ok: bool = True


@dataclass
class BuildScore:
    build: str
    cfg: dict
    prior: st.Prior
    q_gray: list[float]  # per fused tier
    q_accept: float
    fdr: st.FdrSelection
    rows: list[ClusterScore]
    data: BuildData
    lfdr_max: float = 1.0

    def summary(self) -> dict:
        rows = self.rows
        by_status = Counter(r.status for r in rows)
        naive = [r for r in rows if 1 <= r.k <= self.cfg["winner_threshold"]]
        return {
            "build": self.build,
            "clusters": len(rows),
            "with_suppliers": sum(1 for r in rows if r.k >= 1),
            "naive_winners": len(naive),
            "eligible": sum(1 for r in rows if r.eligible),
            "candidates": sum(1 for r in rows if r.is_candidate),
            "fdr": round(self.fdr.fdr, 6),
            "p_cutoff": self.fdr.p_cutoff,
            "status": dict(sorted(by_status.items())),
            "prior": self.prior.as_dict(),
            "q_gray_tiers": [round(q, 6) for q in self.q_gray],
            "q_gray_fused_edges": list(self.cfg["q_gray_fused_edges"]),
            "q_accept_unmerged": round(self.q_accept, 6),
            "q_source": self.data.q_gray_source,
            "lfdr_max": self.lfdr_max,
            "source": self.data.source,
            "source_build": self.data.source_build,
            "recount_mismatches": len(self.data.recount_mismatches),
            "supplier_identity_version": self.data.supplier_identity_version,
            "supplier_identity_source": self.data.supplier_identity_source,
            "clusters_fewer_identities": sum(1 for c in self.data.clusters if c.n_accounts > c.k),
            "candidates_with_more_accounts": sum(1 for r in rows if r.is_candidate and (r.n_accounts or 0) > r.k),
            "label_overlay": self.data.label_overlay,
            # D-321: how the candidates were verified (judge / scorer / claude / mixed / none), by status
            "candidates_by_basis": {
                f"{st_}:{b}": n for (st_, b), n in sorted(Counter(
                    (r.status, r.breakdown.get("verification_basis")) for r in rows if r.is_candidate).items())
            },
        }


# ── SQL helpers ───────────────────────────────────────────────────────────────
def _table_exists(name: str) -> bool:
    with connection.cursor() as cur:
        cur.execute("SELECT to_regclass(%s) IS NOT NULL", [name])
        return bool(cur.fetchone()[0])


def _columns(name: str) -> set[str]:
    with connection.cursor() as cur:
        cur.execute(
            "SELECT column_name FROM information_schema.columns "
            "WHERE table_schema = current_schema() AND table_name = %s",
            [name],
        )
        return {r[0] for r in cur.fetchall()}


def _rows(sql: str, params: list | None = None) -> list[tuple]:
    with connection.cursor() as cur:
        cur.execute(sql, params or [])
        return cur.fetchall()


def _cached_rows(cache: dict, sql: str, params: list | None = None) -> list[tuple]:
    """``_rows`` memoised in ``cache`` by (SQL, parameters) (``load_build(row_cache=...)``)."""
    key = (sql, repr(params))
    if key not in cache:
        cache[key] = _rows(sql, params)
    return cache[key]


def _f(x) -> float | None:
    return None if x is None else float(x)


_STOCK_SQL = r"""
    (SELECT COALESCE(SUM(CASE WHEN (w->>'stock') ~ '^-?[0-9]+(\.[0-9]+)?$' THEN (w->>'stock')::numeric ELSE 0 END), 0)
       FROM jsonb_array_elements(CASE WHEN jsonb_typeof(p.raw_data->'warehouse_product') = 'array'
                                      THEN p.raw_data->'warehouse_product' ELSE '[]'::jsonb END) w)
  + (SELECT COALESCE(SUM(CASE WHEN (v->>'stock') ~ '^-?[0-9]+(\.[0-9]+)?$' THEN (v->>'stock')::numeric ELSE 0 END), 0)
       FROM jsonb_array_elements(CASE WHEN jsonb_typeof(p.raw_data->'variations') = 'array'
                                      THEN p.raw_data->'variations' ELSE '[]'::jsonb END) v)
"""


def _decisions_source_build(build: str, requested: str | None) -> str | None:
    if not _table_exists("pair_decisions"):
        return None
    if requested:
        n = _rows("SELECT COUNT(*) FROM pair_decisions WHERE build_version = %s", [requested])[0][0]
        return requested if n else None
    if _rows("SELECT EXISTS (SELECT 1 FROM pair_decisions WHERE build_version = %s)", [build])[0][0]:
        return build
    r = _rows("SELECT build_version FROM pair_decisions GROUP BY 1 ORDER BY MAX(created_at) DESC LIMIT 1")
    return r[0][0] if r else None


def _majority(verdicts: list[str | None]) -> str | None:
    vs = [v for v in verdicts if v in (SAME, DIFFERENT)]
    if not vs:
        return None
    n_same = sum(1 for v in vs if v == SAME)
    return SAME if n_same * 2 >= len(vs) else DIFFERENT  # tie -> SAME (conservative: possible duplicate)


def _judge_verdicts(pids: list[int] | None, cfg: Mapping) -> dict[tuple[int, int], str | None]:
    """Latest verdict per (pair, model) from ``pair_judgments``; majority over models."""
    if not _table_exists("pair_judgments"):
        return {}
    cols = _columns("pair_judgments")
    rel = "relation" if "relation" in cols else "NULL"
    same = "same_product" if "same_product" in cols else "NULL"
    model = "model" if "model" in cols else "''"
    order = "created_at" if "created_at" in cols else "id"
    where, params = "", []
    if pids is not None:
        where, params = "WHERE pid_a = ANY(%s) OR pid_b = ANY(%s)", [pids, pids]
    rows = _rows(
        f"""SELECT DISTINCT ON (pid_a, pid_b, {model}) pid_a, pid_b, {rel}, {same}
            FROM pair_judgments {where} ORDER BY pid_a, pid_b, {model}, {order} DESC""",
        params,
    )
    per: dict[tuple[int, int], list] = defaultdict(list)
    for a, b, r, s in rows:
        v = verdict_from_relation(r, cfg)
        if v is None and r is None and s is not None:
            v = verdict_from_relation(bool(s), cfg)
        per[(int(a), int(b))].append(v)
    return {k: _majority(v) for k, v in per.items()}


def _human_verdicts(pids: list[int] | None) -> dict[tuple[int, int], str | None]:
    """Verdict of the trusted labels per pair: majority within a source, then HUMAN > CLAUDE.

    A source whose majority is undecided (only UNSURE) does not hide the next source (D-190, D-191).
    """
    return {k: v for k, (v, _src) in _trusted_verdicts(pids).items()}


def _trusted_verdicts(pids: list[int] | None) -> dict[tuple[int, int], tuple[str | None, str | None]]:
    """``{pair: (verdict, source)}`` of the trusted labels (``_human_verdicts`` with the deciding source)."""
    if not _table_exists("pair_labels"):
        return {}
    where = f"WHERE source IN ({labels_common.sql_source_list(labels_common.TRUSTED_LABEL_SOURCES)})"
    params: list = []
    if pids is not None:
        where += " AND (pid_a = ANY(%s) OR pid_b = ANY(%s))"
        params = [pids, pids]
    per: dict[tuple[int, int], dict[str, list]] = defaultdict(lambda: defaultdict(list))
    for a, b, src, lab in _rows(f"SELECT pid_a, pid_b, source, upper(label) FROM pair_labels {where}", params):
        a, b = int(a), int(b)
        key = (a, b) if a < b else (b, a)
        per[key][src].append({"SAME": SAME, "VARIANT": SAME, "DIFFERENT": DIFFERENT}.get(lab))
    out: dict[tuple[int, int], tuple[str | None, str | None]] = {}
    for key, by_src in per.items():
        picked = labels_common.pick_by_precedence(
            {src: _majority(v) for src, v in by_src.items()}, decisive=lambda v: v in (SAME, DIFFERENT)
        )
        out[key] = (picked[0], picked[1]) if picked else (None, None)
    return out


def _fold(band0: str, human: str | None, judge: str | None,
          human_source: str | None = SRC_HUMAN) -> tuple[str, str | None, str | None]:
    """Final band + verdict + its source: a trusted label decides any pair; the judge only gray ones."""
    if human in (SAME, DIFFERENT):
        return (ACCEPT if human == SAME else REJECT), human, (human_source or SRC_HUMAN)
    if band0 == GRAY and judge in (SAME, DIFFERENT):
        return (ACCEPT if judge == SAME else REJECT), judge, SRC_JUDGE
    return band0, None, None


_DECISION_SAME = {"JUDGE_SAME", "HUMAN_SAME"}
_DECISION_DIFF = {"JUDGE_DIFFERENT", "HUMAN_DIFFERENT"}


def _decision_verdict(band: str, band_initial: str, reason: str | None) -> str | None:
    if reason in _DECISION_SAME:
        return SAME
    if reason in _DECISION_DIFF:
        return DIFFERENT
    if band_initial == GRAY and band != GRAY:  # the judge moved it (unknown reason name)
        return SAME if band == ACCEPT else DIFFERENT
    return None


def _decision_source(verdict: str | None, reason: str | None, band_source: str | None) -> str | None:
    """Who gave a ``pair_decisions`` verdict: the label source for ``HUMAN_*`` reasons (``band_source`` CLAUDE or
    HUMAN; builds before the column: HUMAN), else the judge."""
    if verdict is None:
        return None
    if reason and reason.startswith("HUMAN"):
        return SRC_CLAUDE if (band_source or "").upper() == SRC_CLAUDE else SRC_HUMAN
    return SRC_JUDGE


def _overlay_labels(pairs_raw: list[tuple], member_pids: list[int], src_build: str, has_cp: bool) -> dict:
    """Lay the trusted labels of ``pair_labels`` over the decisions rows (D-321). In place.

    A pair with a decisive label takes the label's band / verdict / source (reason ``HUMAN_SAME`` /
    ``HUMAN_DIFFERENT``, as the clusterizer writes them) unless the build already recorded that same verdict and
    source; a labelled pair that the build did not load (a rule REJECT, a title neighbour outside ``candidate_pairs``)
    is added with its ``band_initial`` / signals when ``pair_decisions`` / ``candidate_pairs`` have them. Pairs of
    the same account (``same_supplier``) are left out, as in the decisions query.
    """
    labels = {k: v for k, v in _trusted_verdicts(member_pids).items() if v[0] in (SAME, DIFFERENT)}
    info = {"enabled": True, "labels": len(labels), "overridden": 0, "added": 0,
            "by_source": dict(sorted(Counter(src for _v, src in labels.values()).items()))}
    if not labels:
        return info
    idx = {(r[0], r[1]): i for i, r in enumerate(pairs_raw)}
    for key, (verdict, src) in labels.items():
        i = idx.get(key)
        if i is None:
            continue
        a, b, band, was_gray, v0, reason, vis, ttl, fz, s0 = pairs_raw[i]
        if (v0, s0) == (verdict, src):
            continue
        pairs_raw[i] = (a, b, ACCEPT if verdict == SAME else REJECT, was_gray, verdict,
                        "HUMAN_SAME" if verdict == SAME else "HUMAN_DIFFERENT", vis, ttl, fz, src)
        info["overridden"] += 1
    missing = sorted(k for k in labels if k not in idx)
    if missing:
        join_cp = "LEFT JOIN candidate_pairs cp ON cp.pid_a = k.a AND cp.pid_b = k.b" if has_cp else ""
        sig = "cp.visual_cos, cp.title_cos_minilm" if has_cp else "NULL, NULL"
        same_sql = "COALESCE(cp.same_supplier, d.same_supplier, FALSE)" if has_cp else "COALESCE(d.same_supplier, FALSE)"
        found = {}
        for a, b, bi, same, vis, ttl, fz in _rows(
            f"""SELECT k.a, k.b, d.band_initial, {same_sql}, {sig}, d.fused
                FROM unnest(%s::bigint[], %s::bigint[]) AS k(a, b)
                LEFT JOIN pair_decisions d ON d.pid_a = k.a AND d.pid_b = k.b AND d.build_version = %s
                {join_cp}""",
            [[k[0] for k in missing], [k[1] for k in missing], src_build],
        ):
            found[(int(a), int(b))] = (bi, bool(same), _f(vis), _f(ttl), _f(fz))
        for key in missing:
            bi, same, vis, ttl, fz = found.get(key, (None, False, None, None, None))
            if same:
                continue
            verdict, src = labels[key]
            pairs_raw.append((key[0], key[1], ACCEPT if verdict == SAME else REJECT, bi == GRAY, verdict,
                              "HUMAN_SAME" if verdict == SAME else "HUMAN_DIFFERENT", vis, ttl,
                              fz if fz is not None else fused_score(vis, ttl), src))
            info["added"] += 1
    return info


# ── loading ───────────────────────────────────────────────────────────────────
def load_build(
    build: str,
    *,
    decisions_build: str | None = None,
    cfg: Mapping | None = None,
    prior_source: str = "auto",
    progress: Callable[[str], None] | None = None,
    supplier_identity: str | None = "build",
    cluster_ids: Collection[int] | None = None,
    row_cache: dict | None = None,
) -> BuildData:
    """Load the PRODUCT clusters of ``build`` and all the evidence around them.

    ``supplier_identity`` (D-221): ``build`` (default) = the ``supplier_identity_version`` the clusterizer recorded
    in the build's ``clusters_v2`` rows (None for builds before 0023: accounts); ``auto`` / ``none`` / a version as
    in ``supplier_identity.resolve_version``. With a version every supplier id (members, the other side of the
    external pairs, the title_core prior) is replaced by its identity, so ``k`` and P(S ≤ 2) count identities.

    ``cluster_ids`` (reports on a sample, H-373): only those clusters are returned with their pairs; the members of
    every cluster (``cluster_of``, ``unit_suppliers``, families, the prior counts) still come from the whole build,
    and ``population`` keeps (k, has_visual) of every cluster so ``score_build`` fits the whole build's prior. The
    pairs, their labels and ``paired_pids`` are read only for the members of the selected clusters.

    ``row_cache`` (a dict the caller keeps): the rows of every query of this function are memoised by (SQL,
    parameters), so a second load of the same build and sample with another ``supplier_identity`` (the identity report
    loads accounts and identities) does not read the pairs again; the identity mapping happens in Python.
    """
    cfg = cfg or WINNERS_V1
    selected = None if cluster_ids is None else frozenset(int(c) for c in cluster_ids)
    fetch_rows = _rows if row_cache is None else (lambda sql, params=None: _cached_rows(row_cache, sql, params))
    say = progress or (lambda msg: log.info(msg))
    id_version, id_source = _identity_version(build, supplier_identity)
    group_of = si.load_group_map(id_version)
    say(f"supplier identity: {id_version or 'none (accounts)'} [{id_source}]"
        + (f"; {len(group_of):,} accounts grouped" if id_version else ""))

    clusters: dict[int, ClusterRow] = {}
    for c in ClusterV2.objects.filter(build_version=build, level=ClusterV2.LEVEL_PRODUCT).order_by("cluster_id").values(
        "cluster_id", "canonical_title", "representative_product_id", "n_suppliers", "n_listings", "parent_id"
    ):
        clusters[c["cluster_id"]] = ClusterRow(
            cluster_id=c["cluster_id"],
            canonical_title=c["canonical_title"],
            representative_product_id=c["representative_product_id"],
            n_suppliers_stored=int(c["n_suppliers"] or 0),
            n_listings_stored=int(c["n_listings"] or 0),
            family_id=c["parent_id"],
        )
    say(f"{len(clusters)} PRODUCT clusters in build {build!r}")
    has_pe = _table_exists("product_embeddings")
    visual_sql = (
        "EXISTS (SELECT 1 FROM product_embeddings e WHERE e.product_id = p.product_id AND e.embedding_visual IS NOT NULL)"
        if has_pe else "FALSE"
    )
    rows = fetch_rows(
        f"""SELECT m.cluster_id, p.product_id, p.supplier_id, p.is_active, p.listing_kind,
                   p.sale_price, p.suggested_price, {_STOCK_SQL} AS stock, {visual_sql} AS has_visual,
                   m.join_method
            FROM cluster_membership_v2 m
            JOIN clusters_v2 c ON c.cluster_id = m.cluster_id
            JOIN products p ON p.product_id = m.product_id
            WHERE c.build_version = %s AND c.level = 'PRODUCT' AND m.level = 'PRODUCT'
            ORDER BY m.cluster_id, p.product_id""",
        [build],
    )
    cluster_of: dict[int, int] = {}
    for cid, pid, sup, active, kind, sale, sugg, stock, vis, join in rows:
        c = clusters.get(cid)
        if c is None:
            continue
        c.members.append(Member(int(pid), None if sup is None else int(sup), bool(active), kind,
                                _f(sale), _f(sugg), float(stock or 0), bool(vis), join,
                                si.identity_of(group_of, sup)))
        cluster_of[int(pid)] = cid
    say(f"{len(rows)} PRODUCT memberships loaded")

    mismatches = []
    recorded = _recorded_identity_version(build)
    for c in clusters.values():
        # recount over the loaded members: same rule as saturation_metrics.distinct_active_suppliers (active,
        # sellable kind, supplier not NULL), in identities (k) and accounts
        c.k, c.n_accounts = len(c.suppliers), len(c.accounts)
        # the stored n_suppliers is in the unit the build recorded: identities of its version, else accounts
        recount = c.k if recorded == id_version else (c.n_accounts if recorded is None else c.k)
        if recount != c.n_suppliers_stored:
            mismatches.append({"cluster_id": c.cluster_id, "stored": c.n_suppliers_stored, "recount": recount})
        prices = [m.sale_price for m in c.eligible_members if m.sale_price]
        c.price_min, c.price_max = (min(prices), max(prices)) if prices else (None, None)
    if mismatches:
        say(f"WARNING: {len(mismatches)} clusters whose stored n_suppliers differs from the recount")
    unit_suppliers = {cid: c.suppliers for cid, c in clusters.items()}
    fam: dict[int, set] = defaultdict(set)
    for c in clusters.values():
        if c.family_id is not None:
            fam[c.family_id] |= set(c.suppliers)
    family_suppliers = {fid: len(sups) for fid, sups in fam.items()}

    sellable = {  # product -> supplier identity (the account without an identity map)
        int(pid): si.identity_of(group_of, sup)
        for pid, sup in fetch_rows(
            "SELECT product_id, supplier_id FROM products WHERE is_active AND listing_kind = ANY(%s) "
            "AND supplier_id IS NOT NULL",
            [list(ELIGIBLE_LISTING_KINDS)],
        )
    }
    member_pids = sorted(cluster_of) if selected is None else \
        sorted(p for p, c in cluster_of.items() if c in selected)
    if selected is not None:
        say(f"sample: {sum(1 for c in clusters if c in selected)} of {len(clusters)} clusters, "
            f"{len(member_pids)} member products")
    src_build = _decisions_source_build(build, decisions_build)
    if src_build is not None and src_build != build and not decisions_build:
        # Not an error (the demo build has no decisions of its own), but never silent: after a
        # crash between the clusters and the decisions of a build, its winners would be scored
        # with another build's bands and verdicts (review 2, H-189).
        say(f"WARNING: pair_decisions has no rows for build {build!r}; using those of {src_build!r} "
            f"(pass --decisions-build to choose explicitly)")
    has_cp = _table_exists("candidate_pairs")
    paired_pids: frozenset | None = None
    if has_cp:
        has_same = "same_supplier" in _columns("candidate_pairs")
        if selected is None:
            cross = "WHERE NOT same_supplier" if has_same else ""
            paired_pids = frozenset(
                int(p) for (p,) in fetch_rows(
                    f"SELECT pid_a FROM candidate_pairs {cross} UNION SELECT pid_b FROM candidate_pairs {cross}")
            )
        else:  # only the members of the sample are asked about (winner_score's has_pairs)
            cross = "AND NOT cp.same_supplier" if has_same else ""
            paired_pids = frozenset(
                int(p) for (p,) in fetch_rows(
                    f"""SELECT u.pid FROM unnest(%s::bigint[]) AS u(pid)
                        WHERE EXISTS (SELECT 1 FROM candidate_pairs cp WHERE cp.pid_a = u.pid {cross})
                           OR EXISTS (SELECT 1 FROM candidate_pairs cp WHERE cp.pid_b = u.pid {cross})""",
                    [member_pids])
            ) if member_pids else frozenset()
    pairs_raw: list[tuple] = []  # (a, b, band, was_gray, verdict, reason, visual, title, fused, verdict source)
    overlay: dict = {"enabled": False}
    judged: list[tuple] = []  # (band before the judge, fused, SAME/DIFFERENT, has_visual)
    q_sources: list[str] = []
    if src_build is not None:
        source = SOURCE_DECISIONS
        join_cp = (
            "LEFT JOIN candidate_pairs cp ON cp.pid_a = d.pid_a AND cp.pid_b = d.pid_b" if has_cp else ""
        )
        sig = "cp.visual_cos, cp.title_cos_minilm" if has_cp else "NULL, NULL"
        bsrc = "d.band_source" if "band_source" in _columns("pair_decisions") else "NULL"
        keep = ("d.build_version = %s AND NOT d.same_supplier AND d.band <> 'SAME_SUPPLIER' "
                "AND (d.band <> 'REJECT' OR d.band_initial = 'GRAY' OR d.reason LIKE 'HUMAN%%')")
        if selected is None:
            pair_sql = f"""SELECT d.pid_a, d.pid_b, d.band, d.band_initial, d.reason, {sig}, d.fused, {bsrc}
                FROM pair_decisions d {join_cp}
                WHERE {keep} AND (d.pid_a = ANY(%s) OR d.pid_b = ANY(%s))"""
            pair_params = [src_build, member_pids, member_pids]
        else:
            # a sample: one index probe per member and side (the OR over two arrays scans the whole build and hashes
            # all of candidate_pairs: 181 s for 8,078 members of cv2.7, H-381); UNION drops the pairs seen twice
            pair_sql = " UNION ".join(
                f"""SELECT d.pid_a, d.pid_b, d.band, d.band_initial, d.reason, {sig}, d.fused, {bsrc}
                    FROM unnest(%s::bigint[]) AS u(pid) JOIN pair_decisions d ON d.{side} = u.pid {join_cp}
                    WHERE {keep}""" for side in ("pid_a", "pid_b"))
            pair_params = [member_pids, src_build, member_pids, src_build]
        for a, b, band, bi, reason, vis, ttl, fz, bs in fetch_rows(pair_sql, pair_params) if member_pids else []:
            verdict = _decision_verdict(band, bi, reason)
            fz = _f(fz) if fz is not None else fused_score(vis, ttl)
            pairs_raw.append((int(a), int(b), band, bi == GRAY, verdict, reason, _f(vis), _f(ttl), fz,
                              _decision_source(verdict, reason, bs)))
        if cfg.get("label_overlay", True):
            overlay = _overlay_labels(pairs_raw, member_pids, src_build, has_cp)
            say(f"label overlay: {overlay['labels']} trusted labels on member pairs {overlay['by_source']}; "
                f"{overlay['overridden']} decisions overridden, {overlay['added']} pairs added")
        # judged samples for q: the decisions build's own judge verdicts ...
        seen_j: set[tuple[int, int]] = set()
        vis_sel = "cp.visual_cos IS NOT NULL" if has_cp else "FALSE"
        for a, b, bi, fz, rel, hv in fetch_rows(
            f"""SELECT d.pid_a, d.pid_b, d.band_initial, d.fused, d.judge_relation, {vis_sel}
                FROM pair_decisions d {join_cp}
                WHERE d.build_version = %s AND NOT d.same_supplier AND d.judge_relation IS NOT NULL""",
            [src_build],
        ):
            v = verdict_from_relation(rel, cfg)
            if v is not None:
                judged.append((bi, _f(fz), v, bool(hv)))
                seen_j.add((int(a), int(b)))
        if judged:
            q_sources.append(f"pair_decisions:{src_build}")
        # ... plus pair_judgments on the build's pairs that its judge did not see
        judge = {k: v for k, v in _judge_verdicts(None, cfg).items() if v is not None and k not in seen_j}
        if judge:
            keys = list(judge)
            n0 = len(judged)
            for a, b, bi, fz, hv in fetch_rows(
                f"""SELECT d.pid_a, d.pid_b, d.band_initial, d.fused, {vis_sel} FROM pair_decisions d
                   JOIN unnest(%s::bigint[], %s::bigint[]) AS k(a, b) ON d.pid_a = k.a AND d.pid_b = k.b
                   {join_cp}
                   WHERE d.build_version = %s AND NOT d.same_supplier""",
                [[k[0] for k in keys], [k[1] for k in keys], src_build],
            ):
                judged.append((bi, _f(fz), judge[(int(a), int(b))], bool(hv)))
            if len(judged) > n0:
                q_sources.append(f"pair_judgments sobre pares de {src_build}")
    elif has_cp:
        source = SOURCE_FALLBACK
        b = cfg["bands"]
        vis_floor = min(b["title_exact_visual_min"], b["phash_visual_min"], b["gray_visual_min"])
        judge = _judge_verdicts(None, cfg)
        trusted = _trusted_verdicts(member_pids)
        seen: set[tuple[int, int]] = set()
        for a, bb, vis, ttl, jac, ph, pr, tce in fetch_rows(
            """SELECT pid_a, pid_b, visual_cos, title_cos_minilm, token_jaccard, phash_min_hamming,
                      price_ratio, title_core_equal
               FROM candidate_pairs
               WHERE NOT same_supplier AND (pid_a = ANY(%s) OR pid_b = ANY(%s))
                 AND NOT (visual_cos IS NOT NULL AND visual_cos < %s
                          AND title_cos_minilm IS NOT NULL AND title_cos_minilm < %s)""",
            [member_pids, member_pids, vis_floor, b["reject_title_below"]],
        ):
            key = (int(a), int(bb))
            seen.add(key)
            band0, reason = classify_band(vis, ttl, jac, ph, pr, bool(tce), cfg)
            hv, hsrc = trusted.get(key, (None, None))
            band, verdict, vsrc = _fold(band0, hv, judge.get(key), hsrc)
            pairs_raw.append((key[0], key[1], band, band0 == GRAY, verdict, reason, _f(vis), _f(ttl),
                              fused_score(vis, ttl), vsrc))
        for key, (hv, hsrc) in trusted.items():  # labelled pairs outside the prefilter
            if key not in seen and hv is not None:
                pairs_raw.append((key[0], key[1], ACCEPT if hv == SAME else REJECT, False, hv, "HUMAN",
                                  None, None, None, hsrc or SRC_HUMAN))
        if judge:  # judged samples: every judged pair with the fallback band it would get
            keys = list(judge)
            for a, bb, vis, ttl, jac, ph, pr, tce in fetch_rows(
                """SELECT cp.pid_a, cp.pid_b, visual_cos, title_cos_minilm, token_jaccard, phash_min_hamming,
                          price_ratio, title_core_equal
                   FROM candidate_pairs cp
                   JOIN unnest(%s::bigint[], %s::bigint[]) AS k(a, b) ON cp.pid_a = k.a AND cp.pid_b = k.b
                   WHERE NOT cp.same_supplier""",
                [[k[0] for k in keys], [k[1] for k in keys]],
            ):
                v = judge.get((int(a), int(bb)))
                if v is not None:
                    judged.append((classify_band(vis, ttl, jac, ph, pr, bool(tce), cfg)[0], fused_score(vis, ttl), v,
                                   vis is not None))
            if judged:
                q_sources.append("pair_judgments (bandas D-041)")
    else:
        source = SOURCE_NONE

    q_same = sum(1 for bi, _, v, _h in judged if bi == GRAY and v == SAME)
    q_diff = sum(1 for bi, _, v, _h in judged if bi == GRAY and v == DIFFERENT)
    q_src = " + ".join(q_sources) if q_sources else "solo los priors Beta (sin pares juzgados)"
    for a, b, band, was_gray, verdict, reason, vis, ttl, fz, vsrc in pairs_raw:
        for inside, other in ((a, b), (b, a)):
            cid = cluster_of.get(inside)
            if cid is None or cluster_of.get(other) == cid or (selected is not None and cid not in selected):
                continue
            other_sup = sellable.get(other)
            if other_sup is None:
                continue
            clusters[cid].pairs.append(
                PairEvidence(inside, other, other_sup, band, was_gray, verdict, vis, ttl, reason, fz,
                             verdict_source=vsrc))
    say(f"{len(pairs_raw)} candidate pairs from {source} ({src_build or '-'}); "
        f"{len(judged)} judged pairs for q (gray SAME={q_same} DIFFERENT={q_diff})")

    counts = [c.k for c in clusters.values() if c.k >= 1]
    visual_counts = [c.k for c in clusters.values()
                     if c.k >= 1 and any(m.has_visual for m in c.eligible_members)]
    use_title = prior_source == "title_core" or (prior_source == "auto" and len(counts) < cfg["prior_min_clusters"])
    visual_only = False
    if use_title:
        ident = "COALESCE(g.group_id, p.supplier_id)" if id_version else "p.supplier_id"
        join_g = ("LEFT JOIN supplier_groups g ON g.supplier_id = p.supplier_id AND g.version = %s"
                  if id_version else "")
        counts = [
            int(n)
            for (n,) in fetch_rows(
                f"""SELECT COUNT(DISTINCT {ident}) FROM products p {join_g}
                   WHERE p.is_active AND p.listing_kind = ANY(%s) AND p.supplier_id IS NOT NULL
                     AND p.title_core IS NOT NULL AND p.title_core <> '' GROUP BY p.title_core""",
                ([id_version] if id_version else []) + [list(ELIGIBLE_LISTING_KINDS)],
            )
        ]
        psrc = "title_core"
    elif len(visual_counts) >= cfg["prior_min_clusters"]:
        counts, psrc, visual_only = visual_counts, "build (estrato con embedding visual)", True
    else:
        psrc = "build"
    population = None
    if selected is not None:
        population = [(c.k, any(m.has_visual for m in c.eligible_members)) for c in clusters.values()]
    return BuildData(
        build=build,
        clusters=[c for cid, c in clusters.items() if selected is None or cid in selected],
        cluster_of=cluster_of,
        unit_suppliers=unit_suppliers,
        source=source,
        source_build=src_build,
        q_gray_counts=(int(q_same), int(q_diff)),
        q_gray_source=q_src,
        judged_samples=judged,
        prior_counts=counts,
        prior_source=psrc,
        prior_visual_only=visual_only,
        family_suppliers=family_suppliers,
        recount_mismatches=mismatches,
        loaded_at=datetime.now(dt_tz.utc).isoformat(timespec="seconds"),
        paired_pids=paired_pids,
        supplier_identity_version=id_version,
        supplier_identity_source=id_source,
        label_overlay=overlay,
        population=population,
    )


def _recorded_identity_version(build: str) -> str | None:
    """``supplier_identity_version`` recorded by the clusterizer in the build (None: accounts / before 0023)."""
    vs = sorted({v for v in ClusterV2.objects.filter(build_version=build, level=ClusterV2.LEVEL_PRODUCT)
                .exclude(supplier_identity_version=None).values_list("supplier_identity_version", flat=True)
                .distinct()})
    return vs[0] if vs else None


def _identity_version(build: str, requested: str | None) -> tuple[str | None, str]:
    """(version, source) of the supplier identity to count with (see ``load_build``)."""
    req = (requested or "build").strip()
    if req.lower() == "build":
        v = _recorded_identity_version(build)
        if v and not si.rows_count(v):
            raise si.IdentityUnavailable(
                f"el build {build!r} contó identidades {v!r} pero supplier_groups no tiene filas de esa versión: "
                f"corra build_supplier_groups --version {v} o use --supplier-identity none")
        return v, "build"
    return si.resolve_version(req), "option"


# ── scoring (pure over BuildData) ─────────────────────────────────────────────
def effective_lfdr_max(cfg: Mapping) -> float:
    """Local cap on each candidate's lfdr: ``cfg["lfdr_max"]`` or ``2·alpha`` (capped at 1)."""
    v = cfg.get("lfdr_max")
    return float(min(1.0, 2.0 * float(cfg["alpha"]) if v is None else float(v)))


def gray_tier_labels(edges) -> list[str]:
    edges = list(edges)
    if not edges:
        return ["sin foto", "con foto"]
    labs = [f"con foto, fused < {edges[0]}"] + [f"con foto, fused ≥ {e}" for e in edges]
    return ["sin foto"] + labs


def estimate_q(judged, cfg: Mapping) -> tuple[list[float], float, dict]:
    """Probabilities that a pending unit is a true duplicate, from judged pairs.

    * gray, per tier (``gray_tier``: without photo / with photo by fused-score tier):
      Beta ``q_gray_prior`` updated with the judged pairs whose band before the judge
      was GRAY, with the SAME count divided by ``judge_sensitivity`` (the judge misses
      duplicates; its false "same" rate is not subtracted, D-074);
    * accepted but unmerged: Beta ``q_accept_prior`` updated with the judged
      ACCEPT-band pairs (``q_accept_unmerged`` when there are none).
    Overrides for the sensitivity analysis: ``q_gray_override`` / ``q_gray_scale``,
    ``q_accept_override``; ``q_gray_tiers_override`` / ``q_counts_override`` pin the
    values of a persisted run (the judged-pair tables grow while other agents work).
    ``judged`` rows are ``(band before the judge, fused, SAME/DIFFERENT[, has_visual])``.
    """
    edges = list(cfg["q_gray_fused_edges"])
    sens = float(cfg.get("judge_sensitivity") or 1.0)
    n_tiers = len(edges) + 2
    counts = {"gray_tiers": [], "accept": [0, 0], "judge_sensitivity": sens}
    samples = [(r[0], r[1], r[2], (r[3] if len(r) > 3 else True)) for r in judged]
    tiers = []
    for t in range(n_tiers):
        ns = sum(1 for bi, fz, v, hv in samples if bi == GRAY and gray_tier(hv, fz, edges) == t and v == SAME)
        nd = sum(1 for bi, fz, v, hv in samples if bi == GRAY and gray_tier(hv, fz, edges) == t and v == DIFFERENT)
        counts["gray_tiers"].append([ns, nd])
        n_same = min(ns / sens, ns + nd)
        if cfg.get("q_gray_override") is None:
            q = q_gray_estimate(n_same, ns + nd - n_same, cfg)
        else:
            q = float(cfg["q_gray_override"])
        tiers.append(min(1.0, q * float(cfg.get("q_gray_scale", 1.0))))
    pinned = cfg.get("q_gray_tiers_override")
    if pinned is not None and len(pinned) == len(tiers):  # reproduce a persisted run exactly
        tiers = [min(1.0, float(q) * float(cfg.get("q_gray_scale", 1.0))) for q in pinned]
    ns = sum(1 for bi, _, v, _h in samples if bi == ACCEPT and v == SAME)
    nd = sum(1 for bi, _, v, _h in samples if bi == ACCEPT and v == DIFFERENT)
    counts["accept"] = [ns, nd]
    if cfg.get("q_counts_override") is not None:
        counts = cfg["q_counts_override"]
    if cfg.get("q_accept_override") is not None:
        qa = float(cfg["q_accept_override"])
    elif ns + nd:
        qa = q_gray_estimate(ns, nd, cfg, prior_key="q_accept_prior")
    else:
        qa = float(cfg["q_accept_unmerged"])
    return tiers, qa, counts


def derive_lam(counts, cfg: Mapping) -> float:
    """Expected intruders per cluster: ``cfg["lam"]`` if forced, else
    ``intruder_rate · mean(k - 1)`` over ``counts`` (see config / D-072)."""
    if cfg.get("lam") is not None:
        return float(cfg["lam"])
    ks = [int(k) for k in counts if k and int(k) >= 1]
    if not ks:
        return 0.0
    return float(cfg["intruder_rate"]) * float(statistics.fmean(ks) - 1.0)


def _judge_verified(c: ClusterRow, cfg: Mapping) -> bool:
    """Every supplier (identity) other than the representative's joined through the judge or a human."""
    elig = c.eligible_members
    if len({m.identity for m in elig}) < 2:
        return False
    rep_sup = next((m.identity for m in elig if m.product_id == c.representative_product_id), elig[0].identity)
    methods = set(cfg["judge_join_methods"])
    by_sup: dict[int, set] = defaultdict(set)
    for m in elig:
        by_sup[m.identity].add(m.join_method)
    return all(by_sup[s] & methods for s in by_sup if s != rep_sup)


def _r(x, n=6):
    return None if x is None else round(float(x), n)


def score_build(data: BuildData, cfg: Mapping | None = None, *, prior: st.Prior | None = None) -> BuildScore:
    """Score every PRODUCT cluster of ``data`` (see ``stats`` for the model)."""
    cfg = dict(cfg or WINNERS_V1)
    pi = float(cfg["pi"])
    thr = int(cfg["winner_threshold"])
    q_tiers, q_accept, q_counts = estimate_q(data.judged_samples, cfg)
    edges = list(cfg["q_gray_fused_edges"])

    def q_gray(p: PairEvidence) -> float:
        return q_tiers[gray_tier(p.visual_cos is not None, p.fused, edges)]

    lfdr_max = effective_lfdr_max(cfg)
    explicit = cfg["error_model"] == "explicit"
    if cfg["error_model"] not in ("explicit", "rho"):
        raise ValueError("error_model must be 'explicit' or 'rho'")

    counts = data.prior_counts or [c.k for c in data.clusters if c.k >= 1]
    lam_base = derive_lam(counts, cfg)
    prep = []
    for c in data.clusters:
        elig = c.eligible_members
        has_visual = any(m.has_visual for m in elig)
        evid = summarize_cluster(c.suppliers, c.pairs, data.unit_of, q_gray, cfg, q_accept=q_accept)
        rho_base = cfg["rho_visual"] if has_visual else cfg["rho_text_only"]
        if explicit:
            rho, pq, ps = rho_base, evid.pending_q, evid.pending_size
        else:
            f = evid.n_gray_pending / evid.n_gray_pairs if evid.n_gray_pairs else 0.0
            rho, pq, ps = round(max(cfg["rho_min"], rho_base - cfg["rho_gray_delta"] * f), 3), [], []
        lam = cfg["lam_judge_verified"] if _judge_verified(c, cfg) else lam_base
        prep.append((c, elig, has_visual, evid, float(rho), float(lam), pq, ps))

    if prior is None:
        if data.population is not None and explicit:
            # a sample of the build (load_build(cluster_ids=...)): with the explicit error model rho only depends on
            # has_visual, so the prior is the one the whole build would fit
            rhos = [cfg["rho_visual"] if hv else cfg["rho_text_only"] for k, hv in data.population
                    if k >= 1 and (hv or not data.prior_visual_only)] or [cfg["rho_visual"]]
        else:
            rhos = [p[4] for p in prep if p[0].k >= 1 and (p[2] or not data.prior_visual_only)] or [cfg["rho_visual"]]
        prior = st.fit_prior(counts, rho=float(statistics.fmean(rhos)), lam=lam_base, pi=pi)
        prior = st.Prior(r=prior.r, mu=prior.mu, method=prior.method, n_obs=prior.n_obs, loglik=prior.loglik,
                         fit_params={**prior.fit_params, "counts_source": data.prior_source})
    # (a sample's smax comes from the sample: a larger support only adds prior tail < 1e-12 to p_low, and the k of
    # the whole build would make every posterior of the sample ~100x slower, H-381)
    k_max = max([p[0].k + sum(p[7]) for p in prep] + [thr + 1])
    # smax_k_cap (reports on a sample, H-381): the support is sized for at most this many suppliers. Only clusters with
    # hundreds of pending suppliers need more, and their p_low is ~0 either way; the likelihoods over a support of
    # thousands are most of the scoring time. None (default) = the whole support, as score_winners_v2 does.
    if cfg.get("smax_k_cap"):
        k_max = min(k_max, max(int(cfg["smax_k_cap"]), thr + 1))
    smax = st.support_size(k_max, prior, pi)

    rows: list[ClusterScore] = []
    now = timezone.now().isoformat(timespec="seconds")
    for c, elig, has_visual, evid, rho, lam, pq, ps in prep:
        k = c.k
        status = st.verification_status(k, data.has_candidate_data and has_visual, evid.n_gray_pending,
                                        len(evid.judged_same_suppliers), n_label_examined=evid.n_pairs_labeled)
        margin = st.margin_est(((m.sale_price, m.suggested_price) for m in elig),
                               min_price=cfg["price_min_cop"], max_margin=cfg["margin_max_plausible"])
        in_stock = any(m.stock > 0 for m in elig)
        if k >= 1:
            post = st.posterior_s(k, prior, rho, lam, pi, pending_q=pq, pending_size=ps, smax=smax)
            p_low = st.p_low_saturation(post, thr)
            s_up = float(st.s_upper(post, 0.90))
            e_s = post.mean()
            # compute_p_low_lb=False (reports that do not show it, H-381): half of the scoring time is this bound
            p_lb = None
            if cfg.get("compute_p_low_lb", True):
                p_lb = st.p_low_lower_bound(k, prior, rho, lam, pi, pending_q=pq, pending_size=ps,
                                            n0=cfg["pessimistic_n0"], level=cfg["pessimistic_level"], smax=smax)
            p_le = st.p_le(post, EXPLORER_M)
            s_ci = st.s_credible_interval(post, 0.90)
        else:
            p_low = p_lb = s_up = e_s = None
            p_le, s_ci = None, None
        price_ok = any((m.sale_price or 0) >= cfg["price_min_cop"] for m in elig)
        reason = None
        if k < 1:
            reason = "sin listados vendibles activos"
        elif len(elig) < cfg["min_listings"]:
            reason = f"menos de {cfg['min_listings']} listados vendibles"
        elif k > thr:
            reason = f"{k} proveedores (> {thr})"
        elif status == WinnerV2.STATUS_REJECTED:
            reason = "el juez confirmó duplicados de otros proveedores"
        elif not price_ok:
            reason = f"precio de venta no plausible (< {cfg['price_min_cop']:,.0f} COP)"
        has_pairs = (None if data.paired_pids is None
                     else any(m.product_id in data.paired_pids for m in elig))
        score, score_parts = st.winner_score(
            p_low, margin, has_photo=has_visual, n_listings=len(elig), has_pairs=has_pairs,
            stock=sum(max(m.stock, 0.0) for m in elig), weights=cfg.get("score_weights"))
        rows.append(
            ClusterScore(
                cluster_id=c.cluster_id, canonical_title=c.canonical_title, k=k, k_stored=c.n_suppliers_stored,
                n_listings_eligible=len(elig), has_visual=has_visual, rho=rho, lam=lam, evidence=evid,
                p_low=p_low, p_low_lb=p_lb, s_upper90=s_up, e_s=e_s, margin=margin, in_stock=in_stock,
                status=status, eligible=reason is None, ineligible_reason=reason, winner_score=score,
                tier=competition_tier(k), price_min=c.price_min, price_max=c.price_max, n_accounts=c.n_accounts,
                p_le=p_le, s_ci90=s_ci, price_ok=price_ok,
            )
        )
        rows[-1].breakdown = {"score": score_parts}  # completed after the FDR step

    elig_rows = [r for r in rows if r.eligible]
    fdr = st.bayes_fdr_select([r.p_low for r in elig_rows], alpha=float(cfg["alpha"]),
                              lfdr_max=lfdr_max)
    for r, sel in zip(elig_rows, fdr.selected):
        r.is_candidate = bool(sel)
    cands = sorted((r for r in rows if r.is_candidate), key=lambda r: (-r.winner_score, -(r.p_low or 0), r.cluster_id))
    prev = None
    for i, r in enumerate(cands, 1):
        r.rank = i
        # Strict order (H-153): a candidate whose score equals the previous one's (same p_low,
        # margin, photo, listings and stock: near-identical listings) goes one step below it.
        # The rank key above decides who; the step is recorded in breakdown.score.tie_break.
        score = round(float(r.winner_score), 9)
        if prev is not None and score >= prev:
            adjusted = round(prev - st.SCORE_TIE_STEP, 9)
            r.breakdown["score"]["tie_break"] = round(score - adjusted, 9)
            score = adjusted
        r.winner_score = prev = score
    for r, c in zip(rows, data.clusters):
        r.log = _verification_log(r, c, data, now, fdr.p_cutoff)

    params = {
        "version": cfg["version"], "error_model": cfg["error_model"], "pi": pi, "alpha": cfg["alpha"],
        "rho_visual": cfg["rho_visual"], "rho_text_only": cfg["rho_text_only"], "lam": round(lam_base, 6),
        "lam_forced": cfg["lam"] is not None, "intruder_rate": cfg["intruder_rate"],
        "q_gray_tiers": [round(q, 6) for q in q_tiers], "q_gray_fused_edges": edges,
        "q_gray_logit_shift": float(cfg.get("q_gray_logit_shift", 0.0) or 0.0),
        "q_gray_tier_labels": gray_tier_labels(edges), "judge_sensitivity": cfg.get("judge_sensitivity"),
        "q_accept_unmerged": round(q_accept, 6), "q_judged_counts": q_counts,
        "q_judged_same": cfg["q_judged_same"],
        "pessimistic_n0": cfg["pessimistic_n0"], "pessimistic_level": cfg["pessimistic_level"],
        "min_listings": cfg["min_listings"], "lfdr_max": lfdr_max,
        "price_min_cop": cfg["price_min_cop"], "margin_max_plausible": cfg["margin_max_plausible"],
        "q_gray_source": cfg.get("q_source_override") or data.q_gray_source,
        "evidence_source": data.source, "evidence_build": data.source_build,
        "supplier_identity_version": data.supplier_identity_version,
        "label_overlay": bool(cfg.get("label_overlay", True)),
        "prior": prior.as_dict(), "smax": smax,
    }
    fdr_info = {"alpha": fdr.alpha, "lfdr_max": lfdr_max, "set_fdr": round(fdr.fdr, 6),
                "n_selected": fdr.n_selected,
                "p_cutoff": _r(fdr.p_cutoff), "n_eligible": len(elig_rows)}
    by_id = {c.cluster_id: c for c in data.clusters}
    for r in rows:
        ev = r.evidence
        r.breakdown = {
            "model": "winners-v2",
            "n_suppliers": r.k,
            "n_suppliers_stored": r.k_stored,
            # D-221: accounts behind the k suppliers; k counts identities when supplier_identity_version is set
            "n_accounts": r.n_accounts,
            "supplier_identity_version": data.supplier_identity_version,
            "n_listings_eligible": r.n_listings_eligible,
            "p_low": _r(r.p_low),
            "p_low_lb": _r(r.p_low_lb),
            "s_upper90": r.s_upper90,
            # D-420: P(S <= m) for m = 1..4 (same posterior; "2" = p_low) and the 90 % equal-tailed interval of S
            "p_le": None if r.p_le is None else {str(m): _r(p) for m, p in r.p_le.items()},
            "s_ci90": None if r.s_ci90 is None else list(r.s_ci90),
            "e_s": _r(r.e_s, 4),
            "rho": r.rho,
            "lam": r.lam,
            "has_visual": r.has_visual,
            # Upper bound of S inside the snapshot IF every duplicate fell in the same FAMILY
            # (concept); families split real products (H-068), so it is context, not a constraint.
            "family": {"cluster_id": fam_id, "n_suppliers": data.family_suppliers.get(fam_id)}
            if (fam_id := by_id[r.cluster_id].family_id) is not None else None,
            "pending": {
                **ev.counts(),
                "units": [
                    {"key": f"{u.key[0]}:{u.key[1]}", "kind": u.kind, "q": _r(u.q, 4), "new_suppliers": u.size,
                     "pair": [u.best_pair.member_pid, u.best_pair.other_pid],
                     "visual_cos": _r(u.best_pair.visual_cos, 4)}
                    for u in ev.units[:10]
                ],
            },
            "margin": _r(r.margin),
            "in_stock": r.in_stock,
            "status": r.status,
            # D-321: who resolved the doubtful pairs (judge / scorer / claude / mixed / none) and how many external
            # pairs a CLAUDE label decided; the API reads these two keys (legacy rows: the pending counts)
            "verification_basis": verification_basis(ev.counts()),
            "n_pairs_claude": ev.n_pairs_claude,
            "eligible": r.eligible,
            "ineligible_reason": r.ineligible_reason,
            "fdr": {**fdr_info, "selected": r.is_candidate},
            "score": r.breakdown["score"],
            "params": params,
        }
    return BuildScore(build=data.build, cfg=cfg, prior=prior, q_gray=q_tiers, q_accept=q_accept, fdr=fdr,
                      rows=rows, data=data, lfdr_max=lfdr_max)


def _outcome(r: ClusterScore, p_cutoff: float | None) -> str:
    if r.is_candidate:
        return f"candidato (rank {r.rank}); P(S ≤ 2) = {r.p_low:.3f}"
    if r.ineligible_reason:
        return f"no elegible: {r.ineligible_reason}"
    cut = "sin candidatos" if p_cutoff is None else f"corte {p_cutoff:.3f}"
    return f"no seleccionado: P(S ≤ 2) = {r.p_low:.3f} ({cut})"


def _verification_log(r: ClusterScore, c: ClusterRow, data: BuildData, now: str,
                      p_cutoff: float | None = None) -> list[dict]:
    ev = r.evidence
    ident = data.supplier_identity_version
    extra = (f"; {r.n_accounts} cuentas, identidad {ident}" if ident and r.n_accounts is not None else "")
    out = [{
        "step": "recount", "at": now,
        "detail": f"{r.k} proveedores distintos activos con listados vendibles (almacenado: {r.k_stored}{extra})",
        "n_suppliers": r.k, "n_suppliers_stored": r.k_stored, "n_accounts": r.n_accounts,
        "supplier_identity_version": ident,
    }]
    if not data.has_candidate_data:
        out.append({"step": "candidates", "at": now, "detail": "sin tablas de pares candidatos: no se pudo verificar"})
    else:
        out.append({
            "step": "candidates", "at": now, "source": data.source, "source_build": data.source_build,
            "detail": (f"{ev.n_gray_pairs} pares grises con otros proveedores ({ev.n_gray_judged} juzgados, "
                       f"{ev.n_gray_pending} pendientes); {ev.n_accept_unmerged_pairs} aceptados sin fusionar; "
                       f"{len(ev.units)} unidades pendientes"
                       + (f"; {ev.n_pairs_claude} pares decididos por etiquetas CLAUDE" if ev.n_pairs_claude else "")),
            **ev.counts(),
        })
        for p in ev.examples:
            e = {"step": "judge" if p.verdict else "pending", "at": now, **p.as_log()}
            out.append(e)
    res = {"step": "result", "at": now, "status": r.status, "detail": _outcome(r, p_cutoff),
           "p_low": _r(r.p_low, 4), "is_candidate": r.is_candidate}
    if r.status in (WinnerV2.STATUS_VERIFIED, WinnerV2.STATUS_REJECTED):
        res["n_suppliers_verified"] = r.k + len(ev.judged_same_suppliers)
    out.append(res)
    return out


# ── persistence ───────────────────────────────────────────────────────────────
WINNER_FIELDS = ["n_suppliers", "p_low_saturation", "s_upper90", "margin_est", "winner_score", "breakdown",
                 "is_candidate", "rank", "verification_status", "verification_log", "build_version", "updated_at"]


def persist(result: BuildScore, *, rebuild: bool = False, batch_size: int = 1000) -> dict:
    """Upsert one ``WinnerV2`` per PRODUCT cluster and the cluster's ``competition_tier``. Idempotent."""
    ids = [r.cluster_id for r in result.rows]
    now = timezone.now()
    created = updated = deleted = tiers = 0
    with transaction.atomic():
        if rebuild:
            deleted = WinnerV2.objects.filter(cluster_id__in=ids).delete()[0]
        existing = {w.cluster_id: w for w in WinnerV2.objects.filter(cluster_id__in=ids)}
        new, upd = [], []
        for r in result.rows:
            vals = dict(
                n_suppliers=r.k, p_low_saturation=_r(r.p_low), s_upper90=r.s_upper90, margin_est=_r(r.margin),
                winner_score=round(float(r.winner_score), 9), breakdown=r.breakdown, is_candidate=r.is_candidate,
                rank=r.rank, verification_status=r.status, verification_log=r.log, build_version=result.build,
                updated_at=now,
            )
            w = existing.get(r.cluster_id)
            if w is None:
                new.append(WinnerV2(cluster_id=r.cluster_id, **vals))
            else:
                for k, v in vals.items():
                    setattr(w, k, v)
                upd.append(w)
        WinnerV2.objects.bulk_create(new, batch_size=batch_size)
        WinnerV2.objects.bulk_update(upd, WINNER_FIELDS, batch_size=batch_size)
        created, updated = len(new), len(upd)
        tier_of = {r.cluster_id: r.tier for r in result.rows}
        changed = []
        for c in ClusterV2.objects.filter(cluster_id__in=ids).only("cluster_id", "competition_tier"):
            if c.competition_tier != tier_of[c.cluster_id]:
                c.competition_tier = tier_of[c.cluster_id]
                c.updated_at = now
                changed.append(c)
        ClusterV2.objects.bulk_update(changed, ["competition_tier", "updated_at"], batch_size=batch_size)
        tiers = len(changed)
    return {"created": created, "updated": updated, "deleted": deleted, "tiers_changed": tiers}
