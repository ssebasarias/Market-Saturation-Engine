# Fotos marcador por frecuencia · build `cv2.7`

- Universo: 167,740 listados (`cluster_membership_v2`, nivel PRODUCT); con pHash fiable de la foto principal: 156,696 (se descarta el hash si la misma URL tiene otro pHash en la galería, H-365).
- Detección vigente (`bands-v3`, `placeholder_main_images(small_files=False)`): **1,304** listados (hash_compartido 662, url 438, logo_reutilizado 134, hash_plano 63, hash_conocido 7).
- Regla por frecuencia (`services/placeholder_frequency.py`): familia de una foto = listados cuya foto principal está a Hamming ≤ h; es marcador si la familia tiene ≥ N `title_core` distintos **y** títulos incoherentes (coherencia < 0.5; la guarda que separa un banner de un producto viral vendido por muchos con la misma foto).

## 1. Cuántos listados marca cada variante

| Hamming ≤ | ≥ N title_core | coherencia | marcados | también vigente | nuevos | vigente no marcados |
|---|---:|---:|---:|---:|---:|---:|
| 0 | 3 | — | 6,330 | 1,163 | 5,167 | 141 |
| 0 | 3 | < 0.5 | 1,492 | 1,089 | 403 | 215 |
| 0 | 4 | — | 4,000 | 1,125 | 2,875 | 179 |
| 0 | 4 | < 0.5 | 1,203 | 1,070 | 133 | 234 |
| 0 | 6 | — | 2,684 | 1,064 | 1,620 | 240 |
| 0 | 6 | < 0.5 | 1,065 | 1,018 | 47 | 286 |
| 0 | 10 | — | 1,516 | 872 | 644 | 432 |
| 0 | 10 | < 0.5 | 876 | 848 | 28 | 456 |
| 2 | 3 | — | 8,395 | 1,165 | 7,230 | 139 |
| 2 | 3 | < 0.5 | 1,988 | 1,083 | 905 | 221 |
| 2 | 4 | — | 5,266 | 1,132 | 4,134 | 172 |
| 2 | 4 | < 0.5 | 1,530 | 1,063 | 467 | 241 |
| 2 | 6 | — | 3,264 | 1,070 | 2,194 | 234 |
| 2 | 6 | < 0.5 | 1,256 | 1,016 | 240 | 288 |
| 2 | 10 | — | 1,739 | 902 | 837 | 402 |
| 2 | 10 | < 0.5 | 985 | 870 | 115 | 434 |
| 4 | 3 | — | 12,480 | 1,174 | 11,306 | 130 |
| 4 | 3 | < 0.5 | 4,215 | 1,092 | 3,123 | 212 |
| 4 | 4 | — | 7,908 | 1,138 | 6,770 | 166 |
| 4 | 4 | < 0.5 | 2,922 | 1,069 | 1,853 | 235 |
| 4 | 6 | — | 4,648 | 1,079 | 3,569 | 225 |
| 4 | 6 | < 0.5 | 2,037 | 1,025 | 1,012 | 279 |
| 4 | 10 | — | 2,304 | 926 | 1,378 | 378 |
| 4 | 10 | < 0.5 | 1,346 | 894 | 452 | 410 |

## 2. Propuesta: Hamming ≤ 2, ≥ 4 `title_core` distintos, títulos incoherentes

- Marca **1,530** listados; 1,063 ya los marcaba la detección vigente y **467 son nuevos** (lista en `marcadores-nuevos.csv`).
- pHash distintos entre los nuevos: 295. Los 25 con más listados:

| pHash | listados nuevos | título de ejemplo | URL |
|---|---:|---:|---:|
| `b0cfcc49cb30cf34` | 16 | PRIVADO AUDIFONOS PRO 2025 | wumhhs2.cloudfront.net/colombia/products/1878797/1752942059Captura.JPG |
| `e4a3d29ec9d819a9` | 8 | ZINC GLUCONATE TOTAL HEALTH | cts/1987315/1762471476WhatsApp Image 2025-11-06 at 6.02.24 PM (3).jpeg |
| `eb3cbce1c0c39352` | 7 | COMBO SHILAJIT+ M LEON+ASHWANDHA+ S OMEG | products/1888640/1753905236D_NQ_NP_661816-MCO87720675716_072025-O.webp |
| `ead285ad8c33b331` | 6 | 5Bolsas 80x60cm Hermetica Empaque Al Vac | a/products/1845385/1749587737Captura de pantalla 2025-06-06 191021.png |
| `9d0964de5b92e741` | 5 | SANDALIA ROMANA | net/colombia/products/1282694/ea9d44d7-f456-4a1b-b409-1da9075b2d08.jpg |
| `f2e98ec17516cc92` | 5 | KITX 3 BAL + LIP + P | d39ru7awumhhs2.cloudfront.net/colombia/products/931896/17312835942.png |
| `96963c2d39c96566` | 5 | MOCHILA DAMA REF CARLOTA VLZ | oducts/1090066/1757950587WhatsApp Image 2025-09-15 at 10.32.34 AM.jpeg |
| `bef0c1096ed63839` | 5 | SANDALIA BELEVITA | roducts/1988644/1776706915WhatsApp Image 2026-01-06 at 6.40.40 PM.jpeg |
| `bbb1c587d8589529` | 5 | LipoGan | loudfront.net/colombia/products/790512/1713543556Producto sin foto.png |
| `d5d8431b9e959983` | 5 | Peach | .net/colombia/products/1336293/1728590538textured-white-background.jpg |
| `b369cc92633c4dc3` | 5 | CREMA PARA LIPOMAS | oducts/319756/17018821991701882199Untitled - 2023-07-17T094516.602.jpg |
| `bec3c931e4d8d294` | 4 | Afeitadora Eléctrica 4 En 1 Para Mujer: | products/1149151/1725198849D_NQ_NP_831595-MLU78219442398_082024-O.webp |
| `bbb1c54ecc38926a` | 4 | SILICONA CON FILTRO UV | ts/163696/17023060921702306092SILICONA CON FILTRO UV VOLT X 500ML.jpeg |
| `e1e69699d894ce61` | 4 | Pulsera Lazo Eterno | /products/1771071/1745594290derocha_store_market_nc-1687805256712.webp |
| `aa859dca9d252c9b` | 4 | Guadaña Husq 143RS WALBRO | u7awumhhs2.cloudfront.net/colombia/products/1831204/17497764706603.jpg |
| `b91bcaf2e4251987` | 4 | 1 TOBILLERA DEPORTIVA - benda | net/colombia/products/543427/1701723057imagen_2023-12-04_155037415.png |
| `b51f9f78e0c8c063` | 4 | ALUMAX (LIMPIADOR AUTOMOTRIZ) | t/colombia/products/2057483/1769725524MOK  - 2026-01-29T172429.882.png |
| `b366cc9999cc8c33` | 4 | ACEITE DE ARGAN KARSELL | umhhs2.cloudfront.net/colombia/products/1867162/1751592999AZG_0725.jpg |
| `e699996699669926` | 4 | TOLDILLO MOSQUITERO COPA DOBLE | ront.net/colombia/products/744135/1712078268Diseño sin título (21).png |
| `e699996699669964` | 4 | ROCIO DE ORO 60ML RENE CHARDON | 3106/17030849991703084999je1nePfhJK4t79dTUopmuPLUn9lv6vNw1Oopo9xB.jpeg |
| `fae0850fd195cc39` | 4 | Reflector solar 200 w | /colombia/products/2135289/17768758441768660834entrega-de-paquetes.png |
| `f3d98c263989669a` | 4 | Impermeabilizante sellador 500 ML x 2 | front.net/colombia/products/1047545/1723085247Aguacero 500 ML foto.png |
| `b38ccc33ccce9923` | 4 | Pantalonetas deportivas | t.net/colombia/products/1026075/1722287031Fondo producto de prueba.png |
| `f99c96c385c99169` | 4 | Brasier sin varillas YC. | cts/2131843/1776462914WhatsApp Image 2026-04-17 at 4.48.09 PM (2).jpeg |
| `fb4ac49d25e11a4e` | 4 | PRIVADO | nt.net/colombia/products/1853257/1750264270imagen de privatizacion.png |

## 3. Pares de `cv2.7` (entre proveedores) con un lado marcado solo por la regla nueva

| motivo | banda | pares | los dos lados nuevos |
|---|---:|---:|---:|
| LOW_SIGNAL | REJECT | 24,510 | 607 |
| PRICE_GAP | REJECT | 7,682 | 153 |
| GRAY_VISUAL | GRAY | 4,866 | 26 |
| SCORER_REJECT | REJECT | 3,105 | 48 |
| NO_VISUAL_LOW_TITLE | REJECT | 2,893 | 39 |
| VISUAL_TITLE | ACCEPT | 507 | 1 |
| GRAY_NO_VISUAL | GRAY | 370 | 4 |
| VISUAL_HIGH | ACCEPT | 299 | 3 |
| PHASH | ACCEPT | 149 | 88 |
| GRAY_PLACEHOLDER_PHOTO | GRAY | 98 | 0 |
| TITLE_EXACT | ACCEPT | 68 | 15 |
| GRAY_TEXT_IMAGE_PENDING | GRAY | 31 | 1 |
| GRAY_TITLE_LOW_VISUAL | GRAY | 30 | 0 |
| SCORER_ACCEPT | ACCEPT | 22 | 0 |
| GRAY_PACK_PRICE | GRAY | 18 | 2 |
| VISUAL_JACCARD | ACCEPT | 16 | 0 |
| GRAY_GENERIC_TITLE | GRAY | 15 | 0 |
| HUMAN_DIFFERENT | REJECT | 14 | 0 |
| TEXT_ONLY | ACCEPT | 8 | 0 |
| GRAY_MODEL_CODE | GRAY | 4 | 0 |

- ACCEPT que tocan un marcador nuevo: **1,069** (de ellos, por motivo, en la tabla). Con la guarda de `bands-v4` (marcador en `PHASH`, `VISUAL_HIGH`, `VISUAL_TITLE`, `VISUAL_JACCARD`) dejarían de aceptar los de esas reglas.

## 4. Pares etiquetados con visual ≥ 0.93: ¿los ve la detección?

Columnas: pares con algún lado / los dos lados marcados por la detección vigente, y por la vigente ∪ la regla por frecuencia.

| cola | etiqueta | pares | algún lado (vigente) | los dos (vigente) | algún lado (∪ frecuencia) | los dos (∪ frecuencia) |
|---|---:|---:|---:|---:|---:|---:|
| candidate_pairs:gray | DIFFERENT | 3 | 0 | 0 | 0 | 0 |
| candidate_pairs:gray | SAME | 8 | 0 | 0 | 0 | 0 |
| candidate_pairs:gray | UNSURE | 1 | 0 | 0 | 0 | 0 |
| candidate_pairs:gray | VARIANT | 3 | 0 | 0 | 0 | 0 |
| candidate_pairs:random | DIFFERENT | 1 | 0 | 0 | 0 | 0 |
| clusters_v2:intra | DIFFERENT | 1 | 0 | 0 | 0 | 0 |
| clusters_v2:intra | SAME | 30 | 0 | 0 | 0 | 0 |
| clusters_v2:intra | UNSURE | 1 | 1 | 1 | 1 | 1 |
| clusters_v2:intra | VARIANT | 1 | 0 | 0 | 0 | 0 |
| pair_decisions:winner_neighbor | SAME | 5 | 0 | 0 | 0 | 0 |
| rule:price_gap | DIFFERENT | 50 | 7 | 5 | 8 | 5 |
| rule:price_gap | SAME | 24 | 0 | 0 | 0 | 0 |
| rule:price_gap | UNSURE | 17 | 16 | 15 | 16 | 15 |
| rule:price_gap | VARIANT | 6 | 0 | 0 | 0 | 0 |
| rule:visual_title | DIFFERENT | 2 | 0 | 0 | 0 | 0 |
| rule:visual_title | SAME | 6 | 0 | 0 | 0 | 0 |
| rule:visual_title | VARIANT | 3 | 0 | 0 | 0 | 0 |

Tiempo total: 61 s.
