"""Vendibilidad ``vend-v1`` de los clústeres de un build (agente-senales; H-630…H-634, D-610…D-614, propuestas).

    py manage.py score_sellability --build cv2.8 --version vend-v1 --dry-run --json-out r.json   # sin escribir
    py manage.py score_sellability --build cv2.8 --version vend-v1                                # escribe
    py manage.py score_sellability --build cv2.8 --history-dir <raw_data/processed>               # otra carpeta
    py manage.py score_sellability --build cv2.8 --no-stock                                       # sin la señal 1
    py manage.py score_sellability --build cv2.8 --clear                                          # borra sellability_*

Lee el catálogo (solo lectura) y los JSONL archivados del scraper (``--history-dir``, por defecto
``$RAW_DIR/processed`` o ``raw_data/processed`` del checkout: córralo desde el checkout principal). Escribe solo las
columnas ``sellability_*`` de ``winners_v2`` del build (migración 0034), un ``UPDATE`` por lote; idempotente (cada
corrida recalcula todo). **No** cambia el orden ni los filtros de la API. Ver
``saturation_engine.services.winners_v2.sellability``.
"""

from __future__ import annotations

import json
import os
import time
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from saturation_engine.services.winners_v2 import sellability as sl


def default_history_dir() -> Path:
    raw = os.environ.get("RAW_DIR")
    base = Path(raw) if raw else Path(settings.BASE_DIR) / "raw_data"
    return base / "processed"


class Command(BaseCommand):
    help = "Vendibilidad vend-v1: columnas sellability_* de winners_v2 de un build (no cambia el orden de la API)."

    def add_arguments(self, parser):
        parser.add_argument("--build", required=True)
        # --version is the sellability version here: it replaces Django's own --version (as build_supplier_groups)
        parser.conflict_handler = parser._optionals.conflict_handler = "resolve"
        parser.add_argument("--version", dest="sell_version", default=sl.SELLABILITY_VERSION,
                            help=f"parámetros sellability_params/<versión>.json (defecto {sl.SELLABILITY_VERSION})")
        parser.add_argument("--history-dir", default=None, help="JSONL archivados por el loader (raw_data/processed)")
        parser.add_argument("--no-stock", action="store_true", help="no lee los JSONL: sellability_stock queda NULL")
        parser.add_argument("--batch-size", type=int, default=5000)
        parser.add_argument("--dry-run", action="store_true", help="calcula y muestra el resumen; no escribe")
        parser.add_argument("--clear", action="store_true", help="borra las columnas sellability_* del build")
        parser.add_argument("--json-out", default=None)

    def handle(self, *args, **opts):
        from saturation_engine.models import WinnerV2

        build = opts["build"]
        if not WinnerV2.objects.filter(build_version=build).exists():
            raise CommandError(f"build {build!r}: no hay filas en winners_v2")
        if opts["clear"]:
            n = 0 if opts["dry_run"] else sl.clear(build)
            self.stdout.write(self.style.SUCCESS(f"build {build}: sellability_* borrada en {n:,} filas"))
            return
        version = opts["sell_version"]
        try:
            params = sl.load_params(version)
        except FileNotFoundError as exc:
            raise CommandError(f"no hay parámetros para {version!r} en {sl.PARAMS_DIR}") from exc

        hdir = None
        if not opts["no_stock"]:
            hdir = Path(opts["history_dir"]) if opts["history_dir"] else default_history_dir()
            if not hdir.is_dir():
                self.stdout.write(self.style.WARNING(
                    f"{hdir} no existe: sin señal de stock (córralo desde el checkout principal o pase --history-dir)"))
                hdir = None

        def say(m):
            self.stdout.write(f"  {m}")

        t0 = time.monotonic()
        rows, stock_meta = sl.compute(build, history_dir=hdir, params=params, progress=say)
        deliverable = dict(WinnerV2.objects.filter(build_version=build).values_list("cluster_id", "is_deliverable"))
        summary = {"build": build, "version": version, "mode": "dry-run" if opts["dry_run"] else "write",
                   "stock": stock_meta, **sl.summarize(rows, {k: bool(v) for k, v in deliverable.items()})}
        summary["written"] = 0 if opts["dry_run"] else sl.persist(build, rows, version=version,
                                                                   batch_size=max(1, opts["batch_size"]),
                                                                   progress=say)
        summary["timing_s"] = round(time.monotonic() - t0, 1)
        self.stdout.write(json.dumps(summary, ensure_ascii=False, indent=2, default=str))
        if opts["json_out"]:
            out = Path(opts["json_out"])
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text(json.dumps(summary, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
        self.stdout.write(self.style.SUCCESS(
            f"build {build}: {version} — {len(rows):,} filas ({summary['timing_s']} s)"
            + ("" if opts["dry_run"] else f"; {summary['written']:,} escritas")))
