"""Compara la medición de Trends del concepto de Dropi con la consulta natural escrita a mano (agente-tendencias-2).

    py scripts/trends_compare.py --concept docs/evidencia/tendencias/candidatos-60.json \
        --manual docs/evidencia/tendencias/candidatos-manual.json --out docs/evidencia/tendencias/comparacion.md

Solo lectura de ``concept_trends``. «Útil» = estado ok, serie no escasa (≥ 50 % de semanas con dato) e interés ≥ 1
frente al ancla; «con volumen» = estado ok. También revisa si las series escasas deben su único dato a las semanas
más recientes (posible artefacto de la ventana reciente) y cruza con categoría y temporada.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from saturation_engine.console import utf8_stdio  # noqa: E402

utf8_stdio()
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
import django  # noqa: E402

django.setup()
from saturation_engine.models import ConceptTrend  # noqa: E402
from saturation_engine.services.trends.config import TRENDS_V1  # noqa: E402
from saturation_engine.services.trends.queries import query_key  # noqa: E402


def load(path):
    d = json.loads(Path(path).read_text(encoding="utf-8"))
    return d["candidates"] if isinstance(d, dict) else d


def measure(cands):
    keys = {query_key(q) for c in cands for q in (c.get("tries") or c.get("queries") or [])[:1]}
    rows = {r.query: r for r in ConceptTrend.objects.filter(query__in=keys, geo=TRENDS_V1["geo"],
                                                            version=TRENDS_V1["version"])}
    out = []
    for c in cands:
        q = query_key((c.get("tries") or c.get("queries"))[0])
        out.append((c, rows.get(q)))
    return out


def cls(r):
    if r is None or r.status == "fallido":
        return "sin_medir"
    if r.status == "sin_datos":
        return "sin_datos"
    if r.sparse:
        return "escasa"
    return "util" if (r.anchor_index or 0) >= 1 else "bajo"


def tail_share(r):
    """Fracción de las semanas con dato que caen en las últimas 4 semanas de la serie de 12 meses."""
    s = r.series_12m or []
    nz = [i for i, p in enumerate(s) if p[1]]
    return (sum(1 for i in nz if i >= len(s) - 4) / len(nz)) if nz else None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--concept", required=True)
    ap.add_argument("--manual", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    cc, mm = measure(load(a.concept)), measure(load(a.manual))
    n = len(cc)
    L = ["# Trends: consulta del concepto frente a consulta natural escrita a mano\n"]
    L.append("«útil» = ok, serie no escasa e interés ≥ 1 frente al ancla; «escasa» = ok pero < 50 % de semanas con dato; "
             "«con volumen» = ok (útil + escasa + bajo).\n")
    L.append("| | concepto de Dropi | manual |\n|---|---:|---:|")
    cnt_c = Counter(cls(r) for _, r in cc)
    cnt_m = Counter(cls(r) for _, r in mm)
    for k in ("util", "bajo", "escasa", "sin_datos", "sin_medir"):
        L.append(f"| {k} | {cnt_c[k]} | {cnt_m[k]} |")
    vol_c = n - cnt_c["sin_datos"] - cnt_c["sin_medir"]
    vol_m = n - cnt_m["sin_datos"] - cnt_m["sin_medir"]
    L.append(f"| **con volumen (ok)** | **{vol_c} ({vol_c / n:.0%})** | **{vol_m} ({vol_m / n:.0%})** |")
    L.append(f"| **útil** | **{cnt_c['util']} ({cnt_c['util'] / n:.0%})** | **{cnt_m['util']} ({cnt_m['util'] / n:.0%})** |\n")

    L.append("## Pares (mismo candidato)\n")
    pair = Counter()
    for (c1, r1), (c2, r2) in zip(cc, mm):
        pair[(cls(r1), cls(r2))] += 1
    both_vol = sum(v for (x, y), v in pair.items() if x in ("util", "bajo", "escasa") and y in ("util", "bajo", "escasa"))
    only_c = sum(v for (x, y), v in pair.items() if x in ("util", "bajo", "escasa") and y in ("sin_datos", "sin_medir"))
    only_m = sum(v for (x, y), v in pair.items() if y in ("util", "bajo", "escasa") and x in ("sin_datos", "sin_medir"))
    neither = sum(v for (x, y), v in pair.items() if x in ("sin_datos", "sin_medir") and y in ("sin_datos", "sin_medir"))
    L.append(f"con volumen en ambas: {both_vol}; solo concepto: {only_c}; solo manual: {only_m}; ninguna: {neither}.\n")
    L.append("| concepto / manual | " + " | ".join(("util", "bajo", "escasa", "sin_datos")) + " |\n|---|---:|---:|---:|---:|")
    for x in ("util", "bajo", "escasa", "sin_datos"):
        L.append(f"| {x} | " + " | ".join(str(pair[(x, y)]) for y in ("util", "bajo", "escasa", "sin_datos")) + " |")
    L.append("")
    L.append("## Casos donde la manual gana o pierde\n")
    L.append("| categoría | título | concepto | interés | manual | interés |\n|---|---|---|---:|---|---:|")
    for (c1, r1), (c2, r2) in zip(cc, mm):
        k1, k2 = cls(r1), cls(r2)
        if k1 != k2 and (k1 in ("util", "bajo") or k2 in ("util", "bajo")):
            f = lambda r: "—" if r is None or r.anchor_index is None else f"{r.anchor_index:.0f}"
            L.append(f"| {c1['category']} | {c1['title'][:40]} | «{r1.query if r1 else '—'}» ({k1}) | {f(r1)} | "
                     f"«{r2.query if r2 else '—'}» ({k2}) | {f(r2)} |")
    L.append("")

    L.append("## Por categoría (útil / con volumen / n; concepto | manual)\n")
    L.append("| categoría | n | concepto útil | concepto vol. | manual útil | manual vol. |\n|---|---:|---:|---:|---:|---:|")
    by = defaultdict(lambda: [0, 0, 0, 0, 0])
    for (c1, r1), (c2, r2) in zip(cc, mm):
        b = by[c1["category"]]
        b[0] += 1
        b[1] += cls(r1) == "util"
        b[2] += cls(r1) in ("util", "bajo", "escasa")
        b[3] += cls(r2) == "util"
        b[4] += cls(r2) in ("util", "bajo", "escasa")
    for k, b in by.items():
        L.append(f"| {k} | {b[0]} | {b[1]} | {b[2]} | {b[3]} | {b[4]} |")
    L.append("")

    L.append("## Series escasas: ¿el dato cae en las últimas 4 semanas?\n")
    sh = [tail_share(r) for _, r in cc + mm if r is not None and cls(r) == "escasa"]
    sh = [x for x in sh if x is not None]
    allsh = sum(1 for x in sh if x >= 0.5)
    L.append(f"{len(sh)} series escasas (concepto + manual); en {allsh} la mitad o más de sus semanas con dato están en "
             f"las últimas 4 semanas de la ventana de 12 meses.\n")
    L.append("## Temporadas (categorías Navidad y Halloween; el Día de la Madre no tiene categoría en la lista)\n")
    L.append("| lista | categoría | consulta | clase | interés | meses pico 12 m | temporada 5 años |\n|---|---|---|---|---:|---|---|")
    for name, rr in (("concepto", cc), ("manual", mm)):
        for c, r in rr:
            if c["category"] in ("Navidad", "Halloween"):
                pk = (r.season or {}).get("peak_months") if r else None
                f = "—" if r is None or r.anchor_index is None else f"{r.anchor_index:.0f}"
                L.append(f"| {name} | {c['category']} | «{r.query if r else '—'}» | {cls(r)} | {f} | "
                         f"{r.peak_months_12m if r else '—'} | {pk or '—'} |")
    L.append("")
    Path(a.out).write_text("\n".join(L) + "\n", encoding="utf-8")
    print(f"→ {a.out}")


if __name__ == "__main__":
    main()
