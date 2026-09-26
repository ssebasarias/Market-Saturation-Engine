"""kNN exacto de un carril a escala de producción con vectores sintéticos (sin BD): versión anterior frente a
la de bloques de filas en hilos. Mide ``--chunks`` bloques de consulta contra ``--n`` vectores y extrapola al
carril completo (n / chunk bloques).

    py scripts/bench_knn_synthetic.py --n 145000 --dim 1152 --chunks 8 --old-rev desarrollo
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

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from saturation_engine.services import retrieval as new  # noqa: E402


def load_old(rev: str):
    src = subprocess.run(["git", "-C", str(ROOT), "show", f"{rev}:saturation_engine/services/retrieval.py"],
                         capture_output=True, check=True).stdout
    path = Path(tempfile.gettempdir()) / f"_retrieval_knn_{rev.replace('/', '_')}.py"
    path.write_bytes(src)
    spec = importlib.util.spec_from_file_location("_retrieval_knn_old", path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["_retrieval_knn_old"] = mod
    spec.loader.exec_module(mod)
    return mod


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--n", type=int, default=145_000)
    ap.add_argument("--dim", type=int, default=1152)
    ap.add_argument("--chunk", type=int, default=1024)
    ap.add_argument("--chunks", type=int, default=8)
    ap.add_argument("--k", type=int, default=50)
    ap.add_argument("--suppliers", type=int, default=6000)
    ap.add_argument("--old-rev", default="desarrollo")
    ap.add_argument("--json-out", default=None)
    args = ap.parse_args()
    old = load_old(args.old_rev)
    rng = np.random.default_rng(0)
    m = new.l2_normalize(rng.standard_normal((args.n, args.dim), dtype=np.float32))
    groups = rng.integers(0, args.suppliers, size=args.n)
    q = args.chunk * args.chunks

    # Both run the query rows [0, q) against all n vectors: slice the query side through a view
    # of the full matrix (knn_cosine iterates over every row, so time a wrapper on q rows).
    def run(mod):
        t = time.perf_counter()
        idx = np.full((q, args.k), -1, dtype=np.int64)
        val = np.full((q, args.k), -np.inf, dtype=np.float32)
        with getattr(mod, "_Blocks", None)() if hasattr(mod, "_Blocks") else _Null() as blocks:
            for start in range(0, q, args.chunk):
                stop = start + args.chunk
                sims = m[start:stop] @ m.T
                rows = np.arange(stop - start)
                sims[rows, rows + start] = -np.inf
                if blocks is None:
                    sims[groups[start:stop, None] == groups[None, :]] = -np.inf
                    idx[start:stop], val[start:stop] = mod._topk_rows(sims, args.k)
                else:
                    def topk_block(a, sims=sims, start=start, stop=stop):
                        b = min(a + mod.TOPK_BLOCK_ROWS, stop - start)
                        blk = sims[a:b]
                        blk[groups[start + a:start + b, None] == groups[None, :]] = -np.inf
                        idx[start + a:start + b], val[start + a:start + b] = mod._topk_rows(blk, args.k)

                    blocks.map(topk_block, range(0, stop - start, mod.TOPK_BLOCK_ROWS))
        return time.perf_counter() - t, idx, val

    t_old, i_old, v_old = run(old)
    t_new, i_new, v_new = run(new)
    full = args.n / args.chunk
    out = {
        "n": args.n, "dim": args.dim, "chunk": args.chunk, "chunks_measured": args.chunks,
        "threads": new.retrieval_threads(), "cpus": os.cpu_count(),
        "seconds_old": round(t_old, 2), "seconds_new": round(t_new, 2),
        "lane_estimate_old_s": round(t_old / args.chunks * full, 1),
        "lane_estimate_new_s": round(t_new / args.chunks * full, 1),
        "identical": bool(np.array_equal(i_old, i_new) and np.array_equal(v_old, v_new)),
    }
    print(json.dumps(out, indent=1))
    if args.json_out:
        Path(args.json_out).parent.mkdir(parents=True, exist_ok=True)
        Path(args.json_out).write_text(json.dumps(out, indent=1), encoding="utf-8")
    return 0


class _Null:
    def __enter__(self):
        return None

    def __exit__(self, *exc):
        return False


if __name__ == "__main__":
    raise SystemExit(main())
