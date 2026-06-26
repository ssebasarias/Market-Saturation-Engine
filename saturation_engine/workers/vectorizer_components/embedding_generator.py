"""EmbeddingGenerator: batch inference de SigLIP en GPU.

Recibe lista de PIL.Image, devuelve vectores (1152-d) L2-normalizados como
numpy arrays float32 (compatibles con pgvector).

Detalles:
    - Usa autocast con dtype del modelo (fp16/fp32) → tensor cores en RTX 4060
    - get_image_features() es el endpoint estable de SiglipModel
    - L2-normalize obligatorio: el clusterizer usa coseno via pgvector <=>
    - Devolver numpy float32 porque pgvector espera ese formato
"""

from __future__ import annotations

import logging
from typing import Iterable

import numpy as np
import torch
from PIL import Image

from .model_loader import LoadedModel

logger = logging.getLogger("vectorizer")


class EmbeddingGenerator:
    """Wrapper alrededor del modelo SigLIP para inference batch eficiente."""

    def __init__(self, loaded: LoadedModel) -> None:
        self._model = loaded.model
        self._processor = loaded.processor
        self._device = loaded.device
        self._dtype = loaded.dtype
        self.batches_processed = 0
        self.images_processed = 0

    @torch.inference_mode()
    def encode_batch(self, images: Iterable[Image.Image]) -> np.ndarray:
        """Genera embeddings normalizados L2 para una lista de imágenes.

        Returns: np.ndarray shape (N, 1152) float32.
        """
        images = list(images)
        if not images:
            return np.empty((0, 1152), dtype=np.float32)

        # processor maneja: resize a 384x384 + tensor conversion + normalización pixel.
        inputs = self._processor(images=images, return_tensors="pt", padding=True)
        # Mover tensors al device.
        inputs = {k: v.to(self._device) for k, v in inputs.items()}

        # Autocast solo en CUDA fp16. En CPU se usa fp32 directo.
        if self._device.type == "cuda" and self._dtype == torch.float16:
            with torch.autocast(device_type="cuda", dtype=torch.float16):
                out = self._model.get_image_features(**inputs)
        else:
            out = self._model.get_image_features(**inputs)

        # transformers >= 5.x retorna BaseModelOutputWithPooling, no tensor directo.
        # transformers < 5.x retorna tensor.
        if isinstance(out, torch.Tensor):
            feats = out
        elif hasattr(out, "pooler_output") and out.pooler_output is not None:
            feats = out.pooler_output
        elif hasattr(out, "last_hidden_state"):
            # CLS token de la última hidden layer.
            feats = out.last_hidden_state[:, 0, :]
        else:
            raise RuntimeError(
                f"Unexpected output type from get_image_features: {type(out).__name__}"
            )

        # Convertir a fp32 antes de normalize para precisión numérica.
        feats = feats.float()

        # L2 normalize fila por fila → coseno funciona correctamente con pgvector.
        norms = feats.norm(p=2, dim=-1, keepdim=True).clamp(min=1e-12)
        feats = feats / norms

        vectors = feats.cpu().numpy().astype(np.float32)
        self.batches_processed += 1
        self.images_processed += vectors.shape[0]
        return vectors

    def stats(self) -> dict:
        return {
            "batches_processed": self.batches_processed,
            "images_processed": self.images_processed,
            "device": str(self._device),
            "dtype": str(self._dtype),
        }
