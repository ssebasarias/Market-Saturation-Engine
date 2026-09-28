"""Paridad de embeddings SigLIP entre dos entornos de Python (H-411).

Recalcula en este intérprete los embeddings visuales de N imágenes ya guardadas en
`image_embeddings` (escritas por otro entorno antes de `--before`) y mide el coseno
entre el vector guardado y el recalculado. Solo lectura sobre la BD.

Uso (CPU forzada para no competir con el vectorizador por la GPU):
    CUDA_VISIBLE_DEVICES= .venv/Scripts/python.exe scripts/exp/vectorizer_parity.py --n 24
"""
from __future__ import annotations

import argparse
import io
import os
import sys
import urllib.request
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=24)
    ap.add_argument("--before", default="2026-09-27")
    ap.add_argument("--model-version", default="siglip-so400m-patch14-384-fp16-v1")
    args = ap.parse_args()

    import django
    django.setup()
    from django.db import connection
    from PIL import Image

    import transformers
    from saturation_engine.services.image_urls import resolve_image_url
    from saturation_engine.workers.vectorizer_components.embedding_generator import EmbeddingGenerator
    from saturation_engine.workers.vectorizer_components.model_loader import load_siglip_model

    with connection.cursor() as cur:
        cur.execute(
            """
            SELECT ie.image_id, pi.url, ie.embedding_visual::text
            FROM image_embeddings ie JOIN product_images pi ON pi.id = ie.image_id
            WHERE ie.model_version = %s AND ie.processed_at < %s
            ORDER BY md5(ie.image_id::text) LIMIT %s
            """,
            [args.model_version, args.before, args.n * 2],
        )
        rows = cur.fetchall()

    import torch
    if not os.environ.get("CUDA_VISIBLE_DEVICES", "x").strip():
        torch.cuda.is_available = lambda: False  # CPU forzada: el vectorizador ocupa la GPU
    loaded = load_siglip_model()
    gen = EmbeddingGenerator(loaded)
    print(f"transformers {transformers.__version__} · device {loaded.device} · dtype {loaded.dtype}")

    cos = []
    for image_id, url, stored in rows:
        if len(cos) >= args.n:
            break
        src = resolve_image_url(url)
        if not src:
            continue
        try:
            req = urllib.request.Request(src, headers={"User-Agent": "Mozilla/5.0"})
            data = urllib.request.urlopen(req, timeout=20).read()
            img = Image.open(io.BytesIO(data)).convert("RGB")
        except Exception as exc:  # foto rota: se salta
            print(f"  {image_id}: descarga falló ({type(exc).__name__})")
            continue
        new = gen.encode_batch([img])[0]
        old = np.array([float(x) for x in stored.strip("[]").split(",")], dtype=np.float32)
        old /= max(np.linalg.norm(old), 1e-12)
        c = float(np.dot(new, old))
        cos.append(c)
        print(f"  image {image_id}: cos {c:.5f}")

    if not cos:
        print("sin imágenes comparables")
        return 1
    a = np.array(cos)
    print(f"n={a.size} · cos min {a.min():.5f} · p10 {np.percentile(a, 10):.5f} · mediana {np.median(a):.5f} · media {a.mean():.5f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
