"""One place for the bulk PostgreSQL I/O of the v2 pipeline that works with psycopg 3 *or* psycopg2 (H-705, H-715).

Django (5.x) picks psycopg 3 when ``import psycopg`` works and silently falls back to psycopg2 when it does not
(Windows application control blocked ``psycopg_binary`` on 2026-10-15: «DLL load failed while importing _psycopg»).
The pipeline used the psycopg 3 API on ``connection.connection`` directly (binary server-side cursors, ``cur.copy``,
``pgvector.psycopg``), which broke as soon as the connection was a psycopg2 one. Everything that needs the raw
connection goes through here:

* :func:`fetch_vectors`       pgvector column -> (ids int64, float32 (n, dim)); same result on both drivers.
* :func:`iter_batches`        ``fetchmany`` batches from a client or named (server-side) cursor.
* :func:`copy_rows`           ``COPY table (cols) FROM STDIN`` of Python rows (psycopg 3 ``cur.copy`` or psycopg2
                              ``copy_expert`` over the COPY text format).
* :func:`parse_pgvector_send` / :func:`parse_halfvec`   pure parsers of ``vector_send`` / ``halfvec_send`` bytes.

``MSE_FORCE_PSYCOPG2=1`` makes :func:`psycopg3_usable` answer False (tests, and to rehearse the blocked machine).
"""
from __future__ import annotations

import datetime as _dt
import io
import json
import math
import os
from typing import Iterable, Iterator, Sequence

import numpy as np

_USABLE: bool | None = None


def psycopg3_usable() -> bool:
    """True when ``import psycopg`` works (cached) and ``MSE_FORCE_PSYCOPG2`` is not set."""
    global _USABLE
    if os.environ.get("MSE_FORCE_PSYCOPG2", "").strip() not in ("", "0"):
        return False
    if _USABLE is None:
        try:
            import psycopg  # noqa: F401
            _USABLE = True
        except ImportError:  # DLL blocked by application control, or not installed
            _USABLE = False
    return _USABLE


def raw_connection():
    """The DB-API connection behind Django's default connection (same transaction); psycopg 3 or psycopg2."""
    from django.db import connection

    connection.ensure_connection()
    return connection.connection


def is_psycopg3(raw=None) -> bool:
    raw = raw if raw is not None else raw_connection()
    return type(raw).__module__.split(".")[0] == "psycopg"


# ----------------------------------------------------------------------------- pure parsers
def parse_pgvector_send(blobs: Sequence[bytes], dim: int) -> np.ndarray:
    """pgvector ``vector_send`` bytes (uint16 dim, uint16 unused, ``dim`` x float4 big-endian) -> float32 (n, dim)."""
    if not len(blobs):
        return np.zeros((0, dim), dtype=np.float32)
    buf = b"".join(bytes(b) for b in blobs)
    width = 4 + 4 * dim
    if len(buf) != width * len(blobs):
        raise ValueError(f"unexpected vector payload size (dim != {dim}?)")
    raw = np.frombuffer(buf, dtype=np.uint8).reshape(len(blobs), width)[:, 4:]
    return np.ascontiguousarray(raw).view(">f4").astype(np.float32)


def parse_halfvec(blobs: Sequence[bytes], dim: int = 1024) -> np.ndarray:
    """pgvector ``halfvec_send`` bytes (uint16 dim, uint16 unused, ``dim`` x float16 big-endian) -> float32 (n, dim)."""
    if not len(blobs):
        return np.zeros((0, dim), dtype=np.float32)
    raw = np.frombuffer(b"".join(bytes(b) for b in blobs), dtype=np.uint8).reshape(len(blobs), 4 + 2 * dim)
    return raw[:, 4:].copy().view(">f2").astype(np.float32)


def copy_text_value(v) -> str:
    """One value in PostgreSQL COPY text format (``\\N`` = NULL). Pure."""
    if v is None:
        return "\\N"
    if isinstance(v, np.ndarray):  # pgvector literal, float32 round trip
        return "[" + ",".join(repr(float(x)) for x in v.astype(np.float32).tolist()) + "]"
    if isinstance(v, np.generic):
        v = v.item()
    if isinstance(v, bool):
        return "t" if v else "f"
    if isinstance(v, float):
        return "NaN" if math.isnan(v) else ("Infinity" if v > 0 else "-Infinity") if math.isinf(v) else repr(v)
    if isinstance(v, int):
        return str(v)
    if isinstance(v, (dict, list)):
        v = json.dumps(v)
    elif isinstance(v, (_dt.datetime, _dt.date)):
        v = v.isoformat()
    s = str(v)
    return s.replace("\\", "\\\\").replace("\t", "\\t").replace("\n", "\\n").replace("\r", "\\r")


def copy_text_lines(rows: Iterable[Sequence]) -> Iterator[str]:
    for row in rows:
        yield "\t".join(copy_text_value(v) for v in row) + "\n"


# ----------------------------------------------------------------------------- reads
def iter_batches(sql: str, params: Sequence | None = None, chunk: int = 100_000, name: str | None = None):
    """Yield lists of rows. ``name`` makes it a server-side cursor (inside ``transaction.atomic``, as both drivers
    require): libpq does not buffer the whole result."""
    from django.db import transaction

    raw = raw_connection()
    if name is None:
        with raw.cursor() as cur:
            cur.execute(sql, list(params) if params is not None else None)
            while True:
                rows = cur.fetchmany(chunk)
                if not rows:
                    break
                yield rows
        return
    with transaction.atomic(), raw.cursor(name=name) as cur:
        cur.execute(sql, list(params) if params is not None else None)
        while True:
            rows = cur.fetchmany(chunk)
            if not rows:
                break
            yield rows


def fetch_vectors(sql: str, params: Sequence | None, dim: int) -> tuple[np.ndarray, np.ndarray]:
    """Run ``SELECT id, vector_column ...`` -> (ids int64, float32 (n, dim)); rows with a NULL vector are skipped.

    psycopg 3: binary server-side cursor (pgvector's binary format parsed with numpy, ~50x faster than text).
    psycopg2 (psycopg 3 blocked): the same query wrapped as ``SELECT id, vector_send(vec::vector) FROM (...)`` on a
    named cursor, so the bytes are the same float4 payload; identical result, same row order.
    """
    id_parts: list[np.ndarray] = []
    mat_parts: list[np.ndarray] = []
    if psycopg3_usable() and is_psycopg3():
        import psycopg
        from django.db import transaction

        width = 4 + 4 * dim
        # Django uses client-side-binding cursors, which cannot return binary rows; a named cursor needs a txn.
        with transaction.atomic(), psycopg.ServerCursor(raw_connection(), "mse_fetch_vectors") as cur:
            cur.execute(sql, params, binary=True)
            while True:
                batch = cur.fetchmany(4096)
                if not batch:
                    break
                rows = [r for r in batch if r[1] is not None]
                if not rows:
                    continue
                buf = b"".join(bytes(r[1]) for r in rows)
                if len(buf) != width * len(rows):
                    raise ValueError(f"unexpected vector payload size (dim != {dim}?)")
                arr = np.frombuffer(buf, dtype=np.uint8).reshape(len(rows), width)[:, 4:]
                mat_parts.append(np.ascontiguousarray(arr).view(">f4").astype(np.float32))
                id_parts.append(np.fromiter((r[0] for r in rows), dtype=np.int64, count=len(rows)))
    else:
        wrapped = f"SELECT q.c0, vector_send(q.c1::vector) FROM ({sql}) AS q(c0, c1)"
        for batch in iter_batches(wrapped, params, 4096, name="mse_fetch_vectors"):
            rows = [r for r in batch if r[1] is not None]
            if not rows:
                continue
            mat_parts.append(parse_pgvector_send([r[1] for r in rows], dim))
            id_parts.append(np.fromiter((r[0] for r in rows), dtype=np.int64, count=len(rows)))
    if not id_parts:
        return np.zeros(0, dtype=np.int64), np.zeros((0, dim), dtype=np.float32)
    return np.concatenate(id_parts), np.concatenate(mat_parts)


# ----------------------------------------------------------------------------- writes
def copy_rows(cur, table: str, columns: Sequence[str], rows: Iterable[Sequence], progress=None,
              every: int = 100_000, block: int = 20_000) -> int:
    """``COPY table (columns) FROM STDIN`` of ``rows`` through ``cur`` (a cursor of the raw connection).

    psycopg 3 cursors use ``cur.copy`` (``write_row``; types adapted by the driver). Otherwise the COPY
    text format is sent (``copy_expert`` on psycopg2) in blocks of ``block`` rows (numpy vectors as pgvector literals, dict/list as JSON, NULL for None).
    Returns the number of rows written. ``progress(n)`` is called every ``every`` rows."""
    stmt = f"COPY {table} ({', '.join(columns)}) FROM STDIN"
    n = 0
    native = hasattr(cur, "copy")
    if native and psycopg3_usable():
        with cur.copy(stmt) as cp:
            for row in rows:
                cp.write_row(row)
                n += 1
                if progress and n % every == 0:
                    progress(n)
        return n
    buf: list[str] = []

    def flush():
        if not buf:
            return
        if native:  # psycopg 3 cursor with MSE_FORCE_PSYCOPG2 (tests): same text format through cp.write
            with cur.copy(stmt) as cp:
                cp.write("".join(buf))
        else:
            cur.copy_expert(stmt, io.StringIO("".join(buf)))
        buf.clear()

    for line in copy_text_lines(rows):
        buf.append(line)
        n += 1
        if len(buf) >= block:
            flush()
        if progress and n % every == 0:
            progress(n)
    flush()
    return n
