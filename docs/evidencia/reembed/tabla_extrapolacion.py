"""Tabla de §4 de docs/evidencia/2026-09-28-reembed.md: tasa de embeddings desactualizados por estrato (coseno < 0.99
entre el embedding guardado y la foto de hoy re-vectorizada en CPU) × tamaño del estrato (alcance.json).

    py docs/evidencia/reembed/tabla_extrapolacion.py > docs/evidencia/reembed/tabla-extrapolacion.md
"""
import csv
import json
import math
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
D = Path(__file__).parent
N = json.loads((D / "alcance.json").read_text(encoding="utf-8"))["by_stratum"]
with open(D / "muestra-coseno.csv", encoding="utf-8") as fh:
    rows = list(csv.DictReader(fh))
MARK = {"stale:history", "stale:changed_after", "stale:ambiguous", "stale:source_url", "unknown:before_history|dup"}


def wilson(k, n, z=1.96):
    if n == 0:
        return (0.0, 1.0)
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (max(0.0, c - h), min(1.0, c + h))


print("| Estrato | Embeddings | Muestra | Otra foto (cos < 0.99) | Tasa (IC 95 %) | Desactualizados estimados | Se marca |")
print("|---|---:|---:|---:|---|---:|:-:|")
tot = [0.0, 0.0, 0.0]
tot_m = [0.0, 0.0, 0.0]
for st in sorted(N, key=lambda s: -N[s]):
    cs = [float(r["cos"]) for r in rows if r["stratum"] == st and r["status"] == "ok"]
    n, k = len(cs), sum(1 for c in cs if c < 0.99)
    lo, hi = wilson(k, n)
    p = k / n if n else 0
    est = [N[st] * p, N[st] * lo, N[st] * hi]
    if not st.startswith("fresh"):  # los fresh:* tienen la URL de hoy por construcción (0/45 en la muestra)
        tot = [a + b for a, b in zip(tot, est)]
    if st in MARK:
        tot_m = [a + b for a, b in zip(tot_m, est)]
    name = st.replace("|", "\\|")
    print(f"| `{name}` | {N[st]:,} | {n} | {k} | {p:.0%} ({lo:.0%}–{hi:.0%}) | {est[0]:,.0f} ({est[1]:,.0f}–{est[2]:,.0f}) "
          f"| {'sí' if st in MARK else 'no'} |")
n_rest = sum(v for s, v in N.items() if not s.startswith("fresh"))
m_rest = sum(1 for r in rows if not r["stratum"].startswith("fresh"))
print(f"| **Total sin `fresh:*`** | {n_rest:,} | {m_rest} | | | **{tot[0]:,.0f}** ({tot[1]:,.0f}–{tot[2]:,.0f}) | |")
print(f"\nMarcados por defecto: desactualizados estimados {tot_m[0]:,.0f} ({tot_m[1]:,.0f}–{tot_m[2]:,.0f}) de "
      f"{sum(N[s] for s in N if s in MARK):,} marcados")
