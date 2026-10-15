"""Competencia por concepto ``concepto-v1`` de los clústeres del explorador (D-518 (1), D-535; ``docs/winners-v2.md`` §17).

    py manage.py score_concept_competition --build cv2.7 --dry-run --json-out r.json   # medir sin escribir
    py manage.py score_concept_competition --build cv2.7                               # escribe solo concept_*
    py manage.py score_concept_competition --build cv2.8 --llm-terms terms.json        # con términos del LLM
    py manage.py score_concept_competition --build cv2.7 --clear                       # borra concept_* del build
    py manage.py score_concept_competition --build cv2.9 --version concepto-v2 --top-exito 300         --llm-cache raw_data/concepto-v2/llm-cache-cv2.9.json                         # concepto-v2 en la cabeza

``concepto-v2`` (agente-concepto-v2, H-705…, D-685…; ``services/winners_v2/concept_v2.py``): búsquedas por función
del LLM (qwen3:8b) + juez de sustitutos, ≈ 15 s por clúster con la GPU libre, así que se mide solo en una lista de
clústeres (``--top-exito N``: los N primeros de ``?orden=exito``; ``--clusters``: ids). Escribe ``concept_*`` solo de
esos clústeres con ``concept_version = "concepto-v2"``; las demás filas conservan ``concepto-v1.1``. Volver a v1.1:
el comando sin ``--version`` (reescribe todas las filas del alcance) y después ``score_exito``.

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
from collections import Counter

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
        parser.conflict_handler = parser._optionals.conflict_handler = "resolve"  # Django's own --version
        parser.add_argument("--version", dest="concept_version", default=cs.CONCEPT_VERSION,
                            choices=[cs.CONCEPT_VERSION, "concepto-v2"])
        parser.add_argument("--top-exito", type=int, default=None,
                            help="concepto-v2: los N primeros clústeres de ?orden=exito del build")
        parser.add_argument("--clusters", default=None, help="ids separados por comas o archivo JSON/txt; con v1.1 mide y escribe solo esos (deshacer v2)")
        parser.add_argument("--llm-cache", default=None, help="concepto-v2: JSON con las respuestas del LLM (reanudable)")
        parser.add_argument("--model", default=None, help="concepto-v2: modelo de Ollama (defecto qwen3:8b)")
        parser.add_argument("--write-rule", choices=["raise", "all"], default="raise",
                            help="concepto-v2: raise (defecto, D-686) escribe solo los clústeres que v2 da high o "
                                 "saturated y deja v1.1 en los demás; all escribe todos los medidos")
        parser.add_argument("--from-dump", default=None,
                            help="concepto-v2: no mide; escribe los resultados de un --dump anterior")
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
        if opts["concept_version"] == "concepto-v2":
            return self._v2(build, ident, opts)
        llm = {}
        if opts["llm_terms"]:
            with open(opts["llm_terms"], encoding="utf-8") as fh:
                raw = json.load(fh)
            llm = {int(k): v for k, v in raw.items() if isinstance(v, dict) and v.get("sustantivo") is not None}

        def say(m):
            self.stdout.write(f"  {m} [{_private_mb()} MB]")

        t0 = time.monotonic()
        clusters = tc.query_clusters(build, opts["scope"])
        only = self._cluster_list(opts["clusters"]) if opts["clusters"] else None
        if only is not None:  # v1.1 on a list (e.g. undo concepto-v2 there): only those rows are written
            clusters = [c for c in clusters if c in set(only)]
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
            summary["written"] = cs.persist(build, run, only_measured=only is not None)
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

    @staticmethod
    def _cluster_list(raw: str) -> list[int]:
        """Ids separated by commas, or a JSON list / whitespace-separated text file."""
        from pathlib import Path

        if Path(raw).exists():
            txt = Path(raw).read_text(encoding="utf-8")
            return [int(x) for x in (json.loads(txt) if txt.strip().startswith("[") else txt.split())]
        return [int(x) for x in raw.split(",") if x.strip()]

    def _v2(self, build: str, ident, opts) -> None:
        from pathlib import Path

        from saturation_engine.services.winners_v2 import concept_v2 as cv

        def say(m):
            self.stdout.write(f"  {m} [{_private_mb()} MB]")

        t0 = time.monotonic()
        clusters: list[int] = self._cluster_list(opts["clusters"]) if opts["clusters"] else []
        if opts["top_exito"]:
            head = cv.exito_head(build, int(opts["top_exito"]))
            say(f"cabeza de ?orden=exito: {len(head):,} clústeres")
            clusters += [c for c in head if c not in set(clusters)]
        if not clusters and not opts["from_dump"]:
            raise CommandError("concepto-v2 necesita --top-exito N, --clusters o --from-dump")
        cfg = dict(cv.CONCEPT_V2)
        if opts["model"]:
            cfg["model"] = opts["model"]
        llm = cv.CachedLLM(opts["llm_cache"], cfg["model"])
        if opts["from_dump"]:
            with open(opts["from_dump"], encoding="utf-8") as fh:
                res = {int(c): r for c, r in json.load(fh).items()}
            clusters = clusters or list(res)
        else:
            res = cv.measure(build, clusters, llm, cfg, identity_version=ident, progress=say)
        lv = Counter(r["level"] for r in res.values())
        summary = {"build": build, "version": cfg["version"], "identity_version": ident, "clusters": len(clusters),
                   "measured": len(res), "llm_calls": llm.calls,
                   "levels": {k: lv.get(k, 0) for k in cs.LEVELS},
                   "config": {k: v for k, v in cfg.items() if not callable(v)}}
        if opts["dump"]:
            with open(opts["dump"], "w", encoding="utf-8") as fh:
                json.dump({str(c): r for c, r in res.items()}, fh, ensure_ascii=False)
        keep = cv.write_selection(res, opts["write_rule"])
        summary["write_rule"] = opts["write_rule"]
        summary["to_write"] = len(keep)
        summary["written"] = None if opts["dry_run"] else cv.persist(build, keep, cfg)
        summary["timing_s_total"] = round(time.monotonic() - t0, 1)
        if opts["json_out"]:
            with open(opts["json_out"], "w", encoding="utf-8") as fh:
                json.dump(summary, fh, ensure_ascii=False, indent=2, default=str)
        self.stdout.write(json.dumps(summary, ensure_ascii=False, indent=2, default=str))
        self.stdout.write(self.style.SUCCESS(
            f"build {build}: concepto-v2 en {len(res):,} de {len(clusters):,} clústeres "
            f"(≤ 3: {lv.get('low', 0):,} · 4–6: {lv.get('mid', 0):,} · 7–12: {lv.get('high', 0):,} · "
            f"> 12: {lv.get('saturated', 0):,})" + ("" if opts["dry_run"] else
                                                  f"; escritas {len(keep):,} filas (regla {opts['write_rule']})")))
