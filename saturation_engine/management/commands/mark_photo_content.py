"""Marca por imagen si la foto muestra el producto (tabla ``photo_content``; H-537, D-545 propuesta).

    py manage.py mark_photo_content                       # detector por defecto (foto-siglip-lr-v1), solo lo pendiente
    py manage.py mark_photo_content --dry-run             # cuenta lo pendiente, no escribe
    py manage.py mark_photo_content --rescore             # vuelve a clasificar todo (p. ej. otro umbral)
    py manage.py mark_photo_content --summary             # solo el resumen de la versión

Sin descargas ni modelo: aplica en PostgreSQL (pgvector) el vector del detector
(``services/photo_detectors/<versión>.json``) a cada embedding visual guardado en ``image_embeddings``. Idempotente:
solo escribe las imágenes sin fila de la versión o cuyo embedding cambió (``processed_at``), así que puede correr
detrás del vectorizador. Escribe **solo** ``photo_content``. La compuerta ``sin_foto`` de ``ranking-v4f`` la lee.
"""

from __future__ import annotations

import json

from django.core.management.base import BaseCommand, CommandError

from saturation_engine.services import photo_content as pc


class Command(BaseCommand):
    help = "Clasifica por imagen si la foto muestra el producto (detector SigLIP texto-imagen, sin descarga)"

    def add_arguments(self, parser):
        parser.add_argument("--detector", default=pc.DEFAULT_DETECTOR,
                            help=f"versión del detector (default {pc.DEFAULT_DETECTOR}; archivos en photo_detectors/)")
        parser.add_argument("--rescore", action="store_true", help="volver a clasificar todas las imágenes")
        parser.add_argument("--dry-run", action="store_true", help="contar lo pendiente sin escribir")
        parser.add_argument("--summary", action="store_true", help="solo imprimir el resumen de la versión")
        parser.add_argument("--chunk", type=int, default=50000, help="image_id por sentencia (default 50000)")
        parser.add_argument("--json-out", default=None, help="escribir el resumen como JSON aquí")

    def handle(self, *args, **opts):
        try:
            det = pc.load_detector(opts["detector"])
        except ValueError as exc:
            raise CommandError(str(exc)) from exc
        if not pc.table_available():
            raise CommandError("faltan las tablas photo_content / image_embeddings (migrate saturation_engine 0028)")
        out: dict = {"detector": det.version, "threshold": det.threshold,
                     "embedding_model_version": det.embedding_model_version}
        if not opts["summary"]:
            self.stdout.write(f"Detector {det.version} (umbral {det.threshold:g}) sobre image_embeddings "
                              f"{det.embedding_model_version}{' [dry-run]' if opts['dry_run'] else ''}")
            out["mark"] = pc.mark_images(det, rescore=opts["rescore"], chunk=max(1000, opts["chunk"]),
                                         dry_run=opts["dry_run"], log=self.stdout.write)
            m = out["mark"]
            self.stdout.write(f"Pendientes {m['pending']:,}; escritas {m['written']:,}; huérfanas borradas "
                              f"{m['orphans_deleted']:,} ({m['seconds']} s)")
        out["summary"] = pc.summary(det.version)
        s = out["summary"]
        share = (s["images_not_product"] / s["images"]) if s["images"] else 0.0
        self.stdout.write(self.style.SUCCESS(
            f"{det.version}: {s['images']:,} imágenes clasificadas, {s['images_not_product']:,} no muestran el "
            f"producto ({share:.1%}); {s['products']:,} productos, {s['products_without_real_photo']:,} sin ninguna "
            f"foto real"))
        if opts["json_out"]:
            with open(opts["json_out"], "w", encoding="utf-8") as fh:
                json.dump(out, fh, ensure_ascii=False, indent=2)
