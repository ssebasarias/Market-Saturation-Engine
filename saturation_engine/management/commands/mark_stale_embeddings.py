"""Marca para re-vectorizar los embeddings de imagen cuya fila ya tiene otra foto (H-566, H-570…H-572, D-550/D-552).

    py manage.py mark_stale_embeddings --dry-run                              # cuenta por estrato; no escribe
    py manage.py mark_stale_embeddings --dry-run --json-out docs/evidencia/reembed/dry-run.json
    py manage.py mark_stale_embeddings --apply                                # marca (stale_since = now)
    py manage.py mark_stale_embeddings --apply --limit-products 20            # prueba acotada

Qué marca (``--mark``; por defecto ``embedding_freshness.DEFAULT_MARK_STRATA``): los estratos de
``embedding_freshness`` cuyo embedding no es la foto de hoy — por ``source_url`` (migración 0029), por el historial de
JSONL archivados del loader (``--history-dir``, por defecto ``$RAW_DIR/processed`` o ``raw_data/processed`` del
checkout) y, para los embeddings de mayo–junio anteriores al historial, los estratos que la muestra re-vectorizada en
CPU mostró desactualizados (H-571). Idempotente: solo toca filas sin marca, y una fila ya re-vectorizada tiene
``source_url`` y no se vuelve a marcar. **Nunca borra** ni modifica el vector: solo ``image_embeddings.stale_since``.
El vectorizador (con 0029) re-vectoriza las marcadas, recalcula el centroide y limpia la marca; después,
``mark_photo_content`` re-clasifica solas las imágenes nuevas (mira ``processed_at``).

Se corre desde el checkout principal (los JSONL archivados no están en git).
"""

from __future__ import annotations

import json
import os
import time
from collections import Counter, defaultdict
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import connection, transaction

from saturation_engine.services import embedding_freshness as ef
from saturation_engine.workers.vectorizer_components.image_selector import select_images_for_product

#: Ritmo de la re-vectorización para el cálculo de tiempo (brief del orquestador, 2026-09-28): productos por hora del
#: vectorizador en GPU con productos de una foto. Los productos marcados de mayo–junio tienen hasta 3 fotos elegidas.
PRODUCTS_PER_HOUR = (15_000, 18_000)
#: Imágenes por hora en ciclos con trabajo (log del vectorizador del 2026-09-28 11:29–12:59: 12,376 imágenes en
#: 1,458 s de ciclo; docs/evidencia/2026-09-28-reembed.md §6).
IMAGES_PER_HOUR_BUSY = 30_500


def default_history_dir() -> Path:
    raw = os.environ.get("RAW_DIR")
    base = Path(raw) if raw else Path(settings.BASE_DIR) / "raw_data"
    return base / "processed"


class Command(BaseCommand):
    help = "Marca para re-vectorizar los embeddings de imagen de fotos que la fila ya no tiene (H-566)"

    def add_arguments(self, parser):
        mode = parser.add_mutually_exclusive_group(required=True)
        mode.add_argument("--dry-run", action="store_true", help="contar sin escribir")
        mode.add_argument("--apply", action="store_true", help="marcar stale_since (sin borrar nada)")
        parser.add_argument("--history-dir", default=None, help="JSONL archivados por el loader (raw_data/processed)")
        parser.add_argument("--mark", action="append", default=None, choices=ef.STRATA,
                            help="estrato a marcar (repetible); por defecto DEFAULT_MARK_STRATA")
        parser.add_argument("--limit-products", type=int, default=None,
                            help="marcar solo los primeros N productos (orden por product_id; prueba acotada)")
        parser.add_argument("--json-out", default=None)
        parser.add_argument("--ids-out", default=None, help="CSV image_id,product_id,stratum de lo que se marca")

    def handle(self, *args, **opts):
        t0 = time.perf_counter()
        strata_to_mark = tuple(opts["mark"] or ef.DEFAULT_MARK_STRATA)
        with connection.cursor() as cur:
            freshness = ef.has_freshness_columns(cur)
        if opts["apply"] and not freshness:
            raise CommandError("falta la migración 0029 (image_embeddings.source_url/stale_since): "
                               "py manage.py migrate saturation_engine 0029_image_embedding_freshness")

        hdir = Path(opts["history_dir"]) if opts["history_dir"] else default_history_dir()
        files = ef.archived_files(hdir) if hdir.is_dir() else []
        if not files:
            self.stderr.write(self.style.WARNING(
                f"Sin historial en {hdir}: los embeddings sin source_url quedan como desconocidos "
                "(córralo desde el checkout principal o pase --history-dir)"))
        hist = ef.build_url_history(files)
        self.stdout.write(f"Historial: {hist.files} archivos, {hist.records:,} registros, {len(hist.changes):,} filas "
                          f"(desde {hist.start}) en {time.perf_counter() - t0:.0f} s")

        with connection.cursor() as cur:
            rows = ef.fetch_embedding_rows(cur, with_freshness=freshness, only_unmarked=True)
            keys = ef.product_url_keys(cur)
            already = 0
            if freshness:
                cur.execute("SELECT count(*) FROM image_embeddings WHERE stale_since IS NOT NULL")
                already = cur.fetchone()[0]
        strata: dict[int, str] = {}
        for r in rows:
            v = ef.classify(r, hist.changes.get((r.product_id, r.position)), hist.start)
            strata[r.image_id] = ef.stratum(v, r, keys.get(r.product_id))
        by_stratum = Counter(strata.values())
        prods_by_stratum: dict[str, set] = defaultdict(set)
        for r in rows:
            prods_by_stratum[strata[r.image_id]].add(r.product_id)

        chosen = [r for r in rows if strata[r.image_id] in strata_to_mark]
        chosen.sort(key=lambda r: (r.product_id, r.position))
        if opts["limit_products"] is not None:
            keep = sorted({r.product_id for r in chosen})[: max(0, opts["limit_products"])]
            keep_set = set(keep)
            chosen = [r for r in chosen if r.product_id in keep_set]
        pids = sorted({r.product_id for r in chosen})
        images_to_download = self._images_to_download(chosen, pids)

        out = {
            "mode": "apply" if opts["apply"] else "dry-run",
            "freshness_columns": freshness,
            "history": {"dir": str(hdir), "files": hist.files, "records": hist.records,
                        "start_utc": hist.start.isoformat() if hist.start else None},
            "embeddings_unmarked": len(rows), "already_marked": already,
            "by_stratum": {s: {"images": by_stratum[s], "products": len(prods_by_stratum[s])}
                           for s in ef.STRATA if by_stratum[s]},
            "mark_strata": list(strata_to_mark), "limit_products": opts["limit_products"],
            "to_mark": {"images": len(chosen), "products": len(pids), "images_to_download": images_to_download,
                        "position0": sum(1 for r in chosen if r.position == 0)},
            "estimate_hours": {
                "by_products": [round(len(pids) / pph, 2) for pph in reversed(PRODUCTS_PER_HOUR)],
                "by_images_busy_cycles": round(images_to_download / IMAGES_PER_HOUR_BUSY, 2),
            },
        }
        for s in ef.STRATA:
            if by_stratum[s]:
                mark = "*" if s in strata_to_mark else " "
                self.stdout.write(f" {mark} {s:32s} {by_stratum[s]:>9,} imágenes  {len(prods_by_stratum[s]):>9,} "
                                  "productos")
        self.stdout.write(f"A marcar: {len(chosen):,} imágenes de {len(pids):,} productos "
                          f"({images_to_download:,} descargas del vectorizador); ya marcadas antes: {already:,}")
        est = out["estimate_hours"]
        self.stdout.write(f"Re-vectorización estimada: {est['by_products'][0]}–{est['by_products'][1]} h a "
                          f"{PRODUCTS_PER_HOUR[0]:,}–{PRODUCTS_PER_HOUR[1]:,} productos/h; "
                          f"{est['by_images_busy_cycles']} h a {IMAGES_PER_HOUR_BUSY:,} imágenes/h")

        if opts["ids_out"]:
            with open(opts["ids_out"], "w", encoding="utf-8") as fh:
                fh.write("image_id,product_id,position,stratum\n")
                for r in chosen:
                    fh.write(f"{r.image_id},{r.product_id},{r.position},{strata[r.image_id]}\n")
        written = 0
        if opts["apply"] and chosen:
            with transaction.atomic(), connection.cursor() as cur:
                written = ef.mark_stale(cur, [r.image_id for r in chosen])
            self.stdout.write(self.style.SUCCESS(f"Marcadas {written:,} imágenes (stale_since); nada borrado"))
        out["written"] = written
        out["seconds"] = round(time.perf_counter() - t0, 1)
        if opts["json_out"]:
            Path(opts["json_out"]).parent.mkdir(parents=True, exist_ok=True)
            with open(opts["json_out"], "w", encoding="utf-8") as fh:
                json.dump(out, fh, ensure_ascii=False, indent=2)
        return None

    @staticmethod
    def _images_to_download(chosen, pids) -> int:
        """Descargas que hará el vectorizador: las elegidas por ``image_selector`` más las marcadas no elegidas."""
        if not pids:
            return 0
        marked = defaultdict(set)
        for r in chosen:
            marked[r.product_id].add(r.image_id)
        with connection.cursor() as cur:
            cur.execute("SELECT id, product_id, url, position FROM product_images WHERE product_id = ANY(%s)",
                        (pids,))
            imgs = defaultdict(list)
            for iid, pid, url, pos in cur.fetchall():
                imgs[pid].append({"id": iid, "product_id": pid, "url": url, "position": pos})
        total = 0
        for pid in pids:
            sel = {i["id"] for i in select_images_for_product(imgs.get(pid, []))}
            total += len(sel | marked[pid])
        return total
