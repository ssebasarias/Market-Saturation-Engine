"""Paso 3b: precisión de las fusiones nuevas por variante según la revisión ciega (labels-part*.csv de revision/ y
revision2/) y etiquetas propuestas de Ceelike (formato de import_claude_labels.py, NO importadas).

Uso: py a2_revision.py <carpeta enlace-clustering> <salida.json>
"""
import csv
import json
import math
import sys
from collections import Counter, defaultdict
from pathlib import Path

R = Path(sys.argv[1])
OUT = Path(sys.argv[2])


def wilson(k, n, z=1.96):
    if n == 0:
        return None
    p = k / n
    den = 1 + z * z / n
    c = (p + z * z / (2 * n)) / den
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return [round(c - h, 3), round(c + h, 3)]


rows, why = {}, {}
for sub in ("revision", "revision2", "revision3"):
    d = R / sub
    if not (d / "por_que.json").exists():
        continue
    why.update(json.loads((d / "por_que.json").read_text(encoding="utf-8")))
    for f in sorted(d.glob("labels-part*.csv")):
        for r in csv.DictReader(open(f, encoding="utf-8")):
            rows[r["pair_id"]] = r
res = {"pairs_labelled": len(rows), "pairs_sampled": len(why), "by_origin": {}}
agg = defaultdict(Counter)
for pid, origins in why.items():
    r = rows.get(pid)
    if r is None:
        continue
    for o in origins:
        agg[o][r["label"]] += 1
        agg[o]["_conf_" + r["confidence"]] += 1
for o, c in sorted(agg.items()):
    pos = c["SAME"] + c["VARIANT"]
    dec = pos + c["DIFFERENT"]
    res["by_origin"][o] = {"SAME": c["SAME"], "VARIANT": c["VARIANT"], "DIFFERENT": c["DIFFERENT"],
                           "UNSURE": c["UNSURE"], "decided": dec,
                           "precision": round(pos / dec, 3) if dec else None, "ci95": wilson(pos, dec),
                           "precision_same_only": round(c["SAME"] / dec, 3) if dec else None}
# errores (DIFFERENT) por origen, con la razón del anotador
res["different_examples"] = {o: [f"{pid}: {rows[pid]['reason']}" for pid, os_ in why.items()
                                 if o in os_ and pid in rows and rows[pid]["label"] == "DIFFERENT"][:12]
                             for o in agg}
# Ceelike: etiquetas propuestas (no importadas)
cee = [rows[p] for p, os_ in why.items() if "ceelike" in os_ and p in rows]
res["ceelike"] = [{k: r[k] for k in ("pair_id", "label", "confidence", "reason")} for r in cee]
with open(R / "ceelike-propuestas.csv", "w", encoding="utf-8", newline="") as f:
    w = csv.writer(f)
    w.writerow(["pair_id", "pid_a", "pid_b", "label", "confidence", "reason", "origin"])
    for r in cee:
        w.writerow([r["pair_id"], r["pid_a"], r["pid_b"], r["label"], r["confidence"], r["reason"],
                    "enlace:ceelike"])
OUT.write_text(json.dumps(res, indent=1, ensure_ascii=False), encoding="utf-8")
print(json.dumps(res["by_origin"], indent=1, ensure_ascii=False))
print("ceelike", Counter(r["label"] for r in cee))
