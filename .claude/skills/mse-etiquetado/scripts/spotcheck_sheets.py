"""Control de calidad del orquestador sobre un lote ya etiquetado (D-182 (4)): elige N pares positivos
(SAME/VARIANT) y N negativos (DIFFERENT, primero los de confianza media/baja) de las colas que afectan a los
candidatos (`winner_neighbor`, `intra`), dibuja hojas de contacto de 2 pares cada una y escribe `meta.json` con la
etiqueta del anotador para comparar DESPUÉS de decidir mirando las hojas.

Así se revisaron 20 pares del lote b01 (acuerdo 20/20; semilla 7; docs/evidencia/2026-09-25-etiquetas-claude.md).

Uso:
    py .claude/skills/mse-etiquetado/scripts/spotcheck_sheets.py \
        --batch-dir docs/evidencia/etiquetas-claude/batches/b04 --out raw_data/spotcheck-b04 --pos 10 --neg 10
- La salida por consola NO muestra la etiqueta del anotador (para no anclar al revisor); está en meta.json.
- Si el acuerdo binario baja de 90 %, el lote se re-anota (D-182 (4)).
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import random
import sys

from PIL import Image, ImageDraw

CELL = 300
ORIGINS = ("pair_decisions:winner_neighbor", "clusters_v2:intra")


def row(paths: list) -> Image.Image:
    canvas = Image.new("RGB", (CELL * 3, CELL), "white")
    for i, path in enumerate(paths[:3]):
        try:
            im = Image.open(path).convert("RGB")
            im.thumbnail((CELL - 6, CELL - 6))
            canvas.paste(im, (i * CELL + 3, 3))
        except Exception:
            pass
    return canvas


def main() -> int:
    ap = argparse.ArgumentParser(description="Hojas de control de calidad de un lote etiquetado")
    ap.add_argument("--batch-dir", required=True, help="carpeta del lote (pairs.json + labels.csv)")
    ap.add_argument("--out", required=True)
    ap.add_argument("--pos", type=int, default=10)
    ap.add_argument("--neg", type=int, default=10)
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--origins", default=",".join(ORIGINS), help="orígenes a muestrear (coma)")
    args = ap.parse_args()

    pairs = json.load(open(os.path.join(args.batch_dir, "pairs.json"), encoding="utf-8"))
    pairs = pairs["pairs"] if isinstance(pairs, dict) else pairs
    labels = {r["pair_id"]: r for r in csv.DictReader(open(os.path.join(args.batch_dir, "labels.csv"), encoding="utf-8"))}
    origins = set(args.origins.split(","))
    win = [p for p in pairs if p["origin"] in origins and p["pair_id"] in labels]
    rnd = random.Random(args.seed)
    pos = [p for p in win if labels[p["pair_id"]]["label"].upper() in ("SAME", "VARIANT")]
    neg = [p for p in win if labels[p["pair_id"]]["label"].upper() == "DIFFERENT"]
    neg_soft = [p for p in neg if labels[p["pair_id"]]["confidence"] != "alta"]
    rnd.shuffle(pos); rnd.shuffle(neg); rnd.shuffle(neg_soft)
    sel = pos[: args.pos] + (neg_soft + [p for p in neg if p not in neg_soft])[: args.neg]
    rnd.shuffle(sel)

    os.makedirs(args.out, exist_ok=True)
    meta = []
    for k in range(0, len(sel), 2):
        chunk = sel[k:k + 2]
        sheet = Image.new("RGB", (CELL * 3, (CELL * 2 + 30) * len(chunk)), "white")
        d = ImageDraw.Draw(sheet)
        y = 0
        for j, p in enumerate(chunk):
            d.text((5, y + 5), f"PAR {k + j + 1}  A={p['pid_a']}  (arriba A, abajo B)", fill="black")
            sheet.paste(row(p["a"].get("image_paths") or []), (0, y + 30))
            sheet.paste(row(p["b"].get("image_paths") or []), (0, y + 30 + CELL))
            y += CELL * 2 + 30
            lab = labels[p["pair_id"]]
            meta.append({"n": k + j + 1, "pair_id": p["pair_id"], "sheet": f"sheet{k // 2 + 1:02d}.jpg",
                         "A": p["a"]["title"][:90], "B": p["b"]["title"][:90],
                         "priceA": p["a"]["price"], "priceB": p["b"]["price"], "origin": p["origin"],
                         "agent_label": lab["label"], "agent_conf": lab["confidence"], "agent_reason": lab.get("reason", "")})
        sheet.save(os.path.join(args.out, f"sheet{k // 2 + 1:02d}.jpg"), quality=80)
    json.dump(meta, open(os.path.join(args.out, "meta.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    for m in meta:
        print(f"{m['n']:2d} {m['sheet']} {m['pair_id']:>16} | A: {m['A']} (${m['priceA']}) | B: {m['B']} (${m['priceB']})")
    print(f"-- {len(meta)} pares; etiquetas del anotador en {os.path.join(args.out, 'meta.json')} (compárelas después de decidir)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
