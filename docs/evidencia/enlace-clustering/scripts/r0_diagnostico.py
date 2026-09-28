"""Paso 1: (a) la re-simulación con ``CLUSTER_V1`` + ``bands-v4pg`` reproduce la partición PRODUCT de cv2.8; (b) por qué
el enlace promedio deja pares ACCEPT entre clústeres distintos: para cada par de clústeres finales (A, B) con >= 1
arista ACCEPT entre ellos, el enlace S_AB / (|A|·|B|), cuántos de los |A|·|B| pares son aristas, REJECT, GRAY o no
existen (la recuperación no los produjo), vetos y tope de tamaño.

Uso: py r0_diagnostico.py <W> <salida.json>
"""
import json
import sys
import time
from collections import Counter
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
from sim import BANDS, Data, same_partition  # noqa: E402

from saturation_engine.services.clustering_v2.config import BANDS_CONFIGS, CLUSTER_V1  # noqa: E402

W, OUT = Path(sys.argv[1]), Path(sys.argv[2])
t0 = time.time()
D = Data(W)
labels, diag = D.run(dict(CLUSTER_V1), BANDS_CONFIGS["bands-v4pg"])
print(f"[r0] re-simulación: {diag['seconds']} s", flush=True)
res = {"reproduce_cv28": bool(same_partition(labels, D.lab0)),
       "clusters_sim": int(labels.max() + 1), "clusters_cv28": int(D.lab0.max() + 1), "diag": diag}
print(f"[r0] reproduce cv2.8: {res['reproduce_cv28']} ({res['clusters_sim']:,} frente a {res['clusters_cv28']:,})",
      flush=True)
lab = D.lab0  # la partición publicada en la BD
k = int(lab.max()) + 1
size = np.bincount(lab, minlength=k)

d = D.d
acc = d["band_s"] == "ACCEPT"
na, nb = d["na"], d["nb"]
ca, cb = lab[na], lab[nb]
cross = acc & (ca != cb)
c1, c2 = np.minimum(ca, cb), np.maximum(ca, cb)
key = c1 * np.int64(k) + c2
res["accept_pairs"] = int(acc.sum())
res["accept_pairs_between_clusters"] = int(cross.sum())
res["accept_between_by_reason"] = dict(Counter(d["reason_s"][cross].tolist()).most_common())

# --- pares de clústeres con >= 1 ACCEPT entre ellos ---------------------------------------------------------------
kk, inv = np.unique(key[cross], return_inverse=True)
n_acc = np.bincount(inv)
cp1, cp2 = kk // k, kk % k
m = len(kk)
pos = {int(x): i for i, x in enumerate(kk.tolist())}


def tally(mask, kkeys, weights=None):
    """Suma por par de clústeres (solo los de ``kk``) de las filas ``mask``."""
    out = np.zeros(m)
    idx = np.searchsorted(kk, kkeys[mask])
    idx = np.clip(idx, 0, m - 1)
    hit = kk[idx] == kkeys[mask]
    np.add.at(out, idx[hit], 1.0 if weights is None else weights[mask][hit])
    return out


edge = np.isin(d["band_s"], ["ACCEPT", "SAME_SUPPLIER"]) & (d["weight"] > 0)
diff = ca != cb
s_ab = tally(edge & diff, key, d["weight"])
n_edges = tally(edge & diff, key)
n_ss = tally((d["band_s"] == "SAME_SUPPLIER") & diff, key)
n_veto = tally(d["veto"] & diff, key)
o = D.obs
oa, ob = lab[o["na"]], lab[o["nb"]]
okey = np.minimum(oa, ob) * np.int64(k) + np.maximum(oa, ob)
odiff = oa != ob
ob_band = BANDS[o["band"]]
n_rej = tally(odiff & (ob_band == "REJECT"), okey)
n_gray = tally(odiff & (ob_band == "GRAY"), okey)
low = D.obs_reasons[o["reason"]] == "LOW_SIGNAL"
n_low = tally(odiff & low, okey)
full = size[cp1].astype(float) * size[cp2]
link = s_ab / full
n_obs = n_edges + n_rej + n_gray + n_veto  # veto rows are REJECT labels/judge, not in the observed file
n_missing = full - n_obs - (n_ss - tally((d["band_s"] == "SAME_SUPPLIER") & diff & edge, key))
cut = CLUSTER_V1["cut"]


def cause(i):
    if n_veto[i] > 0:
        return "veto"
    if size[cp1[i]] + size[cp2[i]] > CLUSTER_V1["max_size"]:
        return "tope_200"
    if link[i] >= cut - 1e-12:
        return "enlace>=corte_sin_veto"
    return "enlace<corte"


causes = np.array([cause(i) for i in range(m)], dtype=object)
res["cluster_pairs_with_accept"] = m
res["cluster_pairs_by_cause"] = dict(Counter(causes.tolist()))
# peso de los ACCEPT sin unir por causa (cada arista cuenta)
res["accept_edges_by_cause"] = dict(Counter(causes[inv].tolist()))
dil = causes == "enlace<corte"
share_missing = n_missing[dil] / full[dil]
share_rej = n_rej[dil] / full[dil]
share_gray = n_gray[dil] / full[dil]
share_edge = n_edges[dil] / full[dil]
q = lambda x: {f"p{p}": round(float(np.percentile(x, p)), 3) for p in (10, 25, 50, 75, 90)}  # noqa: E731
res["dilution"] = {
    "cluster_pairs": int(dil.sum()),
    "link": q(link[dil]),
    "share_of_AxB_edges": q(share_edge), "share_of_AxB_reject": q(share_rej), "share_of_AxB_gray": q(share_gray),
    "share_of_AxB_missing": q(share_missing),
    "mean_share": {"edges": round(float(share_edge.mean()), 3), "reject": round(float(share_rej.mean()), 3),
                   "gray": round(float(share_gray.mean()), 3), "missing": round(float(share_missing.mean()), 3)},
    # pesado por aristas ACCEPT (lo que ve un par aceptado sin unir)
    "edge_weighted_mean_share": {
        "edges": round(float(np.average(share_edge, weights=n_acc[dil])), 3),
        "reject": round(float(np.average(share_rej, weights=n_acc[dil])), 3),
        "gray": round(float(np.average(share_gray, weights=n_acc[dil])), 3),
        "missing": round(float(np.average(share_missing, weights=n_acc[dil])), 3)},
    # enlace sobre los pares observados (aristas / (aristas + REJECT + GRAY))
    "observed_link": q((s_ab / np.maximum(n_obs, 1))[dil]),
    "observed_link_ge_cut": int(((s_ab / np.maximum(n_obs, 1)) >= cut)[dil].sum()),
    "observed_link_rej_only_ge_cut": int(((s_ab / np.maximum(n_edges + n_rej + n_veto, 1)) >= cut)[dil].sum()),
    "low_signal_share_of_reject": round(float(n_low[dil].sum() / max(1, n_rej[dil].sum())), 3),
    "sizes_min": q(np.minimum(size[cp1], size[cp2])[dil]), "sizes_max": q(np.maximum(size[cp1], size[cp2])[dil]),
}
# tabla por tamaño del menor lado
bins = [(1, 1), (2, 2), (3, 5), (6, 20), (21, 200)]
tab = []
smin, smax = np.minimum(size[cp1], size[cp2]), np.maximum(size[cp1], size[cp2])
for lo, hi in bins:
    sel = dil & (smin >= lo) & (smin <= hi)
    if not sel.any():
        continue
    tab.append({"min_side": f"{lo}-{hi}", "cluster_pairs": int(sel.sum()), "accept_edges": int(n_acc[sel].sum()),
                "median_link": round(float(np.median(link[sel])), 3),
                "mean_share_edges": round(float((n_edges[sel] / full[sel]).mean()), 3),
                "mean_share_reject": round(float((n_rej[sel] / full[sel]).mean()), 3),
                "mean_share_gray": round(float((n_gray[sel] / full[sel]).mean()), 3),
                "mean_share_missing": round(float((n_missing[sel] / full[sel]).mean()), 3),
                "observed_link_ge_cut": int(((s_ab / np.maximum(n_obs, 1)) >= cut)[sel].sum())})
res["dilution_by_min_side"] = tab
# casos reales: pares HUMAN_SAME (etiqueta CLAUDE) y JUDGE_SAME sin unir
cases = []
for rsn in ("HUMAN_SAME", "JUDGE_SAME"):
    sel = np.flatnonzero(cross & (d["reason_s"] == rsn))
    res[f"{rsn}_between_clusters"] = int(len(sel))
    res[f"{rsn}_between_by_cause"] = dict(Counter(causes[np.searchsorted(kk, key[sel])].tolist()))
    for j in sel[:12].tolist():
        i = pos[int(key[j])]
        cases.append({"reason": rsn, "pid_a": int(D.pids[na[j]]), "pid_b": int(D.pids[nb[j]]),
                      "cluster_a": int(D.cluster0[na[j]]), "cluster_b": int(D.cluster0[nb[j]]),
                      "size_a": int(size[ca[j]]), "size_b": int(size[cb[j]]), "link": round(float(link[i]), 3),
                      "edges": int(n_edges[i]), "reject": int(n_rej[i]), "gray": int(n_gray[i]),
                      "missing": int(n_missing[i]), "veto": int(n_veto[i]), "cause": causes[i]})
res["cases"] = cases
# casos pedidos: 633471 y 691576 (entregables con HUMAN_SAME hacia otro clúster)
want = {633471, 691576}
res["cases_named"] = [c for c in cases if c["cluster_a"] in want or c["cluster_b"] in want]
res["seconds"] = round(time.time() - t0, 1)
OUT.write_text(json.dumps(res, indent=1, ensure_ascii=False), encoding="utf-8")
print(json.dumps({k: v for k, v in res.items() if k not in ("cases", "diag")}, indent=1, ensure_ascii=False))
