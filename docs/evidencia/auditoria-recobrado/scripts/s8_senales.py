"""Paso 8: señales finas de los pares juzgados (máximo coseno por imagen, fila de candidate_pairs, rango mutuo
visual) para explicar la pérdida y simular cambios de recuperación/bandas. Solo lectura."""
import csv
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from db import connect  # noqa: E402

OUT = Path(sys.argv[1])
MODEL = "siglip-so400m-patch14-384-fp16-v1"
rows = list(csv.DictReader(open(OUT / "pares-juzgados-detalle.csv", encoding="utf-8")))
conn = connect()
cur = conn.cursor()
res = []
for r in rows:
    a, b = int(r["pid_w"]), int(r["pid_c"])
    cur.execute("""SELECT max(1 - (x.embedding_visual <=> y.embedding_visual)), count(DISTINCT x.image_id),
                          count(DISTINCT y.image_id)
                   FROM image_embeddings x, image_embeddings y WHERE x.product_id = %s AND y.product_id = %s""", [a, b])
    vmax, na, nb = cur.fetchone()
    lo, hi = min(a, b), max(a, b)
    cur.execute("""SELECT visual_cos, visual_max_img, title_cos_minilm, title_cos_bge, token_jaccard, phash_min_hamming,
                          price_ratio, title_core_equal, rank_visual, rank_title, lanes
                   FROM candidate_pairs WHERE pid_a = %s AND pid_b = %s""", [lo, hi])
    cp = cur.fetchone()
    # rango visual del candidato en la lista del ganador y viceversa (otros proveedores; solo si hay embedding)
    rk = {}
    for q, t in ((a, b), (b, a)):
        cur.execute("""
            WITH q AS (SELECT embedding_visual v FROM product_embeddings WHERE product_id = %(q)s),
                 d AS (SELECT (SELECT 1 - (e.embedding_visual <=> q.v) FROM q, product_embeddings e
                               WHERE e.product_id = %(t)s) AS c)
            SELECT (SELECT c FROM d), count(*) FROM q, product_embeddings e JOIN products p USING (product_id)
            WHERE p.is_active AND p.supplier_id <> (SELECT supplier_id FROM products WHERE product_id = %(q)s)
              AND 1 - (e.embedding_visual <=> q.v) > (SELECT c FROM d)""", {"q": q, "t": t})
        c, n = cur.fetchone()
        rk[q] = None if c is None else int(n) + 1
    res.append({**r, "vmax_img": vmax, "n_img_w": na, "n_img_c": nb,
                "cp": None if cp is None else dict(zip(["visual_cos", "visual_max_img", "minilm", "bge", "jaccard",
                                                        "phash", "price_ratio", "tce", "rank_visual", "rank_title",
                                                        "lanes"], cp)),
                "rank_c_in_w": rk[a], "rank_w_in_c": rk[b]})
    print(r["rank_v2"], a, b, r["label"], "vis", r["vis"], "vmax", None if vmax is None else round(vmax, 3),
          "rk", rk[a], rk[b], "cp", None if cp is None else (round(cp[0] or 0, 3), cp[1], cp[5], cp[6]), flush=True)
conn.rollback()
(OUT / "senales.json").write_text(json.dumps(res, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
