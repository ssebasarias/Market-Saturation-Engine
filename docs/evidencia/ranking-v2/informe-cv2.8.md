# ranking-v3 sobre `cv2.8`: compuerta de valor y orden

- Generado: 2026-09-28 10:32 (hora local) por `scripts/ranking_report.py` (rama `desarrollo`, commit `a68e093`; BD `mse_dev` en localhost:5434).
- Comando: `py scripts/ranking_report.py --build cv2.8 --top 50 --out <este archivo>`.
- **Ranking usado: `ranking-v3` (winners_v2.ranking_version).** Registrado en `winners_v2.ranking_version`: `ranking-v3` en 142,465 filas.
- Solo lectura: la compuerta y el orden se calculan en memoria con `RANKINGS['ranking-v3']` de `saturation_engine/services/winners_v2/ranking.py`. Precios, stock, fotos y proveedores son los de los listados **de hoy** en `products` (el loader los actualiza), no los del momento del build.
- Candidatos del build (`is_candidate`, orden v1 `rank`): **65,430**.

## 1. Referencia del catálogo

Listados activos `PRODUCT` con precio de venta y sugerido ≥ 1,000 COP: 208,920. Cociente sugerido / venta (lo que el proveedor sugiere cobrar sobre lo que cobra al dropshipper):

| percentil | p5 | p10 | p25 | p50 | p75 | p90 | p95 | p99 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| sugerido / venta | 1 | 1.069 | 1.250 | 1.553 | 2 | 2.605 | 3.196 | 5.025 |

- **p25 = 1.250** → margen relativo 0.200: el umbral `margin_rel_min = 0.20` excluye el cuartil inferior del catálogo.
- **p95 = 3.196** → `markup_cap = 3.2`: el sugerido se cree hasta 3.2 × el precio del proveedor para el margen acotado.

Proveedores: 8,035; `user_verified` = sí en 242. Planes más frecuentes:

| plan | proveedores |
|---|---:|
| SUPPLIER PREMIUM | 7,836 |
| Plan1000 | 105 |
| SUPPLIER AUTO FILL | 14 |
| Plan3000 | 9 |
| GGP PREMIUM | 8 |
| Plan2000 | 7 |

Productos sin `hygiene_version` (su `listing_kind` nunca se clasificó): 9,095 de 225,204.

## 2. Distribución de los candidatos de `cv2.8`

Tres grupos: los **50 primeros** por el `rank` v1, **todos** los candidatos y el **grupo de valor** (precio de venta ≥ 30,000 COP y margen relativo ≥ 0.40). Porcentajes sobre cada grupo. Precios: mediana de los listados vendibles del clúster; margen relativo = `margin_est` (mediana de (sugerido − venta) / sugerido, precios < 1,000 y márgenes > 0.90 descartados); stock = `warehouse_product[].stock` + `variations[].stock`; fotos = filas de `product_images` (1 si solo hay la URL principal).

| variable | top-50 v1 | todos | grupo de valor | entregables ranking-v3 |
|---|---:|---:|---:|---:|
| n | 50 | 65,430 | 11,057 | 26,890 |
| listado representativo `PRODUCT` | 100.0 % (50) | 100.0 % (65,430) | 100.0 % (11,057) | 100.0 % (26,890) |
| precio de venta (proveedor) p10 / p20 / p50 / p90 | 3,450 / 3,900 / 11,512 / 22,300 | 9,900 / 15,097 / 35,000 / 125,585 | 31,900 / 35,000 / 50,000 / 94,000 | 16,000 / 22,000 / 42,000 / 125,000 |
| precio sugerido p50 | 59,900 | 60,000 | 100,000 | 80,000 |
| sugerido / venta p50 | 5.660 | 1.556 | 1.905 | 1.875 |
| sugerido / venta > 3.2 (p95 del catálogo) | 98.0 % (49) | 5.6 % (3,650) | 1.7 % (185) | 10.8 % (2,897) |
| margen relativo p50 | 0.823 | 0.355 | 0.475 | 0.467 |
| margen relativo < 0.20 | 0.0 % (0) | 22.0 % (14,405) | 0.0 % (0) | 0.0 % (0) |
| sin precio sugerido plausible | 0.0 % (0) | 9.7 % (6,317) | 0.0 % (0) | 0.0 % (0) |
| margen absoluto p50 (COP) | 44,900 | 20,000 | 53,000 | 36,500 |
| margen acotado p50 / p95 (COP, sugerido ≤ 3.2 × venta) | 23,528 / 55,000 | 20,000 / 80,000 | 53,000 / 105,000 | 35,000 / 100,000 |
| stock total p50 | 2,151 | 149 | 200 | 147 |
| stock total = 0 | 0.0 % (0) | 0.0 % (7) | 0.0 % (0) | 0.0 % (0) |
| stock total ≥ 100 | 100.0 % (50) | 70.1 % (45,896) | 76.3 % (8,431) | 71.9 % (19,345) |
| VARIABLE | 2.0 % (1) | 21.9 % (14,307) | 21.4 % (2,362) | 20.0 % (5,380) |
| VARIABLE con ≥ 2 variaciones | 2.0 % (1) | 20.8 % (13,590) | 20.5 % (2,263) | 19.1 % (5,145) |
| COMBO | 0.0 % (0) | 0.0 % (4) | 0.0 % (0) | 0.0 % (0) |
| proveedor «SUPPLIER PREMIUM» | 100.0 % (50) | 98.6 % (64,524) | 97.6 % (10,789) | 98.3 % (26,422) |
| proveedor `user_verified` | 20.0 % (10) | 14.0 % (9,143) | 10.4 % (1,150) | 13.3 % (3,584) |
| fotos p50 | 1 | 1 | 1 | 1 |
| ≥ 3 fotos | 6.0 % (3) | 4.8 % (3,115) | 4.6 % (507) | 5.4 % (1,460) |
| foto comprobada (hash OK hoy, o embedding sin descargas fallidas) | 100.0 % (50) | 95.0 % (62,186) | 95.3 % (10,539) | 98.0 % (26,343) |
| sin foto o foto rota | 0.0 % (0) | 2.3 % (1,503) | 1.1 % (125) | 0.0 % (0) |
| palabras informativas del título p50 | 3.500 | 3 | 3 | 4 |
| título ≤ 1 palabra informativa | 2.0 % (1) | 7.7 % (5,024) | 15.7 % (1,741) | 0.0 % (0) |
| título ≤ 2 palabras informativas | 28.0 % (14) | 26.3 % (17,234) | 34.3 % (3,793) | 19.6 % (5,263) |
| longitud del título p50 (caracteres) | 29 | 29 | 26 | 30 |
| con concepto (`product_concepts`) | 14.0 % (7) | 6.6 % (4,302) | 7.3 % (809) | 7.1 % (1,908) |
| concepto «no vendible» | 0.0 % (0) | 0.1 % (71) | 0.2 % (21) | 0.1 % (37) |
| 1 listado vendible | 8.0 % (4) | 90.2 % (59,024) | 87.4 % (9,663) | 90.9 % (24,436) |
| 1 proveedor (`n_suppliers` del build) | 100.0 % (50) | 98.8 % (64,669) | 98.5 % (10,894) | 98.5 % (26,483) |
| más cuentas que identidades (sg-v1) | 0.0 % (0) | 0.0 % (0) | 0.0 % (0) | 0.0 % (0) |
| P(S ≤ 2) p50 | 0.996 | 0.996 | 0.996 | 0.996 |
| VERIFIED | 100.0 % (50) | 57.3 % (37,517) | 59.5 % (6,579) | 58.0 % (15,587) |
| product_id p50 (antigüedad) | 1,901,996 | 1,896,706 | 1,756,556 | 1,849,520 |

## 3. Qué tienen en común los primeros de v1

- **Sugerido inflado:** mediana sugerido / venta = 5.66 en el top-50 frente a 1.56 en todos los candidatos; 49 de 50 están por encima del p95 del catálogo (3.20) y 29 por encima del p99 (5.03). El `winner_score` v1 suma 0.02 · margen relativo; con `P(S ≤ 2)` en su techo (0.9995) para miles de candidatos, ese término decide el orden, y el margen relativo más alto lo tienen los artículos baratos con un sugerido de 6–10 × (H-260).
- **Baratos:** precio de venta p50 = 11,512 COP (todos: 35,000; grupo de valor: 50,000).
- **Listados únicos:** 4 de 50 con un solo listado vendible y 50 con un solo proveedor (H-214).
- **Pasan la compuerta:** 46 de 50.
- **Frente al grupo de valor** (11,057): margen acotado p50 23,528 COP frente a 53,000; sugerido / venta p50 5.66 frente a 1.90. En señales de listado el top-50 no es peor: VARIABLE 2.0 % (1) frente a 21.4 % (2,362), ≥ 3 fotos 6.0 % (3) frente a 4.6 % (507), VERIFIED 100.0 % (50) frente a 59.5 % (6,579). Lo que los separa es el valor por venta (precio y margen real), no la calidad del listado.

## 4. Compuerta de valor

Umbrales (`ranking-v3`): `{"listing_kinds": ["PRODUCT"], "sale_price_min_cop": null, "margin_rel_min": 0.2, "require_stock": true, "generic_title_max_tokens": 1, "require_photo": true, "exclude_placeholder_photo": true, "margin_abs_min_cop": 20000.0}`.

| regla | excluye (con otras) | excluye solo ella |
|---|---:|---:|
| `listing_kind` (listado que no es PRODUCT) | 0 | 0 |
| `precio_bajo` (precio del proveedor bajo) | 0 | 0 |
| `margen_bajo` (margen relativo bajo) | 14,405 | 1,981 |
| `margen_desconocido` (sin precio sugerido plausible) | 6,317 | 5,692 |
| `sin_stock` (sin stock en ningún listado) | 7 | 0 |
| `titulo_generico` (título genérico) | 5,024 | 2,635 |
| `sin_foto` (sin foto válida) | 2,230 | 687 |
| `margen_absoluto_bajo` (margen por venta bajo (< 20,000 COP)) | 26,743 | 13,482 |
| `costo_desconocido` (sin costo del proveedor) | 0 | 0 |
| `costo_alto` (costo alto para contraentrega (> 150,000 COP)) | 0 | 0 |
| `baratija` (baratija: al precio que admite su tipo no cubre un pedido contraentrega (≈ 30,500 COP)) | 0 | 0 |
| `caro_para_su_tipo` (caro para su tipo (≥ 2 × lo que cuestan productos parecidos)) | 0 | 0 |

**Entregables: 26,890 de 65,430 candidatos (41.1 %).**

### 4.1 Sensibilidad de los umbrales

Cada fila cambia **un** umbral y deja los demás en su valor de `ranking-v3`; «excluidos por la regla» cuenta los candidatos que esa regla excluye (con cualquier otra), «entregables» el total que pasa la compuerta.

| umbral | excluidos por la regla | solo por la regla | entregables |
|---|---:|---:|---:|
| `sale_price_min_cop` = 10000 | 6,620 | 713 | 26,177 |
| `sale_price_min_cop` = 15000 | 11,952 | 2,073 | 24,817 |
| `sale_price_min_cop` = 17000 | 14,922 | 3,028 | 23,862 |
| `sale_price_min_cop` = 20000 | 18,500 | 4,379 | 22,511 |
| `sale_price_min_cop` = 30000 | 28,179 | 8,736 | 18,154 |
| `margin_rel_min` = 0.1 | 8,711 | 307 | 28,564 |
| `margin_rel_min` = 0.15 | 11,370 | 1,080 | 27,791 |
| `margin_rel_min` = 0.2 ← ranking-v3 | 14,405 | 1,981 | 26,890 |
| `margin_rel_min` = 0.3 | 23,059 | 5,910 | 22,961 |
| `margin_rel_min` = 0.4 | 32,856 | 11,117 | 17,754 |
| `generic_title_max_tokens` = 0 | 522 | 90 | 29,435 |
| `generic_title_max_tokens` = 1 ← ranking-v3 | 5,024 | 2,635 | 26,890 |
| `generic_title_max_tokens` = 2 | 17,234 | 7,898 | 21,627 |
| `generic_title_max_tokens` = 3 | 34,753 | 15,647 | 13,878 |

### 4.2 Títulos que excluiría la regla de título (muestra con semilla)

Candidatos que **solo** la regla de título excluiría con `generic_title_max_tokens = 2` (la propuesta del encargo), por número de palabras informativas; muestra aleatoria con semilla 20260925. Sirve para leer a mano (D-232) si «2 palabras» significa «genérico».

- **0 palabras** (90 candidatos): «t3153»; «p9408»; «v601»; «ac dc 3»; «t537»; «t704»; «t7041»; «gf»; «zx original»; «c09»; «sin referencia»; «b12 30 ml original»; «a053»; «280»; «super promocion»; «ab»; «e162»; «x2»; «p5029»; «k202»; «500 ml»; «promo x 12»; «ac-dc 2»; «pack 4»; «9077»; «a1070»; «ts-f1634»; «np-e53»; «a2024»; «mg»

- **1 palabras** (2,545 candidatos): «café 08»; «india 04»; «flores 06»; «hidrolavadora 2500w 110v 480l»; «navidad 226»; «flrr»; «lenceria»; «multivitamínico b100»; «navidad 117»; «fubsta»; «nanzures»; «navidad 10»; «paisaje 05»; «navidad 52»; «guias»; «coraje»; «a vaquita 1x»; «humificador yx»; «miniventiladores»; «cojin t v»; «ref13»; «lb0013»; «cortasetos»; «navidad 66»; «trc»; «abstracto 01»; «z lipo»; «set bonita»; «navidad 129»; «vitamina d3»

- **2 palabras** (5,263 candidatos): «crema maquilladora»; «dragon ball 17»; «aceite de moringa»; «protector solar»; «hustle gorilla»; «klow 80mg»; «espejos cuadrados x25 unidades»; «caballos lienzo 37»; «protector solar»; «mariposas lienzo 21»; «conjunto gardenia»; «lazo magico x2»; «audífonos in ears x2»; «niños y niñas 08»; «teclado weibo»; «abstractos lienzo 04»; «blusa ámbar»; «lion booster»; «conjunto dinamix»; «zapatos nike 195»; «barra agricola»; «paneles 3d adhesivos x 4 unidades»; «saverio animal»; «gr 23 citrato de magnesio»; «monopoly clásico»; «bermuda isabela»; «llavero personalizados»; «co-q10 150 mg cap 60 naturally»; «mas grande mas practico»; «gafas de luces»

## 5. Orden `winner_score_v2`

`winner_score_v2 = banda + cubeta_margen / 10 + señales / 100 + fracción_margen / 10⁴` (lexicográfico, `docs/winners-v2.md` §12). Banda 5…1 = lfdr ≤ 0.01, 0.02, 0.05, 0.10, 0.20; cubeta 0…5 = margen acotado ≥ 5k, 10k, 20k, 40k, 80k COP; señales 0…4 = VARIABLE con ≥ 2 variaciones (Va), proveedor verificado (Ve), ≥ 3 fotos (Fo), stock ≥ 100 (St). Empates: P(S ≤ 2), luego el `product_id` más antiguo.

| banda | entregables |
|---|---:|
| 5 | 15,271 |
| 4 | 2,074 |
| 3 | 2,549 |
| 2 | 3,229 |
| 1 | 3,767 |

| cubeta de valor | entregables |
|---|---:|
| 5 | 2,343 |
| 4 | 8,862 |
| 3 | 15,097 |
| 2 | 522 |
| 1 | 66 |

| señales | entregables |
|---|---:|
| 4 | 40 |
| 3 | 681 |
| 2 | 6,200 |
| 1 | 14,931 |
| 0 | 5,038 |

| señal | entregables con la señal |
|---|---:|
| variable | 5,145 |
| verified_supplier | 3,584 |
| photos | 1,460 |
| stock | 19,345 |

Empates de puntaje resueltos por el desempate: 21,674 de 26,890.

Coinciden 0 clústeres entre el top-50 v1 y el top-50 v2.

## 6. Top-50 antes (orden v1 `rank`)

«prov./cuentas» = identidades `sg-v1` / cuentas entre los listados vendibles de hoy; «compuerta» = reglas que lo excluyen (o «pasa»).

| rank v1 | título | precio | sugerido | margen COP | margen % | prov./cuentas | P(S≤2) | stock | estado | compuerta | rank v2 | foto |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | balinera koy koy dtj | 4,600 | 30,000 | 25,400 | 0.847 | 1/1 | 0.996 | 2,000 | VERIFIED | pasa | 15,241 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/2036409/1768419383KOYO%2001.png) |
| 2 | pin de uñas | 3,500 | 30,000 | 26,500 | 0.883 | 1/1 | 0.996 | 1,848 | VERIFIED | pasa | 15,257 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/949629/1720453952WhatsApp%20Image%202024-07-08%20at%2010.51.59%20AM.jpeg) |
| 3 | cuadros religiosos en mdf | 25,000 | 190,000 | 170,000 | 0.895 | 1/1 | 0.996 | 5,200 | VERIFIED | pasa | 2,242 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1963194/1760540926Ref%2001.jpg) |
| 4 | caiman mini | 1,000 | 5,500 | 4,500 | 0.818 | 1/1 | 0.996 | 3,297 | VERIFIED | margen_absoluto_bajo | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1469963/1731509694B4862-3$1.jpg) |
| 5 | pines de uñas | 2,500 | 25,000 | 22,500 | 0.900 | 1/1 | 0.996 | 317 | VERIFIED | pasa | 15,264 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/953973/1720472751WhatsApp%20Image%202024-07-08%20at%204.05.32%20PM.jpeg) |
| 6 | balinera pfi 6004 pfi dtj [número] | 5,500 | 30,000 | 24,500 | 0.817 | 1/1 | 0.996 | 1,500 | VERIFIED | pasa | 15,173 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1635693/1737482746Rodamiento%2002.png) |
| 7 | roll on purpura x 1 | 7,000 | 59,900 | 52,900 | 0.883 | 2/2 | 0.996 | 979 | VERIFIED | pasa | 14,997 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/874896/1716307309ROLL%20ON%20PURPURA%20.png) |
| 8 | audifonos manoslibres speed song sg 151 | 3,000 | 25,000 | 22,000 | 0.883 | 2/2 | 0.996 | 556 | VERIFIED | pasa | 15,235 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1903648/1755793385Audifonos%20Alambricos%20Sg-151%20colores.webp) |
| 9 | x6 unidad lubricante sexual caliente 5g | 13,500 | 49,900 | 35,150 | 0.733 | 1/1 | 0.996 | 39,998 | VERIFIED | pasa | 10,515 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1825377/1747670707image-tool-lambda.webp) |
| 10 | regalo de amor y amistad bolso para dama | 15,000 | 59,900 | 44,900 | 0.750 | 3/3 | 0.996 | 419 | VERIFIED | pasa | 9,606 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/2244761/1c3b095b-494e-4bf0-ae05-23620b9e2e9b.jpeg) |
| 11 | roll on amarillo x 1 | 7,000 | 54,900 | 47,900 | 0.871 | 2/2 | 0.996 | 985 | VERIFIED | pasa | 14,996 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/874860/1716306739ROLL%20ON%20AMARILLO%20.png) |
| 12 | x6 gel lubricante famenino esimulante | 13,500 | 49,900 | 36,400 | 0.728 | 1/1 | 0.996 | 60,000 | VERIFIED | pasa | 10,500 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1825402/1747671691eyJidWNrZXQiOiJ3YTEweC52MiIsImtleSI6IjUxMTE2MTU0LWY4MzYtNGE5NC1iZjcwLTM4NmRlNGEwNDJlZS5qcGciLCJlZGl0cyI6eyJyZXNpemUiOnsid2lkdGgiOjMwMCwiaGVpZ2h0IjozMDAsImZpdCI6ImNvdmVyIn0sInJvdGF0ZSI6bnVsbH19.webp) |
| 13 | nad resveratrol con proteina creatina | 25,000 | 89,900 | 64,900 | 0.722 | 4/4 | 0.996 | 11,975 | VERIFIED | pasa | 3,466 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1903936/1755722232NAD%20CREATINA-Photoroom.png) |
| 14 | ashwagandha con proteina creatina | 25,000 | 89,900 | 64,900 | 0.722 | 4/4 | 0.996 | 11,987 | VERIFIED | pasa | 3,468 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1904028/1755725943ashawangha%20creatina-Photoroom.png) |
| 15 | banda para el cabello | 1,000 | 4,600 | 3,600 | 0.783 | 1/1 | 0.996 | 3,294 | VERIFIED | margen_absoluto_bajo | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1466127/1731440789B4669-LX$1.jpg) |
| 16 | llavero en cuero pu bmw de lujo | 6,900 | 49,500 | 42,600 | 0.861 | 2/2 | 0.996 | 684 | VERIFIED | pasa | 15,128 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/2209478/1784751849D_NQ_812051-MCO114963517201_072026-OO.jpg) |
| 17 | uro gomitas envase de 60 y obsequio | 20,000 | 84,950 | 64,950 | 0.708 | 4/4 | 0.996 | 8,018 | VERIFIED | pasa | 4,637 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1900055/1764013807URO%20BLACK%20FRIDAY%202.png) |
| 18 | vividadame x 2 | 7,000 | 59,900 | 45,900 | 0.766 | 3/3 | 0.996 | 2,981 | VERIFIED | titulo_generico | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/874952/1716308053VIVIDADAME%20.png) |
| 19 | inhalador nasal rinitis forel | 3,900 | 23,900 | 20,000 | 0.837 | 2/2 | 0.996 | 1,960 | VERIFIED | pasa | 15,246 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/2171104/1780758782ChatGPT%20Image%206%20jun%202026,%2010_09_34%20a.m..png) |
| 20 | inhalador forel nasal portable | 3,900 | 23,900 | 20,000 | 0.837 | 2/2 | 0.996 | 1,960 | VERIFIED | pasa | 15,248 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/2171114/1780759247ChatGPT%20Image%206%20jun%202026,%2010_09_34%20a.m..png) |
| 21 | inhalador portable nariz forel | 3,900 | 23,900 | 20,000 | 0.837 | 2/2 | 0.996 | 1,960 | VERIFIED | pasa | 15,249 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/2171123/1780759429ChatGPT%20Image%206%20jun%202026,%2010_09_34%20a.m..png) |
| 22 | inhalador congestión forel nariz | 3,900 | 23,900 | 20,000 | 0.837 | 2/2 | 0.996 | 1,960 | VERIFIED | pasa | 15,250 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/2171129/1780759597ChatGPT%20Image%206%20jun%202026,%2010_09_34%20a.m..png) |
| 23 | inhalador congestión nasal forel | 3,900 | 23,900 | 20,000 | 0.837 | 2/2 | 0.996 | 1,960 | VERIFIED | pasa | 15,251 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/2171136/1780759770ChatGPT%20Image%206%20jun%202026,%2010_09_34%20a.m..png) |
| 24 | inhalador nasal combo forel | 3,900 | 23,900 | 20,000 | 0.837 | 2/2 | 0.996 | 1,960 | VERIFIED | pasa | 15,253 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/2171158/1780760405ChatGPT%20Image%206%20jun%202026,%2010_09_34%20a.m..png) |
| 25 | portable forel inhalador nasal | 3,900 | 23,900 | 20,000 | 0.837 | 2/2 | 0.996 | 1,960 | VERIFIED | pasa | 15,254 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/2171163/1780760587ChatGPT%20Image%206%20jun%202026,%2010_09_34%20a.m..png) |
| 26 | forel inhalador portable nasal | 3,900 | 23,900 | 20,000 | 0.837 | 2/2 | 0.996 | 1,957 | VERIFIED | pasa | 15,252 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/2171154/1780760257ChatGPT%20Image%206%20jun%202026,%2010_09_34%20a.m..png) |
| 27 | x1 dilatador anal exxtreme 20ml | 16,500 | 54,900 | 35,900 | 0.699 | 1/1 | 0.996 | 26,997 | VERIFIED | pasa | 9,360 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1825468/1747674500eyJidWNrZXQiOiJ3YTEweC52MiIsImtleSI6IjhmYzc5ZTkzLTBiNGMtNDMyOS1iNjY3LTYwMmFlM2EwNTkxYi5qcGciLCJlZGl0cyI6eyJyZXNpemUiOnsid2lkdGgiOjMwMCwiaGVpZ2h0IjozMDAsImZpdCI6ImNvdmVyIn0sInJvdGF0ZSI6bnVsbH19.webp) |
| 28 | oro liquido capilar 60ml | 12,200 | 69,900 | 57,700 | 0.825 | 1/1 | 0.996 | 10,000 | VERIFIED | pasa | 11,088 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/2150946/17788735791778772873WhatsApp%20Image%202026-05-14%20at%2009.32.55-dropicup.png) |
| 29 | mary ruth con registro invima | 29,000 | 99,500 | 70,000 | 0.704 | 4/4 | 0.996 | 2,091 | VERIFIED | pasa | 2,997 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1899875/1755187586Plantilla%20productos%20LIFE.png) |
| 30 | nails repailing | 12,000 | 69,500 | 57,500 | 0.827 | 2/2 | 0.996 | 3,259 | VERIFIED | pasa | 6,434 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/307952/1755899255nail.....jpg) |
| 31 | te x30 + vascu glow | 20,000 | 70,000 | 50,000 | 0.750 | 2/2 | 0.996 | 4,293 | VERIFIED | pasa | 2,243 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1919861/1757346038Imagen%20de%20WhatsApp%202025-09-08%20a%20las%2009.33.40_e3f72de4.jpg) |
| 32 | shampoo en barra x2 c-o | 15,000 | 73,900 | 58,900 | 0.745 | 3/3 | 0.996 | 9,130 | VERIFIED | pasa | 6,922 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/2118562/1774704840WhatsApp%20Image%202026-02-04%20at%208.25.50%20AM.jpeg) |
| 33 | photenx x 500 ml fitovit | 20,000 | 79,900 | 59,900 | 0.750 | 3/3 | 0.996 | 2,997 | VERIFIED | pasa | 4,614 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1931733/17583093431738695228IMG_3387.png) |
| 34 | mega briom x1.000 ml fitovit | 20,000 | 79,900 | 59,900 | 0.750 | 3/3 | 0.996 | 2,984 | VERIFIED | pasa | 4,615 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1931731/17583092651738695107IMG_3373.png) |
| 35 | 8 colagenos x1.000 ml fitovit | 20,000 | 79,900 | 59,900 | 0.750 | 3/3 | 0.996 | 2,907 | VERIFIED | pasa | 4,616 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1931722/17583088311738694739IMG_3380.png) |
| 36 | megacr-brin x1000 ml fitovit | 20,000 | 79,900 | 59,900 | 0.750 | 3/3 | 0.996 | 2,671 | VERIFIED | pasa | 2,235 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1913401/17567633871738695160IMG_3394.png) |
| 37 | gel aclarante | 13,000 | 72,450 | 59,450 | 0.821 | 2/2 | 0.996 | 1,893 | VERIFIED | pasa | 7,442 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1665074/175849040549c0dd34-e22e-48d4-99f1-6f4fb0f86f4b.png) |
| 38 | crema piel de bebe ultra humectante | 11,025 | 64,000 | 52,975 | 0.827 | 2/2 | 0.996 | 550 | VERIFIED | pasa | 11,741 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1382904/1729646018Photoroom_20240212_003437%202.JPG) |
| 39 | moño de red x2 und | 15,000 | 59,900 | 44,900 | 0.750 | 3/3 | 0.996 | 1,500 | VERIFIED | pasa | 6,971 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1885261/1753477399Imagen%20de%20WhatsApp%202025-06-13%20a%20las%2016.11.23_d78b3d5e.jpg) |
| 40 | pulmosan hereda helix + propoleo 120ml | 12,000 | 70,000 | 58,000 | 0.829 | 2/2 | 0.996 | 200 | VERIFIED | pasa | 11,157 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/2195067/1783447900Pilmosan%20miel%201%20%281%29.jpg) |
| 41 | pulmosan nh hereda helix 120ml | 12,000 | 70,000 | 58,000 | 0.829 | 2/2 | 0.996 | 200 | VERIFIED | pasa | 11,158 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/2195069/1783448149Pilmosan%20NH%201%20%281%29.jpg) |
| 42 | desengrasante mama clean 2litros y medio | 22,000 | 44,800 | 22,800 | 0.509 | 1/1 | 0.996 | 3,297 | VERIFIED | pasa | 12,116 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/347677/17018768731701876873UYqZYpwTgA0GBOdWvejmjeWNydHrDiiauGwq3Ct7.png) |
| 43 | bolso mujer estilo que te acompañ siempr | 15,000 | 59,900 | 44,900 | 0.750 | 3/3 | 0.996 | 299 | VERIFIED | pasa | 9,605 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/2240649/391ada32-64ab-4e69-a3ab-d466b1c0711a.jpeg) |
| 44 | concha vitafer bolsa | 1,500 | 15,000 | 13,500 | 0.900 | 1/1 | 0.996 | 10,000 | VERIFIED | margen_absoluto_bajo | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1992222/1783094070principal%202.jpeg) |
| 45 | bestia negra megaoferta max | 8,000 | 79,900 | 71,900 | 0.900 | 1/1 | 0.996 | 99,542 | VERIFIED | pasa | 15,084 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/2100707/1772743902WhatsApp%20Image%202026-01-30%20at%202.16.08%20PM%20%281%29.jpeg) |
| 46 | kit de reconstrucción y crecimiento | 9,000 | 89,900 | 80,900 | 0.900 | 1/1 | 0.996 | 9,901 | VERIFIED | pasa | 15,028 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/2195519/1784728690WhatsApp%20Image%202026-07-14%20at%209.00.49%20AM-4.jpeg) |
| 47 | apolo andross 100ml rojo | 14,400 | 69,900 | 55,500 | 0.794 | 1/1 | 0.996 | 9,999 | VERIFIED | pasa | 9,770 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/2183677/1782221149WhatsApp%20Image%202026-06-23%20at%208.24.57%20AM.jpeg) |
| 48 | ashwagandha con proteina vegan | 25,000 | 89,900 | 64,900 | 0.722 | 3/3 | 0.996 | 8,990 | VERIFIED | pasa | 3,467 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1903966/1755723575ashawangha%20vegan%20-Photoroom.png) |
| 49 | honey bee pomada | 8,000 | 40,000 | 32,000 | 0.800 | 2/2 | 0.996 | 2,211 | VERIFIED | pasa | 14,973 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/627722/175794495883549e5c-54b2-4043-ad4b-ef5e545e28c1.png) |
| 50 | weleda skin food 30ml upsell | 4,000 | 40,000 | 36,000 | 0.900 | 1/1 | 0.996 | 1,990 | VERIFIED | pasa | 15,243 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1906688/1756141329FOTOS.jpg) |

## 7. Top-50 después (`rank_v2`, solo entregables)

«banda·cubeta·señales»: los tres niveles del orden y, en letras, las señales presentes (Va VARIABLE con ≥ 2 variaciones, Ve proveedor verificado, Fo ≥ 3 fotos, St stock ≥ 100; «··» ausente).

| rank v2 | título | precio | sugerido | margen COP | margen acotado | margen % | prov./cuentas | P(S≤2) | stock | estado | banda·cubeta·señales | rank v1 | foto |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | dropi cup tenis mcqueen stars + caja | 55,000 | 135,000 | 80,000 | 80,000 | 0.593 | 1/1 | 0.996 | 52,702 | VERIFIED | 5·5·3 VaVe··St | 4,163 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1898059/1781026048WhatsApp%20Image%202026-05-11%20at%205.03.30%20PM.jpeg) |
| 2 | t5 deportivo cronógrafo set 4 p | 97,000 | 210,000 | 113,000 | 113,000 | 0.538 | 1/1 | 0.996 | 152 | VERIFIED | 5·5·3 VaVe··St | 7,045 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1923221/1757620314H4032G-A.jpg) |
| 3 | reloj kairos dama pulso en acero | 97,580 | 225,000 | 127,420 | 127,420 | 0.566 | 1/1 | 0.996 | 285 | VERIFIED | 5·5·3 Va··FoSt | 5,857 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/349276/17018766791701876679AS157-001.png) |
| 4 | reloj reward metal cronografo | 90,000 | 180,000 | 90,000 | 90,000 | 0.500 | 1/1 | 0.996 | 11 | VERIFIED | 5·5·3 VaVeFo·· | 10,631 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/426611/1696517223RD81070L-2.jpg) |
| 5 | dispensador papel dropi cup | 40,000 | 200,000 | 160,000 | 88,000 | 0.800 | 1/1 | 0.996 | 165 | VERIFIED | 5·5·3 VaVe··St | 582 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/452569/17801605151714068173PF150.4.10-dropicup.png) |
| 6 | k5 reloj matrix + linterna y multiherram | 58,000 | 139,900 | 81,900 | 81,900 | 0.585 | 1/1 | 0.996 | 1 | VERIFIED | 5·5·3 VaVeFo·· | 6,133 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/526259/1700935483K5-1.jpg) |
| 7 | smarth g force | 190,000 | 280,000 | 90,000 | 90,000 | 0.321 | 1/1 | 0.996 | 148 | VERIFIED | 5·5·3 Va··FoSt | 20,128 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/538171/1701449903437005dd-f768-4e86-8719-d5e69a3615dd.jpeg) |
| 8 | chaqueta italiana importada | 100,500 | 190,000 | 89,500 | 89,500 | 0.471 | 1/1 | 0.996 | 538 | VERIFIED | 5·5·3 VaVe··St | 11,055 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/639522/17843029481781806423ChatGPT%20Image%2018%20jun%202026,%2001_11_46%20p.m.png) |
| 9 | 2 combo reloj + perfume | 105,000 | 230,000 | 125,000 | 125,000 | 0.543 | 1/1 | 0.996 | 894 | VERIFIED | 5·5·3 Va··FoSt | 6,485 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/903797/17173287704f910af2-175f-44a0-b80d-adbc1ffa0a6c.jpeg) |
| 10 | camilla masaje profesional plegable | 359,900 | 600,000 | 240,100 | 240,100 | 0.400 | 1/1 | 0.996 | 494 | VERIFIED | 5·5·3 VaVe··St | 15,244 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1394174/1729790648D_NQ_NP_949376-MLU69806241348_062023-O.webp) |
| 11 | semi gaban formal grecia | 103,000 | 185,000 | 82,000 | 82,000 | 0.443 | 1/1 | 0.996 | 734 | VERIFIED | 5·5·3 Va··FoSt | 12,355 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1674764/1739795434Grecia%20Blanco%20$103.000D-90D.jpg) |
| 12 | chaqueta beisbolera california | 95,500 | 180,000 | 84,500 | 84,500 | 0.469 | 1/1 | 0.996 | 370 | VERIFIED | 5·5·3 VaVe··St | 11,310 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1714635/1756837709Portada%20para%20Facebook%20Anuncion%20Nueva%20Temporada%20Minimalista%20Blanco%20%281080%20x%201080%20px%29%20%2829%29.png) |
| 13 | casco deportivo motocross enduro bicicle | 274,900 | 357,900 | 83,000 | 83,000 | 0.232 | 1/1 | 0.996 | 900 | VERIFIED | 5·5·3 Va··FoSt | 23,837 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1836801/17487121679.png) |
| 14 | cubrelecho unifaz | 54,394 | 143,311 | 88,917 | 88,917 | 0.620 | 1/1 | 0.996 | 9,999 | VERIFIED | 5·5·3 Va··FoSt | 3,353 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1851089/1751038604WhatsApp%20Image%202025-06-27%20at%2010.33.34%20AM%20%281%29.jpeg) |
| 15 | reposabrazos ajustable giratorio 360 | 90,000 | 180,000 | 90,000 | 90,000 | 0.500 | 1/1 | 0.996 | 297 | VERIFIED | 5·5·3 ··VeFoSt | 8,999 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1865679/1779903302MVPLUS-13.jpg) |
| 16 | calzado enfermería fit 030 | 84,000 | 180,000 | 96,000 | 96,000 | 0.533 | 1/1 | 0.996 | 599 | VERIFIED | 5·5·3 Va··FoSt | 6,926 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1896649/1754874110_MG_5748_4.jpg) |
| 17 | chaqueta beisbolera ocklajoma | 90,750 | 175,000 | 84,250 | 84,250 | 0.480 | 2/2 | 0.996 | 1,746 | VERIFIED | 5·5·3 VaVe··St | 5,124 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1903775/1756837852Portada%20para%20Facebook%20Anuncion%20Nueva%20Temporada%20Minimalista%20Blanco%20%281080%20x%201080%20px%29%20%2831%29.png) |
| 18 | combo reloj casio edifice + perfume gold | 120,000 | 200,000 | 80,000 | 80,000 | 0.400 | 1/1 | 0.996 | 983 | VERIFIED | 5·5·3 Va··FoSt | 15,119 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1918790/1757168854IMG-20250906-WA0035.jpg) |
| 19 | colageno con citrato madre pag 2 lleve 3 | 89,700 | 170,000 | 80,300 | 80,300 | 0.472 | 1/1 | 0.996 | 1,999 | VERIFIED | 5·5·3 ··VeFoSt | 10,623 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/2141712/1777513459AGUE%202.jpg) |
| 20 | bolso para dama 20241 | 67,000 | 150,000 | 83,000 | 83,000 | 0.553 | 1/1 | 0.991 | 115 | PENDING | 5·5·3 Va··FoSt | 21,640 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/851403/1715341381_CHO0812.jpg) |
| 21 | kit reflector solar 1000w control cyber | 174,900 | 259,900 | 85,000 | 85,000 | 0.326 | 1/1 | 0.996 | 274 | VERIFIED | 5·5·2 ··Ve··St | 13,636 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1638798/9d9abb8a-23f0-44e4-88c6-9b361435fddd.jpg) |
| 22 | combo bye bye grasa | 69,000 | 164,000 | 95,000 | 95,000 | 0.579 | 1/1 | 0.996 | 535 | VERIFIED | 5·5·2 ··Ve··St | 5,398 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1685520/1783107304WhatsApp%20Image%202026-07-02%20at%205.15.47%20PM.jpeg) |
| 23 | kit 2x1 reflector solar 400w cyber days | 174,900 | 269,900 | 80,000 | 80,000 | 0.300 | 1/1 | 0.996 | 251 | VERIFIED | 5·5·2 ··Ve··St | 5,630 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/2151144/592f5160-14a6-4f0a-ba17-858e1bfd962d.jpg) |
| 24 | combo instant virgin 5 | 119,500 | 269,700 | 150,200 | 150,200 | 0.557 | 1/1 | 0.996 | 1,000 | VERIFIED | 5·5·2 ··Ve··St | 5,946 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1812683/1746716577WhatsApp%20Image%202025-05-08%20at%209.07.48%20AM.jpeg) |
| 25 | nusport pre energy | 53,400 | 145,000 | 91,600 | 91,600 | 0.632 | 1/1 | 0.996 | 518 | VERIFIED | 5·5·2 Va····St | 3,438 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1847030/1749739372PRE-ENERGY-900GR-copia-1.webp) |
| 26 | 3 super gol + crema | 128,000 | 209,900 | 81,900 | 81,900 | 0.390 | 1/1 | 0.996 | 998 | VERIFIED | 5·5·2 ····FoSt | 15,568 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1960580/1760150048WhatsApp%20Image%202025-09-12%20at%202.21.11%20PM.jpeg) |
| 27 | maleta 114 mas tenis force one | 90,000 | 170,000 | 80,000 | 80,000 | 0.471 | 1/1 | 0.996 | 4,500 | VERIFIED | 5·5·2 Va····St | 10,550 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/2003064/1763829033WhatsApp%20Image%202025-11-22%20at%2011.22.36%20AM%20%281%29.jpeg) |
| 28 | nuevas zapatillas dama comodas 2026 | 60,900 | 149,000 | 88,100 | 88,100 | 0.591 | 1/1 | 0.996 | 472 | VERIFIED | 5·5·2 ··Ve··St | 4,904 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/2203793/1784155583WhatsApp%20Image%202026-07-15%20at%205.29.23%20PM.jpeg) |
| 29 | smart watch serie 6 w 26 plus 2022 | 39,000 | 149,000 | 110,000 | 85,800 | 0.738 | 1/1 | 0.996 | 1,000 | VERIFIED | 5·5·2 Va····St | 1,262 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/69933/17030252521703025252UfNHFwfYY0yaGYpRNhZqY15dMZGGu3eJuI496UW8.jpeg) |
| 30 | marcadores vinilo x9 punta plana | 131,139 | 211,900 | 80,761 | 80,761 | 0.381 | 1/1 | 0.996 | 20 | VERIFIED | 5·5·2 ··VeFo·· | 16,984 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/77835/17030217311703021731Marcadores%20De%20Vinilo%20X9%20Punta%20Plana%2030%20Mm%20Globos%20Vidrio%20ET564%206.jpg) |
| 31 | chaqueta en cuero tex m20 para hombre | 70,990 | 159,990 | 89,000 | 89,000 | 0.556 | 1/1 | 0.996 | 400 | VERIFIED | 5·5·2 Va····St | 6,143 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/83382/17030192611703019261116.png) |
| 32 | bies bolera en gamuza para hombre | 90,990 | 199,990 | 109,000 | 109,000 | 0.545 | 1/1 | 0.996 | 400 | VERIFIED | 5·5·2 Va····St | 6,581 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/83398/1703019250170301925021.png) |
| 33 | chaqueta cazadora en gamuza para hombre | 909,990 | 1,599,990 | 690,000 | 690,000 | 0.431 | 1/1 | 0.996 | 1,200 | VERIFIED | 5·5·2 Va····St | 12,757 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/83403/170301924917030192496.png) |
| 34 | kit mascotas-neceser canino | 100,000 | 198,000 | 98,000 | 98,000 | 0.495 | 1/1 | 0.996 | 299 | VERIFIED | 5·5·2 Va····St | 9,566 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/293526/17018828281701882828RYdYFwabF2huyRMj2wHo1qQ7cnLmHhFudYQEcMPi.jpg) |
| 35 | reloj kairos dama pulso en acero | 97,580 | 225,000 | 127,420 | 127,420 | 0.566 | 1/1 | 0.996 | 307 | VERIFIED | 5·5·2 Va····St | 5,847 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/349190/17018766921701876692AS175-301.png) |
| 36 | 1953g dig reloj joefox metalico hombre | 62,000 | 159,900 | 97,900 | 97,900 | 0.612 | 1/1 | 0.996 | 88 | VERIFIED | 5·5·2 VaVe···· | 4,351 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/452614/16978421577896220705736_564939102023121916.jpg) |
| 37 | camion montable truck andadera | 114,312 | 230,900 | 116,588 | 116,588 | 0.505 | 1/1 | 0.996 | 99 | VERIFIED | 5·5·2 ··VeFo·· | 9,070 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/563029/1702668043Cami%C3%B3n%20Montable%20Truck%20Andadera%20Juguete%20Infantil%20Ni%C3%B1as%20PF960-2%202.jpg) |
| 38 | soplete encendedor antorcha flameador fl | 38,000 | 120,000 | 82,000 | 82,000 | 0.683 | 1/1 | 0.996 | 100 | VERIFIED | 5·5·2 ··Ve··St | 2,387 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/565973/1702835978WhatsApp%20Image%202023-12-15%20at%2012.24.42%20PM.jpeg) |
| 39 | soporte bicicletas para camioneta | 175,100 | 265,000 | 89,900 | 89,900 | 0.339 | 1/1 | 0.996 | 3,002 | VERIFIED | 5·5·2 Va····St | 17,802 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/577028/1775592967038_01.jpg) |
| 40 | lampara colgante techo decorativa modern | 250,000 | 370,000 | 120,000 | 120,000 | 0.324 | 1/1 | 0.996 | 170 | VERIFIED | 5·5·2 ··Ve··St | 19,892 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/593960/177835335926d09ab6-4020-4d78-9783-690f0a818eae.png) |
| 41 | tenis puma | 50,000 | 150,000 | 100,000 | 100,000 | 0.667 | 1/1 | 0.996 | 200 | VERIFIED | 5·5·2 Va····St | 2,707 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/594600/1705161489ecommerce%20colombia.png) |
| 42 | bolso bandolero + i8 ultrabig2.0 | 100,000 | 180,000 | 80,000 | 80,000 | 0.444 | 1/1 | 0.996 | 897 | VERIFIED | 5·5·2 Va····St | 12,242 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/705084/1710266185Captura%20de%20pantalla%202024-03-12%20a%20la%28s%29%2012.54.20%20p.%20m..png) |
| 43 | protector puerta carro anti portazo x1 | 171,000 | 350,000 | 179,000 | 179,000 | 0.511 | 1/1 | 0.996 | 2,000 | VERIFIED | 5·5·2 Va····St | 7,614 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/724783/177126584140%20max%20pro.png) |
| 44 | 5 paletas de sombras x 240.000 pesos | 40,600 | 270,000 | 229,400 | 89,320 | 0.850 | 1/1 | 0.996 | 3,000 | VERIFIED | 5·5·2 Va····St | 169 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/750254/1712263196PROMOCION_PALETAS_DE_SOMBRAS_W7_.jpg) |
| 45 | combo gomas te matcha 3 unds | 114,000 | 199,900 | 85,900 | 85,900 | 0.430 | 1/1 | 0.996 | 996 | VERIFIED | 5·5·2 ··Ve··St | 12,948 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/805501/1714185289Copia%20de%20Copia%20de%200S9A0326.jpg) |
| 46 | play boy 2.0 | 60,000 | 150,000 | 90,000 | 90,000 | 0.600 | 1/1 | 0.996 | 414 | VERIFIED | 5·5·2 Va····St | 4,482 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/834080/1715026653WhatsApp%20Image%202024-05-06%20at%202.34.24%20PM.jpeg) |
| 47 | homepod mini | 399,900 | 639,900 | 240,000 | 240,000 | 0.375 | 1/1 | 0.996 | 100 | VERIFIED | 5·5·2 Va····St | 16,853 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/837182/1715108500D_NQ_NP_701541-MPE45469397439_042021-O.webp) |
| 48 | sagrada familia l 08 | 140,000 | 240,000 | 100,000 | 100,000 | 0.417 | 1/1 | 0.996 | 1,000 | VERIFIED | 5·5·2 ····FoSt | 13,884 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/847970/SF-L-8.jpg) |
| 49 | jesus lienzo 13 | 140,000 | 240,000 | 100,000 | 100,000 | 0.417 | 1/1 | 0.996 | 2,000 | VERIFIED | 5·5·2 ····FoSt | 7,278 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/848036/1776890305Gemini_Generated_Image_ym4soaym4soaym4s.png) |
| 50 | lienzos modernos 04 | 140,000 | 240,000 | 100,000 | 100,000 | 0.417 | 1/1 | 0.996 | 1,000 | VERIFIED | 5·5·2 ····FoSt | 13,936 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/848211/LIENZOS-MODERNOS-04.png) |

## 8. Columnas persistidas

El build tiene las columnas de ranking escritas en 142,465 filas de `winners_v2` (`ranking-v3` en 142,465 filas); entregables persistidos: **26,890**; recalculados aquí con `ranking-v3`: **26,890**. Frente al cálculo de este informe (listados de este momento): `is_deliverable` difiere en 0 candidatos; `rank_v2` difiere en 3,927 de 26,890 entregables en ambos (máx. |Δ| = 2,741; un cambio arriba desplaza a todos los de abajo); el top-100 persistido y el recalculado comparten 100 de 100. El loader y los hashes cambian `products` / `image_hashes` mientras tanto (H-265).

_Tiempo: 44.7 s._
