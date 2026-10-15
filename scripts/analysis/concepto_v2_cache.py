"""Copia local (solo lectura de ``mse_dev``) del catálogo activo para el laboratorio de concepto-v2: ``product_id``,
identidad de proveedor, título y vector bge-m3 de título (float16, normalizado), en ``--out`` (npz + npy con mmap).
El laboratorio itera sin volver a leer ≈ 1 GB de la BD compartida en cada prueba.

    py scripts/analysis/concepto_v2_cache.py --build cv2.9 --out <scratchpad>/cv29cache
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

import django  # noqa: E402

django.setup()

import numpy as np  # noqa: E402

from saturation_engine.services.winners_v2 import concept_search as cs  # noqa: E402
from saturation_engine.services.winners_v2 import type_competition as tc  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--build", default="cv2.9")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    t0 = time.monotonic()
    ident = tc.default_identity_version(a.build)
    idx = cs.load_index(ident)
    print(f"índice {len(idx):,} listados, identidad {ident} ({time.monotonic() - t0:.0f} s)", flush=True)
    vec = cs.load_vectors(idx)
    print(f"vectores {int(vec.ok.sum()):,} ({time.monotonic() - t0:.0f} s)", flush=True)
    np.save(out / "emb.npy", vec.mat)
    np.savez(out / "meta.npz", pids=idx.pids, idents=idx.identities, ok=vec.ok)
    with open(out / "titles.json", "w", encoding="utf-8") as fh:
        json.dump(idx.titles, fh, ensure_ascii=False)
    with open(out / "info.json", "w", encoding="utf-8") as fh:
        json.dump({"build": a.build, "identity_version": ident, "n": len(idx), "with_vector": int(vec.ok.sum())}, fh)
    print(f"listo ({time.monotonic() - t0:.0f} s)")


if __name__ == "__main__":
    main()
