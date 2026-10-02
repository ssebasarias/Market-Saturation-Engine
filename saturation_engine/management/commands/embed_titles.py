"""Embed clean product titles into ``product_title_embeddings`` (retrieval v2).

    py manage.py embed_titles [--only-missing] [--skip-bge] [--batch 256]
                              [--bge-batch 64] [--keep-alive 5m] [--limit N]

1. MiniLM (``paraphrase-multilingual-MiniLM-L12-v2``) over ``title_clean`` for
   every product (GPU only if a CUDA torch build sees >= 1 GB free, else CPU).
   ``title_clean`` keeps model codes (F9, W26, Nf5062); ``title_core`` is only
   used by the exact lane and the token Jaccard (D-042 / D-014).
2. bge-m3 via Ollama ``/api/embed`` over ``title_clean`` in batches of 64,
   with retry + backoff. If Ollama keeps failing, the MiniLM part is already
   stored and the rest of bge is left for ``--only-missing``.

``--only-missing`` recomputes only rows without an embedding or whose stored
input text differs from the current ``title_clean`` (new hygiene version). Distinct texts are encoded once.
"""

from __future__ import annotations

import time

from django.core.management.base import BaseCommand, CommandError
from django.db import connection

from saturation_engine.services import title_embeddings as te

WRITE_EVERY = 4096


def get_minilm_encoder():
    return te.MiniLMEncoder()


def get_bge_embedder(keep_alive: str, timeout: float = 180.0, retries: int = 5):
    return te.OllamaEmbedder(keep_alive=keep_alive, timeout=timeout, max_retries=retries)


def _texts(row) -> tuple[str, str]:
    """(MiniLM input, bge-m3 input): both ``title_clean`` (fallbacks: raw title, title_core)."""
    pid, core, clean, title = row
    text = clean or (title or "").strip().lower() or core or ""
    return text, text


class Command(BaseCommand):
    help = "Embed title_clean with MiniLM and bge-m3 (via Ollama) into product_title_embeddings."

    def add_arguments(self, parser):
        parser.add_argument("--only-missing", action="store_true")
        parser.add_argument("--skip-bge", action="store_true")
        parser.add_argument("--batch", type=int, default=256, help="MiniLM encode batch size")
        parser.add_argument("--bge-batch", type=int, default=64)
        parser.add_argument("--keep-alive", default="5m", help="Ollama keep_alive for bge-m3")
        parser.add_argument("--bge-timeout", type=float, default=180.0, help="seconds per /api/embed call")
        parser.add_argument("--bge-retries", type=int, default=5, help="retries (exponential backoff) per batch")
        parser.add_argument("--limit", type=int, default=None)

    def log(self, msg: str):
        self.stdout.write(msg)
        self.stdout.flush()

    def handle(self, *args, **opts):
        t0 = time.perf_counter()
        with connection.cursor() as cur:
            cur.execute(
                "SELECT p.product_id, p.title_core, p.title_clean, p.title, "
                "e.product_id IS NOT NULL, e.text_used, e.emb_bge IS NOT NULL, e.text_used_bge "
                "FROM products p LEFT JOIN product_title_embeddings e ON e.product_id = p.product_id "
                "ORDER BY p.product_id" + (f" LIMIT {int(opts['limit'])}" if opts["limit"] else "")
            )
            rows = cur.fetchall()
        self.log(f"products: {len(rows)}")

        # ---------------------------------------------------------------- MiniLM
        todo = []
        for r in rows:
            minilm_text, _ = _texts(r[:4])
            if not opts["only_missing"] or not r[4] or r[5] != minilm_text:
                todo.append((r[0], minilm_text))
        stats = {"minilm_todo": len(todo)}
        t = time.perf_counter()
        if todo:
            enc = get_minilm_encoder()
            info = {**enc.info(), "input": "title_clean"}
            texts = [x[1] for x in todo]
            n_unique = len(set(texts))
            done = 0
            for s in range(0, len(todo), WRITE_EVERY):
                part = todo[s : s + WRITE_EVERY]
                ptexts = [x[1] for x in part]
                vecs = te.unique_encode(ptexts, lambda u: enc.encode(u, batch_size=opts["batch"]))
                te.upsert_minilm([x[0] for x in part], vecs, ptexts, info)
                done += len(part)
                self.log(f"  minilm {done}/{len(todo)} ({time.perf_counter() - t:.1f}s)")
            stats.update(minilm_unique_texts=n_unique, minilm_device=info["device"])
        stats["minilm_seconds"] = round(time.perf_counter() - t, 1)
        self.log(f"minilm: {stats}")

        # ---------------------------------------------------------------- bge-m3
        if opts["skip_bge"]:
            self.log("bge: skipped (--skip-bge)")
        else:
            todo = []
            for r in rows:
                _, bge_text = _texts(r[:4])
                if not opts["only_missing"] or not r[6] or r[7] != bge_text:
                    todo.append((r[0], bge_text))
            stats["bge_todo"] = len(todo)
            t = time.perf_counter()
            emb = get_bge_embedder(opts["keep_alive"], opts["bge_timeout"], opts["bge_retries"])
            info = {**emb.info(), "input": "title_clean"}
            # distinct texts once; map back when writing
            uniq: dict[str, list[int]] = {}
            for pid, text in todo:
                uniq.setdefault(text, []).append(pid)
            texts = list(uniq)
            stats["bge_unique_texts"] = len(texts)
            pending_pids, pending_vecs, pending_txt = [], [], []
            done = 0
            written = 0
            failed = False
            for s in range(0, len(texts), opts["bge_batch"]):
                batch = texts[s : s + opts["bge_batch"]]
                try:
                    vecs = emb.embed(batch)
                except te.OllamaUnavailable as exc:
                    self.stderr.write(f"bge: {exc} -> stopping; rerun with --only-missing")
                    failed = True
                    break
                for text, vec in zip(batch, vecs):
                    for pid in uniq[text]:
                        pending_pids.append(pid)
                        pending_vecs.append(vec)
                        pending_txt.append(text)
                done += len(batch)
                if len(pending_pids) >= WRITE_EVERY:
                    written += te.update_bge(pending_pids, pending_vecs, pending_txt, info)
                    pending_pids, pending_vecs, pending_txt = [], [], []
                    el = time.perf_counter() - t
                    self.log(f"  bge {done}/{len(texts)} texts ({el:.1f}s, {done / max(el, 1e-9):.0f} texts/s)")
            if pending_pids:
                written += te.update_bge(pending_pids, pending_vecs, pending_txt, info)
            stats.update(
                bge_rows_written=written, bge_failed=failed, bge_retries=emb.retries_used,
                bge_seconds=round(time.perf_counter() - t, 1),
                bge_texts_per_s=round(done / max(time.perf_counter() - t, 1e-9), 1),
            )
            self.log(f"bge: { {k: v for k, v in stats.items() if k.startswith('bge')} }")
            # A silent rc 0 hid a down Ollama after the PC restart (2026-10-02): fail loudly.
            if failed:
                raise CommandError(
                    f"bge-m3: Ollama no responde; se escribieron {written} de {len(todo)} embeddings pendientes. "
                    "Arranca Ollama (ollama serve) y repite con --only-missing."
                )
            if todo and written == 0:
                raise CommandError(
                    f"bge-m3: habia {len(todo)} embeddings pendientes y no se escribio ninguno."
                )
        stats["total_seconds"] = round(time.perf_counter() - t0, 1)
        self.log(f"done: {stats}")
