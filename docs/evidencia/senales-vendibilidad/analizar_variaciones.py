"""Señal 1, riesgo «stock compartido entre variaciones»: ¿qué parte de las bajas viene de productos VARIABLE cuyas
variaciones muestran todas el mismo stock (una venta se contaría una vez por variación al sumar)? Uso:
py analizar_variaciones.py obs.csv.gz rot_por_producto.csv"""
import sys

import pandas as pd

from analizar_rotacion import load_obs, pct

df = load_obs(sys.argv[1])
last = df.groupby("product_id").tail(1).set_index("product_id")
pp = pd.read_csv(sys.argv[2]).set_index("product_id")
pp = pp.join(last[["var_compartido", "var_n", "wp_n"]], how="left", rsuffix="_last")
bajan = pp[pp.baja_any == 1]
comp = bajan[bajan.var_compartido == True]  # noqa: E712
print(f"Productos con alguna baja: {len(bajan):,}; de ellos VARIABLE con stock idéntico en todas las variaciones: "
      f"{len(comp):,} ({pct(len(comp), len(bajan))}); unidades bajadas: {comp.bajas_u.sum():,.0f} de "
      f"{bajan.bajas_u.sum():,.0f} ({pct(comp.bajas_u.sum(), bajan.bajas_u.sum())}).")
print(f"Tasa de baja: stock compartido {pct(int(pp[pp.var_compartido == True].baja_any.sum()), int((pp.var_compartido == True).sum()))}"  # noqa: E712
      f" frente a VARIABLE no compartido {pct(int(pp[(pp.var_n > 1) & (pp.var_compartido == False)].baja_any.sum()), int(((pp.var_n > 1) & (pp.var_compartido == False)).sum()))}"  # noqa: E712
      f" y SIMPLE {pct(int(pp[pp.wp_n > 0].baja_any.sum()), int((pp.wp_n > 0).sum()))}.")
