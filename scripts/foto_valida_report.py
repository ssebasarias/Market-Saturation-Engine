"""Informe de foto válida (H-537, D-545…D-547 propuestas): qué entregables de un build no tienen ninguna foto real del
producto según el detector SigLIP texto-imagen (``photo_content``) y cuáles caerían con la regla de ``ranking-v4f``.

    py scripts/foto_valida_report.py --build cv2.8 --out docs/evidencia/foto-valida/informe-cv2.8.md \\
        --csv docs/evidencia/foto-valida/caen-cv2.8.csv

Solo lectura. Toma el ranking **persistido** del build (``winners_v2.ranking_version``, ``is_deliverable``,
``rank_v2``) y recalcula en memoria el estado de foto de sus candidatos con la configuración de ese ranking más
``exclude_non_product_photo`` (la regla de ``ranking-v4f``). «Cae» = pasaba la regla ``sin_foto`` de su ranking y deja
de pasarla solo por la foto no-producto (estado ``no_producto``). Las cifras de fotos salen de los listados de hoy.
"""

from __future__ import annotations

import argparse
import csv
import os
import sys
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from saturation_engine.console import utf8_stdio  # noqa: E402

utf8_stdio()
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

import django  # noqa: E402

django.setup()

from django.db import connection  # noqa: E402

from saturation_engine.services import photo_content as pc  # noqa: E402
from saturation_engine.services.winners_v2 import ranking as rk  # noqa: E402

FAILING = {rk.PHOTO_NONE, rk.PHOTO_BROKEN, rk.PHOTO_PLACEHOLDER, rk.PHOTO_NOT_PRODUCT}


def _rows(sql, params=None):
    with connection.cursor() as cur:
        cur.execute(sql, params or [])
        return cur.fetchall()


def product_scores(pids: list[int], version: str) -> dict[int, list[tuple[float, bool]]]:
    out: dict[int, list] = {}
    for k in range(0, len(pids), 20000):
        for pid, score, ok in _rows("SELECT product_id, score, is_product_photo FROM photo_content "
                                    "WHERE detector_version = %s AND product_id = ANY(%s)",
                                    [version, pids[k:k + 20000]]):
            out.setdefault(int(pid), []).append((float(score), bool(ok)))
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--build", required=True)
    ap.add_argument("--detector", default=pc.DEFAULT_DETECTOR)
    ap.add_argument("--list-top", type=int, default=100, help="listar los que caen en los N primeros (default 100)")
    ap.add_argument("--out", default=None, help="Markdown del informe")
    ap.add_argument("--csv", default=None, help="CSV con todos los entregables que caen")
    ap.add_argument("--candidates", action="store_true",
                    help="medir todos los candidatos, no solo los entregables (más memoria)")
    a = ap.parse_args()
    t0 = time.monotonic()
    det = pc.load_detector(a.detector)
    wins = {int(c): (bool(cand), deliv, rank, ver) for c, cand, deliv, rank, ver in _rows(
        "SELECT cluster_id, is_candidate, is_deliverable, rank_v2, ranking_version FROM winners_v2 "
        "WHERE build_version = %s", [a.build])}
    versions = {v[3] for v in wins.values() if v[3]}
    if len(versions) != 1:
        print(f"el build {a.build} no tiene un único ranking persistido: {versions}", file=sys.stderr)
        return 2
    stored = versions.pop()
    base_cfg = rk.get_ranking(stored)
    flag_cfg = rk.get_ranking(stored)
    flag_cfg["gate"]["exclude_non_product_photo"] = True
    flag_cfg["gate"]["photo_detector"] = det.version
    cands = sorted(c for c, v in wins.items() if v[0] and (a.candidates or v[1]))
    feats = rk.load_value_features(a.build, cands, flag_cfg)
    rows = []
    for cid in cands:
        f = feats.get(cid)
        if f is None:
            continue
        st_flag = f.photo_status
        n_np = f.n_photo_not_product or 0
        f.finalize(base_cfg)  # the same listings (flags kept) under the stored ranking's photo rule
        st_base = f.photo_status
        falls = st_flag == rk.PHOTO_NOT_PRODUCT and st_base not in FAILING
        _c, deliv, rank, _v = wins[cid]
        rows.append({"cluster_id": cid, "deliverable": bool(deliv), "rank_v2": rank, "falls": falls,
                     "status_base": st_base, "status_flag": st_flag, "n_listings": len(f.listings),
                     "n_not_product": n_np, "title": (f.canonical_title or "")[:70],
                     "products": [x.product_id for x in f.listings],
                     "image_url": (f.representative.image_url if f.representative else None)})
    pids = sorted({p for r in rows if r["falls"] for p in r["products"]})
    scores = product_scores(pids, det.version)
    deliv = [r for r in rows if r["deliverable"]]
    fall_d = [r for r in deliv if r["falls"]]
    ranked = sorted((r for r in deliv if r["rank_v2"]), key=lambda r: r["rank_v2"])
    top = {n: sum(1 for r in ranked[:n] if r["falls"]) for n in (100, 1000)}
    summ = pc.summary(det.version)
    lines = [
        f"# Foto válida en `{a.build}` (detector `{det.version}`)",
        "",
        f"- Generado: {datetime.now():%Y-%m-%d %H:%M} (hora local) por `scripts/foto_valida_report.py` "
        f"({time.monotonic() - t0:.0f} s). Solo lectura.",
        f"- Ranking persistido del build: `{stored}`. Regla simulada: la de `{stored}` más "
        f"`exclude_non_product_photo` (la de `ranking-v4f`).",
        f"- Detector: umbral {det.threshold:g}; `photo_content` tiene {summ['images']:,} imágenes clasificadas, "
        f"{summ['images_not_product']:,} no muestran el producto; {summ['products_without_real_photo']:,} de "
        f"{summ['products']:,} productos no tienen ninguna foto real.",
        "",
        "| | total | sin foto real (caen) | % |",
        "|---|---:|---:|---:|",
        *([f"| candidatos | {len(rows):,} | {sum(r['falls'] for r in rows):,} | "
           f"{sum(r['falls'] for r in rows) / max(len(rows), 1):.1%} |"] if a.candidates else []),
        f"| entregables | {len(deliv):,} | {len(fall_d):,} | {len(fall_d) / max(len(deliv), 1):.1%} |",
        f"| top-100 (`rank_v2` ≤ 100) | {min(100, len(ranked))} | {top[100]} | {top[100] / 100:.0%} |",
        f"| top-1000 | {min(1000, len(ranked))} | {top[1000]} | {top[1000] / 1000:.1%} |",
        "",
        f"## Los que caen en el top-{a.list_top}",
        "",
        "| rank_v2 | clúster | título | listados | sin foto real | productos (score máx. de sus imágenes) |",
        "|---:|---:|---|---:|---:|---|",
    ]
    for r in ranked[:a.list_top]:
        if not r["falls"]:
            continue
        prods = ", ".join(f"{p} ({max(s for s, _ in scores[p]):.1f})" if p in scores else f"{p} (—)"
                          for p in r["products"][:6])
        lines.append(f"| {r['rank_v2']} | {r['cluster_id']} | {r['title']} | {r['n_listings']} | "
                     f"{r['n_not_product']} | {prods} |")
    text = "\n".join(lines) + "\n"
    print(text)
    if a.out:
        Path(a.out).write_text(text, encoding="utf-8")
    if a.csv:
        with open(a.csv, "w", encoding="utf-8", newline="") as fh:
            w = csv.writer(fh)
            w.writerow(["rank_v2", "cluster_id", "title", "n_listings", "n_not_product", "products", "image_url"])
            for r in sorted(fall_d, key=lambda r: r["rank_v2"] or 10**9):
                w.writerow([r["rank_v2"], r["cluster_id"], r["title"], r["n_listings"], r["n_not_product"],
                            " ".join(map(str, r["products"])), r["image_url"] or ""])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
