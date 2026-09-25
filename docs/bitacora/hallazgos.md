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

<!-- agente-recuperacion: H-100 … H-109. Evidencia: docs/evidencia/2026-09-25-retrieval-v2.md -->

## H-100 · 2026-09-25 · Con la GPU ocupada por LLMs de otros agentes, Ollama no sirve bge-m3 o lo sirve a 30 textos/s
- 1.er intento (23:44): ninguna respuesta de `/api/embed` en ~7 min mientras `gemma3:4b` / `qwen3:8b` ocupaban la GPU; una sonda `curl -m 60` también expiró. Se detuvo el proceso; MiniLM ya estaba guardado.
- 2.º intento (00:06): 24,765 textos distintos en 828.4 s = **29.9 textos/s**, 0 reintentos, con `qwen3:8b` al 97 % de GPU (la investigación 03 midió ≈ 72 títulos/s con la GPU libre).
- Implicación: bge-m3 es el 81 % de los ≈ 17 min de la canalización; todo lo que dependa de Ollama necesita reintentos, `--only-missing` y un orden de ejecución que no bloquee (D-108).

## H-101 · 2026-09-25 · La recuperación v2 produce 746,806 pares, con cobertura casi total
- 701,545 entre proveedores (93.9 %) y 45,261 del mismo proveedor. Pares por producto: mediana 46, p90 124, p99 228, máx. 548.
- Solo 563 de 25,904 productos (2.2 %) quedan sin candidato de otro proveedor: 368 de 19,373 con visual (1.9 %) y 195 de 6,531 sin visual (3.0 %).
- Tamaño por carril: visual 184,871 · MiniLM 409,943 · bge-m3 308,393 · `title_core_exact` 3,722 · pHash 5,706. Construcción 71.6 s + enriquecimiento 42 s.

## H-102 · 2026-09-25 · Los títulos del mismo producto se parecen poco: el carril de título tiene recall ≈ 0.4–0.6
- Positivos plata independientes del texto (4,227 pares entre proveedores con `visual_cos ≥ 0.953` o pHash ≤ 4): coseno de título mediano **0.641 (MiniLM)** y **0.705 (bge-m3)**; p25 0.453 / 0.594.
- Recall de los carriles de título sobre esos positivos: MiniLM 0.406 a 0.70; bge-m3 0.627 a 0.65; visual 0.922 a 0.78.
- Implicación: la identidad descansa en la imagen; los 6,531 productos sin embedding visual (H-036) tienen un techo de recall ≈ 0.5–0.6 y necesitan vectorizar sus imágenes antes de declararlos ganadores.

## H-103 · 2026-09-25 · Título idéntico no es foto idéntica; el carril visual confirma el 80 % de los grupos comprobables
- De los 846 grupos de `title_core` exacto entre proveedores, bge-m3 encuentra 846 (100 %), MiniLM 829 (98.0 %) y el visual 423; solo 527 grupos tienen algún par con visual en ambos lados → **80.3 %** (76.2 % a nivel de par, 718 / 942).
- Coseno visual de los pares con el mismo `title_core`: mediana 0.875, p25 0.788, p10 0.696 → una parte de los grupos exactos son modelos distintos con título genérico (limitación ya descrita en `docs/hygiene.md` §1.5).

## H-104 · 2026-09-25 · pHash ≤ 4 no es un positivo casi seguro sin filtrar imágenes genéricas y sin el visual
- Sin filtro: 1,855 pares entre proveedores con pHash ≤ 4, de los que 526 tenían `visual_cos < 0.6` y 241 en [0.6, 0.783) (41 %). Las imágenes coincidentes de los 526 pesaban 2,132 bytes de mediana; tres hashes explicaban 367 de 620 parejas: `aba45c6d3d386293` (240 B, 29 productos), `ddf2f6c8b084a155` (2,132 B, 26 productos) y `8000000000000000` (imagen plana, 17 productos de 7 proveedores).
- Con el filtro de imágenes genéricas (D-104; 428 hashes descartados): 1,338 pares, de los que 224 siguen < 0.6 y 101 en [0.6, 0.783). Una muestra de 12 de los 224 son todos productos distintos (champú / body splash, Sikaflex / monocontrol…): colisiones de pHash entre fotos de composición parecida.
- Implicación para D-041/D-043: «pHash ≤ 4 ⇒ aceptar» debe exigir además `visual_cos ≥ 0.783` (propuesta D-109).

## H-105 · 2026-09-25 · El riesgo H-018 medido: 1 de cada 3 productos «únicos por título» tiene un gemelo visual de otro proveedor
- 23,797 productos tienen un `title_core` con un solo proveedor. De los 17,809 con visual, **5,834 (32.8 %)** tienen un candidato de otro proveedor con `visual_cos ≥ 0.90` y 2,159 (12.1 %) con ≥ 0.953.
- Aplicando la regla de aceptación D-041 a los candidatos de proveedores nuevos: 4,895 (20.6 %) tendrían al menos uno aceptado y **2,757 (11.6 %) pasarían a ≥ 3 proveedores**. En grupos de 2 proveedores: 499 de 1,489 (33.5 %).
- En total 3,256 de 25,286 productos UNIQUE/LOW por título (12.9 %) dejarían de serlo; con `visual ≥ 0.90` como cota superior serían 4,630 (18.3 %). Son falsos ganadores que la v1 no podía ver.

## H-106 · 2026-09-25 · bge-m3 recupera mejor que MiniLM a igual volumen, pero su escala de coseno es más baja
- Vecino nº 1 entre proveedores: mediana 0.776 (bge-m3) frente a 0.844 (MiniLM). A 0.70 bge-m3 solo da 127,428 pares (recall 0.513); a 0.65, 284,768 pares con recall 0.627, frente a 389,093 pares y 0.406 de MiniLM a 0.70.
- Por eso el carril bge-m3 usa 0.65 (D-103). Un mismo umbral nominal no significa lo mismo en dos modelos.

## H-107 · 2026-09-25 · Los carriles son complementarios (unión al estilo Shopee)
- Pares que solo encuentra un carril: visual 69.6 %, MiniLM 72.5 %, bge-m3 58.7 %, pHash 41.3 %, `title_core_exact` 2.8 %.
- Entre proveedores, V∩M = 27,788 y V∩B = 40,798 frente a 168,225 visuales: imagen y título encuentran casi siempre pares distintos. `title_core_exact` queda cubierto por bge-m3 en el 99.7 % de sus pares.

## H-108 · 2026-09-25 · `visual_max_img` casi no se separa del centroide
- En los 443,547 pares entre proveedores con ambos: p50 0.704 frente a 0.706, p90 0.849 frente a 0.851, p99 0.949 frente a 0.948. Coherente con el AUC del estudio de similitud (0.969 frente a 0.975). Se guarda porque es barato (26.8 s) y ayuda cuando solo una foto de la galería coincide.

## H-109 · 2026-09-25 · Hubs de texto e imágenes plantilla de un proveedor
- «Gaban paño PARIS» (proveedor 86288) tiene 548 pares, 547 de MiniLM y 0 visuales: aparece en el top-50 de muchos títulos genéricos de ropa. Solo el 58.0 % de las aristas MiniLM son mutuas, frente al 75.3 % de las visuales: `mutual_*` y `lane_ranks` sirven para descontar hubs.
- El proveedor 32448 («cuadrosymas») reutiliza dos imágenes plantilla en 84 productos cada una (hash exacto); quedan fuera del carril pHash por el filtro de > 50 productos (D-104).
