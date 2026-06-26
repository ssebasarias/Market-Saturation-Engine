"""
WinnerProductsEvalPair / WinnerProductsEvalReport — schema del set de evaluación.

EvalPair: par (pid_a, pid_b) anotado como MATCH / NO_MATCH / AMBIGUOUS.
  - Alimenta el entrenamiento y validación del Decider.
  - Construido con estrategia de muestreo multi-fuente (title_exact, visual_knn,
    neg_easy, corner_case) para cubrir la distribución real.
  - split={train,val,test} asignado en el momento del muestreo; NULL = sin asignar.

EvalReport: snapshot de métricas producido por el eval-runner al final de cada
  corrida del Decider. Una fila por versión × split evaluado.
"""
from __future__ import annotations

from django.db import models

from .product import Product
from .decider import DeciderModelVersion


# ---------------------------------------------------------------------------
# Choices
# ---------------------------------------------------------------------------

LABEL_CHOICES = [
    ("MATCH", "MATCH"),
    ("NO_MATCH", "NO_MATCH"),
    ("AMBIGUOUS", "AMBIGUOUS"),
]

SPLIT_CHOICES = [
    ("train", "train"),
    ("val", "val"),
    ("test", "test"),
]

DIFFICULTY_CHOICES = [
    ("easy", "easy"),
    ("corner_case", "corner_case"),
    ("unseen", "unseen"),
]


# ---------------------------------------------------------------------------
# Models
# ---------------------------------------------------------------------------

class WinnerProductsEvalPair(models.Model):
    """Par anotado para entrenamiento/validación/test del Decider."""

    id = models.BigAutoField(primary_key=True)

    # --- Par de productos ---
    pid_a = models.ForeignKey(
        Product,
        on_delete=models.CASCADE,
        db_column="pid_a",
        related_name="+",
    )
    pid_b = models.ForeignKey(
        Product,
        on_delete=models.CASCADE,
        db_column="pid_b",
        related_name="+",
    )

    # --- Anotación ---
    # NULL = pendiente de anotar
    label = models.CharField(
        max_length=20,
        null=True,
        blank=True,
        choices=LABEL_CHOICES,
    )
    split = models.CharField(
        max_length=10,
        null=True,
        blank=True,
        choices=SPLIT_CHOICES,
    )
    difficulty_tier = models.CharField(
        max_length=20,
        choices=DIFFICULTY_CHOICES,
    )

    # --- Procedencia del muestreo ---
    # title_exact | visual_knn | neg_easy | corner_case
    candidate_source = models.CharField(max_length=30, blank=True, default="")

    # --- Auditoría ---
    annotator = models.CharField(max_length=100, null=True, blank=True)
    annotated_at = models.DateTimeField(null=True, blank=True)
    notes = models.TextField(null=True, blank=True)

    # --- Snapshot opcional de features al muestrear ---
    features_json = models.JSONField(default=dict, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "winner_products_eval_pair"
        verbose_name = "Eval Pair"
        verbose_name_plural = "Eval Pairs"
        unique_together = (("pid_a", "pid_b"),)
        indexes = [
            models.Index(fields=["split"], name="wpep_split_idx"),
            models.Index(fields=["label"], name="wpep_label_idx"),
        ]
        constraints = [
            models.CheckConstraint(
                check=(
                    models.Q(label__isnull=True)
                    | models.Q(label__in=["MATCH", "NO_MATCH", "AMBIGUOUS"])
                ),
                name="wpep_label_valid",
            ),
            models.CheckConstraint(
                check=(
                    models.Q(split__isnull=True)
                    | models.Q(split__in=["train", "val", "test"])
                ),
                name="wpep_split_valid",
            ),
            models.CheckConstraint(
                check=models.Q(difficulty_tier__in=["easy", "corner_case", "unseen"]),
                name="wpep_difficulty_tier_valid",
            ),
        ]

    def __str__(self) -> str:
        label = self.label or "unannotated"
        return (
            f"EvalPair#{self.id} ({self.pid_a_id} × {self.pid_b_id})"
            f" {label} [{self.difficulty_tier}]"
        )


class WinnerProductsEvalReport(models.Model):
    """Snapshot de métricas del Decider para una corrida de evaluación."""

    id = models.BigAutoField(primary_key=True)

    # --- Versión del Decider evaluada ---
    decider_version = models.ForeignKey(
        DeciderModelVersion,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        db_column="decider_version_id",
        related_name="eval_reports",
    )

    # Será FK a ProjectionModelVersion en Sprint 1; por ahora entero libre.
    projection_version_id = models.IntegerField(null=True, blank=True)

    # --- Identificación de la corrida ---
    run_at = models.DateTimeField(auto_now_add=True, db_index=True)
    split = models.CharField(max_length=10, null=True, blank=True)

    # --- Métricas coreference ---
    b_cubed_f1 = models.FloatField(null=True, blank=True)
    ceafe_f1 = models.FloatField(null=True, blank=True)
    pair_f1 = models.FloatField(null=True, blank=True)
    precision_at_recall_95 = models.FloatField(null=True, blank=True)

    # --- Métricas de cobertura / zona gris ---
    coverage = models.FloatField(null=True, blank=True)
    gray_zone_rate = models.FloatField(null=True, blank=True)

    # --- Notas y dump completo ---
    notes = models.TextField(null=True, blank=True)
    raw_metrics = models.JSONField(default=dict, blank=True)

    class Meta:
        db_table = "winner_products_eval_report"
        verbose_name = "Eval Report"
        verbose_name_plural = "Eval Reports"
        ordering = ["-run_at"]

    def __str__(self) -> str:
        split = self.split or "all"
        f1 = f"{self.pair_f1:.3f}" if self.pair_f1 is not None else "n/a"
        return (
            f"EvalReport#{self.id} decider={self.decider_version_id}"
            f" split={split} pair_f1={f1}"
        )
