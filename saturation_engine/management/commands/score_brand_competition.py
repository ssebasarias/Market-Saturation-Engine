"""Competencia por marca o nombre propio ``marca-v1`` de los clústeres de un build (D-524, D-560…D-564; agente-marca).

    py manage.py score_brand_competition --build cv2.8 --dry-run --json-out r.json   # medir sin escribir
    py manage.py score_brand_competition --build cv2.8                               # escribe solo brand_*
    py manage.py score_brand_competition --build cv2.8 --clear                       # borra brand_* del build

Por clúster PRODUCT con la compuerta de valor aprobada (``--scope gate``, por defecto: los cuatro mejores niveles de la
vista «todos», D-530): el nombre propio o de modelo del título («truly», «rainbow light», «g-shock») y cuántas
identidades de proveedor (``sg-v2``) venden el producto con ese nombre en **todo el catálogo activo** de hoy, contando
solo los listados coherentes con el clúster (coseno bge-m3 del título ≥ τ) y que llevan el uso del producto
(``brand_search``). Solo lectura del catálogo; escribe ``brand_phrase``, ``brand_suppliers``, ``brand_listings``,
``brand_version`` y ``brand_breakdown`` y nada más (ni ``updated_at``). Idempotente: una segunda corrida escribe lo
mismo y deja en NULL las filas del build que ya no se miden. Un ``score_winners_v2 --rebuild`` recrea las filas: hay
que volver a correr este comando.

Memoria: el catálogo (≈ 230k títulos), las claves de los candidatos y los vectores de título de los listados que
casan (float16); ``cv2.8``: ver la evidencia 2026-09-28-competencia-marca.
"""

from __future__ import annotations

import json
import time

from django.core.management.base import BaseCommand, CommandError

from saturation_engine.services.winners_v2 import brand_search as bs
from saturation_engine.services.winners_v2 import type_competition as tc


def _private_mb() -> str:
    try:
        import psutil

        info = psutil.Process().memory_info()
        return f"{getattr(info, 'private', info.rss) / 2**20:,.0f}"
    except Exception:  # pragma: no cover - psutil missing
        return "?"


def _levels(build: str) -> tuple[dict, dict]:
    """Level of the default list without the brand (D-530 rule) and ``n_suppliers`` of every winner of the build."""
    rows = tc._rows("SELECT cluster_id, gate_passed, sat_view_m, n_suppliers FROM winners_v2 WHERE build_version = %s",
                    [build])
    lv = {}
    for cid, gate, vm, _ in rows:
        lv[int(cid)] = ("descartable" if not gate else "muy_baja" if vm == 1 else "baja" if vm == 2
                        else "media" if vm in (3, 4) else "alta")
    return lv, {int(c): k for c, _, _, k in rows}


class Command(BaseCommand):
    help = "Competencia por marca o nombre propio (marca-v1) de los clústeres de un build; escribe solo brand_*."

    def add_arguments(self, parser):
        parser.add_argument("--build", required=True)
        parser.add_argument("--scope", choices=["gate", "explorer", "all"], default="gate",
                            help="gate: compuerta de valor aprobada (defecto); explorer: todo k ≤ 4 puntuado por el "
                                 "explorador; all: todo el build")
        parser.add_argument("--identity-version", default="auto",
                            help="auto (la del build si sigue en supplier_groups, si no la más reciente), none "
                                 "(cuentas) o una versión (sg-v2)")
        parser.add_argument("--tau", type=float, default=None,
                            help=f"coseno bge-m3 mínimo de un listado al representante (defecto {bs.BRAND_V1['tau']})")
        parser.add_argument("--lexicon", default=None, help="léxico JSON (defecto: el de brand_search)")
        parser.add_argument("--dry-run", action="store_true")
        parser.add_argument("--clear", action="store_true", help="solo borra las columnas brand_* del build")
        parser.add_argument("--json-out", default=None)
        parser.add_argument("--dump", default=None,
                            help="JSON {cluster_id: [frase, identidades, léxicas, coherentes, bloqueado por uso]}")

    def handle(self, *args, **opts):
        build = opts["build"]
        if opts["clear"]:
            n = 0 if opts["dry_run"] else bs.clear(build)
            self.stdout.write(self.style.SUCCESS(f"build {build}: brand_* borradas en {n:,} filas"))
            return
        ident = opts["identity_version"]
        ident = tc.default_identity_version(build) if ident == "auto" else (None if ident == "none" else ident)
        cfg = dict(bs.BRAND_V1)
        if opts["tau"] is not None:
            cfg["tau"] = float(opts["tau"])

        def say(m):
            self.stdout.write(f"  {m} [{_private_mb()} MB]")

        t0 = time.monotonic()
        clusters = bs.query_clusters(build, opts["scope"])
        if not clusters:
            raise CommandError(f"build {build!r}: ningún clúster en el alcance {opts['scope']!r} (¿falta el "
                               "explorador? score_winners_v2 --explorer-only)")
        lex = bs.Lexicon.load(opts["lexicon"]) if opts["lexicon"] else bs.Lexicon.load()
        run = bs.measure(build, cfg, clusters=clusters, identity_version=ident, lexicon=lex, progress=say)
        levels, ks = _levels(build)
        summary = {"build": build, "scope": opts["scope"], "identity_version": ident, "config": cfg,
                   "measure": bs.summarize(run, levels=levels, n_suppliers=ks)}
        if opts["dump"]:
            with open(opts["dump"], "w", encoding="utf-8") as fh:
                json.dump({c: [r["phrase"], r["suppliers"], r["breakdown"].get("lexical_suppliers"),
                               r["breakdown"].get("coherent_suppliers"), r["breakdown"].get("use_blocked")]
                           for c, r in run.results.items()}, fh, ensure_ascii=False)
        if opts["dry_run"]:
            summary["written"] = None
        else:
            t1 = time.monotonic()
            summary["written"] = bs.persist(build, run)
            summary["timing_s_persist"] = round(time.monotonic() - t1, 1)
        summary["timing_s_total"] = round(time.monotonic() - t0, 1)
        summary["peak_private_mb"] = _private_mb()
        self.stdout.write(json.dumps(summary, ensure_ascii=False, indent=2, default=str))
        if opts["json_out"]:
            with open(opts["json_out"], "w", encoding="utf-8") as fh:
                json.dump(summary, fh, ensure_ascii=False, indent=2, default=str)
        m = summary["measure"]
        self.stdout.write(self.style.SUCCESS(
            f"build {build}: {bs.BRAND_VERSION} en {m['measured']:,} clústeres; con nombre {m['with_name']:,} "
            f"(≥ 3 identidades: {m['suppliers']['3-4'] + m['suppliers']['5-12'] + m['suppliers']['>12']:,}); "
            f"cambian de nivel {m.get('level_moves_total', 0):,}"
            + ("" if opts["dry_run"] else f"; escritas {summary['written']['written']:,} filas")))
