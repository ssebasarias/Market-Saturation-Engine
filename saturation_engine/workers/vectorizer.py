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
    VECTORIZER_MAX_CYCLES           (default 0 = sin tope) — sale (código 0) tras N ciclos; ``--max-cycles``
    VECTORIZER_PREFER_BEFORE        (ISO con zona) — primero los productos creados antes; ``--prefer-created-before``
    VECTORIZER_GC_EVERY             (default 1) — gc.collect + torch.cuda.empty_cache cada N ciclos (0 = nunca)

Fotos cambiadas (H-566, H-570, D-550): el loader reescribe ``product_images.url`` por posición cuando el proveedor
cambia su galería y antes nadie volvía a vectorizar esa imagen. Con la migración 0029 aplicada (se detecta al
arrancar): cada embedding guarda la URL vectorizada (``source_url``); el loader, ``mark_stale_embeddings`` y el
escaneo de este proceso (``VECTORIZER_STALE_SCAN_EVERY`` ciclos, y al arrancar) marcan ``stale_since`` cuando la
fila ya tiene otra foto; cada ciclo reserva ``VECTORIZER_STALE_SHARE`` de los productos para esa cola (y la usa
entera si no hay productos nuevos), re-vectoriza las imágenes marcadas junto con las elegidas por
``image_selector``, recalcula el centroide con las elegidas y limpia la marca.

    VECTORIZER_STALE_SHARE          (default 0.25) — fracción del ciclo para productos con imágenes marcadas
    VECTORIZER_STALE_SCAN_EVERY     (default 100)  — ciclos entre escaneos de source_url (0 = solo al arrancar)

Memoria (H-218): el daemon usaba un event loop nuevo por ciclo (``asyncio.run``) y los loops cerrados, con sus
transportes SSL, quedaban como basura cíclica que el GC recogía tarde (con torch cargado hay millones de objetos
longevos y las colecciones completas son raras). Ahora un solo loop para todo el proceso (``CycleRunner``), las
imágenes PIL se cierran al terminar el ciclo y ``release_cycle_memory`` corre ``gc.collect`` y
``torch.cuda.empty_cache`` por ciclo. ``--max-cycles`` permite relanzarlo desde un bucle externo.
"""

from __future__ import annotations

import asyncio
import gc
import logging
import math
import os
import sys
import time
from datetime import datetime
from pathlib import Path

import numpy as np
import psycopg2
from django.core.management.base import BaseCommand, CommandError

# torch / transformers (EmbeddingGenerator, load_siglip_model) se importan en ``handle``: así el ciclo se
# puede probar sin ellos (en el Python global, transformers arrastra pyarrow, que cae en Windows).
from .vectorizer_components import (
    EmbeddingWriter,
    calculate_centroid,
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
# Tope de ciclos del proceso (0 = sin tope): para relanzarlo desde un bucle externo (H-218).
MAX_CYCLES = int(os.environ.get("VECTORIZER_MAX_CYCLES", "0") or 0)
# Corte de prioridad (H-275): ISO con zona; vacío = orden por product_id como siempre.
PREFER_BEFORE = os.environ.get("VECTORIZER_PREFER_BEFORE", "").strip()
# Liberación de memoria cada N ciclos (gc.collect + torch.cuda.empty_cache); 0 = nunca.
GC_EVERY = int(os.environ.get("VECTORIZER_GC_EVERY", "1") or 0)
# Fotos cambiadas (H-566, D-550): parte del ciclo para la cola de imágenes marcadas y ciclos entre escaneos.
STALE_SHARE = float(os.environ.get("VECTORIZER_STALE_SHARE", "0.25") or 0)
STALE_SCAN_EVERY = int(os.environ.get("VECTORIZER_STALE_SCAN_EVERY", "100") or 0)


def stale_quota(limit: int, share: float | None = None) -> int:
    """Productos del ciclo reservados para la cola de marcadas: ``ceil(limit·share)``, al menos 1 si share > 0."""
    share = STALE_SHARE if share is None else share
    if limit <= 0 or share <= 0:
        return 0
    return min(limit, max(1, math.ceil(limit * share)))


def _get_db_params() -> dict:
    return dict(
        dbname=os.getenv("POSTGRES_DB", "mse_db"),
        user=os.getenv("POSTGRES_USER", "mse_admin"),
        password=os.getenv("POSTGRES_PASSWORD", ""),
        host=os.getenv("POSTGRES_HOST", "127.0.0.1"),
        port=os.getenv("POSTGRES_PORT", "5433"),
    )


def parse_prefer_before(value: str | None) -> datetime | None:
    """``--prefer-created-before`` / ``VECTORIZER_PREFER_BEFORE``: ISO 8601 **con zona** (como
    ``build_clusters_v2 --created-before``, D-240); vacío = sin preferencia."""
    if not value or not str(value).strip():
        return None
    try:
        dt = datetime.fromisoformat(str(value).strip())
    except ValueError as exc:
        raise ValueError(f"no es una fecha ISO: {value!r}") from exc
    if dt.tzinfo is None:
        raise ValueError(f"falta la zona horaria en {value!r} (p. ej. 2026-09-25T15:00:00-05:00)")
    return dt


_PENDING_SQL = """
    SELECT p.product_id
    FROM products p
    LEFT JOIN product_embeddings pe
        ON pe.product_id = p.product_id AND pe.model_version = %s
    WHERE p.is_active = TRUE
      AND pe.product_id IS NULL
      AND NOT (p.product_id = ANY(%s))
      AND EXISTS (SELECT 1 FROM product_images pi WHERE pi.product_id = p.product_id)
      {extra}
    ORDER BY p.product_id
    LIMIT %s
    FOR UPDATE OF p SKIP LOCKED;
"""


# H-566 / D-550: productos con alguna imagen marcada (su fila cambió de foto después de vectorizarla). El índice
# parcial img_emb_stale_idx hace barata la búsqueda aunque haya pocas filas marcadas.
_STALE_SQL = """
    SELECT p.product_id
    FROM products p
    WHERE p.is_active = TRUE
      AND NOT (p.product_id = ANY(%s))
      AND EXISTS (SELECT 1 FROM image_embeddings ie
                  WHERE ie.product_id = p.product_id AND ie.stale_since IS NOT NULL)
    ORDER BY p.product_id
    LIMIT %s
    FOR UPDATE OF p SKIP LOCKED;
"""


def _fetch_pending_products(conn, model_version: str, limit: int, skip_ids=None,
                            prefer_before: datetime | None = None, stale_quota: int = 0) -> list[dict]:
    """SELECT productos cuyas imágenes seleccionadas NO están vectorizadas con
    el model_version actual.

    Retorna list of dicts con product_id + lista de sus product_images.
    Usa FOR UPDATE SKIP LOCKED por si después se corren N workers.

    Con ``prefer_before`` (H-275) toma primero los pendientes con ``created_at < prefer_before`` y completa
    el ciclo con los demás: antes, los anteriores y los posteriores a un corte se entremezclaban por
    ``product_id`` (el de Dropi) y la espera del corte de ``cv2.5`` duró 4.5 h. Dos consultas con
    ``ORDER BY product_id LIMIT`` (≈ 16 ms cada una con 16,833 pendientes, frente a ≈ 100 ms de un
    ``ORDER BY (created_at < T) DESC``; ``docs/evidencia/2026-09-26-ingenieria-refresco-2.md``).

    Con ``stale_quota`` > 0 (migración 0029 aplicada; H-566, D-550) también trae productos con imágenes marcadas
    (``stale_since``): primero hasta ``stale_quota`` de ellos, luego los nuevos, y si sobra sitio más marcados. Cada
    imagen lleva ``stale`` (bool). Sin cuota, la selección y las columnas son las de siempre.
    """
    # Criterio: usamos product_embeddings (centroide) como single source-of-truth.
    # Si el producto tiene una fila con model_version actual → ya está vectorizado.
    # Sin esto, productos con > 3 imágenes generarían re-procesamiento infinito
    # porque image_selector toma solo 3 de las N imágenes, las otras N-3 quedan
    # sin embeddings y la query las trae de nuevo.
    skip_list = list(skip_ids) if skip_ids else []
    product_ids: list[int] = []
    stale_quota = max(0, min(int(stale_quota or 0), limit))
    with conn.cursor() as cur:
        if stale_quota:
            cur.execute(_STALE_SQL, (skip_list, stale_quota))
            product_ids = [r[0] for r in cur.fetchall()]
        if prefer_before is not None and len(product_ids) < limit:
            cur.execute(_PENDING_SQL.format(extra="AND p.created_at < %s"),
                        (model_version, skip_list + product_ids, prefer_before, limit - len(product_ids)))
            product_ids += [r[0] for r in cur.fetchall()]
        if len(product_ids) < limit:
            # los ya elegidos están bloqueados por esta misma transacción: SKIP LOCKED no los salta
            cur.execute(_PENDING_SQL.format(extra=""),
                        (model_version, skip_list + product_ids, limit - len(product_ids)))
            product_ids += [r[0] for r in cur.fetchall()]
        if stale_quota and len(product_ids) < limit:
            cur.execute(_STALE_SQL, (skip_list + product_ids, limit - len(product_ids)))
            product_ids += [r[0] for r in cur.fetchall()]
    if not product_ids:
        return []

    # Trae las imágenes de esos productos (y, con la cola de marcadas, si su embedding está marcado).
    if stale_quota:
        sql_images = """
            SELECT pi.id, pi.product_id, pi.url, pi.position, (ie.stale_since IS NOT NULL) AS stale
            FROM product_images pi
            LEFT JOIN image_embeddings ie ON ie.image_id = pi.id
            WHERE pi.product_id = ANY(%s)
            ORDER BY pi.product_id, pi.position
        """
    else:
        sql_images = """
            SELECT pi.id, pi.product_id, pi.url, pi.position, FALSE AS stale
            FROM product_images pi
            WHERE pi.product_id = ANY(%s)
            ORDER BY pi.product_id, pi.position
        """
    with conn.cursor() as cur:
        cur.execute(sql_images, (product_ids,))
        rows = cur.fetchall()

    products: dict[int, list[dict]] = {}
    for row in rows:
        img = {"id": row[0], "product_id": row[1], "url": row[2], "position": row[3], "stale": bool(row[4])}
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
    for_centroid: list[bool] = []  # paralelo a all_items
    product_image_map: dict[int, list[int]] = {}  # product_id -> indices en all_items
    for prod in products:
        selected = select_images_for_product(prod["images"])
        selected_ids = {img["id"] for img in selected}
        # H-566: las imágenes marcadas se re-vectorizan aunque image_selector no las elija (sin entrar al centroide)
        extra = [img for img in prod["images"] if img.get("stale") and img["id"] not in selected_ids]
        if not selected and not extra:
            continue
        pid = prod["product_id"]
        product_image_map[pid] = []
        for img in [*selected, *extra]:
            product_image_map[pid].append(len(all_items))
            all_items.append((img["id"], pid, img["url"]))
            for_centroid.append(img["id"] in selected_ids)

    if not all_items:
        return []

    logger.info(f"[download] bajando {len(all_items)} imágenes en paralelo...")
    t0 = time.monotonic()
    all_results = await downloader.download_batch(all_items)
    logger.info(f"[download] terminó en {time.monotonic()-t0:.1f}s ({downloader.stats()})")
    for res, fc in zip(all_results, for_centroid):
        res.for_centroid = fc

    # Reagrupar por producto.
    grouped: list[tuple[int, list]] = []
    for pid, indices in product_image_map.items():
        valid = [all_results[i] for i in indices if all_results[i].image is not None]
        if valid:
            grouped.append((pid, valid))
    return grouped


def _close_images(results) -> None:
    """Libera los píxeles de las imágenes del ciclo sin esperar al GC (H-218)."""
    for r in results:
        img = getattr(r, "image", None)
        if img is not None:
            try:
                img.close()
            except Exception:  # pragma: no cover - una imagen ya cerrada
                pass


def _vectorize_and_persist(
    grouped: list[tuple[int, list]],
    generator,
    writer: EmbeddingWriter,
    stale_ids: dict[int, set[int]] | None = None,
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
    try:
        for i in range(0, len(all_images), BATCH_LIMIT):
            chunk = all_images[i : i + BATCH_LIMIT]
            try:
                vecs = generator.encode_batch(chunk)
                all_vectors.extend(vecs)
            except Exception as exc:
                logger.error(f"[vectorize] batch [{i}:{i+len(chunk)}] error: {type(exc).__name__}: {exc}")
                # Las imágenes de este batch quedan sin vector (None): no se escriben
                for _ in chunk:
                    all_vectors.append(None)
    finally:
        # Los píxeles ya no hacen falta: se liberan ahora, no cuando el GC recoja el ciclo (H-218)
        n_images = len(all_images)
        _close_images(flat_results)
        del all_images

    elapsed_v = time.monotonic() - t_v
    logger.info(f"[vectorize] inferencia terminó en {elapsed_v:.1f}s "
                f"({n_images / max(elapsed_v, 1e-9):.1f} img/s)")

    # 3. Persistir image_embeddings + calcular centroides por producto.
    # El centroide usa solo las imágenes elegidas por image_selector (for_centroid); una imagen marcada que no lo
    # está solo se re-vectoriza (H-566). ``stale_ids``: imágenes marcadas por producto; si alguna no se pudo
    # re-vectorizar (descarga fallida), el producto no cuenta como terminado (sigue en la cola, y el guardia de
    # fallos del bucle lo aparta tras MAX_VECTORIZE_FAILS intentos).
    stale_ids = stale_ids or {}
    stats["stale_images_refreshed"] = 0
    stats["stale_unrefreshed_products"] = 0
    for product_id, indices in product_index_map.items():
        ok = [i for i in indices if all_vectors[i] is not None]
        if not ok:
            stats["products_skipped"] += 1
            continue

        image_rows = [
            (flat_results[i].image_id, product_id, all_vectors[i], getattr(flat_results[i], "source_url", None))
            for i in ok
        ]
        writer.upsert_image_embeddings(image_rows)
        written_ids = {flat_results[i].image_id for i in ok}

        centroid_vectors = [all_vectors[i] for i in ok if getattr(flat_results[i], "for_centroid", True)]
        if not centroid_vectors:
            stats["products_skipped"] += 1
            continue
        centroid = calculate_centroid(centroid_vectors)
        if centroid is not None:
            writer.upsert_product_centroid(product_id, centroid, len(centroid_vectors))

        stats["products_processed"] += 1
        stats["total_images_vectorized"] += len(ok)
        wanted = stale_ids.get(product_id, set())
        stats["stale_images_refreshed"] += len(wanted & written_ids)
        if wanted - written_ids:
            stats["stale_unrefreshed_products"] += 1
            continue
        stats["succeeded_ids"].append(product_id)

    return stats


async def _run_one_cycle(
    products: list[dict],
    generator,
    writer: EmbeddingWriter,
) -> dict:
    """Un ciclo: download all (async) → vectorize all (sync GPU)."""
    from .vectorizer_components.image_downloader import ImageDownloader

    async with ImageDownloader() as downloader:
        grouped = await _download_all_products(products, downloader)
        downloader_stats = downloader.stats()
    stale_ids = {p["product_id"]: {img["id"] for img in p["images"] if img.get("stale")} for p in products}
    result = _vectorize_and_persist(grouped, generator, writer, {k: v for k, v in stale_ids.items() if v})
    result["downloader_stats"] = downloader_stats
    return result


class CycleRunner:
    """Un único event loop para todos los ciclos del proceso (H-218).

    ``asyncio.run`` por ciclo creaba y cerraba un loop cada vez; el loop cerrado y los transportes SSL de
    la sesión de aiohttp quedaban en ciclos de referencias que solo recogía una colección completa del GC
    (20 loops y 53 transportes SSL vivos tras 20 ciclos en ``scripts/vectorizer_memory_probe.py``). Con un
    loop persistente los transportes terminan de cerrarse en el mismo loop durante el ciclo siguiente.
    La sesión de aiohttp sigue siendo una por ciclo, como antes (mismas conexiones y reintentos).
    """

    def __init__(self) -> None:
        self._runner = asyncio.Runner()

    def run(self, products: list[dict], generator, writer: EmbeddingWriter) -> dict:
        return self._runner.run(_run_one_cycle(products, generator, writer))

    def close(self) -> None:
        try:
            self._runner.run(asyncio.sleep(0.25))  # cierre ordenado de los transportes SSL pendientes (aiohttp)
        except Exception:  # pragma: no cover - loop ya cerrado
            pass
        self._runner.close()


def release_cycle_memory() -> dict:
    """``gc.collect()`` y, si CUDA está inicializado, ``torch.cuda.empty_cache()`` (H-218).

    Con torch y transformers cargados el GC tiene millones de objetos longevos y sus colecciones completas
    son raras: la basura cíclica de cada ciclo (buffers de imagen, transportes SSL) se acumulaba entre una
    y otra. ``empty_cache`` devuelve al driver los bloques libres del caching allocator (la VRAM se comparte
    con Ollama). No inicializa CUDA si no lo estaba.
    """
    t = time.perf_counter()
    collected = gc.collect()
    cuda = False
    torch = sys.modules.get("torch")
    if torch is not None:
        try:
            if torch.cuda.is_available() and torch.cuda.is_initialized():
                torch.cuda.empty_cache()
                cuda = True
        except Exception as exc:  # pragma: no cover - depende del driver
            logger.warning(f"[memoria] torch.cuda.empty_cache falló: {exc}")
    return {"gc_collected": collected, "cuda_empty_cache": cuda, "seconds": round(time.perf_counter() - t, 3)}


def _process_memory_mb() -> float | None:
    """Memoria privada del proceso en MB (psutil; None si no está)."""
    try:
        import psutil

        mi = psutil.Process().memory_info()
        return round(getattr(mi, "private", mi.rss) / 1024**2, 1)
    except Exception:  # pragma: no cover
        return None


def _freshness_available(db_params: dict) -> bool:
    """¿Tiene la BD la migración 0029 (``source_url``/``stale_since``)? Sin ella, el vectorizador de siempre."""
    from saturation_engine.services.embedding_freshness import has_freshness_columns

    try:
        conn = psycopg2.connect(client_encoding="UTF8", **db_params)
        try:
            with conn.cursor() as cur:
                ok = has_freshness_columns(cur)
        finally:
            conn.close()
    except Exception as exc:  # pragma: no cover - BD caída: el bucle fallará después con su propio error
        logger.warning(f"[fotos cambiadas] no pude comprobar la migración 0029: {exc}")
        return False
    if ok:
        logger.info(f"Fotos cambiadas (H-566): cola de imágenes marcadas activa (cuota {STALE_SHARE:.0%} del ciclo, "
                    f"escaneo de source_url cada {STALE_SCAN_EVERY or '∞'} ciclos y al arrancar)")
    else:
        logger.warning("Fotos cambiadas (H-566): falta la migración 0029 (image_embeddings.source_url/stale_since); "
                       "no se re-vectorizan fotos cambiadas hasta aplicarla (py manage.py migrate saturation_engine)")
    return ok


def _scan_stale(conn) -> int:
    """Marca las imágenes cuya URL de hoy ya no es la vectorizada (``source_url``); commit propio."""
    from saturation_engine.services.embedding_freshness import scan_source_url_changes

    t = time.monotonic()
    try:
        n = scan_source_url_changes(conn)
    except Exception as exc:
        conn.rollback()
        logger.warning(f"[fotos cambiadas] escaneo de source_url falló: {exc}")
        return 0
    logger.info(f"[fotos cambiadas] escaneo de source_url: {n} imágenes marcadas en {time.monotonic() - t:.1f}s")
    return n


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
        parser.add_argument("--max-cycles", type=int, default=None,
                            help="Sale con código 0 tras N ciclos (con o sin trabajo); para relanzarlo "
                                 "desde un bucle externo (H-218). Default VECTORIZER_MAX_CYCLES (0 = sin tope).")
        parser.add_argument("--prefer-created-before", default=None,
                            help="ISO con zona: primero los pendientes con created_at anterior (H-275). "
                                 "Default VECTORIZER_PREFER_BEFORE.")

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
        max_cycles = options.get("max_cycles")
        max_cycles = MAX_CYCLES if max_cycles is None else max_cycles
        try:
            prefer_before = parse_prefer_before(options.get("prefer_created_before") or PREFER_BEFORE)
        except ValueError as exc:
            raise CommandError(f"--prefer-created-before: {exc}")
        if max_cycles:
            logger.info(f"Tope de ciclos: {max_cycles} (sale con código 0; relance desde un bucle externo)")
        if prefer_before is not None:
            logger.info(f"Prioridad: primero los pendientes creados antes de {prefer_before.isoformat()} (H-275)")

        db_params = _get_db_params()

        # En modo --text-only NO cargamos SigLIP (pesado en CPU) ni necesitamos
        # su model_version para el visual. El writer solo usa el visual
        # model_version en upserts de imagen, que aquí no ocurren.
        if text_only:
            logger.info("Modo --text-only: solo pase de texto (CPU MiniLM), sin SigLIP.")
            writer = EmbeddingWriter(db_params, model_version="text-only")
            self._run_text_only_loop(db_params, writer, one_cycle, text_per_cycle)
            return

        # Cargar modelo UNA VEZ (torch / transformers solo aquí).
        from .vectorizer_components.embedding_generator import EmbeddingGenerator
        from .vectorizer_components.model_loader import load_siglip_model

        freshness = _freshness_available(db_params)
        loaded = load_siglip_model()
        generator = EmbeddingGenerator(loaded)

        writer = EmbeddingWriter(db_params, model_version=loaded.model_version, freshness=freshness)
        self._visual_loop(db_params, loaded.model_version, generator, writer, one_cycle=one_cycle,
                          max_products_global=max_products_global, text_per_cycle=text_per_cycle,
                          max_cycles=max_cycles, prefer_before=prefer_before, freshness=freshness)

    def _visual_loop(self, db_params: dict, model_version: str, generator, writer: EmbeddingWriter, *,
                     one_cycle: bool = False, max_products_global: int | None = None,
                     text_per_cycle: int = 0, max_cycles: int = 0, prefer_before: datetime | None = None,
                     idle_sleep: float | None = None, freshness: bool = False,
                     scan_every: int | None = None) -> dict:
        """Bucle del daemon (separado de ``handle`` para probarlo sin modelo ni GPU).

        ``freshness`` (migración 0029): cola de imágenes marcadas y escaneo de ``source_url`` al arrancar y cada
        ``scan_every`` ciclos (default ``VECTORIZER_STALE_SCAN_EVERY``; 0 = solo al arrancar).
        """
        idle_sleep = IDLE_SLEEP if idle_sleep is None else idle_sleep
        scan_every = STALE_SCAN_EVERY if scan_every is None else scan_every

        total_products = 0
        cycle = 0
        start = time.monotonic()
        runner = CycleRunner()
        stop_reason = None

        # Spin-loop guard (en memoria, sin tocar BD): productos que no se pueden
        # vectorizar (sin imágenes válidas) se cuentan y, tras MAX_VECTORIZE_FAILS
        # intentos, se marcan en skip_ids para no re-descargar sus imágenes cada
        # ciclo. fail_counts rastrea intentos consecutivos por product_id.
        skip_ids: set[int] = set()
        fail_counts: dict[int, int] = {}

        try:
            while True:
                if max_cycles and cycle >= max_cycles:
                    stop_reason = f"max_cycles={max_cycles}"
                    logger.info(f"Tope de {max_cycles} ciclos alcanzado; saliendo (código 0).")
                    break
                cycle += 1
                conn = psycopg2.connect(client_encoding="UTF8", **db_params)
                try:
                    limit = PRODUCTS_PER_CYCLE
                    if max_products_global is not None:
                        remaining = max_products_global - total_products
                        if remaining <= 0:
                            stop_reason = f"max_products={max_products_global}"
                            logger.info(f"max_products={max_products_global} alcanzado")
                            break
                        limit = min(limit, remaining)

                    fetch_kw: dict = {"prefer_before": prefer_before}
                    if freshness:
                        if cycle == 1 or (scan_every and cycle % scan_every == 0):
                            _scan_stale(conn)
                        fetch_kw["stale_quota"] = stale_quota(limit)
                    pending = _fetch_pending_products(conn, model_version, limit, skip_ids, **fetch_kw)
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
                            stop_reason = "one_cycle"
                            logger.info("No hay productos visuales pendientes; saliendo (--one-cycle).")
                            break
                        # Si el texto también está vacío, dormimos. Si hubo texto,
                        # seguimos drenando sin sleep.
                        if text_stats["text_selected"] == 0:
                            logger.info(f"💤 No hay pendientes (visual ni texto). Sleep {idle_sleep}s...")
                            time.sleep(idle_sleep)
                        continue

                    logger.info(
                        f"⚡ Cycle {cycle}: procesando {len(pending)} productos "
                        f"({sum(len(p['images']) for p in pending)} imágenes en gallery)"
                    )
                    cycle_start = time.monotonic()
                    result = runner.run(pending, generator, writer)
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
                            f"🚫 {newly_skipped} productos sin imágenes válidas (o con imágenes marcadas que no "
                            f"se pudieron descargar, H-566) tras "
                            f"{MAX_VECTORIZE_FAILS} intentos → marcados skip "
                            f"(total en memoria: {len(skip_ids)})."
                        )

                    # Pase de texto en CPU, después del visual GPU (independiente).
                    text_stats = _run_text_pass(db_params, writer, text_per_cycle)
                    mem = release_cycle_memory() if GC_EVERY and cycle % GC_EVERY == 0 else {}

                    total_products += result["products_processed"]
                    rate = result["total_images_vectorized"] / elapsed if elapsed > 0 else 0
                    logger.info(
                        f"✅ Cycle {cycle} OK en {elapsed:.1f}s: "
                        f"{result['products_processed']} productos, "
                        f"{result['total_images_vectorized']} imágenes "
                        f"({result.get('stale_images_refreshed', 0)} marcadas re-vectorizadas, "
                        f"{result.get('stale_unrefreshed_products', 0)} productos con marcadas sin descargar), "
                        f"{rate:.1f} img/s. "
                        f"Texto: {text_stats}. "
                        f"Downloader: {result['downloader_stats']}. "
                        f"Generator: {generator.stats()}. "
                        f"Writer: {writer.stats()}. "
                        f"Memoria: {_process_memory_mb()} MB privados, gc {mem.get('gc_collected')} "
                        f"({mem.get('seconds')} s)."
                    )

                    if one_cycle:
                        stop_reason = "one_cycle"
                        logger.info("Saliendo (--one-cycle).")
                        break
                finally:
                    if conn and not conn.closed:
                        conn.close()
        except KeyboardInterrupt:
            stop_reason = "KeyboardInterrupt"
            logger.info("⏹️  Detenido por usuario")
        finally:
            runner.close()
            total_elapsed = time.monotonic() - start
            logger.info("=" * 70)
            logger.info(
                f"FINAL: {total_products} productos en {total_elapsed:.1f}s "
                f"({(total_products / max(total_elapsed, 1e-9) * 3600):.0f} prod/hora estimada)"
            )
            logger.info("=" * 70)
            writer.close()
        return {"cycles": cycle, "products": total_products, "stop_reason": stop_reason}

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
