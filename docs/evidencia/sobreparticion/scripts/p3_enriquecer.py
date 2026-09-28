"""Paso 3: une los vecinos por (clúster de la muestra, candidato) y les pega lo que el pipeline sabía del par.

Por par (listado consultado q, candidato c): carriles y puestos del paso 2; cosenos recalculados (centroide SigLIP,
bge, MiniLM); fila de candidate_pairs rv2.3 (puestos por carril, carriles); decisión de pair_decisions cv2.8 (banda,
banda solo por señales, motivo, p_same ps2); etiquetas ya guardadas en pair_labels; datos del candidato y de su
clúster PRODUCT de cv2.8. Salida: candidatos.json. Solo lectura.
Uso: py p3_enriquecer.py <carpeta>
"""
import ast
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from db import BUILD, MODEL, PAIRS, SG, connect  # noqa: E402

WORK = Path(sys.argv[1])
data = json.loads((WORK / "muestra.json").read_text(encoding="utf-8"))
recs = {r["cluster_id"]: r for r in data["clusters"]}
raw = json.loads((WORK / "vecinos_raw.json").read_text(encoding="utf-8"))
sys.path.insert(0, str(Path(__file__).parent))
from p2_vecinos import MAX_Q  # noqa: E402

allowed = {(r["cluster_id"], pid) for r in recs.values() for pid in r["query_members"][: MAX_Q.get(r["stratum"], 3)]}
raw = [x for x in raw if (x["cluster_id"], x["pid_q"]) in allowed]

agg = {}
for x in raw:
    if x.get("pid_c") is None:
        continue
    k = (x["cluster_id"], x["pid_c"])
    a = agg.setdefault(k, {"cluster_id": x["cluster_id"], "stratum": x["stratum"], "pid_c": x["pid_c"],
                           "cluster_c": x["cluster_c"], "ident_c": x["ident_c"],
                           "ident_c_in_cluster": x["ident_c_in_cluster"], "lanes": {}})
    lane = x["lane"]
    if lane not in a["lanes"] or x["lane_rank"] < a["lanes"][lane]["rank"]:
        a["lanes"][lane] = {"rank": x["lane_rank"], "cos": x["lane_cos"], "pid_q": x["pid_q"]}
for a in agg.values():
    a["pid_q"] = (a["lanes"].get("foto") or a["lanes"]["titulo"])["pid_q"]
    a["best_rank"] = min(v["rank"] for v in a["lanes"].values())

conn = connect(timeout_s=300)
cur = conn.cursor()
pairs = sorted({(min(a["pid_q"], a["pid_c"]), max(a["pid_q"], a["pid_c"])) for a in agg.values()})
A = [p[0] for p in pairs]
B = [p[1] for p in pairs]
pids = sorted(set(A) | set(B))

# cosenos recalculados del par (q, c)
cur.execute(
    """SELECT u.a, u.b,
              1 - (ea.embedding_visual <=> eb.embedding_visual),
              1 - (ta.emb_bge <=> tb.emb_bge),
              1 - (ta.emb_minilm <=> tb.emb_minilm)
       FROM unnest(%s::bigint[], %s::bigint[]) AS u(a, b)
       LEFT JOIN product_embeddings ea ON ea.product_id = u.a AND ea.model_version = %s
       LEFT JOIN product_embeddings eb ON eb.product_id = u.b AND eb.model_version = %s
       LEFT JOIN product_title_embeddings ta ON ta.product_id = u.a
       LEFT JOIN product_title_embeddings tb ON tb.product_id = u.b""",
    [A, B, MODEL, MODEL],
)
sims = {(r[0], r[1]): {"vis": r[2], "bge": r[3], "minilm": r[4]} for r in cur.fetchall()}

cur.execute(
    """SELECT c.pid_a, c.pid_b, c.lanes, c.lane_ranks, c.rank_visual, c.rank_title, c.visual_cos, c.visual_max_img,
              c.title_cos_minilm, c.title_cos_bge, c.title_core_equal, c.token_jaccard, c.price_ratio,
              c.phash_min_hamming, c.mutual_visual, c.mutual_title
       FROM unnest(%s::bigint[], %s::bigint[]) AS u(a, b)
       JOIN candidate_pairs c ON c.pid_a = u.a AND c.pid_b = u.b AND c.build_version = %s""",
    [A, B, PAIRS],
)
cols = [d[0] for d in cur.description]
cp = {}
for r in cur.fetchall():
    d = dict(zip(cols, r))
    if isinstance(d["lane_ranks"], str):
        d["lane_ranks"] = ast.literal_eval(d["lane_ranks"])
    cp[(d.pop("pid_a"), d.pop("pid_b"))] = d

cur.execute(
    """SELECT d.pid_a, d.pid_b, d.band_initial, d.band, d.reason, d.band_source, d.p_same, d.judge_relation
       FROM unnest(%s::bigint[], %s::bigint[]) AS u(a, b)
       JOIN pair_decisions d ON d.pid_a = u.a AND d.pid_b = u.b AND d.build_version = %s""",
    [A, B, BUILD],
)
dec = {(r[0], r[1]): {"band_initial": r[2], "band": r[3], "reason": r[4], "band_source": r[5], "p_same": r[6],
                      "judge_relation": r[7]} for r in cur.fetchall()}

cur.execute(
    """SELECT LEAST(pid_a, pid_b), GREATEST(pid_a, pid_b), label, source, labeled_by, origin
       FROM pair_labels WHERE pid_a = ANY(%s) AND pid_b = ANY(%s)""",
    [pids, pids],
)
labs = {}
for a, b, lab, src, by, origin in cur.fetchall():
    labs.setdefault((a, b), []).append({"label": lab, "source": src, "labeled_by": by, "origin": origin})

cur.execute(
    """SELECT p.product_id, p.supplier_id, COALESCE(g.group_id, p.supplier_id), p.title, p.title_core, p.sale_price,
              p.listing_kind, p.created_at, p.is_active, s.name
       FROM products p
       LEFT JOIN supplier_groups g ON g.supplier_id = p.supplier_id AND g.version = %s
       LEFT JOIN suppliers s ON s.supplier_id = p.supplier_id
       WHERE p.product_id = ANY(%s)""",
    [SG, pids],
)
prod = {r[0]: {"supplier_id": r[1], "identity": r[2], "title": r[3], "title_core": r[4],
               "sale_price": float(r[5]) if r[5] is not None else None, "listing_kind": r[6],
               "created_at": r[7].isoformat(), "is_active": r[8], "supplier_name": r[9]} for r in cur.fetchall()}
ccids = sorted({a["cluster_c"] for a in agg.values()})
cur.execute("SELECT cluster_id, n_listings, n_suppliers, canonical_title FROM clusters_v2 WHERE cluster_id = ANY(%s)",
            [ccids])
ccl = {r[0]: {"n_listings": r[1], "n_suppliers": r[2], "canonical_title": r[3]} for r in cur.fetchall()}
conn.rollback()

out = []
for (cid, pc), a in sorted(agg.items()):
    q = a["pid_q"]
    key = (min(q, pc), max(q, pc))
    s = sims.get(key, {})
    pq, pcc = prod.get(q, {}), prod.get(pc, {})
    pr = None
    if pq.get("sale_price") and pcc.get("sale_price"):
        pr = min(pq["sale_price"], pcc["sale_price"]) / max(pq["sale_price"], pcc["sale_price"])
    out.append({
        **a, "pair": list(key), "sims": {k: (None if v is None else float(v)) for k, v in s.items()},
        "price_ratio": pr, "cp": cp.get(key), "decision": dec.get(key), "labels": labs.get(key, []),
        "q": pq, "c": pcc, "cluster_c_info": ccl.get(a["cluster_c"]),
    })
(WORK / "candidatos.json").write_text(json.dumps(out, ensure_ascii=False, indent=0, default=str), encoding="utf-8")
from collections import Counter  # noqa: E402

print(len(out), "pares (clúster, candidato);", sum(1 for x in out if x["cp"]), "en", PAIRS, ";",
      sum(1 for x in out if x["labels"]), "con etiqueta")
print("bandas", Counter((x["decision"] or {}).get("band") for x in out))
print("motivos", Counter((x["decision"] or {}).get("reason") for x in out).most_common(12))
print("por estrato", Counter(x["stratum"] for x in out))
