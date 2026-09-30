"""Señales de vendibilidad (agente-senales, 2026-09-30): una fila por observación de un producto en los JSONL del
scraper, con el stock y los campos de presentación que trae el ítem.

Lee, en streaming (una línea a la vez, nunca un archivo entero en memoria):
  - ``raw_data/processed/*.jsonl.gz`` del checkout principal (pasadas ``deep`` del 25 al 30 de septiembre, uno por
    tramo de offsets, con la hora de captura por ítem en ``capture_timestamp``);
  - ``raw_data/*.jsonl`` sin archivar (si queda alguno; se ignoran los ``*.network.jsonl``);
  - opcional ``--extra`` (p. ej. los JSONL de mayo/junio que DropTools dejó en ``raw_data/failed/``: solo lectura).

Escribe un CSV comprimido (``--out``) con, por observación:
  product_id, ts (UTC ISO), fuente (nombre del archivo), supplier_id, tipo (SIMPLE/VARIABLE), sale_price,
  stock_top (``stock`` del ítem), wp_n / wp_sum / wp_list (``warehouse_product[].stock``),
  var_n / var_sum / var_list (``variations[].stock``), wpv_sum (``variations[].warehouse_product_variation[].stock``),
  ppi_n / ppi_users / ppi_sep / ppi_stock (``private_product_inventories``: entradas, usuarios distintos,
  Σ last_quantity_separed, Σ stock), gallery_n, desc_len (texto de ``description`` sin HTML), has_video
  (alguna clave o URL de video en el ítem), image_ia (si la clave existe) y las claves de primer nivel raras.

Uso (desde el checkout principal, memoria justa):
  OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 py docs/evidencia/senales-vendibilidad/extraer_observaciones.py \
      --raw-dir C:/Users/guerr/Documents/market-saturation-engine/raw_data --out <scratch>/obs.csv.gz
"""
from __future__ import annotations

import argparse
import collections
import csv
import glob
import gzip
import io
import json
import os
import re
import sys
import time

TAG_RE = re.compile(r"<[^>]+>")
VIDEO_RE = re.compile(r"(\.mp4|\.mov|\.webm|youtube\.com|youtu\.be|vimeo\.com|video)", re.I)
KNOWN_TOP = {
    "id", "sku", "name", "description", "type", "sale_price", "suggested_price", "image_url", "gallery",
    "warehouse_id", "stock", "categories", "capture_timestamp", "supplier", "raw_json",
}
KNOWN_RAW = {
    "id", "sku", "name", "type", "user", "gallery", "categories", "sale_price", "variations", "external_id",
    "import_list", "suggested_price", "privated_product", "warehouse_product", "combo_combinations",
    "private_product_inventories", "dropi_percent_product_supplier",
}

FIELDS = [
    "product_id", "ts", "fuente", "supplier_id", "tipo", "sale_price", "stock_top", "wp_n", "wp_sum", "wp_list",
    "var_n", "var_sum", "var_list", "wpv_sum", "ppi_n", "ppi_users", "ppi_sep", "ppi_stock", "gallery_n",
    "desc_len", "has_video", "image_ia", "claves_raras",
]


def _num(v):
    try:
        return float(v) if v is not None and v != "" else None
    except (TypeError, ValueError):
        return None


def _sum(vals):
    vals = [v for v in vals if v is not None]
    return (sum(vals), len(vals)) if vals else (None, 0)


def fmt(v):
    if v is None:
        return ""
    if isinstance(v, float) and v.is_integer():
        return str(int(v))
    return str(v)


def observe(item: dict, fuente: str, key_census: collections.Counter) -> dict | None:
    raw = item.get("raw_json") if isinstance(item.get("raw_json"), dict) else item
    pid = item.get("id") or raw.get("id")
    if pid is None:
        return None
    for k in item.keys():
        key_census["top:" + k] += 1
    if raw is not item:
        for k in raw.keys():
            key_census["raw:" + k] += 1
    raras = sorted((set(item.keys()) - KNOWN_TOP) | (set(raw.keys()) - KNOWN_RAW))

    wp = raw.get("warehouse_product") if isinstance(raw.get("warehouse_product"), list) else []
    wp_vals = [_num(w.get("stock")) for w in wp if isinstance(w, dict)]
    wp_sum, wp_known = _sum(wp_vals)

    var = raw.get("variations") if isinstance(raw.get("variations"), list) else []
    var_vals, wpv_vals = [], []
    for v in var:
        if not isinstance(v, dict):
            continue
        var_vals.append(_num(v.get("stock")))
        for w in v.get("warehouse_product_variation") or []:
            if isinstance(w, dict):
                wpv_vals.append(_num(w.get("stock")))
        for k in v.keys():
            key_census["var:" + k] += 1
    var_sum, _ = _sum(var_vals)
    wpv_sum, _ = _sum(wpv_vals)

    ppi = raw.get("private_product_inventories") if isinstance(raw.get("private_product_inventories"), list) else []
    users = set()
    sep = stock = 0.0
    for e in ppi:
        if not isinstance(e, dict):
            continue
        users.add(e.get("user_id"))
        sep += _num(e.get("last_quantity_separed")) or 0.0
        stock += _num(e.get("stock")) or 0.0

    gallery = raw.get("gallery") if isinstance(raw.get("gallery"), list) else (item.get("gallery") or [])
    desc = item.get("description") or raw.get("description") or ""
    desc_txt = TAG_RE.sub(" ", desc) if isinstance(desc, str) else ""
    desc_len = len(" ".join(desc_txt.split()))

    blob = json.dumps(raw, ensure_ascii=False)
    has_video = 1 if VIDEO_RE.search(blob) else 0
    image_ia = raw.get("image_ia", item.get("image_ia"))

    sup = item.get("supplier") if isinstance(item.get("supplier"), dict) else (raw.get("user") or {})
    return {
        "product_id": int(pid),
        "ts": item.get("capture_timestamp") or "",
        "fuente": fuente,
        "supplier_id": sup.get("id") if isinstance(sup, dict) else "",
        "tipo": raw.get("type") or item.get("type") or "",
        "sale_price": fmt(_num(raw.get("sale_price", item.get("sale_price")))),
        "stock_top": fmt(_num(item.get("stock"))),
        "wp_n": len(wp),
        "wp_sum": fmt(wp_sum),
        "wp_list": "|".join(fmt(v) for v in wp_vals[:20]),
        "var_n": len(var),
        "var_sum": fmt(var_sum),
        "var_list": "|".join(fmt(v) for v in var_vals[:40]),
        "wpv_sum": fmt(wpv_sum),
        "ppi_n": len(ppi),
        "ppi_users": len(users - {None}),
        "ppi_sep": fmt(sep),
        "ppi_stock": fmt(stock),
        "gallery_n": len(gallery) if isinstance(gallery, list) else 0,
        "desc_len": desc_len,
        "has_video": has_video,
        "image_ia": "" if image_ia is None else str(image_ia)[:40],
        "claves_raras": ";".join(raras)[:200],
    }


def iter_lines(path: str):
    opener = gzip.open if path.endswith(".gz") else open
    with opener(path, "rt", encoding="utf-8", errors="replace") as fh:
        for line in fh:
            line = line.strip()
            if line:
                yield line


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw-dir", required=True)
    ap.add_argument("--extra", nargs="*", default=[])
    ap.add_argument("--out", required=True)
    ap.add_argument("--census-out", default=None)
    args = ap.parse_args()

    files = sorted(glob.glob(os.path.join(args.raw_dir, "processed", "*.jsonl.gz")))
    files += sorted(f for f in glob.glob(os.path.join(args.raw_dir, "*.jsonl")) if not f.endswith(".network.jsonl"))
    files += list(args.extra)
    census: collections.Counter = collections.Counter()
    n_obs = n_bad = 0
    t0 = time.time()
    with gzip.open(args.out, "wt", encoding="utf-8", newline="") as out:
        w = csv.DictWriter(out, fieldnames=FIELDS)
        w.writeheader()
        for i, path in enumerate(files):
            fuente = os.path.basename(path)
            for line in iter_lines(path):
                try:
                    item = json.loads(line)
                except json.JSONDecodeError:
                    n_bad += 1
                    continue
                if not isinstance(item, dict):
                    n_bad += 1
                    continue
                row = observe(item, fuente, census)
                if row is None:
                    n_bad += 1
                    continue
                w.writerow(row)
                n_obs += 1
            if i % 100 == 0:
                print(f"{i}/{len(files)} archivos, {n_obs} observaciones, {time.time() - t0:.0f} s", flush=True)
    print(f"FIN: {len(files)} archivos, {n_obs} observaciones, {n_bad} líneas descartadas, {time.time() - t0:.0f} s")
    if args.census_out:
        with open(args.census_out, "w", encoding="utf-8") as fh:
            for k, v in census.most_common():
                fh.write(f"{k}\t{v}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
