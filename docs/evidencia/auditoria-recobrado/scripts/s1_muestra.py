"""Paso 1: muestra estratificada de 60 entregables de cv2.7 (semilla fija) y sus listados vendibles."""
import csv
import json
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from db import connect  # noqa: E402

SEED = 20260928
BUILD = "cv2.7"
SG = "sg-v1"
OUT = Path(sys.argv[1])
OUT.mkdir(parents=True, exist_ok=True)

conn = connect()
cur = conn.cursor()
cur.execute(
    """SELECT w.rank_v2, w.cluster_id FROM winners_v2 w
       WHERE w.build_version = %s AND w.is_deliverable ORDER BY w.rank_v2""",
    [BUILD],
)
rows = cur.fetchall()
n = len(rows)
ranks = [r[0] for r in rows]
assert ranks == list(range(1, n + 1)), "rank_v2 no es 1..n"
rng = random.Random(SEED)
top = rows[:20]
mid = rng.sample(rows[20:2000], 20)
tail = rng.sample(rows[2000:], 20)
sample = [("top20", r) for r in top] + [("21-2000", r) for r in sorted(mid)] + [("2001-%d" % n, r) for r in sorted(tail)]

recs = []
for stratum, (rank, cid) in sample:
    cur.execute(
        """SELECT c.canonical_title, c.n_listings, c.n_suppliers, c.n_accounts, c.price_min, c.price_max,
                  c.representative_product_id, w.winner_score_v2, w.p_le2, w.n_suppliers
           FROM clusters_v2 c JOIN winners_v2 w ON w.cluster_id = c.cluster_id AND w.build_version = c.build_version
           WHERE c.cluster_id = %s AND c.build_version = %s""",
        [cid, BUILD],
    )
    title, nl, ns, na, pmin, pmax, rep, score, ple2, wns = cur.fetchone()
    cur.execute(
        """SELECT m.product_id, p.supplier_id, COALESCE(g.group_id, p.supplier_id) AS ident, p.title, p.sale_price,
                  p.created_at
           FROM cluster_membership_v2 m JOIN products p USING (product_id)
           LEFT JOIN supplier_groups g ON g.supplier_id = p.supplier_id AND g.version = %s
           WHERE m.cluster_id = %s AND m.level = 'PRODUCT' AND m.build_version = %s ORDER BY m.product_id""",
        [SG, cid, BUILD],
    )
    members = [
        {"product_id": r[0], "supplier_id": r[1], "identity": r[2], "title": r[3],
         "sale_price": float(r[4]) if r[4] is not None else None, "created_at": r[5].isoformat()}
        for r in cur.fetchall()
    ]
    recs.append({
        "stratum": stratum, "rank_v2": rank, "cluster_id": cid, "canonical_title": title, "n_listings": nl,
        "n_suppliers": ns, "n_accounts": na, "price_min": float(pmin or 0), "price_max": float(pmax or 0),
        "representative_product_id": rep, "winner_score_v2": score, "p_le2": ple2,
        "identities": sorted({m["identity"] for m in members}), "members": members,
    })
conn.rollback()

(OUT / "muestra.json").write_text(json.dumps(recs, ensure_ascii=False, indent=1), encoding="utf-8")
with open(OUT / "muestra.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow(["estrato", "rank_v2", "cluster_id", "titulo_canonico", "n_listados", "n_proveedores", "n_cuentas",
                "precio_min", "precio_max", "producto_representativo", "identidades", "listados"])
    for r in recs:
        w.writerow([r["stratum"], r["rank_v2"], r["cluster_id"], r["canonical_title"], r["n_listings"],
                    r["n_suppliers"], r["n_accounts"], r["price_min"], r["price_max"],
                    r["representative_product_id"], ";".join(map(str, r["identities"])),
                    ";".join(str(m["product_id"]) for m in r["members"])])
print("entregables", n)
from collections import Counter
print(Counter(len(r["members"]) for r in recs))
print(Counter(len(r["identities"]) for r in recs))
