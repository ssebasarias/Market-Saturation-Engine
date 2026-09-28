"""Precisión y recobrado de las correcciones de bands-v5 sobre la muestra (por par y por clúster), separando el
conjunto con el que se eligieron los umbrales (S1+S2, cribado de las 08:30–09:15) del conjunto apartado (S3, S4, D1, D2).

Zonas (con las señales de rv2.3 y la decisión de cv2.8 de cada par clúster→vecino):
  top_visual  = GRAY_VISUAL con visual >= 0.93 y rank_visual 1..3 (D-512; pasaría a ACCEPT TOP_VISUAL)
  region      = GRAY_VISUAL con visual >= 0.90, rank_visual 1..5 y p_same >= 0.20 (D-514; SCORER_ACCEPT)
  attach      = ACCEPT de motivo fuerte hacia un clúster mayor, con el clúster de la muestra de 1-2 listados (D-511)
  d462        = REJECT LOW_SIGNAL con puesto <= 3 en algún carril (D-462, a GRAY)
  d461        = vecino de puesto visual <= 3 que rv2.3 no recuperó (D-461)
Etiqueta de un par: la del detalle ciego (anotadores) si existe; si no, la del cribado. Salida: correccion.json/.md
Uso: py a3_correccion.py <carpeta> <out> [--solo-cribado] [--reglas attach,top_visual,region]
"""
import csv
import glob
import json
import math
import sys
from collections import Counter, defaultdict
from pathlib import Path

WORK = Path(sys.argv[1])
OUT = Path(sys.argv[2])
ONLY_SCREEN = "--solo-cribado" in sys.argv
STRONG = {"VISUAL_HIGH", "PHASH", "TITLE_EXACT", "SCORER_ACCEPT", "JUDGE_SAME", "HUMAN_SAME"}
TUNE = {"S1", "S2"}
RULES = set((sys.argv[sys.argv.index("--reglas") + 1] if "--reglas" in sys.argv else "attach").split(","))

pares = json.loads((OUT / "pares.json").read_text(encoding="utf-8"))
clusters = {c["cluster_id"]: c for c in json.loads((OUT / "clusteres.json").read_text(encoding="utf-8"))}
detail = {}
if not ONLY_SCREEN:
    for f in glob.glob(str(WORK / "detalle*" / "labels-part*.csv")):
        with open(f, encoding="utf-8") as fh:
            for r in csv.DictReader(fh):
                detail[r["pair_id"]] = r["label"]


def key(p):
    a, b = sorted((p["pid_q"], p["pid_c"]))
    return f"{a}-{b}"


def lab(p):
    x = detail.get(key(p), p["label"])
    return "P" if x in ("SAME", "VARIANT") else ("U" if x == "UNSURE" else "N")


def zone(p):
    z = set()
    v, rv = p.get("vis") or 0, p.get("rank_visual_cp") or 0
    if p.get("band") == "GRAY" and p.get("reason") == "GRAY_VISUAL" and v >= 0.93 and 1 <= rv <= 3:
        z.add("top_visual")
    if (p.get("band") == "GRAY" and p.get("reason") == "GRAY_VISUAL" and v >= 0.90 and 1 <= rv <= 5
            and (p.get("p_same") or 0) >= 0.20):
        z.add("region")
    c = clusters[p["cluster_id"]]
    if (p.get("band") == "ACCEPT" and p.get("reason") in STRONG and c["n_listings"] <= 2
            and (p.get("c_n_listings") or 0) > c["n_listings"]):
        z.add("attach")
    rt = min([x for x in (p.get("rank_visual_cp"), p.get("rank_title_cp")) if x] or [99])
    if p.get("reason") == "LOW_SIGNAL" and rt <= 3:
        z.add("d462")
    if p.get("mechanism") == "no_recuperado" and p["lanes"].get("foto", 99) <= 3:
        z.add("d461")
    return z


def wilson(k, n, zc=1.96):
    if n == 0:
        return (None, None)
    p = k / n
    d = 1 + zc * zc / n
    c = (p + zc * zc / (2 * n)) / d
    h = zc * math.sqrt(p * (1 - p) / n + zc * zc / (4 * n * n)) / d
    return (round(max(0, c - h), 3), round(min(1, c + h), 3))


res = {"detail_labels": len(detail)}
for part, sel in (("ajuste", lambda s: s in TUNE), ("apartado", lambda s: s not in TUNE), ("todo", lambda s: True)):
    pz = defaultdict(Counter)
    for p in pares:
        if not sel(p["stratum"]):
            continue
        for z in zone(p):
            pz[z][lab(p)] += 1
        if zone(p) & RULES:
            pz["bands-v5"][lab(p)] += 1
    prec = {z: {**dict(c), "precision": round(c["P"] / (c["P"] + c["N"]), 3) if c["P"] + c["N"] else None,
                "ci": wilson(c["P"], c["P"] + c["N"])} for z, c in pz.items()}
    # por clúster: ¿la corrección une el clúster con una copia (acierto) o con otro producto (error)?
    by = defaultdict(list)
    for p in pares:
        if sel(p["stratum"]):
            by[p["cluster_id"]].append(p)
    split = fixed = wrong = acts = 0
    for cid, ps in by.items():
        c = clusters[cid]
        if not c["evaluable"]:
            continue
        has_copy = any(lab(p) == "P" for p in ps)
        split += has_copy
        rule = [p for p in ps if zone(p) & RULES]
        if not rule:
            continue
        acts += 1
        # destino elegido: más aristas de la zona hacia el mismo clúster, luego la foto más parecida
        per_target = defaultdict(list)
        for p in rule:
            per_target[p["cluster_c"]].append(p)
        tgt = max(per_target.values(), key=lambda xs: (len(xs), xs[0].get("c_n_listings") or 0,
                                                       max(x.get("vis") or 0 for x in xs)))
        labs = [lab(p) for p in tgt]
        if "P" in labs:
            fixed += 1
        elif "N" in labs:
            wrong += 1
    res[part] = {"pares": prec, "clusteres": {"evaluables_con_copia": split, "la_regla_actua": acts,
                                              "unidos_con_su_copia": fixed, "unidos_con_otro_producto": wrong,
                                              "recobrado": round(fixed / split, 3) if split else None,
                                              "recobrado_ci": wilson(fixed, split),
                                              "precision_cluster": round(fixed / (fixed + wrong), 3)
                                              if fixed + wrong else None}}
(OUT / "correccion.json").write_text(json.dumps(res, indent=1, ensure_ascii=False), encoding="utf-8")
print(json.dumps(res, indent=1, ensure_ascii=False))
