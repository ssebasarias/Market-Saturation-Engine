"""
eval_runner.py — Eval Runner del clusterizer (Sprint 0, winner-v2).

Corre el pipeline de clustering (blocking -> Decider -> connected components)
sobre el split anotado de un eval set y computa metricas HONESTAS a nivel
cluster, sin escribir clusters a produccion.

Funcion principal:
    run_eval(decider_version_id=None, split='test', *, persist=True) -> dict

Reusa (NO reimplementa):
  - services/cluster_metrics : b_cubed_f1, ceafe_f1, pairwise_f1,
                               pairs_from_clustering, precision_at_recall.
  - workers/clusterizer.HybridClusterizer(use_decider=True) : blocking +
    predictor + builder, y su _preload(product_ids) para bulk-cargar embeddings.
  - services/feature_builder.compute_features : las 22 features.
  - services/decider_predictor.DeciderPredictor : load_active / load_from_file.
  - workers/clusterizer_components.ClusterBuilder.build_clusters : componentes
    conexas (solo size>=2; nodos aislados NO aparecen).

Metricas (todas sobre el MISMO conjunto de productos del split):
  - b_cubed_f1, ceafe_f1            : coreference a nivel cluster.
  - pair_f1                          : pairwise sobre pares intra-cluster.
  - precision_at_recall_95          : P maxima con recall >= 0.95 (pairwise).
  - coverage, gray_zone_rate        : ver docstring de run_eval.

Diseno testeable: run_eval acepta inyeccion opcional de `predictor` y
`blocking` / `builder` (default None -> cargan los reales). Los tests inyectan
fakes para validar la LOGICA de agregacion sin BD de embeddings ni GPU.

Manejo gracioso: si no hay Decider activo (RuntimeError de load_active) y no se
inyecta predictor -> devuelve un dict con "error" y NO crashea el command.
"""
from __future__ import annotations

import logging
from collections import defaultdict
from typing import Dict, List, Optional, Set, Tuple

logger = logging.getLogger("winner_products.eval_runner")

# Defaults del plan; el caller los puede leer del entorno con _match_threshold.
from saturation_engine.workers.clusterizer import (
    _match_threshold,
    _no_match_threshold,
)
from saturation_engine.services.cluster_metrics import (
    b_cubed_f1,
    ceafe_f1,
    pairwise_f1,
    pairs_from_clustering,
    precision_at_recall,
)


# ---------------------------------------------------------------------------
# Helpers de carga de predictor / clusterizer (con inyeccion para tests)
# ---------------------------------------------------------------------------

def _load_predictor(decider_version_id: Optional[int]):
    """
    Carga el DeciderPredictor.

      - Si `decider_version_id` es None -> DeciderPredictor.load_active()
        (la fila is_active=True del registry).
      - Si se pasa un id -> carga ESA version por file_path del registry, vía
        DeciderPredictor.load_from_file (no existe load por id en el predictor;
        se resuelve aqui sin tocar el predictor).

    Devuelve (predictor, version_id_resuelto). Lanza RuntimeError si no hay
    artefacto utilizable (lo captura run_eval para responder con error gracioso).
    """
    from saturation_engine.services.decider_predictor import DeciderPredictor
    from saturation_engine.models import DeciderModelVersion

    if decider_version_id is None:
        predictor = DeciderPredictor.load_active()
        return predictor, getattr(predictor, "version_id", None)

    row = DeciderModelVersion.objects.filter(version_id=decider_version_id).first()
    if row is None:
        raise RuntimeError(
            f"DeciderModelVersion#{decider_version_id} no existe en el registry."
        )
    if not row.file_path:
        raise RuntimeError(
            f"DeciderModelVersion#{decider_version_id} no tiene file_path; "
            f"no se puede cargar el artefacto."
        )
    predictor = DeciderPredictor.load_from_file(row.file_path)
    predictor.version_id = row.version_id
    return predictor, row.version_id


# ---------------------------------------------------------------------------
# Particion GOLD: pares MATCH -> componentes -> {pid: gold_label}
# ---------------------------------------------------------------------------

def _build_gold_partition(
    split_pids: Set[int],
    match_pairs: List[Tuple[int, int]],
    builder,
) -> Dict[int, str]:
    """
    Construye la particion gold como {product_id: cluster_label}.

      - Los pares MATCH alimentan ClusterBuilder.build_clusters -> componentes
        conexas (size>=2). Cada componente recibe una etiqueta unica.
      - Los productos del split que NO caen en ningun componente MATCH son
        singletons: cada uno con su propia etiqueta unica.

    El resultado cubre EXACTAMENTE `split_pids` (ni mas, ni menos), lo que
    garantiza que gold y pred comparten dominio para b_cubed/ceafe.
    """
    components = builder.build_clusters(match_pairs)
    gold: Dict[int, str] = {}
    for i, comp in enumerate(components):
        label = f"g{i}"
        for pid in comp:
            if pid in split_pids:  # defensivo: el grafo solo deberia tener split pids
                gold[pid] = label

    # Singletons para todo pid del split que no quedo agrupado.
    next_singleton = 0
    for pid in split_pids:
        if pid not in gold:
            gold[pid] = f"gs{next_singleton}"
            next_singleton += 1
    return gold


# ---------------------------------------------------------------------------
# Particion PRED: blocking -> features -> proba -> componentes -> {pid: label}
# ---------------------------------------------------------------------------

def _build_pred_partition(
    split_pids: Set[int],
    products: Dict[int, object],
    preloaded: tuple,
    predictor,
    blocking,
    builder,
    match_threshold: float,
) -> Tuple[Dict[int, str], List[Tuple[int, int]], int]:
    """
    Construye la particion PRED del pipeline real, restringida al split.

    Para cada producto del split:
      1. blocking.get_candidates(target, visual_vec=, text_vec=) y se INTERSECTA
         con split_pids (solo evaluamos pares dentro del split).
      2. compute_features(a, b) con embeddings pre-cargados.
      3. predictor.predict_proba(feats); proba >= match_threshold -> par MATCH.
    Los pares MATCH alimentan builder.build_clusters -> componentes. Los pids
    sin agrupar quedan como singletons.

    Devuelve (pred_dict, pred_match_pairs, n_pairs_evaluados). pred_dict cubre
    EXACTAMENTE split_pids.
    """
    from saturation_engine.services.feature_builder import compute_features

    _products, visual, img_vecs, text, cats = preloaded

    pred_match_pairs: List[Tuple[int, int]] = []
    seen_pairs: Set[Tuple[int, int]] = set()
    n_pairs = 0

    for tpid in split_pids:
        target = products.get(tpid)
        if target is None:
            continue
        cands = blocking.get_candidates(
            target,
            visual_vec=visual.get(tpid),
            text_vec=text.get(tpid),
        )
        # Solo pares dentro del split (eval cerrado sobre el set anotado).
        cands = {c for c in cands if c in split_pids and c != tpid}

        for cpid in cands:
            pair_key = (min(tpid, cpid), max(tpid, cpid))
            if pair_key in seen_pairs:
                continue
            seen_pairs.add(pair_key)

            pb = products.get(cpid)
            if pb is None:
                continue

            feats = compute_features(
                target, pb,
                visual_centroid_a=visual.get(tpid),
                visual_centroid_b=visual.get(cpid),
                img_embeddings_a=img_vecs.get(tpid, []),
                img_embeddings_b=img_vecs.get(cpid, []),
                text_embedding_a=text.get(tpid),
                text_embedding_b=text.get(cpid),
                category_ids_a=cats.get(tpid, set()),
                category_ids_b=cats.get(cpid, set()),
            )
            proba = predictor.predict_proba(feats)
            n_pairs += 1
            if proba >= match_threshold:
                pred_match_pairs.append(pair_key)

    components = builder.build_clusters(pred_match_pairs)
    pred: Dict[int, str] = {}
    clustered: Set[int] = set()
    for i, comp in enumerate(components):
        label = f"p{i}"
        for pid in comp:
            if pid in split_pids:
                pred[pid] = label
                clustered.add(pid)

    next_singleton = 0
    for pid in split_pids:
        if pid not in pred:
            pred[pid] = f"ps{next_singleton}"
            next_singleton += 1

    return pred, pred_match_pairs, n_pairs


# ---------------------------------------------------------------------------
# Metricas pairwise directas (sin blocking)
# ---------------------------------------------------------------------------

def _pairwise_direct_scores(
    labeled_pairs: List[Tuple[int, int, str]],
    products: Dict[int, object],
    preloaded: tuple,
    predictor,
    match_threshold: float,
    no_match_threshold: float,
) -> dict:
    """
    Evalua cada par etiquetado MATCH/NO_MATCH del split con predict_proba
    DIRECTO (sin blocking). AMBIGUOUS se excluye.

    Devuelve dict con:
      y_true, y_score      : listas alineadas (1 si MATCH, 0 si NO_MATCH).
      gold_pairs           : set de (a,b) normalizados con label MATCH.
      pred_pairs           : set de (a,b) con proba >= match_threshold.
      n_gray               : cuantas probas cayeron en [no_match, match].
      n_eval               : total de pares evaluados (no AMBIGUOUS).
    """
    from saturation_engine.services.feature_builder import compute_features

    _products, visual, img_vecs, text, cats = preloaded

    y_true: List[int] = []
    y_score: List[float] = []
    gold_pairs: Set[Tuple[int, int]] = set()
    pred_pairs: Set[Tuple[int, int]] = set()
    n_gray = 0

    for a, b, label in labeled_pairs:
        if label == "AMBIGUOUS":
            continue
        pa = products.get(a)
        pb = products.get(b)
        if pa is None or pb is None:
            continue

        feats = compute_features(
            pa, pb,
            visual_centroid_a=visual.get(a),
            visual_centroid_b=visual.get(b),
            img_embeddings_a=img_vecs.get(a, []),
            img_embeddings_b=img_vecs.get(b, []),
            text_embedding_a=text.get(a),
            text_embedding_b=text.get(b),
            category_ids_a=cats.get(a, set()),
            category_ids_b=cats.get(b, set()),
        )
        proba = predictor.predict_proba(feats)
        is_match = 1 if label == "MATCH" else 0
        y_true.append(is_match)
        y_score.append(proba)

        key = (min(a, b), max(a, b))
        if is_match:
            gold_pairs.add(key)
        if proba >= match_threshold:
            pred_pairs.add(key)
        if no_match_threshold <= proba <= match_threshold:
            n_gray += 1

    return {
        "y_true": y_true,
        "y_score": y_score,
        "gold_pairs": gold_pairs,
        "pred_pairs": pred_pairs,
        "n_gray": n_gray,
        "n_eval": len(y_true),
    }


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

def run_eval(
    decider_version_id: Optional[int] = None,
    split: str = "test",
    *,
    persist: bool = True,
    predictor=None,
    blocking=None,
    builder=None,
    match_threshold: Optional[float] = None,
    no_match_threshold: Optional[float] = None,
) -> dict:
    """
    Corre el eval del clusterizer sobre el split anotado y computa metricas.

    Pasos:
      1. Carga pares del split con label != NULL. Si vacio -> metricas en 0 y
         (si persist) graba un EvalReport con notas "empty split".
      2. Conjunto de productos del split = union de pid_a/pid_b.
      3. Particion GOLD: pares MATCH -> componentes -> {pid: gold_label}; el
         resto, singletons. AMBIGUOUS se excluye de gold y de pair-metrics.
      4. Particion PRED (in-memory, SIN escribir a unique_product_clusters ni
         product_cluster_membership): blocking restringido al split -> features
         -> predict_proba -> componentes.
      5. Metricas:
           - b_cubed_f1, ceafe_f1 sobre el MISMO conjunto de pids.
           - pairwise: predict_proba directo (sin blocking) por par etiquetado;
             precision_at_recall(y_true, y_score, 0.95); pair_f1 via pairwise_f1
             (pred_pairs = proba>=MATCH, gold_pairs = MATCH).
           - coverage / gray_zone_rate (definiciones abajo).
      6. Si persist -> graba WinnerProductsEvalReport.

    Definiciones exactas:
      coverage       = fraccion de productos del split que el pipeline pudo
                       agrupar, i.e. que terminaron en un cluster PRED de
                       tamano >= 2. Un producto en singleton NO cuenta como
                       cubierto. coverage = |pids en cluster PRED size>=2| /
                       |pids del split|.
      gray_zone_rate = fraccion de las probas de los pares EVALUADOS pairwise
                       (MATCH/NO_MATCH, sin AMBIGUOUS) que cayeron en
                       [no_match_threshold, match_threshold] (ambos inclusive).

    Inyeccion para tests: `predictor`, `blocking`, `builder` (default None ->
    cargan los reales). `match_threshold` / `no_match_threshold` default None ->
    se leen del entorno (defaults 0.85 / 0.30).

    Devuelve un dict con todas las metricas. Si no hay Decider utilizable y no
    se inyecta predictor -> dict con clave "error" (no crashea).
    """
    from saturation_engine.models.eval import (
        WinnerProductsEvalPair,
        WinnerProductsEvalReport,
    )
    from saturation_engine.models import Product, DeciderModelVersion

    mt = _match_threshold() if match_threshold is None else float(match_threshold)
    nmt = _no_match_threshold() if no_match_threshold is None else float(no_match_threshold)

    # ------------------------------------------------------------------
    # 1. Cargar pares del split anotados.
    # ------------------------------------------------------------------
    pair_qs = list(
        WinnerProductsEvalPair.objects
        .filter(split=split)
        .exclude(label__isnull=True)
        .values_list("pid_a_id", "pid_b_id", "label")
    )

    if not pair_qs:
        result = _empty_result(split, decider_version_id, mt, nmt)
        if persist:
            self_version = decider_version_id
            _persist_report(result, split, self_version, notes="empty split")
        return result

    labeled_pairs: List[Tuple[int, int, str]] = [(a, b, lbl) for a, b, lbl in pair_qs]

    # ------------------------------------------------------------------
    # 2. Conjunto de productos del split.
    # ------------------------------------------------------------------
    split_pids: Set[int] = set()
    for a, b, _ in labeled_pairs:
        split_pids.add(a)
        split_pids.add(b)

    products: Dict[int, object] = {
        p.product_id: p for p in Product.objects.filter(product_id__in=split_pids)
    }

    # ------------------------------------------------------------------
    # 3. Cargar predictor + componentes (reales o inyectados).
    # ------------------------------------------------------------------
    resolved_version = decider_version_id
    if predictor is None:
        try:
            predictor, resolved_version = _load_predictor(decider_version_id)
        except RuntimeError as e:
            logger.warning("run_eval: no hay Decider utilizable: %s", e)
            return {
                "error": str(e),
                "split": split,
                "decider_version_id": decider_version_id,
                "n_pairs": len(labeled_pairs),
            }

    # blocking / builder: si no se inyectan, tomarlos del HybridClusterizer real.
    clusterizer = None
    if blocking is None or builder is None:
        from saturation_engine.workers.clusterizer import HybridClusterizer
        clusterizer = HybridClusterizer(use_decider=True)
        if blocking is None:
            blocking = clusterizer.blocking
        if builder is None:
            builder = clusterizer.builder

    # ------------------------------------------------------------------
    # 4. Pre-cargar embeddings de los productos del split (replica _preload).
    # ------------------------------------------------------------------
    preloaded = _preload_embeddings(split_pids, clusterizer)

    # ------------------------------------------------------------------
    # 5. Particion GOLD.
    # ------------------------------------------------------------------
    gold_match_pairs = [
        (a, b) for a, b, lbl in labeled_pairs if lbl == "MATCH"
    ]
    gold = _build_gold_partition(split_pids, gold_match_pairs, builder)

    # ------------------------------------------------------------------
    # 6. Particion PRED.
    # ------------------------------------------------------------------
    pred, pred_match_pairs, n_pred_pairs = _build_pred_partition(
        split_pids, products, preloaded, predictor, blocking, builder, mt,
    )

    # ------------------------------------------------------------------
    # 7. Metricas coreference (mismo dominio garantizado).
    # ------------------------------------------------------------------
    bc_p, bc_r, bc_f1 = b_cubed_f1(gold, pred)
    ce_p, ce_r, ce_f1 = ceafe_f1(gold, pred)

    # ------------------------------------------------------------------
    # 8. Metricas pairwise (predict_proba directo, sin blocking).
    # ------------------------------------------------------------------
    pw = _pairwise_direct_scores(
        labeled_pairs, products, preloaded, predictor, mt, nmt,
    )
    pair_p, pair_r, pair_f1 = pairwise_f1(pw["gold_pairs"], pw["pred_pairs"])
    p_at_r95 = precision_at_recall(pw["y_true"], pw["y_score"], target_recall=0.95)

    # ------------------------------------------------------------------
    # 9. Coverage y gray_zone_rate.
    # ------------------------------------------------------------------
    pred_clusters = _invert(pred)
    covered = {
        pid for label, members in pred_clusters.items() if len(members) >= 2
        for pid in members
    }
    coverage = len(covered) / len(split_pids) if split_pids else 0.0
    gray_zone_rate = (pw["n_gray"] / pw["n_eval"]) if pw["n_eval"] else 0.0

    # ------------------------------------------------------------------
    # 10. Ensamblar resultado.
    # ------------------------------------------------------------------
    n_gold_clusters = len({lbl for lbl in gold.values()})
    n_pred_clusters = len({lbl for lbl in pred.values()})
    n_gold_multi = sum(1 for m in _invert(gold).values() if len(m) >= 2)
    n_pred_multi = sum(1 for m in pred_clusters.values() if len(m) >= 2)

    result = {
        "split": split,
        "decider_version_id": resolved_version,
        "n_pairs": len(labeled_pairs),
        "n_products": len(split_pids),
        "n_pairs_evaluated_pairwise": pw["n_eval"],
        "n_candidate_pairs_blocking": n_pred_pairs,
        "b_cubed": {"precision": bc_p, "recall": bc_r, "f1": bc_f1},
        "ceafe": {"precision": ce_p, "recall": ce_r, "f1": ce_f1},
        "pairwise": {"precision": pair_p, "recall": pair_r, "f1": pair_f1},
        "b_cubed_f1": bc_f1,
        "ceafe_f1": ce_f1,
        "pair_f1": pair_f1,
        "precision_at_recall_95": p_at_r95,
        "coverage": coverage,
        "gray_zone_rate": gray_zone_rate,
        "counts": {
            "gold_clusters": n_gold_clusters,
            "pred_clusters": n_pred_clusters,
            "gold_multi_member_clusters": n_gold_multi,
            "pred_multi_member_clusters": n_pred_multi,
            "gold_match_pairs": len(gold_match_pairs),
            "pred_match_pairs": len(pred_match_pairs),
            "n_match_labeled": sum(1 for _, _, l in labeled_pairs if l == "MATCH"),
            "n_no_match_labeled": sum(1 for _, _, l in labeled_pairs if l == "NO_MATCH"),
            "n_ambiguous_labeled": sum(1 for _, _, l in labeled_pairs if l == "AMBIGUOUS"),
        },
        "thresholds": {"match": mt, "no_match": nmt},
    }

    if persist:
        _persist_report(result, split, resolved_version, notes=None)

    return result


# ---------------------------------------------------------------------------
# Helpers de soporte
# ---------------------------------------------------------------------------

def _invert(mapping: Dict[int, str]) -> Dict[str, Set[int]]:
    out: Dict[str, Set[int]] = defaultdict(set)
    for item, label in mapping.items():
        out[label].add(item)
    return dict(out)


def _preload_embeddings(split_pids: Set[int], clusterizer):
    """
    Pre-carga en bulk los embeddings de los productos del split, replicando
    HybridClusterizer._preload. Si tenemos una instancia de clusterizer la
    reusamos; si no (p.ej. tests con fakes), instanciamos una en modo legacy
    (use_decider=False) SOLO para usar su _preload (no toca el Decider).

    Devuelve (products, visual, img_vecs, text, cats).
    """
    if clusterizer is not None:
        return clusterizer._preload(split_pids)
    from saturation_engine.workers.clusterizer import HybridClusterizer
    helper = HybridClusterizer(use_decider=False)
    return helper._preload(split_pids)


def _empty_result(split, decider_version_id, mt, nmt) -> dict:
    """Resultado con metricas en 0 para un split vacio."""
    return {
        "split": split,
        "decider_version_id": decider_version_id,
        "n_pairs": 0,
        "n_products": 0,
        "n_pairs_evaluated_pairwise": 0,
        "n_candidate_pairs_blocking": 0,
        "b_cubed": {"precision": 0.0, "recall": 0.0, "f1": 0.0},
        "ceafe": {"precision": 0.0, "recall": 0.0, "f1": 0.0},
        "pairwise": {"precision": 0.0, "recall": 0.0, "f1": 0.0},
        "b_cubed_f1": 0.0,
        "ceafe_f1": 0.0,
        "pair_f1": 0.0,
        "precision_at_recall_95": 0.0,
        "coverage": 0.0,
        "gray_zone_rate": 0.0,
        "counts": {},
        "thresholds": {"match": mt, "no_match": nmt},
        "notes": "empty split",
    }


def _persist_report(result: dict, split: str, decider_version_id, notes) -> None:
    """Graba un WinnerProductsEvalReport con el dump completo en raw_metrics."""
    from saturation_engine.models.eval import WinnerProductsEvalReport
    from saturation_engine.models import DeciderModelVersion

    decider_row = None
    vid = result.get("decider_version_id", decider_version_id)
    if vid is not None:
        decider_row = DeciderModelVersion.objects.filter(version_id=vid).first()

    try:
        WinnerProductsEvalReport.objects.create(
            decider_version=decider_row,
            projection_version_id=None,
            split=split,
            b_cubed_f1=result.get("b_cubed_f1"),
            ceafe_f1=result.get("ceafe_f1"),
            pair_f1=result.get("pair_f1"),
            precision_at_recall_95=result.get("precision_at_recall_95"),
            coverage=result.get("coverage"),
            gray_zone_rate=result.get("gray_zone_rate"),
            notes=notes or result.get("notes"),
            raw_metrics=result,
        )
    except Exception as e:  # persistir nunca debe tumbar el eval
        logger.error("No se pudo persistir WinnerProductsEvalReport: %s", e)
