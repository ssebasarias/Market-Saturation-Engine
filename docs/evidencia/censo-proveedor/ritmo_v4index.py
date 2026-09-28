"""Intervalo entre páginas de v4/index en los logs del modo deep (esperas configuradas 2-4 s).

Uso: py docs/evidencia/censo-proveedor/ritmo_v4index.py raw_data/logs/<log> [N primeras páginas]
"""
import datetime
import re
import statistics
import sys

path = sys.argv[1]
limit = int(sys.argv[2]) if len(sys.argv) > 2 else 0
ts, starts = [], []
with open(path, encoding="utf-8", errors="replace") as fh:
    for line in fh:
        if "[deep] page" not in line:
            continue
        ts.append(datetime.datetime.strptime(line[:23], "%Y-%m-%d %H:%M:%S,%f"))
        starts.append(int(re.search(r"start=(\d+)", line).group(1)))
        if limit and len(ts) >= limit:
            break
d = sorted((b - a).total_seconds() for a, b in zip(ts, ts[1:]))
n = len(d)
print(f"{path.split('/')[-1]}: páginas={len(ts)} start {starts[0]}-{starts[-1]} "
      f"intervalo mediana={d[n // 2]:.2f}s media={sum(d) / n:.2f}s p10={d[n // 10]:.2f}s p90={d[9 * n // 10]:.2f}s "
      f"sin pausas largas (<15 s) media={statistics.mean([x for x in d if x < 15]):.2f}s")
