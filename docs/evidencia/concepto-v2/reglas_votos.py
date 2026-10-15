"""Reglas de agregación de los dos órdenes del juez (adelante / al revés) sobre una salida de concepto_v2_eval.py con
judge_votes=2 (``breakdown.vote_counts``). Uso: py reglas_votos.py eval.json"""
import json, sys
d = json.load(open(sys.argv[1], encoding="utf-8"))
def lvl(n): return "low" if n <= 3 else "mid" if n <= 6 else "high" if n <= 12 else "saturated"
for w in (1.0, 0.5):
    for rule in ("fwd", "rev", "mean", "max"):
        tp = tn = P = N = h = 0; lost = []
        for x in d["cases"]:
            bd = x["v2_breakdown"]; vc = bd["vote_counts"]; own = bd["own_suppliers"]
            ns = [own + m + w * p for m, p in vc]
            n = {"fwd": ns[0], "rev": ns[1], "mean": sum(ns) / 2, "max": max(ns)}[rule]
            full = lvl(int(n)) in ("high", "saturated")
            if x["label"] == "lleno":
                P += 1; tp += full; h += full and x["src"].startswith("H-675")
            if x["label"] == "poco":
                N += 1; tn += not full
                if full: lost.append(x["nota"][:24])
        print(f"peso {w} regla {rule}: {tp}/{P} llenos, {tn}/{N} fuertes, H-675 llenos {h}/8; pierde {lost}")
