"""Pair review for the owner: `/api/v2/review/pairs/` (GET queue, POST label) and `/api/v2/review/stats/`.

Queue strategies (all exclude pairs that already have a HUMAN label and the
``?skip=`` pairs the client passed over in this session):

* ``gray``    — cross-supplier ``candidate_pairs`` with ``visual_cos`` in
  ``[vmin, vmax)`` (default [0.80, 0.95)), in a stable pseudo-random order
  (``md5`` of the pair) so a reload shows the same next pair.
* ``winners`` — pairs that touch winner clusters of the current build: first
  the strongest candidate pairs from a member to a product *outside* the
  cluster (potential missed duplicates, the expensive error), then
  cross-supplier pairs *inside* the cluster (does the merge hold?).
* ``random``  — uniform sample of cross-supplier candidate pairs.

Without ``candidate_pairs`` — or with the table present but still empty —
every strategy falls back to exact ``title_core`` pairs across suppliers
(``winners`` keeps its intra-cluster pairs).
"""

from __future__ import annotations

from itertools import combinations

from django.db.models import Count, F, Max
from rest_framework import status
from rest_framework.parsers import JSONParser
from rest_framework.response import Response
from rest_framework.views import APIView

from saturation_engine._compat.permissions import IsAdminRole
from saturation_engine.models import ClusterMembershipV2, PairLabel, Product, WinnerV2

from .common import (
    OptionalTables,
    fetch_dicts,
    pair_key,
    product_briefs,
    product_clusters_for,
    resolve_build,
    split_param,
)
from .evidence import judgments_for_pairs, signals_for_pairs
from .serializers import ORIGIN_RE, PairLabelInputSerializer, PairLabelSerializer, ReviewPairSerializer

STRATEGIES = ("gray", "winners", "random")
DEFAULT_BAND = (0.80, 0.95)
MAX_LIMIT = 100
MAX_SKIP = 500
#: product ids are PostgreSQL bigints; larger values made ``%s::bigint[]`` fail with a 500.
MAX_PID = 2**63 - 1


def _not_labeled(a: str, b: str) -> str:
    return (
        "NOT EXISTS (SELECT 1 FROM pair_labels l WHERE l.source = 'HUMAN' "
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
def gray_pairs(limit: int, skip, band: tuple[float, float]) -> list[dict]:
    rows = fetch_dicts(
        f"""
        SELECT cp.pid_a, cp.pid_b
        FROM candidate_pairs cp
        JOIN products pa ON pa.product_id = cp.pid_a
        JOIN products pb ON pb.product_id = cp.pid_b
        WHERE cp.visual_cos >= %s AND cp.visual_cos < %s
          AND pa.supplier_id IS DISTINCT FROM pb.supplier_id
          AND {_sellable('pa')} AND {_sellable('pb')}
          AND {_not_labeled('cp.pid_a', 'cp.pid_b')}
          AND {_not_skipped('cp.pid_a', 'cp.pid_b')}
        ORDER BY md5(cp.pid_a::text || ':' || cp.pid_b::text)
        LIMIT %s
        """,
        [band[0], band[1], *_skip_params(skip), limit],
    )
    return [{"pid_a": r["pid_a"], "pid_b": r["pid_b"], "origin": "candidate_pairs:gray",
             "relation": "gray_zone"} for r in rows]


def random_pairs(limit: int, skip) -> list[dict]:
    """Uniform sample; ``TABLESAMPLE SYSTEM`` first (fast on 500k+ rows), full scan if it comes up short."""
    rows: list[dict] = []
    for sample in ("TABLESAMPLE SYSTEM (5)", ""):
        rows = fetch_dicts(
            f"""
            SELECT cp.pid_a, cp.pid_b
            FROM candidate_pairs cp {sample}
            JOIN products pa ON pa.product_id = cp.pid_a
            JOIN products pb ON pb.product_id = cp.pid_b
            WHERE pa.supplier_id IS DISTINCT FROM pb.supplier_id
              AND {_sellable('pa')} AND {_sellable('pb')}
              AND {_not_labeled('cp.pid_a', 'cp.pid_b')}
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


def title_core_pairs(limit: int, skip, *, randomize: bool = False) -> list[dict]:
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
          AND {_not_labeled('a.product_id', 'b.product_id')}
          AND {_not_skipped('a.product_id', 'b.product_id')}
        ORDER BY {order}
        LIMIT %s
        """,
        [*_skip_params(skip), limit],
    )
    return [{"pid_a": r["pid_a"], "pid_b": r["pid_b"], "origin": "products:title_core",
             "relation": "title_core_equal"} for r in rows]


# ── winners strategy ──────────────────────────────────────────────────────────
def _winner_members(build: str) -> tuple[list[WinnerV2], dict[int, int]]:
    winners = list(
        WinnerV2.objects.filter(cluster__build_version=build)
        .select_related("cluster")
        .order_by(F("rank").asc(nulls_last=True), "-winner_score", "id")
    )
    ids = [w.cluster_id for w in winners]
    member_of = dict(
        ClusterMembershipV2.objects.filter(cluster_id__in=ids).values_list("product_id", "cluster_id")
    )
    return winners, member_of


def _labeled_or_skipped(keys: set[tuple[int, int]], skip) -> set[tuple[int, int]]:
    if not keys:
        return set()
    ids = {p for k in keys for p in k}
    labeled = {
        (a, b)
        for a, b in PairLabel.objects.filter(
            source=PairLabel.SOURCE_HUMAN, pid_a__in=ids, pid_b__in=ids
        ).values_list("pid_a", "pid_b")
    }
    return labeled | set(skip)


def winner_pairs(ot: OptionalTables, build: str | None, limit: int, skip) -> tuple[list[dict], str]:
    if not build:
        return [], "none"
    winners, member_of = _winner_members(build)
    if not member_of:
        return [], "none"
    titles = {w.cluster_id: w.cluster.canonical_title for w in winners}
    priority = {w.cluster_id: i for i, w in enumerate(winners)}
    pids = sorted(member_of)

    # Intra-cluster cross-supplier pairs (does the merge hold?). Only active PRODUCT
    # listings, like every other queue: memberships may still hold listings that were
    # deactivated or reclassified after clustering (review H-126).
    supplier = dict(
        Product.objects.filter(product_id__in=pids, is_active=True, listing_kind="PRODUCT")
        .values_list("product_id", "supplier_id")
    )
    by_cluster: dict[int, list[int]] = {}
    for pid, cid in member_of.items():
        if pid in supplier:
            by_cluster.setdefault(cid, []).append(pid)
    intra_keys = []
    for cid in sorted(by_cluster, key=lambda c: priority.get(c, 1e9)):
        for a, b in combinations(sorted(by_cluster[cid]), 2):
            if supplier[a] is not None and supplier[b] is not None and supplier[a] != supplier[b]:
                intra_keys.append((pair_key(a, b), cid))
    excluded = _labeled_or_skipped({k for k, _ in intra_keys}, skip)
    intra = [
        {"pid_a": k[0], "pid_b": k[1], "origin": "clusters_v2:intra", "relation": "intra_cluster",
         "winner_cluster_id": cid, "winner_cluster_title": titles.get(cid)}
        for k, cid in intra_keys
        if k not in excluded
    ]

    # Neighbours outside the cluster (missed duplicates?).
    member_arr = [pids, [member_of[p] for p in pids]]
    if ot.has("candidate_pairs", "pid_a", "pid_b") and ot.has_rows("candidate_pairs"):
        source = "candidate_pairs"
        rows = fetch_dicts(
            f"""
            WITH m AS (SELECT * FROM unnest(%s::bigint[], %s::bigint[]) AS m(pid, cid))
            SELECT cp.pid_a, cp.pid_b, COALESCE(ma.cid, mb.cid) AS cid, {ot.strength_expr('cp')} AS strength
            FROM candidate_pairs cp
            JOIN products pa ON pa.product_id = cp.pid_a
            JOIN products pb ON pb.product_id = cp.pid_b
            LEFT JOIN m ma ON ma.pid = cp.pid_a
            LEFT JOIN m mb ON mb.pid = cp.pid_b
            WHERE (cp.pid_a = ANY(%s) OR cp.pid_b = ANY(%s))
              AND ma.cid IS DISTINCT FROM mb.cid
              AND pa.supplier_id IS DISTINCT FROM pb.supplier_id
              AND {_sellable('pa')} AND {_sellable('pb')}
              AND {_not_labeled('cp.pid_a', 'cp.pid_b')}
              AND {_not_skipped('cp.pid_a', 'cp.pid_b')}
            ORDER BY strength DESC, cp.pid_a, cp.pid_b
            LIMIT %s
            """,
            [*member_arr, pids, pids, *_skip_params(skip), limit],
        )
        origin = "candidate_pairs:winner_neighbor"
    else:
        source = "title_core"
        rows = fetch_dicts(
            f"""
            SELECT LEAST(m.pid, o.product_id) AS pid_a, GREATEST(m.pid, o.product_id) AS pid_b, m.cid
            FROM unnest(%s::bigint[], %s::bigint[]) AS m(pid, cid)
            JOIN products p ON p.product_id = m.pid
            JOIN products o ON o.title_core = p.title_core AND o.product_id <> p.product_id
            WHERE p.title_core IS NOT NULL AND p.title_core <> ''
              AND o.supplier_id IS DISTINCT FROM p.supplier_id
              AND o.product_id <> ALL(%s)
              AND {_sellable('o')}
              AND {_not_labeled('m.pid', 'o.product_id')}
              AND {_not_skipped('m.pid', 'o.product_id')}
            ORDER BY m.pid, o.product_id
            LIMIT %s
            """,
            [*member_arr, pids, *_skip_params(skip), limit],
        )
        origin = "products:title_core_neighbor"
    outside = [
        {"pid_a": r["pid_a"], "pid_b": r["pid_b"], "origin": origin, "relation": "outside_neighbor",
         "winner_cluster_id": r["cid"], "winner_cluster_title": titles.get(r["cid"])}
        for r in rows
    ]

    n_intra = min(len(intra), max(limit // 4, limit - len(outside)))
    mixed = outside[: limit - n_intra] + intra[:n_intra]
    return mixed, source


# ── enrichment ────────────────────────────────────────────────────────────────
def enrich_pairs(ot: OptionalTables, raw: list[dict], build: str | None) -> list[dict]:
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
    out = []
    for (a, b), p in uniq:
        if a not in briefs or b not in briefs:
            continue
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
                "signals": signals.get((a, b)),
                "judgments": judgments.get((a, b), []),
                "context": {
                    "cluster_a": ca,
                    "cluster_b": cb,
                    "same_cluster": ca is not None and ca == cb,
                    "winner_cluster_id": p.get("winner_cluster_id"),
                    "winner_cluster_title": p.get("winner_cluster_title"),
                    "relation": p.get("relation"),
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
        if errors:
            return Response(errors, status=400)

        ot = OptionalTables()
        build = resolve_build(request)
        skip = parse_skip(params.get("skip"))
        has_cp = ot.has("candidate_pairs", "pid_a", "pid_b") and ot.has_rows("candidate_pairs")
        note = None

        if strategy == "winners":
            raw, source = winner_pairs(ot, build, limit, skip)
            fallback = source != "candidate_pairs"
            if source == "none":
                note = "No hay ganadores en el build seleccionado."
        elif strategy == "gray" and has_cp and ot.has("candidate_pairs", "visual_cos"):
            raw, source, fallback = gray_pairs(limit, skip, band), "candidate_pairs", False
        elif strategy == "random" and has_cp:
            raw, source, fallback = random_pairs(limit, skip), "candidate_pairs", False
        else:
            raw = title_core_pairs(limit, skip, randomize=strategy == "random")
            source, fallback = "title_core", True
            note = "candidate_pairs no disponible: pares con title_core idéntico entre proveedores."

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


class ReviewStatsView(APIView):
    permission_classes = [IsAdminRole]

    def get(self, request):
        human = PairLabel.objects.filter(source=PairLabel.SOURCE_HUMAN)
        by_label = {c: 0 for c, _ in PairLabel.LABEL_CHOICES}
        for r in human.values("label").annotate(n=Count("id")):
            by_label[r["label"]] = r["n"]
        by_source = {r["source"]: r["n"] for r in PairLabel.objects.values("source").annotate(n=Count("id"))}
        by_labeler = list(
            human.values("labeled_by").annotate(n=Count("id"), last=Max("created_at")).order_by("-n")
        )
        agg = human.aggregate(last=Max("created_at"))
        by_origin: dict[str, int] = {}
        for origin, notes in human.values_list("origin", "notes"):
            key = label_origin(origin, notes)
            by_origin[key] = by_origin.get(key, 0) + 1
        decisive = by_label[PairLabel.LABEL_SAME] + by_label[PairLabel.LABEL_VARIANT] + by_label[PairLabel.LABEL_DIFFERENT]
        return Response(
            {
                "total": PairLabel.objects.count(),
                "human": sum(by_label.values()),
                "by_label": by_label,
                "by_source": by_source,
                "by_labeled_by": by_labeler,
                "by_origin": by_origin,
                "eval_ready": decisive,
                "positives": by_label[PairLabel.LABEL_SAME] + by_label[PairLabel.LABEL_VARIANT],
                "negatives": by_label[PairLabel.LABEL_DIFFERENT],
                "last_labeled_at": agg["last"],
            }
        )
