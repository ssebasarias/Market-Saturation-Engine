"""
DeciderModelVersion — registry de versiones del modelo Decider (LightGBM).

El Decider es el clasificador binario que decide si un par de productos es el
mismo SKU físico. Reemplaza la fórmula lineal del clusterizer (Fase 5) detrás
del feature flag CLUSTERIZER_USE_DECIDER.

Este modelo es un *registry*: cada entrenamiento inserta una fila con sus
métricas, hyperparams, feature_importances y la ruta del artefacto .pkl.
`is_active=True` marca la versión que el predictor carga en producción, lo que
permite rollback inmediato (basta activar otra fila).
"""
from __future__ import annotations

from django.db import models


class DeciderModelVersion(models.Model):
    """Una fila por modelo entrenado. Registry para servir + rollback."""

    version_id = models.BigAutoField(primary_key=True)

    # --- Procedencia ---
    trained_at = models.DateTimeField(auto_now_add=True, db_index=True)
    algorithm = models.CharField(max_length=50, default="lightgbm")
    dataset_path = models.TextField(null=True, blank=True)
    dataset_size = models.IntegerField(default=0)

    # --- Métricas sobre el val set (REALES, no infladas) ---
    f1_macro = models.FloatField(null=True, blank=True)
    precision_at_recall_95 = models.FloatField(null=True, blank=True)

    # --- Artefacto + explicabilidad ---
    # file_path: ruta del .pkl (joblib). En prod requiere volumen para /app/models.
    file_path = models.TextField(null=True, blank=True)
    # feature_importances: {feature_name: gain} ordenado desc, top-N.
    feature_importances = models.JSONField(default=dict, blank=True)
    # hyperparams: dict completo pasado a LightGBM + config del split.
    hyperparams = models.JSONField(default=dict, blank=True)
    # metrics_extra: matriz de confusión, F1 por clase, variante sin feature
    # filtrada, notas de leakage, etc. (todo lo que no merece columna propia).
    metrics_extra = models.JSONField(default=dict, blank=True)

    # --- Estado de servicio ---
    is_active = models.BooleanField(default=False, db_index=True)
    notes = models.TextField(null=True, blank=True)

    class Meta:
        db_table = "decider_model_versions"
        verbose_name = "Decider Model Version"
        verbose_name_plural = "Decider Model Versions"
        ordering = ["-trained_at"]
        indexes = [
            models.Index(fields=["is_active", "-trained_at"], name="decider_active_recent_idx"),
        ]

    def __str__(self) -> str:
        active = " [ACTIVE]" if self.is_active else ""
        f1 = f"{self.f1_macro:.3f}" if self.f1_macro is not None else "n/a"
        return f"DeciderModelVersion#{self.version_id} {self.algorithm} F1m={f1}{active}"
