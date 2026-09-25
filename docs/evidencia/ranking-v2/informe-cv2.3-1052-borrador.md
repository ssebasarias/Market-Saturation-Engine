# ranking-v2 sobre `cv2.3`: compuerta de valor y orden

- Generado: 2026-09-25 10:52 (hora local) por `scripts/ranking_report.py` (rama `feat/ranking-v2`, commit `36a70d3`; BD `mse_dev` en localhost:5434).
- Comando: `py scripts/ranking_report.py --build cv2.3 --top 50 --all-builds --out <este archivo>`.
- Solo lectura: la compuerta y el orden se calculan en memoria con `RANKINGS['ranking-v2']` de `saturation_engine/services/winners_v2/ranking.py`. Precios, stock, fotos y proveedores son los de los listados **de hoy** en `products` (el loader los actualiza), no los del momento del build.
- Candidatos del build (`is_candidate`, orden v1 `rank`): **16,961**.

## 1. Referencia del catálogo

Listados activos `PRODUCT` con precio de venta y sugerido ≥ 1,000 COP: 58,296. Cociente sugerido / venta (lo que el proveedor sugiere cobrar sobre lo que cobra al dropshipper):

| percentil | p5 | p10 | p25 | p50 | p75 | p90 | p95 | p99 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| sugerido / venta | 1.000 | 1.083 | 1.251 | 1.562 | 2.000 | 2.629 | 3.209 | 5.200 |

- **p25 = 1.251** → margen relativo 0.200: el umbral `margin_rel_min = 0.20` excluye el cuartil inferior del catálogo.
- **p95 = 3.209** → `markup_cap = 3.2`: el sugerido se cree hasta 3.2 × el precio del proveedor para el margen acotado.

Proveedores: 5,271; `user_verified` = sí en 242. Planes más frecuentes:

| plan | proveedores |
|---|---:|
| SUPPLIER PREMIUM | 5,138 |
| Plan1000 | 78 |
| GGP PREMIUM | 8 |
| SUPPLIER AUTO FILL | 8 |
| Plan2000 | 6 |
| Plan3000 | 6 |

Productos sin `hygiene_version` (su `listing_kind` nunca se clasificó): 19,333 de 62,176.

## 2. Distribución de los candidatos de `cv2.3`

Tres grupos: los **50 primeros** por el `rank` v1, **todos** los candidatos y el **grupo de valor** (precio de venta ≥ 30,000 COP y margen relativo ≥ 0.40). Porcentajes sobre cada grupo. Precios: mediana de los listados vendibles del clúster; margen relativo = `margin_est` (mediana de (sugerido − venta) / sugerido, precios < 1,000 y márgenes > 0.90 descartados); stock = `warehouse_product[].stock` + `variations[].stock`; fotos = filas de `product_images` (1 si solo hay la URL principal).

| variable | top-50 v1 | todos | grupo de valor | entregables ranking-v2 |
|---|---:|---:|---:|---:|
| n | 50 | 16,961 | 3,074 | 9,231 |
| listado representativo `PRODUCT` | 100.0 % (50) | 100.0 % (16,961) | 100.0 % (3,074) | 100.0 % (9,231) |
| precio de venta (proveedor) p10 / p50 / p90 | 2,500 / 7,250 / 20,800 | 11,900 / 39,600 / 130,000 | 32,000 / 49,000 / 90,000 | 21,000 / 45,000 / 120,000 |
| precio sugerido p50 | 50,000 | 65,000 | 100,000 | 79,900 |
| sugerido / venta p50 | 7.136 | 1.562 | 1.928 | 1.667 |
| sugerido / venta > 3.2 (p95 del catálogo) | 100.0 % (50) | 5.7 % (966) | 1.9 % (58) | 2.4 % (223) |
| margen relativo p50 | 0.860 | 0.358 | 0.481 | 0.400 |
| margen relativo < 0.20 | 0.0 % (0) | 20.3 % (3,444) | 0.0 % (0) | 0.0 % (0) |
| sin precio sugerido plausible | 0.0 % (0) | 5.3 % (894) | 0.0 % (0) | 0.0 % (0) |
| margen absoluto p50 (COP) | 43,200 | 24,000 | 50,000 | 30,000 |
| margen acotado p50 (COP, sugerido ≤ 3.2 × venta) | 15,950 | 22,900 | 50,000 | 30,000 |
| stock total p50 | 250 | 104 | 168 | 100 |
| stock total = 0 | 0.0 % (0) | 0.0 % (3) | 0.0 % (0) | 0.0 % (0) |
| stock total ≥ 100 | 82.0 % (41) | 69.8 % (11,844) | 74.3 % (2,285) | 71.5 % (6,598) |
| VARIABLE | 38.0 % (19) | 20.1 % (3,412) | 28.1 % (863) | 20.1 % (1,856) |
| VARIABLE con ≥ 2 variaciones | 36.0 % (18) | 19.5 % (3,299) | 27.3 % (838) | 19.4 % (1,793) |
| COMBO | 0.0 % (0) | 0.0 % (0) | 0.0 % (0) | 0.0 % (0) |
| proveedor «SUPPLIER PREMIUM» | 98.0 % (49) | 98.0 % (16,620) | 95.8 % (2,945) | 97.5 % (9,000) |
| proveedor `user_verified` | 26.0 % (13) | 17.8 % (3,025) | 16.4 % (503) | 16.7 % (1,546) |
| fotos p50 | 3 | 2 | 1 | 2 |
| ≥ 3 fotos | 66.0 % (33) | 44.6 % (7,567) | 42.0 % (1,292) | 44.1 % (4,071) |
| foto comprobada (embedding o hash OK) | 100.0 % (50) | 73.4 % (12,456) | 72.8 % (2,239) | 72.1 % (6,657) |
| sin foto o foto rota | 0.0 % (0) | 1.9 % (314) | 0.9 % (27) | 0.0 % (0) |
| palabras informativas del título p50 | 3.000 | 4 | 3.000 | 4 |
| título ≤ 1 palabra informativa | 2.0 % (1) | 5.6 % (952) | 10.1 % (309) | 0.0 % (0) |
| título ≤ 2 palabras informativas | 24.0 % (12) | 22.2 % (3,767) | 28.3 % (869) | 16.9 % (1,558) |
| longitud del título p50 (caracteres) | 29 | 30 | 28 | 32 |
| con concepto (`product_concepts`) | 58.0 % (29) | 46.4 % (7,869) | 49.0 % (1,505) | 46.9 % (4,332) |
| concepto «no vendible» | 0.0 % (0) | 0.8 % (141) | 1.0 % (32) | 0.7 % (65) |
| 1 listado vendible | 94.0 % (47) | 94.5 % (16,029) | 94.1 % (2,893) | 94.6 % (8,733) |
| 1 proveedor (`n_suppliers` del build) | 100.0 % (50) | 97.4 % (16,524) | 97.5 % (2,997) | 97.0 % (8,951) |
| más cuentas que identidades (sg-v1) | 0.0 % (0) | 0.2 % (40) | 0.6 % (18) | 0.3 % (29) |
| P(S ≤ 2) p50 | 0.999 | 0.991 | 0.986 | 0.984 |
| VERIFIED | 94.0 % (47) | 34.1 % (5,777) | 30.4 % (933) | 31.2 % (2,877) |
| product_id p50 (antigüedad) | 1,584,834 | 1,756,765 | 1,719,481 | 1,745,116 |

## 3. Qué tienen en común los primeros de v1

- **Sugerido inflado:** mediana sugerido / venta = 7.14 en el top-50 frente a 1.56 en todos los candidatos; 50 de 50 están por encima del p95 del catálogo (3.21) y 47 por encima del p99 (5.20). El `winner_score` v1 suma 0.02 · margen relativo; con `P(S ≤ 2)` en su techo (0.9995) para miles de candidatos, ese término decide el orden, y el margen relativo más alto lo tienen los artículos baratos con un sugerido de 6–10 × (H-260).
- **Baratos:** precio de venta p50 = 7,250 COP (todos: 39,600; grupo de valor: 49,000).
- **Listados únicos:** 47 de 50 con un solo listado vendible y 50 con un solo proveedor (H-214).
- **Pasan la compuerta:** 8 de 50.

## 4. Compuerta de valor

Umbrales (`ranking-v2`): `{"listing_kinds": ["PRODUCT"], "sale_price_min_cop": 17000.0, "margin_rel_min": 0.2, "require_stock": true, "generic_title_max_tokens": 1, "require_photo": true}`.

| regla | excluye (con otras) | excluye solo ella |
|---|---:|---:|
| `listing_kind` (listado que no es PRODUCT) | 0 | 0 |
| `precio_bajo` (precio del proveedor bajo) | 3,271 | 2,555 |
| `margen_bajo` (margen relativo bajo) | 3,444 | 2,703 |
| `margen_desconocido` (sin precio sugerido plausible) | 894 | 704 |
| `sin_stock` (sin stock en ningún listado) | 3 | 0 |
| `titulo_generico` (título genérico) | 952 | 562 |
| `sin_foto` (sin foto válida) | 314 | 141 |

**Entregables: 9,231 de 16,961 candidatos (54.4 %).**

### 4.1 Sensibilidad de los umbrales

Cada fila cambia **un** umbral y deja los demás en su valor de `ranking-v2`; «excluidos por la regla» cuenta los candidatos que esa regla excluye (con cualquier otra), «entregables» el total que pasa la compuerta.

| umbral | excluidos por la regla | solo por la regla | entregables |
|---|---:|---:|---:|
| `sale_price_min_cop` = 10000 | 1,270 | 943 | 10,843 |
| `sale_price_min_cop` = 15000 | 2,554 | 1,983 | 9,803 |
| `sale_price_min_cop` = 17000 ← ranking-v2 | 3,271 | 2,555 | 9,231 |
| `sale_price_min_cop` = 20000 | 4,108 | 3,184 | 8,602 |
| `sale_price_min_cop` = 30000 | 6,625 | 5,111 | 6,675 |
| `margin_rel_min` = 0.1 | 1,841 | 1,346 | 10,588 |
| `margin_rel_min` = 0.15 | 2,513 | 1,925 | 10,009 |
| `margin_rel_min` = 0.2 ← ranking-v2 | 3,444 | 2,703 | 9,231 |
| `margin_rel_min` = 0.3 | 6,269 | 5,184 | 6,750 |
| `margin_rel_min` = 0.4 | 8,979 | 7,293 | 4,641 |
| `generic_title_max_tokens` = 0 | 90 | 26 | 9,767 |
| `generic_title_max_tokens` = 1 ← ranking-v2 | 952 | 562 | 9,231 |
| `generic_title_max_tokens` = 2 | 3,767 | 2,120 | 7,673 |
| `generic_title_max_tokens` = 3 | 8,277 | 4,644 | 5,149 |

### 4.2 Títulos que excluiría la regla de título (muestra con semilla)

Candidatos que **solo** la regla de título excluiría con `generic_title_max_tokens = 2` (la propuesta del encargo), por número de palabras informativas; muestra aleatoria con semilla 20260925. Sirve para leer a mano (D-232) si «2 palabras» significa «genérico».

- **0 palabras** (26 candidatos): «ref 1043»; «t525»; «c d a»; «ref 5011»; «a027»; «j403»; «fs 280»; «2190»; «ref 999»; «sb 2»; «680»; «sk 3000»; «ref 8110»; «500 ml»; «ref 3003»; «ref 3050»; «f05 n ma-n b b»; «p-6000»; «v601»; «sin»; «c09»; «ns»; «vx 1500.1d»; «pack 130»; «h100»; «a053»

- **1 palabras** (536 candidatos): «cargador 45w 2 en 1»; «dinero 01»; «ciudades 09»; «caballos 69»; «proyector hy 300»; «khamram»; «elfante 45»; «arcade»; «glutation 700 gr»; «caliper fz 3.0 3d»; «termos»; «camisa 2»; «bull 500 ml»; «angel 01»; «pañalera 2190»; «kyojuro»; «angel 05»; «bolso»; «espirometro»; «johana»; «tripode»; «boxer premium x3»; «lenceria»; «batidora»; «super combo x8 t2-11»; «perro 39»; «caballos 03»; «bisglicinato»; «aves 35»; «curcuma x 100 x 2 unidades»

- **2 palabras** (1,558 candidatos): «bicicletas de impulso»; «papel colgadura»; «reloj x8 combo»; «dino esqueleto»; «mascarilla de colageno»; «bodegones lienzo 17»; «casio edifice r05»; «jeeter juice»; «bafle retro»; «con glucosamina gomas»; «matera colgante»; «lattafa emmer 1.1»; «vape vivid»; «adelgazante natural»; «nano pulverizador»; «microfono de solapa mc-10»; «hamaca para camping»; «basicas fantasia»; «sujetador push up»; «rauter tenda»; «body antonia»; «humidificador 902 260ml»; «calzado francés»; «deportivo bossi 04»; «new balance n»; «calabaza softgel x 1»; «herz flex»; «base gato»; «short bicicletro 7788»; «botella batidora»

## 5. Orden `winner_score_v2`

`winner_score_v2 = banda + cubeta_margen / 10 + señales / 100 + fracción_margen / 10⁴` (lexicográfico, `docs/winners-v2.md` §12). Banda 5…1 = lfdr ≤ 0.01, 0.02, 0.05, 0.10, 0.20; cubeta 0…5 = margen acotado ≥ 5k, 10k, 20k, 40k, 80k COP; señales 0…4 = VARIABLE con ≥ 2 variaciones (V), proveedor verificado (V), ≥ 3 fotos (P), stock ≥ 100 (S). Empates: P(S ≤ 2), luego el `product_id` más antiguo.

| banda | entregables |
|---|---:|
| 5 | 4,336 |
| 4 | 450 |
| 3 | 2,722 |
| 2 | 1,044 |
| 1 | 679 |

| cubeta de margen | entregables |
|---|---:|
| 5 | 688 |
| 4 | 2,732 |
| 3 | 4,108 |
| 2 | 1,317 |
| 1 | 381 |
| 0 | 5 |

| señales | entregables |
|---|---:|
| 4 | 153 |
| 3 | 1,019 |
| 2 | 3,373 |
| 1 | 3,593 |
| 0 | 1,093 |

| señal | entregables con la señal |
|---|---:|
| variable | 1,793 |
| verified_supplier | 1,546 |
| photos | 4,071 |
| stock | 6,598 |

Empates de puntaje resueltos por el desempate: 6,407 de 9,231.

Coinciden 2 clústeres entre el top-50 v1 y el top-50 v2.

## 6. Top-50 antes (orden v1 `rank`)

«prov./cuentas» = identidades `sg-v1` / cuentas entre los listados vendibles de hoy; «compuerta» = reglas que lo excluyen (o «pasa»).

| rank v1 | título | precio | sugerido | margen COP | margen % | prov./cuentas | P(S≤2) | stock | estado | compuerta | rank v2 | foto |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | pin de uñas | 2,500 | 25,000 | 22,500 | 0.883 | 1/1 | 0.998 | 2,952 | PENDING | precio_bajo | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/950210/1720455350WhatsApp Image 2024-07-08 at 11.14.36 AM.jpeg) |
| 2 | power sex | 4,000 | 40,000 | 36,000 | 0.900 | 1/1 | 0.999 | 4,000 | VERIFIED | precio_bajo | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1992230/1773353507Captura de pantalla 2026-03-12 162257.png) |
| 3 | control remoto smart tv curvo | 6,900 | 59,900 | 53,000 | 0.885 | 1/1 | 0.999 | 5,146 | VERIFIED | precio_bajo | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1127734/1724869663imagen_2024-08-28_132358769.png) |
| 4 | royal-winter-cap | 10,000 | 89,900 | 79,900 | 0.889 | 1/1 | 0.999 | 1,988 | VERIFIED | precio_bajo | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1934189/1758569371WhatsApp Image 2025-09-18 at 12.20.46 AM.jpeg) |
| 5 | super removedor de uñas | 1,000 | 10,000 | 9,000 | 0.900 | 1/1 | 0.999 | 100 | VERIFIED | precio_bajo | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/2036247/1768409406WhatsApp Image 2026-01-08 at 18.44.51.jpeg) |
| 6 | esfero encauchetado dinosaurio | 2,500 | 23,000 | 20,500 | 0.891 | 1/1 | 0.999 | 450 | VERIFIED | precio_bajo | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1675228/1739827742lapicerococodriloTINTAGEL_2.webp) |
| 7 | calzado zapato ortopédico versalles | 64,900 | 640,900 | 576,000 | 0.899 | 1/1 | 0.999 | 88 | VERIFIED | pasa | 13 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/918050/1721498495DSC08926-Photoroom (3).jpg) |
| 8 | reloj pulsera tipo joya en estuche | 17,000 | 79,900 | 62,900 | 0.787 | 1/1 | 0.999 | 454 | VERIFIED | pasa | 1,639 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/938130/1720186348DR-7-1.jpg) |
| 9 | malla metalica pajarito de 1/2 x 30 mts | 20,000 | 200,000 | 180,000 | 0.900 | 1/1 | 0.999 | 44 | VERIFIED | pasa | 975 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1902094/17554792031738543207WhatsApp Image 2025-02-02 at 19.11.35.jpeg) |
| 10 | billetera cuero castell trama | 38,000 | 135,600 | 97,600 | 0.720 | 1/1 | 0.999 | 148 | VERIFIED | pasa | 29 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1943702/1759204332IMG_4747.JPG) |
| 11 | esfero encauchetado garas felinas | 2,500 | 23,000 | 20,500 | 0.891 | 1/1 | 0.999 | 200 | VERIFIED | precio_bajo | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1675312/1739912749lapiceroGARRATINTAGEL.webp) |
| 12 | pin uñas | 3,500 | 30,000 | 26,500 | 0.883 | 1/1 | 0.999 | 768 | VERIFIED | precio_bajo | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/949528/1720453290WhatsApp Image 2024-07-08 at 10.41.10 AM.jpeg) |
| 13 | cable auxiliar 3.5 mm macho macho 1.5mts | 3,900 | 34,900 | 31,000 | 0.888 | 1/1 | 0.999 | 100 | VERIFIED | precio_bajo | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1848293/1749830271CBAX-0.jpg) |
| 14 | muñeco godzilla articulado figura 3d fot | 11,000 | 90,000 | 79,000 | 0.878 | 1/1 | 0.999 | 500 | VERIFIED | precio_bajo | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/2032928/1767892471GODZILLA 1.jpg) |
| 15 | cortina flecos para fiesta | 2,900 | 24,900 | 22,000 | 0.884 | 1/1 | 0.999 | 125 | VERIFIED | precio_bajo | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1617926/1736362881COrtinas.jpeg) |
| 16 | cortina cuadros metalizada fiesta | 3,500 | 27,900 | 24,400 | 0.875 | 1/1 | 0.999 | 500 | VERIFIED | precio_bajo | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1617945/1736363578Cortina cuadros.jpeg) |
| 17 | sierra de mano portatil | 7,500 | 64,900 | 57,400 | 0.884 | 1/1 | 0.999 | 70 | VERIFIED | precio_bajo | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/592531/1705015796imgsierra.webp) |
| 18 | repuesto trapera microfibra 250gr | 6,500 | 50,000 | 43,500 | 0.870 | 1/1 | 0.999 | 1,000 | VERIFIED | precio_bajo | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1758496/1745020341IMG-4416.JPG) |
| 19 | spray eliminación de lipomas | 10,000 | 69,900 | 59,900 | 0.857 | 1/1 | 0.999 | 20,734 | VERIFIED | precio_bajo | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/592822/1705072219WhatsApp Image 2024-01-12 at 9.58.47 AM.jpeg) |
| 20 | ángel macramé hecho a mano para navidad | 100,000 | 1,000,000 | 900,000 | 0.900 | 1/1 | 0.999 | 2 | VERIFIED | pasa | 210 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/570127/1703026543IMG_20231219_234437.jpg) |
| 21 | top chalis talla única color surtido | 10,000 | 79,900 | 69,900 | 0.875 | 1/1 | 0.999 | 199 | VERIFIED | precio_bajo | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/430368/1696700282photo_2023-10-02_15-07-16_5.jpg) |
| 22 | kit proteccion tipo panal | 15,600 | 125,000 | 109,400 | 0.875 | 1/1 | 0.999 | 90 | VERIFIED | precio_bajo | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/225017/17019846601701984660_MG_9509 (1).jpg) |
| 23 | accesorio para smartwach | 7,000 | 49,900 | 42,900 | 0.860 | 1/1 | 0.999 | 999 | VERIFIED | precio_bajo | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1863200/1751119914pasador.jpg) |
| 24 | gorra de mujer travel hair | 9,900 | 77,700 | 67,800 | 0.873 | 1/1 | 0.999 | 57 | VERIFIED | precio_bajo | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/973647/1748105102giphy-downsized-large_2965162d-fc9b-42a9-8417-680f3b131036.webp) |
| 25 | pestaña postiza punto s-m-l por 12 unds | 3,200 | 23,200 | 20,000 | 0.862 | 1/1 | 0.999 | 300 | VERIFIED | precio_bajo | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1833304/1748393074Captura de pantalla 2025-05-27 194323.png) |
| 26 | rejilla sifon lavaplatos en silicona | 2,900 | 23,000 | 20,100 | 0.874 | 1/1 | 0.999 | 134 | PENDING | precio_bajo | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1462064/17313751605_extraLargeThumb.webp) |
| 27 | manito rascadora de espalda de colores | 5,460 | 40,000 | 34,540 | 0.864 | 1/1 | 0.999 | 100 | VERIFIED | precio_bajo | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/96402/17023938701702393870WhatsAppImage2022-06-04at4.36.54PM.jpeg) |
| 28 | regla medición de drenaje multifuncional | 7,500 | 50,000 | 42,500 | 0.850 | 1/1 | 0.999 | 568 | VERIFIED | precio_bajo | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1926358/1758382710Regla drenaje.png) |
| 29 | repuesto minas x 10 sankmagic montessori | 2,400 | 15,900 | 13,500 | 0.849 | 1/1 | 0.999 | 529 | VERIFIED | precio_bajo | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/572651/1703190178Diseño sin título (1).jpg) |
| 30 | lonchera dropi cup | 28,000 | 200,000 | 172,000 | 0.860 | 1/1 | 0.999 | 63 | VERIFIED | pasa | 465 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/863854/17801592561715812063descarga (3)-dropicup.png) |
| 31 | cable v8 magnetico | 2,500 | 15,000 | 12,500 | 0.833 | 1/1 | 0.999 | 5,000 | VERIFIED | precio_bajo | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/260888/17018990441701899044utEJCQqAz5TwuFyueA16McJfoXsQ0xwvkTxygIyb.jpg) |
| 32 | dbetsol 2 frascos | 18,000 | 119,900 | 101,900 | 0.850 | 1/1 | 0.999 | 187 | VERIFIED | pasa | 1,934 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/2023752/1775770708ChatGPT Image 9 abr 2026, 16_31_28.png) |
| 33 | bolso milan top 2026 | 3,000 | 20,000 | 17,000 | 0.850 | 1/1 | 0.999 | 100 | VERIFIED | precio_bajo | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/2119210/1774828888WhatsApp Image 2026-03-28 at 1.33.57 PM.jpeg) |
| 34 | kit antiderrame para termo stanley 10mm | 6,000 | 40,000 | 34,000 | 0.850 | 1/1 | 0.999 | 94 | VERIFIED | precio_bajo | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1116701/1730478109IMG_8074.jpeg) |
| 35 | rexaca el fin del guayabo | 11,000 | 68,900 | 57,900 | 0.840 | 1/1 | 0.999 | 500 | VERIFIED | precio_bajo | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/606939/1705781195a0ca0f44-a435-441f-b9e7-9b38ffa3fc22.jpg) |
| 36 | oro liquido capilar 60ml dropi cup | 12,200 | 69,900 | 57,700 | 0.825 | 1/1 | 0.999 | 5,000 | VERIFIED | precio_bajo | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/2150948/17788736401778773040WhatsApp Image 2026-05-14 at 09.37.01-dropicup.png) |
| 37 | chupo | 4,000 | 29,000 | 25,000 | 0.862 | 1/1 | 0.999 | 3 | VERIFIED | precio_bajo, titulo_generico | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1318668/1728315401Chupo-de-entretencion-p1361.webp) |
| 38 | gafa kada metalica blue | 10,000 | 60,000 | 50,000 | 0.833 | 1/1 | 0.999 | 720 | VERIFIED | precio_bajo | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/2100340/177272956817631356901751295537PRODUCTO PRIVADO (1)6.png) |
| 39 | balinera pfi 6202 pfi dtj [número] | 5,000 | 30,000 | 25,000 | 0.833 | 1/1 | 0.999 | 600 | VERIFIED | precio_bajo | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1820789/1747243555koyo 1.png) |
| 40 | nails repailing | 12,000 | 70,000 | 58,000 | 0.829 | 1/1 | 0.999 | 1,411 | VERIFIED | precio_bajo | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/307952/1755899255nail.....jpg) |
| 41 | no 5510g olev bulldog francés black days | 32,000 | 195,000 | 163,000 | 0.836 | 1/1 | 0.999 | 309 | VERIFIED | pasa | 432 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/439524/1763133224NO.5510G-2_black_days.png) |
| 42 | nails nature repair x2 | 12,000 | 69,900 | 57,900 | 0.828 | 1/1 | 0.999 | 1,084 | VERIFIED | precio_bajo | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1551743/1760990403098ed25f-47ab-4567-b082-9ae36077ac04.png) |
| 43 | cera hidrofóbica | 10,000 | 60,000 | 50,000 | 0.833 | 1/1 | 0.999 | 351 | VERIFIED | precio_bajo | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/641904/1707424862WhatsApp_Image_2024-02-06_at_4.20.41_PM__1_-removebg-preview.png) |
| 44 | shampoo para brochas | 5,000 | 20,000 | 15,000 | 0.750 | 1/1 | 0.999 | 154 | PENDING | precio_bajo | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/2150372/1778697909WhatsApp Image 2026-05-13 at 1.37.46 PM.jpeg) |
| 45 | labial dior | 6,500 | 39,900 | 33,400 | 0.837 | 1/1 | 0.999 | 150 | VERIFIED | precio_bajo | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1411469/17302146959AC2B492-8639-4B34-ACD0-922A1B3EB313.webp) |
| 46 | huevo de dragon articulado figura 3d fot | 14,000 | 80,000 | 66,000 | 0.825 | 1/1 | 0.999 | 1,000 | VERIFIED | precio_bajo | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/2043197/1769008577DRAGON-1.jpg) |
| 47 | aceite reafirmante para gluteos bootypro | 8,300 | 49,900 | 41,600 | 0.834 | 1/1 | 0.999 | 192 | VERIFIED | precio_bajo | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1876956/1752679978BOOTYPRO -REDISEÑOF_Mesa de trabajo 1 copia 4.png) |
| 48 | san judas tadeo | 9,900 | 59,000 | 49,100 | 0.832 | 1/1 | 0.999 | 196 | VERIFIED | precio_bajo | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1896606/1754867688Captura de pantalla 2025-08-10 174640.png) |
| 49 | set mini palitos x6 snack pincho dinos | 5,900 | 35,900 | 30,000 | 0.836 | 1/1 | 0.999 | 100 | VERIFIED | precio_bajo | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1420039/1730390771chr048.jpg) |
| 50 | sello fechador manual 4 digitos 4mm | 5,900 | 35,900 | 30,000 | 0.836 | 1/1 | 0.999 | 100 | VERIFIED | precio_bajo | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/2073418/177007121241.jpg) |

## 7. Top-50 después (`rank_v2`, solo entregables)

«banda·cubeta·señales»: los tres niveles del orden y, en letras, las señales presentes (V variable, V verificado, P fotos, S stock; «·» ausente).

| rank v2 | título | precio | sugerido | margen COP | margen acotado | margen % | prov./cuentas | P(S≤2) | stock | estado | banda·cubeta·señales | rank v1 | foto |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | reloj joefox metalico hombre dig | 62,000 | 159,900 | 97,900 | 97,900 | 0.612 | 1/1 | 0.999 | 180 | VERIFIED | 5·5·4 VVPS | 787 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/452620/16978427126930399854696_564947102023121900.jpg) |
| 2 | nike air | 78,000 | 160,000 | 82,000 | 82,000 | 0.512 | 1/1 | 0.994 | 293 | PENDING | 5·5·4 VVPS | 5,070 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1831686/1748273660WhatsApp Image 2025-05-26 at 10.03.12 AM (1).jpeg) |
| 3 | camiseta centen + balon fut premium 5 | 68,000 | 200,000 | 132,000 | 132,000 | 0.660 | 1/1 | 0.990 | 49,076 | PENDING | 5·5·4 VVPS | 5,136 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1645434/1738083270WhatsApp Image 2025-01-27 at 9.01.21 PM.jpeg) |
| 4 | vibrador conejo barry recargable | 67,600 | 174,000 | 106,400 | 106,400 | 0.611 | 1/1 | 0.999 | 66 | VERIFIED | 5·5·3 VVP· | 839 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/75964/17030220411703022041B-MG15.png) |
| 5 | lipoblue boost | 65,000 | 150,000 | 85,000 | 85,000 | 0.567 | 1/1 | 0.999 | 880 | VERIFIED | 5·5·3 ·VPS | 1,030 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/109525/17023905541702390554m.png) |
| 6 | asador tipo barril pequeño en acero inox | 500,000 | 625,000 | 125,000 | 125,000 | 0.200 | 1/1 | 0.999 | 119 | VERIFIED | 5·5·3 ·VPS | 4,194 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/395371/17018714011701871401414F98D8-9864-4B8E-91A7-078BAA1234C1.png) |
| 7 | reloj joefox rin giratorio | 75,000 | 159,900 | 84,900 | 84,900 | 0.531 | 1/1 | 0.999 | 4 | VERIFIED | 5·5·3 VVP· | 1,571 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/417523/1727708257JR2088-6.jpg) |
| 8 | reloj reward metal cronografo | 90,000 | 180,000 | 90,000 | 90,000 | 0.500 | 1/1 | 0.999 | 11 | VERIFIED | 5·5·3 VVP· | 1,975 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/426611/1696517223RD81070L-1.jpg) |
| 9 | k5 reloj matrix + linterna y multiherram | 58,000 | 139,900 | 81,900 | 81,900 | 0.585 | 1/1 | 0.999 | 1 | VERIFIED | 5·5·3 VVP· | 1,160 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/526259/1700935483K-5 -3.jpg) |
| 10 | smarth g force | 190,000 | 280,000 | 90,000 | 90,000 | 0.321 | 1/1 | 0.999 | 148 | VERIFIED | 5·5·3 V·PS | 3,941 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/538171/170144990328ebec45-d45a-4d0f-9ad1-b59bb8d4d1c8.jpeg) |
| 11 | tenis running zoomx vaporfly next 3 | 110,000 | 190,000 | 80,000 | 80,000 | 0.421 | 1/1 | 0.999 | 139 | VERIFIED | 5·5·3 V·PS | 2,705 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/839359/17151802411714105259WhatsApp Image 2024-03-14 at 22.38.20 (2).jpeg) |
| 12 | 2 combo reloj + perfume | 105,000 | 230,000 | 125,000 | 125,000 | 0.543 | 1/1 | 0.999 | 894 | VERIFIED | 5·5·3 V·PS | 1,241 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/903797/17173287704f910af2-175f-44a0-b80d-adbc1ffa0a6c.jpeg) |
| 13 | calzado zapato ortopédico versalles | 64,900 | 640,900 | 576,000 | 142,780 | 0.899 | 1/1 | 0.999 | 88 | VERIFIED | 5·5·3 VVP· | 7 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/918050/1721498495DSC08926-Photoroom (3).jpg) |
| 14 | bota brahma 02 cuero | 98,000 | 190,000 | 92,000 | 92,000 | 0.484 | 1/1 | 0.999 | 13,364 | VERIFIED | 5·5·3 V·PS | 2,130 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/926397/1719421210WhatsApp Image 2023-07-29 at 8.41.00 PM.jpeg) |
| 15 | cepillo de dientes eléctrico sónico | 200,000 | 290,000 | 90,000 | 90,000 | 0.310 | 1/1 | 0.999 | 100 | VERIFIED | 5·5·3 V·PS | 4,102 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1092424/1724121803Subtítulo (5).png) |
| 16 | malumeta hoverboard 8.5 pulgadas | 624,900 | 924,950 | 300,050 | 300,050 | 0.323 | 1/1 | 0.999 | 553 | VERIFIED | 5·5·3 V·PS | 2,561 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1304765/1728057389Violeta.png) |
| 17 | sabana bambú 400 hilos gris oscuro | 175,430 | 303,900 | 128,470 | 128,470 | 0.380 | 1/1 | 0.999 | 190 | VERIFIED | 5·5·3 V·PS | 1,231 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1610372/1747159277SABANAS BAMBO-02.jpg) |
| 18 | combo shilajit electric original | 40,000 | 120,000 | 80,000 | 80,000 | 0.667 | 1/1 | 0.999 | 1,000 | VERIFIED | 5·5·3 V·PS | 449 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1653953/1741877341Shilajit Electric frio Gummies -Photoroom.png) |
| 19 | jeans caballero diesel h8 | 55,000 | 150,000 | 95,000 | 95,000 | 0.633 | 1/1 | 0.999 | 2,246 | VERIFIED | 5·5·3 V·PS | 609 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1662803/1739032324H8 Azul petroleo $65.000D-55M.jpeg) |
| 20 | semi gaban formal grecia | 103,000 | 185,000 | 82,000 | 82,000 | 0.443 | 1/1 | 0.999 | 734 | VERIFIED | 5·5·3 V·PS | 2,319 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1674764/1739795434Grecia Blanco $103.000D-90D.jpg) |
| 21 | trio correa deportiva billetera y llaver | 69,900 | 150,000 | 80,100 | 80,100 | 0.534 | 1/1 | 0.999 | 105 | VERIFIED | 5·5·3 V·PS | 1,409 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1675978/1739831191WhatsApp Image 2025-02-14 at 3.45.58 PM.jpeg) |
| 22 | parasol doble tela varilla metalica 2,6 | 149,900 | 246,900 | 97,000 | 97,000 | 0.393 | 1/1 | 0.999 | 1,718 | VERIFIED | 5·5·3 V·PS | 2,863 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1772477/17456905613.jpg) |
| 23 | silla plegable reclinable gravedad cero | 165,000 | 280,000 | 115,000 | 115,000 | 0.411 | 1/1 | 0.999 | 131 | VERIFIED | 5·5·3 ·VPS | 2,831 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1815708/1746747085silla.png) |
| 24 | casco deportivo motocross enduro bicicle | 274,900 | 357,900 | 83,000 | 83,000 | 0.232 | 1/1 | 0.999 | 900 | VERIFIED | 5·5·3 V·PS | 4,811 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1836801/17487121643.png) |
| 25 | cubrelecho unifaz | 54,394 | 143,311 | 88,917 | 88,917 | 0.620 | 1/1 | 0.999 | 9,999 | VERIFIED | 5·5·3 V·PS | 630 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1851089/1750174510WhatsApp Image 2025-06-17 at 10.30.10 AM.jpeg) |
| 26 | reposabrazos ajustable giratorio 360 | 90,000 | 180,000 | 90,000 | 90,000 | 0.500 | 1/1 | 0.999 | 298 | VERIFIED | 5·5·3 ·VPS | 1,687 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1865679/1779903302MVPLUS-13.jpg) |
| 27 | calzado enfermería fit 030 | 84,000 | 180,000 | 96,000 | 96,000 | 0.533 | 1/1 | 0.999 | 599 | VERIFIED | 5·5·3 V·PS | 1,340 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1896649/1754874110_MG_5748_4.jpg) |
| 28 | combo reloj casio edifice + perfume gold | 120,000 | 200,000 | 80,000 | 80,000 | 0.400 | 1/1 | 0.999 | 983 | VERIFIED | 5·5·3 V·PS | 2,827 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1918790/1757168632IMG-20250906-WA0037.jpg) |
| 29 | billetera cuero castell trama | 38,000 | 135,600 | 97,600 | 83,600 | 0.720 | 1/1 | 0.999 | 148 | VERIFIED | 5·5·3 V·PS | 10 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1943702/1759204332IMG_4747.JPG) |
| 30 | combo relax 3 only vital relax + valeria | 45,000 | 139,000 | 94,000 | 94,000 | 0.676 | 1/1 | 0.999 | 100 | VERIFIED | 5·5·3 ·VPS | 464 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/2117344/1774566290dropi (14).png) |
| 31 | colageno con citrato madre pag 2 lleve 3 | 89,700 | 170,000 | 80,300 | 80,300 | 0.472 | 1/1 | 0.999 | 1,999 | VERIFIED | 5·5·3 ·VPS | 1,973 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/2141712/1777513459AGUE 2.jpg) |
| 32 | reloj kairos dama pulso en acero | 97,580 | 225,000 | 127,420 | 127,420 | 0.566 | 1/1 | 0.999 | 285 | PENDING | 5·5·3 V·PS | 1,265 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/349276/17018766791701876679AS157-001.png) |
| 33 | moto control remoto bateria recargable | 100,000 | 180,000 | 80,000 | 80,000 | 0.444 | 1/1 | 0.999 | 100 | PENDING | 5·5·3 ·VPS | 2,763 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/102197/17023916431702391643D_NQ_NP_742996-MCO47905095331_102021-O.jpeg) |
| 34 | camiseta polo ralph lauren pack x 5 | 140,000 | 280,000 | 140,000 | 140,000 | 0.500 | 1/1 | 0.999 | 2,698 | PENDING | 5·5·3 V·PS | 1,942 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/733064/171146921672368020_5 IMAGENES.webp) |
| 35 | polo lacoste pack x3 | 84,000 | 185,000 | 101,000 | 101,000 | 0.546 | 1/1 | 0.999 | 2,134 | PENDING | 5·5·3 V·PS | 1,393 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/878494/17163974081714055074WhatsApp Image 2024-04-25 at 9.06.53 AM.jpeg) |
| 36 | chocolatera portátil 4 en 1 eléctrica | 152,000 | 300,000 | 148,000 | 148,000 | 0.493 | 1/1 | 0.999 | 199 | PENDING | 5·5·3 ·VPS | 2,142 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1939016/1758896025chocolatera.png) |
| 37 | camisa manga largat85b clasic black days | 38,000 | 129,000 | 91,000 | 83,600 | 0.705 | 1/1 | 0.999 | 6,915 | PENDING | 5·5·3 V·PS | 403 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1608005/1763130987T85B $62000-49M        LILA_black_days (1).png) |
| 38 | patines en linea kit roller skate fucsia | 319,900 | 419,900 | 100,000 | 100,000 | 0.238 | 1/1 | 0.997 | 146 | PENDING | 5·5·3 V·PS | 6,308 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1034431/1722527498PhotoRoom_20231217_165512.jpg) |
| 39 | consola de juegos portátil retro | 210,000 | 420,000 | 210,000 | 210,000 | 0.500 | 1/1 | 0.997 | 200 | PENDING | 5·5·3 ·VPS | 3,376 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/2004995/1764015079consola.png) |
| 40 | estimulador hitachi curvo g-spot | 99,900 | 225,000 | 125,100 | 125,100 | 0.556 | 1/1 | 0.996 | 124 | PENDING | 5·5·3 VV·S | 3,211 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/75941/17030220461703022046B-MG8.png) |
| 41 | tenis marsella | 80,000 | 169,000 | 89,000 | 89,000 | 0.527 | 1/1 | 0.996 | 23,100 | PENDING | 5·5·3 V·PS | 3,326 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/2093128/1771968438RIM7285.jpg) |
| 42 | bolso para dama 20241 | 67,000 | 150,000 | 83,000 | 83,000 | 0.553 | 1/1 | 0.996 | 115 | PENDING | 5·5·3 V·PS | 3,460 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/851403/1715341381_CHO0812.jpg) |
| 43 | reloj rolex daytona automatico | 100,000 | 195,000 | 95,000 | 95,000 | 0.487 | 1/1 | 0.994 | 203 | PENDING | 5·5·3 V·PS | 5,499 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1921963/1757529142WhatsApp Image 2025-08-27 at 12.17.47 PM.jpeg) |
| 44 | reloj cartier esqueleto | 63,000 | 160,000 | 97,000 | 97,000 | 0.606 | 1/1 | 0.993 | 490 | PENDING | 5·5·3 V·PS | 4,169 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1920968/1757448034WhatsApp Image 2025-09-04 at 12.48.06 PM (1) (1).jpeg) |
| 45 | marcadores vinilo x9 punta plana | 131,139 | 211,900 | 80,761 | 80,761 | 0.381 | 1/1 | 0.999 | 20 | VERIFIED | 5·5·2 ·VP· | 3,281 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/77835/17030217321703021732Marcadores De Vinilo X9 Punta Plana 30 Mm Globos Vidrio ET564 1.jpg) |
| 46 | chaqueta champion en gamuza para hombre | 90,990 | 199,990 | 109,000 | 109,000 | 0.545 | 1/1 | 0.999 | 400 | VERIFIED | 5·5·2 V··S | 1,260 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/83405/1703019248170301924815.png) |
| 47 | reto de 30 días nivel 1 banda + lazo | 85,000 | 200,000 | 115,000 | 115,000 | 0.575 | 1/1 | 0.999 | 49 | VERIFIED | 5·5·2 ·VP· | 1,102 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/98208/17023925301702392530WhatsApp Image 2022-10-13 at 12.35.23 PM.jpeg) |
| 48 | camion montable truck andadera | 114,312 | 230,900 | 116,588 | 116,588 | 0.505 | 1/1 | 0.999 | 99 | VERIFIED | 5·5·2 ·VP· | 1,698 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/563029/1702668045Camión Montable Truck Andadera Juguete Infantil Niñas PF960-2 1.jpg) |
| 49 | camas para perro y gato anti-estres m | 163,750 | 244,000 | 80,250 | 80,250 | 0.332 | 1/1 | 0.999 | 1,847 | VERIFIED | 5·5·2 ··PS | 2,366 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/670711/1748526356M (3).png) |
| 50 | argollas diamante rosa | 65,000 | 150,000 | 85,000 | 85,000 | 0.567 | 1/1 | 0.999 | 300 | VERIFIED | 5·5·2 ··PS | 1,086 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/729276/17111285082.png) |

## 9. Todos los builds con candidatos

La misma compuerta sobre cada build (listados de hoy).

| build | candidatos | entregables | top-50 v1 que pasan | listing_kind | precio_bajo | margen_bajo | margen_desconocido | sin_stock | titulo_generico | sin_foto |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| cv2.1 | 13,427 | 7,069 | 6/50 | 0 | 2,802 | 2,834 | 684 | 3 | 776 | 272 |
| cv2.1-nj | 13,290 | 6,990 | 13/50 | 0 | 2,786 | 2,799 | 677 | 3 | 772 | 272 |
| cv2.2 | 16,961 | 9,231 | 8/50 | 0 | 3,271 | 3,444 | 894 | 3 | 952 | 314 |
| cv2.3 | 16,961 | 9,231 | 8/50 | 0 | 3,271 | 3,444 | 894 | 3 | 952 | 314 |
| cv2.4-lab | 30,454 | 14,425 | 6/50 | 5 | 5,659 | 6,401 | 1,872 | 7 | 1,761 | 4,141 |
| cv2.4-lab-v1 | 27,479 | 12,764 | 9/50 | 4 | 5,151 | 5,803 | 1,679 | 6 | 1,578 | 4,108 |

_Tiempo: 18.1 s._
