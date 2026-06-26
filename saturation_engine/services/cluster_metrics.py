"""
cluster_metrics.py — Métricas de calidad de clustering a nivel cluster.

Funciones puras (sin Django, sin BD). Dependencias: numpy.
scipy y sklearn son opcionales (fallback manual si no están disponibles).

Métricas implementadas:
  - B-cubed (Bagga & Baldwin, 1998): mide precision/recall a nivel item.
  - CEAFE (Luo, 2005): asignación óptima 1-a-1 entre clusters gold y pred.
  - Pairwise F1: sobre el conjunto de pares intra-cluster.
  - Precision@Recall: P máxima alcanzable con recall >= target.

Todas devuelven (precision, recall, f1) como floats en [0.0, 1.0].
Input vacío → (0.0, 0.0, 0.0).
"""
from __future__ import annotations

import math
from collections import defaultdict
from typing import Dict, List, Set, Tuple

import numpy as np

# ---------------------------------------------------------------------------
# Helpers internos
# ---------------------------------------------------------------------------

def _harmonic_mean(a: float, b: float) -> float:
    """Media armónica de dos valores. Si ambos son 0 devuelve 0.0."""
    if a + b == 0.0:
        return 0.0
    return 2.0 * a * b / (a + b)


def _invert_clustering(mapping: Dict) -> Dict:
    """
    Dado {item_id: cluster_label} devuelve {cluster_label: set_of_item_ids}.
    """
    result: Dict = defaultdict(set)
    for item, label in mapping.items():
        result[label].add(item)
    return dict(result)


# ---------------------------------------------------------------------------
# Algoritmo húngaro (linear_sum_assignment) en numpy puro
# Usado por ceafe_f1 cuando scipy no está instalado.
# ---------------------------------------------------------------------------

def _linear_sum_assignment_max(cost_matrix: np.ndarray) -> Tuple[List[int], List[int]]:
    """
    Maximización: devuelve (row_ind, col_ind) de la asignación óptima 1-a-1
    que maximiza la suma de cost_matrix[row_ind[i], col_ind[i]].

    Implementación: convierte a problema de minimización negando la matriz,
    y usa el algoritmo húngaro en Python puro (sin scipy).

    Complejidad: O(n^3) — adecuado para matrices de cientos de clusters.
    """
    # Intentar usar scipy primero (mucho más rápido para matrices grandes)
    try:
        from scipy.optimize import linear_sum_assignment
        r, c = linear_sum_assignment(-cost_matrix)
        return list(r), list(c)
    except ImportError:
        pass

    # Fallback: algoritmo húngaro puro
    n_rows, n_cols = cost_matrix.shape
    # Extendemos a cuadrada para el algoritmo estándar
    n = max(n_rows, n_cols)
    # Negamos para convertir en minimización
    C = np.zeros((n, n), dtype=float)
    C[:n_rows, :n_cols] = -cost_matrix

    # --- Algoritmo húngaro (método de Kuhn-Munkres) ---
    # Basado en la implementación estándar O(n^3):
    # https://en.wikipedia.org/wiki/Hungarian_algorithm

    # Step 1: restar el mínimo de cada fila
    C -= C.min(axis=1, keepdims=True)
    # Step 2: restar el mínimo de cada columna
    C -= C.min(axis=0, keepdims=True)

    # Matrices de estado
    starred = np.zeros((n, n), dtype=bool)   # zeros cubiertos (asignados)
    primed  = np.zeros((n, n), dtype=bool)
    row_cover = np.zeros(n, dtype=bool)
    col_cover = np.zeros(n, dtype=bool)

    # Marcar ceros independientes
    for r in range(n):
        for c in range(n):
            if C[r, c] == 0 and not row_cover[r] and not col_cover[c]:
                starred[r, c] = True
                row_cover[r] = True
                col_cover[c] = True

    row_cover[:] = False
    col_cover[:] = False

    def _cover_columns():
        col_cover[:] = False
        for c in range(n):
            if starred[:, c].any():
                col_cover[c] = True
        return int(col_cover.sum())

    def _find_uncovered_zero():
        for r in range(n):
            if row_cover[r]:
                continue
            for c in range(n):
                if not col_cover[c] and C[r, c] == 0:
                    return r, c
        return -1, -1

    def _find_star_in_row(r):
        for c in range(n):
            if starred[r, c]:
                return c
        return -1

    def _find_star_in_col(c):
        for r in range(n):
            if starred[r, c]:
                return r
        return -1

    def _find_prime_in_row(r):
        for c in range(n):
            if primed[r, c]:
                return c
        return -1

    def _augment_path(path):
        for r, c in path:
            starred[r, c] = not starred[r, c]

    def _erase_primes_and_covers():
        primed[:] = False
        row_cover[:] = False
        col_cover[:] = False

    def _step_value():
        vals = C[~row_cover][:, ~col_cover]
        return vals.min() if vals.size > 0 else 0.0

    # Loop principal
    max_iter = n * n * 10
    for _ in range(max_iter):
        k = _cover_columns()
        if k >= n:
            break

        while True:
            r, c = _find_uncovered_zero()
            if r == -1:
                # Ajustar matriz
                val = _step_value()
                C[row_cover] += val
                C[:, ~col_cover] -= val
                continue

            primed[r, c] = True
            sc = _find_star_in_row(r)
            if sc == -1:
                # Construir camino aumentante
                path = [(r, c)]
                while True:
                    sr = _find_star_in_col(path[-1][1])
                    if sr == -1:
                        break
                    path.append((sr, path[-1][1]))
                    pc = _find_prime_in_row(sr)
                    path.append((sr, pc))
                _augment_path(path)
                _erase_primes_and_covers()
                break
            else:
                row_cover[r] = True
                col_cover[sc] = False

    # Extraer asignación
    row_ind = []
    col_ind = []
    for r in range(n_rows):
        for c in range(n_cols):
            if starred[r, c]:
                row_ind.append(r)
                col_ind.append(c)
                break

    return row_ind, col_ind


# ---------------------------------------------------------------------------
# 1. B-cubed F1
# ---------------------------------------------------------------------------

def b_cubed_f1(
    gold: Dict,
    pred: Dict,
) -> Tuple[float, float, float]:
    """
    B-cubed Precision, Recall y F1 (Bagga & Baldwin, 1998).

    Referencia: Bagga, A., & Baldwin, B. (1998). Algorithms for scoring
    coreference chains. In Proceedings of the LREC 1998 workshop on
    linguistics coreference (pp. 563–566).

    Para cada item i:
      G(i) = conjunto de items con el mismo gold-cluster que i (incluye i)
      P(i) = conjunto de items con el mismo pred-cluster que i (incluye i)
      Precision_i = |G(i) ∩ P(i)| / |P(i)|
      Recall_i    = |G(i) ∩ P(i)| / |G(i)|

    Precision global = promedio de Precision_i sobre todos los items.
    Recall global    = promedio de Recall_i    sobre todos los items.
    F1 = media armónica de Precision y Recall.

    Args:
        gold: {item_id: cluster_label} — asignación de referencia.
        pred: {item_id: cluster_label} — asignación predicha.
              Debe contener exactamente los mismos item_ids que gold.

    Returns:
        (precision, recall, f1) — floats en [0.0, 1.0].
        Set vacío → (0.0, 0.0, 0.0).
    """
    if not gold:
        return 0.0, 0.0, 0.0

    # Agrupar items por cluster
    gold_clusters = _invert_clustering(gold)  # {label: set_of_items}
    pred_clusters = _invert_clustering(pred)

    # Índice inverso: item → set de items con su mismo cluster
    gold_group: Dict = {item: gold_clusters[label] for item, label in gold.items()}
    pred_group: Dict = {item: pred_clusters[label] for item, label in pred.items()}

    prec_sum = 0.0
    rec_sum = 0.0
    n = len(gold)

    for item in gold:
        g_set = gold_group[item]
        p_set = pred_group[item]
        inter = len(g_set & p_set)
        prec_sum += inter / len(p_set)
        rec_sum  += inter / len(g_set)

    precision = prec_sum / n
    recall    = rec_sum  / n
    f1        = _harmonic_mean(precision, recall)
    return precision, recall, f1


# ---------------------------------------------------------------------------
# 2. CEAFE F1
# ---------------------------------------------------------------------------

def ceafe_f1(
    gold: Dict,
    pred: Dict,
) -> Tuple[float, float, float]:
    """
    CEAFE Precision, Recall y F1 (Luo, 2005).

    Referencia: Luo, X. (2005). On coreference resolution performance metrics.
    In Proceedings of HLT/EMNLP 2005 (pp. 25–32).

    Asignación óptima 1-a-1 entre clusters gold y pred usando el algoritmo
    húngaro (maximización).

    Similaridad entre cluster gold g y pred p:
        φ(g, p) = 2 · |g ∩ p| / (|g| + |p|)

    Sea Φ = Σ φ sobre los pares asignados óptimamente.
        Precision = Φ / num_pred_clusters
        Recall    = Φ / num_gold_clusters
        F1        = media armónica de P y R.

    Args:
        gold: {item_id: cluster_label}
        pred: {item_id: cluster_label}

    Returns:
        (precision, recall, f1) — floats en [0.0, 1.0].
        Set vacío → (0.0, 0.0, 0.0).
    """
    if not gold:
        return 0.0, 0.0, 0.0

    gold_clusters = _invert_clustering(gold)
    pred_clusters = _invert_clustering(pred)

    gold_sets = list(gold_clusters.values())  # list of sets
    pred_sets = list(pred_clusters.values())

    n_gold = len(gold_sets)
    n_pred = len(pred_sets)

    # Construir matriz de similitud φ(g, p)
    sim = np.zeros((n_gold, n_pred), dtype=float)
    for i, g in enumerate(gold_sets):
        for j, p in enumerate(pred_sets):
            inter = len(g & p)
            if inter > 0:
                sim[i, j] = 2.0 * inter / (len(g) + len(p))

    # Asignación óptima que maximiza Σφ
    row_ind, col_ind = _linear_sum_assignment_max(sim)

    phi = sum(sim[r, c] for r, c in zip(row_ind, col_ind))

    precision = phi / n_pred
    recall    = phi / n_gold
    f1        = _harmonic_mean(precision, recall)
    return precision, recall, f1


# ---------------------------------------------------------------------------
# 3. Pairwise F1 + helper pairs_from_clustering
# ---------------------------------------------------------------------------

def pairs_from_clustering(clusters: Dict) -> Set[Tuple]:
    """
    Dado {item_id: cluster_label}, devuelve el conjunto de pares intra-cluster
    normalizados (a < b).

    Un par (a, b) está en el resultado si y solo si:
      - clusters[a] == clusters[b]
      - a != b
      - el par se almacena como (min(a,b), max(a,b))

    Args:
        clusters: {item_id: cluster_label}

    Returns:
        set de tuplas (a, b) con a < b.
    """
    by_cluster = _invert_clustering(clusters)
    result: Set[Tuple] = set()
    for members in by_cluster.values():
        members_list = sorted(members)
        for i in range(len(members_list)):
            for j in range(i + 1, len(members_list)):
                result.add((members_list[i], members_list[j]))
    return result


def pairwise_f1(
    gold_pairs: Set[Tuple],
    pred_pairs: Set[Tuple],
) -> Tuple[float, float, float]:
    """
    Pairwise Precision, Recall y F1 sobre conjuntos de pares intra-cluster.

    Cada set contiene tuplas (a, b) normalizadas con a < b.
        Precision = |gold ∩ pred| / |pred|   (0.0 si |pred|=0)
        Recall    = |gold ∩ pred| / |gold|   (0.0 si |gold|=0)
        F1        = media armónica de P y R.

    Args:
        gold_pairs: set de (a, b) gold.
        pred_pairs: set de (a, b) predichos.

    Returns:
        (precision, recall, f1) — floats en [0.0, 1.0].
        Algún set vacío → el denominador correspondiente es 0 → 0.0.
    """
    intersection = len(gold_pairs & pred_pairs)
    precision = intersection / len(pred_pairs) if pred_pairs else 0.0
    recall    = intersection / len(gold_pairs) if gold_pairs else 0.0
    f1        = _harmonic_mean(precision, recall)
    return precision, recall, f1


# ---------------------------------------------------------------------------
# 4. Precision@Recall
# ---------------------------------------------------------------------------

def precision_at_recall(
    y_true: List[int],
    y_score: List[float],
    target_recall: float = 0.95,
) -> float:
    """
    Precision máxima alcanzable con recall >= target_recall.

    Recorre la curva precision-recall barriendo umbrales descendentes.
    Devuelve la mayor precision entre todos los puntos donde recall >= target_recall.
    Si ningún umbral logra ese recall, devuelve 0.0.

    Intenta usar sklearn.metrics.precision_recall_curve si está disponible;
    de lo contrario usa implementación manual ordenando por score descendente.

    Args:
        y_true:        lista de etiquetas binarias {0, 1}.
        y_score:       lista de scores en [0, 1] (mismo orden que y_true).
        target_recall: umbral de recall mínimo deseado (default 0.95).

    Returns:
        float en [0.0, 1.0].
        Lista vacía o sin positivos → 0.0.
    """
    if not y_true or not y_score:
        return 0.0

    n_pos = sum(y_true)
    if n_pos == 0:
        return 0.0

    # Intentar sklearn
    try:
        from sklearn.metrics import precision_recall_curve as _prc
        precisions, recalls, _ = _prc(y_true, y_score)
        best = 0.0
        for p, r in zip(precisions, recalls):
            if r >= target_recall:
                best = max(best, p)
        return best
    except ImportError:
        pass

    # Fallback manual: ordenar por score descendente y barrer umbrales
    paired = sorted(zip(y_score, y_true), key=lambda x: -x[0])

    best_precision = 0.0
    tp = 0
    fp = 0

    for i, (score, label) in enumerate(paired):
        if label == 1:
            tp += 1
        else:
            fp += 1

        recall = tp / n_pos
        precision = tp / (tp + fp) if (tp + fp) > 0 else 0.0

        if recall >= target_recall:
            best_precision = max(best_precision, precision)

    return best_precision
