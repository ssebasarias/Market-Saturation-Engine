"""Cruza las sondas del buscador de Dropi (MCP) con mse_dev.

Para cada consulta guardada en docs/evidencia/sonda-dropi-28/*.json:
- cuántas publicaciones y cuentas de proveedor devolvió Dropi y cuántas identidades (sg-v2) son;
- cuántas de esas publicaciones están en nuestra copia del catálogo (cobertura);
- qué dice el build publicado del candidato (n_suppliers, entregable, puesto).

Uso: py scripts/exp/dropi_probe_compare.py docs/evidencia/sonda-dropi-28/lote1-cuidado.json [...] --build cv2.7
Solo lectura.
"""
import argparse
import json
import os
import sys
from collections import defaultdict

import psycopg


def env(path=".env"):
    vals = {}
    for line in open(path, encoding="utf-8"):
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            k, v = line.split("=", 1)
            vals[k.strip()] = v.strip().strip('"').strip("'")
    return vals


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("files", nargs="+")
    ap.add_argument("--build", default="cv2.7")
    ap.add_argument("--sg-version", default="sg-v2")
    ap.add_argument("--out-json")
    a = ap.parse_args()

    e = env()
    conn = psycopg.connect(
        host=e.get("POSTGRES_HOST", "localhost"), port=e.get("POSTGRES_PORT", "5434"),
        dbname=e.get("POSTGRES_DB", "mse_dev"), user=e.get("POSTGRES_USER"), password=e.get("POSTGRES_PASSWORD"),
        options="-c default_transaction_read_only=on",
    )
    queries = []
    for f in a.files:
        queries.extend(json.load(open(f, encoding="utf-8")))

    pids = {q["pid"] for q in queries}
    ids = {r[0] for q in queries for r in q.get("rows", [])}
    sups = {r[1] for q in queries for r in q.get("rows", []) if r[1] is not None}
    with conn.cursor() as cur:
        cur.execute("SELECT product_id, supplier_id, is_active FROM products WHERE product_id = ANY(%s)", (list(ids | pids),))
        local = {r[0]: (r[1], r[2]) for r in cur.fetchall()}
        cur.execute("SELECT supplier_id, group_id FROM supplier_groups WHERE version = %s AND supplier_id = ANY(%s)",
                    (a.sg_version, list(sups)))
        group = {r[0]: r[1] for r in cur.fetchall()}
        cur.execute(
            """
            SELECT m.product_id, w.n_suppliers, w.is_deliverable, w.rank_v2, c.n_listings, w.concept_suppliers
            FROM cluster_membership_v2 m
            JOIN clusters_v2 c ON c.cluster_id = m.cluster_id
            JOIN winners_v2 w ON w.cluster_id = c.cluster_id AND w.build_version = m.build_version
            WHERE m.build_version = %s AND m.product_id = ANY(%s)
            """, (a.build, list(pids)))
        verdict = {r[0]: r[1:] for r in cur.fetchall()}

    out = []
    for q in queries:
        rows = q.get("rows", [])
        accounts = {r[1] for r in rows}
        idents = {group.get(r[1], f"acc:{r[1]}") for r in rows}
        in_local = sum(1 for r in rows if r[0] in local)
        v = verdict.get(q["pid"])
        cand_in = any(r[0] == q["pid"] for r in rows)
        rec = {
            "pid": q["pid"], "mode": q["mode"], "q": q["q"], "n": q.get("n"), "cuentas": len(accounts),
            "identidades": len(idents), "en_local": in_local, "candidato_aparece": cand_in,
            "build_n_suppliers": v[0] if v else None, "entregable": v[1] if v else None,
            "rank_v2": v[2] if v else None, "cluster_listings": v[3] if v else None,
        }
        out.append(rec)
        print(f"{q['pid']:>8} {q['mode']:3} n={q.get('n', 0):>2} cuentas={len(accounts):>2} ident={len(idents):>2} "
              f"local={in_local:>2} cand={'s' if cand_in else 'n'} build_k={rec['build_n_suppliers']} "
              f"rank={rec['rank_v2']} | {q['q']}")
    if a.out_json:
        json.dump(out, open(a.out_json, "w", encoding="utf-8"), ensure_ascii=False, indent=1)


if __name__ == "__main__":
    sys.exit(main())
