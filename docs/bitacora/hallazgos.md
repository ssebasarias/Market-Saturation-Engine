# Hallazgos

Cada hallazgo tiene ID `H-NNN`, fecha, evidencia. Los rangos de IDs están
reservados por actor para evitar choques al fusionar ramas:
`H-001…H-029` orquestador · `H-030…H-039` agente-higiene · `H-040…H-049`
agente-similitud · `H-050…H-059` agente-clasificador · `H-060…H-069`
agente-clusterizador · `H-070…H-079` agente-ganadores · `H-080…` libres.

> Tabla vigente de rangos por actor (amplía y corrige esta cabecera; D-132): [README de la bitácora](README.md#rangos-de-ids-por-actor).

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
<!-- agente-similitud: H-040 … H-049. Fuente: docs/evidencia/2026-09-24-similarity-study.md; (Tn) = docs/evidencia/similarity-study/tablas.md -->

## H-040 · 2026-09-24 · Grafo visual denso, con hubs que truncan el top-30
- **Tamaño:** 1,838,545 pares entre proveedores tienen coseno visual ≥ 0.70 (T11).
- **Grado exacto** (T2):

  | τ | grado medio | p99 | máximo |
  |---|---|---|---|
  | 0.85 | 6.09 | 50 | 91 |
  | 0.90 | 2.60 | 24 | 84 |

- **Hubs:** en el 4.1 % de los nodos visuales, y en el 4.8 % de los de texto, el vecino nº 30 ya supera 0.85 (T1).
- **Consecuencia:** un bloqueo top-30 pierde aristas en los hubs. Hay que usar un umbral exacto, o un k mayor en esos nodos.

## H-041 · 2026-09-24 · El vector de texto almacenado sirve poco para emparejar
- **Origen del ruido:** el vector se calcula sobre título + HTML + atributos, y el 64 % de las entradas contiene HTML (16,615 de 25,958, T0).
- **Comparación sin circularidad** (esquema E2, T7): el texto almacenado tiene AUC 0.747; el embedding solo-título, 0.928.
- **Vecinos del mismo proveedor:** 0.172 con el texto almacenado frente a 0.094 con el solo-título (T3).
- **Recall@10 de pares con imagen compartida:** 0.595 frente a 0.740 (T3).
- **Por qué:** el HTML contiene plantillas de cada proveedor, así que acerca listados de un mismo proveedor en vez del mismo producto.

## H-042 · 2026-09-24 · Cuánto rinden las etiquetas gratuitas, y cuánto ruido traen
- **Título normalizado idéntico entre proveedores:** 1,070 pares crudos, 582 tras filtros («estrictos»); solo 308 tienen visual en ambos lados (T4, T5).
- **Mismo archivo de imagen:** 150 pares con nombre de archivo distintivo, pero solo 7 con el basename completo idéntico. Dropi antepone un timestamp a cada subida, así que el criterio literal «mismo urlS3» casi no encuentra nada.
- **pHash casi idéntico:** 140 pares en una muestra de 3,000 imágenes (T4).
- **Ruido en los positivos por imagen:** algunas imágenes genéricas o de plantilla se comparten entre productos sin relación, p. ej. «FLORA LIV» ↔ «Rallador de queso», con coseno visual 0.325. Ver `proxies_casos_limite.md`.
- **El supuesto «mismo proveedor ⇒ producto distinto» falla en parte.** Hay 166,635 pares del mismo proveedor en el conjunto candidato (T4), que se separan así:
  - 1,941 son variantes (talla o color);
  - 138,517 tienen título distinto;
  - 25,427 tienen categorías Dropi disjuntas. De estos, el 94.9 % también tiene título distinto (T4).

## H-043 · 2026-09-24 · La señal visual es la principal; precio y máximo por imagen aportan poco
AUC sin circularidad (E2, T7):

| señal | AUC E2 |
|---|---|
| coseno del centroide visual | 0.975 |
| coseno máximo imagen-imagen | 0.969 (no mejora al centroide) |
| ratio de precio | 0.776 |
| fusión 0.6·visual + 0.4·título | 0.986 |

- Con coseno visual ≥ 0.833 el recall es 0.90 y el FPR 2.5 %. Con ≥ 0.90, recall 0.692 y FPR 1.0 % (T8, T9).

## H-044 · 2026-09-24 · La zona gris visual es ancha
- **Banda:** coseno visual en [0.783, 0.953) (T11).
- **Tamaño:** 171,792 pares entre proveedores, que tocan 14,360 productos.
- **Resolución por título:** se aceptan 5,264 pares, se rechazan 46,184 y **quedan 121,034 para un árbitro** (T11).
- **Sensibilidad:** según cómo se definan los bordes, el árbitro recibe entre 12,337 y 121,034 pares (T11b).

## H-045 · 2026-09-24 · Similitud visual alta no significa misma foto ni mismo título
- **pHash:** entre los pares entre proveedores con coseno visual ≥ 0.95, solo el 4 % tiene la imagen principal casi idéntica (hamming ≤ 4). Por debajo de 0.95, el 0 % (T6).
- **Título**, en la banda [0.95, 1.00]:
  - solo el 17.5 % de los pares tiene un título casi seguro coincidente (coseno ≥ 0.867);
  - el 24.8 % tiene títulos muy distintos (coseno < 0.5) (T14).

## H-046 · 2026-09-24 · Las componentes conexas encadenan productos sin relación
- **Solo visual:** con coseno ≥ 0.85, una sola componente reúne 2,039 productos de 617 proveedores, que mezclan organizadores, medias, hervidoras, compresores… (T12, `componentes_top10.md`).
- **Reglas fusionadas:** las de mejor F1 por pares aceptan aristas con coseno visual < 0.80 cuando el título coincide moderadamente, y producen una componente gigante de 11,936 a 18,228 productos (T12). Entre ellas está f_max ≥ 0.825.
  - Incluso la regla escalonada de alta precisión (exige coseno de título ≥ 0.95 por debajo de visual 0.87) llega a una componente de 445.
- **kNN mutuo (k=10):** solo reduce el máximo de 2,039 a 471.

## H-047 · 2026-09-24 · El average-linkage acota el tamaño de los clústeres
Tamaño máximo de clúster según el método (T12):

| método | corte | tamaño máximo |
|---|---|---|
| average-linkage, solo visual | 0.85 | 90 |
| + cannot-link suave (mismo proveedor) | 0.85 | 39 |
| + cannot-link suave (mismo proveedor) | 0.90 | 23 |
| fusión 0.6·visual + 0.4·título + cannot-link | 0.85 | 19 |

- La última configuración da clústeres de producto coherentes: «Proyector astronauta», «Cepillo secador one step» (`componentes_top10.md`).
- **Coste bajo:** es exacto calcularlo dentro de cada componente del grafo ≥ τ, y la mayor de esas componentes tiene 2,039 nodos (130 en la fusión).

## H-048 · 2026-09-24 · Variantes e imágenes plantilla del mismo proveedor inflan el conteo
- **Lo visual no separa** las variantes de un mismo proveedor de los duplicados entre proveedores: AUC 0.638 (T7).
- **Imágenes plantilla:** hay proveedores que usan la misma imagen para productos distintos, con coseno visual = 1.000 (`proxies_casos_limite.md`).
- **Inflación:** sin cannot-link, cada proveedor aporta de media entre 1.43 y 1.79 listados por clúster (T12). Contar listados infla la competencia en esa proporción.

## H-049 · 2026-09-24 · Quitar códigos del título no aporta; el Jaccard de tokens sí
- **Códigos:** el embedding solo-título con códigos quitados y sin quitar da el mismo resultado (AUC 0.929 vs 0.925, T7).
  - Quitarlos fusiona modelos distintos: «Naviforce Nf5062» y «Nf9258» quedan con coseno 1.000 (`proxies_casos_limite.md`).
- **Jaccard de tokens del título:** es la mejor señal textual, con AUC E2 0.962 (T7).
  - Con Jaccard ≥ 0.81 el FPR es 0 y el recall 0.508 (T8.E2.jac), así que sirve como evidencia de alta precisión.
## H-080 · 2026-09-24 · [Hashes] 97.5 % de las imágenes de galería hasheadas en 48 min; 1,544 ya no existen en S3
- `compute_image_hashes` sobre las 63,700 filas de `product_images` (62,971 URLs distintas): 62,120 OK, 1,565 `DOWNLOAD_ERROR`, 15 `DECODE_ERROR`, en 2,861 s (22.3 img/s; principales primero: 30,295 en 23.5 min). Cero respuestas 429/503 con 16 conexiones y tope de 25 req/s.
- Errores: 1,544 `http_403` (clave borrada en S3: CloudFront responde `AccessDenied` con cualquier codificación), 21 > 30 MB (19 GIF que son videos, 2 PNG), 10 HEIC, 2 MP4, 1 PDF, 1 HTML, 1 JPEG truncado.
- 19,172 de 25,958 productos (73.9 %) tienen al menos un hash OK. Evidencia: `docs/evidencia/2026-09-24-image-hashes.md` §2–§3.

## H-081 · 2026-09-24 · [Hashes] `product_images.url` guarda la clave S3 cruda; 13 URLs con `#` o `%` dan 403 sin codificar
- 29,234 URLs con espacios, 10,143 con paréntesis, 2,624 no ASCII, 17 con `%`, `#` o `?`. Espacios, paréntesis y `Ñ` funcionan con `requests`/aiohttp; las 10 claves con `#` (se toma como fragmento) y 3 con `%` (se toma como escape) dan 403 salvo que se codifique la clave completa (`quote(key, safe="/")`). `url_image_s3` en cambio ya viene codificada (`%20`).
- Corrección: la primera hipótesis ("los paréntesis dan 403") era falsa; la sonda había leído la lista de URLs como cp1252. Evidencia: §9.

## H-082 · 2026-09-24 · [Hashes] 1,074 pares de productos de proveedores distintos con pHash idéntico; 1,860 a distancia ≤ 4
- Sin filtros (solo excluyendo 2 placeholders): 1,860 pares entre proveedores (1,074 idénticos), 1,804 productos en al menos un par (974 con pHash idéntico), 618 proveedores. Mismo proveedor: 4,826 pares (3,735 idénticos) → re-publicaciones y variantes.
- Tras quitar fotos de fondo plano y genéricas (H-083): **939 pares (522 / 225 / 192 a distancia 0 / 2 / 4), 1,387 productos, 509 proveedores**, componentes de ≤ 11 productos. Son etiquetas positivas libres para calibrar el Decider. Evidencia: §5.

## H-083 · 2026-09-24 · [Hashes] Casi la mitad de los pHash idénticos entre proveedores son fotos genéricas
- Inspección visual (75 pares sin filtro): d=0 con foto informativa 14/15 misma foto; d=2 8/15 (5 son el banner "PRODUCTO PRIVADO — Life & Natura" de las cuentas 281764/205052); d=4 11/15 + 3 variantes de color; fotos de fondo plano 0/30 (negras `OIP.webp`, blancas, "PRIVADO", objeto delgado sobre blanco).
- Señal que las separa: aHash desbalanceado (`|unos − 32| ≥ 13`) — 6,510 imágenes (10.5 %). Concordancia de títulos a d=0: 80 % con foto informativa frente a 35 % con fondo plano (línea base aleatoria 1.3 %).
- Tras los filtros (fondo plano + genéricas), 60 pares: d=0 19/20, d=2 19/20, d=4 15/20 misma foto + 3/20 variante de color. Error residual: plantillas de marca y logos en familias de < 6 productos. Evidencia: §7.

## H-084 · 2026-09-24 · [Hashes] El pHash de `imagehash` siempre tiene 32 unos: las distancias son pares
- `phash` compara cada coeficiente DCT con la mediana de los 64, así que todos los hashes tienen 32 bits en 1 (62,115 de 62,120; los 5 restantes son imágenes uniformes, p. ej. `8000000000000000`). La distancia entre dos hashes es siempre par: los umbrales útiles son 0, 2, 4 y 6; "≤ 4" significa "≤ 2 intercambios de bits".

## H-085 · 2026-09-24 · [Hashes] La concordancia de títulos cae de 73–82 % (d ≤ 4) a 6 % (d = 10): el corte natural es 4
- Pares entre proveedores con foto informativa: d=0 80 %, d=2 73 %, d=4 82 %, d=6 54 %, d=8 22 %, d=10 6 % comparten al menos una palabra del título; la línea base con pares aleatorios es 1.3 %.
- Vecino más cercano de otro proveedor por producto: pico en 0 (5.1 %), cola en 2–4 (4.3 %) y la masa del fondo en 10–15 bits (71 %). La columna "mismo proveedor" no sirve como nula (menos candidatos). Evidencia: §5.2 y §6.

## H-086 · 2026-09-24 · [Hashes] Placeholders: el umbral "> 50 productos" solo atrapa 2 hashes
- Solo 2 pHash superan 50 productos (84 cada uno, proveedor 32448: foto de caja y de medidas de 85 lienzos). Otros 17 están entre 11 y 50 productos: fotos negras `OIP.webp` (29 y 26 productos, 2 proveedores), imagen uniforme `8000000000000000` (17 productos, 7 proveedores), banner "PRIVADO" (11, 2), fichas de un solo proveedor.
- Se añadió la regla de imagen genérica (familia ≥ 6 productos con títulos incoherentes): 469 imágenes de 321 productos. Evidencia: §4.

## H-087 · 2026-09-24 · [Hashes] Secuencias desincronizadas en `mse_dev` y `.gitignore` que ocultaba modelos nuevos
- `django_migrations_id_seq` estaba en 1 con 20 filas: `migrate` creó `image_hashes` pero falló al registrar la migración (`duplicate key … id=1`). Se reparó con `setval(…, max(id))`, se borró la tabla vacía y se re-aplicó `0004_image_hashes`.
- `product_images_id_seq` también está en 1 (máx. id 66,661): el loader fallará al insertar imágenes nuevas. **No se tocó**; lo debe arreglar quien importe o cargue datos (probablemente pase lo mismo en otras tablas importadas).
- El patrón `models/` de `.gitignore` ignoraba cualquier archivo nuevo en `saturation_engine/models/`; se ancló a `/models/` en esta rama.

## H-088 · 2026-09-24 · [Hashes] 6,409 productos (24.7 %) no tienen filas en `product_images`
- De ellos, 6,109 tienen galería en `raw_data` y `url_image_s3`, y ninguno tiene embedding visual. Son invisibles para el pipeline visual y para los hashes. Hay que rellenar `product_images` desde `raw_data.gallery` (loader/higiene) y luego correr `compute_image_hashes --only-missing`.

## H-089 · 2026-09-24 · [Hashes] 7.3 % de las imágenes son copias de fotos de MercadoLibre
- 4,662 URLs contienen el patrón `D_NQ_NP_…-MCO/MLA/MLU<id>_<mmaaaa>` (foto descargada de MercadoLibre). 75 IDs de foto de MercadoLibre se repiten entre productos de proveedores distintos (156 productos): señal barata de "misma foto de origen", complementaria al hash.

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

<!-- agente-ganadores: H-070 … H-079. Evidencia: docs/evidencia/2026-09-25-winners-v2.md (build final cv2.1, con juez) y docs/evidencia/2026-09-25-winners-v2-nj.md (cv2.1-nj, sin juez) -->

## H-070 · 2026-09-25 · La regla ingenua marca como ganador al 97 % de los clústeres; v2 retira un tercio, casi todos por parecidos sin resolver, y aun así quedan miles
- Build final `cv2.1`: 21,464 clústeres PRODUCT, de los cuales **20,815 (97.0 %) tienen 1–2 proveedores**.
- Con P(S ≤ 2), FDR bayesiana α = 0.10 y tope local, quedan **13,427 candidatos** (FDR esperada del conjunto 0.042) y se descartan **7,388 (35.5 %)**:
  - **7,275 (98.5 %) por pares sin resolver:** 7,008 con un clúster que aportaría ≥ 2 proveedores (fragmento de un producto saturado, H-018), 213 solo con grises sin juzgar y 54 con aceptados sin fusionar;
  - 72 por baja cobertura sin imagen, 38 por precio no plausible y 3 REJECTED por el juez.
- Estados: PENDING 14,619, VERIFIED 4,346, UNVERIFIED 2,496, REJECTED 3. De 244,523 pares grises que tocan a los ganadores ingenuos, el juez vio 122.
- **Por qué miles y no cientos.** 6,799 candidatos no tienen ningún parecido pendiente: 4,322 VERIFIED (con foto, todos sus pares rechazados por las bandas) y 2,477 UNVERIFIED (sin foto ni pares grises). Ningún `q` los mueve: con `q = 0.3` para todo gris quedarían 9,283 candidatos. Solo la cobertura externa los reduce: con el prior re-ajustado, π = 0.25 → 0 candidatos (H-078). La lista mide la saturación **dentro de la foto scrapeada**.
- Sin juez (`cv2.1-nj`): 13,290 candidatos, 7,534 descartados. A nivel de listados, 14,022 son candidatos en ambos builds.
- Evidencia: `docs/evidencia/2026-09-25-winners-v2.md` §0, §3, §5, §7, §10; `-nj.md`.

## H-071 · 2026-09-25 · Un λ constante de 0.05 intrusos por clúster es incompatible con los datos
- En los 24,152 grupos de `title_core` exacto, la media de `k − 1` es 0.045: ni sumando todos los proveedores extra se llega a 0.05 por clúster.
- Con `λ = 0.05`, la deconvolución del prior degenera (`r = 0.001`, `μ = 0.011`) y el posterior diría que la mayoría de los clústeres de 2 proveedores son 1 proveedor más un intruso.
- Con `λ = 0.10 · media(k − 1)` (D-072):
  - prior de `title_core`: `r = 0.060`, `μ = 0.046`;
  - prior del estrato visual de `cv2.1`: `r = 0.276`, `μ = 0.218`, `P(S ≥ 3) = 0.045`.
- Las frecuencias esperadas coinciden con las observadas (k = 1: 13,776 frente a 13,779 esperados; k = 2: 1,862 frente a 1,853; k = 3: 441 frente a 444).

## H-072 · 2026-09-25 · Sin imagen, el pipeline ve el 18 % de los duplicados reales
- De 3,897 pares entre proveedores definidos por imagen (visual ≥ 0.953, o pHash ≤ 4 con visual ≥ 0.783), un carril de título recupera el 71.1 %. Sin embargo, solo el **18.3 %** pasa la regla de banda sin visual (título ≥ 0.867 o Jaccard ≥ 0.81). Solo el 8.2 % llega a la aceptación solo-texto.
- Consecuencia: para los 5,177 ganadores ingenuos sin embedding visual (24.9 %), «no se encontraron duplicados» casi no informa. Con `ρ = 0.18` (D-073) quedan `UNVERIFIED` si no tienen pares grises, y su `p_low` (≈ 0.97 con k = 1) se apoya casi solo en el prior.
- El prior no se puede ajustar sobre este estrato: solo el 1.5 % de sus clústeres tiene ≥ 2 proveedores, y con `ρ = 0.18` el ajuste colapsa a `P(S = 1) ≈ 1`. Por eso se usa el prior del estrato visual.
- Con imagen, el `ρ` efectivo es 0.922 × 0.95 ≈ 0.88.

## H-073 · 2026-09-25 · Precios placeholder: falsos «únicos verificados» con margen 100 %
- 48 listados activos `PRODUCT` venden por menos de 1,000 COP; varios, a 1 COP con precio sugerido de 127,000 COP.
- Con esos precios, la regla PRICE_GAP (ratio < 0.25) del clusterizador rechaza todos sus parecidos, así que el listado parecía único, VERIFIED y con margen 1.0. Ocupaba el top de la primera corrida («ANILLO», 1 COP).
- Además, 97 listados tienen margen bruto > 0.90 y 1,115 (4.5 % de los 24,854 con ambos precios) > 0.70.
- Se excluyen (D-078): los listados de < 1,000 COP no son elegibles; los márgenes > 0.90 no cuentan; al desempatar, el margen se recorta en 0.70.
- En cambio, los parecidos que la regla de precio rechaza con visual alto sí son, en su mayoría, productos distintos: 14,875 pares PRICE_GAP serían grises o aceptados por sus señales, y una muestra de 14 con visual ≥ 0.85 da casi todo productos distintos de la misma categoría. Se tratan como resueltos.

## H-074 · 2026-09-25 · La FDR bayesiana pura de conjunto admite candidatos que probablemente son falsos
- En `cv2.1`, con α = 0.10 y sin tope local, el conjunto de 16,731 candidatos tiene FDR esperada 0.100, pero su `p_low` mínimo es **0.494**. Miles de clústeres casi seguros arrastran a otros que tienen la mitad de probabilidad de ser falsos ganadores.
- Con α = 0.20 el mínimo baja a 0.056.
- Con el tope `lfdr ≤ 2α` (D-076), los candidatos son 11,216 / 13,427 / 15,786 con α = 0.05 / 0.10 / 0.20; los `p_low` mínimos son 0.90 / 0.80 / 0.60 y las FDR del conjunto 0.021 / 0.042 / 0.079.

## H-075 · 2026-09-25 · No hay proxy de demanda en la foto actual
- `product_stock_log` tiene 0 filas.
- Tienen stock > 0 el 100 % de los 21,336 listados SIMPLE activos (`raw_data.warehouse_product`) y 4,564 de los 4,568 VARIABLE (`raw_data.variations`). Una sola foto del stock no distingue productos: el catálogo solo lista productos con existencias.
- El número de listados entre proveedores no es demanda y no se usa.
- El `winner_score` desempata solo por margen y disponibilidad (D-077). La velocidad de venta (R04 §4.3) requiere al menos dos scrapes.

## H-076 · 2026-09-25 · El juez de texto subestima los duplicados y casi no ha visto pares con foto
- Del benchmark del juez (§6, §8b): el juez dice «mismo» al 60–70 % de los pares de título idéntico entre proveedores y al 20–40 % de la banda visual ≥ 0.95. Dice «mismo» al 5–10 % de los negativos duros. Su tasa cruda de SAME subestima los duplicados.
- El 80 % de los pares que juzgó el clusterizador no tiene foto (H-066), mientras que el 87 % de la zona gris sí la tiene.
- Pares grises juzgados sobre `cv2.1` (`pair_decisions` + `pair_judgments`):
  - sin foto: 14 SAME de 176;
  - con foto y fused < 0.75: 0 de 33;
  - con foto y fused ≥ 0.75: 4 de 80.
  - ACCEPT sin fusionar: 23 de 45.
- Con Beta(2, 18) y los SAME divididos por la sensibilidad 0.5 (D-074), `q` = 0.153 / 0.038 / 0.100 por tramo, y 0.509 para los aceptados sin fusionar.
- Un `q` gris único da 12,680 candidatos frente a 13,427, con el riesgo repartido igual entre pares con y sin foto.
- Aún no hay etiquetas humanas (`pair_labels` vacío). Cada corrida guarda en `breakdown.params` la `q` y los conteos que usó, y el reporte los fija para describir exactamente lo persistido.

## H-077 · 2026-09-25 · Los «ganadores» del build demo son productos saturados
- En el build `demo` (grupos de `title_core` exacto de productos populares), los 8 clústeres con ≤ 2 proveedores obtienen `p_low` ≤ 0.26 y ninguno pasa a candidato.
- Ejemplo: «Proyector Astronauta con bluetooth» tiene 2 proveedores por título, pero 5 unidades **aceptadas** por las reglas y sin fusionar y 39 unidades grises (evidencia: `pair_decisions` del build más reciente): `p_low` = 0.001, `S₉₀` = 11. El estudio de similitud lo cuenta con 19 proveedores (C10) y `cv2.1` con 31 proveedores repartidos en 12 clústeres (H-068).
- Confirma H-105: el título exacto subestima la competencia.

## H-078 · 2026-09-25 · El número de candidatos depende sobre todo de `q` y de π, poco de `ρ` y `λ`
- Sensibilidad en `cv2.1` (α = 0.10, prior fijo; base 13,427):
  - `q_gray` × 0.5 → 15,640 candidatos; × 2 → 11,026; `q = 0.3` en todo gris → 9,283.
  - π = 0.9 / 0.5 / 0.25 → 13,229 / 12,086 / 11,400. Con el prior re-ajustado: π = 0.5 → 10,930; π = 0.25 → **0**.
  - `ρ` 0.80 / 0.98 → 13,394 / 13,793.
  - λ = 0 / tasa 0.25 / 0.05 constante → 13,049 / 13,860 / 13,793.
- El atajo del encargo (`ρ` según la fracción de grises sin resolver, sin unidades explícitas) daría **20,764**: casi todos los ganadores ingenuos. Con `k = 1`, perder 2 proveedores cuesta `(1 − ρ)²`, y el prior hace el resto.
- Si el catálogo de Dropi ronda los 160k productos (no verificado, R04 §4.2), π ≈ 0.16 y la foto actual no certifica ningún ganador. Es la razón de la sonda de búsqueda de D-009.

## H-079 · 2026-09-25 · Verificar todos los candidatos no cabe en el presupuesto del juez; la cola priorizada sí
- El juez del clusterizador (qwen3:8b, pj-v2, modo par) tarda 11.5 s por par (H-067). Su cola de prioridad «a» (149,453 pares) costaría ≈ 477 h.
- Contando solo los pares grises sin juzgar que podrían añadir un proveedor:
  - verificar los 100 / 1,000 primeros candidatos PENDING de `cv2.1` cuesta 92 / 1,099 juicios (≈ 18 min / 3.5 h), y los 6,628 cuestan 20,759 (≈ 66 h);
  - recuperar los ganadores ingenuos descartados por pares sin resolver cuesta 141,702.
- `scripts/winners_report.py --queue-out` escribe la cola en orden de valor (primero los candidatos por `rank`, dentro de cada uno el par más fuerte): `docs/evidencia/winners-v2/cola-juez-cv2.1.csv` (20,000 pares).
- Propuesta para el orquestador: que el juez consuma esta cola en lugar de la prioridad «a» completa.

## H-090 · 2026-09-25 · [Juez] Con esquema JSON en `format`, 0 respuestas inválidas
- 0 JSON inválidos en 359 juicios con modelo (160 gemma3:4b texto, 160 qwen3:8b texto, 39 qwen2.5vl:7b visión; el par 40 no llegó al modelo por una imagen no descargable). Ollama respeta el orden de propiedades del esquema (atributos → comparación → razonamiento → decisión) y hace cumplir `maxLength`/`maxItems` en la gramática, que acotan la salida (~350–380 tokens).
- El parseo tolerante (texto extra, claves ausentes → `UNSURE`) queda como red de seguridad; en este benchmark no hizo falta.
- Evidencia: `docs/evidencia/2026-09-24-judge-benchmark.md` §3.

## H-091 · 2026-09-25 · [Juez] gemma3:4b no sirve como juez de pares: liberal sin regla, lista de comprobación colapsada
- Decisión cruda: 64 % «mismo» en 0.80–0.85, 64 % en 0.85–0.90, 80 % en 0.90–0.95, 88 % en 0.95–1.0, y **65 % en los negativos duros** (mismo proveedor, título distinto; se espera «distinto»).
- La lista de comprobación colapsa: `mismo_modelo = "no"` en el 85 % de los veredictos aunque diga SAME. Con la regla de coherencia completa todo baja a DIFFERENT_MODEL (0–4 % «mismo» en 0.80–0.95): la regla no arregla el modelo, solo invierte el sesgo.
- Evidencia: reporte §4, §6, §7.

## H-092 · 2026-09-25 · [Juez] qwen3:8b con `pj-v1` es extremadamente conservador y nunca dice UNSURE
- 4 % / 0 % / 0 % «mismo» en las bandas 0.80–0.85 / 0.85–0.90 / 0.90–0.95 y 20 % en 0.95–1.0. Acierta el 95 % de los negativos duros, pero solo el 60 % de los pares con título idéntico entre proveedores.
- Ni gemma3 ni qwen3 usaron `UNSURE` (0/320): la regla 2 del prompt («título genérico… responde UNSURE o DIFFERENT_MODEL») y la falta de números de modelo en Dropi empujan todo lo dudoso a DIFFERENT_MODEL.
- Consecuencia: un «no» del juez de texto no prueba que no haya competidor. Es el error caro para ganadores (H-018): fabrica ganadores por fragmentación.
- Evidencia: reporte §4, §6.

## H-093 · 2026-09-25 · [Juez] En la banda visual ≥ 0.95 el juez de texto no ve la evidencia que creó el candidato
- En 0.95–1.0, los jueces de texto dicen «mismo» solo en el 20–24 % de los pares. Los títulos difieren («Tetera plegable» vs «Tetera calentador plegable hervidor», «Bombillos» vs «Bombillo Led Recargable»), y el prompt de texto no sabe que las fotos son casi idénticas.
- Es el grupo con más desacuerdo entre configuraciones: 77.8 % de pares con las tres de acuerdo, frente a 100 % en las bandas bajas.
- Evidencia: reporte §4, §5, §9.

## H-094 · 2026-09-25 · [Juez] Acuerdo entre modelos: κ = 0.53 final, 0.12 crudo
- gemma3:4b vs qwen3:8b (texto, 160 pares): κ = 0.53 con la regla, 0.12 sin ella; 88.8 % de acuerdo final, sobre todo porque ambos dicen «distinto» casi siempre.
- research 02 §3 pide κ ≥ 0.7 frente a humanos para usar un LLM como juez: ninguna configuración de texto lo alcanza entre modelos, así que sus veredictos no deben entrar como etiquetas sin consenso o revisión.
- Evidencia: reporte §5.

## H-095 · 2026-09-25 · [Juez] «Mismo proveedor + título casi idéntico» es una etiqueta débil: mezcla variantes y modelos distintos
- El grupo incluye variantes reales (pantalón S/XL, Astaxanthin x2/x3) y modelos distintos (Reloj Curren 8482 vs 8490, teclado AOAS 808 vs M700). Acuerdo con «mismo»: 5 % gemma3 final, 75 % crudo, 15 % qwen3.
- El principio 3 del plan v2 («mismo proveedor y título casi idéntico = variante») necesita una salvedad: si difiere un token alfanumérico de modelo, no es variante.
- Evidencia: `docs/evidencia/judge-benchmark/pairs.csv` (grupo `mismo_prov_casi_identico`), reporte §6.

## H-096 · 2026-09-25 · [Juez] Costo medido por 1.000 pares (cómputo Ollama, RTX 4060)
- gemma3:4b texto: 9.13 s/par de cómputo (p90 11.29): 2.54 GPU·h y 0.141 kWh por 1.000 pares.
- qwen3:8b texto: 13.35 s/par (p90 18.35): 3.71 GPU·h y 0.220 kWh.
- qwen2.5vl:7b visión: ver H-097.
- Tiempo de pared real con otros agentes usando Ollama: 10.3 s y 16.8 s (+13 % y +26 %).
- Evidencia: reporte §3; `runs.json` (potencia media 55.6 W y 59.2 W).

## H-097 · 2026-09-25 · [Juez] Visión qwen2.5vl:7b (40 pares, 10 por banda)
- 40 pares (10 por banda visual; 39 válidos, 1 con imagen no descargable), por instrucción del orquestador.
- Costo: 16.72 s de cómputo por par (p90 17.66), con 3,539 tokens de entrada (dos imágenes ≤ 512 px) y 403 de salida: 4.64 GPU·h y 0.268 kWh por 1.000 pares.
- «Mismo»: 0 % en 0.80–0.95 y 11.1 % en ≥ 0.95 (crudo: 20–30 % y 22.2 %).
- La lista de comprobación colapsa aún más que en gemma3: `mismo_modelo` «no» en el 97.4 % y `mismo_tipo` «no» en el 41 %. La regla de coherencia cambió 9 de 39 veredictos.
- κ ≈ 0 frente a los jueces de texto: casi todo sale «distinto».
- Violó la regla del combo: dijo SAME a «Hidrolavadora inalámbrica 48 V» frente a «Combo compresor + hidrolavadora».
- Con `pj-v1`, el modo visión no aportó discriminación. La muestra es chica y no cubre los grupos de etiquetas libres.
- Evidencia: reporte §3–§7.

## H-098 · 2026-09-25 · [Juez] Compartir Ollama entre agentes: mismo `num_ctx`, sin recargas, pero en cola
- El extractor de conceptos usa `num_ctx = 6144`. El juez usa el mismo (`JUDGE_NUM_CTX`), y hubo 1 recarga en 360 llamadas.
- Las peticiones se serializan: en la corrida de qwen3:8b, el tiempo de pared llegó a 29 s/par, con 11.7 s de cómputo, mientras `extract_concepts` corría en paralelo.
- `compute_s` (prompt_eval + eval de Ollama) es la métrica robusta a la contención.
- Evidencia: reporte §3 (columnas pared/cómputo/recargas).

## H-099 · 2026-09-25 · [Juez] Descargas de imágenes: 74/75 disponibles; los fallos no se cachean
- En la muestra de visión, 1 de 75 imágenes principales no se pudo descargar. El juez devuelve `UNSURE` con `error = imagen_no_disponible`, sin llamar al modelo y sin guardar en la caché.
- Evidencia: reporte §3 (`img_fail`).

## H-050 · 2026-09-25 · [Concepto v2] El extractor con JSON Schema separa por función y no falla el JSON
- Cerca de 560 respuestas de qwen3:8b y gemma3:4b (430 con log y el resto en experimentos): **0 JSON inválidos, 0 reintentos y 0 fallos finales**, con el esquema en `format` y `think:false`. El v1 había guardado 0 fichas de 3000 (H-013, H-020).
- qwen3:8b con el prompt `concept-v2.4`, sobre 60 productos reales (56 grupos de título):
  - dominio correcto en 52/60 (87 %) en modo estricto y 56/60 (93 %) en modo aceptable, contra el oro del agente (que el dueño no ha validado);
  - térmicos para cólicos → salud: 3/3; peluches para mascotas → mascotas: 2/2; bolsos de peluche → bolsos: 4/4; relajantes → salud: 4/5; envío prioritario → `no_producto`: 2/2; `COMBO W26 + AIRPODS` → `es_combo`.
- Evidencia: `docs/evidencia/2026-09-24-concept-v2.md` §4.2 y §6.1; `docs/evidencia/concept-v2/runs/`.

## H-051 · 2026-09-24 · Agrupar por título idéntico ahorra poco: 25.958 productos → 24.924 grupos
- Con `dedup_key` (NFKC, minúsculas, sin tildes ni puntuación) quedan 24.924 grupos: 24.109 de un solo producto y 815 de varios, que suman 1.849 productos. Los más grandes: "lencería fina sensual y erótica" ×21, "envío prioritario" ×16 (ya unido con "envio"), "rompecabeza didáctico…" ×9, "vitamix" ×9.
- Una clave agresiva (sin colores, tallas ni números) da 23.838 grupos, apenas 4 % menos, y mezcla títulos genéricos ("navidad" ×42, "perro" ×12).
- El título de Dropi viene **truncado a 40 caracteres**: 4.029 títulos (15,5 %) miden exactamente 40 y ninguno más. 8.002 productos (30,8 %) no traen descripción y 6.778 (26 %) mencionan "garantía", casi siempre como texto de relleno.
- Implicación: el costo real son ~24,9 k llamadas al LLM (H-058).
- Evidencia: `docs/evidencia/concept-v2/runs/plan_full_db.log`.

## H-052 · 2026-09-24 · Lo que cuesta es la generación: claves cortas y sin `null` duplican el rendimiento
- Mismos 25 productos con gemma3:4b y la GPU sin otros clientes:
  - v2.0 (claves largas y `null` explícitos): 129,5 tokens generados por producto; 1.252 productos/h (2,87 s).
  - v2.1 (claves cortas, opcionales omitidas y ejemplos en JSON compacto): 57,2 tokens; **2.414 productos/h** (1,49 s), ×1,93.
- Con v2.4 y la GPU dedicada: qwen3:8b 65,8 tokens → 1.645 productos/h (genera a 33 tokens/s); gemma3:4b 55,6 tokens → 3.216 productos/h.
- El prompt ocupa ~3.500 tokens (sistema y 10 ejemplos). Con el prefijo en caché se evalúa en ~0,13 s.
- Evidencia: `docs/evidencia/concept-v2/runs/promptexp_*.csv` y `bench25_*_v24_*.log`.

## H-053 · 2026-09-25 · Mandar 5 productos por prompt no acelera con la GPU dedicada y empeora la consistencia
- v2.4 con la GPU dedicada: qwen3 pasa de 1.645 a 1.688 productos/h (+2,6 %) y gemma3 de 3.216 a 3.184 (−1 %).
- Solo rindió con contención (gemma3 v2.2: 1,17 frente a 1,44 s de GPU por producto). Cuando otro cliente intercala peticiones se pierde la caché del prefijo, y el lote reparte la reevaluación del prompt entre 5 productos.
- Calidad (gemma3 v2.1): el concepto de los lotes coincidió con el del modo individual solo en 11 de 25 casos, y se cuelan personajes en el concepto ("mochila de peluche stitch", "muñeco baby yoda").
- Evidencia: `docs/evidencia/2026-09-24-concept-v2.md` §4.3.

## H-054 · 2026-09-24 · Ollama puede bloquear un cambio de modelo hasta que vence el `keep_alive` del modelo cargado
- 23:27:26: el log de Ollama registra "model predicted to exceed available memory, evicting". qwen3:8b necesitaba 5,7 GiB con `num_ctx` 6144 y había 4,1 GiB libres con gemma3:4b cargado.
- En los 30 minutos siguientes otro cliente (`judge_benchmark`, con gemma3) obtuvo ~60 respuestas por la vía rápida mientras la petición de qwen3 de esta rama esperaba. El precalentamiento de `extract_concepts` agotó 3 × 180 s y detuve la corrida a mano.
- Cuando gemma3 quedó ocioso (23:57:20), la carga siguió bloqueada: cada uso renueva el `keep_alive` (30 min) y el desalojo espera a que venza. Se destrabó a las 23:59:09 con `POST /api/generate {"model":"gemma3:4b","keep_alive":0}`, y qwen3 cargó en ~5 s.
- Implicaciones para la corrida masiva:
  - un solo modelo en la GPU;
  - el mismo `num_ctx` (6144) en todos los clientes (el juez ya lo alineó);
  - descargar los demás modelos antes de empezar (`--unload-others`);
  - un precalentamiento de 1 intento que aborte con un mensaje claro.
- Además, con contención el reloj se multiplica ×4 a ×8 (tabla §4.2 de la evidencia).
- Evidencia: `%LOCALAPPDATA%/Ollama/server.log` (fuera del repo); `docs/evidencia/2026-09-24-concept-v2.md` §4.4.

## H-055 · 2026-09-25 · qwen3 une las variantes de peluche en un solo concepto; gemma3 no. Queda el caso forma frente a usuario
- De 9 peluches de juguete, comparten "peluche de juguete" (con el animal en `variante.personaje`): qwen3 v2.2 **7/9**, qwen3 v2.4 5/9, gemma3 v2.2 3/9 y gemma3 v2.4 **2/9**. gemma3 escribe "peluche de oso", "peluche de gorila" o "peluche de conejo reversible". Confirma lo que research 03 vio con 5 títulos.
- El error que queda en qwen3: "Peluche de perro con hueso 1m" y "Peluche de perra con vestido 1.40m" (peluches gigantes para personas, 110–140 mil COP) → **mascotas**. La forma se confunde con el usuario. Una frase en el prompt citando "peluche de perro" (v2.3) no lo arregló e hizo que qwen3 copiara "peluche de <animal>" en otros conceptos (7/9 → 4/9); en v2.4 se reemplazó por un ejemplo fijo ("Peluche Gigante Gato 1 m" → juguete).
- Los nombres de concepto son sensibles al prompt. El mismo par Baby Yoda pasó de "peluche de juguete" (v2.2) a "peluche de muñeco baby yoda" (v2.3 y v2.4).
- gemma3 marcó como `no_producto` dos productos reales: "DI Peluche Elefante Relajante", cuya descripción es solo garantía, y "Esposas Metalicas Peluche…".
- Acuerdo qwen3/gemma3 en v2.4: dominio 76,7 % (κ 0,746); concepto con coseno ≥ 0,85: 55 %; ambos a la vez: 45 %.
- Evidencia: `docs/evidencia/2026-09-24-concept-v2.md` §6 y §7; `docs/evidencia/concept-v2/review_sample.csv`.

## H-056 · 2026-09-25 · Canonizar con coseno ≥ 0,90 fusiona poco; los sinónimos reales quedan entre 0,85 y 0,90
- Con 50 cadenas (dominio + concepto) de la muestra salen 47 conceptos: solo 3 fusiones ("mochila de peluche infantil" → "mochila de peluche", "peluche de perro" → "peluche de perra", "peluche relajante para ansiedad" → "peluche para aliviar ansiedad"). Es idempotente: la segunda corrida da 0 nuevos y 0 reenlazados.
- Sin fusionar entre 0,85 y 0,90 quedan sinónimos: "proyector de galaxias" y "proyector de estrellas" (0,884), "peluche relajante" y "peluche relajante para ansiedad" (0,872), "proyector de luz estelar" y "proyector de estrellas" (0,871).
- Por debajo de 0,85 aparecen pares que no deben unirse: "bolso de peluche" y "mochila de peluche" (0,840), "almohadilla térmica" y "bolsa térmica para cólicos" (0,797).
- Recomendación: recalibrar a ~0,87 con la corrida completa.
- Evidencia: `docs/evidencia/concept-v2/runs/canonicalize*.log`; `docs/evidencia/2026-09-24-concept-v2.md` §8.

## H-057 · 2026-09-25 · bge-m3 distingue mayúsculas: hay que normalizar el título antes de propagar
- "ENVIO PRIORITARIO" frente a "envio prioritario": 0,871. "CEPILLO SECADOR ONE STEP" frente a "Cepillo secador one step": 0,907. Ambos quedan bajo el umbral de 0,92 aunque son el mismo texto. Con títulos en NFKC y minúsculas, los productos asignados pasaron de 7 a **18 de 66**, todos correctos al revisarlos a mano (15 con el mismo texto en otra grafía y 3 casi idénticos).
- Un 2/3 (0,667) no pasaba `--min-agreement 0.67`; ahora el acuerdo se redondea a 2 decimales.
- El veto funciona: "Peluche stitch" tenía como vecino más cercano "Bolso Peluche Stitch" (0,875) y quedó sin asignar.
- Leave-one-out sobre 58 semillas diversas: cobertura 1/58. No sirve para estimar la precisión a escala; hay que repetirlo tras la corrida masiva.
- Evidencia: `docs/evidencia/concept-v2/runs/propagate*.log`.

## H-058 · 2026-09-25 · Costo de los 26k: ~15 h de GPU dedicada con qwen3:8b, ~7,8 h con gemma3:4b
- 24.924 grupos (24.868 pendientes tras la muestra). Tasa medida con v2.4, uno por llamada y la GPU dedicada: qwen3:8b 1.645–1.674 grupos/h (≈ 15,1 h); gemma3:4b 3.216–3.276 grupos/h (≈ 7,8 h). Los lotes no cambian estas cifras (H-053).
- Con contención (otro agente usando Ollama) el reloj se multiplica ×4 a ×8.
- Evidencia: `docs/evidencia/2026-09-24-concept-v2.md` §5.

## H-059 · 2026-09-25 · La muestra de validación también fue de ajuste
- El prompt se ajustó (v2.2 → v2.4) mirando esos 60 productos, y dos ejemplos fijos son casi iguales a productos de la muestra ("ENVIO PRIORITARIO", "COMBO W26…"). Las cifras de §6 son optimistas.
- Falta una muestra de control revisada por el dueño (~300–385 productos, research 03) antes de dar por buenos los porcentajes.
## H-120 · 2026-09-25 · [Revisión] `enrich_candidate_pairs` escribía señales en pares ajenos si corría junto a un `--rebuild` (Alto, corregido)
- `update_pair_column` actualizaba por `id`, pero `write_candidate_pairs` hace `TRUNCATE … RESTART IDENTITY`, así que un rebuild confirmado a mitad del cálculo reasigna los ids 1..N a otros pares.
- Prueba: con el código viejo se escriben 3 filas, 2 en pares equivocados. Ahora el `UPDATE` exige también `pid_a`/`pid_b` (D-120).
- Evidencia: [revisión §H-120](../evidencia/2026-09-25-code-review-1.md) · commit `3ef1d50`.

## H-121 · 2026-09-25 · [Revisión] Juez en modo lista: con `n = 0..k-1` cada veredicto va a la candidata siguiente (Medio, corregido)
- El esquema fija la cantidad y el orden de las entradas, no el valor de `n`, y el código indexaba por `n`. Ahora se usa `n` solo si es 1..k único; con 0..k-1 se desplaza y, si no, se usa la posición.
- Evidencia: 3 pruebas en `tests/test_pair_judge.py` · commit `97831f8`.

## H-122 · 2026-09-25 · [Revisión] Con `DEMO_OPEN_API=1` un formulario de otro sitio podía crear etiquetas (Medio, corregido)
- Sin sesión DRF no aplica CSRF, y el POST aceptaba urlencoded/multipart. Ahora `parser_classes = [JSONParser]`: formulario → 415 (D-122).
- Evidencia: `PairLabelPostTests.test_form_encoded_post_is_rejected` · commit `a8aa877`.

## H-123 · 2026-09-25 · [Revisión] `PairLabel.origin` (0011) existía pero nunca se escribía (Medio, corregido)
- La cola quedaba solo como prefijo de `notes` y los docs decían «hasta que exista la columna». La API ahora llena `origin`, `stats` la lee y la migración 0014 rellena las etiquetas anteriores (D-123).
- Evidencia: `test_origin_is_stored_in_its_column`, `test_migration_0014_backfills_origin_from_notes_prefix` · commit `a8aa877`.

## H-124 · 2026-09-25 · [Revisión] Con la salida redirigida (cp1252) comandos y scripts morían con `UnicodeEncodeError` (Alto, corregido)
- Casos:
  - `compute_image_hashes` imprime `⚠` cuando el CDN limita;
  - `image_duplicates_report` saca el reporte Markdown por stdout;
  - `judge_benchmark` imprime `≥ × →` antes de escribir `pairs.csv`;
  - `retrieval_report` falla en modo stdout.
- En Windows toda tarea en segundo plano usa cp1252. Ahora `manage.py` y los dos scripts escriben en UTF-8 (D-124).
- Evidencia: `tests/test_console_encoding.py` · commit `6d4624a`.

## H-125 · 2026-09-25 · [Revisión] Un precio `NaN` hacía caer `normalize_products`; un peso `NaN` se guardaría (Bajo, corregido)
- `Decimal('NaN') <= 100` lanza `InvalidOperation`. Los valores no finitos ahora cuentan como desconocidos. `mse_dev`: 0 filas afectadas.
- Evidencia: commit `4b003ef`.

## H-126 · 2026-09-25 · [Revisión] La cola `winners` ofrecía pares intra-clúster con listados no vendibles (Medio, corregido)
- Los docs prometen excluirlos en todas las colas. Hoy afecta a 0 pares: todos los listados de `mse_dev` están activos.
- Evidencia: `test_winners_intra_pairs_skip_inactive_members` · commit `a8aa877`.

## H-127 · 2026-09-25 · [Revisión] `outside_candidates` mostraba listados inactivos o `SHIPPING_FEE` como duplicados no encontrados (Medio, corregido)
- Contradice D-013 (solo cuentan los listados activos de tipo PRODUCT) y puede inducir el rechazo de un ganador.
- Evidencia: `test_outside_candidates_ignore_inactive_and_non_product_listings` · commit `a8aa877`.

## H-128 · 2026-09-25 · [Revisión] `?skip=` con ids fuera de `bigint` devolvía 500 (Bajo, corregido)
- Evidencia: `test_skip_with_out_of_range_ids_is_ignored_not_a_500` · commit `a8aa877`.

## H-129 · 2026-09-25 · [Revisión] `build_candidate_pairs` se negaba después de calcular; índice -1 envuelto (Bajo, corregido)
- La negativa a escribir sobre una tabla con filas ahora llega antes del cálculo.
- `row_cosines` y `group_reduce_pairs` convertían el índice -1 en el último ítem, lo que afectaba la sonda de `retrieval_report`. Ahora dan `NaN`.
- Evidencia: commit `a3e260e`.

## H-130 · 2026-09-25 · [Revisión] La BD de pruebas se compartía entre worktrees y su nombre dependía del orden de colección (Medio, corregido)
- Era `test_mse_hashes` o `test_mse_dev` según qué test de BD se recogiera primero. Dos `pytest` concurrentes se borraban la BD entre sí.
- Ahora es `test_mse_<hash del checkout>`, sobrescribible con `MSE_TEST_DB_NAME` (D-121).
- Evidencia: `tests/test_test_database.py` · commit `a5d0b66`.

## H-131 · 2026-09-25 · [Revisión] `similarity_study.py --refresh` reutilizaba la caché kNN de otra instantánea (Alto, corregido)
- La caché se nombraba solo por el tag, y sus índices de fila apuntaban a otros productos. Ahora el nombre lleva una huella de los datos.
- Evidencia: `tests/test_similarity_study_cache.py` · commit `db21d07`.

## H-132 · 2026-09-25 · [Revisión] Los vectores de prueba de retrieval dependían de `hash()` aleatorio por proceso (Bajo, corregido)
- Evidencia: commit `c8e6475`.

## H-133 · 2026-09-25 · [Revisión] Revisión de pares: tecla mantenida o Espacio/Enter tras un clic etiquetaban pares no vistos (Medio, corregido)
- Evidencia: commit `4955d22` (sintaxis verificada con esbuild; la UI no se ejecutó).

## H-134 · 2026-09-25 · [Revisión] El POST de etiquetas daba 403 con una sesión de Django (Alto, corregido)
- Faltaba `X-CSRFToken`, y el proxy de Vite deja `Origin: http://localhost:5174`, que Django no aceptaba como origen de confianza.
- Ahora `api.js` envía el token y `CSRF_TRUSTED_ORIGINS` incluye 5173 y 5174 (D-122).
- Evidencia: `CsrfSessionTests` · commit `c972c53`.

## H-135 · 2026-09-25 · [Revisión] Publicación no atómica de builds (Medio, recomendación)
- El `TRUNCATE` del rebuild bloquea las lecturas de `candidate_pairs` en la API durante el `COPY`.
- `latest_build()` puede elegir un build de clústeres a medio escribir.
- Propuesta: tabla de staging + `RENAME`, y un registro de builds con estado (D-125).
- **Corregido** para los builds de clústeres (`fix/hardening-1`, `26385f7`): `build_registry` + `publish_build`; la API
  nunca elige un build `building`/`failed` (D-170, [evidencia](../evidencia/2026-09-25-hardening-1.md) §1). Sigue abierto el bloqueo de lecturas de
  `candidate_pairs` durante su `--rebuild`.

## H-136 · 2026-09-25 · [Revisión] `pair_labels` sin `CHECK (pid_a < pid_b)` (Medio, recomendación)
- El orden depende de `save()`, que `bulk_create`/`update()` se saltan, y las colas comparan con `LEAST`/`GREATEST`. Conviene añadir la restricción cuando las ramas que escriben etiquetas lo confirmen.

## H-137 · 2026-09-25 · [Revisión] Modo demo expuesto a la LAN (Medio, recomendación)
- Factores: `DEMO_OPEN_API`, `ALLOWED_HOSTS='*'`, `DEBUG` por defecto y `runserver 0.0.0.0` en los docs.
- Deja abiertas la lectura y las escrituras de la API v2 y de la v1 (`winner-pipeline/start|pause`, `cluster-audit/decide`).

## H-138 · 2026-09-25 · [Revisión] Robustez de la UI v2 (Medio, recomendación)
- Problemas:
  - atajos activos sobre una cola oculta tras un error;
  - «No quedan pares» falso por `SKIP_CAP = 300`;
  - respuestas viejas que pisan a las nuevas (sin `AbortController`);
  - `null` en `verification_log` deja la pantalla en blanco;
  - deriva UI ↔ docs (orden `price`, `min_p`, selector de build, tope de `skip`).
- Evidencia: [revisión §H-138](../evidencia/2026-09-25-code-review-1.md).

## H-139 · 2026-09-25 · [Revisión] Scripts de evidencia y observaciones menores (Medio/Bajo, recomendación)
- `judge_benchmark` reanuda por `(pair_id, config)` e ignora la versión de prompt y los pids.
- `similarity_study` tiene sesgo de selección de reglas, un IC que supone independencia y un histograma que descarta cos > 1.
- `import_droptools_dataset.sh` no es transaccional ni hace `setval`.
- Rendimiento: la cola `gray` (seq scan de 414 MB) tarda 150–340 ms y no falta ningún índice (ver EXPLAIN en la evidencia).
- Hay notas menores de consistencia. Detalle en [revisión §H-139](../evidencia/2026-09-25-code-review-1.md).
- **Corregido en parte** (`fix/hardening-1`, `af3181e`): un re-juicio del juez actualiza `created_at` (antes conservaba el viejo).

<!-- agente-docs: H-140 … H-149. Evidencia: docs/evidencia/2026-09-25-docs-v2.md -->

## H-140 · 2026-09-25 · [Docs] `.env.example` y `docker-compose.yml` siguen describiendo el v1
- `.env.example` trae `POSTGRES_PORT=5432`, `POSTGRES_DB=mse_db`, `POSTGRES_PASSWORD=change_me` (el contenedor usa `mse_secret`), `IMAGE_CDN_BASE=https://cdn.example.com/` y `CLASSIFIER_OLLAMA_MODEL`/`CLUSTERIZER_OLLAMA_MODEL=llama3.2`. No lista `MSE_DB_PORT`, `DEMO_OPEN_API`, `DJANGO_DEBUG`, `JUDGE_*`, `CSRF_TRUSTED_ORIGINS` ni `MSE_TEST_DB_NAME`; el `.env` local sí tiene las tres primeras (solo se leyeron los nombres de las variables, no los valores).
- El comentario de cabecera de `docker-compose.yml` sigue diciendo `ollama pull llama3.2`; el v2 necesita `qwen3:8b` y `bge-m3`.
- Implicación: quien copie la plantilla sin más se conecta a 5432 (el conflicto de H-016) con la contraseña equivocada. Mitigación en docs: tabla de variables en `docs/runbook-v2.md` §2.1. Cambiar la plantilla es código de configuración, fuera del alcance de esta rama (D-133).

## H-141 · 2026-09-25 · [Docs] Numeración de migraciones: `0006` no existe y la migración de la revisión cambió de nombre
- `0006` quedó reservada por el agente de concepto para una fusión (D-059) y ninguna fusión la usó: la cadena salta de 0005 a 0007.
- La migración de datos de la revisión se escribió como `0014_review_backfill_label_origin` y se renumeró a `0016_…` al fusionar (commit `0bf2f47`), porque `0014` ya era `0014_merge_0007_0013`. D-123, H-123, la cronología de las 01:29 y la evidencia de la revisión (§«Resultado», H-123, H-139, «Cómo reproducir») siguen diciendo 0014. Se corrigió `docs/ui-v2.md`; la bitácora y la evidencia no se reescriben (son históricas).
- En `mse_dev` están aplicadas las 16 migraciones 0001…0017 (consulta a `django_migrations`, 02:37; por orden de `id`, `0015_pair_decisions` quedó registrada antes que `0014_merge_0007_0013`). Evidencia: [docs-v2 §1](../evidencia/2026-09-25-docs-v2.md).

## H-142 · 2026-09-25 · [Docs] No hay evidencia de un arranque del v2 desde un clon limpio
- Todas las fases corrieron sobre `mse_dev`, creada con `pg_dump -s` + filas de `django_migrations` copiadas (D-006). Nadie ejecutó `createdb` + `migrate` 0001…0017 sobre una BD vacía + importación + pipeline completo.
- El camino de `docs/runbook-v2.md` §2 se reconstruye a partir de D-006, D-007, el script de importación y los comandos de cada fase, y se marca como no probado. El script de importación no es transaccional ni reajusta secuencias (H-139, H-087).
- Recomendación: una prueba de humo desde un clon limpio (BD vacía, muestra pequeña) antes de proponer `desarrollo` para `main` (D-134).

## H-143 · 2026-09-25 · [Docs] La secuencia de refresco de datos omite el vectorizer, y el vectorizer no se ejecutó en el v2
- Los 19,407 embeddings visuales de `mse_dev` se importaron de DropTools (H-004); `unified_product_winner --stage vectorizer` no se ejecutó esta noche y su tiempo no está medido.
- La secuencia de refresco del plan (loader → higiene → hashes → títulos → pares → clústeres → ganadores → concepto) no lo incluye: los productos nuevos quedarían sin embedding visual, en el camino solo-texto, con recall de duplicados ≈ 0.4–0.6 (H-102), y saldrían `UNVERIFIED`.
- Mitigación en docs: paso 1b en `docs/runbook-v2.md` §3 (D-134).

## H-144 · 2026-09-25 · [Docs] Todavía no hay ninguna etiqueta humana: `pair_labels` está vacía
- `SELECT source, labeled_by, count(*) FROM pair_labels GROUP BY 1,2` → 0 filas (`mse_dev`, 02:37).
- Implicación: no existe gold set. Los umbrales vienen de etiquetas gratuitas (D-014), el acuerdo del juez con humanos no se ha medido (solo entre modelos, H-094) y no hay B-cubed. La pantalla «Revisión de pares» está lista (D-113…D-115); es el siguiente paso del dueño. Evidencia: [docs-v2 §2](../evidencia/2026-09-25-docs-v2.md).

## H-145 · 2026-09-25 · [Docs] Los rangos de IDs asignados después de D-012 no estaban registrados
- D-012 reparte hasta H-099 / D-089. Después se usaron H-100…H-109 y D-100…D-109 (recuperación), H-110…H-119 y D-110…D-119 (UI) y H-120…H-139 y D-120…D-125 (revisión) sin anotarlos en ningún sitio.
- La cabecera de `hallazgos.md` contradice a D-012: llama «agente-clasificador» al rango H-050…H-059 (D-012: concepto) y declara «H-080… libres» (D-012: hashes y juez).
- Corrección: tabla de rangos en `docs/bitacora/README.md`, que pasa a ser la fuente de verdad (D-132).

## H-146 · 2026-09-25 · [Docs] IDs y filas duplicados en la bitácora
- `H-003` aparece dos veces en `hallazgos.md`: la primera con la medición (683 de 3000 productos con membresía) y la segunda como un esbozo «pendiente de medir» que quedó obsoleto. Vale la primera.
- En `cronologia.md` la fila «2026-09-25 02:20 · orquestador · Fusionada `feat/retrieval-v2`…» está dos veces, idéntica: `merge=union` conserva las líneas añadidas por ambos lados aunque sean iguales.
- No se renumera ni se borra nada (la bitácora es histórica); `docs/bitacora/README.md` §3 pide revisar duplicados tras cada fusión.

## H-147 · 2026-09-25 · [Docs] `hygiene.md` recomendaba embeber `title_core + description_clean`, al revés de lo adoptado
- §1.4 y §6.1 de `docs/hygiene.md` (escritos antes del estudio de similitud) piden embeber `title_core + description_clean`. El estudio mostró que quitar códigos no mejora el AUC y fusiona modelos distintos (H-049), y el v2 embebe `title_clean` sin descripción (D-014, D-042, D-100).
- Se añadió una nota en `hygiene.md` en ambos lugares; el texto original se conserva.

## H-148 · 2026-09-25 · [Docs] Cobertura de concepto al documentar: 78 de 25,958 productos (0.3 %)
- `product_concepts` a las 02:37: 56 `LLM`, 4 `PROPAGATED_TITLE`, 18 `PROPAGATED_KNN` = 78 filas; `concepts` = 47. Es la muestra de validación de la fase 1 (evidencia de concepto §8–§9): la pasada priorizada sobre candidatos a ganador de D-016 todavía no había escrito filas.
- Implicación: el nivel FAMILY de los builds `cv2.1-nj` y `cv2.1` se forma casi solo por similitud de título (D-016), y el filtro por dominio de la UI apenas tiene datos. Evidencia: [docs-v2 §2](../evidencia/2026-09-25-docs-v2.md).
- Actualización 03:23: 1,780 filas (993 `LLM`, 775 `PROPAGATED_TITLE`, 12 `PROPAGATED_KNN`; 6.9 % del catálogo) con la corrida priorizada de D-016 que el orquestador inició a las 02:49. Los builds `cv2.1-nj` y `cv2.1` (02:40) no la usan: hace falta un build nuevo (evidencia docs-v2 §4).

## H-149 · 2026-09-25 · [Docs] El build que muestra la UI depende del orden de escritura, no de cuál tiene juez
- D-111 elige el build de clústeres con el `created_at` más reciente que no sea `demo`. En `mse_dev` (03:23): `cv2.1-nj` escrito 07:40:02–07:40:04 UTC y `cv2.1` 07:40:46–07:40:48 UTC (02:40 hora local), así que hoy la UI muestra `cv2.1`, el build con juez que consume la fase 4 (D-068).
- Si alguien reconstruye `cv2.1-nj` (por ejemplo, para comparar) después de `cv2.1`, la UI pasa a mostrar el build sin juez sin ningún aviso, y `score_winners_v2` también tendría que re-ejecutarse sobre él (el `--rebuild` borra `winners_v2` en cascada, D-079).
- Mitigación en docs: aviso en `docs/architecture-v2.md` §5 y `docs/runbook-v2.md` §2.4. Encaja con la propuesta D-125 (registro de builds con estado): convendría además marcar qué build es el «publicado». Evidencia: [docs-v2 §4](../evidencia/2026-09-25-docs-v2.md).
- **Corregido** (`fix/hardening-1`, `26385f7`): la API muestra el build **publicado** (`publish_build`); reconstruir otro
  build ya no cambia la UI, y la cabecera dice qué build se ve y si está publicado (D-170, [evidencia](../evidencia/2026-09-25-hardening-1.md) §1).
<!-- agente-ui-evidencia: H-150 … H-154 (UI/API v2 sobre el build real cv2.1). Evidencia: docs/evidencia/2026-09-25-ui-v2-datos-reales.md -->

## H-150 · 2026-09-25 · [UI real] La cola `winners` de la revisión de pares tarda 16–20 s en `cv2.1` (Alto, abierto)
- `GET /api/v2/review/pairs/?strategy=winners&limit=5` tarda 17–20 s (con `limit=1`, 18.3 s). `gray` tarda 0.69 s y `random` 0.22 s. En la UI, la primera pareja tarda 32 s en aparecer: StrictMode lanza dos peticiones sin `AbortController` (H-138) y la segunda tarda 31.9 s.
- Causa probable: `_winner_members` toma las 21,464 filas `WinnerV2` (una por clúster PRODUCT) en 4.4 s y el SQL filtra `candidate_pairs` con `ANY` sobre 25,904 pids. Son todos los listados vendibles.
- Evidencia: [UI real §4](../evidencia/2026-09-25-ui-v2-datos-reales.md) · `docs/evidencia/ui-v2/api-real/00-tiempos.txt`.
- **Corregido** (2026-09-25 04:18, agente-uifix, rama `fix/ui-v2-defects`, D-150): solo candidatos, recorrido por rank con índices parciales (migración 0019), `jit = off`, juzgados por `skip` y `AbortController` en la UI. La cola pasa de 17–20 s a 0.11–0.14 s por curl; en la UI, 156 ms. [UI v2 fixes §2](../evidencia/2026-09-25-ui-v2-fixes.md).

## H-151 · 2026-09-25 · [UI real] La UI llama «ganador» a todo clúster PRODUCT (Medio, abierto)
- En `cv2.1` hay una fila `WinnerV2` por cada clúster PRODUCT, incluidos 8,037 no candidatos. 649 son Media/Alta, con 3–9 proveedores.
- Dónde se ve:
  - el Resumen dice «Ganadores v2 21.464» y no muestra los 13,427 candidatos;
  - la lista incluye por defecto clústeres de 9 proveedores con la insignia «pendiente»;
  - Familias muestra «3 ganadores» en verde cuando `candidates_inside = 0`;
  - la revisión pone la insignia verde «ganador» a clústeres sin rank.
- Evidencia: capturas `real-1`, `real-7`, `real-8` · [UI real §4](../evidencia/2026-09-25-ui-v2-datos-reales.md).
- **Corregido** (2026-09-25 04:16, agente-uifix, D-151): un ganador es un candidato. El Resumen muestra «Ganadores v2 (candidatos) 13.427» y la lista filtra por defecto `candidate=1`; «candidato #rank» solo aparece en candidatos, Familias muestra «N candidatos» y los clústeres de 3 o más proveedores muestran solo su nivel. [UI v2 fixes §3](../evidencia/2026-09-25-ui-v2-fixes.md).

## H-152 · 2026-09-25 · [UI real] La cola `winners` no prioriza candidatos y la encabezan imágenes de marcador de posición (Medio, abierto)
- En los 5 primeros pares, los 4 vecinos externos salen de clústeres no candidatos (#124604, #133156, #134069) y el par interno tiene rank 9,248: el orden es `strength DESC` global.
- 3 de los 5 pares enfrentan la misma imagen `PRIVADO.png` (visual 1.00, pHash 0) de listados privados, por ejemplo «Diversi Store RN» ↔ «Nb clic y compra.».
- Evidencia: `docs/evidencia/ui-v2/api-real/08-review-winners.json`.
- **Corregido** (2026-09-25 04:00, agente-uifix, D-152): orden por rank del candidato, luego `judge_priority` y `fused`; solo bandas pendientes; fuera los pares con foto principal genérica (pHash exacto de ≥ 6 productos incoherentes, < 3 KB o `PRIVADO.png`) y los juzgados con confianza ≥ 0.8, salvo `include_judged=1`. De 455 pares con foto genérica, 0 llegan a la cola. [UI v2 fixes §4](../evidencia/2026-09-25-ui-v2-fixes.md).

## H-153 · 2026-09-25 · [UI real] Los 245 primeros del rank empatan en `winner_score = 0.998999` (Medio, abierto)
- Los ranks 1–245 tienen el mismo puntaje y el mismo P(S≤2). El rank dentro del empate sigue el `cluster_id` ascendente, así que el «#1» es arbitrario y la UI muestra unas 10 páginas de tarjetas idénticas (★ 1.00, 100 %).
- Lo produce la fórmula de `docs/winners-v2.md` §5: el tope de margen en 0.70 satura.
- El rank 1 (#123882) no tiene ninguna fila en `candidate_pairs`.
- Evidencia: `docs/evidencia/ui-v2/api-real/02-winners-verified-rank.json`, captura `real-2`.
- **Corregido** (2026-09-25 04:10, agente-uifix, D-153): `winner_score` `wv2.2` = `p_low` + bonificaciones acotadas (margen, foto, listados, sin pares, stock) y pasos de 1e-9 para los empates exactos. `cv2.1` re-puntuado: 13,427 puntajes distintos y ranks 1–50 distintos; `is_candidate` no cambia. El antiguo #1 (#123882, sin pares) baja al 1,269. [UI v2 fixes §5](../evidencia/2026-09-25-ui-v2-fixes.md).

## H-154 · 2026-09-25 · [UI real] Detalles de UI con datos reales (Bajo, abierto)
- El panel dice «Proveedores … sin verificar» en ganadores VERIFIED, porque lee `ClusterV2.n_suppliers_verified`, que es `null` en 21,463 de los 21,464 clústeres.
- La búsqueda depende del orden de las palabras: `proyector astronauta` y `astronauta proyector` devuelven 5 resultados cada una, distintos entre sí, y `astronauta` devuelve 39.
- Los números no tienen un formato uniforme («21464» junto a «21.464», «0.31 %», «1 listados»).
- «Evidencia entre miembros» queda vacía en los clústeres de un solo listado.
- Evidencia: captura `real-6` · [UI real §4](../evidencia/2026-09-25-ui-v2-datos-reales.md).
- **Corregido** (2026-09-25 04:16, agente-uifix, D-154): el detalle muestra «verificado»; la búsqueda exige todas las palabras en cualquier orden (14 = 14); los números usan es-CO y los plurales concuerdan; «Evidencia entre miembros» se oculta en clústeres de un listado. [UI v2 fixes §6](../evidencia/2026-09-25-ui-v2-fixes.md).

<!-- agente-cluster: H-060 … H-069 (fase 3, rama feat/cluster-v2). Evidencia: docs/evidencia/2026-09-25-cluster-v2.md -->

## H-060 · 2026-09-25 · Bandas: 1.6 % ACCEPT, 22.8 % GRAY, 75.6 % REJECT; la zona gris es 14 veces lo aceptado
- De 701,545 pares entre proveedores (`rv2.1`), `BANDS_V1` acepta 11,360, deja en gris 159,711 (138,787 con visual y 20,924 sin visual) y rechaza 530,474: `LOW_SIGNAL` 228,485, `NO_VISUAL_LOW_TITLE` 190,609 y `PRICE_GAP` 111,380.
- El veto de precio ×4 casi no cuesta aceptaciones: solo 378 de los 111,380 `PRICE_GAP` habrían sido ACCEPT por sus señales.
- Evidencia: `docs/evidencia/cluster-v2/tablas.md` §1.

## H-061 · 2026-09-25 · El 29 % de los pares aceptados tiene `fused` < 0.85: sin piso de peso nunca se unirían
- 3,332 de 11,360 aceptados; 1,492 de 2,791 `VISUAL_HIGH` y 521 de 855 `PHASH` (misma foto, títulos distintos: H-102). Con peso = `fused`, dos singletons unidos por una aceptación no alcanzan el corte 0.85 → D-062 (piso 0.88/0.90/0.95).
- Evidencia: consulta sobre `pair_decisions` de `cv2.1-nj` (evidencia §1).

## H-062 · 2026-09-25 · Con las mismas aristas ACCEPT, las componentes conexas darían un grupo de 215 listings; el average-linkage no pasa de 13
- La mayor componente del grafo ACCEPT mezcla cepillos alisadores, secadores «one step», encrespadores de pestañas y planchas; el average-linkage la reparte en 91 clústeres PRODUCT. Las siguientes componentes tienen 100 y 91 listings.
- Evidencia: `tablas.md` §9.

## H-063 · 2026-09-25 · Sin juez, el 88 % de los clústeres PRODUCT son UNIQUE
- `cv2.1-nj`: 21,470 clústeres PRODUCT para 25,904 listings; 18,354 singletons; 2,581 con ≥ 2 proveedores (6,329 listings); 646 con ≥ 3; máximo 9 proveedores y 13 listings. UNIQUE 18,889 · LOW 1,935 · MEDIUM 618 · HIGH 28 · SATURATED 0.
- La zona gris vale 0 en la media: los productos con fotos y títulos distintos entre proveedores quedan partidos (compárese con la fusión sin bandas del estudio de similitud: 1,751 clústeres multi-proveedor con hasta 19 proveedores). Un «UNIQUE» de este build **no** es un ganador: casi todos tienen pares grises pendientes (fase 4).
- Evidencia: `tablas.md` §3, `summary-cv2.1-nj.json`.

## H-064 · 2026-09-25 · El paso de variantes evita 1,421 singletons UNIQUE falsos
- 200 listings se unieron a un clúster que ya tenía a su proveedor y 1,221 se agruparon con otras variantes de su proveedor (535 clústeres de un solo proveedor). Ejemplo: el proveedor 12108 publica «reloj g-force cronografo funciona» 12 veces y el 44131 una: un clúster LOW de 13 listings en vez de 1 LOW + 11 UNIQUE.
- Pureza (clústeres ≥ 2 miembros sin proveedor repetido) 0.787; 1.25 listings por proveedor.
- Evidencia: `tablas.md` §3–§4, `summary-cv2.1-nj.json` (`partition`).

## H-065 · 2026-09-25 · El juez listwise truncaba el JSON de qwen3:8b: 30 de 56 veredictos fallidos
- `judge_listwise` reserva `200 + 130·k` tokens; qwen3:8b escribe ~180 por candidata, así que con 5–8 candidatas el JSON se corta y **todos** los veredictos del lote fallan (no se cachean). En los primeros 6 min de la corrida con pj-v1: 30 fallos de 56 pares. Se pasó `num_predict = 300 + 230·k`; en la repetición 0 fallos en 134 pares. La corrida se detuvo después por D-017 (pj-v2, modo par).
- Evidencia: `docs/evidencia/cluster-v2/run-cv2.1-abortada.txt`, `run-cv2.1-pj-v1-detenida.txt`.

## H-066 · 2026-09-25 · Con `fused` descendente, la cola del juez empieza por los pares sin foto
- Sin visual, `fused` = coseno de título; los pares grises sin visual con título ≥ 0.918 superan a cualquier par gris con visual (máximo 0.918). De los 240 pares con veredicto de `cv2.1`, **192 (80 %) no tienen foto** en alguno de los dos lados; los 48 restantes entraron como candidatas del mismo objetivo. El juez de texto casi no vio pares con foto dudosa, que son el 87 % de la zona gris (138,787 de 159,711).
- Evidencia: `tablas.md` §1 (cola gris) y §2; consulta sobre `pair_decisions` (`no_visual`).

## H-067 · 2026-09-25 · El juez pj-v2 en 45 min: 235 pares, 16 aceptados, 17 listings cambian de tier
- `qwen3:8b` texto, `pj-v2`, modo par con señales de `candidate_pairs` (coseno visual, pHash), solo clase `a` por `fused` (D-015, D-017). GPU compartida con el benchmark `pj-v2` del agente-juez. 235 pares en vivo en 2,709 s: **11.5 s/par** (p50 11.5, p90 12.7), 0 fallos de infraestructura o JSON.
- Relaciones: SAME 12, VARIANT 3, DIFFERENT_MODEL 117, DIFFERENT 82, UNSURE 21. Con D-015 (+ caché de `pj-v2`): 16 ACCEPT, 78 REJECT con veto (DIFFERENT_MODEL ≥ 0.8 con conflicto concreto), 146 siguen GRAY.
- Efecto en `cv2.1` frente a `cv2.1-nj`: 17 de 25,904 listings cambian de tier; 8 clústeres con ≤ 2 proveedores pasan a tener un listing en un clúster con ≥ 3; UNIQUE 18,889 → 18,881; MEDIUM 618 → 621. Un REJECT del juez no cambia clústeres (GRAY y REJECT valen 0 en la media): solo veta y deja constancia.
- A 11.5 s/par, juzgar la clase `a` entera (149,453 pares) costaría ≈ 477 h de GPU (≈ 20 días): el juez local no puede cerrar la zona gris; solo verificar candidatos concretos.
- Evidencia: `summary-cv2.1-juez-en-vivo.json`, `run-cv2.1-juez-en-vivo.txt`, `tablas.md` §2, §5, §6.

## H-068 · 2026-09-25 · Casos H-005: sin encadenamiento ni fusiones erróneas, pero fragmentados en sub-modelos y UNIQUE falsos
- Baby Yoda: los dos listings de título idéntico (proveedores 75 y 269883) quedan juntos (LOW); «star wars the child baby yoda peluche» (5935, $39,700 frente a $76,000) queda aparte.
- Proyector astronauta: 32 listings de 31 proveedores en 12 clústeres PRODUCT: núcleo de 9 proveedores (HIGH) y sub-modelos (galaxia 5, bluetooth 4, parlante 3, estrellas 3, bluetooth + control 3), tres LOW y un UNIQUE («peluche astronauta proyector»). La familia bge a 0.80 los reparte en 6 familias.
- Cepillo secador one step: 18 listings / 18 proveedores → núcleo de 6 (HIGH), «voluminizador» 5 (MEDIUM), «3 en 1» 2 (LOW) y 6 UNIQUE (2 son combos con plancha; «lemman», «2336», «control volumen» y «alisador 3 en 1» probablemente no).
- Cámara espía A9: núcleo de 4 (MEDIUM), versión magnética wifi (LOW) y 2 UNIQUE («mini camara espia a9», «camara a9 mini vision nocturna») con pares grises pendientes.
- Audífonos F9: «audifonos f9» 4 proveedores (MEDIUM), variante con power bank 5 (MEDIUM), 1 LOW y 4 UNIQUE; ver H-069.
- Precisión: en las muestras aparecen fusiones dudosas por `title_core` igual con tallas distintas («juego de llaves» x8 / 145 piezas, $41k–$230k, ya descrito en H-119) y por visual alto con modelos distintos (zapatos «verona»/«amparo»/«velez», soportes de TV de rangos distintos).
- Evidencia: `tablas.md` §4 y §7.

## H-069 · 2026-09-25 · MiniLM falla en títulos cortos: «audifonos f9» frente a «audifonos bluetooth f9» = 0.69 (bge-m3 0.93)
- Sin foto, la regla inicial rechazaba todo par con MiniLM < 0.867; ese par (Jaccard 0.67, bge-m3 0.93) salía REJECT y el listing quedaba como UNIQUE «sin dudas». Un REJECT oculta un competidor posible a la fase de ganadores (H-018).
- 11,032 pares sin visual tenían Jaccard ≥ 0.5 o bge-m3 ≥ 0.80 con MiniLM < 0.867: ahora son GRAY (`GRAY_NO_VISUAL` 9,892 → 20,924; D-069). No cambia ningún clúster, sí la cola del juez y las cotas de la fase 4.
- Evidencia: consulta sobre `pair_decisions`/`candidate_pairs` (evidencia §1, §7).

## H-160 · 2026-09-25 · [Scorer] Las etiquetas libres dan 1,492 positivas y 3,409 negativas; solo 31 positivas no tienen foto
- Positivas: 743 pHash ≤ 2 sin fotos genéricas, 840 `title_core` idéntico con visual ≥ 0.70, 40 del juez (qwen3:8b ≥ 0.7). Negativas: 1,834 del mismo proveedor con categorías disjuntas (de 4,339, tope 200 por proveedor), 1,492 claras (de 11,178, tope = nº de positivas), 83 del juez (pj-v2 DIFFERENT_MODEL ≥ 0.8 con conflicto). `pair_labels` está vacía: 0 humanas. 2 conflictos (título idéntico que el juez llama «otro modelo») descartados.
- Los 1,013 pares entre proveedores con `title_core` idéntico pero sin visual no son etiquetables (con el título enmascarado no les queda señal). El régimen sin foto (37 % de los pares entre proveedores) tiene 31 positivas reales (22 del juez, 9 de pHash).
- Evidencia: [../evidencia/2026-09-25-pair-scorer-v2.md](../evidencia/2026-09-25-pair-scorer-v2.md) §1; [../evidencia/pair-scorer/tablas-ps1.md](../evidencia/pair-scorer/tablas-ps1.md) §1.

## H-161 · 2026-09-25 · [Scorer] El NaN delata a la positiva: sin enmascarar o con enmascarado ingenuo la AUC es 0.999 y generaliza peor
- Mismo CV agrupado: sin enmascarar ROC-AUC 0.9987 ± 0.0014; enmascarando solo las positivas 0.9975 ± 0.0016 (el NaN del título solo aparece en positivas); enmascarado balanceado por patrón (ps1) **0.9630 ± 0.0101**. Sobre las 123 etiquetas del juez, fuera de fold: 0.791 / 0.781 frente a **0.855** con ps1: los atajos inflan la AUC y empeoran la generalización a pares de la zona gris.
- Equilibrar cada grupo por separado no basta: las positivas casi nunca quedan sin enmascarar (solo las del juez, 2.2 %), así que «nada enmascarado» seguía significando «negativa»; y `n_lanes` contado con los carriles `title_core_exact` y `phash` estaba en los dos grupos (en una corrida exploratoria fue la segunda feature). Ahora: patrón conjunto sacado de las positivas de cada estrato y `n_lanes` = carriles kNN.
- Evidencia: [../evidencia/2026-09-25-pair-scorer-v2.md](../evidencia/2026-09-25-pair-scorer-v2.md) §2–§3; [../evidencia/pair-scorer/tablas-ps1.md](../evidencia/pair-scorer/tablas-ps1.md) §3.

## H-162 · 2026-09-25 · [Scorer] Los negativos del mismo proveedor traen atajos: su rango viene de otra lista y repiten la caja
- `candidate_pairs.rank_visual` de un par del mismo proveedor es su posición en la lista del propio proveedor (k = 10: presente en 0.368, media 3.94, máximo 10); entre proveedores la lista es de k = 50 (media 16.09). Recalculado «como si fuera entre proveedores» queda presente en 0.416, media 4.09, máximo 50. Con los rangos crudos la AUC sube a 0.9675 (atajo).
- «Volumen igual» aparece en el 8.8 % de los negativos del mismo proveedor frente al 1.3 % de las positivas por título: sin restricción, el modelo aprende «misma caja → producto distinto». Se añadió monotonía +1 en peso y volumen (el mismo artículo pesa y mide lo mismo).
- Evidencia: [../evidencia/pair-scorer/tablas-ps1.md](../evidencia/pair-scorer/tablas-ps1.md) §1 («Sesgos de cada fuente»), §3.

## H-163 · 2026-09-25 · [Scorer] Un proveedor era la mitad de los negativos duros y 132 negativos compartían la foto
- De los 4,339 pares del mismo proveedor con categorías disjuntas (tras excluir misma foto), 2,507 son del proveedor 192984. Tope 200 por proveedor → 1,834 pares de 222 proveedores.
- 132 de los 4,471 pares con categorías disjuntas tenían la misma foto (pHash ≤ 4 o visual ≥ 0.97): fotos plantilla o re-publicaciones (research 01 §6). Con ellos, en una corrida exploratoria, el tramo superior de la isotónica tenía ~10 % de negativos y ningún par llegaba a p ≥ 0.90; sin ellos el tramo [0.9, 1] calibra 0.976 predicho frente a 0.972 observado.
- Evidencia: [../evidencia/pair-scorer/tablas-ps1.md](../evidencia/pair-scorer/tablas-ps1.md) §1 (embudo) y §4.1.

## H-164 · 2026-09-25 · [Scorer] `has_visual` sería un sustituto de la etiqueta: 98 % de las positivas tienen foto frente a 68 % de los negativos del mismo proveedor
- Las fuentes positivas necesitan foto (pHash, `title_core` + visual). Pesos balanceados dentro de cada estrato con/sin foto + 896 copias sin foto de filas que conservan el título (el título de pares con la misma foto enseña el régimen de texto, idea E2). AUC sin foto 0.956 ± 0.054 (5 folds, pocas positivas).
- Llevando cada estrato a su propia mezcla de etiquetas (con foto 0.3465, sin foto 0.0453), la ECE es 0.023 y 0.026: el cociente de verosimilitud vale en ambos estratos y el prior se cambia por estrato.
- Evidencia: [../evidencia/2026-09-25-pair-scorer-v2.md](../evidencia/2026-09-25-pair-scorer-v2.md) §2 y §4; [../evidencia/pair-scorer/tablas-ps1.md](../evidencia/pair-scorer/tablas-ps1.md) §4.1.

## H-165 · 2026-09-25 · [Scorer] `same_dominio` es un atajo por la cobertura no aleatoria del concepto
- El concepto está en ambos lados en el 56.5 % de las positivas por título y el 27.5 % de las de pHash, frente al 3.3 % de los negativos del mismo proveedor y el 4.3 % de los pares entre proveedores: el concepto se extrajo primero para los miembros de clústeres con ≥ 2 proveedores (D-016). Con la feature la AUC sube de 0.9630 a 0.9706 por selección. Queda fuera de ps1 hasta que el concepto cubra el catálogo.
- Evidencia: [../evidencia/pair-scorer/tablas-ps1.md](../evidencia/pair-scorer/tablas-ps1.md) §1 y §3.

## H-166 · 2026-09-25 · [Scorer] El prior de «mismo producto» entre los pares candidatos no es identificable con etiquetas libres
- EM de Saerens: 1.09 % con foto y 0 sin foto (colapsa: los negativos etiquetados son más difíciles que los de la población). MPE en la cola alta: 3.07 % / 1.68 %. Ancla de reglas (ACCEPT de `BANDS_V1` / pares): 2.05 % (9,101 de 443,547) / 0.88 % (2,259 de 257,998), elegida.
- La zona gris que queda con el rechazo por FNR va de 28,373 rechazos (π × 2) a 109,185 (π del EM): factor ~3. Hacen falta etiquetas humanas aleatorias para fijarlo.
- Evidencia: [../evidencia/2026-09-25-pair-scorer-v2.md](../evidencia/2026-09-25-pair-scorer-v2.md) §4 y §6; [../evidencia/pair-scorer/tablas-ps1.md](../evidencia/pair-scorer/tablas-ps1.md) §4.2 y §9.

## H-167 · 2026-09-25 · [Scorer] La zona gris de cv2.1 baja de 159,617 a 74,604 pares con un rechazo que conserva el recall
- Sobre los 159,617 GRAY de `cv2.1`: 133 pasan a ACCEPT (p ≥ 0.90; FPR en negativos duros 0.05 % fuera de fold), 84,880 a REJECT con p < 0.00378 (umbral con ≤ 2 % de las positivas debajo) y 74,604 siguen GRAY (−53 %); los rechazados suman Σ p = 217.8 duplicados esperados.
- El umbral nominal p < 0.05 dejaría 14,237 GRAY (−91 %) pero rechaza el 25.5 % de las positivas etiquetadas, 7 de los 12 pares SAME del juez en `cv2.1` y Σ p = 1,317 duplicados esperados: contradice «recall primero» (plan v2).
- Juzgar lo que queda cuesta ≈ 239 h de GPU (74,604 × 11.53 s) frente a ≈ 46 h con el umbral nominal.
- Evidencia: [../evidencia/2026-09-25-pair-scorer-v2.md](../evidencia/2026-09-25-pair-scorer-v2.md) §5–§6; [../evidencia/pair-scorer/tablas-ps1.md](../evidencia/pair-scorer/tablas-ps1.md) §5 y §9.

## H-168 · 2026-09-25 · [Scorer] ps1 desconfía de un tercio de los ACCEPT por reglas, sobre todo VISUAL_TITLE y TEXT_ONLY
- De 11,360 ACCEPT de `BANDS_V1`, 4,002 tienen p < 0.05 (554 con p < 0.00378): VISUAL_TITLE 2,664 de 4,585, TEXT_ONLY 715 de 1,246, TITLE_EXACT 535 de 1,855; VISUAL_HIGH solo 8 de 2,791. Ningún REJECT por reglas llega a ACCEPT.
- En la muestra hay aciertos de ps1 («morral 2533» ↔ «morral 219»; «picador» ↔ «rallador de verduras») y dudas («cafetera expreso 6 tazas» ↔ «cafetera italiana 6 tazas»). ps1 aprende el valor del título solo de pares con la misma foto (enmascarado E2), por eso pesa menos «foto parecida + título igual» que las reglas. Sin etiquetas humanas no se sabe quién acierta.
- Evidencia: [../evidencia/2026-09-25-pair-scorer-v2.md](../evidencia/2026-09-25-pair-scorer-v2.md) §6 y §10; [../evidencia/pair-scorer/tablas-ps1.md](../evidencia/pair-scorer/tablas-ps1.md) §8 y §10.

## H-169 · 2026-09-25 · [Scorer] Candidatos a ganador: 5,175 proveedores extra esperados en 13,974 clústeres con pendientes
- De 20,815 clústeres PRODUCT de `cv2.1` con ≤ 2 proveedores, 13,974 tienen pares GRAY que añadirían un proveedor. Σ p = 5,356 (ingenuo) y 5,175 contando cada proveedor nuevo una vez (Σ 1 − Π(1 − p)). 1,456 clústeres tienen E ≥ 1 y 934 llegan a n + E ≥ 3; 7,575 tienen P(ningún proveedor extra) ≥ 0.9; 151 ganarían un proveedor por un ACCEPT de ps1.
- Control con el juez: el modelo entrenado sin etiquetas del juez separa SAME/VARIANT de DIFFERENT_MODEL con ROC-AUC 0.865 (n = 170; p media 0.306 SAME, 0.598 VARIANT, 0.098 DIFFERENT_MODEL).
- Evidencia: [../evidencia/2026-09-25-pair-scorer-v2.md](../evidencia/2026-09-25-pair-scorer-v2.md) §7 y §9; [../evidencia/pair-scorer/tablas-ps1.md](../evidencia/pair-scorer/tablas-ps1.md) §7 y §11.

## H-170 · 2026-09-25 · [cv2.2] El scorer ps1 reduce la zona gris de 159,617 a 74,602 pares; los 133 ACCEPT comparten p = 0.922
- En `cv2.2`, el scorer decide los pares que siguen GRAY tras reglas y juez: 84,882 pasan a REJECT (p < 0.00378,
  Σ p = 217.8 duplicados esperados) y 133 a ACCEPT (p ≥ 0.90). Siguen GRAY 74,602 (−53.3 %). Es lo que predijo
  H-167; la diferencia de 2 pares viene de que ese reporte redondeaba el umbral a 0.0038.
- Los 133 ACCEPT tienen **el mismo p = 0.922011**. La isotónica es escalonada (4,798 valores distintos en 701,545
  pares) y el umbral 0.90 coincide con su último bloque. Ninguno es un par sin foto. Un umbral por encima de 0.922
  no deja ningún ACCEPT, y bajarlo a ≤ 0.745 suma de golpe los 462 pares grises del bloque siguiente
  (p = 0.7446). En toda la población, el bloque de 0.922 tiene 1,607 pares (consulta sobre `pair_scores` y
  `pair_decisions`).
- La zona gris restante suma Σ p = 3,505. La clase `a` con foto concentra 54,235 pares y Σ p = 2,899.
- Evidencia: [../evidencia/2026-09-25-cluster-v2-cv22.md](../evidencia/2026-09-25-cluster-v2-cv22.md) §1;
  [../evidencia/cluster-v2/tablas-scorer-cv2.2.md](../evidencia/cluster-v2/tablas-scorer-cv2.2.md) §1.

## H-171 · 2026-09-25 · [cv2.2] El average-linkage solo fusiona 39 de los 133 ACCEPT del scorer; 62 clústeres ≤ 2 ganan proveedores y 3 de ≥ 3 los pierden
- En 94 de los 133 pares, un lado ya está en un clúster de varios miembros sin aristas hacia el otro, y la media
  queda por debajo de 0.85. Llegan a la fase 4 como «aceptado sin fusionar».
- 62 de los 20,815 clústeres con ≤ 2 proveedores de `cv2.1` ganan proveedores: 59 por una arista SCORER interna y
  3 porque cambió el orden de fusión. Por proveedores: 1 → 2 en 51, 1 → 3 en 5, 1 → ≥ 4 en 1 y 2 → 3 en 5.
  Cambian de tier 76 de 25,904 listings. Tamaño máximo 13 y pureza de 0.787 a 0.789.
- Una arista nueva reordena las fusiones: 3 clústeres de ≥ 3 proveedores bajan, por ejemplo «hervidor de agua
  plegable» de 5 a 2.
- Con `--no-scorer`, el mismo código reproduce `cv2.1` a nivel PRODUCT: la caché del juez no cambió. El nivel
  FAMILY (2,750 → 3,610) no es comparable, porque `product_concepts` creció durante la corrida: 66 → 3,775
  productos con concepto.
- Evidencia: [../evidencia/2026-09-25-cluster-v2-cv22.md](../evidencia/2026-09-25-cluster-v2-cv22.md) §0 y §2.

## H-172 · 2026-09-25 · [cv2.2] Muestra de 10 ACCEPT del scorer: 8 plausibles, 1 dudoso y 1 error «combo frente a componente»
- Lectura del agente con títulos y señales, más las fotos de 3 pares:
  - error: «combo tensiómetro + oxímetro» ↔ «oxímetro digital»;
  - dudoso: dos camisetas de Colombia de versión distinta;
  - plausibles: cinta led, irrigador, picador sokany, cámara bombillo, set de arte, kit parrillero, muñequera y
    clones de AirPods Pro.
- El FPR de 0.05 % en negativos duros de ps1 no cubre el patrón combo/componente, que no está entre sus negativas
  (H-168). No es una medida de precisión: hace falta revisión humana de los 133.
- Evidencia: [../evidencia/2026-09-25-cluster-v2-cv22.md](../evidencia/2026-09-25-cluster-v2-cv22.md) §4.

## H-173 · 2026-09-25 · [cv2.2] Candidatos a ganador de 13,427 a 16,961: +1,721 por el clustering con scorer y +1,813 por q = p_same
- Puntuación en seco 2×2 con el mismo código (`winner_score` wv2.2 y `q` por tramo fijada):

  | build | `q` por tramo | `q` = p_same |
  |---|---|---|
  | `cv2.1` | 13,427 | 16,842 |
  | `cv2.2` | 15,148 | 16,961 |

- FDR del conjunto: 0.042 en `cv2.1` y 0.026 en `cv2.2`.
- Estados, todos los clústeres: VERIFIED 4,346 → 5,826, PENDING 14,619 → 12,886, UNVERIFIED 2,496 → 2,721.
  UNVERIFIED sube porque hay clústeres sin foto cuyos grises quedaron resueltos.
- Estados, candidatos: PENDING 6,628 → 8,483, VERIFIED 4,322 → 5,777, UNVERIFIED 2,477 → 2,701.
- A nivel de listado: 14,038 en ambos builds, 4,094 solo en `cv2.2` y 126 solo en `cv2.1`.
- Evidencia: [../evidencia/2026-09-25-cluster-v2-cv22.md](../evidencia/2026-09-25-cluster-v2-cv22.md) §3;
  [../evidencia/2026-09-25-winners-v2-cv22.md](../evidencia/2026-09-25-winners-v2-cv22.md) §10.

## H-174 · 2026-09-25 · [cv2.2] q = p_same es mucho menor que la q por tramo; la lista depende de la calibración de ps1
- La mediana de p en los 74,602 pares grises que quedan es 0.017, frente a una `q` por tramo de 0.038–0.153. La
  suma Σ q·tamaño sobre los candidatos baja de 1,856 (`cv2.1`) a 1,139 (`cv2.2`).
- Candidatos de `cv2.2` según la escala de p: × 0.5 → 17,698; × 2 → 15,997; × 5 → 14,271; × 10 → 12,944. Si ps1
  subestima ×5–10 los duplicados de la zona gris, la lista vuelve al tamaño de `cv2.1`. El prior de ps1 está
  anclado en las reglas y no es identificable sin etiquetas humanas aleatorias (H-166).
- La cola del juez se encarece: verificar los 1,000 primeros candidatos PENDING cuesta 1,369 juicios, frente a
  1,099 en `cv2.1` (H-079), porque entran 3,545 clústeres PENDING que antes no eran candidatos.
- Evidencia: [../evidencia/2026-09-25-cluster-v2-cv22.md](../evidencia/2026-09-25-cluster-v2-cv22.md) §3;
  [../evidencia/cluster-v2/tablas-scorer-cv2.2.md](../evidencia/cluster-v2/tablas-scorer-cv2.2.md) §5.

## H-175 · 2026-09-25 · [cv2.2] 1,455 candidatos VERIFIED no tienen ningún juicio: los verifican solo los rechazos del scorer
- Un par `SCORER_REJECT` queda resuelto (D-148). En 1,455 candidatos VERIFIED de `cv2.2` todos los pares grises
  los resolvió el scorer. La UI no distingue ese caso de «el juez los miró».
- Sobre los 16,961 candidatos, 55,926 pares `SCORER_REJECT` que podrían añadir un proveedor tocan 7,211
  candidatos, con Σ p = 152.5 duplicados esperados que ya no entran en `q`. Los pares grises pendientes suman
  Σ p = 782.8.
- Los rechazos revisados a mano son plausibles: «zapato ortopédico versalles» frente a «tommy firma» o
  «calzado urbots ride», y «control remoto smart tv curvo» frente a «control air mouse».
- Evidencia: [../evidencia/2026-09-25-cluster-v2-cv22.md](../evidencia/2026-09-25-cluster-v2-cv22.md) §3–§6.

## H-176 · 2026-09-25 · [cv2.2] Top-20: coinciden 14; entran clústeres que el scorer liberó de pendientes, y un proveedor aparece dos veces
- Salen 6 del top-20 de `cv2.1`, que quedan en los puestos 22–28, VERIFIED y con p_low 0.9995. Entran, entre
  otros:
  - «control remoto smart tv curvo» (de rank 6,398 PENDING a 3);
  - «calzado zapato ortopédico versalles» (no era candidato, p_low 0.791 → rank 7);
  - «cable auxiliar 3.5 mm» (de 10,906 a 13).
- El rank 1 «pin de uñas» (3 listings) y el rank 12 «pin uñas» (1 listing) son del **mismo proveedor** 259305.
  Sus pares son `SAME_SUPPLIER` con `fused` de 0.87 a 1.0, pero el paso de variantes (D-063) no los juntó. Ya
  pasaba en `cv2.1` (ranks 411 y 9). No es un falso ganador, pero duplica una entrada de la lista.
- Evidencia: [../evidencia/2026-09-25-cluster-v2-cv22.md](../evidencia/2026-09-25-cluster-v2-cv22.md) §5;
  [../evidencia/cluster-v2/tablas-scorer-cv2.2.md](../evidencia/cluster-v2/tablas-scorer-cv2.2.md) §7.

<!-- agente-revision2: H-180 … H-199 (revisión de código 2, rama fix/review-2). Evidencia: docs/evidencia/2026-09-25-code-review-2.md -->

## H-180 · 2026-09-25 · [Revisión 2] Los comandos en segundo plano no muestran progreso hasta terminar (Medio, corregido)
- Cuando la salida va a un archivo o una tubería, Python usa búfer por bloques y `self.stdout.write` de Django no hace
  `flush`. El log de `extract_concepts --progress-every 50` (lanzado a las 02:49) seguía en 0 bytes a las 04:33.
- **Corregido** (`3fa38eb`, D-160): `utf8_stdio()` pasa los flujos no interactivos a búfer por líneas. Los jobs ya
  lanzados siguen con el código viejo. [Revisión 2 §H-180](../evidencia/2026-09-25-code-review-2.md).

## H-181 · 2026-09-25 · [Revisión 2] Scripts de evidencia que mueren con cp1252 (Bajo, corregido)
- Estos scripts no pasan por `manage.py`:
  - `cluster_v2_sweep.py` imprime «≥»;
  - `cluster_v2_report.py` sin `--out` imprime «≥ ↔ →»;
  - `concept_v2_score.py` imprime títulos con emojis.
- **Corregido** (`781679c`): `saturation_engine/console.utf8_stdio()` al empezar `main()`.

## H-182 · 2026-09-25 · [Revisión 2] «sin identificar» funciona como concepto y agrupa familias sin relación (Alto, corregido)
- `clustering_v2/data.py:310` rearma la clave `dominio:sin identificar` para las fichas que `canonicalize_concepts`
  deja sin `concept_key`, y `build_families` agrupa por esa clave.
- Resultado en `cv2.2`: 12 familias «sin identificar». La mayor, #146192, junta 23 listados de 23 proveedores
  (tobillera, «Deportivo Amparo», «PUMA»…).
- **Corregido** (`21a4997`, D-165): esas fichas y el dominio de respaldo no tienen concepto para el clustering. Hay
  que reconstruir `cv2.2` para que desaparezcan esas familias.

## H-183 · 2026-09-25 · [Revisión 2] Extracción de concepto por lotes: con n = 0..k-1 cada producto recibe la ficha del siguiente (Medio, corregido)
- `concept_extractor.py:684-700` confiaba en cualquier `n` distinto y `batch_fallback` quedaba en `False`. Es el
  defecto H-121 del juez por lista.
- **Corregido** (`cada24a`, D-162): `items_by_position()`.

## H-184 · 2026-09-25 · [Revisión 2] `propagate_concepts` pisa una ficha LLM guardada mientras corre (Medio, corregido)
- Los objetivos se eligen antes de embeber, y `_write` hacía `update_or_create` sin mirar la fuente. Si
  `extract_concepts` guardaba una ficha LLM en ese intervalo, quedaba reemplazada por `PROPAGATED_KNN`.
- **Corregido** (`55065e4`, D-161): `UPDATE` condicionado a kNN o `INSERT … ON CONFLICT DO NOTHING`.

## H-185 · 2026-09-25 · [Revisión 2] Caché de embeddings: dos escrituras intercaladas sirven vectores ajenos; ignora el modelo (Medio, corregido)
- `.npy` y `.keys.json` se escribían por separado y solo se comparaba su largo. `--embed-model` reutilizaba los
  vectores de bge-m3.
- **Corregido** (`05b6b6a`, D-161):
  - las escrituras son atómicas (`os.replace`);
  - el archivo de claves guarda el SHA-1 de la matriz y el modelo, y si no cuadran la caché se descarta;
  - el formato antiguo se sigue leyendo.

## H-186 · 2026-09-25 · [Revisión 2] Robustez de la API v2 (Bajo, corregido)
- Cuatro defectos:
  - un estado desconocido da `KeyError` y 500 en `/overview/`;
  - `%` y `_` actúan como comodines en la búsqueda de conceptos: `_` encontraba todos;
  - una entrada `null` en `verification_log` deja la UI en blanco;
  - los hijos de una familia se recortaban a 200 antes de ordenarse.
- **Corregido** (`f272fee`), con una prueba por punto.

## H-187 · 2026-09-25 · [Revisión 2] Revisión de pares: los atajos etiquetan un par oculto tras la vista de error (Medio, corregido)
- Es el primer punto pendiente de H-138: con la vista de error visible, 1–4 y → seguían actuando sobre `queue[0]`.
- **Corregido** (`746e155`): con un error visible, los atajos y los botones no hacen nada. Comprobado con esbuild.

## H-188 · 2026-09-25 · [Revisión 2] La `q` por tramo de ganadores usa veredictos que D-015/ARBITER_V1 no aceptan (Medio, recomendación)
- Qué entra en `q` sin que D-015/ARBITER_V1 lo acepte:
  - los 125 `JUDGE_WEAK_DIFFERENT` del build;
  - los `pair_judgments` de gemma3:4b, visión y pj-v1/pjl-v1;
  - la mayoría entre modelos, con los empates resueltos como SAME.
- Candidatos de `cv2.1` (wv2.2) según los veredictos usados para `q`:

  | veredictos | candidatos |
  |---|---|
  | actual | 13,427 |
  | solo los del build | 12,533 |
  | solo decisivos | 10,995 |

- En `cv2.2` (wv2.3, `q = p_same`) no cambia: 16,961 en los tres casos.
- Propuesta D-163. [Revisión 2 §H-188](../evidencia/2026-09-25-code-review-2.md).

## H-189 · 2026-09-25 · [Revisión 2] Ganadores con las `pair_decisions` de otro build, en silencio (Bajo, corregido)
- `_decisions_source_build` tomaba las decisiones del último build cuando el build puntuado no tenía propias.
- **Corregido** (`1ce9473`): imprime un `WARNING`, salvo que se pase `--decisions-build`.

## H-190 · 2026-09-25 · [Revisión 2] `pair_scores` no registra de qué build de pares ni de qué modelo salió (Medio, en parte)
- Tras `build_candidate_pairs --rebuild` o `train_pair_scorer --force`, las filas `ps1` quedan viejas sin que se
  note. El runbook no mencionaba el scorer.
- **Corregido en docs** (`8b99855`): paso 5b del runbook y re-puntuado tras cada rebuild.
- Las columnas de procedencia son la propuesta D-164.
- **Corregido** (`fix/hardening-1`, `592d0a9`): `pairs_build_version`, `features_hash` y `model_sha1`; el clusterizador y
  ganadores avisan si leen puntuaciones de otro build de pares (D-172, [evidencia](../evidencia/2026-09-25-hardening-1.md) §3).

## H-191 · 2026-09-25 · [Revisión 2] `n_suppliers_verified` (D-067) ignora los ACCEPT sin fusionar (Medio, recomendación)
- `clustering_v2/products.py:185`: #152897 y #164256 de `cv2.2` salen «verificados» con aceptaciones hacia
  proveedores nuevos que ganadores cuenta como pendientes.
- Cambiarlo toca la definición literal de D-067; lo decide el orquestador.

## H-192 · 2026-09-25 · [Revisión 2] El paso de variantes puede juntar un par vetado por el juez o un humano (Medio, corregido)
- `agglomerative.py:272-295` no actualizaba `members_of` tras cada unión. Hoy hay 0 casos en `cv2.1` y `cv2.2`.
- **Corregido** (`2d10ae2`).

## H-193 · 2026-09-25 · [Revisión 2] Los veredictos cacheados del juez se reutilizan sin comprobar `input_hash` (Medio, recomendación)
- Afecta a `clustering_v2/data.py` (`load_judgment_rows`) y a `arbiter.best_cached`; `pair_judge._cache_get` sí lo
  comprueba.
- Hoy es latente: ningún producto se actualizó después de su juicio.
- **Corregido** (`fix/hardening-1`, `af3181e`): hash de las dos publicaciones + versión + modo + modelo, validado en el
  juez y en el clusterizador; sin hash = obsoleto. En `mse_dev`, 848 de 848 veredictos verificados (D-171,
  [evidencia](../evidencia/2026-09-25-hardening-1.md) §2).

## H-194 · 2026-09-25 · [Revisión 2] `build_clusters_v2 --rebuild` borra en cascada los `winners_v2` del build sin avisar (Medio, corregido)
- Además los sumaba a «clusters», y la comprobación previa no los listaba.
- **Corregido** (`a06dc1c`): se cuentan aparte y se avisa de volver a correr `score_winners_v2`.

## H-195 · 2026-09-25 · [Revisión 2] UI v2: restos de H-138 (Medio, recomendación)
- Pendientes:
  - respuestas viejas en Ganadores, Familias y el panel de detalle (sin `AbortController`), y un 404 al cambiar un
    filtro en la página N;
  - «No quedan pares» falso: `SKIP_CAP = 300` incluye los pares ya etiquetados. En la simulación, la cola se da por
    agotada en el paso 317 con 4,683 pares disponibles;
  - doble clic;
  - conteos por dominio.
- [Revisión 2 §H-195](../evidencia/2026-09-25-code-review-2.md).
- **Corregido** (`fix/hardening-1`, `d512b17`): `skip` sin etiquetados, estado «límite de pares omitidos», sin atajos
  sin par visible, doble clic ignorado, respuestas viejas descartadas en Revisión, Ganadores, Familias y el panel
  (D-174, [evidencia](../evidencia/2026-09-25-hardening-1.md) §4). Queda: los conteos por dominio con «ver todos».

## H-196 · 2026-09-25 · [Revisión 2] Las claves canónicas de concepto cambian entre corridas de `canonicalize` (Medio, recomendación)
- El nombre elegido es el más frecuente, así que con dos fichas más `…|peluche-de-juguete` pasa a
  `…|peluche-juguete`. `clusters_v2.concept_key` es una copia en texto que queda desactualizada.
- **Corregido** (`fix/hardening-1`, `a7fd5c7`): el grupo conserva la clave existente si sus alias cubren ≥ 50 % de sus
  fichas; entrada ordenada; `--fresh-keys` para renombrar (D-173, [evidencia](../evidencia/2026-09-25-hardening-1.md) §5). No se corrió en `mse_dev`.

## H-197 · 2026-09-25 · [Revisión 2] Robustez menor del pipeline de concepto (Bajo, recomendación)
- Puntos principales:
  - `--only-missing` no rehace versiones viejas;
  - `n_products` queda desactualizado;
  - la coerción de dominio adivina por la primera palabra;
  - `--unload-others` también descarga bge-m3;
  - los abortos por fallos de transporte son lentos;
  - el orden de `--order random` y de las semillas de propagate no es determinista.
- Lista completa en la evidencia.
- **Corregido en parte** (`fix/hardening-1`, `a7fd5c7`): el orden de `extract_concepts` y el desempate de `knn_vote` son
  deterministas (D-173). El resto de la lista sigue como recomendación.

## H-198 · 2026-09-25 · [Revisión 2] Rendimiento, memoria, índices redundantes y deriva menor (Bajo, recomendación)
- Rendimiento y memoria:
  - cursores de cliente que no transmiten por partes (pico de 513 MB);
  - la consulta de evidencia de ganadores tarda 5.3 s por un `ANY` redundante;
  - índices duplicados en `pair_decisions` y `pair_scores`.
- Juez y clustering latente:
  - el juez del clustering no tiene timeout propio;
  - `max_size` parte un mismo concepto en varias familias.
- Deriva:
  - las bandas de respaldo de ganadores no son espejo de BANDS_V1;
  - docstrings desfasados.
- La API sigue en ≤ 0.72 s.
- **Corregido en parte** (`fix/hardening-1`, `26385f7`): `build_clusters_v2` valida el largo de `--build` (≤ 32) antes del juez.

## H-199 · 2026-09-25 · [Revisión 2] Comandos destructivos en la documentación (Alto, corregido)
- `pair-scorer-v2.md:18`: `migrate saturation_engine 0018` hoy desaplica `0021`, lo que borra `band_source`,
  `p_same` y `scorer_version` de 1.5 M filas de `pair_decisions`.
- `concept-v2.md:164`: `DELETE FROM product_concepts;` borraría 4,066 fichas.
- **Corregido** (`8b99855`); además, la cadena de migraciones se documentó hasta 0021.

<!-- agente-hardening: H-200 … H-209 (hardening 1). Evidencia: docs/evidencia/2026-09-25-hardening-1.md -->

## H-200 · 2026-09-25 · [Hardening] `cluster-v2.md` §9 mandaba `migrate saturation_engine 0021`, que desaplica 0022 (Alto en docs, corregido)
- Con la migración `0022_hardening` aplicada, ese comando borraría `build_registry` y la procedencia de `pair_scores`
  (misma clase que H-199).
- **Corregido** (commit de docs de `fix/hardening-1`): `migrate` sin destino, más el paso `publish_build`.

## H-021 · 2026-09-25 · Corrida nocturna de concepto priorizada (D-016): completa y sin fallos
- `extract_concepts --only-missing --model qwen3:8b --ids-file datasets/concept_priority_ids.txt --max-minutes 240 --unload-others` (miembros de clústeres con ≥2 proveedores, 6,337 ids): 5,547 grupos de título → 6,307 productos escritos (5,547 LLM + 760 propagados por título), 0 fallos de JSON, 1,952 productos/h (2.1 s/grupo, 66 tokens de salida), 3 h 14 min, parada "completo" a las 06:04. 135 fichas "sin identificar", 48 `no_producto`.
- Evidencia: `docs/evidencia/concept-v2/run-night-2026-09-25-metrics.json` y `…-tail.txt`.
- Implicación: con la GPU dedicada, cubrir los 25,958 productos cuesta ≈ 10 h más (no 15 h como se estimó con contención); cabe en dos ventanas diurnas.

## H-022 · 2026-09-25 · Post-corrida de concepto: canonicalización y propagación
- `extract_concepts --retry-failed --max-minutes 10`: 340 grupos más (549 productos), 0 fallos, 3,294 productos/h con la GPU libre.
- `canonicalize_concepts`: 4,193 cadenas (dominio, concepto) → 3,473 conceptos canónicos (547 fusiones, −17.2 %); 6,788 de 6,979 fichas con `concept_key`; 191 "sin identificar" sin clave; 63 llamadas a bge-m3 (46 s).
- `propagate_concepts --evaluate` (validación sobre 6,786 semillas): asigna solo el 9.1 % (620) con umbrales conservadores; precisión de dominio 89.7 %, de concepto 54.5 % → la propagación kNN por título NO sirve para asignar el concepto fino; sí para el dominio. Motivos de no asignación: similitud baja 3,064, sin vecinos 2,241, desacuerdo 769.
- Estado de `product_concepts` a las 06:23: LLM 5,943, propagadas por título 1,034, kNN 2; `concepts`: 3,476.
- Implicación: la cobertura fina de concepto debe venir del LLM (≈10 h de GPU para el resto del catálogo); la propagación queda para dominio. Evidencia: log de la cadena (scratchpad) resumido aquí; métricas en `docs/evidencia/concept-v2/run-night-2026-09-25-metrics.json`.

## H-210 · 2026-09-25 · Dropi limita por tasa tanto el índice del catálogo como el detalle; por eso cada pasada del scraper se corta en 3-4 páginas
- En los logs de red de DropTools (mayo 2026): `POST /api/products/v4/index` 189×200 y 35×429; `GET /api/products/productlist/v1/show` 680×429. Cuerpo del 429: «Rate limit exceeded». En junio (daemon Docker) cada pasada capturó 50-107 productos y se necesitaron 231 pasadas (231 logins) para 15,116 productos en un día.
- Hoy (validación 07:33, concurrencia de detalle 3 y proveedor 2): 94 productos en 3.5 min con 429 en el detalle desde la segunda página.
- Del código público de Dropi (bundle Angular): el cuerpo del índice usa `startData` (offset) y `pageSize` (30-50), más `keywords`, `country`, `privated_product`, `userVerified`, `favorite`, `with_collection`, `get_stock`, `no_count` (true = no devuelve el total) y `search_type: "simple"`. Es paginable por API sin DOM.
- Consecuencia: la cobertura total del catálogo se logra paginando el índice por API con un solo login, ritmo humano y sin enriquecer (≈ 1 petición por 50 productos frente a ≈ 50 por 50 con detalle). Ver D-180.
<!-- agente-etiquetas: H-220 … H-229 (fuente CLAUDE, lotes para el anotador). Evidencia: docs/evidencia/2026-09-25-etiquetas-claude.md -->

## H-220 · 2026-09-25 · [Etiquetas] Las URLs de foto principal vienen en dos codificaciones; recodificar rompe las ya codificadas (Medio, resuelto en el exportador)
- `products.url_image_s3` en `mse_dev` (25,741 con URL): **2,846** ya vienen codificadas (`%20`…), **8,939** traen
  espacios literales y 13,956 ninguna de las dos cosas.
- `image_hashing.resolve_image_url` trata la clave como literal y codifica todo: una URL ya codificada pasa a
  `%2520` y el CDN responde **403**. Medido con `curl` sobre el producto 240355: la URL guardada da 200, la
  recodificada 403. En el primer sorteo del lote de prueba fallaron 4 de 34 fotos: 3 por esto (240355, 949629,
  950318) y 1 porque no existe (1577919).
- `compute_image_hashes` lee `product_images`, donde solo 3 URLs vienen codificadas (las 3 con hash OK): el efecto
  sobre los hashes es despreciable; sí afecta a quien baje la foto principal de `products`.
- La foto principal puede repetirse en la galería con la otra codificación (p. ej. 949629: `…WhatsApp%20Image…` y
  `…WhatsApp Image…`).
- Algunas fotos no existen en el CDN con ninguna variante (2126502: 403 en las tres; `image_hashes` también tiene
  `http_403` para sus tres fotos).
- **Resuelto en `export_review_pairs.py`** (D-193): prueba la URL guardada y después la clave codificada, deduplica
  la galería comparando URLs decodificadas y registra en `manifest.md` lo que sigue fallando. Con eso el segundo
  sorteo del lote de prueba bajó 38/38 fotos; el definitivo (semilla 42) 31/35, y las 4 que fallan son 403 reales.

## H-221 · 2026-09-25 · [Etiquetas] Medir a Claude contra un build o un scorer que ya usan sus etiquetas es circular (Medio, mitigado en el informe)
- Tras importar etiquetas CLAUDE, el siguiente `build_clusters_v2` decide esos pares con la propia etiqueta
  (`band_source = 'CLAUDE'`, D-190) y un `ps2` reentrenado las usaría como `pos_human`/`neg_human`: el «acuerdo»
  con ese build o ese scorer sería casi del 100 % por construcción.
- **Mitigación** (`label_agreement_report.py`, D-194): aparta los pares con `band_source` HUMAN/CLAUDE, compara
  también con `band_initial` (las señales), usa `ps1` por defecto (entrenado sin etiquetas de Claude) y el juez no ve
  las etiquetas. La medida que decide si Claude es fiable es el acuerdo con humanos (sección 5 del informe).

## H-211 · 2026-09-25 · El catálogo de Dropi se muestra en orden aleatorio por defecto y la UI expone un listado de proveedores con su número de productos
- En `/dashboard/search` el desplegable «Ordenar por» está en «Aleatorio»: cada sesión (y posiblemente cada página) devuelve una muestra distinta, lo que explica que las pasadas cortas de junio trajeran productos nuevos casi siempre y que la paginación profunda por `startData` pueda solaparse.
- La UI lista proveedores con su total de productos (endpoint `getDataProductsSuplier`, campo `total_products`) y el índice admite `supplier_id`: recorrer el catálogo proveedor por proveedor da cobertura completa, orden estable y un total verificable (Σ `total_products`). Propuesto al agente-scraper-profundo como estrategia alternativa.

## H-212 · 2026-09-25 · Un mismo proveedor aparece con varias cuentas (`supplier_id` distintos) y eso infla el conteo de proveedores
- En el lote `b01` los anotadores encontraron pares cuyos dos lados tienen el mismo nombre comercial con `supplier_id` distinto: «Alimentos Nutricionales Natural Health SAS» (348116 y 302619), «LIFE & NATURA» (205052 y 281694), «GRAVIFLY» (5076 y 167740), «IPBK MOTORS» / «IPBK_MOTORS» (245830 y 245925), «Distribuidora Alma Verde Naturals» / «Alma Verde Naturals», «Drupow Prime» / «Drupow Partners».
- Consecuencia: un producto vendido por dos cuentas del mismo proveedor cuenta como S = 2 cuando en realidad es 1; el criterio «≤ 2 proveedores» se contamina en los dos sentidos (falsos positivos de saturación y familias «únicas» que en realidad son de un proveedor con varias cuentas). Pendiente: medir en `suppliers` cuántas cuentas comparten nombre normalizado, teléfono o `store_url` (y opcionalmente ciudad) y colapsarlas en una identidad de proveedor antes de contar.
- Fuente: informes de los anotadores del lote `b01` (`docs/evidencia/etiquetas-claude/batches/b01/`).

## H-213 · 2026-09-25 · Ruido de datos observado por los anotadores del lote `b01`
- Descripción con datos personales de un tercero (nombre, dirección y cédula) en el listado 1997564; descripciones de relleno («xxxx…»), descripciones de otro producto (plantilla de perfume en unos audífonos), galerías con fotos de otro artículo (156706 g2, 1962202 g1, 1920838 g1), fotos de logo o «PRIVADO» como imagen principal, títulos que no corresponden a la foto (1827351, 1100523, 1572690, 1974504, 349571, 798777), listados con 15 o más categorías, precios absurdos ($100, $7,500).
- Sugerencia: regla de higiene para ocultar descripciones con patrones de cédula/dirección en la UI y en las exportaciones; y no usar la imagen principal cuando sea un logo o placeholder (ya se filtra en parte, H-150).

## H-214 · 2026-09-25 · La cobertura del scrape era ≈ 11 % del catálogo real de Dropi; los «ganadores» de `cv2.3` son en su mayoría listados únicos en la muestra, no productos de baja saturación verificada
- El modo `deep` del scraper estima el catálogo de Dropi Colombia en ≈ 239,000 productos (primer offset vacío ≈ 281,280; `catalog_meta.json`) frente a los 25,958 importados de DropTools: π ≈ 0.11. El 92 % de los productos vistos en las pruebas del modo `deep` no estaban en la BD.
- Los 12 primeros candidatos VERIFIED de `cv2.3` tienen `n_listings = 1` y `n_suppliers = 1` (`p_low = 1.00`): «control remoto smart tv curvo», «pin uñas», «cable auxiliar 3.5 mm», «super removedor de uñas», «esfero encauchetado dinosaurio»… Son listados sin pareja en la muestra, no conceptos con pocos proveedores en Dropi. La advertencia de `winners-v2.md` §9 (π desconocido) se confirma: con π ≈ 0.11 el ranking actual no debe entregarse al tester.
- Consecuencia: el ranking útil se construye sobre el catálogo completo (pasada `deep` de hoy) y, además del número de proveedores, necesita una señal de valor/demanda para no premiar artículos triviales (pendiente desde el informe de la noche §8.5).

## H-215 · 2026-09-25 · La búsqueda «simple» de Dropi es por frase casi exacta y no sirve como censo de un concepto
- Sonda con sesión real (`docs/evidencia/2026-09-25-sonda-dropi.md`): 0–4 tarjetas por consulta; 4 de 9 consultas de títulos que existían en mayo/junio devolvieron 0. Coincide con S = 1 en los candidatos consultados, pero no puede medir cuántos proveedores venden «el mismo producto» con otro título.
- La verificación externa de D-009 se hace con el censo del catálogo más el emparejamiento visual, no con la búsqueda por título. La sonda queda como comprobación puntual (¿sigue listado?, ¿mismo proveedor?).

<!-- agente-cdn: H-216 (ID reservado por el orquestador-día). Evidencia: docs/evidencia/2026-09-25-image-cdn.md -->
## H-216 · 2026-09-25 · El loader público guardó la galería con el dominio de relleno `cdn.example.com`: el 100 % de las descargas de hashes (y del vectorizador) falla (Alto; resuelto en código al leer, D-184; las filas quedan para el dueño)
- **Qué pasó.** `saturation_engine/workers/loader.py`, copia pública del loader de DropTools, fijaba
  `IMAGE_CDN = "https://cdn.example.com/"` (línea 77) y `cdn = "https://cdn.example.com/"` (línea 519) en vez de
  leer `IMAGE_CDN_BASE`. El scraper emite `gallery[].urlS3` relativo (`colombia/products/<id>/<archivo>`), así que
  cada fila nueva de `product_images` quedó como `https://cdn.example.com/colombia/products/<id>/<archivo>`.
  `products.url_image_s3` no se vio afectada: sale de `image_url`, que ya viene absoluta (CloudFront) en el JSONL.
- **Desde cuándo.** Primer archivo afectado: `raw_products_20260925_123336_20260925_123805.jsonl.gz` (pasada de
  validación), cargado a las **07:38**; después, toda la pasada `deep` del catálogo. Hasta hoy `product_images`
  venía de la importación de DropTools (D-004, D-006) con el CDN real, y el loader de MSE no había escrito galerías
  a escala: por eso no se había visto (la diferencia de CDN ya estaba anotada en
  `docs/evidencia/2026-09-24-droptools-login-scraper.md`).
- **Cuántas filas** (`mse_dev`, 10:26, y siguen creciendo mientras el loader corra con el código viejo):
  **31,925** filas de 31,808 productos: 29,906 creadas hoy y **2,019 de mayo/junio cuya URL buena sobrescribió** el
  upsert `ON CONFLICT (product_id, position) DO UPDATE SET url`. 13,417 traen espacios literales y 38 `#`, `?`,
  `+` o `%`; ninguna viene ya codificada.
- **Efecto.** `compute_image_hashes --only-missing` (09:32–10:03, `raw_data/logs/hashes-20260925.log`): 0 OK de
  9,004 (`client_error:ClientConnectorDNSError`). El vectorizador lee `product_images.url` y habría fallado igual.
  La API devolvía galerías con enlaces rotos y repetía la foto principal (el mismo archivo con dos dominios no se
  deduplicaba).
- **Arreglo** (D-184): una sola función para leer las URLs (`services/image_urls.py`) en todos los lectores y el
  loader con `IMAGE_CDN_BASE` más un WARNING al arrancar. Verificado: 300/300 descargas OK sobre filas de hoy con el
  relleno y `curl -I` 200 en dos URLs resueltas.

<!-- agente-calibracion: H-240 … H-249 (calibración con las 600 etiquetas CLAUDE, rama feat/calibracion-etiquetas). Evidencia: docs/evidencia/2026-09-25-calibracion-etiquetas.md -->

## H-240 · 2026-09-25 · [Calibración] `TITLE_EXACT` acepta títulos plantilla y modelos distintos: 12 de 35 pares etiquetados son DIFFERENT
- Precisión 23/35 = 65.7 % [49–79] (UNSURE 1). 10 de los 12 errores son relojes **sin visual** entre las cuentas 12108 y
  44131: `title_core` «reloj naviforce original analogo» (19 listados activos) o «reloj dama g-force mujer digital
  deporti» (5). El código de modelo («Nf9250», «Nf8070»…) solo está en el título crudo: `title_clean` y `title_core` lo
  borran. El otro error, «YERBA MAGIC X3» (sobres de polvo) frente a «YERBA MAGIC» (cápsulas), tiene visual 0.793.
- 1,013 de los 1,855 `TITLE_EXACT` de `cv2.3` no tienen visual. Todos los `TITLE_EXACT` etiquetados con `title_core`
  compartido por ≤ 4 listados son correctos (13/13 decididos), y la muestra viene de la cola `intra` (sesgada).
- Evidencia: [precision-reglas-cv2.3.md](../evidencia/calibracion/precision-reglas-cv2.3.md) §1, §6.1.

## H-241 · 2026-09-25 · [Calibración] El camino «sin visual» vive de fotos sin embedding: 6,231 listados anteriores a hoy tienen foto y no tienen `embedding_visual`
- A las 09:20, de 39,222 listados activos vendibles 38,747 tienen URL de foto y 19,373 embedding visual; de los 19,374 con
  foto y sin embedding, 6,231 son anteriores a hoy (los demás los está cargando el loader) y 5,858 no tienen filas en
  `product_images` (la foto nunca se bajó). La cifra crece con cada carga.
- De ahí salen los 1,246 `TEXT_ONLY` de `cv2.3` (todos sin visual) y la mitad de los `TITLE_EXACT`. `TEXT_ONLY` acierta
  1/3 en las etiquetas («cortina de baño en tela» / «Cortina De Baño A-021» y dos pipetas de gas distintas, MiniLM ≥ 0.96).
- Evidencia: [precision-reglas-cv2.3.md](../evidencia/calibracion/precision-reglas-cv2.3.md) §6.1 y §8.

## H-242 · 2026-09-25 · [Calibración] `VISUAL_TITLE` acierta la mitad: ~2,000 falsos ACCEPT estimados en el estrato visual [0.80, 0.95)
- 10/15 en todas las colas y **5/10** en la muestra de la cola `gray` (probabilística). `cv2.3` acepta por esta regla
  4,002 pares con visual en [0.80, 0.95): 2,001 falsos ACCEPT estimados [947–3,055].
- Sus errores (lámpara solar COB frente a aplique LED, AirPods Pro 1.ª frente a 2.ª generación, astronauta de pie frente a
  sentado…) tienen las mismas señales que sus aciertos (visual 0.80–0.87, MiniLM 0.87–0.92, bge, pHash 20–38, precio): no
  hay umbral que los separe; ni `ps1` ni `ps2` los distinguen (p 0.003–0.13 en ambos grupos).
- Evidencia: [precision-reglas-cv2.3.md](../evidencia/calibracion/precision-reglas-cv2.3.md) §1, §5.

## H-243 · 2026-09-25 · [Calibración] `p_same` es subconfiado en la zona difícil (`ps1` y `ps2`)
- En la muestra probabilística (colas `gray` + `random`, 342 pares decididos), los pares con `ps1` en [0.00378, 0.05) son
  positivos el 8 % de las veces (10/121), en [0.05, 0.2) el 31 % (9/29) y en [0.2, 0.5) el 80 % (8/10); `ps2` fuera de fold
  da 12/35 en [0.05, 0.2) y 7/7 en [0.5, 0.9). Las colas eligen pares por sus señales, así que la fracción observada
  estima P(mismo | p).
- Consecuencias: ACCEPT a 0.90 casi no dispara (133 `SCORER_ACCEPT` en `cv2.2/2.3`) y la `q = p_same` de ganadores (D-148)
  subestima los proveedores pendientes, lo que infla P(S ≤ 2).
- Causa probable: la isotónica se ajusta con etiquetas libres fáciles (pHash, `title_core`) y el prior de las reglas
  (2.05 % con foto) viene de las mismas reglas cuyos errores mide H-242.
- Evidencia: [scorer-cv.md](../evidencia/calibracion/scorer-cv.md) §2 y §2.1 (por cola).

## H-244 · 2026-09-25 · [Calibración] Las 581 etiquetas CLAUDE decisivas casi no mejoran la discriminación del scorer con `psf-v1`
- Validación cruzada de 5 folds agrupados sobre los 600 pares: AUC `ps1` 0.875, libre 0.870, `ps2` (peso 1) 0.877, peso 5
  0.860, peso 20 0.848. Con más peso el modelo aprende la mezcla de las colas (más GRAY: 76 % → 85 %) sin separar mejor.
- Los pares que fallan no tienen una señal que los distinga en `psf-v1` (H-242); sí la tienen fuera de él (H-246).
- Evidencia: [scorer-cv.md](../evidencia/calibracion/scorer-cv.md) §1.

## H-245 · 2026-09-25 · [Calibración] El paso de variantes del mismo proveedor (D-063) une modelos distintos con título plantilla
- En la corrida sin etiquetas de `bands-v2`, 5 de los 20 falsos ACCEPT corregidos seguían en el mismo clúster: un clúster
  de 10 relojes Naviforce (8 modelos, cuentas 12108 y 44131) nacido de un `JUDGE_SAME` correcto NF6103–NF6103 más aristas
  `SAME_SUPPLIER` con `fused` 1.0 (títulos idénticos sin visual) y el adjunto de variantes.
- Corregido en `bands-v2`: un par del mismo proveedor con códigos de modelo distintos queda `SAME_SUPPLIER_MODEL_CODE`,
  peso 0, fuera del paso de variantes (`bands-v1` no cambia).
- Evidencia: [builds-lab.md](../evidencia/calibracion/builds-lab.md) §2 (antes y después de la corrección: evidencia §4).

## H-246 · 2026-09-25 · [Calibración] Códigos de modelo distintos en el título crudo = DIFFERENT en 24 de 24 pares etiquetados
- `bands.model_codes` (tokens con letras y dígitos que no son cantidad, unidad, pack ni ordinal) en los dos lados y sin
  código común: 24 pares etiquetados, los 24 DIFFERENT (8 eran `TITLE_EXACT` aceptados). 23,522 pares de `rv2.1` tienen
  conflicto. El scorer no lo ve (no es una feature de `psf-v1`).
- Evidencia: [bands-v2-etiquetas.md](../evidencia/calibracion/bands-v2-etiquetas.md) §3; `run-cv2.4-lab.txt` (23,522 pares con conflicto); `tests/test_bands_v2.py::test_model_codes`.

## H-247 · 2026-09-25 · [Calibración] El pipeline fusiona pocos de los pares que son el mismo producto
- En el estrato visual [0.80, 0.95) (111,761 pares) la muestra `gray`+`random` da 11.2 % [8–16] de positivos: ~12,500
  [8,900–17,400] pares del mismo producto, de los que `cv2.3` acepta 8/30 (27 %). Sobre las 95 positivas etiquetadas,
  `cv2.3` co-agrupa 40 (42 %) y deja 54 GRAY.
- Las colas `winners` e `intra` confirman el patrón (29 de 188 vecinos de candidatos son el mismo producto, todos GRAY).
- Evidencia: [precision-reglas-cv2.3.md](../evidencia/calibracion/precision-reglas-cv2.3.md) §5, [builds-lab.md](../evidencia/calibracion/builds-lab.md) §2.

## H-248 · 2026-09-25 · [Proveedores] 113 identidades tienen 2–5 cuentas; 40 de los 437 candidatos de `cv2.3` con 2 proveedores son uno solo
- Con `sg-v1` (teléfono, URL, o nombre + ciudad/persona): 245 cuentas en 113 grupos, 132 cuentas sobrantes (2.9 % de 4,515);
  solo con teléfono/URL, 90 grupos. Mayores: LIFE & NATURA / Nutravida / Explora tu vida (5 cuentas, un teléfono
  compartido por 4), Sex Love Potion / Natural One World / Rossy cosmetics / Andreina Briceño (4, un teléfono), GRAVIFLY (3).
- En `cv2.3`: 74 de 1,954 clústeres de 2 proveedores son una identidad (40 candidatos a ganador; 31 solo por teléfono/URL);
  22 clústeres de 3 proveedores bajan a ≤ 2. En las etiquetas, 10 de los 35 positivos de la cola `intra` son pares entre
  cuentas de la misma identidad.
- No son identidad: `app.dropi.co` como URL de tienda (66 cuentas) y las bodegas compartidas (la 7582 la usan 20 cuentas,
  entre ellas 12108 y 44131: por eso venden los mismos relojes con el mismo título).
- Evidencia: [proveedores-duplicados.md](../evidencia/calibracion/proveedores-duplicados.md).

## H-249 · 2026-09-25 · [Calibración] Las «fotos plantilla» por proveedor no explican el falso `PHASH` observado
- El único `PHASH` DIFFERENT (Oxylaky «Regulador de ánimo» frente a «Articulaciones», dos cuentas de la misma identidad
  Drupow, pHash 2) comparte la foto (Hamming ≤ 4) con otros 2 productos por lado, ninguno de su proveedor;
  el `PHASH` UNSURE (logo de Alma Verde, pHash 0) también es entre dos cuentas de una identidad (H-248).
- Una guarda «mismo pHash en ≥ k productos del proveedor» no habría cambiado ninguno de los 7 `PHASH` etiquetados: no se
  implementó. `PHASH` acierta 5/6.
- Evidencia: [precision-reglas-cv2.3.md](../evidencia/calibracion/precision-reglas-cv2.3.md) §1 y §7.

<!-- agente-proveedores: H-250 … H-259 (identidad de proveedor sg-v1, rama feat/supplier-identity). Evidencia: docs/evidencia/2026-09-25-supplier-identity.md -->

## H-250 · 2026-09-25 · [Proveedores] `sg-v1` en `mse_dev`: 4,805 cuentas → 4,678 identidades; 109 grupos, 127 cuentas sobrantes
- `build_supplier_groups --version sg-v1` a las 09:59 (4,805 cuentas en `suppliers`): 109 grupos con ≥ 2 cuentas (236
  cuentas; tamaños 2: 95, 3: 11, 4: 2, 5: 1), 127 cuentas sobrantes (2.6 %). `reason`: phone 192, name_city 27,
  name_person 17, url 0 (los dos enlaces por URL unen cuentas que ya comparten teléfono), self 4,569. Segunda corrida:
  0 filas nuevas o cambiadas (idempotente). Los cinco casos de H-212 quedan agrupados.
- Mayores: LIFE & NATURA / Nutravida / Explora tu vida (5 cuentas, 279 listados activos), Sex Love Potion / Natural One
  World / Rossy cosmetics / Andreina Briceño (4), Importadora de Belleza (4), GRAVIFLY (3), Perfumería Mayorista (3).
- Evidencia: [build-sg-v1.md](../evidencia/supplier-identity/build-sg-v1.md).

## H-251 · 2026-09-25 · [Proveedores] Las URL casi no sirven y la persona de contacto suele ser un nombre de pila
- Solo 249 de 4,805 cuentas (5.2 %) tienen una URL de tienda útil: `app.dropi.co/auth/register?afl=N` la ponen 67 (en 64
  `N` es la propia cuenta: es su enlace de afiliado, no una tienda), 16 son texto sin dominio y 1 + 1 son enlaces de
  registro de otras plataformas marca blanca.
- La persona de contacto está en el 98.9 % de las cuentas pero solo el 55.0 % no es genérica: «juan» 174 cuentas,
  «andres» 73, «luis» 66, «jose» 66, «maria» 60. Teléfono válido 56.5 %, nombre de tienda útil 68.8 %, ciudad 62.9 %.
- La normalización de rutas de redes tomaba solo el primer segmento y unía «Clan» y «Tienda divina» por `wa.me/message`;
  corregido antes de la corrida final (D-220 (3)).
- Evidencia: [build-sg-v1.md](../evidencia/supplier-identity/build-sg-v1.md) §1–§2.

## H-252 · 2026-09-25 · [Proveedores] Contar identidades en `cv2.3`: +76 candidatos; los 40 «2 proveedores» que eran uno suben al principio del orden
- Puntuación en memoria de `cv2.3` con la config por defecto: candidatos 16,961 → 17,037 (entran 78, salen 2);
  clústeres con ≤ 2 proveedores 20,782 → 20,804; VERIFIED 5,826 → 5,877. 102 clústeres tienen menos identidades que
  cuentas: 74 de 2 cuentas son 1 identidad (sus 40 candidatos siguen siéndolo, P(S ≤ 2) media 0.915 → 0.992, y 19 más
  entran), 22 de 3 cuentas pasan a ≤ 2 identidades. 55 candidatos entran sin cambiar `k`: las unidades pendientes bajan
  de 93,785 a 93,197 (una cuenta de la misma identidad ya no es un proveedor más).
- Con lo adoptado en D-183 (`bands-v2vt` + `ps2`, dry-run sobre 49,725 listados): la partición no cambia (45,764
  clústeres), 97 clústeres tienen menos identidades que cuentas, 16 pasan a ≤ 2, la clase `a` del juez crece de 152,757 a
  153,013 pares.
- Consecuencia: los productos de un proveedor con dos cuentas pasan a UNIQUE con 2 listados y suben al principio del
  orden (13,540 → 50). Son correctos (un proveedor), pero el tester debe verlos como tales: la tarjeta muestra «(2
  cuentas)» (D-223).
- Evidencia: [winners-cv2.3-identidad.md](../evidencia/supplier-identity/winners-cv2.3-identidad.md),
  [evidencia §5](../evidencia/2026-09-25-supplier-identity.md).

## H-253 · 2026-09-25 · [Proveedores] Los enlaces por nombre son la parte débil: 4 pares genéricos fuera, 3 cuentas perdidas, sin etiquetas
- Frente a la medición de la calibración sobre las mismas cuentas (114 → 109 grupos), 13 cuentas cambian de grupo, todas
  por nombre: se separan «SHOP NOVEDADES CALI» / «NOVEDADES ONLINE CALI», «La Bodega» / «Bodega Bogota», «IMPORTADORA LA
  CHIC» / «chic», «Shopping Online Colombia SAS» / «Shopping.co»; y se pierden «MODA LANDAZURY» 14341 (persona «Victor»,
  sin ciudad; su gemela 1381 queda con 679852 por teléfono) y las dos «Ofertix» (persona «Fernando», compartida por > 10 cuentas).
- Posible falso positivo que queda: «Sokany Bogota» / «SOKANY» / «Sokany» (marca de electrodomésticos, tres teléfonos;
  dos comparten persona, la tercera entra solo por ciudad). Dos teléfonos válidos distintos no se usan como veto:
  «LIFE & NATURA» 205052/281694 tiene dos teléfonos y es una empresa (H-212).
- Pendiente: un lote de etiquetas de pares de cuentas (¿mismo negocio?) para medir la precisión de `name_city` y
  `name_person` antes de una `sg-v2`.
- Evidencia: [compare-calibracion.md](../evidencia/supplier-identity/compare-calibracion.md).

## H-254 · 2026-09-25 · [Proveedores] El loader crea cuentas a cada ciclo: `supplier_groups` envejece entre builds
- `suppliers` pasó de 4,551 (09:31) a 4,640 (09:41), 4,751 (09:52) y 4,805 (09:59). Las cuentas creadas después de la
  última corrida no tienen fila y cuentan como su propia identidad; si una comparte teléfono con otra, el build la cuenta
  como otro proveedor hasta la siguiente corrida. Por eso `build_supplier_groups` es el paso 5c del runbook, justo antes
  de `build_clusters_v2`, y el resumen del build guarda la hora de construcción de la tabla (`supplier_identity.built_at`).
- Evidencia: [evidencia §0](../evidencia/2026-09-25-supplier-identity.md).

<!-- agente-ranking: H-260 … H-267 (compuerta de valor ranking-v2, orden rank_v2, exportación para el tester; rama feat/ranking-v2). Evidencia: docs/evidencia/2026-09-25-ranking-v2.md -->

## H-260 · 2026-09-25 · [Ranking] El orden v1 de `cv2.3` lo decide el margen relativo y premia sugeridos inflados de artículos baratos
- Con `P(S ≤ 2)` en su techo (0.9995) para miles de candidatos, el término `0.02 · margen` del `winner_score` (§5 de
  winners-v2) decide el orden. El margen relativo más alto lo tienen artículos de 1,000–10,000 COP con un sugerido de
  6–10 × el precio del proveedor: en el top-50 de `cv2.3`, sugerido / venta p50 = 7.14 (todos los candidatos 1.56); los 50
  están por encima del p95 del catálogo (3.21) y 47 por encima del p99 (5.23); precio p50 = 7,250 COP (todos 39,600).
- En señales del listado no son peores que el «grupo de valor» (precio ≥ 30,000 y margen ≥ 0.40): VARIABLE 38 % frente a
  28 %, ≥ 3 fotos 66 % frente a 42 %, VERIFIED 94 % frente a 30 %. Les falta valor por venta: margen acotado p50 15,950
  frente a 50,000 COP. Solo 8 de 50 pasan la compuerta de ranking-v2.
- Evidencia: [informe §2–§3](../evidencia/ranking-v2/informe-cv2.3.md).

## H-261 · 2026-09-25 · [Ranking] Dónde cortar precio y margen: p20 del precio de los candidatos y p25 del cociente del catálogo
- Precio del proveedor de los candidatos de `cv2.3`: p10 = 11,900, **p20 = 17,000**, p50 = 39,600 COP. Cociente sugerido /
  venta en 62,632 listados activos `PRODUCT` del catálogo (11:19): p5 = 1.00, p10 = 1.08, **p25 = 1.251** (margen 0.20),
  p50 = 1.56, p95 = 3.21, p99 = 5.23.
- 894 candidatos (5.3 %) no tienen un sugerido plausible (≥ 1,000 COP y margen ≤ 0.90): su margen es desconocido, no
  bajo; 3,446 (20.3 %) tienen margen < 0.20. Stock total 0: 3 candidatos (confirma H-075).
- Evidencia: [informe §1–§2, §4.1](../evidencia/ranking-v2/informe-cv2.3.md).

## H-262 · 2026-09-25 · [Ranking] «≤ 2 palabras informativas» no significa «genérico»; «≤ 1» sí
- Con `generic_title_max_tokens = 2` (el encargo) la regla de título excluye 3,767 candidatos y deja 7,631 entregables
  (1,551 menos que con 1); la muestra con semilla de los que solo esa regla excluiría con 2 palabras es sobre todo de
  productos concretos («cepillo exfoliante», «set limpiador 7 en 1», «ventilador pedestal 10», «audífonos gamer m90»). Con 0–1
  palabras quedan códigos y palabras sueltas («ref 1043», «t525», «cristo 37», «flores 89», «papas»), aunque también algún
  producto real («mancuernas de 20 kg», «pantuflas»).
- Los artículos triviales de dos palabras («pin uñas», «cable auxiliar») los excluye el precio, no el título.
- Evidencia: [informe §4.1–§4.2](../evidencia/ranking-v2/informe-cv2.3.md) (lectura a mano de la muestra).

## H-263 · 2026-09-25 · [Ranking] El plan del proveedor no distingue nada: 97.5 % «SUPPLIER PREMIUM»
- 5,290 de 5,425 proveedores (11:19) y el 98.0 % de los candidatos de `cv2.3` tienen plan «SUPPLIER PREMIUM». `user_verified` sí
  separa: 242 proveedores, 17.8 % de los candidatos. ranking-v2 usa `user_verified` y no el plan.
- Evidencia: [informe §1–§2](../evidencia/ranking-v2/informe-cv2.3.md).

## H-264 · 2026-09-25 · [Ranking] Arriba de ranking-v2 aparecen réplicas de marca y productos con restricciones de anuncios
- En el top-50 de `rank_v2` de `cv2.3`: «reloj rolex daytona», «reloj cartier esqueleto», «polo lacoste», «camiseta polo
  ralph lauren», «nike air», «jeans diesel», «combo reloj casio edifice», y juguetes sexuales («vibrador conejo»,
  «estimulador hitachi»). Ni la compuerta ni el orden lo ven; para un dropshipper pueden ser inviables (reclamaciones de
  marca, políticas de anuncios). El tester lo dirá (la hoja de etiquetado lo pide en el comentario); si se confirma, una
  regla de marcas / categorías restringidas es el siguiente paso.
- Evidencia: [informe §7](../evidencia/ranking-v2/informe-cv2.3.md), [tester/cv2.3/ganadores.md](../evidencia/tester/cv2.3/ganadores.md).

## H-265 · 2026-09-25 · [Ranking] ranking-v2 lee los listados de hoy: la compuerta deriva mientras corren el loader y los hashes
- La compuerta usa precios, stock y fotos de `products` / `image_hashes` en el momento de correr, no los del build. Sobre
  los mismos 16,961 candidatos de `cv2.3`: 9,231 entregables a las 10:52 y 9,265 a las 10:57 (`sin_foto` 314 → 257); en
  `cv2.4-lab`, `sin_foto` pasó de 4,141 (10:52) a 676 (11:11, ya con la regla de H-266) mientras
  `compute_image_hashes --retry-errors` resolvía los errores de H-216. Un cambio cerca de la cabeza desplaza el `rank_v2`
  de todos los de abajo: el informe §8 compara lo persistido con lo recalculado (`is_deliverable`, `rank_v2`, top-100).
- `ranking_breakdown.gate.values` guarda lo que se usó; `--ranking-only` se repite tras cada refresco.
- Evidencia: [borrador 10:52](../evidencia/ranking-v2/informe-cv2.3-1052-borrador.md), [informe](../evidencia/ranking-v2/informe-cv2.3.md) §4, §8, §9.

## H-266 · 2026-09-25 · [Ranking] Un embedding visual antiguo no prueba que la foto exista hoy
- En la primera exportación (10:57) 2 de las 100 fotos respondían 403 (listados 670711 y 2117344): tenían embedding
  visual (importado de DropTools) pero todas sus imágenes dan `http_403` en `image_hashes` hoy, también con la clave
  codificada entera (H-220). La regla daba por buena la foto por el embedding.
- Corregido (`873780a`): la foto vale si alguna imagen descargó hoy (hash OK) o si hay embedding **y** ninguna descarga
  falló; se muestra la primera imagen que descargó. `sin_foto` de `cv2.3` 257 → 466; entregables 9,265 → 9,184; las 100
  fotos de la exportación responden 200.
- Evidencia: [fotos-head-cv2.3.txt](../evidencia/ranking-v2/fotos-head-cv2.3.txt), [evidencia §3, §6](../evidencia/2026-09-25-ranking-v2.md).

## H-267 · 2026-09-25 · [Ranking] Resultado en `cv2.3`: 9,182 entregables de 16,961 y un top casi sin coincidencias con v1
- Compuerta (escritura de las 11:19): excluye `precio_bajo` 3,275, `margen_bajo` 3,445, `margen_desconocido` 894,
  `titulo_generico` 952, `sin_foto` 466, `sin_stock` 3, `listing_kind` 0 (con solapes); pasan 9,182 (54.1 %). Top-50 v1 y v2 comparten 2
  clústeres. Los 10 primeros de v2 son relojes (5), tenis, un combo camiseta + balón, un asador, un vibrador y un
  suplemento, de 58,000–500,000 COP, todos en la banda 5 con margen acotado ≥ 80,000 y 3–4 señales de producto establecido.
- Las columnas v1 de `cv2.3` no cambiaron (huella md5 idéntica antes y después).
- Evidencia: [evidencia §3, §5](../evidencia/2026-09-25-ranking-v2.md), [winners-v2 §12.5](../winners-v2.md).

<!-- agente-refresco: H-270 … H-279 (refresco del pipeline sobre el catálogo ampliado, build cv2.5). Evidencia: docs/evidencia/2026-09-25-refresco-cv2.5.md -->

## H-270 · 2026-09-25 · [Refresco] El vectorizador de hoy corre en la CPU: ≈ 0.23 productos/s y re-vectoriza los 19,362 embeddings `fp16` existentes (Alto: bloquea `cv2.5`)
- `py` (Python 3.14.2 global) tiene `torch 2.10.0+cpu`; el log del vectorizador lanzado a las 12:06 dice «CUDA no disponible — usando CPU» y carga SigLIP en `float32`.
- Ciclos de 47–49 productos en 154–220 s (0.3 img/s).
- `model_version` incluye el tipo de dato (`siglip-so400m-patch14-384-fp32-v1` en CPU, `…-fp16-v1` en GPU) y la selección de pendientes exige la misma versión: para el proceso en CPU los ≈ 72,000 productos activos con foto están pendientes, también los 19,362 con embedding `fp16` importado (≈ 87 h). A las 12:20: 147 filas `fp32`, 45 de ellas en lugar de un `fp16`.
- El proceso ocupa 9.63 GB privados; a las 12:22 quedaban 0.2 GB de RAM física y 1.5 GB comprometibles libres (un `import torch` en otro proceso falló por memoria, OpenBLAS).
- El venv de DropTools (Python 3.14.2, `torch 2.12.0.dev+cu128`) ve la GPU e importa el vectorizador de MSE; le faltan `imagehash` (solo lo piden las comprobaciones de sistema) y `sentence_transformers` (pase de texto v1). Propuesta de relanzamiento: D-242.
- Evidencia: [refresco §3](../evidencia/2026-09-25-refresco-cv2.5.md).

## H-271 · 2026-09-25 · [Refresco] Con el loader en marcha, un build de clústeres mete como clústeres de un listado los productos cargados después de los embeddings y los pares
- `build_clusters_v2` toma como universo todos los listados activos al correr (`clustering_v2/data.load_catalog`); los cargados después del vectorizador, `embed_titles` o `build_candidate_pairs` no tienen visual ni pares y salen con k = 1, `UNVERIFIED` y casi siempre candidatos.
- En `cv2.4-lab` (SQL 12:10): 12,421 de 35,147 clústeres PRODUCT son solo de productos de hoy; 15,229 candidatos `UNVERIFIED` (2,701 en `cv2.3`); 93.3 % de clústeres de un listado (85.3 % en `cv2.3`).
- El loader cargó 9,580 / 14,177 / 13,187 / 10,804 productos en las horas 08–11: entre el fin del vectorizador y el build entrarían del orden de 10,000 por hora de separación.
- Arreglo propuesto: `--created-before` (D-240, rama `fix/refresco-corte-catalogo`).
- Evidencia: [refresco §4](../evidencia/2026-09-25-refresco-cv2.5.md).

## H-272 · 2026-09-25 · [Refresco] El build de pares siempre se llama `rv2.1`: la procedencia de `pair_scores` no distingue un rebuild de otro
- `build_candidate_pairs` escribe `build_version` desde la constante `services/retrieval.BUILD_VERSION = "rv2.1"` y no tiene opción para cambiarla; `score_candidate_pairs --pairs-build` y `train_pair_scorer --pairs-build` tienen `rv2.1` por defecto.
- Tras un `--rebuild`, las filas de una versión del scorer que no se re-puntúe (p. ej. `ps1`) siguen con `pairs_build_version = 'rv2.1'` y el aviso de D-164/D-172 no salta aunque describan pares viejos.
- Evidencia: [refresco §5](../evidencia/2026-09-25-refresco-cv2.5.md).

## H-273 · 2026-09-25 · [Refresco] Paso 0 del refresco medido sobre 73,034 productos
- `normalize_products --only-missing`: 10,048 filas en 28 s (405 filas/s).
- `compute_image_hashes --only-missing`: 12,490 imágenes en 557 s (22.5 img/s), 25 errores de descarga; `--retry-errors`: 1,602 imágenes en 232 s, 31 recuperadas, 1,497 `http_403`.
- `canonicalize_concepts`: 653 s; 10,722 cadenas → 9,175 conceptos; 15,853 de 16,909 fichas con concepto.
- `build_supplier_groups --version sg-v1`: 4 s; 5,680 cuentas → 5,551 identidades, 110 grupos, 129 cuentas sobrantes.
- `propagate_concepts`: 1,622 s (bge-m3 1,536 s, 991 llamadas); de 59,158 productos sin ficha asigna 2,065 (3.5 %): 39,220 no tienen vecinos semilla ≥ 0.80 y 14,667 no llegan a 0.92. Con el catálogo ampliado la propagación por título cubre poco: los conceptos de los nuevos necesitan `extract_concepts`.
- Evidencia: [refresco §2](../evidencia/2026-09-25-refresco-cv2.5.md).

## H-274 · 2026-09-25 · [Refresco] La memoria comprometida de Windows se agota con el vectorizador en GPU y Docker/WSL: los pasos pesados no pueden correr a la vez
- 12:35: límite de memoria comprometida 61.3 GB (15.3 GB de RAM + archivo de paginación de 46 GB, ya en su tamaño máximo), 0.1 GB libres; suma de memoria privada de los procesos 51.4 GB. Mayores: `vmmemWSL` (Docker, PostgreSQL) 11.5 GB, vectorizador en GPU (venv de DropTools) 10.6 GB (reserva del runtime de CUDA; conjunto de trabajo 0.4 GB), `dwm` 2.2 GB, `llama-server` (bge-m3 de Ollama) 2.1 GB.
- Efecto: `embed_titles --only-missing --skip-bge` cae con `MemoryError` a los 8 s (al construir una lista de textos) y `compute_image_hashes` registra `MemoryError` sueltos en la lectura TLS (quedan como errores y se reintentan con `--retry-errors`).
- Consecuencia operativa: `embed_titles`, `build_candidate_pairs` y el clustering esperan a que el vectorizador se detenga; con la GPU del juez (qwen3:8b) y SigLIP a la vez tampoco cabrían.
- Evidencia: [refresco §3b](../evidencia/2026-09-25-refresco-cv2.5.md).

## H-217 · 2026-09-25 · La paginación profunda de Dropi devuelve 400 transitorios y el orden «aleatorio» repite ≈ 20 % de los ítems
- La pasada `deep` abortó a las 13:49 en `startData = 104,700` con HTTP 400 («Ha ocurrido un error interno. Error SQL desconocido [1001][9999]») tras 1,745 páginas: 75,467 productos únicos, 14,900 repetidos (≈ 20 %), 0×429, 0 re-logins. Una sonda 60 posiciones más adelante (104,760–105,000) respondió 200 con 4 páginas normales: el error es transitorio del servidor, no un tope de paginación.
- El orden «Aleatorio» del índice no es estable entre peticiones lejanas: la tasa de repetidos por página subió de 0 (primeras 300 páginas) a 13–17 de 60 hacia la página 1,700. Consecuencia: una sola pasada por offset cubre ≈ 75–80 % de los ítems del tramo recorrido; para el censo completo hacen falta pasadas adicionales (o una partición por palabra clave vía `DROPI_CATALOG_URL` con `search=`), y el conteo de proveedores por concepto debe leerse como cota inferior hasta entonces.
- Mejora pendiente en el modo `deep` (repo DropTools): reintentar el mismo offset ante 400 (hoy solo reintenta 429/401/403/red) antes de abortar.

## H-218 · 2026-09-25 · El vectorizador en modo daemon pierde memoria (≈ 2 GB/h) y acaba agotando la RAM
- Tras 5 h 50 min en GPU (12:33 → 18:23, ≈ 2,100 ciclos de 50 productos), el proceso tenía 10.9 GB de memoria privada (working set 0.5 GB: el resto paginado), la RAM libre del equipo era de 321 MB de 15.6 GB, los ciclos pasaron de 6 s a 13–21 s y aparecieron 23 `MemoryError` en lecturas SSL de las descargas (`raw_data/logs/vectorizer-20260925.log`, desde la línea 13,657). Las descargas seguían completándose, pero todo el equipo (loader, pasada del scraper, agentes) se ralentizó por el intercambio a disco.
- Remedio operativo: reiniciar el daemon cada ≈ 2 h (reanuda solo: toma los productos sin embedding); mejora pendiente: liberar buffers de imagen y `torch.cuda.empty_cache()` por ciclo, o limitar el daemon a N ciclos y relanzarlo desde un bucle externo.

## H-275 · 2026-09-25 · [Refresco] La espera del corte T = 15:00: el vectorizador no completa antes lo anterior al corte, y la foto de `cv2.5` queda con ≈ 6,700 listados solo texto
- Pendientes con `created_at < T`, fila en `product_images` y sin embedding `fp16-v1`: 41,928 (14:57) → 27,807 (16:12) → 9,295 (18:15) → 1,534 (19:30, plazo final). Descenso de 65–230/min: el vectorizador toma los pendientes por `product_id` ascendente (el de Dropi) y los productos anteriores y posteriores al corte están entremezclados.
- A las 19:31 (justo antes de los pares), de 106,964 listados vendibles anteriores a T: 99,965 con embedding visual, 1,451 con fotos y sin embedding, 5,548 sin ninguna fila en `product_images`; todos con embedding bge-m3. En el build (21:08): 100,233 con visual.
- Evidencia: [refresco §4](../evidencia/2026-09-25-refresco-cv2.5.md), `docs/evidencia/refresco/espera-corte.txt`.

## H-276 · 2026-09-25 · [Refresco] Pares a ≈ 145,000 productos: 8.1 millones en 18 min, y el enriquecimiento tarda 68 min por un `UPDATE` masivo
- `build_candidate_pairs --rebuild --chunk 1024` sobre 145,456 productos (136,701 con visual): 8,133,187 pares (7,587,298 entre proveedores), 1,093 s (cálculo 951 s: visual 254, MiniLM 177, bge 225, pHash 185; `COPY` 141.5 s); memoria privada máxima 6.59 GB. En la noche: 25,958 productos, 746,806 pares, 71.6 s. Los pares por producto pasan de 28.8 a 55.9.
- `enrich_candidate_pairs --visual-max-img --phash`: 4,104 s (42 s en la noche). `visual_max_img` calcula en 12.3 s y tarda 2,860 s en el `UPDATE candidate_pairs … FROM _cp_upd` de 7,468,140 filas; `phash_min_hamming` 1,241 s. La tabla pasa de 2.56 GB a 5.3 GB por las versiones muertas.
- Consecuencia: a 240k el enriquecimiento (≈ 2 h) es el paso más lento de la cadena; calcular ambas columnas antes del `COPY` de `build_candidate_pairs` lo evitaría (propuesta, D-246).
- Evidencia: [refresco §5](../evidencia/2026-09-25-refresco-cv2.5.md), `docs/evidencia/refresco/pairs-stats-cv2.5.json`.

## H-277 · 2026-09-25 · [Refresco] `cv2.5` (foto con corte, juez solo caché): 51,298 candidatos y 24,791 entregables; 27 % de los candidatos de `cv2.3` deja de serlo por el catálogo ampliado
- Universo 106,964 listados (π ≈ 0.45); 78,619 clústeres PRODUCT (79.2 % de un listado, 85.3 % en `cv2.3`), 17,658 familias; 842,129 pares siguen GRAY (juez: 99 veredictos cacheados aplicados, 460 obsoletos).
- Candidatos 16,961 → 51,298; entregables 9,182 → 24,791; candidatos `UNVERIFIED` 2,701 → 1,915.
- De los 16,961 candidatos de `cv2.3`, 4,578 dejan de serlo: 612 pasan a > 2 identidades (609 con listados cargados hoy en el clúster), 3,956 caen por la FDR con k ≤ 2 (P(S ≤ 2) media 0.934 → 0.512 con el mismo k; casi todos con unidades pendientes hacia listados de hoy), 10 REJECTED. 8 del top-10 v2 de `cv2.3` siguen entregables.
- Top-10 v2 de `cv2.5`: 10 listados de 1 identidad / 1 cuenta, P(S ≤ 2) 0.9994, VERIFIED, banda 5 (lipoblue boost, relojes Kairos / Joefox / Reward, smarth g force, cepillo sónico, hoverboard…).
- Evidencia: [refresco §7](../evidencia/2026-09-25-refresco-cv2.5.md).

## H-278 · 2026-09-25 · [Refresco] Dos informes no usan el scorer del build: `supplier_identity_report.py` puntúa con `ps1` obsoleto y `label_agreement_report.py` rotula los umbrales de `psb-v1`
- `scripts/supplier_identity_report.py` no tiene `--pair-scores-version` y usa la config por defecto (`pair_scores_version = ps1`); tras el rebuild de pares, las 701,545 filas de `ps1` describen los pares de la noche pero se llaman `rv2.1` como los nuevos (H-272), así que el aviso de procedencia no salta. Sus cifras absolutas en `cv2.5` (45,153 candidatos con identidades) no coinciden con el build escrito (51,298); la diferencia cuentas → identidades (+512) sí es comparable.
- `scripts/label_agreement_report.py --scorer-version ps2` compara con los umbrales de `SCORER_V1` (0.9 / 0.00378) y así lo escribe, no con `psb-v2` (0.50 / 0.005).
- Evidencia: [refresco §7.6](../evidencia/2026-09-25-refresco-cv2.5.md).

## H-279 · 2026-09-25 · [Refresco] A esta escala la BD crece 8.5 GB por build y quedan 16 GB de disco; los pasos pesados necesitan 6–7 GB de memoria cada uno
- BD `mse_dev`: 6.5 GB (19:31) → 15 GB (21:43): `candidate_pairs` 5.3 GB, `pair_decisions` 2.6 GB, `pair_scores` 2.3 GB, `winners_v2` 1.0 GB. Disco C: 16 GB libres (99 % usado).
- Memoria privada máxima por paso: pares 6.59 GB, enriquecimiento 2.89 GB, `ps2` 7.40 GB, clústeres 6.49 GB, ganadores 5.66 GB. Con el vectorizador (9–10.6 GB) y Docker/WSL (9.4–11.5 GB) la memoria comprometida se agota: `compute_image_hashes` cayó con `rc=139` a las 18:33 (reintento correcto) y Git Bash no podía crear procesos.
- A 240k: `candidate_pairs` ≈ 9 GB tras el enriquecimiento y ≈ 4 GB de `pair_decisions` por build; pasos de ≈ 11–12 GB que deben correr solos.
- Evidencia: [refresco §9](../evidencia/2026-09-25-refresco-cv2.5.md), `docs/evidencia/refresco/memoria-pasos.txt`.

<!-- agente-ingenieria: H-320 … H-329 (refresco 2; rama fix/refresco-2). Evidencia: docs/evidencia/2026-09-26-ingenieria-refresco-2.md -->

## H-320 · 2026-09-25 · [Ingeniería] Enriquecer en memoria antes del `COPY` da los mismos valores que el `UPDATE` y cuesta segundos
- Muestra de los primeros 20,000 productos vendibles de `mse_dev` (417,405 pares), escrita en tablas temporales
  (`scripts/bench_pairs_enrichment.py`): camino viejo `COPY` 6.3 s + `UPDATE visual_max_img` 17.1 s + `UPDATE
  phash_min_hamming` 12.5 s = 35.9 s; camino nuevo enriquecimiento en memoria 4.0 s + `COPY` 6.5 s = 10.5 s.
  **0 pares con valores distintos** entre las dos tablas. Con 5,000 productos (39,548 pares): 5.9 s frente a 1.1 s, 0
  discrepancias.
- La tabla temporal del camino viejo ocupa 364 MB frente a 138 MB (las versiones muertas del `UPDATE`, como los
  2.56 → 5.32 GB de `candidate_pairs` en H-276). Las tablas temporales no escriben WAL: el `UPDATE` medido es una cota
  inferior; en `candidate_pairs` costó ≈ 505 s por millón de pares (H-276) frente a ≈ 71 s aquí.
- Coste del enriquecimiento en memoria a 8.1 M pares: carga de `image_embeddings` ≈ 40 s + cálculo visual 12.3 s
  (medidos en H-276) + pHash ≈ 0.65 s por millón de pares.

## H-321 · 2026-09-25 · [Ingeniería] El kNN exacto gastaba 2/3 de su tiempo en un `argpartition` de un solo núcleo; en hilos por bloques de filas es 2–3× más rápido e idéntico
- Por bloque de consulta de 1024 filas contra 145,000 vectores: producto de matrices 0.44 s (d = 256), máscara 0.10 s,
  `_topk_rows` 1.74 s; `argpartition` sobre la fila entera construía además un índice int64 de 1.2 GB. Por trozos de
  64 filas en 8 hilos: 0.26 s (resultados idénticos).
- Carril visual sintético (d = 1152, `scripts/bench_knn_synthetic.py`): 277 → 130 s a 145k (el real de `cv2.5` fue
  254 s) y 1,227 → 378 s a 240k; MiniLM (d = 384) 729 → 237 s y bge (d = 1024) 828 → 368 s a 240k. pHash
  (`hash_pairs`, filtrando propietarios solo sobre los aciertos): 52.1 → 13.7 s con 100,000 hashes, mismos 199,869
  pares. Sobre datos reales (40,000 productos, misma foto) los pares, carriles, rangos y señales son idénticos.
- Las cifras sintéticas se midieron con la máquina cargada (vectorizador, loader, otros agentes) y varían ±30 % entre
  corridas.

## H-322 · 2026-09-25 · [Ingeniería] El `COPY` de `build_candidate_pairs` convertía todas las columnas a listas de Python a la vez: +2.2 GB al pico
- `raw_data/logs/refresco-mem-pairs.log` (build de `cv2.5`): memoria privada máxima 4.36 GB durante el cálculo y
  6.56 GB en cuanto empieza el `COPY` (19:48). `iter_rows` hacía `tolist()` de cada columna de 8.1 M pares.
- Arreglo: conversión por bloques de 200,000 filas (`ROW_BLOCK`); el orden y el contenido de las filas no cambian
  (prueba con bloques de 1, 2 y 10⁶). No medido a escala completa.

## H-323 · 2026-09-25 · [Ingeniería] `fetch_vectors` hacía que libpq guardara la tabla de embeddings entera; con la memoria agotada falla con «out of memory for query result»
- El cursor de cliente de psycopg recibe el resultado completo antes del primer `fetchmany` (≈ 0.7 GB con bge-m3 a
  160k filas) y además se copia a numpy. A las 22:26, con el vectorizador arrancando, `build_candidate_pairs` de una
  muestra cayó con `psycopg.DatabaseError: out of memory for query result` y luego con `WinError 10055`.
- Arreglo: cursor de servidor (`psycopg.ServerCursor`) dentro de una transacción; mismo resultado (pruebas de
  recuperación, clustering y scorer en verde).

## H-324 · 2026-09-25 · [Ingeniería] El vectorizador dejaba por ciclo su event loop cerrado y ≈ 2.6 transportes SSL como basura cíclica cuando hay descargas abortadas (una causa de H-218)
- Prueba de memoria sin GPU (`scripts/vectorizer_memory_probe.py`, venv de DropTools: Python 3.14.2, aiohttp 3.13.5;
  servidor HTTPS local en otro proceso con 3 % de respuestas más lentas que el timeout; generador falso; torch y
  transformers importados). Código de `desarrollo` (`asyncio.run` por ciclo): 10/20/30 event loops y 23/49/78
  `SSLProtocol` vivos a los ciclos 10/20/30, +31.8 MB en 30 ciclos (1.17 MB/ciclo); un `gc.collect()` final recoge
  2,521 objetos y 37.2 MB. Sin respuestas lentas no se acumula nada (60 ciclos: 0 loops, 0 transportes).
- Con un solo loop para el proceso: 1 loop y 2–3 transportes (los del último ciclo), 0.21 MB/ciclo; con además
  `gc.collect` + `torch.cuda.empty_cache` por ciclo: 0 objetos recogidos por ciclo después del primero, 0.06 MB/ciclo,
  0.14 s de GC por ciclo.
- Los `MemoryError` del log del vectorizador de la tarde (H-218) salen de lecturas SSL (`sslproto._do_read`).
- Evidencia: [ingeniería §3.2](../evidencia/2026-09-26-ingenieria-refresco-2.md).

## H-325 · 2026-09-25 · [Ingeniería] Priorizar lo anterior a un corte cuesta ≈ 16 ms por consulta con dos consultas `ORDER BY product_id LIMIT`
- `mse_dev` a las 22:47: 16,833 productos pendientes de embedding visual, 1,421 anteriores a T = 15:00. La consulta de
  siempre: 13.6 ms; la primera de las dos de `--prefer-created-before` (`AND created_at < T`): 15.9 ms; una sola con
  `ORDER BY (created_at < T) DESC, product_id`: 99.9 ms (lee 30,158 bloques de disco para ordenar todos los pendientes).
- La segunda consulta excluye los ya elegidos por id: los bloquea la misma transacción y `SKIP LOCKED` no salta filas
  propias.

## H-326 · 2026-09-25 · [Ingeniería] Durante la noche la memoria comprometida estuvo agotada: mediciones caídas con `MemoryError`, `WinError 10055` y «can't start new thread»
- Entre las 22:26 y las 23:15, con 0.3–1.2 GB de RAM libre y 1.5–5.7 GB comprometibles: `build_candidate_pairs` de una
  muestra cayó con `out of memory for query result` (H-323) y con `WinError 10055` (sin búfer para sockets); el
  servidor de la prueba de memoria del vectorizador murió con `MemoryError` y `can't start new thread`; una
  `gc.get_objects()` de la suite de pruebas completa dio `MemoryError`; importar torch tardó ≈ 8 min por el
  intercambio a disco.
- Mayores consumidores (Get-Process, 22:59): `vmmemWSL` 12.1 GB, el vectorizador 9.8 GB, un script de otro agente
  2.7 GB, otros 1.3 GB. Refuerza H-274 / H-279: los pasos pesados (pares, `ps2`, clústeres) deben correr solos.

## H-327 · 2026-09-25 · [Ingeniería] Con los umbrales de su build (`psb-v2`), el informe de acuerdo de `cv2.5` decide 173 pares en vez de 144
- `label_agreement_report.py --build cv2.5` (900 etiquetas CLAUDE a las 23:07; 729 con puntuación `ps2`):
  `psb-v2` (0.5 / 0.005, el del build): REJECT 130, GRAY 552, ACCEPT 47; 167/173 = 96.5 % de acuerdo binario.
  `psb-v1` (0.9 / 0.00378, lo que rotulaba antes): REJECT 103, GRAY 583, ACCEPT 43; 140/144 = 97.2 %.
- El informe dice ahora de dónde salen el scorer y los umbrales (`build_registry` de `cv2.5`: clústeres).

## H-328 · 2026-09-25 · [Ingeniería] El daemon del vectorizador arranca con ≈ 9.2 GB privados (runtime de CUDA y modelo, no fuga) y creció ≈ 0.8 GB/h netos en dientes de sierra
- Una muestra por minuto del proceso lanzado a las 22:22 (código de `desarrollo`): 9,313 MB a las 22:28, máximo 10,540 MB
  a las 23:27, 10,244 MB a las 23:37; 333 ciclos en ese tramo (≈ 2.8 MB por ciclo netos), con caídas de hasta 357 MB
  cuando el GC recoge; handles e hilos constantes. Descargas fallidas: 2.2 % en los últimos 200 ciclos.
- Solo importar torch con CUDA en ese venv son 2.07 GB privados; el resto de la base es la reserva de CUDA y el modelo
  (H-274: 10.6 GB privados con 0.4 GB de conjunto de trabajo a los 2 min). Las cifras de H-218 (10.9 GB tras 5 h 50 min)
  son sobre todo esa base.
- La prueba de H-324 explica ≈ 1.2 MB por ciclo con 15–20 % de descargas fallidas; el daemon crece más con muchos menos
  fallos: parte del crecimiento real (probablemente la inferencia en GPU, que no se pudo probar) queda sin explicar. De
  ahí `--max-cycles` y la memoria privada en el log de cada ciclo (D-294) para comprobarlo tras la fusión.
- Evidencia: [ingeniería §3.1](../evidencia/2026-09-26-ingenieria-refresco-2.md), `docs/evidencia/ingenieria-refresco-2/vectorizer-mem.csv`.
<!-- agente-arquitectura: H-310 … H-319 (auditoría 2 del pipeline con datos de cv2.5, rama docs/auditoria-pipeline-2). Evidencia: docs/evidencia/2026-09-25-auditoria-pipeline-2.md -->

## H-310 · 2026-09-25 · [Auditoría 2] Flujo del dato en `cv2.5`: el concepto no entra al emparejamiento y el 39 % de los candidatos se «verifica» sin mirar un par
- El concepto (fase 1) solo se usa para FAMILY (`clustering_v2/pipeline.py`, paso 7); bandas, juez, scorer y average-linkage no lo leen. En el universo de `cv2.5` (106,964 listados), 89,106 (83.3 %) no tienen `concept_key`; 6,731 (6.3 %) no tienen visual (5,257 sin galería, 1,474 con galería sin embedding); 693 no tienen ningún par con otro proveedor; 24,191 (22.6 %) solo tienen pares REJECT.
- Candidatos: 51,298, de ellos 47,478 (92.6 %) clústeres de un listado y 50,142 con k = 1 identidad. **20,200 (39 %) no tienen ningún par externo que no rechazara una regla**: `score_winners_v2` no carga los REJECT de regla (`band <> 'REJECT' OR band_initial = 'GRAY'`), así que quedan VERIFIED (18,638 con base `none`) o UNVERIFIED sin que nadie mire un par. 140,696 pares GRAY sin decidir tocan candidatos (Σ `p_same` 2,938).
- Con el prior del build (r 0.160, μ 0.304), el 84.3 % de los productos tiene un proveedor y el 93.2 % ≤ 2; en `cv2.5`, 74,346 de 78,619 clústeres (94.6 %) tienen ≤ 2 identidades: la regla ≤ 2 describe al producto típico y filtra poco.
- Evidencia: [flujo-cv2.5.md](../evidencia/auditoria-pipeline-2/flujo-cv2.5.md), [auditoría 2 §1](../evidencia/2026-09-25-auditoria-pipeline-2.md).

## H-311 · 2026-09-25 · [Auditoría 2] Un vecino visual de otro proveedor es el mismo producto el 4.5 % (0.78–0.85), 23 % (0.85–0.90), 45 % (0.90–0.93), 79 % (0.93–0.953) y 97 % (≥ 0.953) de las veces
- Cola `gray` b01–b03 (muestra uniforme por banda, 390 decididos): 10/223, 25/109, 20/44, 11/14; ≥ 0.953 de todas las colas: 28/29. Solo `b03` (pares de `cv2.5`): 11.6 %, 32.0 %, 47.8 %, 3/3.
- En la población: 57.3 % de los listados tiene ≥ 1 vecino de otro proveedor ≥ 0.85 y **45.3 % tiene ≥ 3** («2 de 3 se parecen»); mediana 1, p90 56; un listado medio tiene 14.4 vecinos en [0.85, 0.953), de los que ≈ 5.2 serían el mismo producto. El número de parecidos lo pone la densidad de la categoría, no la competencia.
- Evidencia: [vecinos-etiquetas.md](../evidencia/auditoria-pipeline-2/vecinos-etiquetas.md) §1, §4.

## H-312 · 2026-09-25 · [Auditoría 2] El contexto del vecindario separa «parecido» de «igual», pero fuera de muestra añade poco a visual + título
- Con visual ≥ 0.85: si cada uno es el vecino n.º 1 del otro, 31/37 = 83.8 % son el mismo producto; si el rango pasa de 50, 15/89 = 16.9 %. Con ≤ 2 vecinos ≥ 0.85 alrededor, 31/42 = 73.8 %; con > 30, 47/158 = 29.7 %. Visual ≥ 0.85 y gap ≥ 0.15: 31/33 = 93.9 %.
- AUC (visual ≥ 0.78, 705 pares): visual 0.810 → + título 0.853 → + vecindario 0.893 en CV 5 × 5; pero entrenando en b01–b02 y probando en `b03`: visual 0.797, + título 0.822, + título + vecindario 0.824, visual + vecindario 0.828 (`ps2` fuera de muestra 0.827). CSLS, gap, rango y SNN solos no ganan al coseno (0.791 / 0.782 / 0.780 / 0.740 frente a 0.813).
- Uno-a-uno por proveedor (el proveedor del vecino con varios listados cerca): 54.3 % frente a 36.6–43.9 %; separa poco.
- Evidencia: [vecinos-etiquetas.md](../evidencia/auditoria-pipeline-2/vecinos-etiquetas.md) §3; prueba b01–b02 → b03 en [auditoría 2 §2.3](../evidencia/2026-09-25-auditoria-pipeline-2.md).

## H-313 · 2026-09-25 · [Auditoría 2] El `concept_key` no sirve como llave de bloqueo: cubre el 16.7 % y está fragmentado (9,171 claves para 17,858 listados)
- 6,578 claves con un solo listado; mediana 1; 5,191 `tipo_objeto` distintos. Dejando uno fuera, los vecinos visuales ≥ 0.93 (≈ 80 % el mismo producto) aciertan el `concept_key` del producto el 18–23 %, el tipo el 37–42 % y el **dominio el 80–86 %**.
- En las etiquetas: con visual ≥ 0.90, compartir clave da 17/18 positivos (frente a 67/104 sin ella), pero de los 69 positivos con ficha en los dos lados 28 tienen claves distintas y 6 dominios distintos; en el modelo combinado el concepto no añade AUC (0.8936 → 0.8928).
- Evidencia: [concepto-vecindario.md](../evidencia/auditoria-pipeline-2/concepto-vecindario.md), [vecinos-etiquetas.md](../evidencia/auditoria-pipeline-2/vecinos-etiquetas.md) §2.

## H-314 · 2026-09-25 · [Auditoría 2] Duplicados perdidos junto a candidatos: el 29 % de los auditados tiene uno, ninguno pasa a ≥ 3 identidades y la mitad no son vecinos visuales
- 10,428 candidatos (20.3 %) tienen un vecino de otra identidad en otro clúster con visual ≥ 0.85; 2,259 (4.4 %) ≥ 0.90; 536 ≥ 0.93; en el top-100 del tester, 4 pares ≥ 0.85 y ninguno ≥ 0.90. Falsos ganadores esperados por esos vecinos (tasas de `gray`): 1,831 (3.6 %) frente a 1,406 (2.7 %) que estima el build.
- Prueba limpia con `b03` (etiquetado después del build): 35 de 122 candidatos auditados (29 %) tienen un duplicado SAME/VARIANT no fusionado, **0 pasan a ≥ 3 identidades** (todos de 1 a 2). De los 59 positivos de la cola `winners` (b01–b03), **31 (53 %) tienen visual < 0.85 o no tienen foto**.
- Consecuencia: para la cabeza de la lista, el riesgo no es el vecino visual sino el duplicado con otra foto, la cobertura (H-319) y las reglas de §H-317.
- Evidencia: [candidatos-vecinos.md](../evidencia/auditoria-pipeline-2/candidatos-vecinos.md) §1–§3.

## H-315 · 2026-09-25 · [Auditoría 2] El top-50 de la recuperación visual se llena en el 37 % de los listados
- De 100,233 listados con visual, 37,044 tienen la lista de 50 vecinos de otros proveedores llena; en 13,884 el 50.º vecino tiene coseno ≥ 0.85, en 4,429 ≥ 0.90 y en 1,309 ≥ 0.93: ahí un duplicado real a 0.88 solo entra si lo trae otro carril. En las etiquetas el efecto aún es pequeño: el rebuild a 145k dejó fuera 2 de 199 positivos (y 166 de 676 DIFFERENT).
- Evidencia: [flujo-cv2.5.md](../evidencia/auditoria-pipeline-2/flujo-cv2.5.md) §3, [vecinos-etiquetas.md](../evidencia/auditoria-pipeline-2/vecinos-etiquetas.md) §5.

## H-316 · 2026-09-25 · [Auditoría 2] Revisión visual de 20 entregables con vecino fuerte sin fusionar: 11 de 16 decididos son el mismo producto
- Muestra estratificada por `rank_v2` (8 GRAY ≥ 0.90, 4 ACCEPT sin fusionar, 8 `PRICE_GAP` ≥ 0.93), veredicto del agente con el protocolo del anotador (no guardado en `pair_labels`): 5 SAME, 6 VARIANT, 5 DIFFERENT, 4 UNSURE (dos fotos marcador, dos original frente a réplica). Por clase: GRAY 5/8, ACCEPT 2/3, `PRICE_GAP` 4/5. `p_same` de los positivos: 0.04–0.31 salvo dos.
- Entre los 20 primeros `PRICE_GAP` (≥ 0.93): 8 de 13 decididos positivos, casi todos paquetes (×3, ×5, ×10 cajas, ×12, docena).
- Evidencia: [revision-visual-ejemplos.csv](../evidencia/auditoria-pipeline-2/revision-visual-ejemplos.csv), [auditoría 2 §2.6](../evidencia/2026-09-25-auditoria-pipeline-2.md).

## H-317 · 2026-09-25 · [Auditoría 2] `PRICE_GAP` esconde paquetes y precios con un cero de más; 240 entregables tienen foto marcador
- Vecinos ≥ 0.90 de candidatos rechazados por `PRICE_GAP`: 1,312 pares; 357 (27 %) con señal de paquete o mayoreo en algún título, 98 con cociente de precios igual (± 40 %) a la cantidad de `title_signals`, 149 con cociente ≈ 10 sin señal de paquete. Ningún par etiquetado de `PRICE_GAP` tiene visual ≥ 0.90 (19 etiquetados con cociente < 0.25, todos DIFFERENT, 4 con visual ≥ 0.85): la precisión 32/32 de la regla no cubre esta zona.
- `image_duplicates.generic_main_image_products` marca 240 de 24,791 entregables (1.0 %; 0 en el top-100) con foto principal genérica («PRODUCTO PRIVADO», «imagen no disponible», logo de Shopify); la compuerta `sin_foto` no los ve y sus fotos generan vecinos ≥ 0.95 y aristas `PHASH` falsas (una en la muestra: `PHASH` con visual 1.000 entre dos «imagen no disponible»).
- Evidencia: [candidatos-vecinos.md](../evidencia/auditoria-pipeline-2/candidatos-vecinos.md) §2.2–§2.3.

## H-318 · 2026-09-25 · [Auditoría 2] El 70 % de las aristas ACCEPT queda entre dos clústeres; `VISUAL_TITLE` forma una componente de 13,612 listados
- 116,853 de 166,353 aristas ACCEPT entre proveedores unen clústeres distintos (`VISUAL_HIGH` 81.9 %, `VISUAL_TITLE` 70.7 %); el 85 % entre clústeres de varios miembros: el average-linkage con arista ausente = 0 exige casi cliques. Componente mayor: 13,612 listados con todas las aristas, 279 sin `VISUAL_TITLE`/`VISUAL_JACCARD`/`TEXT_ONLY`; en las 20 mayores, 2,699 puentes (1,569 `VISUAL_TITLE`).
- Un cierre transitivo sin control dejaría 133 candidatos (78 entregables) en componentes de ≥ 3 identidades; con solo aristas de alta precisión, 14 (9): para la lista ≤ 2 pesa poco; pesa en la pureza (0.777).
- Evidencia: [flujo-cv2.5.md](../evidencia/auditoria-pipeline-2/flujo-cv2.5.md) §4.1, [grafo-accept.md](../evidencia/auditoria-pipeline-2/grafo-accept.md).

## H-319 · 2026-09-25 · [Auditoría 2] Con π medido, la lista de candidatos cae de golpe entre π = 0.40 y 0.35; `cv2.5` está en π ≈ 0.44
- Prior reajustado (`stats.fit_prior` con π) y P(S ≤ 2) recalculado con las unidades guardadas (control con π = 1: diferencia media 1.3·10⁻⁵): P(S ≤ 2 | K̃ = 1) 0.999 / 0.967 / 0.933 / 0.918 / 0.900 y P(S ≤ 2 | K̃ = 2) 0.930 / 0.596 / 0.468 / 0.426 / 0.384 para π = 1 / 0.6 / 0.45 / 0.40 / 0.35; candidatos (cota superior) 53,057 / 48,849 / 46,093 / 41,454 / **0**. El top-100 del tester sigue entero hasta π = 0.40.
- El colapso es de la selección FDR (con P(S ≤ 2 | k = 1) ≤ 0.90 nadie cumple lfdr ≤ 0.10), no de los productos; la foto de `cv2.5` (π ≈ 0.44, H-280) está justo encima del borde. Cobertura de Chao–Jost sobre los k: 0.363; cobertura por proveedor (listados vistos / `products_count` de mayo–junio): p50 0.51.
- Evidencia: [cobertura-pi.md](../evidencia/auditoria-pipeline-2/cobertura-pi.md), [cobertura-pi-borde.md](../evidencia/auditoria-pipeline-2/cobertura-pi-borde.md).
<!-- agente-investigacion: H-280 … H-289 (revisión bibliográfica 05). Evidencia: docs/research/05-anexo-mediciones-2026-09-25.md -->

## H-280 · 2026-09-25 · [Investigación 05] El catálogo de Dropi tiene ≈ 243,000 productos y ≈ 7,180 cuentas de proveedor; el orden «aleatorio» es muestreo con reemplazo y una pasada completa cubre ≈ 63 %
- Captura–recaptura entre las dos pasadas `deep` (22:04, archivos de `raw_data/processed/`): run1 75,467 productos únicos, run2 103,603, en ambas 32,178 → Chapman **242,977 [241,307–244,646]**. Otros estimadores: `smoke` × run1 236,754 y `smoke` × run2 244,528 (muestra pequeña, ± 6–8 %); ocupación iid dentro de cada pasada 243,001 / 245,723; Schnabel sobre las últimas 300 páginas 242,556 / 248,028. El primer offset vacío daba 239,056 (H-214).
- Cuentas de proveedor: Chapman 7,179 [7,143–7,216], de las que 6,954 ya se vieron (96.9 %). Los proveedores están casi censados; los productos no: la unión de las dos pasadas cubre 60.5 % del catálogo.
- Consecuencias: una pasada completa por offset (≈ N avistamientos) cubre `1 − e^(−1)` ≈ 63 %, así que la segunda pasada desde 0 de D-186 dejará la cobertura acumulada en ≈ 86 %, no en ≈ 100 % (el «≈ 20 % de repetidos» de H-217 no es lo que queda fuera). El 90 % pide ≈ 560,000 avistamientos (≈ 27 h); un recorrido proveedor por proveedor da el 100 % con ≈ 9,700 peticiones (≈ 24 h).
- `cv2.5` se puntuó con π = 1.0 (`docs/evidencia/refresco/winners-cv2.5.json`, `prior.fit_params.pi`): sus P(S ≤ 2) describen la foto. Su universo (106,964 listados) es π ≈ 0.44 del catálogo.
- Supuestos: población cerrada y la misma probabilidad de aparición para todos; con heterogeneidad, N̂ es una cota inferior.
- Evidencia: [anexo de research 05 §A](../research/05-anexo-mediciones-2026-09-25.md).

## H-281 · 2026-09-25 · [Investigación 05] `private_product_inventories` (stock de usuarios distintos del proveedor) está en el 2.4 % de los productos y marca clústeres 2.3 veces más saturados
- En las pasadas `deep`: 3,581 de 147,382 productos (2.43 %), 2,514 usuarios distintos; en `products` de `mse_dev`, 3,840 de 161,364. El índice `v4/index` no trae ventas, vistas ni fecha de creación.
- En `cv2.5` (SQL de solo lectura), los 2,427 clústeres PRODUCT con algún miembro con inventario privado tienen 1.63 identidades de media frente a 1.27, y **12.0 % con ≥ 3 identidades frente a 5.2 %**. Son candidatos el 59.1 % (65.4 % en el resto) y entregables el 25.0 % (31.7 %): ≈ 600 entregables con inventario privado.
- Interpretación **no verificada con Dropi**: stock que un dropshipper compró o reservó para vender él, es decir, demanda revelada. La confusión por categoría no está descartada.
- Evidencia: [anexo de research 05 §B](../research/05-anexo-mediciones-2026-09-25.md).

## H-282 · 2026-09-25 · [Investigación 05] El Ollama del equipo (0.34.4) devuelve logprobs por token; no hay identificadores universales de producto
- `/api/generate` con `logprobs: true, top_logprobs: 3` devolvió la log-probabilidad del token elegido y de las alternativas (gemma3:4b, 3 tokens, `keep_alive: 0`). La función existe desde v0.12.11. La confianza del juez puede leerse del token en vez de pedirla verbalizada (H-020, H-092). Pendiente: con `format` (esquema JSON), ver si los logprobs son de antes o de después de la máscara de la gramática.
- `bar_code` y `external_code` están vacíos en los 161,783 productos activos, y `external_id` en los 147,382 de las pasadas: no hay GTIN ni código externo para supervisión distante (a diferencia del WDC Product Corpus o de Mercado Libre).
- Evidencia: [anexo de research 05 §C–§D](../research/05-anexo-mediciones-2026-09-25.md).

<!-- agente-experimentos: H-340 … H-349 (experimentos E1, E2, E5, E6, E7 de la revisión 05; rama exp/fusion-psf2). Evidencia: docs/evidencia/2026-09-26-experimentos-fusion-psf2.md -->

## H-340 · 2026-09-26 · [Experimentos] La fusión calibrada de reglas + `ps2` no mejora a `bands-v2vt + ps2` en `winners + intra`: `ps2` no ordena dentro de `VISUAL_TITLE`
- E1 sobre las 900 etiquetas CLAUDE (b01–b03), CV de 5 folds agrupada por componentes, `ps2` fuera de fold y umbral único elegido de forma anidada (precisión ≥ 95 % en el OOF interno).
- `winners + intra` (130 positivos): base `bands-v2vt + ps2 · psb-v2` **66/70 = 94.3 % [86–98], recobrado 50.8 %**; regresión logística (motivo de la regla + logit de `ps2`) 48/50 = 96.0 % [87–99], 36.9 %; con interacción logit × banda 51/53 = 96.2 %, 39.2 %; Dawid–Skene semisupervisado 54/57 = 94.7 %, 41.5 %; híbridos (reglas precisas de `bands-v2` + fusión para `VISUAL_TITLE` y GRAY) 94.9–95.0 %, 43.1–43.8 %, lo mismo que `bands-v2 + ps2` (55/58 = 94.8 %, 42.3 %). Con la precisión de la base, el mejor combinador recobra 43.1–48.5 % (curva OOF).
- Dentro de cada motivo, la AUC de `ps2` es 0.562 en `VISUAL_TITLE` (21 positivos / 8 DIFFERENT), 0.684 en `PHASH` y 0.755 en `GRAY_VISUAL`: la fuente «scorer» no separa los errores de la regla con más aceptaciones de `cv2.5` (101,068 pares), así que ninguna combinación con ella la corrige (confirma H-242 con 900 etiquetas).
- El juez no pudo ser fuente: 0 veredictos de `pair_judgments` sobre los 900 pares (136 en una muestra de 20,237 pares sin etiqueta). La identidad `sg-v1` empeora la AUC fuera de fold (0.868 → 0.849): su coeficiente va de −0.60 a +1.44 según el fold (36 de los 75 pares entre cuentas de una identidad en un mismo fold).
- Evidencia: [experimentos §4](../evidencia/2026-09-26-experimentos-fusion-psf2.md), `exp-fusion-psf2/e1-fusion.md`, `e1-curvas-pr.png`.

## H-341 · 2026-09-26 · [Experimentos] Precisión por regla de `bands-v2vt` con 900 etiquetas: `TITLE_EXACT` 33/33, `PHASH` 19/21, `VISUAL_TITLE` 21/29; `VISUAL_HIGH` tiene 2 etiquetas para 37,527 pares
- Reglas recalculadas sobre las señales con el catálogo al corte de `cv2.5` (661/661 coinciden con `band_initial`).
- ACCEPT: `TITLE_EXACT` 100 % [90–100] (las guardas de D-210 corrigen el 65.7 % de H-240), `PHASH` 90.5 % [71–97], `VISUAL_TITLE` 72.4 % [54–85]. GRAY: `GRAY_GENERIC_TITLE` 7/10 positivos (relojes plantilla, VARIANT), `GRAY_MODEL_CODE` 0/8, `GRAY_VISUAL` 104/491 = 21.2 % [18–25]. REJECT: 0/58 positivos en las colas de b01–b03.
- Población de `cv2.5` (muestra ponderada): `VISUAL_HIGH` 37,527 pares, `VISUAL_TITLE` 101,068, `TITLE_EXACT` 11,431, `PHASH` 8,124. `VISUAL_HIGH` y `VISUAL_JACCARD` siguen sin medir.
- Evidencia: `exp-fusion-psf2/e1-fusion.md` §1.

## H-342 · 2026-09-26 · [Experimentos] `p_same` de `ps2` subestima ≈ 3.4 veces los duplicados pendientes de la zona gris; un cambio de prior de +1.73 en logit lo calibra
- Muestra probabilística de etiquetas (colas `gray` + `random`, 379 pares con `p_same` fuera de fold, ponderados por estrato: 1,965,873 pares entre proveedores con visual [0.80, 0.95) y 5,621,425 fuera): tasa de positivos 6.8 %, `p` media de `ps2` 2.2 %.
- Fuera de fold (5 folds), ECE ponderado 0.046 → 0.009 con `σ(1.729 + logit p)` (Platt: a = 1.713, b = 0.995). Sin ponderar, ECE de `ps2` 0.093 frente a 0.042 de la LR de E1.
- Duplicados esperados entre los 842,129 pares GRAY de `cv2.5`: Σ p = 51,937 con `ps2`; 175,178 recalibrado (Dawid–Skene 103,000; LR 213,800). Coincide con H-332 (≈ 3.5×, prior de hoy 0.040 frente a 0.0205 de `ps2`); `psx1`/`ps2r` reentrenados con los pares de hoy dan π_T = 0.042 (visual).
- Consecuencia: la `q = p_same` de ganadores (D-148) cuenta de menos a los proveedores pendientes; los candidatos PENDING de `cv2.5` son optimistas.
- Evidencia: `exp-fusion-psf2/e1-recalibracion-q.md`, `e1-fusion.md` §5 y §7.

## H-343 · 2026-09-26 · [Experimentos] Con π medido la lista de ganadores se encoge poco (−5 % de candidatos con π = 0.75, −14 % con 0.44), pero desaparecen todos los candidatos de 2 proveedores; con la `q` recalibrada, −21 %
- E5 en versión ligera (posterior reconstruido desde `winners_v2.breakdown`; con π = 1 reproduce `cv2.5`: 51,298 candidatos y 24,791 entregables idénticos, |ΔP| ≤ 2.1e-4).
- Prior re-ajustado con π (lo que hace `--pi`): candidatos 51,298 → 50,016 (π 0.86) / 48,623 (0.75) / 47,028 (0.60) / 44,353 (0.44); entregables 24,791 → 24,084 / 23,271 / 22,405 / 20,997. P(S ≤ 2) de un clúster aislado de 1 proveedor: 0.9994 → 0.9948 / 0.9868 / 0.9672 / 0.9305. El prior está concentrado en S = 1 (r 0.16, μ 0.30), por eso no se repite el derrumbe de H-078.
- Los 1,156 candidatos de k = 2 bajan a 598 con π = 0.86 y a 0 con π ≤ 0.75. Los 100 primeros entregables siguen entregables con todo π; con π = 0.44 toda la cabeza cae en la misma banda de lfdr y el orden pasa a ser el del margen (un PENDING del puesto 14,357 sube al 1).
- Con `q` recalibrada (H-342): 40,533 candidatos y 19,053 entregables con π = 1; 37,648 / 17,517 con π = 0.75; 32,797 / 15,063 con π = 0.44.
- Evidencia: `exp-fusion-psf2/e5-pi-cv2.5-lite.md`, `e5-pi-qrecal-cv2.5-lite.md`.

## H-344 · 2026-09-26 · [Experimentos] Las features `psf-v2` (CSLS, k-ocurrencia, TF-IDF, frecuencia de `title_core`, códigos, ráfaga de pHash) no suben la AUC del scorer
- Receta de `ps2` sobre un subconjunto de 496,496 pares (todas las etiquetas y positivas libres; muestras de negativas y de la población), 5 folds sobre 1,091 etiquetas CLAUDE: AUC `ps2r` (`psf-v1`) 0.867, `psx1` (`psf-v1` + `psf-v2`) 0.865; ΔAUC −0.002 [−0.015, +0.012].
- En los 49 pares que aceptaban las reglas de `cv2.3`: 0.818 frente a 0.678 (+0.140 [+0.013, +0.266]), casi todo en `TITLE_EXACT` (ya resuelto por las guardas de `bands-v2`); en `VISUAL_TITLE` (reglas de `bands-v2vt`, 29 pares) 0.598 frente a 0.562 de `ps2`. A igual recobrado separa 3 falsos ACCEPT de `cv2.3` más y deja pasar 11–18 DIFFERENT más.
- Las features nuevas suman ≈ 5 % de la ganancia del modelo final (visual 0.539, `visual_max_img` 0.235, MiniLM 0.104 siguen mandando).
- Evidencia: `exp-fusion-psf2/e2-psf-v2.md`, `e2-psf-v2-extra.md`.

## H-345 · 2026-09-26 · [Experimentos] El tamaño del catálogo se mantiene en ≈ 243,200 con la primera pasada completa y la segunda empezada
- Chapman o1 × o2 (primera pasada antes y después de la reanudación): 243,202 [241,659–244,745]; con la segunda pasada (o3: 13,212 únicos en los offsets 0–15,720 a las 00:48): o1 × o3 243,743, o2 × o3 243,611; Schnabel sobre 4 ocasiones 243,221. Cuentas: 7,274 [7,239–7,309], vistas 7,132 (98.0 %).
- Unión vista 158,920 = 65.3 % del catálogo. π(`cv2.5`) = 107,119 / 243,202 = 0.440. La segunda pasada va a ≈ 330 páginas/h: a las 05:30 la cobertura acumulada rondará 77 %.
- La tercera ocasión independiente coincide con o1 × o2: sin señal de heterogeneidad por ahora (Chao M_h no se aplica con ocasiones tan desiguales).
- Evidencia: `exp-fusion-psf2/e6-captura-recaptura.md`.

## H-346 · 2026-09-26 · [Experimentos] Inventario privado en la lista del tester: 606 de 24,791 entregables de `cv2.5` (2.4 %), 3 en el top-100 y 9 en el top-500
- Réplica del anexo 05 §B: 2,425 clústeres con inventario privado, 12.0 % con ≥ 3 identidades frente a 5.2 %.
- Entregables con inventario privado por tramo de `rank_v2`: 3/100, 9/500, 20/1,000, 141/5,000; mediana 1 usuario y 114 unidades. El orden actual no los favorece ni los castiga.
- La exportación del tester lleva ahora `inventario_privado` (entradas, unidades, usuarios; clúster y representante), sin nombres: `docs/evidencia/tester/cv2.5-exp/`.
- Evidencia: `exp-fusion-psf2/e7-inventario-privado-cv2.5.md`.

## H-347 · 2026-09-26 · [Experimentos] En la cola `verif` (b04) la regla REJECT `LOW_SIGNAL` esconde duplicados de ganadores: 8 de los 13 positivos
- Prueba externa de E1 con b04 (362 pares alrededor del top-100 de `cv2.5`, 13 positivos): 8 positivos caen en `LOW_SIGNAL` (visual 0.68–0.78, título MiniLM 0.72–0.93: el mismo producto con otra foto), 4 en `GRAY_VISUAL` y 1 en `VISUAL_TITLE`. `bands-v2vt + ps2` deja 9 de los 13 en REJECT; la fusión, 6. En las colas de b01–b03 la misma regla tenía 0/58 positivos.
- Consecuencia: «VERIFIED» por reglas no descarta duplicados con foto distinta en los candidatos de cabeza; la cola `verif` (D-189) los encuentra. Coincide con H-350 del agente-verif (269 REJECT de «mismo título, otra foto» en la cabeza de `cv2.5`).
- Evidencia: `exp-fusion-psf2/e1-fusion.md` §4.2.
<!-- agente-skills: H-300 … H-309 (carpeta .claude/: skills, agentes y traspaso; rama docs/claude-skills). Evidencia: docs/evidencia/2026-09-25-claude-skills.md -->

## H-300 · 2026-09-25 · [Skills] La evidencia y los IDs del agente-scraper-profundo no llegaron a la bitácora de MSE
- La tabla de rangos le asigna H-230…H-239 / D-020…D-029 y enlaza `docs/evidencia/2026-09-25-scraper-deep.md`, que no
  existe; ni `hallazgos.md` ni `decisiones.md` tienen encabezados de ese rango. H-230 se citaba en `estado-actual.md`
  (versión de las 09:35) y sigue citado en `docs/evidencia/2026-09-25-sonda-dropi.md` §Lectura sin definirse.
- Lo que se sabe del modo `deep` está en el docstring de `deep_catalog.py` (DropTools, `feat/scraper-catalog-deep`,
  `9ff5796b`), en los logs `raw_data/logs/scraper-deep-smoke-*` y en la cronología de las 08:19; H-217 (orquestador)
  cubre el 400 y los repetidos.
- Mitigación: la skill `.claude/skills/mse-scraper-dropi` reúne la operación con esas fuentes. Pendiente: escribir la
  evidencia o corregir el enlace (`.claude/HANDOFF.md` §5).
- Evidencia: [lint](../evidencia/claude-skills/lint-2223.txt) (enlace roto `README.md:53`); `grep -rn "H-230" docs/`.

## H-301 · 2026-09-25 · [Skills] Las herramientas operativas del día vivían solo en el scratchpad de la sesión
- En el scratchpad de la sesión (21:50) estaban la consulta SQL por TCP (`q.py`, que leía el `.env` de otro worktree),
  el registro de tiempos (`run_step.sh`), el muestreo de memoria (`memwatch.ps1`), la espera del corte (`wait_T*.sh`,
  `pend_T.sql`), las hojas de control de calidad (`spotcheck_sheets.py`) y el brief del anotador
  (`brief-anotador-b02.md`); ninguno en git, con rutas de esa sesión. Se pierden al cerrarla.
- Ahora están versionados y generalizados en `.claude/skills/*/scripts/` y probados (evidencia §2).
- Evidencia: [evidencia §2](../evidencia/2026-09-25-claude-skills.md).

## H-302 · 2026-09-25 · [Skills] Una sonda con `SCRAPER_DEEP_START` crea una pasada nueva y reemplaza `state.json`
- `DeepCatalogRunner._init_state` (`deep_catalog.py`): con `SCRAPER_DEEP_START` crea un `DeepState(start=…)` nuevo
  (contadores, `started_at` y `pages_done` a cero); sin él reanuda si el estado no es `completo` y `start > 0`.
- La sonda de las 13:51 (`start=104760`, 4 páginas) terminó en `max_pages` en 105,000 y la corrida de las 13:53 reanudó
  desde ahí: funcionó porque la sonda acabó donde se quería seguir. Los 60 ítems de 104,700–104,759 no se pidieron en
  esa pasada. Desde entonces `state.json` (`started_at` 18:51 UTC, `pages_done`, `seen_total`) y el `total=` del log
  cuentan solo desde la sonda, y la deduplicación en memoria es por proceso.
- Consecuencia: la cobertura de una pasada se mide en `mse_dev`, no con los contadores del scraper; una sonda solo en el
  offset donde se va a reanudar (o copiando antes `state.json`).
- Evidencia: `raw_data/logs/scraper-deep-probe-104760.log` («SCRAPER_DEEP_START=104760 → pasada nueva desde ese
  offset»), [entorno-2217.txt](../evidencia/claude-skills/entorno-2217.txt).

## H-303 · 2026-09-25 · [Skills] «No hay pendientes» del vectorizador no significa cero pendientes en SQL
- `workers/vectorizer.py`: tras `VECTORIZER_MAX_FAILS` (3) intentos sin imágenes válidas, el producto entra en una
  lista de saltos **en memoria** que `_fetch_pending_products` excluye. A las 19:35 la lista tenía 1,695 productos y el
  log dijo «No hay pendientes»; la consulta de la espera del corte seguía contando 1,534 anteriores a T (H-275) y
  1,469 a las 21:57.
- La lista se pierde en cada reinicio (ventanas de 90 min, D-186): esos productos se reintentan 3 veces por ventana.
- Consecuencia: el criterio de espera es «No hay pendientes» o el plazo, no cero en SQL; la consulta de pendientes
  debería excluir los productos cuyas imágenes fallan en `image_hashes` si se quiere un cero alcanzable.
- Evidencia: `raw_data/logs/vectorizer-20260925.log` (19:35:29 «marcados skip (total en memoria: 1695)», 19:35:52 «No
  hay pendientes»), [foto-bd-2155.txt](../evidencia/claude-skills/foto-bd-2155.txt).

## H-304 · 2026-09-25 · [Skills] El modelo `ps1` no está en disco: solo existe `models/pair_scorer/ps2`
- `ls C:/Users/guerr/Documents/*/models/pair_scorer/*` (22:17) devuelve solo
  `market-saturation-engine/models/pair_scorer/ps2`. `ps1` se entrenó la noche del 24 en un worktree ya borrado; sus
  701,545 filas de `pair_scores` describen los pares de la noche (H-272).
- Consecuencia: `score_candidate_pairs --version ps1` y los builds con `--scorer-version ps1` sobre los pares nuevos
  exigen reentrenarlo (`train_pair_scorer --version ps1`; reproducibilidad no verificada); la recomendación de
  «mantener `ps1` para auditar» (evidencia de calibración §7.3) no se puede cumplir sin eso. Los artefactos de `ps3`…
  deben copiarse al checkout principal antes de borrar un worktree.
- Evidencia: [entorno-2217.txt](../evidencia/claude-skills/entorno-2217.txt).

## H-305 · 2026-09-25 · [Skills] Las filas de `product_images` con el dominio de relleno bajan solas y todas son anteriores al arreglo
- 21:55: 18,872 filas con `https://cdn.example.com/`; 21:58: 18,782 filas de 18,684 productos, **todas** de productos
  con `created_at` anterior a las 10:33 (arreglo del loader, D-184) y ninguna posterior. A las 10:26 eran 31,925 (H-216).
- La bajada es coherente con el upsert del loader (`ON CONFLICT … DO UPDATE SET url`) al recargar productos que la
  pasada `deep` vuelve a ver, ya con `IMAGE_CDN_BASE`; no se midió producto a producto.
- Consecuencia: el `UPDATE` de D-184 sigue siendo opcional (los lectores resuelven el relleno) y cada vez afecta a menos
  filas.
- Evidencia: [foto-bd-2155.txt](../evidencia/claude-skills/foto-bd-2155.txt).

## H-230 · 2026-09-25 · Tamaño y comportamiento del catálogo de Dropi según el modo `deep` (referencia que faltaba, H-300)
- Sondeo del agente-scraper-profundo: primer offset vacío ≈ 281,280 → ≈ 239,000 productos; captura–recaptura entre pasadas (H-280): ≈ 243,000 productos y ≈ 7,180 cuentas de proveedor. Dropi devuelve `count: null` en `v4/index` con o sin `no_count`.
- Una pasada por offset con esperas de 2–4 s tarda ≈ 14 h de reloj (hoy: 08:23 → ≈ 23:10 con una interrupción) y no da ningún 429 (≈ 12 peticiones/min frente a un límite de 50 por ventana). Evidencia completa: `docs/evidencia/2026-09-25-scraper-deep.md`.

## H-219 · 2026-09-25 · La RAM del equipo (15.6 GB) es el cuello de botella nocturno: la VM de Docker/WSL retiene ≈ 12 GB que no devuelve a Windows
- A las 23:55, con el vectorizador detenido, Windows tenía 200–340 MB disponibles (`AvailableMBytes`) y 44 GB comprometidos de 62; `vmmemWSL` mantiene 12 GB de memoria privada aunque dentro de la VM `free -m` muestra 9.6 GB libres de 11.9 (tras `echo 3 > /proc/sys/vm/drop_caches`, que no cambió nada en el host). Consecuencias hoy: el navegador de la pasada `deep` se cerró (23:09), mediciones de agentes cayeron con `MemoryError`, los pasos de pares/enriquecimiento paginaron y el vectorizador fue 2–3 veces más lento.
- Causa probable: WSL2 no devuelve memoria al host sin `autoMemoryReclaim` (o `memory=` acotado) en `%USERPROFILE%\.wslconfig`, que solo se aplica tras `wsl --shutdown` (reinicia Docker y la BD: decisión del dueño, no se hizo de noche).
- Medida operativa: un solo proceso pesado a la vez (scraper ↔ vectorizador ↔ builds ↔ agentes de análisis), esperas por `AvailableMBytes` (no por `FreePhysicalMemory`, que casi nunca sube), y para la mañana pedir al dueño `.wslconfig` con `[wsl2] memory=8GB` y `autoMemoryReclaim=gradual`.
<!-- agente-verif: H-350 … H-359 (cola verif y base de verificación claude, rama feat/verif-queue). Evidencia: docs/evidencia/2026-09-26-verif-queue.md -->

## H-350 · 2026-09-25 · [verif] La cabeza de `cv2.5` casi no tiene dudas visuales: 44 GRAY, 269 REJECT de «mismo título, otra foto» y 44 de los 100 candidatos sin nada que revisar
- Lote `b04` (cola `verif`, top-100 entregables por `rank_v2`): 362 pares de 56 candidatos, `verif:top` 325 (REJECT 281, GRAY 44) y `verif:text` 37; motivos `LOW_SIGNAL` 196, `PRICE_GAP` 68, `GRAY_VISUAL` 43, `SCORER_REJECT` 14. De los 281 REJECT, 269 entran por título MiniLM ≥ 0.85 con visual < 0.85; 631 pares `verif:top` posibles, el tope de 12 por candidato deja 325 (16 candidatos recortados).
- Los 44 GRAY pendientes de otra identidad del top-100 están todos en el lote: 18 candidatos PENDING quedan con todos sus GRAY en manos del anotador.
- 44 candidatos (VERIFIED en `cv2.5`, base `none` o `scorer`) no tienen ningún par pendiente, REJECT fuerte ni vecino bge ≥ 0.80 sin par visual: seguirán VERIFIED · `none`; lo que les falta es cobertura (π), no pares.
- Evidencia: [b04-informe.md](../evidencia/verif-queue/b04-informe.md), [manifiesto](../evidencia/etiquetas-claude/batches/b04/manifest.md), [verif-queue §2–§3](../evidencia/2026-09-26-verif-queue.md).

## H-351 · 2026-09-25 · [verif] Las etiquetas importadas después de un build no llegan a sus ganadores: 145 candidatos de `cv2.5` tienen pares ya etiquetados que el build dejó sin decidir
- `pair_decisions` de `cv2.5` es anterior a `b03`; `score_winners_v2` (hasta `wv2.3`) solo leía las razones `HUMAN_*` del build. Cota (sin filtrar por identidad): 145 candidatos con algún par sin decidir que ya tiene etiqueta decisiva HUMAN/CLAUDE, 62 PENDING con **todos** sus GRAY etiquetados, 36 con algún SAME/VARIANT. En el top-100: 1 (rango 26, PENDING por 2 GRAY que `b03` etiquetó DIFFERENT).
- `wv2.4` superpone las etiquetas al puntuar (`label_overlay`, D-321).
- Evidencia: [SQL](../evidencia/verif-queue/etiquetas-no-aplicadas-cv2.5.sql), [salida](../evidencia/verif-queue/etiquetas-no-aplicadas-cv2.5.txt).

## H-352 · 2026-09-25 · [verif] El kNN exacto de títulos con bge-m3 tarda ≈ 7 min para 109 listados: los vectores van a TOAST
- `pg_column_size`: `emb_bge` 4,100 B, `emb_minilm` 1,544 B (2,000 filas). Sin índice vectorial, el producto cartesiano de 109 miembros × 135,489 títulos tardó ≈ 437 s con bge (etapa `verif` 439.8 s, de ellos 2.8 s los pares de decisiones) y 55.3 s con MiniLM; MiniLM ≥ 0.80 da 3,121 vecinos frente a 239 de bge (umbrales no comparables). Medido con 0.1–1.2 GB de RAM libre.
- Consecuencia: la API sirve `verif` con `text_k = 0` por defecto; los vecinos de texto salen del script. Propuesta (no hecha): índice HNSW sobre `emb_bge` o prefiltro MiniLM + coseno bge exacto.
- Evidencia: [verif-queue §4](../evidencia/2026-09-26-verif-queue.md), `scripts/analysis/verif_knn_timing.py`.


<!-- agente-ps3: H-330 … H-336 (scorer ps3 con las 900 etiquetas CLAUDE, umbrales psb-v3; checkout principal, sin cambios de código). Evidencia: docs/evidencia/2026-09-26-scorer-ps3.md -->

## H-330 · 2026-09-26 · [Scorer] Sobre los pares de hoy el scorer se entrena con 105,982 etiquetas: las CLAUDE pesan el 0.7 % y el prior de las reglas se duplica
- `train_pair_scorer` sobre `rv2.1` de las 19:47 (8,133,187 pares): 105,982 filas (43,165 positivas; `pos_title` 32,800, `pos_phash` 14,015, `neg_clear` 43,165, `neg_same_cat` 19,061) frente a 5,549 en `ps2`. Las 707 filas CLAUDE decisivas son el 0.7 % (10.5 % en `ps2`). π_L 0.407 (0.283 en `ps2`); π_T por ancla de reglas 0.0402 con foto / 0.0217 sin foto (0.0205 / 0.0088 en `ps2`).
- 171 de las 900 etiquetas CLAUDE (109 de b01, 62 de b02) ya no están en `candidate_pairs` tras el rebuild: sin features, no entran en `ps3` ni en su evaluación (quedan 729: 197 positivas, 510 DIFFERENT, 22 UNSURE).
- Evidencia: [scorer-ps3 §2](../evidencia/2026-09-26-scorer-ps3.md), [manifest-ps3.json](../evidencia/pair-scorer/manifest-ps3.json).

## H-331 · 2026-09-26 · [Scorer] `ps3` no discrimina mejor que `ps2`: con `psf-v1` las etiquetas CLAUDE no separan, y con más peso empeora
- Validación cruzada de 5 folds por par sobre los 729 pares CLAUDE con features (el scorer completo se entrena sin ninguna fila de los pares de prueba): AUC `libre` 0.835, `ps2proto-w1` (solo b01+b02) 0.826, `ps3-w1` 0.823, `ps3-w3` 0.818, `ps3-w10` 0.799, `ps3-w20` 0.785; `ps2` guardado 0.868, pero dentro de muestra en b01/b02 (0.918 / 0.909).
- En b03, fuera de muestra para todos: `ps2` 0.821, `ps3-w1` 0.815 (Δ −0.006, IC 95 % [−0.043, +0.025]); recobrado con ≤ 1 DIFFERENT aceptado 29 frente a 28 de 104. Añadir b03 no mueve nada: `ps3-w1` − `ps2proto-w1` = −0.002 [−0.015, +0.010].
- A peso 20 el recobrado a p ≥ 0.50 sube a 49 % con 46 falsos ACCEPT (precisión 67.8 %): el peso aprende la mezcla de las colas, no a separar (como H-244 con 600 etiquetas).
- Evidencia: [scorer-ps3 §3](../evidencia/2026-09-26-scorer-ps3.md), [scorer-cv-ps3.md](../evidencia/scorer-ps3/scorer-cv-ps3.md) §1.

## H-332 · 2026-09-26 · [Scorer] `ps2` guardado subestima P(mismo) unas 3.5 veces sobre los pares de hoy; un scorer reentrenado sobre ellos queda cerca de la diagonal
- Muestra probabilística (colas `gray` + `random`, 321 pares decididos, 20.9 % positivos): p medio `ps2` 0.060 frente a `ps3-w1` 0.193; en el tramo [0.2, 0.5) son positivos el 70 % (23/33) con `ps2` y el 41 % (40/98) con `ps3-w1`; en [0.05, 0.2), 42 % frente a 10 %.
- Causa: el prior de `ps2` se ancló en la población de la noche (π_T 0.0205) y `score_candidate_pairs` lo aplica sin recalcular a los pares de hoy, donde el ancla es 0.0402. Suma de p sobre los 7,587,298 pares entre proveedores: 192,847 (`ps2`) frente a 528,016 (`ps3`).
- Consecuencia: la `q = p_same` de ganadores (D-148) con `ps2` infravalora todavía más los proveedores pendientes; H-243 se agrava con el catálogo ampliado.
- Evidencia: [scorer-ps3 §3 y §7](../evidencia/2026-09-26-scorer-ps3.md).

## H-333 · 2026-09-26 · [Scorer] Ningún umbral seguro del scorer resuelve los 41 positivos de b03 que siguen GRAY en `cv2.5`
- `ps3-w1` fuera de fold: p máximo 0.522. Con `psb-v3` (ACCEPT 0.55) 0/41 pasan a ACCEPT y 0 se rechazan (sí se rechazan 17 de los 123 DIFFERENT GRAY de ese lote); con 0.50, 3/41 pero 5 de 510 DIFFERENT aceptados (FPR 0.98 %); con 0.30, 16/41 y 14 de los 123 DIFFERENT.
- Son relojes con título plantilla («RELOJ PARA HOMBRE bizel» contra cinco relojes distintos), variantes de tamaño (Shilajit 30 / 60 und) y genéricos con títulos distintos: necesitan juez, etiquetas o features nuevas (D-216), no un umbral.
- Evidencia: [scorer-ps3 §6](../evidencia/2026-09-26-scorer-ps3.md), lista por par en [scorer-cv-ps3.md](../evidencia/scorer-ps3/scorer-cv-ps3.md) §5.

## H-334 · 2026-09-26 · [Scorer] La CV interna de `train_pair_scorer` degenera con los pares de hoy: un fold se queda con el 87 % de las etiquetas
- `train.assign_folds` agrupa por componentes conexas del grafo de pares etiquetados; con 105,982 filas sobre 72,350 productos hay una componente gigante y los folds quedan 91,746 / 3,559 / 3,559 / 3,559 / 3,559 (en `ps2`, 1,110 × 5).
- Efecto: el OOF interno (isotónica, `bands.accept_eval`, `reject_below_fnr`, `oof.csv`) de la mayoría de filas sale de un modelo entrenado con el 13 % de los datos. En el `oof.csv` de `ps3`, los 162 negativos duros con p ≥ 0.7 están todos en el fold gigante (156 `neg_same_cat`); el FPR en negativos duros a 0.90 es 0.82 % (0.04 % en `ps2`). La CV externa sobre CLAUDE (folds de 146 pares) sí está bien partida, pero cada modelo de fold arrastra la misma isotónica.
- Afecta a cualquier reentreno sobre ≥ 8 M pares (también sobre `rv2.2`).
- Evidencia: [scorer-ps3 §4](../evidencia/2026-09-26-scorer-ps3.md), `run-train-ps3.log` (línea `folds`), [scorer-cv-ps3.md](../evidencia/scorer-ps3/scorer-cv-ps3.md) §3.

## H-335 · 2026-09-26 · [Scorer] Con la memoria comprometida al límite, cargar 8.1 M pares con cursor de cliente falla (WinError 10055) y las consolidaciones de pandas se quedan sin memoria
- Memoria comprometida 55–60 GB de 61.3 GB durante toda la sesión (VM de Docker ≈ 12 GB, vectorizador ≈ 9.6 GB y los procesos de los demás agentes). Ocho corridas de la CV fallaron: cinco por `numpy` sin memoria (arrays de 29–589 MB en la máscara de reglas y al consolidar los frames), dos por `WinError 10055` en `load_pair_frame` (libpq recibe las 8.1 M filas de golpe) y una por un error del script.
- Se resolvió en el script de evidencia sin tocar la aplicación: cursor de servidor con el mismo SQL, columnas en `np.memmap` de solo lectura (no cuentan contra la memoria comprometida), `build_features` por bloques de 1 M filas (idéntico al original en 250,000 filas, comprobado en cada corrida), ancla de reglas calculada una vez y reintento ante `MemoryError`. Así corrieron los 30 folds, el modelo final y la puntuación en memoria.
- Evidencia: [scorer-ps3 §9](../evidencia/2026-09-26-scorer-ps3.md), `raw_data/ps3_cv/run-cv-1…8-*.log`.

## H-336 · 2026-09-26 · [Scorer] El conjunto de etiquetas libres cambia entre corridas separadas por minutos; las features de los pares CLAUDE, no
- `libre`, fold 0: 105,159 etiquetas a las 22:48 y 105,160 a las 23:12 (la BD sigue cambiando con el loader y los otros procesos); por eso la reanudación por firma de los folds no se aplicó y se reentrenaron los 20.
- Las features de los 729 pares CLAUDE no cambiaron entre la CV (23:25) y la procedencia del modelo final (23:52): 0 `features_hash` distintos. El manifiesto de `ps3` guarda `features_hash` de sus 105,982 filas de entrenamiento para comparar reentrenos.
- Evidencia: [scorer-ps3 §8–§9](../evidencia/2026-09-26-scorer-ps3.md).

<!-- agente-bandas: H-360 … H-369 (bands-v3 y ranking-v2m; rama feat/bands-v3). Evidencia: docs/evidencia/2026-09-26-bands-v3.md -->

## H-360 · 2026-09-26 · [Bandas] Las 900 etiquetas CLAUDE casi no ven `bands-v3`: 0 falsos ACCEPT nuevos, un solo par cambia
- Medida sin circularidad (reglas sin etiquetas ni juez; `ps2 · psb-v2` fuera de fold en b01–b02, guardado en b03): `bands-v2vt` y
  `bands-v3` dan 80 correctos / 10 falsos (88.9 % [81–94]), recobrado 40.2 %, 6 positivos en REJECT; GRAY 524 → 525. Por lote,
  b03 (prueba limpia) 43/4 en las dos.
- Ningún par etiquetado de `PRICE_GAP` tiene la misma foto (visual ≥ 0.93 o pHash ≤ 2; ya H-317 vio que ninguno supera 0.90) y
  solo 4 de las 900 tenían foto marcador (corrida de las 23:55): el único que cambia es un UNSURE (`PHASH` entre el banner «PRIV Multishop» y «SuperMagnesio x 2»)
  que pasa de ACCEPT a GRAY. El rescate de paquetes solo se mide en la revisión visual de la auditoría (8/8 a GRAY, 0/5
  DIFFERENT) y en la población.
- Evidencia: [informe §1–§2](../evidencia/bands-v3/informe-bands-v3.md), [evidencia §3–§4](../evidencia/2026-09-26-bands-v3.md).

## H-361 · 2026-09-26 · [Bandas] La detección de foto genérica de la cola de revisión marca miniaturas reales y fotos con nombre de plantilla
- Revisión a ojo por motivo sobre el universo de `cv2.5` ([CSV](../evidencia/bands-v3/revision-fotos-marcador.csv)): archivo
  < 3 KB → **8 de 10 fotos reales** (miniaturas webp de 452–2,951 B); nombre con «logo» → **9 de 32 fotos reales** (plantillas de
  Canva «… Initial Font Logo», «Logotipo cereza kawaii»; «product_2048_shopify.png»); pHash exacto en ≥ 6 productos con títulos
  incoherentes → 31 de 31 vistos son marcadores (logo de un mayorista de perfumes en decenas de listados, «PRODUCTO PRIVADO»,
  tabla de medidas de lienzos), pero 3 lienzos marcados así eran fotos reales con el hash desalineado (H-365); nombre con
  «privado» → 9/9 banners.
- Detección de `bands-v3`/`ranking-v2m`: sin la regla de 3 KB (se usa pHash plano), «logo»/«shopify» solo si el nombre no dice
  nada más o la foto es la principal de ≥ 2 listados, 3 pHash conocidos (banners «PRODUCTO PRIVADO · Mercado Corato», «IMAGEN NO
  DISPONIBLE»), sin fiarse de un hash desalineado (H-365). En el universo de `cv2.5`: 785 listados (con la regla de la cola, 1,192). Falso positivo conocido: una foto oscura con pHash plano.
- Evidencia: [evidencia §2](../evidencia/2026-09-26-bands-v3.md).

## H-362 · 2026-09-26 · [Bandas] En `cv2.5` 601 `PRICE_GAP` son la misma foto con paquete o un cero de más; el scorer aceptaría 20 y no es fiable ahí
- De 632,851 `PRICE_GAP`, 2,930 tienen la misma foto (visual ≥ 0.93 o pHash ≤ 2); `bands-v3` pasa **601** a GRAY (325 por palabra
  de paquete, 211 por cociente 8–12, 65 por las dos); 383 más cumplirían pero tienen foto marcador. Con `ps2`: 30 `SCORER_REJECT`,
  571 GRAY, 0 veredictos del juez en caché.
- Sin bloqueo, `ps2 · psb-v2` aceptaría 20 (p ≥ 0.5). A ojo ([CSV](../evidencia/bands-v3/revision-rescatados-p-alto.csv)): 15
  mismo producto (un cero de más, x5, x6, 4 und, x3), 1 distinto (zapateros de otro diseño), 4 UNSURE (Ariana Grande Cloud a
  449,900 frente a 48,000–52,000, tres veces: original frente a réplica; un libro pack x3) y, en una corrida anterior, 2 cajas
  sorpresa de otro nivel con «01 Caja»/«03 Caja» leídos como cantidad (corregido). Sin etiquetas en la zona, el scorer no decide
  ACCEPT ahí (`pack_price_blocks_scorer`).
- Contacto con la lista: 66 candidatos (19 entregables, 0 del top-100) ganan un duplicado pendiente GRAY; ninguno se fusiona.
- Evidencia: [evidencia §5.1](../evidencia/2026-09-26-bands-v3.md).

## H-363 · 2026-09-26 · [Bandas] 2,050 aristas `PHASH`/`VISUAL_HIGH` de `cv2.5` unen fotos marcador; las de un solo lado también son banner contra banner
- De 45,651 aristas ACCEPT de reglas `PHASH`/`VISUAL_HIGH` entre proveedores, 2,050 tienen una foto principal marcador
  (`VISUAL_HIGH` 1,727, `PHASH` 323), más 2 `SCORER_ACCEPT`: **1,912 con marcador en los dos lados** y 138 en uno (en 123 el
  lado marcador tiene una sola foto). Muestra a ojo de 12 de las de un lado ([CSV](../evidencia/bands-v3/marcador-un-lado.csv)):
  12/12 banner contra banner (sellos «PRIVADO», «PRIVATE & CONFIDENTIAL», cuadros negros) → la detección tiene recobrado
  incompleto; la guarda no quita aristas buenas en la muestra.
- 54 clústeres de `cv2.5` contienen una de esas aristas (14 candidatos, 8 entregables); 10 tienen ≥ 3 identidades y pueden
  partirse sin ellas. Por tipo de regla con texto (sin guarda): `VISUAL_TITLE` 110, `TITLE_EXACT` 31, `TEXT_ONLY` 5.
- Evidencia: [evidencia §5.2](../evidencia/2026-09-26-bands-v3.md), [marcador-lados.txt](../evidencia/bands-v3/marcador-lados.txt).

## H-364 · 2026-09-26 · [Bandas] 204 entregables de `cv2.5` solo tienen fotos marcador (0 en el top-100)
- Con la compuerta de `ranking-v2m` en memoria sobre los 24,791 entregables (listados de hoy): 211 tienen algún listado con foto
  principal marcador, 208 el representativo y **204** no tienen ninguna foto válida → saldrían de la lista; ninguno en el
  top-100 (el primero, `rank_v2` 242). La auditoría contó 240 con la regla H-152 (con archivos pequeños).
- Evidencia: [evidencia §5.3](../evidencia/2026-09-26-bands-v3.md), [informe §4](../evidencia/bands-v3/informe-bands-v3.md).

## H-365 · 2026-09-26 · [Bandas] `image_hashes` queda desalineado de `product_images.url`: 4,043 productos con la misma URL y pHash distintos
- La foto principal de lienzos «PAISAJE-MAR-06.png» tiene en `image_hashes` el pHash de la tabla de medidas «MEDIDAD 5 PIEZAS»; la
  misma URL está en la posición 2 con otro pHash. En el catálogo, 4,043 productos tienen una URL repetida en su galería con pHash
  distintos (SQL en la evidencia §8, 00:05). Causa probable: el loader hace upsert de `product_images.url` por
  `(product_id, position)` y la fila de `image_hashes` (por `image_id`) no se invalida al cambiar la URL. Es una cota inferior
  (una URL cambiada sin repetirse no se detecta) y afecta también a `phash_min_hamming` de los pares.
- `placeholder_main_images` no usa el hash de la foto principal en ese caso. Sin corregir el loader ni los pares (fuera de alcance).
- Nota operativa: a las 23:00, con 273 MB libres y ≈ 90,000 páginas/s, `docker exec … psql` no respondió en 15 min; psycopg directo
  al puerto 5434 respondía en milisegundos.
- Evidencia: [evidencia §2 y §7](../evidencia/2026-09-26-bands-v3.md).

<!-- agente-refresco-manana: H-370 … H-379 (cadena completa de la mañana del 2026-09-26, build cv2.7; checkout principal, sin cambios de código). Evidencia: docs/evidencia/2026-09-26-refresco-cv2.7.md -->

## H-370 · 2026-09-26 · [Refresco] La cadena completa a 181k productos tarda 3 h 22 min con 60 min de juez; con el enriquecimiento dentro, los pares ya no son el cuello
- Medido de 02:37 a 05:59 (corte T 23:45, universo de 167,740 listados): higiene 69 s (45,813 filas); hashes 2,262 s (42,502 imágenes, 18.8 img/s); títulos 785 s (bge-m3 65.3 textos/s); `sg-v1` 8 s; **pares `rv2.2` 922 s para 11,239,009 pares** con el enriquecimiento dentro (27 s; en `cv2.5`: 1,096 s + 4,104 s de `enrich_candidate_pairs` para 8.1 M, H-276); `ps2` 496 s (10.4 M filas); clústeres 4,295 s (juez 3,609 s; resto 686 s, de ellos 292 s de escritura de 9.9 M `pair_decisions`); ganadores 1,383 s (carga 534 s, 3.7 M grises pendientes).
- Picos de memoria privada: pares 5.47 GB, `ps2` 10.82 GB, clústeres 10.87 GB (y 10.72 GB en `--dry-run`), ganadores 7.84 GB, informe de identidades ≥ 8.34 GB. Ningún paso cayó por memoria con un solo proceso pesado a la vez; `AvailableMBytes` 165–1,234 MB antes de cada paso.
- Disco: 14.78 → 12.06 GB libres; BD 19 GB (`candidate_pairs` 3.6 GB, `pair_decisions` 5.3 GB, `pair_scores` 4.5 GB, `winners_v2` 1.6 GB).
- Evidencia: [refresco cv2.7 §0, §11](../evidencia/2026-09-26-refresco-cv2.7.md), `docs/evidencia/manana/tiempos.txt`, `memoria-pasos.txt`.

## H-371 · 2026-09-26 · [Refresco] `cv2.7` (π 0.6897, `q` +1.73) da menos candidatos que `cv2.5` con 57 % más universo: 49,803 / 22,711 entregables, 0 de 2 identidades; 70 del top-100 siguen
- `cv2.5` (106,964 listados, π = 1): 51,298 candidatos, 24,791 entregables, 1,156 candidatos de 2 identidades, P(S ≤ 2) de la cabeza 0.9994. `cv2.7` (167,740 listados): **49,803 candidatos (−2.9 %), 22,711 entregables (−8.4 %), 0 de 2 identidades**, cabeza 0.9782; 76.5 % de clústeres de un listado (79.2 %).
- De los 100 primeros entregables de `cv2.5`: 70 siguen en el top-100, 21 siguen entregables fuera (todos PENDING, P 0.80–0.955), 1 no entregable (`margen_bajo`), 8 dejan de ser candidatos (5 por las etiquetas de `b04`, 3 por P < 0.80). Cuánto de la caída a PENDING se debe al catálogo ampliado y cuánto a la `q` recalibrada: no medido.
- `UNVERIFIED` sube de 1,915 a 3,076 candidatos, en proporción al camino solo texto del universo (6,999 → 13,162 listados sin embedding visual); no es el fallo del corte de H-271.
- Evidencia: [refresco cv2.7 §5–§7](../evidencia/2026-09-26-refresco-cv2.7.md), [resumen SQL](../evidencia/manana/resumen-sql-cv2.7.txt), [top-100](../evidencia/manana/top100-cv2.5-en-cv2.7.txt).

## H-372 · 2026-09-26 · [Juez] 60 min de juez en vivo deciden 346 pares de una cola de 2.2 millones; 547 de 766 veredictos en caché quedaron obsoletos
- `qwen3:8b`, prompt `pj-v2`, sin visión, clase `a`: 346 pares en 3,609 s (10.42 s/par, p90 11.53, 0 fallos). La cola clase `a` de `cv2.7` tenía 2,204,077 pares (0.016 % juzgado). Relaciones: DIFFERENT_MODEL 167, SAME 73, UNSURE 45, DIFFERENT 42, VARIANT 19; cambios `reject` 108, `weak_different` 101, `accept` 92, `unsure` 45. Tras el juez y el scorer siguen GRAY 1,840,047 pares.
- Caché: de 766 veredictos sobre pares del build, 547 obsoletos (el listado cambió desde el juicio) y 60 aplicados.
- Consecuencia: a este ritmo el juez local no cubre la zona gris; sirve para la cabeza de la lista (cola por valor, D-253) o para verificar, no como decisor masivo.
- Evidencia: [refresco cv2.7 §4.2](../evidencia/2026-09-26-refresco-cv2.7.md), [resumen del build](../evidencia/manana/summary-cv2.7.json) (`judge`).

## H-373 · 2026-09-26 · [Informes] `supplier_identity_report.py` no termina en 20 min sobre `cv2.7` (167,740 listados)
- Con `--pair-scores-version ps2`, cortado por `timeout 1200` (rc 124) a los 1,201 s tras cargar 3,059,562 pares de decisión; pico ≥ 8.34 GB privados. En `cv2.5` tardó 788 s (106,964 listados). El script puntúa el build dos veces en memoria (cuentas e identidades).
- Sin informe de identidades para `cv2.7`; el build sí registra identidades (`sg-v1`: 7,341 cuentas → 7,209 identidades; 543 clústeres pasan a ≤ 2) y ganadores (375 candidatos con más cuentas que identidades).
- Evidencia: [refresco cv2.7 §0, §9](../evidencia/2026-09-26-refresco-cv2.7.md).

## H-374 · 2026-09-26 · [Recursos] Durante el juez en vivo, `llama-server` (qwen3:8b) retiene 6.8 GB de memoria privada del host además de la VRAM
- 04:10: `llama-server` 6,804 MB privados, `build_clusters_v2` 7,138 MB, `vmmemWSL` 11,247 MB; memoria comprometida libre 5.2 GB de 62.8. La fase siguiente del build (scorer y familias) sube el proceso a 10.87 GB: con el modelo cargado habría quedado ≈ 1.5 GB comprometido libre.
- Se descargó qwen3:8b (`keep_alive: 0`) en cuanto el log dijo `[juez] 346 pares texto …` (04:53:16); a las 04:59 quedaban 10.4 GB comprometidos libres.
- Evidencia: [refresco cv2.7 §11](../evidencia/2026-09-26-refresco-cv2.7.md), `raw_data/logs/manana-tiempos.log` (línea UNLOAD).

## H-375 · 2026-09-26 · [Informes] `ranking_report.py` recalcula con `ranking-v2` aunque el build se puntuó con `ranking-v2m`
- Sobre `cv2.7` el informe cuenta 22,982 entregables (compuerta `ranking-v2` en memoria); los persistidos con `ranking-v2m` son 22,711. La diferencia (271) es la regla de la foto marcador de `ranking-v2m`. El script no tiene opción para elegir el ranking.
- Evidencia: [informe](../evidencia/ranking-v2/informe-cv2.7.md) §2, [resumen de ganadores](../evidencia/manana/winners-cv2.7.json) (`ranking`).

<!-- agente-ingenieria-2: H-380 … H-389 (ranking_report --ranking, identidades por muestra, image_hashes desalineado, colas rule, lote b06; rama fix/ingenieria-2). Evidencia: docs/evidencia/2026-09-26-ingenieria-2.md -->

## H-380 · 2026-09-26 · [Datos] Causa de H-365: el loader deja filas huérfanas en `product_images` y no invalida `image_hashes`; en 250 de 250 productos corregidos la foto principal tenía el hash de otra foto
- El loader hace *upsert* de `product_images` por `(product_id, position)` con la galería de hoy y **nunca borra** las posiciones que ya no existen; `image_hashes` es por `image_id` y nadie lo invalida cuando cambia la URL. Cuando Dropi reordena o acorta una galería, la posición 0 recibe la URL nueva con el hash de la foto anterior y la foto nueva queda repetida en su posición vieja con su hash correcto. Ejemplo: 846397, galería de 3 fotos → 1 («PAISAJE-MAR-06.png»); posición 0 con el pHash de la tabla de medidas, posiciones 1 y 2 huérfanas.
- SQL de las 07:05: 177,391 productos con imágenes; **14,296 con filas huérfanas (44,239 filas)**; 10,697 con ≥ 2 filas `is_main`; **4,626** con una URL repetida y pHash distintos (eran 4,043 a las 00:05: crece con la segunda pasada), **todos** con filas huérfanas.
- `scripts/fix_image_hashes_alignment.py --apply --limit 500` (07:13, 27 s): 500 filas de 250 productos → **250 corregidas, todas en la posición 0** (la foto principal), 250 sin cambio (la copia huérfana, con el hash correcto). Con `--scope gallery` (posiciones vigentes de productos con huérfanas, sin URL repetida) cambiarían 13 de 400 filas (3.3 %).
- Consecuencias no medidas: `phash_min_hamming` de los pares, `n_photos` del ranking y el vectorizador (`image_selector` lee las filas de `product_images`, huérfanas incluidas) ven fotos que el producto ya no tiene.
- Evidencia: [evidencia §3](../evidencia/2026-09-26-ingenieria-2.md), `docs/evidencia/ingenieria-2/h365-diagnostico.sql`, `fix-hashes-*.json`.

## H-381 · 2026-09-26 · [Informes] El informe de identidades no terminaba por cuatro costes evitables; con la muestra de 5,000 clústeres tarda 278 s
- Sobre `cv2.7` (5,000 clústeres, 8,078 listados, 219,377 pares): (1) los pares de la muestra con `pid_a = ANY OR pid_b = ANY` recorren todo el build de `pair_decisions` y hacen *hash* de `candidate_pairs` entero (181 s); con una sonda de índice por listado y lado, ≈ 100 s (limitado por E/S con la RAM al límite); (2) la segunda carga (identidades) relee lo mismo: con la caché de filas, 7 s; (3) los `p_same` de la muestra por sonda (≈ 100 s) se leían dos veces; (4) el soporte del posterior lo fija el clúster con más proveedores pendientes (miles): con el k de todo el build el soporte era ~100 veces más caro, y sin tope la puntuación de la muestra tardaba ≈ 80 s por pasada; con el soporte para ≤ 60 proveedores, ≈ 11 s. La cota pesimista `p_low_lb` era la mitad de la puntuación y el informe no la muestra.
- Corridas: 07:46 → **1,031 s**; 08:12 → 494 s (mismo resumen, `diff` idéntico); 08:18 → 345 s (tope 60); 08:24 → **278 s**, pico de memoria de trabajo 808 MB (privada 1.84 GB). Entre la 2.ª y la 4.ª el vectorizador re-embebió 779 listados de `cv2.7` (cambian `has_visual` y los estados UNVERIFIED): las diferencias del resumen son de datos; el tope no mueve la P(S ≤ 2) de clústeres pequeños (test) y deja ≈ 0 a los que tienen cientos de pendientes.
- Evidencia: [evidencia §2](../evidencia/2026-09-26-ingenieria-2.md), `docs/evidencia/ingenieria-2/identidad-cv2.7-*`.

## H-382 · 2026-09-26 · [Identidades] En `cv2.7`, contar identidades en vez de cuentas añade ≈ 960 candidatos (≈ 2 %) y mete 2 clústeres de 2 cuentas en el top-100
- Muestra estratificada de 5,000 (cabeza de 100 y 1,624 clústeres con más cuentas que identidades en censo): candidatos ≈ 49,035 contando cuentas y ≈ 49,998 contando identidades (persistidos 49,802; `is_candidate` coincide en 4,994 de 5,000); ninguno sale. Exactos con los listados de hoy: 108,370 → 108,913 clústeres con ≤ 2 proveedores; 2,104 clústeres con menos identidades que cuentas (2 → 1: 1,083; 3 → 1: 95; 3 → 2: 369).
- De los 1,083 clústeres de 2 cuentas y una identidad, 346 son candidatos con identidades y ninguno con cuentas (con π 0.69 un clúster de 2 proveedores no pasa la FDR, H-371). En la cabeza: 98 de 100 serían candidatos contando cuentas; `492789` (rank_v2 40) y `508208` (65) son 2 cuentas de un solo proveedor.
- Evidencia: [informe](../evidencia/manana/identidad-cv2.7.md).

## H-383 · 2026-09-26 · [Ranking] Con `ranking-v2m`, `ranking_report.py` reproduce los 22,710 entregables persistidos de `cv2.7`
- Sin `--ranking` el informe usa `winners_v2.ranking_version` (`ranking-v2m` en las 116,310 filas): 22,710 entregables, las mismas exclusiones por regla que el resumen de `score_winners_v2` (precio 11,388, margen 11,040, margen desconocido 4,745, sin foto 1,802, título 3,781, sin stock 4) e `is_deliverable` distinto en 0 candidatos; `rank_v2` difiere en 1,715 de 22,710 (máx. |Δ| 1,712) porque los listados cambiaron desde las 06:39; el top-100 coincide 100/100. 32–48 s, 1.45 GB privados.
- Evidencia: [informe](../evidencia/ranking-v2/informe-cv2.7.md) §8.

## H-384 · 2026-09-26 · [Etiquetas] Estratos por regla de `cv2.7`: `VISUAL_HIGH` tiene 83,952 pares y ninguna etiqueta; `LOW_SIGNAL` con visual ≥ 0.68 y título ≥ 0.85 son 202,048
- `pair_decisions` de `cv2.7` entre proveedores (SQL 07:50): `LOW_SIGNAL` 4,252,727, `GRAY_VISUAL` 1,672,673, `PRICE_GAP` 1,223,508, `SCORER_REJECT` 837,309, `VISUAL_TITLE` 236,237, `VISUAL_HIGH` 83,952, `TITLE_EXACT` 25,960, `PHASH` 16,935, `SCORER_ACCEPT` 15,196, `VISUAL_JACCARD` 1,448, `GRAY_PACK_PRICE` 1,172.
- Con los dos listados vendibles hoy: `VISUAL_HIGH` 83,952 pares y **0** con etiqueta HUMAN/CLAUDE; `VISUAL_TITLE` 236,237 (1 etiquetado); `LOW_SIGNAL` filtrado 202,048 (23 etiquetados); `PRICE_GAP` con la misma foto (visual ≥ 0.93 o pHash ≤ 2) y sin señal de paquete, **5,084** (ninguno etiquetado). El lote `b06` sortea 100 de cada uno de los tres últimos (evidencia §5).
- Evidencia: [evidencia §4–§5](../evidencia/2026-09-26-ingenieria-2.md), `docs/evidencia/ingenieria-2/prueba-rule/manifest.md`.

## H-390 · 2026-09-26 · [Bandas] La regla de ACCEPT `VISUAL_TITLE` acierta 43 % (43/99) en su propio estrato: del orden de 80,000–130,000 fusiones falsas en `cv2.7`
- Lote `b06` (D-353): 100 pares al azar de la población de `VISUAL_TITLE` en `cv2.7` (236,237 pares entre proveedores). Etiquetas: 31 SAME, 12 VARIANT, 56 DIFFERENT, 1 UNSURE → precisión **43/99 = 43.4 % [34–53]**; con las 21 etiquetas previas de esa regla, 61/120 = 50.8 % [42–60]. Estimación poblacional del informe: 79,332 [36,528–132,994] falsos ACCEPT en el estrato G.
- `VISUAL_TITLE` fusiona sin scorer ni juez: es hoy el mayor error entre el clasificador y el clusterizador. Una fusión falsa entre proveedores distintos quita la unicidad a un candidato (falso negativo del ganador) o infla familias.
- El scorer `ps2` solo (psb-v1, sin reglas) tiene ACCEPT con 94.5 % de precisión pero deja en GRAY el 48.5 % de los pares etiquetados (§4 del informe): quitar la regla sin más manda ≈ 236,000 pares al juez (10.4 s/par), inviable. Hace falta una sub-regla estrechada o un scorer mejor calibrado en ese estrato (agente-bandas-2, D-371).
- Evidencia: [precisión de reglas](../evidencia/etiquetas-claude/precision-reglas-cv2.7-b06.md) §1, §3, §5; [lote b06](../evidencia/etiquetas-claude/batches/b06/manifest.md).

## H-391 · 2026-09-26 · [Bandas] `PRICE_GAP` con la misma foto rechaza el mismo producto en 30 de 83 pares decididos (precisión 64 %); la brecha de precio suele ser original vs réplica o paquete vs unidad
- Estrato «misma foto» (cos visual ≥ 0.93 o pHash ≤ 2) de `PRICE_GAP` en `cv2.7`: 5,084 pares; muestra de 100: 24 SAME, 6 VARIANT, 53 DIFFERENT, 17 UNSURE (tras aplicar D-370 a 3 pares) → precisión del REJECT **53/83 = 63.9 % [53–73]**. En toda la regla (271 pares etiquetados) 87.4 %; en la banda final de `cv2.7` 129/159 = 81.1 %.
- Patrones de los DIFFERENT con la misma foto: combo o paquete con la foto del componente («EL GRAN COMBO», 3x1, x8), original frente a réplica (perfumes: un lado «Perfumes Originales Mt» a 295k–420k y el otro a 46k–85k con la misma foto y caja; D-370), y títulos que contradicen la foto («Airpods pro 2» con foto de audífonos de cable a 17×). Los SAME son el mismo artículo con precio de 4× a 17× sin nada en el texto que lo explique (precio absurdo del listado, no otro producto).
- Consecuencia: rechazar por precio solo es seguro cuando el texto indica paquete/combo u original/réplica; el resto debería ir al scorer o al juez (D-283 → agente-bandas-2).
- Evidencia: [precisión de reglas](../evidencia/etiquetas-claude/precision-reglas-cv2.7-b06.md) §2 (cola `rule:price_gap`), informes de los anotadores (partes 1 y 2 del lote `b06`).

## H-392 · 2026-09-26 · [Datos] Los marcadores propios de proveedor («PRODUCTO PRIVADO» de Life & Natura, Explora Tu Vida y Nutravida; sellos «PRIVADO»; lienzos en blanco) no los detecta el filtro de fotos marcador y producen similitud visual ≥ 0.93 entre productos sin relación
- 15 de los 17 UNSURE del estrato `PRICE_GAP` misma foto y 4 de los 5 UNSURE del resto de `b06` son pares cuyas dos fotos son el mismo marcador de proveedor con títulos crípticos («PoSto p+o», «SB ML», «COL X400»). **Corrección (09:30, agente-bandas-2):** el filtro de fotos marcador de `bands-v3` SÍ detecta estos banners (marca algún lado en 16 de los 17 UNSURE y los dos lados en 15); lo que falla es que la marca solo frena a `PHASH` y `VISUAL_HIGH`, y `PRICE_GAP` y las demás reglas la ignoran.
- Además, tres nombres comerciales aparecen con dos `supplier_id` dentro del lote (LIFE & NATURA 205052/281694 en un mismo par; «Nova»/«nova»; «Perfumeria Mayorista»/«PERFUMERIA MAYORISTA»; GGP 109032/5935; DTS IMPORTADORES 298547/35040), y Nutravida usa el marcador de Life & Natura: refuerza H-212 y H-373 (identidades `sg-v1`).
- Propuesta: marcador por frecuencia (un pHash que aparece en ≥ N productos con `title_core` distintos) y trato GRAY/UNSURE de esos pares en vez de misma-foto (agente-bandas-2).
- Evidencia: informes de los anotadores del lote `b06` (partes 1, 2 y 5), `docs/evidencia/etiquetas-claude/batches/b06/labels.csv` (razones de los UNSURE).

## H-393 · 2026-09-26 · [Bandas] La regla de ACCEPT `VISUAL_HIGH` acierta 90 % (87/97): se mantiene; el problema de las fusiones automáticas está en `VISUAL_TITLE`
- Lote `b07`: 100 pares al azar de la población de `VISUAL_HIGH` en `cv2.7` (83,952 pares entre proveedores; ninguna etiqueta hasta hoy, H-384). Etiquetas: 74 SAME, 13 VARIANT, 10 DIFFERENT, 3 UNSURE → precisión **87/97 = 89.7 % [82–94]**; con las 2 etiquetas previas 89/99 = 89.9 %. Del orden de 8,000–15,000 fusiones falsas en `cv2.7`, frente a 80,000–130,000 de `VISUAL_TITLE` (H-390).
- Los DIFFERENT son «mismo diseño, otro tamaño, generación o cuerpo» (zapatero de 6 frente a 8 niveles, AirPods Pro 1 frente a Pro 2, cepillo giratorio con otro cuerpo, armario de 3 frente a 4 módulos) y combo frente a componente; los VARIANT son color, pack x2 o número de baterías. Ningún par original vs réplica (D-370): los perfumes con foto idéntica tienen precios parecidos en los dos lados (réplica frente a réplica → SAME).
- Evidencia: [precisión de reglas](../evidencia/etiquetas-claude/precision-reglas-cv2.7-b07.md) §1 y §3; [lote b07](../evidencia/etiquetas-claude/batches/b07/manifest.md).

## H-400 · 2026-09-26 · [Bandas] Dentro de `VISUAL_TITLE`, lo que separa SAME de DIFFERENT es bge-m3, el visual y ser vecinos visuales mutuos; `ps2` solo dejaría en GRAY el 93 % de esos pares
- Escrito por el orquestador a partir del informe parcial del agente-bandas-2 (rama `feat/bands-v4@3b11fdf`, `docs/evidencia/2026-09-26-bands-v4.md`, sin fusionar). 130 pares etiquetados de la regla (128 decididos: 65 SAME/VARIANT, 63 DIFFERENT).
- Separan algo (AUC 0.71–0.79): cos bge-m3 (0.859 en positivos frente a 0.791), cos visual, vecinos visuales mutuos (75 % frente a 27 %) y `p_same`. MiniLM no separa (AUC 0.58) porque la regla ya exige ≥ 0.867. Ninguna sub-regla llega a 90 % con soporte razonable; la mejor, visual ≥ 0.92 y bge ≥ 0.85, da 12/13 dentro de muestra.
- `ps2` con `psb-v2` sobre los 120 pares: ACCEPT 7 (6 correctos), REJECT 2 (0 positivos), **GRAY 111** (55 positivos, 56 DIFFERENT): quitar la regla manda casi todo al juez o a etiquetas.
- Evidencia: informe parcial del agente-bandas-2 (rama `feat/bands-v4`); `precision-reglas-cv2.7-b07.md`.

## H-401 · 2026-09-26 · [Bandas] `PRICE_GAP` misma foto: rechazar solo con marcador o tokens de combo/réplica da 30/32 = 94 % dentro de muestra; los marcadores por frecuencia aciertan 8 de 15 en la cabeza y 1 de 14 en la cola
- Alternativa (a) del agente-bandas-2 sobre los 83 pares decididos de b06: rechazar solo si hay foto marcador, señal de combo (`combo`, `kit`, `promo`, `pack`, `set`, `docena`, `xN`, «+») o de réplica (`original`, `1.1`, `réplica`, `AAA`): 30/32 = 94 % [80–98], cubre 30 de los 53 DIFFERENT; 51 pares pasarían a GRAY (28 positivos). El «+» se añadió tras ver los datos (no validado fuera de muestra). Solo por cociente de precio ≥ 8: 69 %. Dejarlo al scorer: acepta 3 (2 correctos), rechaza 2.
- Marcadores por frecuencia (pHash repetido en productos con títulos incoherentes): 1,530 listados (467 nuevos); revisión a ojo de 30 pHash: 8/15 verdaderos entre los más frecuentes, 1/14 en la cola (fondo blanco casi idéntico entre proveedores, frascos de plantilla). Variante por proveedor (pHash exacto en ≥ 4 productos de la misma cuenta): 1,026 listados sin revisar (`services/placeholder_frequency.py` en la rama).
- Evidencia: informe parcial del agente-bandas-2 (rama `feat/bands-v4@3b11fdf`).

<!-- agente-bandas-3: H-402 … H-409 (bands-v4 terminado: código, precisión con 2,600 etiquetas, impacto en cv2.7 sin reconstruir; rama feat/bands-v4). Evidencia: docs/evidencia/2026-09-26-bands-v4.md (parte 2) -->

## H-402 · 2026-09-27 · [Bandas] No hay sub-regla de `VISUAL_TITLE` con precisión ≥ 90 %: la que elige la validación cruzada acierta 75 % fuera de la mitad con que se elige
- 128 pares decididos de la regla (65 positivos; 99 del estrato al azar de b06). Rejilla de 1,008 conjunciones de umbrales (visual, bge-m3, vecinos visuales mutuos, solape de categorías, cociente de precio, Jaccard; fijada por el agente-bandas-2 antes de validar). Validación cruzada 200 × 2 mitades estratificadas: en cada mitad se elige la regla de mayor soporte con precisión ≥ 0.90 y soporte ≥ 8, y se mide en la otra: **4,260/5,651 = 75.4 % [74–76]** (mediana por partición 76.5 %, p10 68 %, p90 83 %). Dentro de la muestra la mejor es 14/15 (visual ≥ 0.92, bge ≥ 0.80, precio ≥ 0.5) y cubre el 11 % del estrato.
- Señales (AUC dentro de la regla): rango visual 0.765, `p_same` 0.729, vecinos mutuos 0.719, bge-m3 0.714, visual 0.709; MiniLM 0.582. `ps2 · psb-v2` solo: 7 ACCEPT (6 correctos), 2 REJECT (0 positivos), 119 GRAY.
- Consecuencia: `bands-v4` apaga la regla entera (D-380).
- Evidencia: [informe bands-v4](../evidencia/bands-v4/informe-bands-v4.md) §1; [evidencia](../evidencia/2026-09-26-bands-v4.md) §D.1.

## H-403 · 2026-09-27 · [Bandas] Con las 2,600 etiquetas, `bands-v4` sube la precisión del ACCEPT de las reglas de 73.5 % a 91.1 % y la del REJECT de 96.7 % a 98.8 %; el recobrado automático baja de 55 % a 38 %
- 2,398 pares etiquetados entre proveedores en `candidate_pairs` (b01–b08), reglas sobre las señales sin etiquetas: ACCEPT 288 → 161, falsos 75 → 14, precisión **208/283 = 73.5 % [68–78] → 144/158 = 91.1 % [86–95]**, recobrado 55.2 % → 38.2 %; REJECT 1,391 → 1,338, positivos rechazados 44 → 15, precisión 96.7 % [96–98] → 98.8 % [98–99]. Con `ps2 · psb-v2` sobre lo GRAY (fuera de fold en b01–b02): 73.9 % → 91.1 %, recobrado 56.2 % → 40.8 %.
- Las demás reglas no cambian (`VISUAL_HIGH` 89/99, `PHASH` 19/21, `TITLE_EXACT` 34/34, `LOW_SIGNAL` 860/872). En los vecinos del top-300 de `cv2.7` (b08) no cambia ninguna banda.
- Estimación poblacional con el estrato al azar de `VISUAL_TITLE`: ACCEPT falsos ≈ 133,600 [110,400–155,700] → ≈ 2,400 [400–13,000]; positivos que dejan de aceptarse y quedan GRAY ≈ 93,100 [71,700–116,300].
- Evidencia: [informe bands-v4](../evidencia/bands-v4/informe-bands-v4.md) §3–§4.

## H-404 · 2026-09-27 · [Bandas] `PRICE_GAP` con la misma foto: rechazar solo con palabra de combo o de original/réplica acierta 30/31 = 96.8 % (dentro de muestra) y deja 52 de 83 pares en GRAY
- Estrato al azar de b06 (83 decididos: 30 positivos, 53 DIFFERENT): `bands-v3` 53/83 = 63.9 % [53–73]; `bands-v4` (foto marcador, combo/kit/promo/«+» u original/1.1/réplica → REJECT) **30/31 = 96.8 % [84–99]**, cubre 30 de 53 DIFFERENT; el único positivo rechazado es «Plancha Remington Keratina original». Sin el «+» (que salió de estos títulos, H-401): 24/25 = 96.0 %. A diferencia de la alternativa (a) de H-401, `pack/set/docena/xN` no cuentan como combo: por protocolo un paquete es VARIANT y ya lo rescata `bands-v3`.
- **Sin muestra retenida:** ningún otro par etiquetado de `PRICE_GAP` tiene la misma foto (tampoco en b08). Población de `cv2.7`: REJECT de positivos ≈ 1,840 [1,350–2,380] → ≈ 60 [10–330].
- Evidencia: [informe bands-v4](../evidencia/bands-v4/informe-bands-v4.md) §2.

## H-405 · 2026-09-27 · [Bandas] En `cv2.7`, `bands-v4` quita 222,322 aristas `VISUAL_TITLE` (quedan 13,915 por `VISUAL_JACCARD` o el scorer) y pasa 2,404 `PRICE_GAP` a GRAY o al scorer; la cola «a» del juez crece en ≈ 177,000 pares
- Repetición en memoria con la foto de solo lectura de las 22:41 (control: las reglas de `bands-v3` dan el motivo guardado en 241,320 de 241,321 pares). `VISUAL_TITLE` (236,237): GRAY 212,323 (`GRAY_VISUAL_TITLE` 200,821; `GRAY_GENERIC_TITLE` 11,052), `SCORER_REJECT` 9,998, `SCORER_ACCEPT` 6,982, `VISUAL_JACCARD` 6,932. `PRICE_GAP` misma foto (5,084): REJECT 2,680, GRAY 2,310, `SCORER_REJECT` 94.
- 177,420 de los 214,633 pares nuevos GRAY serían de clase «a» (fusionado mediano 0.878), sobre una cola «a» que ya tenía 2,204,077 y de la que el juez resuelve ≈ 346 por hora: el juez no los absorbe; los decide el modelo de ganadores con q = `p_same` recalibrado.
- Evidencia: [impacto](../evidencia/bands-v4/impacto-cv2.7.md) §1–§2.

## H-406 · 2026-09-27 · [Clústeres] Sin las aristas `VISUAL_TITLE`, `cv2.7` tendría 11,688 clústeres más: 11,844 se parten y los clústeres con ≥ 2 identidades bajan de 21,028 a 17,397
- Average-linkage repetido con las 1,004,094 aristas y vetos guardados (reproduce la partición publicada salvo 147 nodos en 39 clústeres, cliques donde decide el orden de fusión). `bands-v4`: 116,312 → 128,000 clústeres; 11,844 partidos en 29,713 piezas; 5,180 clústeres nuevos juntan piezas de dos anteriores; 40,962 productos cambian de compañía. k = 1: 95,284 → 110,603; k = 2: 13,627 → 12,225; k = 3: 3,841 → 3,117; k ≥ 4: 3,560 → 2,055.
- Afecta al explorador por número de proveedores (H-410): con `bands-v4` hay menos clústeres de 2–4 identidades, porque parte de ellos eran fusiones de productos distintos.
- Evidencia: [impacto](../evidencia/bands-v4/impacto-cv2.7.md) §2.

## H-407 · 2026-09-27 · [Clústeres] Sobre etiquetas que `cv2.7` no usó, `bands-v4` sube la precisión de co-agrupación de 75 % a 90.5 % pero baja el recobrado de 18 % a 11 %: pierde más fusiones correctas de `VISUAL_TITLE` que falsas
- 1,263 pares decididos de b05–b08 (creados después de que el build leyera sus 1,262 etiquetas; sin circularidad). Juntos en el mismo clúster: `bands-v3` 30/40 = 75.0 % [60–86], recobrado 30/166 = 18.1 %; `bands-v4` 19/21 = 90.5 % [71–97], recobrado 11.4 %.
- Estrato al azar de `VISUAL_TITLE`: el average-linkage ya filtraba la regla (27 de 99 pares juntos, 18/27 = 66.7 % correctos, no 43 %); `bands-v4` deja 1 junto. Por cada 99 pares de la regla se pierden 17 fusiones correctas y se evitan 9 falsas (≈ 40,600 y ≈ 21,500 en la población). Estrato de `VISUAL_HIGH`: juntos 13 → 20 de 97, con 90 % de precisión (al deshacer vecindarios grandes, más pares `VISUAL_HIGH` alcanzan el corte).
- Las fusiones correctas perdidas no desaparecen para los ganadores: quedan como duplicados pendientes GRAY con q = `p_same` (H-409 mide el efecto en candidatos).
- Evidencia: [impacto](../evidencia/bands-v4/impacto-cv2.7.md) §2.1.

## H-408 · 2026-09-27 · [Bandas] `VISUAL_TITLE` se saltaba la guarda de título plantilla de D-183 en 11,052 pares de `cv2.7`, y sin ella `VISUAL_JACCARD` hereda 6,932 pares que casi no tienen etiquetas
- Con `bands-v4`, 11,052 de los 236,237 pares `VISUAL_TITLE` de `cv2.7` pasan a `GRAY_GENERIC_TITLE`: tienen el mismo `title_core` compartido por más de 4 listados, y la guarda de `TITLE_EXACT` (D-183 (1), visual ≥ 0.90 para títulos plantilla) los frenaba, pero `VISUAL_TITLE` (visual ≥ 0.783, MiniLM ≥ 0.867) los aceptaba igual. En las etiquetas: 7 pares, 3 positivos.
- `VISUAL_JACCARD` (visual ≥ 0.783 y Jaccard de tokens ≥ 0.81) va después de `VISUAL_TITLE` y en `bands-v4` acepta 6,932 de sus pares; solo 3 están etiquetados (1 positivo). Es la única regla de ACCEPT que `bands-v4` alimenta sin medir.
- Evidencia: [impacto](../evidencia/bands-v4/impacto-cv2.7.md) §1; [informe](../evidencia/bands-v4/informe-bands-v4.md) §1 y §3.1.

## H-409 · 2026-09-27 · [Ganadores] Apagar `VISUAL_TITLE` en `cv2.7` añadiría ≈ 2,650 candidatos (+5 %) y ≈ 1,350 entregables, sobre todo mitades de clústeres de 2 identidades que el modelo evalúa con una q subconfiada; la parte `PRICE_GAP` sola quita 18 candidatos
- Modelo `wv2.4` repetido (código de `score_build`, parámetros de `cv2.7`, datos y etiquetas de hoy) sobre la partición de `bands-v3` y la de `bands-v4`: en los 18,431 / 32,348 clústeres con k ≤ 2 que el cambio toca, candidatos 280 → 1,226 (**+946**) y entregables 144 → 612 (**+468**); en los 90,480 no tocados (muestra de 8,000) ≈ **+1,730 [1,479–2,024]** candidatos nuevos y ≈ 23 perdidos, porque el prior se ajusta a la partición (1.443 → 1.287 proveedores medios; ≈ 1,255 nuevos solo por eso) y cambian los vecinos (≈ 984). Controles: la repetición de `bands-v3` coincide con `winners_v2` de `cv2.7` en 18,430/18,431 y 7,963/8,000 clústeres.
- Los candidatos que crea son casi todos mitades de clústeres de `bands-v3` con 2 identidades (44 de 57 pares de una muestra de 60): cada mitad queda con k = 1 y un par GRAY a la otra, pesado con q = `p_same` recalibrado. En la zona `VISUAL_TITLE` esa q está subconfiada: media 0.337 frente a 43.4 % de positivos en el estrato al azar (q ≈ 0.10 → 25 % positivos; ≈ 0.28 → 57 %). Con las fusiones de la regla correctas el 67 % de las veces (H-407), una parte grande serían fragmentos de productos con más proveedores (H-018).
- `bands-v4pg` (solo `PRICE_GAP`): en los 931 clústeres con k ≤ 2 que tocan sus 2,404 pares, candidatos 97 → 79 y entregables 37 → 32; partición y prior no cambian.
- Evidencia: [ganadores](../evidencia/bands-v4/ganadores-cv2.7.md), [no tocados](../evidencia/bands-v4/ganadores-no-tocados-cv2.7.md), [evidencia](../evidencia/2026-09-26-bands-v4.md) §F; lista para verificar: `bands-v4/verif-nuevos-candidatos-cv2.7.csv`.

## H-410 · 2026-09-27 · [Ganadores] En `cv2.7` todos los candidatos tienen un solo proveedor (k = 1): el producto no ofrece opciones de 2, 3 o 4 proveedores
- SQL de solo lectura sobre `winners_v2` (build `cv2.7`, 22:15): k = 1: 95,281 clústeres, 49,802 candidatos, 22,710 entregables, P(S ≤ 2) media 0.634; k = 2: 13,632 clústeres, **0 candidatos**, P media 0.102; k = 3: 3,838, P 0.002; k = 4: 1,551, P 0.000.
- Causa: el modelo solo calcula P(S ≤ 2) y, con π ≈ 0.69 y los errores de clustering, un clúster con 2 identidades observadas casi nunca pasa el umbral (la FDR y el tope `lfdr ≤ 0.2`). La compuerta de valor (`ranking-v2m`) solo se evalúa en candidatos.
- El dueño (27 sep 22:00) pide lo contrario: varias opciones con n proveedores (2, 3 o 4, según el criterio de cada dropshipper) y filtrar por proveedores y puntaje. Trabajo asignado al agente-ui-filtros (rama `feat/saturacion-n`).

## H-411 · 2026-09-27 · [Entorno] El venv propio de MSE (`.venv`, `torch 2.11.0+cu128`, `transformers 5.17`) da los mismos embeddings SigLIP que el venv de DropTools (`transformers 5.8.1`): coseno mediano 0.99998
- `CUDA_VISIBLE_DEVICES= .venv/Scripts/python.exe scripts/exp/vectorizer_parity.py --n 24` (22:29): recalcula en CPU los embeddings de imágenes escritas antes del 27 por el venv de DropTools. n = 23 comparables (13 URL sin resolver se saltaron): mínimo 0.945 (una sola imagen, probable foto reemplazada en el CDN), p10 0.99994, mediana 0.99998, media 0.99758. El preprocesado no cambió: los embeddings nuevos se pueden mezclar con los viejos bajo el mismo `model_version` (`siglip-so400m-patch14-384-fp16-v1`).
- El venv necesitó además `imagehash`, `sentencepiece` y `protobuf` (el tokenizador de SigLIP exige `sentencepiece`; el primer arranque falló con `ImportError` a las 22:24). Lista completa: `raw_data/logs/venv-gpu-freeze-20260927.txt`.

## H-412 · 2026-09-27 · [Etiquetas] Verificación del top-300 de `cv2.7` (lote `b08`, 646 pares): 0 SAME, 4 VARIANT, 622 DIFFERENT, 20 UNSURE; acuerdo del orquestador 12/12
- Ningún candidato de la cabeza tiene en otro proveedor el mismo artículo según las fotos; los 4 VARIANT (tenis Loney Ferrari, dos piscinas de pelotas, Nike Vomero Roam) tocan 3 candidatos y entran en el siguiente `score_winners_v2` (capa de etiquetas). Evidencia: [2026-09-27-etiquetas-b08.md](../evidencia/2026-09-27-etiquetas-b08.md).
- La cola `verif` rinde poco: tasa de positivos 0.6 %; la mayoría son estrellas de un listado ancla contra artículos que solo comparten una palabra del título o la categoría (series numeradas de cuadros de dos tiendas cruzadas, «elefante», «rostro»). Costó ≈ 1.6 M tokens de anotación.

## H-413 · 2026-09-27 · [Proveedores] `sg-v1` une solo 2 de 13 parejas de cuentas que los anotadores de `b08` señalan como el mismo negocio
- Pistas de los anotadores: mismo título, precio y foto; IDs de producto consecutivos o subidos con ≈ 150 s de diferencia; el nombre de una cuenta en la foto o la descripción de la otra. Unidas: LIFE & NATURA (205052/281694) y GGP (5935/109032). Sin unir, entre otras: Multinicho/A Tu Mano (215864/73779, ya señaladas por prefijos privados comunes), ADYSFAST/CLICKSTORE (179249/308761), las tres cuentas del reloj «Ultra 8 X8» (39512/125258/78620), impor house/Oh Homie (43728/144205). Tabla en la evidencia de `b08`.
- Efecto: dos cuentas de un mismo negocio cuentan como 2 identidades → el producto parece más saturado (k más alto) y el candidato se pierde o baja. Es un error de **cobertura** de ganadores, más grave con el explorador de 1–4 proveedores (H-410).

## H-414 · 2026-09-27 · [Demanda] El inventario privado trae «unidades separadas» y «stock restante»: su diferencia es el primer indicio de ventas del catálogo (564 productos con ≥ 200 unidades)
- `products.raw_data->'private_product_inventories'`: entradas {user_id, stock, last_quantity_separed, product_id, variation_id} (dropshippers que separaron unidades del producto). H-281 ya contaba entradas y unidades; nadie había usado `last_quantity_separed`.
- SQL de solo lectura (22:36, `mse_dev`, productos activos): 4,615 productos con ≥ 1 entrada, 18,055 entradas, 2,950 usuarios distintos; mediana separada 100 unidades; 137 entradas con stock > separado (reposición o semántica distinta). Rotación = greatest(separado − stock, 0) sumada por producto: 0 → 1,454 productos; 1–9 → 873; 10–49 → 864; 50–199 → 860; **≥ 200 → 564** (8.0 usuarios de media frente a 3.2–3.5 en el resto).
- Interpretación **inferida, no confirmada con Dropi**: separado − stock ≈ unidades vendidas desde ese inventario. Es a la vez señal de demanda y de competencia entre dropshippers (muchos usuarios con inventario = muchos vendiendo). El índice `v4/index` no trae ventas (H-281). Pasado al agente-ui-filtros (columna opcional) y al agente-investigacion-3 (confirmar la semántica con fuentes).

## H-415 · 2026-09-27 · [Ganadores] De 792 productos de un solo proveedor con demanda demostrada (rotación ≥ 50 unidades) solo 117 llegan a entregables; la compuerta `precio_bajo` tumba productos de margen alto
- SQL de solo lectura sobre `cv2.7` (22:38; consulta en `docs/evidencia/2026-09-27-demanda-inventario-privado-top.sql`): clústeres PRODUCT por k con rotación de inventario privado (H-414) ≥ 50 / ≥ 200: k=1 792 / 332; k=2 195 / 78; k=3 98 / 40; k=4 26 / 9. De los 792 de k=1: 379 no son candidatos (P(S≤2) media 0.33), 117 entregables y ≈ 296 candidatos fuera por la compuerta (`precio_bajo` en 142, margen bajo o desconocido en ≈ 153, título genérico o sin foto en el resto).
- `precio_bajo` (< 17,000 COP de costo) confunde barato con baratija: «MEDIAS TERAPIA MAGNÉTICA» (136588) cuesta 6,000 y se sugiere a 49,900 (margen ≈ 43,900 COP), P(S≤2) 0.98, 1,534 unidades rotadas → excluida. En cambio pasan productos de margen pequeño. La baratija debería definirse por margen absoluto/relativo (lo mide el agente-investigacion-3).
- **Corregido por H-461** (agente-higiene-3, 22:56): «40 días de viaje en silencio» (2244985) y «Millonario Instantaneo +40 Dias de Viaje» (2245087) **no son digitales**: son libros físicos de la tienda «Mercado Libros» (251 libros de bolsillo); siguen siendo `PRODUCT`.
- Ruido en la cabeza de la rotación: pseudoproductos de servicio («DESPACHO EXPRESS & PRIORITARIO», «DESPACHO ASEGURADO», «PEDIDO»; precio 1 COP) y productos digitales («40 días de viaje en silencio», «Millonario instantáneo»): la higiene no los marca como no-producto. Lista de los 40 primeros: `docs/evidencia/2026-09-27-demanda-inventario-privado-top30.txt`.

<!-- agente-investigacion-3: H-420 … H-429 (rama docs/research-06). Evidencia: docs/research/06-inventario-privado-baratijas-nombres-2026-09-28.md -->

## H-420 · 2026-09-27 · [Investigación 06] `privated_product` (booleano, singular) es un campo distinto de `private_product_inventories`: solo 1 de 193,870 productos activos lo tiene en `True`
- SQL de solo lectura: producto 2135953 «Ocuz Lumina Kojic» (proveedor 879201), `sale_price` y `suggested_price` = 1.00 COP (precios de marcador, no reales). Consistente con la muestra de 5,356 productos del índice que citó el orquestador (todas `False`, mensaje 22:45 del 27): el campo existe pero casi nunca se usa.
- Hipótesis **no verificada** (n = 1): marca un borrador del proveedor aún sin publicar del todo, no una restricción de venta. No alcanza para confirmar nada con un solo caso.
- Evidencia: [research 06 §1.1](../research/06-inventario-privado-baratijas-nombres-2026-09-28.md).

## H-421 · 2026-09-27 · [Investigación 06] Ninguna fuente pública de Dropi explica `private_product_inventories` ni usa el término «inventario privado»; la analogía con un competidor (Hoko) no se pudo verificar leyendo la página
- Búsquedas en dropi.co/mx/cl/ec/ar, su blog, sus términos y condiciones, su academia, YouTube y una documentación de su API en Scribd no devolvieron el término ni una explicación del campo. Los términos de Dropi Chile (revisión nov-2025) y el blog de contraentrega de dropi.co dieron 404 al leerlos directamente; los dos documentos de Scribd solo mostraron la portada, sin cuerpo legible.
- Un resultado de búsqueda describe la función «stocks privados» de Hoko (otra plataforma de dropshipping contraentrega en Colombia): apartar inventario de un producto que vende bien para asegurar disponibilidad. Compatible con `last_quantity_separed` de Dropi, pero **2 intentos de lectura directa de la página no reprodujeron la cita**: queda marcada no verificada.
- Ninguna fuente, verificada o no, sugiere que el inventario privado restrinja quién puede vender un producto.
- Evidencia: [research 06 §1.2 y bibliografía](../research/06-inventario-privado-baratijas-nombres-2026-09-28.md).

## H-422 · 2026-09-27 · [Investigación 06] Dos casos de H-415 confirmados de forma independiente: `precio_bajo` excluye un producto con 43,900 COP de margen absoluto y demanda alta; una compuerta sin piso de precio (margen absoluto + relativo) los distingue bien de la «baratija» real
- SQL de solo lectura sobre `cv2.7` (27 sep), independiente de la del orquestador: cluster 467532 (producto 136588, «medias terapia magnética») precio 6,000 / sugerido 49,900 / margen absoluto **43,900 COP** (relativo 0.88), excluido solo por `precio_bajo`; cluster 541203 (producto 2011689, «elimina células muertas») precio 13,200 / sugerido 18,899 / margen absoluto 5,699 COP (relativo 0.30), también excluido solo por `precio_bajo` — coincide con `docs/evidencia/2026-09-27-demanda-inventario-privado-top30.txt` línea 35.
- Con una compuerta de margen absoluto ≥ 20,000 COP y relativo ≥ 0.20, **sin piso de precio**: el primero pasa, el segundo no. El piso de precio actual (17,000 COP) no distingue los dos casos; el margen absoluto sí.
- Riesgo medido: de 20,457 candidatos que pasarían una compuerta así (sobre el pool de 40,121 que pasan las demás reglas), **57 (0.28 %) tienen precio del proveedor < 5,000 COP** — revisar a mano antes de aplicar, por el ruido que señala H-415 (pseudoproductos «DESPACHO EXPRESS», «PEDIDO» a 1 COP; libros digitales).
- Evidencia: [research 06 §2.4](../research/06-inventario-privado-baratijas-nombres-2026-09-28.md); H-415.

## H-423 · 2026-09-27 · [Investigación 06] La mitad de los 22,710 entregables de `cv2.7` tiene menos de 30,900 COP de margen absoluto; 4 de cada 10 tiene menos de 30,000
- SQL de solo lectura sobre `winners_v2.ranking_breakdown->'gate'->'values'` (build `cv2.7`, `is_deliverable`): p10 = 13,000, p25 = 20,000, p50 = 30,900 COP de margen absoluto (`sugerido − venta`). Por debajo de 10,000: 1,070 (4.7 %); de 15,000: 2,716 (12.0 %); de 20,000: 4,516 (19.9 %); de 25,000: 7,738 (34.1 %); de 30,000: 9,903 (43.6 %); de 40,000: 13,923 (61.3 %).
- Comparado con la economía externa citada en H-424 (≈ 30,500–65,800 COP de costos por pedido entregado, fuentes no oficiales), entre el 44 % y el 61 % de los entregables actuales tienen un margen absoluto que apenas cubriría esos costos en el mejor de los casos.
- Evidencia: [research 06 §2.3](../research/06-inventario-privado-baratijas-nombres-2026-09-28.md).

## H-424 · 2026-09-27 · [Investigación 06] Economía de un pedido contraentrega en Colombia, de fuentes secundarias no oficiales: flete 10,000–25,000 COP, comisión de plataforma 3–7 %, CPA 15,000–30,000 COP, entrega exitosa 65–80 %
- Cifras de blogs especializados en dropshipping contraentrega LATAM (bibliografía del documento 06; ninguna es de Dropi directamente): flete urbano hasta 1 kg 10,500–15,000 COP, zona especial/rural 18,000–25,000; comisión de la transportadora por recaudo contraentrega 3–5 % del valor declarado (mínimo ≈ 3,000 COP); comisión de la plataforma (Dropi) 3–7 % del valor del producto; costo por compra (CPA) en Meta/TikTok Ads 15,000–30,000 COP (un caso citado: 18,000–28,000 para productos de 90,000–180,000 COP); costo de confirmar un pedido 1,000–5,000 COP; tasa de entrega 65–80 % con confirmación previa, 50–60 % sin ella; costo logístico de una devolución 15,000–35,000 COP; un ejemplo propio de un autor: con 75 % de entrega exitosa, el costo de las novedades distribuido entre los pedidos entregados fue 26,831 COP en un caso real.
- Cálculo propio (no de una fuente única) a partir de esas cifras: un pedido entregado carga entre ≈ 30,500 y ≈ 65,800 COP de costos antes de ganancia.
- Evidencia: [research 06 §2.2 y bibliografía](../research/06-inventario-privado-baratijas-nombres-2026-09-28.md).

## H-425 · 2026-09-27 · [Investigación 06] El margen relativo excluye candidatos con menos plata real por unidad que el precio mínimo: mediana 5,000 COP frente a 11,000 COP
- SQL de solo lectura sobre `cv2.7`: de 8,004 candidatos excluidos solo por `precio_bajo` (precio < 17,000 COP, margen relativo ya ≥ 0.20), la mediana de margen absoluto es 11,000 COP (28.3 % ≥ 20,000; 38.2 % ≥ 15,000). De 7,698 candidatos excluidos solo por `margen_bajo` (margen relativo < 0.20, precio ya ≥ 17,000), la mediana es 5,000 COP (20.8 % ≥ 20,000; 25.0 % ≥ 15,000).
- El filtro de margen relativo hace, en mediana, más trabajo real que el de precio mínimo — pero H-422 muestra que el de precio mínimo también deja fuera casos con mucho margen absoluto cuando el precio de costo es bajo.
- Evidencia: [research 06 §2.4](../research/06-inventario-privado-baratijas-nombres-2026-09-28.md).

## H-426 · 2026-09-27 · [Investigación 06] 6 patrones de nombre distinto para el mismo producto en 38 pares SAME/VARIANT sin ninguna palabra en común entre títulos
- De 377 pares etiquetados (fuente CLAUDE: 280 SAME, 97 VARIANT, 1,498 DIFFERENT, 79 UNSURE), 38 pares SAME/VARIANT tienen Jaccard de palabras (≥ 3 letras) = 0. Patrones, con ejemplos por `product_id`: (a) sinónimo regional (morral/maleta/bolso/canguro; audífonos/auriculares; máquina de afeitar/afeitadora/patillera; estante/repisa/bandeja); (b) español/inglés (freidora de aire/air fryer; pistola de masaje/massage gun); (c) marca frente a genérico (Bharara King ↔ «perfume ... edp»; Q-Lion ↔ «potenciador cápsula»; Geemy ↔ «gm566»); (d) código de proveedor persistente (H-427); (e) error tipográfico o transliteración (comprensor/compresor; ashawagandha/ashawanda); (f) título no informativo en un lado (H-428).
- Evidencia: [research 06 §3.2](../research/06-inventario-privado-baratijas-nombres-2026-09-28.md).

## H-427 · 2026-09-27 · [Investigación 06] En 2 de los 38 pares, un código corto de proveedor (tipo SKU) persiste igual en ambos títulos aunque el resto del texto cambie del todo
- Ejemplos: productos 274796↔399371, ambos títulos incluyen «a9» («mini cámara espía a9 gravador voz wifi» ↔ «camara a9 con imán y wifi, recargable»); productos 1724282↔1923992, ambos incluyen «k9» («micrófono inalámbrico k9» ↔ «microfono solapa sencillo k9 tipo c + p»). Ninguno de los dos casos comparte ninguna otra palabra de ≥ 3 letras.
- Señal léxica barata (una expresión regular sobre tokens alfanuméricos cortos) que hoy no participa en `retrieval-v2` ni en las bandas de `bands-v3`/`bands-v4`.
- Evidencia: [research 06 §3.4](../research/06-inventario-privado-baratijas-nombres-2026-09-28.md).

## H-428 · 2026-09-27 · [Investigación 06] 2 de 377 pares etiquetados tienen un título no informativo en un lado («en modificación», una frase publicitaria) en vez de un nombre de producto
- Productos 670768 y 314656 tienen como título literal «en modificacion» en dos pares distintos; el producto 603040 tiene como título una frase de marketing («si prefieres los zumos naturales y frescos…») en vez de un nombre. No es un problema de sinónimos sino de higiene de datos: ningún diccionario de sinónimos recupera un producto cuyo título no lo describe.
- No medido cuántos hay en todo el catálogo (fuera de alcance de esta tarea; D-406).
- Evidencia: [research 06 §3.2](../research/06-inventario-privado-baratijas-nombres-2026-09-28.md).

## H-429 · 2026-09-27 · [Investigación 06] Seis compuertas de valor alternativas sobre `cv2.7`: entre 13,819 y 20,457 entregables (frente a 22,710 actuales); solo la que quita el piso de precio distingue bien los dos casos de H-422
- Sobre el pool de 40,121 candidatos que pasan todas las reglas de la compuerta salvo precio/margen (SQL de solo lectura, `cv2.7`): (A) actual, precio ≥17,000 y margen relativo ≥0.20 → 22,710; (B) precio ≥17,000 y margen absoluto ≥20,000 → 19,795; (C) precio ≥17,000 y margen absoluto ≥25,000 → 16,130; (D) precio ≥15,000, margen absoluto ≥20,000 y margen relativo ≥0.15 → 19,602; (E) margen absoluto ≥20,000 y margen relativo ≥0.20 **sin piso de precio** → 20,457; (F) precio ≥17,000 y margen absoluto ≥30,000 → 13,819.
- Solo (E) rescata al producto 136588 (H-422) y sigue excluyendo al 2011689; ninguna de las demás lo hace porque las dos exigen precio ≥15,000-17,000 COP.
- No se aplicó ninguna: son simulaciones de solo lectura para comparar antes de proponer un cambio (D-404).
- Evidencia: [research 06 §2.5](../research/06-inventario-privado-baratijas-nombres-2026-09-28.md).
## H-460 · 2026-09-27 · [Higiene] `listing_kind` no marcaba «despacho express/asegurado», un «PEDIDO» suelto ni ebooks; 10 de 194,566 `PRODUCT` activos cambian, 0 falsos positivos revisados
- H-415 señaló 3 ejemplos concretos (156592, 577848, 1909466) que `classify_listing` dejaba `PRODUCT`. SQL de solo lectura sobre `mse_dev` (agente-higiene-3, rama `fix/listing-kind-3`): «despacho» seguido de `express`/`prioritari[oa]`/`asegurado` (nunca solo «despacho prioritario», que ya cubría una regla existente) aparece en 5 títulos (156592, 188091, 359407, 577848, 2077132; el sexto, `989878` «Despacho Gafas», es un producto real y no debe atraparse); un título completo `pedido(s)` aparece en 1 (1909466).
- Se corrió `classify_listing` real (no una aproximación en SQL) de esta rama sobre los 194,566 listings activos `PRODUCT` de `mse_dev`: exactamente 10 cambian de tipo por las reglas nuevas (5 `SHIPPING_FEE`, 4 `DIGITAL`, 1 `SERVICE_OR_ADJUSTMENT`); otros 15 ya deberían cambiar con reglas *viejas* pero son backlog de productos nuevos sin higiene todavía (`normalize_products` pendiente, no un bug de esta rama).
- Se probaron a mano los falsos positivos más obvios antes de fijar el patrón: «Despacho Gafas» (85,000 COP, producto real) queda `PRODUCT` porque «gafas» no está en la lista cerrada de palabras; «Ajuste de pedido» sigue cubierto por la regla `price_adjustment` existente, no por la nueva (que exige título completo). 0 falsos positivos en la muestra revisada.
- Evidencia: [`docs/evidencia/2026-09-28-listing-kind-3.md`](../evidencia/2026-09-28-listing-kind-3.md); reglas en `docs/hygiene.md` §3; commit en `fix/listing-kind-3`.

## H-461 · 2026-09-27 · [Higiene] Los 2 «productos digitales» de ejemplo de H-415 (40 días de viaje…, Millonario Instantaneo…) son libros físicos reales, no ebooks: H-415 los caracterizó mal
- Ninguno de los 2 títulos que H-415 citaba como «producto digital» (2244985, 2245087) contiene `ebook/pdf/curso/audiolibro/libro digital`; una regla de título no puede ni debe atraparlos.
- SQL de solo lectura: ambos son de la tienda «Mercado Libros» (`raw_data->'user'->>'store_name'`), que vende 251 libros físicos reales y conocidos (4 tomos de Harry Potter, «El Principito», «Padre Rico Padre Pobre»…) a 10,900–75,000 COP; donde hay peso/dimensiones (≈40 de 251) siempre es el mismo formato de bolsillo (1.00 kg, 1×16×21 cm). Los 2 productos en cuestión no tienen `description`/`weight`/`dims`, pero eso es la norma en esa tienda (≈84 % de sus 251 productos, incluidos Harry Potter y El Principito), no una señal de «digital».
- No se creó ninguna regla para «detectar» estos 2 casos: quedan `PRODUCT` a propósito. El «patrón digital» de 44 títulos que citaba H-415 a las 22:41 no se pudo reproducir con una regla de título segura salvo para los 4 ebooks reales de H-460; si el conteo de 44 salió de otra heurística (p. ej. tienda/categoría), no quedó documentada y no se puede auditar.
- Evidencia: [`docs/evidencia/2026-09-28-listing-kind-3.md`](../evidencia/2026-09-28-listing-kind-3.md) §1.4.

## H-465 · 2026-09-27 · [Ganadores] `ranking-v3` simulado sobre `cv2.7` confirma H-429(E) exacto: 20,457 entregables frente a 22,710 de `ranking-v2m` (D-405)
- `cv2.7` está entero puntuado con `ranking-v2m` (116,310 filas, un solo `ranking_version`); `ranking-v2m` y `ranking-v3` comparten cada regla salvo `sale_price_min_cop` (apagada en v3) y el nuevo `margin_abs_min_cop` (20,000 COP), así que v3 se simula por SQL desde `ranking_breakdown` ya persistido, sin repuntuar (D-405 lo exige de solo lectura). SQL de solo lectura: `docs/evidencia/2026-09-28-ranking-v3/01-v3-vs-v2m-cv2.7.sql`.
- 49,802 candidatos: **22,710 entregables con `ranking-v2m`**, **20,457 con `ranking-v3`** (−9.9 %) — coincide dígito a dígito con la simulación de H-429(E) del 2026-09-27. 4,516 pierden (margen absoluto < 20,000 COP), 2,263 ganan (antes excluidos solo por `precio_bajo`, con margen absoluto ≥ 20,000).
- Evidencia: [2026-09-28-ranking-v3.md §1](../evidencia/2026-09-28-ranking-v3.md).

## H-466 · 2026-09-27 · [Ganadores] Los 792 clústeres de alta rotación de inventario privado (H-415) confirman 117 entregables con `ranking-v2m`; `ranking-v3` sube a 129 (+12 netos), rescatando solo casos de margen absoluto sano
- Misma consulta base de H-415 (`docs/evidencia/2026-09-27-demanda-inventario-privado-top.sql`) sin el `LIMIT 40`, con `k=1` y rotación ≥ 50: **792 clústeres, 414 candidatos, 117 entregables con `ranking-v2m`** — confirma H-415 exacto. Con `ranking-v3` simulado: **129 entregables** (36 ganan, 24 pierden).
- Los 36 que ganan estaban excluidos **solo** por `precio_bajo` y los 36 tienen margen absoluto ≥ 20,000 COP (20,000–76,000) y relativo 0.57–0.90 — incluye el caso ya conocido de H-422 (clúster 467532, producto 136588 «medias terapia magnética», rotación 1,534). Ninguno de los 36 es un rescate «solo por precio bajo»: cumple D-405 (el gate no debería rescatar sin margen sano).
- Los 24 que pierden pasaban precio y margen relativo pero su margen absoluto crudo es < 20,000 COP; el de mayor rotación del conjunto (clúster 496502, 4,248 unidades, precio 17,500 / sugerido 33,000, margen absoluto 15,500) queda excluido pese a tener la demanda medida más alta de los 792 — costo esperado del piso, ya señalado en D-393.
- Evidencia: [2026-09-28-ranking-v3.md §2](../evidencia/2026-09-28-ranking-v3.md).

## H-467 · 2026-09-27 · [Ganadores] Los 57 entregables de `ranking-v3` con costo < 5,000 COP (H-422/H-429) confirmados exactos; revisión a ojo: 53 productos plausibles, 2 dudosos
- SQL de solo lectura sobre `cv2.7`: **57 filas**, coincide exacto con la simulación de H-422/H-429 (0.28 % de los 20,457). Costo 2,500–4,990 COP, sugerido 23,000–40,000, margen absoluto 20,000–36,000.
- Revisión manual (título, costo, sugerido): 53 de 57 son bisutería/ferretería menor plausible a ese precio (pines de uñas, esferos, tajalápices, adaptadores, llaveros, cables). 2 dudosos: clúster 546629 «caja blanca envios» (2,800/25,000, el título describe un empaque, no el producto — posible no-producto mal clasificado) y clúster 486183 «cinta para enmascarar adhesiva 20m 1/2 ̈» (título con un carácter roto, U+0308 suelto — calidad de dato, no error de precio).
- Evidencia: [2026-09-28-ranking-v3.md §3](../evidencia/2026-09-28-ranking-v3.md), salida completa en [05-baratos-menos-5000-salida.txt](../evidencia/2026-09-28-ranking-v3/05-baratos-menos-5000-salida.txt).

## H-468 · 2026-09-27 · [Ganadores] Los 57 entregables baratos de `ranking-v3` deben su margen absoluto a un sugerido inflado (5.0–10.0× la venta): con margen acotado (`markup_cap` 3.2×) ninguno pasaría
- Medido sobre los 57 de H-467: cociente sugerido/venta (`markup`) entre 5.01× y 10.00× (mediana 8.00×), todos por encima del `markup_cap` (3.2×) que `winner_score_v2` ya usa para no creerle al sugerido más allá de ese punto (`docs/winners-v2.md §12.3`). Si `margin_abs_min_cop` se aplicara al margen **acotado** (`min(sugerido, 3.2×venta) − venta`) en vez del crudo, **0 de las 57 pasarían**.
- Medido también sobre los 36 rescates limpios de H-466: `markup` 2.33×–8.32× (mediana 3.48×), venta 6,000–16,500 COP — más moderado que los 57 baratos pero la mayoría también por encima de 3.2×. Una guarda de margen acotado no es gratis: afectaría también a una parte de los rescates de alta rotación, no solo a los baratos; falta medirla sobre el conjunto completo de 20,457 antes de decidir.
- Evidencia: [2026-09-28-ranking-v3.md §3 (propuesta)](../evidencia/2026-09-28-ranking-v3.md); propuesta **no implementada**, D-445.

## H-469 · 2026-09-27 · [Higiene] Un pseudoproducto «pedido <nombre>» (H-415) ya es entregable hoy con `ranking-v2m` y sigue siéndolo con `ranking-v3`: no es un problema nuevo del piso de margen
- De 8 candidatos de `cv2.7` con «despacho» o «pedido» en el título, 7 fallan `margen_bajo` o `titulo_generico` (sugerido ≈ venta en los pedidos personalizados reales, o título de una sola palabra) en ambos rankings. 1 (clúster 525985, «pedido arlethh», 18,000/58,000, margen absoluto 40,000) **ya es `is_deliverable = true` con `ranking-v2m` en `cv2.7` hoy** (`rank_v2` 10,687) y sigue siéndolo con `ranking-v3`: un nombre propio en el título no dispara `titulo_generico` (≥ 2 palabras informativas) ni ninguna otra regla.
- No es un defecto introducido por `ranking-v3` (ya pasaba con `ranking-v2m`); la regla de higiene h2 de D-440 (title «PEDIDO» suelto → `SERVICE_OR_ADJUSTMENT`) tampoco lo alcanza porque el título no es solo «pedido». Queda para quien mantenga la higiene, fuera del alcance de esta tarea.
- Evidencia: [2026-09-28-ranking-v3.md §4](../evidencia/2026-09-28-ranking-v3.md), SQL en [08-pseudo-productos-pedido.sql](../evidencia/2026-09-28-ranking-v3/08-pseudo-productos-pedido.sql).
<!-- agente-proveedores-2: H-450 … H-459 (identidad de proveedor sg-v2 por catálogo compartido; rama feat/supplier-identity-v2). Evidencia: docs/evidencia/2026-09-28-supplier-identity-v2.md -->

## H-450 · 2026-09-27 · [Proveedores] La hora de subida de cada foto está en su nombre de archivo, y dos cuentas que suben la misma foto en el mismo minuto son una operación común
- Dropi nombra la galería `colombia/products/<id>/<epoch de 10 dígitos><nombre original>` (86 % de las fotos, muestra de 9,711 a las 23:20): el reloj de `b08` son `916378/1718472231X8 2.jpg`, `916381/1718472375…`, `916382/1718472385…` (3 cuentas, 154 s, IDs casi consecutivos). `products.created_at` es la hora de carga en MSE y no sirve.
- Pares de productos de cuentas distintas con un pHash exacto común (pHash de 2–10 cuentas), cuentas que `sg-v1` no une: 19.1 pares/s a 0–1 min, 2.9 a 1–10 min, 0.37 a 10–60 min, 0.0031 a 6–24 h, 0.0014 a 1–7 días. En 10 min se esperan ≈ 1 par por azar y hay 2,694 (166 parejas de cuentas; 89 con ≥ 3 productos).
- Consecuencia: la foto compartida sola no dice nada (fotos de fábrica), la co-subida repetida sí. Es la base de `co_upload` (D-430).
- Evidencia: [evidencia §2.1](../evidencia/2026-09-28-supplier-identity-v2.md), [`densidad-co-subidas.txt`](../evidencia/supplier-identity-v2/densidad-co-subidas.txt).

## H-451 · 2026-09-27 · [Proveedores] `sg-v2` une 12 de las 14 parejas de `b08` (`sg-v1`: 2); las dos que faltan no comparten nada medible
- Con el trío del reloj como 3 parejas: `sg-v1` 2/14, `sg-v2` 12/14 (11/13 sin la pareja que el lote marca débil). Se pierden «pppp» / CUADRA2.DROP (ninguna foto ni archivo en común en la BD) y «estilo distribuidora» / «distribuidora estilo» (1 listado idéntico, nombre genérico «estilo», sin co-subidas).
- Evidencia: [evaluación §1](../evidencia/supplier-identity-v2/evaluacion.md).

## H-452 · 2026-09-27 · [Proveedores] Los 86 enlaces nuevos de `sg-v2`: 54 SAME, 32 UNSURE, 0 DIFF; 0 de 60 negativas al azar unidas
- Revisión a mano de 188 parejas (títulos, precios, horas, IDs, nombres, ciudades, textos): enlaces nuevos 86 = 54 SAME / 32 UNSURE / 0 DIFF (precisión 0.63 contando UNSURE como error; 54/54 sobre las decididas). Positivas con evidencia que ninguna regla usa (mención del nombre o el teléfono de la otra cuenta, ciudades): `sg-v1` 0/10, `sg-v2` 6/10. 60 parejas al azar que comparten una foto con otro precio o título: 0 unidas.
- Las 28 UNSURE de `co_upload` (co-subidas a minutos, precios o títulos distintos) tienen el perfil de las 28 parejas que `sg-v1` ya une por teléfono y tienen ≥ 3 co-subidas: solo 7 de estas pasarían el criterio estricto de la revisión (mediana Δt 174 s frente a 189 s; % idénticas 0.50 frente a 0.60). El criterio es conservador; las UNSURE se parecen a negocios confirmados.
- Umbral: con 2 co-subidas entran 17 enlaces más (12 UNSURE); con 4 salen 8 (5 UNSURE, 3 SAME).
- Evidencia: [evaluación §2–§3b](../evidencia/supplier-identity-v2/evaluacion.md), [`validacion-parejas.csv`](../evidencia/supplier-identity-v2/validacion-parejas.csv).

## H-453 · 2026-09-27 · [Proveedores] Mucho catálogo idéntico sin co-subidas no se puede decidir: perfumerías con 80 listados iguales
- 359 parejas de cuentas comparten ≥ 1 listado idéntico (foto + precio + título casi igual). Las que más, sin co-subidas, son perfumerías con fotos de marca (80 listados idénticos, 61 % del catálogo menor, subidos con meses de diferencia) y tiendas con 5–46 listados idénticos: 20 revisadas, todas UNSURE. Una regla por proporción de catálogo las uniría sin evidencia; `sg-v2` no la usa.
- Evidencia: [evidencia §2.2](../evidencia/2026-09-28-supplier-identity-v2.md), conjunto `dificil` del CSV.

## H-454 · 2026-09-27 · [Proveedores] Riesgo que queda en `co_upload`: redes de tiendas aliadas que publican el catálogo de un importador a la vez
- TIENDAS TOP (75), MAEVA SHOP, PERLAZA SHOP y Discomercial (Cali) suben los mismos cosméticos importados con los mismos precios, intercalados en minutos (IDs 2137644–2137667 para el mismo producto en las 4), pero cada cuenta usa su esquema de SKU y su bodega. Puede ser un importador con 4 vitrinas o 4 revendedores; `sg-v2` los une (4 cuentas; `b08` marcaba débil la pareja 75 / 269883). Casos parecidos más pequeños: el trío de Cali CALISHOP / XPACEFY / tienda la herramienta y cuentas «IMPORTACIONES <apellido>» de 13–15 productos creadas a la vez.
- Evidencia: [evidencia §4](../evidencia/2026-09-28-supplier-identity-v2.md).

## H-455 · 2026-09-27 · [Proveedores] Las bodegas no identifican al negocio: cada cuenta tiene la suya
- De 7,150 bodegas de `raw_data.warehouse_product`, 7,128 son de una sola cuenta y 9 de más de 4 (agencias). De las 157 parejas que `sg-v1` une (mismo teléfono en su mayoría), 134 tienen bodega las dos y solo 4 comparten una. Confirma que no se usen (H-248, D-220).
- Evidencia: [`bodegas.txt`](../evidencia/supplier-identity-v2/bodegas.txt).

## H-456 · 2026-09-27 · [Proveedores] Con `sg-v2`, 4,062 clústeres de `cv2.7` bajan de k y 2,129 llegan a k = 1 (1,952 de 2 a 1)
- Mismas cuentas y listados de hoy, en memoria: 71 identidades menos (7,603 → 7,532 con 7,736 cuentas), 140 cuentas cambian de grupo, 98 parejas de cuentas pasan a ser el mismo proveedor, 0 dejan de serlo; los grupos nuevos tienen ≤ 4 cuentas.
- En `cv2.7`: 4,062 clústeres bajan de k; 2,129 llegan a k = 1 (1,952 desde 2, 134 desde 3, 43 desde 4), 944 pasan de k > 2 a ≤ 2, 669 de 3 a 2. Por la unión que los baja: 3,048 solo por uniones SAME, 1,014 por alguna UNSURE. Ninguno es candidato hoy (con k = 2 no hay candidatos, H-410); cuántos lo serían **no se midió** (referencia: los k = 1 con 2 listados son candidatos en un 50 %, y los que ya tenían más cuentas que identidades por `sg-v1`, en un 33 %).
- Evidencia: [evidencia §5–§6](../evidencia/2026-09-28-supplier-identity-v2.md), [`build-sg-v2-dryrun.md`](../evidencia/supplier-identity-v2/build-sg-v2-dryrun.md) §6b y §9.

## H-457 · 2026-09-27 · [Proveedores] `sg-v1` solo compara nombre de tienda con nombre de tienda: pierde «UNMERCO» = persona «Unmerco» y parecidos
- Casos: UNMERCO (22984 tienda / 556521 persona), King Jackets, TIENDA NIIX (persona de VYLEX), NITROX DETAILING, Nature Market, RIMA, IRGUS, SEENCOM FITOVIT; y mismo nombre de tienda sin persona ni ciudad común (GHORA MASTER, PRAIE, GOLVER, Laboratorio Distrinaturales, MODA LANDAZURY de H-253). `name_catalog` (nombre común + catálogo) da 27 enlaces nuevos: 23 SAME, 4 UNSURE (personas Francis, Salazar, josue; «innovatech» con una sola foto de fábrica).
- Evidencia: [evaluación §2](../evidencia/supplier-identity-v2/evaluacion.md), conjunto `pos_indep` del CSV.
<!-- agente-ui-filtros: H-440 … H-449 (rama feat/saturacion-n). Evidencia: docs/evidencia/2026-09-28-explorador-saturacion.md -->

## H-440 · 2026-09-27 · [Ganadores] Con π = 0.6897 los productos de 2 proveedores solo entran en «hasta 3» y «hasta 4», y los de 3 o 4 no entran en ninguna vista
- Explorador `sat-v1` escrito en `cv2.7` (23:21): P(S ≤ m) del mismo posterior de v1 y la FDR de v1 (α 0.10, lfdr ≤ 0.20) por m. Vista / entregables: **≤ 1: 34,144 / 15,730 · ≤ 2: 49,802 / 22,710 (la lista del tester) · ≤ 3: 56,567 / 26,166 · ≤ 4: 61,303 / 28,510**; con ganancia ≥ 20,000 COP: 12,614 / 18,194 / 20,896 / 22,745.
- Entregables con k = 2: 0 en ≤ 2, **669 en ≤ 3, 959 en ≤ 4**. P(S ≤ 4) media por k: 0.751 (k = 1), 0.248 (k = 2), **0.049 (k = 3), 0.008 (k = 4)**; ningún k = 3 o 4 llega a 0.8. Un k = 1 sin parecidos pendientes tiene P(S ≤ 1…4) = 0.908 / 0.978 / 0.994 / 0.9985: lo que no vemos del catálogo (31 %) pesa más que el número observado.
- En la cabeza de los k = 2 hay clústeres cuyas dos «identidades» parecen el mismo negocio («King Jackets» / «king Jackets COL»): refuerza H-413.
- Evidencia: [evidencia §3](../evidencia/2026-09-28-explorador-saturacion.md), [informe-cv2.7.md](../evidencia/explorador-saturacion/informe-cv2.7.md).

## H-441 · 2026-09-27 · [Ganadores] `winners_v2.breakdown` guarda como mucho 10 unidades pendientes: el 35.5 % de los clústeres con k ≤ 4 de `cv2.7` no se puede reconstruir exacto
- 73,723 de 114,302 clústeres (1 ≤ k ≤ 4) tienen todas sus unidades: su P(S ≤ 2) reconstruida difiere de la guardada ≤ 1.9 × 10⁻⁴. Los otros **40,579** solo dan una cota superior de P(S ≤ m); 3,398 de ellos podían entrar en una vista y se re-puntuaron con los parámetros del build fijados (|ΔP(S ≤ 2)| mediana 0, p90 0, máx. 0.059 por las etiquetas `b08` importadas después; k igual en los 3,398). Los 37,181 restantes quedan fuera de las vistas 1, 3 y 4.
- La primera corrida (22:43) dejaba seleccionar con la cota: m = 3 / 4 salían 57,608 / 63,332 en vez de 56,567 / 61,303.
- Evidencia: [evidencia §3.2, §5](../evidencia/2026-09-28-explorador-saturacion.md).

## H-442 · 2026-09-27 · [Ganadores] La vista «1 proveedor» la limita la FDR del conjunto y las de 2–4 el tope local; las cuatro salen anidadas sin forzar
- m = 1: FDR del conjunto 0.100 (corte P = 0.837), los 34,144 son candidatos v1. m = 2 (anclada a `is_candidate`), 3 y 4: FDR 0.055 / 0.039 / 0.030 con corte 0.800 = el tope lfdr ≤ 0.20. Ningún clúster entra en una vista solo por la unión con las anteriores (`added_by_nesting = 0`).
- Evidencia: [dry-run JSON](../evidencia/explorador-saturacion/explorer-cv2.7-dryrun.json) (`explorer.views`).

## H-443 · 2026-09-27 · [Entorno] Re-puntuar una muestra de clústeres sin `only_evidence_pairs` carga las 11.2 M filas de `ps2`: MemoryError con el vectorizador vivo
- 22:52: `score_winners_v2 --explorer-only` (re-puntuación de 3,398 clústeres, 148,075 pares) cayó en `load_pair_scores` con 2.3 GB de memoria comprometida libre (vectorizador 6.8 GB, VM de WSL 12 GB); `bash` no podía crear procesos. Con solo los pares de la muestra corrió en 197 s (commit `f2a9fb1`).
- Evidencia: [log](../evidencia/explorador-saturacion/log-dryrun-memoryerror.txt).

## H-444 · 2026-09-27 · [Demanda] Solo el 2.3–2.4 % de los entregables de cada vista tiene dropshippers con inventario privado
- Clústeres con k ≤ 4 con inventario privado de otros usuarios (H-414): 3,608; con rotación > 0: 2,457. Entregables con demanda: 355 de 15,730 (≤ 1), 524 de 22,710 (≤ 2), 621 de 26,166 (≤ 3), 687 de 28,510 (≤ 4). Como filtro u orden («señal de demanda») sirve para destacar pocos productos, no para ordenar la lista entera.
- Evidencia: [evidencia §3.3](../evidencia/2026-09-28-explorador-saturacion.md).

<!-- agente-cuentas: H-470 … H-474 (verificación de los enlaces dudosos de sg-v2, D-396). Evidencia: docs/evidencia/2026-09-27-sg-v2-verificacion.md -->

## H-470 · 2026-09-27 · [Proveedores] De las 32 uniones dudosas de `sg-v2`, 28 son el mismo proveedor, 1 no y 3 no se pueden decidir (96.6 % entre las decididas); 14 de sus 15 grupos ≥ 3 son un proveedor
- Revisión a mano (una revisora) de las 32 UNSURE del autor (H-452) y de las 54 parejas que `sg-v2` une dentro de sus 15 grupos de ≥ 3 cuentas, con un dossier por pareja generado por script (co-subidas con archivo, IDs, precio y stock; SKU privados; agotados; orden de subida). Lista recalculada en memoria a las 23:25 (7,744 cuentas): los mismos 86 enlaces nuevos.
- UNSURE del autor: SAME_BUSINESS 28 (23 un operador con varias cuentas, 5 la red de Cali con stock común), DIFFERENT 1 (65024 / 65102), UNSURE 3 → **28 / 29 = 0.966** (Wilson 95 %: 0.83–0.99). Por enlace: `co_upload` 26 / 1 / 1; `name_catalog` 2 / 0 / 2.
- Grupos ≥ 3: 14 de 15 son un proveedor (0.933); el que no (23987) lo es por un enlace de `sg-v1` (H-474). Parejas nuevas dentro de los grupos: 53 de 54; las 26 uniones directas SAME del autor se confirman todas.
- Los 86 enlaces nuevos (con la etiqueta del autor donde no se revisó): 82 SAME, 1 DIFFERENT, 3 UNSURE → 0.988 (0.93–1.00).
- Evidencia: [evidencia §0–§3](../evidencia/2026-09-27-sg-v2-verificacion.md), [`verificacion-cuentas.csv`](../evidencia/supplier-identity-v2/verificacion-cuentas.csv).

## H-471 · 2026-09-27 · [Proveedores] La hora del nombre de archivo no es la de subida en el 88 % de los productos con ID ≤ 404,010: Dropi reescribió sus galerías en 6 días de diciembre de 2023
- De 8,402 productos activos con hora (1 de cada 20), 728 (8.7 %) tienen la primera hora de galería el 6, 7, 11, 12, 19 o 20 de diciembre de 2023; de los 807 con `product_id` ≤ 404,010, 707 (88 %). En esos días la hora baja cuando sube el ID (corr −0.79): una migración en lote en orden descendente de `product_id`.
- Dos productos con la misma foto e IDs parecidos reciben horas a segundos o minutos y parecen co-subidos. De los 61 enlaces nuevos con `co_upload`, 11 tienen alguna co-subida así y 7 tienen menos de 3 fuera de esos días; en 2 no hay nada más (65024 / 65102 → DIFFERENT; 10156 / 12067 → UNSURE). Matiza H-450: la hora vale para los productos creados desde ≈ septiembre de 2023; para los anteriores solo vale la contigüidad de IDs.
- No medido: cuánto infla este efecto la tabla de densidad de H-450.
- Evidencia: [evidencia §4](../evidencia/2026-09-27-sg-v2-verificacion.md).

## H-472 · 2026-09-27 · [Proveedores] La red de Cali de H-454 comparte stock: sus agotados van sincronizados (23 parejas de productos en 0 en las dos cuentas, 3 en una; ≈ 0.4 por azar)
- TIENDAS TOP, MAEVA SHOP, PERLAZA SHOP y Discomercial crean cada producto de una línea de cosmética con segundos o minutos de diferencia (24–29 abr-2026), con el mismo precio y título. De las 200 parejas de productos con foto común, 23 están en stock 0 en las dos cuentas y solo 3 en una (cada cuenta tiene el 3–7 % de sus productos en 0). Comparten además códigos de artículo del importador; cada una conserva su bodega y su esquema de SKU.
- Por D-396 (stock y catálogo subido a la vez) son **un proveedor**: las 6 parejas son SAME_BUSINESS. Límite: es una sola foto del stock (no hay historial).
- Evidencia: [evidencia §5](../evidencia/2026-09-27-sg-v2-verificacion.md).

## H-473 · 2026-09-27 · [Proveedores] Las co-subidas de 2–10 min son un operador que cambia de cuenta: 26 de las 28 dudosas de `co_upload` tienen evidencia de un solo negocio fuera de la regla
- Lo que decidió las SAME: archivos privados (capturas, imágenes de ChatGPT o WhatsApp, nombres tecleados al azar) subidos por las dos cuentas a minutos de crearse; SKU privados comunes (hasta 273: «anl011», «bt002», «dtronik»…) o el mismo esquema de SKU; IDs consecutivos en muchas sesiones; subida en secuencia estricta (las 5 cuentas «IMPORTACIONES <apellido>», una tras otra cada 4–10 min, en 10 días).
- El criterio estricto de la revisión del autor (mediana ≤ 120 s o ≥ 80 % idénticas) era demasiado conservador: las SAME tienen medianas de 16 a 541 s. No hace falta subir K ni acortar la ventana de 10 min.
- Evidencia: [evidencia §2, §7](../evidencia/2026-09-27-sg-v2-verificacion.md).

## H-474 · 2026-09-27 · [Proveedores] `sg-v1` une por nombre + ciudad a un mayorista con su revendedor («PERFUMERIA MAYORISTA»): es el único grupo ≥ 3 de `sg-v2` que no es un proveedor
- 23987 (desde 2023) y 513124 / 608117 (2025) se llaman «Perfumeria Mayorista» en Bogotá; no comparten SKU, co-subidas ni stock igual (0 de 18), y las de 2025 reutilizan fotos de 23987 una mediana de 6 meses después a una mediana de +57 % de precio. `sg-v2` añade 537023 (Perfumeria Imperio), que sí es el mismo negocio que 513124 / 608117. Un `name_city` con un nombre de palabras genéricas («perfumeria», «mayorista») es frágil.
- Evidencia: [evidencia §6](../evidencia/2026-09-27-sg-v2-verificacion.md).
## H-475 · 2026-09-27 · [Etiquetas] `b05`+`b08` juntos dan 938 pares de la verificación del top-300 de `cv2.7` (5 positivos confirmados, 36 UNSURE, 897 DIFFERENT); un piso de similitud por sí solo apenas filtra
- El 95 % de los DIFFERENT (855/897) ya está en banda REJECT, que por diseño solo entra a la cola `verif` si `visual_cos` o el título (MiniLM/bge) llega a 0.85 (mediana de título entre esos REJECT-DIFFERENT: 0.877), muy cerca del mínimo medido entre los 41 positivos/UNSURE (título 0.6801, visual 0.2898). `phash_min_hamming` y `price_ratio` no separan (el máximo entre los positivos/UNSURE está pegado al de los DIFFERENT; el `price_ratio` de los positivos/UNSURE cubre casi todo [0.006, 1.0]).
- Evidencia: [2026-09-27-verif-queue-2.md §1-2](../evidencia/2026-09-27-verif-queue-2.md).

## H-476 · 2026-09-27 · [Etiquetas] Piso conjunto título ≥ 0.65 (máx. MiniLM/bge) + visual ≥ 0.28 (si se conoce) quita 33/897 DIFFERENT (3.7 %) sin tocar ningún positivo/UNSURE medido
- `title_cos_best ≥ 0.65` solo: 28/897 (3.1 %); `visual_cos ≥ 0.28` solo: 12/897 (1.3 %); combinados (hay que pasar los dos; un visual desconocido no descarta): 33/897 (3.7 %). Los umbrales quedan por debajo de los mínimos medidos entre los 41 positivos/UNSURE de `b05`+`b08` (título 0.6801, visual 0.2898): riesgo 0 medido.
- Evidencia: [2026-09-27-verif-queue-2.md §2](../evidencia/2026-09-27-verif-queue-2.md).

## H-477 · 2026-09-27 · [Etiquetas] El ahorro grande es deduplicar `verif:top` por (candidato, identidad rival): sin tope, 89 de 655 grupos traen 2-12 pares redundantes contra el mismo proveedor
- `verif:top` no deduplica por proveedor rival (a diferencia de `verif:text`, que ya trae `text_per_identity=1`). Agrupando los 829 pares `verif:top` de `b05`+`b08` por (lote, clúster candidato, `supplier_id` rival): 655 grupos, 89 con más de un par (263 pares en total). Con `max_per_identity=2` (conservando los más fuertes en el orden ya usado por la cola) se quitan 85/897 DIFFERENT (9.5 %) con 0 positivos/UNSURE perdidos; con `max_per_identity=1` se quitan 173/897 (19.3 %) pero se pierde 1 UNSURE de 36 (`1052717-1840032`): el proveedor rival 400258 tenía dos productos distintos (1840032/1840033) agrupados bajo la misma identidad y solo uno era el UNSURE. Recomendado: 2.
- Evidencia: [2026-09-27-verif-queue-2.md §3](../evidencia/2026-09-27-verif-queue-2.md).

## H-478 · 2026-09-27 · [Etiquetas] Un filtro de «misma categoría» no es seguro como regla dura: descarta 7 de los 41 positivos/UNSURE medidos, 2 de ellos VARIANT confirmados
- El 67 % de los DIFFERENT (602/897) comparte categoría con el candidato, pero exigirla habría descartado también `730369-866482` y `730378-866499` (piscinas de pelotas de distinto color, VARIANT confirmados con categorías de catálogo distintas) y 5 UNSURE más. Restringida solo a los pares en banda GRAY (que hoy entran sin ningún piso) sería segura sobre estos datos, pero solo quita 5/29 GRAY-DIFFERENT adicionales y exige llevar categorías a `verif_queue.py` (hoy no las consulta). No se implementa (D-456).
- Evidencia: [2026-09-27-verif-queue-2.md §2](../evidencia/2026-09-27-verif-queue-2.md).

## H-479 · 2026-09-27 · [Etiquetas] Estimación para un top-300: `max_per_identity=2` + `min_title=0.65` + `min_visual=0.28` deja 820 de 938 pares medidos (-12.6 %), 779 de 897 DIFFERENT (-13.2 %), 100 % de los positivos/UNSURE
- Cifra retrospectiva sobre `cv2.7` (`b05` top-100 + `b08` top-300, sin solapar); no se reexportó sobre `cv2.8` en esta tarea (alcance: solo lectura de la BD). Riesgo conocido: el orden de «más fuerte» dentro de un grupo usa banda + visual/título como proxy de `p_same` (no exportado a `pairs.json`, D-193); el par exacto que sobrevive podría diferir en producción, no el conteo agregado.
- Evidencia: [2026-09-27-verif-queue-2.md §4-5](../evidencia/2026-09-27-verif-queue-2.md).

## H-458 · 2026-09-28 · [Proveedores] El ajuste de la migración de diciembre de 2023 quita 3 enlaces de `sg-v2` y no parte ningún grupo: 65024/65102, 10156/12067 y 24933/32477
- Mismos datos para las dos versiones (23:56, 7,759 cuentas, 26,520 pares de productos): `sg-v2` del 27 87 enlaces nuevos frente a `sg-v1`, con el ajuste (D-434) 84. Caen 65024 / 65102 (DIFFERENT en la verificación, H-470), 10156 / 12067 (UNSURE) y 24933 / 32477 (SAME; su grupo sigue entero por 29544). Se deshacen 2 grupos de 2 cuentas (+2 identidades: 7,554 → 7,556); ninguno se parte; no aparece ningún enlace. Se quedan las co-subidas de la migración con IDs contiguos (15048 / 22728, 19953 / 30954).
- `cv2.7`: bajan de k 4,059 clústeres en vez de 4,068 y llegan a k = 1 2,126 en vez de 2,131; 10 clústeres suben 1 de k frente al `sg-v2` del 27; de k > 2 a ≤ 2, 946 en los dos.
- De 3,977 pares de productos co-subidos (≤ 10 min), 67 tienen las dos horas de la migración y ninguno una sola: 33 con IDs a > 20 dejan de contar. Por bloques de 50,000 IDs, los de < 400,000 tienen el 79–93 % de sus horas en los 6 días; los de ≥ 450,000, 0–12 %.
- El 87 frente a los 86 de H-452 es deriva de datos: 7689 / 73017 (conjunto `k2`, UNSURE) llegó a 3 co-subidas con un producto nuevo.
- Evidencia: [evidencia §11](../evidencia/2026-09-28-supplier-identity-v2.md), [`evaluacion-dic2023.md`](../evidencia/supplier-identity-v2/evaluacion-dic2023.md) §5, [`migracion-por-bloques.txt`](../evidencia/supplier-identity-v2/migracion-por-bloques.txt).

## H-485 · 2026-09-28 · [Etiquetas] Un anotador Sonnet a ciegas sobre `b08` parte 7 coincide con Opus en 54/58 pares decididos (93.1 %); los 4 desacuerdos son falsos positivos de Sonnet por «misma función, otra marca»
- Prueba ciega (00:11): mismo brief y protocolo, índices 390–454 de `b08` (65 pares). Sonnet: 52 DIFFERENT, 7 UNSURE, 4 SAME, 2 VARIANT; Opus: 63 DIFFERENT, 2 VARIANT. Coincidencia exacta 52/65; binaria entre decididos por ambos 54/58 = 0.931.
- Los 4 desacuerdos: Sonnet SAME/VARIANT donde Opus dijo DIFFERENT con razón visual concreta: termos de otro diseño (240322-2227291, 240322-2219338), aceites CBD de marcas distintas (327061-676036), antitranspirantes de marcas distintas (31578-837181). Sonnet además deja 7 UNSURE donde Opus decidió.
- Para la verificación de ganadores un falso SAME rechaza un candidato legítimo: el sesgo de Sonnet va en la dirección cara. CSV: `docs/evidencia/etiquetas-claude/batches/b08/prueba-sonnet/labels-part7-sonnet.csv` (no importado).

<!-- agente-recobrado: H-480 … H-484 (auditoría de copias no emparejadas de los ganadores de cv2.7 con búsqueda amplia por foto y título; sin rama, en desarrollo). Evidencia: docs/evidencia/2026-09-28-auditoria-recobrado.md -->

## H-480 · 2026-09-28 · [Ganadores] 11 de 60 entregables de `cv2.7` tienen el mismo artículo en otra identidad sin emparejar: ≈ 32 % de los 22,710 (IC 13–51 %)
- Muestra con semilla 20260928: top-20, 20 al azar de los puestos 21–2,000 y 20 del resto. Búsqueda en todo el catálogo activo (15 vecinos SigLIP + 5 bge de otra identidad `sg-v1`, palabras clave y búsqueda manual; 1,359 candidatos), cribado visual y 63 pares en detalle con el protocolo (D-215, D-370).
- Con copia SAME/VARIANT: top-20 3/20 (15 %, Wilson 5–36 %), 21–2,000 1/20 (5 %, 1–24 %), resto 7/20 (35 %, 18–57 %); estratificado ≈ 32 % (13–51 %), 28 % (9–46 %) con solo copias cargadas antes del corte T. Con los 4 ganadores que solo tienen UNSURE, 15 / 20 / 40 %.
- Rompen el «≤ 2 proveedores» (k real ≥ 3) 4 de 60 (ranks 6, 12994, 20876; 21276 solo con una copia posterior al corte). «Maleta parlante» (rank 20876, k = 1) la venden al menos 10 identidades más (8 antes del corte). Identidades extra: cota inferior.
- 5 pares ya tenían etiqueta (3 DIFFERENT, 2 UNSURE): 5/5 de acuerdo. Pares nuevos en `docs/evidencia/auditoria-recobrado/pares-juzgados.csv` (58, sin importar).
- Evidencia: [2026-09-28-auditoria-recobrado.md](../evidencia/2026-09-28-auditoria-recobrado.md) §5.

## H-481 · 2026-09-28 · [Recuperación] Las copias perdidas se parecen poco por coseno pero son el vecino visual nº 1: el piso 0.78 de `rv2` deja fuera 11 de los 12 pares no recuperados
- Coseno SigLIP de centroides de las copias: mediana 0.738 (0.644–0.815), solo 3/25 ≥ 0.78; los vecinos que resultaron otro producto, mediana 0.725 (14 % ≥ 0.78). La copia usa otra foto del mismo artículo (banner de tienda, fondo, foto en uso, caja). El máximo por imagen (`image_embeddings`) apenas cambia (la mayoría tiene 1 foto; sube en 2 pares, como mucho +0.014).
- Por puesto sí se ve: en 9 de 11 ganadores la copia es el vecino visual nº 1 de otra identidad; los 11 pares `no_recuperado` con foto están en los puestos 1–10 del ganador. No es mutuo: el ganador cae en el puesto 9–1,014 de la copia.
- Foto 1–3 ∪ título bge 1–3 = 357 pares para 60 ganadores (≈ 6 por ganador), 10 de 11 ganadores con copia, 3.9 % de positivos (0.6 % en `b08`). Las palabras clave y la búsqueda manual no añadieron ningún ganador.
- Evidencia: [auditoría §5 Tablas 2 y 4, §6](../evidencia/2026-09-28-auditoria-recobrado.md).

## H-482 · 2026-09-28 · [Bandas] `LOW_SIGNAL` rechazó 8 copias verdaderas de 5 ganadores que la recuperación sí había propuesto por título; `ps2` les dio `p_same` ≤ 0.03
- Causas de los 26 pares SAME/VARIANT: 12 no recuperados (11 por el piso visual, 1 sin embedding visual y bge 0.627), 8 REJECT `LOW_SIGNAL` (visual < 0.783 y MiniLM < 0.95; entraron por `title_knn_bge`/`minilm`), 2 GRAY `GRAY_VISUAL` sin resolver, 4 cargados después del corte. Por ganador: 5 REJECT, 3 no recuperados, 2 GRAY, 1 corte.
- 8 de los 414 candidatos con REJECT de la muestra eran copias (≈ 2 %, coherente con el 96–98 % medido para la regla), pero un ganador solo sobrevive si todos sus ≈ 20 pares se rechazan: 5 de 60 ganadores caen por ese 2 %.
- `ps2` puso `p_same` entre 0.0005 y 0.043 a los 10 pares con decisión: el scorer tampoco los habría aceptado.
- Evidencia: [auditoría Tablas 2 y 3, §6](../evidencia/2026-09-28-auditoria-recobrado.md).

## H-483 · 2026-09-28 · [Verificación] La cola `verif` no puede ver estas copias: el «0 SAME» de `b08` (H-412) mide precisión de los pares propuestos, no recobrado; el top-20 es un empate
- `verif_queue.py` solo trae REJECT con coseno visual o de título ≥ 0.85 y vecinos de texto con bge ≥ 0.80; no tiene vecinos visuales. Las copias del top-20 (ranks 6, 11, 18) tienen visual 0.64–0.78 y bge 0.61–0.76. Con el piso `--verif-min-title 0.65` (D-455/D-465) una cola de vecinos visuales perdería además 11 de los 26 pares positivos (todas las copias de los ranks 6 y 18763).
- `rank_v2` de `cv2.7`: los 1,223 primeros puestos comparten 4 valores de `winner_score_v2` (20 / 140 / 749 / 314); dentro del empate ordena el `cluster_id`.
- Evidencia: [auditoría §2 y §6](../evidencia/2026-09-28-auditoria-recobrado.md).

## H-484 · 2026-09-28 · [Proveedores] Parte de las copias son cuentas de un mismo negocio o llegaron después del corte: 2 casos de identidad y 4 copias posteriores a T
- 2014451 (cuenta 215864) / 2014452 (73779), rank 20876: foto subida con 1 s de diferencia; es la pareja de H-413 que `sg-v2` (`co_upload`) une. 1653953 (320651) / 1654136 (434757), rank 11: mismo combo, precio y artes del mismo diseño; mismo negocio o mismo fabricante, **no verificado** (si lo fuera, el top-20 bajaría a 2/20).
- 4 de 26 copias se cargaron después del corte T de `cv2.7` (rank 2954 solo tiene esa): un problema de frescura de la lista publicada, no del emparejamiento.
- El ganador 1889503 (rank 17162) no tiene embedding visual aunque tiene foto: ni `rv2` ni esta auditoría pudieron buscarlo por imagen.
- Evidencia: [auditoría §3, §7](../evidencia/2026-09-28-auditoria-recobrado.md).

## H-500 · 2026-09-28 · [Ranking] `ranking-v3` desempata por demanda del inventario privado dentro del mismo `winner_score_v2` (D-468); las demás versiones no cambian
- `load_demand_features` (`ranking.py`) trae la rotación (H-414: Σ max(`last_quantity_separed` − stock, 0)) y los usuarios con inventario privado por clúster con **una sola consulta por build** (no por clúster), reutilizando `tester_export.summarize_private_inventory`/`PrivateInventory` sin duplicar la fórmula (mismo join que `explorer.attach_demand`, D-425, para otro conjunto de clústeres). `rank_build` solo la lee cuando `cfg["version"] == RANKING_V3`; con cualquier otro `ranking` el parámetro `demand` se ignora aunque se le pase (`test_rank_build_ranking_v2_and_v2m_ignore_demand_even_if_given`), así que `ranking-v1`/`v2`/`v2m` ordenan byte a byte igual que antes de D-468.
- Cadena de desempate de `ranking-v3` dentro del mismo puntaje: rotación desc · usuarios con inventario desc · P(S≤2) continuo desc · `product_id` más antiguo · `cluster_id`; se registra en `ranking_breakdown.order.tie_break` (`demand_rotation`, `demand_users`, `p_low`, `product_id`).
- Tests: `tests/test_winners_v2_ranking.py`, 35 passed (31 antes + 4 nuevos, 4.13 s); suite completa del worktree 1,341 passed (74.53 s), sin fallos. Commit `7184e3e`.

## H-501 · 2026-09-28 · [Ranking] En `cv2.7`, solo el grupo de empate que cruza el puesto 100 de `rank_v2` puede cambiar de conjunto en el top-100
- El orden siempre respeta `winner_score_v2` primero: un clúster de puntaje estrictamente mayor que el de la fila 100 actual queda dentro del top-100 pase lo que pase el desempate, y uno de puntaje estrictamente menor nunca entra. En `cv2.7` (publicado con `ranking-v2m`, 22,710 entregables; la fórmula de `winner_score_v2` es idéntica en `ranking-v2`/`v2m`/`v3`, D-393 no la toca) el valor de la fila 100 es 3.5201, compartido por 140 filas (rangos 21…160; arriba 20 con 3.5301, abajo 749 con 3.5101 — los mismos 4 valores de H-483 en la cabeza). Basta reordenar esas 140 con la cadena de D-468 para saber el top-100 nuevo.
- Evidencia: [2026-09-28-ranking-v3-demanda.md §3](../evidencia/2026-09-28-ranking-v3-demanda.md); script [`ranking_v3_demand_sim.py`](../evidencia/ranking-v3-demanda/ranking_v3_demand_sim.py).

## H-502 · 2026-09-28 · [Ranking] Medido en `cv2.7` (solo lectura, sin repuntuar): el desempate por demanda mueve 3/100 del top-100 y sube de 4 a 7 los clústeres del top-100 con alguna entrada de inventario privado; la rotación > 0 se mantiene en 1
- Simulación en memoria (`ranking_breakdown`/`rank_v2` persistidos + `load_demand_features` sobre las 160 filas de H-501): salen del top-100 `528498, 529419, 530206` (sin ninguna entrada de inventario privado); entran `534598` (1 entrada, 1 usuario), `540346` (90 entradas, 1 usuario, 4,500 u en inventario) y `566354` (1 entrada, 1 usuario) — los tres con rotación 0 pero al menos un usuario que separó unidades, lo que ya los adelanta a los 134 clústeres del grupo sin ninguna señal.
- De las 160 filas (rangos 1…160), solo 7 tienen alguna entrada de inventario privado y 1 (`510672`, rank actual 70, 13 usuarios, rotación 36) tiene rotación > 0; ese único caso ya estaba dentro del top-100 actual, así que el conteo de rotación > 0 no cambia (1 → 1), solo su posición relativa.
- El desempate no toca bandas, compuerta ni el conjunto de entregables: solo reordena dentro de un empate de `winner_score_v2`.
- Evidencia: [2026-09-28-ranking-v3-demanda.md §3](../evidencia/2026-09-28-ranking-v3-demanda.md).

## H-503 · 2026-09-28 · [Ranking] La demanda es escasa en la cabeza de `cv2.7`: coherente con H-414 a la escala del top-160
- 7 de 160 clústeres de la cabeza (4.4 %) tienen alguna entrada de inventario privado, frente a 4,615 de 193,870 productos activos del catálogo completo (2.4 %, H-414) — el doble de tasa en la cabeza, pero aun así minoritario. Con una señal tan escasa, D-468 cambia poco al top-100 de `cv2.7` hoy; el efecto crecería si la cobertura del inventario privado aumenta o si un build futuro concentra más candidatos con rotación real.
- Evidencia: [2026-09-28-ranking-v3-demanda.md §3](../evidencia/2026-09-28-ranking-v3-demanda.md).
## H-495 · 2026-09-28 · [Verificación] `verif:nbr` encuentra candidatos que `verif:top`/`verif:text` ya no tenían: 85 de 88 pares del top-20 de `cv2.7`
- Prueba en seco (`--top 20`, `--verif-nbr-visual 3 --verif-nbr-title 3 --verif-per-candidate 18`, `docs/evidencia/2026-09-28-verif-nbr.md` §3): 20/20 candidatos con al menos un par; 88 pares totales, `verif:top` 0, `verif:text` 3, `verif:nbr` 85. El top-20 de `cv2.7` ya se verificó en sesiones previas (b05/b08/verif-queue-2): `pair_decisions`/`candidate_pairs` no tienen nada pendiente que proponer ahí, pero `verif:nbr` no depende de esas tablas — busca en todo el catálogo activo — y sigue encontrando candidatos.
- Evidencia: [2026-09-28-verif-nbr.md](../evidencia/2026-09-28-verif-nbr.md) §3.

## H-496 · 2026-09-28 · [Verificación] `verif:nbr` con K=3 recobra 14 de los 26 pares SAME/VARIANT de la auditoría de recobrado (53.8 %; K=5 → 65.4 %; K=10 → 88.5 %)
- Medido aparte (sin BD write, sin la exclusión de etiquetados que la cola real aplicaría): `nbr_neighbours()` sobre el `pid_w` de cada uno de los 26 pares SAME/VARIANT de `pares-juzgados-detalle.csv` (H-480…H-484), con la identidad real de `cv2.7` (`sg-v1`).
- Por K: 3 → 14/26 (53.8 %; estrato `top20` 3/4); 5 → 17/26 (65.4 %; `top20` 4/4 completo); 10 → 23/26 (88.5 %; `top20` 4/4). El único caso del estrato `top20` que K=3 no recobra (clúster 532159) era el 5º vecino del kNN de título de la auditoría (K=15/5 allí); ni con K=10 se llega al 100 % porque parte de las copias solo salían por palabras clave o búsqueda manual (H-481), fuera de lo que un kNN por foto/título puede encontrar.
- Evidencia: [2026-09-28-verif-nbr.md](../evidencia/2026-09-28-verif-nbr.md) §4.

## H-497 · 2026-09-28 · [Rendimiento] `verif:nbr` sin índice vectorial: ≈ 3.5 s por consulta kNN sobre el catálogo actual (≈ 202,000 productos activos)
- `--top 20` con K=3+3: 150.1 s totales para 20 candidatos (≈ 21 miembros vendibles); ≈ 40 consultas kNN (foto + título) más 61 pares de `pair_decisions` y 98 vecinos de texto (rápidos, con índice o una sola pasada). ≈ 3.5 s/consulta, algo más que la estimación de 1–3 s de H-352 (medida sobre un catálogo más chico).
- Extrapolado linealmente (no medido) a `--top 100` (≈ 105 miembros vendibles, H-352): ≈ 210 consultas ≈ 12–13 min solo para `verif:nbr`.
- Evidencia: [2026-09-28-verif-nbr.md](../evidencia/2026-09-28-verif-nbr.md) §3, §5.

## H-498 · 2026-09-28 · [Cola] El desglose por clúster del manifiesto de `export_review_pairs.py` no trae `verif:nbr`
- `claude_labels.manifest_markdown` tiene columnas fijas `verif:top`/`verif:text` en la tabla «Pares por candidato»; los pares de `verif:nbr` solo se ven en el resumen «Pares por origen» del principio del manifiesto, no por clúster. Gap cosmético, no corregido: fuera del alcance del encargo (D-467 (1) pide tocar `verif_queue.py` y `export_review_pairs.py`, no `claude_labels.py`).
- Evidencia: [2026-09-28-verif-nbr.md](../evidencia/2026-09-28-verif-nbr.md) §3.

## H-505 · 2026-09-28 · [Juez visual] `qwen2.5vl:7b` (prompt corto, dos imágenes) acierta 77.5 % en el 30 % apartado, con recobrado del positivo 92.0 %
- 298 pares (168 SAME/VARIANT + 130 DIFFERENT, 90 negativos duros) de b06/b07/b08 (etiquetas CLAUDE), split 70/30 estratificado por (fuente, etiqueta), semilla 20260928. De 3 prompts probados sobre el 70 % (train, n=209), el genérico corto sin título ganó por exactitud (73.2 % [67–79]) y F1 (0.79) sobre el basado en el protocolo de anotación (69.9 %, F1 0.75) y sobre ese mismo + título (67.9 %, F1 0.67, pero precisión 80.0 %). Modo de imagen elegido en un piloto de 50 pares: dos fotos principales como dos imágenes (acc 66.0 %, recobrado 70.0 %) superó a una sola imagen compuesta con galería lado a lado (acc 60.0 %, recobrado 46.7 %).
- Resultado en el 30 % apartado (n=89, nunca usado para elegir prompt/modo): exactitud binaria **77.5 % [IC 95 % Wilson 67.8–85.0]**, precisión 74.2 % [62.1–83.5], recobrado del positivo **92.0 % [81.2–96.9]**, 4.43 s/par. Especificidad en negativos duros (misma categoría, visualmente parecidos): solo 40.7 % [24.5–59.3] — el punto débil del juez.
- Evidencia: [2026-09-28-juez-visual-vlm.md](../evidencia/2026-09-28-juez-visual-vlm.md) §4; datos en `docs/evidencia/juez-visual-vlm/`.

## H-506 · 2026-09-28 · [Juez visual] Sobre los 26 pares SAME/VARIANT de la auditoría de recobrado (copias con otra foto), el juez visual recobra 80.8 %
- Los 58 pares de `docs/evidencia/auditoria-recobrado/pares-juzgados.csv` (H-480…H-484: copias de otro proveedor con **otra foto** del mismo artículo) se evaluaron aparte, con la configuración ganadora de H-505 (elegida solo con el 70 % de b06/b07/b08, nunca con estos 58), como validación independiente del escenario real que motivó el encargo.
- Recobrado del positivo (SAME/VARIANT, n=26): **80.8 % [IC 95 % Wilson 62.1–91.5]** (21/26). Exactitud binaria sobre los 50 pares no-UNSURE: 80.0 % [67.0–88.8]. Especificidad en los 24 `DIFFERENT` de la auditoría: 79.2 % [59.5–90.8] — mucho mejor que la del conjunto principal (40.7 %, H-505): los "otros productos" que salen en el kNN visual de un ganador real resultan más fáciles de descartar que los negativos duros construidos por la regla `VISUAL_HIGH`.
- Evidencia: [2026-09-28-juez-visual-vlm.md](../evidencia/2026-09-28-juez-visual-vlm.md) §4.3.

## H-507 · 2026-09-28 · [Juez visual] Ningún prompt probado alcanza precisión de juez único: 33–41 % de especificidad en negativos duros con el prompt ganador, 78–89 % con un prompt que añade el título pero perdiendo un tercio del recobrado
- El prompt ganador (H-505, sin título) confunde con SAME/VARIANT a la mitad o más de los pares "mismo tipo de producto, otro artículo" (sillas de oficina distintas, humidificadores con forma de animal de otro diseño, mochilas con parlante de otro modelo, botas militares distintas) — ejemplos con confianza de token ≤ 0.66 (H-508). Añadir el título al mismo prompt (protocolo + título) sube la especificidad a 78–89 % (usa el título para desempatar combo/componente y marca/modelo) pero el recobrado del positivo baja a 57.6–84.6 % según el split (frente a 80.8–92.0 % sin título).
- Consecuencia: el juez visual local, con cualquiera de los 3 prompts probados, no es confiable como decisión final sin revisión — el riesgo de falso positivo es demasiado alto para escribir directamente en `pair_decisions`/`winners_v2`.
- Evidencia: [2026-09-28-juez-visual-vlm.md](../evidencia/2026-09-28-juez-visual-vlm.md) §4.2–4.4.

## H-508 · 2026-09-28 · [Juez visual] La confianza verbalizada del modelo no sirve; la confianza por token (logprobs, H-282) sí separa aciertos de errores y arma un filtro seguro
- El campo `confidence` del JSON solo toma 0.8 u 0.9 en la práctica, sin relación con el acierto. `exp(logprob)` del token que escribe el valor de `label` (leído del stream de `logprobs` que Ollama 0.34.4 devuelve incluso con `format` de esquema JSON, confirmando H-282) sí separa: media 0.65 en aciertos vs. 0.55 en errores (train, test); 0.55 vs. 0.49 en el conjunto de auditoría.
- Filtro validado (umbral 0.6 elegido en train, donde ahorra 15.8 % y pierde 1.7 % de los positivos): descartar (no mandar a Claude) solo los pares que el juez dice `DIFFERENT` con confianza de token ≥ 0.6 ahorra **21.3 % del volumen en el 30 % apartado** perdiendo 4.0 % de los positivos reales (2/50), y **24.0 % en el conjunto de auditoría** perdiendo 3.8 % (1/26 copias reales).
- Evidencia: [2026-09-28-juez-visual-vlm.md](../evidencia/2026-09-28-juez-visual-vlm.md) §5.

## H-509 · 2026-09-28 · [Juez visual] Tiempo estimado para verificar 3 vecinos por foto + 3 por título del top-500: ≈ 3.7 h de cómputo local (retrieval + juicio), sin tokens de Claude
- Retrieval (`verif:nbr`, H-495…H-498, agente-verif-3): ≈ 3.5 s/consulta kNN sin índice; extrapolado a 500 candidatos (≈ 525 miembros vendibles × 2 lentes ≈ 1,050 consultas) ≈ 61 min.
- Juicio visual (este experimento): 4.2–4.4 s/par con el prompt ganador; con la razón medida de ≈ 4.4 pares por candidato (88/20 del dry-run de `verif:nbr`), 500 candidatos ≈ 2,200 pares ≈ 160 min.
- Total ≈ 221 min (≈ 3.7 h) de cómputo local secuencial (retrieval y juicio podrían solaparse, no medido). El filtro de H-508 evitaría mandar a Claude ≈ 20–25 % de esos ≈ 2,200 pares reteniendo ≈ 96 % del recobrado de copias reales medido en H-506. El ahorro de tokens de Claude no se midió (no se llamó a su API en este experimento); D-460 da el orden de magnitud del volumen sin filtrar (≈ 1,800 pares ≈ 4.8 M tokens para el top-300, por comparación con `b08`).
- Evidencia: [2026-09-28-juez-visual-vlm.md](../evidencia/2026-09-28-juez-visual-vlm.md) §7.

## H-486 · 2026-09-28 · [Ganadores] Calibración contra la auditoría de recobrado: P(S ≤ 2) acierta en la cabeza (0.97–0.98 frente a 0.95–1.00 observado) y es optimista en la cola (0.93 frente a 0.85)
- Cruce (02:32, solo lectura) de `winners_v2` de `cv2.7` (`p_le1`, `p_le2`, `n_suppliers`) con `docs/evidencia/auditoria-recobrado/muestra-resultados.csv` (S observado = k + identidades extra halladas; es cota inferior: la búsqueda amplia también puede perder copias).
- top-20: P(S≤2) media 0.98, observado 19/20; P(S≤1) 0.90, observado 17/20. Puestos 21–2,000: 0.97 / 20/20; 0.90 / 19/20. Puestos 2,001–22,710: **0.93 / 17/20; 0.84 / 13/20**. Total sin ponderar: 0.96 / 56/60; 0.88 / 49/60.
- Lectura: para la regla del dueño (≤ 2 proveedores) la cabeza de la lista es fiable; la «copia perdida» del 32 % (H-480) casi siempre deja al producto en 2 proveedores, no en 3+ (solo 4/60 rompen ≤ 2). La cola está sobreconfiada ≈ 8 puntos en P(S≤2) y ≈ 19 en P(S≤1): el parámetro de fusiones perdidas del modelo (ρ/`q`) debería subir para clústeres de la cola. n = 20 por estrato: intervalos anchos; no se recalibra con esto solo.

## H-510 · 2026-09-28 · [UX] El nav de la App (compartido por todas las páginas) rompe el móvil: fuerza scroll horizontal de toda la página, no solo del menú
- `/v2/ganadores` a 390×844 (Playwright, `docs/evidencia/ux-explorador/04-movil-390-lista-tester.jpg`): `document.documentElement.scrollWidth = 1152` dentro de un `innerWidth = 390`. `.nav` (7 enlaces + marca + píldora de build, `display:flex` sin `flex-wrap` ni `overflow-x`, `white-space:nowrap`) es el único elemento ancho (`.nav.scrollWidth = 1152`; el resto de la página —toolbar, chips, grid de tarjetas— ya cabía). Comprobado también en `/overview` con el mismo síntoma: no es específico de esta página, es la cabecera compartida.
- Evidencia: capturas `04-movil-390-lista-tester.jpg` (antes) y `12-movil-despues.jpg` (después) en `docs/evidencia/ux-explorador/`.

## H-511 · 2026-09-28 · [UX] La vista por defecto de `/v2/ganadores` («Lista del tester», lo primero que ve cualquier visitante) no tenía las traducciones de jerga que el explorador sat-v1 ya aplicaba en su propia vista
- `WinnersV2.jsx::WinnerCard` (vista por defecto) mostraba `excluido: {w.gate_failed.join(', ')}` crudo (p. ej. «excluido: precio_bajo») mientras `SaturationExplorer.jsx::ExplorerCard` (chips «1 / hasta 2…4») ya traducía los mismos códigos con un `GATE_LABEL` local («precio bajo (baratija)», etc.) que `WinnerCard` no importaba. `WinnerCard` también decía «sin dominio» donde `ExplorerCard` ya decía «sin categoría», y mostraba el conteo como «1 proveedor» sin el calificador «visto» que sí usa `ExplorerCard` («1 proveedor visto»/«N proveedores vistos») — la misma brecha en `ClusterDrawer.jsx` (`<Stat k="Proveedores" …>`, sin «vistos»).
- Relevante para D-467(2) (vigente, adoptada 2026-09-28 00:32 por orquestador-noche-27): «la lista no dice ‘1 proveedor verificado’ sino ‘1 proveedor observado’» — la vista por defecto (no solo la sat-v1) es la primera que ve un dropshipper y no aplicaba esa regla; el panel de detalle del clúster (`ClusterDrawer`) mostraba «PROVEEDORES 1 · verificado (Claude)» justo encima de una sección «POSIBLES DUPLICADOS FUERA DEL CLÚSTER» con coincidencias al 93 %/91 %/91 % no fusionadas — mensajes contradictorios en la misma pantalla (captura `06-detalle-antes.jpg`).
- Evidencia: capturas `01-lista-tester-antes.jpg`, `02-card-completa.jpg`, `06-detalle-antes.jpg` (antes) y `09-lista-tester-despues.jpg`, `10-card-detalle-despues.jpg`, `11-detalle-vistos-despues.jpg` (después) en `docs/evidencia/ux-explorador/`.

## H-512 · 2026-09-28 · [UX] El puntaje ★ de la vista por defecto se redondeaba a 2 decimales y colapsaba los primeros ~20 candidatos del build `cv2.7` en el mismo número visible
- `WinnerCard` formateaba `winner_score` con `num(w.winner_score)` (2 decimales por defecto). En `cv2.7`, `ordering=score`, los primeros 20 candidatos tienen `winner_score` real entre 1.010491352 y 1.013768039 (API, `page_size=20&ordering=score`): a 2 decimales los 24 primeros de la cuadrícula muestran «★1,01» sin excepción, dando la impresión (falsa) de que el orden no diferencia nada. `ClusterDrawer.jsx` ya usa `num(w.winner_score, 3)` para el mismo campo en el panel de detalle — la vista por defecto era la única con menos precisión que su propio detalle.
- Evidencia: captura `01-lista-tester-antes.jpg` (cuatro tarjetas «★1,01») y `09-lista-tester-despues.jpg` (★1,014 / 1,013 / 1,012 / 1,012, diferenciadas) en `docs/evidencia/ux-explorador/`.

## H-513 · 2026-09-28 · [UX] A diferencia de H-512, el `score_m` del explorador sat-v1 SÍ está genuinamente empatado en la cabeza — no es un problema de formato
- `GET /api/v2/winners/?max_suppliers=2&deliverable=1&min_margin=20000&ordering=score_m&page_size=15` (build `cv2.7`): los 15 primeros `explorer.score_m` son idénticos a 4 decimales (`3.5301`). Coherente con H-483/H-501 (grandes empates de `winner_score_v2`/`rank_v2` por la discretización del puntaje). Más decimales no ayudarían aquí (seguirían siendo iguales); es un asunto de granularidad del ranking (backend/modelo), no de la tarjeta — **no se tocó** (fuera del alcance de un arreglo de frontend; ver D-494).

## H-514 · 2026-09-28 · [UX] Calidad de los datos que ve primero el dropshipper en la vista por defecto: una fila de prueba en el puesto #1 y fotos que son banners promocionales, no el producto
- El candidato #1 por puntaje del build `cv2.7` (vista por defecto, sin filtros) es «prueba 4 duplicación» — título de prueba/depuración, con el logo corporativo genérico «GGP» como foto (no un producto). Varias tarjetas de la cabeza usan banners de tienda como foto principal en vez de una foto del artículo: «uro gomitas envase de 60 y obsequio» (banner «¡GRAN PROMOCIÓN! $20.000»), «oro liquido capilar 60ml» (banner «EL FAVORITO QUE IMPULSA TU NEGOCIO… by dropi»). Coherente con la limitación ya documentada en `ui-v2.md` («el filtro de fotos genéricas... agrupa solo pHash exactos») y con H-480 (32 % de copias no emparejadas): la cabeza de la lista por defecto no está libre de ruido de datos, algo que un arreglo de frontend no puede resolver.

## H-462 · 2026-09-28 · [Higiene] «prueba N duplicación» (el nº 1 de H-514), «prueba no pedir» y «prueba (de) envío…» seguían `PRODUCT`; 6 de los 16 títulos que empiezan por «prueba» cambian, 0 falsos positivos
- D-470 (2) encargó extender `listing_kind` con el patrón de H-514. SQL de solo lectura sobre `mse_dev` (agente-higiene-3, rama `fix/listing-kind-4`): los 16 listings activos `PRODUCT` cuyo título empieza por «prueba» son estables entre las 00:xx y las 02:53 (hora de Bogotá; corregido de UTC) del 28 (ningún «prueba» nuevo entró al catálogo en el intervalo).
- Con las reglas nuevas (`test_listing` extendida con el sufijo opcional «duplicación»; `test_no_pedir` para el título completo «prueba no pedir»; `test_shipping` para «prueba (de) envío…»), corriendo `classify_listing` real sobre los 208,221 listings activos `PRODUCT` de `mse_dev`, cambian exactamente 6: 704185/704190/704194 «prueba N duplicación» (704190 es el nº 1 por puntaje de H-514), 1639224 «PRUEBA NO PEDIR», 1669245 «Prueba de ENVIO» y 1696213 «Prueba Envió». Otros 2 («prueba», «PRUEBA») ya deberían ser `TEST_OR_PLACEHOLDER` desde h1 — backlog de higiene, no de esta rama.
- Los 2 contraejemplos explícitos del encargo («PRUEBA DE DIABETES 757» 1909673, «prueba Base moisture» 2085914) se confirmaron `PRODUCT`; 6 títulos más que empiezan por «prueba» pero no encajan en ningún patrón del encargo («PRUEBA X MULTIBODEGA», «Prueba combo» ×2, «PRUEBA PRODUCTO 3», «prueba Vanessa», «Pruebaaa») se dejaron `PRODUCT` a propósito, sin inventar reglas nuevas para ellos. 0 falsos positivos en la muestra completa (16 de 16 revisados).
- Evidencia: anexo de [`docs/evidencia/2026-09-28-listing-kind-3.md`](../evidencia/2026-09-28-listing-kind-3.md); reglas en `docs/hygiene.md` §3; commit en `fix/listing-kind-4`.
- Evidencia: captura `01-lista-tester-antes.jpg` (tarjeta #1) y `02-card-completa.jpg` (banners en #9 y #10) en `docs/evidencia/ux-explorador/`.

<!-- agente-refresco-cv28: H-430 … H-439 (build cv2.8). Evidencia: docs/evidencia/2026-09-28-refresco-cv2.8.md -->

## H-430 · 2026-09-28 · [Identidad] Tras `build_supplier_groups --version sg-v2 --replace-version` no quedan filas `sg-v1`: el build publicado `cv2.7` (contado con `sg-v1`) pasa a leer cuentas en las vistas que filtran por versión hasta que se publique `cv2.8`
- 06:06 (paso 3.4 de `cv2.8`, D-399): `supplier_groups` tiene 7,947 filas, todas `sg-v2` (`supplier_id` es la clave primaria: una versión a la vez). `clusters_v2.supplier_identity_version` de `cv2.7` (141,166 clústeres) y `cv2.5` sigue siendo `sg-v1`.
- Efecto en la API sobre `cv2.7` (lectura del código, no medido en la UI): `_family_supplier_stats` (`views/v2/clusters.py`) une `supplier_groups` con `g.version = c.supplier_identity_version` → sin filas `sg-v1`, las familias cuentan **cuentas**; `verif_queue.identity_version` («sin filas de esa versión: cuentas») también. `product_briefs` (`views/v2/common.py`) une sin versión → el `group_id` de cada listado ya es el de `sg-v2`. Los `n_suppliers` persistidos de `cv2.7` (clústeres y ganadores) no cambian.
- Consecuencia: exportar una cola `verif` sobre `cv2.7` a partir de ahora trataría como «otro proveedor» las cuentas hermanas de `sg-v1`. Desaparece al publicar `cv2.8` (contado con `sg-v2`). Si hubiera que volver a `cv2.7`, reconstruir `sg-v1` con `--replace-version`.

<!-- agente-precio: H-520 … H-524 (rama feat/ranking-v4). Evidencia: docs/evidencia/2026-09-28-ranking-v4.md -->

## H-520 · 2026-09-28 · [Precio] El precio sugerido del proveedor no es un precio de mercado: entre proveedores del mismo producto varía más que el costo, y se infla sobre todo en lo barato
- SQL de solo lectura (`mse_dev`, 09:03): sugerido/costo de 206,742 listados activos `PRODUCT`: p50 1.55×, p95 3.20×; bajo 5,000 COP p90 **8.46×** y 22.3 % por encima de 3.2× (5–10k: 22.9 %; 10–20k: 13.3 %; ≥ 40k: 0.1–0.4 %). Por categoría de Dropi, > 3.2× en 10.4 % de Salud, 9.1 % de Mascotas y Bienestar, 8.3 % de Belleza, 2.9 % de Moda, 1.8 % de Juguetería.
- En los 17,645 clústeres de `cv2.7` con ≥ 2 identidades (`sg-v2`), la dispersión del sugerido entre identidades supera a la del costo: máx/mín mediano 1.545 frente a 1.379, coeficiente de variación 0.259 frente a 0.191; más disperso en el 60.9 % de los clústeres (76.4 % en pesos). La «ganancia» prometida (sugerido − costo) para el **mismo** producto difiere entre proveedores en una mediana de 19,900 COP; en el 49.8 % de los clústeres la diferencia es ≥ 20,000 (el piso de `ranking-v3`).
- Si el sugerido fuera un precio de mercado, proveedores del mismo producto coincidirían más en él que en el costo. No se puede usar para filtrar ni ordenar (D-472 (a)), ni derivar de él un «precio de mercado estimado».
- Evidencia: [§1.1–1.2](../evidencia/2026-09-28-ranking-v4.md), SQL `01`, `02`, `02b` en `docs/evidencia/2026-09-28-ranking-v4/`.

## H-521 · 2026-09-28 · [Demanda] Lo barato no rota menos que lo caro; lo que cuesta ≥ 150,000 COP rota 2.3 veces menos que lo de 90–150k
- SQL de solo lectura: parte de los listados activos `PRODUCT` con rotación de inventario privado (H-414) ≥ 50 por banda de costo: < 5k 1.10 %, 5–10k 1.33 %, 10–20k 1.17 %, 20–40k 0.91 %, 40–60k 0.49 %, 60–90k 0.44 %, 90–150k 0.43 %, ≥ 150k **0.19 %**. Los 1,636 productos con rotación ≥ 50 cuestan p50 24,000 (catálogo: 38,000) y p95 99,225 (catálogo: 162,000).
- Un piso de costo propio no se sostiene con la demanda; un techo en 150,000 sí (coincide con el ticket típico contraentrega de research 06). Los de sugerido ≥ 5× el costo rotan más (2.39 %) que los de < 1.25× (0.80 %), pero es la misma variable que el costo (lo barato tiene los sugeridos más altos): no dice nada a favor del sugerido.
- Evidencia: [§1.3](../evidencia/2026-09-28-ranking-v4.md), SQL `03`.

## H-522 · 2026-09-28 · [Precio] Los vecinos por título de `candidate_pairs` dan con qué comparar el costo al 94 % de los candidatos; entre proveedores del mismo producto el costo casi nunca baja de 0.5× ni sube de 2× la mediana
- Parecidos = vecinos por carriles de título (`title_knn_bge`, `title_knn_minilm`, `title_core_exact`) de los listados vendibles del clúster, vendibles, fuera del clúster y de otra identidad: 46,919 de los 49,802 candidatos de `cv2.7` (94.2 %) tienen ≥ 5 (mediana 67). Ejemplo: 136588 «medias terapia magnética» (6,000 COP) tiene de vecinos medias de compresión, térmicas y de yoga de 3,000 a 42,000 COP.
- En 6,429 clústeres con ≥ 3 identidades, el costo de cada proveedor frente a la mediana del clúster: p1 0.482, p5 0.654, p95 1.667, p99 2.346; 1.12 % por debajo de 0.5 y 2.33 % en 2× o más. Base de los umbrales «comparable» (≥ 0.5 × la mediana de los parecidos) y `caro_para_su_tipo` (≥ 2×) de `ranking-v4`.
- Evidencia: [§2](../evidencia/2026-09-28-ranking-v4.md), SQL `04` y `05`.

## H-523 · 2026-09-28 · [Ganadores] `ranking-v4` sobre `cv2.7` (simulado): 29,032 entregables frente a 20,457 de `ranking-v3`, 328 de alta rotación frente a 130, menos sugeridos inflados; un primer diseño llenaba el top-20 de artículos de 1,000–2,500 COP
- Simulación de solo lectura (`sim_v4.py` + `analiza_sim.py`, reproduce exacto 22,710 de v2m y 20,457 de v3): siguen 14,458, salen 5,999 (`baratija` 4,932, `caro_para_su_tipo` 4,275, `costo_alto` 1,270), entran 14,574 (los que v3 excluía por `margen_absoluto_bajo`, `margen_bajo` o `margen_desconocido`). Costo p50 de los entregables 32,000 (v3: 42,800); sugerido ≥ 5× el costo 0.6 % (v3: 2.2 %); costo < 5,000: 12 (todos con rotación ≥ 50).
- Conjunto de alta rotación de H-415 hoy: 799 clústeres (792 el 27 sep), 418 candidatos: 118 entregables con v2m, 130 con v3, **328** con v4 (ganan 207, pierden 9, todos por `caro_para_su_tipo`).
- Primer diseño (commit `a8a52cd`: `tipo_baratija` = mediana de los parecidos < 14,000, posición con cualquier parecido): 35,105 entregables, pero 8 de su top-20 costaban < 5,000 COP y 17 de 20 menos de la mitad que sus parecidos («paño magic x 5» 1,000; «bolsa para lavadora» 1,500): vecinos de título que eran otros productos. Se reemplazó por `baratija` = costo + 30,500 > 3.2 × referencia comparable y posición solo con parecidos comparables (`aaa1dc0`).
- Evidencia: [§3–4](../evidencia/2026-09-28-ranking-v4.md), [`06-analisis-sim-cv2.7.md`](../evidencia/2026-09-28-ranking-v4/06-analisis-sim-cv2.7.md), datos por clúster `sim-v4-cv2.7.csv.gz`.

## H-524 · 2026-09-28 · [Entorno] Un proceso Django del repo compromete ≈ 1 GB solo al importar por los hilos de OpenBLAS; con `OPENBLAS_NUM_THREADS=1` ≈ 0.1 GB
- Medido con `psutil` (memoria privada del proceso): `django.setup()` 536 MB y tras importar `winners_v2.ranking` (numpy/scipy) 1,068 MB; con `OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1`: 54 MB y 103 MB. Es memoria **comprometida** (cuenta para el límite de 61 GB aunque no se toque).
- La primera corrida de la simulación de `ranking-v4` llegó a 1,391 MB privados con la memoria comprometida del sistema en 52.9 GB y se detuvo (regla de la sesión: nada > 500 MB con ≥ 50 GB comprometidos); con un hilo de BLAS y filas en lotes (`fetchmany`) terminó con 257 MB de pico.
- Aplica a cualquier `manage.py` que no use BLAS multihilo (ranking, explorador, informes, API): exportar esas variables antes de lanzarlos libera ≈ 1 GB por proceso. No medido en los pasos que sí multiplican matrices grandes (scorer, clusterizador).
- Evidencia: [§5](../evidencia/2026-09-28-ranking-v4.md), `sim-v4-cv2.7.log`.

## H-535 · 2026-09-28 · [Dueño] Primera valoración humana de la lista: los productos «héroe» con 1–2 proveedores y demanda le parecen el objetivo; el brasier reafirmante y el irrigador oral probablemente tienen más proveedores (virales)
- Hoja `docs/evidencia/informe-28/05-heroe-con-demanda.png` (12 productos de `cv2.7`, 1–2 proveedores vistos, rotación ≥ 1,000). Valoración del dueño (09:43): «ya son productos más únicos con baja saturación»; «el brasier y el irrigador estoy seguro de que hay más que los venden porque ya están muy virales».
- El modelo coincidía: P(S≤2) del irrigador oral 0.00 y del brasier 0.60 (los dos más bajos de la hoja junto al cojín de coxis, 0.00, y la depiladora, 0.19). Primera señal humana de que P(S≤2) separa lo viral de lo único.
- Pide además: muchos más resultados (no un top-20) con el mismo nivel, y una **sección aparte de catálogo** para tiendas de variedad (p. ej. todos los relojes únicos), fuera de la lista de ganadores.
## H-431 · 2026-09-28 · [Datos] 9,387 listados vendibles del universo de `cv2.8` (4.4 %) no aparecen en ninguna pasada `deep`: todos son anteriores al 25-09; π puede estar ≈ 3 % sobrestimada y esos listados cuentan como competidores
- Script de solo lectura (08:24; `docs/evidencia/refresco-cv2.8/universo-vs-deep.txt`): unión de los `raw_data/processed/*deep_s*.jsonl.gz` = 212,485 productos; universo de `cv2.8` (vendibles activos creados antes de T) = 215,511, de los que **206,124 (95.6 %)** salen en alguna pasada. Los 9,387 que no salen son **todos** anteriores al inicio de las pasadas `deep` (2026-09-25 08:00): el 36 % de los 25,988 listados de esa época.
- Con la cobertura de la unión (≈ 87 % de N̂ = 244,064), si todos siguieran en Dropi se esperarían ≈ 3,400 sin ver; el exceso (≈ 6,000) son listados probablemente retirados u ocultos. `is_active` nunca pasa a False (H-00x de la auditoría v1 sigue vigente: `foto-bd.sql` da 216,109 activos de 216,109).
- Efecto: π = 215,511 / 244,064 = 0.883 (D-411) incluye esos listados; sin los ≈ 6,000 sería ≈ 0.858. Además cuentan en k y en los pares como proveedores que quizá ya no venden (el efecto va en contra de «hay más proveedores de los que vemos», D-472 (1)). No medido cuántos candidatos tocan.

## H-432 · 2026-09-28 · [Recursos] En `cv2.8` el juez en vivo dejó 2.4 GB de memoria comprometida libre: el pagefile ya está en su máximo automático (3 × RAM) y el build crece con el universo
- Equipo: 15.3 GB de RAM, pagefile gestionado por el sistema con 45.8 GB asignados (= 3 × RAM, el tope automático): límite de commit **61.08 GB**, que no puede crecer (en `cv2.7` se leyó 62.8).
- Medido (06:59, antes del build): qwen3:8b cargado con el `num_ctx` del juez (6144), entero en VRAM (`size_vram` = 5.88 GB), deja **6.63 GB privados** en `llama-server`. Durante la fase del juez (07:06–08:06, guardia `refresco-cv28-guardia-juez.log`): `build_clusters_v2` 9.84 GB (7.0 GB en `cv2.7`, H-374), `llama-server` 6.64 GB, **commit libre mínimo 2.40 GB**. La fase siguiente subió el build a 14.69 GB con el juez ya descargado (08:06:10) y 4–6 GB libres.
- Con ≈ 245k listados (`cv2.9`) el build llegará a ≈ 11 GB en la fase del juez: el margen bajaría a ≈ 1 GB con la misma carga de fondo (VM de WSL 11.9 GB, VS Code, sesiones de Claude, scraper, loader). Propuesta en D-412.

## H-515 · 2026-09-28 · [Categorías] El filtro de categoría estaba vacío en la práctica: `taxonomy_concept` 0/221,840, `dominio_uso` 5 % de `cv2.8`; `raw_data['categories']` de Dropi cubre el 98.5 % pero solo trae `name`, sin jerarquía
- `products.taxonomy_concept` (el campo que menciona D-472 (b)) nunca se calculó: `SELECT count(*) FILTER (WHERE taxonomy_concept IS NOT NULL), count(*) FROM products WHERE is_active` → `0 | 221840`.
- El filtro que realmente usa la UI (`cluster.dominio_uso`, taxonomía LLM de concept-v2) tampoco sirve de mucho hoy: `cv2.8` tiene 8,602/172,556 clústeres PRODUCT con `dominio_uso` (5.0 %), `cv2.7` 8,580/141,166 (6.1 %) — coherente con que la extracción con LLM (`extract_concepts`) es cara y no ha corrido sobre todo el catálogo.
- `products.raw_data->'categories'` (categorías que el propio proveedor marcó en Dropi) sí cubre el 98.5 % de los activos (218,471/221,840) pero solo trae `{"name": "..."}` (`SELECT DISTINCT jsonb_object_keys(elem) FROM products, jsonb_array_elements(raw_data->'categories') AS elem` → una sola clave, `name`): sin `id` ni jerarquía padre/hijo, no es una taxonomía lista para usar tal cual.
- Consecuencias en D-495…D-499 (agente-categorias).

## H-516 · 2026-09-28 · [Categorías] `raw_data['categories']` de Dropi trae un patrón de relleno («marcar todo») en el 0.7 % de los listados activos (11–30 categorías a la vez, ajenas al título); 130 grafías se pliegan en 98 categorías reales
- Distribución sobre el catálogo activo (`docs/evidencia/categorias/distribucion-n-categorias.txt`): 61.4 % de los listados con categorías traen exactamente 1, 16.1 % traen 2, 10.0 % traen 3 — el 87.5 % trae ≤ 3. Un 0.7 % (1,558 listados) trae entre 11 y 30 a la vez, con picos marcados en 22, 25, 27, 28, 29 y 30 (117, 64, 74, 232, 290, 75 listados respectivamente) que sugieren un conjunto casi fijo de ~29 categorías «genéricas» marcadas juntas, no una elección real: ejemplo real, `product_id` 1918531 («Audifonos M35», 28 categorías) incluye «Cocina», «Sex Shop», «Piñateria», «Navidad», «Halloween», «Libros» — ninguna relacionada con unos audífonos.
- 130 grafías distintas activas (`docs/evidencia/categorias/frecuencia-categorias-130.{sql,txt}`) se pliegan en 98 categorías reales al quitar mayúsculas y acentos (`MODA`/`moda`/`Moda`, `Tecnologia`/`Tecnología`/`TECNOLOGÍA` son la misma); la mayoría de los duplicados son solo de mayúsculas (confirmado con `PYTHONIOENCODING=utf-8`: los acentos se veían mal en la consola de Bash de Windows por la página de códigos, no en los datos — `sql_ro.py` escribe UTF-8 correcto, se comprobó con `file` sobre el archivo de salida).
- Consecuencia para el diseño (D-495): no basta con tomar la primera categoría de la lista ni con contar todas; el umbral de «cuántas categorías son demasiadas» importa (D-497).

## H-517 · 2026-09-28 · [Categorías] `primary_category()` acierta 23/26 (88 %) en una muestra de 50 listados revisada a mano; los 3 fallos son el mismo patrón: ninguna categoría literal en el título y la más rara no es la correcta
- Muestra estratificada de 50 listados activos por número de categorías (`docs/evidencia/categorias/muestra-50.{sql,txt}`, semilla `20260928-cat-sample`), evaluada offline con la tabla de frecuencias real y sin moda de proveedor (`docs/evidencia/categorias/eval-muestra-50.py` / `-resultado.txt`).
- Trivial (1 categoría, 13/13): siempre acierta (pasa la única categoría de Dropi). 2–3 categorías (13/13 con categoría asignada, regla de rareza): 10/13 aciertos (77 %); los 3 fallos (`DIADEMA CON BLUETOOTH` → Deportes en vez de Tecnologia, `Buzo/Buso/Saco` → Deportes en vez de Ropa Deportiva, `LAMPARA DE CRISTAL` → Jugueteria en vez de Hogar/Tecnologia) comparten el mismo patrón: ninguna de las categorías del listado aparece como palabra en el título, y la rareza global no es un buen proxy de especificidad en esos casos concretos.
- Con 4–10 categorías (relleno moderado) y sin BD real (sin moda de proveedor en esta evaluación offline), 12/13 quedan correctamente sin categoría en vez de adivinar; antes de bajar `SMALL_N_THRESHOLD` a 3, la regla de rareza sobre esas mismas listas daba resultados peores (p. ej. «Piñateria» para `product_id` 1951394, «SET HERRAMIENTAS INFANTIL», un set de herramientas de juguete con 4 categorías: Tecnologia/Bebé/Jugueteria/Piñateria).
- Con 11+ categorías (relleno duro), 0/11 tenían coincidencia de título en esta muestra: todas correctamente sin categoría, a la espera de la moda del proveedor (H-518/H-519, con BD real).
- Exactitud global sobre los casos juzgables (23/26 = 88 %) documentada como límite conocido, no oculta: los 3 fallos quedan fijados como regresiones (`test_primary_category_regression_lampara_de_cristal_documents_a_known_small_n_miss`, etc.) para que un cambio futuro del umbral o del criterio de especificidad sea una decisión consciente.

## H-518 · 2026-09-28 · [Categorías] `compute_product_categories` cubre el 97.8 % del catálogo activo (218,862/223,840); 11.3 % de los aciertos vienen de la moda del proveedor, no de la regla propia
- Corrida real sobre `mse_dev` (`docs/evidencia/categorias/cobertura-real-products.{sql,txt}`, 154.8 s de escritura sobre 223,840 productos activos): 218,862 con `category_primary` (97.8 %) — 193,483 (86.4 %) por regla propia (trivial, coincidencia de título o rareza con ≤ 3 categorías) y 25,379 (11.3 %) por la moda del proveedor (relleno de > 3 categorías sin coincidencia de título, regla 5, D-497). 4,978 (2.2 %) quedan sin categoría; 3,403 de esos no tienen `raw_data.categories` en absoluto (sin señal posible), los 1,575 restantes son listados con relleno cuyo proveedor tampoco tiene ninguna categoría propia calculada (proveedores nuevos o sin listados «limpios»).
- Muestra adicional de 20 listados reales post-llenado revisada a mano (semilla `spotcheck-real-20260928`, `docs/evidencia/categorias/muestra-real-post-backfill.txt`): 18/20 correctos o razonables dado el título (GPS mini → Tecnologia, protector de sofá → Hogar, removedor de pelo de mascotas → Mascotas, trituradora de cocina → Cocina…); 1 caso limitado por la fuente (solo una categoría posible, no es error del algoritmo); 1 fallo nuevo del mismo patrón que H-517 («Vela Flor Musical Para Cumpleaños» → Bienestar en vez de algo como Fiestas y Eventos).
- 15 categorías principales por volumen: Moda 24,684 · Tecnologia 23,894 · Hogar 22,905 · Belleza 22,315 · Cocina 12,829 · Bienestar 12,786 · Otro 11,492 · Jugueteria 10,286 · Salud 10,228 · Vehículos 9,280 · Bisutería 8,756 · Herramientas 8,723 · Ropa Deportiva 7,165 · Deportes 6,672 · Sex Shop 4,632.

## H-519 · 2026-09-28 · [Categorías] `compute_category_rollup` cubre el 98.2 % de los clústeres PRODUCT de `cv2.7`; con esto el filtro de categoría del explorador deja de estar vacío
- Corrida real sobre `cv2.7` (el build publicado, estable, sin escrituras concurrentes; `docs/evidencia/categorias/cobertura-real-clusters-cv27.{sql,txt}`, 21.2 s): 114,232/116,310 clústeres PRODUCT con `category_primary` (98.2 %), muy por encima del 6.1 % que tenía `dominio_uso` en el mismo build (H-515).
- 15 categorías principales de `cv2.7` con entregables por vista del explorador «1 / hasta 2 / 3 / 4» (candidatos que pasan la compuerta de valor, `gate_passed`; ordenado por «hasta 2», la vista por defecto desde D-470): Moda 1,998/2,882/3,304/3,668; Vehículos 1,737/2,053/2,167/2,263; Hogar 1,281/1,876/2,121/2,289; Belleza 1,311/1,812/2,103/2,263; Bienestar 1,241/1,750/2,048/2,256; Tecnologia 1,069/1,687/1,987/2,197; Jugueteria 695/1,190/1,465/1,649; Bisutería 658/1,036/1,165/1,275; Ropa Deportiva 690/1,019/1,167/1,261; Salud 727/942/1,146/1,241; Otro 694/941/1,046/1,120; Herramientas 496/842/1,000/1,092; Deportes 581/841/967/1,047; Sex Shop 400/594/677/737; Cocina 308/567/678/767.
- `cv2.8` (172,556 clústeres PRODUCT) sigue sin `category_primary`: el build seguía construyéndose (paso 3.8) mientras corría este agente; correrlo mientras `build_clusters_v2` escribe `clusters_v2` daría una foto a medias del mismo build (D-498). Queda como acción de `agente-refresco-cv28`/el orquestador cuando `cv2.8` se publique: `py manage.py compute_category_rollup --build cv2.8`.

## H-536 · 2026-09-28 · [Clústeres] La pasta dental Ceelike (nanohidroxiapatita) está partida en 4 clústeres de `cv2.7` con 4 proveedores reales; uno salía como «1 proveedor, 96 %» en la hoja de héroes
- Encontrado al revisar la hoja `docs/evidencia/informe-28/07-heroe-lote-*.png` (09:50): la «crema dental nanohydroaptatite» (1935096, proveedor 319267; clúster 531573, k=1, P(S≤2)=0.96) y el «KIT. X2 CEELIKE…» (2074881) aparecían como productos distintos. SQL de solo lectura por la marca «ceelike»: clústeres 531573 (319267), 543367 (44666 ×2 + 311856; k=2), 546925 (44666, kit x2) y 550471 (90729). Identidades reales ≥ 4 → ninguno es ganador.
- Confirma la sospecha del dueño (D-472 (d)) con un caso de la cabeza y la tasa de H-480. La marca rara compartida en el título no se usa como señal de unión. Enviado al agente-fusion como caso de prueba obligatorio.
<!-- agente-fusion: H-530 … H-534 (sobre-partición, D-472 (d)). Evidencia: docs/evidencia/2026-09-28-sobreparticion.md -->

## H-530 · 2026-09-28 · [Sobre-partición] El 44 % (IC 34–54 %) de los clústeres PRODUCT de `cv2.8` tiene el mismo artículo en otro clúster de otra identidad; unidos quedarían ≈ 101,500 grupos en vez de 142,465
- Muestra estratificada por tamaño (S1 1 listado n = 60, S2 20, S3 20, S4 15; semilla 2026092801), 5 vecinos por foto + 5 por título bge de otro clúster y otra identidad `sg-v2` dentro del universo de `cv2.8`; 1,420 pares; cribado propio + detalle ciego de 383 pares por 7 anotadores Opus (acuerdo 86 %, κ 0.70).
- Con copia SAME/VARIANT: S1 42 % (30–55 %), S2 40 %, S3 45 %, S4 73 % (48–89 %); estimación estratificada 44 % (34–54 %), solo SAME 38 % (28–48 %). Grupos si se unieran: 101,502 (91,781–111,223), cota superior (solo 10 vecinos por listado).
- Entregables de `cv2.7` medidos en su clúster de `cv2.8`: top-100 3/15 (20 %), cola 3/14 (21 %), en línea con H-480 (32 %, IC 13–51 %).
- Evidencia: [2026-09-28-sobreparticion.md §2](../evidencia/2026-09-28-sobreparticion.md), `sobreparticion/tablas.md`.

## H-531 · 2026-09-28 · [Clustering] El enlace promedio deja fuera aceptaciones: 486,248 de los 653,555 pares ACCEPT de `cv2.8` unen clústeres distintos, incluidas etiquetas `HUMAN_SAME`
- `agglomerative.average_linkage` cuenta 0 cada arista ausente: un listado aceptado contra 1 de los 8 miembros de un clúster tiene enlace 0.88/8 < 0.85. 36,661 clústeres tienen un ACCEPT hacia fuera (12,825 de 1 listado); 175,529 de esos pares son de motivos fuertes (VISUAL_HIGH, PHASH, TITLE_EXACT, SCORER_ACCEPT, JUDGE_SAME, HUMAN_SAME).
- Pasa también con las etiquetas: 633471 (rank 6 de `cv2.7`, bolso impermeable) y 691576 (Nike Vomero Roam) tienen un par `HUMAN_SAME` (CLAUDE) hacia otro clúster de 1–2 listados y siguen separados.
- En la muestra, el 33 % de los pares copia son ACCEPT sin unir (68 % de todos los ACCEPT sin unir de la muestra son SAME/VARIANT, frente al `q_accept_unmerged` 0.5 del modelo de ganadores).
- Evidencia: [§3](../evidencia/2026-09-28-sobreparticion.md), `sobreparticion/scripts/q_aceptados_sin_unir.sql`.

## H-532 · 2026-09-28 · [Bandas] Dónde están las copias y qué corrección las une con precisión: la unión de clústeres pequeños por ACCEPT fuerte acierta 17/21; las reglas por puesto (D-461, D-462) no
- Mecanismo de los 215 pares SAME/VARIANT: GRAY pendiente 48 %, ACCEPT sin unir 33 %, REJECT `LOW_SIGNAL` 14 %, no recuperados 3 %.
- Precisión por zona (detalle ciego): unión (ACCEPT fuerte desde un clúster de 1–2 listados hacia uno mayor) 17/21 = 81 % (IC 60–92 %; 9/10 en los estratos no usados para diseñarla); `TOP_VISUAL` (GRAY_VISUAL, visual ≥ 0.93, puesto ≤ 3) 13/17 = 76 %; región del scorer (visual ≥ 0.90, puesto ≤ 5, `p_same` ≥ 0.20) 26/47 = 55 %; D-462 (`LOW_SIGNAL` de puesto ≤ 3) 21/276 = 7.6 %; D-461 (puesto visual ≤ 3 no recuperado) 2/128 = 1.6 %.
- `ps2` en la zona gris: en promedio calibrado con el desplazamiento +1.74 de `cv2.8` (q 26.0 % frente a 25.6 % observado en 402 pares) pero separa poco (p < 0.02: 12 % observado; p ≥ 0.20: 48 %).
- Efecto de la unión en `cv2.8` sin reconstruir: 9,743 clústeres unidos, 142,465 → 132,722; 9,773 de ≤ 2 identidades pasan a ≥ 3; solo 43 de los 22,710 entregables de `cv2.7`.
- Evidencia: [§3–§4](../evidencia/2026-09-28-sobreparticion.md), `sobreparticion/correccion.json`, `efecto_attach_src2.json`, `calibracion-ps2.md`.

## H-533 · 2026-09-28 · [Bandas] Ceelike (H-536): la copia estaba recuperada pero quedó en GRAY con `p_same` 1 % o en `LOW_SIGNAL`; una marca rara compartida acierta 79–86 % en pares etiquetados pero ≈ 3 de 11 en la cabeza
- 6 listados en 4 clústeres de `cv2.8` (693225, 707459, 711747, 716097). «CEELIKE PASTA DE DIENTES» (2099543) tiene visual 0.80–0.81 con dos listados de 707459 pero MiniLM 0.21–0.22 («pasta de dientes» frente a «nano-hydroxyapatite»): GRAY_VISUAL con `p_same` 0.010, y el juez no llega. Los pares con visual 0.735–0.774 son `LOW_SIGNAL`. 1935096 («nanohydroaptatite», sin marca y mal escrito) no comparte token raro y su bge es < 0.65. El «KIT X2» del mismo proveedor queda aparte (`fused` 0.86 < 0.92 de las variantes).
- «Comparten un token con df ≤ 10» (df = listados activos con el token; «ceelike» df 10): en las 2,658 etiquetas CLAUDE 32/40 (80 %), con visual ≥ 0.7 23/29 (79 %), ≥ 0.8 18/21 (86 %); recobra 8 % de los positivos. En `cv2.8`: 76,419 pares de distinto proveedor y clúster comparten un token así (50,139 fuera de `candidate_pairs`; 12,444 GRAY/REJECT con visual ≥ 0.7).
- En el top-300 de `cv2.7`: 61 entregables comparten un token raro con otro clúster, 11 con visual ≥ 0.7, y por el título solo ≈ 3 parecen el mismo artículo (no verificado con fotos): la marca aparece en otros productos (Kairos reloj y repisa, Revlon plancha y secador).
- Evidencia: [§5](../evidencia/2026-09-28-sobreparticion.md), `sobreparticion/marca-*.json`.

## H-534 · 2026-09-28 · [UI] El «93 %» de «Posibles duplicados» era el coseno más alto (foto o título), no una probabilidad; en el reloj Kairos era título 0.925 con foto 0.68 y `p_same` 0.0005
- `views/v2/evidence.outside_candidates` devolvía `strength` = max(visual, visual máx., MiniLM, bge) y el panel lo mostraba como porcentaje suelto. Clúster 473323 (`cv2.7`): 2013187 título 0.925 / foto 0.682, REJECT `HUMAN_DIFFERENT`, `p_same` 0.00055; 577121 título 0.907 / foto 0.548, `LOW_SIGNAL`.
- Arreglado en `c1d9174` (D-513): «parecido de título 93 % · foto 68 %», nota de que no es probabilidad, «prob. mismo producto (ps2) < 1 %» aparte y la decisión del build.
- Evidencia: [§6](../evidencia/2026-09-28-sobreparticion.md).

<!-- agente-competencia-tipo: H-525 … H-529 (D-472 (c), D-473, D-515). Evidencia: docs/evidencia/2026-09-28-competencia-tipo.md -->

## H-525 · 2026-09-28 · [Tipo] La familia `family-v1` no sirve como «tipo de producto»: cubre el 60 % de los clústeres, es de 2 clústeres en la mediana y la del reloj Kairos tiene 1 proveedor
- `cv2.7`: 69,389 de 116,310 PRODUCT (59.7 %) tienen familia; 24,856 familias con p50 / p90 / p99 = 2 / 5 / 11 clústeres; en los entregables de la vista 1, 7,183 de 15,730 (46 %) tienen familia y sus proveedores tienen p50 1–2, p90 3–7. La familia de «reloj kairos dama pulso en acero» (#473323) es «reloj de pulso en acero» con 1 proveedor y 2 listados. La familia une representantes a bge ≥ 0.80 (D-065): mide casi-el-mismo-producto, no el tipo. `product_concepts` cubre ≈ 9 % del catálogo (18,974 filas).
- Evidencia: [evidencia](../evidencia/2026-09-28-competencia-tipo.md) §2.

## H-526 · 2026-09-28 · [Tipo] `tipo-v1` en `cv2.7`: la mitad de los entregables tiene ≤ 10 proveedores del tipo y el 20 % más típico > 40; los relojes y bolsos del dueño salen «alta»
- `score_type_competition --build cv2.7` (61,297 clústeres de las vistas con vector; 488 s con escritura, pico 992 MB con `OPENBLAS_NUM_THREADS=4`). Entregables de «hasta 4» (28,510): identidades del tipo p50 10, p80 40, p90 74, p99 233. Niveles: baja ≤ 10, media 11–40, alta > 40; en «hasta 2» con ganancia ≥ 20,000 (18,194): baja 8,944 (49 %), media 4,852 (27 %), alta 3,296 (18 %), sin determinar 1,102.
- Los 12 del dueño: Kairos 49, Reward 153, dispensador «Dropi Cup» 65, bolso niños 206, bolso dama 116, combo reloj + perfume 146 → alta; K5 + linterna 35, sábana bambú 32, shilajit 22 → media; camilla de masaje 6, gabán 1 → baja; «smarth g force» 2 (error: sustantivo «force»).
- Evidencia: [evidencia](../evidencia/2026-09-28-competencia-tipo.md) §5 y `competencia-tipo/informe-cv2.7.md`.

## H-527 · 2026-09-28 · [Tipo] Para «el mismo tipo» la bola de embeddings sola no sirve (la mandan las palabras de ruido) y la foto no separa; el sustantivo principal + coseno bge ≥ 0.62 acierta en el 81 % de los vecinos
- 28,510 entregables de `cv2.7`, vecinos a coseno bge ≥ 0.62 con coseno de foto SigLIP (4.85 M pares). Bola bge sola: «dispensador papel dropi cup» ≈ «Mug Prensa Coffee Dropi Cup» (0.81) y «TENSIOMETRO DROPI CUP» (0.76), mientras un reloj de dama cualquiera está a 0.62–0.70 del Kairos; con foto ≥ 0.75 casi todo queda en 1 proveedor (dos relojes distintos: 0.5–0.7). El sustantivo principal da la intuición del dueño (393 identidades venden algún reloj, 329 algún bolso, 54 shilajit, 11 camillas) y el coseno ≥ 0.62 dentro del sustantivo separa sentidos (consola de carro / de videojuegos).
- Revisión a mano (Claude) de 30 tipos al azar: 122 de 151 vecinos del mismo tipo (81 %); agrupación con sentido 19 sí, 2 parcial, 9 no (sustantivo de marca o en inglés 5, sustantivo ambiguo 4, sin sustantivo 1).
- Evidencia: [evidencia](../evidencia/2026-09-28-competencia-tipo.md) §3–§4.

## H-528 · 2026-09-28 · [Tipo] El 9 % de los clústeres de las vistas no tiene sustantivo principal; su conteo saldría «bajo» sea cual sea el tipo
- 5,495 de 61,297 (9.0 %); 1,491 de los 28,510 entregables de «hasta 4». Muestra de 25: «9pm inspiración 50ml dama», «parodontax encías», «skateboarding footwear», «homepod mini», «mosquitera adhesiva»…: la mitad son tipos comunes con título de marca. Sin sustantivo solo cuentan títulos casi idénticos (≥ 0.80), así que el nivel queda «sin determinar» (NULL) en vez de «baja».
- Evidencia: [evidencia](../evidencia/2026-09-28-competencia-tipo.md) §5.

## H-529 · 2026-09-28 · [Tipo] Grupos de tipo «de catálogo» / «héroe»: con el corte 0.60 y la regla ≥ 10 modelos, ≥ 1.6 modelos por proveedor y ≥ 6 proveedores o ≥ 30 modelos, un tercio de los entregables de «hasta 2» con ganancia son modelos de tipos de catálogo (6,030 de 18,194, en 669 grupos) y quedan 12,164 héroe
- Grupo de tipo = mismo sustantivo + enlace promedio de los centroides de título, corte 0.60 (0.55 junta peluche de juguete y peluche que respira; 0.65 parte los relojes de pulso por marca). `cv2.7`: 116,297 modelos → 23,080 grupos; 798 de catálogo con la regla final (≥ 10 modelos, ≥ 1.6 modelos por proveedor y ≥ 6 proveedores o ≥ 30 modelos: una tienda de un proveedor con 190 sliders o 42 relojes Joefox es catálogo; Chao Canas, 10 modelos de 5 proveedores, es héroe).
- Validación: 30 grupos al azar revisados a mano (Claude) 25/30; ejemplos del dueño 17/18 (sus típicos Kairos, Reward, K5, combo reloj + perfume, bolsos, sábana → catálogo; sus héroe Chao Canas, cojín de coxis, pasta dental de nanohidroxiapatita, medias térmicas, Splash Density, Crevip, shampoo en barra de romero, camilla, y los virales brasier e irrigador → héroe; la depiladora doble cabezal sale de catálogo ✗). Sin el mínimo de proveedores: 40/48.
- Evidencia: [evidencia](../evidencia/2026-09-28-competencia-tipo.md) §6–§7.

## H-433 · 2026-09-28 · [Skill] Dos comandos de la skill `mse-refresco` no siguen a `sg-v2` ni a la higiene h3: `supplier_identity_report.py` sin `--version` falla tras 10 min y `foto-bd.sql` cuenta todo el catálogo como «sin higiene»
- `py scripts/supplier_identity_report.py --build cv2.8 --sample 5000 --top 100` (comando de la skill §4) usa `--version` = `DEFAULT_IDENTITY_VERSION` = `sg-v1`; tras el paso 3.4 no quedan filas `sg-v1` (H-430) y el script cae con `IdentityUnavailable` **después de 599 s** de carga (10:32–10:42; `raw_data/logs/refresco-cv28-identidad-1032.log`). Con `--version sg-v2` corre.
- `foto-bd.sql` (skill §0) cuenta `sin_higiene` como `hygiene_version <> 'h1'`: con h3 vigente da 216,109 de 216,109 (05:51). La cifra útil (anteriores a T sin h3) se midió aparte: 0 tras el paso 3.1.
- Propuesta en D-413.

## H-434 · 2026-09-28 · [Etiquetas] 381 etiquetas CLAUDE (`sobreparticion:*`) entraron a las 10:09, después de que `cv2.8` cargara las suyas: el build y sus ganadores usan 2,658
- `build_clusters_v2` (07:01) y `score_winners_v2` (carga 08:26–09:18) leyeron 2,658 etiquetas de confianza (capa de ganadores: 2,551 sobre pares de miembros, 0 decisiones cambiadas). A las 10:09:54 se importaron 381 del agente de sobre-partición (`accept_fuera` 102, `cribado_same` 112, `control_different` 70, `cribado_variant` 61, `cribado_unsure` 35, `top_visual` 1); `label_agreement_report.py` (10:43) ya cuenta 3,039.
- En la muestra de 5,001 clústeres de `supplier_identity_report.py` (10:48) la capa con las etiquetas de ahora cambia 9 decisiones y añade 3 pares: repuntuar `cv2.8` (`score_winners_v2` sin `--rebuild`) las incorporaría; las fusiones que piden (`accept_fuera`, `cribado_same`) solo llegan a los clústeres con un build nuevo (`cv2.9`).
<!-- agente-investigacion-4: H-555 … H-559 (research 07, método del dropshipper de contraentrega). Evidencia: docs/research/07-metodo-dropshipper-producto-heroe-2026-09-28.md -->

## H-555 · 2026-09-28 · [Investigación 07] El dropshipper de contraentrega prueba 2–4 productos a 0.56–2.1 M COP cada uno y se queda con el que sobrevive: el error caro para el usuario de MSE es un falso héroe en la cabeza
- Flujo en Dropi (Andrey Business, 11 pasos, leído): elige del catálogo por costo, stock, proveedor, bodega y material de marketing; precio ≈ 2–3× el costo; anuncios en Meta/TikTok con video corto hacia landing o WhatsApp con formulario contraentrega; **confirma cada pedido antes de generar la guía**; entrega efectiva 65–80 %.
- Prueba: 10–20 USD/día durante 3–5 días y descarte si el CAC supera 10–12 USD (Andrey); 0.56–2.1 M COP en Meta o 0.8–1.5 M en TikTok por producto, 3–7 días, 2–4 productos antes de uno rentable (Sebas Duncan, 01-06-2026); «elegir por lo menos 3 Productos con Potencial» con stock ≥ 50 y > 50 ventas, 6 USD/día cada uno, una semana (Christian Chávez, PDF). Las herramientas LatAm (Dropkiller, Dropdata) infieren ventas por caída de stock; Dropi tiene un «Evaluador de Producto Ganador con IA» tras sesión (criterios no verificables).
- Consecuencia (inferencia): un candidato mal puesto en la cabeza cuesta una prueba entera; uno ausente cuesta poco. Pesa la precisión de la cabeza (D-515: cientos, con la misma exigencia).
- Evidencia: [research 07 §1](../research/07-metodo-dropshipper-producto-heroe-2026-09-28.md).

## H-556 · 2026-09-28 · [Investigación 07] La competencia que ve el dropshipper es por concepto: los 10 conceptos de la hoja H-535 los venden 1–143 identidades repartidas en 1–67 clústeres de `cv2.7`; la pasta de hidroxiapatita («1 proveedor, 96 %») la venden 13 identidades en 12 clústeres
- SQL de solo lectura (expresiones con límites de palabra sobre títulos activos `PRODUCT`, identidades `sg-v2`; cálculo propio, ilustrativo): irrigador oral 143 identidades / 67 clústeres; medias térmicas 32 / 16; cojín de coxis 15 / 10; depiladora doble 13 / 12; hidroxiapatita 13 / 12; Chao Canas 7 / 13; Relieve Sciatica 6 / 3; brasier reafirmante sin varilla 4 / 5; shampoo en barra 4 / 9; DS Labs Splash Density 1 / 2.
- Otras marcas con el mismo gancho (otra pasta con hidroxiapatita) son para el dropshipper competencia directa aunque no sean el mismo artículo. El conteo por concepto suma los fragmentos que la sobre-partición deja sueltos (H-530, H-536) sin depender del clustering.
- `tipo-v1` se queda corto con sinónimos: el «Bra Reafirmante sin Varilla» (2098020) tiene 3 identidades de tipo, nivel «bajo», porque su sustantivo es «bra».
- Evidencia: [research 07 §3.3 y anexo B](../research/07-metodo-dropshipper-producto-heroe-2026-09-28.md).

## H-557 · 2026-09-28 · [Investigación 07] Señales para un puntaje de héroe: título y una sola foto (descripción en el 2.9 %), sin stock por pasada; `product_id` ordena la antigüedad (≈ 850–1,000 IDs nuevos por día en 2026); «Dropi cup» en 980 títulos con el doble de inventario privado
- Activos `PRODUCT` (224,876): descripción > 50 caracteres 6,494 (2.9 %); `product_images` p50 = p90 = 1; variaciones 18.5 %; peso 8.3 %; `product_stock_log` 0 filas; `created_at` es la fecha de carga en MSE (desde 2026-05-18) y el índice no trae fecha de Dropi (H-281).
- Mayor `product_id` visto por primera vez: 2,152,920 (18-05), 2,165,589 (02-06), 2,281,245 (25-09), 2,282,751 (28-09) → orden de antigüedad utilizable; fecha solo para IDs recientes (cálculo propio).
- «Dropi cup» (competencia de Dropi entre dropshippers, jun–ago 2026, según resultado de búsqueda): 980 títulos de 76 cuentas; inventario privado de otros usuarios 5.1 % frente a 2.4 % del resto. Talla en variaciones: 12.6 % de los entregables de tipo «catálogo» frente a 8.5 % de los «héroe» (`cv2.7`).
- Tras la compuerta, `cv2.7` tiene 9,706 entregables de tipo héroe con costo 15,000–50,000 COP y P(S≤2) ≥ 0.8: sin una señal de calidad de concepto no hay cómo ordenarlos.
- Evidencia: [research 07 §1.6, §3.3, §4.1 y anexo A](../research/07-metodo-dropshipper-producto-heroe-2026-09-28.md).

## H-558 · 2026-09-28 · [Investigación 07] De los criterios de «producto ganador», solo «demostrable en video» tiene evidencia experimental; los umbrales de margen (2×, 2.5×, 3×) y de saturación (5–6, 15–20, 30 anunciantes) discrepan y no tienen método
- Evidencia E1: Kumar y Tan (2015, *Management Science*), experimento aleatorizado: video → +14.5 % ventas de ropa, +28.3 % de accesorios; Roggeveen et al. (2015, *Journal of Marketing*): el video aumenta la preferencia y la disposición a pagar en productos de disfrute; Gao et al. (2022): la presencia en videos cortos aumenta la intención de compra impulsiva (β 0.33–0.37).
- «Resuelve un problema», «no se consigue en tiendas», «público claro», «liviano», «no estacional»: consenso de mentores y herramientas (Andrey Business, Rocketfy, Dropdata, Minea), sin estudios; encajan con la «compra por impulso por sugerencia» de Stern (1962) y con la definición de héroe del dueño (D-473).
- Contraentrega: las guías dicen 60–85 % de los pedidos sin fuente; la CCCE (2025-I) dice tarjetas > 60 % y efectivo en descenso. Regulación que casi ninguna guía menciona: Meta exige 18+ y prohíbe atacar la apariencia en anuncios de salud y cosméticos (22-07-2026); INVIMA exige notificación sanitaria para vender cosméticos.
- Evidencia: [research 07 §2](../research/07-metodo-dropshipper-producto-heroe-2026-09-28.md).

## H-559 · 2026-09-28 · [Investigación 07] La valoración del dueño (H-535) tiene dos ejes: calidad de héroe (le gustaron conceptos con 1–32 identidades) y saturación publicitaria (marcó «viral» uno con 143 identidades y otro con 4, invisible desde la oferta)
- Los 8 que le gustaron son todos de «problema concreto» (canas, ciática, vello, coxis, frío, caída del cabello, dientes sensibles); 6 de 8 son de Belleza, Bienestar o Salud según la categoría de Dropi.
- Componentes de oportunidad calculables hoy (P(S≤2) + concepto + demanda + precio, máx. 45; cálculo propio): Mammoth 44.7, DS Labs 42.5, Vitarox 39.2, shampoo en barra 38.0, Chao Canas 34.1, brasier 33.0, Crevip 32.0, hidroxiapatita 29.4, medias 27.8, depiladora 17.9, coxis 15.0, irrigador 15.0. El irrigador cae; el brasier no (su viralidad está en los anuncios); el cojín de coxis cae aunque le gustó (15 identidades lo venden, dato que la hoja no mostraba).
- Consecuencia: un único número no representa las dos cosas; el puntaje separa concepto y oportunidad y necesita una sonda de anunciantes para la cabeza (D-537, D-539).
- Evidencia: [research 07 §3.3, §4.3 y anexo B](../research/07-metodo-dropshipper-producto-heroe-2026-09-28.md).
<!-- agente-lista: H-550 … H-554 (D-530…D-534, propuestas). Evidencia: docs/evidencia/2026-09-28-lista-completa.md -->

## H-550 · 2026-09-28 · [Ganadores] Distribución real de niveles de saturación en `cv2.7` (el build publicado): la mitad del catálogo evaluado es «descartable»
- Universo: los 116,310 clústeres PRODUCT de `cv2.7` con fila en `winners_v2` (no solo candidatos). Niveles (`gate_passed` + `sat_view_m` + `explorer_version`, sin columnas nuevas): muy_baja 15,730 (13.5 %) · baja 6,980 (6.0 %) · media 5,800 (5.0 %) · alta 30,872 (26.6 %) · descartable 56,928 (49.0 %).
- `descartable` mezcla dos poblaciones (H-553): 54,920 con `gate_passed = False` (motivo en `gate_failed`) y 2,008 que el explorador nunca evaluó (`explorer_version` nulo: k = 5–9 en 1,700, k ≥ 10 en 308; ninguno con k = 0 en este build).
- Evidencia: [2026-09-28-lista-completa.md §1](../evidencia/2026-09-28-lista-completa.md), `lista-completa/niveles-cv2.7.sql`.

## H-551 · 2026-09-28 · [Rendimiento] `/api/v2/winners/` filtraba el build por un JOIN que Postgres resolvía con Seq Scan paralelo de `winners_v2` entero; 35 s → 1 s filtrando por la columna propia
- La consulta base (`cluster__build_version=build`) obliga a Django a unir `winners_v2` con `clusters_v2` antes de filtrar. `EXPLAIN ANALYZE` sobre la consulta de la vista «todos» (página 1, `cv2.7`): `Parallel Seq Scan on winners_v2` leyendo 110,947 páginas (todos los builds), 13.6 s de ejecución (35.0 s de punta a punta con `sql_ro.py`).
- `winners_v2.build_version` (columna propia, indexada, `NOT NULL`, la escribe `score_build`) da exactamente las mismas 116,310 filas que el filtro por `cluster.build_version` + `level = 'PRODUCT'` (0 discrepancias). Filtrando por ella: página 1 → 1.0 s; una página profunda (offset 59,000) → 0.8 s.
- Afecta a **todo** el endpoint (candidatos, «hasta m», «todos»), no solo a la vista nueva: no se midió el efecto exacto en las otras vistas, pero usan la misma consulta base.
- Evidencia: [§4](../evidencia/2026-09-28-lista-completa.md), `lista-completa/explain-filtro-viejo.sql`, `verificacion-build-version.sql`, `pagina1-filtro-nuevo.sql`.

## H-552 · 2026-09-28 · [Ganadores] El nivel «alta» (30,872 clústeres de `cv2.7`, 100 %) no tiene competencia del tipo medida: `score_type_competition` solo corrió sobre las 4 vistas seleccionadas por la FDR
- Cruce nivel × `type_kind`: muy_baja/baja/media tienen catálogo y héroe medidos (31–39 % catálogo); «alta» (`sat_view_m` nulo, fuera de las vistas 1–4) tiene `type_kind` nulo en el 100 % de sus filas — el universo que `score_type_competition --build cv2.7` puntuó (61,297 clústeres) es el de las vistas, no el de la compuerta de valor aprobada.
- `?exclude_catalog=1` no los oculta (`type_kind` nulo pasa el filtro), pero tampoco los prioriza por competencia del tipo en el orden (`x_type` queda en el valor neutro «no medido» = 1, ni antes ni después de los medidos).
- Evidencia: [§2](../evidencia/2026-09-28-lista-completa.md), `lista-completa/nivel-tipo-cv2.7.sql`.

## H-553 · 2026-09-28 · [Ganadores] «Descartable» junta compuerta fallida (con motivo) y «nunca evaluado por muy saturado» (sin motivo) en un solo nivel
- De los 56,928 clústeres de `cv2.7` en «descartable», 54,920 (96.5 %) tienen `gate_failed` con el motivo exacto (precio, margen, stock, título, foto) y 2,008 (3.5 %) no tienen ninguna evaluación (`explorer_version` nulo, k ≥ 5 observado): la tarjeta de estos últimos muestra «sin evaluar por el explorador», no un motivo de compuerta.
- No es un error de datos — es honesto con lo que se sabe de cada uno — pero el nivel no distingue las dos causas en el resumen de arriba (`meta.nivel_resumen` solo cuenta, no desglosa el motivo dentro de «descartable»). Queda como mejora posible, no implementada en esta rama.
- Evidencia: [§1](../evidencia/2026-09-28-lista-completa.md).

## H-554 · 2026-09-28 · [Ganadores] `exclude_catalog=1` por defecto esconde entre el 31 % y el 39 % de los tres mejores niveles de `cv2.7`
- Con el interruptor por defecto de la vista «todos» («solo héroe»): muy_baja pierde 4,957 de 15,730 (31.5 %), baja 2,413 de 6,980 (34.6 %), media 2,265 de 5,800 (39.1 %) — quedan como «tipos de catálogo», visibles solo con «incluir tipos de catálogo» (agrupados por tipo, D-473/D-515).
- Cuantifica, con datos de `cv2.7`, cuánto le cuesta al dropshipper el filtro «solo héroe» que ya traía `feat/competencia-tipo` (D-515): un tercio de lo mejor de la lista es catálogo, coherente con H-529 (33 % de los entregables «hasta 2» del agente-competencia-tipo).
- Evidencia: [§2](../evidencia/2026-09-28-lista-completa.md), `lista-completa/nivel-tipo-cv2.7.sql`.

## H-435 · 2026-09-28 · [Ganadores] `cv2.8` (π 0.883, `sg-v2`): 65,430 candidatos y 26,890 entregables (+31 % con la misma compuerta `ranking-v3`); vuelven los de 2 identidades y los de 3 entran en «hasta 4»
- Universo 215,511 (+28.5 % frente a `cv2.7`); candidatos 49,802 → 65,430; entregables `ranking-v3` 20,457 (simulado sobre `cv2.7`, H-429) → 26,890; FDR del conjunto 0.055 → 0.035; P(S ≤ 2) de la cabeza 0.978 → 0.996. Candidatos de 2 identidades 0 → **761** (407 entregables): con π > 0.75 se cumple lo que H-343 preveía.
- Explorador `sat-v1` (entregables, ganancia ≥ 20,000): «hasta 1» 22,050 · «hasta 2» 26,890 · «hasta 3» 30,138 (746 de k = 2) · «hasta 4» 32,716 (1,001 de k = 2 y **27 de k = 3**). Corrige para `cv2.8` lo que H-440 medía con π 0.69 (ningún k = 3–4 en ninguna vista).
- `sg-v1` → `sg-v2` sobre la partición de `cv2.8`: 6,225 clústeres bajan de k, 3,009 llegan a k = 1; 982 de los que bajan son candidatos. No separado cuánto del +31 % es π y cuánto identidad (haría falta repuntuar).
- De los 100 primeros entregables de `cv2.7`, 70 siguen en el top-100 de `cv2.8`, 26 siguen entregables más abajo, 1 queda candidato no entregable y 3 dejan de ser candidatos (ahora k = 2).

## H-436 · 2026-09-28 · [Bandas] `bands-v4pg` en `cv2.8`: 3,821 pares `PRICE_GAP` de misma foto dejan de rechazarse; 3,689 quedan pendientes y tocan 20 candidatos (3 entregables, ninguno del top-100)
- Bloque `bands_v4` del build: `initial_gray_same_photo_price` 3,821 (0 `GRAY_VISUAL_TITLE`: la regla sigue aceptando, D-398). Al final, 3,689 GRAY (el scorer puede rechazarlos, no aceptarlos).
- No fusionan: entran en los ganadores como unidades pendientes. Tocan 2,196 clústeres PRODUCT; 20 son candidatos y 3 entregables (SQL `refresco-cv2.8/efecto-bands-v4pg.sql`, 102 s). Sin construir con `bands-v3` no se sabe cuántos candidatos quita la corrección (H-409 estimaba 18 sobre `cv2.7`).

## H-537 · 2026-09-28 · [Ganadores] Al menos 4 «ganadores» del top-100 de `cv2.8` no tienen ninguna foto real del producto (logo, «PRIVADO», captura de pantalla): la compuerta de foto no los ve
- Anotación de `b09` (11:38, partes 1, 2, 4 y 7): 1898059 (tenis McQueen; única foto = logo «OUTLET IMPORTADORA»), 594600 (tenis Puma; foto = captura de un panel de ventas), 2203793 (zapatillas; logo «PRIVADO») y 639522 (chaqueta; «PRODUCTO PRIVADO»). La compuerta `sin_foto` de `ranking-v2m/v3/v4` solo detecta marcadores por pHash repetido (D-331/D-332), no logos únicos ni capturas.
- Efecto: un dropshipper no puede evaluar un producto sin foto, y esos productos suben porque sin foto no se emparejan con nada (parecen únicos). Encargado al agente-foto (clasificación texto-imagen con SigLIP sobre los embeddings guardados).

## H-538 · 2026-09-28 · [Verificación] Con búsqueda amplia (`verif:nbr` K = 5), 7 de los 100 primeros entregables de `cv2.8` tienen otro proveedor con el mismo artículo; 0 pasan de 2 proveedores
- Lote `b09` (1,112 pares: 851 `verif:nbr`, 237 `verif:top`, 24 `verif:text`), 16 anotadores Opus (11:44), control del orquestador 12/12 (6 con fotos, 6 por título). Resultado: 1,058 DIFFERENT, 47 UNSURE (sobre todo fotos de relleno), 6 VARIANT y 1 SAME. Ganadores afectados: reflector «Solar Light» (1411251, 2007880, 2151144: kit 2x1 de otro proveedor), peluche cobija safari (947366), estrella de peluche (1077069), buso ovejero «79 Inspired» (1655922) y reloj SKMEI 2202 (1716439).
- Comparación: en `cv2.7` la auditoría de recobrado halló copia en 3/20 del top-20 (H-480); en `cv2.8` 7/100, todas de 1 → 2 proveedores (siguen siendo candidatos para «hasta 2»). Importadas: **4,151 etiquetas CLAUDE**. Evidencia: `docs/evidencia/etiquetas-claude/batches/b09/`.
## H-545 · 2026-09-28 · [Clustering] Por qué el enlace promedio de `cv2.8` deja ACCEPT sin unir: lo que diluye el enlace son sobre todo los pares GRAY (29 % de |A|·|B|), no los ausentes (14 %); ni vetos ni el tope de tamaño
- Re-simulación en memoria de la partición PRODUCT de `cv2.8` con el código del build (`products.cluster_products`) desde `pair_decisions` (11 s; misma cifra de clústeres, 142,465; 166 de 215,511 listados en 29 clústeres difieren por los pesos guardados con 6 decimales y el orden de fusión junto a vetos).
- De los 102,340 pares de clústeres con ≥ 1 ACCEPT entre ellos, 102,187 quedan separados porque el enlace (suma de pesos / |A|·|B|) no llega a 0.85 (mediana 0.24); 153 por un veto; 0 por el tope de 200. De los |A|·|B| pares posibles de esos clústeres (media ponderada por aristas ACCEPT): 48 % aristas, **29 % GRAY sin decidir**, 8 % REJECT (64 % `LOW_SIGNAL`), **14 % nunca recuperados**. Con el lado menor de 1 listado, los ausentes son 9 %; solo con clústeres de 21–200 pasan de la mitad (29 pares de clústeres).
- Etiquetas SAME (CLAUDE) entre clústeres distintos: 211 de 407, 210 por dilución y 1 por veto; juez SAME: 87 de 181 (65 dilución, 22 veto).
- Un efecto del orden de UPGMA: una arista de etiqueta pesa 0.95 (juez 0.90), por encima de casi todas las automáticas (`max(fused, 0.88)`), así que sus dos listados se fusionan primero y pueden quedar fuera de sus clústeres naturales (test `test_must_link_left_out_of_the_linkage_…`). En `cv2.8`, 238 de los 588 pares etiquetados o juzgados SAME están juntos solo por su propia arista (324 juntos con ella, 86 sin ella).
- Evidencia: [2026-09-28-enlace-clustering.md §2](../evidencia/2026-09-28-enlace-clustering.md), `enlace-clustering/diagnostico.json`, `tablas.md §1`.

## H-546 · 2026-09-28 · [Clustering] Las uniones obligatorias (etiqueta SAME y juez SAME unen sus dos clústeres, con vetos y tope) suben el recobrado sin bajar la precisión: 79 % de las fusiones nuevas son el mismo artículo, frente al 60 % de la línea base
- Sobre las decisiones de `cv2.8` con `bands-v5`: 588 pares obligatorios, 246 fusiones, 324 ya juntos, 18 bloqueados por veto, 0 por tamaño. 132,724 → 132,570 clústeres; tamaño máximo 92 → 120; clústeres ≥ 51 listados 8 → 18; cadenas sospechosas 23 → 27.
- Etiquetas de `cv2.8` en validación cruzada de 4 pliegues (el pliegue medido vuelve a su banda sin etiqueta ni veto): precisión de co-agrupación 0.896 → 0.904, recobrado 0.275 → 0.324 (base `cv2.8` 0.897 / 0.214); fusiones nuevas frente a `cv2.8`: 45 bien, 4 mal.
- Revisión ciega (par al azar de listados de otra identidad en 38 fusiones nuevas decididas, nunca el par etiquetado): 30/38 = **79 %** [64–89] mismo artículo. Como grupos iniciales («pre»): 0.899 / 0.305. Con las aristas etiquetadas fuera del enlace (evita el efecto de H-545): recobrado 0.334, pero sus fusiones propias son el mismo artículo 18/30 = 60 %.
- Evidencia: [§4–§5](../evidencia/2026-09-28-enlace-clustering.md), `variantes.json`, `revision-resultados.json`.

## H-547 · 2026-09-28 · [Clustering] Promediar solo sobre los pares observados no arregla la sobre-partición: con GRAY contado apenas une; con GRAY como desconocido une con ≈ 50 % de acierto; el enlace simple con vetos encadena
- B1 (REJECT y GRAY = 0, solo los ausentes fuera del promedio: lo literal de D-516): 131,388 clústeres, etiquetas P 0.911 R 0.275 (igual recobrado que `bands-v5`), muestra del agente-fusion 20 bien / 9 mal en lo nuevo, 43 cadenas (23 con v5).
- B2–B4 (GRAY también fuera; cobertura mínima 0 / 50 % / 75 %): etiquetas P 0.82–0.88, R 0.31–0.42; revisión ciega de sus fusiones nuevas 15/29 (B3) y 15/30 (B4) ≈ 50 %, por debajo de la línea base (60 %). B2: 122 clústeres ≥ 51 listados.
- B0 (enlace simple: la media de las aristas, solo vetos y tope): 115,573 clústeres, P 0.695, 396 clústeres ≥ 51, 610 cadenas sospechosas.
- Unión de `bands-v5` ampliada a clústeres fuente de 3–5 (C1) o de cualquier tamaño (C2): revisión 27/40 = 68 % y 18/25 = 72 %, pero las etiquetas bajan a P 0.84; no se adopta sin más evidencia.
- Evidencia: [§4–§5](../evidencia/2026-09-28-enlace-clustering.md), `variantes.json`, `revision-resultados.json`.

## H-548 · 2026-09-28 · [Clustering] La otra cara: dentro de los clústeres de `cv2.8` con ≥ 2 identidades, un par al azar de otra identidad es el mismo artículo solo 24/40 = 60 % [45–74]; la unión de `bands-v5` medida igual, 16/29 = 55 %
- Línea base de pureza para la revisión ciega (40 clústeres uniformes entre los 25,077 con ≥ 2 identidades). Errores: combo frente a componente, otro modelo de zapato o tenis, tensiómetro de brazo frente a muñeca, otra piscina, otro exprimidor.
- La unión de `bands-v5` a nivel de miembro al azar da 55 % [38–72], frente al 81 % medido en la arista que la causa (H-532): el listado que se une suele ser el mismo artículo que *su* vecino, pero el clúster destino ya está mezclado.
- La sobre-partición (H-530) y la mezcla conviven: `n_suppliers` puede estar inflado en clústeres grandes y el enlace promedio no es el único límite de la calidad (VISUAL_TITLE acierta 43 %, H-390).
- Evidencia: [§5](../evidencia/2026-09-28-enlace-clustering.md), `enlace-clustering/revision3/`.

## H-549 · 2026-09-28 · [Clustering] Ceelike no se arregla con ningún enlace (no hay ACCEPT ni etiqueta entre sus clústeres); con sus 10 etiquetas ciegas (10/10 SAME/VARIANT) queda en un grupo. Proyección de `cv2.9`: 142,465 → 132,465 clústeres
- En las 15 variantes Ceelike queda en 4 clústeres (3 + 1 + 1 + 1). Los 10 pares entre sus clústeres, revisados a ciegas: 7 SAME, 3 VARIANT (pack x2). Con esas etiquetas (propuestas, `ceelike-propuestas.csv`, no importadas) y las de hoy, los 6 listados quedan juntos con y sin `cluster-v2`.
- Proyección con todas las etiquetas de hoy (2,932 sin UNSURE): `cv2.8` 142,465 clústeres (117,388 de 1 identidad) → `bands-v5` 132,669 → `bands-v5` + `cluster-v2` 132,465 (111,667 de 1 identidad; máx. 120 listados). 5,265 «únicos» de `cv2.8` dejan de serlo. Entregables de `cv2.8` (26,890): 14 pasan a ≥ 3 identidades (0 del top-100), 57 únicos ganan un competidor y 321 comparten grupo con otro entregable. No es medida de precisión (usa las etiquetas).
- Anomalía vista: el entregable nº 8 de `cv2.8` («chaqueta italiana importada», 639522) usa la foto de una gorra de su mismo proveedor (pHash 0, visual 1.0); `bands-v5` lo une a las dos gorras.
- Evidencia: [§6–§7](../evidencia/2026-09-28-enlace-clustering.md), `enlace-clustering/proyeccion-cv2.9.json`.
<!-- agente-foto: H-565 … H-569 (H-537, foto válida sin descarga). Evidencia: docs/evidencia/2026-09-28-foto-valida.md -->

## H-565 · 2026-09-28 · [Fotos] Los embeddings SigLIP guardados por imagen sirven para clasificar por similitud texto-imagen, pero la clasificación directa (zero-shot) no basta: hace falta calibrarla con etiquetas
- Mismo espacio por código: `image_embeddings` = `normalize(get_image_features(...).pooler_output)` (salida de la cabeza de visión = `image_embeds` de SigLIP) y `get_text_features` = `text_embeds`; `logit = cos · 112.33 − 16.546`. Las 4 fotos de H-537 tienen arriba la frase que las describe («a screenshot of a sales dashboard», «the words PRODUCTO PRIVADO», «a store logo with its name», «text that says PRIVADO»).
- Zero-shot (máx. logit no-producto − máx. logit producto): AUC 0.977–0.982 sobre 514 imágenes etiquetadas, pero en la franja media confunde portadas de libro, lienzos y cajas blancas, telas, anuncios de perfume e infografías: precisión poblacional estimada 0.65 (42 frases) o 0.92 con recobrado 0.61 (64 frases) al margen ≥ 3.
- Evidencia: [§1](../evidencia/2026-09-28-foto-valida.md).

## H-566 · 2026-09-28 · [Fotos] El embedding de una imagen puede no ser el de su foto de hoy: el loader reescribe `product_images.url` por posición y el vectorizador no vuelve a vectorizar
- De 5,898 pares de imágenes del mismo producto con la misma URL de hoy y vectorizadas en el mismo lote, 3,256 (55 %) tienen coseno < 0.9 (una misma foto da ≈ 1; 971 pares > 0.99). Con el mismo pHash de hoy: 2,871 de 6,295 < 0.9.
- Afecta a todo uso por imagen de `image_embeddings` (también el emparejamiento visual), no solo a la foto válida. Relacionado con H-365 (hash de la foto principal desactualizado por el mismo upsert).
- Evidencia: [§8](../evidencia/2026-09-28-foto-valida.md).

## H-567 · 2026-09-28 · [Fotos] Detector `foto-siglip-lr-v1` (regresión logística sobre 64 frases, colapsada a un vector): AUC 0.996 fuera de muestra; con umbral 4, precisión 0.98 en una muestra apartada; 3,171 productos del catálogo sin ninguna foto real
- 515 imágenes etiquetadas a mano sobre la foto de hoy (146 N). Validación cruzada por producto: umbral 4 → precisión 0.992, recobrado 0.877. Muestra apartada (107): 42 N y 1 P con score ≥ 4 (0.977, IC 0.88–1.00); 7 de 28 en [0, 2) son no-producto (guía de tallas, podio vacío, clip-art); 0 de 31 en [−3, 0); 0 de 93 al azar. Recobrado poblacional estimado ≈ 0.86 (cota débil por debajo de −3).
- `mark_photo_content` en `mse_dev` (136 s la primera vez, segundos después): 245,349 imágenes, 3,642 no-producto (1.5 %), 3,171 de 219,170 productos sin ninguna foto real; 1,720 de ellos no los ve la regla por pHash (D-331/D-332).
- Evidencia: [§2–4](../evidencia/2026-09-28-foto-valida.md), `foto-valida/etiquetas-imagenes.csv`.

## H-568 · 2026-09-28 · [Fotos] Por producto, entre los entregables, el detector acierta menos que por imagen: 13 falsos positivos de 60 con umbral 2 (juguetes a escala, semillas, bandera, vinilo), 1 de 39 con umbral 4
- 60 clústeres entregables de `cv2.8` marcados con umbral 2 (12 del top-1000 + 48 al azar), todas sus fotos de hoy revisadas: 46 aciertos, 13 falsos positivos con score 2.1–3.6 (salvo un sobre de semillas en la mano, 5.5), 1 dudoso. Con umbral 4: 38 aciertos y 1 falso positivo (0.97, IC ≈ 0.87–1.00); los 7 del top-1000 son aciertos.
- Los entregables «parecen únicos» y concentran tipos raros cuya foto parece un gráfico. Los embeddings de esos falsos positivos son del 25–26 sep (no es H-566).
- Evidencia: [§5](../evidencia/2026-09-28-foto-valida.md), `foto-valida/validacion-producto-cv2.8.csv` y sus hojas.

## H-569 · 2026-09-28 · [Ganadores] En `cv2.8`, 175 de 26,890 entregables (0.7 %) no tienen ninguna foto real; en el top-100 son exactamente los 4 de H-537 y en el top-1000, 7
- Ranking persistido `ranking-v3` + regla `exclude_non_product_photo` (umbral 4): caen los rangos 1 (1898059), 8 (639522), 28 (2203793), 41 (594600), 244 (750783, «Imagen para Logo»), 674 (1736332, logo) y 758 (1959369, «Captura.PNG»).
- Con `ranking-v4` (D-474) los entregables cambian: la cifra con `ranking-v4f` queda sin medir hasta que la fase B de `cv2.8` pueda repuntuar (memoria).
- Evidencia: [§6](../evidencia/2026-09-28-foto-valida.md), `foto-valida/caen-cv2.8.csv`, `foto-valida/informe-cv2.8.md`.

<!-- agente-reembed: H-570 … H-574 (H-566, D-548). Evidencia: docs/evidencia/2026-09-28-reembed.md -->

## H-570 · 2026-09-28 · [Fotos] Causa de H-566 confirmada: el loader reescribe la URL por posición y el vectorizador solo toma productos sin centroide; el daño está en los productos importados de DropTools que el scraper profundo volvió a cargar
- `loader.py`: *upsert* de `product_images` por `(product_id, position)` que reescribe `url`; `vectorizer.py` `_PENDING_SQL`: solo productos sin `product_embeddings`. Un embedding por `image_id` nunca se rehacía.
- Los productos importados de DropTools (mayo–junio, 63,700 filas, H-036) traen galerías completas; el scraper profundo emite solo la foto principal, que el loader escribe en la posición 0. Si en junio la principal no era la primera, la posición 0 cambia de foto y la principal queda repetida en su posición antigua (señal `dup`, H-365).
- Reconstrucción con los JSONL archivados por el loader (desde 2026-09-25 12:38 UTC; 0 saltos por saturación y 0 fallos de galería en 548 archivos del log): la última URL del historial coincide con la de hoy en todas las filas. En la era del scraper profundo solo 91 filas cambiaron de URL después de vectorizarse.
- Evidencia: [§1–2](../evidencia/2026-09-28-reembed.md), `reembed/alcance-senales.sql`, `reembed/alcance.json`.

## H-571 · 2026-09-28 · [Fotos] ≈ 7,300 de 246,509 embeddings de imagen (3.0 %) son de una foto que la fila ya no tiene; 96–97 % de los 7,091 marcados lo están
- Muestra estratificada de 196 imágenes con la foto de hoy re-vectorizada en CPU: `stale:history` 29/30 otra foto, `stale:changed_after` 9/11, `unknown:before_history|dup` 29/30, `…|nodup` 3/40; controles y filas sin cargas posteriores 0/85.
- Extrapolado: 6,769 (5,835–6,961) en `dup`, 478 (165–1,267) en `nodup`, 86 en `stale:*`; total ≈ 7,333 (IC alto 13,468 por los estratos con 0/20). Los 7,091 marcados contienen ≈ 6,855 desactualizados (precisión ≈ 97 %, recobrado ≈ 93 %).
- Evidencia: [§3–4](../evidencia/2026-09-28-reembed.md), `reembed/muestra-coseno.csv`, `reembed/tabla-extrapolacion.md`.

## H-572 · 2026-09-28 · [Ganadores] En `cv2.8` (`ranking-v4f`), 1,077 de 38,047 entregables tienen algún producto con el embedding de la foto principal desactualizado; 11 en el top-100 (puesto 2 incluido) y 39 en el top-1000
- Su centroide, el `visual_max_img` de sus pares y su fila de `photo_content` (regla `sin_foto`) se calcularon con la foto vieja. `cv2.8` no cambia; el arreglo llega con la re-vectorización, `mark_photo_content` y el siguiente build de pares.
- Evidencia: [§5](../evidencia/2026-09-28-reembed.md), `reembed/entregables-cv2.8.txt` (13:10).

## H-573 · 2026-09-28 · [Fotos] Misma foto ≥ 0.995, otra foto ≤ 0.967 (SigLIP bf16 en CPU frente a fp16 en GPU); el umbral < 0.9 de H-566 cuenta solo dos tercios; el chequeo en CPU cabe en 1.44 GB solo con el `py` global
- 85 imágenes con la URL vectorizada: coseno 0.9953–0.9999; 70 con otra foto: ≤ 0.9674 (mediana 0.81–0.87: suele ser otra foto del mismo producto). 19 de 30 `dup` desactualizados quedan por debajo de 0.9.
- Torre de visión en bf16 leída tensor a tensor: 1.44 GB comprometidos con el `py` global (`torch` solo CPU); con el `.venv` (CUDA) 2.1 GB por las DLL de CUDA, y `safe_open` del safetensors de 3.3 GB falla con os error 1455 (memoria comprometida insuficiente).
- Evidencia: [§3](../evidencia/2026-09-28-reembed.md), `scripts/analysis/reembed_sample_check.py`.

## H-574 · 2026-09-28 · [Fotos] Las filas «huérfanas» tienen el embedding de su URL (0 de 20 difieren) y los productos importados sin recarga tampoco (0 de 20): no son parte de H-566
- `unknown:no_history|pos>0` (26,144 embeddings de 14,016 productos) y `|pos0` (5,818): ninguna carga las tocó desde el 25-sep y su foto de hoy es la vectorizada. Si esas fotos siguen en la galería de Dropi no se sabe: el scraper profundo solo ve la principal (H-380, D-350 (3)).
- `…|nodup` (6,378) queda sin marcar por defecto: 8 % desactualizados.
- Evidencia: [§3–4](../evidencia/2026-09-28-reembed.md).
<!-- agente-concepto: H-560 … H-564 -->

## H-560 · 2026-09-28 · [Concepto] Buscando el concepto como un dropshipper, el 35.8 % de los héroe «hasta 2» de `cv2.7` lo venden > 6 identidades y el 23.3 % > 12; la cabeza de `score_m` tenía ≈ 38 % de conceptos con ≥ 10 contados a mano
- Medida `concepto-v1` (sustantivo + gancho con sinónimos y variantes de escritura sobre los 228,471 listados activos, sin accesorios, más casi-idénticos bge-m3 ≥ 0.85; identidades `sg-v2`) sobre los 61,303 clústeres de las vistas de `cv2.7` en 677 s, < 1 GB.
- Héroe «hasta 2» con valor (15,340): ≤ 3 2,945 · 4–6 1,958 · 7–12 1,907 · > 12 3,579 · sin determinar 4,951 (nombres, marcas o combinaciones que nadie más vende con ese sustantivo).
- Cabeza de `score_m`: por la medida, 25 conceptos con ≥ 10 identidades en el top-100; a mano, 12 de 32 filas muestreadas del top-100 (38 %). Casos del encargo: pasta de hidroxiapatita de la hoja 13 (a mano 13–16), irrigador 144 (140–143), cojín de coxis 16 (15), depiladora doble cabezal 16 (13–44), brasier reafirmante 4 (4–21), Chao Canas 7 (7–54).
- Evidencia: [../evidencia/2026-09-28-busqueda-concepto.md §2–§4](../evidencia/2026-09-28-busqueda-concepto.md), `busqueda-concepto/concepto-cv2.7.json`, `cabeza-cv2.7.md`.

## H-561 · 2026-09-28 · [Validación] Contar a mano la competencia por concepto no es reproducible a ±30 %: dos anotadores Opus ciegos coinciden en 19/26 (73 %); el nivel de generalidad (nombre o tipo) decide el número
- 52 clústeres (40 al azar de los 120 primeros de la lista héroe de `cv2.7` + los 12 de la hoja H-535) contados por 4 anotadores con una copia local del catálogo (`buscar.py`); 26 recontados por un segundo anotador: ±30 % 19/26, el segundo dentro del rango del primero 24/26.
- Los desacuerdos vienen del alcance del concepto: Chao Canas 7 por el nombre (anexo B) frente a 54 y 45 «shampoo cubre canas»; Mammoth 1 frente a 13 y 11 «crema de agrandamiento»; medias térmicas 32 (anexo) frente a 5 y 6 (la foto son medias de peluche); brasier reafirmante 4 frente a 9 y 21.
- `concepto-v1` frente a ellos: anexo B 10/12 dentro de ±30 %; anotador en la cabeza 15/40 (55 % dentro de su rango); 0 falsos héroe (medida ≤ 3 con consenso > 6) y 2 falsas saturaciones en los 52. El criterio «±30 % en ≥ 80 %» de D-535 está por encima del acuerdo humano.
- Evidencia: [../evidencia/2026-09-28-busqueda-concepto.md §2.1–§2.3](../evidencia/2026-09-28-busqueda-concepto.md), `busqueda-concepto/anotaciones/`, `eval-reglas-final.json`.

## H-562 · 2026-09-28 · [Concepto] El coseno bge-m3 al clúster no separa el concepto del resto del sustantivo: las palabras de ruido pesan más que el gancho
- Sobre todos los listados del sustantivo: medias térmicas del concepto 0.51–0.58 frente a «pares de medias SP-16 DROPI CUP» 0.84; Chao Canas 0.52–0.60 frente a «Adidas Guo Chao» 0.46–0.54; cojín de coxis 0.64–0.77 frente a cojines de silicona 0.72.
- Por eso el concepto es léxico; bge solo suma casi-idénticos del mismo sustantivo (τ 0.85): cambia el nivel de 599 de 61,303 clústeres de `cv2.7` y de ninguno de la muestra; bajar a 0.70 corrige 6 de 23 falsos «≤ 3» de la cabeza nueva y empieza a crear falsas saturaciones.
- Evidencia: [../evidencia/2026-09-28-busqueda-concepto.md §3](../evidencia/2026-09-28-busqueda-concepto.md), `busqueda-concepto/bge-separacion.txt`.

## H-563 · 2026-09-28 · [Cabeza] Ordenar por la medida de concepto selecciona sus errores: en el top-100 reordenado de `cv2.7`, 16 de 92 filas contadas a mano venden un concepto con ≥ 10 identidades aunque la medida diga ≤ 3
- 67 búsquedas distintas del top-100 de `score_concept` contadas a ciegas por 5 anotadores: de los 67 conceptos «≤ 3», 23 (34 %) tienen > 6 a mano y 18 (27 %) ≥ 10. Top-100: 16 de 92 filas con ≥ 10 (antes ≈ 38 %; la reordenación lo reduce a menos de la mitad, no a 0).
- Errores: marca o modelo tomado como gancho (reloj Tsera 87, pastillas Vi King 59, perfumes Yara/Amber 35, vape Solo Bar 27, reloj Joefox 11, hoyadora Stihl 10), ganchos débiles o de otra clase (pijama «celeste» 26, tacón «medio» 44, cabina «pmpo» 29, celular «smartphone» 13, camión «truck» 16) y diseños de un tipo lleno (disfraces 10, lienzos 12). La competencia del tipo no los separa (14 de los 18 tienen `type_level` baja) y solo penalizar sería peor (32 % en la muestra 1).
- Evidencia: [../evidencia/2026-09-28-busqueda-concepto.md §2.4](../evidencia/2026-09-28-busqueda-concepto.md), `busqueda-concepto/cabeza-validada-cv2.7.md`, `eval-cabeza-nueva.json`.

## H-564 · 2026-09-28 · [Concepto] Frente al buscador real de Dropi (sondas con sesión del orquestador), la medida acierta ±30 % en 9 de 17 consultas: falla con marcas que se buscan por su nombre y con frases exactas únicas de productos con muchos parecidos
- Aciertos: Chao Canas 7 = 7, shampoo en barra 5 (4), Ceelike 5 (6), brasier reafirmante 4 (IA: 5 con el mismo título), y 1 en los 5 únicos de verdad (Mammoth, arepera, esqueleto humano, hostas, spray de algas; su nivel queda «sin determinar» por diseño).
- Fallos: Truly 7 frente a 28 y Rainbow Light 1 frente a 9 (marcas revendidas por muchos); cortador de cerámica 8 frente a 1 en Clásica y 14 en IA, extractor de golpes 9 frente a 4 (IA 14), medias térmicas 48 frente a 24 (Clásica exige la frase seguida). La medida queda entre la búsqueda por frase y la semántica de Dropi.
- El paso con LLM (qwen3:8b; qwen2.5vl:7b con foto), pensado justo para marcas y nombres, no se pudo medir: GPU con el vectorizador desde las 11:29 y memoria comprometida 53–57 GB.
- Evidencia: [../evidencia/2026-09-28-busqueda-concepto.md §2.5, §6](../evidencia/2026-09-28-busqueda-concepto.md), `busqueda-concepto/sonda-dropi-cv2.7.md`, `docs/evidencia/sonda-dropi-28/` (orquestador).

## H-437 · 2026-09-28 · [Ganadores] Con `ranking-v4f` la cabeza de `cv2.8` es otra: 0 de los 100 primeros de la fase A (`ranking-v3`, verificados con `b09`) siguen en el top-100; la verificación de `b09` no cubre la cabeza nueva
- `score_winners_v2 --build cv2.8 --ranking ranking-v4f --ranking-only` (12:47–13:07, 1,247 s, 1.41 GB) y `--explorer-only --explorer-gate ranking-v4f` (13:08–13:57, 2,931 s, 3.88 GB): **38,047 entregables** de 65,430 candidatos (v3: 26,890). Excluidos: baratija 19,181, caro para su tipo 11,084, título genérico 5,024, costo alto 4,518, sin foto 2,998, sin stock 7. Los 4 sin foto real que señaló el orquestador (1898059, 639522, 2203793, 594600: puestos 1, 8, 28 y 41 de v3) salen por `sin_foto`.
- De los 100 primeros de la fase A (`docs/evidencia/refresco-cv2.8/top100-faseA.txt`): **0 en el top-100 de v4f**; 48 dejan de ser entregables (caro para su tipo 43, baratija 23, costo alto 14, sin foto 4; una regla puede ir con otra) y los 52 restantes quedan en los puestos 1,666–19,842 (mediana 15,648). Los 7 ganadores con segundo proveedor de H-538 ya no están en la cabeza (puestos 2,171–21,288 o fuera).
- Consecuencia: `b09` verificó (con `verif:nbr`) la cabeza de `ranking-v3`; la de `ranking-v4f` está sin verificar con búsqueda amplia. Antes de entregar la lista del tester o publicar, hace falta un lote `verif` del top-100 de v4f (propuesta en D-414). Las etiquetas de `b09` entran en los ganadores solo con una repuntuación completa (la capa de etiquetas se aplica al puntuar; `--explorer-only` las aplicó solo a los 6,585 clústeres que recargó).

## H-438 · 2026-09-28 · [Tester] La lista del tester (100 primeros por `rank_v2`, `ranking-v4f`) no es la cabeza que muestra la API por defecto (héroe + `score_concept`): 23 de sus 100 tienen un concepto saturado y 37 son de catálogo
- `export_winners_for_tester.py --build cv2.8 --top 100 --deliverable-only` (14:25, rama `fix/tester-export-v4`, 81 s) ordena por `rank_v2`. Cruce con las columnas de hoy (`docs/evidencia/refresco-cv2.8/tester-top100-concepto.sql`): concepto `saturated` 23, `high` 15, `mid` 14, `low` 23, sin determinar 25; **37 de catálogo** (`type_kind = 'catalog'`), 24 con competencia del tipo alta.
- La vista por defecto de la API (D-515 héroe, D-535 `score_concept`) tiene 0 conceptos con ≥ 10 identidades en su top-100 (`concept_head_report.py`, 14:21): las dos «cabezas» son listas distintas.
- Además, `ranking_report.py` (14:09) recalcula `ranking-v4f` con los listados de ese momento y `rank_v2` difiere en 34,811 de 38,045 entregables (máx. |Δ| 4,814; `is_deliverable` en 3): con el loader recargando (reembed, 13:25) la posición de precio se mueve; el orden persistido es el de las 12:47–13:07.
- En la cabeza hay fotos que el detector `foto-siglip-lr-v1` deja pasar aunque su nombre de archivo sugiere captura de pantalla (puesto 1 «…Screenshot…chrome.jpg», puesto 4 «Captura.PNG»); no verificado a ojo. Las 100 fotos responden 200 a un `HEAD`.

<!-- orquestador-noche-27: H-539 … H-543 (sonda de Dropi con sesión, 28 sep tarde) -->

## H-539 · 2026-09-28 · [Dropi] El buscador de Dropi tiene modo «IA» (semántico, hasta 60 resultados con stock) y búsqueda por foto sobre el mismo `v4/index`; la búsqueda «simple» devuelve hasta 60, no 0–4
- `search_type: "semantic"` devuelve `objects.products` con `total_stock` e `image_ia`. `imageBase64` devuelve los 20–30 productos más parecidos a una foto.
- Hay además un filtro «Con órdenes», que es una señal de demanda por probar, y una búsqueda por ID.
- Una búsqueda desde la barra de la página cuesta una sola llamada. El cupo `X-RateLimit` es por sesión: navegador 35–50/50, scraper 44–49/50.
- H-215 («0–4 tarjetas») medía el DOM, no la API.
- Evidencia: [§1](../evidencia/2026-09-28-sonda-dropi-sesion.md).

## H-540 · 2026-09-28 · [Verificación] 19 de 70 candidatos de la cabeza son falsos únicos: Dropi muestra el mismo producto en 4–42 identidades, que casi todas ya están en `mse_dev`
- Son marcas y productos de moda: proyector astronauta 42, mini shaver 33, Truly 28, medias térmicas 24, Rainbow Light 9, Ceelike 6…
- Todos tenían `n_suppliers = 1` en `cv2.7`/`cv2.8`.
- Cobertura local de lo que devolvió Dropi en los lotes 1–2: 22/23 (chao canas), 27/30 (Rainbow Light), 53/59 (Truly), 25/26 (medias térmicas).
- El fallo es de emparejamiento (misma marca con otra foto u otro título), no del censo.
- `concepto-v1` lo corrige para los tipos genéricos, pero no para las marcas: Truly 7 frente a 28, Rainbow Light 1 frente a 9.
- Evidencia: [§2](../evidencia/2026-09-28-sonda-dropi-sesion.md), `sonda-dropi-28/resumen-por-candidato.md`.

## H-541 · 2026-09-28 · [Verificación] 28 únicos confirmados por nombre y foto (14 de cuidado personal, 14 de herramientas y gadgets); la búsqueda por foto sirve para descartar, no para contar
- La lista está en la evidencia §2 y en la página del dueño (artifact «Verificación en Dropi»).
- Cinco más son únicos solo por modelo, en un tipo saturado (15–20 identidades en IA): ventilador FAN-20, reloj GT1, lonchera YBH-13, Cleanhome y Matacucarachas La Patrona.
- La búsqueda por foto encuentra al propio candidato en 25 de 34 búsquedas y tiende a devolver productos del mismo proveedor, por el estilo de la foto.

## H-542 · 2026-09-28 · [Scraper] La tercera pasada se cortó en `start=108480` (38 %) por una página vacía mientras el navegador del MCP cargaba el catálogo sin palabra clave con la misma cuenta
- Hipótesis no probada: la carga sin palabra clave rehace el orden «Aleatorio» de la cuenta.
- Reanudada a las 14:19 con `SCRAPER_DEEP_START=108480`. Estado previo copiado en `deep_state/state-pass3-corte-108480.json`.
- Mientras corre el scraper, el navegador solo busca con palabra clave.
- Evidencia: [§3](../evidencia/2026-09-28-sonda-dropi-sesion.md).

## H-543 · 2026-09-28 · [Censo] 229,901 productos distintos en `mse_dev`; la lista de Dropi para Colombia acaba en ≈ 282,000 posiciones y cada pasada aún trae productos viejos nunca vistos
- La pasada 2 dio +51,187 altas; la pasada 3 lleva +37,575 al 37 %. Los IDs de esas altas están repartidos en todos los tramos.
- IDs nuevos de verdad: 102 el 26 y 470 el 28, en días parciales.
- Estimación del catálogo: 280,000–320,000, no medida. `v4/index` va con `no_count: true` y el conteo no se ha pedido.
- Hay 8,680 activos sin verse en más de 7 días: `is_active` nunca baja.
- Evidencia: [§4](../evidencia/2026-09-28-sonda-dropi-sesion.md).

## H-544 · 2026-09-28 · [Censo] De 20 entregables de `cv2.8` que ninguna pasada deep vio (último visto en mayo o junio), 12 ya no existen en Dropi y 8 siguen publicados, 5 de ellos con stock: el orden «Aleatorio» omite productos de forma sistemática
- Búsqueda «# ID» de Dropi (`search_type: "id"`, 1 resultado si el producto existe): 5 de 5 controles vistos hoy aparecen.
- Muestra con semilla fija (`sonda-dropi-28/muestra-no-vistos.sql` y `.txt`): 12 de 20 dan 0 resultados. Los 8 que siguen tienen stock 12–1,000 en 5 casos (búsqueda IA). Datos: `lote8-vigencia-por-id.json` y `lote9-vigencia-stock.json`.
- En `cv2.8` hay 1,461 entregables con el representante sin ver desde antes del 25-sep, 26 de ellos en el top-1000 (`rank_v2`). En la cabeza de la vista «todos» había 4, vistos por última vez el 2026-06-02.
- Consecuencias:
  - No se pueden excluir sin más: ≈ 40 % sigue vivo.
  - Tampoco se pueden dar por buenos: ≈ 60 % ya no existe.
  - Tres pasadas «Aleatorio» no bastan como censo; hace falta el censo por proveedor (D-523).

## H-575 · 2026-09-28 · [Concepto] El caso del dueño se repite en `cv2.8`: la bolsa térmica para cólicos en forma de peluche queda «saturada» con 31 identidades porque `concepto-v1` traduce «bolsa» por bolso/cartera
- `winners_v2` de `cv2.8`:
  - 1941117 «Bolsa Agua Térmica Para Colicos Peluche»: `concept_suppliers = 31`, `saturated`, consultas ["bolso agua", "cartera agua"].
  - 2146201, 1992320 y 2147882 (peluches para cólicos): concepto sin medir.
- Otros héroes con «forma» saturada y uso distinto, medidos bien o casi:
  - faja para piernas hinchadas (1891878): 6, «faja piernas»;
  - DermaMag, spray de magnesio (2023726): 5, «magnesium spray»; el buscador IA de Dropi muestra 2 sprays parecidos;
  - vaso snack dúo (1871450): 2, «vaso snack».
- Riesgo: si el gancho de uso no se detecta o un sinónimo lo cambia, el conteo cae sobre el sustantivo genérico y entierra un héroe. Es el miedo del dueño (mensaje de las ≈ 15:00).
## H-585 · 2026-09-28 · [Vigencia] `mark_vigencia --build cv2.8`: 5,099 de 142,465 clústeres (3.6 %) sin ver desde el censo `deep`, 1,401 de 38,047 entregables (3.7 %), 25 de los primeros 1,000
- Un solo `UPDATE` por lote (`--batch-size` 5000, 30 lotes), 59.9 s sobre `mse_dev`.
- | ámbito | vista | sin_ver_censo | total | — total 137,366 / 5,099 / 142,465; entregables 36,646 / 1,401 / 38,047; top-1000 975 / 25 / 1,000.
- Evidencia: [§3](../evidencia/2026-09-28-vigencia.md), `docs/evidencia/vigencia/mark-vigencia-cv2.8.json`.

## H-586 · 2026-09-28 · [Vigencia] La API sube ≈ 0.3–0.5 s en el explorador y en `scope=todos` con la anotación `x_vig`; sigue en 2–3 s salvo `?vigentes=1` (hasta 3.9 s medido)
- `curl -w "%{time_total}"` contra un `runserver` propio en :8021 (libre), `mse_dev`/`cv2.8`: lista simple 2.0–2.5 s
  antes y después (sin tocar); explorador (`max_suppliers=2`) 2.5–2.7 s → 2.9–3.1 s; `scope=todos` 2.3–2.5 s →
  2.7–2.8 s; `scope=todos`/explorador con `?vigentes=1` 3.0–3.9 s (no medido en aislamiento; máquina compartida con
  scraper y vectorizador, D-186 §6).
- Evidencia: [§4](../evidencia/2026-09-28-vigencia.md).

## H-587 · 2026-09-28 · [Vigencia] `last_seen_max` por todo el clúster da 1,401 entregables `sin_ver_censo`, no los 1,461 de H-544 (representante solo): ≈ 60 clústeres tienen un miembro no representante visto después del 25-sep
- `last_seen_max` (D-565, propuesta) toma el máximo `last_seen_at` entre **todos** los miembros activos del
  clúster vía `cluster_membership_v2`, no solo el producto representante que usó H-544.
- Evidencia: [§3](../evidencia/2026-09-28-vigencia.md).

## H-588 · 2026-09-28 · [Vigencia] `mark_vigencia` es idempotente: mismo `vigencia`/`last_seen_max` fila a fila con `--batch-size 2` (3 lotes) que con `--batch-size 5000` (1 lote), sobre los mismos datos
- Cada lote recalcula desde el catálogo dentro del propio `UPDATE` (no lee la marca anterior).
- Evidencia: [§5](../evidencia/2026-09-28-vigencia.md), `tests/test_vigencia.py::test_mark_vigencia_is_idempotent_and_batch_size_does_not_change_the_result`.

## H-589 · 2026-09-28 · [Vigencia] Suite completa del worktree en verde tras el cambio: 1,573 passed (14 nuevas en `test_vigencia.py`, 2 en `test_api_v2.py`); frontend `npm run build` y `npm test` (12) también en verde
- Evidencia: [§5, §6](../evidencia/2026-09-28-vigencia.md).

<!-- agente-censo: H-590 … H-594. Evidencia: docs/evidencia/2026-09-28-censo-proveedor.md -->

## H-590 · 2026-09-28 · [Censo] La web de Dropi filtra `v4/index` por proveedor con `supplier_id` en el cuerpo, y su orden «Aleatorio» consiste en no mandar `order_by`
- Fuente: bundle público de Dropi, copia del 2026-09-25 (chunk 6559 y `main.js`). Los fragmentos se extrajeron por
  script.
- Cajón «productos del proveedor»: `{pageSize: 30, startData, supplier_id: Number(id), country, …, no_count: true,
  search_type: "simple"}`. Pagina con `startData += pageSize` y termina en la primera respuesta vacía.
- Página `/dashboard/provider/:id`: manda `supplier_id: this.id`. Su orden por defecto es
  `{name: "Aleatorio", value: undefined}`, así que no manda `order_by`.
- Lista de proveedores:
  - `GET /users/getDataProductsSuplier` (`type_user`, `result_number`, `start`, `textToSearch`, `user_verified`,
    `orderby`…);
  - `POST /users/getDataProductsSuplierFilter`, sin `orderby` ni `count`: es la de `/dashboard/providers` en ese bundle.
- Los logs de red del scraper no guardan cuerpos: `supplier_id` no se pudo ver ahí. Las 80 llamadas a
  `getDataProductsSuplier` son los carruseles del panel (`start=0`, categorías 1 y 6).
- No verificado: que el servidor aplique el filtro con el cuerpo que captura el deep. Lo dirá la prueba de 3
  proveedores (D-573).
- Evidencia: [§2.1](../evidencia/2026-09-28-censo-proveedor.md), `censo-proveedor/bundle-extractos.txt`,
  `red-proveedores.txt`.

## H-591 · 2026-09-28 · [Censo] Un censo por proveedor cuesta ≥ 10,711 peticiones de `v4/index`, y cada una tarda 5–6 s en responder con cualquier offset: 18–38 h estimadas
- `mse_dev` (15:22):
  - 8,101 cuentas de proveedor y 231,719 productos;
  - Σ(n/60 + 1) = 10,711 peticiones;
  - 7,434 proveedores caben en una página y 46 tienen más de 600 productos (máximo 7,004, mediana 4).
- Logs del deep, con esperas de 2–4 s: mediana entre páginas de 8.85 s desde `start = 0`, 8.89 s desde 105,000 y
  9.54 s en la 3b. Lo lento es la consulta aleatoria, no el `OFFSET`.
- Estimación, no medida: 6–11 s por petición → 18–38 h para el censo completo. La lista de proveedores cuesta
  ⌈count/30⌉ peticiones por barrido, de 1 a 6 barridos según se re-baraje.
- El incremental de 30–60 min (D-523) solo sale si la lista se cubre en un barrido.
- Evidencia: [§2.4](../evidencia/2026-09-28-censo-proveedor.md), `censo-dist.txt`, `ritmo-v4index.txt`.

## H-592 · 2026-09-28 · [Scraper] `v4/index` nunca devuelve una página llena: 0 de 2,075 páginas de 60 traen 60 ítems
- Pasada 1: 1,745 páginas con 42–59 ítems (moda 52). Pasada 3b hasta las 15:25: 330 páginas con 44–58.
- El offset avanza 60 y se ocultan ≈ 13 % de las filas de cada página. Esas filas no reaparecen en otra página.
- Consecuencias:
  - Una página corta no marca el final; el censo termina un proveedor con una página vacía o al pasar su
    `products_count`.
  - Si `products_count` cuenta las filas ocultas, lo obtenido quedará ≈ 13 % por debajo (`corto`).
- Evidencia: [§2.2](../evidencia/2026-09-28-censo-proveedor.md), `censo-proveedor/items-por-pagina.txt`.

## H-593 · 2026-09-28 · [DropTools] Un worktree nuevo de DropTools no tiene `.env`, y la configuración de producción no arranca sin él
- `droptools_backend/settings.py` pide `SECRET_KEY` y rechaza la contraseña de BD por defecto del repo.
- Los tests del scraper corren sin secretos con `DEBUG=True`, que usa los valores de desarrollo: 66 passed.
- La corrida real desde `DropTools-wt-censo` necesita el mismo `.env` que `DropTools-wt-scraper`, copiado sin leerlo
  (`cp`). Así se montó `DropTools-wt-scraper` el 25.

## H-594 · 2026-09-28 · [Censo] El catálogo nuevo de Dropi (ruta Go) pagina el «Aleatorio» con semilla, pero en el bundle del 25 solo para Paraguay y los betatesters
- Ruta: `getProductListCatalogoGo` → `POST <api_go>/produit/<user_id>/search`. Manda `seed` y guarda `data.seed` de la
  respuesta. La activan `countriesAllowedGoPath = [PARAGUAY]` o el modo betatester.
- La cuenta de Colombia va por `v4/index`, sin semilla. Eso es coherente con las repeticiones y omisiones del deep
  (H-217, H-544).
- No se usa: cambiar de ruta o de orden lo decide el dueño (skill `mse-scraper-dropi` §1).
- Evidencia: [§2.3](../evidencia/2026-09-28-censo-proveedor.md), `censo-proveedor/bundle-extractos.txt`.

## H-576 · 2026-09-28 · [Dropi] El filtro «Con órdenes» del catálogo no consulta el catálogo: probablemente es personal (pedidos de la cuenta), no una señal de demanda global
- Al activarlo con la búsqueda «colicos», la URL pasa a `…&orders=true` y la web no hace ninguna llamada a `v4/index` ni a otro endpoint de productos. Recargar la página tampoco la hace: solo pide el usuario, las categorías y la lista de proveedores.
- Sin el filtro, «colicos» (Clásica) devuelve 52 publicaciones: el concepto de bolsa térmica para cólicos está hoy muy concurrido.
- Queda sin verificar qué hace con una cuenta que sí tiene pedidos. No se usa como señal (H-539 lo había listado como candidata).
<!-- agente-marca: H-580 … H-584 (competencia por marca o nombre propio, guarda «uso distinto»). Evidencia: docs/evidencia/2026-09-28-competencia-marca.md -->
## H-580 · 2026-09-28 · [Marca] Frente a las sondas de Dropi, `marca-v1` sube 8 de los 10 falsos únicos con marca o nombre propio y deja en ≤ 2 los 28 únicos confirmados; los 8 casos fijos del dueño no suben y Truly, Rainbow Light, Ultrapods y G-Shock sí
- Falsos únicos (19 de H-540 + 6 «saturados por nombre» de la cabeza de `cv2.8`): 9/24 con `brand_suppliers` ≥ 3; 8/10 entre los que tienen marca o nombre propio (fallan «azúcar glow» y «colon clean»: español + palabra inglesa genérica).
- Únicos confirmados (H-541): 28/28 quedan en ≤ 2 (0 falsas alarmas). Con el concepto, 19/28 (9 falsas alarmas).
- Dueño: Truly 25, Rainbow Light 8, Ultrapods 18, G-Shock 3 (Dropi: 28, 9, 21, 5). Protegidos: 8/8 (bolsa y peluche térmico para cólicos, también con Stitch; faja Vitality; DermaMag; vaso snack; filtro de acuario).
- Cuando la frase coincide con la consulta del orquestador (27 casos), el conteo local queda a ±30 % del de Dropi en 22.
- Evidencia: [§2](../evidencia/2026-09-28-competencia-marca.md), `competencia-marca/validacion-sondas.md`.

## H-581 · 2026-09-28 · [Marca] Contar una palabra rara del título sin más sube 8,937 entregables de `cv2.8`: la dominan préstamos y palabras de función que el diccionario no trae y nombres aplicados a productos distintos
- Primera corrida en seco (léxico `es_CO` + coherencia bge-m3 ≥ 0.65 + uso): «oversize» 414 clústeres, «perfumero» 149, «leggins» 114, «dildo» 100, «shilajit» 69, «biotina» 57.
- El coseno de título (≥ 0.65) no separa un personaje, un diseño o un modelo de moto aplicado a productos distintos: en esa corrida «hello» subía 56 clústeres, «labubu» 54, «capibara» 43 y «gixxer» 39 (relojes, peluches, bolsos y repuestos distintos con el mismo nombre).
- Con palabras de función y préstamos, guarda de tipo de producto (sustantivo del título o tipo dominante) y adjetivos fuera: 5,303 cambios, dominados por marcas reales con muchos vendedores (Lattafa 93, Truly 81, Yara 49, Casio 46, Stanley 25).
- Evidencia: [§3](../evidencia/2026-09-28-competencia-marca.md), `competencia-marca/dry-runs-resumen.txt`, `dry-run-1-frases.txt`, `dry-run-3-frases.txt`.

## H-582 · 2026-09-28 · [Marca] Con las guardas, `marca-v1` sube de nivel 5,302 entregables de `cv2.8` y deja protegidos 943 con k ≤ 2 cuyos homónimos venden otro producto u otro uso
- `score_brand_competition --build cv2.8` (16:52): 92,417 medidos, 36,445 con nombre; ≥ 3 identidades en 16,594.
- Cambios: muy baja → media 1,335, muy baja → alta 1,689, baja → media 455, baja → alta 703, media → alta 1,120. En la vista por defecto (`exclude_catalog=1`): muy baja 19,784 → 17,956, baja 4,144 → 3,484.
- Protegidos (k ≤ 2 en muy baja/baja, ≥ 3 identidades coherentes con el nombre que no cuentan): 874 por tipo de producto, 69 por uso. Ejemplo: 2146201 (bolsa térmica de cólicos peluche Stitch) casa con 30 identidades coherentes y solo 2 lo venden para cólicos.
- Evidencia: [§3](../evidencia/2026-09-28-competencia-marca.md), `competencia-marca/cv2.8-niveles.md`, `score-cv2.8.json`, `casos-cv2.8.txt`.

## H-583 · 2026-09-28 · [Concepto] `concepto-v1.1` en `cv2.8`: la bolsa térmica para cólicos deja de contar carteras y, con otros dos peluches de cólicos y la faja Vitality, queda como «concepto concurrido, uso distinto»; 3,586 conceptos en total
- Causa de H-575: `stem()` quitaba la vocal de género y «bolsa» caía en el grupo cartera/bolso/handbag (31 identidades con «bolso agua», «cartera agua»). Con `KEEP_GENDER` la búsqueda es «bolsa agua» (28 identidades, que sí venden bolsas de agua), y la guarda ve que solo 3 las venden para cólicos en peluche.
- 1941117, 1992320, 2146201 y 1891878: uso distinto (identidades con el uso 3, 2, 2 y 1). 2147882: 7 identidades venden bolsas de agua para cólicos, no se neutraliza. DermaMag 5 («magnesium spray») y vaso snack 2 sin cambio. Ninguno cambia de nivel.
- 881 de 78,701 conceptos ya medidos cambian de nivel; 61,218 clústeres de «alta» y «descartable» evaluados por el explorador se miden por primera vez.
- 3,586 conceptos con uso distinto; 843 en clústeres con k ≤ 2 en muy baja/baja.
- Evidencia: [§4](../evidencia/2026-09-28-competencia-marca.md), `competencia-marca/concepto-v1.1.md`.

## H-584 · 2026-09-28 · [API] El piso de marca y la guarda de uso no cambian el tiempo de la lista: 2.4–3.3 s en caliente con la rama y 2.3–2.9 s con `desarrollo`, sobre `cv2.8` y la máquina cargada
- `scripts/exp/winners_api_timing.py` (Django `Client` contra `mse_dev`, 3 peticiones por consulta): vista por defecto 2.43–2.67 s (rama) frente a 2.39 s (`desarrollo@be7de01`); página 40, `deliverable=1` y `score_concept` dentro de 0.3 s salvo una petición de 3.3 s.
- La primera petición en frío tardó 14.7 s con la rama y 5.7 s con `desarrollo`; no medido por qué.
- Todo está precalculado: una columna entera más en el `CASE`/`GREATEST` del nivel y una clave JSON en el orden del concepto.
- Evidencia: [§5](../evidencia/2026-09-28-competencia-marca.md), `competencia-marca/api-tiempos.json`, `api-tiempos-desarrollo.json`.

## H-577 · 2026-09-28 · [Héroes escondidos] Primera tanda de la cola D-555 en Dropi: 2 héroes rescatados, 1 probable y 1 «único» corregido a saturado
- Cola: `sonda-dropi-28/heroes-escondidos.sql` y `.txt`. Son los 25 primeros por `rank_v2` de `cv2.8` con 1 proveedor, vistos en el censo, concepto ≥ 7, sin piso de marca y sin catálogo. Búsquedas en `lote10-heroes-escondidos.json`.
- **Rescatados:**
  - Peti Poop (494596): spray para el inodoro antes de usarlo. En IA solo salen cepillos, limpiadores y protectores. El concepto «eliminador olor» (13) lo enterraba.
  - Chaleco moldeador de brazos 3 en 1 (1829898): solo CREACIONES JQ tiene ese uso; los demás chalecos son de torso. El concepto «chaleco moldeador» (7) lo enterraba.
- **Probable:** amuleto pájaro macuaco (1924860). 2,000 uds en inventario privado y la IA no trae otro igual, pero tampoco trae el propio.
- **Corrección:** «super magnesio y ashwagandha» (1085004) no es único. Con IA salen ≥ 6 proveedores con el mismo combo; en H-541 se había contado entre los únicos porque solo se buscó por nombre. La página del dueño está corregida (versión 2).
- **Marca a medias:** «G SHOCK PLUS» (1917098) tiene 4 identidades con «g shock» en Clásica, pero `brand_suppliers` < 3 en su clúster.
- **Concepto que tenía razón (mismo uso, marca única):** ToroX (vigorizante), Muqi (despigmentante), Colvid (multivitamínico) y Base Serum 10 (base de maquillaje).

## H-605 · 2026-09-30 · [Cola dropi] Las sondas del 28 sep dan 1,523 pares «candidato frente a otra identidad» de 80 candidatos que nunca habían llegado a un anotador
- Embudo de 2,267 filas (209 consultas de 141 candidatos):
  - 146 son el propio candidato;
  - 278 listados no están en `mse_dev`;
  - 296 son de la misma identidad `sg-v2`;
  - 0 no son vendibles hoy.
- Quedan 1,523 pares distintos. Solo 2 tenían etiqueta y 0 estaban en `b01`…`b09`.
- De los 386 elegidos para `b10`, solo 1 comparte clúster en `cv2.8`.
- 61 candidatos no dan ningún par:
  - 20 solo se buscaron por ID;
  - 41 tienen búsquedas por nombre sin otra identidad vendible.
- Evidencia: [§4](../evidencia/2026-09-30-cola-dropi.md), `cola-dropi/resumen-b10.md`.

## H-606 · 2026-09-30 · [Cola dropi] Lote `b10`: 386 pares, 102 de ellos negativos (26.4 %); 3 fotos con 403 y 4 listados sin foto en la BD
- Por grupo: 232 de falsos únicos, 52 de candidatos sin veredicto, 87 de únicos confirmados y 15 de únicos por modelo en un tipo saturado.
- Por modo: 200 Clásica, 131 IA y 55 foto.
- Fotos: 497 de 500 disponibles. Las 3 fallidas dieron HTTP 403 (`2100866/g1`, `2136078/g1`, `2136078/g2`).
- 4 pares tienen un lado sin URL de imagen (1989616, 1990093, 2040961, 2186129).
- 725 de los 772 lados traen una sola foto. No se midió por qué.
- Las 64 hojas de contacto de la parte 1 cargan sin marcas `FALTA` ni `ERR`.
- Evidencia: [§4, §6](../evidencia/2026-09-30-cola-dropi.md), `batches/b10/manifest.md`, `cola-dropi/comprobacion-b10.md`.

## H-607 · 2026-09-30 · [Cola dropi] El título no separa «mismo producto» de «mismo tipo»: los negativos de tipo se parecen en título casi tanto como los falsos únicos por nombre
- Coseno bge mediano de los pares elegidos:
  - `neg:tipo` por IA: 0.701 (p25–p75 0.621–0.754);
  - `pos:falso_unico` por Clásica: 0.730 (0.668–0.831);
  - `neg:unico` por IA: 0.607;
  - por foto: 0.42–0.51.
- Las fotos y las etiquetas tienen que decidir estos pares. Un umbral de título más bajo uniría también los otros modelos del tipo (FAN-20, GT1, YBH-13…).
- Evidencia: [§5](../evidencia/2026-09-30-cola-dropi.md), `cola-dropi/comprobacion-b10.md`.

## H-595 · 2026-09-30 · [Etiquetas b10] Casi todos los «falsos únicos» por marca son la misma marca o el mismo concepto con otro producto; solo 16 % de sus pares son el mismo artículo. Y 5 de los 27 «únicos confirmados» sí tienen el mismo artículo en otra identidad
- Lote `b10`: 386 pares construidos desde las sondas de Dropi (`feat/cola-dropi`) y anotados por 6 anotadores Opus. Resultado: DIFFERENT 332, SAME 29, VARIANT 16, UNSURE 9. Control del orquestador a ciegas: 6/6 de acuerdo. Importado como CLAUDE `claude-opus-5.5`; el total de etiquetas CLAUDE pasa a 4,812.
- **Por grupo** (`docs/evidencia/cola-dropi/estratos-b10.csv`):

  | Grupo | Pares SAME/VARIANT |
  |---|---:|
  | Falsos únicos | 37/232 (16 %) |
  | Únicos confirmados | 7/87 |
  | Tipo saturado | 0/15 |
  | Otros | 1/52 |

- **El mismo artículo en varias identidades:** mini shaver 9/10, Ceelike 7/10, mini joyero 5/10, Ultrapods 5/10, proyector astronauta 4/10, barra magnética 3/10.
- **La misma marca o concepto con otro artículo** (0–1 de 10 pares SAME): Truly, Rainbow Light, medias térmicas, chao canas, glicinato, remolacha, colon clean, shampoo en barra, bolso manos libres, G-Shock y extractor de golpes.
- **Únicos corregidos por la foto o la IA:**
  - cortador de cerámica (1920577): SAME con 3 identidades (Stockeado, Unimarket, JUSBUNNY);
  - vaso snack dúo (1871450);
  - esqueleto humano (1562046, con CALISHOP);
  - tiras colorantes (2208962, confianza baja);
  - Colla Smile (VARIANT frente a Colla Gum).
- **Lectura:** hay dos saturaciones distintas. La del **mismo artículo** es identidad: la corrigen estas etiquetas y el scorer. La de la **misma marca o el mismo concepto** es competencia de mercado: la miden `marca-v1` y `concepto-v1.1`. La verificación en Dropi debe informar las dos por separado.

## H-615 · 2026-09-30 · [Proveedores] `sg-v2` no une a las gemelas sin foto común: Botania / VitalEcoms (171 listados espejo, 108 stocks y 173 SKU iguales), Todonovedad / Todo Novedad Centro y DISTRIDROP LATAM / «omar»
- **Ya las une `sg-v2`:** MejorOnline / Luis, Stockeado, ALUCASA, UNMERCO y CREACIONES JQ.
- **No las une:**
  - Botania 844431 / VitalEcoms 651177;
  - Todonovedad 197931 / Todo Novedad Centro 250051;
  - la familia DISTRIDROP (4 identidades);
  - la red «Cebo Cucarachas» (11 cuentas en 6 identidades).
- **Botania y VitalEcoms no comparten ninguna foto.** Botania sube imágenes generadas (`hf_…png`, coincidencia
  visual 0.87) y la co-subida no las ve. Sí tienen los mismos SKU con las mismas erratas (`NUTRICOSTCOLUSTRUM`) y 108
  stocks no redondos iguales.
- **Casos sin datos:**
  - 214636 (Agrogar) no está en `suppliers`;
  - de FAJAS GERENA las sondas solo muestran 15927;
  - DISTRIDROP 56278 y DistriDrop AP 756981 casi no comparten catálogo con DISTRIDROP LATAM: 1 y 0 listados espejo.
- Evidencia: [§1](../evidencia/2026-09-30-identidad-3.md), [`familias.md`](../evidencia/identidad-3/familias.md).

## H-616 · 2026-09-30 · [Proveedores] El catálogo espejo con apoyo acierta 25 de 25 decididas; sin apoyo, 5 de 7 (2 DIFF de 10)
- **Muestra de 40 parejas** revisadas a mano con dossiers que incluyen evidencia que la regla no usa (SKU, archivos,
  `product_id`, horas de subida, stocks):
  - los 30 enlaces `catalog_mirror` nuevos: 25 SAME, 5 UNSURE y 0 DIFF. Precisión sobre las decididas 1.00, con un
    intervalo de Wilson de [0.87, 1]; estricta 0.83;
  - 10 al azar de las 30 parejas de espejo alto (≥ 3 y ≥ 30 %) sin apoyo: 5 SAME, 3 UNSURE y 2 DIFF. Las DIFF son dos
    revendedores de perfumes de marca y dos de la marca Ritual Botánico.
- **Estimación para la regla sin apoyo** (≥ 3 y ≥ 30 %): 55 parejas nuevas, con ≈ 6 DIFF y una precisión sobre las
  decididas ≈ 0.86.
- **La persona común como apoyo:**
  - dos cuentas al azar comparten persona de contacto con probabilidad 0.37 %;
  - en las parejas de espejo débil (1–2 listados), 1.1 %;
  - en las 36 de espejo alto sin otro apoyo, 6 (17 %); por azar se esperarían 0.13.
- Evidencia: [§3, §4](../evidencia/2026-09-30-identidad-3.md), [`validacion-parejas.csv`](../evidencia/identidad-3/validacion-parejas.csv) (escrita a mano).

## H-617 · 2026-09-30 · [Proveedores] `sg-v3` une 25 identidades de `sg-v2` (7,964 → 7,939 con 8,175 cuentas): 30 enlaces nuevos y grupos de ≤ 5 cuentas
- **Enlaces `catalog_mirror`:** 107. De ellos, 77 repiten uniones que `sg-v2` ya hacía por otra vía y 30 son nuevos.
- **Apoyos de los 107** (un enlace puede tener varios): stock 23, co-subida 74, nombre 48 y persona 13.
- **Qué cambia frente a `sg-v2`:**
  - 59 cuentas cambian de grupo;
  - 36 parejas de cuentas pasan a ser el mismo proveedor y 0 dejan de serlo;
  - 25 grupos crecen o aparecen.
- **Los mayores tienen 5 cuentas:** la red IMPORTACIONES (300238…) y la familia del teléfono ···0259 (Sex Love
  Potion, Natural One World…).
- **Coste:** el catálogo espejo tarda 6.5 s.
- Evidencia: [§5](../evidencia/2026-09-30-identidad-3.md), [informe](../evidencia/identidad-3/build-sg-v3-dryrun.md) §5c y §6b.

## H-618 · 2026-09-30 · [Proveedores] Con `sg-v3`, 135 de los 489 entregables de `cv2.8` con k = 2 pasan a k = 1 (123 por uniones SAME, 12 por UNSURE, 0 por DIFF)
- **Recuento con los listados de hoy, sin repuntuar:**
  - 398 clústeres pasan de 2 a 1 (165 candidatos, 135 entregables) y 91 de 3 a 2;
  - 562 bajan de k en total.
- **No hay entregables con k = 3.**
- **Dónde están hoy.** Los 135 están en la cola del orden: `rank_v2` de 32,586 a 37,924 (de 38,047).
- **Por unión:** 87 de Botania / VitalEcoms, 11 de DISTRIDROP LATAM / «omar», 8 de MUBARAK, 8 de 768955 «Natural
  Health» (UNSURE), 6 de «amarantta»…
- **Variante sin exigir apoyo:** bajarían 52 entregables más (187) y 1,107 clústeres. 14 de esos entregables vienen de
  CONTAINER / IMPERIO7, que es UNSURE.
- Evidencia: [§7](../evidencia/2026-09-30-identidad-3.md), [`impacto-por-union.md`](../evidencia/identidad-3/impacto-por-union.md).

## H-619 · 2026-09-30 · [Proveedores] `supplier_groups` no admite dos versiones a la vez (clave primaria `supplier_id`), y los SKU privados iguales son una señal que ninguna regla usa
- **Una sola versión.** `supplier_groups_pkey PRIMARY KEY (supplier_id)`. Escribir `sg-v3` reemplaza las 7,947 filas
  `sg-v2` con las que se contó el `cv2.8` publicado (D-431). `sg-v3` no se escribió en `mse_dev`.
- **SKU privados iguales.** Aparecen en 4 de las 5 SAME sin apoyo de la muestra: TUIMPORTADOR / TuSombrilla.co,
  HobbiesDMO / 92196, KOMPRAS PLUS / IMPORT PLUS y 322336 / 434757.
- **Pero no todo SKU igual identifica al vendedor:**
  - los EAN son del producto (perfumerías 527312 / 645088: 128 iguales);
  - los códigos `bqy…` de CEREZA, Quimera e IMPORTADORA MATTY pueden venir del catálogo de un mayorista.
- Evidencia: [§4, §6](../evidencia/2026-09-30-identidad-3.md).

## H-596 · 2026-09-30 · [Héroes escondidos] Segunda tanda de la cola D-555 (11 productos con demanda): ningún rescatado; el concepto acertaba
- Cola: `sonda-dropi-30/heroes-escondidos-2.sql` y `.txt`; búsquedas en `lote4-heroes-escondidos-2.json`.
- **Saturados de verdad**, con el mismo uso en muchas identidades: escurridor de silicona, guantes para artritis (8), afilador de brocas (15+), pistola remachadora (15+), labial mágico con flor (8+), aceite de jengibre, enhebrador.
- **Medicube:** la marca la venden muchos (full kbellos y otros), aunque el roll-on solo full kbellos.
- **Casi únicos:** antióxido WINOXID (1 parecido) y el accesorio Pandora (1 por nombre).
- Rendimiento de la cola: 2 de 8 en la primera tanda (H-577) y 0 de 11 en esta. Es rara y cara: hay que priorizarla por uso distintivo (una palabra de uso en el título que el concepto no cuenta), no solo por demanda.
<!-- agente-catalogo-2: H-610 … H-614 (tipo-v2: líneas de variedad e insumos). Evidencia: docs/evidencia/2026-09-30-catalogo-2.md -->

## H-610 · 2026-09-30 · [Tipo] La cabeza de «todos» de `cv2.8` estaba llena de líneas de catálogo de un solo proveedor, porque `tipo-v1` exige ≥ 6 identidades o ≥ 30 modelos para llamar «catálogo» a un grupo
- A las 13:55, en `scope=todos&exclude_catalog=1&deliverable=1`:
  - Tecnología: 7 de los 12 primeros eran fundas o carcasas por modelo o diseño;
  - Hogar: 6 de 12 eran llaveros de tractor, individuales, un cuadro navideño y papel estilo vitral;
  - Herramientas: 4 de 12 eran repuestos o insumos, y 10 más del 13 al 30.
- Causas:
  - la línea de 17 vinilos «papel estilo vitral» es un grupo de 17 modelos con 1 identidad: «héroe» por D-507;
  - las fundas se parten en grupos pequeños porque el modelo del celular domina el coseno bge (carcasa Xiaomi: grupo de
    2 modelos).
- Al revés, `tipo-v1` ocultaba **DermaMag** (2023726) como catálogo, dentro del grupo de suplementos de magnesio (53
  modelos, 46 identidades). Es uno de los casos fijos de D-555.
- Evidencia: [§1, §5](../evidencia/2026-09-30-catalogo-2.md), `catalogo-2/cabeza-antes-tipo-v1.txt`.

## H-611 · 2026-09-30 · [Tipo] `tipo-v2` saca de la vista de héroes lo que es variedad o insumo con una precisión de 0.82 a ciegas (0.95 dentro de muestra) y el doble de recobrado que `tipo-v1`, sin perder ningún héroe que `tipo-v1` conservara
- Métrica: «fuera de héroes» = variedad ∪ insumo. Etiquetas a mano, escritas antes de ver cada predicción.
- **Control a ciegas** (60 de las cabezas de Bisutería, Deportes, Ropa Deportiva, Bebé, Mascotas y Otro):
  - precisión 18/22 frente a 11/14 de `tipo-v1`;
  - recobrado 18/36 frente a 11/36.
- **Muestra principal** (72 del plan de sondas y 100 al azar de 10 categorías):
  - pasada 1: precisión 43/47 y recobrado 43/73, frente a 15/19 y 15/73 de `tipo-v1`;
  - final: precisión 55/58 y recobrado 55/73;
  - insumo: 18/18 de precisión y 18/21 de recobrado;
  - plan de sondas: 22/22 de precisión y 22/25 de recobrado (`tipo-v1`: 0/25).
- **Auditoría** de 60 cambios al azar en todo el build: 56 correctos.
- **Héroes conservados:** 96/99 y 21/24. Los que se pierden ya los perdía `tipo-v1` (gata botella, moringa, robot
  musical, comedero…).
- **Los seis casos fijos del dueño salen héroe;** DermaMag vuelve por la regla de forma.
- Las cifras finales están **dentro de muestra**: las reglas se ajustaron viendo los fallos. La del control a ciegas es
  la de referencia.
- Evidencia: [§3](../evidencia/2026-09-30-catalogo-2.md), `catalogo-2/evaluacion*.txt` y `auditoria-cambios.csv`.

## H-612 · 2026-09-30 · [Tipo] En `cv2.8`, `tipo-v2` saca de la vista por defecto 3,714 entregables que `tipo-v1` mostraba como héroe (3,094 a catálogo y 620 a insumo) y devuelve 137
- `score_type_competition --build cv2.8 --type-version tipo-v2`, a las 14:50 y 14:54, escribe 83,745 filas en 103 s.
- **Entregables:** 3,792 no medidos por `tipo-v1` (nivel «alta») pasan a catálogo y 52 a insumo; 422 pasan de
  catálogo a insumo.
- **Resultado:** catálogo 24,449 (antes 18,122), insumo 1,094, héroe 24,987 (antes 28,564).
- **Insumo por clase:**
  - repuestos de moto y carro por modelo 775;
  - repuestos de máquina 170;
  - agro y veterinarios 101;
  - granel 37;
  - eléctricos 11.
- **Filas de la vista por defecto:**
  - Tecnología 7,304 → 6,967;
  - Hogar 6,993 → 6,456;
  - Herramientas 2,979 → 2,746;
  - Belleza 8,781 → 8,078.
- **Cabeza:** ninguna funda en los 17 primeros de Tecnología, y ningún repuesto ni agroquímico de los 30 primeros de
  Herramientas de antes. Belleza no cambia en los 8 primeros.
- **API en caliente:** 2.0–2.3 s por categoría, igual que antes.
- Evidencia: [§4, §5, §6](../evidencia/2026-09-30-catalogo-2.md).

## H-613 · 2026-09-30 · [Tipo] Lo que separa «variante de catálogo» de «otro producto» es qué palabra cambia en el título, no cuánto se parecen los títulos o las fotos
- Una línea de catálogo cambia un modelo de dispositivo, un diseño tras un marcador, un personaje, una letra o un
  código: «estuche 360 para # », «decorativo # diseño #», «letra led # cálida decorativa».
- Una línea de productos distintos cambia la función («gotas energía / flexa / focus», «corrector de postura / de
  juanete / de papada»). Una variante del mismo producto cambia el color o la medida.
- Con ≥ 5 títulos de una identidad con la misma plantilla y ≥ 3 variantes que no son color ni medida salen 447 líneas
  (11,340 listados) en `cv2.8`. Con una plantilla de una sola palabra de producto («proyector #»), la línea tomaría
  héroes como el proyector astronauta; por eso se exigen dos.
- El coseno de título no sirve para esto (H-607). La foto tampoco: una línea de suplementos de una marca comparte
  frasco.
- Evidencia: [§1](../evidencia/2026-09-30-catalogo-2.md), `tests/test_type_variety.py`.

## H-614 · 2026-09-30 · [Código] Por un cursor crudo de Django el `jsonb` llega como texto, y `--version` choca con la opción de Django
- En `variety.measure`, `type_breakdown` leído con `connection.cursor()` es una cadena. La primera ejecución de las
  14:37 era correcta. En la segunda, `measure` no veía el `tipo-v1` guardado en `type_breakdown.v1` e informaba 0
  transiciones. Las columnas finales coincidían, pero el informe y los títulos de grupo de la regla de forma no.
- Corregido en `03a4833` (`json.loads`), con test. A las 14:40 la re-ejecución da las mismas transiciones.
- `score_type_competition --version` no se puede añadir: `BaseCommand` ya define `--version` y argparse lo rechaza.
  Se usa `--type-version`.
- Evidencia: [§2, §4](../evidencia/2026-09-30-catalogo-2.md).

<!-- agente-investigacion-anuncios: H-645 … H-649 (research 08). Evidencia: docs/research/08-senales-externas-anuncios.md -->

## H-645 · 2026-09-30 · [Investigación 08] La API `ads_archive` no devuelve anuncios comerciales de Colombia; la web pública sí muestra todos los activos, sin sesión, pero sin gasto, alcance ni interacciones
- **Qué dice la referencia oficial del endpoint** (leída): «Ads that did not reach any location in the EU will only
  return if they are about social issues, elections or politics».
  - El Transparency Center limita la API a anuncios políticos y a los «that deliver to the EU and associated
    territories».
  - Gasto e impresiones solo existen para anuncios políticos; alcance y segmentación, solo para la UE y el Reino Unido.
  - Research 07 tenía esto como [B]; queda verificado.
- **Acceso a la API:** confirmar identidad con un documento (1–2 días), cuenta de desarrollador, app y token (el
  persistente dura 60 días) (Radlibrary, de facebookresearch). No compensa: para CO solo daría anuncios políticos.
- **Web pública:** «anuncios de cualquier tipo que estén activos actualmente» (ayuda de Facebook). Sin sesión, filtros
  de país, estado, plataforma, medio e idioma, y búsqueda por palabra clave o frase exacta.
  - Cada tarjeta muestra la página anunciante, la fecha de inicio, las versiones y las plataformas.
  - La cabecera «~N resultados» cuenta **creativos, no anunciantes** (guía secundaria).
  - «Cuántos anuncian» sale de contar páginas distintas entre las tarjetas relevantes. El «sentimiento» no está.
- Evidencia: [research 08 §1.1–§1.3](../research/08-senales-externas-anuncios.md).

## H-646 · 2026-09-30 · [Investigación 08] Los términos de Meta prohíben la recolección automatizada aun sin sesión; las APIs de terceros que raspan la Biblioteca son scraping por encargo
- **Condiciones de Meta, cláusula 3.2.3** (vigencia mostrada: 1-01-2025): «No puedes acceder a datos desde nuestros
  Productos ni recopilarlos usando medios automatizados (sin nuestro permiso previo)… independientemente de si dicho
  acceso o recopilación automatizada se realiza mientras tienes la sesión iniciada».
- **Automated Data Collection Terms** (7-10-2024): hace falta «express written permission». El `robots.txt` de
  facebook.com repite la prohibición en su cabecera.
- **Contexto:** en *Meta v. Bright Data* (N. D. Cal., 23-01-2024) el juez resolvió que los términos de entonces no
  prohibían el scraping sin sesión. La redacción actual lo cierra. Es derecho de EE. UU.; el colombiano no se revisó.
- **Precios de raspar por encargo:** SearchAPI, 40 USD/mes por 10,000 búsquedas; Apify, 5.80 USD por 1,000 anuncios
  (≈ 26 USD por ronda de 150 conceptos, cálculo propio). Son baratos y dan fecha, página y versiones, pero contradicen
  3.2.3.
- **Vía limpia y gratuita:** una persona que consulta en su navegador.
- Evidencia: [research 08 §1.4–§1.5](../research/08-senales-externas-anuncios.md).

## H-647 · 2026-09-30 · [Investigación 08] Mercado Libre cerró la búsqueda por palabra clave de su API; sus términos exigen autorización para derivar ventas o precio promedio y prohíben el scraping
- **Documentación:** «Ítems y Búsquedas» (actualizada el 10/09/2026) documenta `/sites/$SITE_ID/search` solo por
  vendedor, con token, y **sin `q=`**.
  - Desde el 1-04-2025, `/sites/MLB/search?q=celular` responde 403 «forbidden» con un token que funciona en `/users/me`
    (issue de `mercadolibre/golang-restclient`).
  - `sold_quantity` público va en rangos: 1–5 real; `RANGO_6_25` → 5 … `RANGO_501_5000` → 500 (Global Selling,
    15/01/2026).
- **Con token siguen disponibles:** `/trends/MCO` (50 búsquedas por semana; Colombia incluida), `/highlights/MCO/…`
  (top-20 por categoría), `/products/search?q=` (solo catálogo oficial) y `/reviews/item/…`.
- **Términos de desarrollador:**
  - Uso «únicamente para facilitar, mejorar el uso y la funcionalidad del Sitio».
  - **5.4.3–5.4.4:** hace falta autorización expresa para derivar «ventas» o «el precio de venta promedio o el volumen
    de artículos vendidos».
  - **7.6:** prohíbe robots y scraping. La guía de buenas prácticas dice: «No hacer web crawling».
- **`robots.txt` de `www.mercadolibre.com.co`:** excluye `Claude-User`, `ClaudeBot`, `GPTBot` y otros agentes de IA.
- **Consecuencia:** la consulta enfocada por candidato solo es limpia si la hace una persona en la web.
- Evidencia: [research 08 §3](../research/08-senales-externas-anuncios.md).

## H-648 · 2026-09-30 · [Investigación 08] Las herramientas espía cuestan 13–149 USD/mes, no publican método y solo dos tienen evidencia de cobertura de Colombia; son la única vía a likes y comentarios de los anuncios
- **Precios leídos:**
  - Dropkiller: desde 13.25 USD/mes. Hecha para Dropi: «Catálogo LATAM (Dropi, DropLatam +6)», «Anuncios Facebook +
    TikTok»; sin API mencionada.
  - Minea: 49/99/199 por mes (la página no muestra la moneda); tiene filtro de país con Colombia, según Andrey
    Business.
  - AdSpy: 149 USD/mes; «225 countries»; busca en los comentarios; API como complemento de pago (fuente secundaria).
  - Dropispy: 29.90 USD/mes (fuente secundaria); cobertura de Colombia no verificada.
  - PiPiADS: 49–99 o 78 USD/mes, según la fuente; centrada en TikTok.
- **Cobertura y método:** ninguna explica cómo recoge los anuncios. AdSpy dice «network of contributors», es decir, ve
  lo que ven sus colaboradores.
- **Umbrales (práctica, E3):** «anuncio activo 30+ días = producto rentable», «Likes > 1000», «Comentarios > 100»
  (Andrey Business).
- Evidencia: [research 08 §1.5](../research/08-senales-externas-anuncios.md).

## H-649 · 2026-09-30 · [Investigación 08] La señal de pauta es una cota inferior con reglas de práctica; el sentimiento sin bots sale de los textos de los anuncios y de las opiniones de Mercado Libre leídas a mano
- **La biblioteca pierde anuncios:** «many cases where ads in the user interface were not found in the ad repository»
  (Mozilla/CheckFirst, 2024). La de Meta es madura pero con «big gaps».
- **Edad como rentabilidad:** 30, 60 o 90 días es práctica, E3. La cifra «11.3 % sobreviven 60 días» no está en su
  fuente → no verificada.
- **Términos de búsqueda:** el mismo concepto con otras palabras da otro número (en Dropi, H-561 y H-564). Hay que fijar
  y guardar los términos.
- **Sentimiento y necesidad:**
  - La API de YouTube prohíbe «create new or derived data or metrics» (políticas del 14-09-2026).
  - Meta Content Library no incluye anuncios y es solo para entidades sin ánimo de lucro.
  - El Planificador de palabras clave da volúmenes absolutos, pero pide una cuenta de Google Ads con facturación.
  - Las tendencias públicas de Mercado Libre para Colombia listan sobre todo electrónica.
  - Lo viable y gratuito: los ángulos de los anuncios y las opiniones y preguntas de Mercado Libre leídas por una
    persona.
- Evidencia: [research 08 §1.6, §2.5, §4](../research/08-senales-externas-anuncios.md).
<!-- agente-senales: H-630 … H-634 (señales de vendibilidad desde Dropi, vend-v1). Evidencia: docs/evidencia/2026-09-30-senales-vendibilidad.md -->

## H-630 · 2026-09-30 · [Demanda] La rotación de stock entre pasadas se puede medir en el 77 % de los entregables, pero en 5 días solo el 3.1 % muestra alguna baja; donde la hay, casi siempre es una venta
- **Dónde está el dato:**
  - La BD solo guarda la última foto (`raw_data`); `product_stock_log` tiene 0 filas.
  - La historia está en los 719 JSONL archivados: 611,592 observaciones de 233,045 productos.
  - Stock = Σ `warehouse_product[].stock`, o Σ `variations[].stock` en los VARIABLE. No hay `stock` ni `total_stock`
    de primer nivel.
- **Cobertura:**
  - ≥ 2 pasadas: 72.6 % de los productos. Entregables de `cv2.8`: 77.1 % con algún listado medible (pares ≥ 6 h, sin
    relleno).
  - Pares válidos: 96.6 % iguales, 2.9 % bajan, 0.5 % suben.
  - Productos con alguna baja: 3.9 % (6,634); con ≥ 10 u: 1.2 %. Entregables con baja: 3.07 % (1,169).
- **Calidad:**
  - Relleno (≥ 10,000 o 999/1000/9999): 5.9 % de los productos.
  - **No se ve ninguna caída a 0:** solo 1 producto tiene stock 0 en su última observación. El índice no lista lo
    agotado.
  - Cargas en bloque de un proveedor: 2.4 % de las bajas.
  - Stock idéntico en todas las variaciones: 0.3 % de las bajas; esos productos casi nunca bajan (0.2 %).
  - Ruido a 4 h: 1.2 %.
- **Validación:**
  - Con rotación de inventario privado ≥ 50 bajan el 31.3 % de los listados, frente a 3.6 % sin inventario privado
    (8.7×); con ≥ 10 u, 18.9 % frente a 1.0 %.
  - Por listado, la rotación no crece con k (3.0–4.3 %). Por clúster, sí: 4.1 % con k = 1 y 19.3 % con k ≥ 5.
  - Héroe 4.3 %, catálogo 3.2 %, insumo 2.9 %.
- **Riesgo:** mide ventas por cualquier canal. En la cabeza salen repuestos B2B con 100–300 u bajadas.
- Evidencia: [§1](../evidencia/2026-09-30-senales-vendibilidad.md), `senales-vendibilidad/07-rotacion.md`, `08-*`, `18-*`.

## H-631 · 2026-09-30 · [Demanda] El inventario privado cubre el 3.15 % de los entregables y ahora lo corrobora el stock: donde la rotación privada es alta, el stock del proveedor baja 8.7 veces más
- **Campos:** `user_id`, `user`, `stock`, `last_quantity_separed`, `variation_id`, `product_id`.
- **Catálogo activo `PRODUCT`:**
  - 5,688 productos (2.37 %), 22,560 entradas, 3,366 usuarios.
  - Stock igual a lo separado en 12,479 entradas (rotación 0); menor en 9,901; mayor en 178.
- **Entregables de `cv2.8`:** 1,199 con usuarios (3.15 %), 822 con rotación > 0, 421 con ≥ 50 u. En la mediana,
  1 usuario.
- **Relación con la rotación:** el stock **privado** baja entre pasadas en el 7.0 % de los pares (543 de 7,756). La
  semántica sigue inferida (H-414, H-421), pero dos mediciones independientes coinciden (H-630).
- Evidencia: [§2](../evidencia/2026-09-30-senales-vendibilidad.md), `senales-vendibilidad/03-*`.

## H-632 · 2026-09-30 · [Precio] El 73.6 % de los entregables cuesta 15,000–60,000 COP; la banda es un prior económico, no una señal de demanda: lo barato rota más
- **Entregables de `cv2.8`:** 28,018 en la banda, 2,976 bajo 15k, 5,773 entre 60 y 100k, 1,280 sobre 100k.
- **Por categoría:** Bienestar 85.6 % en la banda, Moda 66.3 % (mediana 46,000), Deportes 61.5 %; Belleza tiene 533
  bajo 15k.
- **Demanda por banda:**
  - Rotación privada ≥ 50 (clústeres k 1–4): < 15k 1.65 %, 15–60k 1.14 %, 60–100k 0.63 %, > 150k 0.32 %.
  - Bajas de stock: 10–15k 5.1 %, 30–60k 3.6 %, 100–150k 2.7 %.
- En la validación, el precio separa consumo de variedades/B2B **al revés** (AUC 0.43): 8 de las 11 cabezas de consumo
  de Belleza cuestan 7,800–14,040.
- Evidencia: [§3, §8](../evidencia/2026-09-30-senales-vendibilidad.md), `senales-vendibilidad/04-*`.

## H-633 · 2026-09-30 · [Presentación] No hay una señal de presentación confiable: `deep` no trae galería ni descripción, el índice no trae video ni `image_ia`, y «SUPPLIER PREMIUM» es el 97.5 %
- **Galería y descripción:**
  - Altas `deep`: 0.0 % con ≥ 2 fotos (33 de 214,413). Importación de junio: 55 %.
  - Descripción > 50 caracteres: 0 de 611,592 ítems `deep`; 2.7 % del catálogo (junio).
  - `image_ia` y `total_stock` solo vienen en la búsqueda IA (H-539).
- **Insignias:**
  - «Dropi Cup» en el título: 0.4 % del catálogo, 318 entregables; bajas de stock 7.5 % frente a 3.9 %.
  - `user_verified`: NULL en 7,908 de 8,181 cuentas.
- **`photo_content`:** la marca «no es foto de producto» (1.4 %) va **con** más ventas (8.6 % con bajas, 10.7 % con
  inventario privado): son fotos «PRIVADO» de productos reservados, no mala presentación.
- Evidencia: [§4](../evidencia/2026-09-30-senales-vendibilidad.md), `senales-vendibilidad/05-*`, `10-*`, `11-*`.

## H-634 · 2026-09-30 · [Categoría] La afinidad medida de la categoría separa consumo de variedades/B2B (AUC 0.79 en 72 cabezas), pero pone Herramientas arriba: balde, cautín y careta puntúan como un suplemento
- **Afinidad** = √(razón de inventario privado × razón de bajas de stock), encogida hacia la global:
  - arriba: Herramientas 1.59, Bienestar 1.51, Salud 1.49; Belleza 1.07; Tecnología 0.83;
  - abajo: Juguetería 0.56, Piñatería 0.46, Ferretería y Cacharro 0.20.
- **Público (`tipo-v2`):** insumo 0.41 (0.49 % con inventario privado frente a 3.54 % en héroe).
- **Concentración:** la tasa de Herramientas no depende de pocos proveedores (155 con inventario privado, top-1 6 %).
- **Validación de `vend-v1`:**
  - Consumo frente a variedades/B2B en las cabezas: AUC 0.67.
  - Falsos únicos saturados frente a todos los entregables: 0.71.
  - Únicos confirmados: 0.87–0.95, con sesgo de selección (lote «héroe con demanda»).
  - Las cabezas de Belleza (p50 32.0) quedan bajo las de Herramientas (55.0). Solo bajan los 4 repuestos que
    `tipo-v2` marca insumo.
- Evidencia: [§5, §8](../evidencia/2026-09-30-senales-vendibilidad.md), `senales-vendibilidad/13-*`, `15-*`, `16-*`.
<!-- agente-muestra-votos: H-635 … H-639 (muestra de 200 para el «Tinder de productos» y análisis de los votos). Evidencia: docs/evidencia/2026-09-30-muestra-votos.md -->

## H-635 · 2026-09-30 · [Votos] La muestra de 200 cumple las metas de los cinco estratos con ±1; el universo elegible de `cv2.8` son 128,379 clústeres
- **Universo:** clústeres de `cv2.8` con vigencia `vista` y un listado que cumple:
  - activo, `PRODUCT` y visto desde el 25 sep;
  - costo del proveedor ≥ 1,000 COP;
  - foto principal real según `foto-siglip-lr-v1`, sobre un embedding vigente.

  Son 131,572 clústeres; sin contenido adulto quedan 128,379.
- **Composición:**
  - 24 buenos del dueño y 20 de tienda de variedades;
  - 156 estratificados, voraz con semilla 20260930;
  - **costo:** 67 / 67 / 66 (terciles del universo: 25,000 / 39,600 / 59,000 COP);
  - **tipo:** héroe 79, catálogo 51, insumo 20, sin medir 50;
  - **saturación:** 40 por nivel;
  - **demanda:** con 69, sin 131;
  - **categoría:** 13 grupos, de 7 (mascotas) a 25 (hogar, moda).
- **Límites del universo:**
  - `tipo-v2` solo tiene 5 grupos de insumo en `cv2.8`, así que la regla «un clúster por grupo de tipo» se relajó a
    ≤ 5 para los insumos;
  - «planeador» al principio del título solo da 2 candidatos (cable 393, repuesto 98).
- De los 25 buenos del dueño entran 24. El tirador de mano con cable (2054923) tiene como única foto
  `PRIVADO 3.webp`, que el detector rechaza con razón.
- Evidencia: [§2, §3](../evidencia/2026-09-30-muestra-votos.md), `muestra-votos/composicion.md`.

## H-636 · 2026-09-30 · [Foto] El detector `foto-siglip-lr-v1` dejó pasar 2 de 216 fotos principales que no muestran el producto
- En la revisión a ojo de las hojas de contacto aparecieron dos fotos aceptadas que no muestran el producto:
  - el logo de la tienda Zococio como foto del «proyector de puntos láser» (1343241);
  - una caja negra cerrada en la mano como foto del «reloj deportivo Millonarios» (2187998).
- Las marcas de promoción («Dropi Cup», marcos «Black Days») sí dejan ver el producto y se quedaron.
- Ninguna foto falló al descargar. Sobre las 200 finales:
  - 0 repetidas por sha1;
  - pHash mínimo entre pares: 14;
  - coseno SigLIP máximo entre fotos principales: 0.913.
- Solo un candidato cayó por duplicado SigLIP (0.943).
- Evidencia: [§2, §3](../evidencia/2026-09-30-muestra-votos.md), `muestra-votos/seleccion-log.json`.

## H-637 · 2026-09-30 · [Votos] Con votos simulados, el análisis recupera la señal plantada y no inventa nada sin ella; los cuatro formatos de la página dan el mismo resultado
- **Datos:** 6 votantes simulados (dueño, cuatro dropshippers, una compradora; uno vota al azar) sobre los 200
  productos, escritos en los cuatro formatos de la página: CSV individual, CSV consolidado, códigos `LV1` y JSON de
  la colección.
  - Cada formato por separado y los cuatro juntos dan el mismo κ, consenso y perfil.
  - Juntos se leen 4,384 filas y quedan 1,096 votos: 3,288 repetidos que se funden.
- **Con señal:**
  - **Acuerdo:** κ de Fleiss sí/no 0.413 [0.331, 0.499].
  - **Votante al azar:** κ −0.099 frente a la mayoría de los demás; los otros, 0.52–0.81.
  - **Modelo:** AUC 5 × 10 de 0.798 con estratos, 0.701 con la imagen SigLIP y 0.803 con todo. La permutación con
    el máximo de los cinco conjuntos da p = 0.0099.
  - **Rasgos:** los 6 son significativos con Holm.
- **Sin señal:**
  - **Acuerdo:** κ sí/no 0.084.
  - **Modelo:** la mejor AUC es 0.564 (título), igual a la media nula de los máximos (0.563), con p = 0.495.
  - **Rasgos:** ninguno es significativo con Holm.
  - **Por qué hace falta la corrección:** hay seis pruebas de rasgos y cinco conjuntos de rasgos. Sin Holm ni la
    permutación sobre el máximo, la mejor AUC nula (≈ 0.56) parecería señal.
- La AUC de una sola partición varía 0.05–0.10 entre pliegues: con 200 productos hay que repetir la validación.
- La página no exporta la hora de cada voto, solo `actualizado` por votante. El ritmo de voto no se puede medir.
- Evidencia: [§6](../evidencia/2026-09-30-muestra-votos.md), `muestra-votos/prueba-simulada/{senal,nula}/`.
<!-- agente-hotfix-vigilante: H-650 … H-652 (2026-10-02). Evidencia: docs/evidencia/2026-10-02-vigilante.md -->

## H-650 · 2026-10-02 · El vigilante del vectorizador solo paraba por memoria y no reconocía `score_candidate_pairs`
- El 30 sep el vigilante (`-StartBelowGB 50.5 -StopAboveGB 58.5`) solo paraba el vectorizador si el commit pasaba de
  58.5 GB; un paso pesado vivo con memoria libre no lo paraba.
- Su patrón era una lista de nombres (`score_winners_v2|build_clusters_v2|…`) sin `score_candidate_pairs`: a las 17:50
  relanzó el vectorizador con `score_winners_v2` en marcha (0 pasos pesados vistos).
- El vectorizador inactivo retiene 4.9–6.7 GB de RAM y ≈ 3 GB de VRAM, justo lo que necesita el paso pesado.
- Evidencia: [§1](../evidencia/2026-10-02-vigilante.md).

## H-651 · 2026-10-02 · `embed_titles` salía con rc 0 sin escribir nada si Ollama no respondía
- Tras el reinicio del PC Ollama no estaba corriendo: el comando agotaba los reintentos, marcaba `bge_failed` en el
  resumen y terminaba con rc 0, así que ninguna cadena (`&&`, scripts de ciclo) se enteraba.
- Evidencia: [§2](../evidencia/2026-10-02-vigilante.md).

## H-652 · 2026-10-02 · Pester instalado es 3.4: las pruebas de scripts PowerShell van como script plano PASS/FAIL
- `Get-Module -ListAvailable Pester` da 3.4.0; la sintaxis `Should -Be` es de 4+. Además `R`, `Cls` y similares son
  alias de PowerShell: una función con ese nombre no se ejecuta (costó dos fallos de la primera corrida de pruebas).
- Evidencia: [§3](../evidencia/2026-10-02-vigilante.md).


## H-653 — La cabeza de `cv2.8` por vendibilidad `vend-v1` es de consumo personal, pero solo el 30 % sale único en Dropi (2026-10-02, orquestador-02oct)

Evidencia: [`2026-10-02-sonda-vendibilidad.md`](../evidencia/2026-10-02-sonda-vendibilidad.md); datos crudos y SQL en `docs/evidencia/sonda-dropi-02oct/`.

- **Muestra:** los 30 primeros por `sellability_score` dentro de la vista por defecto, con 1–4 proveedores y evidencia de demanda.
- **Composición:** 30 de 30 son de consumo con un uso claro: 24 de Bienestar o Salud, 4 de Herramientas y 2 de Navidad. Ninguno es de tienda de variedades.
- **Orden actual:** su `rank_v2` tiene mediana ≈ 7,100; casi todos quedan fuera de la cabeza.
- **Unicidad en Dropi:** 60 sondas, sin ningún 429. Clasificación a mano:
  - 9 únicos confirmados;
  - 11 con la marca única pero el concepto lleno;
  - 7 falsos únicos: el mismo artículo en otras identidades, p. ej. Lingo Leap en 5 identidades y los guantes para artritis en ≥ 6;
  - 1 de mercancía común;
  - 2 con dos identidades.
- **Señal de demanda:** el producto con baja de stock 0.98 (bálsamo PDRN) aparece agotado en Dropi.

## H-654 — Cabeza de `cv2.9` cruzada con Dropi: 30 recién llegados a los 12 primeros, sin retroceso frente a `cv2.8` (2026-10-02, orquestador-02oct)

Evidencia: `docs/evidencia/refresco-cv2.9/cabeza-api-cv2.8-vs-cv2.9.md` (`cabeza_api.py`) y `docs/evidencia/sonda-dropi-02oct/plan-cabeza-cv2.9.json` con `lote3-cabeza-cv29.json` y `lote4-cabeza-cv29.json` (60 sondas Clásica + IA, 0×429).

- **Estabilidad de la cabeza:** de los 12 primeros de `cv2.8`, siguen 8 en global, 8 en Belleza, 7 en Bienestar, 6 en Salud, 7 en Herramientas, 9 en Tecnología y 8 en Hogar.
- **Recién llegados en Dropi (clasificación a mano):**
  - la mayoría sale única o con 1–2 identidades;
  - con el mismo artículo en ≥ 3 identidades: pala redonda #4 Bellota (AGROGAR, Zupertools, Ferretería Jamun);
  - con 2 identidades: calzado zueco 0235-001, protectora de puntera, medidor TDS e iced coffee;
  - con marca única y concepto lleno: magnesio glicinato, berberina, orégano y jabón de feromonas.
- **Fallas de tipo que siguen (como en `cv2.8`):**
  - Herramientas mantiene ferretería y repuestos (disco de lija x2, placa base de máquina de corte, tiralíneas, pala);
  - «letra led h» es una línea de variedad (abecedario);
  - «xiaomi redmi note 15» cuesta 60,000 COP, cuando Dropi lo vende a 750,000: precio anómalo.

## H-655 — La cadena de refresco no llenaba `clusters_v2.category_primary`: filtros por categoría vacíos y tipo-v2 sin insumos (2026-10-02, orquestador-02oct)

- **Qué pasó:** en `cv2.9` los 144,843 clústeres quedaron con `category_primary` NULL, y `?categoria=` devolvía 0 filas (primera corrida de `cabeza_api.py`, 14:58). D-498 dejó `compute_category_rollup` fuera del pipeline y el runbook no lo tenía.
- **Pasos que leen la categoría:**
  - `tipo-v2`: `variety.measure`, para familias e insumos;
  - `vend-v1`: afinidad de la categoría.
- **Arreglo, todo idempotente:**
  - `compute_product_categories --only-missing`: 14,179 productos;
  - `compute_category_rollup --build cv2.9`: cobertura 98.2 %;
  - repetir `tipo-v2` y `score_sellability`.
- **Efecto de repetir tipo-v2:** entre los entregables, «hero → catalog» 3,241, «hero → insumo» 651 y «catalog → insumo» 442. Quedan 21,720 héroes, 17,680 de catálogo y 1,041 insumos, proporciones parecidas a `cv2.8`.
- **Guía de refresco:** se añadió el paso 3.9 a la skill `mse-refresco`.

<!-- agente-tendencias-2: H-640 … H-644 (Google Trends tr-v1, medición completa del 2 oct). Evidencia: docs/evidencia/tendencias/comparacion.md -->

## H-640 · 2026-10-02 · [Trends] Con el concepto de Dropi, 32 de 60 candidatos tienen alguna búsqueda en Google Colombia, pero solo 6 (10 %) dan una serie útil
- **Medido** (60 candidatos, 17 categorías, 12 meses, ancla «humidificador»): 32 con volumen (53 %), 28 sin datos (47 %),
  0 fallidos. De los 32, **26 son series escasas** (< 50 % de semanas con dato) y 6 son útiles (interés ≥ 1 frente al
  ancla): «lluvia oro» 12, «titan attack» 167, «refrigerante radiador» 13, «shampoo sal» 112, «baño seco» 11 y «aire
  comprimido» 41.
- Por categoría (concepto): Bienestar 0/4 y Bebé 0/3 con volumen; Ropa Deportiva y Deportes 3/3 pero todas escasas;
  Navidad 2/3 y Halloween 1/3, todas escasas.
- Los productos con serie útil son los de **nombre genérico o de marca conocida**; los de marca blanca de Dropi
  («king wax», «alpha gomas», «cabezote carga») casi nunca la tienen.
- Evidencia: [comparación](../evidencia/tendencias/comparacion.md), [informe-60](../evidencia/tendencias/informe-60.md).

## H-641 · 2026-10-02 · [Trends] Ritmo: con pausa de 10–16 s Google devuelve un 429 cada ≈ 20–25 peticiones; dos corridas se detuvieron por 429 seguido
- Corridas del 2 oct: 13:03 (cortada por mí a las 13:13: 429 con espera de 67 s y de 212 s seguidos), 13:46 (cortada a
  las 14:06 por lo mismo) y 14:37 (completa, 79 peticiones, 4 × 429 recuperados con 1 reintento, 19 min); manual 14:56
  (197 peticiones, 4 × 429, 45 min). Tras cada corte se esperó ≥ 30 min.
- Ningún bloqueo largo como el del 30 sep (47 min): la IP descansada 2 días aguantó ≈ 280 peticiones en 3 h. Costo: 0.
  Medir 60 candidatos pide ≈ 80–200 peticiones; las dos listas salieron en ≈ 65 min de corrida efectiva, más 2 h de
  esperas por los cortes.

## H-642 · 2026-10-02 · [Trends] La consulta natural escrita a mano ayuda, pero poco; las dos consultas se complementan
- Manual: 33 de 60 con volumen (55 %) y 9 útiles (15 %), frente a 32 y 6 del concepto.
- Pares: **solo 3 son útiles en ambas**; 3 solo con el concepto y 3 solo con la manual. Con volumen en alguna de las
  dos: 47 de 60 (78 %); en ninguna: 13.
- La manual gana cuando el producto tiene un nombre que la gente escribe («glicinato de magnesio» 188, «crocs» 277,
  «melena de leon» 109, «medalla san benito» 58, «calostro bovino» 37, «vitaminas para niños» 22) y pierde cuando el
  concepto era más específico («lluvia oro», «titan attack», «baño seco»).
- El sustantivo suelto como segundo intento sigue descartado (ya medido el 30 sep). La manual no escala (una persona
  por candidato).
- Evidencia: [comparación](../evidencia/tendencias/comparacion.md).

## H-643 · 2026-10-02 · [Trends] El dato de las series escasas se concentra en las últimas 4 semanas: probable artefacto de la ventana reciente, no verificado
- 33 de las 50 series escasas (concepto + manual) tienen la mitad o más de sus semanas con dato en las últimas 4 de la
  ventana de 12 meses; con datos repartidos al azar serían ≈ 8 % (4 de 52). El «pico» de 12 meses cae en septiembre u
  octubre en la mayoría.
- Una serie escasa no dice si el interés sube o es ruido; por eso la tarjeta muestra «búsquedas escasas» y no la
  pendiente. No se verificó la causa (¿Google oculta por privacidad el volumen bajo de los meses viejos?).
- Pendiente: pedir la misma consulta a 90 días y a 12 meses y comparar.

## H-644 · 2026-10-02 · [Trends] La temporada no se puede validar con los conceptos de Navidad y Halloween: todas las series son escasas
- Navidad: «pie arbol» (interés 13, pico en noviembre, −94 % en 3 meses) y «pie de arbol navidad» (1) son las únicas
  con forma estacional; «angel gloria» y «maquina de burbujas» son escasas con pico en septiembre (artefacto de H-643).
  Halloween: «disfraz guerreras kpop» (interés 15) y «disfraz mujer araña» (1) con pico en octubre.
- Con series escasas no se calcula la temporada de 5 años (ahorro de peticiones): solo 3 de 60 candidatos tienen perfil
  de temporada, y dos de ellos («cabezote carga», «buso licra») son un único mes de datos (fuerza 12.00), no
  estacionalidad real. «Día de la Madre» no tiene categoría en la lista: sin datos.
- Para validar la temporada hace falta pedir 5 años de 6–10 conceptos de temporada conocida (≈ 3 peticiones cada uno).

<!-- agente-insumos-2: H-670 … H-674 (ferretería de oficio y precio anómalo, 5 oct). Evidencia: docs/evidencia/2026-10-05-insumos-2.md -->

## H-670 · 2026-10-05 · [Insumos 2] La cabeza de Herramientas de `cv2.9` era ferretería: 242 de 2,586 entregables (9.4 %) y 89 de 395 de Ferretería y Cacharro (22.5 %) son material de oficio
- **Medido** (dry-run y escritura en `cv2.9`, vista por defecto): por el primer sustantivo del título (pala, disco, cinta, cautín,
  careta, aerosol, sonda, flexómetro, guadaña, accesorios de máquina …) en las dos categorías de ferretería, 331 entregables de
  63,935 (0.5 %) pasan a `insumo`. Ninguna otra categoría se toca. Salen 10 de los 12 primeros de Herramientas.
- Sin puerta de categoría la misma lista tocaba 144 de Belleza, 105 de Hogar, 76 de Sex Shop y 70 de Cocina (los sustantivos
  «lima», «pala», «rodillo», «cinta» significan otra cosa allí).
- **Costo:** 0. **Estado:** medido y escrito en `cv2.9` (`tipo-v2.1`).

## H-671 · 2026-10-05 · [Insumos 2] Los héroes de la categoría se protegen con palabras de producto de consumo, y el título canónico manda sobre el voto de los miembros
- **Medido** (tres muestras de 20 mientras se ajustaba la regla): salían como oficio «cinta para goteras», «soldadura epóxica
  2 en 1», «lubricante de cadena de moto», «cinta butil», «cinta sellador flex» y «sonda destapa cañería»: productos de anuncio
  de reparación del hogar. Se protegen por palabra (goteras, epóxica, impermeabilizante, pegamento, moto, butil, destapa,
  cañería, cadena, flex, además de inalámbrico, recargable, láser, solar, led, portátil, hogar, bricolaje, reparador …).
- Los juegos de herramientas de mano (alicates, llaves, destornilladores, copas, raches) no son oficio: el dueño votó «sí» a
  taladro, atornillador y nivel láser (Tinder 30 sep); de los 4 títulos de la muestra de votos que caen, los 4 fueron «no».
- Revisión final: 1 dudosa de 20 (**≈ 5 %**).
- **Costo:** 0. **Estado:** medido.

## H-672 · 2026-10-05 · [Insumos 2] «Costo menor a 0.2 × la mediana de los parecidos» no sirve como aviso de precio anómalo: 152 disparos y 0 de 40 revisados eran un precio anómalo
- **Medido** (`cv2.9`, 63,604 entregables): los parecidos del título son con frecuencia otro producto (perfume contra set de
  regalo, radio contra TV, oso de 25 cm contra uno de 80). El caso del dueño, «xiaomi redmi note 15» a 60,000, tiene mediana de
  parecidos 179,900 (accesorios): razón 0.33, no lo atrapa.
- Lo que sí se defiende: un **piso de gama alta** por clase de dispositivo (celular 150,000, portátil 400,000, tableta 200,000,
  consola 400,000, TV 200,000, dron/GoPro 400,000) con título de dispositivo sin palabra de accesorio ni juguete: 3 entregables
  (Redmi Note 15 a 60,000, «iphone discodia 3» a 20,000, «gopro hero 4k» a 22,499), los 3 defendibles. De 35 celulares del
  catálogo activo, los reales cuestan 370,000 o más.
- **Costo:** 0. **Estado:** medido; el aviso va en la tarjeta como `price_anomaly`.

## H-673 · 2026-10-05 · [Insumos 2] El aviso de precio anómalo no cambia el orden, los filtros ni los conteos
- **Medido** (`tests/test_api_v2.py`): 13 consultas (órdenes `score_m`, `p_m`, `cost`, `demand`, filtros de precio, margen y
  `deliverable`, scope `todos`) dan los mismos ids, conteos y resúmenes con el aviso activo y con `assess` forzado a `None`; no
  hay parámetro de filtro por aviso.
- **Costo:** 0. **Estado:** probado.

## H-674 · 2026-10-05 · [Insumos 2] El refresco debe correr `tipo-v2.1`, no `tipo-v2`, o la clase `oficio` se pierde en los builds nuevos
- **Medido** (lectura del comando): `score_type_competition --type-version tipo-v2` aplica `TYPE_V2` (`oficio: False`) sobre el
  `tipo-v1` guardado. Un `cv2.10` puntuado con `tipo-v2` devuelve la ferretería a la cabeza. Hay que sustituirlo en el
  procedimiento del refresco (`mse-refresco`) y volver a correr `score_sellability`, que lee `type_kind`.
- **Costo:** 0. **Estado:** propuesta de procedimiento (D-653).
<!-- agente-exito: H-665 … H-669 (orden «éxito» exito-v0 con los votos del Tinder). Evidencia: docs/evidencia/2026-10-05-exito.md -->

## H-665 · 2026-10-05 · [Votos] El «sí» del dueño se predice con la categoría, la vendibilidad y el tipo: AUC 0.764 (p5 0.740), permutación p = 0.005
- Etiqueta: voto del dueño, 199 productos (48 sí). 5 pliegues × 20 repeticiones; rasgos de `cv2.9` que todo el build
  tiene.
- **Reglas** (tasa por categoría suavizada × tercil de vendibilidad × `type_kind`): AUC 0.764 ± 0.013, p5 0.740,
  Brier 0.150 (base 0.183). Logístico «todo» (38 rasgos): 0.762, p5 0.723, Brier 0.172. Solo la categoría: 0.740.
  Solo vend-v1: 0.657, p5 **0.623** (no llega al umbral sola).
- Permutación (200 barajados, máximo de los 5 conjuntos): T 0.777 frente a una nula de media 0.534 y p95 0.608;
  p = 0.005.
- Sin los 24 «buenos del dueño» (no son al azar): reglas 0.726, p5 0.686; categoría sola, p5 0.636.
- Evidencia: [§2](../evidencia/2026-10-05-exito.md), `docs/evidencia/exito/informe.md`.

## H-666 · 2026-10-05 · [Votos] El comprador tiene el criterio contrario al del dueño: el modelo del dueño no predice sus votos (AUC 0.42–0.53)
- 185 productos con voto sí/no de los dos; acuerdo 68.1 %, casi todo por los «no» compartidos (κ ≈ −0.07).
- El comprador dice sí a Herramientas (31 %) y Tecnología (29 %) y a 0 % de Bienestar, Mascotas y Juguetería; el
  dueño, 79 % en Bienestar y 8 % en Herramientas.
- Con dos votantes no se puede saber cuál criterio se parece más al de un dropshipper; falta ese votante.
- Evidencia: [§3](../evidencia/2026-10-05-exito.md).
- **Adenda 16:02 (exito-v1):** el dropshipper (10 sí, 23 dudas) confirma al dueño: 8 de sus 10 sí son sí del dueño.
  Una etiqueta graduada (0.75·dueño + 0.25·dropshipper) empata con la del dueño (C graduada 0.721 las dos; AUC frente
  al dropshipper 0.777 con v0.1). Evidencia: [exito-v1 §2](../evidencia/2026-10-05-exito-v1.md).

## H-667 · 2026-10-05 · [Votos] Tasas de sí del dueño: consumo personal arriba, moda, deportes y bebé abajo; el costo alto y el catálogo restan
- Categoría (Wilson 95 %): Bienestar 11/14 (0.79), Salud 6/11, Belleza 10/20, Mascotas 3/7, otras 6/15; Hogar 4/24,
  Tecnología 2/18, Herramientas 1/13, Vehículos 1/13, Moda 2/27; Deportes 0/15, Bebé 0/8.
- `type_kind`: hero 0.38, sin medir 0.26, catálogo 0.10, insumo 0.05. Vendibilidad por tercil: 0.33 / 0.22 / 0.17.
  Costo: baja 0.33, media 0.26, alta (≥ 60,000) 0.12.
- El nivel de saturación no es monótono (muy_baja 0.37, media 0.10, alta 0.26): el dueño no ve los proveedores al
  votar; la saturación sigue siendo filtro, no rasgo de gusto.
- Evidencia: `docs/evidencia/exito/informe.md` §5.

## H-668 · 2026-10-05 · [Orden] Con el orden «éxito» puro, los 2,376 primeros de `cv2.9` son Bienestar; mezclado, la cabeza tiene 11 de 20 de consumo personal y ninguna prenda
- Las reglas dan pocos valores distintos: 2,376 filas empatan a 76.8 (Bienestar, vendibilidad alta y héroe),
  ≈ 50 páginas de una sola categoría. El #20 de esa lista es «obsequio titan coffe» (costo 1,000 COP): un
  regalo que pasa la compuerta de valor.
- Con la mezcla `exito_score / √k` (D-647), los 20 primeros: 8 suplementos y salud, 3 belleza, 1 hogar, 2 mascotas,
  2 tecnología y juguetería, 1 adulto, 3 «otras»; el orden por defecto: 5, 3, 2, 0, 2, 0, 0 y **8 de moda y
  deportes**. Ferretería y variedades: 0 en las dos (el defecto ya quita catálogo e insumos). Coinciden 0 de 20.
- El #8 («torox vigorizante», Sex Shop) entra con la tasa global: la muestra excluyó las categorías adultas.
- Evidencia: [§5](../evidencia/2026-10-05-exito.md), `docs/evidencia/exito/cabeza-cv2.9.md`.
- **Adenda 16:02 (exito-v1, merece ID propio; rango agotado):** de los 8 «concepto lleno» de la sonda H-675, ninguno
  es `high` ni `saturated` en `concept_level` (6 `low`, 2 `mid`): la consulta de concepto-v1 es demasiado literal
  («hair care» para el minoxidil). Un factor sobre `concept_level` no corrige H-675; el factor solo baja lo que
  concepto-v1 ya ve lleno. Con los votos, el a priori 0.7/0.5 cuesta 0.024 de AUC del dueño (el dueño no ve la
  competencia al votar); 0.9/0.8 empata (−0.008). Evidencia: [exito-v1 §2–3](../evidencia/2026-10-05-exito-v1.md).

## H-669 · 2026-10-05 · [Orden] `score_exito` puntúa `cv2.9` en 10–25 s y la API responde en ≈ 6.8 s con la mezcla (5.6 s el orden por defecto)
- 144,843 filas; una sola consulta y un `UPDATE` por lote de 5,000. Idempotente (test y dos corridas seguidas).
- La ventana `ROW_NUMBER() OVER (PARTITION BY exito_breakdown->>'cat')` añade ≈ 1 s a una lista que ya tardaba ≈ 5.5 s
  (medido una vez con curl, API del worktree en :8014).
- Evidencia: [§4](../evidencia/2026-10-05-exito.md).

## H-675 — Los 20 primeros del orden «éxito» en Dropi: 7 candidatos fuertes, 8 con el concepto lleno (2026-10-05, orquestador-05oct)

Evidencia: [`2026-10-05-sonda-exito.md`](../evidencia/2026-10-05-sonda-exito.md). 40 sondas con la cuenta de dropshipper, sin ningún 429.

- **Candidatos fuertes (7):** Glizen, medias magnéticas, rebanador de queso, Mobika, papaya, jazmín y spray para encías.
- **Concepto lleno (8):** la marca es única, pero el concepto tiene ≥ 5 tiendas.
- **Mismo artículo en otra identidad (3):** k = 2–3.
- **No encajan (2).**

**Propuesta:** que exito-v0 multiplique por un factor de `concept_level` (alto ×0.7, saturado ×0.5) y que el factor se mida con los votos.

**Otro dato:** «Caza productos», en la cuenta de dropshipper, es un mercado al revés (publicar lo que se busca para recibir ofertas de proveedores). No trae ventas.
## H-695 · 2026-10-05 · [INVIMA] Solo el 0.5 % de los entregables de Belleza, Salud y Bienestar declara INVIMA, casi siempre sin número
- `cv2.9`: 46 de 8,625 entregables declaran (Belleza 3/3,948; Salud 8/1,584; Bienestar 35/3,093); solo 4 dan un número y los 4 se verifican en datos.gov.co (1 vigente).
  En todos los clústeres: 196 de 29,813; 17 con número, 13 verificados, 9 vigentes.
- Los conjuntos abiertos son `ui32-p9f2` (RS y NSO, 1.38 M filas, por número), `uqkt-7tia` y `k3he-53cu` (con marca).
- Evidencia: [§1 y §3](../evidencia/2026-10-05-invima.md).

## H-696 · 2026-10-05 · [INVIMA] Un número verificado es el de la marca original, no prueba que el listado sea ese producto
- Perfumes de Dropi citan el NSOC de Armani, Paco Rabanne, Versace o Montblanc. «Verificado» es del registro, no del producto.
- Los cosméticos no traen marca en el dato abierto; los suplementos y fitoterapéuticos sí (8 clústeres «probable» por marca).
- Evidencia: [§4 y §6](../evidencia/2026-10-05-invima.md).

## H-697 · 2026-10-05 · [INVIMA] Con las reglas de `exito-v0` un factor INVIMA cambia 16 de los 50 primeros (mezcla) y 32 (orden puro)
- Hay muchos empates exactos; los 40 clústeres con señal del conjunto saltan (del puesto 594 al 2) aunque el factor sea ×1.15.
- Evidencia: [§5](../evidencia/2026-10-05-invima.md).

## H-698 · 2026-10-05 · [Infra] `ALTER TABLE winners_v2` falla con `lock timeout` mientras la API de otras sesiones corre consultas de 40–60 s sobre la tabla
- Una `0037` con siete `AddField` falló dos veces; un único `ALTER ... ADD COLUMN IF NOT EXISTS` (idempotente) pasó. `0037_ad_probes` ya estaba aplicada: conflicto de nombre al fusionar.
<!-- agente-meta-2: H-690 … H-694. Evidencia: docs/evidencia/2026-10-05-meta.md -->

## H-690 · 2026-10-05 · [Meta] Los parámetros de la URL de la Biblioteca (`active_status`, `ad_type`, `country`, `q`, `search_type=keyword_exact_phrase`, `media_type`) coinciden con guías de terceros; la apertura en vivo la hace una persona
- La URL que arma el botón es `https://www.facebook.com/ads/library/?active_status=active&ad_type=all&country=CO&q=<consulta>&search_type=keyword_exact_phrase&media_type=all` (tildes y espacios codificados; máximo 100 caracteres).
- Se comprobó con una búsqueda web (guías de Apify y de admapix: nombres y valores de cada parámetro) y con el test `test_library_url_is_exact_phrase_active_colombia`. **No** se abrió la Biblioteca con un agente: el research 08 §1.4 prohíbe que un agente de MSE navegue facebook.com (robots.txt y términos 3.2.3) y la tarea pedía «sin automatizar Meta». La comprobación visual queda como **un clic del dueño** en «Ver en Meta» de la primera tarjeta.
- Evidencia: [§2](../evidencia/2026-10-05-meta.md).

## H-691 · 2026-10-05 · [Migraciones] Choque de números: `feat/invima` también crea `0037` (`0037_winner_invima`)
- Ambas dependen de `0036_winner_exito`. Al fusionar las dos ramas en `desarrollo` Django verá dos hojas: hace falta `py manage.py makemigrations --merge` (migración `0038_merge_…`), sin tocar ninguna de las dos. Mi `0037_ad_probes` solo crea una tabla nueva, así que el orden de aplicación da igual.
- La tabla `ad_probes` ya está aplicada en `mse_dev` (la migración se corrió desde el worktree `feat/meta`).

## H-692 · 2026-10-05 · [Meta] La API de ganadores tarda 4–7 min en frío con el PC cargado; el formulario de la tarjeta no añade consultas pesadas
- `/api/v2/winners/?orden=exito&scope=todos&exclude_catalog=1&deliverable=1&page_size=6` tardó 269 s en la primera petición (RAM corta, scraper y otras sesiones en marcha); la página de 48 tarjetas tardó ≈ 4 min. El bloque `meta` añade **una** consulta indexada a `ad_probes` por respuesta (y solo si la tabla tiene filas); `QueryCountTests` sigue pasando.
- Consecuencia para la lista de trabajo: `meta_worklist` usa un tiempo de espera de 900 s por página.

## H-693 · 2026-10-05 · [Meta] Tiempo estimado por consulta manual: 2.5–4 min; una tanda de 20 ≈ 50–80 min, 100 candidatos ≈ 4–7 h
- Sale del research 08: objetivo ≤ 2.5 min por concepto con la herramienta asistida (D-626) y ≤ 4 min en el piloto de hoja, 5 min de tope (§2.2). Con el botón y el formulario se ahorran copiar la consulta, armar la URL y pasar a una hoja; falta el tiempo de revisar hasta 30 tarjetas y contar páginas distintas.
- **Es una estimación, no una medida.** Se mide con la primera tanda (D-671): cronometrar 5 consultas del dueño o del ayudante.

## H-694 · 2026-10-05 · [Meta] Anotar sondas no cambia el orden ni los filtros: test sobre 7 vistas y 139 tests pasan
- `test_card_has_the_url_and_the_probe_without_changing_order_or_filters` compara ids y conteos de `/api/v2/winners/` (defecto, `orden=exito`, `exito_puro`, vista todos, `ordering=suppliers`, `max_suppliers=2`, búsqueda) antes y después de guardar dos sondas.
- `test_api_v2` + `test_meta` + `test_trends` + `test_exito`: 139 passed (68 s, `OPENBLAS_NUM_THREADS=1`, sin GPU).
## H-680 · 2026-10-05 · [Competencia] DuckDuckGo HTML reta al cliente con User-Agent honesto desde la primera consulta: no sirve como buscador automático
- `robots.txt` de `html.duckduckgo.com`: `Allow: /`; términos y política de uso aceptable: sin prohibición expresa de
  consultas automáticas, sí de «interferir con el rendimiento».
- 5 intentos honestos: POST (13:12) reto; GET con `curl` (13:14) **200 y 10 resultados de Colombia**; `lite` (13:14)
  reto; `fetch_competitors` (13:28 y 13:31, 3 min entre ellas) reto las dos veces y alto por 2 bloqueos seguidos; una
  consulta de diagnóstico (13:34) reto. No se probó esquivar el reto (regla del dueño).
- Evidencia: [§1](../evidencia/2026-10-05-competencia.md).

## H-681 · 2026-10-05 · [Competencia] Sin clave no queda buscador web permitido: Brave pasó a crédito con tarjeta y los demás prohíben `/search`
- Brave Search API: desde feb. 2026, 5 USD de crédito al mes (≈ 1,000 consultas) con tarjeta; 50 productos × 2
  consultas al día ≈ 3,000/mes ≈ 10 USD/mes por encima del crédito.
- `robots.txt` de `search.brave.com`, Mojeek, Startpage, Yahoo y Bing prohíben `/search`; Google Custom Search JSON
  cerrada a clientes nuevos; Bing Search API retirada (11-08-2025).
- Evidencia: [§1](../evidencia/2026-10-05-competencia.md).

## H-682 · 2026-10-05 · [Competencia] El píxel de Meta de una tienda Shopify suele no llevar `fbq(`: está en la configuración de la app («facebook_pixel»)
- `innovalifestore.com` (Well Fresh) tiene el píxel 2866280913750252 solo como `"pixel_type":"facebook_pixel"` en
  `webPixelsConfigList`, y el de TikTok como `"pixelCode"`; buscar solo `fbq(` lo perdería.
- En las 258 tiendas visitadas hoy, 93 tienen píxel de Meta. Evidencia: [§4, §5](../evidencia/2026-10-05-competencia.md).

## H-683 · 2026-10-05 · [Competencia] Muchas tiendas de dropshipping halladas ya cerraron: 14 de 258, y 5 de 8 en Well Fresh
- Shopify responde 402 a una tienda cerrada o sin pagar; otros dominios ya no resuelven. Se guardan como `cerrada` /
  `sin_dns` en `market_scans.stores` y la API las cuenta aparte (`n_closed_stores`): competencia que no aguantó.
- Evidencia: [§5](../evidencia/2026-10-05-competencia.md), [`run-1-30.log`](../evidencia/competencia/run-1-30.log).

## H-684 · 2026-10-05 · [Competencia] De los 49 primeros del orden «éxito» de `cv2.9`, 6 (12 %) tienen una tienda que vende el mismo producto en COP; 5 en Shopify y 6 con píxel de Meta
- Con la búsqueda web del agente (índice en EE. UU.) y una consulta por producto; 43 sin competidores hallados.
- Es una **cota inferior**: la búsqueda falla con títulos que son nombres internos de Dropi y devuelve basura en
  algunos («gelivr gol» → fútbol). Evidencia: [§5](../evidencia/2026-10-05-competencia.md),
  [`medicion.md`](../evidencia/competencia/medicion.md).

## H-685 · 2026-10-05 · [Competencia] Coincidencia: 10 de 13 «mismo» son el producto exacto y 2 la misma marca en otra presentación; el título solo pierde las marcas y el pHash pierde fotos recortadas
- Revisión a ojo con fotos ([`revision-pares.jpg`](../evidencia/competencia/revision-pares.jpg)): 1 dudoso (pechera).
- Well Fresh tiene coseno bge-m3 0.67–0.69 frente a «Well Fresh - Tratamiento para el mal aliento»: el título corto de
  Dropi y el largo de la tienda no se parecen; la regla de marca (`brand_phrase` de marca-v1 en el título) lo rescata.
- Se escapan 3 mismos productos con otra foto o recorte (pHash 20–32 > 12): limpiador de hígado, Papaya Cleanse,
  Timilk. Evidencia: [§5.2](../evidencia/2026-10-05-competencia.md).

## H-686 · 2026-10-05 · [Competencia] La competencia vende a 4.75× el costo de Dropi (mediana, n = 6); con CPA 20,000 los productos de ≈ 15,000 necesitan ≈ 6× para un margen del 20 %
- Effaclar 2.3–2.6×, inositol 11×, Well Fresh 5.9–6.7×, collar 4.6×.
- A la mediana de la competencia, Well Fresh deja 8.9 % (CPA de equilibrio 24,271) y el collar −5 % (17,800): con los
  supuestos de research 06/07 la pauta decide si un producto barato es rentable.
- Evidencia: [§3, §5.1](../evidencia/2026-10-05-competencia.md).

## H-687 · 2026-10-05 · [Competencia] Los títulos de Dropi que son nombres internos no se encuentran en la web
- «priv menoybiotic vil», «vysion plus privado c», «biox-cell», «gelivr gol» devolvieron páginas genéricas o de otra
  cosa; la consulta por concepto (2.ª plantilla) no se midió hoy. Evidencia: [§7](../evidencia/2026-10-05-competencia.md).

## H-688 · 2026-10-05 · [Competencia] La búsqueda de competidores trae alertas del INVIMA de productos de la cabeza
- #28 «beauty bloom colágeno coco»: alerta del INVIMA por comercialización fraudulenta del colágeno Beauty Bloom
  (Infobae, 30-07-2026; EcoFarma). #49 «glucen control de glucosa»: resultados con la alerta del INVIMA sobre GlucoMax.
  #31 «priv menoybiotic vil» (probiótico vaginal): resultados con la alerta 115-2025 de probióticos vaginales.
- Para el agente-invima (H-695…). Evidencia: [`serp-websearch-b3/b4.json`](../evidencia/competencia/).

## H-689 · 2026-10-05 · [Competencia] Un producto cuyas consultas no respondieron se guardaba como «sin competidores»
- El #23 (Well Fresh) quedó `ok` con 0 tiendas porque su consulta no estaba en el archivo de resultados; con su
  consulta tiene 2 competidores vivos. Corregido: si ninguna consulta responde, el producto queda `fallido` (no medido)
  y la API no muestra bloque. Evidencia: [§5](../evidencia/2026-10-05-competencia.md).

## H-676 — `concept_level` no ve los conceptos llenos que la sonda encontró en Dropi; `/dev/shm` de 64 MB rompe las consultas paralelas (2026-10-05, orquestador-05oct)

- **Concepto:** de los 8 productos con el concepto lleno según la sonda de H-675, ninguno tiene `concept_level` alto o saturado (6 son `low` y 2 `mid`). La consulta de concepto-v1 es demasiado literal; por ejemplo, busca «hair care» para el minoxidil. El arreglo va en la medición del concepto (concepto-v2), no en el orden. Fuente: agente-exito, `docs/evidencia/2026-10-05-exito-v1.md`.
- **Base de datos:** el contenedor `market-saturation-engine-db-1` tiene `/dev/shm` de 64 MB, y las consultas paralelas de la lista fallan con «could not resize shared memory segment». Se aplicó `ALTER DATABASE mse_dev SET max_parallel_workers_per_gather = 0` (reversible con `RESET`). El arreglo de fondo es `shm_size` en el compose al recrear el contenedor; queda como acción del dueño o de una ventana sin procesos.

## H-700 — Los «18 JSONL sin cargar» del handoff del 5 oct eran registros de red, no productos (2026-10-15, orquestador-15oct)

- Los 18 archivos de `raw_data/*.jsonl` son `raw_products_*_deep.network.jsonl`, el monitor de red del scraper (`ls -la raw_data/*.jsonl`, 07:22). Los JSONL de productos ya estaban cargados y movidos a `raw_data/processed/`.
- El loader relanzado a las 07:22 lo confirma: «Sin archivos pendientes» (`raw_data/logs/loader-daemon-20261015.log`).
- Corrige el punto 2 y el «al reanudar» de `.claude/HANDOFF.md` del 5 oct: no hay carga pendiente.

<!-- agente-votos-2: H-715 … H-719 (ronda 2 del Tinder). Evidencia: docs/evidencia/2026-10-15-votos-ronda2.md -->

## H-715 · 2026-10-15 · [Votos] El `psycopg` 3 binario de este equipo está bloqueado por el control de aplicaciones; `votos_muestra.py` no corre, `psycopg2` sí
- `import psycopg` falla con «DLL load failed while importing _psycopg: Una directiva de Control de aplicaciones bloqueó este archivo», en el worktree y en el checkout principal (≈ 07:31, `py -c "import psycopg"`). `psycopg2` 2.9.11 conecta bien.
- Consecuencia: `scripts/analysis/votos_muestra.py` (`connect()`) no se puede ejecutar hoy; `votos_muestra_r2.py` usa `psycopg2` y solo importa sus funciones. Otros scripts que importen `psycopg` tendrán el mismo fallo: no medido cuáles.
- Evidencia: [§1](../evidencia/2026-10-15-votos-ronda2.md).

## H-716 · 2026-10-15 · [Votos] Con los votos de la ronda 1, imagen y título suben la AUC de P(sí del dueño) de 0.80 a 0.85; la frontera queda en P = 0.224
- 199 productos (48 sí del dueño; etiqueta graduada de `exito-v1`), validación cruzada 5 × 5: solo estratos AUC 0.800 (p5 0.782); estratos + imagen SigLIP + título bge-m3 AUC 0.849 (p5 0.839), exactitud balanceada 0.788.
- El umbral de máxima exactitud balanceada fuera de muestra es P(sí) = 0.224 (0.821). La zona de duda de la ronda 2 queda entre 0.217 y 0.231.
- Es una probabilidad entre los productos de la ronda 1 (estratificada a propósito), no una tasa del catálogo; con 48 positivos la AUC tiene mucha incertidumbre.
- Evidencia: [§2](../evidencia/2026-10-15-votos-ronda2.md).

## H-717 · 2026-10-15 · [Orden] Los 50 primeros elegibles del orden «éxito» mezclado de `cv2.9` (fuera de la ronda 1) llegan al puesto 72 y no traen moda
- 63,604 clústeres pasan los filtros del orden (compuerta, 1–4 proveedores, sin catálogo ni insumos); 58,866 son elegibles y no son de la ronda 1. Con una apuesta por grupo de tipo y sin concepto repetido, las 50 apuestas salen de los 72 primeros: belleza 9, bienestar 9, mascotas 7, salud 6, otros 6, hogar 3, vehículos 2, juguetería 2, herramientas 2, bebé 2, tecnología 1, deportes 1, moda 0.
- El orden «éxito» concentra la cabeza en consumo personal (H-668); el control por categoría del orden se respetó, pero el reparto de la muestra no es el de la ronda 1.
- Evidencia: [§2 y §3](../evidencia/2026-10-15-votos-ronda2.md).

## H-718 · 2026-10-15 · [Votos] Los vecinos de los 8 ganadores son del mismo concepto de otras tiendas: 424–751 de ≈ 1,100 candidatos por ganador no están en el universo elegible
- Por ganador, 991–1,161 candidatos (600 por imagen + 600 por título, pgvector exacto). Entre 424 y 751 no son elegibles hoy (vigencia, censo, foto, costo). Se descartó 1 vecino por ser el mismo producto (de ≈ 40 mirados): la regla por clúster, `title_core`, foto y título casi no dispara porque `cv2.9` ya junta esos casos.
- Los 5 vecinos de cada ganador son la misma familia (recogedores de heces, mascarillas de labios, sérums de niacinamida, cámaras de reversa, multivitamínicos): prueban si el criterio del votante se repite en la familia.
- Evidencia: [§2 y §3](../evidencia/2026-10-15-votos-ronda2.md).

## H-719 · 2026-10-15 · [Fotos] La revisión a ojo rechazó 2 fotos que el detector aceptó y encontró 1 producto adulto sin categoría que el filtro de la ronda 1 deja pasar
- En 4 hojas de contacto de 50: la foto de 2164790 es una captura de pantalla de un video y la de 2203082 son dos ojos de dibujo animado sobre un suplemento (ambos con `is_product_photo`). «Doble Estimulación Max» (2052703, categoría nula) era un vibrador y pasó el filtro de la ronda 1. Se añadió el filtro de títulos (`ADULT_EXTRA_RE`) y las 2 fotos a `REVISION_VISUAL_R2`.
- El detector dejó pasar 2 de ≈ 190 fotos vistas (≈ 1 %, como en la ronda 1, H-636).
- Evidencia: [§4](../evidencia/2026-10-15-votos-ronda2.md).
<!-- agente-concepto-v2: H-705 … H-714 (competencia de concepto por función). Evidencia: docs/evidencia/2026-10-15-concepto-v2.md -->
## H-705 · 2026-10-15 · [Entorno] El control de aplicaciones de Windows bloquea la DLL de psycopg 3: `fetch_vectors` (vectores pgvector en binario) ya no funciona
- 07:27: `import psycopg` falla con «DLL load failed while importing _psycopg: Una directiva de Control de aplicaciones bloqueó este archivo» (`psycopg_binary`); la implementación pura no encuentra `libpq`. Django sigue funcionando porque usa psycopg2.
- Afecta a todo lo que llama a `services/retrieval.fetch_vectors` (vectores de título y de imagen): `score_concept_competition` con `--tau-sem`, pares, clústeres. No se midió en cada comando.
- Arreglo en `feat/concepto-v2`, solo para `concept_search.load_vectors`: si psycopg 3 no carga, los vectores viajan como `halfvec_send` por psycopg2 (2 KB por fila; 240,317 vectores en ≈ 20 s). El resto queda como acción del dueño (permitir la DLL) o de un `fix/`.
- Evidencia: [§1](../evidencia/2026-10-15-concepto-v2.md).

## H-706 · 2026-10-15 · [Concepto] Los vecinos bge-m3 de título no separan «concepto lleno» de «candidato fuerte»
- En el conjunto de verdad (26 llenos, 15 fuertes), contar identidades con coseno ≥ 0.75 al centroide del clúster da ≥ 7 en 6 de 26 llenos y en 3 de 15 fuertes (rebanador de queso 16, afilador de motosierra 9, microinfusión capilar 8). Torox, minoxidil y limpiador de hígado: 0–3. El nombre de marca pesa más que la función en títulos cortos.
- Evidencia: [§2](../evidencia/2026-10-15-concepto-v2.md), `concepto-v2/lab-vecinos-bge.txt`.

## H-707 · 2026-10-15 · [Concepto] El juez qwen3:8b (sin pensar) cambia sus etiquetas con el orden y el tamaño de la lista
- La misma lista de candidatos al revés da otras etiquetas por candidato; en trozos de 8 acepta casi todo (25/26 llenos pero 3/15 fuertes); en sí/no acepta «reparador de cuero» para un bálsamo de piel; de a un par por llamada, 10/26 llenos. Con `think` tarda ≈ 90 s por clúster.
- Lo más estable medido: la lista entera en una llamada, dos órdenes (adelante y al revés) y el conteo = media de los dos, con «parecido» a medio peso.
- Evidencia: [§3](../evidencia/2026-10-15-concepto-v2.md), `concepto-v2/variantes.txt`.

## H-708 · 2026-10-15 · [Concepto] `concepto-v2` detecta 7 de los 8 conceptos llenos de H-675 (v1.1: 0) y conserva a los 7 candidatos fuertes
- `cv2.9`, conjunto de verdad: H-675 llenos en `high`/`saturated` 7/8 (v1.1 0/8); fuertes en `low`/`mid` 7/7 (Glizen incluido, v1.1 7/7).
- Ampliado con H-653/H-654 (26 llenos, 15 fuertes): 20/26 frente a 6/26; fuertes 13/15 frente a 15/15 (pierde «bálsamo Barubt PDRN» y «adhesivos para uñas mmm»).
- Validación aparte, etiquetada por Claude con las sondas IA de Dropi (21 llenos, 8 pocos): 11/21 frente a 7/21; 7/8 frente a 7/8.
- La regla y los prompts se eligieron mirando el conjunto de verdad (≈ 7 variantes): sus cifras son optimistas; la validación no se usó para elegir.
- Evidencia: [§4](../evidencia/2026-10-15-concepto-v2.md), `concepto-v2/eval-verdad.md`, `eval-validacion.md`.

## H-709 · 2026-10-15 · [Verdad] La mascarilla labial Glizen tiene dos etiquetas opuestas en las sondas
- H-653 (2 oct) la pone en «marca única, concepto lleno»; H-675 (5 oct) en «candidato fuerte» (concepto ≈ 4) y el #15 (máscara de labios, mismo concepto) en «concepto lleno». Ninguna medida de concepto puede acertar las dos; queda como `conflicto` fuera de las cuentas. v2 le da `mid` (6).
- Evidencia: `concepto-v2/verdad.json`.

## H-710 · 2026-10-15 · [Concepto] El error que queda en v2 son las búsquedas del LLM cuando el título es solo una marca
- MAMMOTH → «suplemento mascotas», Lingo Leap → «tazón bebé», «barberine» → «suplemento cabello», «yeast infection» sin candidatos en algunas corridas. Sin descripción (H-633) el modelo adivina.
- Además, el catálogo cambia con el loader en marcha: entre dos corridas del mismo conjunto 11 de 123 llamadas fueron nuevas (otros candidatos) y algunos niveles se movieron un escalón.
- Evidencia: [§4–§5](../evidencia/2026-10-15-concepto-v2.md).

## H-711 · 2026-10-15 · [Orden] En `?orden=exito` un «mid» del concepto cuesta decenas de puestos por los empates, aunque su factor sea 1.0
- Escribir v2 en los 349 clústeres medidos (regla «all») movió 27 de los 50 primeros y bajó al rebanador de queso del 5 al 73, a Mobika del 6 al 85 y a las medias magnéticas del 32 a más allá del 200: v2 les da `mid` (5–6) y v1.1 `low`.
- Causa: la probabilidad «éxito» (reglas) tiene miles de empates por categoría y la API los desempata por el nivel del concepto (`x_conc`: low antes que mid/sin determinar), así que la frontera low/mid —la más ruidosa de v2— decide la cabeza.
- Se deshizo (v1.1 otra vez en esos 349) y se escribió con la regla «raise» (D-686).
- Evidencia: [§5](../evidencia/2026-10-15-concepto-v2.md).

## H-712 · 2026-10-15 · [Orden] Con `concepto-v2` («raise») cambian 15 de los 50 primeros de `?orden=exito` y ningún candidato fuerte se mueve
- `cv2.9`: v2 escrito en 150 clústeres (105 high, 45 saturated) de 349 medidos; siguen 35 de los 50 primeros. Salen 14 que v2 da lleno (minoxidil, Clarité, set educativo, alma serum, clorofila, orégano…) y 1 por la deriva de v1.1 (rompecabezas de metal, low 3 → mid 4 al volver a medirlo con el catálogo de hoy).
- Fuertes de H-675: rebanador 5 → 5, Mobika 6 → 6, jazmín 17 → 17, medias magnéticas 32 → 32, spray de encías 48 → 38. Torox 10 → 45.
- Efecto lateral: la máscara de labios (lleno según la sonda; v2 `mid` 5, no se escribe) sube del 21 al 3 al bajar alma serum en Belleza.
- Todo `cv2.9`: high 17,250 → 17,350, saturated 58,680 → 58,714.
- Evidencia: [§6](../evidencia/2026-10-15-concepto-v2.md), `concepto-v2/cabeza.md`.

<!-- agente-hotfix-psycopg: H-720 … H-724 (psycopg 3 bloqueado). Evidencia: docs/evidencia/2026-10-15-hotfix-psycopg.md -->

## H-720 · 2026-10-15 · [Entorno] El `.pyd` de psycopg 3 no está firmado y Windows lo bloquea de forma intermitente: a las 07:27 no cargaba, a las 11:30 carga
- `py -m pip list`: `psycopg` y `psycopg-binary` 3.3.4 en el Python global 3.14.2 (`AppData\Local\Python\pythoncore-3.14-64`); el `.venv` de MSE no tiene psycopg 3 (solo `psycopg2-binary` 2.9.13). El archivo bloqueado es `site-packages\psycopg_binary\_psycopg.cp314-win_amd64.pyd` (`Get-AuthenticodeSignature`: `NotSigned`; `HKLM:\SYSTEM\CurrentControlSet\Control\CI\Policy` `VerifiedAndReputablePolicyState` = 1, Smart App Control activo, que decide por reputación).
- A las 11:30–11:34 `py -c "import psycopg"` carga (3 de 3 intentos; `psycopg.pq.__impl__` = `binary`) y Django vuelve a usar psycopg 3 (`type(connection.connection)` = `psycopg.Connection`); a las 07:27–07:31 (H-705, H-715) fallaba. No se sabe cuándo vuelve a bloquear.
- La implementación `python` pura no es viable aquí: busca `libpq.dll` y la libpq de psycopg2 se llama `libpq-<hash>.dll` (carpeta `psycopg2_binary.libs`), también sin firma; no se probó con renombrados (sería tocar el entorno).
- Consecuencia: el código no puede depender de que psycopg 3 cargue. Acción del dueño (opcional): D-700.
- Evidencia: [§1](../evidencia/2026-10-15-hotfix-psycopg.md).

## H-721 · 2026-10-15 · [Pipeline] Con psycopg 3 bloqueado, Django cae en silencio a psycopg2 y 35 de 48 tests de BD de retrieval, clustering v2 y scorer fallan
- Django 5.2 usa psycopg 3 si carga y psycopg2 si no. El pipeline usaba la API de psycopg 3 (`psycopg.Cursor(raw)`, `ServerCursor`, `cur.copy`, `pgvector.psycopg`) sobre `connection.connection`: con una conexión psycopg2 falla.
- Medido en `desarrollo` (b5cd7ef) con un `psycopg.py` que lanza `ImportError` delante en `PYTHONPATH` (bloqueo simulado): `pytest tests/test_pair_scorer_chunks.py tests/test_retrieval_db.py tests/test_cluster_v2_db.py tests/test_pair_scorer_db.py` = 35 fallidos, 13 pasan. Fallan lecturas (`fetch_vectors`, `load_pair_table`, `load_pair_scores`, `load_pair_frame`) y escrituras (`write_candidate_pairs`, `update_pair_column`, `persist._copy`, `write_pair_scores`, `title_embeddings._copy_upsert`), no solo lo de H-705.
- Consecuencia: `build_candidate_pairs`, `embed_titles`, `score_candidate_pairs`, `build_clusters_v2` y todo lo que llama a `fetch_vectors` no se podían correr con el bloqueo activo. Arreglo: D-701.
- Evidencia: [§2](../evidencia/2026-10-15-hotfix-psycopg.md).

## H-722 · 2026-10-15 · [Pipeline] Con el módulo nuevo, los mismos 564 tests pasan con psycopg 3 y con psycopg 3 bloqueado, y 1,000 vectores de `mse_dev` salen idénticos al bit por los dos motores
- 564 tests (retrieval, pair_scorer, cluster_v2, winners_v2, concept, brand, type_competition, api_v2 y los 9 nuevos de `tests/test_pg_compat.py`): 564 pasan normal (59 s) y 564 pasan con el `psycopg.py` que falla en `PYTHONPATH` (56 s).
- `fetch_vectors` de 1,000 `emb_bge` de `mse_dev:5434` (solo lectura): psycopg 3 binario 0.14 s, psycopg2 `vector_send` 0.07 s; matrices `float32 (1000, 1024)` iguales bit a bit entre motores, y su `float16` igual a la lectura `halfvec_send` de `concept_search` (`parse_halfvec`); ≈ 20,000 vectores/s por psycopg2 (4,134 en 0.2 s).
- Evidencia: [§3](../evidencia/2026-10-15-hotfix-psycopg.md).

## H-723 · 2026-10-15 · [Scripts] Diez scripts con `psycopg.connect(...)` propio siguen necesitando psycopg 3
- `grep -rn "psycopg\b" scripts`: `scripts/analysis/votos_analisis.py` (561), `votos_muestra.py` (329), `scripts/exp/brand_dump_phrases.py`, `dropi_probe_compare.py`, `dropi_probe_page.py`, `dropi_probe_pairs.py`, `dropi_probe_plan.py`, `dropi_probe_summary.py`, `scripts/judge_benchmark.py`, `scripts/similarity_study.py` abren su propia conexión con psycopg 3 (no la de Django). No se tocaron (migrarlos cambia driver, cursor y parámetros); con el bloqueo activo hay que usar psycopg2 (`votos_muestra_r2.py` ya lo hace). Los tres que solo usaban `psycopg.Cursor(connection.connection)` (`bands_v4_impacto.py`, `bands_v4_winners.py`, `exp/psf_v2.py`) pasaron a `connection.connection.cursor()` (compilan; no se ejecutaron).
- Evidencia: [§4](../evidencia/2026-10-15-hotfix-psycopg.md).

## H-724 · 2026-10-15 · [Pipeline] Ningún módulo de `saturation_engine/` necesita ya que cargue la DLL de psycopg 3
- `grep -rn "import psycopg\b" saturation_engine`: solo `services/pg_compat.py` (dentro de funciones; atrapa `ImportError`) y la rama psycopg 3 de `title_embeddings._copy_upsert` (protegida por `psycopg3_usable()`); `concept_search.py` ya no lo importa.
- Evidencia: [§4](../evidencia/2026-10-15-hotfix-psycopg.md).
