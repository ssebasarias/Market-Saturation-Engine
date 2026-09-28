"""Exporta la lista de ganadores de un build para el dropshipper tester (D-235): ``ganadores.csv``, ``ganadores.md`` y
``hoja-de-etiquetado.md``. Solo lectura.

    py scripts/export_winners_for_tester.py --build cv2.3 --top 100 --deliverable-only \
        --out docs/evidencia/tester/cv2.3/

Orden: con ``--deliverable-only``, los candidatos entregables por ``rank_v2``; sin él, todos los candidatos por
``winner_score_v2`` (los excluidos por la compuerta llevan «entregable = no» y la regla; sirven de grupo de control).
Si el build no tiene las columnas de ranking-v2 escritas, se calculan en memoria con ``RANKINGS['ranking-v2']`` y el
encabezado lo dice. Sin datos personales de terceros: ni nombres ni teléfonos de proveedores, ni descripciones; en los
títulos se enmascaran correos y series de ≥ 7 dígitos.
"""

from __future__ import annotations

import argparse
import csv
import os
import subprocess
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from saturation_engine.console import utf8_stdio  # noqa: E402

utf8_stdio()
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

import django  # noqa: E402

django.setup()

from saturation_engine.models import WinnerV2  # noqa: E402
from saturation_engine.services.winners_v2 import ranking as rk  # noqa: E402
from saturation_engine.services.winners_v2 import tester_export as te  # noqa: E402
from saturation_engine.services.winners_v2 import vigencia as vg  # noqa: E402

LABELING_SHEET = """# Hoja de etiquetado — lista de ganadores

1. Cada fila es un **producto** que, en el catálogo de Dropi que hemos leído, **vimos** vender como mucho a 2 proveedores (poca competencia observada: puede haber más que no vimos). Tu trabajo: decir si lo venderías.
2. **Foto** y **Dropi** abren la foto principal y la ficha del producto en Dropi (necesitas tu sesión de Dropi).
3. **Costo** es lo que cobra el proveedor (lo que pagarías tú); **posición de precio** dice cuántos productos parecidos de otros proveedores cuestan menos (0 % = el más barato de su tipo) y su mediana. El **sugerido** y la **«ganancia»** (sugerido − costo) los pone el proveedor y **no están verificados**: no son el precio de mercado; juzga tú a cuánto se vende.
4. **Proveedores observados (cuentas)**: cuántos proveedores distintos vimos vendiéndolo en nuestro catálogo (y cuántas cuentas de Dropi hay detrás); no es una verificación. **P(≤2)** es la probabilidad estimada de que de verdad sean ≤ 2; **revisión de parecidos** dice si se revisaron los productos parecidos de otros proveedores (`revisado`) o quedan dudas (`pendiente` / `sin revisar`), y entre paréntesis quién los revisó: `claude` (el anotador Claude miró fotos y títulos de sus parecidos), `juez`/`judge`, `scorer` (solo un modelo de probabilidad), `mixed` (varios) o `none` (no tenía parecidos dudosos).
5. **Tipo** (SIMPLE / VARIABLE con tallas o colores), **stock** (unidades en bodega) y **fotos** describen el listado.
6. En **veredicto del tester** escribe una sola palabra: `ganador`, `no ganador` o `duda`.
7. `ganador`: lo lanzarías con anuncios hoy (hay demanda, el precio da para pautar, se puede mostrar en un video, el proveedor parece serio).
8. `no ganador`: no lo lanzarías; `duda`: te falta información (p. ej. no se ve bien qué es o no conoces el nicho).
9. En **comentario** di **por qué** en pocas palabras (p. ej. «muy visto en TikTok», «el precio no da para pauta», «réplica de marca», «estacional», «hay muchos vendedores fuera de Dropi»).
10. Si ves el mismo producto con otro nombre en Dropi (más proveedores de los que vimos), anótalo en el comentario con el enlace: es el error que más nos importa encontrar.
"""


def _git(*args) -> str:
    try:
        return subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True, text=True).stdout.strip()
    except OSError:
        return "?"


def _cop(x) -> str:
    return "—" if x is None else f"{float(x):,.0f}"


def _md(text) -> str:
    return str(text).replace("|", "/").replace("\n", " ")


def _basis_counts(rows) -> str:
    from collections import Counter

    c = Counter(r.review_text for r in rows)
    return ", ".join(f"{k} {n}" for k, n in sorted(c.items(), key=lambda kv: (-kv[1], kv[0]))) or "—"


def collect(build: str, top: int, deliverable_only: bool):
    """(rows, source): the tester rows and where the ranking came from.

    H-544 / D-565…D-569 (agente-vigencia, propuesta): los ``sin_ver_censo`` (representante del clúster sin ver por
    el censo ``deep`` desde el corte de ``vig-v1``, ≈ 60 % ya no existe en Dropi) se excluyen de la lista del
    tester — nunca se le entrega un producto que probablemente ya no se puede comprar. Las filas ``vista`` y las
    de un build sin ``mark_vigencia`` (``vigencia`` NULL) se mantienen (``vg.keep_q``).
    """
    raw = list(WinnerV2.objects.filter(build_version=build, is_candidate=True).filter(vg.keep_q()).values_list(
        "cluster_id", "p_low_saturation", "verification_status", "rank", "rank_v2", "is_deliverable",
        "winner_score_v2", "ranking_breakdown", "ranking_version", "breakdown"))
    if not raw:
        raise SystemExit(f"el build {build!r} no tiene candidatos vigentes en winners_v2")
    persisted = any(r[8] for r in raw)
    cfg = rk.get_ranking(rk.RANKING_V2)
    feats = rk.load_value_features(build, [r[0] for r in raw], cfg)
    if persisted:
        source = f"columnas persistidas ({sorted({r[8] for r in raw if r[8]})[0]})"
        info = {r[0]: dict(p_low=r[1], status=r[2], rank=r[3], rank_v2=r[4], deliverable=r[5], score=r[6],
                           failed=((r[7] or {}).get("gate") or {}).get("failed") or []) for r in raw}
    else:
        source = "calculado en memoria con ranking-v2 (el build no tiene las columnas escritas)"
        rows = rk.rank_build([rk.RankInput(r[0], True, r[1]) for r in raw], feats, cfg)
        by = {x.cluster_id: x for x in rows}
        info = {r[0]: dict(p_low=r[1], status=r[2], rank=r[3], rank_v2=by[r[0]].rank_v2,
                           deliverable=by[r[0]].is_deliverable, score=by[r[0]].winner_score_v2,
                           failed=by[r[0]].breakdown.get("gate", {}).get("failed", [])) for r in raw}
    basis = {r[0]: te.basis_of(r[9]) for r in raw}  # D-321: judge / scorer / claude / mixed / none
    # ranking-v4 (D-474): the price position the persisted ranking looked at (None for v1–v3)
    price = {r[0]: te.price_position_of(r[7]) for r in raw}
    version = {r[0]: r[8] for r in raw}
    winners = [te.WinnerInfo(c, v["p_low"], v["status"], v["rank"], v["rank_v2"], v["deliverable"],
                             tuple(v["failed"]), *basis[c], price=price[c], ranking_version=version[c])
               for c, v in info.items()]
    if deliverable_only:
        ordered = te.order_winners(winners, deliverable_only=True)
    else:
        def key(w):
            f = feats.get(w.cluster_id)
            return (-(info[w.cluster_id]["score"] or 0.0), -(w.p_low or 0.0),
                    (f.min_product_id if f else None) or 0, w.cluster_id)
        ordered = sorted(winners, key=key)
    chosen = ordered[:top]
    pids = [x.product_id for w in chosen if (f := feats.get(w.cluster_id)) for x in f.listings]
    private = te.load_private_inventory(pids)  # E7 / H-281: counts only, never the users' names
    return te.tester_rows(chosen, feats, private), source, len(raw), sum(1 for w in winners if w.is_deliverable)


def write_outputs(out: Path, build: str, rows, source: str, n_cands: int, n_deliv: int, cmd: str,
                  deliverable_only: bool) -> None:
    out.mkdir(parents=True, exist_ok=True)
    with open(out / "ganadores.csv", "w", encoding="utf-8-sig", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=te.CSV_COLUMNS)
        w.writeheader()
        for r in rows:
            w.writerow(r.as_csv())
    L = [f"# Ganadores de `{build}` para el tester", "",
         f"- Generado: {datetime.now():%Y-%m-%d %H:%M} (hora local) con `{cmd}` (rama `{_git('branch', '--show-current')}`, "
         f"commit `{_git('rev-parse', '--short', 'HEAD')}`).",
         f"- Lista: {'solo candidatos **entregables** (compuerta de valor) por `rank_v2`' if deliverable_only else 'todos los candidatos por `winner_score_v2` (con los excluidos por la compuerta como control)'}; "
         f"{len(rows)} filas de {n_deliv:,} entregables / {n_cands:,} candidatos. Orden: {source}.",
         "- Cómo responder: [hoja-de-etiquetado.md](hoja-de-etiquetado.md). La misma tabla en `ganadores.csv` "
         "(UTF-8, se abre en Excel / Sheets) para rellenar las dos últimas columnas.",
         "- Precios en COP. **Costo** = lo que cobra el proveedor; **posición de precio** = qué parte de los productos "
         "parecidos de otros proveedores (vecinos de título, `ranking-v4`) cuesta menos (0 % = el más barato de su tipo) "
         "y su mediana. **Sugerido y «ganancia» (sugerido − costo) son del proveedor y no están verificados** (D-474): no "
         "se usan para ordenar ni filtrar con `ranking-v4`.",
         "- «prov. observados (cuentas)» = proveedores distintos (identidades) y cuentas de Dropi que **vimos** entre los "
         "listados vendibles de hoy (no es una verificación, D-464); P(≤2) = probabilidad de que lo vendan ≤ 2 "
         "proveedores; revisión de parecidos = si se revisaron sus parecidos de otros proveedores y quién "
         "(claude / judge / scorer / mixed / none).",
         f"- Revisión de parecidos en estas filas: {_basis_counts(rows)}.",
         "- Se excluyen los candidatos cuyo representante el censo `deep` del scraper no vio desde el corte de "
         "`vig-v1` (H-544): en una muestra por ID en Dropi, ≈ 60 % de esos ya no existía.",
         "- «inv. privado» = entradas de `private_product_inventories` de los listados vendibles del clúster (usuarios "
         "distintos del proveedor y unidades; «rep.» = las del listado representativo si difieren). Interpretación **no "
         "confirmada** con Dropi (H-281): stock que un dropshipper separó para vender él; posible señal de demanda. "
         f"{sum(1 for r in rows if r.private_cluster.entries)} de las {len(rows)} filas lo tienen.", ""]
    header = ["nº", "título", "foto", "costo · posición de precio", "sugerido del proveedor, no verificado / «ganancia»",
              "prov. observados (cuentas)", "P(≤2)", "revisión de parecidos", "tipo", "stock", "inv. privado", "Dropi",
              "veredicto del tester", "comentario"]
    L += ["| " + " | ".join(header) + " |", "|" + "|".join(["---:"] + ["---"] * (len(header) - 1)) + "|"]
    for r in rows:
        margin = "—" if r.margin_abs is None else (
            f"{_cop(r.margin_abs)}" + ("" if r.margin_rel is None else f" ({100 * r.margin_rel:.0f} %)"))
        typ = r.product_type + (f" ({r.n_variations} var.)" if r.n_variations else "")
        gate = "" if deliverable_only or r.is_deliverable else f" — excluido: {', '.join(r.gate_failed)}"
        L.append("| " + " | ".join([
            str(r.n), _md(r.title) + gate, f"[foto]({te.md_url(r.image_url)})" if r.image_url else "—",
            f"{_cop(r.sale_price)} · {te.price_position_text(r.price)}", f"{_cop(r.suggested_price)} / {margin}",
            f"{r.n_identities} ({r.n_accounts})",
            "—" if r.p_low is None else f"{r.p_low:.3f}", r.review_text, typ, _cop(r.stock),
            te.private_inventory_text(r.private_cluster, r.private_rep),
            f"[ver]({te.md_url(r.dropi_link)})" if r.dropi_link else "—", "", ""]) + " |")
    L.append("")
    (out / "ganadores.md").write_text("\n".join(L), encoding="utf-8")
    (out / "hoja-de-etiquetado.md").write_text(LABELING_SHEET, encoding="utf-8")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--build", required=True)
    ap.add_argument("--top", type=int, default=100)
    ap.add_argument("--deliverable-only", action="store_true")
    ap.add_argument("--out", required=True, help="output directory (docs/evidencia/tester/<build>/)")
    args = ap.parse_args(argv)
    rows, source, n_cands, n_deliv = collect(args.build, args.top, args.deliverable_only)
    cmd = (f"py scripts/export_winners_for_tester.py --build {args.build} --top {args.top}"
           f"{' --deliverable-only' if args.deliverable_only else ''} --out {args.out}")
    write_outputs(Path(args.out), args.build, rows, source, n_cands, n_deliv, cmd, args.deliverable_only)
    print(f"{len(rows)} filas → {Path(args.out) / 'ganadores.csv'}, ganadores.md, hoja-de-etiquetado.md ({source})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
