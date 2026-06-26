"""centroid_calculator: promedio L2-normalizado de N vectores de imagen.

El centroide de un producto = "huella digital agregada" del producto, útil
para KNN rápido en pgvector tipo "dame los 50 productos más parecidos al X".

Si un producto tiene 3 vectores de imagen, su centroide es el promedio
componente a componente, después renormalizado L2 (para que `<=>` siga
funcionando como coseno).
"""

from __future__ import annotations

import numpy as np


def calculate_centroid(image_vectors: list[np.ndarray]) -> np.ndarray | None:
    """Calcula el centroide L2-normalizado de N vectores de imagen.

    Args:
        image_vectors: lista de np.ndarray shape (1152,) o (D,)

    Returns:
        Centroide L2-normalizado shape (D,) float32, o None si la lista está vacía.
    """
    if not image_vectors:
        return None
    stacked = np.stack(image_vectors)  # (N, D)
    mean = stacked.mean(axis=0)         # (D,)
    norm = np.linalg.norm(mean)
    if norm < 1e-12:
        # Vectores cancelaron entre sí (extraño). Retornar primero como fallback.
        return image_vectors[0].astype(np.float32)
    return (mean / norm).astype(np.float32)
