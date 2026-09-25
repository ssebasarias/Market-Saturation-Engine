# Hallazgos

Cada hallazgo tiene ID `H-NNN`, fecha, evidencia. Los rangos de IDs están
reservados por actor para evitar choques al fusionar ramas:
`H-001…H-029` orquestador · `H-030…H-039` agente-higiene · `H-040…H-049`
agente-similitud · `H-050…H-059` agente-clasificador · `H-060…H-069`
agente-clusterizador · `H-070…H-079` agente-ganadores · `H-080…` libres.

## H-001 · 2026-09-24 · El clasificador nunca pobló `taxonomy_concept`
- `select taxonomy_concept, count(*) from products group by 1` → 3000 filas con concepto vacío (seed) y 25,958 (dataset DropTools).
- Implicación: no existe bloqueo por concepto real; el clusterizador Decider ignora la taxonomía.

## H-002 · 2026-09-24 · Solo 296 clústeres, todos `competition_tier = LOW`
- Distribución de `total_competitors`: 161 con 1, 57 con 2, 25 con 3, … 1 con 52. Todos LOW → el tier nunca se calcula (solo lo escribe `meta_scholar`, que requiere token de Meta Ads).

## H-003 · 2026-09-24 · Cobertura de clústeres en el seed
- 683 de 3000 productos con membresía; 2317 fuera de todo clúster. Un "ganador" con 1 competidor puede ser un producto cuyos duplicados nunca entraron a un clúster (fragmentación).

## H-004 · 2026-09-24 · DropTools ya tiene un dataset 8.6× mayor
- `droptools_db` (docker, puerto 5433): 25,958 productos, 3,574 proveedores, 25,958 embeddings de texto (minilm-l12-multilingual-v1), 19,407 embeddings visuales (siglip-so400m-patch14-384-fp16-v1), 45,499 embeddings por imagen, 63,700 imágenes, 0 clústeres, 0 conceptos. Scrapeado 2026-05-18 → 2026-06-02.
- Esquema idéntico al de MSE salvo `dropi_app_description` ↔ `app_description`.

## H-005 · 2026-09-24 · Duplicados reales y ruido visibles a simple vista
- Título idéntico entre proveedores: "Muñeco Baby Yoda Peluche Star Wars 30cm" (proveedores 75 y 269883), "proyector astronauta" (6 proveedores), "cepillo secador one step" (5), "camara espia a9" (4), "audifonos f9" (4).
- Ruido no-producto: "envio prioritario"/"envío prioritario" con 16 proveedores → debe filtrarse antes de contar.
- 110 títulos con "peluche" en 70 proveedores mezclan juguetes, bolsos, alfombras, cosmetiqueras, antiestrés, mascotas → el problema concepto-vs-forma que describe el dueño.

## H-006 · 2026-09-24 · [Auditoría] Los "ganadores" del seed son en su mayoría pares indecisos, no productos poco saturados
- 2928/2928 decisiones del Decider quedaron en zona gris (0.40–0.85) con estado NEEDS_AUDIT: el árbitro Ollama nunca respondió (URL fallida se cachea para siempre; `/api/generate` 404 si el modelo no está descargado).
- Cada objetivo sin match se guarda como clúster de 1 listado; 153 de los 218 candidatos a ganador son estos huérfanos.
- Evidencia: `docs/evidencia/2026-09-24-auditoria-pipeline.md` §3.2, §8.1.

## H-007 · 2026-09-24 · [Auditoría] La fórmula de ganador convierte todo clúster de 1 listado en candidato
- `winner = 0.70·(1 − min(n/5,1)) + 0.30·min(margen/0.40,1)`; con n=1 y margen 0 → 0.56 ≥ 0.55. Sin señal de demanda. Sin usar la confianza del match.

## H-008 · 2026-09-24 · [Auditoría] El Decider se entrenó con un dataset degenerado
- 111 filas; 75 negativos todos anclados en el producto 232; `weak_sim` nunca se genera (`text_embeddings={}` hardcodeado); rasgos de texto e imagen-por-imagen en 0; negativos con visual máx 0.728 → el modelo aprendió "visual > 0.73 ⇒ match".
- Fuga de etiqueta: `title_lexical_similarity` = 50.8 % de la ganancia; el modelo control sin título rinde mejor (F1 0.918 vs 0.880) pero se sirve el completo. Sin calibración; split aleatorio por fila; activación por F1 sobre 28 filas.

## H-009 · 2026-09-24 · [Auditoría] Datos físicos placeholder tratados como señal fuerte
- weight=1.00 en 92 % de productos; dimensiones 0×0×0 / 1×1×1 / 10×10×10 en ~85 %; unidades mezcladas (1 vs 1000). `_ratio_min_max` devuelve 1.0 cuando ambos son 0. `dimensions_volume_ratio` es el 2.º rasgo del modelo. El carril físico del blocking añade 50 productos aleatorios por objetivo.

## H-010 · 2026-09-24 · [Auditoría] Componentes conexas encadenan categorías distintas
- Sin cannot-link, sin tamaño máximo, sin verificación de coherencia. Clúster #225 "Arctic Air" contiene dispensadores de agua, licuadoras, compresores; #12 afiladores + dispensador de comida de mascotas; #255 13 modelos distintos de audífonos.
- El prompt del árbitro dice "variantes muy cercanas cuentan como match" y su confianza se ignora.

## H-011 · 2026-09-24 · [Auditoría] Se cuentan listados, no proveedores distintos
- `total_competitors = len(member_ids)`; `exclude_same_supplier=False`; `provider_same` constante 0 en entrenamiento. Clúster #232: 52 listados (tallas/colores) de 4 proveedores → 52 "competidores".

## H-012 · 2026-09-24 · [Auditoría] Persistir clústeres corrompe los conteos
- Cada componente crea un clúster nuevo y roba miembros sin decrementar el anterior → 30 contadores obsoletos y 1 clúster fantasma; `update_cluster_metrics` es `pass`; `is_active` nunca pasa a False; el filtro del loader hace permanente la saturación falsa.

## H-013 · 2026-09-24 · [Auditoría] Clasificador sin taxonomía ni imagen
- Conceptos de texto libre inventados por llama3.2 (3B) solo con título; consenso con 1 vecino basta; UNKNOWN cuenta como concepto y se propaga; comparación por cadena exacta fragmenta duplicados ("Audífonos Bluetooth" ≠ "Auriculares inalámbricos"); si Ollama falla no se guarda nada y se re-seleccionan los mismos 50 para siempre (inanición).

## H-014 · 2026-09-24 · [Auditoría] Blocking con ruido y embeddings de texto contaminados con HTML
- Tope `set(list(candidatos)[:200])` descarta candidatos al azar; `LIMIT` sin `ORDER BY`; sin filtro `is_active`; el vector de texto se construye con `title | HTML[:500] | attributes` truncado a 128 tokens (83 % de entradas contienen HTML).

## H-015 · 2026-09-24 · [Auditoría] La documentación describe un sistema que el código no implementa
- 14 discrepancias listadas en `docs/evidencia/2026-09-24-auditoria-pipeline.md` §7 (clasificador "antes de clusterizar", dedup por (product_id, supplier_id), "un clúster = un SKU", "saturación = proveedores", evaluación honesta nunca ejecutada, etc.).

## H-016 · 2026-09-24 · Conflicto de puerto 5432 en el host
- Un PostgreSQL 17 nativo de Windows (servicio `postgresql-x64-17`, PID 9572) escucha en 5432 y responde antes que el contenedor docker de MSE; por eso Django fallaba con "password authentication failed" aunque el contenedor aceptaba la contraseña. Ver D-007.

## H-017 · 2026-09-24 · [Investigación 04] Una muestra aleatoria no puede confirmar un ganador, solo descartarlo
- Con fracción de muestreo π≈0.115 (3k de 26k), un concepto visto con 1 proveedor tiene solo 31–49 % de probabilidad de tener realmente ≤2; uno con 10 proveedores reales parece ganador el 86 % de las veces si aparece en la muestra. Para ±1 al 90 % se necesita π ≥ 0.84 (S=2) / 0.89 (S=3).
- Ver k≥3 proveedores distintos SÍ prueba saturación (salvo sobre-fusión). El error es asimétrico: la etiqueta "ganador" es la incierta; submuestreo y fusiones perdidas la inflan.
- Umbral ≤2 con respaldo económico: Bresnahan & Reiss (1991); Baye, Morgan & Scholten (2004).
- Fuente: `docs/research/04-estadistica-de-saturacion-y-criterio-de-ganador.md`.

## H-018 · 2026-09-24 · [Investigación 01] Los falsos ganadores son, sobre todo, productos fragmentados
- El costo dominante para detectar ganadores es el match perdido (fragmenta un concepto en trozos de 1–2 proveedores), no el match erróneo. El umbral p≥0.85 del Decider agrava esto.
- LLM 7–8B por pares sin ejemplos: Llama-3.1-8B ≈ 53 F1 en WDC Products; con selección sobre lista de candidatos sube a 76 F1 (ComEM, COLING 2025); reglas explícitas y "explicar y luego decidir" ayudan. Blueprint de producción: DoorDash "Retrieve, Match, Escalate" (2026) con bandas calibradas aceptar/rechazar/escalar y VLM para el medio.
- Shopee 2021: el ganador normalizó y concatenó embeddings, unió matches imagen-solo/texto-solo/combinado con umbrales separados, "min2" y neighborhood blending; nadie usó componentes conexas sin cortar puentes.
- SigLIP es un buen default (supera a DINOv2 en benchmarks e-commerce e ILIAS 2025). pHash es señal barata de alta precisión para fotos re-subidas. `qwen2.5vl:7b` (6.0 GB) y `qwen3-vl:8b` (6.1 GB) caben en la RTX 4060.
- Fuente: `docs/research/01-product-matching-sota.md`.

## H-019 · 2026-09-24 · El entorno bloquea cualquier uso de las credenciales de Dropi en esta sesión
- El clasificador de permisos denegó: (a) un agente que citara las credenciales; (b) un agente que portara el login/2FA a este repo; (c) ejecutar el propio scraper de DropTools (que usa las credenciales de su BD). Categoría reportada: "Credential Exploration".
- Consecuencia: en esta sesión no hay login a Dropi, ni scraping nuevo, ni sonda de búsqueda en Dropi. El desarrollo usa los 26k productos ya scrapeados (H-004). Ver D-008.

## H-020 · 2026-09-24 · [Investigación 03] El fallo 0/3000 del clasificador es un bug de pipeline, no del modelo
- Los cuatro modelos locales devuelven JSON válido 5/5 cuando se pasa el esquema JSON en `format` de Ollama. Causas probables del 0/3000: `_ensure_base_url()` guarda `None` para siempre si Ollama no responde al primer intento; timeout de 30 s menor que la carga en frío de qwen3:8b (28 s); prompt en inglés sin vocabulario ni ejemplos.
- Calidad: solo qwen3:8b (think=false) acertó 5/5 (peluche térmico → salud; oso y jirafa → "peluche de juguete"; peluche de perro → mascotas). gemma3:4b y llama3.1:8b no unieron oso+jirafa; llama3.2 puso el térmico en hogar. En 8 títulos difíciles reales qwen3:8b erró el dominio en 4 y aun así reportó confianza "alta" → la confianza auto-reportada no sirve; hay que medir acuerdo entre modelos o entre muestras.
- Literatura: clasificar plano (GPT-4 0.91 plano vs 0.70 jerárquico); few-shot es lo que más pesa (Llama-2-70B 0.37 → 0.96 wF1); recuperar top-K categorías candidatas y que el LLM elija (Amazon dual-expert, GetYourGuide, Shopify).
- Diseño propuesto: registro de concepto con función en campos propios (dominio de uso de lista fija, tipo de objeto, función principal) y variantes aparte; canonicalizar embebiendo el concepto con bge-m3 y agrupando dentro del dominio → clave `dominio|concepto_canónico`; opcionalmente mapear a Google Product Taxonomy en español (5,595 nodos; ya separa 1259 juguetes / 6205 compresas térmicas / 5010 juguetes para perro).
- Imágenes: la función (térmico vs juguete) rara vez se ve en la foto; el lado de texto de SigLIP so400m es solo inglés; VLM bajo demanda para títulos crípticos.
- Rendimiento medido (1 petición a la vez): qwen3:8b ≈ 1,140 productos/h (~23 h para 26k); gemma3:4b ≈ 1,800/h; llama3.2 ≈ 2,400/h; 10 peticiones simultáneas no mejoran con la configuración actual; bge-m3 ≈ 72 títulos/s. Palancas: deduplicar títulos, JSON corto, solo casos inciertos al LLM.
- Fuente: `docs/research/03-clasificacion-y-entendimiento-de-concepto-de-producto.md`.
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

## H-110 · 2026-09-25 · [UI v2] Ningún «ganador» por `title_core` exacto sobrevive sin revisar: 3–20 proveedores candidatos más
- Para los 8 ganadores del build demo (clústeres = grupos exactos de `title_core`), `candidate_pairs` (rv2.1, 746,806 pares) tiene entre **3 y 21 productos de otros proveedores fuera del clúster con similitud ≥ 0.90** (máx. de visual, visual por imagen, título MiniLM/BGE), de 3 a 20 proveedores distintos; 7 de 8 tienen además vecinos ≥ 0.95. Ej.: «Proyector Astronauta con bluetooth» 2 proveedores por título → 12 proveedores candidatos ≥ 0.90; «Cepillo vapor mascotas» 2 → 7 (visual 0.94 con «CEPILLO DE VAPOR PARA MASCOTAS» de otro proveedor).
- Implicación: confirma D-039 y H-018 (el falso ganador nace del duplicado no encontrado). La UI muestra estos vecinos en el detalle («Posibles duplicados fuera del clúster») y la cola `winners` de la revisión los pone primero.
- Evidencia: [evidencia](../evidencia/2026-09-25-ui-v2.md) §6.

## H-111 · 2026-09-25 · [UI v2] La zona gris visual es demasiado grande para revisarla entera
- De 701,545 pares candidatos entre proveedores distintos, **111,761** tienen `visual_cos` ∈ [0.80, 0.95). Aun a 10 pares/min serían ~186 h de revisión humana.
- Implicación: la revisión humana debe ser una **muestra** (cola `gray` en orden pseudoaleatorio estable) más una muestra uniforme (`random`) para estimar tasas sin sesgo; el juez LLM/VLM cubre el resto. Cada etiqueta necesita su cola de origen (H-115).
- Evidencia: [evidencia](../evidencia/2026-09-25-ui-v2.md) §1, consulta en `docs/ui-v2.md`.

## H-112 · 2026-09-25 · [UI v2] El 36 % de los pares candidatos no tiene similitud visual
- `candidate_pairs`: `visual_cos` presente en 475,131 de 746,806 pares (63.6 %); el resto viene solo por carriles de título. Coherente con H-036 (25 % del catálogo sin embedding visual).
- Implicación: la banda `gray` (definida sobre `visual_cos`) nunca muestra esos pares; se ven en `random` y `winners`. Una banda sobre el score fusionado (fase 3) la sustituirá.
- Evidencia: [evidencia](../evidencia/2026-09-25-ui-v2.md) §1.

## H-113 · 2026-09-25 · [UI v2] `store_name = 'null'` (texto) llegaba a la interfaz
- 1,036 de 3,574 proveedores (29 %) tienen `store_name` igual al texto «null» (ya contado en H-037); todos tienen `name`. La primera versión del detalle mostraba «null» como proveedor.
- Corrección: la API usa `name` cuando `store_name` es vacío, «null» o «none» (`SUPPLIER_NAME_SQL`, commit `cb96ad6`, test `test_literal_null_store_name_falls_back_to_name`).

## H-114 · 2026-09-25 · [UI v2] La restricción única de `pair_labels` no deduplica si `labeled_by` es NULL
- `pair_labels_uniq` = (`pid_a`, `pid_b`, `source`, `labeled_by`); en PostgreSQL los NULL son distintos entre sí, así que dos etiquetas humanas anónimas del mismo par no chocan.
- Implicación: la API pone `labeled_by = "dueño"` por defecto y usa `update_or_create` (D-114).

## H-115 · 2026-09-25 · [UI v2] `PairLabel` no registra de qué cola salió el par ni cuándo se re-etiquetó
- El modelo (D-013) no tiene columna de origen/estrategia ni `updated_at`. Sin el origen no se puede re-ponderar la evaluación: los pares `gray` y `winners` están sesgados hacia casos difíciles; solo `random` estima tasas reales.
- Mitigación sin migración: prefijo `[origen=…]` en `notes` (D-116). Pendiente: columna `origin` (+ `updated_at`) en una migración del orquestador.

## H-116 · 2026-09-25 · [UI v2] La galería vive en `product_images`, no en `raw_data.gallery`
- `raw_data.gallery` tiene exactamente 1 entrada en 25,658 productos (0 en 300); `product_images` tiene 63,700 imágenes de 19,549 productos (hasta 10+ por producto), todas con URL absoluta del CDN.
- Implicación: la API arma la galería desde `product_images` (principal primero, por `position`) y cae a `raw_data.gallery[].urlS3` + CDN solo si no hay filas.

## H-117 · 2026-09-25 · [UI v2] Las tablas de otras ramas cambian mientras el servidor corre
- Durante la sesión: `candidate_pairs` 569,961 → 746,806 filas y se llenó `title_cos_bge`; `pair_judgments` 160 → 269; `product_concepts` 0 → 60. Existen en `mse_dev` pero no en la BD de tests.
- Implicación: la existencia de tablas/columnas se comprueba por petición y no se cachea (D-112); los tests crean las tablas con DDL dentro de la transacción.

## H-118 · 2026-09-25 · [UI v2] El contrato D-013 no fija la unidad de `margin_est` ni qué build manda en `winners_v2`
- `WinnerV2.margin_est` no dice si es fracción o porcentaje; `WinnerV2.build_version` puede diferir del build de su clúster.
- Implicación: la API interpreta `margin_est` como fracción (D-118) y filtra ganadores por el build del clúster (D-117). La fase 4 debe respetar ambas convenciones o avisar.

## H-119 · 2026-09-25 · [UI v2] `title_core` exacto junta tamaños distintos por debajo del veto de precio ×3
- «Fuente de agua para mascotas»: 3 proveedores con precios 45,000 / 73,000 / 131,950 COP (razón 0.34); el más caro es la versión de 2.4 L. La razón max/min (2.93) no alcanza el veto «precio ratio > 3» del plan v2 (principio 3).
- Implicación: la capacidad/tamaño debe ser atributo de variante o veto propio; la vista Familias lo hace visible con el rango de precio por clúster.
