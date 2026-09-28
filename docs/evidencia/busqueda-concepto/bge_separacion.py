"""Cosenos bge-m3 de los candidatos léxicos (sustantivo solo) al centroide del clúster, para ver si separan el
concepto (anexo B) del resto del sustantivo. Solo lectura."""
import os, pickle, re, sys
from pathlib import Path
WT = str(Path(__file__).resolve().parents[3])
sys.path.insert(0, WT); os.chdir(WT)
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
sys.stdout.reconfigure(encoding="utf-8")
import django; django.setup()
import numpy as np
from saturation_engine.services.winners_v2 import concept_search as cs
from saturation_engine.services.retrieval import fetch_vectors

HERE = Path(__file__).parent
rows = pickle.load(open(HERE / "anotaciones" / "catalog.pkl", "rb"))  # anotaciones/dump_catalogo.py
idx = cs.SearchIndex.build([r[0] for r in rows], [r[2] for r in rows], [r[3] for r in rows])

def vecs(pids):
    ids, mat = fetch_vectors("SELECT product_id, emb_bge FROM product_title_embeddings WHERE emb_bge IS NOT NULL "
                             "AND product_id = ANY(%s) ORDER BY product_id", [[int(x) for x in pids]], 1024)
    mat = mat / np.maximum(np.linalg.norm(mat, axis=1, keepdims=True), 1e-9)
    return dict(zip(ids.tolist(), mat))

CASES = [  # cluster, noun group query (broad), concept regex of annex B (on folded title)
    (510720, [cs.synonym_group(("cojin",))], r"\b(cojin|almohada)\b.*\bcoxis\b"),
    (552216, [cs.synonym_group(("brasier",))], r"\b(brasier|bra|brassier)\b.*\breafirmante"),
    (521922, [cs.synonym_group(("irigador",))], r"\birrigador\b"),
    (533581, [cs.synonym_group(("depilador",))], r"depiladora.*doble (cabezal|punta)|doble (cabezal|punta).*depiladora"),
    (545487, [[("medi",)]], r"\bmedias? termic"),
    (531573, [[("crem", "dental"), ("past", "dental")]], r"nano ?-?h[iy]dro|hidroxiapatita|hydroxyapatite|hidroxipatita"),
    (545736, [cs.synonym_group(("shampo",))], r"\b(sham?poo|champu) en barra\b"),
    (555014, [[("chao",)]], r"\bchao ?canas\b"),
]
by_c = {}
for i, r in enumerate(rows):
    if r[7] is not None:
        by_c.setdefault(r[7], []).append(i)
for cid, q, rx in CASES:
    cand = idx.rows_query(q)
    mem = by_c[cid]
    V = vecs([rows[i][0] for i in list(cand) + mem])
    cen = np.mean([V[rows[i][0]] for i in mem if rows[i][0] in V], axis=0)
    cen /= np.linalg.norm(cen)
    rxc = re.compile(rx)
    ins, outs = [], []
    for i in cand:
        v = V.get(rows[i][0])
        if v is None:
            continue
        c = float(v @ cen)
        (ins if rxc.search(cs.fold(rows[i][3])) else outs).append((c, rows[i][3]))
    ins.sort(reverse=True); outs.sort(reverse=True)
    print(f"\n=== {cid} candidatos {len(cand)} · concepto {len(ins)} · resto {len(outs)}")
    print("  concepto cos: min %.3f p10 %.3f med %.3f" % (ins[-1][0], np.percentile([c for c, _ in ins], 10), np.median([c for c, _ in ins])) if ins else "")
    print("  resto top-8:", [(round(c, 3), t[:40]) for c, t in outs[:8]])
    print("  concepto bottom-5:", [(round(c, 3), t[:40]) for c, t in ins[-5:]])
    for tau in (0.6, 0.65, 0.7, 0.75, 0.8):
        a = sum(c >= tau for c, _ in ins); b = sum(c >= tau for c, _ in outs)
        print(f"   tau {tau}: concepto {a}/{len(ins)}, resto {b}/{len(outs)}")
