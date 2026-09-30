"""Señal 1, segunda parte (agente-senales, 2026-09-30): calidad de las bajas de stock y cobertura por clúster en cv2.8.

- ¿Las bajas son ventas o actualizaciones en bloque? Por proveedor y por pasada: si un proveedor baja el stock de
  muchos de sus productos en el mismo intervalo, es una carga o sincronización de inventario, no ventas sueltas.
- Concentración: qué parte de las bajas aportan los 10 / 50 proveedores con más bajas.
- Repetidos dentro de una misma pasada (< 6 h): cuánto cambia el stock en horas (ruido de corto plazo).
- Cobertura por clúster en los entregables de cv2.8: clústeres con algún miembro medible (≥ 2 observaciones separadas
  ≥ 6 h) y con alguna baja.

Uso: py analizar_rotacion_2.py --obs obs.csv.gz --por-producto rot_por_producto.csv --mapa mapa_cv28.txt
"""
from __future__ import annotations

import argparse
import sys

import numpy as np
import pandas as pd

from analizar_rotacion import MIN_GAP_H, load_obs, pct, table


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--obs", required=True)
    ap.add_argument("--por-producto", required=True)
    ap.add_argument("--mapa", required=True)
    args = ap.parse_args()

    df = load_obs(args.obs)
    d = df[["product_id", "supplier_id", "ts", "pasada", "stock", "relleno"]].copy()
    d["prev_pid"] = d.product_id.shift()
    d["prev_ts"] = d.ts.shift()
    d["prev_stock"] = d.stock.shift()
    d["prev_relleno"] = d.relleno.shift()
    d["prev_pasada"] = d.pasada.shift()
    d = d[(d.prev_pid == d.product_id) & d.stock.notna() & d.prev_stock.notna()]
    d["gap_h"] = (d.ts - d.prev_ts).dt.total_seconds() / 3600
    d["delta"] = d.stock - d.prev_stock
    d["ok"] = ~(d.relleno.astype(bool) | d.prev_relleno.astype(bool))

    print("# Rotación de stock (2): calidad de las bajas y cobertura por clúster\n")
    # ── repetidos de corto plazo ───────────────────────────────────────────────────────────────────────────
    short = d[(d.gap_h < MIN_GAP_H) & d.ok]
    print("## 1. Repetidos dentro de la misma pasada (< 6 h)\n")
    print(f"Pares: {len(short):,} (separación mediana {short.gap_h.median():.2f} h). Iguales "
          f"{pct(int((short.delta == 0).sum()), len(short))}, bajan {pct(int((short.delta < 0).sum()), len(short))}, "
          f"suben {pct(int((short.delta > 0).sum()), len(short))}.\n")

    long = d[(d.gap_h >= MIN_GAP_H) & d.ok].copy()
    long["intervalo"] = long.prev_pasada + "→" + long.pasada
    long["baja"] = long.delta < 0
    # ── bajas en bloque por proveedor e intervalo ─────────────────────────────────────────────────────────────
    sup = long.groupby(["supplier_id", "intervalo"]).agg(productos=("product_id", "nunique"),
                                                         con_baja=("baja", "sum")).reset_index()
    sup["frac"] = sup.con_baja / sup.productos
    bloque = sup[(sup.productos >= 5) & (sup.frac >= 0.5)]
    long = long.merge(sup[["supplier_id", "intervalo", "frac", "productos"]], on=["supplier_id", "intervalo"], how="left")
    long["en_bloque"] = (long.productos >= 5) & (long.frac >= 0.5)
    nb = int(long.baja.sum())
    print("## 2. ¿Ventas sueltas o actualizaciones en bloque?\n")
    print(table([
        ["pares válidos con baja", f"{nb:,}", ""],
        ["  de proveedores que en ese intervalo bajaron ≥ 50 % de sus ≥ 5 productos observados",
         f"{int((long.baja & long.en_bloque).sum()):,}", pct(int((long.baja & long.en_bloque).sum()), nb)],
        ["proveedores×intervalo en bloque", f"{len(bloque):,}", ""],
        ["proveedores×intervalo con ≥ 1 baja", f"{int((sup.con_baja > 0).sum()):,}", ""],
    ], ["medida", "n", "%"]))
    by_sup = long[long.baja].groupby("supplier_id").size().sort_values(ascending=False)
    print(f"\nConcentración: {by_sup.size:,} proveedores con alguna baja; los 10 primeros aportan "
          f"{pct(int(by_sup.head(10).sum()), nb)} de las bajas y los 50 primeros {pct(int(by_sup.head(50).sum()), nb)}.")
    frac_sup = sup.groupby("supplier_id").agg(p=("productos", "max"), b=("con_baja", "sum"))
    print(f"Proveedores con ≥ 20 productos observados en algún intervalo: {int((frac_sup.p >= 20).sum()):,}; de ellos "
          f"con alguna baja {int(((frac_sup.p >= 20) & (frac_sup.b > 0)).sum()):,}.")

    # ── cobertura por clúster (entregables de cv2.8) ─────────────────────────────────────────────────────────
    pp = pd.read_csv(args.por_producto)
    mapa = pd.read_csv(args.mapa, sep=r" \| ", engine="python", skiprows=1, skipfooter=1,
                       names=["product_id", "cluster_id", "k", "categoria", "entregable", "type_kind", "cat_producto",
                              "listing_kind", "is_active"])
    mapa["product_id"] = pd.to_numeric(mapa.product_id, errors="coerce")
    mapa = mapa.dropna(subset=["product_id"])
    deliv = mapa[mapa.entregable.astype(str) == "True"]
    n_cl = deliv.cluster_id.nunique()
    obs_ids = set(df.product_id.unique())
    m = deliv.assign(observado=deliv.product_id.astype("int64").isin(obs_ids))
    meas = pp[["product_id", "bajas_u", "n_bajas", "subidas_u"]].rename(columns={"product_id": "pid"})
    m = m.merge(meas, left_on=m.product_id.astype("int64"), right_on="pid", how="left")
    cl = m.groupby("cluster_id").agg(observado=("observado", "max"), medible=("bajas_u", lambda s: s.notna().any()),
                                     bajas_u=("bajas_u", "sum"), n_bajas=("n_bajas", "sum"),
                                     n_miembros=("product_id", "size"))
    print("\n## 3. Cobertura en los entregables de cv2.8 (clústeres)\n")
    print(table([
        ["entregables", f"{n_cl:,}", "100 %"],
        ["con algún miembro observado en los JSONL (25–30 sep)", f"{int(cl.observado.sum()):,}", pct(int(cl.observado.sum()), n_cl)],
        ["con algún miembro medible (≥ 2 observaciones separadas ≥ 6 h, sin relleno)", f"{int(cl.medible.sum()):,}", pct(int(cl.medible.sum()), n_cl)],
        ["con alguna baja de stock", f"{int((cl.n_bajas > 0).sum()):,}", pct(int((cl.n_bajas > 0).sum()), n_cl)],
        ["con bajas ≥ 10 u", f"{int((cl.bajas_u >= 10).sum()):,}", pct(int((cl.bajas_u >= 10).sum()), n_cl)],
        ["con bajas ≥ 50 u", f"{int((cl.bajas_u >= 50).sum()):,}", pct(int((cl.bajas_u >= 50).sum()), n_cl)],
    ], ["clústeres", "n", "%"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
