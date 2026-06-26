"""
blocking_engine.py — Etapa 1 del clusterizer nuevo: generacion de candidatos.

BlockingEngine.get_candidates(target) devuelve un set de product_id candidatos
a ser el mismo SKU fisico que `target`, recolectados por MULTIPLES vias
paralelas (alto recall, permisivo). El Decider (etapa 2) hace la precision;
aqui solo nos importa NO perder verdaderos positivos.

Las 7 vias:
  (a) Vecinos VISUALES top-K  -- KNN coseno sobre product_embeddings (1152-d).
  (b) Vecinos de TEXTO top-K  -- KNN coseno sobre product_text_embeddings (384-d).
  (c) bar_code igual          -- match exacto (hoy 0 filas -> via vacia, no rompe).
  (d) external_code igual     -- match exacto / normalizado (hoy 0 filas).
  (e) Match fisico            -- peso y/o dimensiones similares (banda +-tol).
  (f) Mismo taxonomy_concept  -- bucket por concepto (hoy 0 filas -> vacia).
  (g) Mismo taxonomy_industry -- bucket por industria (hoy 0 filas -> vacia).

Robustez: cada via esta envuelta en try/except y devuelve set() si falla o si
no hay datos (columnas vacias hoy: bar_code, external_code, taxonomy). Una via
muerta NO tumba el blocking.

Performance: KNN es brute-force (pgvector `<=>` sin indice HNSW). A la escala
actual (~2.4K vectores visuales) es perfectamente aceptable. La optimizacion de
runbook es crear indices HNSW sobre product_embeddings.embedding_visual y
product_text_embeddings.embedding_text (ver nota al final del modulo).

Exclusiones:
  - Siempre se excluye el propio target (mismo product_id).
  - Opcionalmente (exclude_same_supplier, configurable) se excluyen productos
    del MISMO supplier_id: dos publicaciones del mismo proveedor casi nunca son
    competencia en el sentido de saturacion, y el feature provider_same ya lo
    captura para el Decider. Default: False (no excluir) para no perder recall.

No persiste nada. No decide nada. Solo recolecta candidatos.
"""
from __future__ import annotations

import logging
import os
from typing import Iterable, Optional, Set

logger = logging.getLogger("clusterizer.blocking")


def _vector_literal(vec: Iterable[float]) -> str:
    """Formatea un vector Python como literal pgvector: [v1,v2,...]."""
    return "[" + ",".join(repr(float(x)) for x in vec) + "]"


class BlockingEngine:
    """Genera candidatos para un producto target por 7 vias paralelas."""

    def __init__(
        self,
        *,
        visual_top_k: Optional[int] = None,
        text_top_k: Optional[int] = None,
        physical_limit: Optional[int] = None,
        bucket_limit: Optional[int] = None,
        weight_tolerance: Optional[float] = None,
        dimension_tolerance: Optional[float] = None,
        exclude_same_supplier: Optional[bool] = None,
        max_candidates: Optional[int] = None,
        model_version: str = "siglip-so400m-v1",
        text_model_version: str = "minilm-l12-multilingual-v1",
    ):
        # Defaults configurables por ENV (todos con fallback seguro).
        self.visual_top_k = visual_top_k if visual_top_k is not None else int(
            os.getenv("CLUSTERIZER_BLOCK_VISUAL_TOPK", "30")
        )
        self.text_top_k = text_top_k if text_top_k is not None else int(
            os.getenv("CLUSTERIZER_BLOCK_TEXT_TOPK", "30")
        )
        self.physical_limit = physical_limit if physical_limit is not None else int(
            os.getenv("CLUSTERIZER_BLOCK_PHYSICAL_LIMIT", "50")
        )
        self.bucket_limit = bucket_limit if bucket_limit is not None else int(
            os.getenv("CLUSTERIZER_BLOCK_BUCKET_LIMIT", "100")
        )
        # Tolerancias relativas (+-) para el match fisico.
        self.weight_tolerance = weight_tolerance if weight_tolerance is not None else float(
            os.getenv("CLUSTERIZER_BLOCK_WEIGHT_TOL", "0.15")
        )
        self.dimension_tolerance = dimension_tolerance if dimension_tolerance is not None else float(
            os.getenv("CLUSTERIZER_BLOCK_DIM_TOL", "0.20")
        )
        if exclude_same_supplier is None:
            self.exclude_same_supplier = os.getenv(
                "CLUSTERIZER_BLOCK_EXCLUDE_SAME_SUPPLIER", "false"
            ).lower() in ("1", "true", "yes")
        else:
            self.exclude_same_supplier = exclude_same_supplier
        # Cap duro de candidatos totales por target (proteccion de runtime).
        self.max_candidates = max_candidates if max_candidates is not None else int(
            os.getenv("CLUSTERIZER_BLOCK_MAX_CANDIDATES", "200")
        )
        self.model_version = model_version
        self.text_model_version = text_model_version
        self.last_lane_counts: dict = {}

    # ------------------------------------------------------------------
    # API principal
    # ------------------------------------------------------------------
    def get_candidates(self, target, *, visual_vec=None, text_vec=None) -> Set[int]:
        """
        Recolecta product_id candidatos para `target` por las 7 vias.

        target: instancia de Product (necesita product_id, supplier_id, weight,
                length/width/height, bar_code, external_code, taxonomy_concept,
                taxonomy_industry).
        visual_vec / text_vec: vectores pre-cargados (opcionales). Si no se pasan,
                se leen de la BD. Pasarlos evita una query extra cuando el caller
                ya los tiene (patron de preload del clusterizer).

        Devuelve un set de product_id (NO incluye el target).
        """
        from django.db import connection

        target_pid = target.product_id
        candidates: Set[int] = set()

        lanes = {
            "visual": lambda cur: self._lane_visual(cur, target_pid, visual_vec),
            "text": lambda cur: self._lane_text(cur, target_pid, text_vec),
            "bar_code": lambda cur: self._lane_bar_code(cur, target),
            "external_code": lambda cur: self._lane_external_code(cur, target),
            "physical": lambda cur: self._lane_physical(cur, target),
            "concept": lambda cur: self._lane_concept(cur, target),
            "industry": lambda cur: self._lane_industry(cur, target),
        }

        lane_counts = {}
        with connection.cursor() as cur:
            for name, fn in lanes.items():
                try:
                    got = fn(cur)
                except Exception as e:  # una via muerta no tumba el blocking
                    logger.warning("Via de blocking '%s' fallo para pid=%s: %s", name, target_pid, e)
                    got = set()
                lane_counts[name] = len(got)
                candidates |= got

        # Excluir el propio target SIEMPRE.
        candidates.discard(target_pid)

        # Excluir mismo supplier si esta configurado.
        if self.exclude_same_supplier and getattr(target, "supplier_id", None) is not None:
            candidates -= self._same_supplier_ids(target.supplier_id, candidates)

        # Cap duro.
        if self.max_candidates and len(candidates) > self.max_candidates:
            candidates = set(list(candidates)[: self.max_candidates])

        logger.debug(
            "Blocking pid=%s -> %d candidatos (por via: %s)",
            target_pid, len(candidates), lane_counts,
        )
        # Guardamos el desglose por via para que el caller pueda loguearlo/auditar.
        self.last_lane_counts = lane_counts
        return candidates

    # ------------------------------------------------------------------
    # Vias
    # ------------------------------------------------------------------
    def _lane_visual(self, cur, target_pid: int, visual_vec=None) -> Set[int]:
        """KNN coseno sobre product_embeddings."""
        if visual_vec is None:
            cur.execute(
                "SELECT embedding_visual FROM product_embeddings "
                "WHERE product_id = %s AND embedding_visual IS NOT NULL",
                (target_pid,),
            )
            row = cur.fetchone()
            if not row or row[0] is None:
                return set()
            vec_literal = row[0] if isinstance(row[0], str) else _vector_literal(row[0])
        else:
            vec_literal = _vector_literal(visual_vec)

        cur.execute(
            """
            SELECT pe.product_id
            FROM product_embeddings pe
            WHERE pe.product_id != %s
              AND pe.embedding_visual IS NOT NULL
            ORDER BY pe.embedding_visual <=> %s ASC
            LIMIT %s
            """,
            (target_pid, vec_literal, self.visual_top_k),
        )
        return {r[0] for r in cur.fetchall()}

    def _lane_text(self, cur, target_pid: int, text_vec=None) -> Set[int]:
        """KNN coseno sobre product_text_embeddings."""
        if text_vec is None:
            cur.execute(
                "SELECT embedding_text FROM product_text_embeddings "
                "WHERE product_id = %s AND embedding_text IS NOT NULL",
                (target_pid,),
            )
            row = cur.fetchone()
            if not row or row[0] is None:
                return set()
            vec_literal = row[0] if isinstance(row[0], str) else _vector_literal(row[0])
        else:
            vec_literal = _vector_literal(text_vec)

        cur.execute(
            """
            SELECT te.product_id
            FROM product_text_embeddings te
            WHERE te.product_id != %s
              AND te.embedding_text IS NOT NULL
            ORDER BY te.embedding_text <=> %s ASC
            LIMIT %s
            """,
            (target_pid, vec_literal, self.text_top_k),
        )
        return {r[0] for r in cur.fetchall()}

    def _lane_bar_code(self, cur, target) -> Set[int]:
        """Match exacto de bar_code (hoy 0 filas -> vacio)."""
        bc = getattr(target, "bar_code", None)
        if not bc or not str(bc).strip():
            return set()
        cur.execute(
            "SELECT product_id FROM products "
            "WHERE product_id != %s AND bar_code = %s",
            (target.product_id, str(bc).strip()),
        )
        return {r[0] for r in cur.fetchall()}

    def _lane_external_code(self, cur, target) -> Set[int]:
        """Match de external_code exacto o normalizado (hoy 0 filas -> vacio)."""
        ec = getattr(target, "external_code", None)
        if not ec or not str(ec).strip():
            return set()
        raw = str(ec).strip()
        # Normalizado: lowercase, sin guiones ni espacios (alinea con feature_builder).
        norm = raw.lower().replace("-", "").replace(" ", "")
        cur.execute(
            """
            SELECT product_id FROM products
            WHERE product_id != %s
              AND external_code IS NOT NULL
              AND (
                external_code = %s
                OR REPLACE(REPLACE(LOWER(external_code), '-', ''), ' ', '') = %s
              )
            """,
            (target.product_id, raw, norm),
        )
        return {r[0] for r in cur.fetchall()}

    def _lane_physical(self, cur, target) -> Set[int]:
        """
        Match fisico: peso similar (banda +-weight_tolerance). Si el target no
        tiene peso -> via vacia. Robusto a productos sin enriquecer.
        """
        w = getattr(target, "weight", None)
        if w is None:
            return set()
        try:
            w = float(w)
        except (TypeError, ValueError):
            return set()
        if w <= 0:
            return set()
        lo = w * (1.0 - self.weight_tolerance)
        hi = w * (1.0 + self.weight_tolerance)

        cur.execute(
            """
            SELECT product_id FROM products
            WHERE product_id != %s
              AND weight IS NOT NULL
              AND weight BETWEEN %s AND %s
            LIMIT %s
            """,
            (target.product_id, lo, hi, self.physical_limit),
        )
        return {r[0] for r in cur.fetchall()}

    def _lane_concept(self, cur, target) -> Set[int]:
        """Bucket por taxonomy_concept (hoy 0 filas -> vacio)."""
        concept = getattr(target, "taxonomy_concept", None)
        if not concept:
            return set()
        cur.execute(
            """
            SELECT product_id FROM products
            WHERE product_id != %s AND taxonomy_concept = %s
            LIMIT %s
            """,
            (target.product_id, concept, self.bucket_limit),
        )
        return {r[0] for r in cur.fetchall()}

    def _lane_industry(self, cur, target) -> Set[int]:
        """Bucket por taxonomy_industry (hoy 0 filas -> vacio)."""
        industry = getattr(target, "taxonomy_industry", None)
        if not industry:
            return set()
        cur.execute(
            """
            SELECT product_id FROM products
            WHERE product_id != %s AND taxonomy_industry = %s
            LIMIT %s
            """,
            (target.product_id, industry, self.bucket_limit),
        )
        return {r[0] for r in cur.fetchall()}

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------
    def _same_supplier_ids(self, supplier_id, candidate_ids: Set[int]) -> Set[int]:
        """Subconjunto de candidate_ids que comparten supplier_id con el target."""
        if not candidate_ids:
            return set()
        from django.db import connection

        with connection.cursor() as cur:
            cur.execute(
                "SELECT product_id FROM products "
                "WHERE supplier_id = %s AND product_id = ANY(%s)",
                (supplier_id, list(candidate_ids)),
            )
            return {r[0] for r in cur.fetchall()}


# ---------------------------------------------------------------------------
# NOTA DE RUNBOOK (HNSW):
#   El KNN visual/textual usa brute-force (`<=>` sin indice). A escala (decenas
#   de miles de productos) crear indices HNSW acelera el blocking 1-2 ordenes de
#   magnitud. Migracion sugerida (NO ejecutar aqui -- pertenece a schema-architect):
#
#     CREATE INDEX CONCURRENTLY product_emb_hnsw
#       ON product_embeddings USING hnsw (embedding_visual vector_cosine_ops);
#     CREATE INDEX CONCURRENTLY product_text_emb_hnsw
#       ON product_text_embeddings USING hnsw (embedding_text vector_cosine_ops);
#
#   pgvector soporta hnsw desde 0.5.0. La imagen del proyecto es pgvector pg17.
# ---------------------------------------------------------------------------
