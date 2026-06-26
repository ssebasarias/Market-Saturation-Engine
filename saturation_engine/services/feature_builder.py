"""
feature_builder.py — Decider Feature Builder (Fase 2, winner-v2)

Función principal:
    compute_features(product_a, product_b, **preloaded) -> dict

Devuelve EXACTAMENTE las 22 features del contrato definido en
docs/winner-v2/02-features-decider.md.

Filosofía de nulos (por feature):
- weight_ratio, dimensions_volume_ratio, dimensions_max_side_ratio:
    NaN cuando falta algún campo físico — el "faltante" es señal para
    LightGBM (producto no enriched vs producto sí enriched).
- price_ratio, variation_count_ratio: NaN cuando falta precio / la
    estructura de variaciones no tiene conteo comparable. Si ambos
    tienen 0 variaciones → 1.0 (mismo conteo = máxima similitud).
- bar_code_match, external_code_*: 0 cuando null (ausencia de código
    no es match; semánticamente equivale a "no sé, no afirmo que son
    iguales ni distintos"). Default del contrato: 0.
- Embeddings ausentes → 0.0 (default del contrato). Interpretación:
    no hay señal visual/textual, no sabemos si se parecen.

Nota de eficiencia para Fase 5 (clusterizer a escala):
    Esta función NO hace queries a BD. Todos los embeddings y sets de
    categorías se inyectan como parámetros por el caller.
    El clusterizer deberá:
      1. Pre-cargar en bulk todos los embeddings visuales (centroide e
         imagen individual) y de texto para el batch de productos del
         bucket (una sola query por tipo, dict product_id → vector).
      2. Pre-cargar los sets de category_ids (dict product_id → set).
      3. Llamar compute_features pasando los dicts pre-cargados para
         cada par candidato.
    Esto evita N+1 queries (una por par).
    Ejemplo de uso eficiente:
        # Preload
        visual = {e.product_id: e.embedding_visual
                  for e in ProductEmbedding.objects.filter(...)}
        img_vecs = defaultdict(list)
        for ie in ImageEmbedding.objects.filter(...):
            img_vecs[ie.product_id].append(ie.embedding_visual)
        text = {t.product_id: t.embedding_text
                for t in ProductTextEmbedding.objects.filter(...)}
        cats = defaultdict(set)
        for pc in ProductCategory.objects.filter(...):
            cats[pc.product_id].add(pc.category_id)
        # Por par
        feats = compute_features(
            pa, pb,
            visual_centroid_a=visual.get(pa.product_id),
            visual_centroid_b=visual.get(pb.product_id),
            img_embeddings_a=img_vecs.get(pa.product_id, []),
            img_embeddings_b=img_vecs.get(pb.product_id, []),
            text_embedding_a=text.get(pa.product_id),
            text_embedding_b=text.get(pb.product_id),
            category_ids_a=cats.get(pa.product_id, set()),
            category_ids_b=cats.get(pb.product_id, set()),
        )
"""
from __future__ import annotations

import math
import re
from difflib import SequenceMatcher
from typing import List, Optional, Set

import numpy as np

_NAN = float("nan")


# ---------------------------------------------------------------------------
# Utilidades internas
# ---------------------------------------------------------------------------

def _cosine(v1: List[float], v2: List[float]) -> float:
    """
    Coseno entre dos vectores ya L2-normalizados = dot product.
    Si alguno es None o vacío → devuelve 0.0 (default del contrato).
    """
    if not v1 or not v2:
        return 0.0
    a = np.asarray(v1, dtype=np.float32)
    b = np.asarray(v2, dtype=np.float32)
    # dot product (vectores ya normalizados en la pipeline)
    return float(np.dot(a, b))


def _ratio_min_max(x, y) -> float:
    """
    Ratio min/max de dos valores numéricos.
    - Si alguno es None → NaN (faltante es señal).
    - Si max == 0 (ambos cero) → 1.0 (mismo conteo: máxima similitud).
    """
    if x is None or y is None:
        return _NAN
    x, y = float(x), float(y)
    if x == 0.0 and y == 0.0:
        return 1.0
    if max(x, y) == 0.0:
        return 0.0
    return min(x, y) / max(x, y)


def _normalize_code(code: Optional[str]) -> Optional[str]:
    """Lowercase + quitar guiones y espacios."""
    if code is None:
        return None
    return re.sub(r"[-\s]", "", code.lower())


def _jaccard(set_a: set, set_b: set) -> float:
    """Jaccard entre dos sets. Si la unión es vacía → 0.0."""
    if not set_a and not set_b:
        return 0.0
    inter = len(set_a & set_b)
    union = len(set_a | set_b)
    return inter / union if union > 0 else 0.0


def _extract_variation_values(variations) -> set:
    """
    Extrae el conjunto de valores de variaciones.
    Soporta:
      - list de dicts con key "value"
      - list de strings
      - None / []
    Los valores se normalizan a lowercase strip.
    """
    if not variations:
        return set()
    result = set()
    for item in variations:
        if isinstance(item, dict):
            v = item.get("value") or item.get("name") or ""
            if v:
                result.add(str(v).strip().lower())
        elif isinstance(item, str) and item.strip():
            result.add(item.strip().lower())
    return result


def _extract_attributes(attributes) -> tuple[set, set]:
    """
    Extrae (set_of_keys, set_of_kv_pairs) de la lista attributes.
    Soporta:
      - list de dicts con "key"/"value"
      - list de dicts con "name"/"value"
      - None / []
    """
    if not attributes:
        return set(), set()
    keys = set()
    kv_pairs = set()
    for item in attributes:
        if not isinstance(item, dict):
            continue
        k = (item.get("key") or item.get("name") or "").strip().lower()
        v = str(item.get("value") or "").strip().lower()
        if k:
            keys.add(k)
            kv_pairs.add((k, v))
    return keys, kv_pairs


def _per_image_cosines(imgs_a: List[List[float]], imgs_b: List[List[float]]) -> List[float]:
    """
    Producto cartesiano de vectores imagen de A × B.
    Devuelve lista de todos los cosenos. Lista vacía si alguno no tiene imágenes.
    """
    if not imgs_a or not imgs_b:
        return []
    cosines = []
    for va in imgs_a:
        for vb in imgs_b:
            cosines.append(_cosine(va, vb))
    return cosines


# ---------------------------------------------------------------------------
# Función principal
# ---------------------------------------------------------------------------

def compute_features(
    product_a,
    product_b,
    *,
    # Embeddings pre-cargados por el caller (API eficiente para Fase 5)
    visual_centroid_a: Optional[List[float]] = None,
    visual_centroid_b: Optional[List[float]] = None,
    img_embeddings_a: Optional[List[List[float]]] = None,
    img_embeddings_b: Optional[List[List[float]]] = None,
    text_embedding_a: Optional[List[float]] = None,
    text_embedding_b: Optional[List[float]] = None,
    category_ids_a: Optional[Set[int]] = None,
    category_ids_b: Optional[Set[int]] = None,
) -> dict:
    """
    Computa el vector de las 22 features del Decider para el par (product_a, product_b).

    Parámetros posicionales:
        product_a, product_b: instancias de Product (o cualquier objeto con
            los campos del modelo: title, taxonomy_concept, taxonomy_industry,
            weight, length, width, height, bar_code, external_code,
            suggested_price, supplier_id, variations, attributes,
            shared_warehouses).

    Parámetros keyword (todos opcionales, se inyectan pre-cargados para escala):
        visual_centroid_a/b : vector 1152-d del ProductEmbedding (L2-norm)
        img_embeddings_a/b  : lista de vectores 1152-d del ImageEmbedding
        text_embedding_a/b  : vector 384-d del ProductTextEmbedding (L2-norm)
        category_ids_a/b    : set de category_id del ProductCategory pivot
        Si no se pasan → defaults del contrato (0.0 para embeddings, set()
        para categorías).

    Retorna:
        dict con exactamente 22 keys (contrato 02-features-decider.md).
    """
    # Defaults seguros
    if img_embeddings_a is None:
        img_embeddings_a = []
    if img_embeddings_b is None:
        img_embeddings_b = []
    if category_ids_a is None:
        category_ids_a = set()
    if category_ids_b is None:
        category_ids_b = set()

    # ------------------------------------------------------------------
    # 1-4. Features visuales
    # ------------------------------------------------------------------
    visual_centroid_cosine = _cosine(visual_centroid_a, visual_centroid_b)

    img_cosines = _per_image_cosines(img_embeddings_a, img_embeddings_b)
    if img_cosines:
        visual_max_per_image_cosine = max(img_cosines)
        visual_min_per_image_cosine = min(img_cosines)
        visual_avg_per_image_cosine = sum(img_cosines) / len(img_cosines)
    else:
        # Default del contrato: 0.0 cuando falta embedding de imagen
        visual_max_per_image_cosine = 0.0
        visual_min_per_image_cosine = 0.0
        visual_avg_per_image_cosine = 0.0

    # ------------------------------------------------------------------
    # 5. Texto embedding
    # ------------------------------------------------------------------
    text_embedding_cosine = _cosine(text_embedding_a, text_embedding_b)

    # ------------------------------------------------------------------
    # 6. Título lexical (SequenceMatcher)
    # ------------------------------------------------------------------
    title_a = (product_a.title or "").lower().strip()
    title_b = (product_b.title or "").lower().strip()
    title_lexical_similarity = SequenceMatcher(None, title_a, title_b).ratio()

    # ------------------------------------------------------------------
    # 7. weight_ratio — NaN si alguno es null (faltante es señal)
    # ------------------------------------------------------------------
    weight_ratio = _ratio_min_max(product_a.weight, product_b.weight)

    # ------------------------------------------------------------------
    # 8-9. Dimensiones físicas — NaN si falta algún lado
    # ------------------------------------------------------------------
    la, wa, ha = product_a.length, product_a.width, product_a.height
    lb, wb, hb = product_b.length, product_b.width, product_b.height

    if any(v is None for v in [la, wa, ha, lb, wb, hb]):
        # Candidato a NaN: la ausencia de dimensiones enriquecidas es
        # una señal fuerte (productos no enriched por el detail endpoint).
        dimensions_volume_ratio = _NAN
        dimensions_max_side_ratio = _NAN
    else:
        la, wa, ha = float(la), float(wa), float(ha)
        lb, wb, hb = float(lb), float(wb), float(hb)
        vol_a = la * wa * ha
        vol_b = lb * wb * hb
        dimensions_volume_ratio = _ratio_min_max(vol_a, vol_b)

        max_side_a = max(la, wa, ha)
        max_side_b = max(lb, wb, hb)
        dimensions_max_side_ratio = _ratio_min_max(max_side_a, max_side_b)

    # ------------------------------------------------------------------
    # 10-11. Taxonomía
    # ------------------------------------------------------------------
    tc_a = product_a.taxonomy_concept
    tc_b = product_b.taxonomy_concept
    same_taxonomy_concept = int(
        tc_a is not None and tc_b is not None and tc_a == tc_b
    )

    ti_a = product_a.taxonomy_industry
    ti_b = product_b.taxonomy_industry
    same_taxonomy_industry = int(
        ti_a is not None and ti_b is not None and ti_a == ti_b
    )

    # ------------------------------------------------------------------
    # 12. Jaccard de categorías
    # ------------------------------------------------------------------
    category_overlap_jaccard = _jaccard(set(category_ids_a), set(category_ids_b))

    # ------------------------------------------------------------------
    # 13-14. Atributos
    # ------------------------------------------------------------------
    keys_a, kv_a = _extract_attributes(product_a.attributes)
    keys_b, kv_b = _extract_attributes(product_b.attributes)

    attribute_keys_overlap = len(keys_a & keys_b)
    attribute_values_jaccard = _jaccard(kv_a, kv_b)

    # ------------------------------------------------------------------
    # 15. bar_code_match — 0 si alguno es null (default del contrato)
    # ------------------------------------------------------------------
    bc_a = product_a.bar_code
    bc_b = product_b.bar_code
    bar_code_match = int(
        bc_a is not None and bc_b is not None
        and str(bc_a).strip() != "" and str(bc_b).strip() != ""
        and bc_a == bc_b
    )

    # ------------------------------------------------------------------
    # 16-17. external_code
    # ------------------------------------------------------------------
    ec_a = product_a.external_code
    ec_b = product_b.external_code

    if ec_a is None or ec_b is None:
        external_code_exact_match = 0
        external_code_normalized_match = 0
    else:
        external_code_exact_match = int(ec_a == ec_b)
        norm_a = _normalize_code(ec_a)
        norm_b = _normalize_code(ec_b)
        external_code_normalized_match = int(norm_a == norm_b)

    # ------------------------------------------------------------------
    # 18. price_ratio — NaN si alguno es null
    # ------------------------------------------------------------------
    price_ratio = _ratio_min_max(product_a.suggested_price, product_b.suggested_price)

    # ------------------------------------------------------------------
    # 19. provider_same
    # ------------------------------------------------------------------
    sid_a = product_a.supplier_id
    sid_b = product_b.supplier_id
    provider_same = int(
        sid_a is not None and sid_b is not None and sid_a == sid_b
    )

    # ------------------------------------------------------------------
    # 20. n_shared_warehouses
    # ------------------------------------------------------------------
    sw_a = product_a.shared_warehouses or []
    sw_b = product_b.shared_warehouses or []
    # shared_warehouses puede ser lista de IDs enteros o lista de dicts
    def _to_id_set(whs):
        result = set()
        for w in whs:
            if isinstance(w, dict):
                wid = w.get("id") or w.get("warehouse_id")
                if wid is not None:
                    result.add(wid)
            elif w is not None:
                result.add(w)
        return result

    n_shared_warehouses = len(_to_id_set(sw_a) & _to_id_set(sw_b))

    # ------------------------------------------------------------------
    # 21. variation_count_ratio — NaN si alguno es None; 1.0 si ambos=0
    # ------------------------------------------------------------------
    vars_a = product_a.variations
    vars_b = product_b.variations
    if vars_a is None or vars_b is None:
        # Candidato a NaN: ausencia de campo variations (no enriched)
        variation_count_ratio = _NAN
    else:
        cnt_a = len(vars_a)
        cnt_b = len(vars_b)
        variation_count_ratio = _ratio_min_max(cnt_a, cnt_b)

    # ------------------------------------------------------------------
    # 22. variation_value_overlap (Jaccard sobre valores)
    # ------------------------------------------------------------------
    vals_a = _extract_variation_values(vars_a)
    vals_b = _extract_variation_values(vars_b)
    variation_value_overlap = _jaccard(vals_a, vals_b)

    # ------------------------------------------------------------------
    # Retorno con las 22 keys exactas del contrato
    # ------------------------------------------------------------------
    return {
        # Visuales (1-4)
        "visual_centroid_cosine":        visual_centroid_cosine,
        "visual_max_per_image_cosine":   visual_max_per_image_cosine,
        "visual_min_per_image_cosine":   visual_min_per_image_cosine,
        "visual_avg_per_image_cosine":   visual_avg_per_image_cosine,
        # Texto (5-6)
        "text_embedding_cosine":         text_embedding_cosine,
        "title_lexical_similarity":      title_lexical_similarity,
        # Físicas (7-9)
        "weight_ratio":                  weight_ratio,
        "dimensions_volume_ratio":       dimensions_volume_ratio,
        "dimensions_max_side_ratio":     dimensions_max_side_ratio,
        # Taxonomía (10-11)
        "same_taxonomy_concept":         same_taxonomy_concept,
        "same_taxonomy_industry":        same_taxonomy_industry,
        # Categorías (12)
        "category_overlap_jaccard":      category_overlap_jaccard,
        # Atributos (13-14)
        "attribute_keys_overlap":        attribute_keys_overlap,
        "attribute_values_jaccard":      attribute_values_jaccard,
        # Códigos (15-17)
        "bar_code_match":                bar_code_match,
        "external_code_exact_match":     external_code_exact_match,
        "external_code_normalized_match": external_code_normalized_match,
        # Precio (18)
        "price_ratio":                   price_ratio,
        # Proveedor (19)
        "provider_same":                 provider_same,
        # Logística (20)
        "n_shared_warehouses":           n_shared_warehouses,
        # Variaciones (21-22)
        "variation_count_ratio":         variation_count_ratio,
        "variation_value_overlap":       variation_value_overlap,
    }
