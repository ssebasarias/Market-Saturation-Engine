# Auditoría del informe de la noche, `estado-actual.md` y `README.md`

- **Fecha:** 2026-09-25, de 05:19 a 05:33 (hora real, `date`). **Agente:** `agente-auditoria`. **Rama:**
  `docs/audit-informe` (worktree `../mse-wt-audit`), desde `desarrollo@c038274`.
- **Alcance:** todas las afirmaciones con cifra o hecho comprobable de
  [`informe-noche-2026-09-25.md`](../bitacora/informe-noche-2026-09-25.md), incluidas las secciones «Actualización»,
  [`estado-actual.md`](../bitacora/estado-actual.md) y [`README.md`](../../README.md). No se auditan las cifras de los
  documentos de fase (`docs/*.md`) salvo cuando el informe o el README las citan.
- **Método. Todo fue de solo lectura.** No se tocó código, no se escribió en la BD y no se usó la GPU.
  - Cada cifra se buscó en el archivo de evidencia citado (`docs/evidencia/*.md`, tablas, JSON), en la bitácora o en
    `docs/research/`.
  - El estado actual de la BD se comprobó con `SELECT` sobre `mse_dev` (docker `market-saturation-engine-db-1`,
    puerto 5434). Las consultas están en el §6.
  - Los tests se contaron con `py -m pytest -q --co -q`, solo recolección: **789**. No se ejecutó la suite.
  - Se usaron `git log` y `git reflog` para las horas de commit, y la lista de procesos de Windows para los jobs en curso.
  - Los enlaces se comprobaron con `py docs/evidencia/docs-v2/check_links.py`.
- **Criterio.** El redondeo y las instantáneas con hora no son discrepancias. Las cifras de conceptos se aceptan si
  coinciden con la BD a la hora indicada: se reconstruyó la hora con `created_at`.

## 1. Resumen

| documento | afirmaciones | confirmadas | discrepancias | no verificables |
|---|---|---|---|---|
| `informe-noche-2026-09-25.md` | 61 | 44 | 15 | 2 |
| `estado-actual.md` | 17 | 11 | 6 | 0 |
| `README.md` | 33 | 31 | 2 | 0 |
| **total** | **111** | **86** | **23** | **2** |

Las discrepancias de más peso son estas:

1. **Estados de los candidatos.** El informe atribuye a los candidatos cifras que son de todos los clústeres. En
   `cv2.1`, los 14,619 PENDING y 4,346 VERIFIED son de los 21,464 clústeres. Entre los 13,427 candidatos hay 6,628
   PENDING, es decir 49.4 %, que no es mayoría. En `cv2.2`, 5,826 VERIFIED es de todos los clústeres; entre los
   candidatos hay 5,777.
2. **Juicios cacheados.** `estado-actual.md` dice «962+ juicios LLM cacheados». La BD y la evidencia dicen **848**.
3. **Mezcla de productos.** El informe dice que ningún clúster mezcla productos distintos en las muestras revisadas.
   Lo contradice H-068, que registra fusiones dudosas de modelos distintos en esas mismas muestras.
4. **Top-10 caducado.** El top-10 del §3 es el ranking `wv2.1` de las 03:06. Desde las 04:07 (`wv2.2`), el antiguo #1
   está en el rank 1,269. En `cv2.2`, que es lo que muestra la UI, el #1 es «pin de uñas».
5. **Horas de las cabeceras.** Las cabeceras «04:40 (hora real)», «05:20 (hora real)» y «05:25 (hora real)» son
   posteriores a sus commits (04:28, 05:16 y 05:16). A las 05:19 la BD y `date` aún no habían llegado a 05:20.

## 2. `informe-noche-2026-09-25.md`

Las líneas son las de `desarrollo@c038274`. Abreviaturas de evidencia: `cl` = `2026-09-25-cluster-v2.md`, `wi` =
`2026-09-25-winners-v2.md`, `cl22` = `2026-09-25-cluster-v2-cv22.md`, `wi22` = `2026-09-25-winners-v2-cv22.md`,
`ret` = `2026-09-25-retrieval-v2.md`, `ps` = `2026-09-25-pair-scorer-v2.md`, `H`/`D` = `hallazgos.md`/`decisiones.md`,
`BD` = consulta del §6.

| # | línea | afirmación | fuente | estado |
|---|---|---|---|---|
| I-01 | 4 | Nada se subió a `main` | `git log main` = `2dcfa1e` (2026-06-27), igual que `origin/main` | confirmado |
| I-02 | 8 | La auditoría demostró que **casi todos** los «ganadores» eran pares indecisos | H-006 (`H` l.30–33): **153 de 218** (70 %); el título de H-006 dice «en su mayoría» | discrepancia: «la mayoría (153 de 218, 70 %)», no «casi todos» |
| I-03 | 8 | Se contaban listados, los datos físicos eran placeholders y las componentes conexas mezclaban categorías | H-009, H-010, H-011 (`H` l.42–50) | confirmado |
| I-04 | 9 | 25,958 productos reales, scrapeados en mayo–junio | BD: 25,958; `created_at` de 2026-05-18 a 2026-06-02; H-004 | confirmado |
| I-05 | 9 | 703 tests en verde (03:25) | `cronologia.md` l.104 y l.118 | confirmado (instantánea) |
| I-06 | 9 | «Doce ramas de agentes fusionadas» | `git log --merges` antes de 03:25: 12 fusiones de **11** ramas. `feat/pair-judge` se fusionó dos veces y la lista incluye `fix/tests-after-merge` | discrepancia: 12 fusiones de 11 ramas |
| I-07 | 10 | 21,464 clústeres; 2,583 con ≥ 2 proveedores; 649 con ≥ 3 | `cl` l.95–98; BD | confirmado |
| I-08 | 10 | «Ningún clúster mezcla productos distintos en las muestras revisadas» | H-068 (`H` l.791) y `cl` l.170–174: fusiones dudosas por visual alto con modelos distintos (zapatos «amparo»/«verona»/«velez», soportes de TV de rangos distintos) y por `title_core` igual con tallas distintas | discrepancia: vale para los 5 casos de H-005, no para todas las muestras |
| I-09 | 10 | El mayor clúster tiene 13 listados; con componentes conexas habría un grupo de 215 | `cl` l.99, l.104, l.253–257; BD `max(n_listings)` = 13 | confirmado |
| I-10 | 11 | De 20,815 ingenuos quedan 13,427 candidatos (FDR 4.2 %) y se descartan 7,388 | `wi` l.13–16, l.231 | confirmado |
| I-11 | 11 | Descarta «el 98.5 % … porque tienen parecidos sin resolver con productos **más vendidos** (fragmentos de productos saturados)» | `wi` l.404: el 98.5 % (7,275) son parecidos de otros proveedores sin resolver. Solo 7,008, el 94.9 % (`wi` l.237), son fragmentos probables. No hay señal de ventas (H-075) | discrepancia: «más vendidos» no tiene soporte; el 98.5 % no son todos fragmentos |
| I-12 | 12 | Con ~160k productos en Dropi (sin verificar), la cobertura sería ~16 % | `wi` l.408 (π ≈ 0.16, R04 §4.2) | confirmado |
| I-13 | 12 | Con cobertura del 25 % el modelo deja 0 candidatos | `wi` l.348: 0 con el prior re-ajustado; con el prior fijo serían 11,400. Además cita «H-07x», que no es un ID (es H-078) | confirmado (falta el matiz del prior) |
| I-14 | 13 | El clasificador negó tres veces el uso de credenciales (citar, portar el login, ejecutar el scraper) | H-019 (`H` l.80–82), D-008 (`D` l.45–48) | confirmado |
| I-15 | 14 | Cuatro revisiones con 48–68 fuentes cada una | filas con URL en la bibliografía: 01 = 62, 02 = 68, 03 = 58, 04 = 48 | confirmado |
| I-16 | 15 | Bitácora con 130+ hallazgos y 70+ decisiones | `git show 1f95770`: 130 IDs H únicos y 103 D | confirmado (instantánea) |
| I-17 | 15 | Rama `docs/v2` «en fusión» | fusionada a las 03:26 (`90d2098`), un minuto después del informe | confirmado (instantánea) |
| I-18 | 21 | Fase 0: 29 envío, 17 prueba, 8 servicio; 25,958 normalizados | `2026-09-24-higiene.md` l.41 y l.62; BD `listing_kind` y `hygiene_version='h1'` = 25,958 | confirmado |
| I-19 | 22 | AUC de la fusión 0.986; zona gris [0.783, 0.953); componentes conexas de hasta 2,039; average-linkage con cannot-link hasta 19 | `2026-09-24-similarity-study.md` l.189, l.213, l.257, l.266 | confirmado |
| I-20 | 23 | 62,120 imágenes (97.5 %); 939 pares; 747 con ≤ 2 bits y ~95 % de precisión | `2026-09-24-image-hashes.md` l.8, l.62, l.162, l.225; BD `status='OK'` = 62,120 | confirmado |
| I-21 | 24 | pj-v1 sesgado a «distinto»; gemma3 descartado; qwen3 único juez; pj-v2 70 % frente a 60 %, sin llegar al 90 % | `2026-09-24-judge-benchmark.md` l.187–188 y l.306; `cronologia.md` l.71 | confirmado |
| I-22 | 25 | qwen3 acierta el dominio en el 87–93 %; JSON válido al 100 % | `2026-09-24-concept-v2.md` l.9, l.20, l.261 | confirmado |
| I-23 | 26 | 746,806 pares (701,545 entre proveedores); 5 carriles; 17 min | `ret` l.30 y l.311; BD `candidate_pairs` | confirmado |
| I-24 | 27 | Juez priorizado: 235 pares en 45 min | `cl` l.25 y l.72–74 (2,709 s) | confirmado |
| I-25 | 30 | Revisión 1: 15 correcciones con test (4 altas) y 5 recomendaciones | `2026-09-25-code-review-1.md` l.20–23 y la tabla (H-120, H-124, H-131, H-134 son Altos) | confirmado |
| I-26 | 34 | «El 32.8 % de los productos que parecen únicos por título» tiene un candidato de otro proveedor con visual ≥ 0.90 | `ret` l.245 y l.328; H-105: son 5,834 de los **17,809 con visual**. Sobre los 23,797 serían 24.5 % | discrepancia: falta «con embedding visual» |
| I-27 | 34 | 3,256 pasarían a ≥ 3 proveedores | `ret` l.257 y l.331; H-105 | confirmado |
| I-28 | 35 | Casos H-005: proyector con 31 proveedores en 12 clústeres (núcleo de 9); cepillo con núcleo de 6; A9 con núcleo de 4; F9 con 4 + 4; Baby Yoda juntos | `cl` l.220–224; H-068 | confirmado |
| I-29 | 35 | «v2 **no mezcla** productos distintos» | Igual que I-08: `cl` l.226 lo limita a los 5 casos; H-068 registra fusiones dudosas | discrepancia (misma corrección que I-08) |
| I-30 | 36 | 159,711 pares grises; «juzgarlos todos costaría ≈ 477 h» | `cl` l.79 y H-067: las 477 h son de la clase `a` (149,453 pares). Los 159,711 a 11.5 s/par serían ≈ 510 h | discrepancia: 477 h corresponde a 149,453 pares |
| I-31 | 36 | «El juez **resolvió** 235 pares (16 aceptados)» | `cl` l.77: juzgó 235 y quedaron decididos 94 (16 ACCEPT y 78 REJECT); 146 siguen GRAY | discrepancia: juzgó 235 y decidió 94 |
| I-32 | 36 | «La mayoría de candidatos están en PENDING (14,619) y solo 4,346 en VERIFIED» | `wi` l.17 y l.383: esas cifras son de los 21,464 clústeres. Candidatos (`wi` l.167 y l.384; BD): PENDING **6,628** (49.4 %), VERIFIED **4,322**, UNVERIFIED **2,477** | discrepancia |
| I-33 | 37 | Top-10 del ranking (goji + ginger, michi horus…) | `wi` l.178–187 (`wv2.1`, 03:06). Desde las 04:07 (`wv2.2`, `2026-09-25-ui-v2-fixes.md` l.214–217; BD) el antiguo #1 está en el rank **1,269**. Top-3 de `cv2.1`: power sex, royal-winter-cap, super removedor de uñas. En `cv2.2` (UI), #1 «pin de uñas» | discrepancia: caducado |
| I-34 | 38 | Con muestra parcial, «ganador» es la etiqueta incierta y «saturado» la segura | H-017 (`H` l.67–70) | confirmado |
| I-35 | 42 | Comando de la corrida priorizada sobre 6,337 listados | `datasets/concept_priority_ids.txt`: 6,337 ids únicos. El proceso 29408 (02:49:59) tiene esa línea de comandos más `--unload-others --progress-every 50` | confirmado |
| I-36 | 42 | Encadena solo `canonicalize_concepts` y `propagate_concepts --evaluate` | proceso 9660 (03:23:13): espera el `exit=` del log y luego lanza `--retry-failed`, `canonicalize` y `propagate --evaluate` | confirmado |
| I-37 | 42 | 03:22: 965 fichas LLM y 775 propagadas | BD: la ficha LLM n.º 965 tiene `created_at` 03:22:41; `PROPAGATED_TITLE` = 775 | confirmado |
| I-38 | 42 | ≈ 15 h en total | H-058 (≈ 15.1 h) | confirmado |
| I-39 | 48 | «5 minutos»; «el mismo comando que ya habías autorizado antes» | sin evidencia en el repositorio | no verificable |
| I-40 | 52 | Sin `DROPI_SCRAPER_USER_ID` el scraper «resuelve solo» la cuenta admin | `2026-09-24-droptools-login-scraper.md` l.25 solo dice «usuario admin … `--user-id` / `DROPI_SCRAPER_USER_ID`» | no verificable |
| I-41 | 58–62 | BD en el puerto 5434, API en 8011, UI en 5174 y las rutas de la API | `frontend/vite.config.js` (5174); `saturation_engine/views/v2/urls.py` l.11–15; `winners.py` l.39 (`ordering=rank`) | confirmado |
| I-42 | 67 | `review_sample.csv`: 60 productos con qwen3 y gemma3 | 60 filas; columnas `qwen3_*` y `gemma3_*` | confirmado |
| I-43 | 68 | `review_pairs.csv`: 120 pares sin etiquetar | 120 filas; `label` y `notas` vacías en las 120 | confirmado |
| I-44 | 66 | «Hoy solo hay etiquetas libres y de modelo» | BD `pair_labels` = 0 | confirmado |
| I-45 | 75 | Verificar los 1,000 primeros cuesta ≈ 3.5 h | `wi` l.361 (1,099 juicios) y l.415 | confirmado |
| I-46 | 76 | Umbral de canonicalización ~0.87 | `2026-09-24-concept-v2.md` l.358 | confirmado |
| I-47 | 81 | Índice: `decisiones.md` (D-001…D-125) y `hallazgos.md` (H-001…H-139) | hoy llegan a **D-165** (129 decisiones) y **H-199** (182 IDs únicos). La lista de evidencias del §9 omite `pair-scorer-v2`, `cluster-v2-cv22`, `winners-v2-cv22`, `ui-v2-fixes`, `code-review-2` y `docs-v2` | discrepancia: caducado |
| I-48 | 90 | ps1: 4,901 etiquetas; AUC 0.963 ± 0.010; ECE 0.014; 0.999 sin enmascarar; bandas p ≥ 0.90 / p < 0.0038; gris de 159,617 a 74,604 (−53 %) sin rechazar ningún «mismo» del juez | `ps` l.31, l.90–91, l.111, l.163, l.174 y l.177 | confirmado (la lista de fuentes omite `neg_clear`, 1,492 filas) |
| I-49 | 91 | Cola `winners` de 17 s a 0.12 s; candidatos (13,427) frente a clústeres (21,464); `wv2.2`; el antiguo #1 baja al 1,269 | `2026-09-25-ui-v2-fixes.md` l.65, l.105 y l.217; BD rank 1,269 | confirmado |
| I-50 | 92 | 04:26: 2,767 fichas LLM y 775 propagadas; la corrida sigue hasta ~06:50 | BD: la ficha n.º 2,767 es de las 04:26:49. El proceso arrancó a las 02:49:59 con `--max-minutes 240` | confirmado |
| I-51 | 93 | 740 tests; migraciones hasta 0020 | `cronologia.md` l.125 y l.136; BD: 0020 aplicada a las 04:27:17 | confirmado |
| I-52 | 88, 95 | Cabeceras «Actualización 04:40 (hora real)» y «05:20 (hora real)» | commits `e66edc3` (04:28:31) y `c57f293` (05:16:04). A las 05:19:26 `date` aún no había llegado a 05:20 | discrepancia: 04:28 y 05:16 |
| I-53 | 97 | `cv2.2`: gris de 159,617 a 74,602 (−53 %); 21,436 PRODUCT; tiers 18,828 / 1,954 / 626 / 28; pureza 0.789; máximo 13 | `cl22` l.54 y l.89–97; `summary-cv2.2-rebuild-h182.json`; BD | confirmado |
| I-54 | 97 | 3,769 familias (1,140 / 800 / 1,829) tras corregir H-182 (12 «sin identificar») | `summary-cv2.2-rebuild-h182.json` l.350–353; `2026-09-25-code-review-2.md` l.41; BD: 3,769 y 0 «sin identificar» | confirmado |
| I-55 | 97 | 16,961 candidatos (FDR 0.026) | `wi22` l.15–16 y l.170; BD | confirmado |
| I-56 | 97 | «Candidatos … 16,961 …, **VERIFIED 5,826**» | `cl22` l.137 y `wi22` l.170: 5,826 es de todos los clústeres; los candidatos VERIFIED son **5,777** (BD) | discrepancia |
| I-57 | 97 | La subida a 16,961 «viene de que el scorer **rechaza** pares grises» | `cl22` l.139–144: +1,721 por los rechazos del scorer en las bandas y +1,813 por usar `q = p_same` en los grises pendientes | discrepancia: son dos causas |
| I-58 | 97 | 1,455 verificados solo por el scorer; la UI los distingue y tiene el filtro «Resueltos por» | BD 1,455 (1 juez, 4,321 sin pares); `frontend/src/views/v2/shared.jsx` l.46 y l.96–99; `WinnersV2.jsx` l.111 | confirmado |
| I-59 | 98 | Revisión 2: 20 hallazgos (2 altos), «12 corregidos **con test**» y los ejemplos citados | `2026-09-25-code-review-2.md` l.29–31 y l.94–98: 12 corregidos, 11 de código con prueba y 1 de docs (H-199) sin prueba | discrepancia menor |
| I-60 | 99 | 789 tests; migraciones hasta `0021_pair_decisions_scorer` | `pytest --co`: 789; BD: 0021 aplicada a las 04:35:50 | confirmado |
| I-61 | 100 | 4,119 fichas LLM a las 05:15; `cv2.3` en ≈ 2 min sin GPU | BD: la ficha n.º 4,119 es de las 05:15:11. `cv2.2` tardó 62 s en construir y 66 s en puntuar (`summary-…-h182.json`, `cl22` l.33) | confirmado |

La serie de conceptos es monótona y exacta: 965 a las 03:22, 2,767 a las 04:26 y 4,119 a las 05:15. A las 05:20 había
4,253.

## 3. `estado-actual.md`

| # | línea | afirmación | fuente | estado |
|---|---|---|---|---|
| E-01 | 3 | «Última actualización: 05:25 (hora real)» | commit `c038274` a las **05:16:45** | discrepancia |
| E-02 | 6 | 25,958 productos, 3,574 proveedores; higiene h1; 62,120 hashes | BD | confirmado |
| E-03 | 6 | Embeddings de título MiniLM y bge-m3 | BD `product_title_embeddings`: 25,958 y 25,958 | confirmado |
| E-04 | 6 | 746,806 pares `rv2.1`; `pair_scores` ps1 para los 701,545 entre proveedores | BD | confirmado |
| E-05 | 6 | «**962+** juicios LLM cacheados» | BD `pair_judgments` = **848** (397 pares distintos). Coinciden `2026-09-25-docs-v2.md` l.103, `ui-v2-datos-reales.md` l.23 y `summary-cv2.2-rebuild-h182.json` l.237 | discrepancia: 848 |
| E-06 | 6 | `cv2.2` vigente en la UI con 21,436 PRODUCT y 3,769 FAMILY | BD. `latest_build()` elige el `created_at` más reciente: `cv2.2` (05:14) | confirmado |
| E-07 | 6 | `cv2.2`: 16,961 candidatos, **5,826 VERIFIED, de ellos 1,455** solo por scorer | BD: 5,826 es de los 21,436 clústeres. Los candidatos VERIFIED son **5,777**: 1 juez, 1,455 scorer y 4,321 sin pares | discrepancia |
| E-08 | 6 | 4,119 fichas LLM a las 05:15 | BD (ver I-61) | confirmado |
| E-09 | 8 | 789 tests; migraciones 0001…0021 | `pytest --co`; BD | confirmado |
| E-10 | 9 | Lista de lo fusionado | `git log --merges`; `git branch --no-merged desarrollo` vacío | confirmado |
| E-11 | 9 | «Sin worktrees pendientes» | `mse-wt-harden` se creó a las 05:17:34 (`git reflog`), después del commit | confirmado (instantánea) |
| E-12 | 12 | Cadena automática: extract → retry-failed → canonicalize → propagate → `cv2.3` → score → reporte | procesos 29408 (02:49), 9660 (03:23) y 47836 (05:16) | confirmado |
| E-13 | 12 | «Revisar el log del job o ejecutar los tres últimos comandos a mano (≈ 2 min sin GPU)» | los tres comandos suman ≈ 62 + 66 + 200–221 s ≈ 5.5 min (`cl22` l.31–34). El log `concept_night_run.log` tiene 0 bytes (H-180: el job se lanzó antes del arreglo) | discrepancia menor |
| E-14 | 15 | Bloqueado por H-019 y D-008 | `H` l.80, `D` l.45 | confirmado |
| E-15 | 20 | «D-149 (2–4)» | `D` l.849–870: quedan abiertos los puntos 2–**5** | discrepancia menor |
| E-16 | 20 | «D-163/D-164 (procedencia de `pair_scores`, q por tramo)» | D-163 es la `q` por tramo y D-164 la procedencia (`D` l.906 y l.929): el orden está invertido | discrepancia menor |
| E-17 | 20 | D-125 y H-195…H-198 abiertos | existen, en estado propuesta o recomendación | confirmado |

## 4. `README.md`

| # | línea | afirmación | fuente | estado |
|---|---|---|---|---|
| R-01 | 8 | `main` sigue con el v1 | `main` = `2dcfa1e` | confirmado |
| R-02 | 35–36 | 25,958 listados; 746,806 pares | BD | confirmado |
| R-03 | 45 | 54 de 25,958 no son productos | BD (29 + 17 + 8); `higiene` §2 | confirmado |
| R-04 | 46 | Solo el 2.2 % queda sin candidato de otro proveedor | `ret` l.312 (563 de 25,904) | confirmado |
| R-05 | 47 | Visual ≥ 0.953 acepta; < 0.783 con título bajo rechaza | `summary-cv2.2-rebuild-h182.json` (`config.bands`) | confirmado |
| R-06 | 52 | 25 dominios de uso | `2026-09-24-concept-v2.md` l.45 | confirmado |
| R-07 | 59–60 | 1.62 / 22.77 / 75.62 % | `cl` l.50 | confirmado |
| R-08 | 61–63 | 21,464; 18,346 singletons; 2,583; 649; máximo 13; componente de 215 | `cl` l.95–99 y l.253; BD | confirmado |
| R-09 | 64–65 | Tiers 18,881 / 1,934 / 621 / 28; 88 % UNIQUE | `cl` l.113; `wi` §2; BD | confirmado |
| R-10 | 66–67 | 235 pares en 45 min; 16 / 78; 17 listados; ≈ 477 h para la zona gris que toca candidatos | `cl` l.72–79; H-067 | confirmado |
| R-11 | 71–74 | 20,815 (97 %); 13,427; FDR 0.042; 7,388 (35.5 %); 7,008 | `wi` l.13–16, l.231 y l.237 | confirmado |
| R-12 | 75–77 | 4,322 VERIFIED, 6,628 PENDING y 2,477 UNVERIFIED; 3 REJECTED | `wi` l.167 y l.384; BD | confirmado |
| R-13 | 78–81 | π = 0.25 re-ajustado da 0; 1,000 PENDING cuestan 1,099 juicios (≈ 3.5 h) | `wi` l.348 y l.361; H-078, H-079 | confirmado |
| R-14 | 101 | PostgreSQL 17 con pgvector | BD: 17.7 y `vector` 0.8.1 | confirmado |
| R-15 | 168 | 25,958 listados de 3,574 proveedores | `2026-09-24-import-droptools.txt` l.2 y l.8; BD | confirmado |
| R-16 | 169 | h1 en todos; 54 no-productos revisados uno a uno | BD; `higiene` l.74 | confirmado |
| R-17 | 170 | AUC visual 0.975; texto v1 0.747; componentes de hasta 2,039 | `similarity-study` l.32, l.35 y l.257 | confirmado |
| R-18 | 171 | 62,120 de 63,700; 939 pares | `image-hashes` l.8 y l.62; BD | confirmado |
| R-19 | 172 | 746,806; 1 de cada 3 «únicos por título» con visual tiene un gemelo ≥ 0.90 | `ret` l.328; H-105 | confirmado |
| R-20 | 173 | «El juez devuelve JSON válido **siempre** (0 inválidos en 359 juicios)» | Los 359 salen del benchmark (`judge-benchmark` l.218). H-065 (`H` l.770): en modo lista con el primer `num_predict`, 30 de 56 veredictos con JSON truncado; se corrigió | discrepancia de redacción: «siempre» |
| R-21 | 174 | Dominio 87 % estricto y 93 % aceptable en 60 productos | `concept-v2` l.261 | confirmado |
| R-22 | 176 | 15 defectos corregidos; 458 tests; 703 en la rama de ganadores | `code-review-1` l.20–23; `cronologia.md` l.104 | confirmado |
| R-23 | 177 | Máximo 13; 0 discrepancias de proveedores | `cl` l.99 y l.270; `summary-…-h182.json` (`consistency`) | confirmado |
| R-24 | 183 | Scrapeado del 2026-05-18 al 2026-06-02 | H-004; BD `created_at` | confirmado |
| R-25 | 187 | κ = 0.53 entre modelos | H-094; `judge-benchmark` l.115 | confirmado |
| R-26 | 188–189 | 70 % con título idéntico (objetivo 90 %); 40 % en la banda ≥ 0.95 | `judge-benchmark` l.306–308; D-088 | confirmado |
| R-27 | 192–193 | 121,034 (H-044); 111,761 (H-111); 3.71 GPU·h por 1,000 pares (H-096) | `H` l.190, l.274 y l.468 | confirmado |
| R-28 | 195 | ≈ 15.1 h de GPU | H-058 | confirmado |
| R-29 | 199–200 | 6,551 sin embedding visual; recall de título ≈ 0.4–0.6 | H-036 y H-102; BD: 19,407 con embedding visual | confirmado |
| R-30 | 214 | 0 de 8 ganadores del demo pasan a candidato | H-077; BD `demo`: 0 candidatos | confirmado |
| R-31 | 215 | Las capturas de `cv2.1` están «en la rama `docs/ui-evidence`, pendiente de fusión» | fusionada a las 03:39 (`8e602f5`); `docs/evidencia/ui-v2/real-1…8-*.png` ya están en `desarrollo` | discrepancia: caducado |
| R-32 | 284 | Revisión 1: 20 hallazgos, 15 corregidos | `code-review-1` l.20–21 y la tabla | confirmado |
| R-33 | 309 | Migraciones 0001 … 0021 | `saturation_engine/migrations/`; BD | confirmado |

Hay además una observación que no se cuenta como afirmación. Los «Resultados» del README solo describen `cv2.1`
(sección bien rotulada), pero la UI muestra `cv2.2` por defecto (D-111). El README no menciona el scorer ps1, `cv2.2`,
la revisión 2 ni `pair-scorer-v2.md`.

## 5. Higiene de la bitácora

1. **IDs duplicados.**
   - `H-003` aparece dos veces en `hallazgos.md` (l.18 y l.92), las dos del orquestador. Ya lo documenta H-146:
     vale la primera.
   - No hay ningún ID `D-` repetido.
   - Todos los IDs están dentro del rango de su actor según la tabla de `docs/bitacora/README.md`, y ninguno cae en
     un rango libre.
   - Todas las referencias H-/D- de los tres documentos existen (28, 15 y 63 IDs distintos, contando los rangos). El
     informe usa además «H-07x» (l.12), que no es un ID: es H-078.
2. **Filas con hora estimada en `cronologia.md`.** Las marca la fila de corrección (l.59), pero su desfase de
   «~1 h 45 min» solo vale para las últimas. Según las horas de commit de `git`, el desfase crece de 55 a 103 min:

   | línea | hora escrita | evento | hora real (`git`) |
   |---|---|---|---|
   | 12 | 23:00 | investigación 01/02/04 y plan v2 | ≤ 22:51 (`082280e`) |
   | 13 | 23:05 | lanzamiento de higiene, similitud, hashes y juez | ≈ 22:44–22:52 (filas de los agentes, l.14, l.27, l.60) |
   | 25 | 00:20 | fusión de `feat/data-hygiene` | 23:25 (`e59e5ce`) |
   | 26 | 00:55 | modelos v2 y migración 0009 | 23:55 (`fe4084f`) |
   | 30 | 01:10 | fusión de `feat/similarity-study` | 23:58 (`139d33b`) |
   | 36 | 01:35 | fusión de `feat/image-hashes` | 00:22 (`c502575`) |
   | 42 | 02:05 | fusión de `feat/ui-v2` | 00:35 (`bab9fe1`) |
   | 51, 52 | 02:20 | fusión de `feat/retrieval-v2` (fila duplicada, H-146) | 00:37 (`f56f9c7`) |

   - El mismo patrón volvió después de la corrección: las cabeceras del informe (04:40 y 05:20) y de
     `estado-actual.md` (05:25) llevan una hora posterior a su commit (I-52, E-01).
   - La fila l.8 conserva «pendiente» como evidencia.
   - `docs/bitacora/README.md` l.72–74 repite el «~1 h 45 min».
3. **Decisiones sin «Estado».**
   - **D-012** (l.66) no tiene ni «Estado» ni el formato Contexto/Decisión.
   - **D-049** (l.218) no tiene «Estado».
   - Las otras 127 decisiones sí lo tienen.
4. **Enlaces.**
   - `check_links.py` da 62 archivos Markdown, 509 enlaces relativos y **0 rotos**.
   - De las rutas entre comillas invertidas de los tres documentos, solo faltan dos, y las dos están bien que falten:
     `settings.json`, que es el archivo del dueño fuera del repositorio, y
     `docs/evidencia/2026-09-25-winners-v2-cv23.md`, una salida futura de la cadena `cv2.3`.
5. **Log del job de conceptos.** El log está vacío (0 bytes, H-180), así que el progreso solo se ve por SQL
   (`product_concepts.created_at`).

## 6. Consultas usadas (solo lectura)

```sql
SELECT count(*), count(DISTINCT supplier_id), count(*) FILTER (WHERE hygiene_version='h1') FROM products;
SELECT listing_kind, count(*) FROM products GROUP BY 1;
SELECT min(created_at), max(created_at) FROM products;
SELECT status, count(*) FROM image_hashes GROUP BY 1;
SELECT count(*), count(emb_bge) FROM product_title_embeddings;
SELECT build_version, count(*) FROM candidate_pairs GROUP BY 1;
SELECT model_version, count(*) FROM pair_scores GROUP BY 1;
SELECT count(*), count(DISTINCT (pid_a, pid_b)) FROM pair_judgments;          -- 848 / 397
SELECT count(*) FROM pair_labels;                                              -- 0
SELECT build_version, level, count(*) FROM clusters_v2 GROUP BY 1, 2;
SELECT build_version, competition_tier, count(*) FROM clusters_v2 WHERE level='PRODUCT' GROUP BY 1, 2;
SELECT build_version, max(n_listings), count(*) FILTER (WHERE n_suppliers>=2), count(*) FILTER (WHERE n_suppliers>=3),
       count(*) FILTER (WHERE n_listings=1), count(*) FILTER (WHERE n_suppliers<=2)
  FROM clusters_v2 WHERE level='PRODUCT' GROUP BY 1;
SELECT build_version, verification_status, count(*), count(*) FILTER (WHERE is_candidate)
  FROM winners_v2 GROUP BY 1, 2;
SELECT w.build_version, w.rank, c.canonical_title FROM winners_v2 w JOIN clusters_v2 c USING (cluster_id)
 WHERE w.is_candidate AND w.rank <= 10 ORDER BY 1, 2;
SELECT build_version, rank FROM winners_v2 WHERE cluster_id = 123882;           -- cv2.1: 1269
SELECT build_version, count(*) FILTER (WHERE band='GRAY') FROM pair_decisions GROUP BY 1;
SELECT source, model, prompt_version, count(*) FROM product_concepts GROUP BY 1, 2, 3;
WITH llm AS (SELECT created_at, row_number() OVER (ORDER BY created_at) n FROM product_concepts WHERE source='LLM')
SELECT n, created_at FROM llm WHERE n IN (965, 2767, 4119);                    -- 03:22:41 / 04:26:49 / 05:15:11
SELECT name, applied FROM django_migrations WHERE app='saturation_engine' ORDER BY applied DESC LIMIT 6;
-- VERIFIED de cv2.2 por base (breakdown.pending.gray_scored / gray_judged): scorer 1455 · juez 1 · mixto 0 · ninguno 4321
```

## 7. Correcciones que debe aplicar el orquestador

**En el informe (`informe-noche-2026-09-25.md`):**

1. **l.8:** cambiar «casi todos los "ganadores"» por «la mayoría de los "ganadores" (153 de 218, H-006)».
2. **l.9:** cambiar «Doce ramas de agentes fusionadas» por «12 fusiones de 11 ramas (a las 03:25)».
3. **l.10 y l.35:** cambiar «ningún clúster mezcla productos distintos en las muestras revisadas» y «v2 no mezcla
   productos distintos» por: «en los 5 casos de H-005 no hay mezclas; en las muestras hay fusiones dudosas de modelos
   distintos (H-068)».
4. **l.11:** cambiar la frase por: «el 98.5 % (7,275) por parecidos de otros proveedores sin resolver; 7,008 (94.9 %)
   con clústeres que aportarían ≥ 2 proveedores (fragmentos probables)». Quitar «más vendidos».
5. **l.12:** cambiar «H-07x» por «H-078» y añadir «con el prior re-ajustado».
6. **l.34:** cambiar a «el 32.8 % de los que tienen embedding visual (5,834 de 17,809)».
7. **l.36:** hacer tres cambios:
   - «juzgarlos todos costaría ≈ 477 h» → «juzgar los 149,453 que tocan candidatos costaría ≈ 477 h»;
   - «el juez resolvió 235 pares (16 aceptados)» → «el juez juzgó 235 pares: 16 aceptados y 78 rechazados con veto;
     146 siguen grises»;
   - la frase de estados → «de los 13,427 candidatos, 6,628 están PENDING, 4,322 VERIFIED y 2,477 UNVERIFIED (en todos
     los clústeres: 14,619 / 4,346 / 2,496)».
8. **l.37 y l.69:** marcar el top-10 como el ranking `wv2.1` de las 03:06. Añadir que el #1 actual de `cv2.2` es «pin
   de uñas» y que el de `cv2.1` (`wv2.2`) es «power sex». La tabla de `2026-09-25-winners-v2.md` §6 también está
   caducada; para el ranking vigente, remitir a `2026-09-25-winners-v2-cv22.md`.
9. **l.81–82:** actualizar el índice a D-001…D-165 y H-001…H-199, y añadir las evidencias del 25 que faltan.
10. **l.88 y l.95:** poner las horas reales de commit, 04:28 y 05:16.
11. **l.97:** hacer dos cambios:
    - «VERIFIED 5,826» → «candidatos VERIFIED 5,777 (5,826 en todos los clústeres)»;
    - «la subida … viene de que el scorer rechaza pares grises» → «+1,721 por los rechazos del scorer en las bandas y
      +1,813 por usar `q = p_same`».
12. **l.98:** cambiar «12 corregidos con test» por «12 corregidos (11 con test y 1 de docs)».

**En `estado-actual.md`:**

13. **l.3:** poner 05:16 como hora real.
14. **l.6:** hacer dos cambios:
    - «962+ juicios» → «848 juicios (397 pares)»;
    - «5,826 VERIFIED, de ellos 1,455 solo por scorer» → «5,777 candidatos VERIFIED (1 juez, 1,455 scorer y 4,321 sin
      pares dudosos)».
15. **l.12:** cambiar «≈ 2 min» por «≈ 2 min para los dos comandos de build y ≈ 5–6 min con el reporte», y avisar que el
    log del job de conceptos está vacío (H-180): el progreso se mira por SQL.
16. **l.20:** cambiar «D-149 (2–4)» por «D-149 (2–5)» y dejar «D-163/D-164 (q por tramo, procedencia de `pair_scores`)».

**En `README.md`:**

17. **l.173:** cambiar «siempre» por «0 inválidos en 359 juicios del benchmark; el truncado del modo lista (H-065) está
    corregido».
18. **l.214–215:** las capturas `real-*.png` ya están fusionadas en `docs/evidencia/ui-v2/`.
19. Añadir un bloque «build `cv2.2`» (scorer ps1) a «Resultados», porque es lo que muestra la UI, y enlazar
    `docs/pair-scorer-v2.md` y las evidencias de `cv2.2` y de la revisión 2 en el índice.

**En la bitácora:**

20. Añadir «Estado» a D-012 y a D-049.
21. Añadir una nota a la fila l.59 de `cronologia.md` y a `docs/bitacora/README.md` l.72–74: el desfase fue de
    55–103 min, no de ~1 h 45 min uniforme (tabla del §5).
