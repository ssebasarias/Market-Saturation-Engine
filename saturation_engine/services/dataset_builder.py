"""
dataset_builder.py — Dataset Builder para el Decider (Fase 3, winner-v2)

Lógica PURA: recibe datos ya cargados (dicts/objetos), sin ORM, sin side effects.
El management command `build_decider_dataset` es quien carga la BD y llama a
`assemble_dataset`.

Estratos de etiquetas (columna `source`):
  - title_exact (P1): título normalizado igual entre supplier_id distintos, filtrando basura.
  - sku_ean     (P2): SKU EAN-like (^\\d{12,}$, no all-zeros) entre supplier_id distintos.
  - weak_sim    (P3): visual_centroid >= 0.90 Y texto >= 0.85 entre supplier_id distintos.
  - neg_easy    (N1): distinto product_type/categoría cruda, supplier distinto.
  - neg_hard    (N2): visual_centroid en [0.5, 0.75] + título normalizado distinto + supplier distinto.

Excluir siempre: pares del mismo supplier_id.
Balance objetivo: ~30-50% positivos, NO inflar negativos artificialmente.

Salida de assemble_dataset: lista de dicts con:
  - 22 features del contrato (compute_features)
  - is_match   (int 0/1)
  - product_id_a, product_id_b (int)
  - source     (str)
  - generated_at (str ISO 8601)
"""
from __future__ import annotations

import re
from datetime import datetime, timezone
from itertools import combinations
from typing import Any, Dict, List, Optional, Set, Tuple

from saturation_engine.services.feature_builder import compute_features

# Tipo para un par etiquetado: (producto_a, producto_b, source, is_match)
LabeledPair = Tuple[Any, Any, str, int]

# ---------------------------------------------------------------------------
# Constantes de basura de títulos
# ---------------------------------------------------------------------------

_TRASH_KEYWORDS = frozenset({
    "envio prioritario",
    "envío prioritario",
    "despacho prioritario",
    "envio gratis",
    "envío gratis",
    "sin imagen",
    "sin descripcion",
    "sin descripción",
    "producto generico",
    "producto genérico",
    "test",
    "prueba",
    "demo",
})

_TRASH_PRICE_PATTERNS = re.compile(
    r"^\s*\$?\s*0+\.?0*\s*$"   # "$0", "0", "0.00", "$ 0"
)

_MIN_TITLE_LEN = 8  # menos de 8 caracteres = basura

# Patrón EAN-like: solo dígitos, al menos 12 caracteres
_EAN_PATTERN = re.compile(r"^\d{12,}$")


# ---------------------------------------------------------------------------
# Funciones auxiliares puras
# ---------------------------------------------------------------------------

def normalize_title(title: Optional[str]) -> str:
    """
    Normaliza un título para comparación exacta:
    - Strip de espacios externos.
    - Lowercase.
    - Colapsa espacios internos múltiples en uno solo.
    - None → "".
    """
    if not title:
        return ""
    return re.sub(r"\s+", " ", title.strip().lower())


def is_ean_like_sku(sku: Optional[str]) -> bool:
    """
    True si el SKU parece un código EAN real:
      - Solo dígitos.
      - Al menos 12 dígitos (EAN-12, EAN-13, etc.).
      - No es all-zeros (placeholder).
    False para None, strings con letras, URLs, o all-zeros.
    """
    if not sku:
        return False
    sku = str(sku).strip()
    if not _EAN_PATTERN.match(sku):
        return False
    # Filtrar all-zeros
    if all(c == "0" for c in sku):
        return False
    return True


def is_trash_title(title: Optional[str]) -> bool:
    """
    True si el título es basura y debe filtrarse del dataset:
      - None o vacío.
      - Longitud < _MIN_TITLE_LEN (después de strip).
      - Contiene keyword de basura (case-insensitive).
      - Parece un precio cero ("$0", "0.00").
    """
    if not title:
        return True
    stripped = title.strip()
    if len(stripped) < _MIN_TITLE_LEN:
        return True
    lower = stripped.lower()
    if lower in _TRASH_KEYWORDS:
        return True
    # Buscar keywords como substring también (ej: "PRODUCTO - ENVIO PRIORITARIO")
    for kw in _TRASH_KEYWORDS:
        if kw in lower:
            return True
    if _TRASH_PRICE_PATTERNS.match(stripped):
        return True
    return False


# ---------------------------------------------------------------------------
# Generadores de pares
# ---------------------------------------------------------------------------

def generate_positive_pairs_title(products: List[Any]) -> List[LabeledPair]:
    """
    Genera pares positivos (is_match=1, source='title_exact') basados en
    título normalizado igual entre supplier_id distintos.

    - Agrupa productos por título normalizado.
    - Filtra títulos basura.
    - Solo genera pares entre productos de supplier_id distintos.
    - Genera todas las combinaciones C(n, 2) dentro de cada grupo de título.
    """
    # Agrupar por título normalizado
    by_title: Dict[str, List[Any]] = {}
    for p in products:
        norm = normalize_title(p.title)
        if is_trash_title(norm):
            continue
        if norm not in by_title:
            by_title[norm] = []
        by_title[norm].append(p)

    pairs: List[LabeledPair] = []
    for norm_title, group in by_title.items():
        if len(group) < 2:
            continue
        for a, b in combinations(group, 2):
            # Solo pares entre supplier_id distintos
            if a.supplier_id is None or b.supplier_id is None:
                continue
            if a.supplier_id == b.supplier_id:
                continue
            pairs.append((a, b, "title_exact", 1))

    return pairs


def generate_positive_pairs_sku(products: List[Any]) -> List[LabeledPair]:
    """
    Genera pares positivos (is_match=1, source='sku_ean') basados en
    SKU EAN-like compartido entre supplier_id distintos.

    - Solo SKUs que pasan is_ean_like_sku().
    - Solo pares entre productos de supplier_id distintos.
    """
    # Agrupar por SKU EAN
    by_sku: Dict[str, List[Any]] = {}
    for p in products:
        sku = getattr(p, "sku", None)
        if not is_ean_like_sku(sku):
            continue
        sku_key = str(sku).strip()
        if sku_key not in by_sku:
            by_sku[sku_key] = []
        by_sku[sku_key].append(p)

    pairs: List[LabeledPair] = []
    for sku_val, group in by_sku.items():
        if len(group) < 2:
            continue
        for a, b in combinations(group, 2):
            if a.supplier_id is None or b.supplier_id is None:
                continue
            if a.supplier_id == b.supplier_id:
                continue
            pairs.append((a, b, "sku_ean", 1))

    return pairs


def generate_weak_positives(
    products: List[Any],
    visual_embeddings: Dict[int, List[float]],
    text_embeddings: Dict[int, List[float]],
    visual_threshold: float = 0.90,
    text_threshold: float = 0.85,
    max_pairs: int = 500,
) -> List[LabeledPair]:
    """
    Genera positivos débiles (is_match=1, source='weak_sim'):
      - visual_centroid_cosine >= visual_threshold
      - text_embedding_cosine >= text_threshold
      - supplier_id distintos
    Solo evalúa productos que tienen ambos embeddings disponibles.
    Se detiene en max_pairs para evitar explosión combinatoria.
    """
    import numpy as np

    def _cosine(v1, v2):
        a = np.asarray(v1, dtype=np.float32)
        b = np.asarray(v2, dtype=np.float32)
        return float(np.dot(a, b))

    # Filtrar productos con ambos embeddings
    candidates = [
        p for p in products
        if p.product_id in visual_embeddings and p.product_id in text_embeddings
    ]

    pairs: List[LabeledPair] = []
    for a, b in combinations(candidates, 2):
        if len(pairs) >= max_pairs:
            break
        if a.supplier_id is None or b.supplier_id is None:
            continue
        if a.supplier_id == b.supplier_id:
            continue
        vis_sim = _cosine(
            visual_embeddings[a.product_id],
            visual_embeddings[b.product_id],
        )
        if vis_sim < visual_threshold:
            continue
        txt_sim = _cosine(
            text_embeddings[a.product_id],
            text_embeddings[b.product_id],
        )
        if txt_sim < text_threshold:
            continue
        pairs.append((a, b, "weak_sim", 1))

    return pairs


def generate_neg_easy(
    products: List[Any],
    max_pairs: int = 1000,
) -> List[LabeledPair]:
    """
    Genera negativos fáciles (is_match=0, source='neg_easy'):
      - Pares de productos de distinto product_type/categoría cruda.
      - supplier_id distintos.
    Muestrea hasta max_pairs para no inflar el dataset.
    """
    # Agrupar por product_type
    by_type: Dict[str, List[Any]] = {}
    for p in products:
        pt = (getattr(p, "product_type", None) or "unknown").strip().lower()
        if pt not in by_type:
            by_type[pt] = []
        by_type[pt].append(p)

    type_keys = list(by_type.keys())
    pairs: List[LabeledPair] = []

    # Pares cruzando tipos distintos
    for i in range(len(type_keys)):
        for j in range(i + 1, len(type_keys)):
            type_a = type_keys[i]
            type_b = type_keys[j]
            for a in by_type[type_a]:
                if len(pairs) >= max_pairs:
                    break
                for b in by_type[type_b]:
                    if len(pairs) >= max_pairs:
                        break
                    if a.supplier_id is None or b.supplier_id is None:
                        continue
                    if a.supplier_id == b.supplier_id:
                        continue
                    pairs.append((a, b, "neg_easy", 0))

    return pairs


def generate_neg_hard(
    products: List[Any],
    visual_embeddings: Dict[int, List[float]],
    visual_low: float = 0.5,
    visual_high: float = 0.75,
    max_pairs: int = 500,
) -> List[LabeledPair]:
    """
    Genera negativos duros (is_match=0, source='neg_hard'):
      - visual_centroid_cosine en [visual_low, visual_high]: similares visualmente
        pero distintos.
      - título normalizado distinto.
      - supplier_id distintos.
    Estos son los negativos más informativos para LightGBM.
    """
    import numpy as np

    def _cosine(v1, v2):
        a = np.asarray(v1, dtype=np.float32)
        b = np.asarray(v2, dtype=np.float32)
        return float(np.dot(a, b))

    # Solo productos con embedding visual
    candidates = [
        p for p in products
        if p.product_id in visual_embeddings
    ]

    pairs: List[LabeledPair] = []
    for a, b in combinations(candidates, 2):
        if len(pairs) >= max_pairs:
            break
        if a.supplier_id is None or b.supplier_id is None:
            continue
        if a.supplier_id == b.supplier_id:
            continue
        # Título normalizado debe ser distinto
        if normalize_title(a.title) == normalize_title(b.title):
            continue
        vis_sim = _cosine(
            visual_embeddings[a.product_id],
            visual_embeddings[b.product_id],
        )
        if visual_low <= vis_sim <= visual_high:
            pairs.append((a, b, "neg_hard", 0))

    return pairs


# ---------------------------------------------------------------------------
# Assembler principal
# ---------------------------------------------------------------------------

def assemble_dataset(
    products: List[Any],
    visual_embeddings: Dict[int, List[float]],
    text_embeddings: Dict[int, List[float]],
    category_ids: Dict[int, Set[int]],
    image_embeddings: Dict[int, List[List[float]]],
    max_pairs: int = 50_000,
) -> List[Dict[str, Any]]:
    """
    Ensambla el dataset completo del Decider.

    Parámetros:
        products          : lista de objetos Product (o dicts-like) ya cargados.
        visual_embeddings : dict product_id → vector centroide 1152-d (L2-norm).
        text_embeddings   : dict product_id → vector texto 384-d (L2-norm).
        category_ids      : dict product_id → set de category_ids.
        image_embeddings  : dict product_id → lista de vectores imagen 1152-d.
        max_pairs         : límite total de pares para el dataset.

    Retorna:
        Lista de dicts con 22 features + is_match + product_id_a + product_id_b
        + source + generated_at.

    Contrato de salida (27 columnas):
        22 features del contrato (ver docs/winner-v2/02-features-decider.md)
        + is_match (int 0/1)
        + product_id_a (int)
        + product_id_b (int)
        + source (str: title_exact | sku_ean | weak_sim | neg_easy | neg_hard)
        + generated_at (str ISO 8601 UTC)

    Filtros:
        - provider_same=1 se excluye del dataset (pares triviales).
        - Se respeta max_pairs: si la suma de estratos supera el límite,
          se trunca en proporción (positivos primero, luego negativos).
    """
    generated_at = datetime.now(timezone.utc).isoformat()

    # ------------------------------------------------------------------
    # 1. Generar positivos de todos los estratos
    # ------------------------------------------------------------------
    pos_title = generate_positive_pairs_title(products)
    pos_sku = generate_positive_pairs_sku(products)
    pos_weak = generate_weak_positives(
        products, visual_embeddings, text_embeddings,
        max_pairs=max_pairs // 4,
    )

    # ------------------------------------------------------------------
    # 2. Generar negativos
    # ------------------------------------------------------------------
    n_positives = len(pos_title) + len(pos_sku) + len(pos_weak)
    # Objetivo: ~50% positivos → necesitamos ~n_positives negativos
    # (o más si hay pocos positivos, para balancear decentemente)
    target_neg = max(n_positives, 50)

    neg_easy = generate_neg_easy(products, max_pairs=target_neg)
    neg_hard = generate_neg_hard(
        products, visual_embeddings,
        max_pairs=max(target_neg // 2, 25),
    )

    # ------------------------------------------------------------------
    # 3. Ensamblar todos los pares
    # ------------------------------------------------------------------
    all_pairs = pos_title + pos_sku + pos_weak + neg_easy + neg_hard

    # Truncar si excede max_pairs
    if len(all_pairs) > max_pairs:
        all_pairs = all_pairs[:max_pairs]

    # ------------------------------------------------------------------
    # 4. Computar features para cada par
    # ------------------------------------------------------------------
    rows: List[Dict[str, Any]] = []
    for a, b, source, is_match in all_pairs:
        pid_a = a.product_id
        pid_b = b.product_id

        feats = compute_features(
            a, b,
            visual_centroid_a=visual_embeddings.get(pid_a),
            visual_centroid_b=visual_embeddings.get(pid_b),
            img_embeddings_a=image_embeddings.get(pid_a, []),
            img_embeddings_b=image_embeddings.get(pid_b, []),
            text_embedding_a=text_embeddings.get(pid_a),
            text_embedding_b=text_embeddings.get(pid_b),
            category_ids_a=category_ids.get(pid_a, set()),
            category_ids_b=category_ids.get(pid_b, set()),
        )

        # Filtrar pares triviales (mismo proveedor)
        if feats.get("provider_same", 0) == 1:
            continue

        row = {
            **feats,
            "is_match": is_match,
            "product_id_a": pid_a,
            "product_id_b": pid_b,
            "source": source,
            "generated_at": generated_at,
        }
        rows.append(row)

    return rows
