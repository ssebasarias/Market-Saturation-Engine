# ranking-v4f sobre `cv2.8`: compuerta de valor y orden

- Generado: 2026-09-28 14:18 (hora local) por `scripts/ranking_report.py` (rama `desarrollo`, commit `f1a48b7`; BD `mse_dev` en localhost:5434).
- Comando: `py scripts/ranking_report.py --build cv2.8 --top 50 --out <este archivo>`.
- **Ranking usado: `ranking-v4f` (winners_v2.ranking_version).** Registrado en `winners_v2.ranking_version`: `ranking-v4f` en 142,465 filas.
- Solo lectura: la compuerta y el orden se calculan en memoria con `RANKINGS['ranking-v4f']` de `saturation_engine/services/winners_v2/ranking.py`. Precios, stock, fotos y proveedores son los de los listados **de hoy** en `products` (el loader los actualiza), no los del momento del build.
- Candidatos del build (`is_candidate`, orden v1 `rank`): **65,430**.

## 1. Referencia del catálogo

Listados activos `PRODUCT` con precio de venta y sugerido ≥ 1,000 COP: 213,694. Cociente sugerido / venta (lo que el proveedor sugiere cobrar sobre lo que cobra al dropshipper):

| percentil | p5 | p10 | p25 | p50 | p75 | p90 | p95 | p99 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| sugerido / venta | 1 | 1.069 | 1.250 | 1.553 | 2 | 2.606 | 3.196 | 5.020 |

- **p25 = 1.250** → margen relativo 0.200: el umbral `margin_rel_min = 0.20` excluye el cuartil inferior del catálogo.
- **p95 = 3.196** → `markup_cap = 3.2`: el sugerido se cree hasta 3.2 × el precio del proveedor para el margen acotado.

Proveedores: 8,094; `user_verified` = sí en 242. Planes más frecuentes:

| plan | proveedores |
|---|---:|
| SUPPLIER PREMIUM | 7,895 |
| Plan1000 | 105 |
| SUPPLIER AUTO FILL | 14 |
| Plan3000 | 9 |
| GGP PREMIUM | 8 |
| Plan2000 | 7 |

Productos sin `hygiene_version` (su `listing_kind` nunca se clasificó): 14,249 de 230,358.

## 2. Distribución de los candidatos de `cv2.8`

Tres grupos: los **50 primeros** por el `rank` v1, **todos** los candidatos y el **grupo de valor** (precio de venta ≥ 30,000 COP y margen relativo ≥ 0.40). Porcentajes sobre cada grupo. Precios: mediana de los listados vendibles del clúster; margen relativo = `margin_est` (mediana de (sugerido − venta) / sugerido, precios < 1,000 y márgenes > 0.90 descartados); stock = `warehouse_product[].stock` + `variations[].stock`; fotos = filas de `product_images` (1 si solo hay la URL principal).

| variable | top-50 v1 | todos | grupo de valor | entregables ranking-v4f |
|---|---:|---:|---:|---:|
| n | 50 | 65,430 | 11,055 | 38,046 |
| listado representativo `PRODUCT` | 100.0 % (50) | 100.0 % (65,430) | 100.0 % (11,055) | 100.0 % (38,046) |
| precio de venta (proveedor) p10 / p20 / p50 / p90 | 3,450 / 3,900 / 11,512 / 22,300 | 9,900 / 15,082 / 35,000 / 125,505 | 31,900 / 35,000 / 50,000 / 94,000 | 15,000 / 18,700 / 32,000 / 75,000 |
| precio sugerido p50 | 59,900 | 60,000 | 100,000 | 58,000 |
| sugerido / venta p50 | 5.660 | 1.556 | 1.905 | 1.650 |
| sugerido / venta > 3.2 (p95 del catálogo) | 98.0 % (49) | 5.6 % (3,652) | 1.7 % (185) | 4.9 % (1,872) |
| margen relativo p50 | 0.823 | 0.355 | 0.475 | 0.391 |
| margen relativo < 0.20 | 0.0 % (0) | 22.0 % (14,406) | 0.0 % (0) | 17.8 % (6,756) |
| sin precio sugerido plausible | 0.0 % (0) | 9.7 % (6,317) | 0.0 % (0) | 11.2 % (4,267) |
| margen absoluto p50 (COP) | 44,900 | 20,000 | 53,000 | 20,500 |
| margen acotado p50 / p95 (COP, sugerido ≤ 3.2 × venta) | 23,528 / 55,000 | 20,000 / 80,000 | 53,000 / 105,000 | 20,200 / 64,100 |
| stock total p50 | 2,151 | 149 | 200 | 159 |
| stock total = 0 | 0.0 % (0) | 0.0 % (7) | 0.0 % (0) | 0.0 % (0) |
| stock total ≥ 100 | 100.0 % (50) | 70.1 % (45,899) | 76.3 % (8,432) | 72.4 % (27,552) |
| VARIABLE | 2.0 % (1) | 21.9 % (14,310) | 21.4 % (2,363) | 26.2 % (9,950) |
| VARIABLE con ≥ 2 variaciones | 2.0 % (1) | 20.8 % (13,593) | 20.5 % (2,264) | 24.6 % (9,375) |
| COMBO | 0.0 % (0) | 0.0 % (4) | 0.0 % (0) | 0.0 % (0) |
| proveedor «SUPPLIER PREMIUM» | 100.0 % (50) | 98.6 % (64,524) | 97.6 % (10,787) | 98.5 % (37,474) |
| proveedor `user_verified` | 20.0 % (10) | 14.0 % (9,143) | 10.4 % (1,150) | 13.9 % (5,277) |
| fotos p50 | 1 | 1 | 1 | 1 |
| ≥ 3 fotos | 6.0 % (3) | 4.8 % (3,115) | 4.6 % (506) | 5.0 % (1,893) |
| foto comprobada (hash OK hoy, o embedding sin descargas fallidas) | 100.0 % (50) | 94.0 % (61,489) | 94.4 % (10,437) | 98.5 % (37,487) |
| sin foto o foto rota | 0.0 % (0) | 2.3 % (1,503) | 1.1 % (125) | 0.0 % (0) |
| palabras informativas del título p50 | 3.500 | 3 | 3 | 4 |
| título ≤ 1 palabra informativa | 2.0 % (1) | 7.7 % (5,024) | 15.7 % (1,741) | 0.0 % (0) |
| título ≤ 2 palabras informativas | 28.0 % (14) | 26.3 % (17,234) | 34.3 % (3,791) | 19.9 % (7,561) |
| longitud del título p50 (caracteres) | 29 | 29 | 26 | 30 |
| con concepto (`product_concepts`) | 14.0 % (7) | 6.6 % (4,302) | 7.3 % (808) | 6.1 % (2,332) |
| concepto «no vendible» | 0.0 % (0) | 0.1 % (71) | 0.2 % (21) | 0.1 % (35) |
| 1 listado vendible | 8.0 % (4) | 90.2 % (59,024) | 87.4 % (9,661) | 91.3 % (34,737) |
| 1 proveedor (`n_suppliers` del build) | 100.0 % (50) | 98.8 % (64,669) | 98.5 % (10,892) | 98.7 % (37,557) |
| más cuentas que identidades (sg-v1) | 0.0 % (0) | 0.0 % (0) | 0.0 % (0) | 0.0 % (0) |
| P(S ≤ 2) p50 | 0.996 | 0.996 | 0.996 | 0.996 |
| VERIFIED | 100.0 % (50) | 57.3 % (37,517) | 59.5 % (6,579) | 56.3 % (21,408) |
| product_id p50 (antigüedad) | 1,901,996 | 1,896,706 | 1,756,556 | 1,920,244 |

## 3. Qué tienen en común los primeros de v1

- **Sugerido inflado:** mediana sugerido / venta = 5.66 en el top-50 frente a 1.56 en todos los candidatos; 49 de 50 están por encima del p95 del catálogo (3.20) y 29 por encima del p99 (5.02). El `winner_score` v1 suma 0.02 · margen relativo; con `P(S ≤ 2)` en su techo (0.9995) para miles de candidatos, ese término decide el orden, y el margen relativo más alto lo tienen los artículos baratos con un sugerido de 6–10 × (H-260).
- **Baratos:** precio de venta p50 = 11,512 COP (todos: 35,000; grupo de valor: 50,000).
- **Listados únicos:** 4 de 50 con un solo listado vendible y 50 con un solo proveedor (H-214).
- **Pasan la compuerta:** 22 de 50.
- **Frente al grupo de valor** (11,055): margen acotado p50 23,528 COP frente a 53,000; sugerido / venta p50 5.66 frente a 1.90. En señales de listado el top-50 no es peor: VARIABLE 2.0 % (1) frente a 21.4 % (2,363), ≥ 3 fotos 6.0 % (3) frente a 4.6 % (506), VERIFIED 100.0 % (50) frente a 59.5 % (6,579). Lo que los separa es el valor por venta (precio y margen real), no la calidad del listado.

## 4. Compuerta de valor

Umbrales (`ranking-v4f`): `{"listing_kinds": ["PRODUCT"], "sale_price_min_cop": null, "margin_rel_min": null, "require_stock": true, "generic_title_max_tokens": 1, "require_photo": true, "exclude_placeholder_photo": true, "margin_abs_min_cop": null, "cost": {"min_known_cop": 1000.0, "max_cop": 150000.0, "cod_cost_cop": 30500.0, "max_markup": 3.2, "demand_exempt_rotation": 50.0, "comparable_min_ratio": 0.5, "overpriced_ratio": 2.0, "min_peers": 5, "min_peers_overpriced": 10}, "exclude_non_product_photo": true, "photo_detector": "foto-siglip-lr-v1"}`.

| regla | excluye (con otras) | excluye solo ella |
|---|---:|---:|
| `listing_kind` (listado que no es PRODUCT) | 0 | 0 |
| `precio_bajo` (precio del proveedor bajo) | 0 | 0 |
| `margen_bajo` (margen relativo bajo) | 0 | 0 |
| `margen_desconocido` (sin precio sugerido plausible) | 0 | 0 |
| `sin_stock` (sin stock en ningún listado) | 7 | 4 |
| `titulo_generico` (título genérico) | 5,024 | 3,199 |
| `sin_foto` (sin foto válida) | 2,998 | 1,558 |
| `margen_absoluto_bajo` (margen por venta bajo (< 20,000 COP)) | 0 | 0 |
| `costo_desconocido` (sin costo del proveedor) | 0 | 0 |
| `costo_alto` (costo alto para contraentrega (> 150,000 COP)) | 4,518 | 629 |
| `baratija` (baratija: al precio que admite su tipo no cubre un pedido contraentrega (≈ 30,500 COP)) | 19,183 | 9,212 |
| `caro_para_su_tipo` (caro para su tipo (≥ 2 × lo que cuestan productos parecidos)) | 11,084 | 1,566 |

**Entregables: 38,046 de 65,430 candidatos (58.1 %).**

### 4.1 Sensibilidad de los umbrales

Cada fila cambia **un** umbral y deja los demás en su valor de `ranking-v4f`; «excluidos por la regla» cuenta los candidatos que esa regla excluye (con cualquier otra), «entregables» el total que pasa la compuerta.

| umbral | excluidos por la regla | solo por la regla | entregables |
|---|---:|---:|---:|
| `sale_price_min_cop` = 10000 | 6,621 | 398 | 37,648 |
| `sale_price_min_cop` = 15000 | 11,953 | 2,975 | 35,071 |
| `sale_price_min_cop` = 17000 | 14,924 | 5,666 | 32,380 |
| `sale_price_min_cop` = 20000 | 18,500 | 8,819 | 29,227 |
| `sale_price_min_cop` = 30000 | 28,180 | 17,022 | 21,024 |
| `margin_rel_min` = 0.1 | 8,710 | 4,126 | 29,653 |
| `margin_rel_min` = 0.15 | 11,370 | 5,240 | 28,539 |
| `margin_rel_min` = 0.2 | 14,406 | 6,756 | 27,023 |
| `margin_rel_min` = 0.3 | 23,060 | 11,521 | 22,258 |
| `margin_rel_min` = 0.4 | 32,858 | 17,101 | 16,678 |
| `generic_title_max_tokens` = 0 | 522 | 232 | 41,013 |
| `generic_title_max_tokens` = 1 ← ranking-v4f | 5,024 | 3,199 | 38,046 |
| `generic_title_max_tokens` = 2 | 17,234 | 10,760 | 30,485 |
| `generic_title_max_tokens` = 3 | 34,753 | 21,856 | 19,389 |

### 4.2 Títulos que excluiría la regla de título (muestra con semilla)

Candidatos que **solo** la regla de título excluiría con `generic_title_max_tokens = 2` (la propuesta del encargo), por número de palabras informativas; muestra aleatoria con semilla 20260925. Sirve para leer a mano (D-232) si «2 palabras» significa «genérico».

- **0 palabras** (232 candidatos): «r267»; «promo 247 x3»; «t7041»; «promo»; «jg hm bt»; «promo 496 x 3»; «y2490»; «promo 386 x3»; «promo 873 x 3»; «promo 382 x3»; «promo 375 x3»; «promo 703 x 3»; «sk 3000»; «promo 897 x 3»; «promo 861 x3»; «k202»; «500 ml»; «promo 686 x 3»; «r272»; «promo 445 x 3»; «ref 861»; «promo 182 x3»; «promo 460 x3»; «promo 772»; «promo 364 x 3»; «pack x 2 bl pa»; «mg»; «promo 642 x 3»; «promo 677 x 3»; «promo 744 x 3»

- **1 palabras** (2,967 candidatos): «iprossmen»; «invincible 2»; «navidad 223»; «flores 04»; «audifonos xo-x39»; «promo 258 caballero x3»; «beatrice»; «cartuchera»; «30 tres piezas 2023»; «navidad 147»; «navidad 152»; «vestido»; «felinos 15»; «bala 1099»; «ciudades 27»; «1 nfactor 450g»; «delineadores x 6 unidades»; «lavish»; «garfio»; «99 tres piezas 2023»; «felinos 04»; «beisboleras»; «navidad 35»; «promo-02 caballero»; «cartuchera»; «glowboost»; «acutrax»; «jg01»; «buzochaquetabalaclavap»; «cristo 54»

- **2 palabras** (7,561 candidatos): «24 horas original arrugas»; «conj spiderman super»; «secuenciador sencillo»; «bolichero brillos»; «camiseta invinsible 4»; «gorra beisbolera»; «agobi testosterone»; «shampoo hombre»; «manteca reparadora 100g»; «termo botella»; «palo de rosa»; «lancome idole»; «morral reno»; «kit basico»; «mocasin dama u05»; «pala para hielo»; «ciudades lienzo 19»; «bomba mágica»; «conjunto estampado»; «body erotico»; «didáctico para baño»; «vegetto blue»; «remolacha vtl»; «inulina de achicoria»; «figura humana 03»; «boquillas hidrolavadora»; «aretas reliquias»; «1 aclarante 1 antiacné original»; «sliders spool mt 15»; «bolso alo 1.1»

## 5. Orden `winner_score_v2`

`winner_score_v2 = banda + cubeta_margen / 10 + señales / 100 + fracción_margen / 10⁴` (lexicográfico, `docs/winners-v2.md` §12). Banda 5…1 = lfdr ≤ 0.01, 0.02, 0.05, 0.10, 0.20; cubeta 0…5 = margen acotado ≥ 5k, 10k, 20k, 40k, 80k COP; señales 0…4 = VARIABLE con ≥ 2 variaciones (Va), proveedor verificado (Ve), ≥ 3 fotos (Fo), stock ≥ 100 (St). Empates: P(S ≤ 2), luego el `product_id` más antiguo.

| banda | entregables |
|---|---:|
| 5 | 21,109 |
| 4 | 3,088 |
| 3 | 3,741 |
| 2 | 4,631 |
| 1 | 5,477 |

| cubeta de valor | entregables |
|---|---:|
| 5 | 2,831 |
| 4 | 8,694 |
| 3 | 15,569 |
| 2 | 7,488 |
| 1 | 3,464 |

| señales | entregables |
|---|---:|
| 5 | 2 |
| 4 | 113 |
| 3 | 1,466 |
| 2 | 10,128 |
| 1 | 19,803 |
| 0 | 6,534 |

| señal | entregables con la señal |
|---|---:|
| variable | 9,375 |
| verified_supplier | 5,277 |
| photos | 1,893 |
| stock | 27,552 |
| demand | 822 |

Empates de puntaje resueltos por el desempate: 17,833 de 38,046.

Coinciden 0 clústeres entre el top-50 v1 y el top-50 v2.

## 6. Top-50 antes (orden v1 `rank`)

«prov./cuentas» = identidades `sg-v1` / cuentas entre los listados vendibles de hoy; «compuerta» = reglas que lo excluyen (o «pasa»).

| rank v1 | título | precio | sugerido | margen COP | margen % | prov./cuentas | P(S≤2) | stock | estado | compuerta | rank v2 | foto |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | balinera koy koy dtj | 4,600 | 30,000 | 25,400 | 0.847 | 1/1 | 0.996 | 2,000 | VERIFIED | baratija | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/2036409/1768419383KOYO%2001.png) |
| 2 | pin de uñas | 3,500 | 30,000 | 26,500 | 0.883 | 1/1 | 0.996 | 1,848 | VERIFIED | baratija | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/949629/1720453952WhatsApp%20Image%202024-07-08%20at%2010.51.59%20AM.jpeg) |
| 3 | cuadros religiosos en mdf | 25,000 | 190,000 | 170,000 | 0.895 | 1/1 | 0.996 | 5,200 | VERIFIED | pasa | 7,786 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1963194/1760540926Ref%2001.jpg) |
| 4 | caiman mini | 1,000 | 5,500 | 4,500 | 0.818 | 1/1 | 0.996 | 3,297 | VERIFIED | baratija | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1469963/1731509694B4862-3$1.jpg) |
| 5 | pines de uñas | 2,500 | 25,000 | 22,500 | 0.900 | 1/1 | 0.996 | 317 | VERIFIED | baratija | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/953973/1720472751WhatsApp%20Image%202024-07-08%20at%204.05.32%20PM.jpeg) |
| 6 | balinera pfi 6004 pfi dtj [número] | 5,500 | 30,000 | 24,500 | 0.817 | 1/1 | 0.996 | 1,500 | VERIFIED | baratija | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1635693/1737482746Rodamiento%2002.png) |
| 7 | roll on purpura x 1 | 7,000 | 59,900 | 52,900 | 0.883 | 2/2 | 0.996 | 979 | VERIFIED | baratija | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/874896/1716307309ROLL%20ON%20PURPURA%20.png) |
| 8 | audifonos manoslibres speed song sg 151 | 3,000 | 25,000 | 22,000 | 0.883 | 2/2 | 0.996 | 556 | VERIFIED | baratija | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1903648/1755793385Audifonos%20Alambricos%20Sg-151%20colores.webp) |
| 9 | x6 unidad lubricante sexual caliente 5g | 13,500 | 49,900 | 35,150 | 0.733 | 1/1 | 0.996 | 39,998 | VERIFIED | baratija | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1825377/1747670707image-tool-lambda.webp) |
| 10 | regalo de amor y amistad bolso para dama | 15,000 | 59,900 | 44,900 | 0.750 | 3/3 | 0.996 | 419 | VERIFIED | pasa | 12,545 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/2244761/1c3b095b-494e-4bf0-ae05-23620b9e2e9b.jpeg) |
| 11 | roll on amarillo x 1 | 7,000 | 54,900 | 47,900 | 0.871 | 2/2 | 0.996 | 985 | VERIFIED | baratija | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/874860/1716306739ROLL%20ON%20AMARILLO%20.png) |
| 12 | x6 gel lubricante famenino esimulante | 13,500 | 49,900 | 36,400 | 0.728 | 1/1 | 0.996 | 60,000 | VERIFIED | pasa | 4,018 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1825402/1747671691eyJidWNrZXQiOiJ3YTEweC52MiIsImtleSI6IjUxMTE2MTU0LWY4MzYtNGE5NC1iZjcwLTM4NmRlNGEwNDJlZS5qcGciLCJlZGl0cyI6eyJyZXNpemUiOnsid2lkdGgiOjMwMCwiaGVpZ2h0IjozMDAsImZpdCI6ImNvdmVyIn0sInJvdGF0ZSI6bnVsbH19.webp) |
| 13 | nad resveratrol con proteina creatina | 25,000 | 89,900 | 64,900 | 0.722 | 4/4 | 0.996 | 11,975 | VERIFIED | pasa | 4,029 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1903936/1755722232NAD%20CREATINA-Photoroom.png) |
| 14 | ashwagandha con proteina creatina | 25,000 | 89,900 | 64,900 | 0.722 | 4/4 | 0.996 | 11,987 | VERIFIED | pasa | 694 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1904028/1755725943ashawangha%20creatina-Photoroom.png) |
| 15 | banda para el cabello | 1,000 | 4,600 | 3,600 | 0.783 | 1/1 | 0.996 | 3,294 | VERIFIED | baratija | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1466127/1731440789B4669-LX$1.jpg) |
| 16 | llavero en cuero pu bmw de lujo | 6,900 | 49,500 | 42,600 | 0.861 | 2/2 | 0.996 | 684 | VERIFIED | baratija | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/2209478/1784751849D_NQ_812051-MCO114963517201_072026-OO.jpg) |
| 17 | uro gomitas envase de 60 y obsequio | 20,000 | 84,950 | 64,950 | 0.708 | 4/4 | 0.996 | 8,018 | VERIFIED | pasa | 4,861 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1900055/1764013807URO%20BLACK%20FRIDAY%202.png) |
| 18 | vividadame x 2 | 7,000 | 59,900 | 45,900 | 0.766 | 3/3 | 0.996 | 2,981 | VERIFIED | baratija, titulo_generico | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/874952/1716308053VIVIDADAME%20.png) |
| 19 | inhalador nasal rinitis forel | 3,900 | 23,900 | 20,000 | 0.837 | 2/2 | 0.996 | 1,960 | VERIFIED | baratija | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/2171104/1780758782ChatGPT%20Image%206%20jun%202026,%2010_09_34%20a.m..png) |
| 20 | inhalador forel nasal portable | 3,900 | 23,900 | 20,000 | 0.837 | 2/2 | 0.996 | 1,960 | VERIFIED | baratija | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/2171114/1780759247ChatGPT%20Image%206%20jun%202026,%2010_09_34%20a.m..png) |
| 21 | inhalador portable nariz forel | 3,900 | 23,900 | 20,000 | 0.837 | 2/2 | 0.996 | 1,960 | VERIFIED | baratija | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/2171123/1780759429ChatGPT%20Image%206%20jun%202026,%2010_09_34%20a.m..png) |
| 22 | inhalador congestión forel nariz | 3,900 | 23,900 | 20,000 | 0.837 | 2/2 | 0.996 | 1,960 | VERIFIED | baratija | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/2171129/1780759597ChatGPT%20Image%206%20jun%202026,%2010_09_34%20a.m..png) |
| 23 | inhalador congestión nasal forel | 3,900 | 23,900 | 20,000 | 0.837 | 2/2 | 0.996 | 1,960 | VERIFIED | baratija | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/2171136/1780759770ChatGPT%20Image%206%20jun%202026,%2010_09_34%20a.m..png) |
| 24 | inhalador nasal combo forel | 3,900 | 23,900 | 20,000 | 0.837 | 2/2 | 0.996 | 1,960 | VERIFIED | baratija | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/2171158/1780760405ChatGPT%20Image%206%20jun%202026,%2010_09_34%20a.m..png) |
| 25 | portable forel inhalador nasal | 3,900 | 23,900 | 20,000 | 0.837 | 2/2 | 0.996 | 1,960 | VERIFIED | baratija | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/2171163/1780760587ChatGPT%20Image%206%20jun%202026,%2010_09_34%20a.m..png) |
| 26 | forel inhalador portable nasal | 3,900 | 23,900 | 20,000 | 0.837 | 2/2 | 0.996 | 1,957 | VERIFIED | baratija | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/2171154/1780760257ChatGPT%20Image%206%20jun%202026,%2010_09_34%20a.m..png) |
| 27 | x1 dilatador anal exxtreme 20ml | 16,500 | 54,900 | 35,900 | 0.699 | 1/1 | 0.996 | 26,997 | VERIFIED | pasa | 4,006 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1825468/1747674500eyJidWNrZXQiOiJ3YTEweC52MiIsImtleSI6IjhmYzc5ZTkzLTBiNGMtNDMyOS1iNjY3LTYwMmFlM2EwNTkxYi5qcGciLCJlZGl0cyI6eyJyZXNpemUiOnsid2lkdGgiOjMwMCwiaGVpZ2h0IjozMDAsImZpdCI6ImNvdmVyIn0sInJvdGF0ZSI6bnVsbH19.webp) |
| 28 | oro liquido capilar 60ml | 12,200 | 69,900 | 57,700 | 0.825 | 1/1 | 0.996 | 10,000 | VERIFIED | baratija | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/2150946/17788735791778772873WhatsApp%20Image%202026-05-14%20at%2009.32.55-dropicup.png) |
| 29 | mary ruth con registro invima | 29,000 | 99,500 | 70,000 | 0.704 | 4/4 | 0.996 | 2,091 | VERIFIED | pasa | 11,237 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1899875/1755187586Plantilla%20productos%20LIFE.png) |
| 30 | nails repailing | 12,000 | 69,500 | 57,500 | 0.827 | 2/2 | 0.996 | 3,259 | VERIFIED | baratija | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/307952/1755899255nail.....jpg) |
| 31 | te x30 + vascu glow | 20,000 | 70,000 | 50,000 | 0.750 | 2/2 | 0.996 | 4,293 | VERIFIED | pasa | 1,838 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1919861/1757346038Imagen%20de%20WhatsApp%202025-09-08%20a%20las%2009.33.40_e3f72de4.jpg) |
| 32 | shampoo en barra x2 c-o | 15,000 | 73,900 | 58,900 | 0.745 | 3/3 | 0.996 | 9,130 | VERIFIED | pasa | 61 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/2118562/1774704840WhatsApp%20Image%202026-02-04%20at%208.25.50%20AM.jpeg) |
| 33 | photenx x 500 ml fitovit | 20,000 | 79,900 | 59,900 | 0.750 | 3/3 | 0.996 | 2,997 | VERIFIED | pasa | 4,216 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1931733/17583093431738695228IMG_3387.png) |
| 34 | mega briom x1.000 ml fitovit | 20,000 | 79,900 | 59,900 | 0.750 | 3/3 | 0.996 | 2,984 | VERIFIED | pasa | 3,955 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1931731/17583092651738695107IMG_3373.png) |
| 35 | 8 colagenos x1.000 ml fitovit | 20,000 | 79,900 | 59,900 | 0.750 | 3/3 | 0.996 | 2,907 | VERIFIED | pasa | 537 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1931722/17583088311738694739IMG_3380.png) |
| 36 | megacr-brin x1000 ml fitovit | 20,000 | 79,900 | 59,900 | 0.750 | 3/3 | 0.996 | 2,671 | VERIFIED | pasa | 2,841 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1913401/17567633871738695160IMG_3394.png) |
| 37 | gel aclarante | 13,000 | 72,450 | 59,450 | 0.821 | 2/2 | 0.996 | 1,893 | VERIFIED | pasa | 2,311 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1665074/175849040549c0dd34-e22e-48d4-99f1-6f4fb0f86f4b.png) |
| 38 | crema piel de bebe ultra humectante | 11,025 | 64,000 | 52,975 | 0.827 | 2/2 | 0.996 | 550 | VERIFIED | baratija | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1382904/1729646018Photoroom_20240212_003437%202.JPG) |
| 39 | moño de red x2 und | 15,000 | 59,900 | 44,900 | 0.750 | 3/3 | 0.996 | 1,500 | VERIFIED | pasa | 7,763 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1885261/1753477399Imagen%20de%20WhatsApp%202025-06-13%20a%20las%2016.11.23_d78b3d5e.jpg) |
| 40 | pulmosan hereda helix + propoleo 120ml | 12,000 | 70,000 | 58,000 | 0.829 | 2/2 | 0.996 | 200 | VERIFIED | baratija | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/2195067/1783447900Pilmosan%20miel%201%20%281%29.jpg) |
| 41 | pulmosan nh hereda helix 120ml | 12,000 | 70,000 | 58,000 | 0.829 | 2/2 | 0.996 | 200 | VERIFIED | baratija | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/2195069/1783448149Pilmosan%20NH%201%20%281%29.jpg) |
| 42 | desengrasante mama clean 2litros y medio | 22,000 | 44,800 | 22,800 | 0.509 | 1/1 | 0.996 | 3,297 | VERIFIED | pasa | 9,852 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/347677/17018768731701876873UYqZYpwTgA0GBOdWvejmjeWNydHrDiiauGwq3Ct7.png) |
| 43 | bolso mujer estilo que te acompañ siempr | 15,000 | 59,900 | 44,900 | 0.750 | 3/3 | 0.996 | 299 | VERIFIED | pasa | 12,524 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/2240649/391ada32-64ab-4e69-a3ab-d466b1c0711a.jpeg) |
| 44 | concha vitafer bolsa | 1,500 | 15,000 | 13,500 | 0.900 | 1/1 | 0.996 | 10,000 | VERIFIED | baratija | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1992222/1783094070principal%202.jpeg) |
| 45 | bestia negra megaoferta max | 8,000 | 79,900 | 71,900 | 0.900 | 1/1 | 0.996 | 99,542 | VERIFIED | baratija | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/2100707/1772743902WhatsApp%20Image%202026-01-30%20at%202.16.08%20PM%20%281%29.jpeg) |
| 46 | kit de reconstrucción y crecimiento | 9,000 | 89,900 | 80,900 | 0.900 | 1/1 | 0.996 | 9,892 | VERIFIED | pasa | 7,289 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/2195519/1784728690WhatsApp%20Image%202026-07-14%20at%209.00.49%20AM-4.jpeg) |
| 47 | apolo andross 100ml rojo | 14,400 | 69,900 | 55,500 | 0.794 | 1/1 | 0.996 | 9,999 | VERIFIED | pasa | 12,160 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/2183677/1782221149WhatsApp%20Image%202026-06-23%20at%208.24.57%20AM.jpeg) |
| 48 | ashwagandha con proteina vegan | 25,000 | 89,900 | 64,900 | 0.722 | 3/3 | 0.996 | 8,990 | VERIFIED | pasa | 585 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1903966/1755723575ashawangha%20vegan%20-Photoroom.png) |
| 49 | honey bee pomada | 8,000 | 40,000 | 32,000 | 0.800 | 2/2 | 0.996 | 2,211 | VERIFIED | baratija | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/627722/175794495883549e5c-54b2-4043-ad4b-ef5e545e28c1.png) |
| 50 | weleda skin food 30ml upsell | 4,000 | 40,000 | 36,000 | 0.900 | 1/1 | 0.996 | 1,990 | VERIFIED | pasa | 7,293 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1906688/1756141329FOTOS.jpg) |

## 7. Top-50 después (`rank_v2`, solo entregables)

«banda·cubeta·señales»: los tres niveles del orden y, en letras, las señales presentes (Va VARIABLE con ≥ 2 variaciones, Ve proveedor verificado, Fo ≥ 3 fotos, St stock ≥ 100; «··» ausente).

| rank v2 | título | precio | sugerido | margen COP | margen acotado | margen % | prov./cuentas | P(S≤2) | stock | estado | banda·cubeta·señales | rank v1 | foto |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | 938g reloj pulso bestwin metalico hombre | 40,000 | — | — | — | — | 1/1 | 0.996 | 130 | VERIFIED | 5·5·4 VaVeFoSt·· | 36,077 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/776913/1770136135Screenshot_2022-02-21-14-43-37-938_com.android.chrome.jpg) |
| 2 | bolso mano libre multifuncional | 25,000 | — | — | — | — | 1/1 | 0.996 | 400 | VERIFIED | 5·5·4 VaVeFoSt·· | 34,568 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/2135468/17768843973d453371-2534-480d-bfd6-646080dd9b64.jpg) |
| 3 | 135099 base de maquillaje serum 10 | 15,970 | 49,900 | 33,930 | 33,930 | 0.680 | 1/1 | 0.996 | 127 | VERIFIED | 5·5·4 VaVe··StDe | 2,426 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1744080/1743799289WhatsApp%20Image%202025-04-04%20at%2012.10.53%20PM%20%281%29.jpeg) |
| 4 | set limpieza 3 cepillos clean + 1 toalla | 16,770 | — | — | — | — | 1/1 | 0.996 | 155 | VERIFIED | 5·5·4 VaVe··StDe | 35,916 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/901139/1717103419Captura.PNG) |
| 5 | faja para piernas hinchadas vitality | 9,500 | 12,000 | 2,500 | 2,500 | 0.208 | 1/1 | 0.996 | 1,728 | VERIFIED | 5·5·3 Va····StDe | 24,771 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1891878/1754320275WhatsApp%20Image%202025-08-04%20at%209.53.21%20AM.jpeg) |
| 6 | brahma urban | 55,000 | — | — | — | — | 1/1 | 0.996 | 6,975 | VERIFIED | 5·5·3 Va····StDe | 32,467 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/2074837/1770217264WhatsApp%20Image%202026-02-04%20at%209.45.12%20AM%20%281%29.jpeg) |
| 7 | parasol para auto universal anti calor | 12,900 | 25,000 | 12,100 | 12,100 | 0.484 | 1/1 | 0.996 | 440 | VERIFIED | 5·5·3 ··Ve··StDe | 10,488 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1941572/17591679451%20PARASOL%20PARA%20AUTO%20UNIVERSAL%20ANTI%20CALOR.gif) |
| 8 | rompecabeza antiestres | 8,500 | — | — | — | — | 1/1 | 0.996 | 143 | VERIFIED | 5·5·3 VaVe··St·· | 36,016 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/540154/1701532049dy93Z6FOYznOTPUs2DJWPJY2EQw2OcnfV4zLloLQ.jpeg) |
| 9 | collar flor tulipan colores + cajaregalo | 10,780 | 15,400 | 4,620 | 4,620 | 0.300 | 1/1 | 0.996 | 1,659 | VERIFIED | 5·5·3 VaVe··St·· | 10,628 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1897917/edd91a32-a55d-4b48-b5d2-b21e6cbcdf9b.jpg) |
| 10 | proyector de estrellas astronauta led | 26,500 | 60,000 | 33,500 | 33,500 | 0.558 | 1/1 | 0.996 | 261 | VERIFIED | 5·5·3 ··Ve··StDe | 6,170 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1306883/2e8083a4-eefa-4b07-aa35-376a1fcabb38.png) |
| 11 | vaso snack duo | 20,000 | — | — | — | — | 1/1 | 0.996 | 416 | VERIFIED | 5·5·3 VaVe··St·· | 34,527 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1871450/1784992449ca8f8c5c-ca2b-4dae-a63f-b862830a610a.png) |
| 12 | chaquetas cortavientos | 28,000 | 50,000 | 22,000 | 22,000 | 0.440 | 1/1 | 0.996 | 11,636 | VERIFIED | 5·5·3 Va····StDe | 11,786 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1381145/17296250061000093469.jpg) |
| 13 | tenis mujer plateado vfyn alpargata | 54,900 | 74,900 | 20,000 | 20,000 | 0.267 | 1/1 | 0.996 | 1,000 | VERIFIED | 5·5·3 Va··FoSt·· | 22,412 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1733910/1743043794dafiti%20-%20994.jpg) |
| 14 | camiseta infantil vestidora | 15,000 | 35,000 | 20,000 | 20,000 | 0.571 | 1/1 | 0.996 | 200 | VERIFIED | 5·5·3 Va··FoSt·· | 5,738 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/2099328/1772638809Gemini_Generated_Image_oanul6oanul6oanu.png) |
| 15 | producto nuevo kit de reloj master | 17,500 | 79,900 | 62,400 | 38,500 | 0.781 | 1/1 | 0.996 | 131 | VERIFIED | 5·5·3 ··VeFoSt·· | 806 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/683003/1709303863Sin%20t%C3%ADtulo-1.png) |
| 16 | shampoo bco color osc + rinse keratina 250 | 21,000 | 54,900 | 33,900 | 33,900 | 0.617 | 1/1 | 0.996 | 637 | VERIFIED | 5·5·3 VaVe··St·· | 3,886 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/359849/17622644351720557334SHAMPOO%20BCOOSCCOLOR.png) |
| 17 | porta cuchillos magnetico | 11,500 | — | — | — | — | 1/1 | 0.996 | 182 | VERIFIED | 5·5·3 VaVe··St·· | 35,800 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/448688/169773987412.jpeg) |
| 18 | camiseta nike dri-fit femenina | 20,900 | — | — | — | — | 1/1 | 0.996 | 13,795 | VERIFIED | 5·5·3 VaVe··St·· | 32,210 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/2039870/1768660503215-min.png) |
| 19 | cartuchera moshila universitaria estampa | 30,842 | 50,842 | 20,000 | 20,000 | 0.393 | 1/1 | 0.996 | 400 | VERIFIED | 5·5·3 Va··FoSt·· | 15,655 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1633791/1737384204CARTUCHERA-EST-REF-3882-Photoroom.png-Photoroom.png) |
| 20 | biblia letra 11 juda compacta | 50,000 | — | — | — | — | 1/1 | 0.996 | 2,995 | VERIFIED | 5·5·3 Va····StDe | 32,786 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/2221893/a30ebbac-d46f-487a-9836-b70f56da95c1.jpeg) |
| 21 | sleeping single mascotas m | 23,500 | 55,000 | 31,500 | 31,500 | 0.572 | 1/1 | 0.996 | 1,972 | VERIFIED | 5·5·3 Va··FoSt·· | 2,265 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1869989/1751988975SLEEPING%20SING_Mesa%20de%20trabajo%201%20copia.png) |
| 22 | boyol pap d-sport | 35,000 | — | — | — | — | 1/1 | 0.996 | 600 | VERIFIED | 5·5·3 VaVe··St·· | 33,992 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/2209420/1784750044WhatsApp%20Image%202026-07-22%20at%202.23.44%20PM.jpeg) |
| 23 | tapete de silicona para repostería 40x50 | 8,600 | 38,000 | 29,400 | 18,920 | 0.774 | 1/1 | 0.996 | 376 | VERIFIED | 5·5·3 VaVe··St·· | 826 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/9088/170310183517031018351065.jpg) |
| 24 | dexpar 500ml | 14,800 | 34,500 | 19,700 | 19,700 | 0.571 | 1/1 | 0.996 | 500 | VERIFIED | 5·5·3 ··VeFoSt·· | 5,631 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1708965/1759506643DEXPAR%20500ML.png) |
| 25 | producto exclusivo sandalias tany | 30,000 | 89,900 | 59,900 | 59,900 | 0.666 | 1/1 | 0.996 | 105 | VERIFIED | 5·5·3 VaVe··St·· | 2,871 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/455572/1716392996promo.PNG) |
| 26 | fort plus 1000ml | 23,500 | 50,250 | 26,750 | 26,750 | 0.532 | 1/1 | 0.996 | 300 | VERIFIED | 5·5·3 ··VeFoSt·· | 7,118 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1951906/1770914310FORT%20PLUS%20LITRO%20%28PROSTEX%29.png) |
| 27 | gorra de mujer travel hair | 9,900 | 77,700 | 67,800 | 21,780 | 0.873 | 1/1 | 0.996 | 57 | VERIFIED | 5·5·3 VaVeFo···· | 166 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/973647/1748105102giphy-downsized-large_2965162d-fc9b-42a9-8417-680f3b131036.webp) |
| 28 | s833 reloj special one crono envejecido | 85,000 | — | — | — | — | 1/1 | 0.996 | 240 | VERIFIED | 5·5·3 VaVe··St·· | 35,193 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/777069/17132021311712850535NB.jpg) |
| 29 | eliminador olor baño peti poop-unidad | 15,000 | 39,900 | 24,900 | 24,900 | 0.624 | 1/1 | 0.996 | 247 | VERIFIED | 5·5·3 VaVe··St·· | 3,802 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/494596/1699659138D_NQ_NP_923936-MCO54434521583_032023-O.jpg) |
| 30 | afeitadora eléctrica portátil mini-shave | 10,000 | 20,000 | 10,000 | 10,000 | 0.500 | 1/1 | 0.996 | 115 | VERIFIED | 5·5·3 VaVe··St·· | 9,576 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1478125/1731596235IMG_0090.jpeg) |
| 31 | reloj scottie 2050 sumergible silicona | 32,800 | 102,000 | 69,200 | 69,200 | 0.678 | 1/1 | 0.996 | 165 | VERIFIED | 5·5·3 VaVe··St·· | 2,432 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1828149/17478605952050_6.jpeg) |
| 32 | set x3 de cepillos cleanhome | 11,502 | 59,900 | 48,398 | 25,304 | 0.808 | 1/1 | 0.996 | 149 | VERIFIED | 5·5·3 ··Ve··StDe | 514 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/535357/1708137603setx3%20cepillo1.png) |
| 33 | camiseta tipo polo varons essentials | 26,000 | 40,000 | 14,000 | 14,000 | 0.350 | 1/1 | 0.996 | 189 | VERIFIED | 5·5·3 VaVe··St·· | 17,991 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1583835/1753795974CARRUSEL-VARONS-essenntials--ENERO_01.png) |
| 34 | alpha bites gomas 60 uni | 25,000 | 25,000 | 0 | 0 | 0 | 1/1 | 0.996 | 578 | VERIFIED | 5·5·3 ··Ve··StDe | 34,056 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/2098795/177256672620667%20%281%29.png) |
| 35 | 796 poedagar doble calendario metal dama | 45,000 | — | — | — | — | 1/1 | 0.996 | 143 | VERIFIED | 5·5·3 VaVe··St·· | 36,024 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/2277644/ac29d8c6-d0ce-4e4f-96d6-fd0a7b4cf66a.png) |
| 36 | aceite erótico sex oral comestible | 10,000 | 20,000 | 10,000 | 10,000 | 0.500 | 1/1 | 0.996 | 790 | VERIFIED | 5·5·3 VaVe··St·· | 8,522 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1223818/1726842222WhatsApp%20Image%202024-09-21%20at%203.20.24%20AM.jpeg) |
| 37 | reloj jakcom zodiacal led unisex | 25,000 | — | — | — | — | 1/1 | 0.996 | 2,148 | VERIFIED | 5·5·3 VaVe··St·· | 29,274 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/626623/1706723332JKM03-ACUARIO.jpg) |
| 38 | despigmentante muqi + obsequio | 14,000 | 13,000 | 0 | 0 | 0 | 1/1 | 0.996 | 906 | VERIFIED | 5·5·3 ··Ve··StDe | 33,704 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/357473/1771436502DESPIGMENTANTE%20PRODUCTO.jpg) |
| 39 | amarres plásticos 35 cm tensión 50lb | 8,274 | 9,680 | 1,406 | 1,406 | 0.145 | 1/1 | 0.996 | 200 | VERIFIED | 5·5·3 VaVe··St·· | 28,091 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/398231/170187106817018710689.jpeg) |
| 40 | camiseta oversize michael jacksontm re | 39,900 | — | — | — | — | 1/1 | 0.996 | 535 | VERIFIED | 5·5·3 Va····StDe | 34,096 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/2132277/177649042616_0b4f1a95-e449-493e-9afe-dccdbef0250e.jpg) |
| 41 | tapete antideslizante | 11,000 | 22,000 | 11,000 | 11,000 | 0.500 | 1/1 | 0.996 | 126 | VERIFIED | 5·5·3 VaVe··St·· | 9,513 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1453186/1783115827ChatGPT%20Image%203%20jul%202026,%2004_21_03%20p.m..png) |
| 42 | sachet 7 dias capsulas ke-ma | 13,500 | 13,500 | 0 | 0 | 0 | 1/1 | 0.996 | 270 | VERIFIED | 5·5·3 ··VeFoSt·· | 35,072 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1084719/17238164924.jpg) |
| 43 | papel seda x100 hojas superficie suave | 27,900 | — | — | — | — | 1/1 | 0.996 | 300 | VERIFIED | 5·5·3 Va··FoSt·· | 34,861 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/2049217/17692023195.png) |
| 44 | conjunto alemania 2026 | 45,000 | 75,000 | 30,000 | 30,000 | 0.400 | 1/1 | 0.996 | 210 | VERIFIED | 5·5·3 Va··FoSt·· | 15,453 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/2100927/1772757172conjunto-nino-alemania-segunda-equipacion-2026.jpg) |
| 45 | audifonod bluetooth ultrapods pro | 20,000 | — | — | — | — | 1/1 | 0.996 | 1,066 | VERIFIED | 5·5·3 VaVe··St·· | 33,368 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/2125196/1775669643ultrapods4.jpeg) |
| 46 | reloj pulsera plateado | 23,000 | — | — | — | — | 1/1 | 0.996 | 357 | VERIFIED | 5·5·3 VaVe··St·· | 34,722 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/570895/1703100156WhatsApp%20Image%202023-12-18%20at%204.08.14%20PM.jpeg) |
| 47 | leggings unicolor | 19,000 | 39,000 | 20,000 | 20,000 | 0.513 | 1/1 | 0.996 | 117 | VERIFIED | 5·5·3 VaVe··St·· | 8,348 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/85876/17018825541701882554xLqVYFDUyofo0rx8u8eWrAdESUpeiPSFxdZs7oz3.jpg) |
| 48 | body tricolor brasilero | 23,000 | — | — | — | — | 1/1 | 0.996 | 29,964 | VERIFIED | 5·5·3 VaVe··St·· | 32,270 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/2142353/1777588018WhatsApp%20Image%202026-04-30%20at%205.13.47%20PM.jpeg) |
| 49 | cuadro didactico arte con pixeles | 18,000 | 27,000 | 9,000 | 9,000 | 0.318 | 2/2 | 0.996 | 2,779 | VERIFIED | 5·5·3 VaVe··St·· | 13,181 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/2002883/1763821325image%20-%202025-11-22T092148.874.png) |
| 50 | l219 reloj success way envejecido grabad | 55,000 | — | — | — | — | 1/1 | 0.996 | 360 | VERIFIED | 5·5·3 VaVe··St·· | 34,708 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/777672/17132094531712859336P.jpg) |

## 8. Columnas persistidas

El build tiene las columnas de ranking escritas en 142,465 filas de `winners_v2` (`ranking-v4f` en 142,465 filas); entregables persistidos: **38,047**; recalculados aquí con `ranking-v4f`: **38,046**. Frente al cálculo de este informe (listados de este momento): `is_deliverable` difiere en 3 candidatos; `rank_v2` difiere en 34,811 de 38,045 entregables en ambos (máx. |Δ| = 4,814; un cambio arriba desplaza a todos los de abajo); el top-100 persistido y el recalculado comparten 100 de 100. El loader y los hashes cambian `products` / `image_hashes` mientras tanto (H-265).

_Tiempo: 534.3 s._
