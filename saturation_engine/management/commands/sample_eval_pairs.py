"""
sample_eval_pairs.py — Management command para muestrear pares candidatos de evaluación.

Genera 500 pares candidatos balanceados y los inserta en `winner_products_eval_pair`
con label=NULL (la anotación es 100% humana posterior). NO auto-etiqueta.

Uso:
    python manage.py sample_eval_pairs
    python manage.py sample_eval_pairs --dry-run
    python manage.py sample_eval_pairs --match-target 250 --neg-easy-target 150 --corner-target 100

Tiers de dificultad:
    A — MATCH-candidatos (difficulty_tier='easy'):
        - candidate_source='title_exact'  : título normalizado igual entre suppliers distintos.
        - candidate_source='visual_knn'   : KNN visual top-3, supplier distinto.
    B — NO_MATCH fácil (difficulty_tier='easy', candidate_source='neg_easy'):
        - Pares de product_type distinto, supplier distinto.
    C — Corner-case (difficulty_tier='corner_case', candidate_source='corner_case'):
        - coseno visual > 0.92 Y weight_ratio < 0.7 Y supplier distinto.

Inserción idempotente: si un par ya existe (unique_together pid_a,pid_b), se salta.
"""
from __future__ import annotations

import logging
import random
from typing import List, Optional, Set, Tuple

import numpy as np
from django.core.management.base import BaseCommand
from django.db import connection

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Funciones puras exportables (testeables sin BD)
# ---------------------------------------------------------------------------

def weight_ratio(wa, wb) -> Optional[float]:
    """
    Calcula la razón de pesos min/max.

    Retorna float en [0, 1] o None si alguno de los pesos es None o max==0.
    Es simétrica: weight_ratio(a, b) == weight_ratio(b, a).
    """
    if wa is None or wb is None:
        return None
    wa_f = float(wa)
    wb_f = float(wb)
    mx = max(wa_f, wb_f)
    if mx == 0.0:
        return None
    return min(wa_f, wb_f) / mx


def is_corner_case_pair(coseno: float, wr: Optional[float]) -> bool:
    """
    Decide si un par es corner-case para el eval set.

    Condición: coseno_visual > 0.92 AND weight_ratio < 0.7.
    Si wr es None (peso faltante) → False (no podemos confirmar la condición).

    El operador <=> de pgvector devuelve distancia coseno; el coseno aquí es
    1 - distancia (calculado externamente antes de llamar a esta función).
    """
    if wr is None:
        return False
    return coseno > 0.92 and wr < 0.7


def normalize_pair(pid_a: int, pid_b: int) -> Optional[Tuple[int, int]]:
    """
    Normaliza un par al orden canónico (min, max).

    Retorna None si pid_a == pid_b (par consigo mismo, siempre inválido).
    """
    if pid_a == pid_b:
        return None
    return (min(pid_a, pid_b), max(pid_a, pid_b))


def deduplicate_pairs(raw_pairs: List[Tuple[int, int]]) -> List[Tuple[int, int]]:
    """
    Dedup de pares: normaliza el orden, filtra self-pairs y elimina duplicados.

    Entrada:  lista de (pid_a, pid_b) — puede estar en cualquier orden.
    Salida:   lista de (min, max) sin repeticiones ni self-pairs, orden preservado.
    """
    seen: Set[Tuple[int, int]] = set()
    result: List[Tuple[int, int]] = []
    for a, b in raw_pairs:
        canonical = normalize_pair(a, b)
        if canonical is None:
            continue
        if canonical in seen:
            continue
        seen.add(canonical)
        result.append(canonical)
    return result


def _build_eval_pair_obj(
    pid_a: int,
    pid_b: int,
    difficulty_tier: str,
    candidate_source: str,
    features_json: dict,
):
    """
    Construye (sin guardar) un objeto WinnerProductsEvalPair con label=None.

    Esta función es pura desde el punto de vista de los tests:
    no accede a la BD, solo instancia el modelo Django.
    """
    from saturation_engine.models.eval import WinnerProductsEvalPair

    return WinnerProductsEvalPair(
        pid_a_id=pid_a,
        pid_b_id=pid_b,
        label=None,
        split=None,
        annotator=None,
        annotated_at=None,
        difficulty_tier=difficulty_tier,
        candidate_source=candidate_source,
        features_json=features_json,
    )


# ---------------------------------------------------------------------------
# Helpers internos de muestreo
# ---------------------------------------------------------------------------

def _vector_literal(vec) -> str:
    """Formatea un vector Python como literal pgvector: [v1,v2,...]."""
    return "[" + ",".join(repr(float(x)) for x in vec) + "]"


def _load_products():
    """Carga productos activos con supplier. Devuelve lista de instancias Product."""
    from saturation_engine.models import Product

    qs = (
        Product.objects
        .filter(is_active=True)
        .exclude(supplier__isnull=True)
        .select_related("supplier")
        .only(
            "product_id", "title", "sku",
            "suggested_price", "product_type",
            "weight", "supplier",
        )
    )
    return list(qs)


def _load_visual_embeddings_with_weight(limit: int = 20_000) -> List[dict]:
    """
    Carga una muestra de productos con embedding visual AND weight no-nulo.

    Retorna lista de dicts: {product_id, supplier_id, weight, embedding_visual}.
    Necesario para corner-case y visual_knn.
    """
    sql = """
        SELECT
            pe.product_id,
            p.supplier_id,
            p.weight,
            pe.embedding_visual
        FROM product_embeddings pe
        JOIN products p ON p.product_id = pe.product_id
        WHERE pe.embedding_visual IS NOT NULL
          AND p.is_active = TRUE
          AND p.supplier_id IS NOT NULL
        LIMIT %s
    """
    with connection.cursor() as cur:
        cur.execute(sql, (limit,))
        rows = cur.fetchall()

    result = []
    for product_id, supplier_id, weight_raw, emb in rows:
        if emb is None:
            continue
        # pgvector puede devolver string "[v1,v2,...]" o lista/array
        if isinstance(emb, str):
            vec = np.array([float(x) for x in emb.strip("[]").split(",")], dtype=np.float32)
        else:
            vec = np.array(emb, dtype=np.float32)
        result.append({
            "product_id": product_id,
            "supplier_id": supplier_id,
            "weight": float(weight_raw) if weight_raw is not None else None,
            "vec": vec,
        })
    return result


def _sample_title_exact_pairs(products, target: int, rng: random.Random) -> List[Tuple[int, int]]:
    """
    Muestrea hasta `target` pares (pid_a, pid_b) donde el título normalizado
    es igual entre suppliers distintos. Usa generate_positive_pairs_title.
    """
    from saturation_engine.services.dataset_builder import (
        generate_positive_pairs_title,
    )

    raw_pairs = generate_positive_pairs_title(products)
    # raw_pairs: lista de (prod_a, prod_b, source, is_match)
    pairs = []
    for a, b, _src, _lbl in raw_pairs:
        canonical = normalize_pair(a.product_id, b.product_id)
        if canonical is not None:
            pairs.append(canonical)

    pairs = deduplicate_pairs(pairs)

    if len(pairs) > target:
        rng.shuffle(pairs)
        pairs = pairs[:target]
    return pairs


def _sample_visual_knn_pairs(
    products_with_emb: List[dict],
    target: int,
    rng: random.Random,
    top_k: int = 3,
    existing: Optional[Set[Tuple[int, int]]] = None,
) -> List[Tuple[int, int]]:
    """
    Muestrea hasta `target` pares via KNN visual top-K (supplier distinto).
    Solo usa la tabla product_embeddings vía cursor (mismo patrón que blocking_engine).
    """
    if not products_with_emb:
        return []

    if existing is None:
        existing = set()

    # Muestra aleatoria de productos "query" para no escanear todos
    sample_size = min(len(products_with_emb), max(target * 4, 200))
    sample = rng.sample(products_with_emb, sample_size)

    # Mapa supplier_id por product_id para el filtro posterior
    supplier_map = {row["product_id"]: row["supplier_id"] for row in products_with_emb}

    sql_knn = """
        SELECT pe.product_id, p.supplier_id,
               1.0 - (pe.embedding_visual <=> %s::vector) AS cosine_sim
        FROM product_embeddings pe
        JOIN products p ON p.product_id = pe.product_id
        WHERE pe.product_id != %s
          AND pe.embedding_visual IS NOT NULL
          AND p.is_active = TRUE
          AND p.supplier_id IS NOT NULL
        ORDER BY pe.embedding_visual <=> %s::vector ASC
        LIMIT %s
    """

    result: List[Tuple[int, int]] = []
    seen_in_round: Set[Tuple[int, int]] = set(existing)

    with connection.cursor() as cur:
        for row in sample:
            if len(result) >= target:
                break
            pid = row["product_id"]
            sup = row["supplier_id"]
            vec_lit = _vector_literal(row["vec"])
            try:
                cur.execute(sql_knn, (vec_lit, pid, vec_lit, top_k))
                neighbours = cur.fetchall()
            except Exception as exc:
                logger.warning("KNN visual falló para pid=%s: %s", pid, exc)
                continue

            for nb_pid, nb_sup, _cosine in neighbours:
                if nb_sup == sup:
                    continue
                canonical = normalize_pair(pid, nb_pid)
                if canonical is None:
                    continue
                if canonical in seen_in_round:
                    continue
                seen_in_round.add(canonical)
                result.append(canonical)
                if len(result) >= target:
                    break

    return result


def _sample_neg_easy_pairs(
    products,
    target: int,
    rng: random.Random,
    existing: Optional[Set[Tuple[int, int]]] = None,
) -> List[Tuple[int, int]]:
    """
    Muestrea hasta `target` pares neg_easy (product_type distinto, supplier distinto).
    """
    from saturation_engine.services.dataset_builder import generate_neg_easy

    if existing is None:
        existing = set()

    raw_pairs = generate_neg_easy(products, max_pairs=target * 3)
    pairs = []
    for a, b, _src, _lbl in raw_pairs:
        canonical = normalize_pair(a.product_id, b.product_id)
        if canonical is None or canonical in existing:
            continue
        pairs.append(canonical)

    pairs = deduplicate_pairs(pairs)

    if len(pairs) > target:
        rng.shuffle(pairs)
        pairs = pairs[:target]
    return pairs


def _sample_corner_case_pairs(
    products_with_emb: List[dict],
    target: int,
    rng: random.Random,
    top_k: int = 10,
    existing: Optional[Set[Tuple[int, int]]] = None,
) -> Tuple[List[Tuple[int, int, float, float]], Tuple[float, float]]:
    """
    Muestrea pares corner-case: coseno_visual > 0.92 Y weight_ratio < 0.7
    Y supplier distinto.

    Solo considera productos con embedding visual Y weight no-nulo.

    Retorna:
        (lista de (pid_a, pid_b, coseno, wr), (wr_min, wr_max) observados)
    """
    if not products_with_emb:
        return [], (0.0, 0.0)

    if existing is None:
        existing = set()

    # Solo productos con weight no-nulo
    candidates_with_weight = [r for r in products_with_emb if r["weight"] is not None]
    if not candidates_with_weight:
        return [], (0.0, 0.0)

    # Shuffle para variedad en el muestreo
    sample = list(candidates_with_weight)
    rng.shuffle(sample)
    # Limita el número de queries
    max_queries = min(len(sample), max(target * 8, 500))
    sample = sample[:max_queries]

    weight_map = {r["product_id"]: r["weight"] for r in candidates_with_weight}
    supplier_map = {r["product_id"]: r["supplier_id"] for r in products_with_emb}

    sql_knn = """
        SELECT pe.product_id,
               1.0 - (pe.embedding_visual <=> %s::vector) AS cosine_sim
        FROM product_embeddings pe
        JOIN products p ON p.product_id = pe.product_id
        WHERE pe.product_id != %s
          AND pe.embedding_visual IS NOT NULL
          AND p.is_active = TRUE
          AND p.supplier_id IS NOT NULL
          AND p.weight IS NOT NULL
        ORDER BY pe.embedding_visual <=> %s::vector ASC
        LIMIT %s
    """

    result: List[Tuple[int, int, float, float]] = []
    seen_in_round: Set[Tuple[int, int]] = set(existing)
    observed_wr: List[float] = []

    with connection.cursor() as cur:
        for row in sample:
            if len(result) >= target:
                break
            pid = row["product_id"]
            wa = row["weight"]
            sup = row["supplier_id"]
            vec_lit = _vector_literal(row["vec"])
            try:
                cur.execute(sql_knn, (vec_lit, pid, vec_lit, top_k))
                neighbours = cur.fetchall()
            except Exception as exc:
                logger.warning("KNN corner-case falló para pid=%s: %s", pid, exc)
                continue

            for nb_pid, cosine_sim in neighbours:
                cosine_sim = float(cosine_sim)
                nb_sup = supplier_map.get(nb_pid)
                if nb_sup == sup:
                    continue
                wb = weight_map.get(nb_pid)
                wr = weight_ratio(wa, wb)
                if not is_corner_case_pair(cosine_sim, wr):
                    continue
                canonical = normalize_pair(pid, nb_pid)
                if canonical is None or canonical in seen_in_round:
                    continue
                seen_in_round.add(canonical)
                result.append((canonical[0], canonical[1], cosine_sim, wr))
                observed_wr.append(wr)
                if len(result) >= target:
                    break

    wr_min = min(observed_wr) if observed_wr else 0.0
    wr_max = max(observed_wr) if observed_wr else 0.0
    return result, (wr_min, wr_max)


def _load_existing_pairs() -> Set[Tuple[int, int]]:
    """Carga todos los pares ya existentes en winner_products_eval_pair."""
    from saturation_engine.models.eval import WinnerProductsEvalPair

    existing: Set[Tuple[int, int]] = set()
    for pair in WinnerProductsEvalPair.objects.only("pid_a_id", "pid_b_id"):
        canonical = normalize_pair(pair.pid_a_id, pair.pid_b_id)
        if canonical:
            existing.add(canonical)
    return existing


# ---------------------------------------------------------------------------
# Management Command
# ---------------------------------------------------------------------------

class Command(BaseCommand):
    help = (
        "Muestrea 500 pares candidatos balanceados para el eval set del Decider "
        "y los inserta en winner_products_eval_pair con label=NULL. "
        "La anotación es 100% humana posterior."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--match-target",
            type=int,
            default=250,
            help="Número objetivo de pares MATCH-candidatos (Tier A). Default: 250",
        )
        parser.add_argument(
            "--neg-easy-target",
            type=int,
            default=150,
            help="Número objetivo de pares NO_MATCH fácil (Tier B). Default: 150",
        )
        parser.add_argument(
            "--corner-target",
            type=int,
            default=100,
            help="Número objetivo de pares corner-case (Tier C). Default: 100",
        )
        parser.add_argument(
            "--dry-run",
            action="store_true",
            default=False,
            help="Computa y reporta la distribución pero NO inserta nada en BD.",
        )
        parser.add_argument(
            "--seed",
            type=int,
            default=42,
            help="Semilla para reproducibilidad del muestreo. Default: 42",
        )

    def handle(self, *args, **options):
        match_target = options["match_target"]
        neg_easy_target = options["neg_easy_target"]
        corner_target = options["corner_target"]
        dry_run = options["dry_run"]
        seed = options["seed"]

        rng = random.Random(seed)

        self.stdout.write(
            f"[sample_eval_pairs] match_target={match_target} "
            f"neg_easy_target={neg_easy_target} corner_target={corner_target} "
            f"seed={seed} dry_run={dry_run}"
        )

        # ------------------------------------------------------------------
        # 1. Cargar datos base
        # ------------------------------------------------------------------
        self.stdout.write("  Cargando productos activos...")
        products = _load_products()
        self.stdout.write(f"  Productos: {len(products)}")

        self.stdout.write("  Cargando embeddings visuales + weight...")
        products_with_emb = _load_visual_embeddings_with_weight()
        self.stdout.write(f"  Productos con visual embedding: {len(products_with_emb)}")
        n_with_weight = sum(1 for r in products_with_emb if r["weight"] is not None)
        self.stdout.write(f"  Productos con visual + weight no-nulo: {n_with_weight}")

        # ------------------------------------------------------------------
        # 2. Cargar pares existentes para dedup global
        # ------------------------------------------------------------------
        self.stdout.write("  Cargando pares existentes en BD para dedup...")
        existing_pairs = _load_existing_pairs()
        self.stdout.write(f"  Pares ya existentes: {len(existing_pairs)}")

        # Acumulamos el universo de pares seleccionados en esta corrida para dedup
        # entre tiers también.
        global_seen: Set[Tuple[int, int]] = set(existing_pairs)

        # ------------------------------------------------------------------
        # Tier A — MATCH-candidatos
        # ------------------------------------------------------------------
        self.stdout.write("\n  [Tier A] Muestreando MATCH-candidatos...")

        # Sub-fuente 1: title_exact
        title_exact_target = match_target  # puede reducirse si visual_knn completa el resto
        title_pairs = _sample_title_exact_pairs(products, title_exact_target, rng)
        # Filtrar contra global_seen
        title_pairs_new = [p for p in title_pairs if p not in global_seen]
        title_pairs_new = deduplicate_pairs(title_pairs_new)
        for p in title_pairs_new:
            global_seen.add(p)

        self.stdout.write(f"    title_exact: {len(title_pairs_new)} pares")

        # Sub-fuente 2: visual_knn (complementa hasta match_target)
        visual_knn_target = max(0, match_target - len(title_pairs_new))
        if visual_knn_target > 0 and products_with_emb:
            visual_knn_pairs = _sample_visual_knn_pairs(
                products_with_emb,
                visual_knn_target,
                rng,
                top_k=3,
                existing=global_seen,
            )
            visual_knn_pairs_new = [p for p in visual_knn_pairs if p not in global_seen]
            visual_knn_pairs_new = deduplicate_pairs(visual_knn_pairs_new)
            for p in visual_knn_pairs_new:
                global_seen.add(p)
        else:
            visual_knn_pairs_new = []

        self.stdout.write(f"    visual_knn: {len(visual_knn_pairs_new)} pares")

        total_tier_a = len(title_pairs_new) + len(visual_knn_pairs_new)
        self.stdout.write(f"    Tier A total: {total_tier_a} / {match_target}")

        # ------------------------------------------------------------------
        # Tier B — NO_MATCH fácil
        # ------------------------------------------------------------------
        self.stdout.write("\n  [Tier B] Muestreando NO_MATCH fáciles...")
        neg_easy_pairs = _sample_neg_easy_pairs(
            products, neg_easy_target, rng, existing=global_seen
        )
        neg_easy_pairs_new = [p for p in neg_easy_pairs if p not in global_seen]
        neg_easy_pairs_new = deduplicate_pairs(neg_easy_pairs_new)
        for p in neg_easy_pairs_new:
            global_seen.add(p)

        self.stdout.write(f"    neg_easy: {len(neg_easy_pairs_new)} pares / {neg_easy_target}")

        # ------------------------------------------------------------------
        # Tier C — corner-case
        # ------------------------------------------------------------------
        self.stdout.write("\n  [Tier C] Muestreando corner-cases (coseno>0.92 y weight_ratio<0.7)...")
        corner_pairs_raw, (wr_min, wr_max) = _sample_corner_case_pairs(
            products_with_emb, corner_target, rng, top_k=10, existing=global_seen
        )
        corner_pairs_new = []
        corner_meta: List[dict] = []
        for pid_a, pid_b, coseno, wr in corner_pairs_raw:
            canonical = (pid_a, pid_b)
            if canonical in global_seen:
                continue
            global_seen.add(canonical)
            corner_pairs_new.append(canonical)
            corner_meta.append({"visual_cosine": round(coseno, 6), "weight_ratio": round(wr, 6)})

        self.stdout.write(f"    corner_case: {len(corner_pairs_new)} pares / {corner_target}")
        if corner_pairs_new:
            self.stdout.write(f"    weight_ratio rango observado: [{wr_min:.4f}, {wr_max:.4f}]")

        # ------------------------------------------------------------------
        # Resumen pre-inserción
        # ------------------------------------------------------------------
        total_new = total_tier_a + len(neg_easy_pairs_new) + len(corner_pairs_new)
        total_skipped = (
            (len(title_pairs) - len(title_pairs_new))
            + (len(visual_knn_pairs_new) if visual_knn_target == 0 else 0)
            + len(existing_pairs)
        )

        self.stdout.write(
            f"\n  RESUMEN — nuevos: {total_new} "
            f"(A={total_tier_a}, B={len(neg_easy_pairs_new)}, C={len(corner_pairs_new)}) "
            f"| ya existentes (saltados): {len(existing_pairs)}"
        )
        self.stdout.write(
            f"  Distribución por source: "
            f"title_exact={len(title_pairs_new)} "
            f"visual_knn={len(visual_knn_pairs_new)} "
            f"neg_easy={len(neg_easy_pairs_new)} "
            f"corner_case={len(corner_pairs_new)}"
        )

        if dry_run:
            self.stdout.write(
                self.style.WARNING("\n  --dry-run: NO se insertó nada en BD.")
            )
            return

        # ------------------------------------------------------------------
        # Inserción en bulk
        # ------------------------------------------------------------------
        self.stdout.write("\n  Preparando objetos para bulk_create...")

        objects_to_insert = []

        # Tier A — title_exact
        for pid_a, pid_b in title_pairs_new:
            objects_to_insert.append(_build_eval_pair_obj(
                pid_a=pid_a,
                pid_b=pid_b,
                difficulty_tier="easy",
                candidate_source="title_exact",
                features_json={},
            ))

        # Tier A — visual_knn
        for pid_a, pid_b in visual_knn_pairs_new:
            objects_to_insert.append(_build_eval_pair_obj(
                pid_a=pid_a,
                pid_b=pid_b,
                difficulty_tier="easy",
                candidate_source="visual_knn",
                features_json={},
            ))

        # Tier B — neg_easy
        for pid_a, pid_b in neg_easy_pairs_new:
            objects_to_insert.append(_build_eval_pair_obj(
                pid_a=pid_a,
                pid_b=pid_b,
                difficulty_tier="easy",
                candidate_source="neg_easy",
                features_json={},
            ))

        # Tier C — corner_case (incluye snapshot de features)
        for (pid_a, pid_b), meta in zip(corner_pairs_new, corner_meta):
            objects_to_insert.append(_build_eval_pair_obj(
                pid_a=pid_a,
                pid_b=pid_b,
                difficulty_tier="corner_case",
                candidate_source="corner_case",
                features_json=meta,
            ))

        if not objects_to_insert:
            self.stdout.write(self.style.WARNING("  Nada nuevo para insertar."))
            return

        self.stdout.write(f"  bulk_create de {len(objects_to_insert)} pares...")

        from saturation_engine.models.eval import WinnerProductsEvalPair

        # ignore_conflicts=True: si un par ya existe por unique_together (pid_a, pid_b), lo salta.
        created = WinnerProductsEvalPair.objects.bulk_create(
            objects_to_insert,
            ignore_conflicts=True,
        )

        n_inserted = len(created)
        n_conflict = len(objects_to_insert) - n_inserted

        self.stdout.write(self.style.SUCCESS(
            f"\n[sample_eval_pairs] DONE — "
            f"insertados={n_inserted} | saltados (conflicto)={n_conflict} | "
            f"Distribución: "
            f"title_exact={len(title_pairs_new)} "
            f"visual_knn={len(visual_knn_pairs_new)} "
            f"neg_easy={len(neg_easy_pairs_new)} "
            f"corner_case={len(corner_pairs_new)}"
        ))
        if corner_pairs_new:
            self.stdout.write(
                f"  corner_case weight_ratio rango: [{wr_min:.4f}, {wr_max:.4f}]"
            )
