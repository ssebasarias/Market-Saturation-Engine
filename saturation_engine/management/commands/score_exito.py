"""Orden «éxito» ``exito-v0`` de los clústeres de un build (agente-exito; H-665…H-669, D-645…D-649, propuestas).

    py manage.py score_exito --build cv2.9 --dry-run --json-out r.json   # calcula y resume; no escribe
    py manage.py score_exito --build cv2.9                               # escribe exito_* (idempotente)
    py manage.py score_exito --build cv2.9 --clear                       # borra exito_*

Lee ``winners_v2`` + ``clusters_v2`` del build (solo columnas ya calculadas: categoría, costo, ``sellability_*``,
``type_kind``, ``concept_level``, nivel de saturación, marca, vigencia) y los parámetros
``services/exito_params/<versión>.json`` (escritos por ``scripts/analysis/exito_modelo.py`` con los votos). Escribe
solo ``exito_score``, ``exito_version`` y ``exito_breakdown`` (migración 0036), un ``UPDATE`` por lote. No cambia el
orden por defecto de la API: ``?orden=exito`` lo usa. Sin GPU, sin Ollama, sin embeddings.
"""

from __future__ import annotations

import json
import time
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError

from saturation_engine.services.winners_v2 import exito as ex


class Command(BaseCommand):
    help = "Orden «éxito» exito-v0: columnas exito_* de winners_v2 de un build (no cambia el orden por defecto)."

    def add_arguments(self, parser):
        parser.add_argument("--build", required=True)
        parser.conflict_handler = parser._optionals.conflict_handler = "resolve"
        parser.add_argument("--version", dest="exito_version", default=ex.EXITO_DEFAULT,
                            help=f"parámetros exito_params/<versión>.json (defecto {ex.EXITO_DEFAULT})")
        parser.add_argument("--batch-size", type=int, default=5000)
        parser.add_argument("--dry-run", action="store_true", help="calcula y muestra el resumen; no escribe")
        parser.add_argument("--clear", action="store_true", help="borra las columnas exito_* del build")
        parser.add_argument("--json-out", default=None)

    def handle(self, *args, **opts):
        from saturation_engine.models import WinnerV2

        build = opts["build"]
        if not WinnerV2.objects.filter(build_version=build).exists():
            raise CommandError(f"build {build!r}: no hay filas en winners_v2")
        if opts["clear"]:
            n = 0 if opts["dry_run"] else ex.clear(build)
            self.stdout.write(self.style.SUCCESS(f"build {build}: exito_* borrada en {n:,} filas"))
            return
        version = opts["exito_version"]
        try:
            params = ex.load_params(version)
        except FileNotFoundError as exc:
            raise CommandError(f"no hay parámetros para {version!r} en {ex.PARAMS_DIR}") from exc

        t0 = time.monotonic()
        rows = ex.compute(build, params)
        sc = sorted(r.score for r in rows)

        def q(p):
            return sc[min(len(sc) - 1, int(p * (len(sc) - 1) + 0.5))] if sc else None

        summary = {"build": build, "version": version, "kind": params.get("kind"), "set": params.get("set"),
                   "mode": "dry-run" if opts["dry_run"] else "write", "rows": len(rows),
                   "score_p10_p50_p90_max": [q(0.1), q(0.5), q(0.9), sc[-1] if sc else None]}
        say = (lambda m: self.stdout.write(f"  {m}"))
        summary["written"] = 0 if opts["dry_run"] else ex.persist(build, rows, version=version,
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
