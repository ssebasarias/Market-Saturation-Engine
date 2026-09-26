"""Componentes del vectorizer de Winner Products.

Split del vectorizer por responsabilidad. `vectorizer.py` orquesta estos
componentes en un loop async con producer-consumer pattern:

    [image_selector + image_downloader (producer)] → asyncio.Queue → [embedding_generator + embedding_writer (consumer)]

El downloader baja imágenes async (I/O bound, sin GPU).
El generator vectoriza batches en GPU (compute bound, sin I/O).
Ambos se ejecutan concurrentemente: la GPU NUNCA está idle esperando red,
y la red NUNCA está idle esperando GPU.

Módulos:
    model_loader         - SigLIP load + fp16/bf16 + torch.compile + device detection
    image_selector       - regla de qué N imágenes vectorizar por producto
    image_downloader     - async aiohttp downloader con keep-alive
    embedding_generator  - batch inference en GPU, retorna vectores L2-normalizados
    centroid_calculator  - promedio L2-normalizado de los vectores de un producto
    embedding_writer     - bulk upsert a image_embeddings + product_embeddings
"""

from .centroid_calculator import calculate_centroid
from .embedding_writer import EmbeddingWriter
from .image_selector import select_images_for_product
from .text_pass import build_text_input, fetch_pending_text_products, run_text_pass

__all__ = [
    "EmbeddingGenerator",
    "EmbeddingWriter",
    "ImageDownloader",
    "build_text_input",
    "calculate_centroid",
    "fetch_pending_text_products",
    "load_siglip_model",
    "run_text_pass",
    "select_images_for_product",
]


def __getattr__(name):
    # Import lazy de ImageDownloader: arrastra `aiohttp`, instalado SOLO en la
    # imagen del vectorizer (GPU), no en el backend web. Diferirlo permite que el
    # backend importe load_siglip_model / EmbeddingGenerator / run_text_pass
    # (get_image_embedding y el pase de texto) sin requerir aiohttp. El vectorizer
    # (que sí tiene aiohttp) lo resuelve transparentemente vía este __getattr__.
    if name == "ImageDownloader":
        from .image_downloader import ImageDownloader

        return ImageDownloader
    # EmbeddingGenerator / load_siglip_model arrastran torch y transformers (y, en el Python global,
    # pyarrow, que cae en Windows): también lazy, para importar el ciclo del vectorizer sin ellos (H-218).
    if name == "EmbeddingGenerator":
        from .embedding_generator import EmbeddingGenerator

        return EmbeddingGenerator
    if name == "load_siglip_model":
        from .model_loader import load_siglip_model

        return load_siglip_model
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
