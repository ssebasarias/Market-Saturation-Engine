import json, os, sys
from pathlib import Path
WT = Path("C:/Users/guerr/Documents/mse-wt-concepto-v2")
sys.path.insert(0, str(WT))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
import django
django.setup()
import numpy as np
from django.db import connection

SP = Path(__file__).parent
C = SP / "cv29cache"
meta = np.load(C / "meta.npz")
pids, idents, ok = meta["pids"], meta["idents"], meta["ok"]
emb = np.load(C / "emb.npy", mmap_mode="r")
titles = json.load(open(C / "titles.json", encoding="utf-8"))
truth = json.load(open(WT / "docs/evidencia/concepto-v2/verdad.json", encoding="utf-8"))["casos"]

with connection.cursor() as cur:
    cur.execute("SELECT m2.product_id, m.product_id, m.cluster_id FROM cluster_membership_v2 m JOIN cluster_membership_v2 m2 "
                "ON m2.cluster_id=m.cluster_id AND m2.build_version='cv2.9' WHERE m.build_version='cv2.9' AND m.level='PRODUCT' "
                "AND m.product_id = ANY(%s)", [[c["pid"] for c in truth]])
    mem = cur.fetchall()
own = {}
for p2, p, cl in mem:
    own.setdefault(p, set()).add(p2)
taus = [0.65, 0.70, 0.75, 0.80, 0.85]
E = np.asarray(emb, dtype=np.float32)
out = []
for c in truth:
    rows = np.searchsorted(pids, sorted(own[c["pid"]]))
    rows = [int(r) for r in rows if r < len(pids) and ok[r]]
    cen = E[rows].mean(0); cen /= np.linalg.norm(cen)
    sims = E @ cen
    sims[~ok] = -1
    own_id = set(int(idents[r]) for r in rows)
    res = {}
    for t in taus:
        sel = np.where(sims >= t)[0]
        res[t] = len(set(int(idents[r]) for r in sel) - own_id)
    order = np.argsort(-sims)[:40]
    lines = []
    seen = set()
    for r in order:
        i = int(idents[r])
        lines.append(f"    {sims[r]:.3f} {i:>7} {'*' if i in own_id else ' '} {titles[r][:60]}")
    out.append(f"{c['label']:9} {c['pid']} {c['nota']}  " + " ".join(f"{t}:{res[t]}" for t in taus) + "\n" + "\n".join(lines))
open(SP / "lab_sem.txt", "w", encoding="utf-8").write("\n".join(out))
print("ok")
