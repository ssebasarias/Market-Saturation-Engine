"""Clean title embeddings for retrieval v2 (table ``product_title_embeddings``).

* MiniLM (sentence-transformers ``paraphrase-multilingual-MiniLM-L12-v2``) over
  ``title_clean``.
* bge-m3 (local Ollama ``/api/embed``) over ``title_clean``.

``title_clean`` keeps model codes (F9, W26, Nf5062): stripping them does not
improve AUC (0.929 vs 0.925) and merges different models (similarity study,
D-042 / D-014). ``title_core`` is used only by the exact lane and the Jaccard.

Never the description: 64 % of the stored ``product_text_embeddings`` embed raw
HTML (H-032). Both vectors are L2-normalised so cosine = dot product.
"""

from __future__ import annotations

import json
import logging
import os
import time
import urllib.error
import urllib.request
from typing import Callable, Sequence

import numpy as np

log = logging.getLogger(__name__)

MINILM_MODEL = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
BGE_MODEL = "bge-m3"


def _normalize(m: np.ndarray) -> np.ndarray:
    m = np.asarray(m, dtype=np.float32)
    n = np.linalg.norm(m, axis=1, keepdims=True)
    n[n == 0] = 1.0
    return m / n


def pick_device(min_free_bytes: int = 1024**3) -> str:
    """'cuda' only when a CUDA torch build sees >= 1 GB free (the GPU is shared)."""
    try:
        import torch

        if torch.cuda.is_available():
            free, _ = torch.cuda.mem_get_info()
            if free >= min_free_bytes:
                return "cuda"
    except Exception:  # pragma: no cover
        pass
    return "cpu"


class MiniLMEncoder:
    """Lazy sentence-transformers encoder returning L2-normalised float32 rows."""

    def __init__(self, model_name: str = MINILM_MODEL, device: str | None = None):
        self.model_name = model_name
        self.device = device or pick_device()
        self._model = None

    def _load(self):
        if self._model is None:
            from sentence_transformers import SentenceTransformer

            self._model = SentenceTransformer(self.model_name, device=self.device)
        return self._model

    def encode(self, texts: Sequence[str], batch_size: int = 256) -> np.ndarray:
        model = self._load()
        emb = model.encode(
            list(texts), batch_size=batch_size, convert_to_numpy=True,
            normalize_embeddings=True, show_progress_bar=False,
        )
        return _normalize(emb)

    def info(self) -> dict:
        return {"model": self.model_name, "input": "title_clean", "device": self.device}


class OllamaUnavailable(RuntimeError):
    pass


class OllamaEmbedder:
    """bge-m3 through Ollama ``/api/embed`` with retry + exponential backoff.

    The GPU is shared with LLM agents: a request can wait while Ollama swaps
    models, so timeouts are generous and failures are retried. After
    ``max_retries`` failed attempts :class:`OllamaUnavailable` is raised and the
    caller leaves the remaining rows for ``embed_titles --only-missing``.
    """

    def __init__(
        self,
        base_url: str | None = None,
        model: str = BGE_MODEL,
        keep_alive: str = "5m",
        timeout: float = 180.0,
        max_retries: int = 5,
        backoff: float = 2.0,
        sleep: Callable[[float], None] = time.sleep,
    ):
        self.base_url = (base_url or os.environ.get("OLLAMA_BASE_URL") or "http://localhost:11434").rstrip("/")
        self.model = model
        self.keep_alive = keep_alive
        self.timeout = timeout
        self.max_retries = max_retries
        self.backoff = backoff
        self.sleep = sleep
        self.retries_used = 0

    def _post(self, path: str, payload: dict) -> dict:
        req = urllib.request.Request(
            self.base_url + path,
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
        )
        with urllib.request.urlopen(req, timeout=self.timeout) as resp:
            return json.loads(resp.read().decode("utf-8"))

    def embed(self, texts: Sequence[str]) -> np.ndarray:
        payload = {"model": self.model, "input": list(texts), "keep_alive": self.keep_alive, "truncate": True}
        last_exc: Exception | None = None
        for attempt in range(self.max_retries + 1):
            try:
                data = self._post("/api/embed", payload)
                emb = data.get("embeddings")
                if not emb or len(emb) != len(texts):
                    raise ValueError(f"bad /api/embed response: {str(data)[:200]}")
                return _normalize(np.asarray(emb, dtype=np.float32))
            except (urllib.error.URLError, TimeoutError, ConnectionError, ValueError, OSError) as exc:
                last_exc = exc
                if attempt == self.max_retries:
                    break
                wait = self.backoff * (2**attempt)
                self.retries_used += 1
                log.warning("ollama embed failed (%s); retry %d in %.0fs", exc, attempt + 1, wait)
                self.sleep(wait)
        raise OllamaUnavailable(f"Ollama {self.model} unavailable after {self.max_retries} retries: {last_exc}")

    def info(self) -> dict:
        digest = None
        try:
            req = urllib.request.Request(self.base_url + "/api/tags")
            with urllib.request.urlopen(req, timeout=10) as resp:
                for m in json.loads(resp.read().decode("utf-8")).get("models", []):
                    if m.get("name", "").split(":")[0] == self.model.split(":")[0]:
                        digest = m.get("digest", "")[:12]
        except Exception:  # pragma: no cover - informational only
            pass
        return {"model": self.model, "input": "title_clean", "digest": digest, "endpoint": "/api/embed"}


def unique_encode(texts: Sequence[str], encode: Callable[[list[str]], np.ndarray]) -> np.ndarray:
    """Encode each distinct text once and scatter the rows back."""
    uniq: dict[str, int] = {}
    inv = np.empty(len(texts), dtype=np.int64)
    for i, t in enumerate(texts):
        inv[i] = uniq.setdefault(t, len(uniq))
    emb = encode(list(uniq))
    return emb[inv]


# ----------------------------------------------------------------------------- DB I/O
def _copy_upsert(sql_types: list[str], columns: list[str], rows: list[tuple], upsert_sql: str) -> int:
    """COPY rows into a temp table, then run ``upsert_sql`` (reads ``_pte_tmp``).

    ``jsonb`` values are plain dicts. psycopg 3: binary COPY with pgvector's registered types; psycopg2 (psycopg 3
    blocked by application control, H-705): COPY text format (vectors as pgvector literals, dicts as JSON)."""
    from django.db import connection, transaction

    from saturation_engine.services import pg_compat

    if not rows:
        return 0
    with transaction.atomic():
        connection.ensure_connection()
        raw = connection.connection
        defs = ", ".join(f"{c} {t}" for c, t in zip(columns, sql_types))
        if pg_compat.psycopg3_usable() and pg_compat.is_psycopg3(raw):
            import psycopg
            from psycopg.types import TypeInfo
            from psycopg.types.json import Jsonb
            from pgvector.psycopg.vector import register_vector_info

            info = TypeInfo.fetch(raw, "vector")
            with psycopg.Cursor(raw) as cur:
                register_vector_info(cur, info)
                # explicit DROPs: inside an outer transaction (tests) ON COMMIT DROP never fires
                cur.execute("DROP TABLE IF EXISTS _pte_tmp")
                cur.execute(f"CREATE TEMP TABLE _pte_tmp ({defs}) ON COMMIT DROP")
                with cur.copy(f"COPY _pte_tmp ({', '.join(columns)}) FROM STDIN (FORMAT BINARY)") as cp:
                    cp.set_types(sql_types)
                    for row in rows:
                        cp.write_row(tuple(Jsonb(v) if t == "jsonb" else v for v, t in zip(row, sql_types)))
                cur.execute(upsert_sql)
                n = cur.rowcount
                cur.execute("DROP TABLE IF EXISTS _pte_tmp")
                return n
        with raw.cursor() as cur:
            cur.execute("DROP TABLE IF EXISTS _pte_tmp")
            cur.execute(f"CREATE TEMP TABLE _pte_tmp ({defs}) ON COMMIT DROP")
            pg_compat.copy_rows(cur, "_pte_tmp", columns, rows)
            cur.execute(upsert_sql)
            n = cur.rowcount
            cur.execute("DROP TABLE IF EXISTS _pte_tmp")
            return n


def upsert_minilm(pids: Sequence[int], vectors: np.ndarray, texts: Sequence[str], version: dict) -> int:
    mv = {"minilm": version}
    rows = [(int(p), vectors[i], texts[i], mv) for i, p in enumerate(pids)]
    return _copy_upsert(
        ["bigint", "vector", "text", "jsonb"],
        ["product_id", "emb", "txt", "mv"],
        rows,
        "INSERT INTO product_title_embeddings AS t "
        "(product_id, emb_minilm, text_used, model_versions, computed_at) "
        "SELECT product_id, emb, txt, mv, now() FROM _pte_tmp "
        "ON CONFLICT (product_id) DO UPDATE SET emb_minilm = EXCLUDED.emb_minilm, "
        "text_used = EXCLUDED.text_used, "
        "model_versions = t.model_versions || EXCLUDED.model_versions, computed_at = now()",
    )


def update_bge(pids: Sequence[int], vectors: np.ndarray, texts: Sequence[str], version: dict) -> int:
    mv = {"bge": version}
    rows = [(int(p), vectors[i], texts[i], mv) for i, p in enumerate(pids)]
    return _copy_upsert(
        ["bigint", "vector", "text", "jsonb"],
        ["product_id", "emb", "txt", "mv"],
        rows,
        "UPDATE product_title_embeddings t SET emb_bge = s.emb, text_used_bge = s.txt, "
        "model_versions = t.model_versions || s.mv, computed_at = now() "
        "FROM _pte_tmp s WHERE t.product_id = s.product_id",
    )
