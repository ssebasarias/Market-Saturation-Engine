"""Pase de texto del vectorizer: pobla product_text_embeddings.

Independiente del pase visual (SigLIP/GPU). Selecciona productos activos que
AÚN no tienen fila en product_text_embeddings (NOT EXISTS), construye el input
de texto (title | description[:500] | json.dumps(attributes)), lo encodifica
con MiniLM L12 multilingual (384-d, CPU) y hace upsert vía EmbeddingWriter.

Por qué desacoplado del visual:
  - product_text_embeddings está vacía mientras product_embeddings ya tiene
    miles de filas (2.359 productos con embedding visual y 0 con texto).
  - El backfill de texto debe correr aunque NO haya trabajo visual pendiente.
  - El criterio de selección es ortogonal: un producto puede tener visual pero
    no texto y viceversa.

CPU-only: encode_text usa sentence-transformers en CPU. No requiere GPU.
"""

from __future__ import annotations

import json
import logging
import time

import psycopg2

logger = logging.getLogger("vectorizer")

# Límite de caracteres de la descripción dentro del input (regla del plan).
DESCRIPTION_MAX_CHARS = 500


def fetch_pending_text_products(conn, limit: int) -> list[dict]:
    """SELECT productos activos sin fila en product_text_embeddings.

    Independiente del estado del embedding visual. Trae los campos necesarios
    para construir el input de texto. FOR UPDATE SKIP LOCKED por si corren N
    workers concurrentes.

    Retorna list[dict] con product_id, title, description, attributes.
    """
    sql = """
        SELECT p.product_id, p.title, p.description, p.attributes
        FROM products p
        WHERE p.is_active = TRUE
          AND NOT EXISTS (
              SELECT 1 FROM product_text_embeddings te
              WHERE te.product_id = p.product_id
          )
        ORDER BY p.product_id
        LIMIT %s
        FOR UPDATE OF p SKIP LOCKED;
    """
    with conn.cursor() as cur:
        cur.execute(sql, (limit,))
        rows = cur.fetchall()
    return [
        {
            "product_id": r[0],
            "title": r[1],
            "description": r[2],
            "attributes": r[3],
        }
        for r in rows
    ]


def build_text_input(product: dict) -> str:
    """Construye el input de texto exacto del plan.

        title + " | " + description[:500] + " | " + json.dumps(attributes)

    Maneja nulos: title/description pueden ser None; attributes puede ser
    None / {} / [] (en el modelo el default es list). Siempre devuelve un
    string no vacío (al menos los separadores), de modo que encode_text nunca
    reciba None.
    """
    title = (product.get("title") or "").strip()

    description = product.get("description") or ""
    description = description[:DESCRIPTION_MAX_CHARS].strip()

    attributes = product.get("attributes")
    if attributes is None:
        attributes_str = "{}"
    else:
        # attributes puede venir ya parseado (JSONB → list/dict) desde psycopg2.
        try:
            attributes_str = json.dumps(attributes, ensure_ascii=False, sort_keys=True)
        except (TypeError, ValueError):
            attributes_str = str(attributes)

    return f"{title} | {description} | {attributes_str}"


def run_text_pass(conn_params: dict, writer, encode_batch_fn, limit: int) -> dict:
    """Corre un pase de texto: selecciona hasta `limit` productos pendientes,
    encodifica en batch y hace upsert.

    conn_params: dict para psycopg2.connect.
    writer: EmbeddingWriter (usa upsert_text_embedding).
    encode_batch_fn: callable(list[str]) -> list[list[float]] (ai_utils.encode_batch).
    limit: máximo de productos a procesar en este pase.

    Retorna stats dict.
    """
    stats = {"text_selected": 0, "text_processed": 0, "text_skipped": 0}
    if limit <= 0:
        return stats

    conn = psycopg2.connect(client_encoding="UTF8", **conn_params)
    try:
        pending = fetch_pending_text_products(conn, limit)
        # CRÍTICO: liberar locks del SELECT FOR UPDATE antes de que el writer
        # haga UPSERT (mismo patrón que el pase visual). Sin esto el writer
        # quedaría bloqueado esperando los locks de este SELECT.
        conn.commit()
    finally:
        if not conn.closed:
            conn.close()

    if not pending:
        return stats

    stats["text_selected"] = len(pending)
    logger.info(f"[text] encodificando {len(pending)} productos (CPU MiniLM)...")
    t0 = time.monotonic()

    inputs = [build_text_input(p) for p in pending]
    vectors = encode_batch_fn(inputs)

    elapsed = time.monotonic() - t0
    rate = len(pending) / elapsed if elapsed > 0 else 0.0
    logger.info(f"[text] encode terminó en {elapsed:.1f}s ({rate:.1f} prod/s)")

    if not vectors or len(vectors) != len(pending):
        logger.error(
            f"[text] mismatch encode: {len(pending)} inputs vs "
            f"{len(vectors) if vectors else 0} vectores; abortando upsert."
        )
        return stats

    for product, vec, text_source in zip(pending, vectors, inputs):
        if vec is None:
            stats["text_skipped"] += 1
            continue
        ok = writer.upsert_text_embedding(
            product_id=product["product_id"],
            embedding_text=vec,
            text_source=text_source,
        )
        if ok:
            stats["text_processed"] += 1
        else:
            stats["text_skipped"] += 1

    return stats
