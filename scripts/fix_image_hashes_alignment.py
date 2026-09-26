"""Recalcula los hashes de ``image_hashes`` que quedaron desalineados de ``product_images.url`` (H-365).

Causa (H-380): el loader hace *upsert* de ``product_images`` por ``(product_id, position)``. Cuando Dropi reordena o
acorta la galería de un producto, la fila de la posición 0 recibe la URL nueva pero conserva el hash de la foto
anterior (``image_hashes`` es por ``image_id`` y nadie lo invalida), y las posiciones que ya no existen en la galería
se quedan como filas huérfanas (el loader nunca las borra), a menudo con la URL nueva repetida. Por eso una misma URL
aparece dos veces en el producto con pHash distintos.

Filas afectadas (``--scope``):

* ``dup`` (defecto): las filas de una URL que se repite en el producto con ≥ 2 pHash ``OK`` distintos. Al menos una de
  ellas es seguro que está desalineada; se recalculan todas desde su URL de hoy (una descarga por URL).
* ``gallery``: además, las filas de las posiciones vigentes (``position`` < longitud de ``raw_data.gallery``) de los
  productos con filas huérfanas: su galería cambió, así que su hash puede ser de otra foto aunque la URL no se repita.

Solo escribe ``image_hashes`` (``UPDATE`` de las filas existentes, con los mismos campos que
``compute_image_hashes``) y solo con ``--apply``. Una descarga fallida no sobrescribe el hash existente. Las filas
huérfanas de ``product_images`` no se tocan (borrarlas es una decisión del dueño, como D-184).

    py scripts/fix_image_hashes_alignment.py --dry-run                       # cuenta, sin descargar
    py scripts/fix_image_hashes_alignment.py --dry-run --limit 200           # descarga 200 filas y dice cuántas cambiarían
    py scripts/fix_image_hashes_alignment.py --apply --limit 500             # corrige las primeras 500 filas
    py scripts/fix_image_hashes_alignment.py --apply --scope gallery --json-out docs/evidencia/.../fix.json

``--limit`` cuenta filas pero toma productos enteros (orden por ``product_id``); ``--dry-run`` sin ``--limit`` no
descarga nada.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from collections import Counter
from collections.abc import Callable, Iterable, Sequence
from pathlib import Path
from typing import NamedTuple

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from saturation_engine.console import utf8_stdio  # noqa: E402

utf8_stdio()
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

import django  # noqa: E402

django.setup()

from django.db import connection  # noqa: E402
from django.utils import timezone  # noqa: E402

from saturation_engine.management.commands.compute_image_hashes import Command as HashCommand  # noqa: E402
from saturation_engine.services import image_hashing as ih  # noqa: E402

SCOPES = ("dup", "gallery")


class Row(NamedTuple):
    image_id: int
    product_id: int
    position: int
    url: str | None
    phash: str | None  # the hash stored today (OK rows only; None = no OK hash)
    why: str  # "dup" | "gallery"


_DUP_SQL = """
WITH d AS (
    SELECT pi.product_id, pi.url
    FROM product_images pi JOIN image_hashes ih ON ih.image_id = pi.id AND ih.status = 'OK'
    GROUP BY pi.product_id, pi.url HAVING count(DISTINCT ih.phash) > 1
)
SELECT pi.id, pi.product_id, pi.position, pi.url, ih.phash, 'dup'
FROM product_images pi
JOIN d ON d.product_id = pi.product_id AND d.url = pi.url
LEFT JOIN image_hashes ih ON ih.image_id = pi.id AND ih.status = 'OK'
"""

_GALLERY_SQL = """
WITH g AS (
    SELECT p.product_id,
           CASE WHEN jsonb_typeof(p.raw_data->'gallery') = 'array' THEN jsonb_array_length(p.raw_data->'gallery')
                ELSE 0 END AS n_gallery
    FROM products p
    WHERE p.product_id IN (SELECT product_id FROM product_images GROUP BY product_id HAVING max(position) >= 1)
), changed AS (
    SELECT g.product_id, g.n_gallery FROM g
    WHERE EXISTS (SELECT 1 FROM product_images i WHERE i.product_id = g.product_id AND i.position >= g.n_gallery)
)
SELECT pi.id, pi.product_id, pi.position, pi.url, ih.phash, 'gallery'
FROM product_images pi
JOIN changed c ON c.product_id = pi.product_id AND pi.position < c.n_gallery
JOIN image_hashes ih ON ih.image_id = pi.id AND ih.status = 'OK'
"""


def select_affected(scope: str = "dup") -> list[Row]:
    """Filas afectadas (solo lectura), ordenadas por (product_id, position); una fila solo una vez (``dup`` gana)."""
    if scope not in SCOPES:
        raise ValueError(f"scope {scope!r}; use {SCOPES}")
    rows: dict[int, Row] = {}
    with connection.cursor() as cur:
        for sql in (_DUP_SQL, _GALLERY_SQL) if scope == "gallery" else (_DUP_SQL,):
            cur.execute(sql)
            for iid, pid, pos, url, ph, why in cur.fetchall():
                rows.setdefault(int(iid), Row(int(iid), int(pid), int(pos), url, ph, why))
    return sorted(rows.values(), key=lambda r: (r.product_id, r.position, r.image_id))


def take_products(rows: Sequence[Row], limit: int | None) -> list[Row]:
    """Las primeras filas hasta ``limit`` sin partir un producto (el primero entra aunque lo supere; pura)."""
    if limit is None:
        return list(rows)
    out: list[Row] = []
    i = 0
    while i < len(rows):
        j = i
        while j < len(rows) and rows[j].product_id == rows[i].product_id:
            j += 1
        if out and len(out) + (j - i) > limit:
            break
        out.extend(rows[i:j])
        i = j
        if len(out) >= limit:
            break
    return out


def hash_urls(rows: Sequence[Row], fetch: Callable | None = None, **fetch_kwargs) -> dict[str, ih.HashOutcome]:
    """``{url_pedida: HashOutcome}``: una descarga por URL distinta (con sus grafías alternativas, H-220)."""
    cdn = ih.image_cdn_base()
    cands: dict[str, list[str]] = {}
    for r in rows:
        urls = ih.image_url_candidates(r.url, cdn_base=cdn)
        if urls:
            cands.setdefault(urls[0], urls)
    fetch = fetch or ih.run_fetch_and_hash
    outcomes = fetch([(u, cands[u]) for u in cands], **fetch_kwargs) if cands else []
    by_key = {oc.key: oc for oc in outcomes}
    return {r.url: by_key.get((ih.image_url_candidates(r.url, cdn_base=cdn) or [None])[0]) for r in rows}


def plan_updates(rows: Iterable[Row], outcome_of: dict) -> tuple[list[tuple[Row, object]], Counter]:
    """Qué filas cambian (pura): el pHash nuevo difiere del guardado → se escribe; igual → no; descarga o
    decodificación fallida → se deja el hash existente."""
    stats: Counter = Counter()
    updates = []
    for r in rows:
        oc = outcome_of.get(r.url)
        if oc is None:
            stats["sin_url"] += 1
        elif oc.status != ih.STATUS_OK or oc.hashes is None:
            stats["error_descarga"] += 1
        elif oc.hashes.phash != r.phash:
            stats["corregidas"] += 1
            updates.append((r, oc))
        else:
            stats["sin_cambio"] += 1
    return updates, stats


def apply_updates(updates: Sequence[tuple[Row, object]]) -> int:
    """``UPDATE`` de ``image_hashes`` (mismos campos que ``compute_image_hashes``); devuelve las filas escritas."""
    now = timezone.now()
    objs = [HashCommand._to_model(r.image_id, r.product_id, oc, now) for r, oc in updates]
    HashCommand._write(objs)
    return len(objs)


def main(argv: list[str] | None = None, fetch: Callable | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    mode = ap.add_mutually_exclusive_group(required=True)
    mode.add_argument("--dry-run", action="store_true", help="no escribe (con --limit descarga y compara)")
    mode.add_argument("--apply", action="store_true", help="escribe image_hashes")
    ap.add_argument("--scope", choices=SCOPES, default="dup")
    ap.add_argument("--limit", type=int, default=None, help="filas (productos enteros)")
    ap.add_argument("--concurrency", type=int, default=8)
    ap.add_argument("--max-rps", type=float, default=10.0)
    ap.add_argument("--json-out", default=None)
    args = ap.parse_args(argv)
    t0 = time.perf_counter()

    rows = select_affected(args.scope)
    by_why = Counter(r.why for r in rows)
    summary: dict = {
        "scope": args.scope, "mode": "apply" if args.apply else "dry-run", "limit": args.limit,
        "affected": {"rows": len(rows), "products": len({r.product_id for r in rows}),
                     "urls": len({(r.product_id, r.url) for r in rows}), "by_criterion": dict(by_why),
                     "main_position_rows": sum(1 for r in rows if r.position == 0)},
    }
    print(f"afectadas ({args.scope}): {len(rows):,} filas de {summary['affected']['products']:,} productos "
          f"({dict(by_why)}); posición 0: {summary['affected']['main_position_rows']:,}", flush=True)
    todo = take_products(rows, args.limit)
    if args.dry_run and args.limit is None:
        summary["processed"] = {"rows": 0, "note": "dry-run sin --limit: no descarga"}
    else:
        outcome_of = hash_urls(todo, fetch, concurrency=args.concurrency, max_rps=args.max_rps)
        updates, stats = plan_updates(todo, outcome_of)
        written = apply_updates(updates) if args.apply else 0
        by_crit = {why: dict(plan_updates([r for r in todo if r.why == why], outcome_of)[1])
                   for why in sorted({r.why for r in todo})}
        summary["processed"] = {"rows": len(todo), "products": len({r.product_id for r in todo}), **stats,
                                "written": written,
                                "corrected_main_position": sum(1 for r, _ in updates if r.position == 0),
                                "by_criterion": by_crit}
        print(f"procesadas {len(todo):,} filas: {dict(stats)}; escritas {written:,}", flush=True)
    summary["seconds"] = round(time.perf_counter() - t0, 1)
    if args.json_out:
        p = Path(args.json_out)
        p = p if p.is_absolute() else ROOT / p
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
