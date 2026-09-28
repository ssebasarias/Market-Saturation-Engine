"""Resumen por candidato de las sondas del buscador de Dropi (MCP, 2026-09-28).

Lee docs/evidencia/sonda-dropi-28/lote*.json y cuenta, por candidato y modo, las identidades de proveedor (sg-v2)
que devolvió Dropi, sin contar la del propio candidato. Escribe una tabla Markdown.

- cls: búsqueda «Clásica» (frase casi exacta del nombre) -> otras identidades con ese nombre.
- sem: búsqueda «IA» (semántica, otra forma de decirlo) -> otras identidades del concepto (parecidos).
- img: búsqueda por imagen -> otras identidades entre los 20 más parecidos (ruidoso: parecido visual != mismo producto).

Uso: py scripts/exp/dropi_probe_summary.py --out docs/evidencia/sonda-dropi-28/resumen.md
"""
import argparse
import glob
import json
from collections import defaultdict

import psycopg

from dropi_probe_compare import env


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--glob", default="docs/evidencia/sonda-dropi-28/lote*.json")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()

    queries = []
    for f in sorted(glob.glob(a.glob)):
        for q in json.load(open(f, encoding="utf-8")):
            q["_lote"] = f.rsplit("/", 1)[-1].rsplit("\\", 1)[-1]
            queries.append(q)

    e = env()
    conn = psycopg.connect(host=e.get("POSTGRES_HOST", "localhost"), port=e.get("POSTGRES_PORT", "5434"),
                           dbname=e.get("POSTGRES_DB", "mse_dev"), user=e.get("POSTGRES_USER"),
                           password=e.get("POSTGRES_PASSWORD"), options="-c default_transaction_read_only=on")
    pids = sorted({q["pid"] for q in queries})
    sups = {r[1] for q in queries for r in q.get("rows", []) if r[1] is not None}
    with conn.cursor() as cur:
        cur.execute("SELECT product_id, supplier_id, left(title, 50) FROM products WHERE product_id = ANY(%s)", (pids,))
        info = {r[0]: (r[1], r[2]) for r in cur.fetchall()}
        sups |= {v[0] for v in info.values()}
        cur.execute("SELECT supplier_id, group_id FROM supplier_groups WHERE version = 'sg-v2' AND supplier_id = ANY(%s)",
                    (list(sups),))
        group = {r[0]: r[1] for r in cur.fetchall()}

    def ident(sid):
        return group.get(sid, f"acc:{sid}")

    per = defaultdict(lambda: defaultdict(list))
    for q in queries:
        per[q["pid"]][q["mode"]].append(q)

    lines = ["| candidato | título | clásica: otras identidades (consultas) | IA: otras identidades | imagen: otras identidades | "
             "¿aparece el candidato? |", "|---|---|---|---|---|---|"]
    for pid in pids:
        sid, title = info.get(pid, (None, "?"))
        own = ident(sid)
        cells = []
        seen_self = []
        for mode in ("cls", "sem", "img"):
            qs = per[pid].get(mode, [])
            if not qs:
                cells.append("—")
                continue
            parts = []
            for q in qs:
                if q.get("err"):
                    parts.append(f"error ({q['q']})")
                    continue
                others = {ident(r[1]) for r in q["rows"] if ident(r[1]) != own}
                seen_self.append(any(r[0] == pid for r in q["rows"]))
                label = q["q"] if mode != "img" else "foto"
                parts.append(f"{len(others)} («{label}», {q['n']} res.)")
            cells.append("; ".join(parts))
        lines.append(f"| {pid} | {title} | {cells[0]} | {cells[1]} | {cells[2]} | "
                     f"{sum(seen_self)}/{len(seen_self)} |")
    open(a.out, "w", encoding="utf-8").write("\n".join(lines) + "\n")
    print(len(pids), "candidatos ->", a.out)


if __name__ == "__main__":
    main()
