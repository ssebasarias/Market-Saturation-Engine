"""Señal 5 (categoría y público): tabla de afinidad con el dropshipping por categoría de Dropi, justificada con datos
(agente-senales, 2026-09-30). Genera el archivo de parámetros de ``vend-v1`` que lee ``score_sellability``.

Dos tasas medidas por categoría, las dos «indicios de venta en Dropi»:
- inventario privado: parte de los clústeres de ``cv2.8`` con 1 ≤ k ≤ 4 que tienen algún dropshipper con inventario
  privado del producto (``winners_v2.demand_users > 0``; ``12-afinidad-entrada.sql``);
- rotación de stock: parte de los productos medibles (≥ 2 observaciones separadas ≥ 6 h entre el 25 y el 30 de
  septiembre) con alguna baja de stock (``analizar_rotacion.py --per-product``).

Cada tasa se encoge hacia la global con ``A`` pseudo-observaciones (categorías pequeñas → cerca de 1) y se divide
por la global; la afinidad es la media geométrica de las dos razones. «Público» (B2B): el mismo cálculo por
``type_kind`` de ``tipo-v2`` da el factor de los insumos y repuestos.

Uso: py afinidad_categoria.py 12-afinidad-entrada.txt rot_por_producto.csv 09-categoria-inventario-privado.txt \
        --out ../../../saturation_engine/services/sellability_params/vend-v1.json > 13-afinidad.md
"""
from __future__ import annotations

import argparse
import json
import math
import sys

import pandas as pd

A_PSEUDO = 300.0
AFF_LO, AFF_HI = 0.5, 1.5


def shrink_ratio(n_pos: float, n: float, g: float, a: float = A_PSEUDO) -> float:
    return ((n_pos + a * g) / (n + a)) / g if g > 0 else 1.0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("entrada")
    ap.add_argument("por_producto")
    ap.add_argument("tipo_txt", help="09-categoria-inventario-privado.txt (tabla por type_kind al final)")
    ap.add_argument("--out", required=True)
    args = ap.parse_args()

    lines = [ln.rstrip() for ln in open(args.entrada, encoding="utf-8") if not ln.startswith("--")]
    lines = [ln.rstrip() if ln.strip() else "" for ln in lines]
    lines = [ln if not ln.startswith("|") else " " + ln for ln in lines]
    head, body = lines[0].split(" | "), [ln.split(" | ") for ln in lines[1:] if ln.strip()]
    cat = pd.DataFrame(body, columns=head)
    for c in head[1:]:
        cat[c] = pd.to_numeric(cat[c])
    cat["categoria"] = cat["categoria"].astype(str).str.strip()
    g_ppi = cat.n_inv_privado.sum() / cat.clusters.sum()

    pp = pd.read_csv(args.por_producto, keep_default_na=False, na_values=[""])
    pp = pp[pp["cluster_id"].notna()].copy()  # solo productos de algún clúster PRODUCT de cv2.8
    pp["categoria"] = pp["categoria"].fillna("").astype(str).str.strip()
    g_drop = pp.baja_any.mean()
    drop = pp.groupby("categoria").agg(productos=("baja_any", "size"), n_baja=("baja_any", "sum"))

    rows = []
    for _, r in cat.iterrows():
        c = r.categoria
        d = drop.loc[c] if c in drop.index else None
        rp = shrink_ratio(r.n_inv_privado, r.clusters, g_ppi)
        rd = shrink_ratio(d.n_baja, d.productos, g_drop) if d is not None else 1.0
        aff = math.sqrt(rp * rd)
        rows.append({"categoria": c, "clusters": int(r.clusters), "pct_inv_privado": 100 * r.n_inv_privado / r.clusters,
                     "productos_medibles": int(d.productos) if d is not None else 0,
                     "pct_baja": 100 * d.n_baja / d.productos if d is not None and d.productos else float("nan"),
                     "razon_inv_privado": rp, "razon_baja": rd, "afinidad": aff,
                     "entregables": int(r.entregables)})
    t = pd.DataFrame(rows).sort_values("afinidad", ascending=False)

    # Público B2B: factor por type_kind (tipo-v2) con las mismas dos tasas.
    tipo_lines = open(args.tipo_txt, encoding="utf-8").read().split("type_kind | clusters")[1].splitlines()[1:]
    tipo = {}
    for ln in tipo_lines:
        parts = [p.strip() for p in ln.split("|")]
        if len(parts) == 4 and parts[1].isdigit():
            tipo[parts[0]] = (int(parts[1]), float(parts[2]) / 100.0)
    tk_drop = pp.groupby(pp["type_kind"].fillna("")).agg(n=("baja_any", "size"), b=("baja_any", "sum"))
    factors = {}
    for tk in ("hero", "catalog", "insumo"):
        n_cl, rate = tipo[tk]
        rp = shrink_ratio(rate * n_cl, n_cl, g_ppi)
        rd = shrink_ratio(tk_drop.loc[tk].b, tk_drop.loc[tk].n, g_drop) if tk in tk_drop.index else 1.0
        factors[tk] = {"clusters": n_cl, "pct_inv_privado": 100 * rate, "razon_inv_privado": rp,
                       "productos_medibles": int(tk_drop.loc[tk].n) if tk in tk_drop.index else 0,
                       "pct_baja": 100 * tk_drop.loc[tk].b / tk_drop.loc[tk].n if tk in tk_drop.index else None,
                       "razon_baja": rd, "factor": math.sqrt(rp * rd)}

    print("# Afinidad por categoría con el dropshipping (vend-v1)\n")
    print(f"Global: inventario privado {100 * g_ppi:.2f} % de los clústeres con 1 ≤ k ≤ 4 de cv2.8; alguna baja de "
          f"stock {100 * g_drop:.2f} % de los productos medibles. Encogimiento A = {A_PSEUDO:.0f}. Puntaje de "
          f"categoría = clip((afinidad − {AFF_LO}) / ({AFF_HI} − {AFF_LO}), 0, 1).\n")
    print("| categoría | clústeres k 1–4 | % inv. privado | productos medibles | % con baja | razón inv. | razón baja | "
          "afinidad | puntaje | entregables |")
    print("|---|---|---|---|---|---|---|---|---|---|")
    for _, r in t.iterrows():
        s = min(1.0, max(0.0, (r.afinidad - AFF_LO) / (AFF_HI - AFF_LO)))
        pb = "—" if math.isnan(r.pct_baja) else f"{r.pct_baja:.1f} %"
        print(f"| {r.categoria or '(sin categoría)'} | {r.clusters:,} | {r.pct_inv_privado:.2f} % | "
              f"{r.productos_medibles:,} | {pb} | {r.razon_inv_privado:.2f} | {r.razon_baja:.2f} | {r.afinidad:.2f} | "
              f"{s:.2f} | {r.entregables:,} |")
    print("\n## Público (tipo-v2)\n")
    print("| type_kind | clústeres k 1–4 | % inv. privado | productos medibles | % con baja | factor |")
    print("|---|---|---|---|---|---|")
    for tk, f in factors.items():
        print(f"| {tk} | {f['clusters']:,} | {f['pct_inv_privado']:.2f} % | {f['productos_medibles']:,} | "
              f"{f['pct_baja']:.1f} % | {f['factor']:.2f} |")

    params = {
        "version": "vend-v1",
        "fuente": "docs/evidencia/2026-09-30-senales-vendibilidad.md (afinidad_categoria.py)",
        "global": {"inv_privado": round(g_ppi, 5), "baja_stock": round(g_drop, 5)},
        "afinidad_lo": AFF_LO, "afinidad_hi": AFF_HI,
        "afinidad_categoria": {r.categoria: round(r.afinidad, 3) for _, r in t.iterrows()},
        "factor_publico": {"insumo": round(factors["insumo"]["factor"], 3)},
        "info_tipo": {tk: round(f["factor"], 3) for tk, f in factors.items()},
    }
    with open(args.out, "w", encoding="utf-8") as fh:
        json.dump(params, fh, ensure_ascii=False, indent=1, sort_keys=False)
        fh.write("\n")
    print(f"\nParámetros escritos en `{args.out}`.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
