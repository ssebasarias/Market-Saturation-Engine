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
