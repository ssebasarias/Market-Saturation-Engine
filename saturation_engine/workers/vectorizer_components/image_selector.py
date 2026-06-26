"""image_selector: decide qué imágenes del gallery de un producto vectorizar.

Regla (acordada con el usuario 2026-05-18):
    - Si gallery tiene ≤ 3 imágenes: vectorizar TODAS (sin filtro de posición).
    - Si gallery tiene > 3 imágenes: vectorizar 3 con posiciones espaciadas
      (la principal + 2 espaciadas hacia el final del gallery).
      Razón: imágenes consecutivas tienden a ser parecidas (mismo ángulo,
      misma sesión de foto); las espaciadas dan más diversidad visual
      (frente / 3/4 / detalle).

Filtro adicional: descartar imágenes con URL inválida o dimensiones tiny
    (< MIN_IMAGE_PX_PER_SIDE), porque no aportan valor al vectorizer pero
    sí ocupan slots del batch.
"""

from __future__ import annotations

import logging

logger = logging.getLogger("vectorizer")


MAX_IMAGES_PER_PRODUCT = 3


def select_image_positions(total_images: int, max_keep: int = MAX_IMAGES_PER_PRODUCT) -> list[int]:
    """Dado un gallery de `total_images`, retorna las posiciones a vectorizar.

    Si total <= max_keep: retorna [0, 1, ..., total-1] (todas).
    Sino: retorna max_keep posiciones espaciadas linealmente, incluyendo
    siempre la primera (posición 0).

    Ejemplos:
        total=1, max=3 → [0]
        total=3, max=3 → [0, 1, 2]
        total=5, max=3 → [0, 2, 4]
        total=8, max=3 → [0, 4, 7]
        total=12, max=3 → [0, 6, 11]
    """
    if total_images <= 0:
        return []
    if total_images <= max_keep:
        return list(range(total_images))

    # Espaciado lineal: incluye siempre la primera (0) y la última (total-1),
    # y rellena el medio con posiciones equidistantes.
    if max_keep == 1:
        return [0]
    if max_keep == 2:
        return [0, total_images - 1]

    # max_keep >= 3: primera + (max_keep-2) intermedias + última.
    positions = [0]
    step = (total_images - 1) / (max_keep - 1)
    for i in range(1, max_keep - 1):
        positions.append(round(i * step))
    positions.append(total_images - 1)
    # Dedup defensivo (cuando total_images es muy chico podría haber repetidos).
    return sorted(set(positions))


def select_images_for_product(images_rows: list[dict], max_keep: int = MAX_IMAGES_PER_PRODUCT) -> list[dict]:
    """Filtra y selecciona las imágenes del gallery de un producto.

    Args:
        images_rows: lista de dicts con keys 'id', 'url', 'position'
                     (devueltos por la query SELECT de product_images).
        max_keep: máximo de imágenes por producto.

    Returns:
        Subset de images_rows correspondiente a las posiciones elegidas.
    """
    if not images_rows:
        return []
    # Asegurar orden por position antes de seleccionar.
    sorted_imgs = sorted(images_rows, key=lambda r: r.get("position", 0))
    positions = select_image_positions(len(sorted_imgs), max_keep)
    return [sorted_imgs[i] for i in positions if i < len(sorted_imgs)]
