"""Ítems por página (nuevos + repetidos) de v4/index con pageSize=60 en un log del modo deep.

Uso: py docs/evidencia/censo-proveedor/items_por_pagina.py raw_data/logs/<log>
"""
import collections
import re
import sys

c = collections.Counter()
with open(sys.argv[1], encoding="utf-8", errors="replace") as fh:
    for line in fh:
        m = re.search(r"\[deep\] page \S+ start=\d+ \+(\d+) dup=(\d+)", line)
        if m:
            c[int(m.group(1)) + int(m.group(2))] += 1
n = sum(c.values())
full = c.get(60, 0)
print(f"{sys.argv[1].split('/')[-1]}: {n} páginas; con 60 ítems {full} ({full / n:.1%}); "
      f"< 60: {n - full}; mínimo {min(c)}; distribución {dict(sorted(c.items()))}")
