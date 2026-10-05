"""¿Es el mismo producto? Título con bge-m3 y, en la franja dudosa, la foto con pHash (``comp-v0``, D-663 propuesta).

* **Título:** coseno bge-m3 (Ollama ``/api/embed``, el mismo modelo de ``tipo-v1``/``marca-v1``) entre el título
  canónico del clúster y el del competidor. ≥ ``tau_same`` → ``mismo``.
* **Marca:** si el título del competidor lleva el nombre propio del producto (``brand_phrase`` de ``marca-v1``) y el
  coseno es ≥ ``tau_photo`` → ``mismo`` («Well Fresh - Tratamiento para el mal aliento» frente a «elimina el mal
  aliento well fresh gotas»: coseno 0.67, H-685).
* **Foto:** si el coseno cae en ``[tau_photo, tau_same)``: se descarga la foto principal del competidor (en memoria,
  como ``compute_image_hashes``) y se compara su pHash con los de las fotos del clúster (``image_hashes``); Hamming ≤
  ``phash_max`` → ``mismo`` (la misma foto del proveedor re-subida). Sin foto igual: ``parecido`` desde ``tau_maybe``,
  ``distinto`` debajo.

bge-m3 corre en la GPU de 8 GB compartida: se pide en lotes pequeños y se descarga al terminar (``unload``).
"""

from __future__ import annotations

import json
import urllib.request
from collections.abc import Callable, Iterable, Sequence

import numpy as np

from saturation_engine.services.image_hashing import compute_hashes, hamming


def normalize(m: np.ndarray) -> np.ndarray:
    m = np.asarray(m, dtype=np.float32)
    if m.ndim == 1:
        m = m[None, :]
    n = np.linalg.norm(m, axis=1, keepdims=True)
    n[n == 0] = 1.0
    return m / n


class CachedEmbedder:
    """Envuelve un ``embed(texts) -> ndarray`` con caché por texto (los títulos se repiten entre consultas)."""

    def __init__(self, embed: Callable[[Sequence[str]], np.ndarray], batch: int = 32):
        self._embed = embed
        self.batch = batch
        self.cache: dict[str, np.ndarray] = {}
        self.n_calls = 0

    def vectors(self, texts: Iterable[str]) -> dict[str, np.ndarray]:
        todo = [t for t in dict.fromkeys(t for t in texts if t) if t not in self.cache]
        for i in range(0, len(todo), self.batch):
            chunk = todo[i:i + self.batch]
            vecs = normalize(self._embed(chunk))
            self.n_calls += 1
            for t, v in zip(chunk, vecs):
                self.cache[t] = v
        return self.cache

    def cos(self, a: str, b: str) -> float | None:
        if not a or not b:
            return None
        v = self.vectors([a, b])
        return float(np.dot(v[a], v[b]))


def ollama_unload(base_url: str = "http://localhost:11434", model: str = "bge-m3") -> bool:
    """Descarga el modelo de la GPU (``keep_alive: 0``)."""
    try:
        req = urllib.request.Request(base_url.rstrip("/") + "/api/embed", headers={"Content-Type": "application/json"},
                                     data=json.dumps({"model": model, "input": [], "keep_alive": 0}).encode())
        urllib.request.urlopen(req, timeout=30).read()
        return True
    except Exception:  # noqa: BLE001 — descargar es una cortesía, no un requisito
        return False


def min_hamming(phash_hex: str | None, cluster_hashes: Sequence[str]) -> int | None:
    if not phash_hex or not cluster_hashes:
        return None
    return min(hamming(phash_hex, h) for h in cluster_hashes if h)


def image_phash(content: bytes) -> str | None:
    try:
        return compute_hashes(content).phash
    except Exception:  # noqa: BLE001 — foto que no se decodifica: sin señal de foto
        return None


def brand_hit(brand: str | None, title: str | None) -> bool:
    """El nombre propio del producto (``marca-v1``: «well fresh», «kittysupps») está en el título del competidor,
    sin tildes y tolerante a guiones y espacios («WellFresh» = «well fresh»)."""
    from .stores import fold

    if not brand or not title:
        return False
    b = fold(brand)
    if len(b.replace(" ", "")) < 5:
        return False
    words = fold(title).split()
    target = b.replace(" ", "")
    # palabras completas: «shampo» no es «shampoo»; «wellfresh» = «well fresh» (1–3 palabras seguidas)
    return any("".join(words[i:i + k]) == target for k in (1, 2, 3) for i in range(len(words) - k + 1))


def classify(title_cos: float | None, ham: int | None, cfg: dict, brand: bool = False) -> str:
    if title_cos is None:
        return "distinto"
    if title_cos >= cfg["tau_same"]:
        return "mismo"
    photo_ok = ham is not None and ham <= cfg["phash_max"]
    if (photo_ok or brand) and title_cos >= cfg.get("tau_photo", cfg["tau_maybe"]):
        return "mismo"
    return "parecido" if title_cos >= cfg["tau_maybe"] else "distinto"
