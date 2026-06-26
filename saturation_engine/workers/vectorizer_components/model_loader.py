"""Carga del modelo SigLIP con optimizaciones para RTX 4060 (Ada Lovelace).

Optimizaciones aplicadas:
    - fp16 (half precision) en GPU → 2x más rápido, < 0.5% pérdida de calidad
    - torch.compile (PyTorch 2.0+) → 30-50% extra de speedup vía graph compilation
    - device detection automática (cuda > cpu)

Si la GPU no soporta fp16 (compute capability < 7.0), cae a fp32 transparente.

El modelo se carga UNA VEZ al inicio del vectorizer; los workers comparten
la misma instancia (immutable después de eval).
"""

from __future__ import annotations

import logging
import os
from dataclasses import dataclass

import torch
from transformers import AutoProcessor, SiglipModel


logger = logging.getLogger("vectorizer")


MODEL_NAME = os.environ.get("VECTORIZER_MODEL", "google/siglip-so400m-patch14-384")
USE_COMPILE = os.environ.get("VECTORIZER_COMPILE", "true").strip().lower() in ("1", "true", "yes")
USE_FP16 = os.environ.get("VECTORIZER_FP16", "true").strip().lower() in ("1", "true", "yes")


@dataclass
class LoadedModel:
    model: SiglipModel
    processor: AutoProcessor
    device: torch.device
    dtype: torch.dtype
    model_name: str
    model_version: str  # se persiste en image_embeddings para tracking de re-vectorización


def load_siglip_model() -> LoadedModel:
    """Carga SigLIP-so400m con fp16+compile cuando GPU lo soporta.

    Retorna LoadedModel con todo lo necesario para inferencia.
    """
    if torch.cuda.is_available():
        device = torch.device("cuda")
        # Tope opcional de VRAM: VECTORIZER_VRAM_FRACTION (0.0 = sin tope).
        # Limita el caching allocator a frac * VRAM_total del device 0 → deja
        # colchón para el escritorio en GPUs compartidas (RTX 4060 8 GB).
        vram_fraction = float(os.environ.get("VECTORIZER_VRAM_FRACTION", "0") or 0)
        if 0 < vram_fraction < 1:
            try:
                torch.cuda.set_per_process_memory_fraction(vram_fraction, 0)
                logger.info(f"VRAM cap: {vram_fraction:.2f} de la VRAM total (device 0)")
            except Exception as exc:
                logger.warning(f"No pude fijar VRAM fraction ({vram_fraction}): {exc}")
        cap_major, _ = torch.cuda.get_device_capability(0)
        # fp16 estable desde Volta (sm_70); RTX 4060 es Ada (sm_89), funciona perfecto.
        dtype = torch.float16 if USE_FP16 and cap_major >= 7 else torch.float32
        gpu_name = torch.cuda.get_device_name(0)
        vram_gb = torch.cuda.get_device_properties(0).total_memory / 1024**3
        logger.info(f"GPU: {gpu_name} ({vram_gb:.1f} GB VRAM, sm_{cap_major}{torch.cuda.get_device_capability(0)[1]})")
    else:
        device = torch.device("cpu")
        dtype = torch.float32
        logger.warning("CUDA no disponible — usando CPU. El vectorizer va a ser MUY lento.")

    logger.info(f"Cargando modelo {MODEL_NAME} (dtype={dtype}, device={device})...")
    model = SiglipModel.from_pretrained(MODEL_NAME, torch_dtype=dtype).to(device)
    model.eval()  # inferencia, no entrenamiento

    processor = AutoProcessor.from_pretrained(MODEL_NAME)

    if USE_COMPILE and device.type == "cuda":
        # torch.compile da ~30-50% más speedup vía graph compilation.
        # El primer forward pass es lento (compila); los subsecuentes son rápidos.
        # Modo 'reduce-overhead' minimiza overhead de cuda graphs.
        try:
            model = torch.compile(model, mode="reduce-overhead", dynamic=False)
            logger.info("torch.compile habilitado (mode=reduce-overhead, dynamic=False)")
        except Exception as exc:
            logger.warning(f"torch.compile falló: {exc}; continúo sin compile")

    # model_version: identificador que persiste en image_embeddings.
    # Si en el futuro cambias el modelo, cambia la versión y los embeddings
    # viejos quedan auto-marcados como stale.
    model_short = MODEL_NAME.split("/")[-1]
    dtype_short = "fp16" if dtype == torch.float16 else "fp32"
    model_version = f"{model_short}-{dtype_short}-v1"

    logger.info(f"Modelo listo. model_version={model_version}")

    return LoadedModel(
        model=model,
        processor=processor,
        device=device,
        dtype=dtype,
        model_name=MODEL_NAME,
        model_version=model_version,
    )
