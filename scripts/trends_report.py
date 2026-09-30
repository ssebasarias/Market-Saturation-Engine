"""Informe de Google Trends ``tr-v1`` de una lista de candidatos (agente-tendencias; H-640…H-644, D-620…D-624).

    py scripts/trends_report.py --candidates docs/evidencia/tendencias/candidatos-60.json \\
        --out docs/evidencia/tendencias/informe-60.md --json docs/evidencia/tendencias/resultados-60.json

Solo lectura de ``concept_trends``. Por candidato toma las consultas en el orden en que ``fetch_trends`` las pidió
(``tries``: la del concepto y, sin datos, el sustantivo) y usa la primera con datos. Tablas: cobertura (cuántos dan
datos con la consulta del concepto, cuántos solo con el sustantivo, cuántos son demasiado nicho, cuántos fallaron),
por categoría, una fila por candidato, casos de temporada y clases de las consultas en ascenso.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from collections import Counter, defaultdict
from datetime import datetime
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
from saturation_engine.services.trends.metrics import MONTHS_ES  # noqa: E402
from saturation_engine.services.trends.queries import query_key  # noqa: E402

MES = [m[:3] for m in MONTHS_ES]


def pct(x):
    return "—" if x is None else f"{x * 100:+.0f} %"


def months(ms):
    return ", ".join(MES[m - 1] for m in (ms or [])) or "—"


def md_escape(s):
    return (s or "").replace("|", "/").replace("\n", " ")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--candidates", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--json", default=None)
    ap.add_argument("--max-tries", type=int, default=1,
                    help="consultas por candidato que cuentan (1 = la principal; 2 incluye el sustantivo, H-642)")
    a = ap.parse_args()
    cfg = TRENDS_V1
    data = json.loads(Path(a.candidates).read_text(encoding="utf-8"))
    cands = data["candidates"] if isinstance(data, dict) else data
    keys = {query_key(q) for c in cands for q in (c.get("tries") or c.get("queries") or [])}
    rows = {r.query: r for r in ConceptTrend.objects.filter(query__in=keys, geo=cfg["geo"], version=cfg["version"])}

    out_rows = []
    for i, c in enumerate(cands, 1):
        tries = [query_key(q) for q in (c.get("tries") or c.get("queries") or [])][: a.max_tries]
        measured = [(q, rows[q]) for q in tries if q in rows]
        chosen = next(((q, r) for q, r in measured if r.status == "ok"), None)
        first = measured[0][1] if measured else None
        role = None
        if chosen:
            role = c.get("role") or ("concepto" if chosen[0] == tries[0] else "sustantivo")
        r = chosen[1] if chosen else None
        season = (r.season or {}) if r else {}
        rising = (r.related_rising or []) if r else []
        out_rows.append({
            "i": i, "category": c.get("category_asked") or c.get("category"), "title": c.get("title"),
            "winner_id": c.get("winner_id"), "cluster_id": c.get("cluster_id"), "nivel": c.get("nivel"),
            "concept_suppliers": c.get("concept_suppliers"), "tries": tries,
            "concept_query": c.get("concept_query") or (c.get("queries") or [None])[0],
            "primary_status": first.status if first else "sin_pedir",
            "query": chosen[0] if chosen else None, "role": role,
            "interest": r.anchor_index if r else None, "resolution": r.anchor_resolution if r else None,
            "level_own": r.level_12m if r else None, "slope_3m": r.slope_3m if r else None,
            "recent_yoy": r.recent_yoy if r else None, "yoy": r.yoy if r else None,
            "sparse": r.sparse if r else None, "nonzero_share": r.nonzero_share if r else None,
            "peak_12m": r.peak_months_12m if r else None,
            "season_peaks": season.get("peak_months"), "seasonal": season.get("seasonal"),
            "season_strength": season.get("strength"), "season_consistency": season.get("consistency"),
            "rising": [{"query": x.get("query"), "formatted": x.get("formatted"), "need": x.get("need"),
                        "need_sub": x.get("need_sub")} for x in rising],
            "top": [{"query": x.get("query"), "need": x.get("need")} for x in ((r.related_top or []) if r else [])],
            "errors": [f"{q}: {rr.error}" for q, rr in measured if rr.status == "fallido"],
        })

    n = len(out_rows)
    prim_ok = sum(1 for r in out_rows if r["role"] and r["role"] != "sustantivo")
    noun_ok = sum(1 for r in out_rows if r["role"] == "sustantivo")
    none = sum(1 for r in out_rows if r["role"] is None and not r["errors"] and r["primary_status"] != "sin_pedir")
    failed = sum(1 for r in out_rows if r["role"] is None and r["errors"])
    unasked = sum(1 for r in out_rows if r["primary_status"] == "sin_pedir")
    prim_status = Counter(r["primary_status"] for r in out_rows)
    sparse = sum(1 for r in out_rows if r["role"] and r["sparse"])
    all_rows = [rows[q] for q in keys if q in rows]
    n_req = sum(r.n_requests or 0 for r in all_rows)
    try:
        commit = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, capture_output=True,
                                text=True).stdout.strip()
    except OSError:
        commit = "?"

    L = []
    L.append(f"# Google Trends `{cfg['version']}` — {n} candidatos\n")
    L.append(f"Generado por `scripts/trends_report.py` el {datetime.now():%Y-%m-%d %H:%M} (commit `{commit}`), "
             f"BD `mse_dev`, tabla `concept_trends`, geo `{cfg['geo']}`, ancla «{cfg['anchor']}». "
             f"Lista: `{a.candidates}`.\n")
    L.append("## Cobertura\n")
    L.append("| | candidatos |\n|---|---:|")
    L.append(f"| con datos con la consulta pedida (concepto, título o manual) | {prim_ok} |")
    L.append(f"| sin datos con el concepto, con datos con el sustantivo solo | {noun_ok} |")
    L.append(f"| sin datos con ninguna (demasiado nicho) | {none} |")
    L.append(f"| fallidos (429 u otro error) | {failed} |")
    L.append(f"| sin pedir (corrida detenida) | {unasked} |")
    L.append(f"| **total** | **{n}** |\n")
    L.append(f"Consulta del concepto (primer intento): {dict(prim_status)}. Series con datos pero escasas (< 50 % de "
             f"semanas con dato): {sparse}. Filas en `concept_trends` de esta lista: {len(all_rows)}; peticiones "
             f"registradas en ellas: {n_req}.\n")

    L.append("## Por categoría\n")
    L.append("| categoría | n | concepto con datos | solo sustantivo | nicho (0) | fallido |\n|---|---:|---:|---:|---:|---:|")
    by = defaultdict(list)
    for r in out_rows:
        by[r["category"]].append(r)
    for cat, rs in by.items():
        L.append(f"| {cat} | {len(rs)} | {sum(1 for r in rs if r['role'] and r['role'] != 'sustantivo')} | "
                 f"{sum(1 for r in rs if r['role'] == 'sustantivo')} | "
                 f"{sum(1 for r in rs if r['role'] is None and not r['errors'] and r['primary_status'] != 'sin_pedir')} | "
                 f"{sum(1 for r in rs if r['errors'] and r['role'] is None)} |")
    L.append("")

    L.append("## Una fila por candidato\n")
    L.append("Interés = 100 × Σ consulta / Σ ancla en la misma petición (12 meses). 3 m = últimas 13 semanas frente "
             "a las 52. Trim. = últimas 13 semanas frente a las mismas del año anterior. Año = últimas 52 frente a "
             "las 52 anteriores. Temporada = meses pico del perfil de 5 años (★ = estacional).\n")
    L.append("| # | categoría | título | consulta (papel) | interés | 3 m | trim. | año | pico 12 m | temporada | "
             "en ascenso (clase) |\n|---:|---|---|---|---:|---:|---:|---:|---|---|---|")
    for r in out_rows:
        if r["role"]:
            q = f"«{r['query']}» ({r['role']})"
            it = "—" if r["interest"] is None else ("< 1" if r["interest"] < 1 else f"{r['interest']:.0f}")
            sl = "escasa" if r["sparse"] else pct(r["slope_3m"])
            ss = months(r["season_peaks"]) + (" ★" if r["seasonal"] else "")
            rs = "; ".join(f"{x['query']} ({x['need']})" for x in r["rising"][:4]) or "—"
            L.append(f"| {r['i']} | {r['category']} | {md_escape(r['title'])[:48]} | {md_escape(q)} | {it} | {sl} | "
                     f"{pct(r['recent_yoy'])} | {pct(r['yoy'])} | {months(r['peak_12m'])} | {ss} | {md_escape(rs)} |")
        else:
            if r["errors"]:
                why = "fallido: " + "; ".join(r["errors"])[:80]
            elif r["primary_status"] == "sin_pedir":
                why = "sin pedir"
            else:
                why = "sin datos: " + ", ".join(f"«{q}»" for q in r["tries"])
            L.append(f"| {r['i']} | {r['category']} | {md_escape(r['title'])[:48]} | {md_escape(why)} | | | | | | | |")
    L.append("")

    seas = [r for r in out_rows if r["role"] and r["seasonal"]]
    L.append(f"## Casos de temporada ({len(seas)})\n")
    L.append("| categoría | consulta | meses pico (5 años) | fuerza | años con el pico a ±1 mes |\n|---|---|---|---:|---:|")
    for r in sorted(seas, key=lambda r: -(r["season_strength"] or 0)):
        L.append(f"| {r['category']} | «{r['query']}» | {months(r['season_peaks'])} | "
                 f"{r['season_strength']:.2f} | {r['season_consistency']:.0%} |")
    L.append("")

    rise = [x for r in out_rows if r["role"] for x in r["rising"]]
    top = [x for r in out_rows if r["role"] for x in r["top"]]
    L.append("## Consultas relacionadas por clase\n")
    L.append(f"En ascenso: {len(rise)} en {sum(1 for r in out_rows if r['rising'])} candidatos; principales: "
             f"{len(top)} en {sum(1 for r in out_rows if r['top'])} candidatos.\n")
    L.append("| clase | en ascenso | principales |\n|---|---:|---:|")
    cr, ct = Counter(x["need"] for x in rise), Counter(x["need"] for x in top)
    for k in ("necesidad", "producto_marca", "precio", "compra"):
        L.append(f"| {k} | {cr.get(k, 0)} | {ct.get(k, 0)} |")
    L.append("")
    subs = Counter(x["need_sub"] for x in rise if x["need"] == "necesidad")
    L.append(f"Necesidades en ascenso por sub-clase: {dict(subs)}.\n")
    L.append("### Necesidades (en ascenso y principales)\n")
    for r in out_rows:
        needs = [x for x in r["rising"] if x["need"] == "necesidad"]
        tneeds = [x for x in r["top"] if x["need"] == "necesidad"]
        if needs or tneeds:
            L.append(f"- «{r['query']}» ({r['category']}): "
                     + "; ".join([f"↑ {x['query']} ({x['formatted']})" for x in needs]
                                 + [f"{x['query']}" for x in tneeds[:4]]))
    L.append("")
    Path(a.out).write_text("\n".join(L) + "\n", encoding="utf-8")
    if a.json:
        Path(a.json).write_text(json.dumps(out_rows, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    print(f"{n} candidatos: concepto {prim_ok}, sustantivo {noun_ok}, nicho {none}, fallidos {failed}, "
          f"sin pedir {unasked} → {a.out}")


if __name__ == "__main__":
    main()
