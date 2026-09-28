"""Tablas de la evidencia de ranking-v4 a partir del CSV de ``sim_v4.py`` (no consulta la BD).

    OPENBLAS_NUM_THREADS=1 py docs/evidencia/2026-09-28-ranking-v4/analiza_sim.py <scratch>/sim-v4-cv2.7.csv > salida.md

El CSV trae, por candidato, lo guardado de ranking-v2m (motivos, costo, sugerido), los pares de precio de hoy
(``n_peers``, ``peer_median``, ``position``), la demanda y la columna ``v4`` del **primer diseño** (compuerta
``tipo_baratija`` solo por la mediana del tipo, posición sin la regla de comparables). Este script **recalcula**
ranking-v4 con las reglas del código actual (``ranking.cost_gate``, ``ranking.comparable``, ``ranking.position_bucket``)
y compara las dos. Imprime Markdown: conteos v2m / v3 / v4, motivos, qué entra y qué sale (muestras con semilla), los
clústeres de alta rotación (H-415), sensibilidad de los umbrales, perfil de los entregables y el top-20 de v4.
"""

from __future__ import annotations

import copy
import csv
import os
import random
import statistics
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
import django  # noqa: E402

django.setup()  # only to import the module; no query is made

from saturation_engine.services.winners_v2 import ranking as rk  # noqa: E402

SEED = 20260928
PRICE_FREE = {"listing_kind", "sin_stock", "titulo_generico", "sin_foto"}
CFG = rk.get_ranking(rk.RANKING_V4)


def fnum(x):
    return None if x in (None, "") else float(x)


def cop(x):
    return "—" if x is None else f"{x:,.0f}"


def pct(a, b):
    return "—" if not b else f"{100.0 * a / b:.1f} %"


def q(xs, p):
    xs = sorted(x for x in xs if x is not None)
    if not xs:
        return None
    k = p * (len(xs) - 1)
    lo = int(k)
    hi = min(lo + 1, len(xs) - 1)
    return xs[lo] + (xs[hi] - xs[lo]) * (k - lo)


def table(head, rows):
    out = ["| " + " | ".join(head) + " |", "|" + "|".join("---" for _ in head) + "|"]
    out += ["| " + " | ".join("" if c is None else str(c) for c in r) + " |" for r in rows]
    return "\n".join(out) + "\n"


def peers_of(r):
    # position = (n_lower + ½ n_equal) / n: the CSV keeps the position (n >= 5), enough to rebuild it
    pos = r["position"]
    return rk.PricePeers(n=r["n_peers"], median=r["peer_median"], n_lower=(pos or 0.0) * r["n_peers"], n_equal=0,
                         own_cost=r["cost"])


def evaluate(r, cfg):
    """(failed, score) of ranking-v4 for a CSV row, with the gate/order parameters of ``cfg``."""
    pp = peers_of(r)
    failed = [x for x in r["v2m_failed"] if x in PRICE_FREE] + rk.cost_gate(r["cost"], pp, cfg["gate"]["cost"],
                                                                              r["rotation"])
    o = cfg["order"]
    known = rk.comparable(r["cost"], pp, o["min_peers"], o["comparable_min_ratio"]) and r["position"] is not None
    pos = r["position"] if known else float(o["unknown_position"])
    bucket = rk.position_bucket(pos, o["position_edges"])
    frac = min(max(1.0 - pos, 0.0), 0.999999)
    score = round(r["v4_band"] + bucket / 10.0 + r["v4_established"] / 100.0 + frac / 10**4, 9)
    return failed, score, bucket, known


def main(path: str) -> None:
    rows = list(csv.DictReader(open(path, encoding="utf-8")))
    for r in rows:
        for k in ("cost", "suggested", "margin_abs", "markup", "peer_median", "position", "ratio", "rotation",
                  "p_low", "v4_score"):
            r[k] = fnum(r[k])
        for k in ("n_peers", "users", "in792", "v2m", "v3", "v4", "v4_band", "v4_bucket", "v4_established"):
            r[k] = int(float(r[k])) if r[k] not in ("", None) else 0
        r["v2m_failed"] = [x for x in r["v2m_failed"].split("|") if x]
        r["v3_failed"] = [x for x in r["v3_failed"].split("|") if x]
        r["v4_first"] = r["v4"]
        r["v4_first_failed"] = [x for x in r["v4_failed"].split("|") if x]
        r["v4_first_rank"] = int(r["v4_rank"]) if r.get("v4_rank") else None
        r["v4_failed"], r["v4_score"], r["v4_bucket"], r["known"] = evaluate(r, CFG)
        r["v4"] = int(not r["v4_failed"])
    D = sorted((r for r in rows if r["v4"]), key=lambda r: (-r["v4_score"], -(r["rotation"] or 0), -r["users"],
                                                            -(r["p_low"] or 0.0), int(r["cluster_id"])))
    for i, r in enumerate(D, 1):
        r["v4_rank"] = i
    n = len(rows)
    v2m, v3, v4 = (sum(r[k] for r in rows) for k in ("v2m", "v3", "v4"))
    first = sum(r["v4_first"] for r in rows)
    print("## 1. Entregables de los candidatos\n")
    print(table(["versión", "entregables", "de los candidatos"],
                [["`ranking-v2m` (persistido en `cv2.7`)", f"{v2m:,}", pct(v2m, n)],
                 ["`ranking-v3` (simulado, D-393)", f"{v3:,}", pct(v3, n)],
                 ["`ranking-v4` primer diseño (`tipo_baratija` por la mediana del tipo; descartado)", f"{first:,}",
                  pct(first, n)],
                 ["`ranking-v4` (reglas finales de esta rama)", f"{v4:,}", pct(v4, n)]]))
    print(f"Candidatos: {n:,}. Con posición conocida (≥ 5 parecidos): "
          f"{sum(1 for r in rows if r['position'] is not None):,}; comparables (además costo ≥ 0.5 × mediana): "
          f"{sum(1 for r in rows if r['known']):,}; mediana de parecidos {statistics.median(r['n_peers'] for r in rows):.0f}.\n")
    ftop = sorted((r for r in rows if r["v4_first_rank"]), key=lambda r: r["v4_first_rank"])[:20]
    print("Primer diseño, top-20 (por qué se descartó): costo mediano "
          f"{cop(statistics.median(r['cost'] for r in ftop))} COP; {sum(1 for r in ftop if r['cost'] < 5000)} de 20 "
          f"cuestan < 5,000 COP y {sum(1 for r in ftop if r['ratio'] is not None and r['ratio'] < 0.5)} de 20 cuestan "
          "menos de la mitad que sus parecidos.\n")
    both = sum(1 for r in rows if r["v3"] and r["v4"])
    only3 = [r for r in rows if r["v3"] and not r["v4"]]
    only4 = [r for r in rows if r["v4"] and not r["v3"]]
    print(table(["v3 → v4", "clústeres"], [["siguen (entregables en ambas)", f"{both:,}"],
                                          ["salen (solo v3)", f"{len(only3):,}"],
                                          ["entran (solo v4)", f"{len(only4):,}"]]))
    print("## 2. Motivos de exclusión de `ranking-v4` (candidatos)\n")
    any_ = Counter(x for r in rows for x in r["v4_failed"])
    only = Counter(r["v4_failed"][0] for r in rows if len(r["v4_failed"]) == 1)
    print(table(["motivo", "excluye (con otros)", "solo este motivo"],
                [[k, f"{v:,}", f"{only.get(k, 0):,}"] for k, v in any_.most_common()]))
    ex = sum(1 for r in rows if r["rotation"] is not None and r["rotation"] >= 50 and not r["v4_failed"]
             and rk.cost_gate(r["cost"], peers_of(r), CFG["gate"]["cost"], None).count(rk.REASON_TRINKET))
    print(f"Candidatos que pasan solo gracias a la dispensa de demanda (rotación ≥ 50) de `baratija`: {ex}.\n")
    print("Por qué salen los que v3 entregaba (motivo de v4, puede haber varios):\n")
    c3 = Counter(x for r in only3 for x in r["v4_failed"])
    print(table(["motivo v4", "de los que salen"], [[k, f"{v:,}"] for k, v in c3.most_common()]))
    print("Por qué v3 excluía a los que entran (motivo de v3, puede haber varios):\n")
    c4 = Counter(x for r in only4 for x in r["v3_failed"])
    print(table(["motivo v3", "de los que entran"], [[k, f"{v:,}"] for k, v in c4.most_common()]))

    rnd = random.Random(SEED)

    def sample_table(group, k=20):
        pick = sorted(rnd.sample(group, min(k, len(group))), key=lambda r: int(r["cluster_id"]))
        return table(["clúster", "título", "costo", "sugerido prov.", "mediana parecidos (n)", "posición", "P(S≤2)",
                      "rotación", "motivo v3", "motivo v4"],
                     [[r["cluster_id"], (r["title"] or "")[:48].replace("|", "/"), cop(r["cost"]), cop(r["suggested"]),
                       f"{cop(r['peer_median'])} ({r['n_peers']})",
                       ("—" if r["position"] is None else f"{r['position']:.2f}") + ("" if r["known"] else " nc"),
                       f"{r['p_low']:.3f}", cop(r["rotation"]), ", ".join(r["v3_failed"]) or "pasa",
                       ", ".join(r["v4_failed"]) or "pasa"] for r in pick])

    print(f"## 3. Muestra de los que entran (20 al azar, semilla {SEED}; «nc» = parecidos no comparables)\n")
    print(sample_table(only4))
    print(f"## 4. Muestra de los que salen (20 al azar, semilla {SEED})\n")
    print(sample_table(only3))

    s792 = [r for r in rows if r["in792"]]
    print("## 5. Clústeres de alta rotación (H-415: k = 1, rotación ≥ 50) que son candidatos\n")
    print(table(["versión", "entregables"], [["v2m", sum(r["v2m"] for r in s792)], ["v3", sum(r["v3"] for r in s792)],
                                            ["v4 primer diseño", sum(r["v4_first"] for r in s792)],
                                            ["v4", sum(r["v4"] for r in s792)]]))
    print(f"Candidatos del conjunto: {len(s792):,}.\n")
    c792 = Counter(x for r in s792 if not r["v4"] for x in r["v4_failed"])
    print(table(["motivo v4 (de los excluidos)", "clústeres"], [[k, v] for k, v in c792.most_common()]))
    gained = [r for r in s792 if r["v4"] and not r["v3"]]
    lost = [r for r in s792 if r["v3"] and not r["v4"]]
    print(f"Frente a v3: ganan {len(gained)}, pierden {len(lost)}.\n")
    if lost:
        print(table(["clúster", "título", "costo", "mediana parecidos (n)", "rotación", "motivo v4"],
                    [[r["cluster_id"], (r["title"] or "")[:48], cop(r["cost"]), f"{cop(r['peer_median'])} ({r['n_peers']})",
                      cop(r["rotation"]), ", ".join(r["v4_failed"])] for r in sorted(lost, key=lambda r: -(r["rotation"] or 0))]))

    print("## 6. Sensibilidad (un parámetro a la vez; el resto como en `ranking-v4`)\n")

    def count(section, mod):
        c = copy.deepcopy(CFG)
        c[section].update(mod) if section == "order" else c["gate"]["cost"].update(mod)
        tot = hi = cheap = 0
        for r in rows:
            f, *_ = evaluate(r, c)
            tot += not f
            hi += (not f) and bool(r["in792"])
            cheap += (not f) and r["cost"] is not None and r["cost"] < 5000
        return tot, hi, cheap

    base = CFG["gate"]["cost"]
    sens = []
    for key, values in (("max_markup", [None, 2.5, 3.2, 4.0, 5.0]), ("cod_cost_cop", [15000.0, 30500.0, 65800.0]),
                        ("comparable_min_ratio", [0.0, 0.33, 0.5]), ("demand_exempt_rotation", [None, 50.0]),
                        ("overpriced_ratio", [None, 1.5, 2.0, 3.0]), ("max_cop", [None, 90000.0, 150000.0, 200000.0])):
        for v in values:
            tot, hi, cheap = count("gate", {key: v})
            mark = " ← v4" if v == base[key] else ""
            sens.append([f"`{key}` = {v if v is None else f'{v:g}'}{mark}", f"{tot:,}", hi, cheap])
    print(table(["umbral", "entregables", "de alta rotación", "con costo < 5,000"], sens))

    D3 = [r for r in rows if r["v3"]]
    print("## 7. Perfil de los entregables\n")

    def prof(G):
        mk = [r["markup"] for r in G if r["markup"] is not None]
        return [f"{len(G):,}", cop(q([r["cost"] for r in G], 0.1)), cop(q([r["cost"] for r in G], 0.5)),
                cop(q([r["cost"] for r in G], 0.9)), f"{q(mk, 0.5):.2f}" if mk else "—",
                pct(sum(1 for m in mk if m > 3.2), len(mk)), pct(sum(1 for m in mk if m >= 5), len(mk)),
                pct(sum(1 for r in G if r["cost"] < 5000), len(G)),
                pct(sum(1 for r in G if r["known"] and r["position"] < 0.4), len(G)),
                pct(sum(1 for r in G if (r["rotation"] or 0) >= 1), len(G))]

    head = ["versión", "entregables", "costo p10", "costo p50", "costo p90", "sugerido/costo p50", "sugerido > 3.2×",
            "sugerido ≥ 5×", "costo < 5,000", "posición comparable < 0.4", "rotación ≥ 1"]
    print(table(head, [["v3", *prof(D3)], ["v4 primer diseño", *prof([r for r in rows if r["v4_first"]])],
                       ["v4", *prof(D)]]))
    print("Cubeta de posición (1.er decimal del puntaje) de los entregables v4 (3 = neutra: sin parecidos comparables):\n")
    cb = Counter(r["v4_bucket"] for r in D)
    print(table(["cubeta", "entregables"], [[k, f"{cb[k]:,}"] for k in sorted(cb, reverse=True)]))
    print("## 8. Top-20 de `ranking-v4` (orden simulado; desempate como rank_build salvo `product_id` → `cluster_id`)\n")
    print(table(["#", "clúster", "título", "costo", "mediana parecidos (n)", "posición", "sugerido prov.", "P(S≤2)",
                 "rotación", "puntaje"],
                [[r["v4_rank"], r["cluster_id"], (r["title"] or "")[:44].replace("|", "/"), cop(r["cost"]),
                  f"{cop(r['peer_median'])} ({r['n_peers']})",
                  ("—" if r["position"] is None else f"{r['position']:.2f}") + ("" if r["known"] else " nc"),
                  cop(r["suggested"]), f"{r['p_low']:.4f}", cop(r["rotation"]), f"{r['v4_score']:.4f}"]
                 for r in D[:20]]))


if __name__ == "__main__":
    main(sys.argv[1])
