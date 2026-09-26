"""Carril pHash (``hash_pairs``) con hashes sintéticos (sin BD): versión anterior frente a la de bloques en hilos.

    py scripts/bench_phash_synthetic.py --n 100000 --old-rev desarrollo
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from saturation_engine.services import retrieval as new  # noqa: E402
from scripts.bench_knn_synthetic import load_old  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--n", type=int, default=100_000, help="número de hashes de imagen")
    ap.add_argument("--old-rev", default="desarrollo")
    ap.add_argument("--json-out", default=None)
    args = ap.parse_args()
    old = load_old(args.old_rev)
    rng = np.random.default_rng(3)
    n_base = args.n // 4
    base = rng.integers(0, 2**63, size=n_base, dtype=np.int64).view(np.uint64)
    flips = np.uint64(1) << rng.integers(0, 64, size=args.n).astype(np.uint64)
    hashes = base[rng.integers(0, n_base, size=args.n)] ^ flips  # near-duplicates at Hamming <= 2
    owners = rng.integers(0, int(args.n / 1.2), size=args.n)
    t = time.perf_counter()
    a = old.hash_pairs(hashes, owners, 6, 50)
    t_old = time.perf_counter() - t
    t = time.perf_counter()
    b = new.hash_pairs(hashes, owners, 6, 50)
    t_new = time.perf_counter() - t
    out = {"n": args.n, "threads": new.retrieval_threads(), "cpus": os.cpu_count(), "pairs": int(len(a[0])),
           "seconds_old": round(t_old, 2), "seconds_new": round(t_new, 2),
           "identical": all(np.array_equal(x, y) for x, y in zip(a, b))}
    print(json.dumps(out, indent=1))
    if args.json_out:
        Path(args.json_out).parent.mkdir(parents=True, exist_ok=True)
        Path(args.json_out).write_text(json.dumps(out, indent=1), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
