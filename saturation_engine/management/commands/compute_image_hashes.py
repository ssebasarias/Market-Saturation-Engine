"""Compute perceptual hashes (pHash/dHash/aHash) for product images.

    py manage.py compute_image_hashes                 # every product_images row
    py manage.py compute_image_hashes --main-only     # main images first
    py manage.py compute_image_hashes --only-missing  # resume an interrupted run
    py manage.py compute_image_hashes --retry-errors  # re-try DOWNLOAD/DECODE errors

Idempotent: rows are upserted into ``image_hashes`` (one per image). Images
are downloaded politely (bounded concurrency + global req/s cap + retries),
hashed in memory and discarded — nothing is written to disk. A URL shared by
several ``product_images`` rows is downloaded once. URLs are read through
``image_urls`` (H-216): the placeholder CDN ``cdn.example.com`` and relative
paths get ``IMAGE_CDN_BASE``; the stored spelling is tried first and the fully
encoded S3 key after a 4xx (H-220).
"""

from __future__ import annotations

import asyncio
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor

from django.core.management.base import BaseCommand
from django.db import connection
from django.utils import timezone

from saturation_engine.models import ImageHash
from saturation_engine.services import image_hashing as ih
from saturation_engine.services.image_urls import is_placeholder_url

UPDATE_FIELDS = [
    "product",
    "phash",
    "dhash",
    "ahash",
    "phash_int",
    "width",
    "height",
    "bytes",
    "status",
    "error",
    "computed_at",
]


class Command(BaseCommand):
    help = "Calcula pHash/dHash/aHash de product_images y los guarda en image_hashes."

    def add_arguments(self, parser):
        parser.add_argument("--limit", type=int, default=None, help="Máximo de imágenes a procesar.")
        parser.add_argument(
            "--only-missing", action="store_true", help="Solo imágenes sin fila en image_hashes."
        )
        parser.add_argument(
            "--retry-errors",
            action="store_true",
            help="Solo imágenes con status != OK (combinable con --only-missing).",
        )
        parser.add_argument("--main-only", action="store_true", help="Solo imágenes is_main.")
        parser.add_argument("--concurrency", type=int, default=ih.DEFAULT_CONCURRENCY)
        parser.add_argument(
            "--max-rps",
            type=float,
            default=ih.DEFAULT_MAX_RPS,
            help="Tope global de peticiones por segundo (0 = sin tope).",
        )
        parser.add_argument("--timeout", type=float, default=ih.DEFAULT_TIMEOUT_S)
        parser.add_argument("--retries", type=int, default=ih.DEFAULT_RETRIES)
        parser.add_argument(
            "--chunk-size", type=int, default=1000, help="URLs por lote (commit + log por lote)."
        )
        parser.add_argument("--hash-workers", type=int, default=4, help="Hilos para decodificar/hashear.")

    # ───────────────────────── selection ─────────────────────────

    def _select(self, opts) -> list[tuple[int, int, str | None]]:
        where = []
        if opts["main_only"]:
            where.append("pi.is_main")
        if opts["only_missing"] and opts["retry_errors"]:
            where.append("(ih.image_id IS NULL OR ih.status <> 'OK')")
        elif opts["only_missing"]:
            where.append("ih.image_id IS NULL")
        elif opts["retry_errors"]:
            where.append("ih.status <> 'OK'")
        sql = """
            SELECT pi.id, pi.product_id, pi.url
            FROM product_images pi
            LEFT JOIN image_hashes ih ON ih.image_id = pi.id
        """
        if where:
            sql += " WHERE " + " AND ".join(where)
        sql += " ORDER BY pi.is_main DESC, pi.id"
        params = []
        if opts["limit"]:
            sql += " LIMIT %s"
            params.append(opts["limit"])
        with connection.cursor() as cur:
            cur.execute(sql, params)
            return cur.fetchall()

    # ───────────────────────── main ─────────────────────────

    def handle(self, *args, **opts):
        t0 = time.monotonic()
        rows = self._select(opts)
        cdn = ih.image_cdn_base()

        # Group rows by the URL requested first (the stored one with the right
        # CDN base, H-216): each distinct URL is downloaded once. Each group
        # keeps the spellings to try in order (stored as is, then the fully
        # encoded S3 key — H-220).
        groups: dict[str, list[tuple[int, int]]] = {}
        candidates: dict[str, list[str]] = {}
        unresolvable: list[tuple[int, int, str | None]] = []
        placeholder = 0
        for image_id, product_id, raw in rows:
            urls = ih.image_url_candidates(raw, cdn_base=cdn)
            if not urls:
                unresolvable.append((image_id, product_id, raw))
                continue
            placeholder += is_placeholder_url(raw)
            groups.setdefault(urls[0], []).append((image_id, product_id))
            known = candidates.setdefault(urls[0], [])
            known.extend(u for u in urls if u not in known)

        self._log(
            f"Seleccionadas {len(rows)} imágenes ({len(groups)} URLs distintas, "
            f"{len(unresolvable)} sin URL, {placeholder} con el dominio de relleno → {cdn}) · "
            f"concurrency={opts['concurrency']} max_rps={opts['max_rps']} "
            f"timeout={opts['timeout']}s retries={opts['retries']}"
        )

        stats: Counter = Counter()
        errors: Counter = Counter()

        if unresolvable:
            now = timezone.now()
            self._write(
                [
                    ImageHash(
                        image_id=image_id,
                        product_id=product_id,
                        status=ImageHash.Status.DOWNLOAD_ERROR,
                        error="no_url",
                        computed_at=now,
                    )
                    for image_id, product_id, _ in unresolvable
                ]
            )
            stats[ih.STATUS_DOWNLOAD_ERROR] += len(unresolvable)
            errors["no_url"] += len(unresolvable)

        urls = list(groups)
        chunk = max(1, opts["chunk_size"])
        done_rows = len(unresolvable)
        pool = ThreadPoolExecutor(max_workers=max(1, opts["hash_workers"]))
        fetcher = ih.ImageFetcher(
            concurrency=opts["concurrency"],
            timeout_s=opts["timeout"],
            retries=opts["retries"],
            max_rps=opts["max_rps"],
        )
        t_net = time.monotonic()
        try:
            with asyncio.Runner() as runner:
                runner.run(fetcher.__aenter__())
                try:
                    for start in range(0, len(urls), chunk):
                        batch = urls[start : start + chunk]
                        throttled_before = fetcher.throttled
                        outcomes = runner.run(
                            ih.fetch_and_hash([(u, candidates[u]) for u in batch], fetcher=fetcher, executor=pool)
                        )
                        objs = []
                        now = timezone.now()
                        for oc in outcomes:
                            for image_id, product_id in groups[oc.key]:
                                objs.append(self._to_model(image_id, product_id, oc, now))
                                stats[oc.status] += 1
                                if oc.status != ih.STATUS_OK:
                                    errors[_error_family(oc.error)] += 1
                        self._write(objs)
                        done_rows += len(objs)

                        elapsed = time.monotonic() - t_net
                        done_urls = start + len(batch)
                        rate = done_urls / elapsed if elapsed else 0.0
                        eta = (len(urls) - done_urls) / rate if rate else 0.0
                        self._log(
                            f"[{done_rows}/{len(rows)}] ok={stats[ih.STATUS_OK]} "
                            f"download_error={stats[ih.STATUS_DOWNLOAD_ERROR]} "
                            f"decode_error={stats[ih.STATUS_DECODE_ERROR]} "
                            f"· {rate:.1f} URL/s · ETA {eta / 60:.1f} min"
                        )
                        if fetcher.throttled > throttled_before:
                            fetcher.slow_down(2.0)
                            self._log(
                                f"  ⚠ CDN throttling ({fetcher.throttled - throttled_before} × 429/503): "
                                f"bajando a {fetcher.max_rps:.1f} req/s"
                            )
                finally:
                    runner.run(fetcher.__aexit__(None, None, None))
        finally:
            pool.shutdown(wait=True)

        total = time.monotonic() - t0
        self._log(
            f"FIN: {len(rows)} imágenes en {total:.0f}s ({len(rows) / total if total else 0:.1f} img/s) · "
            f"ok={stats[ih.STATUS_OK]} download_error={stats[ih.STATUS_DOWNLOAD_ERROR]} "
            f"decode_error={stats[ih.STATUS_DECODE_ERROR]} · throttled={fetcher.throttled}"
        )
        if errors:
            self._log("Errores: " + ", ".join(f"{k}={v}" for k, v in errors.most_common(12)))

    # ───────────────────────── helpers ─────────────────────────

    @staticmethod
    def _to_model(image_id: int, product_id: int, oc: ih.HashOutcome, now) -> ImageHash:
        h = oc.hashes
        return ImageHash(
            image_id=image_id,
            product_id=product_id,
            phash=h.phash if h else None,
            dhash=h.dhash if h else None,
            ahash=h.ahash if h else None,
            phash_int=h.phash_int if h else None,
            width=h.width if h else None,
            height=h.height if h else None,
            bytes=oc.bytes,
            status=oc.status,
            error=(oc.error or "")[:200],
            computed_at=now,
        )

    @staticmethod
    def _write(objs: list[ImageHash]) -> None:
        if objs:
            ImageHash.objects.bulk_create(
                objs,
                batch_size=500,
                update_conflicts=True,
                unique_fields=["image"],
                update_fields=UPDATE_FIELDS,
            )

    def _log(self, msg: str) -> None:
        stamp = timezone.localtime().strftime("%H:%M:%S")
        self.stdout.write(f"{stamp} {msg}")
        self.stdout.flush()


def _error_family(error: str) -> str:
    """Collapse decoder messages into a short family for the summary."""
    if not error:
        return "unknown"
    if error.startswith(("http_", "timeout", "client_error", "no_url", "too_large")):
        return error
    return "decode:" + error.split(":", 1)[0]
