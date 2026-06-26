"""
decider_predictor.py — carga + inferencia del Decider (LightGBM).

Lo usa el clusterizer (Fase 5) detrás del flag CLUSTERIZER_USE_DECIDER para
decidir si un par de productos es el mismo SKU físico, reemplazando la fórmula
lineal vieja.

Contrato:
    pred = DeciderPredictor.load_active()        # carga la versión is_active=True
    proba = pred.predict_proba(features_dict)    # -> float en [0, 1] (P de match)

`features_dict` es exactamente el dict que devuelve
`services/feature_builder.compute_features(a, b)` (las 22 features del contrato
docs/winner-v2/02-features-decider.md). El predictor reordena por
FEATURE_COLUMNS y rellena ausentes con NaN (LightGBM maneja NaN nativo), de
modo que el orden de las claves del dict no importa.

El artefacto .pkl (joblib) contiene un dict:
    {
        "model": <lightgbm.LGBMClassifier>,
        "feature_columns": [...],   # orden exacto de entrenamiento
        "version_id": int,
        "trained_at": isoformat,
        "metadata": {...},
    }
"""
from __future__ import annotations

import logging
import threading
from typing import Iterable, Optional

logger = logging.getLogger(__name__)

# --- Contrato de features ---------------------------------------------------
# Orden canónico de las 22 features del Decider. DEBE coincidir entre el
# trainer y el predictor. Es la única fuente de verdad del orden de columnas.
FEATURE_COLUMNS = [
    "visual_centroid_cosine",
    "visual_max_per_image_cosine",
    "visual_min_per_image_cosine",
    "visual_avg_per_image_cosine",
    "text_embedding_cosine",
    "title_lexical_similarity",
    "weight_ratio",
    "dimensions_volume_ratio",
    "dimensions_max_side_ratio",
    "same_taxonomy_concept",
    "same_taxonomy_industry",
    "category_overlap_jaccard",
    "attribute_keys_overlap",
    "attribute_values_jaccard",
    "bar_code_match",
    "external_code_exact_match",
    "external_code_normalized_match",
    "price_ratio",
    "provider_same",
    "n_shared_warehouses",
    "variation_count_ratio",
    "variation_value_overlap",
]

# Features donde "faltante" es señal (NaN preservado); el resto cae a 0.0.
# Coincide con la nota de nulos del contrato de features.
_NAN_DEFAULT_FEATURES = {
    "weight_ratio",
    "dimensions_volume_ratio",
    "dimensions_max_side_ratio",
    "price_ratio",
    "variation_count_ratio",
}


def _row_from_features(features: dict, feature_columns: Iterable[str]) -> list:
    """Reordena un dict de features al vector de entrada del modelo."""
    import math

    row = []
    for col in feature_columns:
        val = features.get(col, None)
        if val is None:
            row.append(float("nan") if col in _NAN_DEFAULT_FEATURES else 0.0)
            continue
        try:
            f = float(val)
        except (TypeError, ValueError):
            f = float("nan") if col in _NAN_DEFAULT_FEATURES else 0.0
        if math.isnan(f) and col not in _NAN_DEFAULT_FEATURES:
            f = 0.0
        row.append(f)
    return row


class DeciderPredictor:
    """Wrapper de inferencia sobre un artefacto .pkl del Decider."""

    _cache_lock = threading.Lock()
    _active_cache: "Optional[DeciderPredictor]" = None
    _active_cache_version: Optional[int] = None

    def __init__(self, model, feature_columns: list, version_id: Optional[int] = None,
                 metadata: Optional[dict] = None):
        self.model = model
        self.feature_columns = list(feature_columns)
        self.version_id = version_id
        self.metadata = metadata or {}

    # ------------------------------------------------------------------
    # Construcción
    # ------------------------------------------------------------------
    @classmethod
    def load_from_file(cls, path: str) -> "DeciderPredictor":
        import joblib

        payload = joblib.load(path)
        if not isinstance(payload, dict) or "model" not in payload:
            raise ValueError(f"Artefacto Decider inválido en {path}: falta 'model'")
        return cls(
            model=payload["model"],
            feature_columns=payload.get("feature_columns", FEATURE_COLUMNS),
            version_id=payload.get("version_id"),
            metadata=payload.get("metadata", {}),
        )

    @classmethod
    def load_active(cls, use_cache: bool = True) -> "DeciderPredictor":
        """
        Carga la versión is_active=True del registry DeciderModelVersion.

        Cachea por version_id; si la fila activa cambia, recarga. Lanza
        RuntimeError si no hay versión activa o el archivo no existe.
        """
        from saturation_engine.models import DeciderModelVersion

        active = (
            DeciderModelVersion.objects
            .filter(is_active=True)
            .order_by("-trained_at")
            .first()
        )
        if active is None:
            raise RuntimeError(
                "No hay DeciderModelVersion activa. Entrena con "
                "`manage.py train_decider` o activa una versión existente."
            )
        if not active.file_path:
            raise RuntimeError(
                f"DeciderModelVersion#{active.version_id} activa pero sin file_path."
            )

        if use_cache:
            with cls._cache_lock:
                if (
                    cls._active_cache is not None
                    and cls._active_cache_version == active.version_id
                ):
                    return cls._active_cache

        predictor = cls.load_from_file(active.file_path)
        predictor.version_id = active.version_id

        if use_cache:
            with cls._cache_lock:
                cls._active_cache = predictor
                cls._active_cache_version = active.version_id
        return predictor

    @classmethod
    def clear_cache(cls) -> None:
        with cls._cache_lock:
            cls._active_cache = None
            cls._active_cache_version = None

    # ------------------------------------------------------------------
    # Inferencia
    # ------------------------------------------------------------------
    def predict_proba(self, features: dict) -> float:
        """Probabilidad de match (clase 1) para UN par. Devuelve float [0,1]."""
        import numpy as np

        row = _row_from_features(features, self.feature_columns)
        X = np.asarray([row], dtype=float)
        proba = self.model.predict_proba(X)[0]
        # Clase positiva = 1. Localizar su índice por classes_ para robustez.
        classes = list(getattr(self.model, "classes_", [0, 1]))
        try:
            pos_idx = classes.index(1)
        except ValueError:
            pos_idx = len(proba) - 1
        return float(proba[pos_idx])

    def predict(self, features: dict, threshold: float = 0.5) -> int:
        """Decisión binaria a un umbral dado (default 0.5)."""
        return int(self.predict_proba(features) >= threshold)

    def predict_proba_batch(self, features_list: list) -> list:
        """Versión batch: lista de dicts -> lista de floats."""
        import numpy as np

        if not features_list:
            return []
        X = np.asarray(
            [_row_from_features(f, self.feature_columns) for f in features_list],
            dtype=float,
        )
        probas = self.model.predict_proba(X)
        classes = list(getattr(self.model, "classes_", [0, 1]))
        try:
            pos_idx = classes.index(1)
        except ValueError:
            pos_idx = probas.shape[1] - 1
        return [float(p[pos_idx]) for p in probas]
