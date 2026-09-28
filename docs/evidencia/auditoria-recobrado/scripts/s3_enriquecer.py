"""Paso 3: une los candidatos por (ganador, candidato) y les pega lo que el pipeline sabía de ese par.

Por cada par: datos del candidato (proveedor, identidad sg-v1, título, precio, listing_kind, created_at), su clúster
PRODUCT en cv2.7 (si lo tiene), la fila de candidate_pairs rv2.2, la decisión de pair_decisions cv2.7 y las etiquetas
ya guardadas en pair_labels; más las similitudes recalculadas hoy (centroide SigLIP, bge, MiniLM).
"""
import json
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from db import connect  # noqa: E402

WORK = Path(sys.argv[1])
BUILD, PAIRS, SG = "cv2.7", "rv2.2", "sg-v1"
CUT = "2026-09-25T23:45:00-05:00"

raw = json.loads((WORK / (sys.argv[2] if len(sys.argv) > 2 else "candidatos_raw.json")).read_text(encoding="utf-8"))
recs = {r["cluster_id"]: r for r in json.loads((WORK / "muestra.json").read_text(encoding="utf-8"))}

# (cluster, candidato) -> mejor listado del ganador y carriles
agg = {}
for x in raw:
    k = (x["cluster_id"], x["pid_c"])
    a = agg.setdefault(k, {"cluster_id": x["cluster_id"], "rank_v2": x["rank_v2"], "stratum": x["stratum"],
                           "ident_w": x["ident_w"], "pid_c": x["pid_c"], "lanes": {}, "pid_w_by_lane": {}})
    lane = x["lane"]
    if lane not in a["lanes"] or x["lane_rank"] < a["lanes"][lane]["rank"]:
        a["lanes"][lane] = {"rank": x["lane_rank"], "cos": x["lane_cos"], "pid_w": x["pid_w"],
                            **({"terms": x["terms"]} if "terms" in x else {})}
for a in agg.values():
    # listado del ganador contra el que se juzga: el del carril de foto si existe, si no el primero
    for lane in ("foto", "titulo", "clave", "manual"):
        if lane in a["lanes"]:
            a["pid_w"] = a["lanes"][lane]["pid_w"]
            break

conn = connect(timeout_s=300)
cur = conn.cursor()
pids = sorted({a["pid_c"] for a in agg.values()} | {a["pid_w"] for a in agg.values()})
cur.execute(
    """SELECT p.product_id, p.supplier_id, COALESCE(g.group_id, p.supplier_id), p.title, p.title_core, p.sale_price,
              p.suggested_price, p.listing_kind, p.listing_kind_reason, p.created_at, p.created_at <= %s::timestamptz,
              (e.product_id IS NOT NULL), (t.emb_bge IS NOT NULL), s.name
       FROM products p
       LEFT JOIN supplier_groups g ON g.supplier_id = p.supplier_id AND g.version = %s
       LEFT JOIN product_embeddings e ON e.product_id = p.product_id
       LEFT JOIN product_title_embeddings t ON t.product_id = p.product_id
       LEFT JOIN suppliers s ON s.supplier_id = p.supplier_id
       WHERE p.product_id = ANY(%s)""",
    [CUT, SG, pids],
)
prod = {}
for r in cur.fetchall():
    prod[r[0]] = {"supplier_id": r[1], "identity": r[2], "title": r[3], "title_core": r[4],
                  "sale_price": float(r[5]) if r[5] is not None else None,
                  "suggested_price": float(r[6]) if r[6] is not None else None, "listing_kind": r[7],
                  "listing_kind_reason": r[8], "created_at": r[9].isoformat(), "before_cut": r[10],
                  "has_visual": r[11], "has_bge": r[12], "supplier_name": r[13]}

cur.execute(
    """SELECT m.product_id, m.cluster_id, c.n_suppliers, c.n_listings, w.rank_v2, w.is_deliverable, w.is_candidate
       FROM cluster_membership_v2 m JOIN clusters_v2 c ON c.cluster_id = m.cluster_id
       LEFT JOIN winners_v2 w ON w.cluster_id = m.cluster_id AND w.build_version = m.build_version
       WHERE m.build_version = %s AND m.level = 'PRODUCT' AND m.product_id = ANY(%s)""",
    [BUILD, pids],
)
memb = {r[0]: {"cluster_id": r[1], "n_suppliers": r[2], "n_listings": r[3], "rank_v2": r[4], "deliverable": r[5],
               "candidate": r[6]} for r in cur.fetchall()}

pairs = sorted({(min(a["pid_w"], a["pid_c"]), max(a["pid_w"], a["pid_c"])) for a in agg.values()})
A = [p[0] for p in pairs]
B = [p[1] for p in pairs]
cur.execute(
    """SELECT c.pid_a, c.pid_b, c.lanes, c.visual_cos, c.visual_max_img, c.title_cos_minilm, c.title_cos_bge,
              c.title_core_equal, c.phash_min_hamming, c.price_ratio, c.rank_visual, c.rank_title
       FROM unnest(%s::bigint[], %s::bigint[]) AS u(a, b)
       JOIN candidate_pairs c ON c.pid_a = u.a AND c.pid_b = u.b AND c.build_version = %s""",
    [A, B, PAIRS],
)
cp = {(r[0], r[1]): {"lanes": r[2], "visual_cos": r[3], "visual_max_img": r[4], "title_minilm": r[5],
                     "title_bge": r[6], "title_core_equal": r[7], "phash": r[8], "price_ratio": r[9],
                     "rank_visual": r[10], "rank_title": r[11]} for r in cur.fetchall()}
cur.execute(
    """SELECT d.pid_a, d.pid_b, d.band, d.band_initial, d.reason, d.p_same, d.fused, d.judge_relation, d.band_source
       FROM unnest(%s::bigint[], %s::bigint[]) AS u(a, b)
       JOIN pair_decisions d ON d.pid_a = u.a AND d.pid_b = u.b AND d.build_version = %s""",
    [A, B, BUILD],
)
pd = {(r[0], r[1]): {"band": r[2], "band_initial": r[3], "reason": r[4], "p_same": r[5], "fused": r[6],
                     "judge": r[7], "band_source": r[8]} for r in cur.fetchall()}
cur.execute(
    """SELECT l.pid_a, l.pid_b, l.source, l.label, l.labeled_by
       FROM unnest(%s::bigint[], %s::bigint[]) AS u(a, b)
       JOIN pair_labels l ON (l.pid_a = u.a AND l.pid_b = u.b) OR (l.pid_a = u.b AND l.pid_b = u.a)""",
    [A, B],
)
lab = defaultdict(list)
for r in cur.fetchall():
    lab[(min(r[0], r[1]), max(r[0], r[1]))].append({"source": r[2], "label": r[3], "by": r[4]})

# similitudes de hoy (una consulta por par, sin bajar vectores)
sims = {}
for a, b in pairs:
    cur.execute(
        """SELECT 1 - (ea.embedding_visual <=> eb.embedding_visual) FROM product_embeddings ea, product_embeddings eb
           WHERE ea.product_id = %s AND eb.product_id = %s""", [a, b])
    v = cur.fetchone()
    cur.execute(
        """SELECT 1 - (ta.emb_bge <=> tb.emb_bge), 1 - (ta.emb_minilm <=> tb.emb_minilm)
           FROM product_title_embeddings ta, product_title_embeddings tb WHERE ta.product_id = %s AND tb.product_id = %s""",
        [a, b])
    t = cur.fetchone()
    sims[(a, b)] = {"vis": v[0] if v else None, "bge": t[0] if t else None, "minilm": t[1] if t else None}
conn.rollback()

out = []
for a in agg.values():
    key = (min(a["pid_w"], a["pid_c"]), max(a["pid_w"], a["pid_c"]))
    c = prod.get(a["pid_c"], {})
    w = prod.get(a["pid_w"], {})
    mc = memb.get(a["pid_c"])
    same_cluster = bool(mc and mc["cluster_id"] == a["cluster_id"])
    out.append({**a, "pair": list(key), "w": w, "c": c, "c_membership": mc, "same_cluster": same_cluster,
                "candidate_pair": cp.get(key), "decision": pd.get(key), "labels": lab.get(key, []),
                "sims": sims[key]})
out.sort(key=lambda x: (x["rank_v2"], -(x["sims"]["vis"] or 0)))
(WORK / "candidatos.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
print("pares", len(out), "con candidate_pair", sum(1 for x in out if x["candidate_pair"]),
      "con decision", sum(1 for x in out if x["decision"]), "con etiqueta", sum(1 for x in out if x["labels"]),
      "mismo cluster", sum(1 for x in out if x["same_cluster"]))
