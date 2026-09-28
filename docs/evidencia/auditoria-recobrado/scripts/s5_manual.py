"""Paso 5: búsqueda manual dirigida (palabras elegidas a mano mirando la foto del ganador).

Uso: py s5_manual.py WORK  -> lee manual_terms.json [{rank, pid_w, ident, terms:[[t1,t2],[t3]]}] (cada sublista es un AND,
las sublistas se unen con OR) y escribe manual_raw.json con los 8 más cercanos por foto de otra identidad.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from db import connect  # noqa: E402

WORK = Path(sys.argv[1])
SG = "sg-v1"
specs = json.loads((WORK / "manual_terms.json").read_text(encoding="utf-8"))
conn = connect(timeout_s=120)
cur = conn.cursor()
out = []
for s in specs:
    conds, params = [], {"pid": s["pid_w"], "sg": SG, "ident": s["ident"], "k": s.get("k", 8)}
    for i, group in enumerate(s["terms"]):
        parts = []
        for j, t in enumerate(group):
            key = f"t{i}_{j}"
            params[key] = f"%{t}%"
            parts.append(f"unaccent_title ILIKE %({key})s")
        conds.append("(" + " AND ".join(parts) + ")")
    sql = f"""
    WITH q AS (SELECT embedding_visual AS v FROM product_embeddings WHERE product_id = %(pid)s),
    c AS (SELECT p.product_id, lower(translate(p.title, 'ÁÉÍÓÚáéíóúÑñ', 'AEIOUaeiouNn')) AS unaccent_title,
                 COALESCE(g.group_id, p.supplier_id) AS ident
          FROM products p LEFT JOIN supplier_groups g ON g.supplier_id = p.supplier_id AND g.version = %(sg)s
          WHERE p.is_active)
    SELECT c.product_id, 1 - (e.embedding_visual <=> (SELECT v FROM q)) AS cos, count(*) OVER () AS n
    FROM c LEFT JOIN product_embeddings e ON e.product_id = c.product_id
    WHERE c.ident <> %(ident)s AND ({' OR '.join(conds)})
    ORDER BY e.embedding_visual <=> (SELECT v FROM q) NULLS LAST
    LIMIT %(k)s"""
    cur.execute(sql, params)
    rows = cur.fetchall()
    n = rows[0][2] if rows else 0
    print(s["rank"], s["terms"], "coinciden", n)
    for i, (pid, cos, _) in enumerate(rows, 1):
        out.append({"rank_v2": s["rank"], "pid_w": s["pid_w"], "pid_c": pid, "lane": "manual", "lane_rank": i,
                    "lane_cos": cos, "terms": s["terms"], "n_match": n})
conn.rollback()
(WORK / "manual_raw.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
