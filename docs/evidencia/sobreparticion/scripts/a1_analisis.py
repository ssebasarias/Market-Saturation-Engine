"""Análisis de la muestra: tasa de clústeres partidos por estrato (IC Wilson), estimación estratificada, clústeres que
quedarían si se unieran y mecanismo por el que el build dejó cada copia fuera.

Entrada: muestra.json, candidatos.json (p3) y notas.jsonl (juicio del cribado y del detalle: una línea por clúster,
{"cluster", "j": {"C<i>": "S|V|U|D:a|m|b"}, "n", "flag"}; candidato sin entrada = DIFFERENT). Los índices C<i> son los
de la hoja de cribado (candidatos ordenados por mejor puesto y pid, igual que p4_fotos.py).
Salida: resultados.json y tablas.md en <out>.
Uso: py a1_analisis.py <carpeta> <out>
"""
import json
import math
import sys
from collections import Counter, defaultdict
from pathlib import Path

WORK = Path(sys.argv[1])
OUT = Path(sys.argv[2])
OUT.mkdir(parents=True, exist_ok=True)
data = json.loads((WORK / "muestra.json").read_text(encoding="utf-8"))
recs = {r["cluster_id"]: r for r in data["clusters"]}
pop = data["meta"]["population"]
cands = json.loads((WORK / "candidatos.json").read_text(encoding="utf-8"))
notes = {}
for line in (WORK / "notas.jsonl").read_text(encoding="utf-8").splitlines():
    if line.strip():
        x = json.loads(line)
        notes[x["cluster"]] = x  # la última línea de un clúster manda (correcciones del detalle)

#: etiquetas del detalle ciego (anotadores Opus con todas las fotos): mandan sobre el cribado cuando existen
detail = {}
for f in sorted(WORK.glob("detalle*/labels-part*.csv")):
    import csv

    with open(f, encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            detail[r["pair_id"]] = (r["label"], r["confidence"])
LAB_CODE = {"SAME": "S", "VARIANT": "V", "UNSURE": "U", "DIFFERENT": "D"}
CONF_CODE = {"alta": "a", "media": "m", "baja": "b"}

by_cluster = defaultdict(list)
for x in cands:
    by_cluster[x["cluster_id"]].append(x)
for cid in by_cluster:
    by_cluster[cid].sort(key=lambda x: (x["best_rank"], x["pid_c"]))


def wilson(k, n, z=1.96):
    if n == 0:
        return (float("nan"), float("nan"))
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (max(0.0, c - h), min(1.0, c + h))


def mechanism(x):
    d = x.get("decision") or {}
    if not x.get("cp") and not d:
        return "no_recuperado"
    if not d:
        return "sin_decision"
    band, reason = d.get("band"), d.get("reason")
    if band == "ACCEPT":
        return "ACCEPT_sin_unir"
    if band == "GRAY":
        return "GRAY_pendiente"
    return f"REJECT_{reason}"


pairs = []  # una fila por (clúster, candidato) juzgado
clusters = []
for cid, r in recs.items():
    nt = notes.get(cid)
    cc = by_cluster.get(cid, [])
    judged = nt is not None
    labels = {}
    for i, x in enumerate(cc):
        code = (nt or {}).get("j", {}).get(f"C{i}", "D:a" if judged else None)
        if code is None:
            continue
        lab, conf = code.split(":")
        a_, b_ = sorted((x["pid_q"], x["pid_c"]))
        src = "cribado"
        if f"{a_}-{b_}" in detail:
            dl, dc = detail[f"{a_}-{b_}"]
            lab, conf, src = LAB_CODE[dl], CONF_CODE.get(dc, "m"), "detalle"
        labels[x["pid_c"]] = (lab, conf)
        s = x.get("sims") or {}
        cpr = x.get("cp") or {}
        lr = cpr.get("lane_ranks") or {}
        pairs.append({
            "cluster_id": cid, "stratum": r["stratum"], "idx": i, "pid_q": x["pid_q"], "pid_c": x["pid_c"],
            "cluster_c": x["cluster_c"], "ident_c_in_cluster": x["ident_c_in_cluster"],
            "label": {"S": "SAME", "V": "VARIANT", "U": "UNSURE", "D": "DIFFERENT"}[lab], "conf": conf,
            "label_source": src, "label_cribado": code.split(":")[0],
            "lanes": {k: v["rank"] for k, v in x["lanes"].items()}, "best_rank": x["best_rank"],
            "vis": s.get("vis"), "bge": s.get("bge"), "minilm": s.get("minilm"), "price_ratio": x.get("price_ratio"),
            "in_cp": bool(x.get("cp")), "rank_visual_cp": cpr.get("rank_visual"), "rank_title_cp": cpr.get("rank_title"),
            "lane_ranks_cp": lr, "lanes_cp": cpr.get("lanes"), "mutual_visual": cpr.get("mutual_visual"),
            "phash": cpr.get("phash_min_hamming"), "tce": cpr.get("title_core_equal"), "jac": cpr.get("token_jaccard"),
            "band": (x.get("decision") or {}).get("band"), "reason": (x.get("decision") or {}).get("reason"),
            "band_initial": (x.get("decision") or {}).get("band_initial"),
            "p_same": (x.get("decision") or {}).get("p_same"), "mechanism": mechanism(x),
            "c_n_listings": (x.get("cluster_c_info") or {}).get("n_listings"),
            "c_n_suppliers": (x.get("cluster_c_info") or {}).get("n_suppliers"),
        })
    flag = (nt or {}).get("flag")
    same_cl = {x["cluster_c"] for x in cc if labels.get(x["pid_c"], ("D",))[0] == "S"}
    sv_cl = {x["cluster_c"] for x in cc if labels.get(x["pid_c"], ("D",))[0] in ("S", "V")}
    unsure_cl = {x["cluster_c"] for x in cc if labels.get(x["pid_c"], ("D",))[0] == "U"}
    # identidades nuevas que traerían las copias (las que no están ya en el clúster)
    new_ident_sv = {x["ident_c"] for x in cc if labels.get(x["pid_c"], ("D",))[0] in ("S", "V")
                    and not x["ident_c_in_cluster"]}
    clusters.append({
        "cluster_id": cid, "stratum": r["stratum"], "n_listings": r["n_listings"], "n_suppliers": r["n_suppliers"],
        "judged": judged, "flag": flag, "evaluable": judged and flag is None,
        "has_same": bool(same_cl), "has_sv": bool(sv_cl), "has_unsure_only": bool(unsure_cl) and not sv_cl,
        "m_same": len(same_cl), "m_sv": len(sv_cl), "new_idents_sv": len(new_ident_sv),
        "winner_rank": r.get("winner_rank"), "title": r["canonical_title"],
    })

strata = [s for s in ("S1", "S2", "S3", "S4", "D1", "D2") if any(c["stratum"] == s for c in clusters)]
rows = []
for s in strata:
    cs = [c for c in clusters if c["stratum"] == s and c["evaluable"]]
    n = len(cs)
    k_s = sum(c["has_same"] for c in cs)
    k_sv = sum(c["has_sv"] for c in cs)
    k_u = sum(c["has_sv"] or c["has_unsure_only"] for c in cs)
    inv_s = sum(1 / (1 + c["m_same"]) for c in cs) / n if n else float("nan")
    inv_sv = sum(1 / (1 + c["m_sv"]) for c in cs) / n if n else float("nan")
    rows.append({
        "stratum": s, "population": pop.get(s), "n_sample": sum(1 for c in clusters if c["stratum"] == s),
        "n_evaluable": n, "k_same": k_s, "k_sv": k_sv, "k_sv_or_unsure": k_u,
        "p_same": k_s / n if n else None, "ci_same": wilson(k_s, n), "p_sv": k_sv / n if n else None,
        "ci_sv": wilson(k_sv, n), "p_sv_u": k_u / n if n else None, "ci_sv_u": wilson(k_u, n),
        "mean_inv_same": inv_s, "mean_inv_sv": inv_sv,
        "mean_m_sv": sum(c["m_sv"] for c in cs) / n if n else None,
        "k_new_ident": sum(c["new_idents_sv"] > 0 for c in cs),
    })

# estimación estratificada sobre todos los clústeres PRODUCT (S1..S4)
glob = {}
Sg = [r for r in rows if r["stratum"].startswith("S") and r["n_evaluable"]]
N = sum(r["population"] for r in Sg)
for key, pk in (("same", "p_same"), ("sv", "p_sv"), ("sv_u", "p_sv_u")):
    p = sum(r["population"] * r[pk] for r in Sg) / N
    var = sum((r["population"] / N) ** 2 * r[pk] * (1 - r[pk]) / max(1, r["n_evaluable"] - 1) for r in Sg)
    glob[key] = {"p": p, "ci": (max(0, p - 1.96 * math.sqrt(var)), min(1, p + 1.96 * math.sqrt(var)))}
for key, mk in (("groups_same", "mean_inv_same"), ("groups_sv", "mean_inv_sv")):
    g = sum(r["population"] * r[mk] for r in Sg)
    var = 0.0
    for r in Sg:
        cs = [c for c in clusters if c["stratum"] == r["stratum"] and c["evaluable"]]
        vals = [1 / (1 + (c["m_same"] if key == "groups_same" else c["m_sv"])) for c in cs]
        m = sum(vals) / len(vals)
        s2 = sum((v - m) ** 2 for v in vals) / max(1, len(vals) - 1)
        var += r["population"] ** 2 * s2 / len(vals)
    glob[key] = {"clusters_if_merged": g, "ci": (g - 1.96 * math.sqrt(var), g + 1.96 * math.sqrt(var)), "N": N}

mech = Counter()
mech_cluster = Counter()
for c in clusters:
    if not c["evaluable"] or not c["has_sv"]:
        continue
    ps = [p for p in pairs if p["cluster_id"] == c["cluster_id"] and p["label"] in ("SAME", "VARIANT")]
    for p in ps:
        mech[p["mechanism"]] += 1
    order = ["ACCEPT_sin_unir", "GRAY_pendiente"]
    best = next((m for m in order if any(p["mechanism"] == m for p in ps)), None) or sorted(
        {p["mechanism"] for p in ps})[0]
    mech_cluster[(c["stratum"], best)] += 1

res = {"strata": rows, "global": glob, "mechanism_pairs": dict(mech),
       "mechanism_clusters": {f"{s}|{m}": v for (s, m), v in sorted(mech_cluster.items())},
       "n_pairs_judged": len(pairs), "labels": dict(Counter(p["label"] for p in pairs)),
       "flags": dict(Counter(c["flag"] for c in clusters if c["flag"]))}
(OUT / "resultados.json").write_text(json.dumps(res, indent=1, ensure_ascii=False, default=str), encoding="utf-8")
(OUT / "pares.json").write_text(json.dumps(pairs, ensure_ascii=False, default=str), encoding="utf-8")
(OUT / "clusteres.json").write_text(json.dumps(clusters, ensure_ascii=False, indent=0), encoding="utf-8")


def pc(x):
    return "—" if x is None or (isinstance(x, float) and math.isnan(x)) else f"{100 * x:.0f} %"


lines = ["| estrato | población | muestra | evaluables | con copia SAME | IC 95 % | con copia SAME/VARIANT | IC 95 % |"
         " + solo UNSURE | clústeres de otra copia por clúster (media) | con identidad nueva |",
         "|---|---:|---:|---:|---:|---|---:|---|---:|---:|---:|"]
for r in [r for r in rows if r["n_evaluable"]]:
    lines.append(f"| {r['stratum']} | {r['population']:,} | {r['n_sample']} | {r['n_evaluable']} | {r['k_same']} ({pc(r['p_same'])}) | "
                 f"{pc(r['ci_same'][0])}–{pc(r['ci_same'][1])} | {r['k_sv']} ({pc(r['p_sv'])}) | "
                 f"{pc(r['ci_sv'][0])}–{pc(r['ci_sv'][1])} | {r['k_sv_or_unsure']} ({pc(r['p_sv_u'])}) | "
                 f"{r['mean_m_sv']:.2f} | {r['k_new_ident']} |")
lines.append("")
for k, v in glob.items():
    if "p" in v:
        lines.append(f"- global {k}: {pc(v['p'])} (IC {pc(v['ci'][0])}–{pc(v['ci'][1])})")
    else:
        lines.append(f"- {k}: {v['clusters_if_merged']:,.0f} de {v['N']:,} (IC {v['ci'][0]:,.0f}–{v['ci'][1]:,.0f})")
lines.append("")
lines.append("Mecanismo (pares SAME/VARIANT): " + ", ".join(f"{k} {v}" for k, v in mech.most_common()))
lines.append("Mecanismo por clúster (el más cercano a entrar): " + ", ".join(
    f"{k} {v}" for k, v in sorted(res["mechanism_clusters"].items())))
(OUT / "tablas.md").write_text("\n".join(lines), encoding="utf-8")
print("\n".join(lines))
print(res["labels"], res["flags"])
