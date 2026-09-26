# E7 · Inventario privado en los ganadores de `cv2.5`

- Generado: 2026-09-25 22:31 · rama `exp/fusion-psf2` · commit `9214fb5` · 16 s · solo lectura
- Comando: `py scripts/exp/private_inventory_report.py --build cv2.5 --out docs/evidencia/exp-fusion-psf2/e7-inventario-privado-cv2.5.md`
- Inventario privado de un clúster = entradas de `private_product_inventories` de sus listados (miembros PRODUCT del build, activos o no) de usuarios distintos del proveedor del listado. `n_suppliers` = identidades guardadas por el clusterizador. Semántica del campo **no confirmada** (H-281).

## 1. Saturación según el inventario privado (réplica del anexo 05 §B)

| inventario privado | clústeres | identidades (media) | ≥ 3 identidades | de 1 listado | candidatos | entregables |
|---|---:|---:|---:|---:|---:|---:|
| no | 76,194 | 1.27 | 5.2 % | 79.5 % | 65.4 % | 31.7 % |
| sí | 2,425 | 1.63 | 12.0 % | 70.1 % | 59.1 % | 25.0 % |

## 2. Entregables con inventario privado por tramo de `rank_v2`

Entregables: 24,791; con inventario privado: **606** (2.4 %).

| tramo de `rank_v2` | entregables | con inventario privado | % | usuarios (mediana) | unidades (mediana) |
|---|---:|---:|---:|---:|---:|
| 1–100 | 100 | 3 | 3.0 % | 1 | 200 |
| 1–500 | 500 | 9 | 1.8 % | 1 | 472 |
| 1–1,000 | 1,000 | 20 | 2.0 % | 1.0 | 387 |
| 1–5,000 | 5,000 | 141 | 2.8 % | 1 | 387 |
| 1–todos | 24,791 | 606 | 2.4 % | 1.0 | 114 |

## 3. Los 30 entregables mejor situados con inventario privado

| `rank_v2` | cluster_id | identidades | listados | entradas | usuarios | unidades |
|---:|---:|---:|---:|---:|---:|---:|
| 78 | 392435 | 1 | 1 | 13 | 13 | 20 |
| 92 | 397149 | 1 | 1 | 1 | 1 | 800 |
| 96 | 399560 | 1 | 1 | 4 | 1 | 200 |
| 116 | 409345 | 1 | 1 | 1 | 1 | 500 |
| 146 | 430760 | 1 | 1 | 1 | 1 | 472 |
| 180 | 424137 | 1 | 1 | 2 | 2 | 397 |
| 372 | 378725 | 1 | 1 | 1 | 1 | 496 |
| 399 | 381690 | 1 | 1 | 2 | 2 | 800 |
| 405 | 382644 | 1 | 1 | 1 | 1 | 134 |
| 528 | 410900 | 1 | 1 | 1 | 1 | 0 |
| 553 | 419553 | 1 | 1 | 1 | 1 | 300 |
| 654 | 432328 | 1 | 1 | 1 | 1 | 377 |
| 659 | 432903 | 1 | 1 | 1 | 1 | 140 |
| 666 | 434272 | 1 | 1 | 1 | 1 | 1,998 |
| 678 | 437060 | 1 | 1 | 1 | 1 | 1,900 |
| 715 | 386521 | 1 | 1 | 1 | 1 | 250 |
| 716 | 387409 | 1 | 1 | 1 | 1 | 200 |
| 780 | 382920 | 1 | 1 | 1 | 1 | 992 |
| 873 | 426665 | 1 | 2 | 2 | 1 | 840 |
| 922 | 387940 | 1 | 1 | 1 | 1 | 99 |
| 1,034 | 417869 | 1 | 1 | 1 | 1 | 99 |
| 1,040 | 421345 | 1 | 1 | 1 | 1 | 99 |
| 1,186 | 403356 | 1 | 1 | 9 | 1 | 39,776 |
| 1,199 | 420197 | 1 | 1 | 2 | 1 | 267 |
| 1,212 | 386990 | 1 | 1 | 3 | 1 | 59 |
| 1,215 | 410185 | 1 | 1 | 5 | 1 | 0 |
| 1,305 | 408688 | 1 | 2 | 96 | 2 | 18,307 |
| 1,396 | 399833 | 1 | 1 | 112 | 6 | 17,348 |
| 1,416 | 413468 | 1 | 1 | 110 | 1 | 5,496 |
| 1,422 | 377537 | 1 | 1 | 5 | 1 | 387 |
