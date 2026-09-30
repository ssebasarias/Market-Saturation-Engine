"""Cabeza de la vista por defecto de ganadores por categoría (agente-catalogo-2, tipo-v2): los N primeros de
``/api/v2/winners/?scope=todos&exclude_catalog=1&deliverable=1&categoria=<X>`` de un servidor en marcha.

Solo lectura (GET). Uso:
    py scripts/exp/tipo_v2_heads.py --base http://127.0.0.1:8023 --out heads-antes.json
    py scripts/exp/tipo_v2_heads.py --base http://127.0.0.1:8023 --out heads-despues.json --compare heads-antes.json
"""

from __future__ import annotations

import argparse
import json
import sys
import time
import urllib.parse
import urllib.request

CATEGORIES = ["Tecnologia", "Hogar", "Herramientas", "Belleza"]
QUERY = "scope=todos&exclude_catalog=1&deliverable=1"


def fetch(base: str, cat: str, n: int, build: str | None) -> dict:
    q = f"{QUERY}&categoria={urllib.parse.quote(cat)}&page_size={n}" + (f"&build={build}" if build else "")
    t0 = time.perf_counter()
    with urllib.request.urlopen(f"{base.rstrip('/')}/api/v2/winners/?{q}", timeout=300) as r:
        d = json.load(r)
    rows = []
    for x in d.get("results") or []:
        tc = x.get("type_competition") or {}
        grp = tc.get("group") or {}
        rows.append({"cluster_id": x.get("cluster_id"), "title": x.get("canonical_title"),
                     "suppliers": x.get("supplier_names"), "nivel": x.get("nivel"),
                     "type_kind": tc.get("kind"), "type_version": tc.get("version"),
                     "group_label": grp.get("label")})
    return {"categoria": cat, "count": d.get("count"), "seconds": round(time.perf_counter() - t0, 2),
            "type_version": d.get("type_version"), "type_counts": d.get("type_counts"), "rows": rows}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://127.0.0.1:8023")
    ap.add_argument("--n", type=int, default=12)
    ap.add_argument("--build", default=None)
    ap.add_argument("--categories", default=",".join(CATEGORIES))
    ap.add_argument("--out", default=None)
    ap.add_argument("--compare", default=None, help="JSON de una corrida anterior: marca qué salió y qué entró")
    a = ap.parse_args()
    res = [fetch(a.base, c, a.n, a.build) for c in a.categories.split(",")]
    prev = {}
    if a.compare:
        with open(a.compare, encoding="utf-8") as fh:
            prev = {r["categoria"]: {x["cluster_id"] for x in r["rows"]} for r in json.load(fh)}
    for r in res:
        print(f"\n## {r['categoria']} — {r['count']:,} filas ({r['type_version']}, {r['seconds']} s)")
        was = prev.get(r["categoria"])
        for i, x in enumerate(r["rows"], 1):
            mark = "" if was is None else ("   " if x["cluster_id"] in was else "(+)")
            print(f"{i:>2}. {mark} {x['title']} — {', '.join(x['suppliers'] or [])} [{x['nivel']}]")
        if was is not None:
            now = {x["cluster_id"] for x in r["rows"]}
            print(f"   salen de los {a.n} primeros: {len(was - now)}; entran: {len(now - was)}")
    if a.out:
        with open(a.out, "w", encoding="utf-8") as fh:
            json.dump(res, fh, ensure_ascii=False, indent=1)
    return 0


if __name__ == "__main__":
    sys.exit(main())
