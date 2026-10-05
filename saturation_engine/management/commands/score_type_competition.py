"""Competencia del tipo de producto ``tipo-v1`` de los clústeres del explorador (D-472 (c), ``docs/winners-v2.md`` §15).

    py manage.py score_type_competition --build cv2.7 --dry-run --json-out r.json   # medir sin escribir
    py manage.py score_type_competition --build cv2.7                                # escribe solo type_* de winners_v2
    py manage.py score_type_competition --build cv2.8 --scope explorer               # también los k ≤ 4 fuera de vistas
    py manage.py score_type_competition --build cv2.7 --clear                        # borra type_* del build
    py manage.py score_type_competition --build cv2.8 --type-version tipo-v2 --dry-run   # tipo-v2 sin escribir
    py manage.py score_type_competition --build cv2.8 --type-version tipo-v2             # tipo-v2 sobre el tipo-v1 guardado
    py manage.py score_type_competition --build cv2.8 --type-version tipo-v2 --undo      # vuelve a los valores de tipo-v1

``--type-version tipo-v2`` (``--version`` es la opción de Django) (agente-catalogo-2, 30 sep; ``services/winners_v2/variety.py``): líneas de variedad de un mismo
proveedor, familias de variedad por vocabulario e insumos B2B (``type_kind = 'insumo'``) sobre los ``type_*`` de
``tipo-v1`` ya escritos (si el build no tiene ninguno, mide primero ``tipo-v1``). Solo cambia ``type_kind``,
``type_group``, ``type_version`` y ``type_breakdown``; guarda los valores de ``tipo-v1`` en ``type_breakdown.v1``, así que
repetirlo da lo mismo (idempotente) y ``--undo`` los restaura.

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
from saturation_engine.services.winners_v2 import variety as tv2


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
        parser.add_argument("--type-version", choices=[tc.TYPE_VERSION, tv2.TYPE_VERSION_V2, tv2.TYPE_VERSION_V21], default=tc.TYPE_VERSION,
                            help="tipo-v1 (defecto): mide la competencia del tipo; tipo-v2: líneas de variedad e "
                                 "insumos sobre el tipo-v1 guardado")
        parser.add_argument("--undo", action="store_true", help="con --type-version tipo-v2: restaura los valores de tipo-v1")
        parser.add_argument("--line-min-models", type=int, default=None,
                            help=f"tipo-v2: listados de una línea (defecto {tv2.TYPE_V2['line_min_models']})")

    def handle(self, *args, **opts):
        build = opts["build"]
        if opts["type_version"] in tv2.TYPE_CONFIGS:
            return self._handle_v2(build, opts)
        if opts["undo"]:
            raise CommandError("--undo va con --type-version tipo-v2")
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

    def _handle_v2(self, build: str, opts: dict) -> None:
        def say(m):
            self.stdout.write(f"  {m} [{_private_mb()} MB]")

        if opts["undo"]:
            n = {"restored": 0} if opts["dry_run"] else tv2.undo(build)
            self.stdout.write(self.style.SUCCESS(f"build {build}: tipo-v1 restaurado en {n['restored']:,} filas"))
            return
        t0 = time.monotonic()
        measured = tc._rows("SELECT count(*) FROM winners_v2 WHERE build_version = %s AND type_version IS NOT NULL",
                            [build])[0][0]
        if not measured:
            # tipo-v2 se apoya en los grupos de tipo-v1: sin ellos, se mide primero tipo-v1 (vistas del explorador)
            say(f"build {build}: sin tipo-v1; se mide primero")
            if not opts["dry_run"]:
                clusters = tc.query_clusters(build, opts["scope"])
                if clusters:
                    ident = opts["identity_version"]
                    run1 = tc.measure(build, tc.get_config(), clusters=clusters,
                                      identity_version=None if ident == "none" else ident, progress=say)
                    tc.persist(build, run1)
        cfg = dict(tv2.TYPE_CONFIGS[opts["type_version"]])
        if opts["line_min_models"]:
            cfg["line_min_models"] = int(opts["line_min_models"])
        ident = opts["identity_version"]
        run = tv2.measure(build, cfg, identity_version=None if ident == "none" else ident, progress=say)
        gate = dict(tc._rows("SELECT cluster_id, gate_passed FROM winners_v2 WHERE build_version = %s", [build]))
        summary = {"build": build, "config": cfg, "measure": tv2.summarize(run, gate=gate)}
        if opts["dry_run"]:
            summary["written"] = None
        else:
            t1 = time.monotonic()
            summary["written"] = tv2.apply(run)
            summary["timing_s_apply"] = round(time.monotonic() - t1, 1)
        summary["timing_s_total"] = round(time.monotonic() - t0, 1)
        self.stdout.write(json.dumps(summary, ensure_ascii=False, indent=2, default=str))
        if opts["json_out"]:
            with open(opts["json_out"], "w", encoding="utf-8") as fh:
                json.dump(summary, fh, ensure_ascii=False, indent=2, default=str)
        td = summary["measure"]["transitions_deliverable"]
        self.stdout.write(self.style.SUCCESS(
            f"build {build}: {cfg['version']} en {len(run.decisions):,} ganadores; entregables que cambian: "
            + ", ".join(f"{k} {v:,}" for k, v in td.items() if k.split(" → ")[0] != k.split(" → ")[1])
            + ("" if opts["dry_run"] else f"; escritas {summary['written']['written']:,} filas")))
