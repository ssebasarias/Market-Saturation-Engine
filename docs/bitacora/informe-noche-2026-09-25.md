# Informe de la noche · 2026-09-24 22:00 → 2026-09-25 (rama `desarrollo`)

**Para:** el dueño del proyecto. **De:** orquestador de la sesión autónoma. **Lectura estimada:** 8 minutos.
Todo lo afirmado aquí enlaza a un archivo de evidencia en `docs/evidencia/` o a una decisión/hallazgo en esta bitácora. Nada se subió a `main`.

## 1. Resumen ejecutivo

1. **El pipeline v1 no fallaba por falta de datos: fallaba por diseño.** La auditoría (H-006…H-015) demostró que casi todos los "ganadores" eran pares que el Decider no supo decidir y que se guardaban como clústeres de un listado; además se contaban listados en vez de proveedores, los datos físicos eran placeholders y las componentes conexas mezclaban categorías. Evidencia: `docs/evidencia/2026-09-24-auditoria-pipeline.md`.
2. **Se construyó un pipeline v2 completo** ("Recuperar → Emparejar → Escalar → Verificar", `plan-v2.md`) y corre de punta a punta sobre **25,958 productos reales** (el dataset scrapeado en DropTools en mayo–junio, importado a la BD `mse_dev`). Suite: **703 tests en verde**. Doce ramas de agentes fusionadas en `desarrollo`.
3. **Resultado en clústeres (build `cv2.1`):** 21,464 clústeres de producto; 2,583 con ≥2 proveedores y 649 con ≥3; ningún clúster mezcla productos distintos en las muestras revisadas; el mayor tiene 13 listados. Con componentes conexas (v1) las mismas aristas habrían creado un grupo de 215 listados. Evidencia: `docs/evidencia/2026-09-25-cluster-v2.md`.
4. **Resultado en ganadores (v2):** de 20,815 clústeres con ≤2 proveedores ("ganadores ingenuos"), el modelo bayesiano deja **13,427 candidatos** con tasa esperada de falsos ganadores 4.2 %; descarta 7,388, el 98.5 % de ellos porque tienen parecidos sin resolver con productos más vendidos (fragmentos de productos saturados). Evidencia: `docs/evidencia/2026-09-25-winners-v2.md`.
5. **La afirmación honesta:** la lista mide la saturación **dentro de los 26k listados scrapeados**. Si Dropi tiene ~160k productos (no verificado), la cobertura sería ~16 % y ningún "único" se puede certificar hoy; con cobertura 25 % el modelo deja 0 candidatos (H-017, H-07x). Cerrar esa incógnita exige el scraper completo y la sonda de búsqueda en Dropi, que quedaron **bloqueados** esta noche (punto 6).
6. **Bloqueo externo:** el clasificador de permisos del entorno negó tres veces cualquier uso de las credenciales de Dropi (citar, portar el login, ejecutar el scraper existente de DropTools). No hubo login ni scraping nuevo (H-019, D-008). Cómo destrabarlo, en §5.
7. **Investigación:** cuatro revisiones bibliográficas con 48–68 fuentes cada una (`docs/research/01…04`) sustentan cada decisión de diseño: fusión imagen+texto y trucos del Shopee 2021, aglomerativo con vetos en vez de componentes conexas, concepto por función, y estadística de muestreo para "ganador".
8. **Documentación y trazabilidad:** bitácora con 130+ hallazgos y 70+ decisiones con ID, cronología, `README`/arquitectura v2/runbook (rama `docs/v2`, en fusión), y evidencia reproducible por script en cada fase.

## 2. Qué se construyó (por fase)

| Fase | Qué hace | Evidencia | Estado |
|---|---|---|---|
| 0 Higiene | limpia HTML, normaliza títulos (`title_clean`, `title_core`, señales de variante), detecta placeholders físicos, marca listados no vendibles (29 "envío", 17 prueba, 8 servicio) | `2026-09-24-higiene.md`, `2026-09-24-dataset-report.md` | ✅ 25,958 normalizados |
| 0b Calibración | mide con etiquetas libres qué señales separan "mismo producto": fusión 0.6·visual + 0.4·título AUC 0.986; zona gris visual [0.783, 0.953); componentes conexas encadenan hasta 2,039 productos, average-linkage con cannot-link limita a 19 | `2026-09-24-similarity-study.md` | ✅ |
| 0c Hashes | pHash/dHash de 62,120 imágenes (97.5 %); 939 pares "misma foto" entre proveedores tras filtrar fotos genéricas (747 con ≤2 bits, ~95 % precisión revisada a mano) | `2026-09-24-image-hashes.md` | ✅ |
| 0d Juez LLM | servicio de juicio por pares/lista con caché; benchmark: el prompt v1 está sesgado a "distinto"; gemma3:4b descartado; qwen3:8b único juez; pj-v2 mejora recall (70 % vs 60 %) sin llegar al 90 % | `2026-09-24-judge-benchmark.md` | ✅ con límites conocidos |
| 1 Concepto | LLM extrae {dominio, tipo, función, usuario, concepto canónico, variantes}; qwen3:8b acierta dominio 87–93 % y separa térmico/juguete/mascota; JSON válido 100 % | `2026-09-24-concept-v2.md` | ✅ código; cobertura parcial (corrida priorizada en curso, §4) |
| 2 Recuperación | 746,806 pares candidatos (701,545 entre proveedores) por 5 carriles (visual, título MiniLM, título bge-m3, título exacto, pHash) con todas las señales | `2026-09-25-retrieval-v2.md` | ✅ 17 min |
| 3 Clustering | bandas aceptar/rechazar/gris → juez priorizado (235 pares en 45 min) → average-linkage con vetos → clústeres PRODUCT ⊆ FAMILY, proveedores distintos, tiers | `2026-09-25-cluster-v2.md` | ✅ build `cv2.1` |
| 4 Ganadores | prior empírico-Bayes de proveedores, P(S≤2) con error de clustering y cobertura, FDR, estado de verificación, ranking | `2026-09-25-winners-v2.md` | ✅ |
| 5 API + UI | `/api/v2/…` y páginas "Ganadores v2", "Familias", "Revisión de pares" (etiquetado con teclado) | `2026-09-25-ui-v2.md`, `…-ui-v2-datos-reales.md` | ✅ |
| Revisión | 15 correcciones con test (4 altas), 5 recomendaciones | `2026-09-25-code-review-1.md` | ✅ |

## 3. Qué dicen los datos sobre "productos ganadores"

- **Los duplicados entre proveedores son muy frecuentes y los títulos no bastan:** el 32.8 % de los productos que parecen únicos por título tiene un candidato de otro proveedor con similitud visual ≥0.90; 3,256 pasarían a ≥3 proveedores con la regla de aceptación (H-105). Por eso v1 fabricaba ganadores.
- **Los casos que describiste se comportan así en v2:** "proyector astronauta" → 31 proveedores repartidos en 12 clústeres con un núcleo de 9 (HIGH); "cepillo secador one step" → núcleo de 6; "cámara espía A9" → núcleo de 4; "audífonos F9" → núcleo de 4 más 4 sueltos que probablemente son el mismo; los dos "Baby Yoda" quedan juntos. Es decir: v2 **no mezcla productos distintos**, pero todavía **fragmenta** el mismo producto en sub-clústeres cuando cambia mucho la foto o el título. El error caro para tu objetivo es ese (H-018).
- **La zona gris es enorme para un modelo local:** 159,711 pares grises; juzgarlos todos costaría ≈477 h de GPU con qwen3:8b. Esta noche el juez resolvió 235 pares (16 aceptados). Por eso la mayoría de candidatos están en estado **PENDING** (14,619) y solo 4,346 en **VERIFIED** (sin parecidos pendientes). Ese estado es visible en la UI y en la API.
- **Top-10 del ranking (1 proveedor, verificados dentro del snapshot):** pastillas goji + ginger; michi horus ar café claro con rayas; mascarilla carbonatada aclaradora; bolibarber; sérum anti edad; manito rascadora de espalda; figura coleccionable Venom; sombrilla para niños con pito; clip invisible para el cabello x2; mokuru spinner. (Tabla top-50 en la evidencia de ganadores.)
- **Lo que no se puede afirmar todavía:** que un producto con 1 proveedor en los 26k tenga 1 proveedor en todo Dropi. La investigación 04 lo cuantifica: con muestra parcial, "ganador" es la etiqueta incierta y "saturado" (≥3 vistos) la segura. La verificación externa (sonda de búsqueda en Dropi por concepto) es la fase que falta.

## 4. Lo que quedó corriendo

- **Extracción de concepto priorizada** (D-016): `extract_concepts --only-missing --model qwen3:8b --ids-file datasets/concept_priority_ids.txt --max-minutes 240` sobre los 6,337 listados de clústeres con ≥2 proveedores, seguida automáticamente de `canonicalize_concepts` y `propagate_concepts --evaluate`. A las 03:22 llevaba 965 fichas LLM + 775 propagadas por título. Al terminar, `Familias` en la UI se vuelve más informativa; el resto del catálogo se cubre con corridas diurnas (`--max-minutes`, reanuda solo; ≈15 h en total).

## 5. Cómo destrabar el scraper y la validación en Dropi (acción tuya)

El clasificador de permisos de Claude Code bloqueó todo uso de las credenciales (categoría "Credential Exploration"). Dos caminos:

1. **Ejecutarlo tú (5 minutos):** desde `C:\Users\guerr\Documents\DropTools\backend`, el mismo comando que ya habías autorizado antes, apuntando la salida a este proyecto:
   ```
   POSTGRES_HOST=localhost POSTGRES_PORT=5433 PYTHONIOENCODING=utf-8 PYTHONUTF8=1 DROPI_NO_PROXY=1 SCRAPER_HEADLESS=1 DROPI_LOGIN_DIRECT=true RAW_DIR=C:/Users/guerr/Documents/market-saturation-engine/raw_data ../venv/Scripts/python.exe manage.py unified_product_winner --stage scraper --one-cycle
   ```
   (Sin `DROPI_SCRAPER_USER_ID`: el scraper exige la cuenta admin y la resuelve solo.) Luego, en este repo: `py manage.py unified_product_winner --stage loader --one-cycle` y el resto del runbook (`docs/runbook-v2.md`).
2. **Autorizar a Claude Code:** añadir en tu `settings.json` una regla `Bash(...)` para ese comando (el mensaje de denegación lo indica) y volver a lanzar la sesión; con eso también se puede construir la sonda de búsqueda (`dropi_search`) que valida proveedores por concepto directamente en Dropi.

## 6. Cómo ver los resultados ahora

```
docker start market-saturation-engine-db-1        # BD en el puerto 5434 (D-007)
py manage.py runserver 0.0.0.0:8011
cd frontend && npm run dev                          # http://localhost:5174 → pestañas "Ganadores v2", "Familias", "Revisión de pares"
```
API: `GET /api/v2/overview/`, `/api/v2/winners/?status=VERIFIED&ordering=rank`, `/api/v2/clusters/{id}/`, `/api/v2/families/`, `/api/v2/review/pairs/?strategy=winners`.

## 7. Qué te pido revisar en la mañana (30–40 minutos que valen mucho)

1. **Pantalla "Revisión de pares"** (teclas 1/2/3/4): etiqueta 50–100 pares de la cola `winners`. Son la primera verdad-terreno humana; con ellas se calibran umbrales y se mide el juez (hoy solo hay etiquetas libres y de modelo).
2. `docs/evidencia/concept-v2/review_sample.csv`: 60 productos con el concepto que asignó qwen3 y gemma3; marca los errores.
3. `docs/evidencia/similarity-study/review_pairs.csv`: 120 pares por banda visual, sin etiquetar.
4. El top-50 de `docs/evidencia/2026-09-25-winners-v2.md`: ¿reconoces productos que en Dropi tienen más proveedores? Eso mide directamente la cobertura π.

## 8. Próximos pasos recomendados (en orden)

1. Scraper completo + sonda de búsqueda en Dropi (cierra π; es la fase que convierte "único en el snapshot" en "ganador").
2. Etiquetas humanas (§7) → congelar umbrales, medir B-cubed y precisión del juez; entrenar un scorer calibrado (LightGBM sobre `candidate_pairs` con etiquetas humanas + libres) para reducir la zona gris.
3. Juez con `docs/evidencia/winners-v2/cola-juez-cv2.1.csv` (ordenada por valor de la información): verificar los 1,000 primeros candidatos cuesta ≈3.5 h de GPU.
4. Concepto: completar cobertura en ventanas diurnas; revisar el umbral de canonicalización (~0.87).
5. Señal de demanda (stock, variaciones, antigüedad) para ordenar dentro de los candidatos; hoy el ranking solo usa saturación y margen.

## 9. Índice de evidencia y documentación

- Bitácora: `README.md`, `plan-v2.md`, `decisiones.md` (D-001…D-125), `hallazgos.md` (H-001…H-139), `cronologia.md`, `estado-actual.md`.
- Evidencia: `docs/evidencia/2026-09-24-*.md` (auditoría, DropTools, importación, higiene, dataset, similitud, hashes, juez, concepto) y `docs/evidencia/2026-09-25-*.md` (recuperación, UI, clustering, ganadores, revisión de código, UI con datos reales).
- Investigación: `docs/research/01-product-matching-sota.md`, `02-clustering-jerarquico-…md`, `03-clasificacion-…md`, `04-estadistica-de-saturacion-…md`.
- Guías: `docs/hygiene.md`, `image-hashes.md`, `retrieval-v2.md`, `pair-judge.md`, `concept-v2.md`, `cluster-v2.md`, `winners-v2.md`, `ui-v2.md`, `architecture-v2.md`, `runbook-v2.md`.

---

## Actualización 04:40 (hora real)

- **Decider v2 (scorer calibrado `ps1`)** fusionado: LightGBM pequeño + calibración isotónica sobre 4,901 etiquetas libres (pHash, título idéntico, mismo proveedor con categorías disjuntas, juez), validación por grupos de producto y **enmascaramiento** de las señales que definen cada etiqueta (sin eso la AUC sube a 0.999 por fuga, como en v1). Resultado: AUC 0.963 ± 0.010, ECE 0.014; con las bandas propuestas (aceptar p ≥ 0.90, rechazar p < 0.0038) la zona gris de `cv2.1` baja de 159,617 a 74,604 pares (−53 %) sin rechazar ningún "mismo" del juez. Evidencia: `docs/evidencia/2026-09-25-pair-scorer-v2.md`. Integración en clustering/ganadores (build `cv2.2`) en curso al cierre de esta actualización.
- **Correcciones de UI/API tras QA con datos reales** (H-150…H-154): cola de revisión `winners` de 17 s a 0.12 s (índices parciales, `jit=off`, sin JIT en consultas cortas); la UI distingue **candidatos** (13,427) de clústeres (21,464); cola priorizada por rank sin fotos genéricas; ranking sin empates (`winner_score` wv2.2: p_low + margen + foto + listados + stock, en pasos de 1e-9; el antiguo #1 sin ningún par candidato baja al 1,269). Evidencia: `docs/evidencia/2026-09-25-ui-v2-fixes.md`, capturas `docs/evidencia/ui-v2/fix-*.png`.
- **Concepto v2:** a las 04:26 había 2,767 fichas LLM + 775 propagadas por título sobre los 6,337 listados priorizados; la corrida sigue hasta ~06:50 y encadena canonicalización y propagación.
- **Suite:** 740 tests en verde en `desarrollo`. Migraciones hasta `0020_merge_0018_0019`.

## Actualización 05:20 (hora real)

- **Build `cv2.2` (scorer integrado, D-145):** zona gris 159,617 → 74,602 pares (−53 %); 21,436 clústeres PRODUCT (tiers UNIQUE 18,828 / LOW 1,954 / MEDIUM 626 / HIGH 28), pureza 0.789, tamaño máximo 13; **3,769 familias** (1,140 por concepto, 800 concepto+título, 1,829 solo título) tras corregir H-182 (12 familias "sin identificar" que juntaban productos sin relación). Candidatos con α = 0.10: **16,961** (FDR 0.026), VERIFIED 5,826. **Lectura honesta:** la subida de 13,427 a 16,961 candidatos viene de que el scorer *rechaza* pares grises (calibración sin etiquetas humanas): 1,455 candidatos están verificados solo por el scorer y la UI ya los distingue ("verificado (scorer)" vs "verificado (juez)", filtro "Resueltos por"). Evidencia: `docs/evidencia/2026-09-25-cluster-v2-cv22.md`, `…-winners-v2-cv22.md`.
- **Revisión de código 2:** 20 hallazgos (2 altos), 12 corregidos con test (entre ellos: lotes de concepto desplazados en 1, propagación kNN pisando fichas LLM, caché de embeddings sirviendo vectores ajenos, pares vetados entrando por la vía de variantes, `--rebuild` borrando ganadores sin aviso, comandos documentados que destruían datos). Evidencia: `docs/evidencia/2026-09-25-code-review-2.md`.
- **Suite:** 789 tests en verde. Migraciones hasta `0021_pair_decisions_scorer`.
- **Concepto:** 4,119 fichas LLM a las 05:15 (corrida hasta ~06:50; luego canonicalización y propagación automáticas). Se recomienda un build `cv2.3` al terminar para que las familias usen la cobertura nueva (`build_clusters_v2 --build cv2.3 --judge-cache-only` + `score_winners_v2 --build cv2.3`, ≈2 min sin GPU).
