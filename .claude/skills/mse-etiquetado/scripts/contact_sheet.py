"""Hojas de contacto para el anotador de pares: una imagen por par (fila de arriba = fotos de A, fila de abajo =
fotos de B) y un bloque de texto con títulos, precios, proveedores, categorías y descripción recortada.

Así trabajaron los anotadores Opus de los lotes b01/b02 (docs/evidencia/2026-09-25-etiquetas-claude.md): mirar
TODAS las fotos de los dos lados antes de decidir. Abra cada hoja con la herramienta Read.

Uso:
    py .claude/skills/mse-etiquetado/scripts/contact_sheet.py \
        --pairs docs/evidencia/etiquetas-claude/batches/b04/pairs.json --from 0 --to 9 \
        --out <su carpeta de trabajo>/hojas
- --from/--to son índices (inclusive) de la lista de pairs.json; el texto sale por la salida estándar.
- No imprime `signals` ni `context` (D-193: el anotador no ve señales del sistema).
- Solo lee: no toca la BD ni el lote.
"""
from __future__ import annotations

import argparse
import json
import os
import sys

from PIL import Image, ImageDraw

CELL = 420


def load_pairs(path: str) -> list:
    data = json.load(open(path, encoding="utf-8"))
    return data["pairs"] if isinstance(data, dict) else data


def sheet(pair: dict, idx: int, out_dir: str) -> str:
    n = max(3, len(pair["a"].get("image_paths") or []), len(pair["b"].get("image_paths") or []))
    w, h = CELL * n, CELL * 2 + 40
    im = Image.new("RGB", (w, h), (200, 200, 200))
    dr = ImageDraw.Draw(im)
    for r, side in enumerate(("a", "b")):
        paths = pair[side].get("image_paths") or []
        y0 = 0 if r == 0 else CELL + 40
        for c in range(n):
            x0 = c * CELL
            if c < len(paths) and os.path.exists(paths[c]):
                try:
                    t = Image.open(paths[c]).convert("RGB")
                    t.thumbnail((CELL - 6, CELL - 6))
                    im.paste(t, (x0 + (CELL - t.width) // 2, y0 + (CELL - t.height) // 2))
                except Exception as exc:  # foto corrupta: se marca y se sigue
                    dr.text((x0 + 10, y0 + 10), "ERR " + str(exc)[:40], fill=(255, 0, 0))
            else:
                dr.text((x0 + CELL // 2 - 30, y0 + CELL // 2), "SIN FOTO" if c >= len(paths) else "FALTA", fill=(255, 0, 0))
            dr.rectangle([x0, y0, x0 + CELL - 1, y0 + CELL - 1], outline=(0, 0, 0))
            dr.text((x0 + 4, y0 + 4), f"{side.upper()}{c}", fill=(255, 0, 0))
    dr.text((10, CELL + 12), f"[{idx}] {pair['pair_id']}   fila 1 = A   fila 2 = B", fill=(0, 0, 0))
    path = os.path.join(out_dir, f"{idx:04d}.jpg")
    im.save(path, quality=85)
    return path


def text_block(pair: dict, idx: int, sheet_path: str) -> str:
    lines = [f"## [{idx}] {pair['pair_id']}  (pid_a={pair['pid_a']}, pid_b={pair['pid_b']})  hoja: {sheet_path}"]
    for side in ("a", "b"):
        s = pair[side]
        desc = (s.get("description") or "").replace("\n", " ")[:200]
        lines.append(
            f"  {side.upper()}: {s.get('title')!r} | precio {s.get('price')} | proveedor {s.get('supplier_name')!r}"
            f" ({s.get('supplier_id')}) | categorías {s.get('categories')} | fotos {len(s.get('image_paths') or [])}"
        )
        lines.append(f"     desc: {desc}")
    return "\n".join(lines)


def main() -> int:
    ap = argparse.ArgumentParser(description="Hojas de contacto por par para el anotador")
    ap.add_argument("--pairs", required=True, help="pairs.json del lote")
    ap.add_argument("--from", dest="start", type=int, required=True)
    ap.add_argument("--to", dest="end", type=int, required=True, help="índice final (inclusive)")
    ap.add_argument("--out", required=True, help="carpeta de salida de las hojas")
    args = ap.parse_args()
    pairs = load_pairs(args.pairs)
    os.makedirs(args.out, exist_ok=True)
    for i in range(args.start, min(args.end, len(pairs) - 1) + 1):
        p = sheet(pairs[i], i, args.out)
        print(text_block(pairs[i], i, p))
    return 0


if __name__ == "__main__":
    sys.exit(main())
