# ranking-v4f sobre `cv2.9`: compuerta de valor y orden

- Generado: 2026-10-02 15:06 (hora local) por `scripts/ranking_report.py` (rama `desarrollo`, commit `bc1a780`; BD `mse_dev` en localhost:5434).
- Comando: `py scripts/ranking_report.py --build cv2.9 --top 50 --out <este archivo>`.
- **Ranking usado: `ranking-v4f` (winners_v2.ranking_version).** Registrado en `winners_v2.ranking_version`: `ranking-v4f` en 144,843 filas.
- Solo lectura: la compuerta y el orden se calculan en memoria con `RANKINGS['ranking-v4f']` de `saturation_engine/services/winners_v2/ranking.py`. Precios, stock, fotos y proveedores son los de los listados **de hoy** en `products` (el loader los actualiza), no los del momento del build.
- Candidatos del build (`is_candidate`, orden v1 `rank`): **69,948**.

## 1. Referencia del catálogo

Listados activos `PRODUCT` con precio de venta y sugerido ≥ 1,000 COP: 223,194. Cociente sugerido / venta (lo que el proveedor sugiere cobrar sobre lo que cobra al dropshipper):

| percentil | p5 | p10 | p25 | p50 | p75 | p90 | p95 | p99 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| sugerido / venta | 1 | 1.067 | 1.250 | 1.552 | 2 | 2.606 | 3.196 | 5.029 |

- **p25 = 1.250** → margen relativo 0.200: el umbral `margin_rel_min = 0.20` excluye el cuartil inferior del catálogo.
- **p95 = 3.196** → `markup_cap = 3.2`: el sugerido se cree hasta 3.2 × el precio del proveedor para el margen acotado.

Proveedores: 8,181; `user_verified` = sí en 242. Planes más frecuentes:

| plan | proveedores |
|---|---:|
| SUPPLIER PREMIUM | 7,978 |
| Plan1000 | 106 |
| SUPPLIER AUTO FILL | 14 |
| Plan3000 | 9 |
| GGP PREMIUM | 8 |
| Plan2000 | 7 |

Productos sin `hygiene_version` (su `listing_kind` nunca se clasificó): 0 de 240,674.

## 2. Distribución de los candidatos de `cv2.9`

Tres grupos: los **50 primeros** por el `rank` v1, **todos** los candidatos y el **grupo de valor** (precio de venta ≥ 30,000 COP y margen relativo ≥ 0.40). Porcentajes sobre cada grupo. Precios: mediana de los listados vendibles del clúster; margen relativo = `margin_est` (mediana de (sugerido − venta) / sugerido, precios < 1,000 y márgenes > 0.90 descartados); stock = `warehouse_product[].stock` + `variations[].stock`; fotos = filas de `product_images` (1 si solo hay la URL principal).

| variable | top-50 v1 | todos | grupo de valor | entregables ranking-v4f |
|---|---:|---:|---:|---:|
| n | 50 | 69,948 | 11,855 | 40,419 |
| listado representativo `PRODUCT` | 100.0 % (50) | 100.0 % (69,948) | 100.0 % (11,855) | 100.0 % (40,419) |
| precio de venta (proveedor) p10 / p20 / p50 / p90 | 3,900 / 7,000 / 15,000 / 47,670 | 9,900 / 15,000 / 35,000 / 127,042 | 31,900 / 35,000 / 50,000 / 94,000 | 15,000 / 18,500 / 32,000 / 75,000 |
| precio sugerido p50 | 69,900 | 60,000 | 100,000 | 58,000 |
| sugerido / venta p50 | 3.995 | 1.556 | 1.900 | 1.663 |
| sugerido / venta > 3.2 (p95 del catálogo) | 80.0 % (40) | 5.6 % (3,927) | 1.6 % (191) | 5.0 % (2,030) |
| margen relativo p50 | 0.750 | 0.357 | 0.474 | 0.395 |
| margen relativo < 0.20 | 0.0 % (0) | 21.9 % (15,319) | 0.0 % (0) | 17.7 % (7,135) |
| sin precio sugerido plausible | 0.0 % (0) | 9.8 % (6,869) | 0.0 % (0) | 11.5 % (4,638) |
| margen absoluto p50 (COP) | 52,938 | 20,000 | 53,000 | 20,700 |
| margen acotado p50 / p95 (COP, sugerido ≤ 3.2 × venta) | 30,702 / 60,000 | 20,000 / 80,000 | 53,000 / 105,000 | 20,390 / 64,684 |
| stock total p50 | 3,616 | 150 | 200 | 161 |
| stock total = 0 | 0.0 % (0) | 0.0 % (7) | 0.0 % (0) | 0.0 % (0) |
| stock total ≥ 100 | 96.0 % (48) | 70.2 % (49,099) | 76.4 % (9,063) | 72.6 % (29,344) |
| VARIABLE | 2.0 % (1) | 22.2 % (15,518) | 21.9 % (2,599) | 26.6 % (10,738) |
| VARIABLE con ≥ 2 variaciones | 2.0 % (1) | 21.1 % (14,747) | 21.0 % (2,494) | 25.0 % (10,124) |
| COMBO | 0.0 % (0) | 0.0 % (4) | 0.0 % (0) | 0.0 % (0) |
| proveedor «SUPPLIER PREMIUM» | 100.0 % (50) | 98.6 % (68,984) | 97.5 % (11,554) | 98.5 % (39,807) |
| proveedor `user_verified` | 24.0 % (12) | 14.0 % (9,784) | 10.4 % (1,237) | 13.8 % (5,589) |
| fotos p50 | 1 | 1 | 1 | 1 |
| ≥ 3 fotos | 10.0 % (5) | 4.5 % (3,139) | 4.6 % (546) | 4.6 % (1,851) |
| foto comprobada (hash OK hoy, o embedding sin descargas fallidas) | 100.0 % (50) | 94.2 % (65,903) | 94.5 % (11,205) | 98.8 % (39,924) |
| sin foto o foto rota | 0.0 % (0) | 2.2 % (1,552) | 1.2 % (138) | 0.0 % (0) |
| palabras informativas del título p50 | 3 | 3 | 3 | 4 |
| título ≤ 1 palabra informativa | 4.0 % (2) | 7.8 % (5,469) | 16.2 % (1,918) | 0.0 % (0) |
| título ≤ 2 palabras informativas | 36.0 % (18) | 26.6 % (18,593) | 34.8 % (4,125) | 20.0 % (8,101) |
| longitud del título p50 (caracteres) | 29 | 28 | 26 | 30 |
| con concepto (`product_concepts`) | 12.0 % (6) | 6.1 % (4,254) | 7.0 % (827) | 5.6 % (2,251) |
| concepto «no vendible» | 0.0 % (0) | 0.1 % (67) | 0.2 % (20) | 0.1 % (32) |
| 1 listado vendible | 0.0 % (0) | 89.5 % (62,570) | 87.2 % (10,343) | 90.5 % (36,583) |
| 1 proveedor (`n_suppliers` del build) | 100.0 % (50) | 98.8 % (69,089) | 98.5 % (11,678) | 98.7 % (39,903) |
| más cuentas que identidades (sg-v1) | 0.0 % (0) | 0.0 % (0) | 0.0 % (0) | 0.0 % (0) |
| P(S ≤ 2) p50 | 0.999 | 0.999 | 0.999 | 0.999 |
| VERIFIED | 100.0 % (50) | 58.0 % (40,546) | 59.9 % (7,100) | 57.1 % (23,086) |
| product_id p50 (antigüedad) | 1,822,974 | 1,896,360 | 1,750,525 | 1,922,441 |

## 3. Qué tienen en común los primeros de v1

- **Sugerido inflado:** mediana sugerido / venta = 4.00 en el top-50 frente a 1.56 en todos los candidatos; 40 de 50 están por encima del p95 del catálogo (3.20) y 18 por encima del p99 (5.03). El `winner_score` v1 suma 0.02 · margen relativo; con `P(S ≤ 2)` en su techo (0.9995) para miles de candidatos, ese término decide el orden, y el margen relativo más alto lo tienen los artículos baratos con un sugerido de 6–10 × (H-260).
- **Baratos:** precio de venta p50 = 15,000 COP (todos: 35,000; grupo de valor: 50,000).
- **Listados únicos:** 0 de 50 con un solo listado vendible y 50 con un solo proveedor (H-214).
- **Pasan la compuerta:** 25 de 50.
- **Frente al grupo de valor** (11,855): margen acotado p50 30,702 COP frente a 53,000; sugerido / venta p50 4.00 frente a 1.90. En señales de listado el top-50 no es peor: VARIABLE 2.0 % (1) frente a 21.9 % (2,599), ≥ 3 fotos 10.0 % (5) frente a 4.6 % (546), VERIFIED 100.0 % (50) frente a 59.9 % (7,100). Lo que los separa es el valor por venta (precio y margen real), no la calidad del listado.

## 4. Compuerta de valor

Umbrales (`ranking-v4f`): `{"listing_kinds": ["PRODUCT"], "sale_price_min_cop": null, "margin_rel_min": null, "require_stock": true, "generic_title_max_tokens": 1, "require_photo": true, "exclude_placeholder_photo": true, "margin_abs_min_cop": null, "cost": {"min_known_cop": 1000.0, "max_cop": 150000.0, "cod_cost_cop": 30500.0, "max_markup": 3.2, "demand_exempt_rotation": 50.0, "comparable_min_ratio": 0.5, "overpriced_ratio": 2.0, "min_peers": 5, "min_peers_overpriced": 10}, "exclude_non_product_photo": true, "photo_detector": "foto-siglip-lr-v1"}`.

| regla | excluye (con otras) | excluye solo ella |
|---|---:|---:|
| `listing_kind` (listado que no es PRODUCT) | 0 | 0 |
| `precio_bajo` (precio del proveedor bajo) | 0 | 0 |
| `margen_bajo` (margen relativo bajo) | 0 | 0 |
| `margen_desconocido` (sin precio sugerido plausible) | 0 | 0 |
| `sin_stock` (sin stock en ningún listado) | 7 | 3 |
| `titulo_generico` (título genérico) | 5,469 | 3,478 |
| `sin_foto` (sin foto válida) | 3,201 | 1,662 |
| `margen_absoluto_bajo` (margen por venta bajo (< 20,000 COP)) | 0 | 0 |
| `costo_desconocido` (sin costo del proveedor) | 0 | 0 |
| `costo_alto` (costo alto para contraentrega (> 150,000 COP)) | 4,870 | 674 |
| `baratija` (baratija: al precio que admite su tipo no cubre un pedido contraentrega (≈ 30,500 COP)) | 20,637 | 9,901 |
| `caro_para_su_tipo` (caro para su tipo (≥ 2 × lo que cuestan productos parecidos)) | 12,022 | 1,760 |

**Entregables: 40,419 de 69,948 candidatos (57.8 %).**

### 4.1 Sensibilidad de los umbrales

Cada fila cambia **un** umbral y deja los demás en su valor de `ranking-v4f`; «excluidos por la regla» cuenta los candidatos que esa regla excluye (con cualquier otra), «entregables» el total que pasa la compuerta.

| umbral | excluidos por la regla | solo por la regla | entregables |
|---|---:|---:|---:|
| `sale_price_min_cop` = 10000 | 7,134 | 440 | 39,979 |
| `sale_price_min_cop` = 15000 | 12,889 | 3,261 | 37,158 |
| `sale_price_min_cop` = 17000 | 16,048 | 6,108 | 34,311 |
| `sale_price_min_cop` = 20000 | 19,890 | 9,476 | 30,943 |
| `sale_price_min_cop` = 30000 | 30,236 | 18,240 | 22,179 |
| `margin_rel_min` = 0.1 | 9,237 | 4,348 | 31,433 |
| `margin_rel_min` = 0.15 | 12,073 | 5,512 | 30,269 |
| `margin_rel_min` = 0.2 | 15,319 | 7,135 | 28,646 |
| `margin_rel_min` = 0.3 | 24,433 | 12,137 | 23,644 |
| `margin_rel_min` = 0.4 | 34,915 | 18,022 | 17,759 |
| `generic_title_max_tokens` = 0 | 575 | 256 | 43,641 |
| `generic_title_max_tokens` = 1 ← ranking-v4f | 5,469 | 3,478 | 40,419 |
| `generic_title_max_tokens` = 2 | 18,593 | 11,579 | 32,318 |
| `generic_title_max_tokens` = 3 | 37,370 | 23,422 | 20,475 |

### 4.2 Títulos que excluiría la regla de título (muestra con semilla)

Candidatos que **solo** la regla de título excluiría con `generic_title_max_tokens = 2` (la propuesta del encargo), por número de palabras informativas; muestra aleatoria con semilla 20260925. Sirve para leer a mano (D-232) si «2 palabras» significa «genérico».

- **0 palabras** (256 candidatos): «p + cb»; «producto»; «sk 3000»; «promo 358 x 3»; «ref 675»; «2x 100.000»; «promo 447 x3»; «t326»; «sk»; «promo 49»; «t529»; «y2490»; «promo 787 x 3»; «promo 64 x3»; «t528»; «promo 647 x 3»; «2190»; «r264»; «ref 5042»; «promo 528 x3»; «pack 130»; «r272»; «promo 551 x 3»; «promo-01»; «ref 861»; «promo 434x4»; «a1072»; «[número],824597,[número],[número],[número] h»; «k203»; «promo 500 x3»

- **1 palabras** (3,222 candidatos): «carduus x 1 und»; «delisure 700 gr»; «leggins»; «promo 254 dama x3»; «feetflow»; «arcade»; «nanorepolarizador»; «camiseta 2924»; «flores 73»; «sonivox vs ps 2537»; «accesorios»; «promo 156 dama x3»; «farola gn 125 3d»; «virgen 37»; «53 tres piezas 2023»; «82 tres piezas 2023»; «boyfriend»; «alcancia»; «felinos 34»; «tetris 3d»; «llantil»; «vlast»; «bodegones 06»; «neutrocide»; «y-men»; «personaje 08»; «buzochaquetabalaclavap»; «navidad 103»; «personaje 07»; «super magnesium»

- **2 palabras** (8,101 candidatos): «robot solar 13 en 1»; «boxer realce»; «curva emt 1,1/4»; «musk tahara 60 ml»; «combo trendy 3»; «navidad set x3»; «prebase elaya»; «combo gamer ref»; «tiziana kirke 100 ml»; «juego raqueta»; «reebok pump»; «morral deportivo»; «cupula gixxer 150 fi 250»; «parcero 2.5%ec insecticida»; «hmb 1000 nutrex»; «dr melaxin calcium»; «locion polo»; «23 sandalia plana at 57»; «prada 1 puente»; «estilo vitral 3d»; «juego de tè set de juego de»; «camiseta polo»; «llavero personalizados»; «beisbolera fox»; «combo bebe»; «libro de trazos x 48 pg»; «chaqueta seamless»; «kaido azul»; «scooter rf mds 707»; «tracker moxom»

## 5. Orden `winner_score_v2`

`winner_score_v2 = banda + cubeta_margen / 10 + señales / 100 + fracción_margen / 10⁴` (lexicográfico, `docs/winners-v2.md` §12). Banda 5…1 = lfdr ≤ 0.01, 0.02, 0.05, 0.10, 0.20; cubeta 0…5 = margen acotado ≥ 5k, 10k, 20k, 40k, 80k COP; señales 0…4 = VARIABLE con ≥ 2 variaciones (Va), proveedor verificado (Ve), ≥ 3 fotos (Fo), stock ≥ 100 (St). Empates: P(S ≤ 2), luego el `product_id` más antiguo.

| banda | entregables |
|---|---:|
| 5 | 25,586 |
| 4 | 2,500 |
| 3 | 3,480 |
| 2 | 4,298 |
| 1 | 4,555 |

| cubeta de valor | entregables |
|---|---:|
| 5 | 3,108 |
| 4 | 9,223 |
| 3 | 16,419 |
| 2 | 7,994 |
| 1 | 3,675 |

| señales | entregables |
|---|---:|
| 5 | 2 |
| 4 | 116 |
| 3 | 1,554 |
| 2 | 10,851 |
| 1 | 20,939 |
| 0 | 6,957 |

| señal | entregables con la señal |
|---|---:|
| variable | 10,124 |
| verified_supplier | 5,589 |
| photos | 1,851 |
| stock | 29,344 |
| demand | 869 |

Empates de puntaje resueltos por el desempate: 19,612 de 40,419.

Coinciden 0 clústeres entre el top-50 v1 y el top-50 v2.

## 6. Top-50 antes (orden v1 `rank`)

«prov./cuentas» = identidades `sg-v1` / cuentas entre los listados vendibles de hoy; «compuerta» = reglas que lo excluyen (o «pasa»).

| rank v1 | título | precio | sugerido | margen COP | margen % | prov./cuentas | P(S≤2) | stock | estado | compuerta | rank v2 | foto |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | inhalador nasal combo forel | 3,900 | 23,900 | 20,000 | 0.837 | 2/2 | 0.999 | 11,760 | VERIFIED | baratija | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/2171159/1780760408ChatGPT%20Image%206%20jun%202026,%2010_09_34%20a.m..png) |
| 2 | suplemento hombre vitalidad maca | 24,000 | 69,900 | 45,900 | 0.657 | 2/2 | 0.999 | 19,598 | VERIFIED | pasa | 2,578 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/2162909/1780078648inspira%201.webp) |
| 3 | planta ashwagandha polvo natural 100gr | 10,000 | 30,000 | 20,000 | 0.667 | 2/2 | 0.999 | 17,640 | VERIFIED | baratija | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/2183756/1782227489ChatGPT%20Image%2020%20jun%202025,%2004_44_48%20p.m..png) |
| 4 | forel inhalador portable nasal | 3,900 | 23,900 | 20,000 | 0.837 | 2/2 | 0.999 | 5,877 | VERIFIED | baratija | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/2171154/1780760257ChatGPT%20Image%206%20jun%202026,%2010_09_34%20a.m..png) |
| 5 | balinera koy koy dtj | 4,800 | 30,000 | 25,200 | 0.840 | 1/1 | 0.999 | 2,200 | VERIFIED | baratija | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/2036087/1768400064KOYO%201835.png) |
| 6 | crema a + d bebés original tubo 113gr | 29,397 | 60,000 | 30,603 | 0.510 | 2/2 | 0.999 | 18,620 | VERIFIED | pasa | 15,562 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/2173029/1781047801ChatGPT%20Image%209%20jun%202026,%2006_19_28%20p.m..png) |
| 7 | moringa natural 6000mg 180 capsulas | 45,900 | 92,900 | 47,000 | 0.506 | 2/2 | 0.999 | 18,619 | VERIFIED | pasa | 22,140 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/2176512/1781368943Moringa%20Carlyle%2001.webp) |
| 8 | pin de uñas | 3,500 | 30,000 | 26,500 | 0.883 | 1/1 | 0.999 | 1,848 | VERIFIED | baratija | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/949629/1720453952WhatsApp%20Image%202024-07-08%20at%2010.51.59%20AM.jpeg) |
| 9 | probioticos 120 billion 36 cepas cfu | 70,500 | 130,000 | 59,500 | 0.458 | 2/2 | 0.999 | 18,717 | VERIFIED | baratija, caro_para_su_tipo | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/2179276/1781735444ChatGPT%20Image%2017%20jun%202026,%2005_13_37%20p.m..png) |
| 10 | shampoo + rosemary combo crecimiento | 16,000 | 70,000 | 54,900 | 0.757 | 3/3 | 0.999 | 17,313 | VERIFIED | pasa | 385 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/70047/1769457693c253143c-e06b-4132-96f5-998f3ddc9650.png) |
| 11 | uro gomitas envase de 60 y obsequio | 20,000 | 79,900 | 59,900 | 0.750 | 4/4 | 0.999 | 10,108 | VERIFIED | pasa | 4,956 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1900055/1764013807URO%20BLACK%20FRIDAY%202.png) |
| 12 | roll on amarillo x 1 | 7,000 | 49,900 | 42,900 | 0.860 | 2/2 | 0.999 | 1,473 | VERIFIED | baratija | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/874915/1716307611ROLL%20ON%20AMARILLO%20.png) |
| 13 | desitin morado tarro 454 grs | 71,500 | 131,500 | 60,000 | 0.456 | 2/2 | 0.999 | 187 | VERIFIED | baratija, caro_para_su_tipo | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1306571/1746473870Screenshot_168.png) |
| 14 | locion palmers piel seca vitamina e 1lt | 78,000 | 140,000 | 62,000 | 0.443 | 2/2 | 0.999 | 18,620 | VERIFIED | baratija, caro_para_su_tipo | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/2169506/1780601487Palmers%2001.jpg) |
| 15 | palmers crema masaje anti estrías 250ml | 37,900 | 67,900 | 30,000 | 0.442 | 2/2 | 0.999 | 18,620 | VERIFIED | pasa | 22,282 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/2173059/1781049061palmers%20crema%20anti%20estrias%20250%2001.jpg) |
| 16 | balinera pfi 6202 pfi dtj [número] | 6,200 | 30,000 | 23,800 | 0.793 | 1/1 | 0.999 | 2,100 | VERIFIED | baratija | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1820789/1747243555koyo%201.png) |
| 17 | coolguard antisudural | 12,000 | 69,900 | 57,900 | 0.828 | 2/2 | 0.999 | 12,220 | VERIFIED | baratija | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/2201714/c5459f3c-f44d-4426-b139-5cd27ba7b702.png) |
| 18 | nail growth x2 und | 12,000 | 69,000 | 57,000 | 0.829 | 3/3 | 0.999 | 6,100 | VERIFIED | baratija | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1552337/1758469826NAIL%20GROWTH%20X2.png) |
| 19 | oro liquido capilar 60ml g-rosado-03 | 12,200 | 69,900 | 57,700 | 0.825 | 1/1 | 0.999 | 15,000 | VERIFIED | baratija | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/2150953/17788758771778773174WhatsApp%20Image%202026-05-14%20at%2009.39.54-dropicup.png) |
| 20 | ashwagandha con proteina vegan | 25,000 | 89,900 | 64,900 | 0.722 | 4/4 | 0.999 | 14,988 | VERIFIED | pasa | 730 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1903966/1755723575ashawangha%20vegan%20-Photoroom.png) |
| 21 | cuadros religiosos en mdf | 25,000 | 190,000 | 170,000 | 0.895 | 1/1 | 0.999 | 5,200 | VERIFIED | pasa | 9,417 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1963194/1760540926Ref%2001.jpg) |
| 22 | probioticos 50 billion 60 caps newrhythm | 63,600 | 114,900 | 51,300 | 0.446 | 2/2 | 0.999 | 38 | VERIFIED | caro_para_su_tipo | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/2184943/17823314121742057423Screenshot_69.png) |
| 23 | pines de uñas | 2,500 | 25,000 | 22,500 | 0.900 | 1/1 | 0.999 | 317 | VERIFIED | baratija | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/953973/1720472751WhatsApp%20Image%202024-07-08%20at%204.05.32%20PM.jpeg) |
| 24 | gel aclarante | 14,000 | 69,900 | 57,900 | 0.813 | 2/2 | 0.999 | 2,891 | VERIFIED | pasa | 2,391 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1905836/1755964992GEL.png) |
| 25 | filtro para greca de 30 tintos | 9,000 | 30,400 | 21,400 | 0.704 | 1/1 | 0.999 | 5,000 | VERIFIED | baratija | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1881202/1753121104Captura%20de%20pantalla%202025-07-21%20130234.png) |
| 26 | roll on purpura x 1 | 7,000 | 59,900 | 52,900 | 0.883 | 2/2 | 0.999 | 979 | VERIFIED | baratija | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/874896/1716307309ROLL%20ON%20PURPURA%20.png) |
| 27 | audifonos manoslibres speed song sg 151 | 3,000 | 25,000 | 22,000 | 0.883 | 2/2 | 0.999 | 556 | VERIFIED | baratija | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1903648/1755793385Audifonos%20Alambricos%20Sg-151%20colores.webp) |
| 28 | carlyle lutein 128 capsulas salud ojos | 74,900 | 134,900 | 60,000 | 0.445 | 2/2 | 0.999 | 34 | VERIFIED | baratija, caro_para_su_tipo | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/2187367/1782493358ChatGPT%20Image%2026%20jun%202026,%2010_55_35%20a.m..png) |
| 29 | x6 unidad lubricante sexual caliente 5g | 13,500 | 49,900 | 35,150 | 0.733 | 1/1 | 0.999 | 39,998 | VERIFIED | baratija | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1825377/1747670707image-tool-lambda.webp) |
| 30 | regalo de amor y amistad bolso para dama | 15,000 | 59,900 | 44,900 | 0.750 | 3/3 | 0.999 | 419 | VERIFIED | pasa | 14,922 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/2244761/1c3b095b-494e-4bf0-ae05-23620b9e2e9b.jpeg) |
| 31 | migraturbo | 11,000 | 79,900 | 68,900 | 0.862 | 2/2 | 0.999 | 6,124 | VERIFIED | baratija, titulo_generico | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1652995/a6bc1390-8560-4dfb-8117-57ff73336a90.png) |
| 32 | x6 gel lubricante famenino esimulante | 13,500 | 49,900 | 36,400 | 0.728 | 1/1 | 0.999 | 60,000 | VERIFIED | pasa | 4,911 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1825402/1747671691eyJidWNrZXQiOiJ3YTEweC52MiIsImtleSI6IjUxMTE2MTU0LWY4MzYtNGE5NC1iZjcwLTM4NmRlNGEwNDJlZS5qcGciLCJlZGl0cyI6eyJyZXNpemUiOnsid2lkdGgiOjMwMCwiaGVpZ2h0IjozMDAsImZpdCI6ImNvdmVyIn0sInJvdGF0ZSI6bnVsbH19.webp) |
| 33 | ashwagandha con proteina creatina | 25,000 | 89,900 | 64,900 | 0.722 | 4/4 | 0.999 | 11,987 | VERIFIED | pasa | 868 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1904028/1755725943ashawangha%20creatina-Photoroom.png) |
| 34 | banda para el cabello | 1,000 | 4,600 | 3,600 | 0.783 | 1/1 | 0.999 | 3,294 | VERIFIED | baratija | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1466127/1731440789B4669-LX$1.jpg) |
| 35 | llavero en cuero pu bmw de lujo | 6,900 | 49,500 | 42,600 | 0.861 | 2/2 | 0.999 | 684 | VERIFIED | baratija | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/2209478/1784751849D_NQ_812051-MCO114963517201_072026-OO.jpg) |
| 36 | crema contour x1 und | 11,500 | 72,450 | 60,950 | 0.841 | 2/2 | 0.999 | 1,973 | VERIFIED | pasa | 2,192 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1621337/1758491244d499a950-08ce-4461-bfcd-c849d797e125.png) |
| 37 | vividadame x 2 | 7,000 | 59,900 | 45,900 | 0.766 | 3/3 | 0.999 | 2,981 | VERIFIED | baratija, titulo_generico | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/874952/1716308053VIVIDADAME%20.png) |
| 38 | x1 dilatador anal exxtreme 20ml | 16,500 | 54,900 | 35,900 | 0.699 | 1/1 | 0.999 | 26,997 | VERIFIED | pasa | 5,305 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1825468/1747674500eyJidWNrZXQiOiJ3YTEweC52MiIsImtleSI6IjhmYzc5ZTkzLTBiNGMtNDMyOS1iNjY3LTYwMmFlM2EwNTkxYi5qcGciLCJlZGl0cyI6eyJyZXNpemUiOnsid2lkdGgiOjMwMCwiaGVpZ2h0IjozMDAsImZpdCI6ImNvdmVyIn0sInJvdGF0ZSI6bnVsbH19.webp) |
| 39 | mary ruth con registro invima | 29,000 | 99,500 | 70,000 | 0.704 | 4/4 | 0.999 | 2,091 | VERIFIED | pasa | 11,417 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1899875/1755187586Plantilla%20productos%20LIFE.png) |
| 40 | crema lenaro | 12,000 | 70,950 | 58,950 | 0.831 | 2/2 | 0.999 | 1,962 | VERIFIED | pasa | 2,743 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1691808/17584875606a23e77d-b9ae-4811-a909-cd40bc3cb117.png) |
| 41 | dolsan x 350 ml fitovit | 22,500 | 79,900 | 57,400 | 0.699 | 3/3 | 0.999 | 3,938 | VERIFIED | pasa | 5,787 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1913396/17567626831738695034IMG_3375.png) |
| 42 | te x30 + vascu glow | 20,000 | 70,000 | 50,000 | 0.750 | 2/2 | 0.999 | 4,293 | VERIFIED | pasa | 2,326 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1919861/1757346038Imagen%20de%20WhatsApp%202025-09-08%20a%20las%2009.33.40_e3f72de4.jpg) |
| 43 | shampoo en barra x2 c-o | 15,000 | 73,900 | 58,900 | 0.745 | 3/3 | 0.999 | 9,130 | VERIFIED | pasa | 62 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/2118562/1774704840WhatsApp%20Image%202026-02-04%20at%208.25.50%20AM.jpeg) |
| 44 | photenx x 500 ml fitovit | 20,000 | 79,900 | 59,900 | 0.750 | 3/3 | 0.999 | 2,997 | VERIFIED | pasa | 5,308 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1931733/17583093431738695228IMG_3387.png) |
| 45 | mega briom x1.000 ml fitovit | 20,000 | 79,900 | 59,900 | 0.750 | 3/3 | 0.999 | 2,984 | VERIFIED | pasa | 4,756 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1931731/17583092651738695107IMG_3373.png) |
| 46 | seven magenta x500 ml fitovit | 20,000 | 79,900 | 59,900 | 0.750 | 3/3 | 0.999 | 2,981 | VERIFIED | pasa | 4,288 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1070925/1738695643IMG_3389.PNG) |
| 47 | 8 colagenos x1.000 ml fitovit | 20,000 | 79,900 | 59,900 | 0.750 | 3/3 | 0.999 | 2,907 | VERIFIED | pasa | 713 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1931722/17583088311738694739IMG_3380.png) |
| 48 | megacr-brin x1000 ml fitovit | 20,000 | 79,900 | 59,900 | 0.750 | 3/3 | 0.999 | 2,671 | VERIFIED | pasa | 3,399 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1913401/17567633871738695160IMG_3394.png) |
| 49 | crema piel de bebe ultra humectante | 11,025 | 64,000 | 52,975 | 0.827 | 2/2 | 0.999 | 550 | VERIFIED | baratija | — | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1382904/1729646018Photoroom_20240212_003437%202.JPG) |
| 50 | moño de red x2 und | 15,000 | 59,900 | 44,900 | 0.750 | 3/3 | 0.999 | 1,500 | VERIFIED | pasa | 9,394 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1885261/1753477399Imagen%20de%20WhatsApp%202025-06-13%20a%20las%2016.11.23_d78b3d5e.jpg) |

## 7. Top-50 después (`rank_v2`, solo entregables)

«banda·cubeta·señales»: los tres niveles del orden y, en letras, las señales presentes (Va VARIABLE con ≥ 2 variaciones, Ve proveedor verificado, Fo ≥ 3 fotos, St stock ≥ 100; «··» ausente).

| rank v2 | título | precio | sugerido | margen COP | margen acotado | margen % | prov./cuentas | P(S≤2) | stock | estado | banda·cubeta·señales | rank v1 | foto |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | collar flor tulipan colores + cajaregalo | 10,780 | 15,400 | 4,620 | 4,620 | 0.300 | 1/1 | 0.999 | 1,676 | VERIFIED | 5·5·4 VaVe··StDe | 7,614 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1897917/edd91a32-a55d-4b48-b5d2-b21e6cbcdf9b.jpg) |
| 2 | tutu de telaraña niñas falda | 14,872 | 26,900 | 12,028 | 12,028 | 0.447 | 1/1 | 0.999 | 400 | VERIFIED | 5·5·4 VaVeFoSt·· | 13,615 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/426770/16965203993-Tut%C3%BA-De-Telara%C3%B1a-Ni%C3%B1as-Falda-Ballet-Disfraz-Halloween-H-230.jpg) |
| 3 | 938g reloj pulso bestwin metalico hombre | 40,000 | — | — | — | — | 1/1 | 0.999 | 130 | VERIFIED | 5·5·4 VaVeFoSt·· | 40,529 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/776913/1770136135Screenshot_2022-02-21-14-43-37-938_com.android.chrome.jpg) |
| 4 | 135099 base de maquillaje serum 10 | 15,970 | 49,900 | 33,930 | 33,930 | 0.680 | 1/1 | 0.999 | 126 | VERIFIED | 5·5·4 VaVe··StDe | 2,779 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1744080/1743799289WhatsApp%20Image%202025-04-04%20at%2012.10.53%20PM%20%281%29.jpeg) |
| 5 | duo cocina especial pv | 21,850 | 22,000 | 150 | 150 | 0.007 | 1/1 | 0.999 | 2,090 | VERIFIED | 5·5·4 ··VeFoStDe | 36,552 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1383693/17296947323.jpg) |
| 6 | bolso mano libre multifuncional | 25,000 | — | — | — | — | 1/1 | 0.999 | 400 | VERIFIED | 5·5·4 VaVeFoSt·· | 38,871 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/2135468/17768843973d453371-2534-480d-bfd6-646080dd9b64.jpg) |
| 7 | leggings realce pro premium 5828 | 18,900 | 29,900 | 11,000 | 11,000 | 0.368 | 1/1 | 0.999 | 258 | VERIFIED | 5·5·3 VaVe··St·· | 18,830 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1191853/17692828261751335044355_1751335043215_1751335043379.webp) |
| 8 | faja para piernas hinchadas vitality | 9,500 | 12,000 | 2,500 | 2,500 | 0.208 | 1/1 | 0.999 | 1,728 | VERIFIED | 5·5·3 Va····StDe | 27,672 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1891878/1754320275WhatsApp%20Image%202025-08-04%20at%209.53.21%20AM.jpeg) |
| 9 | parasol para auto universal anti calor | 12,900 | 25,000 | 12,100 | 12,100 | 0.484 | 1/1 | 0.999 | 429 | VERIFIED | 5·5·3 ··Ve··StDe | 11,587 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1941572/17591679451%20PARASOL%20PARA%20AUTO%20UNIVERSAL%20ANTI%20CALOR.gif) |
| 10 | conjunto blusa cruzada + biker | 23,900 | — | — | — | — | 1/1 | 0.991 | 35,905 | PENDING | 5·5·3 Va····StDe | 46,779 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/2256459/ac540316-21e1-45b8-b929-64a1977b64db.PNG) |
| 11 | rompecabeza antiestres | 8,500 | — | — | — | — | 1/1 | 0.999 | 143 | VERIFIED | 5·5·3 VaVe··St·· | 40,460 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/540154/1701532049dy93Z6FOYznOTPUs2DJWPJY2EQw2OcnfV4zLloLQ.jpeg) |
| 12 | brahma urban | 55,000 | — | — | — | — | 1/1 | 0.999 | 6,975 | VERIFIED | 5·5·3 Va····StDe | 36,565 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/2074837/1770217264WhatsApp%20Image%202026-02-04%20at%209.45.12%20AM%20%281%29.jpeg) |
| 13 | tenis para mujer casual comfort | 48,900 | — | — | — | — | 1/1 | 0.995 | 301 | PENDING | 5·5·3 VaVe··St·· | 44,996 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/2256361/89455bb0-12e6-448f-b365-0e8484fd7e1c.png) |
| 14 | chaquetas cortavientos | 28,000 | 50,000 | 22,000 | 22,000 | 0.440 | 1/1 | 0.992 | 11,636 | PENDING | 5·5·3 Va····StDe | 32,998 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1381145/17296250061000093469.jpg) |
| 15 | tenis mujer plateado vfyn alpargata | 54,900 | 74,900 | 20,000 | 20,000 | 0.267 | 1/1 | 0.999 | 1,000 | VERIFIED | 5·5·3 Va··FoSt·· | 24,903 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1733910/1743043794dafiti%20-%20994.jpg) |
| 16 | collar cruz corona + cajregl | 11,500 | — | — | — | — | 1/1 | 0.999 | 881 | VERIFIED | 5·5·3 VaVe··St·· | 37,968 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/2118557/1776892588Varios%20colores%20disponibles%20%2816%29.jpg) |
| 17 | camiseta infantil vestidora | 15,000 | 35,000 | 20,000 | 20,000 | 0.571 | 1/1 | 0.999 | 200 | VERIFIED | 5·5·3 Va··FoSt·· | 6,337 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/2099328/1772638809Gemini_Generated_Image_oanul6oanul6oanu.png) |
| 18 | clip magnetico | 9,800 | 45,000 | 35,200 | 21,560 | 0.782 | 1/1 | 0.999 | 114 | VERIFIED | 5·5·3 VaVe··St·· | 894 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/496079/1699827006S1ac5d6b352f34115b434bbd5d25820ff5.jpg) |
| 19 | shampoo bco color osc + rinse keratina 250 | 21,000 | 54,900 | 33,900 | 33,900 | 0.617 | 1/1 | 0.999 | 637 | VERIFIED | 5·5·3 VaVe··St·· | 4,328 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/359849/17622644351720557334SHAMPOO%20BCOOSCCOLOR.png) |
| 20 | boyol pap d-sport | 35,000 | — | — | — | — | 1/1 | 0.999 | 600 | VERIFIED | 5·5·3 VaVe··St·· | 38,251 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/2209420/1784750044WhatsApp%20Image%202026-07-22%20at%202.23.44%20PM.jpeg) |
| 21 | producto nuevo kit de reloj master | 17,500 | 79,900 | 62,400 | 38,500 | 0.781 | 1/1 | 0.994 | 131 | PENDING | 5·5·3 ··VeFoSt·· | 8,248 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/683003/1709303863Sin%20t%C3%ADtulo-1.png) |
| 22 | mini barbera portatil para viaje | 9,010 | 25,000 | 15,990 | 15,990 | 0.640 | 1/1 | 0.999 | 498 | VERIFIED | 5·5·3 ··VeFoSt·· | 3,701 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/558063/1702425349Screen%20Shot%202023-12-12%20at%206.51.25%20PM.png) |
| 23 | lokal big jeans | 54,000 | — | — | — | — | 1/1 | 0.994 | 1,471 | PENDING | 5·5·3 Va····StDe | 45,469 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/2194259/1783362487WhatsApp%20Image%202026-07-06%20at%201.21.15%20PM.jpeg) |
| 24 | camiseta nike dri-fit femenina | 20,900 | — | — | — | — | 1/1 | 0.999 | 13,795 | VERIFIED | 5·5·3 VaVe··St·· | 36,277 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/2039870/1768660503215-min.png) |
| 25 | dexpar 500ml | 14,800 | 34,500 | 19,700 | 19,700 | 0.571 | 1/1 | 0.999 | 500 | VERIFIED | 5·5·3 ··VeFoSt·· | 6,223 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1708965/1759506643DEXPAR%20500ML.png) |
| 26 | biblia letra 11 juda compacta | 50,000 | — | — | — | — | 1/1 | 0.999 | 2,995 | VERIFIED | 5·5·3 Va····StDe | 36,906 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/2221893/a30ebbac-d46f-487a-9836-b70f56da95c1.jpeg) |
| 27 | s833 reloj special one crono envejecido | 85,000 | — | — | — | — | 1/1 | 0.999 | 240 | VERIFIED | 5·5·3 VaVe··St·· | 39,552 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/777069/17132021311712850535NB.jpg) |
| 28 | reloj scottie 2050 sumergible silicona | 32,800 | 102,000 | 69,200 | 69,200 | 0.678 | 1/1 | 0.999 | 165 | VERIFIED | 5·5·3 VaVe··St·· | 2,784 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1828149/17478605952050_6.jpeg) |
| 29 | fort plus 1000ml | 23,500 | 50,250 | 26,750 | 26,750 | 0.532 | 1/1 | 0.999 | 300 | VERIFIED | 5·5·3 ··VeFoSt·· | 7,853 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1951906/1759787996FORT%20PLUS%20LITRO%20%28PROSTEX%29.png) |
| 30 | sleeping single mascotas m | 23,500 | 55,000 | 31,500 | 31,500 | 0.572 | 1/1 | 0.999 | 1,972 | VERIFIED | 5·5·3 Va··FoSt·· | 2,606 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1869989/1751988975SLEEPING%20SING_Mesa%20de%20trabajo%201%20copia.png) |
| 31 | tapete de silicona para repostería 40x50 | 8,600 | 38,000 | 29,400 | 18,920 | 0.774 | 1/1 | 0.999 | 376 | VERIFIED | 5·5·3 VaVe··St·· | 924 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/9088/170310183517031018351065.jpg) |
| 32 | gorra de mujer travel hair | 9,900 | 77,700 | 67,800 | 21,780 | 0.873 | 1/1 | 0.999 | 57 | VERIFIED | 5·5·3 VaVeFo···· | 198 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/973647/1748105102giphy-downsized-large_2965162d-fc9b-42a9-8417-680f3b131036.webp) |
| 33 | reloj jakcom zodiacal led unisex | 25,000 | — | — | — | — | 1/1 | 0.999 | 2,148 | VERIFIED | 5·5·3 VaVe··St·· | 32,812 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/626623/1706723332JKM03-ACUARIO.jpg) |
| 34 | producto exclusivo sandalias tany | 30,000 | 89,900 | 59,900 | 59,900 | 0.666 | 1/1 | 0.999 | 105 | VERIFIED | 5·5·3 VaVe··St·· | 3,238 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/455572/1716392996promo.PNG) |
| 35 | portavasos de diseño x 6 unidades | 12,000 | 20,000 | 8,000 | 8,000 | 0.400 | 1/1 | 0.999 | 697 | VERIFIED | 5·5·3 VaVe··St·· | 16,818 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/166147/17023058851702305885Mike.png) |
| 36 | sachet 7 dias capsulas ke-ma | 13,500 | 13,500 | 0 | 0 | 0 | 1/1 | 0.999 | 270 | VERIFIED | 5·5·3 ··VeFoSt·· | 39,425 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1084719/17238164924.jpg) |
| 37 | camiseta tipo polo varons essentials | 26,000 | 40,000 | 14,000 | 14,000 | 0.350 | 1/1 | 0.999 | 189 | VERIFIED | 5·5·3 VaVe··St·· | 19,938 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1583835/1753795974CARRUSEL-VARONS-essenntials--ENERO_01.png) |
| 38 | aceite erótico sex oral comestible | 10,000 | 20,000 | 10,000 | 10,000 | 0.500 | 1/1 | 0.999 | 790 | VERIFIED | 5·5·3 VaVe··St·· | 9,418 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1223818/1726842222WhatsApp%20Image%202024-09-21%20at%203.20.24%20AM.jpeg) |
| 39 | alpha bites gomas 60 uni | 25,000 | 25,000 | 0 | 0 | 0 | 1/1 | 0.999 | 578 | VERIFIED | 5·5·3 ··Ve··StDe | 38,315 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/2098795/177256672620667%20%281%29.png) |
| 40 | 796 poedagar doble calendario metal dama | 45,000 | — | — | — | — | 1/1 | 0.999 | 143 | VERIFIED | 5·5·3 VaVe··St·· | 40,467 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/2277644/ac29d8c6-d0ce-4e4f-96d6-fd0a7b4cf66a.png) |
| 41 | tapete entrada vector | 12,000 | 20,000 | 8,000 | 8,000 | 0.400 | 2/2 | 0.999 | 161 | VERIFIED | 5·5·3 VaVe··St·· | 10,075 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1937169/17593504734.jpeg) |
| 42 | reloj pulsera plateado | 23,000 | — | — | — | — | 1/1 | 0.991 | 357 | PENDING | 5·5·3 VaVe··St·· | 46,818 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/570895/1703100156WhatsApp%20Image%202023-12-18%20at%204.08.14%20PM.jpeg) |
| 43 | eliminador olor baño peti poop-unidad | 15,000 | 39,900 | 24,900 | 24,900 | 0.624 | 1/1 | 0.999 | 247 | VERIFIED | 5·5·3 VaVe··St·· | 4,244 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/494596/1699659138D_NQ_NP_923936-MCO54434521583_032023-O.jpg) |
| 44 | tapete antideslizante | 11,000 | 22,000 | 11,000 | 11,000 | 0.500 | 1/1 | 0.999 | 126 | VERIFIED | 5·5·3 VaVe··St·· | 10,505 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1453186/1783115827ChatGPT%20Image%203%20jul%202026,%2004_21_03%20p.m..png) |
| 45 | 4567-2 juego laberinto balines | 13,000 | — | — | — | — | 1/1 | 0.999 | 1,800 | VERIFIED | 5·5·3 VaVe··St·· | 37,225 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/571966/17031672464567-2-SL-1.jpg) |
| 46 | 4567-2 juego laberinto balines | 13,000 | — | — | — | — | 1/1 | 0.999 | 600 | VERIFIED | 5·5·3 VaVe··St·· | 38,230 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/572894/170319961517031672454567-2-AZ.jpg) |
| 47 | papel seda x100 hojas superficie suave | 27,900 | — | — | — | — | 1/1 | 0.999 | 300 | VERIFIED | 5·5·3 Va··FoSt·· | 39,198 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/2049217/17692023195.png) |
| 48 | conjunto alemania 2026 | 45,000 | 75,000 | 30,000 | 30,000 | 0.400 | 1/1 | 0.999 | 210 | VERIFIED | 5·5·3 Va··FoSt·· | 17,118 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/2100927/1772757172conjunto-nino-alemania-segunda-equipacion-2026.jpg) |
| 49 | carro de carreras labubu | 23,000 | — | — | — | — | 1/1 | 0.999 | 260 | VERIFIED | 5·5·3 VaVe··St·· | 39,446 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/2034374/1768013297WhatsApp%20Image%202026-01-09%20at%209.46.47%20PM.jpeg) |
| 50 | set x3 de cepillos cleanhome | 11,502 | 59,900 | 48,398 | 25,304 | 0.808 | 1/1 | 0.999 | 149 | VERIFIED | 5·5·3 ··Ve··StDe | 580 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/535357/1708137603setx3%20cepillo1.png) |

## 8. Columnas persistidas

El build tiene las columnas de ranking escritas en 144,843 filas de `winners_v2` (`ranking-v4f` en 144,843 filas); entregables persistidos: **40,441**; recalculados aquí con `ranking-v4f`: **40,419**. Frente al cálculo de este informe (listados de este momento): `is_deliverable` difiere en 28 candidatos; `rank_v2` difiere en 35,386 de 40,416 entregables en ambos (máx. |Δ| = 22; un cambio arriba desplaza a todos los de abajo); el top-100 persistido y el recalculado comparten 100 de 100. El loader y los hashes cambian `products` / `image_hashes` mientras tanto (H-265).

_Tiempo: 460.2 s._
