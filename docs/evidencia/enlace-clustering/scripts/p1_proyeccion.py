"""Paso 4: proyección de cv2.9 sobre las decisiones de cv2.8 (antes/después para el dueño; no mide precisión: aquí las
etiquetas se usan todas, así que no es una medida sin circularidad).

- «antes» = la re-simulación de cv2.8 (bands-v4pg, cluster-v1, las 2,551 etiquetas que usó);
- «cv2.9 sin enlace» = bands-v5 + cluster-v1 con **todas** las etiquetas de hoy (pair_labels HUMAN/CLAUDE: las 3,039
  menos las UNSURE; las 371 que llegaron después de cv2.8 entran como aristas HUMAN_SAME de peso max(fused, 0.95) o
  como vetos, igual que en ``bands._apply_human``) y, con ``--extra <csv>``, etiquetas propuestas aún no importadas;
- «cv2.9» = lo mismo con la configuración de clúster elegida (``--cluster``, defecto cluster-v2).

Uso: py p1_proyeccion.py <W> <salida.json> [--extra labels.csv] [--cluster cluster-v2]
"""
import csv
import json
import sys
import time
from collections import Counter
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
from sim import Data  # noqa: E402

from saturation_engine.services.clustering_v2.config import BANDS_CONFIGS, CLUSTER_CONFIGS, CLUSTER_V1  # noqa: E402

W, OUT = Path(sys.argv[1]), Path(sys.argv[2])
EXTRA = Path(sys.argv[sys.argv.index("--extra") + 1]) if "--extra" in sys.argv else None
CL = sys.argv[sys.argv.index("--cluster") + 1] if "--cluster" in sys.argv else "cluster-v2"
t0 = time.time()
D = Data(W, with_observed=False)
titles = np.load(W / "titulos.npz", allow_pickle=True)["titles"]
win = json.loads((W / "ganadores.json").read_text(encoding="utf-8"))
labs = json.loads((W / "etiquetas.json").read_text(encoding="utf-8"))
base_lab, _ = D.run(dict(CLUSTER_V1), BANDS_CONFIGS["bands-v4pg"])

# --- etiquetas de hoy: la más reciente por par (todas son CLAUDE; HUMAN ganaría) ------------------------------------
cur: dict = {}
for x in labs:  # ordenadas por created_at
    k = (min(x["pid_a"], x["pid_b"]), max(x["pid_a"], x["pid_b"]))
    if x["label"] == "UNSURE":
        continue
    if k in cur and cur[k][1] == "HUMAN" and x["source"] != "HUMAN":
        continue
    cur[k] = (x["label"], x["source"])
n_extra = 0
if EXTRA:
    for r in csv.DictReader(open(EXTRA, encoding="utf-8")):
        if r["label"] in ("SAME", "VARIANT", "DIFFERENT"):
            k = (min(int(r["pid_a"]), int(r["pid_b"])), max(int(r["pid_a"]), int(r["pid_b"])))
            if k not in cur:
                cur[k] = (r["label"], "PROPUESTA")
                n_extra += 1
d = D.d
key_of = {}
pa, pb = D.pids[np.clip(d["na"], 0, None)], D.pids[np.clip(d["nb"], 0, None)]
for i, (a, b) in enumerate(zip(np.minimum(pa, pb).tolist(), np.maximum(pa, pb).tolist())):
    key_of[(a, b)] = i
upd, new_rows = Counter(), []
for (a, b), (lab, src) in cur.items():
    na_, nb_ = D.node([a, b])
    if na_ < 0 or nb_ < 0:
        upd["fuera_del_universo"] += 1
        continue
    i = key_of.get((a, b))
    same = bool(D.supplier[na_] == D.supplier[nb_])
    if i is not None and d["source_s"][i] in ("HUMAN", "CLAUDE"):
        upd["ya_en_cv28"] += 1
        continue
    fz = float(d["fused"][i]) if i is not None and not np.isnan(d["fused"][i]) else 0.0
    if lab == "DIFFERENT":
        row = ("REJECT", "HUMAN_DIFFERENT", 0.0, True)
    elif same:
        row = ("SAME_SUPPLIER", "HUMAN_VARIANT", max(fz, 0.95) * 0.5, False)
    else:
        row = ("ACCEPT", "HUMAN_SAME", max(fz, 0.95), False)
    if i is not None:
        d["band_s"][i], d["reason_s"][i], d["weight"][i], d["veto"][i] = row
        d["source_s"][i] = "CLAUDE"
        upd["actualizadas"] += 1
    else:
        new_rows.append((na_, nb_, same, fz) + row)
        upd["nuevas_filas"] += 1
if new_rows:
    for col, vals in (("na", [r[0] for r in new_rows]), ("nb", [r[1] for r in new_rows])):
        d[col] = np.r_[d[col], np.array(vals, dtype=d[col].dtype)]
    d["same_supplier"] = np.r_[d["same_supplier"], np.array([r[2] for r in new_rows])]
    d["fused"] = np.r_[d["fused"], np.array([r[3] or np.nan for r in new_rows])]
    d["band_s"] = np.r_[d["band_s"], np.array([r[4] for r in new_rows], dtype=object)]
    d["band_initial_s"] = np.r_[d["band_initial_s"], np.array(["GRAY"] * len(new_rows), dtype=object)]
    d["reason_s"] = np.r_[d["reason_s"], np.array([r[5] for r in new_rows], dtype=object)]
    d["weight"] = np.r_[d["weight"], np.array([r[6] for r in new_rows])]
    d["veto"] = np.r_[d["veto"], np.array([r[7] for r in new_rows])]
    d["p_same"] = np.r_[d["p_same"], np.full(len(new_rows), np.nan)]
    d["source_s"] = np.r_[d["source_s"], np.array(["CLAUDE"] * len(new_rows), dtype=object)]
D.label_mask = np.isin(d["source_s"], ["HUMAN", "CLAUDE"])
print(f"[p1] etiquetas de hoy {len(cur):,} (propuestas {n_extra}): {dict(upd)}", flush=True)

v5_lab, v5_diag = D.run(dict(CLUSTER_V1), BANDS_CONFIGS["bands-v5"])
new_lab, new_diag = D.run(dict(CLUSTER_CONFIGS[CL]), BANDS_CONFIGS["bands-v5"])


def summary(lab):
    k = int(lab.max()) + 1
    size = np.bincount(lab, minlength=k)
    key = np.unique(lab * np.int64(10**9) + D.ident)
    nid = np.bincount((key // np.int64(10**9)).astype(np.int64), minlength=k)
    return size, nid, {"clusters": int(k), "singletons": int((size == 1).sum()), "max_size": int(size.max()),
                       "clusters_1_identity": int((nid == 1).sum()), "clusters_le2_identities": int((nid <= 2).sum()),
                       "clusters_ge3_identities": int((nid >= 3).sum())}


res = {"cluster_config": CL, "labels_today": len(cur), "labels_proposed": n_extra, "label_updates": dict(upd)}
out_nid = {}
for name, lab in (("antes_cv28", base_lab), ("cv29_sin_enlace", v5_lab), ("cv29", new_lab)):
    size, nid, s = summary(lab)
    out_nid[name] = (size, nid)
    res[name] = s
res["cv29_diag"] = {k: new_diag.get(k) for k in ("n_attached_accepted", "must_link", "linkage", "seconds")}
res["cv29_sin_enlace_diag"] = {k: v5_diag.get(k) for k in ("n_attached_accepted", "must_link", "seconds")}
# «únicos» (1 identidad) de cv2.8 que dejan de serlo: su listado queda con >= 2 identidades
for name in ("cv29_sin_enlace", "cv29"):
    lab = v5_lab if name == "cv29_sin_enlace" else new_lab
    nid0, nid1 = out_nid["antes_cv28"][1], out_nid[name][1]
    first = np.unique(base_lab, return_index=True)[1]
    was_unique = nid0[base_lab[first]] == 1
    now = nid1[lab[first]]
    res[f"{name}_unicos_que_dejan_de_serlo"] = int((was_unique & (now >= 2)).sum())
    res[f"{name}_le2_que_pasan_a_ge3"] = int(((nid0[base_lab[first]] <= 2) & (now >= 3)).sum())
    # entregables / candidatos de cv2.8
    eff = {}
    for kind in ("is_deliverable", "is_candidate"):
        ws = [w for w in win if w[kind]]
        rn = D.node([w["rep_pid"] for w in ws])
        nl = lab[rn]
        c = Counter(nl.tolist())
        k_old = np.array([w["n_suppliers"] for w in ws])
        k_new = nid1[nl]
        ranks = np.array([w["rank_v2"] or 10**9 for w in ws])
        eff[kind] = {"total": len(ws), "pasan_a_ge3": int(((k_old <= 2) & (k_new >= 3)).sum()),
                     "top100_pasan_a_ge3": int(((k_old <= 2) & (k_new >= 3) & (ranks <= 100)).sum()),
                     "top1000_pasan_a_ge3": int(((k_old <= 2) & (k_new >= 3) & (ranks <= 1000)).sum()),
                     "unicos_que_ganan_competidor": int(((k_old == 1) & (k_new == 2)).sum()),
                     "comparten_grupo_con_otro": int(sum(1 for x in nl.tolist() if c[x] > 1))}
    res[f"{name}_ganadores_cv28"] = eff
CEELIKE = [1935096, 2030744, 2036460, 2092953, 2074881, 2099543]
cn = D.node(CEELIKE)
res["ceelike"] = {name: [int(lab[i]) for i in cn] for name, lab in
                  (("antes_cv28", base_lab), ("cv29_sin_enlace", v5_lab), ("cv29", new_lab))}
res["ceelike_grupos"] = {k: sorted(Counter(v).values(), reverse=True) for k, v in res["ceelike"].items()}
# ejemplos para el dueño: entregables del top-500 de cv2.8 que cv2.9 junta con otro clúster (títulos)
ex = []
size1, nid1 = out_nid["cv29"]
dl = sorted((w for w in win if w["is_deliverable"] and (w["rank_v2"] or 10**9) <= 500), key=lambda w: w["rank_v2"])
for w in dl:
    r = D.node([w["rep_pid"]])[0]
    b0, b1 = base_lab[r], new_lab[r]
    mem0 = np.flatnonzero(base_lab == b0)
    mem1 = np.flatnonzero(new_lab == b1)
    if len(mem1) > len(mem0):
        extra = [m for m in mem1.tolist() if base_lab[m] != b0]
        ex.append({"rank_v2": w["rank_v2"], "cluster_cv28": w["cluster_id"], "rep_pid": w["rep_pid"],
                   "titulo": titles[r][:70], "identidades_antes": w["n_suppliers"],
                   "identidades_despues": int(nid1[b1]), "listados_antes": int(len(mem0)),
                   "listados_despues": int(len(mem1)),
                   "se_une_a": [f"{int(D.pids[m])}: {titles[m][:60]}" for m in extra[:4]]})
    if len(ex) >= 15:
        break
res["ejemplos_top500"] = ex
res["seconds"] = round(time.time() - t0, 1)
OUT.write_text(json.dumps(res, indent=1, ensure_ascii=False), encoding="utf-8")
print(json.dumps({k: v for k, v in res.items() if k not in ("ejemplos_top500", "ceelike")}, indent=1,
                 ensure_ascii=False))
