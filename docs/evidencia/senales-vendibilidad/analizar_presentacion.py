"""Señal 4 (presentación): ¿las banderas de presentación se asocian con ventas? Cruza las banderas por producto
(``10-presentacion-banderas.sql``) con la rotación de stock medida (``analizar_rotacion.py --per-product``) y el
inventario privado de la última observación. Uso: py analizar_presentacion.py <banderas.txt> <rot_por_producto.csv>
"""
import sys

import pandas as pd

ban = pd.read_csv(sys.argv[1], sep=r" \| ", engine="python", skipfooter=1)
ban.columns = [c.strip() for c in ban.columns]
pp = pd.read_csv(sys.argv[2])
m = ban.merge(pp[["product_id", "baja_any", "mov", "ppi_n", "ppi_rot"]], on="product_id", how="left")
m["medible"] = m.baja_any.notna()
m["inv_privado"] = (m.ppi_n.fillna(0) > 0).astype(int)
print("| bandera | valor | productos activos | % del catálogo | medibles | con alguna baja | bajas ≥ 10 u | con inv. privado |")
print("|---|---|---|---|---|---|---|---|")
N = len(m)
for col in ["dropi_cup", "insignia_titulo", "proveedor_verificado", "con_descripcion", "foto_no_producto",
            "importado_junio"]:
    for val, g in m.groupby(col):
        med = g[g.medible]
        print(f"| {col} | {val} | {len(g):,} | {100*len(g)/N:.1f} % | {len(med):,} | {100*med.baja_any.mean():.1f} % | "
              f"{100*med.mov.mean():.1f} % | {100*g.inv_privado.mean():.1f} % |")
m["fotos_b"] = pd.cut(m.fotos, [-1, 0, 1, 4, 1000], labels=["0", "1", "2–4", "5+"])
for (imp, val), g in m.groupby(["importado_junio", "fotos_b"], observed=True):
    med = g[g.medible]
    print(f"| fotos (importado_junio={imp}) | {val} | {len(g):,} | {100*len(g)/N:.1f} % | {len(med):,} | "
          f"{100*med.baja_any.mean():.1f} % | {100*med.mov.mean():.1f} % | {100*g.inv_privado.mean():.1f} % |")
