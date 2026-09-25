"""
Vectorizer de Winner Products — orquestador async multi-imagen.

Arquitectura producer-consumer (un solo proceso, dos tareas async):

    [downloader_task]            [vectorizer_task]
       │                              │
       │  asyncio.Queue (capacity 200)│
       ▼                              ▼
    aiohttp async                 SigLIP GPU batch
    20 simultáneas                fp16 + torch.compile
    keep-alive                    batch=128 default

Ventajas:
  - GPU nunca idle esperando red (downloader llena la queue mientras GPU vectoriza)
  - Red nunca idle esperando GPU (vectorizer consume mientras downloader baja)
  - Throughput esperado en RTX 4060: ~150 imágenes/segundo de inferencia pura

Producto único → hasta 3 vectores de imagen (gallery completo del scraper).
Después de vectorizar las imágenes de un producto, se calcula su centroide y
se persiste en `product_embeddings` para KNN rápido.

Ejecución:
    python manage.py unified_product_winner --stage vectorizer

Env vars relevantes:
    VECTORIZER_BATCH_LIMIT          (default 128) — batch GPU
    VECTORIZER_QUEUE_SIZE           (default 200) — buffer entre downloader y vectorizer
    VECTORIZER_IDLE_SLEEP           (default 30s) — espera cuando no hay pendientes
    VECTORIZER_FP16                 (default true) — usar fp16 en GPU (2x speedup)
    VECTORIZER_COMPILE              (default true) — torch.compile (30-50% speedup)
    VECTORIZER_DOWNLOAD_CONCURRENCY (default 20)  — aiohttp parallel downloads
    VECTORIZER_MIN_IMAGE_PX         (default 200) — filtra thumbnails < N px/lado
    VECTORIZER_PRODUCTS_PER_CYCLE   (default 50)  — productos a procesar por cycle
"""

from __future__ import annotations

import asyncio
import logging
import os
import sys
import time
from pathlib import Path

import numpy as np
import psycopg2
from django.core.management.base import BaseCommand

from .vectorizer_components import (
    EmbeddingGenerator,
    EmbeddingWriter,
    ImageDownloader,
    calculate_centroid,
    load_siglip_model,
    run_text_pass,
    select_images_for_product,
)


logger = logging.getLogger("vectorizer")
if not logger.handlers:
    logger.setLevel(logging.INFO)
    fmt = logging.Formatter("%(asctime)s [%(levelname)s] %(name)s: %(message)s")
    sh = logging.StreamHandler(sys.stdout)
    sh.setFormatter(fmt)
    logger.addHandler(sh)


BATCH_LIMIT = int(os.environ.get("VECTORIZER_BATCH_LIMIT", "128"))
QUEUE_SIZE = int(os.environ.get("VECTORIZER_QUEUE_SIZE", "200"))
IDLE_SLEEP = int(os.environ.get("VECTORIZER_IDLE_SLEEP", "30"))
PRODUCTS_PER_CYCLE = int(os.environ.get("VECTORIZER_PRODUCTS_PER_CYCLE", "50"))
# Pase de texto (CPU MiniLM). Independiente del visual. Default mayor porque
# el texto en CPU es barato y hay backlog de backfill (productos ya-visuales
# sin texto). Se computa por ciclo después del pase visual.
TEXT_PER_CYCLE = int(os.environ.get("VECTORIZER_TEXT_PER_CYCLE", "200"))
# Productos cuya vectorización visual falla (0 imágenes válidas: todas <min_px
# o descargas fallidas) MAX_VECTORIZE_FAILS veces consecutivas se marcan en
# memoria y se dejan de reintentar. Evita el spin-loop que re-descargaba sus
# imágenes en cada ciclo (martilleo inútil al CDN). Se reintentan al reiniciar.
MAX_VECTORIZE_FAILS = int(os.environ.get("VECTORIZER_MAX_FAILS", "3"))


def _get_db_params() -> dict:
    return dict(
        dbname=os.getenv("POSTGRES_DB", "mse_db"),
        user=os.getenv("POSTGRES_USER", "mse_admin"),
        password=os.getenv("POSTGRES_PASSWORD", ""),
        host=os.getenv("POSTGRES_HOST", "127.0.0.1"),
        port=os.getenv("POSTGRES_PORT", "5433"),
    )


def _fetch_pending_products(conn, model_version: str, limit: int, skip_ids=None) -> list[dict]:
    """SELECT productos cuyas imágenes seleccionadas NO están vectorizadas con
    el model_version actual.

    Retorna list of dicts con product_id + lista de sus product_images.
    Usa FOR UPDATE SKIP LOCKED por si después se corren N workers.
    """
    # Criterio: usamos product_embeddings (centroide) como single source-of-truth.
    # Si el producto tiene una fila con model_version actual → ya está vectorizado.
    # Sin esto, productos con > 3 imágenes generarían re-procesamiento infinito
    # porque image_selector toma solo 3 de las N imágenes, las otras N-3 quedan
    # sin embeddings y la query las trae de nuevo.
    sql_products = """
        SELECT p.product_id
        FROM products p
        LEFT JOIN product_embeddings pe
            ON pe.product_id = p.product_id AND pe.model_version = %s
        WHERE p.is_active = TRUE
          AND pe.product_id IS NULL
          AND NOT (p.product_id = ANY(%s))
          AND EXISTS (SELECT 1 FROM product_images pi WHERE pi.product_id = p.product_id)
        ORDER BY p.product_id
        LIMIT %s
        FOR UPDATE OF p SKIP LOCKED;
    """
    skip_list = list(skip_ids) if skip_ids else []
    with conn.cursor() as cur:
        cur.execute(sql_products, (model_version, skip_list, limit))
        product_ids = [r[0] for r in cur.fetchall()]
    if not product_ids:
        return []

    # Trae las imágenes de esos productos.
    sql_images = """
        SELECT pi.id, pi.product_id, pi.url, pi.position
        FROM product_images pi
        WHERE pi.product_id = ANY(%s)
        ORDER BY pi.product_id, pi.position
    """
    with conn.cursor() as cur:
        cur.execute(sql_images, (product_ids,))
        rows = cur.fetchall()

    products: dict[int, list[dict]] = {}
    for row in rows:
        img = {"id": row[0], "product_id": row[1], "url": row[2], "position": row[3]}
        products.setdefault(row[1], []).append(img)

    # Conservar el orden de product_ids (que era el SELECT FOR UPDATE).
    return [{"product_id": pid, "images": products.get(pid, [])} for pid in product_ids]


async def _download_all_products(
    products: list[dict],
    downloader: ImageDownloader,
) -> list[tuple[int, list]]:
    """Baja TODAS las imágenes seleccionadas de todos los productos en paralelo.

    Retorna lista [(product_id, [DownloadResult validos])].
    Esto es la fase I/O (aiohttp async). Después se vectoriza en GPU sync.
    """
    # Construir TODA la lista de imágenes a bajar en una sola call.
    all_items: list[tuple[int, int, str]] = []
    product_image_map: dict[int, list[int]] = {}  # product_id -> indices en all_items
    for prod in products:
        selected = select_images_for_product(prod["images"])
        if not selected:
            continue
        pid = prod["product_id"]
        product_image_map[pid] = []
        for img in selected:
            product_image_map[pid].append(len(all_items))
            all_items.append((img["id"], pid, img["url"]))

    if not all_items:
        return []

    logger.info(f"[download] bajando {len(all_items)} imágenes en paralelo...")
    t0 = time.monotonic()
    all_results = await downloader.download_batch(all_items)
    logger.info(f"[download] terminó en {time.monotonic()-t0:.1f}s ({downloader.stats()})")

    # Reagrupar por producto.
    grouped: list[tuple[int, list]] = []
    for pid, indices in product_image_map.items():
        valid = [all_results[i] for i in indices if all_results[i].image is not None]
        if valid:
            grouped.append((pid, valid))
    return grouped


def _vectorize_and_persist(
    grouped: list[tuple[int, list]],
    generator: EmbeddingGenerator,
    writer: EmbeddingWriter,
) -> dict:
    """Fase GPU sync: vectoriza TODAS las imágenes en mega-batches y persiste.

    Estrategia: aplanamos todas las imágenes en una sola lista, vectorizamos
    en mega-batches de BATCH_LIMIT (default 128), después reagrupamos por
    producto para calcular centroides.

    Por qué mega-batch: cuDNN hace benchmark del kernel POR CADA shape único.
    Si vectorizamos batches de tamaño variable (1, 2, 3 imgs), cudnn benchmark
    se dispara 3 veces. Con mega-batch de tamaño fijo BATCH_LIMIT, solo
    benchmarkea una vez (la primera) y el resto reusa el kernel óptimo.
    """
    stats = {"products_processed": 0, "products_skipped": 0, "total_images_vectorized": 0,
             "succeeded_ids": []}
    if not grouped:
        return stats

    # 1. Aplanar todas las imágenes en una sola lista + mapa para reagrupar.
    all_images = []
    flat_results = []  # paralelo a all_images: el DownloadResult de cada
    product_index_map: dict[int, list[int]] = {}  # product_id -> indices en all_images

    for product_id, results in grouped:
        product_index_map[product_id] = []
        for r in results:
            product_index_map[product_id].append(len(all_images))
            all_images.append(r.image)
            flat_results.append(r)

    if not all_images:
        return stats

    logger.info(f"[vectorize] mega-batch de {len(all_images)} imágenes...")
    t_v = time.monotonic()

    # 2. Vectorizar en mega-batches.
    all_vectors = []
    for i in range(0, len(all_images), BATCH_LIMIT):
        chunk = all_images[i : i + BATCH_LIMIT]
        try:
            vecs = generator.encode_batch(chunk)
            all_vectors.extend(vecs)
        except Exception as exc:
            logger.error(f"[vectorize] batch [{i}:{i+len(chunk)}] error: {exc}")
            # Marcar las imágenes de este batch como falladas con ceros
            for _ in chunk:
                all_vectors.append(None)

    elapsed_v = time.monotonic() - t_v
    logger.info(f"[vectorize] inferencia terminó en {elapsed_v:.1f}s "
                f"({len(all_images)/elapsed_v:.1f} img/s)")

    # 3. Persistir image_embeddings + calcular centroides por producto.
    import numpy as np
    for product_id, indices in product_index_map.items():
        valid_vectors = [all_vectors[i] for i in indices if all_vectors[i] is not None]
        valid_image_ids = [flat_results[i].image_id for i in indices if all_vectors[i] is not None]
        if not valid_vectors:
            stats["products_skipped"] += 1
            continue

        image_rows = [
            (valid_image_ids[k], product_id, valid_vectors[k])
            for k in range(len(valid_vectors))
        ]
        writer.upsert_image_embeddings(image_rows)

        centroid = calculate_centroid(valid_vectors)
        if centroid is not None:
            writer.upsert_product_centroid(product_id, centroid, len(valid_vectors))

        stats["products_processed"] += 1
        stats["total_images_vectorized"] += len(valid_vectors)
        stats["succeeded_ids"].append(product_id)

    return stats


async def _run_one_cycle(
    products: list[dict],
    generator: EmbeddingGenerator,
    writer: EmbeddingWriter,
) -> dict:
    """Un ciclo: download all (async) → vectorize all (sync GPU)."""
    async with ImageDownloader() as downloader:
        grouped = await _download_all_products(products, downloader)
        downloader_stats = downloader.stats()
    result = _vectorize_and_persist(grouped, generator, writer)
    result["downloader_stats"] = downloader_stats
    return result


def _run_text_pass(db_params: dict, writer: EmbeddingWriter, limit: int) -> dict:
    """Pase de texto CPU: encodifica productos sin product_text_embeddings.

    Independiente del pase visual. Usa ai_utils.encode_batch (MiniLM, CPU).
    Import diferido de ai_utils para no cargar MiniLM si limit<=0.
    """
    if limit <= 0:
        return {"text_selected": 0, "text_processed": 0, "text_skipped": 0}
    from saturation_engine.services import ai_utils

    return run_text_pass(
        conn_params=db_params,
        writer=writer,
        encode_batch_fn=ai_utils.encode_batch,
        limit=limit,
    )


class Command(BaseCommand):
    help = "AI Vectorizer multi-imagen async (producer-consumer)"

    def add_arguments(self, parser):
        parser.add_argument("--one-cycle", action="store_true",
                            help="Procesa un solo ciclo y sale (testing)")
        parser.add_argument("--max-products", type=int, default=None,
                            help="Máximo de productos a procesar antes de salir")
        parser.add_argument("--text-only", action="store_true",
                            help="Solo corre el pase de texto (CPU MiniLM); no "
                                 "carga SigLIP ni vectoriza imágenes. Útil para "
                                 "backfill de texto y smoke sin GPU.")
        parser.add_argument("--text-limit", type=int, default=None,
                            help="Override del número de productos por pase de "
                                 "texto (default VECTORIZER_TEXT_PER_CYCLE).")

    def handle(self, *args, **options):
        logger.info("=" * 70)
        logger.info("VECTORIZER multi-imagen async iniciando")
        logger.info("=" * 70)
        # product_images.url se lee con image_urls (H-216): relleno cdn.example.com / rutas relativas → esta base.
        from saturation_engine.services.image_urls import image_cdn_base

        logger.info(f"Imágenes: base del CDN {image_cdn_base()} (IMAGE_CDN_BASE)")

        one_cycle = options.get("one_cycle", False)
        max_products_global = options.get("max_products")
        text_only = options.get("text_only", False)
        text_limit = options.get("text_limit")
        text_per_cycle = text_limit if text_limit is not None else TEXT_PER_CYCLE

        db_params = _get_db_params()

        # En modo --text-only NO cargamos SigLIP (pesado en CPU) ni necesitamos
        # su model_version para el visual. El writer solo usa el visual
        # model_version en upserts de imagen, que aquí no ocurren.
        if text_only:
            logger.info("Modo --text-only: solo pase de texto (CPU MiniLM), sin SigLIP.")
            writer = EmbeddingWriter(db_params, model_version="text-only")
            self._run_text_only_loop(db_params, writer, one_cycle, text_per_cycle)
            return

        # Cargar modelo UNA VEZ.
        loaded = load_siglip_model()
        generator = EmbeddingGenerator(loaded)

        writer = EmbeddingWriter(db_params, model_version=loaded.model_version)

        total_products = 0
        cycle = 0
        start = time.monotonic()

        # Spin-loop guard (en memoria, sin tocar BD): productos que no se pueden
        # vectorizar (sin imágenes válidas) se cuentan y, tras MAX_VECTORIZE_FAILS
        # intentos, se marcan en skip_ids para no re-descargar sus imágenes cada
        # ciclo. fail_counts rastrea intentos consecutivos por product_id.
        skip_ids: set[int] = set()
        fail_counts: dict[int, int] = {}

        try:
            while True:
                cycle += 1
                conn = psycopg2.connect(client_encoding="UTF8", **db_params)
                try:
                    limit = PRODUCTS_PER_CYCLE
                    if max_products_global is not None:
                        remaining = max_products_global - total_products
                        if remaining <= 0:
                            logger.info(f"max_products={max_products_global} alcanzado")
                            break
                        limit = min(limit, remaining)

                    pending = _fetch_pending_products(conn, loaded.model_version, limit, skip_ids)
                    # CRÍTICO: commit/close para liberar los locks del
                    # SELECT FOR UPDATE antes de que el writer haga UPSERT.
                    # Sin esto el writer queda bloqueado esperando los locks.
                    conn.commit()
                    conn.close()
                    if not pending:
                        # No hay trabajo visual, pero el pase de texto puede tener
                        # backlog (productos ya-visuales sin texto). Corre texto
                        # igual antes de dormir/salir.
                        text_stats = _run_text_pass(db_params, writer, text_per_cycle)
                        if text_stats["text_selected"] > 0:
                            logger.info(
                                f"📝 Cycle {cycle} (sin visual) texto: {text_stats}. "
                                f"Writer: {writer.stats()}."
                            )
                        if one_cycle:
                            logger.info("No hay productos visuales pendientes; saliendo (--one-cycle).")
                            break
                        # Si el texto también está vacío, dormimos. Si hubo texto,
                        # seguimos drenando sin sleep.
                        if text_stats["text_selected"] == 0:
                            logger.info(f"💤 No hay pendientes (visual ni texto). Sleep {IDLE_SLEEP}s...")
                            time.sleep(IDLE_SLEEP)
                        continue

                    logger.info(
                        f"⚡ Cycle {cycle}: procesando {len(pending)} productos "
                        f"({sum(len(p['images']) for p in pending)} imágenes en gallery)"
                    )
                    cycle_start = time.monotonic()
                    result = asyncio.run(_run_one_cycle(pending, generator, writer))
                    elapsed = time.monotonic() - cycle_start

                    # Spin-loop guard: los productos que se intentaron pero NO
                    # produjeron centroide (0 imágenes válidas) suman un fallo.
                    # Tras MAX_VECTORIZE_FAILS se marcan skip para no martillar
                    # el CDN re-descargando sus miniaturas cada ciclo.
                    attempted_ids = {p["product_id"] for p in pending}
                    succeeded_ids = set(result.get("succeeded_ids", []))
                    for pid in succeeded_ids:
                        fail_counts.pop(pid, None)
                    newly_skipped = 0
                    for pid in (attempted_ids - succeeded_ids):
                        fail_counts[pid] = fail_counts.get(pid, 0) + 1
                        if fail_counts[pid] >= MAX_VECTORIZE_FAILS and pid not in skip_ids:
                            skip_ids.add(pid)
                            newly_skipped += 1
                    if newly_skipped:
                        logger.info(
                            f"🚫 {newly_skipped} productos sin imágenes válidas tras "
                            f"{MAX_VECTORIZE_FAILS} intentos → marcados skip "
                            f"(total en memoria: {len(skip_ids)})."
                        )

                    # Pase de texto en CPU, después del visual GPU (independiente).
                    text_stats = _run_text_pass(db_params, writer, text_per_cycle)

                    total_products += result["products_processed"]
                    rate = result["total_images_vectorized"] / elapsed if elapsed > 0 else 0
                    logger.info(
                        f"✅ Cycle {cycle} OK en {elapsed:.1f}s: "
                        f"{result['products_processed']} productos, "
                        f"{result['total_images_vectorized']} imágenes, "
                        f"{rate:.1f} img/s. "
                        f"Texto: {text_stats}. "
                        f"Downloader: {result['downloader_stats']}. "
                        f"Generator: {generator.stats()}. "
                        f"Writer: {writer.stats()}."
                    )

                    if one_cycle:
                        logger.info("Saliendo (--one-cycle).")
                        break
                finally:
                    if conn and not conn.closed:
                        conn.close()
        except KeyboardInterrupt:
            logger.info("⏹️  Detenido por usuario")
        finally:
            total_elapsed = time.monotonic() - start
            logger.info("=" * 70)
            logger.info(
                f"FINAL: {total_products} productos en {total_elapsed:.1f}s "
                f"({(total_products / total_elapsed * 3600):.0f} prod/hora estimada)"
            )
            logger.info("=" * 70)
            writer.close()

    def _run_text_only_loop(
        self,
        db_params: dict,
        writer: EmbeddingWriter,
        one_cycle: bool,
        text_per_cycle: int,
    ) -> None:
        """Loop de solo-texto (CPU). No carga SigLIP ni vectoriza imágenes.

        Drena product_text_embeddings hasta vaciar el backlog. Con --one-cycle
        corre un solo pase. Útil para backfill de texto y smoke sin GPU.
        """
        cycle = 0
        total_text = 0
        start = time.monotonic()
        try:
            while True:
                cycle += 1
                text_stats = _run_text_pass(db_params, writer, text_per_cycle)
                total_text += text_stats["text_processed"]
                logger.info(
                    f"📝 Text cycle {cycle}: {text_stats}. Writer: {writer.stats()}."
                )
                if text_stats["text_selected"] == 0:
                    logger.info("No hay productos de texto pendientes; saliendo.")
                    break
                if one_cycle:
                    logger.info("Saliendo (--one-cycle, text-only).")
                    break
        except KeyboardInterrupt:
            logger.info("⏹️  Detenido por usuario")
        finally:
            elapsed = time.monotonic() - start
            logger.info("=" * 70)
            logger.info(f"FINAL text-only: {total_text} embeddings de texto en {elapsed:.1f}s")
            logger.info("=" * 70)
            writer.close()
