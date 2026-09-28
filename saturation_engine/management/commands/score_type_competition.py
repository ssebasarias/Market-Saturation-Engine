"""Competencia del tipo de producto ``tipo-v1`` de los clústeres del explorador (D-472 (c), ``docs/winners-v2.md`` §15).

    py manage.py score_type_competition --build cv2.7 --dry-run --json-out r.json   # medir sin escribir
    py manage.py score_type_competition --build cv2.7                                # escribe solo type_* de winners_v2
    py manage.py score_type_competition --build cv2.8 --scope explorer               # también los k ≤ 4 fuera de vistas
    py manage.py score_type_competition --build cv2.7 --clear                        # borra type_* del build

Por clúster PRODUCT en alguna vista del explorador ``sat-v1`` (``--scope views``, por defecto): identidades de proveedor
que venden productos del mismo tipo = listados vendibles del build con el mismo sustantivo principal y coseno bge-m3 de
título ≥ ``--tau-noun`` al centroide del clúster, o coseno ≥ ``--tau-any`` (``type_competition``). Solo lectura del
catálogo; escribe ``type_suppliers``, ``type_listings``, ``type_level``, ``type_version``, ``type_breakdown`` y nada más
(ni ``updated_at``). No depende de la puntuación: un ``score_winners_v2`` que actualiza filas las conserva; uno con
``--rebuild`` recrea las filas y hay que volver a correr este comando. Necesita el explorador del build
(``score_winners_v2 --explorer`` / ``--explorer-only``) para ``--scope views``.

Memoria: ≈ 2 KB por clúster medido (centroides float16) + un trozo de 8,192 listados; ``cv2.7`` (61,303 clústeres):
pico medido en la evidencia 2026-09-28-competencia-tipo.
"""

from __future__ import annotations

import json
import time

from django.core.management.base import BaseCommand, CommandError

from saturation_engine.services.winners_v2 import type_competition as tc


def _private_mb() -> str:
    """Private memory of this process (psutil), for the progress lines; "?" without psutil."""
    try:
        import psutil

        info = psutil.Process().memory_info()
        return f"{getattr(info, 'private', info.rss) / 2**20:,.0f}"
    except Exception:  # pragma: no cover - psutil missing
        return "?"


class Command(BaseCommand):
    help = "Competencia del tipo de producto (tipo-v1) de los clústeres del explorador; escribe solo type_*."

    def add_arguments(self, parser):
        parser.add_argument("--build", required=True)
        parser.add_argument("--scope", choices=["views", "explorer", "deliverable"], default="views",
                            help="views: en alguna vista del explorador (defecto); explorer: todo k ≤ 4 puntuado por "
                                 "el explorador; deliverable: en una vista y con la compuerta de valor")
        parser.add_argument("--tau-noun", type=float, default=None, help=f"defecto {tc.TYPE_V1['tau_noun']}")
        parser.add_argument("--tau-any", type=float, default=None, help=f"defecto {tc.TYPE_V1['tau_any']}")
        parser.add_argument("--low-max", type=int, default=None, help=f"defecto {tc.TYPE_V1['low_max']}")
        parser.add_argument("--mid-max", type=int, default=None, help=f"defecto {tc.TYPE_V1['mid_max']}")
        parser.add_argument("--identity-version", default="auto",
                            help="auto (la del build si sigue en supplier_groups, si no la más reciente), none "
                                 "(cuentas) o una versión (sg-v2)")
        parser.add_argument("--dry-run", action="store_true")
        parser.add_argument("--clear", action="store_true", help="solo borra las columnas type_* del build")
        parser.add_argument("--json-out", default=None)

    def handle(self, *args, **opts):
        build = opts["build"]
        if opts["clear"]:
            n = 0 if opts["dry_run"] else tc.clear(build)
            self.stdout.write(self.style.SUCCESS(f"build {build}: type_* borradas en {n:,} filas"))
            return
        try:
            cfg = tc.get_config(tau_noun=opts["tau_noun"], tau_any=opts["tau_any"], low_max=opts["low_max"],
                                mid_max=opts["mid_max"])
        except ValueError as exc:
            raise CommandError(str(exc)) from exc
        ident = opts["identity_version"]
        ident = None if ident == "none" else ident

        def say(m):
            self.stdout.write(f"  {m} [{_private_mb()} MB]")

        t0 = time.monotonic()
        clusters = tc.query_clusters(build, opts["scope"])
        if not clusters:
            raise CommandError(f"build {build!r}: ningún clúster en el alcance {opts['scope']!r} (¿falta el "
                               "explorador? score_winners_v2 --explorer-only)")
        run = tc.measure(build, cfg, clusters=clusters, identity_version=ident, progress=say)
        view = dict(tc._rows("SELECT w.cluster_id, w.sat_view_m FROM winners_v2 w JOIN clusters_v2 c "
                             "ON c.cluster_id = w.cluster_id WHERE c.build_version = %s AND w.sat_view_m IS NOT NULL",
                             [build]))
        deliv = dict(tc._rows("SELECT w.cluster_id, w.gate_passed FROM winners_v2 w JOIN clusters_v2 c "
                              "ON c.cluster_id = w.cluster_id WHERE c.build_version = %s AND w.sat_view_m IS NOT NULL",
                              [build]))
        summary = {"build": build, "scope": opts["scope"], "config": {k: v for k, v in cfg.items()},
                   "measure": tc.summarize(run, view_m=view, deliverable=deliv)}
        summary["measure"]["by_view_all"] = tc.summarize(run, view_m=view)["by_view"]
        if opts["dry_run"]:
            summary["written"] = None
        else:
            t1 = time.monotonic()
            summary["written"] = tc.persist(build, run)
            summary["timing_s_persist"] = round(time.monotonic() - t1, 1)
        summary["timing_s_total"] = round(time.monotonic() - t0, 1)
        self.stdout.write(json.dumps(summary, ensure_ascii=False, indent=2, default=str))
        if opts["json_out"]:
            with open(opts["json_out"], "w", encoding="utf-8") as fh:
                json.dump(summary, fh, ensure_ascii=False, indent=2, default=str)
        lv = summary["measure"]["all"]["levels"]
        self.stdout.write(self.style.SUCCESS(
            f"build {build}: {tc.TYPE_VERSION} en {summary['measure']['all']['n']:,} clústeres "
            f"(baja {lv['low']:,} · media {lv['mid']:,} · alta {lv['high']:,} · sin determinar {lv['unknown']:,})"
            + ("" if opts["dry_run"] else f"; escritas {summary['written']['written']:,} filas")))
