"""Señal de vigencia del censo ``vig-v1`` de los clústeres de un build (agente-vigencia; H-544, D-565…D-569).

    py manage.py mark_vigencia --build cv2.8 --dry-run --json-out r.json          # cuenta sin escribir
    py manage.py mark_vigencia --build cv2.8                                       # escribe last_seen_max/vigencia
    py manage.py mark_vigencia --build cv2.8 --cutoff 2026-09-25T00:00:00-05:00    # corte explícito (es el defecto)
    py manage.py mark_vigencia --build cv2.8 --clear                               # borra vigencia_* del build

Idempotente: un solo ``UPDATE`` por lote de ``--batch-size`` clústeres (agregación en SQL sobre
``cluster_membership_v2`` + ``products``, no fila por fila); correrlo de nuevo recalcula desde el catálogo de hoy,
no depende de la marca anterior. Solo escribe ``last_seen_max``, ``vigencia`` y ``vigencia_version`` de
``winners_v2`` (migración 0031); no toca otras columnas ni otros builds. Ver
``saturation_engine.services.winners_v2.vigencia``.
"""

from __future__ import annotations

import json
import time
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError

from saturation_engine.services.winners_v2 import vigencia as vg


class Command(BaseCommand):
    help = "Señal de vigencia del censo (vig-v1): last_seen_max y vigencia de winners_v2 de un build."

    def add_arguments(self, parser):
        parser.add_argument("--build", required=True)
        parser.add_argument("--cutoff", default=None,
                            help=f"ISO-8601 con zona; por defecto {vg.DEFAULT_CUTOFF.isoformat()} (H-544: inicio "
                                 "de las pasadas deep del scraper)")
        parser.add_argument("--batch-size", type=int, default=5000, help="cluster_id por UPDATE (defecto 5000)")
        parser.add_argument("--dry-run", action="store_true", help="calcula y muestra el reporte; no escribe")
        parser.add_argument("--clear", action="store_true", help="borra last_seen_max/vigencia/vigencia_version")
        parser.add_argument("--json-out", default=None)

    def handle(self, *args, **opts):
        build = opts["build"]
        from saturation_engine.models import WinnerV2

        if not WinnerV2.objects.filter(build_version=build).exists():
            raise CommandError(f"build {build!r}: no hay filas en winners_v2")

        if opts["clear"]:
            n = 0 if opts["dry_run"] else vg.clear(build)
            self.stdout.write(self.style.SUCCESS(f"build {build}: vigencia_* borrada en {n:,} filas"))
            return

        cutoff = vg.DEFAULT_CUTOFF
        if opts["cutoff"]:
            try:
                cutoff = vg.parse_cutoff(opts["cutoff"])
            except ValueError as exc:
                raise CommandError(str(exc)) from exc
        batch_size = max(1, int(opts["batch_size"]))

        def say(m):
            self.stdout.write(f"  {m}")

        t0 = time.monotonic()
        if opts["dry_run"]:
            by = vg.dry_run_counts(build, cutoff)
            summary = {"build": build, "cutoff": cutoff.isoformat(), "version": vg.VIGENCIA_VERSION,
                      "mode": "dry-run", "written": 0, **by}
        else:
            summary = vg.persist(build, cutoff, batch_size=batch_size, progress=say)
        summary["timing_s"] = round(time.monotonic() - t0, 1)

        self.stdout.write(json.dumps(summary, ensure_ascii=False, indent=2, default=str))
        if opts["json_out"]:
            out = Path(opts["json_out"])
            out.parent.mkdir(parents=True, exist_ok=True)
            with open(out, "w", encoding="utf-8") as fh:
                json.dump(summary, fh, ensure_ascii=False, indent=2, default=str)
        tot = summary["total"]
        self.stdout.write(self.style.SUCCESS(
            f"build {build}: {vg.VIGENCIA_VERSION} — vista {tot['vista']:,} · sin_ver_censo {tot['sin_ver_censo']:,} "
            f"· sin medir {tot['none']:,} de {tot['total']:,} ({summary['timing_s']} s)"
            + ("" if opts["dry_run"] else f"; {summary['written']:,} filas escritas")))
