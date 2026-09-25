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
