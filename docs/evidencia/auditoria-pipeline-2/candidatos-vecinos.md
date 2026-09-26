# Auditoría 2 · candidatos de `cv2.5` con vecinos visuales fuertes de otro proveedor sin fusionar

- Generado por `py scripts/analysis/auditoria2_candidatos.py --neighbours <csv de auditoria2_extraer_vecinos_candidatos.py>` el 2026-09-25 22:41 (hora local, UTC-0500).
- BD `mse_dev` (solo lectura: sesión `READ ONLY`), build de clústeres `cv2.5` (foto con corte `2026-09-25T15:00:00-05:00`), identidad `sg-v1`.
- Tablas generadas por script; nada se copió a mano.

## 1. Pares de candidatos con un vecino de otra identidad en otro clúster (visual ≥ 0.85)

34,852 pares (de 42,398 pares con visual ≥ 0.85 que tocan candidatos). Clase = decisión final del build sobre el par.

| decisión del par | 0.85–0.90 | 0.90–0.93 | 0.93–0.953 | ≥ 0.953 | pares | candidatos tocados |
|---|---:|---:|---:|---:|---:|---:|
| GRAY pendiente | 24,472 | 2,007 | 394 | 0 | 26,873 | 9,790 |
| REJECT regla PRICE_GAP | 5,181 | 819 | 301 | 192 | 6,493 | 1,637 |
| REJECT scorer (p < 0.005) | 1,327 | 0 | 0 | 0 | 1,327 | 502 |
| ACCEPT sin fusionar | 47 | 11 | 5 | 58 | 121 | 97 |
| REJECT etiqueta | 37 | 1 | 0 | 0 | 38 | 38 |
| **total** | 31,064 | 2,838 | 700 | 250 | 34,852 | 10,428 |

### 1.1 Candidatos con al menos un vecino así, por umbral del vecino más fuerte

| grupo | candidatos | ≥ 0.85 | ≥ 0.90 | ≥ 0.93 | ≥ 0.953 |
|---|---:|---:|---:|---:|---:|
| todos los candidatos | 51,298 | 10,428 (20.3 %) | 2,259 (4.4 %) | 536 (1.0 %) | 115 (0.2 %) |
| entregables | 24,791 | 5,230 (21.1 %) | 1,119 (4.5 %) | 260 (1.0 %) | 50 (0.2 %) |
| top-100 del tester (`rank_v2` ≤ 100) | 100 | 4 (4.0 %) | 0 (0.0 %) | 0 (0.0 %) | 0 (0.0 %) |
| candidatos VERIFIED | 21,665 | 258 (1.2 %) | 95 (0.4 %) | 57 (0.3 %) | 40 (0.2 %) |

### 1.2 Decisión sobre el vecino más fuerte (≥ 0.90) de cada candidato

| decisión | candidatos | entregables |
|---|---:|---:|
| GRAY pendiente | 1,903 | 986 |
| REJECT regla PRICE_GAP | 298 | 97 |
| REJECT scorer (p < 0.005) | 0 | 0 |
| ACCEPT sin fusionar | 57 | 36 |
| REJECT etiqueta | 1 | 0 |

## 2. Riesgo de falso ganador por vecinos fuertes sin fusionar

q por unidad = tasa de «mismo producto» de la cola `gray` en la banda del par más fuerte (0.85–0.90 22.9%, 0.90–0.93 45.5%, 0.93–0.953 78.6%; ≥ 0.953 96.6% de todas las colas); q = 0 si el par lo rechazó una etiqueta, el juez o `PRICE_GAP`. Falso ganador = k + identidades nuevas ≥ 3. **Solo cuenta vecinos ≥ 0.85**; el modelo del build cuenta todos los pares pendientes con q = `p_same` (subconfiado, H-243) más ρ y λ.

| grupo | candidatos | falsos esperados por vecinos ≥ 0.85 (esta auditoría) | falsos esperados según el build (Σ 1 − P(S≤2)) | candidatos con P(falso) ≥ 0.5 |
|---|---:|---:|---:|---:|
| todos los candidatos | 51,298 | 1,831 (3.6 %) | 1,406 (2.7 %) | 1,035 |
| entregables | 24,791 | 854 (3.4 %) | 741 (3.0 %) | 422 |
| top-100 del tester | 100 | 0 (0.1 %) | 0 (0.1 %) | 0 |
| k = 1 | 50,142 | 1,796 (3.6 %) | 1,288 (2.6 %) | 1,030 |
| k = 2 | 1,156 | 35 (3.0 %) | 118 (10.2 %) | 5 |

- 115 candidatos tienen un vecino ≥ 0.90 sin fusionar cuyo clúster ya tiene ≥ 2 identidades nuevas: si es el mismo producto, el candidato es un **fragmento de un producto saturado** (H-018) y pasa a ≥ 3 de golpe.

### 2.1 Tamaño de la cola de verificación en la cabeza de la lista (propuesta c)

| grupo | candidatos | pares GRAY pendientes (todas las bandas, `breakdown`) | GRAY de otra identidad ≥ 0.85 | ≥ 0.90 | candidatos con alguno ≥ 0.85 | horas de juez qwen3:8b para los ≥ 0.85 (11.53 s/par, H-067) |
|---|---:|---:|---:|---:|---:|---:|
| top-100 entregables (`rank_v2`) | 100 | 46 | 4 | 0 | 2 | 0.0 h |
| top-500 entregables (`rank_v2`) | 500 | 259 | 21 | 0 | 17 | 0.1 h |
| top-1000 entregables (`rank_v2`) | 1,000 | 641 | 55 | 1 | 40 | 0.2 h |
| top-5000 entregables (`rank_v2`) | 5,000 | 3,425 | 298 | 8 | 228 | 1.0 h |
| todos los entregables | 24,791 | 86,293 | 12,245 | 1,213 | 4,999 | 39.2 h |

- Uno-a-uno por proveedor (propuesta g): de 24,964 combinaciones (listado candidato, identidad vecina) con visual ≥ 0.85, 3,681 tienen ≥ 2 listados de esa misma identidad cerca (13,569 de 34,852 pares): en esos casos a lo sumo uno es «el mismo producto» (o son variantes del vecino entre sí).

### 2.2 Vecinos ≥ 0.90 rechazados por `PRICE_GAP` (precio × 4 o más)

- 1,312 pares distintos; **357** (27 %) tienen en algún título una señal de paquete o mayoreo (`x5`, `docena`, `caja`, `paquete`, `por mayor`, `12 unid`…; combos y kits no cuentan); en 98 el cociente de precios coincide (± 40 %) con la cantidad de `title_signals`; en 149 el cociente es ≈ 10 sin señal de paquete (posible cero de más en el precio).
- `PRICE_GAP` acierta 32/32 en las etiquetas (calibración §1), pero esas etiquetas tienen visual < 0.85: con visual ≥ 0.90 no hay ningún par etiquetado. Según D-215 un paquete de un consumible es VARIANT (mismo producto para contar proveedores), así que esta regla puede esconder competidores mayoristas.

### 2.3 Entregables cuya foto principal es genérica o un marcador («PRODUCTO PRIVADO», logos)

- `image_duplicates.generic_main_image_products` sobre el listado representativo: **240** de 24,791 entregables (1.0 %); en el top-100 del tester: 0. La compuerta `sin_foto` de ranking-v2 no los excluye (la foto descarga bien) y sus «vecinos» visuales son otros marcadores (coseno ≥ 0.95).

## 3. Prueba limpia con el lote `b03` (etiquetado después de construir `cv2.5`)

- Pares `winner_neighbor` de b03: 113 (vecinos pendientes GRAY/ACCEPT de los candidatos de `cv2.5` en orden de `rank`, puestos [3, 51239]); tocan **122** candidatos (42 entregables).
- Candidatos con al menos un vecino etiquetado SAME/VARIANT (duplicado no fusionado): **35/122** (29 %).
- De ellos, pasan a ≥ 3 identidades al sumar el clúster del vecino: **0/122** (falsos ganadores confirmados por la etiqueta). El resto sube de 1 a 2 identidades y sigue siendo ganador por la regla ≤ 2.

## 4. 20 ejemplos: entregables mejor ordenados (`rank_v2`) con un vecino fuerte de otra identidad sin fusionar

Estratificados por la decisión sobre el vecino más fuerte: 8 GRAY pendientes (visual ≥ 0.90), 4 ACCEPT sin fusionar, 8 rechazados por `PRICE_GAP` (visual ≥ 0.93).

Fotos: `services/image_urls.resolve_image_url` sobre `products.url_image_s3` (o la primera de la galería). Veredicto visual en la evidencia principal (§2.5).

| rank_v2 | candidato (pid · título · precio) | vecino (pid · título · precio) | visual | decisión | p_same | fotos |
|---|---:|---:|---:|---:|---:|---:|
| 1,141 | 2001553 · Lienzo 5 Piezas El Arbol de la Paz Rojo · 119,999 | 847167 · REFERENCIA SELECCIONADA 20 · 94,000 | 0.903 | GRAY pendiente (GRAY_VISUAL) | 0.043 | [a](https://d39ru7awumhhs2.cloudfront.net/colombia/products/2001553/1763744827LCADLPRMC.jpg) · [b](https://d39ru7awumhhs2.cloudfront.net/colombia/products/847167/REF-SELEC-15.png) |
| 1,516 | 683447 · Juego Brocas corte Cerámica 6 a 80mm(3") · 55,000 | 221638 · BROCAS DIAMANTADAS EN JUEGO X 4 UNIDADES · 13,900 | 0.903 | GRAY pendiente (GRAY_VISUAL) | 0.033 | [a](https://d39ru7awumhhs2.cloudfront.net/colombia/products/683447/1709312896copa ceramica.webp) · [b](https://d39ru7awumhhs2.cloudfront.net/colombia/products/221638/17023005121702300512WhatsApp Image 2023-04-03 at 8.17.28 PM.jpeg) |
| 1,638 | 2095310 · Varysbiotic Circulation Support · 26,500 | 2125578 · VIL VarYs Biotic - Tratamiento várices · 20,500 | 0.911 | GRAY pendiente (GRAY_VISUAL) | 0.071 | [a](https://d39ru7awumhhs2.cloudfront.net/colombia/products/2095310/1772132587Copia_de_CAPSULAS_VARYSBIOTIC.webp) · [b](https://d39ru7awumhhs2.cloudfront.net/colombia/products/2125578/1775688613Copia de PIEZAS capsulas -27.jpg) |
| 1,785 | 2077947 · Bolsa Laminacion Oficio Proteccion Termi · 176,900 | 409784 · Lámina para documentos · 500 | 0.912 | GRAY pendiente (GRAY_VISUAL) | 0.071 | [a](https://d39ru7awumhhs2.cloudfront.net/colombia/products/2077947/177047814413.png) · [b](https://d39ru7awumhhs2.cloudfront.net/colombia/products/409784/dace8463-c770-42dc-8cde-58eb037deb9b-descarga.jpg) |
| 2,067 | 1860345 · Kit De Cocina Para Camping Olla Y Sarten · 40,000 | 2109201 · PORTA SET OLLAS CAMPING MENAJE DS101 · 35,000 | 0.916 | GRAY pendiente (GRAY_VISUAL) | 0.064 | [a](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1860345/1750798140KIT DE OLLAS PARA CAMPING.jpg) · [b](https://d39ru7awumhhs2.cloudfront.net/colombia/products/2109201/177377626801 porta.jpg) |
| 2,840 | 2207940 · ASHWAN- D LIFE CON INVIMA · 28,000 | 2214884 · ASHWAN K5M GREENSOFG x 3 · 84,000 | 0.900 | GRAY pendiente (GRAY_VISUAL) | 0.071 | [a](https://d39ru7awumhhs2.cloudfront.net/colombia/products/2207940/1784650417ASHWAN-D LIFE  (1).png) · [b](https://d39ru7awumhhs2.cloudfront.net/colombia/products/2214884/1785275290WhatsApp Image 2026-07-28 at 11.02.40 AM.jpeg) |
| 3,886 | 2125578 · VIL VarYs Biotic - Tratamiento várices · 20,500 | 2095310 · Varysbiotic Circulation Support · 26,500 | 0.911 | GRAY pendiente (GRAY_VISUAL) | 0.071 | [a](https://d39ru7awumhhs2.cloudfront.net/colombia/products/2125578/1775688613Copia de PIEZAS capsulas -27.jpg) · [b](https://d39ru7awumhhs2.cloudfront.net/colombia/products/2095310/1772132587Copia_de_CAPSULAS_VARYSBIOTIC.webp) |
| 5,233 | 2135549 · LAMPARA PARA HOGAR DECORACION · 39,900 | 47684 · Astro Lamp Esfera · 10,000 | 0.910 | GRAY pendiente (GRAY_VISUAL) | 0.064 | [a](https://d39ru7awumhhs2.cloudfront.net/colombia/products/2135549/6f9f9862-e469-4d85-a80a-2c7c97a301a1.jpg) · [b](https://d39ru7awumhhs2.cloudfront.net/colombia/products/47684/1755357136Captura de pantalla 2025-08-16 101040.png) |
| 16,009 | 2093755 · DriveSafe Pro™ · 150,000 | 1817367 · Deportivo  SL -R117 · 61,000 | 1.000 | ACCEPT sin fusionar (PHASH) | 0.450 | [a](https://d39ru7awumhhs2.cloudfront.net/colombia/products/2093755/1772027632no disponible.png) · [b](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1817367/1759852000Imagen-no-disponible.png) |
| 16,791 | 2255697 · PRO. Base Matte MARRON CLARO · 60,450 | 2256797 · PRO. Base Matte · 60,450 | 0.979 | ACCEPT sin fusionar (VISUAL_HIGH) | 0.908 | [a](https://d39ru7awumhhs2.cloudfront.net/colombia/products/2255697/311dc905-e865-4fb0-ad2f-82b14efea5eb.webp) · [b](https://d39ru7awumhhs2.cloudfront.net/colombia/products/2256797/fd428de8-857e-4e3b-8c1d-bcd2ba8506a8.webp) |
| 16,844 | 1716412 · BISGLINATO DE MAGNESIO X 300G X 1 · 24,000 | 1889022 · Bisglinato De Magnesio X 300g X 3 · 77,000 | 0.887 | ACCEPT sin fusionar (VISUAL_TITLE) | 0.205 | [a](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1716412/1750512339Plantilla productos EXPLORA (25).png) · [b](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1889022/1753925049WhatsApp Image 2025-07-29 at 1.41.08 PM (1).jpeg) |
| 17,422 | 1864543 · Vaso De Licuadora Oster Reversible Compl · 115,000 | 2137607 · vaso de licuadora oster  expert · 70,000 | 0.874 | ACCEPT sin fusionar (VISUAL_TITLE) | 0.064 | [a](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1864543/1751391923Captura de pantalla 2025-07-01 123927.png) · [b](https://d39ru7awumhhs2.cloudfront.net/colombia/products/2137607/1777063867Captura de pantalla_24-4-2026_154914_web.whatsapp.com.jpeg) |
| 123 | 2010343 · Aspiradora Quita Piojos y Liendras · 26,000 | 2014051 · ASPIRADORA MATA PIOJOS · 25,000 | 0.980 | REJECT regla PRICE_GAP (PRICE_GAP) | 0.310 | [a](https://d39ru7awumhhs2.cloudfront.net/colombia/products/2010343/1764273394D_NQ_NP_2X_781834-MLU73213306415_122023-F.webp) · [b](https://d39ru7awumhhs2.cloudfront.net/colombia/products/2014051/1764909058Captura de pantalla 2025-12-04 233000.png) |
| 463 | 1710049 · HUMIFICADOR FLORES · 240,000 | 1335084 · HUMIFICADOR FLORAL A2406-448 · 24,000 | 0.992 | REJECT regla PRICE_GAP (PRICE_GAP) | 0.908 | [a](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1710049/1741460396image1 (3).jpeg) · [b](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1335084/1730850300w=1500,h=1500,fit=pad.avif) |
| 478 | 1763284 · combo primer dia mosquetero gimnasio · 534,000 | 2100194 · Tapete De Agua Para Bebés · 9,500 | 0.970 | REJECT regla PRICE_GAP (PRICE_GAP) | 0.064 | [a](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1763284/1745430923WhatsApp Image 2024-09-24 at 5.58.13 PM.jpeg) · [b](https://d39ru7awumhhs2.cloudfront.net/colombia/products/2100194/1772722078Frente - 2026-03-05T094547.570.png) |
| 500 | 1876572 · Jo Milano Game Royale X 100 ML ORIGINAL · 320,000 | 2217080 · GAME OF SPADES ROYALE · 60,000 | 0.987 | REJECT regla PRICE_GAP (PRICE_GAP) | 0.443 | [a](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1876572/17526151371000003705.png) · [b](https://d39ru7awumhhs2.cloudfront.net/colombia/products/2217080/4f590039-5be4-4fb5-a12e-3649b759fa9f.jpeg) |
| 674 | 2250472 · Barca local 1.1 por docena · 672,000 | 2250355 · CAMISETA PLAYER BARCELONA LOCAL 26/27 · 80,000 | 0.939 | REJECT regla PRICE_GAP (PRICE_GAP) | 0.064 | [a](https://d39ru7awumhhs2.cloudfront.net/colombia/products/2250472/82dc3985-1ceb-4cf8-85c3-5e4af4422ceb.jpeg) · [b](https://d39ru7awumhhs2.cloudfront.net/colombia/products/2250355/ad375b36-d512-48b8-93c7-48600f86d85d.jpeg) |
| 843 | 1310076 · Giorgio Armani Gio Profondo x 75 ml · 420,000 | 2187253 · ACQUA DI GIO PROFONDO 100 ML · 52,000 | 0.958 | REJECT regla PRICE_GAP (PRICE_GAP) | 0.310 | [a](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1310076/17280872851000448711.jpg) · [b](https://d39ru7awumhhs2.cloudfront.net/colombia/products/2187253/1782486956shopping - 2026-06-26T101534.566.webp) |
| 1,792 | 260977 · Sirena Alarma Estroboscópica · 52,900 | 1862698 · xMayor x5u Sirena Alarma Estroboscopica · 294,500 | 0.965 | REJECT regla PRICE_GAP (PRICE_GAP) | 0.310 | [a](https://d39ru7awumhhs2.cloudfront.net/colombia/products/260977/17018990521701899052sirena.jpg) · [b](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1862698/1751043825D_NQ_NP_2X_952034-MCO75343100438.png) |
| 2,350 | 1914424 · RESTAURADOR MARMOL y GRANITO X2 (CORATO) · 41,200 | 1763028 · Gafas Corato · 2,500 | 0.970 | REJECT regla PRICE_GAP (PRICE_GAP) | 0.205 | [a](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1914424/1756841433Diseño sin título (18).png) · [b](https://d39ru7awumhhs2.cloudfront.net/colombia/products/1763028/1763651666WhatsApp Image 2025-11-20 at 10.13.21 AM.jpeg) |

_Tiempo de generación: 20 s._
