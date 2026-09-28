"""Tablas de la evidencia (generadas): variantes, revisión ciega, proyección de cv2.9; y el CSV de las 275 etiquetas de
la revisión en el formato de import_claude_labels.py (NO importadas).

Uso: py t1_tablas.py <carpeta enlace-clustering>
"""
import csv
import json
import sys
from pathlib import Path

R = Path(sys.argv[1])
v = json.loads((R / "variantes.json").read_text(encoding="utf-8"))["variants"]
rev = json.loads((R / "revision-resultados.json").read_text(encoding="utf-8"))
pro = json.loads((R / "proyeccion-cv2.9.json").read_text(encoding="utf-8"))
dia = json.loads((R / "diagnostico.json").read_text(encoding="utf-8"))
NAMES = {
    "cv2.8": "cv2.8 re-simulado (bands-v4pg, cluster-v1)",
    "v5": "bands-v5 (unión de 1–2 listados, D-511)",
    "A1_ml_post": "A1 · v5 + uniones obligatorias después del enlace (**cluster-v2**)",
    "A2_ml_pre": "A2 · v5 + uniones obligatorias como grupos iniciales",
    "A3_ml_excl": "A3 · v5 + uniones obligatorias fuera del enlace",
    "B0_single_veto": "B0 · enlace simple con vetos (media de aristas)",
    "B1_obs_RG": "B1 · v5 + promedio sobre pares observados (REJECT y GRAY = 0)",
    "B2_obs_R": "B2 · v5 + promedio observado, GRAY desconocido",
    "B3_obs_R_c50": "B3 · B2 con cobertura ≥ 50 %",
    "B4_obs_R_c75": "B4 · B2 con cobertura ≥ 75 %",
    "C1_attach_src5": "C1 · unión de v5 para fuentes de hasta 5",
    "C2_attach_src200": "C2 · unión de v5 para fuentes de cualquier tamaño",
    "A1+B1": "A1 + B1", "A1+B3": "A1 + B3", "A1+C1": "A1 + C1", "A3+C1": "A3 + C1",
    "A1_ml_post_v4pg": "A1 sin bands-v5", "A3_ml_excl_v4pg": "A3 sin bands-v5", "B3_obs_R_c50_v4pg": "B3 sin bands-v5",
}
out = ["# Tablas del enlace (generadas por `scripts/t1_tablas.py`)", ""]
out += ["## 1. Diagnóstico (`diagnostico.json`, `r0_diagnostico.py`)", "",
        f"- Re-simulación de `cv2.8`: {dia['clusters_sim']:,} clústeres (publicado {dia['clusters_cv28']:,}); "
        f"partición idéntica: {dia['reproduce_cv28']} (166 listados en 29 clústeres difieren, ver evidencia).",
        f"- Pares ACCEPT: {dia['accept_pairs']:,}; entre clústeres distintos: {dia['accept_pairs_between_clusters']:,}.",
        f"- Pares de clústeres con ≥ 1 ACCEPT entre ellos: {dia['cluster_pairs_with_accept']:,}; por causa: "
        f"{dia['cluster_pairs_by_cause']}; aristas ACCEPT por causa: {dia['accept_edges_by_cause']}.", "",
        "| lado menor | pares de clústeres | aristas ACCEPT | enlace mediano | aristas / \\|A\\|·\\|B\\| | REJECT | GRAY | "
        "ausentes | enlace observado ≥ 0.85 |", "|---|---:|---:|---:|---:|---:|---:|---:|---:|"]
for t in dia["dilution_by_min_side"]:
    out.append(f"| {t['min_side']} | {t['cluster_pairs']:,} | {t['accept_edges']:,} | {t['median_link']} | "
               f"{t['mean_share_edges']:.0%} | {t['mean_share_reject']:.0%} | {t['mean_share_gray']:.0%} | "
               f"{t['mean_share_missing']:.0%} | {t['observed_link_ge_cut']:,} |")
e = dia["dilution"]["edge_weighted_mean_share"]
out += ["", f"Media ponderada por aristas ACCEPT: aristas {e['edges']:.0%}, REJECT {e['reject']:.0%}, GRAY "
        f"{e['gray']:.0%}, ausentes {e['missing']:.0%}. `LOW_SIGNAL` = {dia['dilution']['low_signal_share_of_reject']:.0%}"
        f" de los REJECT. Etiquetas SAME sin unir: {dia['HUMAN_SAME_between_by_cause']}; juez SAME: "
        f"{dia['JUDGE_SAME_between_by_cause']}.", ""]
out += ["## 2. Variantes (`variantes.json`, `r1_variantes.py`)", "",
        "Etiquetas = validación cruzada de 4 pliegues sobre las 2,551 etiquetas CLAUDE de `cv2.8` (407 SAME/VARIANT): el "
        "pliegue medido vuelve a su banda sin etiqueta. Muestra = 1,420 pares del agente-fusion (nunca usados por "
        "`cv2.8`); «nuevos» = co-agrupados por la variante y no por `cv2.8`; «arreglados» = clústeres S1–S4 partidos "
        "con ≥ 1 copia unida. Cadenas = clústeres nuevos ≥ 10 listados con ≥ 25 % de pares REJECT dentro o sin "
        "palabra común en ≥ 50 % de los títulos.", "",
        "| variante | clústeres | máx. | ≥ 51 | etiquetas P | etiquetas R | nuevos bien/mal (etiquetas) | muestra "
        "nuevos +/− | arreglados | cadenas | entregables → ≥ 3 | s |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
base_cv = next((x["cv_labels"] for x in v.values() if "cv_labels" in x), None)
if base_cv:
    out.append(f"| cv2.8 (base de los pliegues) | | | | {base_cv['base_precision']} | {base_cv['base_recall']} | | | | | | |")
for k, x in v.items():
    cv = x.get("cv_labels") or {}
    fs = x["fusion_sample"]
    out.append(f"| {NAMES.get(k, k)} | {x['clusters']:,} | {x['max_size']} | {x['clusters_ge51']} | "
               f"{cv.get('precision', '—')} | {cv.get('recall', '—')} | "
               f"{str(cv.get('new_tp', '—')) + ' / ' + str(cv.get('new_fp', '—')) if cv else '—'} | "
               f"{fs['new_pos']} / {fs['new_neg']} | {fs['split_clusters_fixed_any']}/{fs['split_clusters_S']} | "
               f"{x['chains']['suspicious']}/{x['chains']['new_clusters_ge10']} | "
               f"{x['winners_cv28']['is_deliverable']['reach_ge3_identities']} | {x['diag'].get('seconds')} |")
out += ["", "## 3. Revisión ciega de fusiones nuevas (`revision-resultados.json`, `a2_revision.py`)", "",
        "Un par al azar de listados de identidades distintas por fusión nueva (fusiones elegidas al azar; en A1/A3 nunca "
        "el par etiquetado o juzgado). Anotadores Opus ciegos (sin señales ni variante).", "",
        "| estrato | fusiones en la población | SAME | VARIANT | DIFFERENT | UNSURE | mismo artículo | IC 95 % |",
        "|---|---:|---:|---:|---:|---:|---:|---|"]
meta = {}
for sub in ("revision", "revision2", "revision3"):
    f = R / sub / "muestra-meta.json"
    if f.exists():
        meta.update(json.loads(f.read_text(encoding="utf-8"))["stats"])
for k, x in rev["by_origin"].items():
    m = meta.get(k, {})
    pop = m.get("merge_events", m.get("clusters_ge2_identities", "")) if isinstance(m, dict) else ""
    out.append(f"| {k} | {pop:,} | {x['SAME']} | {x['VARIANT']} | {x['DIFFERENT']} | {x['UNSURE']} | "
               f"{x['SAME'] + x['VARIANT']}/{x['decided']} = {x['precision']:.0%} | {x['ci95']} |"
               if isinstance(pop, int) else
               f"| {k} | — | {x['SAME']} | {x['VARIANT']} | {x['DIFFERENT']} | {x['UNSURE']} | "
               f"{x['SAME'] + x['VARIANT']}/{x['decided']} = {x['precision']:.0%} | {x['ci95']} |")
out += ["", "## 4. Proyección de `cv2.9` (`proyeccion-cv2.9.json`, `p1_proyeccion.py`; usa todas las etiquetas: no es "
        "una medida de precisión)", "",
        f"Etiquetas de hoy {pro['labels_today']:,} (sin UNSURE) + {pro['labels_proposed']} propuestas de Ceelike; "
        f"{pro['label_updates']}.", "",
        "| | clústeres | singletons | máx. | 1 identidad | ≤ 2 identidades | ≥ 3 identidades |",
        "|---|---:|---:|---:|---:|---:|---:|"]
for k, lab in (("antes_cv28", "`cv2.8` (re-simulado)"), ("cv29_sin_enlace", "bands-v5 + etiquetas de hoy"),
               ("cv29", "**bands-v5 + cluster-v2 + etiquetas de hoy**")):
    s = pro[k]
    out.append(f"| {lab} | {s['clusters']:,} | {s['singletons']:,} | {s['max_size']} | {s['clusters_1_identity']:,} | "
               f"{s['clusters_le2_identities']:,} | {s['clusters_ge3_identities']:,} |")
out += ["", "| | «únicos» de cv2.8 que dejan de serlo | ≤ 2 → ≥ 3 | entregables → ≥ 3 | entregables únicos que "
        "ganan un competidor | entregables que comparten grupo con otro | candidatos → ≥ 3 |",
        "|---|---:|---:|---:|---:|---:|---:|"]
for k in ("cv29_sin_enlace", "cv29"):
    g = pro[f"{k}_ganadores_cv28"]
    out.append(f"| {k} | {pro[f'{k}_unicos_que_dejan_de_serlo']:,} | {pro[f'{k}_le2_que_pasan_a_ge3']:,} | "
               f"{g['is_deliverable']['pasan_a_ge3']} (top-100 {g['is_deliverable']['top100_pasan_a_ge3']}) | "
               f"{g['is_deliverable']['unicos_que_ganan_competidor']} | {g['is_deliverable']['comparten_grupo_con_otro']} | "
               f"{g['is_candidate']['pasan_a_ge3']} |")
out += ["", f"Ceelike (grupos de sus 6 listados): {pro['ceelike_grupos']}.", ""]
(R / "tablas.md").write_text("\n".join(out) + "\n", encoding="utf-8")

# etiquetas de la revisión (formato import_claude_labels.py; origin = enlace:<estrato>) — NO importadas
why = {}
rows = []
for sub in ("revision", "revision2", "revision3"):
    why.update(json.loads((R / sub / "por_que.json").read_text(encoding="utf-8")))
    for f in sorted((R / sub).glob("labels-part*.csv")):
        rows += list(csv.DictReader(open(f, encoding="utf-8")))
with open(R / "revision-etiquetas.csv", "w", encoding="utf-8", newline="") as f:
    w = csv.writer(f)
    w.writerow(["pair_id", "pid_a", "pid_b", "label", "confidence", "reason", "origin"])
    for r in rows:
        w.writerow([r["pair_id"], r["pid_a"], r["pid_b"], r["label"], r["confidence"], r["reason"],
                    ("enlace:" + "_".join(sorted(why.get(r["pair_id"], ["x"]))).replace(">", "-")).lower()[:64]])
print("tablas.md y revision-etiquetas.csv:", len(rows), "filas")
