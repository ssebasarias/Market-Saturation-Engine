"""Plan de sondas de Dropi para la cabeza por categoría de la vista por defecto (D-522).

Pide a la API local la vista «todos» (entregables, sin catálogo) por categoría y arma, por producto:
- Clásica con el nombre propio (`brand_competition.phrase`) o, si no hay, con las 3 primeras palabras útiles del título;
- IA con la primera consulta de concepto (`concept_competition.queries[0]`) cuando existe.

Uso: py scripts/exp/dropi_probe_plan.py --categorias Belleza,Bienestar,Salud,Herramientas,Tecnologia,Hogar --top 12 \
        --out docs/evidencia/sonda-dropi-30/plan-cabeza.json [--api http://localhost:8013]
"""
import argparse
import json
import re
import unicodedata
import urllib.parse
import urllib.request

STOP = {"de", "del", "la", "el", "los", "las", "y", "con", "para", "en", "x", "por", "un", "una", "al", "a", "+",
        "combo", "kit", "set", "dropi", "cup", "original", "nuevo", "nueva", "unidad", "unidades", "und", "uds", "pack"}


def norm(s):
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9ñ+ -]", " ", s)


def title_query(title, n=3):
    words = [w for w in norm(title).split() if w not in STOP and not re.fullmatch(r"[a-z]*\d+[a-z0-9-]*", w) and len(w) > 1]
    return " ".join(words[:n])


def representatives(cluster_ids):
    import psycopg
    from dropi_probe_compare import env
    e = env()
    with psycopg.connect(host=e.get("POSTGRES_HOST", "localhost"), port=e.get("POSTGRES_PORT", "5434"),
                         dbname=e.get("POSTGRES_DB", "mse_dev"), user=e.get("POSTGRES_USER"),
                         password=e.get("POSTGRES_PASSWORD"), options="-c default_transaction_read_only=on") as conn:
        cur = conn.execute("SELECT cluster_id, representative_product_id FROM clusters_v2 WHERE cluster_id = ANY(%s)",
                           (list(cluster_ids),))
        return dict(cur.fetchall())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--categorias", required=True)
    ap.add_argument("--top", type=int, default=12)
    ap.add_argument("--api", default="http://localhost:8013")
    ap.add_argument("--build", help="build a pedir a la API (por defecto, el publicado)")
    ap.add_argument("--skip-json", nargs="*", default=[], help="sondas previas: no repetir pids ya sondeados")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()

    done = set()
    for f in a.skip_json:
        for q in json.load(open(f, encoding="utf-8")):
            done.add(q.get("pid"))

    plan = []
    for cat in a.categorias.split(","):
        qs = urllib.parse.urlencode({"scope": "todos", "page_size": 48, "exclude_catalog": 1, "deliverable": 1,
                                     "categoria": cat, "vigentes": 1, **({"build": a.build} if a.build else {})})
        d = json.load(urllib.request.urlopen(f"{a.api}/api/v2/winners/?{qs}", timeout=300))
        rep = representatives([r["cluster_id"] for r in d["results"]])
        n = 0
        for r in d["results"]:
            pid = rep.get(r["cluster_id"])
            title = r.get("canonical_title") or ""
            if pid is None or pid in done:
                continue
            brand = (r.get("brand_competition") or {}).get("phrase")
            cq = ((r.get("concept_competition") or {}).get("queries") or [None])[0]
            item = {"categoria": cat, "cluster_id": r["cluster_id"], "pid": pid, "titulo": title, "nivel": r.get("nivel"),
                    "costo": r.get("price_min"), "brand": brand, "concepto": cq,
                    "consultas": []}
            item["consultas"].append({"mode": "cls", "q": brand if brand and len(brand) > 3 else title_query(title)})
            if cq:
                item["consultas"].append({"mode": "sem", "q": cq})
            plan.append(item)
            n += 1
            if n >= a.top:
                break
    json.dump(plan, open(a.out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(len(plan), "productos,", sum(len(p["consultas"]) for p in plan), "consultas ->", a.out)


if __name__ == "__main__":
    main()
