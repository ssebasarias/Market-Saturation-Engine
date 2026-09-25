# Ganadores de `cv2.3` contando identidades `sg-v1` frente a cuentas

- Generado: 2026-09-25 09:54 · BD `mse_dev` · `supplier_groups` sg-v1: 4,751 filas (construida 2026-09-25 14:52 UTC); `suppliers` hoy: 4,778
- Comando: `py scripts/supplier_identity_report.py --build cv2.3 --version sg-v1 --out docs/evidencia/supplier-identity/winners-cv2.3-identidad.md`
- Solo lectura: dos puntuaciones en memoria con la config por defecto de `score_winners_v2` (`WINNERS_V1`, q desde `pair_scores`), una con `--supplier-identity none` y otra con la versión. No escribe `winners_v2`. Tiempo: 14.5 s + 13.3 s.

## 1. Resumen

| medida | cuentas | identidades sg-v1 | diferencia |
|---|---:|---:|---:|
| clústeres con ≤ 2 proveedores | 20,782 | 20,804 | 22 |
| elegibles | 20,741 | 20,763 | 22 |
| candidatos (FDR bayesiana α 0.10) | 16,961 | 17,037 | 76 |
| estado VERIFIED | 5,826 | 5,877 | 51 |
| estado PENDING | 12,886 | 12,824 | -62 |
| estado UNVERIFIED | 2,721 | 2,732 | 11 |
| estado REJECTED | 3 | 3 | 0 |
| FDR del conjunto | 0.026 | 0.026 | — |
| clústeres con menos identidades que cuentas | 0 | 102 | — |

## 2. Clústeres cuyo conteo cambia (cuentas → identidades)

| cuentas | identidades | clústeres | candidatos antes | candidatos después |
|---:|---:|---:|---:|---:|
| 2 | 1 | 74 | 40 | 59 |
| 3 | 1 | 2 | 0 | 2 |
| 3 | 2 | 20 | 0 | 2 |
| 4 | 3 | 4 | 0 | 0 |
| 5 | 3 | 1 | 0 | 0 |
| 5 | 4 | 1 | 0 | 0 |

Unidades pendientes (otros clústeres o cuentas que podrían ser el mismo producto): 93,785 → 93,197; pares grises pendientes que podrían añadir un proveedor: 146,617 → 145,986 (un par hacia otra cuenta de la misma identidad ya no añade proveedor).

## 3. Entran 78 candidatos y salen 2

Entran: k baja 23, p_low sube sin cambiar k 55. Salen: corte FDR / p_low 2.

Ejemplos de los que entran porque sus cuentas son menos identidades:

| cluster_id | título | cuentas → identidades | P(S ≤ 2) antes → después | rank después |
|---|---|---:|---:|---:|
| 211791 | nello supercalm sabor coco | 2 → 1 | 0.736 → 1.000 | 128 |
| 211810 | conbo nello calm coco + tropical | 2 → 1 | 0.593 → 1.000 | 420 |
| 210691 | zoom tienda u j | 2 → 1 | 0.678 → 0.996 | 889 |
| 208963 | dados eroticos posiciones lesbiana | 3 → 1 | 0.068 → 0.992 | 1,711 |
| 208748 | diversi store rn | 2 → 1 | 0.748 → 0.995 | 2,173 |
| 209660 | priv naturvital u | 2 → 1 | 0.744 → 0.996 | 2,448 |
| 208332 | juego rompe cabeza caritas 853-4 | 2 → 1 | 0.799 → 0.974 | 9,307 |
| 207970 | ginkgo biloba x 100 softgels x 3 | 3 → 1 | 0.068 → 0.968 | 9,436 |
| 199699 | brasier con realce 2607 | 2 → 1 | 0.729 → 0.963 | 9,778 |
| 214806 | vinagre de manzana x 100 sofgels x 2 | 2 → 1 | 0.493 → 0.962 | 10,002 |
| 214462 | oregano invima x 2 und | 2 → 1 | 0.705 → 0.965 | 11,573 |
| 209867 | prostate plus x 90 capsulas | 3 → 2 | 0.078 → 0.944 | 13,619 |
| 207897 | cuaderno de agua magico | 2 → 1 | 0.473 → 0.941 | 14,426 |
| 207032 | tablero creativo tarjetas aprendizaje | 2 → 1 | 0.356 → 0.944 | 14,596 |
| 213447 | creatina woman | 2 → 1 | 0.710 → 0.925 | 14,935 |

## 4. Candidatos de 2 cuentas que son un solo proveedor

40 candidatos de `cv2.3` con 2 cuentas pasan a 1 identidad; siguen siendo candidatos 40. P(S ≤ 2) media 0.915 → 0.992.

| cluster_id | título | cuentas (una identidad) | rank antes → después |
|---|---|---:|---:|
| 218385 | oxylaky pets regulador estado de ánimo | 614533 · 806227 | 13540 → 50 |
| 210430 | qb linaza x450 g | 302619 · 348116 | 13644 → 101 |
| 214254 | betaglucanonos de ganoderma x 3 | 205052 · 281694 | 13646 → 104 |
| 220228 | espejo acrilico decorativo para hogar 20 | 5076 · 167740 | 13703 → 177 |
| 212143 | pedal palanca cambios moto lujo repuesto | 245830 · 245925 | 13707 → 180 |
| 219263 | l-isoleucina l-leucina l-valina 400g | 302619 · 348116 | 13777 → 326 |
| 209089 | supermagnesio x 2 | 350805 · 355798 | 13822 → 428 |
| 211508 | breatify 30ml x 1 | 205052 · 346940 | 13834 → 464 |
| 215686 | creatina for men old school x 3und | 289273 · 350805 | 13838 → 478 |
| 209751 | disfraz monja + 03 neutro 30ml | 322336 · 472000 | 13951 → 879 |
| 209688 | disfraz diablita + 2 pene anal 120ml | 320651 · 472000 | 13952 → 883 |
| 214374 | gorra cap marc marquez edicion especial | 245830 · 245925 | 14080 → 1617 |
| 208858 | guante sin dedos con luz nocturna | 42478 · 72962 | 14150 → 2313 |
| 208550 | transmision 28 x 4 husqvarna 143r ii | 266924 · 589952 | 14242 → 3157 |
| 208604 | thermo t3 fuxion quema grasa 28 sobres | 94883 · 531826 | 14372 → 4273 |
