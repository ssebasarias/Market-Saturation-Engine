"""Cuántos listados vendibles del universo de cv2.8 (creados antes de T) vio alguna pasada deep (raw_data/processed
*deep_s*.jsonl.gz) y cuántos no; por fecha de creación (antes/después del inicio de las pasadas deep). Solo lectura."""
import collections
import glob
import gzip
import json
import os
import sys
from pathlib import Path

ROOT = Path(r"C:/Users/guerr/Documents/market-saturation-engine")
sys.path.insert(0, str(ROOT))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
import django  # noqa: E402

django.setup()
from django.db import connection  # noqa: E402

T = "2026-09-30 15:25:00-05"
DEEP_START = "2026-09-25 08:00:00-05"
seen: set[int] = set()
for f in glob.glob(str(ROOT / "raw_data" / "processed" / "*deep_s*.jsonl.gz")):
    with gzip.open(f, "rt", encoding="utf-8") as fh:
        for line in fh:
            try:
                d = json.loads(line)
            except ValueError:
                continue
            if d.get("id") is not None:
                seen.add(int(d["id"]))
with connection.cursor() as cur:
    cur.execute("""SELECT product_id, created_at < %s AS old FROM products
                   WHERE created_at < %s AND is_active AND listing_kind = 'PRODUCT'""", [DEEP_START, T])
    rows = cur.fetchall()
c = collections.Counter()
for pid, old in rows:
    c[("antes_deep" if old else "desde_deep", "visto_deep" if int(pid) in seen else "no_visto_deep")] += 1
print(f"union_deep={len(seen):,} universo_vendible_T={len(rows):,}")
for k in sorted(c):
    print(k, f"{c[k]:,}")
in_db = sum(1 for pid, _ in rows if int(pid) in seen)
print(f"universo visto por deep={in_db:,} ({in_db / len(rows):.4f}); deep no en universo={len(seen) - in_db:,}")
