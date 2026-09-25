# -*- coding: utf-8 -*-
"""
Vistas de auditoría humana de clustering — Fase 7 (UI Tinder).

Endpoints admin:
  GET  /api/admin/cluster-audit/next/    → siguiente par a auditar
  POST /api/admin/cluster-audit/decide/  → persiste decisión en AIFeedback
"""
from django.utils import timezone
from rest_framework.response import Response
from rest_framework.views import APIView

from saturation_engine.models import (
    AIFeedback,
    ClusterDecisionLog,
    ProductClusterMembership,
    UniqueProductCluster,
)
from saturation_engine._compat.permissions import IsAdminRole
from saturation_engine.services.image_urls import resolve_image_url
from ..services.cluster_service import ClusterService


def _product_payload(product, cluster=None):
    """Serializa un Product a dict seguro para el frontend de auditoría."""
    if product is None:
        return None
    supplier_name = "Desconocido"
    if hasattr(product, "supplier") and product.supplier:
        supplier_name = getattr(product.supplier, "store_name", None) or getattr(product.supplier, "name", "Desconocido")
    return {
        "id": product.product_id,
        "title": product.title or "",
        "image": resolve_image_url(product.url_image_s3) or "",
        "price": float(product.sale_price) if product.sale_price is not None else None,
        "suggested_price": float(product.suggested_price) if product.suggested_price is not None else None,
        "supplier": supplier_name,
        "cluster_id": cluster.cluster_id if cluster else None,
    }


class ClusterAuditNextView(APIView):
    """
    GET /api/admin/cluster-audit/next/

    Devuelve el siguiente par de productos a auditar.
    Prioridad de búsqueda:
      1. ProductClusterMembership con match_method='NEEDS_AUDIT'
      2. ClusterDecisionLog en zona gris (final_score entre 0.55 y 0.80)
         que no tenga AIFeedback registrado.
      3. Pares en AIFeedback con feedback nulo.

    Respuesta exitosa:
      {
        "pair_id": "<source>:<id>",
        "source": "membership" | "decision_log",
        "product": { id, title, image, price, suggested_price, supplier, cluster_id },
        "candidate": { id, title, image, price, suggested_price, supplier, cluster_id },
        "context": { visual_score, text_score, final_score, match_method }
      }

    Respuesta vacía (sin pares pendientes):
      { "empty": true, "message": "No hay pares pendientes de auditoría." }
    """

    permission_classes = [IsAdminRole]

    def get(self, request):
        # --- Estrategia 1: memberships NEEDS_AUDIT ---
        membership = (
            ProductClusterMembership.objects.filter(match_method="NEEDS_AUDIT")
            .select_related("product", "product__supplier", "cluster", "cluster__representative_product", "cluster__representative_product__supplier")
            .first()
        )
        if membership:
            product_a = membership.product
            cluster = membership.cluster
            product_b = cluster.representative_product if cluster else None
            if product_a and product_b and product_a.product_id != product_b.product_id:
                return Response(
                    {
                        "pair_id": f"membership:{membership.product_id}",
                        "source": "membership",
                        "product": _product_payload(product_a, cluster),
                        "candidate": _product_payload(product_b, cluster),
                        "context": {
                            "visual_score": None,
                            "text_score": None,
                            "final_score": float(membership.match_confidence) if membership.match_confidence else None,
                            "match_method": membership.match_method,
                        },
                    }
                )

        # --- Estrategia 2: ClusterDecisionLog en zona gris sin feedback ---
        already_reviewed = set(
            AIFeedback.objects.values_list("product_id", flat=True)
        )
        # zona gris: score entre 0.50 y 0.80 (ni claro MATCH ni claro REJECT)
        log = (
            ClusterDecisionLog.objects.filter(
                final_score__gte=0.50,
                final_score__lte=0.80,
            )
            .exclude(product_id__in=already_reviewed)
            .order_by("final_score")  # empezar por los más cercanos al umbral
            .first()
        )
        if log:
            from saturation_engine.models import Product
            try:
                prod_a = Product.objects.select_related("supplier").get(product_id=log.product_id)
                prod_b = Product.objects.select_related("supplier").get(product_id=log.candidate_id)
                return Response(
                    {
                        "pair_id": f"decision_log:{log.id}",
                        "source": "decision_log",
                        "product": _product_payload(prod_a),
                        "candidate": _product_payload(prod_b),
                        "context": {
                            "visual_score": log.visual_score,
                            "text_score": log.text_score,
                            "final_score": log.final_score,
                            "match_method": log.match_method,
                        },
                    }
                )
            except Exception:
                pass  # producto no encontrado, continuar a siguiente estrategia

        # --- Sin pares pendientes ---
        return Response({"empty": True, "message": "No hay pares pendientes de auditoría."})


class ClusterAuditDecideView(APIView):
    """
    POST /api/admin/cluster-audit/decide/

    Body:
      {
        "product_id": <int>,
        "candidate_id": <int>,
        "decision": "CORRECT" | "INCORRECT",   # feedback al modelo
        "match_decision": "MATCH" | "NO_MATCH" | "UNSURE",  # decisión humana del par
        "notes": "<str, opcional>",
        "source": "membership" | "decision_log",
        "context": { visual_score, text_score, final_score, match_method }
      }

    Persiste en AIFeedback con:
      - feedback = decision (CORRECT/INCORRECT)
      - decision = match_decision mapeado a MATCH/REJECT/HYPOTHETICAL
      - match_method = context.match_method o 'HUMAN_AUDIT'

    Respuesta:
      { "status": "saved", "feedback_id": <int>, "next": <siguiente par o null> }
    """

    permission_classes = [IsAdminRole]

    _MATCH_DECISION_MAP = {
        "MATCH": "MATCH",
        "NO_MATCH": "REJECT",
        "UNSURE": "HYPOTHETICAL",
        # aliases
        "CORRECT": "MATCH",
        "INCORRECT": "REJECT",
    }

    def post(self, request):
        data = request.data
        product_id = data.get("product_id")
        candidate_id = data.get("candidate_id")
        decision = (data.get("decision") or "").upper()  # CORRECT / INCORRECT
        match_decision = (data.get("match_decision") or decision).upper()
        notes = data.get("notes") or ""
        context = data.get("context") or {}

        if not product_id or not candidate_id:
            return Response({"error": "product_id y candidate_id son requeridos."}, status=400)
        if decision not in ("CORRECT", "INCORRECT"):
            return Response({"error": "decision debe ser CORRECT o INCORRECT."}, status=400)

        ai_decision = self._MATCH_DECISION_MAP.get(match_decision, "HYPOTHETICAL")
        match_method = context.get("match_method") or "HUMAN_AUDIT"

        feedback_obj = ClusterService.save_cluster_feedback(
            product_id=int(product_id),
            candidate_id=int(candidate_id),
            decision=ai_decision,
            feedback=decision,
            scores={
                "visual_score": context.get("visual_score") or 0.0,
                "text_score": context.get("text_score") or 0.0,
                "final_score": context.get("final_score") or 0.0,
                "method": match_method,
                "active_weights": {},
            },
        )
        # Adjuntar notas si las hay (el modelo las acepta pero save_cluster_feedback no las pasa)
        if notes:
            AIFeedback.objects.filter(pk=feedback_obj.pk).update(notes=notes)

        # Obtener siguiente par (reutilizamos la lógica de ClusterAuditNextView)
        next_view = ClusterAuditNextView()
        next_response = next_view.get(request)
        next_pair = next_response.data if not next_response.data.get("empty") else None

        return Response(
            {
                "status": "saved",
                "feedback_id": feedback_obj.pk,
                "next": next_pair,
            }
        )
