"""Acuerdo entre el cribado (agente-fusion, hoja por clúster) y el detalle ciego (anotadores Opus, todas las fotos),
y CSV de pares juzgados listo para ``scripts/import_claude_labels.py --labeled-by claude-opus-5.5`` (no se importa).

La etiqueta final de un par del lote de detalle es la del anotador ciego; ``origin`` = ``sobreparticion:<motivo>``
(cribado_same / cribado_variant / cribado_unsure / top_visual / accept_fuera / control_different).
Uso: py a4_acuerdo.py <carpeta> <out> <csv de salida>
"""
import csv
import glob
import json
import sys
from collections import Counter
from pathlib import Path

WORK = Path(sys.argv[1])
OUT = Path(sys.argv[2])
CSV_OUT = Path(sys.argv[3])
pares = json.loads((OUT / "pares.json").read_text(encoding="utf-8"))
screen = {}
CODE = {"S": "SAME", "V": "VARIANT", "U": "UNSURE", "D": "DIFFERENT"}
for p in pares:
    a, b = sorted((p["pid_q"], p["pid_c"]))
    # etiqueta del cribado (antes de que a1_analisis la sustituya por la del detalle)
    screen[f"{a}-{b}"] = CODE[p.get("label_cribado") or p["label"][0]]
why = {}
det = {}
rows = []
for d in sorted(glob.glob(str(WORK / "detalle*"))):
    why.update(json.loads((Path(d) / "por_que.json").read_text(encoding="utf-8")))
    for f in sorted(glob.glob(str(Path(d) / "labels-part*.csv"))):
        with open(f, encoding="utf-8") as fh:
            for r in csv.DictReader(fh):
                det[r["pair_id"]] = r
                rows.append(r)


def b(x):
    return None if x == "UNSURE" else int(x in ("SAME", "VARIANT"))


pairs = [(screen.get(k), r["label"]) for k, r in det.items() if k in screen]
conf = Counter((s, d) for s, d in pairs)
bin_pairs = [(b(s), b(d)) for s, d in pairs if b(s) is not None and b(d) is not None]
agree = sum(x == y for x, y in bin_pairs)
n = len(bin_pairs)
po = agree / n if n else None
p1 = sum(x for x, _ in bin_pairs) / n if n else 0
p2 = sum(y for _, y in bin_pairs) / n if n else 0
pe = p1 * p2 + (1 - p1) * (1 - p2)
kappa = (po - pe) / (1 - pe) if n and pe < 1 else None
by_origin = Counter()
for k, r in det.items():
    for o in why.get(k, ["?"]):
        by_origin[(o, r["label"])] += 1
res = {"n_detail": len(det), "n_both": len(pairs), "binary_n": n, "binary_agreement": po, "kappa": kappa,
       "confusion": {f"{s}->{d}": v for (s, d), v in sorted(conf.items())},
       "by_origin": {f"{o}|{l}": v for (o, l), v in sorted(by_origin.items())},
       "labels": dict(Counter(r["label"] for r in det.values())),
       "confidence": dict(Counter(r["confidence"] for r in det.values()))}
(OUT / "acuerdo.json").write_text(json.dumps(res, indent=1, ensure_ascii=False), encoding="utf-8")
print(json.dumps(res, indent=1, ensure_ascii=False))

CSV_OUT.parent.mkdir(parents=True, exist_ok=True)
with open(CSV_OUT, "w", newline="", encoding="utf-8") as fh:
    w = csv.writer(fh)
    w.writerow(["pair_id", "pid_a", "pid_b", "label", "confidence", "reason", "origin"])
    for r in rows:
        k = r["pair_id"]
        origin = "sobreparticion:" + sorted(why.get(k, ["detalle"]))[0]
        w.writerow([k, r["pid_a"], r["pid_b"], r["label"], r["confidence"], r["reason"], origin])
print("CSV", CSV_OUT, len(rows), "filas")
