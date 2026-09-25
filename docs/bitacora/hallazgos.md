# Hallazgos

## H-001 · 2026-09-24 · El clasificador nunca pobló `taxonomy_concept`
- `select taxonomy_concept, count(*) from products group by 1` → 3000 filas con concepto vacío.
- Implicación: el clusterizador no tiene bloqueo por concepto real; cualquier bloqueo por taxonomía degenera a un solo bloque o a ninguno.

## H-002 · 2026-09-24 · Solo 296 clústeres, todos `competition_tier = LOW`
- Distribución de `total_competitors`: 161 con 1, 57 con 2, 25 con 3, … 1 con 52. Aun así todos quedaron en tier LOW → el cálculo del tier está roto o no se ejecutó.
- Un clúster de 52 "competidores" marcado LOW es un falso ganador garantizado.

## H-003 · 2026-09-24 · Cobertura de clústeres
- (pendiente de medir: cuántos de los 3000 productos tienen membresía en algún clúster; ver cronología).

> H-030 … H-039: cifras de `docs/evidencia/2026-09-24-dataset-report.md` (generado por
> `scripts/dataset_report.py` sobre mse_dev, 25,958 listings, tras `normalize_products` h1).

## H-030 · 2026-09-24 · Peso y dimensiones son mayoritariamente placeholders
- Crudo: `weight = 1.00` en 11,284 (43.5 %), `weight` NULL en 7,264 (28.0 %); dimensiones 0×0×0 en 3,562 (13.7 %), 1×1×1 en 3,324 (12.8 %), 10×10×10 en 2,286 (8.8 %); el mismo número en peso, largo, ancho y alto en 3,830 (14.8 %).
- Tras `normalize_physical`: peso útil en 6,830 listings (73.7 % NULL) y volumen útil en 9,217 (64.5 % NULL).
- Implicación: peso/volumen no pueden ser señal fuerte de identidad (causa raíz #5); el Decider y el blocking deben tratar NULL como «sin evidencia» (D-031).

## H-031 · 2026-09-24 · Unidades de peso mezcladas y valores absurdos
- 5,390 pesos (20.8 %) son > 50 y son gramos: los más frecuentes son 1000 (1,187), 100 (838), 500 (401), 200 (278), 3000 (230).
- 1,879 pesos (7.2 %) están en la banda ambigua (1, 50]; 4 pesos son implausibles (> 100 kg tras convertir; máx. 10,019,101) y 56 listings tienen algún lado > 300 cm.
- Decisión asociada: D-032.

## H-032 · 2026-09-24 · El HTML contamina descripciones y embeddings de texto a escala
- 17,002 descripciones con etiquetas HTML (65.5 % del total, 94.7 % de las no vacías); 7,722 con entidades; 8,002 vacías o NULL.
- 16,615 de los 25,958 `text_source` de `product_text_embeddings` (64.0 %) contienen etiquetas HTML y 5,245 (20.2 %) entidades → confirma a escala la causa raíz #10 (en el seed eran 2,498 / 3,007).
- `strip_html` baja la longitud media de 1,422 a 1,071 caracteres. Todos los embeddings de texto deben recalcularse con `title_core` + `description_clean`.

## H-033 · 2026-09-24 · 54 listings no son productos (0.2 %)
- 29 SHIPPING_FEE (28 proveedores: «ENVIO PRIORITARIO», «Envio express», «FLETE GLINT», «ORDEN PRIORITARIA»…), 17 TEST_OR_PLACEHOLDER (16 proveedores: «prueba 2», «test 2», «VARIOS», «PAKA STORE» a 1 COP…), 8 SERVICE_OR_ADJUSTMENT (7 proveedores: garantías, obsequios a 1 COP).
- Pocos en volumen, pero cada uno es un falso competidor y un candidato a contaminar clústeres (como el #232 con «ENVIO PRIORITARIO»). Revisados uno a uno: `docs/evidencia/2026-09-24-higiene.md` §3.

## H-034 · 2026-09-24 · Oferta muy fragmentada: la mayoría de proveedores tiene 1–5 listings
- Listings por proveedor: mediana 2, p75 5, p90 14, p99 80.5, máx. 1,392 (proveedor 192984). 1,588 proveedores (44 % de 3,574) tienen un solo listing.
- Los 20 mayores suman 5,794 listings (22.3 %); 2 proveedores tienen > 500 listings (8.9 % del total).
- Implicación: con pocos listings por proveedor, contar proveedores distintos (D-035) cambia poco el total pero sí los clústeres dominados por un catálogo grande de variantes.

## H-035 · 2026-09-24 · Duplicación exacta entre proveedores: 846 grupos de `title_core`
- Universo: 25,904 listings activos PRODUCT → 24,152 `title_core` distintos. 846 grupos tienen ≥ 2 proveedores distintos: 2,107 listings (8.1 %) de 765 proveedores. Con título crudo idéntico solo aparecen 567 grupos / 1,259 listings → la normalización encuentra un 49 % más de grupos.
- Proveedores por grupo: 680 con 2, 118 con 3, 38 con 4–5, 10 con 6–10, 0 con > 10. Mayores: «organizador de huevos» (8 proveedores), «juego de herramientas» (7), «proyector astronauta», «citrato de magnesio», «lonchera electrica», «nike tn» (6).
- 660 listings extra repiten `title_core` dentro del mismo proveedor (variantes / re-publicaciones).
- Por igualdad exacta de título el 96.5 % de los `title_core` saldría UNIQUE: el título solo **no** puede medir saturación; la cifra es una cota inferior (D-039) y hace falta la identidad visual.

## H-036 · 2026-09-24 · Un cuarto del catálogo no tiene embedding visual
- `url_image_s3` no vacío en 25,658 (98.8 %), pero solo 19,549 productos (75.3 %) tienen filas en `product_images` y 19,407 (74.8 %) embedding visual → 6,551 (25.2 %) no pueden compararse por imagen.
- `product_images`: 63,700 filas; 6,409 productos con 0 imágenes, 5,287 con 1. Texto: 25,958 embeddings (100 %), pero con HTML (H-032).

## H-037 · 2026-09-24 · «Proveedor distinto» no siempre es «negocio distinto»
- 43 `store_name` (normalizados) los comparten 89 `supplier_id` (p. ej. «dts importadores» = 35040 y 298547, 257 listings; «perfumeria mayorista» y «gravifly» con 3 ids cada uno); 1,036 proveedores no tienen `store_name` (NULL, vacío o el texto «null»).
- Los proveedores 73779 y 215864 usan los mismos prefijos privados (DI, DT, DZ, TE, UN, VA, VX; 173 títulos) → casi seguro el mismo negocio con dos cuentas.
- Implicación: `distinct_active_suppliers` sobreestima competidores en estos casos; falta deduplicar cuentas (por `store_name`, teléfono, prefijos).

## H-038 · 2026-09-24 · Precios con outliers y márgenes negativos
- `sale_price`: mediana 38,500 COP, p25 20,000, p75 69,000, p99 487,348; máx. 4,200,000,000 COP (outlier evidente); 5 NULL y 54 ≤ 100 COP.
- 282 listings PRODUCT tienen `suggested_price < sale_price` (margen negativo), lo que rompe cualquier métrica de margen que no los filtre.

## H-039 · 2026-09-24 · Variantes perdidas al cargar y combos sin estructura
- `product_type = VARIABLE` en 4,568 (17.6 %); `raw_data.variations` no vacío en 4,578, pero la columna `variations` solo en 3,324 → **1,254 listings (4.8 %) perdieron sus variaciones** en la carga/importación.
- `combo_combinations` está vacío en todos (columna y `raw_data`): los combos solo se detectan por título: `is_combo` en 2,963 (11.4 %), cantidad en 2,564 (9.9 %), talla/medida en 1,862 (7.2 %), color en 1,706 (6.6 %).
