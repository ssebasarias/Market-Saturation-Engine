"""Muestra de validación de ``tipo-v2`` (agente-catalogo-2): los productos del plan de sondas de la cabeza de Dropi
(``docs/evidencia/sonda-dropi-30/plan-cabeza.json``) y N al azar de la cabeza de la vista «todos» por categoría.

Para cada clúster deja la evidencia con la que se etiqueta a mano (héroe / variedad / insumo): título, proveedores,
tipo-v1 guardado y los listados activos del mismo proveedor que empiezan con la misma palabra (¿es una línea de
catálogo?). Solo lectura: la cabeza sale de la API (``--base``) y la evidencia de la BD.

    py scripts/exp/tipo_v2_sample.py --base http://127.0.0.1:8023 --out docs/evidencia/catalogo-2/muestra.json
"""

from __future__ import annotations

import argparse
import json
import os
import random
import sys
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

CATEGORIES = ["Tecnologia", "Hogar", "Herramientas", "Belleza", "Bienestar", "Salud", "Moda", "Cocina",
              "Jugueteria", "Vehículos"]


def head(base: str, cat: str, n: int) -> list[dict]:
    # sin exclude_catalog: la muestra incluye lo que tipo-v1 ya manda a catálogo (para medir su precisión también)
    q = f"scope=todos&deliverable=1&categoria={urllib.parse.quote(cat)}&page_size={n}"
    with urllib.request.urlopen(f"{base.rstrip('/')}/api/v2/winners/?{q}", timeout=300) as r:
        return json.load(r).get("results") or []


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://127.0.0.1:8023")
    ap.add_argument("--plan", default=str(ROOT / "docs/evidencia/sonda-dropi-30/plan-cabeza.json"))
    ap.add_argument("--head", type=int, default=60, help="tamaño de la cabeza por categoría")
    ap.add_argument("--per-category", type=int, default=10)
    ap.add_argument("--seed", type=int, default=20260930)
    ap.add_argument("--categories", default=",".join(CATEGORIES))
    ap.add_argument("--no-plan", action="store_true", help="solo la muestra al azar (muestra de control)")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()

    import django

    django.setup()
    from django.db import connection

    with open(a.plan, encoding="utf-8") as fh:
        plan = json.load(fh)
    items = [] if a.no_plan else [{"source": "plan-cabeza", "categoria_plan": p["categoria"],
                                   "cluster_id": int(p["cluster_id"]), "pid": int(p["pid"])} for p in plan]
    seen = {x["cluster_id"] for x in items}
    rng = random.Random(a.seed)
    for cat in a.categories.split(","):
        rows = [r for r in head(a.base, cat, a.head) if int(r["cluster_id"]) not in seen]
        for r in rng.sample(rows, min(a.per_category, len(rows))):
            items.append({"source": f"azar-{cat}", "categoria_plan": cat, "cluster_id": int(r["cluster_id"]),
                          "pid": None})
            seen.add(int(r["cluster_id"]))
    with connection.cursor() as cur:
        for it in items:
            cur.execute("""SELECT c.canonical_title, c.category_primary, w.type_kind, w.type_version, w.gate_passed,
                                  c.representative_product_id
                           FROM clusters_v2 c LEFT JOIN winners_v2 w ON w.cluster_id = c.cluster_id
                           WHERE c.cluster_id = %s""", [it["cluster_id"]])
            title, cat, kind, ver, gate, rep = cur.fetchone()
            it.update({"title": title, "categoria": cat, "v1_kind": kind, "v1_version": ver, "gate": gate})
            pid = it["pid"] or rep
            # the store name (what Dropi shows), not the person behind the account
            cur.execute("""SELECT p.product_id, p.title, p.supplier_id, COALESCE(NULLIF(s.store_name, ''), s.name)
                           FROM products p
                           LEFT JOIN suppliers s ON s.supplier_id = p.supplier_id WHERE p.product_id = %s""", [pid])
            row = cur.fetchone()
            it.update({"pid": row[0], "listing_title": row[1], "supplier_id": row[2], "supplier": row[3]})
            first = next((w for w in (row[1] or "").lower().split() if len(w) >= 3), "")
            cur.execute("""SELECT count(*) FROM products WHERE supplier_id = %s AND is_active""", [row[2]])
            it["supplier_active"] = cur.fetchone()[0]
            cur.execute("""SELECT title FROM products WHERE supplier_id = %s AND is_active AND product_id <> %s
                           AND lower(title) LIKE %s ORDER BY title LIMIT 400""", [row[2], row[0], first + "%"])
            same = [t for (t,) in cur.fetchall()]
            it["same_first_word"] = {"word": first, "n": len(same), "examples": same[:8]}
    with open(a.out, "w", encoding="utf-8") as fh:
        json.dump(items, fh, ensure_ascii=False, indent=1)
    print(f"{len(items)} clústeres → {a.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
