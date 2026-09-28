"""GET /api/v2/overview/ — headline counts for the v2 pipeline; GET /api/v2/builds/ — build status (D-170)."""

from __future__ import annotations

from django.db.models import Count, Q
from rest_framework.response import Response
from rest_framework.views import APIView

from saturation_engine._compat.permissions import IsAdminRole
from saturation_engine.models import ClusterV2, PairLabel, Product, WinnerV2
from saturation_engine.models.warehouse import Supplier
from saturation_engine.services.saturation_metrics import ELIGIBLE_LISTING_KINDS, competition_tier

from .common import DEMO_BUILD, TIER_ORDER, OptionalTables, fetch_scalar, resolve_build_info


def _optional_count(ot: OptionalTables, table: str) -> dict:
    if not ot.columns(table):
        return {"available": False, "count": None}
    return {"available": True, "count": int(fetch_scalar(f"SELECT COUNT(*) FROM {table}") or 0)}


class OverviewV2View(APIView):
    permission_classes = [IsAdminRole]

    def get(self, request):
        ot = OptionalTables()
        binfo = resolve_build_info(request)
        build = binfo["build_version"]

        total = Product.objects.count()
        sellable_qs = Product.objects.filter(is_active=True, listing_kind__in=ELIGIBLE_LISTING_KINDS)
        sellable = sellable_qs.count()
        suppliers_with_sellable = (
            sellable_qs.exclude(supplier_id=None).values("supplier_id").distinct().count()
        )

        clusters = ClusterV2.objects.filter(build_version=build) if build else ClusterV2.objects.none()
        by_level = {r["level"]: r["n"] for r in clusters.values("level").annotate(n=Count("cluster_id"))}
        product_clusters = clusters.filter(level=ClusterV2.LEVEL_PRODUCT)

        tiers = {t: 0 for t in TIER_ORDER}
        for r in product_clusters.values("competition_tier", "n_suppliers").annotate(n=Count("cluster_id")):
            tier = r["competition_tier"] or competition_tier(r["n_suppliers"])
            tiers[tier] = tiers.get(tier, 0) + r["n"]

        winners = WinnerV2.objects.filter(cluster__build_version=build) if build else WinnerV2.objects.none()
        by_status = {c: 0 for c, _ in WinnerV2.STATUS_CHOICES}
        cand_status = {c: 0 for c, _ in WinnerV2.STATUS_CHOICES}
        for r in winners.values("verification_status", "is_candidate").annotate(n=Count("id")):
            # .get: a status outside STATUS_CHOICES (another branch, an older scorer) is counted,
            # not a KeyError that turns the whole overview into a 500 (review 2, H-186)
            st = r["verification_status"]
            by_status[st] = by_status.get(st, 0) + r["n"]
            if r["is_candidate"]:
                cand_status[st] = cand_status.get(st, 0) + r["n"]

        dominios = list(
            product_clusters.exclude(dominio_uso=None)
            .values("dominio_uso")
            .annotate(n=Count("cluster_id"), n_winners=Count("winner", filter=Q(winner__is_candidate=True)))
            .order_by("-n", "dominio_uso")
        )
        # D-472 (b): categorías de Dropi limpias (cluster.category_primary), no la taxonomía LLM de
        # concept-v2 (dominios, arriba) — misma forma de respuesta para reusar la UI del filtro.
        categorias = list(
            product_clusters.exclude(category_primary=None)
            .values("category_primary")
            .annotate(n=Count("cluster_id"), n_winners=Count("winner", filter=Q(winner__is_candidate=True)))
            .order_by("-n", "category_primary")
        )

        concepts = {"available": False, "products_with_card": None, "products_with_concept": None,
                    "coverage_pct": None, "sellable_by_llm": None, "n_concepts": None}
        if ot.has("product_concepts", "product_id"):
            pc_cols = ot.columns("product_concepts")
            with_card = int(fetch_scalar("SELECT COUNT(*) FROM product_concepts") or 0)
            key_col = "concept_key" if "concept_key" in pc_cols else ("concepto" if "concepto" in pc_cols else None)
            with_concept = (
                int(fetch_scalar(f"SELECT COUNT(*) FROM product_concepts WHERE {key_col} IS NOT NULL") or 0)
                if key_col else 0
            )
            concepts.update(
                available=True,
                products_with_card=with_card,
                products_with_concept=with_concept,
                coverage_pct=round(100.0 * with_concept / total, 2) if total else 0.0,
            )
            if "es_producto_vendible" in pc_cols:
                concepts["sellable_by_llm"] = int(
                    fetch_scalar("SELECT COUNT(*) FROM product_concepts WHERE es_producto_vendible") or 0
                )
        if ot.columns("concepts"):
            concepts["n_concepts"] = int(fetch_scalar("SELECT COUNT(*) FROM concepts") or 0)

        labels = PairLabel.objects.aggregate(
            total=Count("id"),
            human=Count("id", filter=Q(source=PairLabel.SOURCE_HUMAN)),
            claude=Count("id", filter=Q(source=PairLabel.SOURCE_CLAUDE)),
        )

        builds = [_build_entry(b) for b in binfo["catalog"]]

        return Response(
            {
                "build_version": build,
                "is_demo": build == DEMO_BUILD,
                # D-170: which build is shown, why, and its registry status (published / ready / ...)
                "build": _current(binfo),
                "published_build": binfo["published_build"],
                "builds": builds,
                "products": {"total": total, "sellable": sellable},
                "suppliers": {"total": Supplier.objects.count(), "with_sellable": suppliers_with_sellable},
                "clusters": {
                    "PRODUCT": by_level.get(ClusterV2.LEVEL_PRODUCT, 0),
                    "FAMILY": by_level.get(ClusterV2.LEVEL_FAMILY, 0),
                    "product_without_family": product_clusters.filter(parent=None).count(),
                },
                "tiers": tiers,
                # A *winner* is a candidate (is_candidate); every PRODUCT cluster gets a
                # WinnerV2 row, so "total" / "by_status" count scored clusters (H-151).
                "winners": {
                    "total": sum(by_status.values()),
                    "candidates": sum(cand_status.values()),
                    "by_status": by_status,
                    "candidates_by_status": cand_status,
                },
                "dominios": dominios,
                "categorias": categorias,
                "concepts": concepts,
                "candidate_pairs": _optional_count(ot, "candidate_pairs"),
                "pair_judgments": _optional_count(ot, "pair_judgments"),
                # total = every row of pair_labels; human / claude = rows per trusted source (D-190)
                "labels": {"total": labels["total"], "human": labels["human"], "claude": labels["claude"]},
            }
        )


def _build_entry(b: dict) -> dict:
    return {"build_version": b["build_version"], "n_clusters": b["n_clusters"],
            "last_created_at": b["last_created_at"], "is_demo": b["build_version"] == DEMO_BUILD,
            "status": b.get("status"), "has_winners": b.get("has_winners"),
            "published_at": b.get("published_at"), "finished_at": b.get("finished_at"),
            "winners_scored_at": b.get("winners_scored_at")}


def _current(binfo: dict) -> dict:
    return {k: binfo[k] for k in ("build_version", "selection", "status", "has_winners", "published_at",
                                  "finished_at", "winners_scored_at")}


class BuildsV2View(APIView):
    """GET /api/v2/builds/ — the build the UI shows by default, the published one and every build.

    Cheap (no counts beyond ``clusters_v2`` per build): the UI header reads it on every page.
    """

    permission_classes = [IsAdminRole]

    def get(self, request):
        binfo = resolve_build_info(request)
        return Response({
            "current": _current(binfo),
            "published": binfo["published_build"],
            "builds": [_build_entry(b) for b in binfo["catalog"]],
        })
