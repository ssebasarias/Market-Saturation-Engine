import logging
import torch
from sentence_transformers import SentenceTransformer

# Singleton Pattern para cargar el modelo solo una vez en memoria
_model_instance = None

def get_model():
    global _model_instance
    if _model_instance is None:
        # Usamos 'all-MiniLM-L6-v2' (o multilingual)
        # Es muy rápido y genera vectores de dimensión 384 (compatible con nuestra DB)
        logging.info("🧠 Loading Unified AI Brain (MiniLM-L6-v2)...")
        _model_instance = SentenceTransformer('paraphrase-multilingual-MiniLM-L12-v2', cache_folder='/app/cache_huggingface')
    return _model_instance

def encode_text(text):
    """
    Convierte cualquier texto (Categoría, Evento, Tendencia) en un Vector.
    Retorna: Lista de floats (embedding) lista para guardar en pgvector.
    """
    if not text:
        return None
    
    model = get_model()
    # Convert to tensor then to list for DB insertion
    embedding = model.encode(text, convert_to_tensor=False)
    return embedding.tolist()

def encode_batch(texts):
    """Para procesar listas grandes de una sola vez."""
    if not texts:
        return []
    model = get_model()
    embeddings = model.encode(texts, convert_to_tensor=False)
    return embeddings.tolist()

_siglip_loaded = None  # Singleton: LoadedModel o None

def _get_siglip():
    """Carga SigLIP la primera vez que se llama (lazy singleton). Import barato."""
    global _siglip_loaded
    if _siglip_loaded is None:
        from saturation_engine.workers.vectorizer_components import (
            load_siglip_model,
            EmbeddingGenerator,
        )
        loaded = load_siglip_model()
        _siglip_loaded = EmbeddingGenerator(loaded)
        logging.info("SigLIP singleton cargado para get_image_embedding (dim=1152).")
    return _siglip_loaded


def get_image_embedding(image_path):
    """
    Genera embedding visual SigLIP-so400m (1152-d, L2-normalizado).

    Acepta:
      - str / Path: ruta a fichero de imagen en disco.
      - file-like object (Django InMemoryUploadedFile, BytesIO, etc.)

    Retorna list[float] de dimensión 1152, L2-normalizado, igual que el vectorizer.
    En caso de error retorna lista de ceros (fallback seguro para el caller).
    """
    import io
    from PIL import Image

    try:
        if hasattr(image_path, 'read'):
            # file-like (Django UploadedFile, BytesIO…)
            raw = image_path.read()
            img = Image.open(io.BytesIO(raw)).convert("RGB")
        else:
            img = Image.open(image_path).convert("RGB")

        generator = _get_siglip()
        vectors = generator.encode_batch([img])  # shape (1, 1152) numpy float32
        return vectors[0].tolist()
    except Exception as exc:
        logging.error(f"get_image_embedding error: {exc}")
        return [0.0] * 1152
