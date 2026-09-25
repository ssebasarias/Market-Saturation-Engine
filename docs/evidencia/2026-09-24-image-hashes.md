# Evidencia · 2026-09-24 · Hashes perceptuales de imágenes (fase 0c)

- **Actor:** agente-hashes · **Rama:** `feat/image-hashes` (desde `desarrollo@082280e`)
- **Objetivo:** hashear TODAS las imágenes de `product_images` (pHash/dHash/aHash)
  y medir cuántas fotos idénticas o casi idénticas hay entre proveedores
  distintos (etiquetas positivas gratuitas para calibrar; research 01 §5-§6).
- **Bitácora:** H-080…H-089, D-045…D-049. **Doc:** `docs/image-hashes.md`.
- **Resultado en una línea:** 62,120 de 63,700 imágenes hasheadas (97.5 %) en
  47.7 min. Hay **1,074 pares de productos de proveedores distintos con pHash
  idéntico** y 1,860 con distancia ≤ 4, pero casi la mitad de los idénticos son
  fotos genéricas (negro, blanco, "PRODUCTO PRIVADO"). Tras filtrarlas quedan
  **939 pares (1,387 productos, 509 proveedores)** como etiquetas positivas
  libres, con precisión visual de 19/20 a distancia 0, 19/20 a distancia 2 y
  15/20 (+3 variantes de color) a distancia 4.

## 1. Método

| Pieza | Detalle |
|---|---|
| Hashes | `imagehash` 4.3.2: `phash` (DCT 32→8×8), `dhash`, `average_hash`; 64 bits → 16 hex; `phash_int` = mismos bits como `bigint` con signo |
| Preproceso | orientación EXIF aplicada; transparencia aplanada sobre blanco; primer fotograma si es animada; imágenes truncadas → `DECODE_ERROR` (nunca se hashea media imagen) |
| URL | `product_images.url` es la clave S3 **cruda**; se codifica la clave completa (`quote(key, safe="/")`) |
| Descarga | aiohttp, 16 conexiones, tope global 25 req/s, timeout 20 s, 2 reintentos con backoff en timeout/5xx/429 (429/503 ⇒ tope a la mitad); una descarga por URL distinta; bytes en memoria, hasheados en un pool de 4 hilos y descartados (nada en disco) |
| Persistencia | `image_hashes` (migración `0004_image_hashes`), upsert por lotes de 1000 URLs (`bulk_create(update_conflicts=True)`), idempotente |
| Pares | exactos: self-join SQL sobre `phash`; casi iguales: multi-índice por palomar (64 bits en `max_hamming+1` segmentos; exacto, verificado contra fuerza bruta); por par de productos se guarda la distancia mínima sobre cualquier par de imágenes |
| Placeholders | pHash presente en > 50 productos distintos ⇒ excluido |
| Fondo plano | aHash con `|unos − 32| ≥ 13` (≥ 70 % de la miniatura por encima —o por debajo— de la media) ⇒ `low_information` |
| Genéricas | foto cuya familia (productos con una imagen a ≤ 4 bits) tiene ≥ 6 productos y títulos incoherentes (< 50 % de pares de títulos comparten una palabra) |
| Etiquetas libres | `free_positive_pairs()` = pares entre proveedores sin fondo plano ni genéricas |

## 2. Ejecución

```text
$ py manage.py compute_image_hashes --concurrency 16 --max-rps 25
04:11:42 Seleccionadas 63700 imágenes (62971 URLs distintas, 0 sin URL) · concurrency=16 max_rps=25.0 timeout=20.0s retries=2
04:12:29 [1009/63700] ok=980 download_error=29 decode_error=0 · 21.2 URL/s · ETA 48.6 min
...
04:59:22 FIN: 63700 imágenes en 2861s (22.3 img/s) · ok=62120 download_error=1565 decode_error=15 · throttled=0
04:59:22 Errores: http_403=1544, too_large=21, decode:UnidentifiedImageError=14, decode:OSError=1
```

(Horas en UTC; 23:11–23:59 hora local del 2026-09-24.)

| Fase | Imágenes | Duración | Ritmo |
|---|---|---|---|
| Principales (`is_main`, van primero) | 30,295 | 04:11:42 → 04:35:13 (23.5 min) | 21.5 img/s |
| Resto de la galería | 33,405 | 04:35:13 → 04:59:22 (24.2 min) | 23.0 img/s |
| **Total** | **63,700** | **2,861 s (47.7 min)** | **22.3 img/s** |

- El CDN no devolvió ni un 429/503 (`throttled=0`); el tope real fue la latencia con 16 conexiones.
- Una primera prueba (300 imágenes) dio 273 `DECODE_ERROR`: el descargador leía con
  `StreamReader.read(n)`, que devuelve solo lo que ya está en el búfer. Se corrigió
  (lectura hasta EOF) y se añadió un test de regresión con un cuerpo de 1 MB en trozos
  antes de lanzar la corrida completa.
- `image_duplicates_report` tarda 52 s (pares ≤ 4: 1.2 s; vecino más cercano por fuerza bruta 62k×62k: 45 s).
  La búsqueda con distancia ≤ 10 tarda 6.8 s.

## 3. Cobertura

| Estado | Imágenes | % | Principales |
|---|---|---|---|
| OK | 62,120 | 97.52 % | 29,535 |
| DOWNLOAD_ERROR | 1,565 | 2.46 % | 755 |
| DECODE_ERROR | 15 | 0.02 % | 5 |

- `http_403` = 1,544: la clave ya no existe en S3 (CloudFront responde `AccessDenied`). Se
  comprobó a mano con 11 URLs y 4 variantes de codificación cada una: todas 403.
- `too_large` = 21 (> 30 MB): 19 GIF que son videos (WhatsApp, TikTok "ssstik") y 2 PNG enormes.
- No decodificables: 10 HEIC, 2 MP4, 1 PDF, 1 HTML guardado como imagen, 1 JPEG truncado.
- **Productos con ≥ 1 hash OK: 19,172 de 25,958 (73.9 %).** El techo es 19,549: **6,409
  productos no tienen ninguna fila en `product_images`** (6,109 sí tienen galería en
  `raw_data` y `url_image_s3`), así que no tienen hash ni embedding visual (H-088).
- 57,958 pHash distintos entre 62,120 imágenes. Productos distintos por pHash:
  1 → 56,616 · 2 → 1,131 · 3–5 → 167 · 6–10 → 25 · 11–50 → 17 · > 50 → 2.
- Mediana de tamaño 1000×1024 px; 422 KB de media.

## 4. Placeholders y fotos genéricas

**pHash en > 50 productos (placeholders, excluidos siempre): 2**, ambos del proveedor 32448
(85 cuadros/lienzos con la misma foto de caja y de medidas):

| pHash | Productos | Proveedores | Ejemplo |
|---|---|---|---|
| `beddc6709c461331` | 84 | 1 | https://d39ru7awumhhs2.cloudfront.net/colombia/products/848400/1777501574FOTO CAJA 5 PIEZAS.jpeg |
| `f523cad68a68996a` | 84 | 1 | https://d39ru7awumhhs2.cloudfront.net/colombia/products/848400/1777501575MEDIDAD 5 PIEZAS.jpeg |

**Lista de vigilancia (11–50 productos): 17 pHash.** Los más relevantes para pares *entre*
proveedores:

| pHash | Productos | Proveedores | Qué es |
|---|---|---|---|
| `aba45c6d3d386293` | 29 | 2 | `OIP.webp` (miniatura de Bing que baja **negra**) |
| `ddf2f6c8b084a155` | 26 | 2 | `oip.webp` (ídem) |
| `8000000000000000` | 17 | 7 | imagen **uniforme** (blanca/transparente): pHash degenerado |
| `d3700a4c2d9d96fa` | 11 | 2 | banner "PRODUCTO PRIVADO — Life & Natura" (cuentas 281764 y 205052) |
| `e5f0da932664c1ab` | 13 | 2 | imagen de tienda de accesorios de moto (cuentas 245925 y 245830) en productos sin relación (aceite, gorras, botas…) |

Los otros 12 son de un solo proveedor (fichas de "características", "GARANTIA.png", plantillas
de promo de perfumes, etc.).

El umbral de 50 productos **no basta**: el banner "PRODUCTO PRIVADO — Life & Natura" está en
11 productos con pHash idéntico y en 21 contando sus variantes a 2 bits (p. ej.
`d3700a4c2d9d977a`), y las fotos negras/blancas en decenas. Por eso se añadieron dos filtros por imagen:

- **Fondo plano** (`low_information`): 6,510 imágenes (10.5 %).
- **Genéricas** (familia ≥ 6 productos con títulos incoherentes): **469 imágenes de 321
  productos**. Las mayores familias: 84 productos/1 proveedor (coherencia 0.11), 31/1 (0.11),
  29/2 (0.32, `OIP.webp`), 21/2 (0.02, "PRODUCTO PRIVADO"), 20/10 (0.05, foto negra),
  19/9 (0.06, imagen uniforme).

## 5. Pares entre proveedores

Todos los números excluyen los 2 placeholders. "Comparten palabra" = los dos títulos
normalizados tienen al menos una palabra de contenido en común; **en 20,000 pares aleatorios
de proveedores distintos esa tasa es 1.3 %** (línea base).

### 5.1 Sin filtros (pHash ≤ 4)

- **Pares entre proveedores: 1,860** (pHash idéntico: **1,074**). Mismo proveedor: 4,826 (3,735 idénticos).
- **Productos en ≥ 1 par entre proveedores: 1,804** (con pHash idéntico: **974**); 618 proveedores.
- Componentes conexas: 647; las mayores (56, 33, 33, 29, 21) son cadenas a través de fotos genéricas.

| pHash | Pares entre proveedores | Mismo proveedor | Comparten palabra | Jaccard títulos (mediana) | dHash ≤ 8 | Fondo plano |
|---|---|---|---|---|---|---|
| 0 | 1,074 | 3,735 | 59.1 % | 0.143 | 99.8 % | 46.5 % |
| 2 | 333 | 929 | 64.6 % | 0.167 | 86.5 % | 20.7 % |
| 3 | 18 | 0 | 0.0 % | 0.0 | 100 % | 100 % |
| 4 | 435 | 162 | 40.5 % | 0.0 | 54.3 % | 56.8 % |

Las distancias impares casi no existen: el pHash de `imagehash` compara cada coeficiente con la
mediana de los 64, así que **todo hash tiene exactamente 32 unos** (salvo 5 imágenes uniformes)
y la distancia entre dos hashes es siempre par (H-084). Los 18 pares a distancia 3 son esas
imágenes degeneradas.

### 5.2 Foto informativa vs. fondo plano, hasta distancia 10

`n (comparten palabra %)`; salida de `image_duplicates_report --max-hamming 10`:

| pHash | Foto informativa | Fondo plano |
|---|---|---|
| 0 | 575 (80 %) | 499 (35 %) |
| 2 | 264 (73 %) | 69 (30 %) |
| 4 | 188 (82 %) | 247 (9 %) |
| 6 | 341 (54 %) | 785 (6 %) |
| 8 | 1,171 (22 %) | 2,590 (4 %) |
| 10 | 7,116 (6 %) | 8,660 (2 %) |

- Con foto informativa la concordancia de títulos se mantiene en 73–82 % hasta distancia 4
  (60× la línea base), baja a 54 % en 6, a 22 % en 8 y a 6 % en 10 (ruido). **El corte natural es ≤ 4.**
- Con fondo plano, incluso la distancia 0 da solo 35 %: son colisiones de "objeto delgado sobre
  blanco", fotos negras y blancas.
- Exigir un dHash cercano ayuda poco a distancia 4 (64 % con dHash 0–4 frente a 59 % con 5–8); el
  filtro de fondo plano separa mucho mejor.

### 5.3 Etiquetas positivas libres (`free_positive_pairs(max_hamming=4)`)

| pHash | Pares | Comparten palabra |
|---|---|---|
| 0 | 522 | 89.7 % |
| 2 | 225 | 86.7 % |
| 4 | 192 | 82.3 % |
| **Total** | **939** | |

- **Productos que pertenecen a ≥ 1 par: 1,387** (con pHash idéntico: 851), de **509 proveedores**.
- 573 componentes; tamaños: 442 de 2 productos, 72 de 3, 37 de 4, 7 de 5, 15 de ≥ 6; la mayor
  tiene 11 (antes del filtro, 56).

## 6. Distribución de la distancia al vecino más cercano

Para cada producto, distancia pHash mínima entre cualquiera de sus imágenes y cualquier imagen
de otro producto (placeholders excluidos). 19,172 productos tienen algún vecino de otro
proveedor; 17,784 tienen otro producto del mismo proveedor.

| Distancia | Vecino de OTRO proveedor | % | Vecino del MISMO proveedor | % |
|---|---|---|---|---|
| 0 | 974 | 5.08 % | 1,040 | 5.85 % |
| 2 | 401 | 2.09 % | 94 | 0.53 % |
| 3 | 2 | 0.01 % | 0 | 0 % |
| 4 | 427 | 2.23 % | 101 | 0.57 % |
| 6 | 889 | 4.64 % | 176 | 0.99 % |
| 8 | 2,173 | 11.33 % | 324 | 1.82 % |
| 9 | 1 | 0.01 % | 0 | 0 % |
| 10 | 5,173 | 26.98 % | 587 | 3.30 % |
| 11–15 | 8,403 | 43.83 % | 2,840 | 15.97 % |
| 16–20 | 729 | 3.80 % | 8,555 | 48.11 % |
| 21–25 | 0 | 0 % | 2,841 | 15.98 % |
| 26–30 | 0 | 0 % | 1,105 | 6.21 % |
| > 30 | 0 | 0 % | 121 | 0.68 % |

- Con 62k imágenes, el vecino más cercano de una foto sin duplicado cae a 10–15 bits (la masa del
  histograma): es el fondo de colisiones de un espacio de 64 bits con hashes balanceados.
- Sobre ese fondo aparece un pico separado en 0 (5.1 % de los productos) y una cola en 2–4 (4.3 %).
- La columna "mismo proveedor" **no sirve como distribución nula**: se busca entre muchos menos
  candidatos (el catálogo de un proveedor), así que sus distancias son mayores por construcción.
  Sí muestra que el 5.9 % de los productos repite una foto de otro producto del mismo proveedor
  (variantes y re-publicaciones).

## 7. Precisión: inspección visual

El agente descargó las dos fotos de cada par en una muestra aleatoria, las miró lado a lado en
un montaje temporal (borrado después) y etiquetó cada par: **misma foto**, **variante de color**
(mismo modelo, otro color: pHash no ve el color) o **falso positivo**.

**Ronda 1 — sin filtros** (15 pares por estrato, semillas 11–15):

| Estrato | Misma foto | Variante de color | Falso positivo |
|---|---|---|---|
| d=0, foto informativa | 14 | 0 | 1 (dos fotos casi negras) |
| d=2, foto informativa | 8 | 0 | 7 (5 "PRODUCTO PRIVADO", 1 banner de marcas, 1 plantilla de marca) |
| d=4, foto informativa | 11 | 3 | 1 (fuente de Buda ↔ vitamina C) |
| d=0, fondo plano | 0 | 0 | 15 (negras, blancas, "PRIVADO") |
| d=2–4, fondo plano | 0 | 0 | 15 (objetos delgados sobre blanco) |

**Ronda 2 — etiquetas libres** (`free_positive_pairs`, 20 pares por estrato, semillas 31–33;
se usa el par de imágenes que sobrevive al filtro):

| Estrato | Misma foto | Variante de color | Falso positivo | Precisión (IC 95 % Wilson) |
|---|---|---|---|---|
| d=0 | 19 | 0 | 1 (plantilla Garden of Life: Vitamina C ↔ Omega 3; 1740949 ↔ 1979261) | 95 % (76–99 %) |
| d=2 | 19 | 0 | 1 (logo de proveedor; 625140 ↔ 1892125) | 95 % (76–99 %) |
| d=4 | 15 | 3 (shorts 91331/91312 ↔ 1968770/1968880) | 2 (1720590 ↔ 2101412; 1351839 ↔ 2109326) | 75 % misma foto / 90 % mismo modelo |

Ponderando por el tamaño de cada estrato (522/225/192), la precisión estimada de las 939
etiquetas es ≈ 94 % a nivel de modelo y ≈ 91 % a nivel de foto idéntica. Para la mayor
precisión se recomienda usar `max_hamming=2` (747 pares, 95 %).

De la ronda 1, los 5 "PRODUCTO PRIVADO" y los 30 de fondo plano quedan fuera del conjunto libre;
siguen dentro las plantillas y banners de familias pequeñas (< 6 productos): ese es el error
residual.

## 8. 25 pares de ejemplo (etiquetas positivas gratuitas)

Muestra de `free_positive_pairs(4)` con semilla 20260924 (17 a d=0, 8 a d>0). El CSV completo
con los 6,686 pares (entre proveedores y mismo proveedor, con columnas `low_information`,
`generic_image`, `free_positive`) se regenera con
`py manage.py image_duplicates_report --pairs-csv pares.csv`.

| # | d | dHash | Producto A (prov) | Título A | Producto B (prov) | Título B | URL A | URL B |
|---|---|---|---|---|---|---|---|---|
| 1 | 0 | 2 | 92157 (47) | MASAJEADOR DE PIES | 659066 (13657) | Chancla Masajeadroa | https://d39ru7awumhhs2.cloudfront.net/colombia/products/92157/1702394515170239451561f6ooGWYPL._AC_SY355_.jpg | https://d39ru7awumhhs2.cloudfront.net/colombia/products/659066/1708188260Chancla masajeadora 3.0.jpg |
| 2 | 0 | 0 | 188474 (36718) | Kit De Desplazamiento De Muebles Pesados | 245029 (45668) | Kit De Desplazamiento De Muebles Pesados | https://d39ru7awumhhs2.cloudfront.net/colombia/products/188474/17023041281702304128D_NQ_NP_904774-MCO50061585550_052022-O.jpeg | https://d39ru7awumhhs2.cloudfront.net/colombia/products/245029/17019092671701909267D_NQ_NP_2X_904774-MCO50061585550_052022-F.jpeg |
| 3 | 0 | 0 | 269830 (2384) | Maleta + Banda M6 + Termo | 1022243 (13352) | Maleta Antirrobo de tirantas | https://d39ru7awumhhs2.cloudfront.net/colombia/products/269830/1748638677D_NQ_NP_685525-MCO51741426854_092022-O.webp | https://d39ru7awumhhs2.cloudfront.net/colombia/products/1022243/1722265840imagen_2024-07-29_101025424.png |
| 4 | 0 | 0 | 271997 (40749) | Compresor de Aire Portatil Carro Moto Bi | 1908501 (7689) | Compresor de Aire Portatil | https://d39ru7awumhhs2.cloudfront.net/colombia/products/271997/1747777692compresor portatil 3.png | https://d39ru7awumhhs2.cloudfront.net/colombia/products/1908501/1759415274WhatsApp Image 2025-10-02 at 9.25.21 AM.jpeg |
| 5 | 0 | 1 | 444176 (106612) | Cactus Bailarin Peluche Infantil | 1512147 (32016) | Cactus Bailarín Repetidor | https://d39ru7awumhhs2.cloudfront.net/colombia/products/444176/16975607499ba1929a629b72ec727c478261bb037f-product.png | https://d39ru7awumhhs2.cloudfront.net/colombia/products/1512147/1732200492Diseño sin título - 2024-11-21T094658.560.png |
| 6 | 0 | 0 | 788560 (75) | Escurridor Platos Verduras Enrollable | 1395603 (34467) | ESCURRIDOR PLATOS ENROLLABLE | https://d39ru7awumhhs2.cloudfront.net/colombia/products/788560/1713472912ESCURRIDOR.webp | https://d39ru7awumhhs2.cloudfront.net/colombia/products/1395603/17298048541.jpg |
| 7 | 0 | 0 | 1124493 (110365) | PROYECTOR LED HY300 ULTRA HD | 2027296 (539491) | Proyector Smart Para Cine En Casa Hy300 | https://d39ru7awumhhs2.cloudfront.net/colombia/products/1124493/1724788669HY 300 7.jpg | https://d39ru7awumhhs2.cloudfront.net/colombia/products/2027296/1766610617D_Q_NP_895102-MLU75427226728_042024-F.webp |
| 8 | 0 | 1 | 1549525 (231330) | Sillones inflables Reclinable + Puff | 1875988 (365543) | SILLON PUFF INFLABLE RECLINABLE | https://d39ru7awumhhs2.cloudfront.net/colombia/products/1549525/1732904315WhatsApp Image 2024-11-29 at 1.16.28 PM.jpeg | https://d39ru7awumhhs2.cloudfront.net/colombia/products/1875988/17525920521724274474D_NQ_NP_2X_832428-MCO77655221731_072024-F.webp |
| 9 | 0 | 0 | 1613249 (266924) | TRANSMISION 28" X 4 HUSQVARNA 143R II | 1883296 (589952) | TRANSMISION 28" X 4 HUSQVARNA 143R II | https://d39ru7awumhhs2.cloudfront.net/colombia/products/1613249/1735876702WhatsApp Image 2025-01-02 at 10.45.21 PM.jpeg | https://d39ru7awumhhs2.cloudfront.net/colombia/products/1883296/17533038541735876702WhatsApp Image 2025-01-02 at 10.45.21 PM.jpeg |
| 10 | 0 | 0 | 1614426 (13352) | Depiladora de dama 4 en 1 | 1669731 (384251) | Razurador Recargable Para Mujer | https://d39ru7awumhhs2.cloudfront.net/colombia/products/1614426/1736005699imagen_2025-01-04_104748.png | https://d39ru7awumhhs2.cloudfront.net/colombia/products/1669731/1739391219D_NQ_NP_831595-MLU78219442398_082024-O.webp |
| 11 | 0 | 0 | 1646014 (451243) | HUGO BOSS CABALLERO | 1665936 (463095) | HUGO BOSS CLASICO | https://d39ru7awumhhs2.cloudfront.net/colombia/products/1646014/1738102631HUGO BOSS BLANCO.jpg | https://d39ru7awumhhs2.cloudfront.net/colombia/products/1665936/173922391332331fa7-0a3a-4fcf-8b26-bcdeeefb9fcc.jfif |
| 12 | 0 | 0 | 1773416 (537179) | KIT ALARMA WIFI SENCILLO APP TUYA | 2060887 (553114) | KIT ALARMA WIFI SENCILLO APP TUYA | https://d39ru7awumhhs2.cloudfront.net/colombia/products/1773416/1745821792Image_2025-04-28_01-30-37.png | https://d39ru7awumhhs2.cloudfront.net/colombia/products/2060887/1770260084Image_2026-02-04_21-53-59.png |
| 13 | 0 | 0 | 1831924 (121731) | Maquina Donas por 16 Zo | 1831926 (166172) | Maquina Donas por 16 | https://d39ru7awumhhs2.cloudfront.net/colombia/products/1831924/1748285049D_NQ_NP_649755-MCO82993360682_032025-O.webp | https://d39ru7awumhhs2.cloudfront.net/colombia/products/1831926/1748285072D_NQ_NP_649755-MCO82993360682_032025-O.webp |
| 14 | 0 | 0 | 1868743 (527312) | Nike Air Force 1 Blanco Beige Verde | 1928979 (648004) | Nike Air Force 1 Blanco Beige Verde | https://d39ru7awumhhs2.cloudfront.net/colombia/products/1868743/1751831218NIKE_AIR_FORCE_1_CREMA_BLANCO_BEIGE_VERDE_GOMA_2.png | https://d39ru7awumhhs2.cloudfront.net/colombia/products/1928979/1758126359NIKE_AIR_FORCE_1_CREMA_BLANCO_BEIGE_VERDE_GOMA_2.png |
| 15 | 0 | 0 | 1999502 (298547) | COMBO BELLEZA CON BOLSO STICH SORPRESA | 1999503 (35040) | COMBO BELLEZA CON BOLSO STICH SORPRESA | https://d39ru7awumhhs2.cloudfront.net/colombia/products/1999502/1763566283WhatsApp Image 2025-11-19 at 10.25.33 AM (4).jpeg | https://d39ru7awumhhs2.cloudfront.net/colombia/products/1999503/1763566284WhatsApp Image 2025-11-19 at 10.25.33 AM (4).jpeg |
| 16 | 0 | 5 | 2041835 (668029) | Proyector Profesional Hy300 Smart tv | 2144714 (10826) | Proyector Smart Para Cine En Casa Hy300 | https://d39ru7awumhhs2.cloudfront.net/colombia/products/2041835/1768878405Gemini_Generated_Image_jyelckjyelckjyel.png | https://d39ru7awumhhs2.cloudfront.net/colombia/products/2144714/1777999417D_NQ_NP_2X_968426-MLA99492869818_112025-F-3.jpeg |
| 17 | 0 | 0 | 2042050 (215864) | VA Mini parlante con microfonos | 2161020 (376846) | Mini parlante con micrófonos | https://d39ru7awumhhs2.cloudfront.net/colombia/products/2042050/17689236436666.jpg | https://d39ru7awumhhs2.cloudfront.net/colombia/products/2161020/177990026319acba65f9b-variedadestvbogota-zrm7ewai6cl-hy0rdseowtt.jpg |
| 18 | 2 | 0 | 294882 (32318) | Linterna llavero | 551967 (6606) | Mini Linterna Led Llavero Cuadrada Emerg | https://d39ru7awumhhs2.cloudfront.net/colombia/products/294882/1768493710images (30).jpg | https://d39ru7awumhhs2.cloudfront.net/colombia/products/551967/170215840313.jpg |
| 19 | 2 | 4 | 1163848 (139745) | COLLAR TE AMO CORAZÓN + BOLSA DE REGALO | 1838312 (38458) | Collar Te Amo 100 Idiomas +CAJALUJO | https://d39ru7awumhhs2.cloudfront.net/colombia/products/1163848/1725491506691103974367697855.jpg | https://d39ru7awumhhs2.cloudfront.net/colombia/products/1838312/175078239317458628061721945884WhatsApp Image 2024-03-15 at 7.50.24 PM (1).jpeg |
| 20 | 2 | 1 | 1690825 (12108) | Cojin Masajeador Con Adaptador Para Carr | 2082922 (32318) | Cojin masajeador multifuncion | https://d39ru7awumhhs2.cloudfront.net/colombia/products/1690825/1740939553D_NQ_NP_2X_974058-MLU73091029957_112023-F.jpg | https://d39ru7awumhhs2.cloudfront.net/colombia/products/2082922/1770934129D_NQ_NP_2X_612057-MLA79322688476_092024-F.webp |
| 21 | 2 | 2 | 1857008 (27764) | ORGANIZADOR ESQUINERO 4 NIVELES | 2156237 (3195) | Organizador De Ducha Ajustable Esquina | https://d39ru7awumhhs2.cloudfront.net/colombia/products/1857008/1750359261Captura de pantalla 2025-06-19 131743.png | https://d39ru7awumhhs2.cloudfront.net/colombia/products/2156237/1779398946main-image-3.webp |
| 22 | 4 | 4 | 115755 (6449) | Doble Extractor Leche Materna Eléctrico | 2047562 (272685) | EXTRACTOR DE LECHE MATERNO DOBLE VASO | https://d39ru7awumhhs2.cloudfront.net/colombia/products/115755/17023899491702389949D_NQ_NP_2X_912967-MCO52217820926_102022-F.jpeg | https://d39ru7awumhhs2.cloudfront.net/colombia/products/2047562/1769184759EXTRACTOR LECHE.webp |
| 23 | 4 | 1 | 886142 (12510) | Kit de pasteleria y decoracion 66 piezas | 1875885 (43728) | batidora skarlet+kitde137+gramera+mode*3 | https://d39ru7awumhhs2.cloudfront.net/colombia/products/886142/1716575673WhatsApp Image 2024-05-24 at 12.54.31 PM.jpeg | https://d39ru7awumhhs2.cloudfront.net/colombia/products/1875885/1769118304descarga (47).jpg |
| 24 | 4 | 5 | 1892534 (32016) | SET DE CUBIERTO 24P BASE HUEVO CORONA | 1963353 (39858) | Juego De Cubiertos huevo 24 pcs Acero | https://d39ru7awumhhs2.cloudfront.net/colombia/products/1892534/1754348577descarga (48).jpeg | https://d39ru7awumhhs2.cloudfront.net/colombia/products/1963353/1760546316Cubiertos huevo dorado 2.png |
| 25 | 4 | 5 | 1936975 (298547) | CEPILLO SECADOR Y PLANCHA DE AGUACATE | 2109813 (52350) | COMBO PINZA Y CEPILLO SECADOR | https://d39ru7awumhhs2.cloudfront.net/colombia/products/1936975/1758746369D_NQ_NP_2X_800278-MCO76599066598_062024-F.webp | https://d39ru7awumhhs2.cloudfront.net/colombia/products/2109813/1773855685WhatsApp Image 2026-03-18 at 12.35.49 PM (1).jpeg |

Notas: los 25 se revisaron visualmente (montaje temporal): **25/25 son la misma foto**. Según
los títulos, #3, #23 y #25 son **combos o kits** que incluyen el producto de la otra ficha (misma
foto de portada, oferta distinta): sirven como positivos de "mismo producto base", no de "misma
oferta".
Las URL son claves S3 crudas; para abrirlas hay que codificar espacios y `#` (§9).

## 9. Hallazgos colaterales

- **URLs crudas.** `product_images.url` guarda la clave S3 sin codificar (29,234 con espacios,
  10,143 con paréntesis, 2,624 con caracteres no ASCII, 17 con `%`, `#` o `?`). Espacios,
  paréntesis y `Ñ` funcionan con cualquier cliente HTTP; las **13 claves con `#` (10) o `%` (3)
  dan 403** con `requests`/aiohttp sin codificar y 200 codificando la clave completa. Una primera
  hipótesis ("los paréntesis dan 403") era un artefacto de la sonda, que leyó la lista de URLs
  como cp1252 (H-081). `url_image_s3` en cambio ya viene codificada (`%20`): no mezclar.
- **7.3 % de las imágenes son copias de MercadoLibre** (4,662 con patrón `D_NQ_NP_…-MCO/MLA/MLU…`
  en el nombre). 75 IDs de foto de MercadoLibre aparecen en productos de proveedores distintos
  (156 productos): otra señal barata de "misma foto de origen" (H-089).
- **Secuencias desincronizadas en `mse_dev`.** `django_migrations_id_seq` estaba en 1 con 20
  filas: el primer `migrate` creó la tabla pero no pudo registrar la migración. Se reparó con
  `setval(…, max(id))`, se borró la tabla vacía y se re-aplicó `0004`. `product_images_id_seq`
  también está en 1 (máx. id 66,661): el loader fallará al insertar imágenes nuevas. No se tocó
  (fuera del alcance); ver H-087.
- **`.gitignore` ignoraba `saturation_engine/models/`** (patrón `models/` sin anclar): cualquier
  modelo nuevo en ese paquete se perdía en silencio. Se ancló a `/models/` (H-087).

## 10. Tests

```text
$ py -m pytest -q
.................................................                        [100%]
49 passed, 3 warnings in 8.04s
```

(Las 3 advertencias son `RemovedInDjango60Warning` de `saturation_engine/models/eval.py`,
preexistentes.) Además: `py manage.py check` → "System check identified no issues";
`py manage.py makemigrations --check --dry-run` → "No changes detected".

Cubren: hashes con imágenes sintéticas (idéntica → 0; reescalada 800→560 + JPEG q70 → ≤ 4;
PNG vs WEBP → ≤ 4; distinta → ≥ 16; transparencia; orientación EXIF; truncada/HTML →
`DecodeError`), `hamming`/int64, resolución de URLs, limitador de ritmo, descargador contra un
servidor aiohttp local (200, 403 sin reintento, 503→200 con reintento, timeout, cuerpo de 1 MB
en trozos, errores inesperados), el comando (errores, URL compartida descargada una vez,
`--only-missing`, `--retry-errors`, `--main-only`, `--limit`), el multi-índice contra fuerza
bruta, SQL exacto = pase Python con d=0, placeholders, fondo plano, imágenes genéricas y el
reporte. Los tests de BD usan su propia base `test_mse_hashes`.

## 11. Reproducción

```bash
py manage.py migrate saturation_engine 0004_image_hashes
py manage.py compute_image_hashes --concurrency 16 --max-rps 25
py manage.py image_duplicates_report --json r.json --pairs-csv pares.csv
py manage.py image_duplicates_report --max-hamming 10 --skip-nn --examples 0
py -m pytest -q
```
