"""bge-m3 embeddings through Ollama (``/api/embed``) plus a content-addressed disk cache.

Used by ``canonicalize_concepts`` (concept strings) and ``propagate_concepts``
(product titles). Vectors are L2-normalised float32, so cosine = dot product.
The cache key is ``sha1(text)``: any product with the same title reuses the
vector, and a changed title is simply a new key. Files:
``<name>.npy`` (N x D matrix) + ``<name>.keys.json`` (row -> sha1).
"""

from __future__ import annotations

import hashlib
import json
import os
import time
from pathlib import Path
from typing import Any

import numpy as np
import requests

DEFAULT_EMBED_MODEL = "bge-m3"
DEFAULT_EMBED_BATCH = 64


def _normalise(mat: np.ndarray) -> np.ndarray:
    mat = np.asarray(mat, dtype=np.float32)
    if mat.ndim == 1:
        mat = mat[None, :]
    norms = np.linalg.norm(mat, axis=1, keepdims=True)
    norms[norms == 0] = 1.0
    return mat / norms


class OllamaEmbedder:
    def __init__(
        self,
        model: str = DEFAULT_EMBED_MODEL,
        base_url: str | None = None,
        *,
        batch_size: int = DEFAULT_EMBED_BATCH,
        timeout: float = 180,
        keep_alive: str = "30m",
        session: Any = None,
        retries: int = 2,
    ):
        self.model = model
        self.base_url = (base_url or os.environ.get("OLLAMA_BASE_URL") or "http://localhost:11434").rstrip("/")
        self.batch_size = int(batch_size)
        self.timeout = timeout
        self.keep_alive = keep_alive
        self.session = session or requests.Session()
        self.retries = retries
        self.calls = 0
        self.seconds = 0.0

    def _embed_batch(self, texts: list[str]) -> np.ndarray:
        payload = {"model": self.model, "input": texts, "keep_alive": self.keep_alive, "truncate": True}
        last_exc: Exception | None = None
        for attempt in range(self.retries + 1):
            started = time.perf_counter()
            try:
                resp = self.session.post(f"{self.base_url}/api/embed", json=payload, timeout=self.timeout)
                if resp.status_code != 200:
                    raise RuntimeError(f"embed HTTP {resp.status_code}: {str(resp.text)[:200]}")
                vectors = resp.json()["embeddings"]
                if len(vectors) != len(texts):
                    raise RuntimeError(f"embed returned {len(vectors)} vectors for {len(texts)} texts")
                self.calls += 1
                self.seconds += time.perf_counter() - started
                return _normalise(np.asarray(vectors, dtype=np.float32))
            except (requests.RequestException, RuntimeError, KeyError, ValueError) as exc:
                last_exc = exc
                if attempt < self.retries:
                    time.sleep(2.0 * (attempt + 1))
        raise RuntimeError(f"bge-m3 embedding failed: {last_exc}")

    def embed(self, texts: list[str]) -> np.ndarray:
        if not texts:
            return np.zeros((0, 0), dtype=np.float32)
        chunks = [
            self._embed_batch([t if t.strip() else "(vacío)" for t in texts[i : i + self.batch_size]])
            for i in range(0, len(texts), self.batch_size)
        ]
        return np.vstack(chunks)


def text_key(text: str) -> str:
    return hashlib.sha1(text.encode("utf-8")).hexdigest()


class EmbeddingCache:
    """sha1(text) -> normalised vector, persisted as ``.npy`` + ``.keys.json``."""

    def __init__(self, path: str | Path):
        self.path = Path(path)
        self.keys_path = self.path.with_suffix(".keys.json")
        self._index: dict[str, int] = {}
        self._matrix: np.ndarray | None = None
        self._dirty = False
        if self.path.exists() and self.keys_path.exists():
            keys = json.loads(self.keys_path.read_text(encoding="utf-8"))
            matrix = np.load(self.path)
            if len(keys) == matrix.shape[0]:
                self._index = {k: i for i, k in enumerate(keys)}
                self._matrix = matrix.astype(np.float32, copy=False)

    def __len__(self) -> int:
        return len(self._index)

    def get_matrix(self, texts: list[str], embedder: OllamaEmbedder) -> np.ndarray:
        """Vectors for ``texts`` (row i = texts[i]); embeds only the ones not cached."""
        keys = [text_key(t) for t in texts]
        missing: dict[str, str] = {}
        for key, text in zip(keys, texts):
            if key not in self._index and key not in missing:
                missing[key] = text
        if missing:
            new = embedder.embed(list(missing.values()))
            start = 0 if self._matrix is None else self._matrix.shape[0]
            self._matrix = new if self._matrix is None else np.vstack([self._matrix, new])
            for offset, key in enumerate(missing):
                self._index[key] = start + offset
            self._dirty = True
        if self._matrix is None:
            return np.zeros((0, 0), dtype=np.float32)
        return self._matrix[[self._index[k] for k in keys]]

    def save(self) -> None:
        if not self._dirty or self._matrix is None:
            return
        self.path.parent.mkdir(parents=True, exist_ok=True)
        ordered = sorted(self._index.items(), key=lambda kv: kv[1])
        np.save(self.path, self._matrix)
        self.keys_path.write_text(json.dumps([k for k, _ in ordered]), encoding="utf-8")
        self._dirty = False
