# ranking-v2 sobre `cv2.3`: compuerta de valor y orden

- Generado: 2026-09-25 11:20 (hora local) por `scripts/ranking_report.py` (rama `feat/ranking-v2`, commit `34170b1`; BD `mse_dev` en localhost:5434).
- Comando: `py scripts/ranking_report.py --build cv2.3 --top 50 --all-builds --out <este archivo>`.
- Solo lectura: la compuerta y el orden se calculan en memoria con `RANKINGS['ranking-v2']` de `saturation_engine/services/winners_v2/ranking.py`. Precios, stock, fotos y proveedores son los de los listados **de hoy** en `products` (el loader los actualiza), no los del momento del build.
- Candidatos del build (`is_candidate`, orden v1 `rank`): **16,961**.

## 1. Referencia del catálogo

Listados activos `PRODUCT` con precio de venta y sugerido ≥ 1,000 COP: 62,632. Cociente sugerido / venta (lo que el proveedor sugiere cobrar sobre lo que cobra al dropshipper):

| percentil | p5 | p10 | p25 | p50 | p75 | p90 | p95 | p99 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| sugerido / venta | 1 | 1.083 | 1.251 | 1.562 | 2 | 2.630 | 3.211 | 5.233 |

- **p25 = 1.251** → margen relativo 0.200: el umbral `margin_rel_min = 0.20` excluye el cuartil inferior del catálogo.
- **p95 = 3.211** → `markup_cap = 3.2`: el sugerido se cree hasta 3.2 × el precio del proveedor para el margen acotado.

Proveedores: 5,425; `user_verified` = sí en 242. Planes más frecuentes:

| plan | proveedores |
|---|---:|
| SUPPLIER PREMIUM | 5,290 |
| Plan1000 | 79 |
| GGP PREMIUM | 8 |
| SUPPLIER AUTO FILL | 8 |
| Plan2000 | 6 |
| Plan3000 | 6 |

Productos sin `hygiene_version` (su `listing_kind` nunca se clasificó): 3,918 de 66,904.

## 2. Distribución de los candidatos de `cv2.3`

Tres grupos: los **50 primeros** por el `rank` v1, **todos** los candidatos y el **grupo de valor** (precio de venta ≥ 30,000 COP y margen relativo ≥ 0.40). Porcentajes sobre cada grupo. Precios: mediana de los listados vendibles del clúster; margen relativo = `margin_est` (mediana de (sugerido − venta) / sugerido, precios < 1,000 y márgenes > 0.90 descartados); stock = `warehouse_product[].stock` + `variations[].stock`; fotos = filas de `product_images` (1 si solo hay la URL principal).

| variable | top-50 v1 | todos | grupo de valor | entregables ranking-v2 |
|---|---:|---:|---:|---:|
| n | 50 | 16,961 | 3,076 | 9,182 |
| listado representativo `PRODUCT` | 100.0 % (50) | 100.0 % (16,961) | 100.0 % (3,076) | 100.0 % (9,182) |
| precio de venta (proveedor) p10 / p20 / p50 / p90 | 2,500 / 3,440 / 7,250 / 20,800 | 11,900 / 17,000 / 39,600 / 130,000 | 32,000 / 35,000 / 49,000 / 90,000 | 21,000 / 25,000 / 45,000 / 120,000 |
| precio sugerido p50 | 50,000 | 65,000 | 100,000 | 79,900 |
| sugerido / venta p50 | 7.136 | 1.562 | 1.929 | 1.667 |
| sugerido / venta > 3.2 (p95 del catálogo) | 100.0 % (50) | 5.7 % (964) | 1.9 % (58) | 2.4 % (216) |
| margen relativo p50 | 0.860 | 0.358 | 0.481 | 0.400 |
| margen relativo < 0.20 | 0.0 % (0) | 20.3 % (3,445) | 0.0 % (0) | 0.0 % (0) |
| sin precio sugerido plausible | 0.0 % (0) | 5.3 % (894) | 0.0 % (0) | 0.0 % (0) |
| margen absoluto p50 (COP) | 43,200 | 24,000 | 50,000 | 30,000 |
| margen acotado p50 / p95 (COP, sugerido ≤ 3.2 × venta) | 15,950 / 77,660 | 22,900 / 80,000 | 50,000 / 104,000 | 30,000 / 90,000 |
| stock total p50 | 250 | 104 | 168 | 100 |
| stock total = 0 | 0.0 % (0) | 0.0 % (3) | 0.0 % (0) | 0.0 % (0) |
| stock total ≥ 100 | 82.0 % (41) | 69.8 % (11,842) | 74.3 % (2,287) | 71.4 % (6,557) |
| VARIABLE | 38.0 % (19) | 20.1 % (3,412) | 28.1 % (863) | 20.1 % (1,845) |
| VARIABLE con ≥ 2 variaciones | 36.0 % (18) | 19.5 % (3,299) | 27.2 % (838) | 19.4 % (1,780) |
| COMBO | 0.0 % (0) | 0.0 % (0) | 0.0 % (0) | 0.0 % (0) |
| proveedor «SUPPLIER PREMIUM» | 98.0 % (49) | 98.0 % (16,620) | 95.8 % (2,947) | 97.5 % (8,952) |
| proveedor `user_verified` | 26.0 % (13) | 17.8 % (3,025) | 16.4 % (503) | 16.8 % (1,540) |
| fotos p50 | 3 | 2 | 1 | 1 |
| ≥ 3 fotos | 66.0 % (33) | 44.6 % (7,567) | 42.1 % (1,294) | 43.6 % (4,007) |
| foto comprobada (hash OK hoy, o embedding sin descargas fallidas) | 100.0 % (50) | 72.8 % (12,342) | 72.6 % (2,234) | 72.2 % (6,627) |
| sin foto o foto rota | 0.0 % (0) | 2.7 % (466) | 1.2 % (38) | 0.0 % (0) |
| palabras informativas del título p50 | 3 | 4 | 3 | 4 |
| título ≤ 1 palabra informativa | 2.0 % (1) | 5.6 % (952) | 10.0 % (309) | 0.0 % (0) |
| título ≤ 2 palabras informativas | 24.0 % (12) | 22.2 % (3,767) | 28.2 % (868) | 16.9 % (1,551) |
| longitud del título p50 (caracteres) | 29 | 30 | 28 | 32 |
| con concepto (`product_concepts`) | 58.0 % (29) | 51.0 % (8,651) | 54.1 % (1,665) | 52.4 % (4,814) |
| concepto «no vendible» | 0.0 % (0) | 0.9 % (155) | 1.1 % (34) | 0.7 % (67) |
| 1 listado vendible | 94.0 % (47) | 94.5 % (16,029) | 94.1 % (2,895) | 94.6 % (8,684) |
| 1 proveedor (`n_suppliers` del build) | 100.0 % (50) | 97.4 % (16,524) | 97.5 % (2,999) | 97.0 % (8,902) |
| más cuentas que identidades (sg-v1) | 0.0 % (0) | 0.2 % (40) | 0.6 % (18) | 0.3 % (29) |
| P(S ≤ 2) p50 | 0.999 | 0.991 | 0.986 | 0.984 |
| VERIFIED | 94.0 % (47) | 34.1 % (5,777) | 30.4 % (934) | 30.9 % (2,839) |
| product_id p50 (antigüedad) | 1,584,834 | 1,756,765 | 1,720,699 | 1,743,580 |

## 3. Qué tienen en común los primeros de v1

- **Sugerido inflado:** mediana sugerido / venta = 7.14 en el top-50 frente a 1.56 en todos los candidatos; 50 de 50 están por encima del p95 del catálogo (3.21) y 47 por encima del p99 (5.23). El `winner_score` v1 suma 0.02 · margen relativo; con `P(S ≤ 2)` en su techo (0.9995) para miles de candidatos, ese término decide el orden, y el margen relativo más alto lo tienen los artículos baratos con un sugerido de 6–10 × (H-260).
- **Baratos:** precio de venta p50 = 7,250 COP (todos: 39,600; grupo de valor: 49,000).
- **Listados únicos:** 47 de 50 con un solo listado vendible y 50 con un solo proveedor (H-214).
- **Pasan la compuerta:** 8 de 50.
- **Frente al grupo de valor** (3,076): margen acotado p50 15,950 COP frente a 50,000; sugerido / venta p50 7.14 frente a 1.93. En señales de listado el top-50 no es peor: VARIABLE 38.0 % (19) frente a 28.1 % (863), ≥ 3 fotos 66.0 % (33) frente a 42.1 % (1,294), VERIFIED 94.0 % (47) frente a 30.4 % (934). Lo que los separa es el valor por venta (precio y margen real), no la calidad del listado.

## 4. Compuerta de valor

Umbrales (`ranking-v2`): `{"listing_kinds": ["PRODUCT"], "sale_price_min_cop": 17000.0, "margin_rel_min": 0.2, "require_stock": true, "generic_title_max_tokens": 1, "require_photo": true}`.

| regla | excluye (con otras) | excluye solo ella |
|---|---:|---:|
| `listing_kind` (listado que no es PRODUCT) | 0 | 0 |
| `precio_bajo` (precio del proveedor bajo) | 3,275 | 2,550 |
| `margen_bajo` (margen relativo bajo) | 3,445 | 2,668 |
| `margen_desconocido` (sin precio sugerido plausible) | 894 | 680 |
| `sin_stock` (sin stock en ningún listado) | 3 | 0 |
| `titulo_generico` (título genérico) | 952 | 556 |
| `sin_foto` (sin foto válida) | 466 | 187 |

**Entregables: 9,182 de 16,961 candidatos (54.1 %).**

### 4.1 Sensibilidad de los umbrales

Cada fila cambia **un** umbral y deja los demás en su valor de `ranking-v2`; «excluidos por la regla» cuenta los candidatos que esa regla excluye (con cualquier otra), «entregables» el total que pasa la compuerta.

| umbral | excluidos por la regla | solo por la regla | entregables |
|---|---:|---:|---:|
| `sale_price_min_cop` = 10000 | 1,270 | 936 | 10,796 |
| `sale_price_min_cop` = 15000 | 2,555 | 1,975 | 9,757 |
| `sale_price_min_cop` = 17000 ← ranking-v2 | 3,275 | 2,550 | 9,182 |
| `sale_price_min_cop` = 20000 | 4,109 | 3,170 | 8,562 |
| `sale_price_min_cop` = 30000 | 6,625 | 5,076 | 6,656 |
| `margin_rel_min` = 0.1 | 1,842 | 1,321 | 10,529 |
| `margin_rel_min` = 0.15 | 2,514 | 1,895 | 9,955 |
| `margin_rel_min` = 0.2 ← ranking-v2 | 3,445 | 2,668 | 9,182 |
| `margin_rel_min` = 0.3 | 6,269 | 5,137 | 6,713 |
| `margin_rel_min` = 0.4 | 8,978 | 7,239 | 4,611 |
| `generic_title_max_tokens` = 0 | 90 | 26 | 9,712 |
| `generic_title_max_tokens` = 1 ← ranking-v2 | 952 | 556 | 9,182 |
| `generic_title_max_tokens` = 2 | 3,767 | 2,107 | 7,631 |
| `generic_title_max_tokens` = 3 | 8,277 | 4,612 | 5,126 |

### 4.2 Títulos que excluiría la regla de título (muestra con semilla)

Candidatos que **solo** la regla de título excluiría con `generic_title_max_tokens = 2` (la propuesta del encargo), por número de palabras informativas; muestra aleatoria con semilla 20260925. Sirve para leer a mano (D-232) si «2 palabras» significa «genérico».

- **0 palabras** (26 candidatos): «ref 1043»; «t525»; «c d a»; «ref 5011»; «a027»; «j403»; «fs 280»; «2190»; «ref 999»; «sb 2»; «680»; «sk 3000»; «ref 8110»; «500 ml»; «ref 3003»; «ref 3050»; «f05 n ma-n b b»; «p-6000»; «v601»; «sin»; «c09»; «ns»; «vx 1500.1d»; «pack 130»; «h100»; «a053»

- **1 palabras** (530 candidatos): «alobit»; «cristo 37»; «papas»; «proyector hd df»; «humificador h9»; «beetroot»; «elfante 45»; «batman 2»; «arsenal»; «magnesium»; «mancuernas de 20 kg»; «stikers»; «pantuflas»; «zapato d19»; «billetera 27313»; «hublot 01»; «cristo 17»; «quitahorquilla»; «bat6»; «ag priv»; «truly»; «shimmer x2»; «lenceria»; «parlante pc»; «enterizo 024»; «perro 63»; «flores 89»; «bisglicinato»; «aves 39»; «felinos 31»

- **2 palabras** (1,551 candidatos): «basicas fantasia»; «harry potter 9111»; «cepillo exfoliante»; «3 locion termoactiva + ob termoactiva»; «set limpiador 7 en 1»; «farola 7 pulgadas»; «edredon acolchado 1.60 y 2x2 5 piezas»; «audífonos gamer m90»; «secador bopai 5510 400w»; «caballos lienzo 34»; «kardashan plana»; «infantil religioso 12»; «super kit uro»; «gomas omega 3»; «ventilador pedestal 10»; «bronson vitamin k2 + d3»; «bota jordan»; «burn-xt x 60 capsulas»; «kamassud 500gr»; «piano eco»; «rubor x3 bloomshel bloomshel»; «vitamina e greensofg»; «quilla mrx 150»; «maca-life»; «ashawanda ksm 66 x 3 unidades»; «escurridor lavaplatos»; «reposa pies»; «combo juanete»; «enterizo tira s-m»; «moschino toy 2»

## 5. Orden `winner_score_v2`

`winner_score_v2 = banda + cubeta_margen / 10 + señales / 100 + fracción_margen / 10⁴` (lexicográfico, `docs/winners-v2.md` §12). Banda 5…1 = lfdr ≤ 0.01, 0.02, 0.05, 0.10, 0.20; cubeta 0…5 = margen acotado ≥ 5k, 10k, 20k, 40k, 80k COP; señales 0…4 = VARIABLE con ≥ 2 variaciones (Va), proveedor verificado (Ve), ≥ 3 fotos (Fo), stock ≥ 100 (St). Empates: P(S ≤ 2), luego el `product_id` más antiguo.

| banda | entregables |
|---|---:|
| 5 | 4,280 |
| 4 | 445 |
| 3 | 2,733 |
| 2 | 1,046 |
| 1 | 678 |

| cubeta de margen | entregables |
|---|---:|
| 5 | 681 |
| 4 | 2,710 |
| 3 | 4,098 |
| 2 | 1,309 |
| 1 | 379 |
| 0 | 5 |

| señales | entregables |
|---|---:|
| 4 | 150 |
| 3 | 1,001 |
| 2 | 3,346 |
| 1 | 3,589 |
| 0 | 1,096 |

| señal | entregables con la señal |
|---|---:|
| variable | 1,780 |
| verified_supplier | 1,540 |
| photos | 4,007 |
| stock | 6,557 |

Empates de puntaje resueltos por el desempate: 6,372 de 9,182.

Coinciden 2 clústeres entre el top-50 v1 y el top-50 v2.

## 6. Top-50 antes (orden v1 `rank`)

«prov./cuentas» = identidades `sg-v1` / cuentas entre los listados vendibles de hoy; «compuerta» = reglas que lo excluyen (o «pasa»).

| rank v1 | título | precio | sugerido | margen COP | margen % | prov./cuentas | P(S≤2) | stock | estado | compuerta | rank v2 | foto |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | pin de uñas | 2,500 | 25,000 | 22,500 | 0.883 | 1/1 | 0.998 | 2,952 | PENDING | precio_bajo | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/950210/1720464890WhatsApp%20Image%202024-07-08%20at%201.54.11%20PM.jpeg) |
| 2 | power sex | 4,000 | 40,000 | 36,000 | 0.900 | 1/1 | 0.999 | 4,000 | VERIFIED | precio_bajo | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1992230/1773353507Captura%20de%20pantalla%202026-03-12%20162257.png) |
| 3 | control remoto smart tv curvo | 6,900 | 59,900 | 53,000 | 0.885 | 1/1 | 0.999 | 5,146 | VERIFIED | precio_bajo | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1127734/1724869663imagen_2024-08-28_132358769.png) |
| 4 | royal-winter-cap | 10,000 | 89,900 | 79,900 | 0.889 | 1/1 | 0.999 | 1,988 | VERIFIED | precio_bajo | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1934189/1758569371WhatsApp%20Image%202025-09-18%20at%2012.20.46%20AM.jpeg) |
| 5 | super removedor de uñas | 1,000 | 10,000 | 9,000 | 0.900 | 1/1 | 0.999 | 100 | VERIFIED | precio_bajo | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/2036247/1768409406image%20%282%29.png) |
| 6 | esfero encauchetado dinosaurio | 2,500 | 23,000 | 20,500 | 0.891 | 1/1 | 0.999 | 450 | VERIFIED | precio_bajo | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1675228/1739827742lapicerococodriloTINTAGEL_2.webp) |
| 7 | calzado zapato ortopédico versalles | 64,900 | 640,900 | 576,000 | 0.899 | 1/1 | 0.999 | 88 | VERIFIED | pasa | 13 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/918050/1721498494DSC08902-Photoroom.jpg) |
| 8 | reloj pulsera tipo joya en estuche | 17,000 | 79,900 | 62,900 | 0.787 | 1/1 | 0.999 | 454 | VERIFIED | pasa | 1,612 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/938130/1720186348DR-7-1.jpg) |
| 9 | malla metalica pajarito de 1/2 x 30 mts | 20,000 | 200,000 | 180,000 | 0.900 | 1/1 | 0.999 | 44 | VERIFIED | pasa | 957 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1902094/1769995797WhatsApp%20Image%202026-02-01%20at%207.54.44%20PM.jpeg) |
| 10 | billetera cuero castell trama | 38,000 | 135,600 | 97,600 | 0.720 | 1/1 | 0.999 | 148 | VERIFIED | pasa | 29 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1943702/1759204332IMG_4747.JPG) |
| 11 | esfero encauchetado garas felinas | 2,500 | 23,000 | 20,500 | 0.891 | 1/1 | 0.999 | 200 | VERIFIED | precio_bajo | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1675312/1739912749lapiceroGARRATINTAGEL_4.webp) |
| 12 | pin uñas | 3,500 | 30,000 | 26,500 | 0.883 | 1/1 | 0.999 | 768 | VERIFIED | precio_bajo | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/949528/1720453290WhatsApp%20Image%202024-07-08%20at%2010.41.10%20AM.jpeg) |
| 13 | cable auxiliar 3.5 mm macho macho 1.5mts | 3,900 | 34,900 | 31,000 | 0.888 | 1/1 | 0.999 | 100 | VERIFIED | precio_bajo | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1848293/1749830271CBAX-0.jpg) |
| 14 | muñeco godzilla articulado figura 3d fot | 11,000 | 90,000 | 79,000 | 0.878 | 1/1 | 0.999 | 500 | VERIFIED | precio_bajo | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/2032928/1767892471GODZILLA%201.jpg) |
| 15 | cortina flecos para fiesta | 2,900 | 24,900 | 22,000 | 0.884 | 1/1 | 0.999 | 125 | VERIFIED | precio_bajo | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1617926/1736362882plateada.jpeg) |
| 16 | cortina cuadros metalizada fiesta | 3,500 | 27,900 | 24,400 | 0.875 | 1/1 | 0.999 | 500 | VERIFIED | precio_bajo | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1617945/1736363582decoracion.jpeg) |
| 17 | sierra de mano portatil | 7,500 | 64,900 | 57,400 | 0.884 | 1/1 | 0.999 | 70 | VERIFIED | precio_bajo | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/592531/1705015796Hf46743fd3e7b4188afc8f8f03b9990d8C.webp) |
| 18 | repuesto trapera microfibra 250gr | 6,500 | 50,000 | 43,500 | 0.870 | 1/1 | 0.999 | 1,000 | VERIFIED | precio_bajo | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1758496/1745020341IMG-4416.JPG) |
| 19 | spray eliminación de lipomas | 10,000 | 69,900 | 59,900 | 0.857 | 1/1 | 0.999 | 20,734 | VERIFIED | precio_bajo | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/592822/1705072219WhatsApp%20Image%202024-01-12%20at%209.58.47%20AM.jpeg) |
| 20 | ángel macramé hecho a mano para navidad | 100,000 | 1,000,000 | 900,000 | 0.900 | 1/1 | 0.999 | 2 | VERIFIED | pasa | 206 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/570127/1703026543IMG_20231219_234437.jpg) |
| 21 | top chalis talla única color surtido | 10,000 | 79,900 | 69,900 | 0.875 | 1/1 | 0.999 | 199 | VERIFIED | precio_bajo | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/430368/1696700282photo_2023-10-02_15-07-16_5.jpg) |
| 22 | kit proteccion tipo panal | 15,600 | 125,000 | 109,400 | 0.875 | 1/1 | 0.999 | 90 | VERIFIED | precio_bajo | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/225017/17019844211701984421iBJxRZUZY1R5c26EBGhQE3cuXwicUWh2d8Fs3TJH.jpg) |
| 23 | accesorio para smartwach | 7,000 | 49,900 | 42,900 | 0.860 | 1/1 | 0.999 | 999 | VERIFIED | precio_bajo | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1863200/1751119914pasador2.jpg) |
| 24 | gorra de mujer travel hair | 9,900 | 77,700 | 67,800 | 0.873 | 1/1 | 0.999 | 57 | VERIFIED | precio_bajo | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/973647/1748105102giphy-downsized-large_2965162d-fc9b-42a9-8417-680f3b131036.webp) |
| 25 | pestaña postiza punto s-m-l por 12 unds | 3,200 | 23,200 | 20,000 | 0.862 | 1/1 | 0.999 | 300 | VERIFIED | precio_bajo | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1833304/1748393074Captura%20de%20pantalla%202025-05-27%20194323.png) |
| 26 | rejilla sifon lavaplatos en silicona | 2,900 | 23,000 | 20,100 | 0.874 | 1/1 | 0.999 | 134 | PENDING | precio_bajo | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1462064/17313751606_extraLargeThumb.webp) |
| 27 | manito rascadora de espalda de colores | 5,460 | 40,000 | 34,540 | 0.864 | 1/1 | 0.999 | 100 | VERIFIED | precio_bajo | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/96402/170239387017023938703da8e242-920d-44ab-bf96-cf7a7f915803.jpeg) |
| 28 | regla medición de drenaje multifuncional | 7,500 | 50,000 | 42,500 | 0.850 | 1/1 | 0.999 | 568 | VERIFIED | precio_bajo | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1926358/1758382710Regla%20drenaje.png) |
| 29 | repuesto minas x 10 sankmagic montessori | 2,400 | 15,900 | 13,500 | 0.849 | 1/1 | 0.999 | 529 | VERIFIED | precio_bajo | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/572651/1703190178Dise%C3%B1o%20sin%20t%C3%ADtulo%20%281%29.jpg) |
| 30 | lonchera dropi cup | 28,000 | 200,000 | 172,000 | 0.860 | 1/1 | 0.999 | 63 | VERIFIED | pasa | 461 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/863854/17801592561715812063descarga%20%283%29-dropicup.png) |
| 31 | cable v8 magnetico | 2,500 | 15,000 | 12,500 | 0.833 | 1/1 | 0.999 | 5,000 | VERIFIED | precio_bajo | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/260888/17018990441701899044utEJCQqAz5TwuFyueA16McJfoXsQ0xwvkTxygIyb.jpg) |
| 32 | dbetsol 2 frascos | 18,000 | 119,900 | 101,900 | 0.850 | 1/1 | 0.999 | 187 | VERIFIED | pasa | 1,907 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/2023752/17757707085.png) |
| 33 | bolso milan top 2026 | 3,000 | 20,000 | 17,000 | 0.850 | 1/1 | 0.999 | 100 | VERIFIED | precio_bajo | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/2119210/1774828888WhatsApp%20Image%202026-03-27%20at%2010.33.57%20AM.jpeg) |
| 34 | kit antiderrame para termo stanley 10mm | 6,000 | 40,000 | 34,000 | 0.850 | 1/1 | 0.999 | 94 | VERIFIED | precio_bajo | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1116701/1730478109Untitled%20design%20-%202.png) |
| 35 | rexaca el fin del guayabo | 11,000 | 68,900 | 57,900 | 0.840 | 1/1 | 0.999 | 500 | VERIFIED | precio_bajo | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/606939/17057811957cc9f515-9333-42e6-8588-076115f908ec.jpg) |
| 36 | oro liquido capilar 60ml dropi cup | 12,200 | 69,900 | 57,700 | 0.825 | 1/1 | 0.999 | 5,000 | VERIFIED | precio_bajo | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/2150948/17788736401778773040WhatsApp%20Image%202026-05-14%20at%2009.37.01-dropicup.png) |
| 37 | chupo | 4,000 | 29,000 | 25,000 | 0.862 | 1/1 | 0.999 | 3 | VERIFIED | precio_bajo, titulo_generico | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1318668/1728315401Chupo-de-entretencion-p1361.webp) |
| 38 | gafa kada metalica blue | 10,000 | 60,000 | 50,000 | 0.833 | 1/1 | 0.999 | 720 | VERIFIED | precio_bajo | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/2100340/177272956817631356901751295537PRODUCTO%20PRIVADO.png) |
| 39 | balinera pfi 6202 pfi dtj [número] | 5,000 | 30,000 | 25,000 | 0.833 | 1/1 | 0.999 | 600 | VERIFIED | precio_bajo | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1820789/1747243555koyo%201.png) |
| 40 | nails repailing | 12,000 | 70,000 | 58,000 | 0.829 | 1/1 | 0.999 | 1,411 | VERIFIED | precio_bajo | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/307952/1768311276NAIL%20GROWTH%20X2.png) |
| 41 | no 5510g olev bulldog francés black days | 32,000 | 195,000 | 163,000 | 0.836 | 1/1 | 0.999 | 309 | VERIFIED | pasa | 428 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/439524/1763133224NO.5510G-2_black_days.png) |
| 42 | nails nature repair x2 | 12,000 | 69,900 | 57,900 | 0.828 | 1/1 | 0.999 | 1,084 | VERIFIED | precio_bajo | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1551743/1760990403098ed25f-47ab-4567-b082-9ae36077ac04.png) |
| 43 | cera hidrofóbica | 10,000 | 60,000 | 50,000 | 0.833 | 1/1 | 0.999 | 351 | VERIFIED | precio_bajo | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/641904/1707424862WhatsApp_Image_2024-02-06_at_4.20.41_PM__1_-removebg-preview.png) |
| 44 | shampoo para brochas | 5,000 | 20,000 | 15,000 | 0.750 | 1/1 | 0.999 | 154 | PENDING | precio_bajo | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/2150372/1778697909WhatsApp%20Image%202026-05-13%20at%201.37.46%20PM.jpeg) |
| 45 | labial dior | 6,500 | 39,900 | 33,400 | 0.837 | 1/1 | 0.999 | 150 | VERIFIED | precio_bajo | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1411469/1730214695img_7115-08dcb589d84c4d74ac17210769692299-640-0.webp) |
| 46 | huevo de dragon articulado figura 3d fot | 14,000 | 80,000 | 66,000 | 0.825 | 1/1 | 0.999 | 1,000 | VERIFIED | precio_bajo | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/2043197/1769008577DRAGON-6.jpg) |
| 47 | aceite reafirmante para gluteos bootypro | 8,300 | 49,900 | 41,600 | 0.834 | 1/1 | 0.999 | 192 | VERIFIED | precio_bajo | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1876956/1752680044BOOTYPRO%20-REDISE%C3%91OF_Mesa%20de%20trabajo%201%20copia%203.png) |
| 48 | san judas tadeo | 9,900 | 59,000 | 49,100 | 0.832 | 1/1 | 0.999 | 196 | VERIFIED | precio_bajo | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1896606/1754867690Captura%20de%20pantalla%202025-08-10%20180500.png) |
| 49 | set mini palitos x6 snack pincho dinos | 5,900 | 35,900 | 30,000 | 0.836 | 1/1 | 0.999 | 100 | VERIFIED | precio_bajo | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1420039/1730390771chr048.jpg) |
| 50 | sello fechador manual 4 digitos 4mm | 5,900 | 35,900 | 30,000 | 0.836 | 1/1 | 0.999 | 100 | VERIFIED | precio_bajo | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/2073418/177007121220260202T222448142.jpg) |

## 7. Top-50 después (`rank_v2`, solo entregables)

«banda·cubeta·señales»: los tres niveles del orden y, en letras, las señales presentes (Va VARIABLE con ≥ 2 variaciones, Ve proveedor verificado, Fo ≥ 3 fotos, St stock ≥ 100; «··» ausente).

| rank v2 | título | precio | sugerido | margen COP | margen acotado | margen % | prov./cuentas | P(S≤2) | stock | estado | banda·cubeta·señales | rank v1 | foto |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | reloj joefox metalico hombre dig | 62,000 | 159,900 | 97,900 | 97,900 | 0.612 | 1/1 | 0.999 | 180 | VERIFIED | 5·5·4 VaVeFoSt | 787 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/452620/16978427126930399854696_564947102023121900.jpg) |
| 2 | nike air | 78,000 | 160,000 | 82,000 | 82,000 | 0.512 | 1/1 | 0.994 | 293 | PENDING | 5·5·4 VaVeFoSt | 5,070 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1831686/1748273661WhatsApp%20Image%202025-05-26%20at%2010.03.13%20AM%20%281%29.jpeg) |
| 3 | camiseta centen + balon fut premium 5 | 68,000 | 200,000 | 132,000 | 132,000 | 0.660 | 1/1 | 0.990 | 49,076 | PENDING | 5·5·4 VaVeFoSt | 5,136 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1645434/1738083271WhatsApp%20Image%202024-11-13%20at%208.31.10%20AM.jpeg) |
| 4 | vibrador conejo barry recargable | 67,600 | 174,000 | 106,400 | 106,400 | 0.611 | 1/1 | 0.999 | 66 | VERIFIED | 5·5·3 VaVeFo·· | 839 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/75964/17030220411703022041B-MG15.png) |
| 5 | lipoblue boost | 65,000 | 150,000 | 85,000 | 85,000 | 0.567 | 1/1 | 0.999 | 880 | VERIFIED | 5·5·3 ··VeFoSt | 1,030 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/109525/17023905531702390553k.png) |
| 6 | asador tipo barril pequeño en acero inox | 500,000 | 625,000 | 125,000 | 125,000 | 0.200 | 1/1 | 0.999 | 119 | VERIFIED | 5·5·3 ··VeFoSt | 4,194 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/395371/17018714001701871400CA5BE573-7ED8-41C3-B22A-2E0A6680F2B4.jpeg) |
| 7 | reloj joefox rin giratorio | 75,000 | 159,900 | 84,900 | 84,900 | 0.531 | 1/1 | 0.999 | 4 | VERIFIED | 5·5·3 VaVeFo·· | 1,571 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/417523/1695934396JR2088-6.jpg) |
| 8 | reloj reward metal cronografo | 90,000 | 180,000 | 90,000 | 90,000 | 0.500 | 1/1 | 0.999 | 11 | VERIFIED | 5·5·3 VaVeFo·· | 1,975 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/426611/1696517223RD81070L-2.jpg) |
| 9 | k5 reloj matrix + linterna y multiherram | 58,000 | 139,900 | 81,900 | 81,900 | 0.585 | 1/1 | 0.999 | 1 | VERIFIED | 5·5·3 VaVeFo·· | 1,160 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/526259/1700935483K5-1.jpg) |
| 10 | smarth g force | 190,000 | 280,000 | 90,000 | 90,000 | 0.321 | 1/1 | 0.999 | 148 | VERIFIED | 5·5·3 Va··FoSt | 3,941 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/538171/1701449903437005dd-f768-4e86-8719-d5e69a3615dd.jpeg) |
| 11 | tenis running zoomx vaporfly next 3 | 110,000 | 190,000 | 80,000 | 80,000 | 0.421 | 1/1 | 0.999 | 139 | VERIFIED | 5·5·3 Va··FoSt | 2,705 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/839359/171518024117141052591712274577sin-titulo-1712265726-wr-store-1227621943.jpg) |
| 12 | 2 combo reloj + perfume | 105,000 | 230,000 | 125,000 | 125,000 | 0.543 | 1/1 | 0.999 | 894 | VERIFIED | 5·5·3 Va··FoSt | 1,241 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/903797/17173287705e061a5e-3db8-44f2-8ec2-d499ec6ae3f8.jpeg) |
| 13 | calzado zapato ortopédico versalles | 64,900 | 640,900 | 576,000 | 142,780 | 0.899 | 1/1 | 0.999 | 88 | VERIFIED | 5·5·3 VaVeFo·· | 7 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/918050/1721498494DSC08902-Photoroom.jpg) |
| 14 | bota brahma 02 cuero | 98,000 | 190,000 | 92,000 | 92,000 | 0.484 | 1/1 | 0.999 | 13,364 | VERIFIED | 5·5·3 Va··FoSt | 2,130 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/926397/1719421210WhatsApp%20Image%202023-07-29%20at%208.41.00%20PM.jpeg) |
| 15 | cepillo de dientes eléctrico sónico | 200,000 | 290,000 | 90,000 | 90,000 | 0.310 | 1/1 | 0.999 | 100 | VERIFIED | 5·5·3 Va··FoSt | 4,102 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1092424/1724121803Subt%C3%ADtulo%20%285%29.png) |
| 16 | malumeta hoverboard 8.5 pulgadas | 624,900 | 924,950 | 300,050 | 300,050 | 0.323 | 1/1 | 0.999 | 553 | VERIFIED | 5·5·3 Va··FoSt | 2,561 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1304765/1728057389Violeta.png) |
| 17 | sabana bambú 400 hilos gris oscuro | 175,430 | 303,900 | 128,470 | 128,470 | 0.380 | 1/1 | 0.999 | 190 | VERIFIED | 5·5·3 Va··FoSt | 1,231 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1610372/1747159277SABANAS%20BAMBO-02.jpg) |
| 18 | combo shilajit electric original | 40,000 | 120,000 | 80,000 | 80,000 | 0.667 | 1/1 | 0.999 | 1,000 | VERIFIED | 5·5·3 Va··FoSt | 449 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1653953/1757543603Shilajit17.png) |
| 19 | jeans caballero diesel h8 | 55,000 | 150,000 | 95,000 | 95,000 | 0.633 | 1/1 | 0.999 | 2,246 | VERIFIED | 5·5·3 Va··FoSt | 609 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1662803/17412699935059845025629843539.jpg) |
| 20 | semi gaban formal grecia | 103,000 | 185,000 | 82,000 | 82,000 | 0.443 | 1/1 | 0.999 | 734 | VERIFIED | 5·5·3 Va··FoSt | 2,319 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1674764/1739795434Grecia%20Blanco%20$103.000D-90D.jpg) |
| 21 | trio correa deportiva billetera y llaver | 69,900 | 150,000 | 80,100 | 80,100 | 0.534 | 1/1 | 0.999 | 105 | VERIFIED | 5·5·3 Va··FoSt | 1,409 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1675978/1739831191WhatsApp%20Image%202025-02-14%20at%203.45.58%20PM.jpeg) |
| 22 | parasol doble tela varilla metalica 2,6 | 149,900 | 246,900 | 97,000 | 97,000 | 0.393 | 1/1 | 0.999 | 1,718 | VERIFIED | 5·5·3 Va··FoSt | 2,863 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1772477/17456905611.jpg) |
| 23 | silla plegable reclinable gravedad cero | 165,000 | 280,000 | 115,000 | 115,000 | 0.411 | 1/1 | 0.999 | 131 | VERIFIED | 5·5·3 ··VeFoSt | 2,831 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1815708/1746747086silla%20%282%29.png) |
| 24 | casco deportivo motocross enduro bicicle | 274,900 | 357,900 | 83,000 | 83,000 | 0.232 | 1/1 | 0.999 | 900 | VERIFIED | 5·5·3 Va··FoSt | 4,811 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1836801/17487121679.png) |
| 25 | cubrelecho unifaz | 54,394 | 143,311 | 88,917 | 88,917 | 0.620 | 1/1 | 0.999 | 9,999 | VERIFIED | 5·5·3 Va··FoSt | 630 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1851089/1751038604WhatsApp%20Image%202025-06-27%20at%2010.33.34%20AM%20%281%29.jpeg) |
| 26 | reposabrazos ajustable giratorio 360 | 90,000 | 180,000 | 90,000 | 90,000 | 0.500 | 1/1 | 0.999 | 298 | VERIFIED | 5·5·3 ··VeFoSt | 1,687 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1865679/1779903302ChatGPT%20Image%2027%20may%202026,%2012_28_35%20p.m..png) |
| 27 | calzado enfermería fit 030 | 84,000 | 180,000 | 96,000 | 96,000 | 0.533 | 1/1 | 0.999 | 599 | VERIFIED | 5·5·3 Va··FoSt | 1,340 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1896649/1754874110_MG_5748_3.jpg) |
| 28 | combo reloj casio edifice + perfume gold | 120,000 | 200,000 | 80,000 | 80,000 | 0.400 | 1/1 | 0.999 | 983 | VERIFIED | 5·5·3 Va··FoSt | 2,827 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1918790/1757168854IMG-20250906-WA0035.jpg) |
| 29 | billetera cuero castell trama | 38,000 | 135,600 | 97,600 | 83,600 | 0.720 | 1/1 | 0.999 | 148 | VERIFIED | 5·5·3 Va··FoSt | 10 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1943702/1759204332IMG_4747.JPG) |
| 30 | colageno con citrato madre pag 2 lleve 3 | 89,700 | 170,000 | 80,300 | 80,300 | 0.472 | 1/1 | 0.999 | 1,999 | VERIFIED | 5·5·3 ··VeFoSt | 1,973 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/2141712/1777513459AGUE%202.jpg) |
| 31 | reloj kairos dama pulso en acero | 97,580 | 225,000 | 127,420 | 127,420 | 0.566 | 1/1 | 0.999 | 285 | PENDING | 5·5·3 Va··FoSt | 1,265 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/349276/17018766791701876679AS157-001.png) |
| 32 | moto control remoto bateria recargable | 100,000 | 180,000 | 80,000 | 80,000 | 0.444 | 1/1 | 0.999 | 100 | PENDING | 5·5·3 ··VeFoSt | 2,763 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/102197/17023916431702391643D_NQ_NP_742996-MCO47905095331_102021-O.jpeg) |
| 33 | camiseta polo ralph lauren pack x 5 | 140,000 | 280,000 | 140,000 | 140,000 | 0.500 | 1/1 | 0.999 | 2,698 | PENDING | 5·5·3 Va··FoSt | 1,942 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/733064/1711469216D_NQ_NP_655335-MCO54695834402_032023-O.webp) |
| 34 | polo lacoste pack x3 | 84,000 | 185,000 | 101,000 | 101,000 | 0.546 | 1/1 | 0.999 | 2,134 | PENDING | 5·5·3 Va··FoSt | 1,393 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/878494/17163974081714055074WhatsApp%20Image%202024-04-25%20at%209.06.54%20AM.jpeg) |
| 35 | chocolatera portátil 4 en 1 eléctrica | 152,000 | 300,000 | 148,000 | 148,000 | 0.493 | 1/1 | 0.999 | 199 | PENDING | 5·5·3 ··VeFoSt | 2,142 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1939016/1758896026chocolatera%20%282%29.png) |
| 36 | camisa manga largat85b clasic black days | 38,000 | 129,000 | 91,000 | 83,600 | 0.705 | 1/1 | 0.999 | 6,915 | PENDING | 5·5·3 Va··FoSt | 403 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1608005/1763131189T85B%20$62000-49M%20%20%20%20%20%20%20%20LILA_black_days.png) |
| 37 | patines en linea kit roller skate fucsia | 319,900 | 419,900 | 100,000 | 100,000 | 0.238 | 1/1 | 0.997 | 146 | PENDING | 5·5·3 Va··FoSt | 6,308 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1034431/1722527498EE6C6623-49D2-453C-8F35-87AD61979AAF.jpeg) |
| 38 | consola de juegos portátil retro | 210,000 | 420,000 | 210,000 | 210,000 | 0.500 | 1/1 | 0.997 | 200 | PENDING | 5·5·3 ··VeFoSt | 3,376 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/2004995/1764015079consola%20%282%29.png) |
| 39 | estimulador hitachi curvo g-spot | 99,900 | 225,000 | 125,100 | 125,100 | 0.556 | 1/1 | 0.996 | 124 | PENDING | 5·5·3 VaVe··St | 3,211 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/75941/17030220461703022046B-MG8.png) |
| 40 | tenis marsella | 80,000 | 169,000 | 89,000 | 89,000 | 0.527 | 1/1 | 0.996 | 23,100 | PENDING | 5·5·3 Va··FoSt | 3,326 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/2093128/1771968439RIM7294.jpg) |
| 41 | bolso para dama 20241 | 67,000 | 150,000 | 83,000 | 83,000 | 0.553 | 1/1 | 0.996 | 115 | PENDING | 5·5·3 Va··FoSt | 3,460 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/851403/1715341376_CHO0792.jpg) |
| 42 | reloj rolex daytona automatico | 100,000 | 195,000 | 95,000 | 95,000 | 0.487 | 1/1 | 0.994 | 203 | PENDING | 5·5·3 Va··FoSt | 5,499 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1921963/1757529142WhatsApp%20Image%202025-08-27%20at%2012.17.47%20PM.jpeg) |
| 43 | reloj cartier esqueleto | 63,000 | 160,000 | 97,000 | 97,000 | 0.606 | 1/1 | 0.993 | 490 | PENDING | 5·5·3 Va··FoSt | 4,169 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1920968/1757448034WhatsApp%20Image%202025-09-04%20at%2012.48.07%20PM%20%281%29%20%281%29.jpeg) |
| 44 | marcadores vinilo x9 punta plana | 131,139 | 211,900 | 80,761 | 80,761 | 0.381 | 1/1 | 0.999 | 20 | VERIFIED | 5·5·2 ··VeFo·· | 3,281 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/77835/17030217311703021731Marcadores%20De%20Vinilo%20X9%20Punta%20Plana%2030%20Mm%20Globos%20Vidrio%20ET564%206.jpg) |
| 45 | chaqueta champion en gamuza para hombre | 90,990 | 199,990 | 109,000 | 109,000 | 0.545 | 1/1 | 0.999 | 400 | VERIFIED | 5·5·2 Va····St | 1,260 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/83405/1703019248170301924815.png) |
| 46 | reto de 30 días nivel 1 banda + lazo | 85,000 | 200,000 | 115,000 | 115,000 | 0.575 | 1/1 | 0.999 | 49 | VERIFIED | 5·5·2 ··VeFo·· | 1,102 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/98208/17023925281702392528uRbFJkc6hJLuitc8rcLD7fSUT2zM2oreFd05DEPF.jpeg) |
| 47 | camion montable truck andadera | 114,312 | 230,900 | 116,588 | 116,588 | 0.505 | 1/1 | 0.999 | 99 | VERIFIED | 5·5·2 ··VeFo·· | 1,698 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/563029/1702668043Cami%C3%B3n%20Montable%20Truck%20Andadera%20Juguete%20Infantil%20Ni%C3%B1as%20PF960-2%202.jpg) |
| 48 | camas para perro y gato anti-estres m | 163,750 | 244,000 | 80,250 | 80,250 | 0.332 | 1/1 | 0.999 | 1,847 | VERIFIED | 5·5·2 ····FoSt | 2,366 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/670768/1748527168XXL%20-%201.png) |
| 49 | argollas diamante rosa | 65,000 | 150,000 | 85,000 | 85,000 | 0.567 | 1/1 | 0.999 | 300 | VERIFIED | 5·5·2 ····FoSt | 1,086 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/729276/17111285083.png) |
| 50 | play boy 2.0 | 60,000 | 150,000 | 90,000 | 90,000 | 0.600 | 1/1 | 0.999 | 414 | VERIFIED | 5·5·2 Va····St | 836 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/834080/1715026653WhatsApp%20Image%202024-05-06%20at%202.34.24%20PM.jpeg) |

## 8. Columnas persistidas

El build tiene las columnas de ranking-v2 escritas en 21,436 filas de `winners_v2`. Frente al cálculo de este informe (listados de este momento): `is_deliverable` difiere en 0 candidatos; `rank_v2` difiere en 0 de 9,182 entregables en ambos; el top-100 persistido y el recalculado comparten 100 de 100. El loader y los hashes cambian `products` / `image_hashes` mientras tanto (H-265).

## 9. Todos los builds con candidatos

La misma compuerta sobre cada build (listados de hoy).

| build | candidatos | entregables | top-50 v1 que pasan | listing_kind | precio_bajo | margen_bajo | margen_desconocido | sin_stock | titulo_generico | sin_foto |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| cv2.1 | 13,427 | 7,024 | 6/50 | 0 | 2,806 | 2,835 | 684 | 3 | 776 | 414 |
| cv2.1-nj | 13,290 | 6,948 | 12/50 | 0 | 2,790 | 2,800 | 677 | 3 | 772 | 409 |
| cv2.2 | 16,961 | 9,182 | 8/50 | 0 | 3,275 | 3,445 | 894 | 3 | 952 | 466 |
| cv2.3 | 16,961 | 9,182 | 8/50 | 0 | 3,275 | 3,445 | 894 | 3 | 952 | 466 |
| cv2.4-lab | 30,454 | 16,311 | 6/50 | 5 | 5,663 | 6,402 | 1,872 | 7 | 1,761 | 676 |
| cv2.4-lab-v1 | 27,479 | 14,665 | 9/50 | 4 | 5,155 | 5,803 | 1,679 | 6 | 1,578 | 617 |

_Tiempo: 31.5 s._
