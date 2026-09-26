"""Tiempo del kNN de títulos de la cola ``verif`` (bge-m3 frente a MiniLM) para los miembros de la cabeza de un build.

    py scripts/analysis/verif_knn_timing.py --build cv2.5 --top 100 --models minilm

Solo lectura. Mide ``verif_queue.text_neighbours`` (una pasada por ``product_title_embeddings``) y el tamaño medio
almacenado de cada columna (``pg_column_size``: un vector de más de ≈ 2 KB va a TOAST y se descomprime en cada
comparación del producto cartesiano).
"""

from __future__ import annotations

import argparse
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from saturation_engine.console import utf8_stdio  # noqa: E402

utf8_stdio()
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

import django  # noqa: E402

django.setup()

from django.db import connection  # noqa: E402

from saturation_engine.views.v2 import verif_queue as vq  # noqa: E402
from saturation_engine.views.v2.common import OptionalTables  # noqa: E402


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--build", required=True)
    ap.add_argument("--top", type=int, default=100)
    ap.add_argument("--models", default="minilm", help="bge,minilm")
    ap.add_argument("--text-min", type=float, default=vq.VerifOptions.text_min)
    args = ap.parse_args(argv)
    with connection.cursor() as cur:
        cur.execute("SET SESSION CHARACTERISTICS AS TRANSACTION READ ONLY")
        cur.execute("SELECT avg(pg_column_size(emb_minilm)), avg(pg_column_size(emb_bge)) "
                    "FROM (SELECT emb_minilm, emb_bge FROM product_title_embeddings LIMIT 2000) s")
        mini, bge = cur.fetchone()
    print(f"tamaño almacenado medio (2,000 filas): emb_minilm {float(mini):.0f} B, emb_bge {float(bge):.0f} B")
    cands, _ = vq.head_candidates(args.build, args.top)
    ident = vq.identity_version(args.build, "build")
    members = [m["product_id"] for m in vq.cluster_members([c["cluster_id"] for c in cands], ident) if m["sellable"]]
    for model in [m.strip() for m in args.models.split(",") if m.strip()]:
        t0 = time.perf_counter()
        rows = vq.text_neighbours(OptionalTables(), args.build, members, ident, args.text_min, model)
        print(f"{model}: {len(members)} miembros, {len(rows)} vecinos ≥ {args.text_min} en "
              f"{time.perf_counter() - t0:.1f} s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
