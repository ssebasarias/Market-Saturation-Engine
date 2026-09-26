"""Pair review for the owner: `/api/v2/review/pairs/` (GET queue, POST label) and `/api/v2/review/stats/`.

Queue strategies (all exclude pairs that already have a HUMAN label and the
``?skip=`` pairs the client passed over in this session). Pairs labelled only by
Claude (``source = 'CLAUDE'``) stay in the queue on purpose: the owner and a
tester relabel a sample of them to measure the agreement; each pair carries the
Claude label in ``claude_label`` (D-192). ``scripts/export_review_pairs.py``
reuses these functions with ``label_sources=("HUMAN", "CLAUDE")``.

* ``gray``    — cross-supplier ``candidate_pairs`` with ``visual_cos`` in
  ``[vmin, vmax)`` (default [0.80, 0.95)), in a stable pseudo-random order
  (``md5`` of the pair) so a reload shows the same next pair.
* ``winners`` — pairs that touch the **candidate** winners (``is_candidate``)
  of the current build, best rank first: pending pairs from a member to a
  product *outside* the cluster (potential missed duplicates, the expensive
  error), then cross-supplier pairs *inside* the cluster (does the merge
  hold?). Pairs whose main photo is a placeholder and pairs the judge already
  settled (confidence >= 0.8) are left out; ``?include_judged=1`` keeps the
  latter (H-150, H-152).
* ``random``  — uniform sample of cross-supplier candidate pairs.
* ``verif``   — verification of the head of the deliverable list (D-282, D-320): for the ``top``
  deliverables by ``rank_v2``, their pending pairs with another supplier identity in any band
  (``verif:top``) and up to ``text_k`` title neighbours without a visual pair (``verif:text``);
  see ``verif_queue``. ``?top=``, ``?per_candidate=``, ``?text_k=`` (default 0 in the API: the title
  kNN takes minutes, H-352; the export script asks for 5).
* ``rule:<REASON>`` — (scripts only, D-314) seeded random sample of the pairs one band rule decided in the build,
  stratified by ``pair_decisions.reason``; ``LOW_SIGNAL`` and ``PRICE_GAP`` take optional signal filters. See
  ``rule_queue``. Not offered by the API (a full pass over the rule's decisions).

Without ``candidate_pairs`` — or with the table present but still empty —
every strategy falls back to exact ``title_core`` pairs across suppliers
(``winners`` keeps its intra-cluster pairs).
"""

from __future__ import annotations

from django.db.models import Count, Max
from rest_framework import status
from rest_framework.parsers import JSONParser
from rest_framework.response import Response
from rest_framework.views import APIView

from saturation_engine._compat.permissions import IsAdminRole
from saturation_engine.models import PairLabel, WinnerV2
from saturation_engine.services import labels_common
from saturation_engine.services.image_duplicates import generic_main_image_products

from .common import (
    OptionalTables,
    fetch_dicts,
    fetch_scalar,
    pair_key,
    product_briefs,
    product_clusters_for,
    resolve_build,
    split_param,
    to_float,
)
from .evidence import judgments_for_pairs, signals_for_pairs
from .serializers import ORIGIN_RE, PairLabelInputSerializer, PairLabelSerializer, ReviewPairSerializer
from .rule_queue import RuleOptions, is_rule_queue, rule_pairs
from .verif_queue import VerifOptions, verif_pairs

STRATEGIES = ("gray", "winners", "random", "verif")
DEFAULT_BAND = (0.80, 0.95)
MAX_LIMIT = 100
MAX_SKIP = 500
#: candidates per title-kNN pass in the API: a refill of 20 pairs usually ends in the first block
VERIF_API_CHUNK = 20
#: title neighbours per candidate in the API by default: 0, because one bge kNN pass over product_title_embeddings
#: takes minutes without a vector index (H-352); ``?text_k=5`` asks for them anyway
VERIF_API_TEXT_K = 0
#: product ids are PostgreSQL bigints; larger values made ``%s::bigint[]`` fail with a 500.
MAX_PID = 2**63 - 1


#: Label sources that take a pair out of the review queue: only HUMAN (D-192). A CLAUDE label keeps
#: the pair visible so a human can relabel it and the agreement can be measured.
QUEUE_EXCLUDED_SOURCES: tuple[str, ...] = (labels_common.SOURCE_HUMAN,)


def _not_labeled(a: str, b: str, sources=QUEUE_EXCLUDED_SOURCES) -> str:
    if not sources:  # scripts may export already-labelled pairs on purpose
        return "TRUE"
    return (
        f"NOT EXISTS (SELECT 1 FROM pair_labels l WHERE l.source IN ({labels_common.sql_source_list(sources)}) "
        f"AND l.pid_a = LEAST({a}, {b}) AND l.pid_b = GREATEST({a}, {b}))"
    )


def _not_skipped(a: str, b: str) -> str:
    return (
        f"(LEAST({a}, {b}), GREATEST({a}, {b})) NOT IN "
        "(SELECT s.a, s.b FROM unnest(%s::bigint[], %s::bigint[]) AS s(a, b))"
    )


def _sellable(alias: str) -> str:
    return f"{alias}.listing_kind = 'PRODUCT' AND {alias}.is_active"


def _skip_params(skip: list[tuple[int, int]]) -> list:
    return [[a for a, _ in skip], [b for _, b in skip]]


def parse_skip(raw: str | None) -> list[tuple[int, int]]:
    out = []
    for token in split_param(raw)[:MAX_SKIP]:
        sep = "-" if "-" in token else ":"
        a, _, b = token.partition(sep)
        try:
            key = pair_key(int(a), int(b))
        except ValueError:
            continue
        if 1 <= key[0] and key[1] <= MAX_PID:
            out.append(key)
    return out


# ── strategies over candidate_pairs ───────────────────────────────────────────
def gray_pairs(limit: int, skip, band: tuple[float, float], *,
               label_sources=QUEUE_EXCLUDED_SOURCES) -> list[dict]:
    rows = fetch_dicts(
        f"""
        SELECT cp.pid_a, cp.pid_b
        FROM candidate_pairs cp
        JOIN products pa ON pa.product_id = cp.pid_a
        JOIN products pb ON pb.product_id = cp.pid_b
        WHERE cp.visual_cos >= %s AND cp.visual_cos < %s
          AND pa.supplier_id IS DISTINCT FROM pb.supplier_id
          AND {_sellable('pa')} AND {_sellable('pb')}
          AND {_not_labeled('cp.pid_a', 'cp.pid_b', label_sources)}
          AND {_not_skipped('cp.pid_a', 'cp.pid_b')}
        ORDER BY md5(cp.pid_a::text || ':' || cp.pid_b::text)
        LIMIT %s
        """,
        [band[0], band[1], *_skip_params(skip), limit],
    )
    return [{"pid_a": r["pid_a"], "pid_b": r["pid_b"], "origin": "candidate_pairs:gray",
             "relation": "gray_zone"} for r in rows]


def random_pairs(limit: int, skip, *, label_sources=QUEUE_EXCLUDED_SOURCES, seed: int | None = None) -> list[dict]:
    """Uniform sample; ``TABLESAMPLE SYSTEM`` first (fast on 500k+ rows), full scan if it comes up short.

    ``seed`` (scripts only) makes the sample repeatable while the data do not change:
    ``TABLESAMPLE ... REPEATABLE (seed)`` and ``setseed`` for ``random()`` in this session.
    """
    rows: list[dict] = []
    for sample in ("TABLESAMPLE SYSTEM (5)", ""):
        if seed is not None:
            if sample:
                sample = f"{sample} REPEATABLE ({int(seed)})"
            fetch_scalar("SELECT setseed(%s)", [(int(seed) % 2**31) / 2**31])
        rows = fetch_dicts(
            f"""
            SELECT cp.pid_a, cp.pid_b
            FROM candidate_pairs cp {sample}
            JOIN products pa ON pa.product_id = cp.pid_a
            JOIN products pb ON pb.product_id = cp.pid_b
            WHERE pa.supplier_id IS DISTINCT FROM pb.supplier_id
              AND {_sellable('pa')} AND {_sellable('pb')}
              AND {_not_labeled('cp.pid_a', 'cp.pid_b', label_sources)}
              AND {_not_skipped('cp.pid_a', 'cp.pid_b')}
            ORDER BY random()
            LIMIT %s
            """,
            [*_skip_params(skip), limit],
        )
        if len(rows) >= limit:
            break
    return [{"pid_a": r["pid_a"], "pid_b": r["pid_b"], "origin": "candidate_pairs:random",
             "relation": "random"} for r in rows]


def title_core_pairs(limit: int, skip, *, randomize: bool = False,
                     label_sources=QUEUE_EXCLUDED_SOURCES) -> list[dict]:
    """Fallback: exact ``title_core`` across different suppliers (a weak positive label)."""
    order = "random()" if randomize else "md5(a.product_id::text || ':' || b.product_id::text)"
    rows = fetch_dicts(
        f"""
        SELECT a.product_id AS pid_a, b.product_id AS pid_b
        FROM products a
        JOIN products b ON b.title_core = a.title_core AND b.product_id > a.product_id
        WHERE a.title_core IS NOT NULL AND a.title_core <> ''
          AND a.supplier_id IS DISTINCT FROM b.supplier_id
          AND {_sellable('a')} AND {_sellable('b')}
          AND {_not_labeled('a.product_id', 'b.product_id', label_sources)}
          AND {_not_skipped('a.product_id', 'b.product_id')}
        ORDER BY {order}
        LIMIT %s
        """,
        [*_skip_params(skip), limit],
    )
    return [{"pid_a": r["pid_a"], "pid_b": r["pid_b"], "origin": "products:title_core",
             "relation": "title_core_equal"} for r in rows]


# ── winners strategy ──────────────────────────────────────────────────────────
#: A judge verdict this confident (and not UNSURE) settles a pair: the winners queue skips it
#: unless ``?include_judged=1`` (H-152). 0.8 is the veto threshold of D-015.
JUDGED_CONFIDENCE = 0.8
#: Outside pairs worth a look when ``pair_decisions`` has rows for the build: the bands that
#: keep a candidate PENDING (gray, not judged) or leave a pending unit (accepted, not merged).
PENDING_BANDS = ("GRAY", "ACCEPT")
#: Without ``pair_decisions`` for the build: the D-041 gray edge (visual) and the no-visual
#: title edge (D-040) of the clusterizer's bands.
FALLBACK_VISUAL_MIN = 0.783
FALLBACK_TITLE_MIN = 0.867
#: Rounds of "fetch, drop placeholder photos, fetch again" before settling for fewer pairs.
GENERIC_ROUNDS = 3


def _judged_keys(ot: OptionalTables) -> list[tuple[int, int]]:
    """Pairs with a confident judge verdict. They join the ``skip`` list: as a NOT EXISTS the
    anti-join estimate made PostgreSQL drop the early-stopping rank walk (287 ms vs 8 ms)."""
    if not ot.has("pair_judgments", "pid_a", "pid_b", "confidence", "relation"):
        return []
    rows = fetch_dicts(
        "SELECT DISTINCT LEAST(pid_a, pid_b) AS a, GREATEST(pid_a, pid_b) AS b FROM pair_judgments "
        "WHERE confidence >= %s AND relation <> 'UNSURE'",
        [JUDGED_CONFIDENCE],
    )
    return [(int(r["a"]), int(r["b"])) for r in rows]


def _not_generic(a: str, b: str) -> str:
    return f"NOT ({a} = ANY(%s::bigint[]) OR {b} = ANY(%s::bigint[]))"


def _decisions_ready(ot: OptionalTables, build: str) -> bool:
    return ot.has("pair_decisions", "pid_a", "pid_b", "band", "build_version", "same_supplier") and bool(
        fetch_scalar("SELECT EXISTS (SELECT 1 FROM pair_decisions WHERE build_version = %s)", [build])
    )


#: Candidate winners of the build in rank order, with their PRODUCT members. The ordered
#: index ``winners_v2_cand_rank_idx`` (migration 0019) lets the LIMIT stop the walk early.
_CANDIDATES = """
    FROM winners_v2 w
    JOIN clusters_v2 c ON c.cluster_id = w.cluster_id AND c.build_version = %s
    JOIN cluster_membership_v2 m ON m.cluster_id = w.cluster_id AND m.level = 'PRODUCT'
    JOIN products pm ON pm.product_id = m.product_id
"""


def _outside_sql(ot: OptionalTables, source: str, filters: str) -> tuple[str, int]:
    """SQL of the outside-neighbour queue and how many ``build`` params its lateral takes."""
    if source == "pair_decisions":
        bands = ", ".join(f"'{b}'" for b in PENDING_BANDS)
        side = (
            "SELECT d.pid_a, d.pid_b, d.{other} AS other, d.judge_priority, d.fused, d.band "
            "FROM pair_decisions d "
            "WHERE d.{me} = m.product_id AND d.build_version = %s AND d.band IN ({bands}) AND NOT d.same_supplier"
        )
        lateral = (side.format(me="pid_a", other="pid_b", bands=bands) + " UNION ALL "
                   + side.format(me="pid_b", other="pid_a", bands=bands))
        order = "x.judge_priority ASC NULLS LAST, x.fused DESC NULLS LAST"
        n_build = 2
    else:  # candidate_pairs without decisions for this build
        cols = ot.columns("candidate_pairs")
        worth = [f"COALESCE(cp.visual_cos, 0) >= {FALLBACK_VISUAL_MIN}"] if "visual_cos" in cols else []
        if "title_cos_minilm" in cols:
            worth.append(f"COALESCE(cp.title_cos_minilm, 0) >= {FALLBACK_TITLE_MIN}")
        if "title_core_equal" in cols:
            worth.append("cp.title_core_equal")
        side = (
            "SELECT cp.pid_a, cp.pid_b, cp.{other} AS other, NULL::varchar AS judge_priority, "
            f"{ot.strength_expr('cp')} AS fused, NULL::varchar AS band "
            "FROM candidate_pairs cp "
            f"WHERE cp.{{me}} = m.product_id AND ({' OR '.join(worth) or 'TRUE'})"
        )
        lateral = side.format(me="pid_a", other="pid_b") + " UNION ALL " + side.format(me="pid_b", other="pid_a")
        order = "x.fused DESC NULLS LAST"
        n_build = 0
    sql = f"""
        SELECT w.rank, w.cluster_id AS cid, c.canonical_title AS title, x.pid_a, x.pid_b,
               x.judge_priority, x.fused, x.band
        {_CANDIDATES}
        CROSS JOIN LATERAL ({lateral}) x
        JOIN products po ON po.product_id = x.other
        LEFT JOIN cluster_membership_v2 mo
               ON mo.product_id = x.other AND mo.level = 'PRODUCT' AND mo.build_version = %s
        WHERE w.build_version = %s AND w.is_candidate
          AND mo.cluster_id IS DISTINCT FROM w.cluster_id
          AND pm.supplier_id IS DISTINCT FROM po.supplier_id
          AND {_sellable('pm')} AND {_sellable('po')}
          AND {filters.format(a='x.pid_a', b='x.pid_b')}
        ORDER BY w.rank ASC NULLS LAST, {order}, x.pid_a, x.pid_b
        LIMIT %s
    """
    return sql, n_build


def _intra_sql(has_pd: bool, filters: str) -> str:
    """Cross-supplier pairs inside candidate clusters, weakest link first (does the merge hold?)."""
    fused = "d.fused" if has_pd else "NULL::float"
    join_pd = (
        "LEFT JOIN pair_decisions d ON d.pid_a = LEAST(m.product_id, m2.product_id) "
        "AND d.pid_b = GREATEST(m.product_id, m2.product_id) AND d.build_version = %s"
        if has_pd else ""
    )
    return f"""
        SELECT w.rank, w.cluster_id AS cid, c.canonical_title AS title,
               LEAST(m.product_id, m2.product_id) AS pid_a, GREATEST(m.product_id, m2.product_id) AS pid_b,
               NULL::varchar AS judge_priority, {fused} AS fused, NULL::varchar AS band
        {_CANDIDATES}
        JOIN cluster_membership_v2 m2
          ON m2.cluster_id = w.cluster_id AND m2.level = 'PRODUCT' AND m2.product_id > m.product_id
        JOIN products p2 ON p2.product_id = m2.product_id
        {join_pd}
        WHERE w.build_version = %s AND w.is_candidate AND w.n_suppliers >= 2
          AND pm.supplier_id IS NOT NULL AND p2.supplier_id IS NOT NULL AND pm.supplier_id <> p2.supplier_id
          AND {_sellable('pm')} AND {_sellable('p2')}
          AND {filters.format(a='m.product_id', b='m2.product_id')}
        ORDER BY w.rank ASC NULLS LAST, {fused} ASC NULLS FIRST, 4, 5
        LIMIT %s
    """


def _title_core_outside_sql(filters: str) -> str:
    """Fallback without candidate pairs: same ``title_core`` from another supplier, outside the cluster."""
    return f"""
        SELECT w.rank, w.cluster_id AS cid, c.canonical_title AS title,
               LEAST(m.product_id, o.product_id) AS pid_a, GREATEST(m.product_id, o.product_id) AS pid_b,
               NULL::varchar AS judge_priority, NULL::float AS fused, NULL::varchar AS band
        {_CANDIDATES}
        JOIN products o ON o.title_core = pm.title_core AND o.product_id <> pm.product_id
        LEFT JOIN cluster_membership_v2 mo
               ON mo.product_id = o.product_id AND mo.level = 'PRODUCT' AND mo.build_version = %s
        WHERE w.build_version = %s AND w.is_candidate
          AND pm.title_core IS NOT NULL AND pm.title_core <> ''
          AND o.supplier_id IS DISTINCT FROM pm.supplier_id
          AND mo.cluster_id IS DISTINCT FROM w.cluster_id
          AND {_sellable('pm')} AND {_sellable('o')}
          AND {filters.format(a='m.product_id', b='o.product_id')}
        ORDER BY w.rank ASC NULLS LAST, 4, 5
        LIMIT %s
    """


def _dedupe(rows: list[dict]) -> list[dict]:
    """A pair between two candidates comes once per side: keep the better-ranked one."""
    seen: set[tuple[int, int]] = set()
    out = []
    for r in rows:
        k = pair_key(r["pid_a"], r["pid_b"])
        if k not in seen:
            seen.add(k)
            out.append(r)
    return out


def winner_pairs(
    ot: OptionalTables, build: str | None, limit: int, skip, *, include_judged: bool = False,
    label_sources=QUEUE_EXCLUDED_SOURCES,
) -> tuple[list[dict], str, dict]:
    """Pairs that touch the **candidate** winners of ``build`` (``is_candidate``), best rank first.

    * *outside neighbours* (possible missed duplicates, the expensive error): pending pairs
      (``pair_decisions`` GRAY / ACCEPT across suppliers, or the D-041 edges on
      ``candidate_pairs`` when the build has no decisions) from a member to a product of
      another cluster, ordered by the candidate's rank, then the pair's priority for the
      judge (``judge_priority``) and ``fused``;
    * *intra-cluster* cross-supplier pairs of candidates with 2 suppliers (does the merge
      hold?), by rank, weakest link first.

    Skips pairs labelled by ``label_sources`` (HUMAN in the API), ``?skip=`` pairs, pairs whose main photo is a placeholder
    (``image_duplicates.generic_main_image_products``) and, unless ``include_judged``,
    pairs with a confident judge verdict. Returns ``(pairs, source, info)``.
    """
    info = {"include_judged": include_judged, "excluded_generic_products": 0}
    if not build or not WinnerV2.objects.filter(build_version=build, is_candidate=True).exists():
        return [], "none", info
    if ot.has("candidate_pairs", "pid_a", "pid_b") and ot.has_rows("candidate_pairs"):
        source = "pair_decisions" if _decisions_ready(ot, build) else "candidate_pairs"
    else:
        source = "title_core"
    has_pd = ot.has("pair_decisions", "pid_a", "pid_b", "fused", "build_version")
    # Each filter placeholder pair "%s" in order: skip (2 arrays), generic photos (2 arrays).
    filters = " AND ".join([_not_labeled("{a}", "{b}", label_sources), _not_skipped("{a}", "{b}"),
                            _not_generic("{a}", "{b}")])
    if not include_judged:
        skip = [*skip, *_judged_keys(ot)]
    fetch = limit + 20  # headroom for the photo filter and the pairs seen from both sides
    generic: set[int] = set()
    checked: set[int] = set()
    outside: list[dict] = []
    intra: list[dict] = []
    for _ in range(GENERIC_ROUNDS):
        fparams = [*_skip_params(skip), sorted(generic), sorted(generic)]
        if source == "title_core":
            outside = fetch_dicts(_title_core_outside_sql(filters), [build, build, build, *fparams, fetch], jit=False)
        else:
            sql, n_build = _outside_sql(ot, source, filters)
            outside = fetch_dicts(sql, [build, *([build] * n_build), build, build, *fparams, fetch], jit=False)
        intra = fetch_dicts(
            _intra_sql(has_pd, filters), [build, *([build] if has_pd else []), build, *fparams, fetch], jit=False
        )
        pids = {p for r in outside + intra for p in (r["pid_a"], r["pid_b"])} - checked
        checked |= pids
        found = generic_main_image_products(pids)
        if not found:
            break
        generic |= found
    if generic:
        outside = [r for r in outside if r["pid_a"] not in generic and r["pid_b"] not in generic]
        intra = [r for r in intra if r["pid_a"] not in generic and r["pid_b"] not in generic]
    info["excluded_generic_products"] = len(generic)

    def as_pairs(rows: list[dict], origin: str, relation: str) -> list[dict]:
        return [
            {"pid_a": r["pid_a"], "pid_b": r["pid_b"], "origin": origin, "relation": relation,
             "winner_cluster_id": r["cid"], "winner_cluster_title": r["title"], "winner_rank": r["rank"],
             "winner_is_candidate": True, "band": r["band"], "judge_priority": r["judge_priority"],
             "fused": to_float(r["fused"])}
            for r in _dedupe(rows)
        ]

    origin = {"pair_decisions": "pair_decisions:winner_neighbor",
              "candidate_pairs": "candidate_pairs:winner_neighbor",
              "title_core": "products:title_core_neighbor"}[source]
    outside_p = as_pairs(outside, origin, "outside_neighbor")
    intra_p = as_pairs(intra, "clusters_v2:intra", "intra_cluster")
    n_intra = min(len(intra_p), max(limit // 4, limit - len(outside_p)))
    mixed = _dedupe(outside_p[: limit - n_intra] + intra_p[:n_intra])
    return mixed, source, info


# ── enrichment ────────────────────────────────────────────────────────────────
def claude_labels_for(keys: list[tuple[int, int]]) -> dict[tuple[int, int], dict]:
    """Latest CLAUDE label of each pair (``{label, notes, labeled_by, created_at}``), for ``claude_label``."""
    if not keys:
        return {}
    rows = fetch_dicts(
        """
        SELECT DISTINCT ON (l.pid_a, l.pid_b) l.pid_a, l.pid_b, l.label, l.notes, l.labeled_by, l.created_at
        FROM pair_labels l
        JOIN unnest(%s::bigint[], %s::bigint[]) AS k(a, b) ON l.pid_a = k.a AND l.pid_b = k.b
        WHERE l.source = %s
        ORDER BY l.pid_a, l.pid_b, COALESCE(l.updated_at, l.created_at) DESC, l.id DESC
        """,
        [[a for a, _ in keys], [b for _, b in keys], labels_common.SOURCE_CLAUDE],
    )
    return {
        (int(r["pid_a"]), int(r["pid_b"])): {"label": r["label"], "notes": r["notes"],
                                             "labeled_by": r["labeled_by"], "created_at": r["created_at"]}
        for r in rows
    }


def enrich_pairs(ot: OptionalTables, raw: list[dict], build: str | None) -> list[dict]:
    """Queue rows → review pairs: both products, signals, judge verdicts, cluster context and the
    Claude label of the pair if any (``claude_label``, D-192). Needs no request (scripts reuse it)."""
    seen: set[tuple[int, int]] = set()
    uniq = []
    for p in raw:
        k = pair_key(p["pid_a"], p["pid_b"])
        if k not in seen:
            seen.add(k)
            uniq.append((k, p))
    keys = [k for k, _ in uniq]
    pids = {x for k in keys for x in k}
    briefs = product_briefs(pids, gallery=3)
    signals = signals_for_pairs(ot, keys)
    judgments = judgments_for_pairs(ot, keys)
    clusters = product_clusters_for(pids, build)
    claude = claude_labels_for(keys)
    out = []
    for (a, b), p in uniq:
        if a not in briefs or b not in briefs:
            continue
        # pairs outside candidate_pairs (the verif title kNN) bring their own signals
        sig = signals.get((a, b)) or p.get("signals_fallback")
        ca = (clusters.get(a) or {}).get("cluster_id")
        cb = (clusters.get(b) or {}).get("cluster_id")
        out.append(
            {
                "key": f"{a}-{b}",
                "pid_a": a,
                "pid_b": b,
                "origin": p["origin"],
                "a": briefs[a],
                "b": briefs[b],
                "signals": sig,
                "judgments": judgments.get((a, b), []),
                "claude_label": claude.get((a, b)),
                "context": {
                    "cluster_a": ca,
                    "cluster_b": cb,
                    "same_cluster": ca is not None and ca == cb,
                    "winner_cluster_id": p.get("winner_cluster_id"),
                    "winner_cluster_title": p.get("winner_cluster_title"),
                    "winner_rank": p.get("winner_rank"),
                    "winner_is_candidate": p.get("winner_is_candidate"),
                    "relation": p.get("relation"),
                    "band": p.get("band"),
                    "judge_priority": p.get("judge_priority"),
                    "fused": p.get("fused"),
                },
            }
        )
    return out


def _label_payload(lab: PairLabel) -> dict:
    return {
        "id": lab.pk,
        "pid_a": lab.pid_a,
        "pid_b": lab.pid_b,
        "label": lab.label,
        "source": lab.source,
        "labeled_by": lab.labeled_by,
        "origin": lab.origin,
        "notes": lab.notes,
        "created_at": lab.created_at,
    }


def label_origin(origin: str | None, notes: str | None) -> str:
    """Queue of a label: the ``origin`` column (migration 0011), else the legacy ``[origen=...]`` notes prefix."""
    if origin:
        return origin
    m = ORIGIN_RE.match(notes or "")
    return m.group(1) if m else "desconocido"


def queue_pairs(
    ot: OptionalTables, strategy: str, build: str | None, limit: int, skip, *,
    band: tuple[float, float] = DEFAULT_BAND, include_judged: bool = False,
    label_sources=QUEUE_EXCLUDED_SOURCES, seed: int | None = None, verif: VerifOptions | None = None,
    progress=None, rule: RuleOptions | None = None,
) -> dict:
    """Raw pairs of one queue, without a request (the API and ``scripts/export_review_pairs.py``).

    Returns ``{raw, source, fallback, note, winners, has_candidate_pairs, verif, rule}``; ``raw`` still needs
    :func:`enrich_pairs`. ``label_sources`` = sources whose labels take a pair out (HUMAN in the API);
    ``seed`` only affects ``random``; ``verif`` (options) and ``progress`` only ``verif``; ``rule`` (options) only
    the ``rule:<REASON>`` queues (D-314).
    """
    if strategy not in STRATEGIES and not is_rule_queue(strategy):
        raise ValueError(f"estrategia desconocida {strategy!r}; use {list(STRATEGIES)} o rule:<MOTIVO>")
    has_cp = ot.has("candidate_pairs", "pid_a", "pid_b") and ot.has_rows("candidate_pairs")
    note, winners_info, verif_info, rule_info = None, None, None, None
    if is_rule_queue(strategy):
        raw, source, rule_info = rule_pairs(ot, build, strategy, limit, skip, rule, label_sources=label_sources)
        fallback = False
        note = rule_info.get("note")
    elif strategy == "verif":
        raw, source, verif_info = verif_pairs(ot, build, limit, skip, verif, label_sources=label_sources,
                                              progress=progress)
        fallback = False
        note = verif_info.get("note")
    elif strategy == "winners":
        raw, source, winners_info = winner_pairs(ot, build, limit, skip, include_judged=include_judged,
                                                 label_sources=label_sources)
        fallback = source not in ("pair_decisions", "candidate_pairs")
        if source == "none":
            note = "No hay ganadores candidatos en el build seleccionado."
    elif strategy == "gray" and has_cp and ot.has("candidate_pairs", "visual_cos"):
        raw, source, fallback = gray_pairs(limit, skip, band, label_sources=label_sources), "candidate_pairs", False
    elif strategy == "random" and has_cp:
        raw = random_pairs(limit, skip, label_sources=label_sources, seed=seed)
        source, fallback = "candidate_pairs", False
    else:
        raw = title_core_pairs(limit, skip, randomize=strategy == "random", label_sources=label_sources)
        source, fallback = "title_core", True
        note = "candidate_pairs no disponible: pares con title_core idéntico entre proveedores."
    return {"raw": raw, "source": source, "fallback": fallback, "note": note, "winners": winners_info,
            "has_candidate_pairs": has_cp, "verif": verif_info, "rule": rule_info}


class ReviewPairsView(APIView):
    permission_classes = [IsAdminRole]
    # JSON only: with DEMO_OPEN_API=1 there is no session, hence no CSRF check, and a
    # cross-site <form> POST (urlencoded / multipart) could write labels. A JSON body
    # needs a CORS preflight, which CORS_ALLOWED_ORIGINS refuses (review H-122).
    parser_classes = [JSONParser]

    def get(self, request):
        params = request.query_params
        errors = {}
        strategy = (params.get("strategy") or "gray").strip().lower()
        if strategy not in STRATEGIES:
            errors["strategy"] = f"Valor inválido '{strategy}'; use {list(STRATEGIES)}."
        try:
            limit = int(params.get("limit") or 20)
            if not 1 <= limit <= MAX_LIMIT:
                raise ValueError
        except ValueError:
            errors["limit"] = f"Debe ser un entero entre 1 y {MAX_LIMIT}."
        band = DEFAULT_BAND
        if strategy == "gray":
            try:
                band = (float(params.get("vmin") or DEFAULT_BAND[0]), float(params.get("vmax") or DEFAULT_BAND[1]))
                if not 0.0 <= band[0] < band[1] <= 1.0:
                    raise ValueError
            except ValueError:
                errors["vmin"] = "Banda inválida: se requiere 0 <= vmin < vmax <= 1."
        verif = None
        if strategy == "verif":
            try:
                verif = VerifOptions(
                    top=int(params.get("top") or VerifOptions.top),
                    per_candidate=int(params.get("per_candidate") or VerifOptions.per_candidate),
                    text_k=int(params.get("text_k") if params.get("text_k") not in (None, "") else VERIF_API_TEXT_K),
                    total=MAX_LIMIT,
                    chunk=VERIF_API_CHUNK,
                )
                verif.validate()
            except ValueError as exc:
                errors["verif"] = f"Parámetros inválidos de la cola verif (top, per_candidate, text_k): {exc}"
        if errors:
            return Response(errors, status=400)

        ot = OptionalTables()
        build = resolve_build(request)
        skip = parse_skip(params.get("skip"))
        include_judged = (params.get("include_judged") or "").strip().lower() in ("1", "true", "yes")
        q = queue_pairs(ot, strategy, build, limit, skip, band=band, include_judged=include_judged, verif=verif)
        raw, source, fallback, note, winners_info, has_cp = (
            q["raw"], q["source"], q["fallback"], q["note"], q["winners"], q["has_candidate_pairs"])

        pairs = enrich_pairs(ot, raw, build)
        return Response(
            {
                "strategy": strategy,
                "source": source,
                "fallback": fallback,
                "band": list(band) if strategy == "gray" else None,
                "limit": limit,
                "count": len(pairs),
                "build_version": build,
                "available": {
                    "candidate_pairs": has_cp,
                    "pair_judgments": bool(ot.columns("pair_judgments")),
                },
                "note": note,
                "winners": winners_info,
                "verif": q["verif"],
                "pairs": ReviewPairSerializer(pairs, many=True).data,
            }
        )

    def post(self, request):
        ser = PairLabelInputSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        v = ser.validated_data
        defaults = {"label": v["label"], "notes": v["notes"]}
        if v.get("origin"):  # a relabel without origin keeps the queue of the first label
            defaults["origin"] = v["origin"]
        label, created = PairLabel.objects.update_or_create(
            pid_a=v["pid_a"],
            pid_b=v["pid_b"],
            source=PairLabel.SOURCE_HUMAN,
            labeled_by=v["labeled_by"],
            defaults=defaults,
        )
        body = {**PairLabelSerializer(_label_payload(label)).data, "created": created}
        return Response(body, status=status.HTTP_201_CREATED if created else status.HTTP_200_OK)


def _source_stats(qs) -> dict:
    """Counts of one label source (``qs`` = ``PairLabel`` rows of that source)."""
    by_label = {c: 0 for c, _ in PairLabel.LABEL_CHOICES}
    for r in qs.values("label").annotate(n=Count("id")):
        by_label[r["label"]] = r["n"]
    by_labeler = list(qs.values("labeled_by").annotate(n=Count("id"), last=Max("created_at")).order_by("-n"))
    by_origin: dict[str, int] = {}
    for origin, notes in qs.values_list("origin", "notes"):
        key = label_origin(origin, notes)
        by_origin[key] = by_origin.get(key, 0) + 1
    positives = by_label[PairLabel.LABEL_SAME] + by_label[PairLabel.LABEL_VARIANT]
    negatives = by_label[PairLabel.LABEL_DIFFERENT]
    return {
        "total": sum(by_label.values()),
        "by_label": by_label,
        "by_labeled_by": by_labeler,
        "by_origin": by_origin,
        "eval_ready": positives + negatives,
        "positives": positives,
        "negatives": negatives,
        "last_labeled_at": qs.aggregate(last=Max("created_at"))["last"],
    }


def human_vs_claude() -> dict:
    """Pairs with both a HUMAN and a CLAUDE label (latest of each) and how often they agree.

    ``agree_binary`` compares positive (SAME/VARIANT) vs negative (DIFFERENT) over the pairs where both
    labels are decisive; ``agree_exact`` compares the label itself. The full report (per labeller, kappa)
    is ``scripts/label_agreement_report.py``.
    """
    rows = fetch_dicts(
        """
        WITH latest AS (
            SELECT DISTINCT ON (pid_a, pid_b, source) pid_a, pid_b, source, upper(label) AS label
            FROM pair_labels WHERE source IN (%s, %s)
            ORDER BY pid_a, pid_b, source, COALESCE(updated_at, created_at) DESC, id DESC
        )
        SELECT h.label AS human, c.label AS claude, COUNT(*) AS n
        FROM latest h JOIN latest c ON c.pid_a = h.pid_a AND c.pid_b = h.pid_b AND c.source = %s
        WHERE h.source = %s
        GROUP BY 1, 2
        """,
        [labels_common.SOURCE_HUMAN, labels_common.SOURCE_CLAUDE, labels_common.SOURCE_CLAUDE,
         labels_common.SOURCE_HUMAN],
    )
    pos = labels_common.POSITIVE_LABELS
    out = {"pairs_both": 0, "decisive_both": 0, "agree_binary": 0, "agree_exact": 0}
    for r in rows:
        n = int(r["n"])
        out["pairs_both"] += n
        if r["human"] in labels_common.DECISIVE_LABELS and r["claude"] in labels_common.DECISIVE_LABELS:
            out["decisive_both"] += n
            out["agree_binary"] += n if (r["human"] in pos) == (r["claude"] in pos) else 0
            out["agree_exact"] += n if r["human"] == r["claude"] else 0
    return out


class ReviewStatsView(APIView):
    """Label counts. The top-level keys describe the HUMAN labels (the UI's contract); ``claude`` and
    ``by_source_detail`` add the CLAUDE labels and ``human_vs_claude`` their overlap (D-192)."""

    permission_classes = [IsAdminRole]

    def get(self, request):
        human = _source_stats(PairLabel.objects.filter(source=PairLabel.SOURCE_HUMAN))
        claude = _source_stats(PairLabel.objects.filter(source=PairLabel.SOURCE_CLAUDE))
        by_source = {r["source"]: r["n"] for r in PairLabel.objects.values("source").annotate(n=Count("id"))}
        return Response(
            {
                "total": PairLabel.objects.count(),
                "human": human["total"],
                "claude": claude["total"],
                "by_label": human["by_label"],
                "by_source": by_source,
                "by_labeled_by": human["by_labeled_by"],
                "by_origin": human["by_origin"],
                "eval_ready": human["eval_ready"],
                "positives": human["positives"],
                "negatives": human["negatives"],
                "last_labeled_at": human["last_labeled_at"],
                "by_source_detail": {PairLabel.SOURCE_HUMAN: human, PairLabel.SOURCE_CLAUDE: claude},
                "human_vs_claude": human_vs_claude(),
            }
        )
