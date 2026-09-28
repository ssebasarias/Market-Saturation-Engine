"""Copia a docs/evidencia/sobreparticion/ los datos de la medición que se versionan (compactos): muestra, pares
juzgados en CSV plano, notas del cribado, resultados, corrección, acuerdo, efecto de la unión y el CSV de etiquetas.
Uso: py a5_exportar.py <carpeta de trabajo> <carpeta de evidencia>
"""
import csv
import json
import shutil
import sys
from pathlib import Path

WORK = Path(sys.argv[1])
DEST = Path(sys.argv[2])
DEST.mkdir(parents=True, exist_ok=True)
out = WORK / "out"

m = json.loads((WORK / "muestra.json").read_text(encoding="utf-8"))
with open(DEST / "muestra.csv", "w", newline="", encoding="utf-8") as fh:
    w = csv.writer(fh)
    w.writerow(["estrato", "cluster_id", "rank_v2_cv27", "titulo_canonico", "n_listados", "n_identidades",
                "listados_consultados", "identidades"])
    for r in m["clusters"]:
        w.writerow([r["stratum"], r["cluster_id"], r.get("winner_rank") or "", r["canonical_title"], r["n_listings"],
                    r["n_suppliers"], ";".join(map(str, r["query_members"])), ";".join(map(str, r["identities"]))])
(DEST / "muestra-meta.json").write_text(json.dumps(m["meta"], indent=1), encoding="utf-8")

pares = json.loads((out / "pares.json").read_text(encoding="utf-8"))
cols = ["stratum", "cluster_id", "pid_q", "pid_c", "cluster_c", "c_n_listings", "ident_c_in_cluster", "label",
        "conf", "label_source", "label_cribado", "best_rank", "vis", "bge", "minilm", "price_ratio", "in_cp",
        "rank_visual_cp", "rank_title_cp", "band", "band_initial", "reason", "p_same", "mechanism"]
with open(DEST / "pares.csv", "w", newline="", encoding="utf-8") as fh:
    w = csv.writer(fh)
    w.writerow(cols + ["lanes"])
    for p in pares:
        row = []
        for c in cols:
            v = p.get(c)
            row.append(round(v, 4) if isinstance(v, float) else ("" if v is None else v))
        w.writerow(row + [";".join(f"{k}{v}" for k, v in (p.get("lanes") or {}).items())])

for name in ("resultados.json", "correccion.json", "acuerdo.json", "efecto_attach_src2.json",
             "efecto_attach_src1.json", "tablas.md", "clusteres.json"):
    if (out / name).exists():
        shutil.copy(out / name, DEST / name)
shutil.copy(WORK / "notas.jsonl", DEST / "notas-cribado.jsonl")
for d in sorted(WORK.glob("detalle*")):
    shutil.copy(d / "por_que.json", DEST / f"{d.name}-por-que.json")
if (WORK / "pares-juzgados.csv").exists():
    shutil.copy(WORK / "pares-juzgados.csv", DEST / "pares-juzgados.csv")
print(sorted(p.name for p in DEST.iterdir()))
