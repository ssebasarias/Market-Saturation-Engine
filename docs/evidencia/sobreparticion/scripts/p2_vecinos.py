"""Paso 2: vecinos de cada listado consultado de la muestra que están en OTRO clúster PRODUCT de cv2.8 y son de
otra identidad sg-v2 (distinta de la del listado consultado).

Carriles: foto = 5 más cercanos por centroide SigLIP (product_embeddings, <=> exacto); título = 5 más cercanos por
emb_bge (product_title_embeddings). Solo listados con fila PRODUCT en cv2.8 (el universo del build: vendibles
cargados antes del corte T). Una consulta kNN a la vez. Salida: vecinos_raw.json.
Uso: py p2_vecinos.py <carpeta> [--k 5]
"""
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from db import BUILD, MODEL, SG, connect  # noqa: E402

WORK = Path(sys.argv[1])
K = int(sys.argv[sys.argv.index("--k") + 1]) if "--k" in sys.argv else 5
#: listados consultados por clúster según el estrato (S3/S4: solo el representativo; con la BD cargada por el paso 3.8
#: del refresco cada consulta tardaba 30-65 s, cronología 09:0x)
MAX_Q = {"S3": 1, "S4": 1, "D1": 1, "D2": 1}

SQL_VIS = """
WITH q AS (SELECT embedding_visual AS v FROM product_embeddings WHERE product_id = %(pid)s AND model_version = %(model)s)
SELECT e.product_id, 1 - (e.embedding_visual <=> q.v) AS cos, m.cluster_id, COALESCE(g.group_id, p.supplier_id)
FROM q, product_embeddings e
JOIN cluster_membership_v2 m ON m.product_id = e.product_id AND m.build_version = %(build)s AND m.level = 'PRODUCT'
JOIN products p ON p.product_id = e.product_id
LEFT JOIN supplier_groups g ON g.supplier_id = p.supplier_id AND g.version = %(sg)s
WHERE e.model_version = %(model)s AND m.cluster_id <> %(cid)s AND COALESCE(g.group_id, p.supplier_id) <> %(ident)s
ORDER BY e.embedding_visual <=> q.v
LIMIT %(k)s
"""

SQL_TIT = """
WITH q AS (SELECT emb_bge AS v FROM product_title_embeddings WHERE product_id = %(pid)s)
SELECT t.product_id, 1 - (t.emb_bge <=> q.v) AS cos, m.cluster_id, COALESCE(g.group_id, p.supplier_id)
FROM q, product_title_embeddings t
JOIN cluster_membership_v2 m ON m.product_id = t.product_id AND m.build_version = %(build)s AND m.level = 'PRODUCT'
JOIN products p ON p.product_id = t.product_id
LEFT JOIN supplier_groups g ON g.supplier_id = p.supplier_id AND g.version = %(sg)s
WHERE t.emb_bge IS NOT NULL AND m.cluster_id <> %(cid)s AND COALESCE(g.group_id, p.supplier_id) <> %(ident)s
ORDER BY t.emb_bge <=> q.v
LIMIT %(k)s
"""


def main():
    data = json.loads((WORK / "muestra.json").read_text(encoding="utf-8"))
    done = set()
    out_path = WORK / "vecinos_raw.json"
    out = json.loads(out_path.read_text(encoding="utf-8")) if out_path.exists() else []
    for x in out:
        done.add((x["cluster_id"], x["pid_q"], x["lane"]))
    conn = connect(timeout_s=120)
    cur = conn.cursor()
    tlog = []
    for r in data["clusters"]:
        mem = {m["product_id"]: m for m in r["members"]}
        for pid in r["query_members"][: MAX_Q.get(r["stratum"], 3)]:
            ident = mem[pid]["identity"]
            base = {"cluster_id": r["cluster_id"], "stratum": r["stratum"], "pid_q": pid, "ident_q": ident}
            for lane, sql in (("foto", SQL_VIS), ("titulo", SQL_TIT)):
                if (r["cluster_id"], pid, lane) in done:
                    continue
                t0 = time.time()
                cur.execute(sql, {"pid": pid, "model": MODEL, "sg": SG, "ident": ident, "k": K,
                                  "build": BUILD, "cid": r["cluster_id"]})
                rows = cur.fetchall()
                dt = time.time() - t0
                if not rows:  # sin embedding: se deja constancia
                    out.append({**base, "lane": lane, "pid_c": None})
                for i, (cpid, cos, ccid, cident) in enumerate(rows, 1):
                    out.append({**base, "lane": lane, "lane_rank": i, "lane_cos": float(cos), "pid_c": cpid,
                                "cluster_c": ccid, "ident_c": cident,
                                "ident_c_in_cluster": cident in r["identities"]})
                tlog.append({"pid": pid, "lane": lane, "s": round(dt, 2), "n": len(rows)})
                print(r["stratum"], r["cluster_id"], pid, lane, len(rows), f"{dt:.1f}s", flush=True)
        conn.rollback()
        out_path.write_text(json.dumps(out, ensure_ascii=False), encoding="utf-8")
    (WORK / "tiempos_knn.json").write_text(json.dumps(tlog, indent=0), encoding="utf-8")


if __name__ == "__main__":
    main()
