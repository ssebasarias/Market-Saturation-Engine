"""Señal 1 (rotación de stock entre pasadas) y cruce con la señal 2 (inventario privado), agente-senales 2026-09-30.

Entrada: el CSV de ``extraer_observaciones.py`` (una fila por observación de un producto en los JSONL del scraper) y
el mapa producto → clúster PRODUCT de ``cv2.8`` (salida de ``06-mapa-producto-cluster-cv28.sql`` con ``sql_ro.py``).
Salida: tablas en texto (stdout) y, con ``--per-product``, un CSV por producto con la rotación medida.

Definiciones (todas medidas, ninguna estimada):
- Pasada: por hora de captura UTC. ``junio`` (< 2026-09-01; JSONL fallidos de DropTools de mayo/junio), ``p1``
  (hasta 2026-09-26 04:06 UTC = fin de la primera pasada 23:05 −05), ``p2`` (hasta 2026-09-28 12:50 UTC = fin de la
  segunda, 07:49 −05) y ``p3`` (el resto, hasta el 2026-09-30 15:21 −05).
- Stock de una observación: Σ ``warehouse_product[].stock`` si el ítem trae bodegas; si no, Σ ``variations[].stock``.
- Relleno: stock total ≥ 10,000 o en {999, 1000, 9999}; stock «redondo»: múltiplo de 100 y ≥ 500.
- Variaciones con stock compartido: VARIABLE con ≥ 2 variaciones y todas con el mismo stock (> 0).
- Delta: entre observaciones consecutivas del mismo producto separadas ≥ 6 h (así no cuentan los repetidos del orden
  aleatorio dentro de un mismo tramo). Baja = vendió (o el proveedor corrigió a la baja); sube = reposición.
- Rotación del producto: Σ bajas (unidades) sin pares con relleno ni caídas a 0 desde > 20 (retirada o pausa, no
  venta); por día: rotación / días entre la primera y la última observación válidas.
"""
from __future__ import annotations

import argparse
import sys

import numpy as np
import pandas as pd

P1_END = pd.Timestamp("2026-09-26 04:06", tz="UTC")
P2_END = pd.Timestamp("2026-09-28 12:50", tz="UTC")
JUNE_END = pd.Timestamp("2026-09-01", tz="UTC")
MIN_GAP_H = 6.0
FILLERS = {999, 1000, 9999}


def load_obs(path: str) -> pd.DataFrame:
    cols = ["product_id", "ts", "supplier_id", "tipo", "sale_price", "wp_n", "wp_sum", "var_n", "var_sum", "var_list",
            "ppi_n", "ppi_users", "ppi_sep", "ppi_stock", "gallery_n", "desc_len", "has_video"]
    df = pd.read_csv(path, usecols=cols, dtype={"var_list": "string", "tipo": "category"}, low_memory=False)
    df["ts"] = pd.to_datetime(df["ts"], utc=True, errors="coerce", format="ISO8601")
    df = df.dropna(subset=["ts"])
    df["stock"] = np.where(df["wp_n"] > 0, df["wp_sum"], df["var_sum"])
    df["pasada"] = np.select(
        [df["ts"] < JUNE_END, df["ts"] < P1_END, df["ts"] < P2_END], ["junio", "p1", "p2"], default="p3")
    s = df["stock"]
    df["relleno"] = (s >= 10000) | s.isin(list(FILLERS))
    df["redondo"] = (s >= 500) & (s % 100 == 0)

    def shared(v):
        if not isinstance(v, str) or "|" not in v:
            return False
        parts = [p for p in v.split("|") if p != ""]
        return len(parts) >= 2 and len(set(parts)) == 1 and parts[0] not in ("0",)

    df["var_compartido"] = df["var_list"].map(shared).astype(bool)
    df = df.drop(columns=["var_list"])
    return df.sort_values(["product_id", "ts"], kind="mergesort").reset_index(drop=True)


def pct(a, b):
    return f"{100.0 * a / b:.1f} %" if b else "—"


def table(rows, header):
    out = ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)]
    out += ["| " + " | ".join(str(x) for x in r) + " |" for r in rows]
    return "\n".join(out)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--obs", required=True)
    ap.add_argument("--mapa", required=True)
    ap.add_argument("--per-product", default=None)
    args = ap.parse_args()

    df = load_obs(args.obs)
    print(f"# Rotación de stock entre pasadas\n\nObservaciones: {len(df):,}; productos: {df.product_id.nunique():,}\n")

    # ── 1. Observaciones por pasada ─────────────────────────────────────────────────────────────────────────
    g = df.groupby("pasada").agg(obs=("product_id", "size"), productos=("product_id", "nunique"),
                                 desde=("ts", "min"), hasta=("ts", "max"))
    print("## 1. Observaciones por pasada\n")
    print(table([[k, f"{r.obs:,}", f"{r.productos:,}", r.desde.strftime("%m-%d %H:%M"), r.hasta.strftime("%m-%d %H:%M")]
                 for k, r in g.iterrows()], ["pasada", "observaciones", "productos", "desde (UTC)", "hasta (UTC)"]))

    # ── 2. Productos con ≥ 2 observaciones en pasadas distintas ─────────────────────────────────────────────
    per = df.groupby("product_id").agg(n_obs=("ts", "size"), n_pasadas=("pasada", "nunique"),
                                       con_stock=("stock", lambda s: s.notna().sum()))
    n_prod = len(per)
    print("\n## 2. Cobertura: observaciones por producto\n")
    rows = []
    for k in [1, 2, 3, 4]:
        n = int((per.n_pasadas >= k).sum())
        rows.append([f"≥ {k} pasadas", f"{n:,}", pct(n, n_prod)])
    n2 = int((per.n_obs >= 2).sum())
    rows.append(["≥ 2 observaciones (cualquier pasada)", f"{n2:,}", pct(n2, n_prod)])
    print(table(rows, ["productos", "n", "% de los observados"]))
    combos = df.groupby("product_id")["pasada"].agg(lambda s: "+".join(sorted(set(s)))).value_counts().head(10)
    print("\nCombinaciones de pasadas más comunes:\n")
    print(table([[k, f"{v:,}"] for k, v in combos.items()], ["pasadas", "productos"]))

    # ── 3. Calidad del stock por observación ────────────────────────────────────────────────────────────────
    last = df.groupby("product_id").tail(1)
    print("\n## 3. Calidad del dato de stock (última observación de cada producto)\n")
    n = len(last)
    q = [
        ["sin stock (nulo)", int(last.stock.isna().sum())],
        ["stock 0", int((last.stock == 0).sum())],
        ["relleno (≥ 10,000 o 999/1000/9999)", int(last.relleno.sum())],
        ["  de ellos exactamente 1000", int((last.stock == 1000).sum())],
        ["  de ellos ≥ 10,000", int((last.stock >= 10000).sum())],
        ["redondo (múltiplo de 100, ≥ 500)", int(last.redondo.sum())],
        ["VARIABLE con stock idéntico en todas las variaciones", int(last.var_compartido.sum())],
        ["SIMPLE con ≥ 2 bodegas", int(((last.wp_n >= 2)).sum())],
    ]
    print(table([[a, f"{b:,}", pct(b, n)] for a, b in q], ["condición", "productos", "%"]))
    qs = last.stock.dropna()
    print(f"\nStock total (última obs.): p10 {qs.quantile(.1):.0f}, p25 {qs.quantile(.25):.0f}, "
          f"p50 {qs.quantile(.5):.0f}, p75 {qs.quantile(.75):.0f}, p90 {qs.quantile(.9):.0f}, p99 {qs.quantile(.99):.0f}")
    top_vals = qs.value_counts().head(12)
    print("\nValores de stock más repetidos: " + ", ".join(f"{int(k)} ({v:,})" for k, v in top_vals.items()))

    # ── 4. Deltas entre observaciones consecutivas separadas ≥ 6 h ──────────────────────────────────────────
    d = df[["product_id", "ts", "pasada", "stock", "relleno", "ppi_stock", "ppi_n"]].copy()
    d["prev_pid"] = d.product_id.shift()
    d["prev_ts"] = d.ts.shift()
    d["prev_stock"] = d.stock.shift()
    d["prev_relleno"] = d.relleno.shift()
    d["prev_ppi_stock"] = d.ppi_stock.shift()
    d["prev_ppi_n"] = d.ppi_n.shift()
    d = d[(d.prev_pid == d.product_id)]
    d["gap_h"] = (d.ts - d.prev_ts).dt.total_seconds() / 3600
    all_pairs = len(d)
    d = d[d.gap_h >= MIN_GAP_H]
    d = d[d.stock.notna() & d.prev_stock.notna()]
    d["delta"] = d.stock - d.prev_stock
    d["con_relleno"] = d.relleno.astype(bool) | d.prev_relleno.astype(bool)
    d["a_cero"] = (d.stock == 0) & (d.prev_stock > 20)
    print(f"\n## 4. Deltas de stock entre observaciones separadas ≥ {MIN_GAP_H:.0f} h\n")
    print(f"Pares consecutivos del mismo producto: {all_pairs:,}; con ≥ {MIN_GAP_H:.0f} h y stock en ambos: {len(d):,}; "
          f"separación mediana {d.gap_h.median():.1f} h (p10 {d.gap_h.quantile(.1):.1f}, p90 {d.gap_h.quantile(.9):.1f}).\n")
    valid = d[~d.con_relleno]
    rows = [
        ["pares con relleno en alguno de los dos lados", len(d) - len(valid)],
        ["pares válidos", len(valid)],
        ["  igual", int((valid.delta == 0).sum())],
        ["  baja (vendió o corrigió)", int((valid.delta < 0).sum())],
        ["    baja de 1–9 u", int(((valid.delta < 0) & (valid.delta > -10)).sum())],
        ["    baja de 10–49 u", int(((valid.delta <= -10) & (valid.delta > -50)).sum())],
        ["    baja ≥ 50 u", int((valid.delta <= -50).sum())],
        ["    caída a 0 desde > 20 (retirada/pausa)", int(valid.a_cero.sum())],
        ["  sube (reposición o corrección)", int((valid.delta > 0).sum())],
    ]
    print(table([[a, f"{b:,}", pct(b, len(valid)) if not a.startswith("pares con") and a != "pares válidos" else pct(b, len(d))]
                 for a, b in rows], ["pares", "n", "%"]))
    bajas = -valid.loc[(valid.delta < 0) & ~valid.a_cero, "delta"]
    subidas = valid.loc[valid.delta > 0, "delta"]
    if len(bajas):
        print(f"\nTamaño de las bajas (sin caídas a 0): p25 {bajas.quantile(.25):.0f}, p50 {bajas.quantile(.5):.0f}, "
              f"p75 {bajas.quantile(.75):.0f}, p90 {bajas.quantile(.9):.0f}, p99 {bajas.quantile(.99):.0f}")
    if len(subidas):
        print(f"Tamaño de las subidas: p25 {subidas.quantile(.25):.0f}, p50 {subidas.quantile(.5):.0f}, "
              f"p75 {subidas.quantile(.75):.0f}, p90 {subidas.quantile(.9):.0f}")
        print(f"Subidas a un valor redondo (múltiplo de 100): {int(((valid.delta > 0) & (valid.stock % 100 == 0)).sum()):,} "
              f"de {len(subidas):,}")

    # ── 5. Por producto ─────────────────────────────────────────────────────────────────────────────────────
    valid = valid.assign(baja=np.where((valid.delta < 0) & ~valid.a_cero, -valid.delta, 0.0),
                         sube=np.where(valid.delta > 0, valid.delta, 0.0))
    pp = valid.groupby("product_id").agg(pares=("delta", "size"), bajas_u=("baja", "sum"), subidas_u=("sube", "sum"),
                                         n_bajas=("baja", lambda s: int((s > 0).sum())),
                                         n_subidas=("sube", lambda s: int((s > 0).sum())),
                                         horas=("gap_h", "sum"), a_cero=("a_cero", "sum"))
    pp["dias"] = pp.horas / 24.0
    pp["rot_dia"] = pp.bajas_u / pp.dias.clip(lower=0.25)
    pp["neto_u"] = pp.bajas_u - pp.subidas_u
    print(f"\n## 5. Rotación por producto (productos con ≥ 1 par válido: {len(pp):,})\n")
    rows = [
        ["sin movimiento (todos los pares iguales)", int(((pp.bajas_u == 0) & (pp.subidas_u == 0)).sum())],
        ["con ≥ 1 baja", int((pp.n_bajas > 0).sum())],
        ["  bajas totales ≥ 10 u", int((pp.bajas_u >= 10).sum())],
        ["  bajas totales ≥ 50 u", int((pp.bajas_u >= 50).sum())],
        ["con ≥ 1 subida (reposición)", int((pp.n_subidas > 0).sum())],
        ["con bajas y subidas", int(((pp.n_bajas > 0) & (pp.n_subidas > 0)).sum())],
        ["con caída a 0 desde > 20", int((pp.a_cero > 0).sum())],
    ]
    print(table([[a, f"{b:,}", pct(b, len(pp))] for a, b in rows], ["productos", "n", "%"]))
    r = pp.loc[pp.bajas_u > 0, "rot_dia"]
    if len(r):
        print(f"\nUnidades/día entre los que bajan: p25 {r.quantile(.25):.2f}, p50 {r.quantile(.5):.2f}, "
              f"p75 {r.quantile(.75):.2f}, p90 {r.quantile(.9):.2f}, p99 {r.quantile(.99):.1f}")

    # ── 6. Validación: rotación frente a inventario privado, k y categoría ─────────────────────────────────────
    lastp = last.set_index("product_id")[["ppi_n", "ppi_users", "ppi_sep", "ppi_stock", "stock", "desc_len",
                                         "gallery_n", "has_video", "sale_price"]]
    pp = pp.join(lastp, how="left")
    pp["ppi_rot"] = (pp.ppi_sep - pp.ppi_stock).clip(lower=0)
    mapa = pd.read_csv(args.mapa, sep=r" \| ", engine="python", skiprows=1, skipfooter=1,
                       names=["product_id", "cluster_id", "k", "categoria", "entregable", "type_kind", "cat_producto",
                              "listing_kind", "is_active"])
    mapa["product_id"] = pd.to_numeric(mapa.product_id, errors="coerce")
    mapa = mapa.dropna(subset=["product_id"]).astype({"product_id": "int64"}).set_index("product_id")
    pp = pp.join(mapa[["cluster_id", "k", "categoria", "entregable", "type_kind"]], how="left")
    pp["mov"] = (pp.bajas_u >= 10).astype(int)
    pp["baja_any"] = (pp.n_bajas > 0).astype(int)

    def grp(name, key):
        t = pp.groupby(key).agg(productos=("mov", "size"), con_baja=("baja_any", "mean"), baja_ge10=("mov", "mean"),
                                rot_dia_p50=("rot_dia", lambda s: s[s > 0].median() if (s > 0).any() else 0.0))
        print(f"\n### {name}\n")
        print(table([[k, f"{int(v.productos):,}", f"{100 * v.con_baja:.1f} %", f"{100 * v.baja_ge10:.1f} %",
                      f"{v.rot_dia_p50:.2f}"] for k, v in t.iterrows()],
                    ["grupo", "productos", "con alguna baja", "bajas ≥ 10 u", "u/día p50 (si baja)"]))

    print("\n## 6. Validación con casos\n")
    pp["inv_privado"] = np.select([pp.ppi_n.fillna(0) == 0, pp.ppi_rot.fillna(0) == 0, pp.ppi_rot < 50],
                                  ["0 sin inventario privado", "1 con inv. privado, rotación 0",
                                   "2 rotación privada 1–49"], default="3 rotación privada ≥ 50")
    grp("Por inventario privado (última observación)", "inv_privado")
    pp["k_b"] = pd.cut(pp.k, [0, 1, 2, 4, 10, 10**6], labels=["k=1", "k=2", "k=3–4", "k=5–10", "k>10"])
    grp("Por proveedores del clúster en cv2.8 (k)", "k_b")
    grp("Entregable de cv2.8", "entregable")
    grp("Tipo (tipo-v2) de los entregables", pp.type_kind.where(pp.entregable == True))
    cats = pp.categoria.value_counts()
    top_cats = cats[cats >= 1500].index
    grp("Por categoría del clúster (≥ 1,500 productos con pares)", pp.categoria.where(pp.categoria.isin(top_cats)))

    # ── 7. Cambios del inventario privado entre pasadas ──────────────────────────────────────────────────────
    pv = d[(d.ppi_n > 0) | (d.prev_ppi_n > 0)].copy()
    pv["dppi"] = pv.ppi_stock - pv.prev_ppi_stock
    print(f"\n## 7. Stock del inventario privado entre observaciones (≥ {MIN_GAP_H:.0f} h)\n")
    print(table([["pares con inventario privado en algún lado", f"{len(pv):,}"],
                 ["  stock privado baja", f"{int((pv.dppi < 0).sum()):,}"],
                 ["  igual", f"{int((pv.dppi == 0).sum()):,}"],
                 ["  sube (nueva separación)", f"{int((pv.dppi > 0).sum()):,}"],
                 ["  entradas nuevas (ppi_n sube)", f"{int((pv.ppi_n > pv.prev_ppi_n).sum()):,}"]],
                ["pares", "n"]))

    if args.per_product:
        pp.reset_index().to_csv(args.per_product, index=False)
        print(f"\nCSV por producto: {args.per_product} ({len(pp):,} filas)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
