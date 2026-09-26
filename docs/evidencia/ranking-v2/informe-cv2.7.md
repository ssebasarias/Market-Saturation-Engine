# ranking-v2m sobre `cv2.7`: compuerta de valor y orden

- Generado: 2026-09-26 06:49 (hora local) por `scripts/ranking_report.py` (rama `fix/ingenieria-2`, commit `2f12e96`; BD `mse_dev` en localhost:5434).
- Comando: `py scripts/ranking_report.py --build cv2.7 --top 50 --out <este archivo>`.
- **Ranking usado: `ranking-v2m` (winners_v2.ranking_version).** Registrado en `winners_v2.ranking_version`: `ranking-v2m` en 116,310 filas.
- Solo lectura: la compuerta y el orden se calculan en memoria con `RANKINGS['ranking-v2m']` de `saturation_engine/services/winners_v2/ranking.py`. Precios, stock, fotos y proveedores son los de los listados **de hoy** en `products` (el loader los actualiza), no los del momento del build.
- Candidatos del build (`is_candidate`, orden v1 `rank`): **49,802**.

## 1. Referencia del catálogo

Listados activos `PRODUCT` con precio de venta y sugerido ≥ 1,000 COP: 168,711. Cociente sugerido / venta (lo que el proveedor sugiere cobrar sobre lo que cobra al dropshipper):

| percentil | p5 | p10 | p25 | p50 | p75 | p90 | p95 | p99 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| sugerido / venta | 1 | 1.071 | 1.250 | 1.556 | 2 | 2.609 | 3.196 | 5.027 |

- **p25 = 1.250** → margen relativo 0.200: el umbral `margin_rel_min = 0.20` excluye el cuartil inferior del catálogo.
- **p95 = 3.196** → `markup_cap = 3.2`: el sugerido se cree hasta 3.2 × el precio del proveedor para el margen acotado.

Proveedores: 7,551; `user_verified` = sí en 242. Planes más frecuentes:

| plan | proveedores |
|---|---:|
| SUPPLIER PREMIUM | 7,364 |
| Plan1000 | 98 |
| SUPPLIER AUTO FILL | 14 |
| Plan3000 | 9 |
| GGP PREMIUM | 8 |
| Plan2000 | 7 |

Productos sin `hygiene_version` (su `listing_kind` nunca se clasificó): 303 de 181,605.

## 2. Distribución de los candidatos de `cv2.7`

Tres grupos: los **50 primeros** por el `rank` v1, **todos** los candidatos y el **grupo de valor** (precio de venta ≥ 30,000 COP y margen relativo ≥ 0.40). Porcentajes sobre cada grupo. Precios: mediana de los listados vendibles del clúster; margen relativo = `margin_est` (mediana de (sugerido − venta) / sugerido, precios < 1,000 y márgenes > 0.90 descartados); stock = `warehouse_product[].stock` + `variations[].stock`; fotos = filas de `product_images` (1 si solo hay la URL principal).

| variable | top-50 v1 | todos | grupo de valor | entregables ranking-v2m |
|---|---:|---:|---:|---:|
| n | 50 | 49,802 | 8,467 | 22,710 |
| listado representativo `PRODUCT` | 100.0 % (50) | 100.0 % (49,802) | 100.0 % (8,467) | 100.0 % (22,710) |
| precio de venta (proveedor) p10 / p20 / p50 / p90 | 2,500 / 2,660 / 8,000 / 26,390 | 9,900 / 15,000 / 35,000 / 130,000 | 31,775 / 35,000 / 50,000 / 94,000 | 20,000 / 24,900 / 40,750 / 120,000 |
| precio sugerido p50 | 69,900 | 60,000 | 100,000 | 75,000 |
| sugerido / venta p50 | 9.167 | 1.556 | 1.902 | 1.672 |
| sugerido / venta > 3.2 (p95 del catálogo) | 100.0 % (50) | 5.5 % (2,736) | 1.7 % (148) | 3.2 % (728) |
| margen relativo p50 | 0.891 | 0.355 | 0.474 | 0.401 |
| margen relativo < 0.20 | 0.0 % (0) | 22.2 % (11,040) | 0.0 % (0) | 0.0 % (0) |
| sin precio sugerido plausible | 0.0 % (0) | 9.5 % (4,745) | 0.0 % (0) | 0.0 % (0) |
| margen absoluto p50 (COP) | 56,600 | 20,000 | 53,000 | 30,900 |
| margen acotado p50 / p95 (COP, sugerido ≤ 3.2 × venta) | 17,600 / 65,780 | 20,000 / 80,000 | 53,000 / 109,000 | 30,900 / 97,900 |
| stock total p50 | 1,354 | 132 | 199 | 108 |
| stock total = 0 | 0.0 % (0) | 0.0 % (4) | 0.0 % (0) | 0.0 % (0) |
| stock total ≥ 100 | 98.0 % (49) | 69.5 % (34,624) | 75.2 % (6,366) | 69.9 % (15,882) |
| VARIABLE | 28.0 % (14) | 21.9 % (10,899) | 22.1 % (1,870) | 19.4 % (4,400) |
| VARIABLE con ≥ 2 variaciones | 28.0 % (14) | 20.8 % (10,355) | 21.1 % (1,790) | 18.4 % (4,179) |
| COMBO | 0.0 % (0) | 0.0 % (1) | 0.0 % (0) | 0.0 % (0) |
| proveedor «SUPPLIER PREMIUM» | 98.0 % (49) | 98.5 % (49,054) | 97.3 % (8,235) | 98.1 % (22,283) |
| proveedor `user_verified` | 6.0 % (3) | 13.7 % (6,803) | 10.3 % (871) | 12.2 % (2,766) |
| fotos p50 | 1 | 1 | 1 | 1 |
| ≥ 3 fotos | 4.0 % (2) | 6.0 % (2,990) | 5.8 % (491) | 6.6 % (1,490) |
| foto comprobada (hash OK hoy, o embedding sin descargas fallidas) | 100.0 % (50) | 94.1 % (46,869) | 94.4 % (7,997) | 97.1 % (22,051) |
| sin foto o foto rota | 0.0 % (0) | 2.5 % (1,251) | 1.2 % (101) | 0.0 % (0) |
| palabras informativas del título p50 | 3 | 3 | 3 | 4 |
| título ≤ 1 palabra informativa | 8.0 % (4) | 7.6 % (3,781) | 15.7 % (1,328) | 0.0 % (0) |
| título ≤ 2 palabras informativas | 30.0 % (15) | 26.2 % (13,049) | 34.3 % (2,900) | 19.1 % (4,345) |
| longitud del título p50 (caracteres) | 25 | 29 | 26 | 30 |
| con concepto (`product_concepts`) | 6.0 % (3) | 8.3 % (4,144) | 9.4 % (799) | 8.9 % (2,013) |
| concepto «no vendible» | 0.0 % (0) | 0.1 % (68) | 0.2 % (21) | 0.1 % (31) |
| 1 listado vendible | 64.0 % (32) | 93.6 % (46,630) | 92.1 % (7,794) | 94.7 % (21,500) |
| 1 proveedor (`n_suppliers` del build) | 100.0 % (50) | 100.0 % (49,802) | 100.0 % (8,467) | 100.0 % (22,710) |
| más cuentas que identidades (sg-v1) | 14.0 % (7) | 0.8 % (375) | 1.2 % (103) | 1.2 % (275) |
| P(S ≤ 2) p50 | 0.978 | 0.978 | 0.978 | 0.978 |
| VERIFIED | 100.0 % (50) | 55.2 % (27,505) | 56.7 % (4,803) | 55.4 % (12,589) |
| product_id p50 (antigüedad) | 1,895,584 | 1,889,086 | 1,749,598 | 1,861,848 |

## 3. Qué tienen en común los primeros de v1

- **Sugerido inflado:** mediana sugerido / venta = 9.17 en el top-50 frente a 1.56 en todos los candidatos; 50 de 50 están por encima del p95 del catálogo (3.20) y 40 por encima del p99 (5.03). El `winner_score` v1 suma 0.02 · margen relativo; con `P(S ≤ 2)` en su techo (0.9995) para miles de candidatos, ese término decide el orden, y el margen relativo más alto lo tienen los artículos baratos con un sugerido de 6–10 × (H-260).
- **Baratos:** precio de venta p50 = 8,000 COP (todos: 35,000; grupo de valor: 50,000).
- **Listados únicos:** 32 de 50 con un solo listado vendible y 50 con un solo proveedor (H-214).
- **Pasan la compuerta:** 12 de 50.
- **Frente al grupo de valor** (8,467): margen acotado p50 17,600 COP frente a 53,000; sugerido / venta p50 9.17 frente a 1.90. En señales de listado el top-50 no es peor: VARIABLE 28.0 % (14) frente a 22.1 % (1,870), ≥ 3 fotos 4.0 % (2) frente a 5.8 % (491), VERIFIED 100.0 % (50) frente a 56.7 % (4,803). Lo que los separa es el valor por venta (precio y margen real), no la calidad del listado.

## 4. Compuerta de valor

Umbrales (`ranking-v2m`): `{"listing_kinds": ["PRODUCT"], "sale_price_min_cop": 17000.0, "margin_rel_min": 0.2, "require_stock": true, "generic_title_max_tokens": 1, "require_photo": true, "exclude_placeholder_photo": true}`.

| regla | excluye (con otras) | excluye solo ella |
|---|---:|---:|
| `listing_kind` (listado que no es PRODUCT) | 0 | 0 |
| `precio_bajo` (precio del proveedor bajo) | 11,388 | 8,004 |
| `margen_bajo` (margen relativo bajo) | 11,040 | 7,698 |
| `margen_desconocido` (sin precio sugerido plausible) | 4,745 | 3,560 |
| `sin_stock` (sin stock en ningún listado) | 4 | 0 |
| `titulo_generico` (título genérico) | 3,781 | 2,059 |
| `sin_foto` (sin foto válida) | 1,802 | 653 |

**Entregables: 22,710 de 49,802 candidatos (45.6 %).**

### 4.1 Sensibilidad de los umbrales

Cada fila cambia **un** umbral y deja los demás en su valor de `ranking-v2m`; «excluidos por la regla» cuenta los candidatos que esa regla excluye (con cualquier otra), «entregables» el total que pasa la compuerta.

| umbral | excluidos por la regla | solo por la regla | entregables |
|---|---:|---:|---:|
| `sale_price_min_cop` = 10000 | 5,142 | 3,393 | 27,321 |
| `sale_price_min_cop` = 15000 | 9,133 | 6,253 | 24,461 |
| `sale_price_min_cop` = 17000 ← ranking-v2m | 11,388 | 8,004 | 22,710 |
| `sale_price_min_cop` = 20000 | 14,110 | 9,953 | 20,761 |
| `sale_price_min_cop` = 30000 | 21,416 | 14,889 | 15,825 |
| `margin_rel_min` = 0.1 | 6,606 | 4,294 | 26,114 |
| `margin_rel_min` = 0.15 | 8,750 | 5,969 | 24,439 |
| `margin_rel_min` = 0.2 ← ranking-v2m | 11,040 | 7,698 | 22,710 |
| `margin_rel_min` = 0.3 | 17,603 | 13,122 | 17,286 |
| `margin_rel_min` = 0.4 | 25,049 | 18,412 | 11,996 |
| `generic_title_max_tokens` = 0 | 412 | 68 | 24,701 |
| `generic_title_max_tokens` = 1 ← ranking-v2m | 3,781 | 2,059 | 22,710 |
| `generic_title_max_tokens` = 2 | 13,049 | 6,404 | 18,365 |
| `generic_title_max_tokens` = 3 | 26,375 | 12,787 | 11,982 |

### 4.2 Títulos que excluiría la regla de título (muestra con semilla)

Candidatos que **solo** la regla de título excluiría con `generic_title_max_tokens = 2` (la propuesta del encargo), por número de palabras informativas; muestra aleatoria con semilla 20260925. Sirve para leer a mano (D-232) si «2 palabras» significa «genérico».

- **0 palabras** (68 candidatos): «x2»; «r266»; «e162»; «pack 4»; «p + cb»; «ts-f1634»; «mg»; «500 ml»; «pack 130»; «a1072»; «202423»; «9 am»; «500 ml»; «p9404»; «d-900»; «t7047»; «t803»; «c d a»; «y2460»; «k201»; «promo 06»; «gf»; «a621»; «j403»; «t3157»; «sin»; «gz-60»; «hs-2065»; «p5029»; «ac dc 3»

- **1 palabras** (1,991 candidatos): «estetoscopio»; «asta 1»; «colagenk10»; «felinos 02»; «navidad 140»; «mambe»; «navidad 29»; «rostro 31»; «briana»; «producto dama»; «exodia»; «billetera»; «zafiro»; «gear 5 2»; «tokicha»; «stickers»; «navidad 126»; «derman»; «arte 648»; «virgen 30»; «africanas 01»; «resurexion x3»; «religioso w 133»; «pañalera 2190»; «lenceria»; «navidad 07»; «perro 10»; «personaje 21»; «rostro 13»; «aves 07»

- **2 palabras** (4,345 candidatos): «cupula gixxer 150 fi 250»; «deportivo bossi 04»; «set susan»; «pesebre de 15 cm en poliresina»; «alcancia sanrio»; «handsaver acerbis»; «waer 08207 + t99 dig-b»; «bata luxury»; «maleta parlante»; «corneta 3 chorros x12»; «gorra 87 swoosh»; «basurero colgante»; «nike invencible»; «ki maax shot»; «aleron dominar 400»; «jabón de arroz super premium pack x 3»; «sarten antiadherente 4 en 1»; «accesorios para polichadora»; «vestido ancho»; «airpods max»; «nike low m m»; «malentin infantil 3d»; «intercomunicador ky pro»; «humidificador de luna»; «reloj smartwacht»; «acondicionador cayena»; «vagina sarah»; «dog is human»; «perfumeria de catalogo»; «cartera montblanc 1.1»

## 5. Orden `winner_score_v2`

`winner_score_v2 = banda + cubeta_margen / 10 + señales / 100 + fracción_margen / 10⁴` (lexicográfico, `docs/winners-v2.md` §12). Banda 5…1 = lfdr ≤ 0.01, 0.02, 0.05, 0.10, 0.20; cubeta 0…5 = margen acotado ≥ 5k, 10k, 20k, 40k, 80k COP; señales 0…4 = VARIABLE con ≥ 2 variaciones (Va), proveedor verificado (Ve), ≥ 3 fotos (Fo), stock ≥ 100 (St). Empates: P(S ≤ 2), luego el `product_id` más antiguo.

| banda | entregables |
|---|---:|
| 3 | 14,746 |
| 2 | 4,093 |
| 1 | 3,871 |

| cubeta de margen | entregables |
|---|---:|
| 5 | 1,861 |
| 4 | 6,758 |
| 3 | 9,575 |
| 2 | 3,446 |
| 1 | 1,057 |
| 0 | 13 |

| señales | entregables |
|---|---:|
| 4 | 37 |
| 3 | 547 |
| 2 | 4,963 |
| 1 | 12,602 |
| 0 | 4,561 |

| señal | entregables con la señal |
|---|---:|
| variable | 4,179 |
| verified_supplier | 2,766 |
| photos | 1,490 |
| stock | 15,882 |

Empates de puntaje resueltos por el desempate: 18,508 de 22,710.

Coinciden 0 clústeres entre el top-50 v1 y el top-50 v2.

## 6. Top-50 antes (orden v1 `rank`)

«prov./cuentas» = identidades `sg-v1` / cuentas entre los listados vendibles de hoy; «compuerta» = reglas que lo excluyen (o «pasa»).

| rank v1 | título | precio | sugerido | margen COP | margen % | prov./cuentas | P(S≤2) | stock | estado | compuerta | rank v2 | foto |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | prueba 4 duplicación | 5,000 | 50,000 | 45,000 | 0.900 | 1/1 | 0.978 | 300 | VERIFIED | precio_bajo | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/704190/1710249441Dise%C3%B1o%20sin%20t%C3%ADtulo.png) |
| 2 | balinera koy koy dtj | 4,800 | 30,000 | 25,200 | 0.840 | 1/1 | 0.978 | 1,400 | VERIFIED | precio_bajo | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/2036409/1768419383KOYO%2001.png) |
| 3 | caiman mini | 1,000 | 5,500 | 4,500 | 0.818 | 1/1 | 0.978 | 3,297 | VERIFIED | precio_bajo | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1469963/1731509694B4862-3$1.jpg) |
| 4 | pines de uñas | 2,500 | 25,000 | 22,500 | 0.900 | 1/1 | 0.978 | 317 | VERIFIED | precio_bajo | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/953973/1720472751WhatsApp%20Image%202024-07-08%20at%204.05.32%20PM.jpeg) |
| 5 | balinera pfi 6004 pfi dtj [número] | 5,500 | 30,000 | 24,500 | 0.817 | 1/1 | 0.978 | 1,500 | VERIFIED | precio_bajo | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1635693/1737482746Rodamiento%2002.png) |
| 6 | audifonos manoslibres speed song sg 151 | 3,000 | 25,000 | 22,000 | 0.883 | 1/2 | 0.978 | 556 | VERIFIED | precio_bajo | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1903648/1755793385Audifonos%20Alambricos%20Sg-151%20colores.webp) |
| 7 | x6 unidad lubricante sexual caliente 5g | 13,500 | 49,900 | 35,150 | 0.733 | 1/1 | 0.978 | 39,998 | VERIFIED | precio_bajo | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1825377/1747670707image-tool-lambda.webp) |
| 8 | ashwagandha con proteina creatina | 25,000 | 89,900 | 64,900 | 0.722 | 1/4 | 0.978 | 11,987 | VERIFIED | pasa | 3,104 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1904028/1755725943ashawangha%20creatina-Photoroom.png) |
| 9 | uro gomitas envase de 60 y obsequio | 20,000 | 84,950 | 64,950 | 0.708 | 1/4 | 0.978 | 8,032 | VERIFIED | pasa | 4,079 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1900055/1764013807URO%20BLACK%20FRIDAY%202.png) |
| 10 | oro liquido capilar 60ml | 12,200 | 69,900 | 57,700 | 0.825 | 1/1 | 0.978 | 10,000 | VERIFIED | precio_bajo | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/2150946/17788735791778772873WhatsApp%20Image%202026-05-14%20at%2009.32.55-dropicup.png) |
| 11 | pulmosan nh hereda helix 120ml | 12,000 | 70,000 | 58,000 | 0.829 | 1/2 | 0.978 | 200 | VERIFIED | precio_bajo | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/2195069/1783448149Pilmosan%20NH%201%20%281%29.jpg) |
| 12 | concha vitafer bolsa | 1,500 | 15,000 | 13,500 | 0.900 | 1/1 | 0.978 | 10,000 | VERIFIED | precio_bajo | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1992222/1783094070principal%202.jpeg) |
| 13 | bestia negra megaoferta max | 8,000 | 79,900 | 71,900 | 0.900 | 1/1 | 0.978 | 99,542 | VERIFIED | precio_bajo | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/2100707/1772743902WhatsApp%20Image%202026-01-30%20at%202.16.08%20PM%20%281%29.jpeg) |
| 14 | apolo andross 100ml rojo | 14,400 | 69,900 | 55,500 | 0.794 | 1/1 | 0.978 | 9,999 | VERIFIED | precio_bajo | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/2183677/1782221149WhatsApp%20Image%202026-06-23%20at%208.24.57%20AM.jpeg) |
| 15 | ashwagandha con proteina vegan | 25,000 | 89,900 | 64,900 | 0.722 | 1/3 | 0.978 | 8,990 | VERIFIED | pasa | 3,103 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1903966/1755723575ashawangha%20vegan%20-Photoroom.png) |
| 16 | nad resveratrol con proteina creatina | 25,000 | 89,900 | 64,900 | 0.722 | 1/3 | 0.978 | 8,977 | VERIFIED | pasa | 3,102 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1903936/1755722232NAD%20CREATINA-Photoroom.png) |
| 17 | shilajit de ashwaganda y proteinavegan | 25,000 | 89,900 | 64,900 | 0.722 | 1/2 | 0.978 | 8,950 | VERIFIED | pasa | 3,105 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1904638/175588376718234.jpg) |
| 18 | lubricante titan gel | 6,000 | 55,000 | 49,000 | 0.891 | 1/1 | 0.978 | 10,000 | VERIFIED | precio_bajo | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/2231160/e1499b8d-b37c-498d-a774-f14881e726be.png) |
| 19 | retardante multi orgams crema | 6,000 | 55,000 | 49,000 | 0.891 | 1/1 | 0.978 | 10,000 | VERIFIED | precio_bajo | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/2234061/4eb112f8-2bd5-4d80-8885-db0abcc885ce.png) |
| 20 | pin de uñas | 2,500 | 25,000 | 22,500 | 0.900 | 1/1 | 0.978 | 1,716 | VERIFIED | precio_bajo | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/950210/1720455350WhatsApp%20Image%202024-07-08%20at%2011.14.36%20AM.jpeg) |
| 21 | caja segura color home | 4,000 | 40,000 | 36,000 | 0.900 | 1/1 | 0.978 | 1,482 | VERIFIED | precio_bajo | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1108829/1724427989Dise%C3%B1o%20sin%20t%C3%ADtulo%20%2818%29.png) |
| 22 | pin de uñas | 2,500 | 25,000 | 22,500 | 0.900 | 1/1 | 0.978 | 1,308 | VERIFIED | precio_bajo | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/950286/1720455678WhatsApp%20Image%202024-07-08%20at%2011.20.50%20AM.jpeg) |
| 23 | tonico de acido glicolico al 7% skin gol | 16,250 | 77,000 | 60,750 | 0.790 | 1/1 | 0.978 | 5,492 | VERIFIED | precio_bajo | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/2128929/1776167536img_686c50ca84f422.65947643.webp) |
| 24 | 001 legins bota campana | 26,000 | 249,500 | 223,500 | 0.896 | 1/1 | 0.978 | 1,159 | VERIFIED | pasa | 1,618 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1891114/175433082501%20CAMPANA.jpg) |
| 25 | mini bag bandolera la cartera | 10,000 | 99,900 | 89,900 | 0.900 | 1/1 | 0.978 | 500 | VERIFIED | precio_bajo | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/2077133/1770390782Captura%20de%20pantalla%202026-02-06%20101119.png) |
| 26 | blanco pedreria cascada 7.5 | 20,000 | 169,900 | 149,900 | 0.882 | 1/1 | 0.978 | 79,576 | VERIFIED | pasa | 2,033 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1931235/1758253374WhatsApp%20Image%202025-09-18%20at%2010.41.49%20PM.jpeg) |
| 27 | revitaluxe | 8,991 | 89,900 | 80,909 | 0.900 | 1/1 | 0.978 | 367 | VERIFIED | precio_bajo, titulo_generico | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/751308/1712425401IMG%205%20DESPIGMENTANTE.png) |
| 28 | gorra westcol 420 edición 2 | 7,000 | 70,000 | 63,000 | 0.900 | 1/1 | 0.978 | 307 | VERIFIED | precio_bajo | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1836058/1748641025IMG_4657.jpeg) |
| 29 | cuchara para helado 20228 | 2,700 | 25,000 | 22,300 | 0.892 | 1/1 | 0.978 | 1,122 | VERIFIED | precio_bajo | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/772246/1712954253main-image-1.jpeg) |
| 30 | medias terapia magnética | 6,000 | 49,900 | 43,900 | 0.880 | 1/1 | 0.978 | 10,566 | VERIFIED | precio_bajo | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/136588/aaf77692-ad1e-4ba9-ae11-7c5405acff83.png) |
| 31 | repolarizador | 6,000 | 59,900 | 53,900 | 0.900 | 1/1 | 0.978 | 240 | VERIFIED | precio_bajo, titulo_generico | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1246116/1727285926REPO.PNG) |
| 32 | pines de uñas | 2,500 | 25,000 | 22,500 | 0.900 | 1/1 | 0.978 | 149 | VERIFIED | precio_bajo | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/953997/1720473112WhatsApp%20Image%202024-07-08%20at%204.10.38%20PM.jpeg) |
| 33 | melina emper | 29,900 | 290,000 | 260,100 | 0.897 | 1/1 | 0.978 | 261 | VERIFIED | pasa | 1,466 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/2187873/1782534206magnific__sigue-las-instrucciones-del-escena-5-producto-pack__74862.png) |
| 34 | kings queens ethos amaran parfums | 29,900 | 290,000 | 260,100 | 0.897 | 1/1 | 0.978 | 253 | VERIFIED | pasa | 1,462 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/2187849/1782532067magnific__sigue-las-instrucciones-del-escena-5-producto-reco__74727.png) |
| 35 | lubricante anal eze crema | 6,000 | 30,000 | 24,000 | 0.775 | 1/1 | 0.978 | 20,000 | VERIFIED | precio_bajo | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/2234073/3db7c4c8-c0ca-493d-9c4e-3cee8656d88e.png) |
| 36 | masajeador piernas alioviomax | 3,000 | 30,000 | 27,000 | 0.900 | 1/1 | 0.978 | 115 | VERIFIED | precio_bajo | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/2079404/1770674471masajedor110925_4_1.jpg) |
| 37 | banda para el cabello | 1,000 | 4,600 | 3,600 | 0.783 | 1/1 | 0.978 | 2,195 | VERIFIED | precio_bajo | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1466127/1731440789B4669-LX$1.jpg) |
| 38 | micado intense pour femme amaran | 29,900 | 290,000 | 260,100 | 0.897 | 1/1 | 0.978 | 199 | VERIFIED | pasa | 1,463 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/2187853/1782532547magnific__sigue-las-instrucciones-del-escena-3-portada-catlo__74765.png) |
| 39 | chifon madame emper | 29,900 | 290,000 | 260,100 | 0.897 | 1/1 | 0.978 | 199 | VERIFIED | pasa | 1,464 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/2187861/1782533167magnific__sigue-las-instrucciones-del-escena-3-portada-catlo__74815.png) |
| 40 | chifon pour femme emper | 29,900 | 290,000 | 260,100 | 0.897 | 1/1 | 0.978 | 199 | VERIFIED | pasa | 1,465 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/2187863/1782533234magnific__sigue-las-instrucciones-del-escena-3-portada-princ__74820.png) |
| 41 | pines de uñas | 2,500 | 25,000 | 22,500 | 0.900 | 1/1 | 0.978 | 110 | VERIFIED | precio_bajo | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/954008/1720473292WhatsApp%20Image%202024-07-08%20at%204.14.29%20PM.jpeg) |
| 42 | tattoo tatuaje para cejas 3d | 6,000 | 49,999 | 43,999 | 0.880 | 1/1 | 0.978 | 4,234 | VERIFIED | precio_bajo | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/778145/17132148591700169514-alg.webp) |
| 43 | super removedor de uñas | 1,000 | 10,000 | 9,000 | 0.900 | 1/1 | 0.978 | 100 | VERIFIED | precio_bajo | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/2036247/1768409406image%20%282%29.png) |
| 44 | m leggins m | 10,000 | 80,000 | 70,000 | 0.875 | 1/1 | 0.978 | 1,000,045 | VERIFIED | precio_bajo, titulo_generico | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/467993/1699819501oso-grizzly-sobre-fondo-blanco_1308-38222.avif) |
| 45 | esfero encauchetado dinosaurio | 2,500 | 23,000 | 20,500 | 0.891 | 1/1 | 0.978 | 450 | VERIFIED | precio_bajo | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1675228/1739827742lapicerococodriloTINTAGEL_2.webp) |
| 46 | compra mayorista labiales vitamina e | 10,000 | 100,000 | 90,000 | 0.900 | 1/1 | 0.978 | 83 | VERIFIED | precio_bajo | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/792335/1729704563IMG_5579.jpeg) |
| 47 | elixir + caja especial + parche | 10,850 | 93,000 | 82,150 | 0.883 | 1/1 | 0.978 | 1,530 | VERIFIED | precio_bajo | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1401788/1729954301Imagen%20de%20WhatsApp%202024-09-25%20a%20las%2008.39.26_57c7629b.jpg) |
| 48 | mantequilla alisadora keraloe organica | 8,000 | 69,900 | 61,900 | 0.886 | 1/1 | 0.978 | 987 | VERIFIED | precio_bajo | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1033553/1722480848KERALOE%201.jpg) |
| 49 | lipo mounj suplemento para adelgazar | 15,000 | 129,000 | 114,000 | 0.884 | 1/1 | 0.978 | 1,228 | VERIFIED | precio_bajo | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/2019133/17695292562.png) |
| 50 | vistaplus | 15,000 | 129,000 | 114,000 | 0.884 | 1/1 | 0.978 | 1,070 | VERIFIED | precio_bajo, titulo_generico | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/2054581/1769523370VS-PLS%20-%201%20FRASCO.png) |

## 7. Top-50 después (`rank_v2`, solo entregables)

«banda·cubeta·señales»: los tres niveles del orden y, en letras, las señales presentes (Va VARIABLE con ≥ 2 variaciones, Ve proveedor verificado, Fo ≥ 3 fotos, St stock ≥ 100; «··» ausente).

| rank v2 | título | precio | sugerido | margen COP | margen acotado | margen % | prov./cuentas | P(S≤2) | stock | estado | banda·cubeta·señales | rank v1 | foto |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | reloj kairos dama pulso en acero | 97,580 | 225,000 | 127,420 | 127,420 | 0.566 | 1/1 | 0.978 | 285 | VERIFIED | 3·5·3 Va··FoSt | 4,234 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/349276/17018766791701876679AS157-001.png) |
| 2 | reloj reward metal cronografo | 90,000 | 180,000 | 90,000 | 90,000 | 0.500 | 1/1 | 0.978 | 11 | VERIFIED | 3·5·3 VaVeFo·· | 7,729 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/426611/1696517223RD81070L-2.jpg) |
| 3 | dispensador papel dropi cup | 40,000 | 200,000 | 160,000 | 88,000 | 0.800 | 1/1 | 0.978 | 165 | VERIFIED | 3·5·3 VaVe··St | 391 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/452569/17801605151714068173PF150.4.10-dropicup.png) |
| 4 | k5 reloj matrix + linterna y multiherram | 58,000 | 139,900 | 81,900 | 81,900 | 0.585 | 1/1 | 0.978 | 1 | VERIFIED | 3·5·3 VaVeFo·· | 4,440 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/526259/1700935483K5-1.jpg) |
| 5 | smarth g force | 190,000 | 280,000 | 90,000 | 90,000 | 0.321 | 1/1 | 0.978 | 148 | VERIFIED | 3·5·3 Va··FoSt | 14,896 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/538171/1701449903437005dd-f768-4e86-8719-d5e69a3615dd.jpeg) |
| 6 | bolso waterproof niños | 60,000 | 210,000 | 150,000 | 132,000 | 0.714 | 1/1 | 0.978 | 1,495 | VERIFIED | 3·5·3 VaVe··St | 1,065 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/651725/1707928102WhatsApp%20Image%202024-02-01%20at%204.14.00%20PM%20%281%29.jpeg) |
| 7 | bolso para dama 20241 | 67,000 | 150,000 | 83,000 | 83,000 | 0.553 | 1/1 | 0.978 | 115 | VERIFIED | 3·5·3 Va··FoSt | 4,717 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/851403/1715341381_CHO0812.jpg) |
| 8 | 2 combo reloj + perfume | 105,000 | 230,000 | 125,000 | 125,000 | 0.543 | 1/1 | 0.978 | 894 | VERIFIED | 3·5·3 Va··FoSt | 4,690 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/903797/17173287704f910af2-175f-44a0-b80d-adbc1ffa0a6c.jpeg) |
| 9 | camilla masaje profesional plegable | 359,900 | 600,000 | 240,100 | 240,100 | 0.400 | 1/1 | 0.978 | 498 | VERIFIED | 3·5·3 VaVe··St | 11,245 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1394174/1729790648D_NQ_NP_949376-MLU69806241348_062023-O.webp) |
| 10 | sabana bambú 400 hilos gris oscuro | 175,430 | 303,900 | 128,470 | 128,470 | 0.380 | 1/1 | 0.978 | 190 | VERIFIED | 3·5·3 Va··FoSt | 4,631 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1610372/1747159277SABANAS%20BAMBO-02.jpg) |
| 11 | combo shilajit electric original | 40,000 | 120,000 | 80,000 | 80,000 | 0.667 | 1/1 | 0.978 | 999 | VERIFIED | 3·5·3 Va··FoSt | 1,774 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1653953/1741877341Shilajit%20Electric%20frio%20Gummies%20-Photoroom.png) |
| 12 | semi gaban formal grecia | 103,000 | 185,000 | 82,000 | 82,000 | 0.443 | 1/1 | 0.978 | 734 | VERIFIED | 3·5·3 Va··FoSt | 9,071 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1674764/1739795434Grecia%20Blanco%20$103.000D-90D.jpg) |
| 13 | casco deportivo motocross enduro bicicle | 274,900 | 357,900 | 83,000 | 83,000 | 0.232 | 1/1 | 0.978 | 900 | VERIFIED | 3·5·3 Va··FoSt | 17,530 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1836801/17487121679.png) |
| 14 | cubrelecho unifaz | 54,394 | 143,311 | 88,917 | 88,917 | 0.620 | 1/1 | 0.978 | 9,999 | VERIFIED | 3·5·3 Va··FoSt | 2,419 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1851089/1751038604WhatsApp%20Image%202025-06-27%20at%2010.33.34%20AM%20%281%29.jpeg) |
| 15 | reposabrazos ajustable giratorio 360 | 90,000 | 180,000 | 90,000 | 90,000 | 0.500 | 1/1 | 0.978 | 297 | VERIFIED | 3·5·3 ··VeFoSt | 6,506 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1865679/1779903302MVPLUS-13.jpg) |
| 16 | calzado enfermería fit 030 | 84,000 | 180,000 | 96,000 | 96,000 | 0.533 | 1/1 | 0.978 | 599 | VERIFIED | 3·5·3 Va··FoSt | 5,025 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1896649/1754874110_MG_5748_4.jpg) |
| 17 | combo reloj casio edifice + perfume gold | 120,000 | 200,000 | 80,000 | 80,000 | 0.400 | 1/1 | 0.978 | 983 | VERIFIED | 3·5·3 Va··FoSt | 11,155 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1918790/1757168854IMG-20250906-WA0035.jpg) |
| 18 | chocolatera portátil 4 en 1 eléctrica | 152,000 | 300,000 | 148,000 | 148,000 | 0.493 | 1/1 | 0.978 | 199 | VERIFIED | 3·5·3 ··VeFoSt | 7,399 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1939016/1758896026chocolatera%20%282%29.png) |
| 19 | 1973g reloj joefox ana-dig metalico | 62,000 | 159,900 | 97,900 | 97,900 | 0.612 | 1/1 | 0.957 | 210 | PENDING | 3·5·3 VaVe··St | 29,347 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/452467/16978399589475563123602_564943102023141953.jpg) |
| 20 | 1320g reloj joefox ana-dig metalico | 62,000 | 159,900 | 97,900 | 97,900 | 0.612 | 1/1 | 0.957 | 247 | PENDING | 3·5·3 VaVe··St | 29,345 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/452523/16978404829876390701718_564957102023141932.jpg) |
| 21 | smart watch serie 6 w 26 plus 2022 | 39,000 | 149,000 | 110,000 | 85,800 | 0.738 | 1/1 | 0.978 | 1,000 | VERIFIED | 3·5·2 Va····St | 839 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/69933/17030252521703025252UfNHFwfYY0yaGYpRNhZqY15dMZGGu3eJuI496UW8.jpeg) |
| 22 | marcadores vinilo x9 punta plana | 131,139 | 211,900 | 80,761 | 80,761 | 0.381 | 1/1 | 0.978 | 20 | VERIFIED | 3·5·2 ··VeFo·· | 12,540 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/77835/17030217311703021731Marcadores%20De%20Vinilo%20X9%20Punta%20Plana%2030%20Mm%20Globos%20Vidrio%20ET564%206.jpg) |
| 23 | chaqueta en cuero tex m20 para hombre | 70,990 | 159,990 | 89,000 | 89,000 | 0.556 | 1/1 | 0.978 | 400 | VERIFIED | 3·5·2 Va····St | 4,446 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/83382/17030192611703019261116.png) |
| 24 | chaqueta cazadora en gamuza para hombre | 909,990 | 1,599,990 | 690,000 | 690,000 | 0.431 | 1/1 | 0.978 | 1,200 | VERIFIED | 3·5·2 Va····St | 9,366 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/83403/170301924917030192496.png) |
| 25 | kit mascotas-neceser canino | 100,000 | 198,000 | 98,000 | 98,000 | 0.495 | 1/1 | 0.978 | 299 | VERIFIED | 3·5·2 Va····St | 6,918 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/293526/17018828281701882828RYdYFwabF2huyRMj2wHo1qQ7cnLmHhFudYQEcMPi.jpg) |
| 26 | camion montable truck andadera | 114,312 | 230,900 | 116,588 | 116,588 | 0.505 | 1/1 | 0.978 | 99 | VERIFIED | 3·5·2 ··VeFo·· | 6,556 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/563029/1702668043Cami%C3%B3n%20Montable%20Truck%20Andadera%20Juguete%20Infantil%20Ni%C3%B1as%20PF960-2%202.jpg) |
| 27 | lampara colgante techo decorativa modern | 250,000 | 370,000 | 120,000 | 120,000 | 0.324 | 1/1 | 0.978 | 170 | VERIFIED | 3·5·2 ··Ve··St | 14,731 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/593960/177835335926d09ab6-4020-4d78-9783-690f0a818eae.png) |
| 28 | bolso bandolero + i8 ultrabig2.0 | 100,000 | 180,000 | 80,000 | 80,000 | 0.444 | 1/1 | 0.978 | 897 | VERIFIED | 3·5·2 Va····St | 8,995 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/705084/1710266185Captura%20de%20pantalla%202024-03-12%20a%20la%28s%29%2012.54.20%20p.%20m..png) |
| 29 | protector puerta carro anti portazo x1 | 171,000 | 350,000 | 179,000 | 179,000 | 0.511 | 1/1 | 0.978 | 2,000 | VERIFIED | 3·5·2 Va····St | 5,491 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/724783/177126584140%20max%20pro.png) |
| 30 | 5 paletas de sombras x 240.000 pesos | 40,600 | 270,000 | 229,400 | 89,320 | 0.850 | 1/1 | 0.978 | 3,000 | VERIFIED | 3·5·2 Va····St | 104 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/750254/1712263196PROMOCION_PALETAS_DE_SOMBRAS_W7_.jpg) |
| 31 | combo gomas te matcha 3 unds | 114,000 | 199,900 | 85,900 | 85,900 | 0.430 | 1/1 | 0.978 | 996 | VERIFIED | 3·5·2 ··Ve··St | 9,513 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/805501/1714185289Copia%20de%20Copia%20de%200S9A0326.jpg) |
| 32 | homepod mini | 399,900 | 639,900 | 240,000 | 240,000 | 0.375 | 1/1 | 0.978 | 100 | VERIFIED | 3·5·2 Va····St | 12,450 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/837182/1715108500D_NQ_NP_701541-MPE45469397439_042021-O.webp) |
| 33 | sagrada familia l 08 | 140,000 | 240,000 | 100,000 | 100,000 | 0.417 | 1/1 | 0.978 | 1,000 | VERIFIED | 3·5·2 ····FoSt | 10,227 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/847970/SF-L-8.jpg) |
| 34 | lienzos modernos 04 | 140,000 | 240,000 | 100,000 | 100,000 | 0.417 | 1/1 | 0.978 | 1,000 | VERIFIED | 3·5·2 ····FoSt | 10,269 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/848211/LIENZOS-MODERNOS-04.png) |
| 35 | combo ke-ma capsulas + drenador | 69,000 | 164,000 | 95,000 | 95,000 | 0.579 | 1/1 | 0.978 | 951 | VERIFIED | 3·5·2 ··Ve··St | 3,823 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/863490/1783017200ChatGPT%20Image%202%20jul%202026,%2013_31_25.png) |
| 36 | combo centro educativo | 1,799,900 | 2,699,900 | 900,000 | 900,000 | 0.333 | 1/1 | 0.978 | 1,000 | VERIFIED | 3·5·2 ····FoSt | 13,584 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/866884/171595938678Recurso%202.png) |
| 37 | pulidor sml inalámbrico m7 | 130,000 | 260,000 | 130,000 | 130,000 | 0.500 | 1/1 | 0.978 | 100 | VERIFIED | 3·5·2 ··Ve··St | 7,009 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/913853/17182977363af03bc8-e13d-487f-b63c-1d7a62954f5b%20%281%29.jpg) |
| 38 | combo cariñosito + carpa camping | 103,000 | 188,900 | 85,900 | 85,900 | 0.455 | 1/1 | 0.978 | 300 | VERIFIED | 3·5·2 ··Ve··St | 8,823 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/915510/1718402683COMBO%20%284%29.png) |
| 39 | mast ram 12 inflable dong | 97,000 | 193,900 | 96,900 | 96,900 | 0.500 | 1/1 | 0.978 | 100 | VERIFIED | 3·5·2 ··Ve··St | 7,261 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/921798/1719002642eyJidWNrZXQiOiJ3YTEweC52MiIsImtleSI6Ijg0ZmY3ZThjLTgxYmYtNDBhOC05N2ZjLWJhOGRhNDJjNWFiZS5qcGciLCJlZGl0cyI6eyJyZXNpemUiOnsid2lkdGgiOjMwMCwiaGVpZ2h0IjozMDAsImZpdCI6ImNvdmVyIn0sInJvdGF0ZSI6bnVsbH19.webp) |
| 40 | tv stick netflix + disney + otros gratis | 130,000 | 250,000 | 120,000 | 120,000 | 0.480 | 1/2 | 0.978 | 598 | VERIFIED | 3·5·2 ··Ve··St | 3,833 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/969773/1720803382WhatsApp%20Image%202024-07-11%20at%209.58.25%20AM.jpeg) |
| 41 | bus del deportivo cali | 140,000 | 220,000 | 80,000 | 80,000 | 0.364 | 1/1 | 0.978 | 298 | VERIFIED | 3·5·2 ····FoSt | 12,653 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/972016/1720826464cali%20estrellas%20amarillas%20fondo%20blanco.jpg) |
| 42 | bus nacional vamos todos juntos | 140,000 | 220,000 | 80,000 | 80,000 | 0.364 | 1/1 | 0.978 | 288 | VERIFIED | 3·5·2 ····FoSt | 12,678 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/993617/1721399335nacional%20vamos%20todos%20juntos%20jugadores.jpg) |
| 43 | bus cali estrellas | 140,000 | 220,000 | 80,000 | 80,000 | 0.364 | 1/1 | 0.978 | 297 | VERIFIED | 3·5·2 ····FoSt | 12,657 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1007765/1721786150cali%20estrellas.jpg) |
| 44 | bus nacional verede-blanco | 140,000 | 220,000 | 80,000 | 80,000 | 0.364 | 1/1 | 0.978 | 293 | VERIFIED | 3·5·2 ····FoSt | 12,676 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1018145/1722025922nacional%20verde-blanco%20fondo%20blanco.jpg) |
| 45 | kit cuidado integral curly chontaduro | 85,750 | 169,000 | 83,250 | 83,250 | 0.493 | 1/1 | 0.978 | 757 | VERIFIED | 3·5·2 Va····St | 6,757 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1018870/1723042245Kit%20Cuidado%20Integral%20de%20Rizos%20OP1%20%28Estandar%29.png) |
| 46 | bus junior tiburon caricatura | 140,000 | 220,000 | 80,000 | 80,000 | 0.364 | 1/1 | 0.978 | 294 | VERIFIED | 3·5·2 ····FoSt | 12,671 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1021044/17708591996.png) |
| 47 | cortina blackout 100% anti luz 2 panele | 65,000 | 161,434 | 96,434 | 96,434 | 0.597 | 1/1 | 0.978 | 286 | VERIFIED | 3·5·2 Va····St | 3,415 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1052717/1723124362cortina1.png) |
| 48 | ropon ovejero piel durazno unicolor ca | 130,000 | 215,273 | 85,273 | 85,273 | 0.396 | 1/1 | 0.978 | 607 | VERIFIED | 3·5·2 Va····St | 11,332 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1057842/1723155189melon1.jpeg) |
| 49 | combo bolso bota vélez | 115,000 | 195,000 | 80,000 | 80,000 | 0.410 | 1/1 | 0.978 | 60,754 | VERIFIED | 3·5·2 Va····St | 9,959 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1062672/17233003101.png) |
| 50 | bus cootranshuila un piso | 140,000 | 220,000 | 80,000 | 80,000 | 0.364 | 1/1 | 0.978 | 300 | VERIFIED | 3·5·2 ····FoSt | 12,645 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1121182/1724725625cootranshuila%20un%20piso.jpg) |

## 8. Columnas persistidas

El build tiene las columnas de ranking escritas en 116,310 filas de `winners_v2` (`ranking-v2m` en 116,310 filas); entregables persistidos: **22,710**; recalculados aquí con `ranking-v2m`: **22,710**. Frente al cálculo de este informe (listados de este momento): `is_deliverable` difiere en 0 candidatos; `rank_v2` difiere en 1,715 de 22,710 entregables en ambos (máx. |Δ| = 1,712; un cambio arriba desplaza a todos los de abajo); el top-100 persistido y el recalculado comparten 100 de 100. El loader y los hashes cambian `products` / `image_hashes` mientras tanto (H-265).

_Tiempo: 27.8 s._
