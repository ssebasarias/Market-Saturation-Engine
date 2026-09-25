# Reporte del dataset — calidad de datos e higiene

- Generado: 2026-09-24 23:17 (hora local) por `py scripts/dataset_report.py`
- Base de datos: `mse_dev` en `localhost:5434` · commit `fe9220c`
- `hygiene_version` en `products`: `h1` = 25,958
- Todas las cifras de este documento las calcula el script (SQL sobre la BD y `services/physical_normalizer.py`); ninguna está escrita a mano.

## 1. Volumen

| concepto | valor | % |
|---|---|---|
| Productos (listings) en `products` | 25,958 |  |
| Activos (`is_active`) | 25,958 | 100.0 % |
| Inactivos | 0 | 0.0 % |
| Sin `supplier_id` | 0 | 0.0 % |
| Proveedores en `suppliers` | 3,574 |  |
| Proveedores con ≥ 1 listing | 3,574 | 100.0 % |
| Proveedores con ≥ 1 listing activo de tipo PRODUCT | 3,554 | 99.4 % |

## 2. Listings por proveedor

| métrica | n | min | p25 | p50 | p75 | p90 | p95 | p99 | max | media |
|---|---|---|---|---|---|---|---|---|---|---|
| listings por proveedor | 3,574 | 1 | 1 | 2 | 5 | 14 | 26 | 80.5 | 1,392 | 7.3 |

| listings del proveedor | proveedores | listings que suman | % de listings |
|---|---|---|---|
| 1 | 1,588 | 1,588 | 6.1 % |
| 2–5 | 1,155 | 3,363 | 13.0 % |
| 6–10 | 353 | 2,673 | 10.3 % |
| 11–50 | 403 | 8,484 | 32.7 % |
| 51–100 | 49 | 3,386 | 13.0 % |
| 101–500 | 24 | 4,159 | 16.0 % |
| > 500 | 2 | 2,305 | 8.9 % |

**Top 20 proveedores por número de listings** (suman 5,794 = 22.3 % del total):

| # | supplier_id | store_name | listings | % del total | no-PRODUCT |
|---|---|---|---|---|---|
| 1 | 192984 |  | 1,392 | 5.4 % | 0 |
| 2 | 12108 | Alanashop | 913 | 3.5 % | 0 |
| 3 | 53474 | Fantasías New York | 323 | 1.2 % | 0 |
| 4 | 32448 | cuadrosymas | 300 | 1.2 % | 0 |
| 5 | 118707 | PERFUMERIA GLOW FRAGANCE | 285 | 1.1 % | 0 |
| 6 | 94839 | AROMA DE PRIMERA | 267 | 1.0 % | 0 |
| 7 | 36567 | FERRETERIA JAMUNDI | 231 | 0.9 % | 0 |
| 8 | 45331 | DEROCHA STORE SAS | 220 | 0.8 % | 1 |
| 9 | 218726 | MOTO STEEL SAS | 219 | 0.8 % | 0 |
| 10 | 147195 | Wopi Bodega | 178 | 0.7 % | 0 |
| 11 | 44131 | GAMUSHOP | 176 | 0.7 % | 0 |
| 12 | 325736 | 3 Tiendas SAS | 166 | 0.6 % | 0 |
| 13 | 144205 | Oh Homie | 160 | 0.6 % | 0 |
| 14 | 17053 | BGZ ONLINE | 146 | 0.6 % | 0 |
| 15 | 5935 |  | 144 | 0.6 % | 0 |
| 16 | 8705 |  | 141 | 0.5 % | 0 |
| 17 | 11082 | Cómpralo En Casa | 141 | 0.5 % | 0 |
| 18 | 43728 | impor house | 135 | 0.5 % | 0 |
| 19 | 298547 | DTS IMPORTADORES | 131 | 0.5 % | 0 |
| 20 | 35040 | DTS IMPORTADORES | 126 | 0.5 % | 0 |

**`store_name` compartido por varios `supplier_id`** (posibles cuentas del mismo negocio, que inflarían el conteo de proveedores distintos): 43 nombres, 89 supplier_id. Proveedores sin `store_name` (NULL, vacío o el texto 'null'): 1,036. Primeros 10:

| store_name (normalizado) | supplier_id distintos | supplier_id | listings |
|---|---|---|---|
| perfumeria mayorista | 3 | 23987, 513124, 608117 | 100 |
| gravifly | 3 | 5076, 167740, 207761 | 82 |
| vitalcom | 3 | 305164, 405636, 417894 | 22 |
| dts importadores | 2 | 35040, 298547 | 257 |
| adma | 2 | 47, 22786 | 92 |
| bogoclock | 2 | 38537, 177132 | 84 |
| life & natura | 2 | 205052, 281694 | 83 |
| krombi | 2 | 29151, 194305 | 44 |
| distribuidora explora tu vida | 2 | 346800, 346940 | 41 |
| tecnogar | 2 | 121731, 166172 | 41 |

## 3. Imágenes y embeddings

| concepto | valor | % (sobre productos o filas) |
|---|---|---|
| `url_image_s3` no vacío | 25,658 | 98.8 % |
| Filas en `product_images` | 63,700 |  |
| Productos con ≥ 1 fila en `product_images` | 19,549 | 75.3 % |
| Productos con imagen `is_main` | 19,549 | 75.3 % |
| Embedding visual de producto (`product_embeddings`, no nulo) | 19,407 | 74.8 % |
| Embeddings visuales por imagen (`image_embeddings`) | 45,499 |  |
| Productos con ≥ 1 embedding por imagen | 19,407 | 74.8 % |
| Embedding de texto (`product_text_embeddings`) | 25,958 | 100.0 % |
| … cuyo `text_source` contiene etiquetas HTML | 16,615 | 64.0 % |
| … cuyo `text_source` contiene entidades HTML | 5,245 | 20.2 % |

Imágenes por producto (`product_images`):

| imágenes | productos | % |
|---|---|---|
| 0 | 6,409 | 24.7 % |
| 1 | 5,287 | 20.4 % |
| 2–3 | 8,022 | 30.9 % |
| 4–6 | 4,779 | 18.4 % |
| 7–10 | 1,172 | 4.5 % |
| > 10 | 289 | 1.1 % |

Versiones de modelo: visual `siglip-so400m-patch14-384-fp16-v1` = 19,407 · texto `minilm-l12-multilingual-v1` = 25,958.

## 4. Descripciones (HTML)

| concepto | valor | % |
|---|---|---|
| Descripción vacía o NULL | 8,002 | 30.8 % |
| Descripción con etiquetas HTML | 17,002 | 65.5 % |
| … % de las descripciones no vacías | 17,002 | 94.7 % |
| Descripción con entidades HTML (`&nbsp;`, `&#241;`…) | 7,722 | 29.7 % |
| Descripción con `<script>`/`<style>` | 0 | 0.0 % |
| `description_clean` no nulo (tras `strip_html`) | 17,953 | 69.2 % |
| Descripción no vacía que queda vacía tras limpiar (solo marcado) | 3 | 0.0 % |
| Longitud media cruda → limpia (caracteres) | 1,422 → 1,071 |  |

## 5. Datos físicos: placeholders antes y nulos después

### 5.1 Antes de normalizar (valores crudos)

| patrón crudo | listings | % del total |
|---|---|---|
| `weight` = 1.00 | 11,284 | 43.5 % |
| `weight` NULL | 7,264 | 28.0 % |
| `weight` ≤ 0 | 17 | 0.1 % |
| `weight` > 50 (interpretado como gramos) | 5,390 | 20.8 % |
| `weight` en (1, 50] (ambiguo, se deja en kg) | 1,879 | 7.2 % |
| dimensiones 0 × 0 × 0 | 3,562 | 13.7 % |
| dimensiones 1 × 1 × 1 | 3,324 | 12.8 % |
| dimensiones 10 × 10 × 10 | 2,286 | 8.8 % |
| mismo número en peso, largo, ancho y alto | 3,830 | 14.8 % |
| otros cubos uniformes (15³, 20³, …) — NO se anulan | 2,577 | 9.9 % |

Valores de `weight` más frecuentes (interpretación de la regla):

| weight crudo | listings | % | interpretación |
|---|---|---|---|
| 1 | 11,284 | 43.5 % | placeholder (one) |
| 1,000 | 1,187 | 4.6 % | 1 kg (unidad g) |
| 100 | 838 | 3.2 % | 0.100 kg (unidad g) |
| 10 | 652 | 2.5 % | 10 kg (unidad kg) |
| 500 | 401 | 1.5 % | 0.500 kg (unidad g) |
| 200 | 278 | 1.1 % | 0.200 kg (unidad g) |
| 2 | 239 | 0.9 % | 2 kg (unidad kg) |
| 20 | 234 | 0.9 % | 20 kg (unidad kg) |
| 3,000 | 230 | 0.9 % | 3 kg (unidad g) |
| 300 | 208 | 0.8 % | 0.300 kg (unidad g) |
| 400 | 152 | 0.6 % | 0.400 kg (unidad g) |
| 2,000 | 152 | 0.6 % | 2 kg (unidad g) |

Clasificación de cada listing por las reglas de `normalize_physical` (peso):

| regla (peso) | listings | % |
|---|---|---|
| one | 11,284 | 43.5 % |
| NULL en origen | 7,264 | 28.0 % |
| válido (g) | 5,382 | 20.7 % |
| válido (kg) | 1,448 | 5.6 % |
| same_value_all_fields | 559 | 2.2 % |
| zero_or_negative | 17 | 0.1 % |
| implausible | 4 | 0.0 % |

Clasificación por las reglas de `normalize_physical` (dimensiones):

| regla (dimensiones) | listings | % |
|---|---|---|
| válido | 9,217 | 35.5 % |
| NULL en origen | 7,264 | 28.0 % |
| zero_or_negative | 3,669 | 14.1 % |
| unit_cube | 3,324 | 12.8 % |
| ten_cube | 2,286 | 8.8 % |
| same_value_all_fields | 142 | 0.5 % |
| implausible | 56 | 0.2 % |

### 5.2 Después de normalizar (columnas `weight_kg_norm`, `volume_cm3_norm`)

| columna | NULL crudo | NULL tras normalizar | % NULL tras normalizar | valores útiles | recalculado por el script |
|---|---|---|---|---|---|
| peso | 7,264 | 19,128 | 73.7 % | 6,830 | 19,128 |
| volumen | 7,264 | 16,741 | 64.5 % | 9,217 | 16,741 |

| métrica | n | min | p25 | p50 | p75 | p90 | p95 | p99 | max | media |
|---|---|---|---|---|---|---|---|---|---|---|
| weight_kg_norm (kg) | 6,830 | 0.010 | 0.200 | 0.800 | 2 | 10 | 20 | 50 | 50 | 3.571 |

| métrica | n | min | p25 | p50 | p75 | p90 | p95 | p99 | max | media |
|---|---|---|---|---|---|---|---|---|---|---|
| volume_cm3_norm (cm³) | 9,217 | 0 | 500 | 2,250 | 8,000 | 27,000 | 38,500 | 146,800 | 10,580,000 | 17,517 |

Umbrales usados: gramos si peso > 50; implausible si > 100 kg o algún lado > 300 cm. Unidad asignada: `ninguna` = 19,128, `g` = 5,382, `kg` = 1,448.

## 6. Tipo de listing (`listing_kind`)

| listing_kind | listings | % | proveedores distintos | con sale_price ≤ 100 |
|---|---|---|---|---|
| PRODUCT | 25,904 | 99.8 % | 3,554 | 26 |
| SHIPPING_FEE | 29 | 0.1 % | 28 | 14 |
| TEST_OR_PLACEHOLDER | 17 | 0.1 % | 16 | 9 |
| SERVICE_OR_ADJUSTMENT | 8 | 0.0 % | 7 | 5 |

**SHIPPING_FEE** — 10 ejemplos:

| product_id | supplier_id | título | sale_price | razón |
|---|---|---|---|---|
| 1101423 | 25788 | envio prioritario | 5,000 | shipping_keyword: 'envio' |
| 2125874 | 311856 | ENVIO PRIORITARIO | 1 | shipping_keyword: 'envio' |
| 1902784 | 302862 | Envío Express Con Thunder Store | 1,000 | shipping_keyword: 'envio' |
| 65371 | 5905 | FLETE GLINT | 5,000 | shipping_keyword: 'flete' |
| 621322 | 26562 | ORDEN PRIORITARIA | 100 | priority_order: 'orden prioritaria' |
| 766457 | 15858 | ENVÍO PRIORITARIO | 43,900 | shipping_keyword: 'envio' |
| 847991 | 209722 | ENVÍO PRIORITARIO ALIADO DE TU NEGOCIO | 10 | shipping_keyword: 'envio' |
| 386722 | 7689 | ENVIO PRIORITARIO | 1 | shipping_keyword: 'envio' |
| 283187 | 37324 | ENVIO PRIORITARIO | 0 | shipping_keyword: 'envio' |
| 495928 | 111111 | Envio express | 500 | shipping_keyword: 'envio' |

**TEST_OR_PLACEHOLDER** — 10 ejemplos:

| product_id | supplier_id | título | sale_price | razón |
|---|---|---|---|---|
| 686336 | 173716 | test 2 | 20,000 | test_listing: 'test 2' |
| 435705 | 106654 | Producto test 1 | 1,000 | test_listing: 'producto test 1' |
| 2102991 | 261236 | PRODUCTO PRIVADO SERGIO O 6L | 1 | generic_title_price<=100: 'producto privado' |
| 2013578 | 435472 | prueba 2 | 1,000 | test_listing: 'prueba 2' |
| 1948473 | 663108 | PRODUCTO GENERAL | 1 | generic_title_price<=100: 'producto general' |
| 2161596 | 261236 | PRODUCTO PRIVADO SERGIO CONVERTIDOR | 1 | generic_title_price<=100: 'producto privado' |
| 1217137 | 16576 | Varios | 1 | generic_title: 'varios' |
| 375879 | 51597 | BODEGA MARYI | 1 | store_name_price<=100: 'bodega' |
| 1705978 | 72678 | VARIOS | 160,000 | generic_title: 'varios' |
| 775123 | 200879 | prueba | 10,000 | test_listing: 'prueba' |

**SERVICE_OR_ADJUSTMENT** — 8 ejemplos:

| product_id | supplier_id | título | sale_price | razón |
|---|---|---|---|---|
| 1296222 | 9562 | GARANTIAS BODEGA | 20,000 | warranty: 'garantias' |
| 209227 | 13615 | GARANTÍA EXTENDIDA | 100 | warranty: 'garantia' |
| 447703 | 22984 | OBSEQUIO REPORALIZADOR | 1 | gift_symbolic_price<=100: 'obsequio' |
| 1857848 | 6577 | Cambios Y Garantias | 1 | warranty: 'cambios y garantias' |
| 1817628 | 45331 | Garantia extendida 2 MESES | 1 | warranty: 'garantia' |
| 1804303 | 40257 | GARANTIA | 500 | warranty: 'garantia' |
| 926181 | 22984 | OBSEQUIO CAFE + COLAGENO | 1 | gift_symbolic_price<=100: 'obsequio' |
| 2015386 | 161080 | GARANTIA UBY - BTA | 5,000 | warranty: 'garantia' |

## 7. Duplicados exactos de `title_core` entre proveedores distintos

Universo: listings activos, `listing_kind = PRODUCT`, con proveedor. Identidad = igualdad exacta de `title_core`. Es una **primera estimación conservadora** (cota inferior) de la duplicación entre proveedores: no detecta duplicados con títulos distintos (eso requiere imagen/embeddings).

| concepto | valor |
|---|---|
| Listings en el universo | 25,904 |
| `title_core` distintos | 24,152 |
| Pares distintos (`title_core`, proveedor) | 25,244 |
| Listings extra del mismo proveedor con el mismo `title_core` (variantes/re-publicaciones) | 660 |
| Grupos `title_core` con ≥ 2 proveedores distintos | 846 |
| Listings dentro de esos grupos | 2,107 (8.1 %) |
| Proveedores que aparecen en esos grupos | 765 |
| Comparación: grupos con título crudo idéntico (`lower(trim(title))`) y ≥ 2 proveedores | 567 |
| Comparación: listings en grupos de título crudo idéntico | 1,259 |

Distribución de proveedores distintos por grupo duplicado:

| proveedores en el grupo | grupos | % de grupos |
|---|---|---|
| 2 | 680 | 80.4 % |
| 3 | 118 | 13.9 % |
| 4–5 | 38 | 4.5 % |
| 6–10 | 10 | 1.2 % |
| > 10 | 0 | 0.0 % |

Si cada `title_core` fuese un producto, su tier de competencia (`competition_tier`, cortes UNIQUE ≤ 1, LOW ≤ 2, MEDIUM ≤ 5, HIGH ≤ 10, SATURATED > 10) sería:

| tier | title_core | % |
|---|---|---|
| UNIQUE | 23,306 | 96.5 % |
| LOW | 680 | 2.8 % |
| MEDIUM | 156 | 0.6 % |
| HIGH | 10 | 0.0 % |
| SATURATED | 0 | 0.0 % |

Top 30 grupos por número de proveedores distintos:

| title_core | proveedores | listings | tier | títulos crudos (hasta 3) |
|---|---|---|---|---|
| organizador de huevos | 8 | 8 | HIGH | ORGANIZADOR DE HUEVOS · Organizador de huevos · Organizador De Huevos |
| juego de herramientas | 7 | 7 | HIGH | Juego de herramientas 23 pcs · JUEGO DE HERRAMIENTAS 27 PIEZAS · Juego De Herramientas 37 Piezas |
| marcadores | 6 | 7 | HIGH | marcadores · MARCADORES X168 · Marcadores x 168 piezas |
| citrato de magnesio | 6 | 6 | HIGH | Citrato de magnesio · citrato de magnesio · CITRATO DE MAGNESIO |
| lonchera electrica | 6 | 6 | HIGH | Lonchera eléctrica · lonchera electrica · Lonchera electrica |
| nike tn | 6 | 6 | HIGH | NIKE TN · Nike TN Blanca · Nike TN Morado |
| organizador de bano | 6 | 6 | HIGH | ORGANIZADOR DE BAÑO · Organizador de baño · Organizador De Baño |
| proyector astronauta | 6 | 6 | HIGH | Proyector Astronauta · Proyector astronauta |
| set de arte | 6 | 6 | HIGH | set de arte · Set de Arte 144 Piezas · Set De Arte 208 Pcs |
| set de marcadores | 6 | 6 | HIGH | SET DE MARCADORES 120 PCS · set de marcadores 120 piezas · SET DE MARCADORES 168 PCS |
| cepillo alisador | 5 | 7 | MEDIUM | Cepillo Alisador · Cepillo alisador · CEPILLO ALISADOR |
| medias de compresion | 5 | 6 | MEDIUM | Medias de compresion · MEDIAS DE COMPRESION · Medias de compresión |
| organizador de zapatos | 5 | 6 | MEDIUM | ORGANIZADOR DE ZAPATOS · Organizador De Zapatos Transparente · ORGANIZADOR DE ZAPATOS TRANSPARENTE |
| parlante bluetooth | 5 | 6 | MEDIUM | PARLANTE BLUETOOTH D2146-B · Parlante Bluetooth Gts-1372 · Parlante Bluetooth MY571BT Verde Militar |
| almohada ortopedica | 5 | 5 | MEDIUM | Almohada Ortopedica · ALMOHADA ORTOPEDICA · Almohada ortopédica |
| cepillo secador one step | 5 | 5 | MEDIUM | Cepillo secador one step · CEPILLO SECADOR ONE STEP · cepillo secador one step |
| organizador de cocina | 5 | 5 | MEDIUM | Organizador De Cocina · ORGANIZADOR DE COCINA · ORGANIZADOR DE COCINA 85CM |
| organizador de ropa interior | 5 | 5 | MEDIUM | Organizador de ropa interior · Organizador De Ropa Interior · ORGANIZADOR DE ROPA INTERIOR |
| set de cuchillos | 5 | 5 | MEDIUM | Set de Cuchillos 13 piezas · SET DE CUCHILLOS 13 PIEZAS · Set De Cuchillos X5 Blanco |
| jogger dama | 4 | 14 | MEDIUM | JOGGER DAMA VERDE MILITAR · jogger dama · JOGGER DAMA |
| afilador de cuchillos electrico | 4 | 4 | MEDIUM | Afilador de cuchillos electrico · Afilador  De Cuchillos Electrico · Afilador De Cuchillos Electrico |
| audifonos f9 | 4 | 4 | MEDIUM | Audifonos F9 · AUDIFONOS F9 |
| camara espia a9 | 4 | 4 | MEDIUM | Camara Espia A9 · CAMARA ESPIA A9 |
| candado alarma | 4 | 4 | MEDIUM | Candado Alarma · CANDADO ALARMA |
| cepillo para mascotas | 4 | 4 | MEDIUM | Cepillo Para Mascotas · CEPILLO PARA MASCOTAS |
| cinta doble faz | 4 | 4 | MEDIUM | Cinta Doble Faz · CINTA DOBLE FAZ 5 METROS · CINTA DOBLE FAZ TRANSPARENTE |
| cinta led | 4 | 4 | MEDIUM | cinta led 5 metros · Cinta led 5 metros · Cinta LED multicolor de 5 metros |
| colageno hidrolizado | 4 | 4 | MEDIUM | Colágeno Hidrolizado 1L · Colágeno Hidrolizado 500 gramos · COLAGENO HIDROLIZADO X 3 |
| conjunto deportivo | 4 | 4 | MEDIUM | Conjunto deportivo · Conjunto deportivo 3 pcs · CONJUNTO DEPORTIVO 3 PIEZAS |
| correa retractil para mascotas | 4 | 4 | MEDIUM | Correa Retráctil Para Mascotas · Correa Retractil para Mascotas Blanco · Correa Retráctil Para Mascotas De 5m |

## 8. Precios (`sale_price`, COP)

| métrica | n | min | p25 | p50 | p75 | p90 | p95 | p99 | max | media |
|---|---|---|---|---|---|---|---|---|---|---|
| sale_price (todos) | 25,953 | 0 | 20,000 | 38,500 | 69,000 | 119,900 | 165,000 | 487,348 | 4,200,000,000 | 231,136 |

| métrica | n | min | p25 | p50 | p75 | p90 | p95 | p99 | max | media |
|---|---|---|---|---|---|---|---|---|---|---|
| sale_price (PRODUCT) | 25,902 | 1 | 20,330 | 38,900 | 69,500 | 119,900 | 165,000 | 484,890 | 4,200,000,000 | 231,559 |

| métrica | n | min | p25 | p50 | p75 | p90 | p95 | p99 | max | media |
|---|---|---|---|---|---|---|---|---|---|---|
| suggested_price (PRODUCT) | 24,950 | 0 | 39,500 | 64,900 | 105,300 | 160,000 | 220,900 | 622,550 | 85,905,000 | 102,380 |

| rango sale_price | listings | % |
|---|---|---|
| NULL | 5 | 0.0 % |
| ≤ 100 | 54 | 0.2 % |
| 101–10k | 1,935 | 7.5 % |
| 10k–50k | 14,293 | 55.1 % |
| 50k–100k | 6,410 | 24.7 % |
| 100k–500k | 3,013 | 11.6 % |
| > 500k | 248 | 1.0 % |

Listings PRODUCT con `suggested_price < sale_price` (margen negativo): 282.

## 9. Variaciones y combos

| concepto | listings | % |
|---|---|---|
| `product_type` = SIMPLE | 21,390 | 82.4 % |
| `product_type` = VARIABLE | 4,568 | 17.6 % |
| `variations` no vacío (columna) | 3,324 | 12.8 % |
| `raw_data.variations` no vacío | 4,578 | 17.6 % |
| … pero la columna `variations` vacía (variantes perdidas al cargar) | 1,254 | 4.8 % |
| `combo_combinations` no vacío (columna) | 0 | 0.0 % |
| `raw_data.combo_combinations` no vacío | 0 | 0.0 % |
| Título indica combo/kit/set/pack o «+» (`is_combo`) | 2,963 | 11.4 % |
| Título con cantidad (`quantity`) | 2,564 | 9.9 % |
| Título con talla/medida (`size_tokens`) | 1,862 | 7.2 % |
| Título con color (`color_tokens`) | 1,706 | 6.6 % |
| Título con alguna variante (`variant_tokens`) | 3,306 | 12.7 % |

Colores más frecuentes: `negro` 287, `blanco` 179, `azul` 147, `black` 124, `verde` 105, `rojo` 75, `blanca` 72, `gris` 71, `dorado` 69, `negra` 68, `multicolor` 49, `beige` 48, `roja` 39, `dorada` 35, `rosado` 35.

Tallas/medidas más frecuentes: `100 ml` 69, `s` 65, `m` 58, `xl` 54, `l` 43, `100ml` 40, `30ml` 24, `60ml` 23, `5 metros` 21, `xs` 21, `500ml` 20, `1000ml` 18, `500 ml` 18, `250ml` 17, `120ml` 16.

Cantidades más frecuentes: x2 493, x3 486, x4 174, x6 172, x5 121, x100 114, x1 111, x10 109, x12 105, x8 52.

## 10. Ruido en títulos

| prefijo de proveedor eliminado | títulos | supplier_id |
|---|---|---|
| `DI ` | 50 | 73779, 215864 |
| `DT ` | 15 | 73779, 215864 |
| `DZ ` | 4 | 73779, 215864 |
| `TE ` | 21 | 73779, 215864 |
| `UN ` | 6 | 73779, 215864 |
| `VA ` | 41 | 73779, 215864 |
| `VX ` | 36 | 73779, 215864 |
| `Z ` | 17 | 142287 |

`title_core` distinto de `lower(trim(title))` en 12,546 listings (48.3 %); `title_core` igual a `title_clean` (sin variantes que quitar ni acentos) en 16,767 (64.6 %).
