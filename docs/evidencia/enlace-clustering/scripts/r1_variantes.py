"""Paso 2: variantes del enlace sobre las decisiones de cv2.8 (re-simulación con el código del build; nada se escribe).

Por variante:
  * estructura: clústeres, singletons, tamaño máximo, clústeres grandes, identidades;
  * cambio frente a la re-simulación de cv2.8 (clústeres absorbidos, partidos);
  * muestra del agente-fusion (``sobreparticion/pares.csv``: 1,420 pares clúster→vecino con etiqueta final, nunca usados
    por cv2.8): precisión de los pares que la variante co-agrupa y cv2.8 no, recobrado de los positivos y clústeres
    partidos arreglados;
  * etiquetas de cv2.8 (2,551 CLAUDE) en validación cruzada de 4 pliegues: el pliegue medido se revierte a la banda sin
    etiqueta (sin su veto ni su unión obligatoria) y se mide con él (``--folds``);
  * cadenas sospechosas (clústeres nuevos >= 10 listados con muchos pares REJECT dentro o títulos sin palabra común);
  * Ceelike (H-536) y los entregables 633471 / 691576 de cv2.7;
  * entregables y candidatos de winners_v2 de cv2.8 que pasarían a >= 3 identidades o se fundirían con otro.

Uso: py r1_variantes.py <W> <salida.json> [--only nombre,nombre] [--folds]
"""
import csv
import hashlib
import json
import re
import sys
import time
from collections import Counter
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
from sim import BANDS, Data  # noqa: E402

from saturation_engine.services.clustering_v2.config import BANDS_CONFIGS, CLUSTER_V1  # noqa: E402

V5 = BANDS_CONFIGS["bands-v5"]


def B(bands):
    """Nombre de una configuración de bandas o el dict mismo."""
    return BANDS_CONFIGS[bands] if isinstance(bands, str) else bands

W, OUT = Path(sys.argv[1]), Path(sys.argv[2])
ONLY = sys.argv[sys.argv.index("--only") + 1].split(",") if "--only" in sys.argv else None
FOLDS = "--folds" in sys.argv
K = 4
EV = Path(__file__).resolve().parents[2]
ML = {"mode": "post", "reasons": ["HUMAN_SAME", "HUMAN_VARIANT", "JUDGE_SAME"]}
OBS_R = {"denominator": "observed", "observed_bands": ["REJECT"]}
OBS_RG = {"denominator": "observed", "observed_bands": ["REJECT", "GRAY"]}


def C(**kw):
    return {**CLUSTER_V1, **kw}


VARIANTS = {
    "cv2.8": (C(), "bands-v4pg"),
    "v5": (C(), "bands-v5"),
    "A1_ml_post": (C(must_link=ML), "bands-v5"),
    "A2_ml_pre": (C(must_link={**ML, "mode": "pre"}), "bands-v5"),
    "B1_obs_RG": (C(linkage=OBS_RG), "bands-v5"),
    "B2_obs_R": (C(linkage=OBS_R), "bands-v5"),
    "B3_obs_R_c50": (C(linkage={**OBS_R, "min_coverage": 0.5}), "bands-v5"),
    "B4_obs_R_c75": (C(linkage={**OBS_R, "min_coverage": 0.75}), "bands-v5"),
    "A1+B1": (C(must_link=ML, linkage=OBS_RG), "bands-v5"),
    "A1+B3": (C(must_link=ML, linkage={**OBS_R, "min_coverage": 0.5}), "bands-v5"),
    "A1_ml_post_v4pg": (C(must_link=ML), "bands-v4pg"),
    "B3_obs_R_c50_v4pg": (C(linkage={**OBS_R, "min_coverage": 0.5}), "bands-v4pg"),
    # «enlace completo solo sobre vetos»: ningún par observado cuenta como 0 (media de las aristas; solo vetos y tope)
    "B0_single_veto": (C(linkage={"denominator": "observed", "observed_bands": []}), "bands-v5"),
    # unión de bands-v5 extendida a clústeres fuente mayores (misma regla: >= la mitad de sus listados con ACCEPT
    # fuerte hacia el destino, que es mayor; sin cadenas)
    "C1_attach_src5": (C(), {**V5, "attach_accepted": {**V5["attach_accepted"], "max_source_size": 5}}),
    "C2_attach_src200": (C(), {**V5, "attach_accepted": {**V5["attach_accepted"], "max_source_size": 200}}),
    "A1+C1": (C(must_link=ML), {**V5, "attach_accepted": {**V5["attach_accepted"], "max_source_size": 5}}),
    # uniones obligatorias fuera del enlace: la arista etiquetada (0.95) no se fusiona primero ni arranca un listado de
    # su clúster; después se unen los dos clústeres que construyeron las demás aristas
    "A3_ml_excl": (C(must_link={**ML, "exclude_from_linkage": True}), "bands-v5"),
    "A3_ml_excl_v4pg": (C(must_link={**ML, "exclude_from_linkage": True}), "bands-v4pg"),
    "A3+C1": (C(must_link={**ML, "exclude_from_linkage": True}),
              {**V5, "attach_accepted": {**V5["attach_accepted"], "max_source_size": 5}}),
}
if ONLY:
    VARIANTS = {k: v for k, v in VARIANTS.items() if k in ONLY or k == "cv2.8"}

t0 = time.time()
D = Data(W)
titles = np.load(W / "titulos.npz", allow_pickle=True)["titles"]
win = json.loads((W / "ganadores.json").read_text(encoding="utf-8"))
n = len(D.pids)

# --- muestra del agente-fusion ---------------------------------------------------------------------------------------
fus = list(csv.DictReader(open(EV / "sobreparticion" / "pares.csv", encoding="utf-8")))
fq = D.node([int(r["pid_q"]) for r in fus])
fc = D.node([int(r["pid_c"]) for r in fus])
flab = np.array([r["label"] for r in fus], dtype=object)
fsrc = np.array([r["label_source"] for r in fus], dtype=object)
fstr = np.array([r["stratum"] for r in fus], dtype=object)
fcl = np.array([f"{r['stratum']}:{r['cluster_id']}" for r in fus], dtype=object)
fok = (fq >= 0) & (fc >= 0)
fpos = np.isin(flab, ["SAME", "VARIANT"])
fneg = flab == "DIFFERENT"

# --- etiquetas de cv2.8 y pliegues -----------------------------------------------------------------------------------
lab_rows = np.flatnonzero(D.label_mask)
lpos = D.d["reason_s"][lab_rows] == "HUMAN_SAME"
fold = np.array([int(hashlib.md5(f"{min(a, b)}-{max(a, b)}".encode()).hexdigest(), 16) % K
                 for a, b in zip(D.pids[D.d["na"][lab_rows]].tolist(), D.pids[D.d["nb"][lab_rows]].tolist())])

CEELIKE = [1935096, 2030744, 2036460, 2092953, 2074881, 2099543]
NAMED = {"633471": [651725, 1012777], "691576": [1925240]}
STOP = {"para", "con", "de", "del", "los", "las", "por", "una", "uno", "the", "and", "set", "kit", "pack", "unidad",
        "unidades", "color", "colores", "nuevo", "nueva", "original", "calidad", "premium", "producto", "mujer",
        "hombre", "negro", "blanco", "grande", "mini", "tipo", "x"}
TOK = re.compile(r"[a-záéíóúñü]{4,}")


def tokens(s):
    return {t for t in TOK.findall((s or "").lower()) if t not in STOP}


def per_cluster_idents(lab):
    key = np.unique(lab * np.int64(10**9) + D.ident)
    return np.bincount((key // np.int64(10**9)).astype(np.int64), minlength=int(lab.max()) + 1)


def measure(lab, base):
    k = int(lab.max()) + 1
    size = np.bincount(lab, minlength=k)
    nid = per_cluster_idents(lab)
    out = {"clusters": int(k), "singletons": int((size == 1).sum()), "max_size": int(size.max()),
           "clusters_ge21": int((size >= 21).sum()), "clusters_ge51": int((size >= 51).sum()),
           "clusters_ge101": int((size >= 101).sum()), "clusters_1_identity": int((nid == 1).sum()),
           "clusters_le2_identities": int((nid <= 2).sum())}
    # frente a la base: clústeres de la base que la variante junta con otros / parte
    pairs = np.unique(np.c_[lab, base], axis=0)
    per_new = np.bincount(pairs[:, 0], minlength=k)
    per_base = np.bincount(pairs[:, 1], minlength=int(base.max()) + 1)
    out["new_clusters_joining_base_clusters"] = int((per_new > 1).sum())
    out["base_clusters_absorbed"] = int(per_new[per_new > 1].sum() - (per_new > 1).sum())
    out["base_clusters_split"] = int((per_base > 1).sum())
    # muestra del agente-fusion
    co = np.zeros(len(fus), dtype=bool)
    co[fok] = lab[fq[fok]] == lab[fc[fok]]
    bco = np.zeros(len(fus), dtype=bool)
    bco[fok] = base[fq[fok]] == base[fc[fok]]
    new = co & ~bco
    out["fusion_sample"] = {
        "pos_pairs": int(fpos.sum()), "pos_coclustered": int((co & fpos).sum()),
        "neg_coclustered": int((co & fneg).sum()),
        "new_pos": int((new & fpos).sum()), "new_neg": int((new & fneg).sum()),
        "new_unsure": int((new & (flab == "UNSURE")).sum()),
        "new_pos_detail": int((new & fpos & (fsrc == "detalle")).sum()),
        "new_neg_detail": int((new & fneg & (fsrc == "detalle")).sum()),
        "lost_pos": int((~co & bco & fpos).sum()), "lost_neg": int((~co & bco & fneg).sum()),
    }
    split = sorted({c for c, p, s in zip(fcl.tolist(), fpos.tolist(), fstr.tolist()) if p and s.startswith("S")})
    fixed_any = {c for c, p, x, b in zip(fcl.tolist(), fpos.tolist(), co.tolist(), bco.tolist())
                 if p and x and not b and c.startswith("S")}
    still = {c for c, p, x in zip(fcl.tolist(), fpos.tolist(), co.tolist()) if p and not x and c.startswith("S")}
    out["fusion_sample"]["split_clusters_S"] = len(split)
    out["fusion_sample"]["split_clusters_fixed_any"] = len(fixed_any)
    out["fusion_sample"]["split_clusters_fully_fixed"] = len(set(split) - still)
    # Ceelike y entregables con nombre
    out["ceelike"] = {p: int(lab[D.node([p])[0]]) for p in CEELIKE}
    out["ceelike_groups"] = sorted(Counter(out["ceelike"].values()).values(), reverse=True)
    named = {}
    for cid, pids in NAMED.items():
        nodes = D.node(pids)
        copies = [int(r["pid_c"]) for r in fus if int(r["pid_q"]) in pids and r["label"] in ("SAME", "VARIANT")]
        cn = D.node(copies)
        named[cid] = {"copies": copies, "copies_joined": int(np.isin(lab[cn], lab[nodes]).sum()),
                      "cluster_size": int(size[lab[nodes[0]]]), "identities": int(nid[lab[nodes[0]]])}
    out["named"] = named
    # cadenas: clústeres >= 10 que no existían en la base
    o = D.obs
    oa, ob = lab[o["na"]], lab[o["nb"]]
    intra = oa == ob
    rej = np.bincount(oa[intra & (BANDS[o["band"]] == "REJECT")], minlength=k)
    gray = np.bincount(oa[intra & (BANDS[o["band"]] == "GRAY")], minlength=k)
    d = D.d
    da, db = lab[d["na"]], lab[d["nb"]]
    dint = (da == db) & (d["na"] >= 0)
    acc = np.bincount(da[dint & (d["band_s"] == "ACCEPT")], minlength=k)
    vet = np.bincount(da[dint & d["veto"]], minlength=k)
    new_big = np.flatnonzero((size >= 10) & (per_new > 1))
    order = np.argsort(lab, kind="stable")
    bounds = np.searchsorted(lab[order], np.arange(k + 1))
    rows = []
    for c in new_big.tolist():
        mem = order[bounds[c]:bounds[c + 1]]
        tk = Counter(t for m in mem.tolist() for t in tokens(titles[m]))
        top, topn = tk.most_common(1)[0] if tk else ("", 0)
        dec = acc[c] + rej[c] + gray[c]
        rows.append({"cluster": c, "size": int(size[c]), "identities": int(nid[c]), "base_clusters": int(per_new[c]),
                     "accept": int(acc[c]), "reject": int(rej[c]), "gray": int(gray[c]), "veto": int(vet[c]),
                     "reject_share": round(float(rej[c] / max(1, dec)), 3), "top_token": top,
                     "top_token_share": round(topn / len(mem), 3),
                     "titles": [titles[m][:60] for m in mem[:6].tolist()]})
    sus = [r for r in rows if r["reject_share"] >= 0.25 or r["top_token_share"] < 0.5]
    out["chains"] = {"new_clusters_ge10": len(rows), "suspicious": len(sus),
                     "suspicious_reject_ge_0.25": sum(1 for r in rows if r["reject_share"] >= 0.25),
                     "suspicious_title_lt_0.5": sum(1 for r in rows if r["top_token_share"] < 0.5),
                     "worst": sorted(sus, key=lambda r: (-r["size"]))[:8]}
    # entregables y candidatos de cv2.8 (por su listado representativo)
    eff = {}
    for kind in ("is_deliverable", "is_candidate"):
        ws = [w for w in win if w[kind]]
        rn = D.node([w["rep_pid"] for w in ws])
        okw = rn >= 0
        nl = lab[rn[okw]]
        k_new = nid[nl]
        k_old = np.array([w["n_suppliers"] for w, o_ in zip(ws, okw) if o_])
        cnt = Counter(nl.tolist())
        eff[kind] = {"total": len(ws), "mapped": int(okw.sum()),
                     "reach_ge3_identities": int(((k_old <= 2) & (k_new >= 3)).sum()),
                     "share_cluster_with_another": int(sum(1 for x in nl.tolist() if cnt[x] > 1)),
                     "top100_reach_ge3": int(sum(1 for w, kn, ko in zip([w for w, o_ in zip(ws, okw) if o_],
                                                                          k_new.tolist(), k_old.tolist())
                                                 if (w["rank_v2"] or 10**9) <= 100 and ko <= 2 and kn >= 3))}
    out["winners_cv28"] = eff
    return out


BASE_FOLD: dict = {}


def fold_eval(cfg, bands, base_cfg=(C(), "bands-v4pg")):
    """Validación cruzada sobre las 2,551 etiquetas de cv2.8: TP/FP/FN del pliegue revertido (y lo nuevo frente a la
    base con el mismo pliegue revertido)."""
    tot = Counter()
    for f in range(K):
        rev = np.zeros(len(D.d["na"]), dtype=bool)
        rev[lab_rows[fold == f]] = True
        lab, _ = D.run(cfg, B(bands), revert=rev)
        if f not in BASE_FOLD:
            BASE_FOLD[f], _ = D.run(base_cfg[0], B(base_cfg[1]), revert=rev)
        bl = BASE_FOLD[f]
        r = lab_rows[fold == f]
        pos = lpos[fold == f]
        a, b = D.d["na"][r], D.d["nb"][r]
        ok = (a >= 0) & (b >= 0)
        co = ok & (lab[a] == lab[b])
        bco = ok & (bl[a] == bl[b])
        tot["tp"] += int((co & pos).sum())
        tot["fp"] += int((co & ~pos).sum())
        tot["fn"] += int((~co & pos & ok).sum())
        tot["new_tp"] += int((co & ~bco & pos).sum())
        tot["new_fp"] += int((co & ~bco & ~pos).sum())
        tot["base_tp"] += int((bco & pos).sum())
        tot["base_fp"] += int((bco & ~pos).sum())
    t = dict(tot)
    t["precision"] = round(t["tp"] / max(1, t["tp"] + t["fp"]), 4)
    t["recall"] = round(t["tp"] / max(1, t["tp"] + t["fn"]), 4)
    t["base_precision"] = round(t["base_tp"] / max(1, t["base_tp"] + t["base_fp"]), 4)
    t["base_recall"] = round(t["base_tp"] / max(1, t["tp"] + t["fn"]), 4)
    return t


res = {"variants": {}, "labels_cv28": {"pairs": int(len(lab_rows)), "positive": int(lpos.sum()),
                                       "folds": dict(Counter(fold.tolist()))}}
base_lab = None
for name, (cfg, bands) in VARIANTS.items():
    t1 = time.time()
    lab, diag = D.run(cfg, B(bands))
    if base_lab is None:
        base_lab = lab
    m = measure(lab, base_lab)
    m["config"] = {"cluster": {k: v for k, v in cfg.items() if k in ("must_link", "linkage")},
                   "bands": bands if isinstance(bands, str) else {"version": bands["version"],
                                                                  "attach_accepted": bands.get("attach_accepted")}}
    m["diag"] = {k: diag.get(k) for k in ("n_merges", "n_veto_blocked", "tightened", "n_attached_accepted",
                                          "must_link", "linkage", "seconds")}
    if FOLDS and name != "cv2.8":
        m["cv_labels"] = fold_eval(cfg, bands)
    m["seconds_total"] = round(time.time() - t1, 1)
    res["variants"][name] = m
    fs = m["fusion_sample"]
    print(f"[{name}] {m['clusters']:,} clústeres, máx {m['max_size']}, ≥51: {m['clusters_ge51']}; fusión nuevos "
          f"{fs['new_pos']}+/{fs['new_neg']}-; arreglados {fs['split_clusters_fixed_any']}/{fs['split_clusters_S']}; "
          f"cadenas {m['chains']['suspicious']}/{m['chains']['new_clusters_ge10']}; entregables ≥3 "
          f"{m['winners_cv28']['is_deliverable']['reach_ge3_identities']}; "
          + (f"CV P {m['cv_labels']['precision']} R {m['cv_labels']['recall']}; " if "cv_labels" in m else "")
          + f"{m['seconds_total']} s", flush=True)
    OUT.write_text(json.dumps(res, indent=1, ensure_ascii=False, default=int), encoding="utf-8")
res["seconds"] = round(time.time() - t0, 1)
OUT.write_text(json.dumps(res, indent=1, ensure_ascii=False, default=int), encoding="utf-8")
