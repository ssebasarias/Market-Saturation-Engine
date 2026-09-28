"""Informe de ranking-v2 (D-230…D-239): qué hay en la cabeza de la lista de ganadores, qué excluye la compuerta de
valor y cómo cambia el orden. Solo lectura: calcula la compuerta y el orden en memoria con la configuración de
``winners_v2/ranking.py``; no escribe ``winners_v2``.

    py scripts/ranking_report.py --build cv2.7 --out docs/evidencia/ranking-v2/informe-cv2.7.md
    py scripts/ranking_report.py --build cv2.3 --ranking ranking-v2 --all-builds --top 50 --out ...

``--ranking ranking-v1|ranking-v2|ranking-v2m|ranking-v3`` elige la compuerta (H-375). Sin la opción se usa la que el build tiene
registrada en ``winners_v2.ranking_version`` (la de ``score_winners_v2 --ranking``); si el build no registra ninguna
(se puntuó con ``ranking-v1``, que no tiene compuerta) o se pide ``ranking-v1``, el informe calcula ``ranking-v2`` como
referencia frente al orden v1, que era el uso original del script. La versión usada y su origen se imprimen y quedan
en la cabecera del informe.

Las cifras de precio, stock y fotos salen de los listados **de hoy** (el loader actualiza ``products``), no de la foto
del momento en que se construyó el build.
"""

from __future__ import annotations

import argparse
import json
import os
import random
import statistics
import subprocess
import sys
import time
from collections import Counter
from datetime import datetime
from pathlib import Path
from typing import NamedTuple

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from saturation_engine.console import utf8_stdio  # noqa: E402

utf8_stdio()
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

import django  # noqa: E402

django.setup()

from django.conf import settings  # noqa: E402
from django.db import connection  # noqa: E402

from saturation_engine.models import WinnerV2  # noqa: E402
from saturation_engine.services.winners_v2 import ranking as rk  # noqa: E402
from saturation_engine.services.winners_v2.tester_export import link_url, mask_personal, md_url  # noqa: E402

SIGNAL_CODES = {"variable": "Va", "verified_supplier": "Ve", "photos": "Fo", "stock": "St", "demand": "De"}
QUALITY_PRICE = 30000.0
QUALITY_MARGIN = 0.40
SAMPLE_SEED = 20260925


# ── formatting ───────────────────────────────────────────────────────────────
def cell(x) -> str:
    if x is None:
        return "—"
    if isinstance(x, bool):
        return "sí" if x else "no"
    if isinstance(x, int):
        return f"{x:,}"
    if isinstance(x, float):
        if x.is_integer() and abs(x) < 10:
            return f"{int(x)}"
        return f"{x:,.3f}" if abs(x) < 10 else f"{x:,.0f}"
    return str(x).replace("|", "/").replace("\n", " ")


def table(header, rows, left=1) -> list[str]:
    out = ["| " + " | ".join(header) + " |",
           "|" + "|".join("---" if i < left else "---:" for i in range(len(header))) + "|"]
    return out + ["| " + " | ".join(cell(x) for x in r) + " |" for r in rows] + [""]


def pct(xs, p):
    xs = sorted(x for x in xs if x is not None)
    if not xs:
        return None
    k = (len(xs) - 1) * p / 100.0
    lo, hi = int(k), min(int(k) + 1, len(xs) - 1)
    return xs[lo] + (xs[hi] - xs[lo]) * (k - lo)


def share(items, pred) -> str:
    items = list(items)
    if not items:
        return "—"
    n = sum(1 for x in items if pred(x))
    return f"{100 * n / len(items):.1f} % ({n:,})"


def med(xs):
    xs = [x for x in xs if x is not None]
    return statistics.median(xs) if xs else None


def cop(x) -> str:
    return "—" if x is None else f"{x:,.0f}"


def title_of(f: rk.ValueFeatures | None, width: int = 60) -> str:
    t = mask_personal((f.canonical_title if f else None) or "")
    return (t[: width - 1] + "…") if len(t) > width else t


def photo_link(url: str | None) -> str:
    url = md_url(link_url(url))
    return f"[foto]({url})" if url else "—"


# ── data ─────────────────────────────────────────────────────────────────────
def _rows(sql, params=None):
    with connection.cursor() as cur:
        cur.execute(sql, params or [])
        return cur.fetchall()


def catalogue_reference() -> dict:
    (n, ratio), = [(r[0], r[1]) for r in _rows(
        """SELECT count(*), percentile_cont(ARRAY[0.05,0.10,0.25,0.50,0.75,0.90,0.95,0.99])
                             WITHIN GROUP (ORDER BY suggested_price / sale_price)
           FROM products WHERE is_active AND listing_kind = 'PRODUCT' AND sale_price >= 1000
                          AND suggested_price >= 1000""")]
    plans = _rows("SELECT COALESCE(plan_name, '(vacío)'), count(*) FROM suppliers GROUP BY 1 ORDER BY 2 DESC LIMIT 6")
    n_sup = _rows("SELECT count(*), count(*) FILTER (WHERE user_verified) FROM suppliers")[0]
    hyg = _rows("SELECT count(*) FILTER (WHERE hygiene_version IS NULL), count(*) FROM products")[0]
    return {"n_listings": n, "markup_pcts": dict(zip((5, 10, 25, 50, 75, 90, 95, 99), ratio)), "plans": plans,
            "n_suppliers": n_sup[0], "n_verified": n_sup[1], "hygiene_null": hyg[0], "n_products": hyg[1]}


RANKING_CHOICES = (rk.RANKING_V1, rk.RANKING_V2, rk.RANKING_V2M, rk.RANKING_V3, rk.RANKING_V4, rk.RANKING_V4F)


class RankingChoice(NamedTuple):
    """Which gate the report computes and why (H-375). A NamedTuple, not a dataclass: the tests load this script with
    ``spec_from_file_location`` and a dataclass needs its module in ``sys.modules``."""

    requested: str          # --ranking, or the registered one, or ranking-v1 when the build has none
    gate: str               # the config actually computed (ranking-v1 has no gate → ranking-v2 as the reference)
    source: str             # "--ranking" | "winners_v2.ranking_version" | "sin ranking registrado"
    registered: dict        # {ranking_version: rows} persisted for the build (NULL rows not counted)

    @property
    def label(self) -> str:
        if self.requested == self.gate:
            return f"`{self.gate}` ({self.source})"
        return (f"`{self.gate}` como referencia: `{self.requested}` no tiene compuerta ({self.source})")


def registered_rankings(build: str) -> dict[str, int]:
    """``{ranking_version: rows}`` of ``winners_v2`` for ``build`` (rows with NULL ranking columns left out)."""
    return {v: n for v, n in _rows(
        "SELECT ranking_version, count(*) FROM winners_v2 WHERE build_version = %s AND ranking_version IS NOT NULL "
        "GROUP BY 1 ORDER BY 2 DESC, 1", [build])}


def resolve_ranking(build: str, requested: str | None = None) -> RankingChoice:
    """The ranking to report: ``requested`` if given, else the one the build registered (the most frequent
    ``ranking_version``), else ranking-v1. ranking-v1 has no gate, so ranking-v2 is computed as its reference."""
    if requested is not None and requested not in RANKING_CHOICES:
        raise ValueError(f"ranking desconocido {requested!r}; use {', '.join(RANKING_CHOICES)}")
    registered = registered_rankings(build)
    if requested:
        name, source = requested, "--ranking"
    elif registered:
        name, source = next(iter(registered)), "winners_v2.ranking_version"
    else:
        name, source = rk.RANKING_V1, "sin ranking registrado"
    gate = rk.RANKING_V2 if name == rk.RANKING_V1 else name
    rk.get_ranking(gate)  # ValueError on an unknown name
    return RankingChoice(requested=name, gate=gate, source=source, registered=registered)


def load(build: str, ranking: str = rk.RANKING_V2):
    wins = {c: (ic, r, p, st, n, sc, rv2, dl) for c, ic, r, p, st, n, sc, rv2, dl in WinnerV2.objects.filter(
        build_version=build).values_list("cluster_id", "is_candidate", "rank", "p_low_saturation",
                                         "verification_status", "n_suppliers", "winner_score", "rank_v2",
                                         "is_deliverable")}
    cands = sorted((c for c, v in wins.items() if v[0]), key=lambda c: wins[c][1] or 10**9)
    cfg = rk.get_ranking(ranking)
    if cfg is None:  # ranking-v1: no gate to compute
        raise ValueError("ranking-v1 no tiene compuerta; use resolve_ranking() para elegir la referencia")
    feats = rk.load_value_features(build, cands, cfg)
    # ranking-v3 only (D-468): the demand tie_break needs the private-inventory hint, one extra query for the
    # whole build (not per cluster); every other ranking ignores it.
    demand = rk.load_demand_features(build, cands) if ranking == rk.RANKING_V3 else None
    rows = rk.rank_build([rk.RankInput(c, True, wins[c][2]) for c in cands], feats, cfg, demand=demand)
    return wins, cands, feats, {r.cluster_id: r for r in rows}, cfg


# ── sections ─────────────────────────────────────────────────────────────────
def feature_table(groups: dict[str, list[rk.ValueFeatures]], wins: dict) -> list[str]:
    names = list(groups)
    def row(label, fn):
        return [label] + [fn(groups[n]) for n in names]
    P = lambda fs, attr, p: cop(pct([getattr(f, attr) for f in fs], p))  # noqa: E731
    lines = table(
        ["variable"] + names,
        [
            row("n", lambda fs: f"{len(fs):,}"),
            row("listado representativo `PRODUCT`", lambda fs: share(fs, lambda f: f.representative_kind == "PRODUCT")),
            row("precio de venta (proveedor) p10 / p20 / p50 / p90",
                lambda fs: f"{P(fs, 'sale_price', 10)} / {P(fs, 'sale_price', 20)} / {P(fs, 'sale_price', 50)} / "
                           f"{P(fs, 'sale_price', 90)}"),
            row("precio sugerido p50", lambda fs: P(fs, "suggested_price", 50)),
            row("sugerido / venta p50", lambda fs: cell(med([f.markup for f in fs]))),
            row("sugerido / venta > 3.2 (p95 del catálogo)", lambda fs: share(fs, lambda f: (f.markup or 0) > 3.2)),
            row("margen relativo p50", lambda fs: cell(med([f.margin_rel for f in fs]))),
            row("margen relativo < 0.20", lambda fs: share(fs, lambda f: f.margin_rel is not None and f.margin_rel < 0.2)),
            row("sin precio sugerido plausible", lambda fs: share(fs, lambda f: f.margin_rel is None)),
            row("margen absoluto p50 (COP)", lambda fs: P(fs, "margin_abs", 50)),
            row("margen acotado p50 / p95 (COP, sugerido ≤ 3.2 × venta)",
                lambda fs: f"{P(fs, 'margin_bounded', 50)} / {P(fs, 'margin_bounded', 95)}"),
            row("stock total p50", lambda fs: P(fs, "stock_total", 50)),
            row("stock total = 0", lambda fs: share(fs, lambda f: f.stock_total <= 0)),
            row("stock total ≥ 100", lambda fs: share(fs, lambda f: f.stock_total >= 100)),
            row("VARIABLE", lambda fs: share(fs, lambda f: "VARIABLE" in f.product_types)),
            row("VARIABLE con ≥ 2 variaciones", lambda fs: share(fs, lambda f: "VARIABLE" in f.product_types
                                                                   and f.max_variations >= 2)),
            row("COMBO", lambda fs: share(fs, lambda f: "COMBO" in f.product_types)),
            row("proveedor «SUPPLIER PREMIUM»", lambda fs: share(fs, lambda f: "SUPPLIER PREMIUM" in f.plans)),
            row("proveedor `user_verified`", lambda fs: share(fs, lambda f: f.any_verified)),
            row("fotos p50", lambda fs: P(fs, "max_photos", 50)),
            row("≥ 3 fotos", lambda fs: share(fs, lambda f: f.max_photos >= 3)),
            row("foto comprobada (hash OK hoy, o embedding sin descargas fallidas)",
                lambda fs: share(fs, lambda f: f.photo_status == rk.PHOTO_OK)),
            row("sin foto o foto rota", lambda fs: share(fs, lambda f: f.photo_status in (rk.PHOTO_NONE,
                                                                                          rk.PHOTO_BROKEN))),
            row("palabras informativas del título p50", lambda fs: cell(med([len(f.title_tokens) for f in fs]))),
            row("título ≤ 1 palabra informativa", lambda fs: share(fs, lambda f: len(f.title_tokens) <= 1)),
            row("título ≤ 2 palabras informativas", lambda fs: share(fs, lambda f: len(f.title_tokens) <= 2)),
            row("longitud del título p50 (caracteres)", lambda fs: cell(med([len(f.canonical_title or "")
                                                                            for f in fs]))),
            row("con concepto (`product_concepts`)", lambda fs: share(fs, lambda f: bool(f.has_concept))),
            row("concepto «no vendible»", lambda fs: share(fs, lambda f: f.concept_sellable is False)),
            row("1 listado vendible", lambda fs: share(fs, lambda f: f.n_listings == 1)),
            row("1 proveedor (`n_suppliers` del build)", lambda fs: share(fs, lambda f: wins[f.cluster_id][4] == 1)),
            row("más cuentas que identidades (sg-v1)", lambda fs: share(fs, lambda f: f.n_accounts > f.n_identities)),
            row("P(S ≤ 2) p50", lambda fs: cell(med([wins[f.cluster_id][2] for f in fs]))),
            row("VERIFIED", lambda fs: share(fs, lambda f: wins[f.cluster_id][3] == "VERIFIED")),
            row("product_id p50 (antigüedad)", lambda fs: cop(med([f.min_product_id for f in fs]))),
        ],
    )
    return lines


def gate_sensitivity(F: list[rk.ValueFeatures], cfg: dict) -> list[str]:
    g, name = cfg["gate"], cfg["version"]
    out = [f"Cada fila cambia **un** umbral y deja los demás en su valor de `{name}`; «excluidos por la regla» cuenta "
           "los candidatos que esa regla excluye (con cualquier otra), «entregables» el total que pasa la compuerta.", ""]
    rows = []
    def run(mod):
        c = json.loads(json.dumps(cfg))
        c["gate"].update(mod)
        res = [rk.value_gate(f, c) for f in F]
        return res
    for key, reason, values in (
        ("sale_price_min_cop", rk.REASON_PRICE, [10000.0, 15000.0, 17000.0, 20000.0, 30000.0]),
        ("margin_rel_min", rk.REASON_MARGIN, [0.10, 0.15, 0.20, 0.30, 0.40]),
        ("generic_title_max_tokens", rk.REASON_GENERIC, [0, 1, 2, 3]),
    ):
        for v in values:
            res = run({key: v})
            mark = f" ← {name}" if v == g[key] else ""
            rows.append([f"`{key}` = {v:g}{mark}", sum(1 for r in res if reason in r),
                         sum(1 for r in res if r == [reason]), sum(1 for r in res if not r)])
    return out + table(["umbral", "excluidos por la regla", "solo por la regla", "entregables"], rows)


def top_table_v1(cands, wins, feats, ranked, n) -> list[str]:
    rows = []
    for c in cands[:n]:
        f, r = feats.get(c), ranked.get(c)
        failed = r.breakdown["gate"]["failed"] if r else ["?"]
        rows.append([wins[c][1], title_of(f), cop(f.sale_price), cop(f.suggested_price), cop(f.margin_abs),
                     cell(f.margin_rel), f"{f.n_identities}/{f.n_accounts}", cell(wins[c][2]), cop(f.stock_total),
                     wins[c][3], ", ".join(failed) or "pasa", r.rank_v2 if r else None, photo_link(f.image_url)])
    return table(["rank v1", "título", "precio", "sugerido", "margen COP", "margen %", "prov./cuentas", "P(S≤2)",
                  "stock", "estado", "compuerta", "rank v2", "foto"], rows)


def top_table_v2(ranked, wins, feats, n) -> list[str]:
    rows = []
    top = sorted((r for r in ranked.values() if r.is_deliverable), key=lambda r: r.rank_v2)[:n]
    for r in top:
        f, o = feats[r.cluster_id], r.breakdown["order"]
        sig = "".join(SIGNAL_CODES[k] if v else "··" for k, v in o["signals"].items())
        rows.append([r.rank_v2, title_of(f), cop(f.sale_price), cop(f.suggested_price), cop(f.margin_abs),
                     cop(f.margin_bounded), cell(f.margin_rel), f"{f.n_identities}/{f.n_accounts}",
                     cell(wins[r.cluster_id][2]), cop(f.stock_total), wins[r.cluster_id][3],
                     # ranking-v4 (D-472 (a)): the value bucket is the price position, not the margin
                     f"{o['band']}·{o.get('margin_bucket', o.get('value_bucket'))}·{o['established']} {sig}",
                     wins[r.cluster_id][1],
                     photo_link(f.image_url)])
    return table(["rank v2", "título", "precio", "sugerido", "margen COP", "margen acotado", "margen %",
                  "prov./cuentas", "P(S≤2)", "stock", "estado", "banda·cubeta·señales", "rank v1", "foto"], rows)


def build_summary(build: str, requested: str | None = None) -> list | None:
    try:
        choice = resolve_ranking(build, requested)
        wins, cands, feats, ranked, cfg = load(build, choice.gate)
    except Exception as exc:  # a lab build without members, etc.
        return [build, "—", f"error: {exc}"]
    reasons = Counter(x for r in ranked.values() for x in r.breakdown["gate"]["failed"])
    deliv = sum(1 for r in ranked.values() if r.is_deliverable)
    top50 = cands[:50]
    top50_pass = sum(1 for c in top50 if ranked[c].is_deliverable)
    return [build, choice.gate, len(cands), deliv, f"{top50_pass}/{len(top50)}"] + \
        [reasons.get(k, 0) for k in rk.GATE_REASONS]


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--build", default="cv2.3")
    ap.add_argument("--ranking", choices=RANKING_CHOICES, default=None,
                    help="gate to compute (default: winners_v2.ranking_version of the build; ranking-v1 has no gate "
                         "and is reported against ranking-v2)")
    ap.add_argument("--top", type=int, default=50)
    ap.add_argument("--all-builds", action="store_true", help="add a summary of every build with candidates")
    ap.add_argument("--samples", type=int, default=30, help="seeded sample size of titles per token count")
    ap.add_argument("--out", default=None)
    args = ap.parse_args(argv)
    t0 = time.perf_counter()
    build = args.build
    choice = resolve_ranking(build, args.ranking)
    gate = choice.gate
    print(f"ranking: {choice.label}; registrado en el build: {choice.registered or 'ninguno'}", flush=True)
    wins, cands, feats, ranked, cfg = load(build, gate)
    F = [feats[c] for c in cands if c in feats]
    top = [feats[c] for c in cands[: args.top] if c in feats]
    quality = [f for f in F if (f.sale_price or 0) >= QUALITY_PRICE and (f.margin_rel or 0) >= QUALITY_MARGIN]
    deliverable = [feats[r.cluster_id] for r in ranked.values() if r.is_deliverable]
    ref = catalogue_reference()
    try:
        commit = subprocess.run(["git", "-C", str(ROOT), "rev-parse", "--short", "HEAD"], capture_output=True,
                                text=True).stdout.strip()
        branch = subprocess.run(["git", "-C", str(ROOT), "branch", "--show-current"], capture_output=True,
                                text=True).stdout.strip()
    except OSError:
        commit = branch = "?"
    db = settings.DATABASES["default"]
    L: list[str] = []
    registered = ", ".join(f"`{v}` en {n:,} filas" for v, n in choice.registered.items()) or "ninguno"
    L += [f"# {gate} sobre `{build}`: compuerta de valor y orden", "",
          f"- Generado: {datetime.now():%Y-%m-%d %H:%M} (hora local) por `scripts/ranking_report.py` "
          f"(rama `{branch}`, commit `{commit}`; BD `{db['NAME']}` en {db['HOST']}:{db['PORT']}).",
          f"- Comando: `py scripts/ranking_report.py --build {build}"
          f"{f' --ranking {args.ranking}' if args.ranking else ''} --top {args.top}"
          f"{' --all-builds' if args.all_builds else ''} --out <este archivo>`.",
          f"- **Ranking usado: {choice.label}.** Registrado en `winners_v2.ranking_version`: {registered}.",
          f"- Solo lectura: la compuerta y el orden se calculan en memoria con `RANKINGS['{gate}']` de "
          "`saturation_engine/services/winners_v2/ranking.py`. Precios, stock, fotos y proveedores son los de los "
          "listados **de hoy** en `products` (el loader los actualiza), no los del momento del build.",
          f"- Candidatos del build (`is_candidate`, orden v1 `rank`): **{len(cands):,}**.", ""]
    L += ["## 1. Referencia del catálogo", "",
          f"Listados activos `PRODUCT` con precio de venta y sugerido ≥ 1,000 COP: {ref['n_listings']:,}. Cociente "
          "sugerido / venta (lo que el proveedor sugiere cobrar sobre lo que cobra al dropshipper):", ""]
    L += table(["percentil"] + [f"p{p}" for p in ref["markup_pcts"]],
               [["sugerido / venta"] + [round(v, 3) for v in ref["markup_pcts"].values()]])
    mp = ref["markup_pcts"]
    L += [f"- **p25 = {mp[25]:.3f}** → margen relativo {1 - 1 / mp[25]:.3f}: el umbral `margin_rel_min = 0.20` "
          "excluye el cuartil inferior del catálogo.",
          f"- **p95 = {mp[95]:.3f}** → `markup_cap = 3.2`: el sugerido se cree hasta 3.2 × el precio del proveedor "
          "para el margen acotado.", "",
          f"Proveedores: {ref['n_suppliers']:,}; `user_verified` = sí en {ref['n_verified']:,}. Planes más "
          "frecuentes:", ""]
    L += table(["plan", "proveedores"], [[p, n] for p, n in ref["plans"]])
    L += [f"Productos sin `hygiene_version` (su `listing_kind` nunca se clasificó): {ref['hygiene_null']:,} de "
          f"{ref['n_products']:,}.", ""]
    L += [f"## 2. Distribución de los candidatos de `{build}`", "",
          f"Tres grupos: los **{len(top)} primeros** por el `rank` v1, **todos** los candidatos y el **grupo de valor** "
          f"(precio de venta ≥ {QUALITY_PRICE:,.0f} COP y margen relativo ≥ {QUALITY_MARGIN:.2f}). Porcentajes sobre "
          "cada grupo. Precios: mediana de los listados vendibles del clúster; margen relativo = `margin_est` "
          "(mediana de (sugerido − venta) / sugerido, precios < 1,000 y márgenes > 0.90 descartados); stock = "
          "`warehouse_product[].stock` + `variations[].stock`; fotos = filas de `product_images` (1 si solo hay la URL "
          "principal).", ""]
    L += feature_table({f"top-{len(top)} v1": top, "todos": F, "grupo de valor": quality,
                        f"entregables {gate}": deliverable}, wins)
    tm = [f.markup for f in top if f.markup]
    L += ["## 3. Qué tienen en común los primeros de v1", "",
          f"- **Sugerido inflado:** mediana sugerido / venta = {med(tm):.2f} en el top-{len(top)} frente a "
          f"{med([f.markup for f in F]):.2f} en todos los candidatos; {sum(1 for x in tm if x > 3.2)} de {len(tm)} "
          f"están por encima del p95 del catálogo ({mp[95]:.2f}) y "
          f"{sum(1 for x in tm if x > mp[99])} por encima del p99 ({mp[99]:.2f}). El `winner_score` v1 suma "
          "0.02 · margen relativo; con `P(S ≤ 2)` en su techo (0.9995) para miles de candidatos, ese término decide el "
          "orden, y el margen relativo más alto lo tienen los artículos baratos con un sugerido de 6–10 × (H-260).",
          f"- **Baratos:** precio de venta p50 = {cop(med([f.sale_price for f in top]))} COP (todos: "
          f"{cop(med([f.sale_price for f in F]))}; grupo de valor: {cop(med([f.sale_price for f in quality]))}).",
          f"- **Listados únicos:** {sum(1 for f in top if f.n_listings == 1)} de {len(top)} con un solo listado "
          f"vendible y {sum(1 for f in top if wins[f.cluster_id][4] == 1)} con un solo proveedor (H-214).",
          f"- **Pasan la compuerta:** {sum(1 for f in top if ranked[f.cluster_id].is_deliverable)} de {len(top)}.",
          f"- **Frente al grupo de valor** ({len(quality):,}): margen acotado p50 "
          f"{cop(med([f.margin_bounded for f in top]))} COP frente a {cop(med([f.margin_bounded for f in quality]))}; "
          f"sugerido / venta p50 {med(tm):.2f} frente a {med([f.markup for f in quality if f.markup]):.2f}. En señales "
          f"de listado el top-{len(top)} no es peor: VARIABLE {share(top, lambda f: 'VARIABLE' in f.product_types)} "
          f"frente a {share(quality, lambda f: 'VARIABLE' in f.product_types)}, ≥ 3 fotos "
          f"{share(top, lambda f: f.max_photos >= 3)} frente a {share(quality, lambda f: f.max_photos >= 3)}, "
          f"VERIFIED {share(top, lambda f: wins[f.cluster_id][3] == 'VERIFIED')} frente a "
          f"{share(quality, lambda f: wins[f.cluster_id][3] == 'VERIFIED')}. Lo que los separa es el valor por venta "
          "(precio y margen real), no la calidad del listado.", ""]
    L += ["## 4. Compuerta de valor", "",
          f"Umbrales (`{gate}`): `{json.dumps(cfg['gate'], ensure_ascii=False)}`.", ""]
    cnt_any = Counter(x for r in ranked.values() for x in r.breakdown["gate"]["failed"])
    cnt_only = Counter(r.breakdown["gate"]["failed"][0] for r in ranked.values()
                       if len(r.breakdown["gate"]["failed"]) == 1)
    L += table(["regla", "excluye (con otras)", "excluye solo ella"],
               [[f"`{k}` ({rk.REASON_LABELS[k]})", cnt_any.get(k, 0), cnt_only.get(k, 0)] for k in rk.GATE_REASONS])
    n_del = sum(1 for r in ranked.values() if r.is_deliverable)
    L += [f"**Entregables: {n_del:,} de {len(cands):,} candidatos ({100 * n_del / max(len(cands), 1):.1f} %).**", ""]
    L += ["### 4.1 Sensibilidad de los umbrales", ""] + gate_sensitivity(F, cfg)
    L += ["### 4.2 Títulos que excluiría la regla de título (muestra con semilla)", "",
          f"Candidatos que **solo** la regla de título excluiría con `generic_title_max_tokens = 2` (la propuesta del "
          f"encargo), por número de palabras informativas; muestra aleatoria con semilla {SAMPLE_SEED}. Sirve para "
          "leer a mano (D-232) si «2 palabras» significa «genérico».", ""]
    c2 = json.loads(json.dumps(cfg))
    c2["gate"]["generic_title_max_tokens"] = 2
    only_title = [f for f in F if rk.value_gate(f, c2) == [rk.REASON_GENERIC]]
    rnd = random.Random(SAMPLE_SEED)
    for n_tok in (0, 1, 2):
        grp = [f for f in only_title if len(f.title_tokens) == n_tok]
        sample = rnd.sample(grp, min(args.samples, len(grp)))
        L += [f"- **{n_tok} palabras** ({len(grp):,} candidatos): " +
              "; ".join(f"«{title_of(f, 45)}»" for f in sample), ""]
    L += ["## 5. Orden `winner_score_v2`", "",
          "`winner_score_v2 = banda + cubeta_margen / 10 + señales / 100 + fracción_margen / 10⁴` (lexicográfico, "
          "`docs/winners-v2.md` §12). Banda 5…1 = lfdr ≤ 0.01, 0.02, 0.05, 0.10, 0.20; cubeta 0…5 = margen acotado "
          "≥ 5k, 10k, 20k, 40k, 80k COP; señales 0…4 = VARIABLE con ≥ 2 variaciones (Va), proveedor verificado (Ve), "
          "≥ 3 fotos (Fo), stock ≥ 100 (St). Empates: P(S ≤ 2), luego el `product_id` más antiguo.", ""]
    D = [r for r in ranked.values() if r.is_deliverable]
    value_key = "value_bucket" if cfg["order"].get("value") == "price_position" else "margin_bucket"
    for key, label in (("band", "banda"), (value_key, "cubeta de valor"), ("established", "señales")):
        c = Counter(r.breakdown["order"].get(key) for r in D)
        L += table([label, "entregables"], [[k, c[k]] for k in sorted(c, reverse=True)])
    sig = Counter(k for r in D for k, v in r.breakdown["order"]["signals"].items() if v)
    L += table(["señal", "entregables con la señal"], [[k, sig.get(k, 0)] for k in
                                                      ("variable", "verified_supplier", "photos", "stock", "demand")
                                                      if k in sig or k != "demand"])
    ties = sum(1 for r in D if "tie_break" in r.breakdown["order"])
    L += [f"Empates de puntaje resueltos por el desempate: {ties:,} de {len(D):,}.", ""]
    top_v2 = sorted(D, key=lambda r: r.rank_v2)[: args.top]
    overlap = len({c for c in cands[: args.top]} & {r.cluster_id for r in top_v2})
    L += [f"Coinciden {overlap} clústeres entre el top-{args.top} v1 y el top-{args.top} v2.", ""]
    L += [f"## 6. Top-{args.top} antes (orden v1 `rank`)", "",
          "«prov./cuentas» = identidades `sg-v1` / cuentas entre los listados vendibles de hoy; «compuerta» = reglas que "
          "lo excluyen (o «pasa»).", ""]
    L += top_table_v1(cands, wins, feats, ranked, args.top)
    L += [f"## 7. Top-{args.top} después (`rank_v2`, solo entregables)", "",
          "«banda·cubeta·señales»: los tres niveles del orden y, en letras, las señales presentes (Va VARIABLE con "
          "≥ 2 variaciones, Ve proveedor "
          "verificado, Fo ≥ 3 fotos, St stock ≥ 100; «··» ausente).", ""]
    L += top_table_v2(ranked, wins, feats, args.top)
    persisted = sum(1 for v in wins.values() if v[7] is not None)
    L += ["## 8. Columnas persistidas", ""]
    if persisted:
        d_deliv = sum(1 for c, r in ranked.items() if wins[c][7] != r.is_deliverable)
        both = [(wins[c][6], r.rank_v2) for c, r in ranked.items() if wins[c][6] is not None and r.rank_v2 is not None]
        d_rank = [abs(a - b) for a, b in both if a != b]
        top_p = {c for c, r in ranked.items() if wins[c][6] is not None and wins[c][6] <= 100}
        top_m = {c for c, r in ranked.items() if r.rank_v2 is not None and r.rank_v2 <= 100}
        n_persisted_deliv = sum(1 for v in wins.values() if v[7])
        same = choice.registered.get(gate)
        L += [f"El build tiene las columnas de ranking escritas en {persisted:,} filas de `winners_v2` ({registered}); "
              f"entregables persistidos: **{n_persisted_deliv:,}**; recalculados aquí con `{gate}`: "
              f"**{sum(1 for r in ranked.values() if r.is_deliverable):,}**"
              f"{'' if same else f' (ojo: el build no registra `{gate}`, la comparación mezcla dos compuertas)'}. "
              f"Frente al cálculo de este informe (listados de este momento): `is_deliverable` difiere en {d_deliv:,} "
              f"candidatos; `rank_v2` difiere en {len(d_rank):,} de {len(both):,} entregables en ambos"
              f"{f' (máx. |Δ| = {max(d_rank):,}; un cambio arriba desplaza a todos los de abajo)' if d_rank else ''}; "
              f"el top-100 persistido y el recalculado comparten {len(top_p & top_m)} de 100. El loader y los hashes "
              "cambian `products` / `image_hashes` mientras tanto (H-265).", ""]
    else:
        L += ["El build no tiene columnas de ranking escritas (`score_winners_v2 --ranking ranking-v2m`).", ""]
    if args.all_builds:
        builds = [b for (b,) in _rows("SELECT DISTINCT build_version FROM winners_v2 WHERE is_candidate ORDER BY 1")]
        L += ["## 9. Todos los builds con candidatos", "",
              ("La misma compuerta sobre cada build (listados de hoy)." if args.ranking else
               "Cada build con la compuerta que registra (`ranking-v2` si no registra ninguna); listados de hoy."),
              ""]
        L += table(["build", "ranking", "candidatos", "entregables", "top-50 v1 que pasan"] + list(rk.GATE_REASONS),
                   [build_summary(b, args.ranking) for b in builds])
    L += [f"_Tiempo: {time.perf_counter() - t0:.1f} s._", ""]
    text = "\n".join(L)
    if args.out:
        Path(args.out).parent.mkdir(parents=True, exist_ok=True)
        Path(args.out).write_text(text, encoding="utf-8")
        print(f"escrito {args.out} (ranking {gate}; entregables "
              f"{sum(1 for r in ranked.values() if r.is_deliverable):,})")
    else:
        print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
