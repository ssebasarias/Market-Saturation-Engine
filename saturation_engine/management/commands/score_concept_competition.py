"""Competencia por concepto ``concepto-v1`` de los clústeres del explorador (D-518 (1), D-535; ``docs/winners-v2.md`` §17).

    py manage.py score_concept_competition --build cv2.7 --dry-run --json-out r.json   # medir sin escribir
    py manage.py score_concept_competition --build cv2.7                               # escribe solo concept_*
    py manage.py score_concept_competition --build cv2.8 --llm-terms terms.json        # con términos del LLM
    py manage.py score_concept_competition --build cv2.7 --clear                       # borra concept_* del build

Por clúster PRODUCT en alguna vista del explorador ``sat-v1`` (``--scope views``, por defecto): el concepto que un
dropshipper buscaría en Dropi (sustantivo + gancho, con sinónimos y variantes de escritura; reglas de
``concept_search.derive_concept`` o los términos del LLM de ``--llm-terms``) y cuántas identidades de proveedor lo
venden en **todo el catálogo activo** de hoy (no solo en el build). Solo lectura del catálogo; escribe
``concept_suppliers``, ``concept_listings``, ``concept_level``, ``concept_queries``, ``concept_version``,
``concept_breakdown`` y nada más (ni ``updated_at``). Un ``score_winners_v2 --rebuild`` recrea las filas: hay que
volver a correr este comando.

Memoria: el índice de búsqueda (≈ 250 MB para 226k listados) y la membresía del build; ``cv2.7``: ver la evidencia
2026-09-28-busqueda-concepto.
"""

from __future__ import annotations

import json
import time

from django.core.management.base import BaseCommand, CommandError

from saturation_engine.services.winners_v2 import concept_search as cs
from saturation_engine.services.winners_v2 import type_competition as tc


def _private_mb() -> str:
    try:
        import psutil

        info = psutil.Process().memory_info()
        return f"{getattr(info, 'private', info.rss) / 2**20:,.0f}"
    except Exception:  # pragma: no cover - psutil missing
        return "?"


class Command(BaseCommand):
    help = "Competencia por concepto (concepto-v1) de los clústeres del explorador; escribe solo concept_*."

    def add_arguments(self, parser):
        parser.add_argument("--build", required=True)
        parser.add_argument("--scope", choices=["views", "explorer", "deliverable"], default="views",
                            help="views: en alguna vista del explorador (defecto); explorer: todo k ≤ 4 puntuado por "
                                 "el explorador; deliverable: en una vista y con la compuerta de valor")
        parser.add_argument("--identity-version", default="auto",
                            help="auto (la del build si sigue en supplier_groups, si no la más reciente), none "
                                 "(cuentas) o una versión (sg-v2)")
        parser.add_argument("--llm-terms", default=None,
                            help="JSON {cluster_id: términos} de scripts/analysis/concept_llm_terms.py; esos clústeres "
                                 "se cuentan con los términos del LLM en vez de las reglas")
        parser.add_argument("--tau-sem", type=float, default=None,
                            help="recuperación semántica: también cuentan los listados con el sustantivo y coseno bge-m3 "
                                 f"de título ≥ τ al clúster aunque no tengan el gancho (defecto {cs.CONCEPT_V1['tau_sem']}; "
                                 "0 la apaga; carga ≈ 460 MB de vectores)")
        parser.add_argument("--dry-run", action="store_true")
        parser.add_argument("--clear", action="store_true", help="solo borra las columnas concept_* del build")
        parser.add_argument("--json-out", default=None)
        parser.add_argument("--dump", default=None,
                            help="JSON {cluster_id: [identidades, nivel, tipo, búsquedas]} de cada clúster medido")

    def handle(self, *args, **opts):
        build = opts["build"]
        if opts["clear"]:
            n = 0 if opts["dry_run"] else cs.clear(build)
            self.stdout.write(self.style.SUCCESS(f"build {build}: concept_* borradas en {n:,} filas"))
            return
        ident = opts["identity_version"]
        ident = tc.default_identity_version(build) if ident == "auto" else (None if ident == "none" else ident)
        llm = {}
        if opts["llm_terms"]:
            with open(opts["llm_terms"], encoding="utf-8") as fh:
                raw = json.load(fh)
            llm = {int(k): v for k, v in raw.items() if isinstance(v, dict) and v.get("sustantivo") is not None}

        def say(m):
            self.stdout.write(f"  {m} [{_private_mb()} MB]")

        t0 = time.monotonic()
        clusters = tc.query_clusters(build, opts["scope"])
        if not clusters:
            raise CommandError(f"build {build!r}: ningún clúster en el alcance {opts['scope']!r} (¿falta el "
                               "explorador? score_winners_v2 --explorer-only)")
        tau = cs.CONCEPT_V1["tau_sem"] if opts["tau_sem"] is None else (opts["tau_sem"] or None)
        cfg = {**cs.CONCEPT_V1, "tau_sem": tau}
        run = cs.measure(build, cfg, clusters=clusters, identity_version=ident, llm=llm, progress=say)
        view = dict(tc._rows("SELECT cluster_id, sat_view_m FROM winners_v2 WHERE build_version = %s "
                             "AND sat_view_m IS NOT NULL", [build]))
        deliv = dict(tc._rows("SELECT cluster_id, gate_passed FROM winners_v2 WHERE build_version = %s "
                              "AND sat_view_m IS NOT NULL", [build]))
        summary = {"build": build, "scope": opts["scope"], "identity_version": ident,
                   "config": cfg,
                   "measure": cs.summarize(run, view_m=view, deliverable=deliv)}
        if opts["dump"]:
            with open(opts["dump"], "w", encoding="utf-8") as fh:
                json.dump({c: [r["suppliers"], r["level"], r["breakdown"]["kind"], r["queries"]]
                           for c, r in run.results.items()}, fh, ensure_ascii=False)
        if opts["dry_run"]:
            summary["written"] = None
        else:
            t1 = time.monotonic()
            summary["written"] = cs.persist(build, run)
            summary["timing_s_persist"] = round(time.monotonic() - t1, 1)
        summary["timing_s_total"] = round(time.monotonic() - t0, 1)
        summary["peak_private_mb"] = _private_mb()
        self.stdout.write(json.dumps(summary, ensure_ascii=False, indent=2, default=str))
        if opts["json_out"]:
            with open(opts["json_out"], "w", encoding="utf-8") as fh:
                json.dump(summary, fh, ensure_ascii=False, indent=2, default=str)
        lv = summary["measure"]["all"]["levels"]
        self.stdout.write(self.style.SUCCESS(
            f"build {build}: {cs.CONCEPT_VERSION} en {summary['measure']['all']['n']:,} clústeres "
            f"(≤ 3: {lv['low']:,} · 4–6: {lv['mid']:,} · 7–12: {lv['high']:,} · > 12: {lv['saturated']:,} · "
            f"sin determinar {lv['unknown']:,})" + ("" if opts["dry_run"] else
                                                     f"; escritas {summary['written']['written']:,} filas")))
