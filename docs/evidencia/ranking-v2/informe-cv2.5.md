# ranking-v2 sobre `cv2.5`: compuerta de valor y orden

- Generado: 2026-09-25 21:28 (hora local) por `scripts/ranking_report.py` (rama `desarrollo`, commit `681d1ed`; BD `mse_dev` en localhost:5434).
- Comando: `py scripts/ranking_report.py --build cv2.5 --top 50 --out <este archivo>`.
- Solo lectura: la compuerta y el orden se calculan en memoria con `RANKINGS['ranking-v2']` de `saturation_engine/services/winners_v2/ranking.py`. Precios, stock, fotos y proveedores son los de los listados **de hoy** en `products` (el loader los actualiza), no los del momento del build.
- Candidatos del build (`is_candidate`, orden v1 `rank`): **51,298**.

## 1. Referencia del catálogo

Listados activos `PRODUCT` con precio de venta y sugerido ≥ 1,000 COP: 139,207. Cociente sugerido / venta (lo que el proveedor sugiere cobrar sobre lo que cobra al dropshipper):

| percentil | p5 | p10 | p25 | p50 | p75 | p90 | p95 | p99 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| sugerido / venta | 1 | 1.071 | 1.250 | 1.556 | 2 | 2.609 | 3.196 | 5.050 |

- **p25 = 1.250** → margen relativo 0.200: el umbral `margin_rel_min = 0.20` excluye el cuartil inferior del catálogo.
- **p95 = 3.196** → `markup_cap = 3.2`: el sugerido se cree hasta 3.2 × el precio del proveedor para el margen acotado.

Proveedores: 7,104; `user_verified` = sí en 242. Planes más frecuentes:

| plan | proveedores |
|---|---:|
| SUPPLIER PREMIUM | 6,924 |
| Plan1000 | 98 |
| SUPPLIER AUTO FILL | 12 |
| Plan3000 | 9 |
| GGP PREMIUM | 8 |
| Plan2000 | 6 |

Productos sin `hygiene_version` (su `listing_kind` nunca se clasificó): 14,183 de 149,672.

## 2. Distribución de los candidatos de `cv2.5`

Tres grupos: los **50 primeros** por el `rank` v1, **todos** los candidatos y el **grupo de valor** (precio de venta ≥ 30,000 COP y margen relativo ≥ 0.40). Porcentajes sobre cada grupo. Precios: mediana de los listados vendibles del clúster; margen relativo = `margin_est` (mediana de (sugerido − venta) / sugerido, precios < 1,000 y márgenes > 0.90 descartados); stock = `warehouse_product[].stock` + `variations[].stock`; fotos = filas de `product_images` (1 si solo hay la URL principal).

| variable | top-50 v1 | todos | grupo de valor | entregables ranking-v2 |
|---|---:|---:|---:|---:|
| n | 50 | 51,298 | 8,827 | 24,791 |
| listado representativo `PRODUCT` | 100.0 % (50) | 100.0 % (51,298) | 100.0 % (8,827) | 100.0 % (24,791) |
| precio de venta (proveedor) p10 / p20 / p50 / p90 | 2,426 / 2,500 / 8,000 / 20,400 | 10,900 / 16,900 / 38,500 / 130,000 | 31,900 / 35,000 / 50,000 / 94,000 | 20,000 / 25,000 / 43,000 / 119,900 |
| precio sugerido p50 | 59,900 | 65,000 | 100,000 | 79,000 |
| sugerido / venta p50 | 8.864 | 1.538 | 1.933 | 1.667 |
| sugerido / venta > 3.2 (p95 del catálogo) | 98.0 % (49) | 5.3 % (2,714) | 1.9 % (168) | 3.0 % (742) |
| margen relativo p50 | 0.887 | 0.350 | 0.482 | 0.400 |
| margen relativo < 0.20 | 0.0 % (0) | 22.7 % (11,662) | 0.0 % (0) | 0.0 % (0) |
| sin precio sugerido plausible | 0.0 % (0) | 8.8 % (4,524) | 0.0 % (0) | 0.0 % (0) |
| margen absoluto p50 (COP) | 50,950 | 20,980 | 53,000 | 31,000 |
| margen acotado p50 / p95 (COP, sugerido ≤ 3.2 × venta) | 17,600 / 60,929 | 20,000 / 80,000 | 53,000 / 107,630 | 31,000 / 92,000 |
| stock total p50 | 489 | 132 | 194 | 116 |
| stock total = 0 | 0.0 % (0) | 0.0 % (8) | 0.0 % (1) | 0.0 % (0) |
| stock total ≥ 100 | 90.0 % (45) | 70.2 % (36,028) | 74.9 % (6,610) | 71.1 % (17,626) |
| VARIABLE | 20.0 % (10) | 22.0 % (11,303) | 25.8 % (2,274) | 20.0 % (4,968) |
| VARIABLE con ≥ 2 variaciones | 20.0 % (10) | 21.1 % (10,832) | 25.0 % (2,205) | 19.3 % (4,780) |
| COMBO | 0.0 % (0) | 0.0 % (2) | 0.0 % (0) | 0.0 % (0) |
| proveedor «SUPPLIER PREMIUM» | 94.0 % (47) | 98.3 % (50,411) | 96.8 % (8,548) | 97.7 % (24,223) |
| proveedor `user_verified` | 6.0 % (3) | 15.4 % (7,891) | 12.1 % (1,071) | 14.7 % (3,649) |
| fotos p50 | 1 | 1 | 1 | 1 |
| ≥ 3 fotos | 6.0 % (3) | 10.4 % (5,357) | 10.3 % (913) | 11.2 % (2,771) |
| foto comprobada (hash OK hoy, o embedding sin descargas fallidas) | 100.0 % (50) | 92.9 % (47,654) | 93.5 % (8,251) | 93.8 % (23,263) |
| sin foto o foto rota | 0.0 % (0) | 2.2 % (1,149) | 1.1 % (101) | 0.0 % (0) |
| palabras informativas del título p50 | 3 | 3 | 3 | 4 |
| título ≤ 1 palabra informativa | 10.0 % (5) | 7.0 % (3,574) | 12.8 % (1,129) | 0.0 % (0) |
| título ≤ 2 palabras informativas | 34.0 % (17) | 24.9 % (12,753) | 31.7 % (2,794) | 18.5 % (4,594) |
| longitud del título p50 (caracteres) | 26 | 29 | 27 | 30 |
| con concepto (`product_concepts`) | 10.0 % (5) | 14.0 % (7,201) | 15.8 % (1,399) | 15.6 % (3,863) |
| concepto «no vendible» | 0.0 % (0) | 0.2 % (126) | 0.3 % (28) | 0.2 % (56) |
| 1 listado vendible | 78.0 % (39) | 92.6 % (47,478) | 91.1 % (8,042) | 92.5 % (22,940) |
| 1 proveedor (`n_suppliers` del build) | 100.0 % (50) | 97.7 % (50,142) | 97.4 % (8,594) | 97.2 % (24,108) |
| más cuentas que identidades (sg-v1) | 12.0 % (6) | 0.8 % (414) | 1.7 % (150) | 1.2 % (293) |
| P(S ≤ 2) p50 | 0.999 | 0.997 | 0.997 | 0.997 |
| VERIFIED | 96.0 % (48) | 42.2 % (21,665) | 42.9 % (3,783) | 40.8 % (10,109) |
| product_id p50 (antigüedad) | 1,708,808 | 1,883,394 | 1,774,242 | 1,841,337 |

## 3. Qué tienen en común los primeros de v1

- **Sugerido inflado:** mediana sugerido / venta = 8.86 en el top-50 frente a 1.54 en todos los candidatos; 49 de 50 están por encima del p95 del catálogo (3.20) y 44 por encima del p99 (5.05). El `winner_score` v1 suma 0.02 · margen relativo; con `P(S ≤ 2)` en su techo (0.9995) para miles de candidatos, ese término decide el orden, y el margen relativo más alto lo tienen los artículos baratos con un sugerido de 6–10 × (H-260).
- **Baratos:** precio de venta p50 = 8,000 COP (todos: 38,500; grupo de valor: 50,000).
- **Listados únicos:** 39 de 50 con un solo listado vendible y 50 con un solo proveedor (H-214).
- **Pasan la compuerta:** 6 de 50.
- **Frente al grupo de valor** (8,827): margen acotado p50 17,600 COP frente a 53,000; sugerido / venta p50 8.86 frente a 1.93. En señales de listado el top-50 no es peor: VARIABLE 20.0 % (10) frente a 25.8 % (2,274), ≥ 3 fotos 6.0 % (3) frente a 10.3 % (913), VERIFIED 96.0 % (48) frente a 42.9 % (3,783). Lo que los separa es el valor por venta (precio y margen real), no la calidad del listado.

## 4. Compuerta de valor

Umbrales (`ranking-v2`): `{"listing_kinds": ["PRODUCT"], "sale_price_min_cop": 17000.0, "margin_rel_min": 0.2, "require_stock": true, "generic_title_max_tokens": 1, "require_photo": true}`.

| regla | excluye (con otras) | excluye solo ella |
|---|---:|---:|
| `listing_kind` (listado que no es PRODUCT) | 0 | 0 |
| `precio_bajo` (precio del proveedor bajo) | 10,350 | 7,485 |
| `margen_bajo` (margen relativo bajo) | 11,662 | 8,709 |
| `margen_desconocido` (sin precio sugerido plausible) | 4,524 | 3,563 |
| `sin_stock` (sin stock en ningún listado) | 8 | 3 |
| `titulo_generico` (título genérico) | 3,574 | 1,913 |
| `sin_foto` (sin foto válida) | 1,149 | 419 |

**Entregables: 24,791 de 51,298 candidatos (48.3 %).**

### 4.1 Sensibilidad de los umbrales

Cada fila cambia **un** umbral y deja los demás en su valor de `ranking-v2`; «excluidos por la regla» cuenta los candidatos que esa regla excluye (con cualquier otra), «entregables» el total que pasa la compuerta.

| umbral | excluidos por la regla | solo por la regla | entregables |
|---|---:|---:|---:|
| `sale_price_min_cop` = 10000 | 4,290 | 2,940 | 29,336 |
| `sale_price_min_cop` = 15000 | 8,168 | 5,780 | 26,496 |
| `sale_price_min_cop` = 17000 ← ranking-v2 | 10,350 | 7,485 | 24,791 |
| `sale_price_min_cop` = 20000 | 13,003 | 9,380 | 22,896 |
| `sale_price_min_cop` = 30000 | 20,435 | 14,593 | 17,683 |
| `margin_rel_min` = 0.1 | 6,811 | 4,788 | 28,712 |
| `margin_rel_min` = 0.15 | 9,028 | 6,575 | 26,925 |
| `margin_rel_min` = 0.2 ← ranking-v2 | 11,662 | 8,709 | 24,791 |
| `margin_rel_min` = 0.3 | 18,976 | 14,921 | 18,579 |
| `margin_rel_min` = 0.4 | 26,637 | 20,722 | 12,778 |
| `generic_title_max_tokens` = 0 | 357 | 64 | 26,640 |
| `generic_title_max_tokens` = 1 ← ranking-v2 | 3,574 | 1,913 | 24,791 |
| `generic_title_max_tokens` = 2 | 12,753 | 6,507 | 20,197 |
| `generic_title_max_tokens` = 3 | 26,665 | 13,595 | 13,109 |

### 4.2 Títulos que excluiría la regla de título (muestra con semilla)

Candidatos que **solo** la regla de título excluiría con `generic_title_max_tokens = 2` (la propuesta del encargo), por número de palabras informativas; muestra aleatoria con semilla 20260925. Sirve para leer a mano (D-232) si «2 palabras» significa «genérico».

- **0 palabras** (64 candidatos): «sb 2»; «ns»; «sin»; «y2451»; «sk 3000»; «t3009»; «ref 8002»; «680»; «j403»; «ref 5011»; «fs 280»; «pp»; «d-900»; «ns»; «e153»; «[número]»; «t7047»; «p7023»; «f05 n ma-n b b»; «500 ml»; «b12 100 ml original»; «v601»; «gz-60»; «a617»; «ly pt»; «promocion 3x150»; «a1070»; «120 ml»; «ns»; «ns»

- **1 palabras** (1,849 candidatos): «vitamina c»; «laterales ns 125»; «pleasure»; «zapato»; «super ashwagandha»; «bendito 7»; «bombshell»; «elfante 11»; «limpiador 3 en 1»; «cristo 06»; «linterna a76»; «cristo 09»; «bikini 2 piezas»; «termo 80158»; «mayor»; «ortopédico»; «flores 04»; «morral»; «cupula nx 190»; «hoodie ch»; «producto caseteja»; «amarilla»; «referencia seleccionada 09»; «religioso w 022»; «cupula mt 09»; «cintuflex»; «perro 117»; «ultrafit x 2d»; «blusa 2 en 1»; «bilax x1000»

- **2 palabras** (4,594 candidatos): «hoyadora stihl»; «elefante lienzo 10»; «pop electronico»; «bota valen»; «masajeador portatil»; «llamador de angeles»; «pantaloneta boxeadora»; «puma park»; «brhama clasica»; «combo cyber»; «mle rosado»; «bota estrella»; «ducha anal»; «5 sandalias surtidas»; «cleuture apparel»; «ginseng workout»; «porta electrodo de 800a 36v»; «burn xt x 60 cap»; «proyector p40 max»; «hustle gorilla»; «2x1 gua pet»; «ducha castillo»; «rascador de sofa»; «caballos lienzo 20»; «stilling cream»; «sagrada familia l 05»; «vibrador icyhot»; «creatina crew»; «mica huevo»; «humificador con gato»

## 5. Orden `winner_score_v2`

`winner_score_v2 = banda + cubeta_margen / 10 + señales / 100 + fracción_margen / 10⁴` (lexicográfico, `docs/winners-v2.md` §12). Banda 5…1 = lfdr ≤ 0.01, 0.02, 0.05, 0.10, 0.20; cubeta 0…5 = margen acotado ≥ 5k, 10k, 20k, 40k, 80k COP; señales 0…4 = VARIABLE con ≥ 2 variaciones (Va), proveedor verificado (Ve), ≥ 3 fotos (Fo), stock ≥ 100 (St). Empates: P(S ≤ 2), luego el `product_id` más antiguo.

| banda | entregables |
|---|---:|
| 5 | 14,356 |
| 4 | 1,631 |
| 3 | 3,328 |
| 2 | 2,914 |
| 1 | 2,562 |

| cubeta de margen | entregables |
|---|---:|
| 5 | 1,949 |
| 4 | 7,627 |
| 3 | 10,274 |
| 2 | 3,811 |
| 1 | 1,108 |
| 0 | 22 |

| señales | entregables |
|---|---:|
| 4 | 83 |
| 3 | 976 |
| 2 | 6,268 |
| 1 | 13,030 |
| 0 | 4,434 |

| señal | entregables con la señal |
|---|---:|
| variable | 4,780 |
| verified_supplier | 3,649 |
| photos | 2,771 |
| stock | 17,626 |

Empates de puntaje resueltos por el desempate: 19,651 de 24,791.

Coinciden 0 clústeres entre el top-50 v1 y el top-50 v2.

## 6. Top-50 antes (orden v1 `rank`)

«prov./cuentas» = identidades `sg-v1` / cuentas entre los listados vendibles de hoy; «compuerta» = reglas que lo excluyen (o «pasa»).

| rank v1 | título | precio | sugerido | margen COP | margen % | prov./cuentas | P(S≤2) | stock | estado | compuerta | rank v2 | foto |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | prueba 2 duplicación | 5,000 | 50,000 | 45,000 | 0.900 | 1/1 | 0.999 | 200 | VERIFIED | precio_bajo | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/704185/1710249352Dise%C3%B1o%20sin%20t%C3%ADtulo.png) |
| 2 | audifonos manoslibres speed song sg 151 | 3,000 | 25,000 | 22,000 | 0.883 | 1/2 | 0.999 | 556 | VERIFIED | precio_bajo | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1903648/1755793385Audifonos%20Alambricos%20Sg-151%20colores.webp) |
| 3 | shilajit gomas envase de 30 und | 15,000 | 90,000 | 75,000 | 0.833 | 1/2 | 0.999 | 6,016 | VERIFIED | precio_bajo | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1685109/1745418299Shilajit%20Oso%20Gomitass%20-Photoroom.jpg) |
| 4 | oro liquido capilar 60ml dropi cup | 12,200 | 69,900 | 57,700 | 0.825 | 1/1 | 0.999 | 10,000 | VERIFIED | precio_bajo | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/2150948/17788736401778773040WhatsApp%20Image%202026-05-14%20at%2009.37.01-dropicup.png) |
| 5 | pulmosan hereda helix + propoleo 120ml | 12,000 | 70,000 | 58,000 | 0.829 | 1/2 | 0.999 | 200 | VERIFIED | precio_bajo | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/2195067/1783447900Pilmosan%20miel%201%20%281%29.jpg) |
| 6 | concha vitafer bolsa | 1,500 | 15,000 | 13,500 | 0.900 | 1/1 | 0.999 | 10,000 | VERIFIED | precio_bajo | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1992222/1783094070principal%202.jpeg) |
| 7 | bestia negra megaoferta max | 8,000 | 79,900 | 71,900 | 0.900 | 1/1 | 0.999 | 99,542 | VERIFIED | precio_bajo | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/2100707/1772743902WhatsApp%20Image%202026-01-30%20at%202.16.08%20PM%20%281%29.jpeg) |
| 8 | shilajit de ashwaganda y proteinavegan | 25,000 | 89,900 | 64,900 | 0.722 | 1/2 | 0.999 | 8,950 | VERIFIED | pasa | 3,160 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1904638/175588376718234.jpg) |
| 9 | retardante multi orgams crema | 6,000 | 55,000 | 49,000 | 0.891 | 1/1 | 0.999 | 10,000 | VERIFIED | precio_bajo | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/2234061/4eb112f8-2bd5-4d80-8885-db0abcc885ce.png) |
| 10 | pin de uñas | 2,500 | 25,000 | 22,500 | 0.900 | 1/1 | 0.999 | 1,308 | VERIFIED | precio_bajo | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/950286/1720455678WhatsApp%20Image%202024-07-08%20at%2011.20.50%20AM.jpeg) |
| 11 | mini bag bandolera la cartera | 10,000 | 99,900 | 89,900 | 0.900 | 1/1 | 0.999 | 500 | VERIFIED | precio_bajo | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/2077133/1770390782Captura%20de%20pantalla%202026-02-06%20101119.png) |
| 12 | inositol ascient x 120 cap | 24,000 | 68,990 | 44,990 | 0.652 | 1/4 | 0.999 | 12,000 | VERIFIED | pasa | 4,016 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/2256984/c8530167-9f93-4be2-89b5-91b53bc88af3.png) |
| 13 | royal-winter-cap | 10,000 | 89,900 | 79,900 | 0.889 | 1/1 | 0.999 | 1,988 | VERIFIED | precio_bajo | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1934189/1758569371WhatsApp%20Image%202025-09-18%20at%2012.20.46%20AM.jpeg) |
| 14 | repolarizador | 6,000 | 59,900 | 53,900 | 0.900 | 1/1 | 0.999 | 240 | VERIFIED | precio_bajo, titulo_generico | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1246116/1727285926REPO.PNG) |
| 15 | pines de uñas | 2,500 | 25,000 | 22,500 | 0.900 | 1/1 | 0.999 | 157 | VERIFIED | precio_bajo | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/954249/1720473971WhatsApp%20Image%202024-07-08%20at%204.22.24%20PM.jpeg) |
| 16 | melina emper | 29,900 | 290,000 | 260,100 | 0.897 | 1/1 | 0.999 | 261 | VERIFIED | pasa | 1,485 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/2187873/1782534206magnific__sigue-las-instrucciones-del-escena-5-producto-pack__74862.png) |
| 17 | kings queens ethos amaran parfums | 29,900 | 290,000 | 260,100 | 0.897 | 1/1 | 0.999 | 253 | VERIFIED | pasa | 1,483 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/2187849/1782532067magnific__sigue-las-instrucciones-del-escena-5-producto-reco__74727.png) |
| 18 | micado intense pour femme amaran | 29,900 | 290,000 | 260,100 | 0.897 | 1/1 | 0.999 | 199 | VERIFIED | pasa | 1,484 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/2187853/1782532547magnific__sigue-las-instrucciones-del-escena-3-portada-catlo__74765.png) |
| 19 | pines de uñas | 2,500 | 25,000 | 22,500 | 0.900 | 1/1 | 0.999 | 110 | VERIFIED | precio_bajo | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/954008/1720473292WhatsApp%20Image%202024-07-08%20at%204.14.29%20PM.jpeg) |
| 20 | super removedor de uñas | 1,000 | 10,000 | 9,000 | 0.900 | 1/1 | 0.999 | 100 | VERIFIED | precio_bajo | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/2036247/1768409406image%20%282%29.png) |
| 21 | esfero encauchetado dinosaurio | 2,500 | 23,000 | 20,500 | 0.891 | 1/1 | 0.999 | 450 | VERIFIED | precio_bajo | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1675228/1739827742lapicerococodriloTINTAGEL_2.webp) |
| 22 | compra mayorista labiales vitamina e | 10,000 | 100,000 | 90,000 | 0.900 | 1/1 | 0.999 | 83 | VERIFIED | precio_bajo | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/792335/1729704563IMG_5579.jpeg) |
| 23 | mantequilla alisadora keraloe organica | 8,000 | 69,900 | 61,900 | 0.886 | 1/1 | 0.999 | 987 | VERIFIED | precio_bajo | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1033553/1722480848KERALOE%201.jpg) |
| 24 | lipo mounj suplemento para adelgazar | 15,000 | 129,000 | 114,000 | 0.884 | 1/1 | 0.999 | 1,228 | VERIFIED | precio_bajo | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/2019133/17695292562.png) |
| 25 | vistaplus | 15,000 | 129,000 | 114,000 | 0.884 | 1/1 | 0.999 | 1,070 | VERIFIED | precio_bajo, titulo_generico | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/2054581/1769523370VS-PLS%20-%201%20FRASCO.png) |
| 26 | crema victoria de coco | 8,500 | 85,000 | 76,500 | 0.900 | 1/1 | 0.999 | 49 | VERIFIED | precio_bajo | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1320881/172832999252e0f0e97d09fdbf936a5be6b789735f.webp) |
| 27 | mocasin cuero | 10,000 | 99,000 | 89,000 | 0.899 | 1/1 | 0.999 | 54 | VERIFIED | precio_bajo | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/730548/1717002318Mocasines.jpeg) |
| 28 | rompe chiquito jarabe potenciador | 15,000 | 65,000 | 50,000 | 0.769 | 1/1 | 0.999 | 20,000 | VERIFIED | precio_bajo | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/2233645/1bc1ff8a-17b7-4d34-a0b1-3fdce314b9a8.png) |
| 29 | tajalapiz figura zanahoria | 2,500 | 23,000 | 20,500 | 0.891 | 1/1 | 0.999 | 200 | VERIFIED | precio_bajo | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1675286/1741718552Imagen%20de%20WhatsApp%202025-03-11%20a%20las%2013.39.21_cac7f320.jpg) |
| 30 | kit x3 quita manchas multifuncional | 6,500 | 49,900 | 43,400 | 0.870 | 1/1 | 0.999 | 11,111 | VERIFIED | precio_bajo | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1664442/1739195356th%20gloria%20002.jpeg) |
| 31 | spray endurecedor hombre | 6,500 | 49,999 | 43,499 | 0.870 | 1/1 | 0.999 | 9,532 | VERIFIED | precio_bajo | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1733241/1743013393WhatsAppVideo2025-03-26at1.16.15PM-ezgif.com-video-to-gif-converter.gif) |
| 32 | iq biology | 19,000 | 180,000 | 161,000 | 0.894 | 1/1 | 0.999 | 100 | VERIFIED | titulo_generico | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1926626/1758031360Plantilla%20productos%20LIFE%20-%202025-09-16T085637.351.png) |
| 33 | concentrado de rabano 400 ml | 13,000 | 126,000 | 113,000 | 0.897 | 1/1 | 0.999 | 64 | VERIFIED | precio_bajo | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1776386/1745968799rabano-sistema-hepatico-y-renal-400ml-nutrysalud-store-780170925.jpg) |
| 34 | caja blanca envios | 2,800 | 25,000 | 22,200 | 0.888 | 1/1 | 0.999 | 286 | VERIFIED | precio_bajo | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/2072949/1770051022WhatsApp%20Image%202026-02-02%20at%2011.31.34%20AM%20%283%29.jpeg) |
| 35 | roll on purpura x 1 | 7,000 | 59,900 | 52,900 | 0.883 | 1/1 | 0.999 | 480 | VERIFIED | precio_bajo | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/874928/1716307859ROLL%20ON%20PURPURA%20.png) |
| 36 | sobre lubricante sexual caliente 5g unid | 11,200 | 44,900 | 33,700 | 0.765 | 1/1 | 0.999 | 19,999 | VERIFIED | precio_bajo | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1825353/1747669919image-tool-lambda.webp) |
| 37 | tinta | 2,500 | 25,000 | 22,500 | 0.900 | 1/1 | 0.999 | 1,392 | PENDING | precio_bajo, titulo_generico | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/981596/1721148807TINTA.jpeg) |
| 38 | crema 7 aceites pides 1 llevas 2 | 8,000 | 59,900 | 51,900 | 0.866 | 1/1 | 0.999 | 9,158 | VERIFIED | precio_bajo | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1368676/1729350349%C2%A1Mira%20mi%20nuevo%20dise%C3%B1o%20hecho%20en%20Canva!%20%2829%29.png) |
| 39 | pin de uñas | 3,500 | 30,000 | 26,500 | 0.883 | 1/1 | 0.999 | 324 | VERIFIED | precio_bajo | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/949794/1720454510WhatsApp%20Image%202024-07-08%20at%2011.01.34%20AM.jpeg) |
| 40 | pin de uñas | 3,500 | 30,000 | 26,500 | 0.883 | 1/1 | 0.999 | 299 | VERIFIED | precio_bajo | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/949627/1720453867WhatsApp%20Image%202024-07-08%20at%2010.47.34%20AM.jpeg) |
| 41 | holder celular stand | 3,000 | 25,000 | 22,000 | 0.880 | 1/1 | 0.999 | 400 | VERIFIED | precio_bajo | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1645463/1738085192Imagen%20de%20WhatsApp%202025-01-25%20a%20las%2013.19.03_dfcecf85.jpg) |
| 42 | candela encendedor golpe con linterna x1 | 2,500 | 22,000 | 19,500 | 0.886 | 1/1 | 0.999 | 120 | VERIFIED | precio_bajo | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/824937/17736923041%2818%29.png) |
| 43 | cable de carga y datos fly | 1,765 | 15,000 | 13,235 | 0.882 | 1/1 | 0.999 | 250 | VERIFIED | precio_bajo | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/2265314/7b36e183-d649-44f9-85b3-4f8c2c0b95d1.png) |
| 44 | privadoo | 10,000 | 99,900 | 89,900 | 0.900 | 1/1 | 0.999 | 1,932 | PENDING | precio_bajo, titulo_generico | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1616448/17362652266.png) |
| 45 | muñeco godzilla articulado figura 3d fot | 11,000 | 90,000 | 79,000 | 0.878 | 1/1 | 0.999 | 500 | VERIFIED | precio_bajo | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/2032928/1767892471GODZILLA%201.jpg) |
| 46 | case funda protectora silicona para audí | 4,550 | 40,000 | 35,450 | 0.886 | 1/1 | 0.999 | 100 | VERIFIED | precio_bajo | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/84707/170301894317030189431d2af986-9656-4bec-88c7-8009a937c1b3%20%281%29.jpeg) |
| 47 | uro gomitas envase de 60 y obsequio | 20,000 | 84,950 | 64,950 | 0.764 | 1/2 | 0.999 | 4,062 | VERIFIED | pasa | 4,073 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1900055/1764013807URO%20BLACK%20FRIDAY%202.png) |
| 48 | ruana sofia color gris | 12,000 | 120,000 | 108,000 | 0.900 | 1/1 | 0.999 | 5 | VERIFIED | precio_bajo | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/2204328/1784207938Captura%20de%20pantalla%202026-07-16%20081414.png) |
| 49 | caiman mini | 1,000 | 4,500 | 3,500 | 0.766 | 1/1 | 0.999 | 2,198 | VERIFIED | precio_bajo | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1469963/1731509694B4862-3$1.jpg) |
| 50 | brocha angular para maquillaje | 1,000 | 8,000 | 7,000 | 0.875 | 1/1 | 0.999 | 498 | VERIFIED | precio_bajo | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1186469/1726088076CA836$6.jpg) |

## 7. Top-50 después (`rank_v2`, solo entregables)

«banda·cubeta·señales»: los tres niveles del orden y, en letras, las señales presentes (Va VARIABLE con ≥ 2 variaciones, Ve proveedor verificado, Fo ≥ 3 fotos, St stock ≥ 100; «··» ausente).

| rank v2 | título | precio | sugerido | margen COP | margen acotado | margen % | prov./cuentas | P(S≤2) | stock | estado | banda·cubeta·señales | rank v1 | foto |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | lipoblue boost | 65,000 | 150,000 | 85,000 | 85,000 | 0.567 | 1/1 | 0.999 | 880 | VERIFIED | 5·5·3 ··VeFoSt | 3,750 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/109525/17023905531702390553k.png) |
| 2 | reloj kairos dama pulso en acero | 97,580 | 225,000 | 127,420 | 127,420 | 0.566 | 1/1 | 0.999 | 285 | VERIFIED | 5·5·3 Va··FoSt | 3,924 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/349276/17018766791701876679AS157-001.png) |
| 3 | reloj joefox bambu cuero estuch | 55,000 | 170,000 | 115,000 | 115,000 | 0.676 | 1/1 | 0.999 | 338 | VERIFIED | 5·5·3 VaVe··St | 1,514 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/417984/1695994730JB6369-2.jpg) |
| 4 | reloj reward metal cronografo | 90,000 | 180,000 | 90,000 | 90,000 | 0.500 | 1/1 | 0.999 | 11 | VERIFIED | 5·5·3 VaVeFo·· | 7,103 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/426611/1696517223RD81070L-2.jpg) |
| 5 | 1320g reloj joefox ana-dig metalico | 62,000 | 159,900 | 97,900 | 97,900 | 0.612 | 1/1 | 0.999 | 247 | VERIFIED | 5·5·3 VaVe··St | 2,761 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/452523/16978404829876390701718_564957102023141932.jpg) |
| 6 | k5 reloj matrix + linterna y multiherram | 58,000 | 139,900 | 81,900 | 81,900 | 0.585 | 1/1 | 0.999 | 1 | VERIFIED | 5·5·3 VaVeFo·· | 4,148 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/526259/1700935483K5-1.jpg) |
| 7 | smarth g force | 190,000 | 280,000 | 90,000 | 90,000 | 0.321 | 1/1 | 0.999 | 148 | VERIFIED | 5·5·3 Va··FoSt | 14,169 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/538171/1701449903437005dd-f768-4e86-8719-d5e69a3615dd.jpeg) |
| 8 | 2 combo reloj + perfume | 105,000 | 230,000 | 125,000 | 125,000 | 0.543 | 1/1 | 0.999 | 894 | VERIFIED | 5·5·3 Va··FoSt | 4,397 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/903797/17173287705e061a5e-3db8-44f2-8ec2-d499ec6ae3f8.jpeg) |
| 9 | cepillo de dientes eléctrico sónico | 200,000 | 290,000 | 90,000 | 90,000 | 0.310 | 1/1 | 0.999 | 100 | VERIFIED | 5·5·3 Va··FoSt | 14,792 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1092424/1724121803Subt%C3%ADtulo%20%285%29.png) |
| 10 | malumeta hoverboard 8.5 pulgadas | 624,900 | 924,950 | 300,050 | 300,050 | 0.323 | 1/1 | 0.999 | 553 | VERIFIED | 5·5·3 Va··FoSt | 9,266 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1304765/1728057389Violeta.png) |
| 11 | combo shilajit electric original | 40,000 | 120,000 | 80,000 | 80,000 | 0.667 | 1/1 | 0.999 | 999 | VERIFIED | 5·5·3 Va··FoSt | 1,575 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1653953/1741877341Shilajit%20Electric%20frio%20Gummies%20-Photoroom.png) |
| 12 | semi gaban formal grecia | 103,000 | 185,000 | 82,000 | 82,000 | 0.443 | 1/1 | 0.999 | 734 | VERIFIED | 5·5·3 Va··FoSt | 8,376 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1674764/1739795434Grecia%20Blanco%20$103.000D-90D.jpg) |
| 13 | reposabrazos ajustable giratorio 360 | 90,000 | 180,000 | 90,000 | 90,000 | 0.500 | 1/1 | 0.999 | 298 | VERIFIED | 5·5·3 ··VeFoSt | 6,023 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1865679/1779903302ChatGPT%20Image%2027%20may%202026,%2012_28_35%20p.m..png) |
| 14 | calzado enfermería fit 030 | 84,000 | 180,000 | 96,000 | 96,000 | 0.533 | 1/1 | 0.999 | 599 | VERIFIED | 5·5·3 Va··FoSt | 4,716 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1896649/1754874110_MG_5748_4.jpg) |
| 15 | combo reloj casio edifice + perfume gold | 120,000 | 200,000 | 80,000 | 80,000 | 0.400 | 1/1 | 0.999 | 983 | VERIFIED | 5·5·3 Va··FoSt | 10,380 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1918790/1757168854IMG-20250906-WA0035.jpg) |
| 16 | silla de comedor gongga tapizada | 90,000 | 180,000 | 90,000 | 90,000 | 0.500 | 1/1 | 0.999 | 160 | VERIFIED | 5·5·3 VaVe··St | 6,254 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1943832/1759243199silla%20%282%29.png) |
| 17 | tenis running zoomx vaporfly next 3 | 110,000 | 190,000 | 80,000 | 80,000 | 0.421 | 1/1 | 0.999 | 139 | PENDING | 5·5·3 Va··FoSt | 10,717 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/839359/171518024117141052591712274577sin-titulo-1712265726-wr-store-1227621943.jpg) |
| 18 | reloj joefox rin giratorio | 75,000 | 159,900 | 84,900 | 84,900 | 0.531 | 1/1 | 0.999 | 4 | PENDING | 5·5·3 VaVeFo·· | 7,008 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/417523/1695934396JR2088-6.jpg) |
| 19 | cubrelecho unifaz | 54,394 | 143,311 | 88,917 | 88,917 | 0.620 | 1/1 | 0.999 | 9,999 | PENDING | 5·5·3 Va··FoSt | 2,676 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1851089/1751038604WhatsApp%20Image%202025-06-27%20at%2010.33.34%20AM%20%281%29.jpeg) |
| 20 | reloj joefox metalico hombre dig | 62,000 | 159,900 | 97,900 | 97,900 | 0.612 | 1/1 | 0.999 | 90 | PENDING | 5·5·3 VaVeFo·· | 3,773 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/452620/16978427126930399854696_564947102023121900.jpg) |
| 21 | reloj joefox metalico hombre dig | 62,000 | 159,900 | 97,900 | 97,900 | 0.612 | 1/1 | 0.999 | 147 | PENDING | 5·5·3 VaVe··St | 3,709 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/452902/16978979679990076009320_564933102023111901.jpg) |
| 22 | casco deportivo motocross enduro bicicle | 274,900 | 357,900 | 83,000 | 83,000 | 0.232 | 1/1 | 0.999 | 900 | PENDING | 5·5·3 Va··FoSt | 18,336 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1836801/17487121679.png) |
| 23 | colageno con citrato madre pag 2 lleve 3 | 89,700 | 170,000 | 80,300 | 80,300 | 0.472 | 1/1 | 0.998 | 1,999 | PENDING | 5·5·3 ··VeFoSt | 8,960 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/2141712/1777513459AGUE%202.jpg) |
| 24 | jeans caballero diesel h8 | 55,000 | 150,000 | 95,000 | 95,000 | 0.633 | 1/1 | 0.998 | 367 | PENDING | 5·5·3 Va··FoSt | 3,722 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1662803/1739032324H8%20Azul%20petroleo%20$65.000D-55M.jpeg) |
| 25 | calzado mocasín confort titanium slip-on | 65,000 | 150,000 | 85,000 | 85,000 | 0.567 | 1/1 | 0.998 | 498 | PENDING | 5·5·3 VaVe··St | 7,097 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1985562/1779379300177799512717749081031%20-%202026-03-30T165704.021%20%283%29-dropicup.png) |
| 26 | billetera cuero castell trama | 38,000 | 135,600 | 97,600 | 83,600 | 0.720 | 1/1 | 0.998 | 148 | PENDING | 5·5·3 Va··FoSt | 272 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1943702/1759204332IMG_4747.JPG) |
| 27 | asador tipo barril pequeño en acero inox | 500,000 | 625,000 | 125,000 | 125,000 | 0.200 | 1/1 | 0.998 | 119 | PENDING | 5·5·3 ··VeFoSt | 18,315 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/395371/17018714001701871400CA5BE573-7ED8-41C3-B22A-2E0A6680F2B4.jpeg) |
| 28 | vibrador conejo barry recargable | 67,600 | 174,000 | 106,400 | 106,400 | 0.611 | 1/1 | 0.997 | 66 | PENDING | 5·5·3 VaVeFo·· | 5,957 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/75964/17030220411703022041B-MG15.png) |
| 29 | cama ortopedica para mascotas | 55,000 | 150,000 | 95,000 | 95,000 | 0.633 | 1/1 | 0.995 | 169 | PENDING | 5·5·3 VaVe··St | 8,963 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1091733/1724104877S0f8f812d2a7648af8e8626752522fd17b.jpg) |
| 30 | bolso para dama 20241 | 67,000 | 150,000 | 83,000 | 83,000 | 0.553 | 1/1 | 0.994 | 115 | PENDING | 5·5·3 Va··FoSt | 16,542 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/851403/1715341381_CHO0812.jpg) |
| 31 | kit reloj + audifonos pro2 + estuche + consola | 108,000 | 216,000 | 108,000 | 108,000 | 0.500 | 1/1 | 0.992 | 108 | PENDING | 5·5·3 VaVe··St | 21,406 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1562911/1733176915WhatsApp%20Image%202024-12-02%20at%204.51.52%20PM.jpeg) |
| 32 | chocolatera portátil 4 en 1 eléctrica | 152,000 | 300,000 | 148,000 | 148,000 | 0.493 | 1/1 | 0.992 | 199 | PENDING | 5·5·3 ··VeFoSt | 21,852 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1939016/1758896026chocolatera%20%282%29.png) |
| 33 | reloj cartier hombre r2 | 48,000 | 135,000 | 87,000 | 87,000 | 0.644 | 1/1 | 0.991 | 419 | PENDING | 5·5·3 Va··FoSt | 16,819 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1984095/1762277628Imagen%20de%20WhatsApp%202025-11-04%20a%20las%2010.39.09_e5d5e37e.jpg) |
| 34 | sabana bambú 400 hilos gris oscuro | 175,430 | 303,900 | 128,470 | 128,470 | 0.380 | 1/1 | 0.991 | 190 | PENDING | 5·5·3 Va··FoSt | 21,191 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1610372/1747159277SABANAS%20BAMBO-02.jpg) |
| 35 | calzado zapato ortopédico versalles | 64,900 | 640,900 | 576,000 | 142,780 | 0.899 | 1/1 | 0.991 | 88 | PENDING | 5·5·3 VaVeFo·· | 7,947 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/918050/1721498494DSC08902-Photoroom.jpg) |
| 36 | smart watch serie 6 w 26 plus 2022 | 39,000 | 149,000 | 110,000 | 85,800 | 0.738 | 1/1 | 0.999 | 1,000 | VERIFIED | 5·5·2 Va····St | 708 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/69933/17030252521703025252UfNHFwfYY0yaGYpRNhZqY15dMZGGu3eJuI496UW8.jpeg) |
| 37 | marcadores vinilo x9 punta plana | 131,139 | 211,900 | 80,761 | 80,761 | 0.381 | 1/1 | 0.999 | 20 | VERIFIED | 5·5·2 ··VeFo·· | 11,904 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/77835/17030217311703021731Marcadores%20De%20Vinilo%20X9%20Punta%20Plana%2030%20Mm%20Globos%20Vidrio%20ET564%206.jpg) |
| 38 | chaqueta en cuero tex m20 para hombre | 70,990 | 159,990 | 89,000 | 89,000 | 0.556 | 1/1 | 0.999 | 400 | VERIFIED | 5·5·2 Va····St | 4,154 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/83382/17030192611703019261116.png) |
| 39 | chaqueta cazadora en gamuza para hombre | 909,990 | 1,599,990 | 690,000 | 690,000 | 0.431 | 1/1 | 0.999 | 1,200 | VERIFIED | 5·5·2 Va····St | 8,689 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/83403/170301924917030192496.png) |
| 40 | kit mascotas-neceser canino | 100,000 | 198,000 | 98,000 | 98,000 | 0.495 | 1/1 | 0.999 | 299 | VERIFIED | 5·5·2 Va····St | 6,363 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/293526/17018828281701882828RYdYFwabF2huyRMj2wHo1qQ7cnLmHhFudYQEcMPi.jpg) |
| 41 | camion montable truck andadera | 114,312 | 230,900 | 116,588 | 116,588 | 0.505 | 1/1 | 0.999 | 99 | VERIFIED | 5·5·2 ··VeFo·· | 6,066 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/563029/1702668043Cami%C3%B3n%20Montable%20Truck%20Andadera%20Juguete%20Infantil%20Ni%C3%B1as%20PF960-2%202.jpg) |
| 42 | tenis puma | 50,000 | 150,000 | 100,000 | 100,000 | 0.667 | 1/1 | 0.999 | 200 | VERIFIED | 5·5·2 Va····St | 1,731 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/594600/1705161489ecommerce%20colombia.png) |
| 43 | camas para perro y gato anti-estres m | 163,750 | 244,000 | 80,250 | 80,250 | 0.332 | 1/1 | 0.999 | 1,847 | VERIFIED | 5·5·2 ····FoSt | 8,537 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/670768/1748527168XXL%20-%201.png) |
| 44 | bolso bandolero + i8 ultrabig2.0 | 100,000 | 180,000 | 80,000 | 80,000 | 0.444 | 1/1 | 0.999 | 897 | VERIFIED | 5·5·2 Va····St | 8,311 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/705084/1710266185Captura%20de%20pantalla%202024-03-12%20a%20la%28s%29%2012.54.20%20p.%20m..png) |
| 45 | combo gomas te matcha 3 unds | 114,000 | 199,900 | 85,900 | 85,900 | 0.430 | 1/1 | 0.999 | 996 | VERIFIED | 5·5·2 ··Ve··St | 8,823 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/805501/1714185289Copia%20de%20Copia%20de%200S9A0326.jpg) |
| 46 | peluche gato lucyfer | 65,000 | 160,000 | 95,000 | 95,000 | 0.594 | 1/1 | 0.999 | 149 | VERIFIED | 5·5·2 Va····St | 3,382 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/820013/1743030296Imagen%20de%20WhatsApp%202023-11-26%20a%20las%2018.40.52_b5f074ea.jpg) |
| 47 | homepod mini | 399,900 | 639,900 | 240,000 | 240,000 | 0.375 | 1/1 | 0.999 | 100 | VERIFIED | 5·5·2 Va····St | 11,800 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/837182/1715108500D_NQ_NP_701541-MPE45469397439_042021-O.webp) |
| 48 | sagrada familia l 08 | 140,000 | 240,000 | 100,000 | 100,000 | 0.417 | 1/1 | 0.999 | 1,000 | VERIFIED | 5·5·2 ····FoSt | 9,475 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/847970/SF-L-8.jpg) |
| 49 | lienzos modernos 04 | 140,000 | 240,000 | 100,000 | 100,000 | 0.417 | 1/1 | 0.999 | 1,000 | VERIFIED | 5·5·2 ····FoSt | 9,499 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/848211/LIENZOS-MODERNOS-04.png) |
| 50 | combo ke-ma capsulas + drenador | 69,000 | 164,000 | 95,000 | 95,000 | 0.579 | 1/1 | 0.999 | 951 | VERIFIED | 5·5·2 ··Ve··St | 3,474 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/863490/1783017200ChatGPT%20Image%202%20jul%202026,%2013_31_25.png) |

## 8. Columnas persistidas

El build tiene las columnas de ranking-v2 escritas en 78,619 filas de `winners_v2`. Frente al cálculo de este informe (listados de este momento): `is_deliverable` difiere en 0 candidatos; `rank_v2` difiere en 2 de 24,791 entregables en ambos (máx. |Δ| = 1; un cambio arriba desplaza a todos los de abajo); el top-100 persistido y el recalculado comparten 100 de 100. El loader y los hashes cambian `products` / `image_hashes` mientras tanto (H-265).

_Tiempo: 14.5 s._
