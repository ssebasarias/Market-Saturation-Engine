"""Comparación del cálculo de pares antes y después de los bloques de filas en hilos (kNN y pHash).

Solo lectura: calcula en memoria los pares de los primeros ``--limit`` productos dos veces, con el
``retrieval.py`` de un commit anterior (``--old-rev``, por defecto ``desarrollo``) y con el actual, y
compara pares, carriles, rangos y señales, las dos dentro de una misma transacción ``REPEATABLE READ READ ONLY``
(misma foto de la BD aunque el loader y el vectorizador sigan escribiendo). No escribe nada en la BD.

    py scripts/bench_retrieval_threads.py --limit 40000 --json-out docs/evidencia/ingenieria-refresco-2/bench-threads-40000.json
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from saturation_engine.console import utf8_stdio  # noqa: E402

utf8_stdio()
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

import django  # noqa: E402

django.setup()

import numpy as np  # noqa: E402
from django.db import connection, transaction  # noqa: E402

from saturation_engine.services import retrieval as new  # noqa: E402


def load_old(rev: str):
    src = subprocess.run(["git", "-C", str(ROOT), "show", f"{rev}:saturation_engine/services/retrieval.py"],
                         capture_output=True, check=True).stdout
    path = Path(tempfile.gettempdir()) / f"_retrieval_{rev.replace('/', '_')}.py"
    path.write_bytes(src)
    spec = importlib.util.spec_from_file_location("_retrieval_old", path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["_retrieval_old"] = mod
    spec.loader.exec_module(mod)
    return mod


def same(a, b) -> bool:
    a, b = np.asarray(a), np.asarray(b)
    if a.shape != b.shape:
        return False
    if a.dtype.kind == "f":
        return bool(np.array_equal(a, b, equal_nan=True))
    return bool(np.array_equal(a, b))


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--limit", type=int, default=40000)
    ap.add_argument("--chunk", type=int, default=1024)
    ap.add_argument("--old-rev", default="desarrollo")
    ap.add_argument("--json-out", default=None)
    args = ap.parse_args()
    say = lambda m: print(f"[{time.strftime('%H:%M:%S')}] {m}", flush=True)  # noqa: E731
    old = load_old(args.old_rev)
    out: dict = {"limit": args.limit, "chunk": args.chunk, "old_rev": args.old_rev,
                 "threads": new.retrieval_threads(), "cpus": os.cpu_count()}
    # One REPEATABLE READ snapshot for both: the loader and the vectorizer keep writing
    # embeddings of the lowest product ids while this runs (a first attempt differed for that).
    with transaction.atomic():
        with connection.cursor() as cur:
            cur.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
        say(f"viejo ({args.old_rev}) ...")
        r_old = old.build_candidate_pairs(limit=args.limit, chunk=args.chunk)
        say(f"viejo: {r_old.timings}")
        say(f"nuevo (hilos={out['threads']}) ...")
        r_new = new.build_candidate_pairs(limit=args.limit, chunk=args.chunk)
        say(f"nuevo: {r_new.timings}")
    mo, mn = r_old.merged, r_new.merged
    checks = {
        "pairs": same(mo.lo, mn.lo) and same(mo.hi, mn.hi),
        "lane_bits": same(mo.lane_bits, mn.lane_bits),
        "ranks": set(mo.ranks) == set(mn.ranks) and all(same(mo.ranks[k], mn.ranks[k]) for k in mo.ranks),
        "extra": all(same(mo.extra[k][e], mn.extra[k][e]) for k in mo.extra for e in mo.extra[k]),
    }
    checks.update({f"signal_{k}": same(v, r_new.signals[k]) for k, v in r_old.signals.items()})
    lanes = [k for k in r_old.timings if k.startswith("lane_")]
    out.update(
        pairs=int(len(mn)), universe=int(len(r_new.uni)), identical=all(checks.values()), checks=checks,
        timings_old=r_old.timings, timings_new=r_new.timings,
        lanes_old_s=round(sum(r_old.timings[k] for k in lanes), 2),
        lanes_new_s=round(sum(r_new.timings[k] for k in lanes), 2),
    )
    say(f"idénticos: {out['identical']}; carriles {out['lanes_old_s']} s -> {out['lanes_new_s']} s")
    if args.json_out:
        Path(args.json_out).parent.mkdir(parents=True, exist_ok=True)
        Path(args.json_out).write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding="utf-8")
        say(f"-> {args.json_out}")
    return 0 if out["identical"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
