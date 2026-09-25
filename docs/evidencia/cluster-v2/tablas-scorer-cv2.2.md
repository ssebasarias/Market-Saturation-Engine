# Tablas — scorer calibrado en clustering y ganadores (`cv2.1` → `cv2.2`)

Generado por `py scripts/cluster_scorer_report.py` sobre `mse_dev` (solo lectura; la puntuación de ganadores es en seco). No editar a mano.

## 1. Bandas entre proveedores: antes / después del scorer

| banda | `cv2.1` | `cv2.2` | diferencia |
|---|---|---|---|
| ACCEPT | 11,376 | 11,509 | +133 |
| GRAY | 159,617 | 74,602 | -85,015 |
| REJECT | 530,552 | 615,434 | +84,882 |

`band_source` en `cv2.2` (qué decidió la banda final):

| band_source | banda | pares |
|---|---|---|
| RULES | REJECT | 530,474 |
| SCORER | REJECT | 84,882 |
| NULL (GRAY) | GRAY | 74,602 |
| RULES | ACCEPT | 11,360 |
| SCORER | ACCEPT | 133 |
| JUDGE | REJECT | 78 |
| JUDGE | ACCEPT | 16 |

Los pares GRAY de `cv2.1` en `cv2.2` (motivo previo → motivo nuevo; Σ p = duplicados esperados):

| motivo en cv2.1 | motivo en cv2.2 | pares | p media | Σ p |
|---|---|---|---|---|
| GRAY_NO_VISUAL | GRAY_NO_VISUAL | 16,384 | 0.0184 | 301.2 |
| GRAY_NO_VISUAL | SCORER_REJECT | 4,348 | 0.0013 | 5.6 |
| GRAY_VISUAL | SCORER_REJECT | 80,485 | 0.0026 | 212.1 |
| GRAY_VISUAL | GRAY_VISUAL | 58,121 | 0.0551 | 3,202.3 |
| GRAY_VISUAL | SCORER_ACCEPT | 133 | 0.9220 | 122.6 |
| JUDGE_UNSURE | JUDGE_UNSURE | 18 | 0.0181 | 0.3254 |
| JUDGE_UNSURE | SCORER_REJECT | 3 | 0.0020 | 0.0059 |
| JUDGE_WEAK_DIFFERENT | JUDGE_WEAK_DIFFERENT | 79 | 0.0208 | 1.6 |
| JUDGE_WEAK_DIFFERENT | SCORER_REJECT | 46 | 0.0013 | 0.0595 |

Zona gris que queda en `cv2.2` (clase `a` = toca un clúster con ≤ 2 proveedores en la 1.ª pasada):

| clase | sin visual | pares | Σ p | p mediana | p90 |
|---|---|---|---|---|---|
| a | 0 | 54,235 | 2,898.9 | 0.0278 | 0.1730 |
| a | 1 | 15,240 | 278.3 | 0.0161 | 0.0282 |
| b | 0 | 3,903 | 304.1 | 0.0303 | 0.2114 |
| b | 1 | 1,224 | 24.1 | 0.0161 | 0.0500 |

- `SCORER_REJECT`: 84,882 pares, Σ p = 217.8 duplicados esperados que se dan por distintos (p máx 0.003779).
- `SCORER_ACCEPT`: 133 pares; 1 valor(es) distinto(s) de p (0.922011–0.922011): la isotónica es escalonada y el umbral 0.90 coincide con su último bloque; `fused` medio 0.830 (mín 0.684); sin visual: 0.
- `pair_scores` ps1 tiene 4,798 valores distintos de `p_same` en 701,545 pares.

## 2. Clústeres: qué cambió con las aristas y los rechazos del scorer

- 133 pares `SCORER_ACCEPT`; 39 quedaron dentro del mismo clúster PRODUCT de `cv2.2` (el average-linkage no unió los otros 94); 37 clústeres de `cv2.2` contienen al menos una arista SCORER interna.
- Proveedores de esos 37 clústeres: 2: 30, 3: 6, 5: 1.

Clústeres de `cv2.1` con ≤ 2 proveedores: 20,815. Proveedores del clúster de `cv2.2` que contiene a su representante:

| k en cv2.1 | k en cv2.2 | clústeres |
|---|---|---|
| 1 | 1 | 18,824 |
| 1 | 2 | 51 |
| 1 | 3 | 5 |
| 1 | ≥4 | 1 |
| 2 | 1 | 2 |
| 2 | 2 | 1,927 |
| 2 | 3 | 5 |

- **Ganaron proveedores 62** de esos clústeres: 59 en un clúster con arista SCORER interna y 3 sin ella (el average-linkage reordenó las fusiones).
- Clústeres de `cv2.1` con ≥ 3 proveedores cuyo representante quedó en un clúster con **menos** proveedores en `cv2.2`: 3 (una arista nueva cambia el orden de fusión del average-linkage).

Ejemplos (≤ 2 proveedores que ganaron proveedores por una arista SCORER):

| título (cv2.1) | k antes | k después | listings después | título del clúster nuevo |
|---|---|---|---|---|
| rodillera deportiva correas ajustable x1 | 1 | 5 | 5 | rodillera deportiva correas ajustable x1 |
| camara tipo gopro deportiva 4k | 1 | 3 | 3 | camara deportiva 4k para moto o bici |
| crispetera eléctrica | 2 | 3 | 3 | crispetera eléctrica |
| extractor de puntos | 1 | 3 | 3 | extractor de puntos negros y espinillas |
| extractor de puntos negros y espinillas | 2 | 3 | 3 | extractor de puntos negros y espinillas |
| limpiador de brochas de maquillaje elect | 2 | 3 | 3 | limpiador de brochas de maquillaje elect |
| makeup brush cleaner lavadora de broch | 1 | 3 | 3 | limpiador de brochas de maquillaje elect |
| mini wafflera eléctrica de mickey | 1 | 3 | 3 | mini wafflera eléctrica de mickey |
| mini waflera antiadherente mickey mouse | 2 | 3 | 3 | mini wafflera eléctrica de mickey |
| yara lattafa replica 1.1 | 2 | 3 | 3 | yara lattafa replica 1.1 |
| yara lattafaperfumero | 1 | 3 | 3 | yara lattafa replica 1.1 |
| 3d lampara de noche led galaxia bola cri | 1 | 2 | 2 | 3d lampara de noche led galaxia bola cri |

| título (cv2.1) | k antes | k después |
|---|---|---|
| molino de pimienta y sal x 2 | 4 | 3 |
| hervidor de agua plegable en silicona | 5 | 2 |
| cámara lámpara de seguridad wifi 1080p v | 5 | 4 |

## 3. Muestra de pares `SCORER_ACCEPT` para revisar a ojo (`cv2.2`, 10 al azar, semilla 20260925)

| # | A (título · proveedor · precio) | B (título · proveedor · precio) | p_same | visual | título | fused | fotos |
|---|---|---|---|---|---|---|---|
| 1 | cinta led 12v por 5 metros multicolor · 660294 · $23,850 | cinta led multicolor luz 5mts · 671741 · $17,000 | 0.9220 | 0.9510 | 0.8237 | 0.9001 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1944086/1759245610CINTA RGB 12V .png) / [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1999672/1763573912cinta led 5m.png) |
| 2 | irrigador bucal 4 puntas · 13615 · $22,000 | irrigador bucal · 109032 · $18,000 | 0.9220 | 0.9474 | 0.8215 | 0.8970 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/273485/17018965461701896546211.PNG) / [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/2153865/1779204284Captura de pantalla 2026-05-16 130959.jpg) |
| 3 | picador 2 litros sokany · 27764 · $58,000 | picador electrico sokany 400w 2 litros · 67745 · $43,000 | 0.9220 | 0.9253 | 0.7864 | 0.8697 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/2054708/1769529705Captura de pantalla 2026-01-27 104939.png) / [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/2097776/1774385651picador sokany.webp) |
| 4 | camiseta versión jugador de la selección · 64425 · $53,000 | camiseta selección colombia 2026 · 333643 · $29,990 | 0.9220 | 0.9424 | 0.6771 | 0.8363 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/2119325/1774893694WhatsApp_Image_2026-03-27_at_11.56.19__1_-removebg-preview.png) / [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/2134270/1776793771WhatsApp Image 2026-04-21 at 11.55.50.jpeg) |
| 5 | cámara lámpara de seguridad wifi 1080p v · 39512 · $32,890 | camara bombillo 1 lente · 49923 · $40,300 | 0.9220 | 0.9462 | 0.5751 | 0.7977 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/579219/1703870259Camara E27.jpg) / [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1817317/1747753109photo_4904679397802487354_x.jpg) |
| 6 | set de arte de 208 piezas · 75050 · $40,000 | set kit arte niños maleta crayon acuarel · 143599 · $40,000 | 0.9220 | 0.9492 | 0.5568 | 0.7923 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/484449/1699170718Set  de arte de 208 piezas kali multi store 1.png) / [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/711050/1710440048D_NQ_NP_696987-MCO72065249532_102023-O.jpg) |
| 7 | combo tensiometro brazo con voz + oximetro · 25238 · $39,000 | oximetro digital · 35040 · $29,500 | 0.9220 | 0.9045 | 0.6091 | 0.7863 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1010901/1721858525Diseño sin título (26).png) / [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1665900/1739222737D_NQ_NP_2X_828087-MLU73028925498_112023-F.webp) |
| 8 | kit parrillero x 18 piezas acero asados · 204867 · $43,000 | juego utensilios bbq 18 pz · 73779 · $46,800 | 0.9220 | 0.9482 | 0.5062 | 0.7714 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/2099859/1772661655Captura de pantalla 2026-02-17 163036.png) / [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/2150417/177870076513.jpg) |
| 9 | muñequera · 73779 · $13,200 | correa de compresión muñeca · 5036 · $11,600 | 0.9220 | 0.9391 | 0.4827 | 0.7565 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1816421/1747069987Muñequera ND-059.png) / [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/2149467/1778611590WhatsApp Image 2026-05-12 at 1.34.08 PM.jpeg) |
| 10 | audífonos inalámbricos 2da generación · 187148 · $45,000 | air pods 2 generación tipo c · 175610 · $42,000 | 0.9220 | 0.9301 | 0.4591 | 0.7417 | [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1654362/1738729287SEGUNDA GENERACION.jpg) / [foto](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1831939/17482859644.png) |

Lectura a mano de la muestra: ver la evidencia (§4).

## 4. Ganadores: efecto del clustering y efecto de `q = p_same` por separado

Las cuatro combinaciones se puntúan en seco con el mismo código (`winner_score` wv2.2, α = 0.10, π = 1, `q` por tramo fijada a la corrida persistida de cada build). «q por tramo» = sin `pair_scores` (wv2.2); «q = p_same» = wv2.3 (D-148).

| build | q | 1–2 prov. | candidatos α=0.10 | FDR del conjunto | p_low de corte | estados (todos) | estados (candidatos) | Σ q·tamaño en candidatos |
|---|---|---|---|---|---|---|---|---|
| `cv2.1` | q por tramo | 20,815 | 13,427 | 0.0417 | 0.8002 | PENDING 14,619, REJECTED 3, UNVERIFIED 2,496, VERIFIED 4,346 | PENDING 6,628, UNVERIFIED 2,477, VERIFIED 4,322 | 1,856.2 |
| `cv2.1` | q = p_same | 20,815 | 16,842 | 0.0286 | 0.8003 | PENDING 14,619, REJECTED 3, UNVERIFIED 2,496, VERIFIED 4,346 | PENDING 10,043, UNVERIFIED 2,477, VERIFIED 4,322 | 1,289.0 |
| `cv2.2` | q por tramo | 20,782 | 15,148 | 0.0374 | 0.8003 | PENDING 12,886, REJECTED 3, UNVERIFIED 2,721, VERIFIED 5,826 | PENDING 6,670, UNVERIFIED 2,701, VERIFIED 5,777 | 1,805.7 |
| `cv2.2` | q = p_same | 20,782 | 16,961 | 0.0264 | 0.8000 | PENDING 12,886, REJECTED 3, UNVERIFIED 2,721, VERIFIED 5,826 | PENDING 8,483, UNVERIFIED 2,701, VERIFIED 5,777 | 1,139.3 |

Filas persistidas en `winners_v2`: `cv2.1` 13,427 candidatos de 21,464 (modelo wv2.2); `cv2.2` 16,961 candidatos de 21,436 (modelo wv2.3).

## 5. Sensibilidad de los candidatos de `cv2.2` a la escala de p (¿y si ps1 subestima?)

| variante | candidatos | FDR del conjunto | candidatos PENDING | Σ q·tamaño en candidatos |
|---|---|---|---|---|
| p × 0.5 | 17,698 | 0.0235 | 9,220 | 909.2 |
| p × 1 | 16,961 | 0.0264 | 8,483 | 1,139.3 |
| p × 2 | 15,997 | 0.0294 | 7,519 | 1,347.9 |
| p × 5 | 14,271 | 0.0302 | 5,793 | 1,411.9 |
| p × 10 | 12,944 | 0.0291 | 4,466 | 1,365.4 |
| q por tramo (sin pair_scores) | 15,148 | 0.0374 | 6,670 | 1,805.7 |

- Riesgo residual en los 16,961 candidatos de `cv2.2`: 55,926 pares `SCORER_REJECT` que podrían añadir un proveedor tocan 7,211 candidatos, con Σ p = 152.5 duplicados esperados que ya no se cuentan; los 37,632 pares grises pendientes suman Σ p = 782.8.

## 6. Transiciones de estado de los candidatos (por el representante del clúster)

| `cv2.1` (q por tramo) | `cv2.2` candidato (q = p_same) | clústeres |
|---|---|---|
| candidato PENDING | PENDING | 4,938 |
| candidato VERIFIED | VERIFIED | 4,322 |
| no candidato | PENDING | 3,545 |
| candidato UNVERIFIED | UNVERIFIED | 2,477 |
| candidato PENDING | VERIFIED | 1,391 |
| candidato PENDING | UNVERIFIED | 179 |
| no candidato | VERIFIED | 64 |
| no candidato | UNVERIFIED | 45 |

- Candidatos VERIFIED de `cv2.2` cuyos pares grises resolvió solo el scorer (sin juez): 1,455.

## 7. Top-20: `cv2.1` frente a `cv2.2` (filas persistidas, `winner_score` wv2.2)

| rank cv2.2 | título | prov. | p_low | estado | rank cv2.1 | p_low cv2.1 | estado cv2.1 |
|---|---|---|---|---|---|---|---|
| 1 | pin de uñas | 1 | 0.9977 | PENDING | 411 | 0.9909 | PENDING |
| 2 | power sex | 1 | 0.9995 | VERIFIED | 1 | 0.9995 | VERIFIED |
| 3 | control remoto smart tv curvo | 1 | 0.9995 | VERIFIED | 6,398 | 0.9625 | PENDING |
| 4 | royal-winter-cap | 1 | 0.9995 | VERIFIED | 2 | 0.9995 | VERIFIED |
| 5 | super removedor de uñas | 1 | 0.9995 | VERIFIED | 3 | 0.9995 | VERIFIED |
| 6 | esfero encauchetado dinosaurio | 1 | 0.9995 | VERIFIED | 4 | 0.9995 | VERIFIED |
| 7 | calzado zapato ortopédico versalles | 1 | 0.9995 | VERIFIED | no candidato | 0.7910 | PENDING |
| 8 | reloj pulsera tipo joya en estuche | 1 | 0.9995 | VERIFIED | 5 | 0.9995 | VERIFIED |
| 9 | malla metalica pajarito de 1/2 x 30 mts | 1 | 0.9995 | VERIFIED | 6 | 0.9995 | VERIFIED |
| 10 | billetera cuero castell trama | 1 | 0.9995 | VERIFIED | 7 | 0.9995 | VERIFIED |
| 11 | esfero encauchetado garas felinas | 1 | 0.9995 | VERIFIED | 8 | 0.9995 | VERIFIED |
| 12 | pin uñas | 1 | 0.9995 | VERIFIED | 9 | 0.9995 | VERIFIED |
| 13 | cable auxiliar 3.5 mm macho macho 1.5mts | 1 | 0.9995 | VERIFIED | 10,906 | 0.9050 | PENDING |
| 14 | muñeco godzilla articulado figura 3d fot | 1 | 0.9995 | VERIFIED | 10 | 0.9995 | VERIFIED |
| 15 | cortina flecos para fiesta | 1 | 0.9995 | VERIFIED | 11 | 0.9995 | VERIFIED |
| 16 | cortina cuadros metalizada fiesta | 1 | 0.9995 | VERIFIED | 12 | 0.9995 | VERIFIED |
| 17 | sierra de mano portatil | 1 | 0.9995 | VERIFIED | 11,879 | 0.8583 | PENDING |
| 18 | repuesto trapera microfibra 250gr | 1 | 0.9995 | VERIFIED | 6,417 | 0.9625 | PENDING |
| 19 | spray eliminación de lipomas | 1 | 0.9995 | VERIFIED | 13 | 0.9995 | VERIFIED |
| 20 | ángel macramé hecho a mano para navidad | 1 | 0.9995 | VERIFIED | 14 | 0.9995 | VERIFIED |

Los del top-20 de `cv2.1` que salieron del top-20 de `cv2.2`:

| rank cv2.1 | título | prov. | p_low | estado | rank cv2.2 | p_low cv2.2 | estado cv2.2 | prov. cv2.2 |
|---|---|---|---|---|---|---|---|---|
| 15 | kit proteccion tipo panal | 1 | 0.9995 | VERIFIED | 22 | 0.9995 | VERIFIED | 1 |
| 16 | accesorio para smartwach | 1 | 0.9995 | VERIFIED | 23 | 0.9995 | VERIFIED | 1 |
| 17 | gorra de mujer travel hair | 1 | 0.9995 | VERIFIED | 24 | 0.9995 | VERIFIED | 1 |
| 18 | pestaña postiza punto s-m-l por 12 unds | 1 | 0.9995 | VERIFIED | 25 | 0.9995 | VERIFIED | 1 |
| 19 | manito rascadora de espalda de colores | 1 | 0.9995 | VERIFIED | 27 | 0.9995 | VERIFIED | 1 |
| 20 | regla medición de drenaje multifuncional | 1 | 0.9995 | VERIFIED | 28 | 0.9995 | VERIFIED | 1 |

- Coinciden 14 de 20 (por el representante del clúster).

(129 s)
