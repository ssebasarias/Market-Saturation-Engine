"""Paso 2: búsqueda amplia de copias en TODO el catálogo activo para cada listado de la muestra.

Carriles de la auditoría (independientes de candidate_pairs):
  foto   : 15 vecinos más cercanos del centroide SigLIP (product_embeddings, <=> exacto) de OTRA identidad sg-v1
  titulo : 5 vecinos más cercanos por emb_bge (product_title_embeddings) de otra identidad
  clave  : productos de otra identidad cuyo título contiene las 2 palabras más raras del title_core (ILIKE; no hay
           pg_trgm), o un código alfanumérico raro del título; se quedan los 5 más cercanos por foto
Una consulta kNN a la vez. Salida: candidatos.json (un registro por par ganador-listado × candidato).
"""
import json
import re
import sys
import time
import unicodedata
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from db import connect  # noqa: E402

WORK = Path(sys.argv[1])
SG = "sg-v1"
MODEL = "siglip-so400m-patch14-384-fp16-v1"
K_VIS, K_TIT, K_KEY = 15, 5, 5

SQL_VIS = """
WITH q AS (SELECT embedding_visual AS v FROM product_embeddings WHERE product_id = %(pid)s AND model_version = %(model)s)
SELECT e.product_id, 1 - (e.embedding_visual <=> q.v) AS cos
FROM q, product_embeddings e
JOIN products p ON p.product_id = e.product_id
LEFT JOIN supplier_groups g ON g.supplier_id = p.supplier_id AND g.version = %(sg)s
WHERE p.is_active AND e.model_version = %(model)s AND COALESCE(g.group_id, p.supplier_id) <> %(ident)s
ORDER BY e.embedding_visual <=> q.v
LIMIT %(k)s
"""

SQL_TIT = """
WITH q AS (SELECT emb_bge AS v FROM product_title_embeddings WHERE product_id = %(pid)s)
SELECT t.product_id, 1 - (t.emb_bge <=> q.v) AS cos
FROM q, product_title_embeddings t
JOIN products p ON p.product_id = t.product_id
LEFT JOIN supplier_groups g ON g.supplier_id = p.supplier_id AND g.version = %(sg)s
WHERE p.is_active AND t.emb_bge IS NOT NULL AND COALESCE(g.group_id, p.supplier_id) <> %(ident)s
ORDER BY t.emb_bge <=> q.v
LIMIT %(k)s
"""

SQL_DF_WORD = "SELECT count(*) FROM products WHERE is_active AND title_core ILIKE %s"
SQL_DF_CODE = "SELECT count(*) FROM products WHERE is_active AND title ILIKE %s"

SQL_KEY = """
WITH q AS (SELECT embedding_visual AS v FROM product_embeddings WHERE product_id = %(pid)s)
SELECT p.product_id, 1 - (e.embedding_visual <=> (SELECT v FROM q)) AS cos
FROM products p
LEFT JOIN product_embeddings e ON e.product_id = p.product_id
LEFT JOIN supplier_groups g ON g.supplier_id = p.supplier_id AND g.version = %(sg)s
WHERE p.is_active AND COALESCE(g.group_id, p.supplier_id) <> %(ident)s AND {cond}
ORDER BY e.embedding_visual <=> (SELECT v FROM q) NULLS LAST
LIMIT %(k)s
"""

STOP = set("""para con sin por los las del una uno unos unas que mas muy tipo x2 x3 set kit combo pack unidad unidades
color colores negro blanco rojo azul verde rosado gris grande pequeno mediano talla tallas nuevo nueva original
calidad premium hombre mujer dama nino nina ninos ninas unisex producto marca estilo modelo diseno""".split())


def norm(s: str) -> str:
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()
    return s


def keyword_terms(cur, title_core: str, title: str):
    words = [w for w in re.findall(r"[a-z0-9]+", norm(title_core)) if len(w) >= 4 and w not in STOP and not w.isdigit()]
    codes = [c for c in re.findall(r"[A-Za-z0-9\-]+", title or "")
             if len(c) >= 4 and re.search(r"\d", c) and re.search(r"[A-Za-z]", c)]
    dfw = {}
    for w in dict.fromkeys(words):
        cur.execute(SQL_DF_WORD, [f"%{w}%"])
        dfw[w] = cur.fetchone()[0]
    dfc = {}
    for c in dict.fromkeys(codes):
        cur.execute(SQL_DF_CODE, [f"%{c}%"])
        dfc[c] = cur.fetchone()[0]
    return dfw, dfc


def main():
    recs = json.loads((WORK / "muestra.json").read_text(encoding="utf-8"))
    conn = connect(timeout_s=120)
    cur = conn.cursor()
    out = []
    tlog = []
    for r in recs:
        ident = r["identities"][0]
        for m in r["members"]:
            pid = m["product_id"]
            cur.execute("SELECT title_core, title FROM products WHERE product_id = %s", [pid])
            tcore, title = cur.fetchone()
            base = {"cluster_id": r["cluster_id"], "rank_v2": r["rank_v2"], "stratum": r["stratum"],
                    "pid_w": pid, "ident_w": ident}
            t0 = time.time()
            cur.execute(SQL_VIS, {"pid": pid, "model": MODEL, "sg": SG, "ident": ident, "k": K_VIS})
            vis = cur.fetchall()
            t_vis = time.time() - t0
            for i, (cpid, cos) in enumerate(vis, 1):
                out.append({**base, "pid_c": cpid, "lane": "foto", "lane_rank": i, "lane_cos": cos})
            t0 = time.time()
            cur.execute(SQL_TIT, {"pid": pid, "sg": SG, "ident": ident, "k": K_TIT})
            tit = cur.fetchall()
            t_tit = time.time() - t0
            for i, (cpid, cos) in enumerate(tit, 1):
                out.append({**base, "pid_c": cpid, "lane": "titulo", "lane_rank": i, "lane_cos": cos})
            # palabras clave
            t0 = time.time()
            dfw, dfc = keyword_terms(cur, tcore or "", title or "")
            conds, params, used = [], {}, []
            usable = sorted([(d, w) for w, d in dfw.items() if d >= 2], key=lambda x: x[0])
            if len(usable) >= 2:
                (d1, w1), (d2, w2) = usable[:2]
                conds.append("(p.title_core ILIKE %(w1)s AND p.title_core ILIKE %(w2)s)")
                params.update(w1=f"%{w1}%", w2=f"%{w2}%")
                used.append(f"{w1}+{w2}")
            elif len(usable) == 1 and usable[0][0] <= 300:
                conds.append("p.title_core ILIKE %(w1)s")
                params.update(w1=f"%{usable[0][1]}%")
                used.append(usable[0][1])
            ucodes = sorted([(d, c) for c, d in dfc.items() if 2 <= d <= 200])
            if ucodes:
                conds.append("p.title ILIKE %(c1)s")
                params.update(c1=f"%{ucodes[0][1]}%")
                used.append("cod:" + ucodes[0][1])
            key = []
            if conds:
                q = SQL_KEY.format(cond="(" + " OR ".join(conds) + ")")
                cur.execute(q, {"pid": pid, "sg": SG, "ident": ident, "k": K_KEY, **params})
                key = cur.fetchall()
            for i, (cpid, cos) in enumerate(key, 1):
                out.append({**base, "pid_c": cpid, "lane": "clave", "lane_rank": i, "lane_cos": cos,
                            "terms": used})
            t_key = time.time() - t0
            tlog.append({"pid": pid, "t_vis": round(t_vis, 2), "t_tit": round(t_tit, 2), "t_key": round(t_key, 2),
                         "n_vis": len(vis), "n_tit": len(tit), "n_key": len(key), "terms": used,
                         "df_words": dfw, "df_codes": dfc})
            print(r["rank_v2"], pid, f"vis {len(vis)} {t_vis:.1f}s tit {len(tit)} {t_tit:.1f}s key {len(key)} {used}",
                  flush=True)
    conn.rollback()
    (WORK / "candidatos_raw.json").write_text(json.dumps(out, ensure_ascii=False), encoding="utf-8")
    (WORK / "tiempos.json").write_text(json.dumps(tlog, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
