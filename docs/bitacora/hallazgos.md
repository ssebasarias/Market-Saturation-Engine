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
