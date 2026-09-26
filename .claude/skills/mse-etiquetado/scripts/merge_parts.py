"""Une los `labels-part<N>.csv` de los anotadores de un lote en `labels.csv`, en el orden de `pairs.json`, y
valida lo que el importador rechazaría: cabecera, etiquetas, confianzas, `pair_id` repetidos o ajenos al lote y
pares sin etiqueta. No escribe si hay errores (salvo --force).

Uso:
    py .claude/skills/mse-etiquetado/scripts/merge_parts.py --batch-dir docs/evidencia/etiquetas-claude/batches/b04
    (después: import_claude_labels.py ... --dry-run, y sin --dry-run)
"""
from __future__ import annotations

import argparse
import csv
import glob
import json
import os
import sys

HEADER = ["pair_id", "pid_a", "pid_b", "label", "confidence", "reason"]
LABELS = {"SAME", "VARIANT", "DIFFERENT", "UNSURE"}
CONF = {"alta", "media", "baja"}


def main() -> int:
    ap = argparse.ArgumentParser(description="Une y valida los labels-part*.csv de un lote")
    ap.add_argument("--batch-dir", required=True)
    ap.add_argument("--out", help="por defecto <batch-dir>/labels.csv")
    ap.add_argument("--force", action="store_true", help="escribe aunque falten pares")
    args = ap.parse_args()

    pairs = json.load(open(os.path.join(args.batch_dir, "pairs.json"), encoding="utf-8"))
    pairs = pairs["pairs"] if isinstance(pairs, dict) else pairs
    order = [p["pair_id"] for p in pairs]
    known = set(order)
    rows, errors = {}, []
    parts = sorted(glob.glob(os.path.join(args.batch_dir, "labels-part*.csv")))
    if not parts:
        print("No hay labels-part*.csv en el lote", file=sys.stderr)
        return 2
    for part in parts:
        with open(part, encoding="utf-8", newline="") as fh:
            reader = csv.DictReader(fh)
            if [c.strip() for c in (reader.fieldnames or [])][:6] != HEADER:
                errors.append(f"{os.path.basename(part)}: cabecera {reader.fieldnames} != {HEADER}")
                continue
            for i, r in enumerate(reader, start=2):
                pid = (r.get("pair_id") or "").strip()
                where = f"{os.path.basename(part)}:{i}"
                if pid not in known:
                    errors.append(f"{where}: pair_id {pid!r} no está en pairs.json")
                if pid in rows:
                    errors.append(f"{where}: pair_id {pid} repetido")
                if (r.get("label") or "").strip().upper() not in LABELS:
                    errors.append(f"{where}: etiqueta {r.get('label')!r}")
                if (r.get("confidence") or "").strip().lower() not in CONF:
                    errors.append(f"{where}: confianza {r.get('confidence')!r}")
                rows[pid] = {k: (r.get(k) or "").strip() for k in HEADER}
    missing = [p for p in order if p not in rows]
    for e in errors:
        print("ERROR", e)
    if missing:
        print(f"FALTAN {len(missing)} pares: {missing[:10]}{' …' if len(missing) > 10 else ''}")
    if errors or (missing and not args.force):
        return 1
    out = args.out or os.path.join(args.batch_dir, "labels.csv")
    with open(out, "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=HEADER)
        w.writeheader()
        for pid in order:
            if pid in rows:
                w.writerow(rows[pid])
    counts: dict = {}
    for r in rows.values():
        counts[r["label"].upper()] = counts.get(r["label"].upper(), 0) + 1
    print(f"ok: {len(rows)} filas de {len(parts)} partes -> {out}; por etiqueta {dict(sorted(counts.items()))}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
