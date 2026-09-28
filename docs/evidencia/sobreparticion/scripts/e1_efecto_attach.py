"""Efecto de la unión D-511 (``attach_accepted`` de bands-v5) sobre la partición PRODUCT ya construida de cv2.8, sin
reconstruir nada: se lee la partición, las aristas ACCEPT de motivo fuerte entre clústeres distintos y los vetos de
pair_decisions, y se aplica ``agglomerative.attach_accepted_clusters`` (el mismo código que usaría el build).

En el build (``products.cluster_products``) la unión corre después del enlace promedio y de
``attach_same_supplier_variants``, sobre las mismas decisiones (``pair_decisions`` = bandas tras juez y scorer, con
``edge_weight`` y ``veto``): el resultado para la partición PRODUCT es el mismo salvo desempates por número de
etiqueta. Las familias y los ganadores no se recalculan aquí. Solo lectura; < 200 MB.
Uso: py e1_efecto_attach.py <out.json> [--max-source 2] [--share 0.5] [--dump-changed <json>] [--winners-build cv2.7]
"""
import json
import sys
import time
from collections import Counter
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[4]))  # raíz del worktree (código de la rama)
from db import BUILD, SG, connect  # noqa: E402
from saturation_engine.services.clustering_v2.agglomerative import attach_accepted_clusters  # noqa: E402

OUT = Path(sys.argv[1])
MAX_SRC = int(sys.argv[sys.argv.index("--max-source") + 1]) if "--max-source" in sys.argv else 2
SHARE = float(sys.argv[sys.argv.index("--share") + 1]) if "--share" in sys.argv else 0.5
STRONG = ["VISUAL_HIGH", "PHASH", "TITLE_EXACT", "SCORER_ACCEPT", "JUDGE_SAME", "HUMAN_SAME"]

t0 = time.time()
conn = connect(timeout_s=900)
cur = conn.cursor()
cur.execute(
    """SELECT m.product_id, m.cluster_id, COALESCE(g.group_id, p.supplier_id)
       FROM cluster_membership_v2 m JOIN products p USING (product_id)
       LEFT JOIN supplier_groups g ON g.supplier_id = p.supplier_id AND g.version = %s
       WHERE m.build_version = %s AND m.level = 'PRODUCT' ORDER BY m.product_id""",
    [SG, BUILD],
)
rows = cur.fetchall()
pids = np.array([r[0] for r in rows], dtype=np.int64)
cl = np.array([r[1] for r in rows], dtype=np.int64)
ident = np.array([r[2] for r in rows], dtype=np.int64)
_, labels = np.unique(cl, return_inverse=True)
labels = labels.astype(np.int64)


def node(ids):
    ids = np.asarray(ids, dtype=np.int64)
    pos = np.clip(np.searchsorted(pids, ids), 0, len(pids) - 1)
    return np.where(pids[pos] == ids, pos, -1)


cur.execute(
    """WITH m AS (SELECT product_id, cluster_id FROM cluster_membership_v2 WHERE build_version = %s AND level = 'PRODUCT')
       SELECT d.pid_a, d.pid_b, COALESCE(d.edge_weight, 0.88), d.reason
       FROM pair_decisions d
       JOIN m ma ON ma.product_id = d.pid_a
       JOIN m mb ON mb.product_id = d.pid_b
       WHERE d.build_version = %s AND d.band = 'ACCEPT' AND NOT d.same_supplier AND ma.cluster_id <> mb.cluster_id
         AND d.reason = ANY(%s)""",
    [BUILD, BUILD, STRONG],
)
er = cur.fetchall()
cur.execute("SELECT pid_a, pid_b FROM pair_decisions WHERE build_version = %s AND veto", [BUILD])
vr = cur.fetchall()
conn.rollback()
t_load = time.time() - t0
ea, eb = node([r[0] for r in er]), node([r[1] for r in er])
w = np.array([float(r[2]) for r in er])
ok = (ea >= 0) & (eb >= 0)
va, vb = node([r[0] for r in vr]), node([r[1] for r in vr])
vok = (va >= 0) & (vb >= 0)

counts0 = np.bincount(labels)
new, info = attach_accepted_clusters(labels, ea[ok], eb[ok], w[ok], max_source_size=MAX_SRC, min_member_share=SHARE,
                                     veto_i=va[vok], veto_j=vb[vok], max_size=200)


def per_cluster(lab):
    k = int(lab.max()) + 1
    n_list = np.bincount(lab, minlength=k)
    idents = {}
    for c, i in zip(lab.tolist(), ident.tolist()):
        idents.setdefault(c, set()).add(i)
    n_id = np.array([len(idents.get(c, ())) for c in range(k)])
    return n_list, n_id


nl0, ni0 = per_cluster(labels)
nl1, ni1 = per_cluster(new)
# de cada clúster original: identidades antes y después (las del clúster que lo contiene tras la unión)
old_of_node = labels
k_before = ni0[old_of_node]
k_after = ni1[new]
first = np.unique(labels, return_index=True)[1]
kb, ka = k_before[first], k_after[first]
moved_sources = len(info)
res = {
    "build": BUILD, "params": {"max_source_size": MAX_SRC, "min_member_share": SHARE, "reasons": STRONG,
                               "max_size": 200},
    "n_listings": int(len(pids)), "n_strong_accept_edges_between_clusters": int(ok.sum()),
    "n_veto_pairs": int(vok.sum()),
    "clusters_before": int(len(nl0)), "clusters_after": int(len(nl1)),
    "sources_attached": moved_sources,
    "sources_attached_by_size": dict(Counter(int(counts0[s]) for s in info)),
    "singletons_before": int((nl0 == 1).sum()), "singletons_after": int((nl1 == 1).sum()),
    "clusters_1_identity_before": int((ni0 == 1).sum()), "clusters_1_identity_after": int((ni1 == 1).sum()),
    "clusters_le2_identities_before": int((ni0 <= 2).sum()), "clusters_le2_identities_after": int((ni1 <= 2).sum()),
    # de los clústeres originales con k <= 2 (candidatos a entregable), cuántos ven subir su k y a cuánto
    "orig_k_le2": int((kb <= 2).sum()),
    "orig_k_le2_k_increases": int(((kb <= 2) & (ka > kb)).sum()),
    "orig_k_le2_now_k_ge3": int(((kb <= 2) & (ka >= 3)).sum()),
    "orig_k1_now_k_ge2": int(((kb == 1) & (ka >= 2)).sum()),
    "seconds_load": round(t_load, 1), "seconds_total": round(time.time() - t0, 1),
}
# clústeres originales (cluster_id de cv2.8) con k <= 2 que pasarían a k >= 3: para cruzarlos con los entregables
orig_ids = cl[first]
changed = sorted(int(c) for c, a, b in zip(orig_ids.tolist(), kb.tolist(), ka.tolist()) if a <= 2 and b >= 3)
if "--dump-changed" in sys.argv:
    Path(sys.argv[sys.argv.index("--dump-changed") + 1]).write_text(json.dumps(changed), encoding="utf-8")
if "--winners-build" in sys.argv:  # entregables de otro build cuyo listado representativo cae en esos clústeres
    wb = sys.argv[sys.argv.index("--winners-build") + 1]
    conn = connect(timeout_s=300)
    cur = conn.cursor()
    cur.execute(
        """SELECT w.rank_v2, m.cluster_id FROM winners_v2 w JOIN clusters_v2 c ON c.cluster_id = w.cluster_id
           JOIN cluster_membership_v2 m ON m.product_id = c.representative_product_id AND m.level = 'PRODUCT'
                AND m.build_version = %s
           WHERE w.build_version = %s AND w.is_deliverable""", [BUILD, wb])
    rows = cur.fetchall()
    conn.rollback()
    ch = set(changed)
    hit = [r for r in rows if r[1] in ch]
    res["deliverables_other_build"] = {
        "build": wb, "deliverables_mapped": len(rows), "would_reach_k_ge3": len(hit),
        "top100_mapped": sum(1 for r in rows if r[0] <= 100), "top100_k_ge3": sum(1 for r in hit if r[0] <= 100),
        "top1000_k_ge3": sum(1 for r in hit if r[0] <= 1000)}
OUT.write_text(json.dumps(res, indent=1), encoding="utf-8")
print(json.dumps(res, indent=1))
