"""Paso 1: muestra estratificada de clústeres PRODUCT de cv2.8 (semilla fija) y sus listados.

Estratos (todos los clústeres PRODUCT del build, para la estimación global):
  S1 = 1 listado; S2 = >= 2 listados de 1 identidad; S3 = 2 identidades; S4 = >= 3 identidades.
Estratos de entregables (opcionales, cuando winners_v2 tenga el build): D1 = cabeza (rank_v2 <= 100), D2 = cola.
Uso: py p1_muestra.py <carpeta> [--winners-build cv2.8|cv2.7]
"""
import json
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from db import BUILD, SG, connect  # noqa: E402

SEED = 2026092801
OUT = Path(sys.argv[1])
OUT.mkdir(parents=True, exist_ok=True)
WB = sys.argv[sys.argv.index("--winners-build") + 1] if "--winners-build" in sys.argv else None
SIZES = {"S1": 60, "S2": 20, "S3": 20, "S4": 15}
DSIZES = {"D1": 15, "D2": 15}
MAX_QUERY_MEMBERS = 3

conn = connect()
cur = conn.cursor()
cur.execute(
    """SELECT cluster_id,
              CASE WHEN n_listings = 1 THEN 'S1' WHEN n_suppliers = 1 THEN 'S2' WHEN n_suppliers = 2 THEN 'S3'
                   ELSE 'S4' END
       FROM clusters_v2 WHERE build_version = %s AND level = 'PRODUCT' ORDER BY cluster_id""",
    [BUILD],
)
by_stratum = {}
for cid, s in cur.fetchall():
    by_stratum.setdefault(s, []).append(cid)
population = {s: len(v) for s, v in sorted(by_stratum.items())}
rng = random.Random(SEED)
sample = []
for s, n in SIZES.items():
    sample += [(s, cid, None) for cid in sorted(rng.sample(by_stratum[s], n))]

if WB:
    # entregables: su clúster en cv2.8 es el del listado representativo (si WB != BUILD)
    cur.execute(
        """SELECT w.rank_v2, w.cluster_id, c.representative_product_id FROM winners_v2 w
           JOIN clusters_v2 c ON c.cluster_id = w.cluster_id
           WHERE w.build_version = %s AND w.is_deliverable ORDER BY w.rank_v2""",
        [WB],
    )
    rows = cur.fetchall()
    population["D_total"] = len(rows)
    head = rows[:100]
    tail = rows[100:]
    population["D1"], population["D2"] = len(head), len(tail)
    picks = [("D1", r) for r in sorted(rng.sample(head, DSIZES["D1"]))] + \
            [("D2", r) for r in sorted(rng.sample(tail, DSIZES["D2"]))]
    for s, (rank, wcid, rep) in picks:
        if WB == BUILD:
            sample.append((s, wcid, rank))
        else:
            cur.execute("""SELECT cluster_id FROM cluster_membership_v2
                           WHERE product_id = %s AND level = 'PRODUCT' AND build_version = %s""", [rep, BUILD])
            got = cur.fetchone()
            if got:
                sample.append((s, got[0], rank))

recs = []
for stratum, cid, wrank in sample:
    cur.execute(
        """SELECT canonical_title, n_listings, n_suppliers, n_accounts, price_min, price_max, representative_product_id
           FROM clusters_v2 WHERE cluster_id = %s""", [cid])
    title, nl, ns, na, pmin, pmax, rep = cur.fetchone()
    cur.execute(
        """SELECT m.product_id, p.supplier_id, COALESCE(g.group_id, p.supplier_id), p.title, p.sale_price,
                  p.created_at, p.is_active,
                  EXISTS (SELECT 1 FROM product_embeddings e WHERE e.product_id = m.product_id),
                  EXISTS (SELECT 1 FROM product_title_embeddings t WHERE t.product_id = m.product_id
                          AND t.emb_bge IS NOT NULL)
           FROM cluster_membership_v2 m JOIN products p USING (product_id)
           LEFT JOIN supplier_groups g ON g.supplier_id = p.supplier_id AND g.version = %s
           WHERE m.cluster_id = %s AND m.level = 'PRODUCT' AND m.build_version = %s ORDER BY m.product_id""",
        [SG, cid, BUILD],
    )
    members = [
        {"product_id": r[0], "supplier_id": r[1], "identity": r[2], "title": r[3],
         "sale_price": float(r[4]) if r[4] is not None else None, "created_at": r[5].isoformat(),
         "is_active": r[6], "has_visual": r[7], "has_bge": r[8]}
        for r in cur.fetchall()
    ]
    others = [m["product_id"] for m in members if m["product_id"] != rep]
    q = [rep] + sorted(random.Random(SEED + cid).sample(others, min(len(others), MAX_QUERY_MEMBERS - 1)))
    recs.append({
        "stratum": stratum, "cluster_id": cid, "winner_rank": wrank, "canonical_title": title, "n_listings": nl,
        "n_suppliers": ns, "n_accounts": na, "price_min": float(pmin or 0), "price_max": float(pmax or 0),
        "representative_product_id": rep, "query_members": q,
        "identities": sorted({m["identity"] for m in members}), "members": members,
    })
conn.rollback()
meta = {"build": BUILD, "seed": SEED, "sizes": SIZES, "population": population, "winners_build": WB}
(OUT / "muestra.json").write_text(json.dumps({"meta": meta, "clusters": recs}, ensure_ascii=False, indent=1),
                                  encoding="utf-8")
print(json.dumps(meta, indent=1))
from collections import Counter  # noqa: E402

print(Counter(r["stratum"] for r in recs))
