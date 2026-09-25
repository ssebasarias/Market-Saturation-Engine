# Sensibilidad de clustering v2 a los cortes (sin juez)

Generado por `py scripts/cluster_v2_sweep.py --product-cuts 0.80 0.85 0.88 0.90 --family-cuts 0.65 0.70 0.75 0.80` sobre `mse_dev` (bandas `BANDS_V1`, sin juez; nada se escribe en la BD). Las aristas de la familia se toman desde coseno bge-m3 >= 0.70 (`FAMILY_V1.edge_min`), por eso 0.65 y 0.70 casi coinciden.

| corte PRODUCT | clústeres | singletons | ≥2 prov. | listings en ≥2 prov. | ≥3 prov. | máx tamaño | máx prov. | UNIQUE | pureza |
|---|---|---|---|---|---|---|---|---|---|
| 0.80 | 21,456 | 18,353 | 2,568 | 6,330 | 645 | 13 | 11 | 18,888 | 0.784 |
| 0.85 | 21,470 | 18,354 | 2,581 | 6,329 | 646 | 13 | 9 | 18,889 | 0.787 |
| 0.88 | 21,471 | 18,354 | 2,582 | 6,329 | 646 | 13 | 9 | 18,889 | 0.787 |
| 0.90 | 22,767 | 20,500 | 1,676 | 4,068 | 376 | 13 | 9 | 21,091 | 0.700 |

| corte FAMILY | familias | clústeres PRODUCT con familia | clústeres por familia (máx) | proveedores por familia (máx) |
|---|---|---|---|---|
| 0.65 | 4,999 | 13,973 | 28 | 25 |
| 0.70 | 5,046 | 13,967 | 27 | 25 |
| 0.75 | 3,858 | 10,703 | 27 | 25 |
| 0.80 | 2,750 | 6,875 | 20 | 20 |
