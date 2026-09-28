"""Embeddings de texto de SigLIP para las frases del detector de foto (solo ``fit_photo_detector``; H-537, D-545).

Carga **solo la torre de texto** (``SiglipTextModel``, 450 M parámetros: ≈ 1.8 GB en fp32, ≈ 0.9 GB en bf16) del mismo
checkpoint que usa el vectorizador (``VECTORIZER_MODEL``, por defecto ``google/siglip-so400m-patch14-384``), en CPU.
El embedding de texto (``pooler_output`` de la torre = ``get_text_features``) y el de imagen guardado en
``image_embeddings`` (``get_image_features``, normalizado) están en el mismo espacio: SigLIP calcula sus logits como
``cos(texto, imagen) · exp(logit_scale) + logit_bias``.

Requiere ``torch`` y ``transformers`` (el venv del vectorizador). No toca la GPU ni la BD.
"""

from __future__ import annotations

import json
import math
import os
import struct

DEFAULT_MODEL = os.environ.get("VECTORIZER_MODEL", "google/siglip-so400m-patch14-384")


def _safetensors_scalar(path: str, key: str) -> float:
    """A float32 scalar of a safetensors file, read from its header (no torch: ``safe_open`` crashed on Windows)."""
    with open(path, "rb") as fh:
        n = struct.unpack("<Q", fh.read(8))[0]
        head = json.loads(fh.read(n))
        if key not in head or head[key].get("dtype") != "F32":
            raise ValueError(f"{key} no es un escalar F32 en {path}")
        a, b = head[key]["data_offsets"]
        fh.seek(8 + n + a)
        return struct.unpack("<f", fh.read(b - a))[0]


def logit_params(model_name: str = DEFAULT_MODEL) -> tuple[float, float]:
    """``(exp(logit_scale), logit_bias)`` of the SigLIP checkpoint (≈ 112.3 and −16.5 for so400m-patch14-384)."""
    from huggingface_hub import try_to_load_from_cache

    path = try_to_load_from_cache(model_name, "model.safetensors")
    if not isinstance(path, str):
        from huggingface_hub import hf_hub_download

        path = hf_hub_download(model_name, "model.safetensors")
    return math.exp(_safetensors_scalar(path, "logit_scale")), _safetensors_scalar(path, "logit_bias")


def encode_texts(texts: list[str], *, model_name: str = DEFAULT_MODEL, dtype: str = "float32",
                 threads: int = 4):
    """L2-normalised SigLIP text embeddings (``numpy`` float32, ``len(texts)`` × 1152), computed on CPU.

    ``padding="max_length"`` (64 tokens) as SigLIP was trained."""
    import numpy as np
    import torch
    from transformers import AutoTokenizer, SiglipTextModel

    torch.set_num_threads(max(1, int(threads)))
    tok = AutoTokenizer.from_pretrained(model_name)
    model = SiglipTextModel.from_pretrained(model_name, dtype=getattr(torch, dtype))
    model.eval()
    inputs = tok(list(texts), padding="max_length", max_length=64, truncation=True, return_tensors="pt")
    with torch.inference_mode():
        feats = model(**inputs).pooler_output.float()
    feats = feats / feats.norm(dim=-1, keepdim=True).clamp(min=1e-12)
    out = feats.numpy().astype(np.float32)
    del model
    return out
