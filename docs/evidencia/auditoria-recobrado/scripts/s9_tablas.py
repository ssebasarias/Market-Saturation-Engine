"""Paso 9: tablas en Markdown para la evidencia (generadas por script) y muestra-resultados.csv."""
import csv
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

WORK, OUT = Path(sys.argv[1]), Path(sys.argv[2])
res = json.loads((OUT / "resultados.json").read_text(encoding="utf-8"))
sen = json.loads((OUT / "senales.json").read_text(encoding="utf-8"))
cands = json.loads((WORK / "candidatos.json").read_text(encoding="utf-8"))
notes = {f["rank"]: f for f in json.loads((WORK / "notas_cribado.json").read_text(encoding="utf-8"))}
recs = json.loads((WORK / "muestra.json").read_text(encoding="utf-8"))
POS = {"SAME", "VARIANT"}
pct = lambda x: "—" if x is None else f"{100 * x:.0f} %"  # noqa: E731
ci = lambda w: f"{pct(w[0])} [{pct(w[1])}–{pct(w[2])}]"  # noqa: E731
L = []
L.append("### Tabla 1 · Ganadores con al menos una copia SAME/VARIANT de otra identidad `sg-v1` no emparejada\n")
L.append("| estrato | n | con copia (todo el catálogo) | IC 95 % Wilson | con copia cargada antes del corte T | IC 95 % | "
         "+ los que solo tienen UNSURE (cota alta) | con ≥ 2 identidades extra (k real ≥ 3) | identidades extra por ganador (media) | por ganador con copia |")
L.append("|---|---:|---:|---|---:|---|---|---:|---:|---:|")
for st, s in res["strata"].items():
    L.append(f"| {st} | {s['n']} | {s['k_all']} | {ci(s['wilson_all'])} | {s['k_pre']} | {ci(s['wilson_pre'])} | "
             f"{s['k_all'] + s['k_unsure_only']} → {ci(s['wilson_upper_if_unsure_pos'])} | "
             f"{s['k_ge2_extra_all']} ({ci(s['wilson_ge2_extra_all'])}) | {s['extra_ident_mean_all']:.2f} | "
             f"{'—' if s['extra_ident_mean_among_hit'] is None else f'{s['extra_ident_mean_among_hit']:.2f}'} |")
wa, wp = res["weighted_k_all"], res["weighted_k_pre"]
L.append("")
L.append(f"Estimación estratificada para los 22,710 entregables (pesos 20 / 1,980 / 20,710): con copia "
         f"**{pct(wa['p'])}** (IC 95 % normal {pct(wa['ci95'][0])}–{pct(wa['ci95'][1])}); solo copias cargadas antes "
         f"del corte {pct(wp['p'])} ({pct(wp['ci95'][0])}–{pct(wp['ci95'][1])}).\n")

L.append("### Tabla 2 · Pares SAME/VARIANT hallados (sin etiqueta previa, ninguno en el mismo clúster)\n")
L.append("| rank_v2 | ganador | copia | identidad copia | etiqueta | cos visual (centroide) | puesto de la copia en el kNN visual del ganador | puesto del ganador en el de la copia | bge | en `candidate_pairs` rv2.2 | banda `cv2.7` (motivo, p_same) | causa |")
L.append("|---:|---:|---:|---:|---|---:|---:|---:|---:|---|---|---|")
for r in sen:
    if r["label"] not in POS or r["labels_prev"] != "0":
        continue
    band = "—" if not r["band"] else f"{r['band']} ({r['band_reason']}, {float(r['p_same']):.3f})"
    L.append(f"| {r['rank_v2']} | {r['pid_w']} | {r['pid_c']} | {r['ident_c']} | {r['label']} {r['confidence']} | "
             f"{r['vis'] or '—'} | {r['rank_c_in_w'] or '—'} | {r['rank_w_in_c'] or '—'} | {r['bge'] or '—'} | "
             f"{'sí (' + r['cp_lanes'] + ')' if r['in_candidate_pairs'] == 'True' else 'no'} | {band} | {r['cause']} |")
L.append("")
pos = [r for r in sen if r["label"] in POS and r["labels_prev"] == "0"]
L.append("### Tabla 3 · Causas por par y por ganador\n")
L.append("| causa | pares | ganadores (causa de su copia «más cercana a entrar») |")
L.append("|---|---:|---:|")
order = ["banda_GRAY", "banda_REJECT", "no_recuperado", "post_corte"]
per_w = defaultdict(set)
for r in pos:
    per_w[r["rank_v2"]].add(r["cause"])
wcause = Counter(next(c for c in order if c in cs) for cs in per_w.values())
for c in order:
    L.append(f"| {c} | {sum(1 for r in pos if r['cause'] == c)} | {wcause.get(c, 0)} |")
L.append(f"| total | {len(pos)} | {len(per_w)} |")
L.append("")
L.append("### Tabla 4 · Cuántas copias caen en los primeros puestos de cada carril (60 ganadores, 1,359 candidatos)\n")
lab = {(int(r["rank_v2"]), int(r["pid_c"])): r["label"] for r in sen}
lab_of = lambda x: lab.get((x["rank_v2"], x["pid_c"]), "DIFFERENT (cribado)")  # noqa: E731
L.append("| selección | candidatos | SAME/VARIANT | tasa | ganadores con copia | de ellos con copia anterior al corte |")
L.append("|---|---:|---:|---:|---:|---:|")
sels = [("foto, puesto 1", lambda x: "foto" in x["lanes"] and x["lanes"]["foto"]["rank"] <= 1),
        ("foto, puestos 1–3", lambda x: "foto" in x["lanes"] and x["lanes"]["foto"]["rank"] <= 3),
        ("foto, puestos 1–10", lambda x: "foto" in x["lanes"] and x["lanes"]["foto"]["rank"] <= 10),
        ("foto, puestos 1–15", lambda x: "foto" in x["lanes"] and x["lanes"]["foto"]["rank"] <= 15),
        ("foto con coseno ≥ 0.78 (umbral de rv2)", lambda x: "foto" in x["lanes"] and (x["sims"]["vis"] or 0) >= 0.78),
        ("título bge, puestos 1–5", lambda x: "titulo" in x["lanes"] and x["lanes"]["titulo"]["rank"] <= 5),
        ("foto 1–10 ∪ título 1–5", lambda x: ("foto" in x["lanes"] and x["lanes"]["foto"]["rank"] <= 10)
         or ("titulo" in x["lanes"] and x["lanes"]["titulo"]["rank"] <= 5)),
        ("foto 1–3 ∪ título 1–3", lambda x: ("foto" in x["lanes"] and x["lanes"]["foto"]["rank"] <= 3)
         or ("titulo" in x["lanes"] and x["lanes"]["titulo"]["rank"] <= 3)),
        ("todos los carriles (incl. palabras clave y búsqueda manual)", lambda x: True)]
for name, f in sels:
    s = [x for x in cands if f(x)]
    p = [x for x in s if lab_of(x) in POS]
    L.append(f"| {name} | {len(s)} | {len(p)} | {100 * len(p) / max(1, len(s)):.1f} % | {len({x['rank_v2'] for x in p})} | "
             f"{len({x['rank_v2'] for x in p if x['c'].get('before_cut')})} |")
L.append("")
import statistics as stt  # noqa: E402
pv = [float(r["vis"]) for r in pos if r["vis"]]
dv = [x["sims"]["vis"] for x in cands if "foto" in x["lanes"] and lab_of(x) not in POS | {"UNSURE"} and x["sims"]["vis"]]
L.append(f"Coseno visual de centroides: copias SAME/VARIANT mediana {stt.median(pv):.3f} (mín {min(pv):.3f}, máx "
         f"{max(pv):.3f}, {sum(v >= 0.78 for v in pv)}/{len(pv)} ≥ 0.78); vecinos del carril de foto descartados o "
         f"DIFFERENT mediana {stt.median(dv):.3f} ({100 * sum(v >= 0.78 for v in dv) / len(dv):.0f} % ≥ 0.78).\n")
(OUT / "tablas.md").write_text("\n".join(L), encoding="utf-8")

# muestra-resultados.csv
byw = defaultdict(list)
for r in sen:
    byw[int(r["rank_v2"])].append(r)
ncand = Counter(x["rank_v2"] for x in cands)
wres = {w["rank_v2"]: w for w in res["winners"]}
with open(OUT / "muestra-resultados.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow(["estrato", "rank_v2", "cluster_id", "titulo_canonico", "listados", "candidatos_cribados",
                "pares_en_detalle", "same", "variant", "unsure", "different", "identidades_extra",
                "identidades_extra_antes_del_corte", "nota_cribado"])
    for rec in recs:
        rr = byw.get(rec["rank_v2"], [])
        c = Counter(r["label"] for r in rr if r["labels_prev"] == "0")
        wr = wres[rec["rank_v2"]]
        n = notes.get(rec["rank_v2"], {})
        w.writerow([rec["stratum"], rec["rank_v2"], rec["cluster_id"], rec["canonical_title"], len(rec["members"]),
                    ncand[rec["rank_v2"]], len(rr), c["SAME"], c["VARIANT"], c["UNSURE"], c["DIFFERENT"],
                    wr["extra_ident_all"], wr["extra_ident_pre"],
                    (n.get("nota", "") + " | manual: " + n.get("nota_manual", "")).strip()])
print("\n".join(L))
