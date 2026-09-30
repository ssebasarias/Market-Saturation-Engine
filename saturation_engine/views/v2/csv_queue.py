"""Colas de pares leídos de un CSV (``--queues dropi --pairs-csv FILE``; agente-cola-dropi, D-585, propuesta).

Para pares que se eligieron fuera del sistema. La primera es ``dropi``: cada candidato de las sondas del buscador de
Dropi con sesión (2026-09-28) frente a los listados de otra identidad que Dropi devolvió por nombre, con IA o por foto
(``scripts/exp/dropi_probe_pairs.py`` construye el CSV). Sirve para etiquetar lo que el emparejamiento no une.

* CSV con cabecera; columnas ``pid_a``, ``pid_b`` y, opcional, ``origin`` (otras columnas se ignoran). Cada fila da
  el par canónico (menor, mayor). Filas inválidas (ids que no son enteros positivos, ``pid_a == pid_b``, ``origin``
  que no cumple ``[a-z0-9_:.-]{1,64}``, el patrón de ``pair_labels.origin``) y repetidos (se queda la primera) se
  cuentan y se saltan. ``origin`` vacío o sin columna → el nombre de la cola.
* Con BD: fuera los pares con etiqueta de ``label_sources`` (HUMAN y CLAUDE en el script), los de ``skip`` (otros
  lotes), los que tienen un lado que no está en ``products`` o no es vendible hoy (``PRODUCT`` activo, como las demás
  colas) y los de la misma cuenta. La identidad de proveedor la decide quien construye el CSV.
* El orden es el del CSV: quien lo construye decide la prioridad y la mezcla. ``limit`` corta al final (0 = todos).
* Sin juez ni ``p_same`` (D-193); el ``origin`` va a ``pair_labels.origin``, así que no debe decir qué se espera
  del par (el grupo «positivo»/«negativo» va aparte, en la evidencia).

Solo para el script de exportación; la API no la ofrece.
"""

from __future__ import annotations

import csv
import io
import re
from collections import Counter
from pathlib import Path

from saturation_engine.services import labels_common

from .common import fetch_dicts

CSV_QUEUES = ("dropi",)
ORIGIN_OK = re.compile(r"^[a-z0-9_:.-]{1,64}$")
MAX_PID = 2**63 - 1


def is_csv_queue(name: str) -> bool:
    return name.lower() in CSV_QUEUES


def _pid(raw) -> int | None:
    try:
        v = int(str(raw).strip())
    except (TypeError, ValueError):
        return None
    return v if 1 <= v <= MAX_PID else None


def parse_pairs_csv(text: str, queue: str) -> tuple[list[dict], dict]:
    """Puro. Texto del CSV → ``([{pid_a, pid_b, origin, line}], stats)``; ``ValueError`` si faltan columnas."""
    reader = csv.DictReader(io.StringIO(text.lstrip("﻿")))
    cols = {c.strip().lower() for c in (reader.fieldnames or [])}
    if not {"pid_a", "pid_b"} <= cols:
        raise ValueError(f"el CSV debe tener las columnas pid_a,pid_b (y opcional origin); tiene {sorted(cols)}")
    out: list[dict] = []
    seen: set[tuple[int, int]] = set()
    invalid: list[tuple[int, str]] = []
    duplicates = 0
    for line, row in enumerate(reader, start=2):
        row = {(k or "").strip().lower(): (v or "").strip() for k, v in row.items() if k is not None}
        a, b = _pid(row.get("pid_a")), _pid(row.get("pid_b"))
        origin = (row.get("origin") or "").lower() or queue
        if a is None or b is None:
            invalid.append((line, "id no válido"))
            continue
        if a == b:
            invalid.append((line, "pid_a = pid_b"))
            continue
        if not ORIGIN_OK.match(origin):
            invalid.append((line, f"origin no válido {origin[:30]!r}"))
            continue
        k = (a, b) if a < b else (b, a)
        if k in seen:
            duplicates += 1
            continue
        seen.add(k)
        out.append({"pid_a": k[0], "pid_b": k[1], "origin": origin, "line": line})
    stats = {"rows": len(out) + len(invalid) + duplicates, "valid": len(out), "invalid": len(invalid),
             "invalid_examples": invalid[:10], "duplicates": duplicates}
    return out, stats


def csv_pairs(path: Path, queue: str, limit: int, skip, *, label_sources=(labels_common.SOURCE_HUMAN,)
              ) -> tuple[list[dict], str, dict]:
    """Pares de la cola ``queue`` leídos de ``path`` → ``(raw, source, info)`` para :func:`review.enrich_pairs`."""
    rows, stats = parse_pairs_csv(Path(path).read_text(encoding="utf-8"), queue)
    info = {"queue": queue, "path": str(path), **stats, "excluded_labeled": 0, "excluded_other_batch": 0,
            "missing_product": 0, "not_sellable": 0, "same_supplier": 0, "limit": limit}
    skip_set = {(min(int(a), int(b)), max(int(a), int(b))) for a, b in skip}
    keys = [(r["pid_a"], r["pid_b"]) for r in rows]
    labeled: set[tuple[int, int]] = set()
    if keys and label_sources:
        labeled = {(int(r["pid_a"]), int(r["pid_b"])) for r in fetch_dicts(
            "SELECT DISTINCT l.pid_a, l.pid_b FROM pair_labels l "
            "JOIN unnest(%s::bigint[], %s::bigint[]) AS k(a, b) ON l.pid_a = k.a AND l.pid_b = k.b "
            f"WHERE l.source IN ({labels_common.sql_source_list(label_sources)})",
            [[a for a, _ in keys], [b for _, b in keys]])}
    pids = sorted({p for k in keys for p in k})
    prod = {int(r["product_id"]): r for r in fetch_dicts(
        "SELECT product_id, supplier_id, is_active, listing_kind FROM products WHERE product_id = ANY(%s)",
        [pids])} if pids else {}
    raw: list[dict] = []
    for r in rows:
        k = (r["pid_a"], r["pid_b"])
        if k in labeled:
            info["excluded_labeled"] += 1
            continue
        if k in skip_set:
            info["excluded_other_batch"] += 1
            continue
        pa, pb = prod.get(k[0]), prod.get(k[1])
        if pa is None or pb is None:
            info["missing_product"] += 1
            continue
        if not all(p["is_active"] and p["listing_kind"] == "PRODUCT" for p in (pa, pb)):
            info["not_sellable"] += 1
            continue
        if pa["supplier_id"] is not None and pa["supplier_id"] == pb["supplier_id"]:
            info["same_supplier"] += 1
            continue
        raw.append({"pid_a": k[0], "pid_b": k[1], "origin": r["origin"], "relation": queue})
    if limit and len(raw) > limit:
        raw = raw[:limit]
    info["n"] = len(raw)
    info["by_origin"] = dict(sorted(Counter(p["origin"] for p in raw).items()))
    return raw, "csv", info
