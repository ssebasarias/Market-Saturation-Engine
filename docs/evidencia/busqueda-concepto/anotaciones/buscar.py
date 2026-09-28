"""Búsqueda en el catálogo activo local (copia de solo lectura de mse_dev, 225,747 listados PRODUCT activos del
28-09 con su identidad de proveedor sg-v2). Imita la barra de búsqueda de Dropi, pero con expresiones regulares.

El texto se busca sobre el título en minúsculas y SIN tildes (á→a, ñ se conserva). Use \\b para límites de palabra.

Uso:
  py buscar.py "\\birrigador\\b"                       # listados que casan, agrupados por identidad
  py buscar.py "\\bcoxis\\b" "\\bcoccyx\\b"             # varias expresiones = unión (OR)
  py buscar.py "\\bcoxis\\b" --not "funda|forro"       # quita los que casan con --not
  py buscar.py "\\bcoxis\\b" --drop 123456,789012      # quita product_id concretos (revisados a mano)
  py buscar.py "\\bcoxis\\b" --max 400                 # cuántas líneas imprimir (por defecto 200)
  py buscar.py --cluster 531573                        # miembros del clúster de cv2.7
La última línea siempre dice: LISTADOS n · IDENTIDADES m.
"""
import argparse
import pickle
import re
import sys
import unicodedata
from collections import defaultdict
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")


def fold(t):
    t = (t or "").lower().replace("ñ", "\x00")
    t = "".join(c for c in unicodedata.normalize("NFKD", t) if not unicodedata.combining(c))
    return t.replace("\x00", "ñ")


ap = argparse.ArgumentParser()
ap.add_argument("rx", nargs="*")
ap.add_argument("--not", dest="neg", default=None)
ap.add_argument("--drop", default="")
ap.add_argument("--max", type=int, default=200)
ap.add_argument("--cluster", type=int, default=None)
a = ap.parse_args()

rows = pickle.load(open(Path(__file__).with_name("catalog.pkl"), "rb"))
drop = {int(x) for x in a.drop.split(",") if x.strip()}
if a.cluster is not None:
    hits = [r for r in rows if r[7] == a.cluster]
else:
    rxs = [re.compile(x) for x in a.rx]
    neg = re.compile(a.neg) if a.neg else None
    hits = []
    for r in rows:
        t = fold(r[3])
        if any(x.search(t) for x in rxs) and not (neg and neg.search(t)) and r[0] not in drop:
            hits.append(r)
by = defaultdict(list)
for r in hits:
    by[r[2]].append(r)
n = 0
for ident, rs in sorted(by.items(), key=lambda kv: -len(kv[1])):
    for r in rs:
        if n < a.max:
            print(f"{r[0]} | id {ident} | ${int(r[6] or 0):,} | {r[3]}")
        n += 1
if n > a.max:
    print(f"... ({n - a.max} líneas más; use --max)")
print(f"LISTADOS {len(hits)} · IDENTIDADES {len(by)}")
