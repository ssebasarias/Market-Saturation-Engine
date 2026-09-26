# Ganadores de `cv2.5` contando identidades `sg-v1` frente a cuentas

- Generado: 2026-09-25 21:41 · BD `mse_dev` · `supplier_groups` sg-v1: 7,104 filas (construida 2026-09-26 02:07 UTC); `suppliers` hoy: 7,104
- Comando: `py scripts/supplier_identity_report.py --build cv2.5 --version sg-v1 --out docs/evidencia/refresco/identidad-cv2.5.md`
- Solo lectura: dos puntuaciones en memoria con la config por defecto de `score_winners_v2` (`WINNERS_V1`, q desde `pair_scores`), una con `--supplier-identity none` y otra con la versión. No escribe `winners_v2`. Tiempo: 352.3 s + 420.9 s.

## 1. Resumen

| medida | cuentas | identidades sg-v1 | diferencia |
|---|---:|---:|---:|
| clústeres con ≤ 2 proveedores | 74,100 | 74,346 | 246 |
| elegibles | 73,860 | 74,106 | 246 |
| candidatos (FDR bayesiana α 0.10) | 44,641 | 45,153 | 512 |
| estado VERIFIED | 21,661 | 21,915 | 254 |
| estado PENDING | 55,024 | 54,758 | -266 |
| estado UNVERIFIED | 1,917 | 1,929 | 12 |
| estado REJECTED | 17 | 17 | 0 |
| FDR del conjunto | 0.035 | 0.034 | — |
| clústeres con menos identidades que cuentas | 0 | 1,079 | — |

## 2. Clústeres cuyo conteo cambia (cuentas → identidades)

| cuentas | identidades | clústeres | candidatos antes | candidatos después |
|---:|---:|---:|---:|---:|
| 2 | 1 | 647 | 176 | 328 |
| 3 | 1 | 44 | 0 | 25 |
| 3 | 2 | 170 | 0 | 14 |
| 4 | 1 | 10 | 0 | 5 |
| 4 | 2 | 18 | 0 | 1 |
| 4 | 3 | 70 | 0 | 0 |
| 5 | 2 | 3 | 0 | 2 |
| 5 | 3 | 5 | 0 | 0 |
| 5 | 4 | 30 | 0 | 0 |
| 6 | 2 | 1 | 0 | 1 |
| 6 | 3 | 1 | 0 | 0 |
| 6 | 4 | 9 | 0 | 0 |
| 6 | 5 | 24 | 0 | 0 |
| 7 | 5 | 4 | 0 | 0 |
| 7 | 6 | 16 | 0 | 0 |
| 8 | 7 | 7 | 0 | 0 |
| 9 | 7 | 3 | 0 | 0 |
| 9 | 8 | 4 | 0 | 0 |
| 10 | 8 | 1 | 0 | 0 |
| 10 | 9 | 3 | 0 | 0 |
| 11 | 10 | 2 | 0 | 0 |
| 12 | 11 | 2 | 0 | 0 |
| 15 | 14 | 1 | 0 | 0 |
| 16 | 15 | 1 | 0 | 0 |
| 17 | 16 | 1 | 0 | 0 |
| 20 | 18 | 1 | 0 | 0 |
| 24 | 23 | 1 | 0 | 0 |

Unidades pendientes (otros clústeres o cuentas que podrían ser el mismo producto): 791,187 → 782,286; pares grises pendientes que podrían añadir un proveedor: 1,648,576 → 1,635,863 (un par hacia otra cuenta de la misma identidad ya no añade proveedor).

## 3. Entran 529 candidatos y salen 17

Entran: k baja 200, p_low sube sin cambiar k 329. Salen: corte FDR / p_low 17.

Ejemplos de los que entran porque sus cuentas son menos identidades:

| cluster_id | título | cuentas → identidades | P(S ≤ 2) antes → después | rank después |
|---|---|---:|---:|---:|
| 392352 | shilajit gomas envase de 30 und | 2 → 1 | 0.659 → 0.999 | 3 |
| 404336 | shilajit de ashwaganda y proteinavegan | 2 → 1 | 0.644 → 0.999 | 8 |
| 436582 | inositol ascient x 120 cap | 4 → 1 | 0.003 → 0.999 | 12 |
| 435500 | nopal greensofg | 4 → 1 | 0.003 → 0.999 | 150 |
| 393906 | crema corporal booz | 3 → 1 | 0.083 → 0.999 | 184 |
| 383136 | reloj para hombre bizel | 2 → 1 | 0.580 → 0.999 | 325 |
| 402439 | shilajit con ashwagandha y serum + e | 4 → 1 | 0.003 → 0.999 | 571 |
| 399574 | shilajit gold satoomi black days | 2 → 1 | 0.725 → 0.999 | 949 |
| 404361 | creatina for men + citrato de mg | 2 → 1 | 0.756 → 0.999 | 1,116 |
| 398857 | conbo nello calm coco + tropical | 2 → 1 | 0.586 → 0.999 | 1,280 |
| 423547 | bolso de lujo vintage para hombre | 3 → 1 | 0.083 → 0.999 | 1,367 |
| 392279 | disfraz monja y diablita + neutro 500ml | 3 → 1 | 0.083 → 0.999 | 1,415 |
| 392709 | disfraz merlina + 02 sachet anal | 3 → 1 | 0.083 → 0.999 | 1,416 |
| 392696 | disfraz diablita + 2 pene anal 120ml | 3 → 1 | 0.083 → 0.999 | 1,417 |
| 404737 | mary con registro + gomas siempre bell | 3 → 1 | 0.077 → 0.997 | 1,444 |

## 4. Candidatos de 2 cuentas que son un solo proveedor

176 candidatos de `cv2.5` con 2 cuentas pasan a 1 identidad; siguen siendo candidatos 176. P(S ≤ 2) media 0.901 → 0.993.

| cluster_id | título | cuentas (una identidad) | rank antes → después |
|---|---|---:|---:|
| 388328 | audifonos manoslibres speed song sg 151 | 72663 · 629707 | 34073 → 2 |
| 430152 | pulmosan hereda helix + propoleo 120ml | 302619 · 348116 | 34266 → 5 |
| 381586 | photenx x 500 ml fitovit | 216262 · 288741 | 34608 → 79 |
| 434940 | bolso mujer estilo que te acompañ siempr | 5076 · 207761 | 34635 → 97 |
| 399575 | shilajit satoomi con rino black days | 320651 · 472000 | 34656 → 122 |
| 435382 | regalo de amor y amistad bolso para dama | 5076 · 167740 | 34669 → 153 |
| 390007 | serum de acido salicilico | 434826 · 442804 | 34679 → 169 |
| 400637 | emblema stiker exhosto akrapovic lujo | 245830 · 245925 | 34690 → 192 |
| 360345 | cadena hamsa en acero inoxidable | 115 · 227772 | 34698 → 206 |
| 388127 | priv uro probiotico adr | 289273 · 333058 | 34703 → 213 |
| 362534 | kit año nuevo 8 en 1 | 115 · 227772 | 34715 → 231 |
| 409663 | castañin x100und plast | 216262 · 288741 | 34723 → 253 |
| 409657 | komp b x100und plast | 216262 · 288741 | 34724 → 254 |
| 399252 | combo ashwagandha + melena de leon liq | 350805 · 355798 | 34726 → 256 |
| 430121 | megavita vainilla 400 ml | 302619 · 348116 | 34729 → 262 |
