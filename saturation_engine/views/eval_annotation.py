# -*- coding: utf-8 -*-
"""
Vistas de anotación del set de evaluación — Sprint 0 (UI Tinder).

Endpoints admin:
  GET  /api/admin/eval-annotation/next/    → siguiente par pendiente de anotar
  POST /api/admin/eval-annotation/decide/  → persiste etiqueta en WinnerProductsEvalPair

Estrategia de balanceo por tier:
  Se elige siempre el par del tier con mayor cantidad de pendientes
  (descendente por count), desempatando por (difficulty_tier, created_at ASC).
  Así los tiers grandes no agotan la cola antes que los pequeños.
  Si todos los tiers tienen el mismo volumen, el orden por created_at garantiza
  FIFO dentro de cada tier.
"""
from django.db import models as db_models
from django.utils import timezone
from rest_framework.response import Response
from rest_framework.views import APIView

from saturation_engine.models import WinnerProductsEvalPair
from saturation_engine._compat.permissions import IsAdminRole
from .cluster_audit import _product_payload


# ---------------------------------------------------------------------------
# Helper: payload de un producto para el anotador
# ---------------------------------------------------------------------------

def _eval_product_payload(product):
    """
    Extiende _product_payload de ClusterAudit añadiendo el campo `weight`.

    El peso físico (kg) es la señal de corner-case más útil para el anotador:
    un "collar de perro" de 500 g vs uno de 5 g probablemente son distintos SKUs.
    """
    payload = _product_payload(product, cluster=None)
    if payload is None:
        return None
    weight_val = None
    if product is not None and hasattr(product, "weight") and product.weight is not None:
        weight_val = float(product.weight)
    payload["weight"] = weight_val
    return payload


# ---------------------------------------------------------------------------
# Helpers de progreso
# ---------------------------------------------------------------------------

def _build_progress():
    """
    Devuelve un dict con el estado global de anotación:
      { annotated, total, pending, by_tier: { <tier>: { annotated, total, pending } } }
    """
    qs = WinnerProductsEvalPair.objects.all()
    total = qs.count()
    annotated = qs.filter(label__isnull=False).count()

    by_tier = {}
    for row in (
        qs.values("difficulty_tier")
        .annotate(
            tier_total=db_models.Count("id"),
            tier_annotated=db_models.Count(
                "id", filter=db_models.Q(label__isnull=False)
            ),
        )
    ):
        tier = row["difficulty_tier"]
        t_total = row["tier_total"]
        t_ann = row["tier_annotated"]
        by_tier[tier] = {
            "annotated": t_ann,
            "total": t_total,
            "pending": t_total - t_ann,
        }

    return {
        "annotated": annotated,
        "total": total,
        "pending": total - annotated,
        "by_tier": by_tier,
    }


def _next_pair_qs():
    """
    Devuelve el siguiente WinnerProductsEvalPair pendiente de anotar,
    balanceando por tier.

    Algoritmo:
      1. Cuenta pendientes por tier.
      2. Elige el tier con más pendientes (descendente).
      3. Dentro de ese tier, devuelve el pair con created_at más antiguo.

    Si no hay pendientes, devuelve None.
    """
    # Tier con más pendientes
    tier_counts = (
        WinnerProductsEvalPair.objects.filter(label__isnull=True)
        .values("difficulty_tier")
        .annotate(pending=db_models.Count("id"))
        .order_by("-pending", "difficulty_tier")  # desempate por nombre de tier (determinismo)
    )
    if not tier_counts:
        return None

    target_tier = tier_counts[0]["difficulty_tier"]

    return (
        WinnerProductsEvalPair.objects.filter(
            label__isnull=True,
            difficulty_tier=target_tier,
        )
        .select_related(
            "pid_a", "pid_a__supplier",
            "pid_b", "pid_b__supplier",
        )
        .order_by("created_at")
        .first()
    )


# ---------------------------------------------------------------------------
# Views
# ---------------------------------------------------------------------------

class EvalAnnotationNextView(APIView):
    """
    GET /api/admin/eval-annotation/next/

    Devuelve el siguiente par a anotar balanceando por difficulty_tier
    (prioriza el tier con más pendientes).

    Respuesta exitosa:
      {
        "pair_id": <int>,
        "difficulty_tier": "easy" | "corner_case" | "unseen",
        "candidate_source": "<str>",
        "product": { id, title, image, price, suggested_price, supplier, cluster_id, weight },
        "candidate": { id, title, image, price, suggested_price, supplier, cluster_id, weight },
        "progress": { annotated, total, pending, by_tier: {...} }
      }

    Sin pendientes:
      { "empty": true, "message": "..." }
    """

    permission_classes = [IsAdminRole]

    def get(self, request):
        pair = _next_pair_qs()
        if pair is None:
            return Response(
                {
                    "empty": True,
                    "message": "No hay pares pendientes de anotación. El set de evaluación está completo.",
                    "progress": _build_progress(),
                }
            )

        return Response(
            {
                "pair_id": pair.pk,
                "difficulty_tier": pair.difficulty_tier,
                "candidate_source": pair.candidate_source or "",
                "product": _eval_product_payload(pair.pid_a),
                "candidate": _eval_product_payload(pair.pid_b),
                "progress": _build_progress(),
            }
        )


class EvalAnnotationDecideView(APIView):
    """
    POST /api/admin/eval-annotation/decide/

    Body:
      {
        "pair_id": <int>,
        "label": "MATCH" | "NO_MATCH" | "AMBIGUOUS",
        "notes": "<str, opcional>"
      }

    Actualiza WinnerProductsEvalPair: label, notes, annotator, annotated_at.

    Respuesta:
      {
        "status": "saved",
        "pair_id": <int>,
        "next": <payload del siguiente par o null si no hay más>
      }
    """

    permission_classes = [IsAdminRole]

    _VALID_LABELS = {"MATCH", "NO_MATCH", "AMBIGUOUS"}

    def post(self, request):
        data = request.data
        pair_id = data.get("pair_id")
        label = (data.get("label") or "").upper().strip()
        notes = data.get("notes") or ""

        # --- Validaciones básicas ---
        if not pair_id:
            return Response({"error": "pair_id es requerido."}, status=400)
        if label not in self._VALID_LABELS:
            return Response(
                {"error": f"label debe ser uno de: {', '.join(sorted(self._VALID_LABELS))}."},
                status=400,
            )

        # --- Cargar y actualizar el par ---
        try:
            pair = WinnerProductsEvalPair.objects.get(pk=pair_id)
        except WinnerProductsEvalPair.DoesNotExist:
            return Response({"error": f"Par {pair_id} no encontrado."}, status=404)

        # Anotador: username si existe, si no email, si no "admin"
        user = request.user
        annotator = (
            getattr(user, "username", None)
            or getattr(user, "email", None)
            or "admin"
        )

        pair.label = label
        pair.notes = notes if notes else pair.notes
        pair.annotator = annotator
        pair.annotated_at = timezone.now()
        pair.save(update_fields=["label", "notes", "annotator", "annotated_at"])

        # --- Siguiente par ---
        next_pair_obj = _next_pair_qs()
        if next_pair_obj is None:
            next_payload = None
        else:
            next_payload = {
                "pair_id": next_pair_obj.pk,
                "difficulty_tier": next_pair_obj.difficulty_tier,
                "candidate_source": next_pair_obj.candidate_source or "",
                "product": _eval_product_payload(next_pair_obj.pid_a),
                "candidate": _eval_product_payload(next_pair_obj.pid_b),
                "progress": _build_progress(),
            }

        return Response(
            {
                "status": "saved",
                "pair_id": pair.pk,
                "next": next_payload,
            }
        )
