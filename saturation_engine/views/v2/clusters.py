"""Cluster detail (`/api/v2/clusters/{id}/`) and families (`/api/v2/families/`)."""

from __future__ import annotations

from collections import defaultdict

from django.db.models import Count, F, Q
from django.shortcuts import get_object_or_404
from rest_framework.response import Response
from rest_framework.views import APIView

from saturation_engine._compat.permissions import IsAdminRole
from saturation_engine.models import ClusterMembershipV2, ClusterV2, WinnerV2
from saturation_engine.services.saturation_metrics import ELIGIBLE_LISTING_KINDS

from .builders import V2Pagination, cluster_summaries, winner_detail
from .common import (
    OptionalTables,
    concept_keys_matching,
    fetch_dicts,
    fold,
    product_briefs,
    resolve_build,
    search_words,
    split_param,
    to_float,
)
from .evidence import judgments_among, labels_among, outside_candidates, signals_among
from .serializers import ClusterDetailSerializer, FamilySerializer

MAX_MEMBERS = 300
MAX_CHILDREN_DETAIL = 200
MAX_CHILDREN_FAMILY = 50


def _children_order(summary: dict):
    """Candidates first (by rank), then the other scored clusters by score, then the rest (H-151)."""
    w = summary["winner"]
    if w and w["is_candidate"]:
        return (0, w["rank"] if w["rank"] is not None else 1 << 30, 0.0, summary["n_suppliers"], summary["cluster_id"])
    return (1 if w else 2, 0, -(w["winner_score"] if w else 0.0), summary["n_suppliers"], summary["cluster_id"])


class ClusterV2DetailView(APIView):
    permission_classes = [IsAdminRole]

    def get(self, request, cluster_id: int):
        ot = OptionalTables()
        cluster = get_object_or_404(ClusterV2.objects.select_related("parent"), pk=cluster_id)
        summary = cluster_summaries([cluster], ot)[0]

        memberships = list(
            ClusterMembershipV2.objects.filter(cluster=cluster)
            .order_by("-join_confidence", "product_id")
            .values("product_id", "join_method", "join_confidence", "level")[:MAX_MEMBERS]
        )
        n_members = ClusterMembershipV2.objects.filter(cluster=cluster).count()
        briefs = product_briefs([m["product_id"] for m in memberships], gallery=3)
        members = []
        for m in memberships:
            b = briefs.get(m["product_id"])
            if b is None:  # product deleted after clustering
                continue
            members.append({**b, "join_method": m["join_method"],
                            "join_confidence": m["join_confidence"], "level": m["level"]})
        members.sort(key=lambda x: (str(x["supplier"]).lower(), x["price"] or 0))

        parent = cluster_summaries([cluster.parent], ot)[0] if cluster.parent_id else None
        # Ordered in SQL like _children_order BEFORE the slice: an unordered [:200] could leave a
        # candidate child of a large family out of the drawer (review 2, H-186).
        children_qs = ClusterV2.objects.filter(parent=cluster).order_by(
            F("winner__is_candidate").desc(nulls_last=True), F("winner__rank").asc(nulls_last=True),
            F("winner__winner_score").desc(nulls_last=True), "n_suppliers", "cluster_id",
        )
        n_children = children_qs.count()
        children = sorted(
            cluster_summaries(list(children_qs[:MAX_CHILDREN_DETAIL]), ot), key=_children_order
        ) if n_children else []

        winner = WinnerV2.objects.filter(cluster=cluster).first()
        member_ids = [m["id"] for m in members]
        evidence = {
            "available": {
                "candidate_pairs": bool(ot.columns("candidate_pairs")),
                "pair_judgments": bool(ot.columns("pair_judgments")),
            },
            "pair_signals": signals_among(ot, member_ids),
            "judgments": judgments_among(ot, member_ids),
            "labels": labels_among(member_ids),
            "outside_candidates": (
                outside_candidates(ot, member_ids, cluster.build_version)
                if cluster.level == ClusterV2.LEVEL_PRODUCT
                else []
            ),
        }

        payload = {
            **summary,
            "coherence_mean": cluster.coherence_mean,
            "coherence_min": cluster.coherence_min,
            "representative_product_id": cluster.representative_product_id,
            "parent": parent,
            "children": children,
            "n_children": n_children,
            "members": members,
            "n_members": n_members,
            "winner_detail": winner_detail(winner),
            "evidence": evidence,
        }
        return Response(ClusterDetailSerializer(payload).data)


def _family_supplier_stats(family_ids: list[int]) -> dict[int, dict]:
    """Distinct active sellable suppliers and price range over the PRODUCT members of each family.

    Suppliers are identities of the ``supplier_groups`` version the build counted with (``clusters_v2.
    supplier_identity_version``; NULL = accounts), and ``n_accounts`` the accounts (D-221).
    """
    if not family_ids:
        return {}
    rows = fetch_dicts(
        """
        SELECT c.parent_id AS family_id,
               COUNT(DISTINCT COALESCE(g.group_id, p.supplier_id)) FILTER (
                   WHERE p.is_active AND p.listing_kind = ANY(%s) AND p.supplier_id IS NOT NULL
               ) AS n_suppliers,
               COUNT(DISTINCT p.supplier_id) FILTER (
                   WHERE p.is_active AND p.listing_kind = ANY(%s) AND p.supplier_id IS NOT NULL
               ) AS n_accounts,
               COUNT(DISTINCT m.product_id) AS n_listings,
               MIN(p.sale_price) AS price_min, MAX(p.sale_price) AS price_max
        FROM clusters_v2 c
        JOIN cluster_membership_v2 m ON m.cluster_id = c.cluster_id
        JOIN products p ON p.product_id = m.product_id
        LEFT JOIN supplier_groups g
               ON g.supplier_id = p.supplier_id AND g.version = c.supplier_identity_version
        WHERE c.parent_id = ANY(%s)
        GROUP BY c.parent_id
        """,
        [list(ELIGIBLE_LISTING_KINDS), list(ELIGIBLE_LISTING_KINDS), family_ids],
    )
    return {int(r["family_id"]): r for r in rows}


class FamiliesV2View(APIView):
    permission_classes = [IsAdminRole]

    ORDERINGS = {
        "products": ("-n_children", "cluster_id"),
        "suppliers": ("-n_suppliers", "cluster_id"),
        "winners": ("-n_candidates", "-n_children", "cluster_id"),  # candidates only (H-151)
        "title": ("canonical_title", "cluster_id"),
    }

    def get(self, request):
        params = request.query_params
        ot = OptionalTables()
        build = resolve_build(request)

        qs = ClusterV2.objects.filter(level=ClusterV2.LEVEL_FAMILY)
        qs = qs.filter(build_version=build) if build else qs.none()

        dominios = split_param(params.get("dominio"))
        if dominios:
            qs = qs.filter(dominio_uso__in=dominios)

        q = (params.get("q") or "").strip()
        if q:
            # Every word must match the family or the same product cluster, in any order (H-154).
            text_q = Q()
            for word in search_words(q):
                folded = fold(word)
                text_q &= (
                    Q(canonical_title__icontains=word)
                    | Q(concept_key__icontains=folded)
                    | Q(children__canonical_title__icontains=word)
                    | Q(children__representative_product__title_core__icontains=folded)
                )
            keys = concept_keys_matching(ot, q)
            if keys:
                text_q |= Q(concept_key__in=keys) | Q(children__concept_key__in=keys)
            match_ids = qs.filter(text_q).values("cluster_id")
            qs = qs.filter(cluster_id__in=match_ids)

        ordering = (params.get("ordering") or "products").strip()
        if ordering not in self.ORDERINGS:
            return Response(
                {"ordering": f"Valor inválido '{ordering}'; use {sorted(self.ORDERINGS)}."}, status=400
            )
        qs = qs.annotate(
            n_children=Count("children", distinct=True),
            n_candidates=Count(
                "children__winner", filter=Q(children__winner__is_candidate=True), distinct=True
            ),
        ).order_by(*self.ORDERINGS[ordering])

        paginator = V2Pagination(meta={"build_version": build, "ordering": ordering})
        families = paginator.paginate_queryset(qs, request, view=self)
        fam_ids = [f.cluster_id for f in families]

        fam_summaries = {s["cluster_id"]: s for s in cluster_summaries(families, ot)}
        stats = _family_supplier_stats(fam_ids)
        children_all = list(ClusterV2.objects.filter(parent_id__in=fam_ids))
        child_summaries = cluster_summaries(children_all, ot)
        by_family: dict[int, list[dict]] = defaultdict(list)
        parent_of = {c.cluster_id: c.parent_id for c in children_all}
        for s in child_summaries:
            by_family[parent_of[s["cluster_id"]]].append(s)

        data = []
        for f in families:
            fs = fam_summaries[f.cluster_id]
            kids = sorted(by_family.get(f.cluster_id, []), key=_children_order)
            st = stats.get(f.cluster_id, {})
            image = fs["image"] or next((k["image"] for k in kids if k["image"]), None)
            data.append(
                {
                    "cluster_id": f.cluster_id,
                    "canonical_title": f.canonical_title,
                    "image": image,
                    "dominio_uso": f.dominio_uso,
                    "concept_key": f.concept_key,
                    "concept_name": fs["concept_name"],
                    "n_listings": int(st.get("n_listings") or f.n_listings or 0),
                    "n_products": len(kids),
                    "total_suppliers": int(st.get("n_suppliers") or f.n_suppliers or 0),
                    "total_accounts": (int(st["n_accounts"]) if st.get("n_accounts") is not None
                                       else f.n_accounts),
                    # scored product clusters (a WinnerV2 row); only candidates are winners (H-151)
                    "winners_inside": sum(1 for k in kids if k["winner"]),
                    "candidates_inside": sum(1 for k in kids if k["winner"] and k["winner"]["is_candidate"]),
                    "price_min": to_float(st.get("price_min")) if st else to_float(f.price_min),
                    "price_max": to_float(st.get("price_max")) if st else to_float(f.price_max),
                    "children": kids[:MAX_CHILDREN_FAMILY],
                    "children_truncated": len(kids) > MAX_CHILDREN_FAMILY,
                    "build_version": f.build_version,
                }
            )
        return paginator.get_paginated_response(FamilySerializer(data, many=True).data)
