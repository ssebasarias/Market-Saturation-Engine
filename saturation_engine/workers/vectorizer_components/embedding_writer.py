"""EmbeddingWriter: persiste vectores en image_embeddings y product_embeddings.

Hace bulk upsert con psycopg2 directo (más simple que SQLAlchemy aquí, una
sola tabla por write). Usa pgvector via psycopg2 adapter registrado al inicio.

Flujo por producto:
    1. Insertar N filas en image_embeddings (una por imagen vectorizada).
    2. Calcular centroide de las N filas.
    3. Upsert una fila en product_embeddings con el centroide.

Si el producto ya tiene image_embeddings con el mismo model_version y el
producto NO se actualizó después, NO re-vectorizar (idempotencia).
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Iterable

import numpy as np
import psycopg2
from psycopg2.extensions import register_adapter, AsIs

logger = logging.getLogger("vectorizer")

# model_version del pase de texto. Independiente del model_version visual
# (SigLIP) que vive en EmbeddingWriter._model_version. MiniLM tiene su propio
# ciclo de vida; por eso es una constante separada.
TEXT_MODEL_VERSION = "minilm-l12-multilingual-v1"
# Truncado del text_source persistido (auditoría). El input encodificado puede
# ser largo (description[:500] + json.dumps(attributes)); guardamos un prefijo
# razonable para inspección sin inflar la fila.
TEXT_SOURCE_MAX_CHARS = 1000


def _l2_normalize(vec: list[float]) -> np.ndarray:
    """Normaliza L2 un vector de texto.

    MiniLM (sentence-transformers .encode sin normalize_embeddings=True) NO
    devuelve vectores unitarios (norma típica ~4-6). El pipeline visual SÍ
    persiste vectores L2-normalizados (embedding_generator.py) y el clusterizer
    razona en espacio coseno. Para mantener consistencia entre ambos espacios y
    que KNN/inner-product en pgvector sea coherente, normalizamos aquí antes de
    persistir. Vector cero (degenerado) se deja como está.
    """
    arr = np.asarray(vec, dtype=np.float32)
    norm = float(np.linalg.norm(arr))
    if norm < 1e-12:
        return arr
    return arr / norm


def _adapt_numpy_array(np_array: np.ndarray):
    # pgvector espera el formato '[v1, v2, ...]' como string.
    return AsIs(f"'{list(np_array.tolist())}'".replace("'", ""))


# Adapter robusto: convierte np.ndarray a literal pgvector.
def _pgvector_literal(arr: np.ndarray) -> str:
    """Convierte np.ndarray a string literal pgvector '[1.0, 2.0, ...]'."""
    return "[" + ",".join(f"{x:.6f}" for x in arr.tolist()) + "]"


class EmbeddingWriter:
    """Escribe vectores a la BD. Conecta on-demand y reusa la conexión."""

    def __init__(self, conn_params: dict, model_version: str, freshness: bool = False) -> None:
        self._conn_params = conn_params
        self._conn: psycopg2.extensions.connection | None = None
        self._model_version = model_version
        # H-566 / D-550: con la migración 0029 aplicada se guarda la URL vectorizada (source_url) y se limpia la marca
        # stale_since. Sin ella (BD vieja), el upsert de siempre.
        self._freshness = freshness
        self.image_rows_upserted = 0
        self.product_centroids_upserted = 0
        self.text_rows_upserted = 0
        self.errors = 0

    def _get_conn(self) -> psycopg2.extensions.connection:
        if self._conn is None or self._conn.closed:
            self._conn = psycopg2.connect(
                client_encoding="UTF8",
                **self._conn_params,
            )
            self._conn.autocommit = False
        return self._conn

    def upsert_image_embeddings(
        self,
        rows: Iterable[tuple[int, int, np.ndarray]],
    ) -> int:
        """Upsert filas en image_embeddings.

        rows: iterable de (image_id, product_id, vector) o (image_id, product_id, vector, source_url), donde
        ``source_url`` es la ``product_images.url`` leída al empezar el ciclo (la foto que se descargó).
        Returns: número de rows escritas.

        Con ``freshness`` (migración 0029): guarda ``source_url`` y deja ``stale_since`` en NULL, salvo que la URL de
        la fila ya no sea la leída (el loader la cambió durante el ciclo): entonces la marca queda puesta y la imagen
        vuelve a la cola (la comparación exacta de claves la repite ``scan_source_url_changes``).
        """
        rows = list(rows)
        if not rows:
            return 0
        now = datetime.now(timezone.utc)
        if self._freshness:
            sql = """
                INSERT INTO image_embeddings
                    (image_id, product_id, embedding_visual, processed_at, model_version, source_url, stale_since)
                VALUES (%s, %s, %s::vector, %s, %s, %s,
                        CASE WHEN %s::text <> (SELECT url FROM product_images WHERE id = %s)
                             THEN %s::timestamptz END)
                ON CONFLICT (image_id) DO UPDATE SET
                    embedding_visual = EXCLUDED.embedding_visual,
                    processed_at = EXCLUDED.processed_at,
                    model_version = EXCLUDED.model_version,
                    source_url = EXCLUDED.source_url,
                    stale_since = EXCLUDED.stale_since
            """
        else:
            sql = """
                INSERT INTO image_embeddings (image_id, product_id, embedding_visual, processed_at, model_version)
                VALUES (%s, %s, %s::vector, %s, %s)
                ON CONFLICT (image_id) DO UPDATE SET
                    embedding_visual = EXCLUDED.embedding_visual,
                    processed_at = EXCLUDED.processed_at,
                    model_version = EXCLUDED.model_version
            """
        conn = self._get_conn()
        written = 0
        try:
            with conn.cursor() as cur:
                for row in rows:
                    image_id, product_id, vector = row[:3]
                    params = [image_id, product_id, _pgvector_literal(vector), now, self._model_version]
                    if self._freshness:
                        source_url = row[3] if len(row) > 3 else None
                        params += [source_url, source_url, image_id, now]
                    cur.execute(sql, params)
                    written += 1
            conn.commit()
            self.image_rows_upserted += written
        except Exception as exc:
            self.errors += 1
            logger.error(f"[writer] image_embeddings upsert error: {exc}")
            try:
                conn.rollback()
            except Exception:
                pass
            return 0
        return written

    def upsert_product_centroid(
        self,
        product_id: int,
        centroid: np.ndarray,
        images_used: int,
    ) -> bool:
        """Upsert una fila en product_embeddings con el centroide del producto."""
        now = datetime.now(timezone.utc)
        sql = """
            INSERT INTO product_embeddings (product_id, embedding_visual, processed_at, model_version, images_used)
            VALUES (%s, %s::vector, %s, %s, %s)
            ON CONFLICT (product_id) DO UPDATE SET
                embedding_visual = EXCLUDED.embedding_visual,
                processed_at = EXCLUDED.processed_at,
                model_version = EXCLUDED.model_version,
                images_used = EXCLUDED.images_used
        """
        conn = self._get_conn()
        try:
            with conn.cursor() as cur:
                cur.execute(sql, (
                    product_id,
                    _pgvector_literal(centroid),
                    now,
                    self._model_version,
                    images_used,
                ))
            conn.commit()
            self.product_centroids_upserted += 1
            return True
        except Exception as exc:
            self.errors += 1
            logger.error(f"[writer] product_embeddings upsert error: {exc}")
            try:
                conn.rollback()
            except Exception:
                pass
            return False

    def upsert_text_embedding(
        self,
        product_id: int,
        embedding_text: list[float],
        text_source: str,
    ) -> bool:
        """Upsert una fila en product_text_embeddings.

        embedding_text: list[float] de 384-d (salida de ai_utils.encode_text).
            Se L2-normaliza antes de persistir (ver _l2_normalize).
        text_source: el string que se encodificó (auditoría). Se trunca a
            TEXT_SOURCE_MAX_CHARS.

        Idempotente: ON CONFLICT (product_id) DO UPDATE. Usa el model_version
        de texto (TEXT_MODEL_VERSION), NO el visual.
        """
        if embedding_text is None:
            return False
        normalized = _l2_normalize(embedding_text)
        now = datetime.now(timezone.utc)
        sql = """
            INSERT INTO product_text_embeddings
                (product_id, embedding_text, text_source, processed_at, model_version)
            VALUES (%s, %s::vector, %s, %s, %s)
            ON CONFLICT (product_id) DO UPDATE SET
                embedding_text = EXCLUDED.embedding_text,
                text_source = EXCLUDED.text_source,
                processed_at = EXCLUDED.processed_at,
                model_version = EXCLUDED.model_version
        """
        conn = self._get_conn()
        try:
            with conn.cursor() as cur:
                cur.execute(sql, (
                    product_id,
                    _pgvector_literal(normalized),
                    (text_source or "")[:TEXT_SOURCE_MAX_CHARS],
                    now,
                    TEXT_MODEL_VERSION,
                ))
            conn.commit()
            self.text_rows_upserted += 1
            return True
        except Exception as exc:
            self.errors += 1
            logger.error(f"[writer] product_text_embeddings upsert error (pid={product_id}): {exc}")
            try:
                conn.rollback()
            except Exception:
                pass
            return False

    def close(self) -> None:
        if self._conn is not None and not self._conn.closed:
            self._conn.close()
            self._conn = None

    def stats(self) -> dict:
        return {
            "image_rows_upserted": self.image_rows_upserted,
            "product_centroids_upserted": self.product_centroids_upserted,
            "text_rows_upserted": self.text_rows_upserted,
            "errors": self.errors,
        }
