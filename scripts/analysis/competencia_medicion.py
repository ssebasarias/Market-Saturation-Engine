r"""Medición de ``comp-v0`` sobre una lista de candidatos (agente-competencia, 2026-10-05).

    py scripts/analysis/competencia_medicion.py \
        --candidates docs/evidencia/competencia/candidatos-cv2.9-exito50.json \
        --out docs/evidencia/competencia/medicion.md --json docs/evidencia/competencia/medicion.json

Lee ``market_scans`` / ``market_competitors`` (solo lectura) y aplica ``service.market_block`` con el costo de la lista:
cuántos tienen competidores (y Shopify), píxeles, tiendas cerradas, precio de la competencia frente al costo de Dropi y
el precio sugerido. Escribe una tabla por producto y la lista de coincidencias ``mismo`` / ``parecido`` para revisar a
ojo. Todo lo de este archivo sale del script; nada se escribe a mano.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from statistics import median

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

import django  # noqa: E402

django.setup()

from saturation_engine.models import MarketCompetitor, MarketScan  # noqa: E402
from saturation_engine.services.competition import service as cs  # noqa: E402
from saturation_engine.services.competition.config import COMP_V0  # noqa: E402


def money(x):
    return "—" if x is None else f"${x:,.0f}".replace(",", ".")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--candidates", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--json", default=None)
    o = ap.parse_args()
    cands = json.loads(Path(o.candidates).read_text(encoding="utf-8"))["candidates"]
    pids = [c["product_id"] for c in cands]
    scans = {s.product_id: s for s in MarketScan.objects.filter(product_id__in=pids, version=COMP_V0["version"])}
    comps: dict[int, list[dict]] = {}
    for c in MarketCompetitor.objects.filter(product_id__in=pids, version=COMP_V0["version"]).values():
        comps.setdefault(c["product_id"], []).append(c)
    rows, review = [], []
    for c in cands:
        s = scans.get(c["product_id"])
        allc = comps.get(c["product_id"], [])
        block = cs.market_block(s, allc, c.get("cost")) if s else None
        stores = (s.stores if s else []) or []
        rows.append({
            "rank": c["rank"], "title": c["title"], "category": c.get("category"), "cost": c.get("cost"),
            "status": s.status if s else "sin_buscar", "n_results": s.n_results if s else None,
            "n_stores": len(stores), "n_closed": sum(1 for x in stores if x.get("status") in ("cerrada", "sin_dns")),
            "n_shopify_seen": sum(1 for x in stores if x.get("platform") == "shopify"),
            "n_pixel_seen": sum(1 for x in stores if x.get("meta")),
            "block": block,
        })
        for x in allc:
            if x["match"] in ("mismo", "parecido"):
                review.append({"rank": c["rank"], "ours": c["title"], "cost": c.get("cost"), "match": x["match"],
                               "domain": x["domain"], "theirs": x["title"], "price": x["price"],
                               "currency": x["currency"], "cos": x["title_cos"], "ham": x["phash_hamming"],
                               "meta": x["has_meta_pixel"], "tiktok": x["has_tiktok_pixel"], "url": x["url"]})
    measured = [r for r in rows if r["block"]]
    with_comp = [r for r in measured if r["block"]["n_competitors"] > 0]
    with_shop = [r for r in measured if r["block"]["n_shopify"] > 0]
    with_meta = [r for r in measured if r["block"]["n_meta_pixel"] > 0]
    ratios = [r["block"]["price_median"] / r["cost"] for r in with_comp if r["cost"]]
    labels = {}
    for r in measured:
        lab = (r["block"]["pricing"] or {}).get("label")
        labels[lab] = labels.get(lab, 0) + 1
    tot_stores = sum(r["n_stores"] for r in rows)
    tot_shop = sum(r["n_shopify_seen"] for r in rows)
    tot_pix = sum(r["n_pixel_seen"] for r in rows)
    tot_closed = sum(r["n_closed"] for r in rows)

    def q(xs, p):
        xs = sorted(xs)
        return xs[min(len(xs) - 1, int(p * (len(xs) - 1) + 0.5))] if xs else None

    L = [f"# Medición comp-v0 — {len(rows)} candidatos", "",
         f"Generado por `scripts/analysis/competencia_medicion.py` desde `{o.candidates}`.", "",
         "## Resumen", "",
         f"- Buscados (`ok`): **{len(measured)}** de {len(rows)}.",
         f"- Con al menos un competidor del **mismo** producto en COP: **{len(with_comp)}** "
         f"({len(with_comp) / max(1, len(measured)):.0%}); con competidor **Shopify**: **{len(with_shop)}**; "
         f"con competidor con píxel de Meta: **{len(with_meta)}**.",
         f"- Sin competidores hallados: **{len(measured) - len(with_comp)}**.",
         f"- Tiendas visitadas: {tot_stores} (Shopify {tot_shop}, con píxel de Meta {tot_pix}); cerradas o sin DNS: "
         f"{tot_closed}.",
         f"- Precio mediano de la competencia / costo Dropi: mediana **{median(ratios):.2f}×**, p25 "
         f"{q(ratios, .25):.2f}×, p75 {q(ratios, .75):.2f}× (n = {len(ratios)})." if ratios else
         "- Precio de la competencia / costo: sin datos.",
         f"- Etiqueta del precio sugerido: {labels}.", "",
         "## Por producto", "",
         "| # | Producto | Categoría | Costo | Tiendas vistas (Shopify / píxel / cerradas) | Competidores (Shopify, píxel Meta) "
         "| Precio competencia | Sugerido | Margen | Etiqueta |",
         "|---|---|---|---|---|---|---|---|---|---|"]
    for r in rows:
        b = r["block"]
        if not b:
            L.append(f"| {r['rank']} | {r['title'][:45]} | {r['category']} | {money(r['cost'])} | — | {r['status']} "
                     f"| — | — | — | — |")
            continue
        p = b["pricing"] or {}
        rng = "—" if not b["n_competitors"] else (money(b["price_min"]) if b["price_min"] == b["price_max"]
                                                  else f"{money(b['price_min'])}–{money(b['price_max'])}")
        L.append(f"| {r['rank']} | {r['title'][:45]} | {r['category']} | {money(r['cost'])} | {r['n_stores']} "
                 f"({r['n_shopify_seen']} / {r['n_pixel_seen']} / {r['n_closed']}) | {b['n_competitors']} "
                 f"({b['n_shopify']}, {b['n_meta_pixel']}) | {rng} | {money(p.get('suggested_price'))} | "
                 f"{(p.get('margin_pct') or 0):.0%} | {p.get('label')} |")
    L += ["", "## Coincidencias para revisar a ojo (mismo / parecido)", "",
          "| # | Nuestro | Tienda | Su título | Precio | cos | pHash | Meta | TikTok | Clase |",
          "|---|---|---|---|---|---|---|---|---|---|"]
    for x in sorted(review, key=lambda x: (x["rank"], -(x["cos"] or 0))):
        L.append(f"| {x['rank']} | {x['ours'][:35]} | [{x['domain']}]({x['url']}) | {(x['theirs'] or '')[:50]} | "
                 f"{money(x['price'])} {x['currency'] or ''} | {x['cos']} | {x['ham'] if x['ham'] is not None else '—'} | "
                 f"{'sí' if x['meta'] else 'no' if x['meta'] is False else '—'} | "
                 f"{'sí' if x['tiktok'] else 'no' if x['tiktok'] is False else '—'} | {x['match']} |")
    Path(o.out).write_text("\n".join(L) + "\n", encoding="utf-8")
    if o.json:
        Path(o.json).write_text(json.dumps({"rows": rows, "review": review}, ensure_ascii=False, indent=1,
                                           default=str), encoding="utf-8")
    print("\n".join(L[:14]))


if __name__ == "__main__":
    main()
