"""Benchmark de D-246: enriquecimiento dentro de ``build_candidate_pairs`` frente a ``UPDATE`` posterior.

Solo lectura sobre las tablas compartidas: construye los pares de los primeros ``--limit`` productos en
memoria y los escribe en **tablas temporales** de la sesión (``CREATE TEMP TABLE … (LIKE candidate_pairs
INCLUDING ALL)``, con su propia secuencia de identidad), que desaparecen al cerrar la conexión.

    py scripts/bench_pairs_enrichment.py --limit 20000 --json-out docs/evidencia/ingenieria-refresco-2/bench-20000.json

Mide, sobre la misma muestra:

* camino viejo: ``COPY`` sin las dos columnas + ``enrich_visual_max_img`` / ``enrich_phash`` (``UPDATE … FROM
  _cp_upd``) sobre la tabla temporal;
* camino nuevo: ``enrich_build_in_memory`` + ``COPY`` con las dos columnas;
* equivalencia: 0 pares con ``visual_max_img`` o ``phash_min_hamming`` distintos entre las dos tablas.

Las tablas temporales no escriben WAL: el ``UPDATE`` medido aquí es una cota **inferior** del de
``candidate_pairs`` (que además tiene páginas llenas tras el ``COPY`` y 5 índices).
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from saturation_engine.console import utf8_stdio  # noqa: E402

utf8_stdio()
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

import django  # noqa: E402

django.setup()

from django.db import connection  # noqa: E402

from saturation_engine.services import retrieval as r  # noqa: E402

OLD, NEW = "_bench_cp_old", "_bench_cp_new"


class PeakMemory:
    """Private bytes máximos del proceso (psutil, muestreo cada 0.25 s)."""

    def __init__(self):
        import psutil

        self.proc = psutil.Process()
        self.peak = 0
        self._stop = threading.Event()
        self._t = threading.Thread(target=self._run, daemon=True)

    def _sample(self) -> int:
        info = self.proc.memory_full_info() if os.name == "nt" else self.proc.memory_info()
        return int(getattr(info, "private", 0) or info.rss)

    def _run(self):
        while not self._stop.is_set():
            self.peak = max(self.peak, self._sample())
            self._stop.wait(0.25)

    def __enter__(self):
        self._t.start()
        return self

    def __exit__(self, *exc):
        self._stop.set()
        self._t.join()
        self.peak = max(self.peak, self._sample())


def timed(label: str, fn, timings: dict, say):
    t = time.perf_counter()
    out = fn()
    timings[label] = round(time.perf_counter() - t, 2)
    say(f"{label}: {timings[label]} s")
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--limit", type=int, default=20000, help="primeros N productos vendibles (por product_id)")
    ap.add_argument("--chunk", type=int, default=1024)
    ap.add_argument("--skip-old", action="store_true", help="no medir el camino viejo (UPDATE)")
    ap.add_argument("--json-out", default=None)
    args = ap.parse_args()
    say = lambda m: print(f"[{time.strftime('%H:%M:%S')}] {m}", flush=True)  # noqa: E731
    timings: dict = {}
    out: dict = {"limit": args.limit, "chunk": args.chunk, "started": time.strftime("%Y-%m-%d %H:%M:%S")}

    with PeakMemory() as mem:
        res = timed("build_compute", lambda: r.build_candidate_pairs(limit=args.limit, chunk=args.chunk),
                    timings, say)
        n_pairs = len(res.merged)
        say(f"universo {res.stats['universe']:,}; pares {n_pairs:,}; carriles {res.stats['lane_pairs']}")
        with connection.cursor() as cur:
            for t in (OLD, NEW):
                cur.execute(f"DROP TABLE IF EXISTS {t}")
                cur.execute(f"CREATE TEMP TABLE {t} (LIKE candidate_pairs INCLUDING ALL)")
        if not args.skip_old:
            timed("old_copy", lambda: r.write_candidate_pairs(res, table=OLD), timings, say)
            out["old_visual_max_img"] = timed(
                "old_update_visual_max_img", lambda: r.enrich_visual_max_img(True, table=OLD), timings, say)
            out["old_phash"] = timed("old_update_phash", lambda: r.enrich_phash(True, table=OLD), timings, say)
        out["new_enrich"] = timed("new_enrich_in_memory", lambda: r.enrich_build_in_memory(res), timings, say)
        timed("new_copy", lambda: r.write_candidate_pairs(res, table=NEW), timings, say)
        with connection.cursor() as cur:
            cur.execute(f"SELECT count(*), count(visual_max_img), count(phash_min_hamming) FROM {NEW}")
            out["new_rows"], out["new_visual_max_img"], out["new_phash"] = cur.fetchone()
            if not args.skip_old:
                cur.execute(
                    f"SELECT count(*) FROM {OLD} o FULL JOIN {NEW} n USING (pid_a, pid_b) "
                    "WHERE o.id IS NULL OR n.id IS NULL "
                    "OR o.visual_max_img IS DISTINCT FROM n.visual_max_img "
                    "OR o.phash_min_hamming IS DISTINCT FROM n.phash_min_hamming"
                )
                out["mismatches_old_vs_new"] = cur.fetchone()[0]
            cur.execute(f"SELECT pg_total_relation_size('{NEW}')")
            out["new_table_bytes"] = cur.fetchone()[0]
            if not args.skip_old:
                cur.execute(f"SELECT pg_total_relation_size('{OLD}')")
                out["old_table_bytes"] = cur.fetchone()[0]
            for t in (OLD, NEW):
                cur.execute(f"DROP TABLE IF EXISTS {t}")
    out.update(pairs=n_pairs, universe=res.stats["universe"], lane_pairs=res.stats["lane_pairs"],
               build_timings=res.timings, timings=timings, peak_private_gb=round(mem.peak / 1024**3, 2))
    per_m = lambda s: round(s / max(n_pairs, 1) * 1e6, 2)  # noqa: E731  segundos por millón de pares
    out["seconds_per_million_pairs"] = {k: per_m(v) for k, v in timings.items() if k != "build_compute"}
    if not args.skip_old:
        old = timings["old_copy"] + timings["old_update_visual_max_img"] + timings["old_update_phash"]
        new = timings["new_enrich_in_memory"] + timings["new_copy"]
        out["old_write_plus_enrich_s"], out["new_enrich_plus_write_s"] = round(old, 2), round(new, 2)
        say(f"viejo (COPY + 2 UPDATE): {old:.1f} s; nuevo (enriquecer en memoria + COPY): {new:.1f} s; "
            f"discrepancias {out['mismatches_old_vs_new']}")
    say(f"memoria privada máxima {out['peak_private_gb']} GB")
    if args.json_out:
        Path(args.json_out).parent.mkdir(parents=True, exist_ok=True)
        Path(args.json_out).write_text(json.dumps(out, indent=1, ensure_ascii=False, default=str), encoding="utf-8")
        say(f"-> {args.json_out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
