"""Llamadas a endpoints de proveedores en los logs de red del scraper (raw_data/*.network.jsonl).

Los logs guardan método, URL, estado y tipo; NO el cuerpo de las peticiones.
Uso: py docs/evidencia/censo-proveedor/red_proveedores.py raw_data
"""
import collections
import json
import sys
from pathlib import Path
from urllib.parse import parse_qsl, urlparse

raw = Path(sys.argv[1])
files = sorted(raw.glob("*.network.jsonl"))
shapes = collections.Counter()
params = collections.Counter()
v4 = collections.Counter()
for f in files:
    for line in f.open(encoding="utf-8", errors="replace"):
        try:
            r = json.loads(line)
        except ValueError:
            continue
        u = urlparse(r.get("url", ""))
        if u.path == "/api/products/v4/index":
            v4[(r.get("method"), r.get("status"))] += 1
        if "Suplier" in u.path or u.path == "/api/products/supplier/v1":
            q = dict(parse_qsl(u.query, keep_blank_values=True))
            shapes[(r.get("method"), u.path, r.get("status"), tuple(sorted(q)))] += 1
            if "getDataProductsSuplier" in u.path:
                params[tuple((k, q.get(k)) for k in ("start", "result_number", "orderby", "categories_id", "user_verified"))] += 1
print(f"archivos: {len(files)} ({files[0].name} … {files[-1].name})")
print("v4/index (método, estado):", dict(v4))
for k, n in shapes.most_common():
    print(n, k)
print("parámetros de getDataProductsSuplier:")
for k, n in params.most_common():
    print(n, dict(k))
