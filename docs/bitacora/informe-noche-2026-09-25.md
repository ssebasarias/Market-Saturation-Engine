# Informe de la noche · 2026-09-24 22:00 → 2026-09-25 (rama `desarrollo`)

**Para:** el dueño del proyecto. **De:** orquestador de la sesión autónoma. **Versión:** 2 (corregida tras la auditoría `docs/evidencia/2026-09-25-auditoria-informe.md`, 05:50 hora real). **Lectura estimada:** 10 minutos.
Todo lo afirmado aquí enlaza a un archivo de evidencia en `docs/evidencia/` o a una decisión/hallazgo de esta bitácora. Nada se subió a `main`. Las horas son las del reloj de la máquina; las filas de la cronología escritas antes de la 00:50 llevan hora estimada (ver la tabla de horas reales en la auditoría).

## 1. Resumen ejecutivo

1. **El pipeline v1 no fallaba por falta de datos: fallaba por diseño.** La auditoría (H-006…H-015) demostró que la mayoría de los "ganadores" del seed (153 de 218, 70 %) eran pares que el Decider no supo decidir, guardados como clústeres de un listado; además se contaban listados en vez de proveedores, los datos físicos eran placeholders y las componentes conexas mezclaban categorías. Evidencia: `docs/evidencia/2026-09-24-auditoria-pipeline.md`.
2. **Se construyó un pipeline v2 completo** ("Recuperar → Emparejar → Escalar → Verificar", `plan-v2.md`) que corre de punta a punta sobre **25,958 productos reales** (el dataset scrapeado en DropTools en mayo–junio, importado a la BD `mse_dev`). Suite: **789 tests en verde**. 18 ramas de agentes fusionadas en `desarrollo` (28 commits de fusión).
3. **Clústeres (build `cv2.2`, el que muestra la UI):** 21,436 clústeres de producto, 3,769 familias; el mayor tiene 13 listados; pureza de proveedor 0.789. Con componentes conexas (el método de v1) las mismas aristas aceptadas habrían creado un grupo de 229 listados. En los cinco casos que describiste (H-005) ningún clúster mezcla productos distintos; en otras muestras hay fusiones dudosas entre modelos parecidos (zapatos, soportes de TV; H-068) que solo etiquetas humanas pueden zanjar. Evidencia: `docs/evidencia/2026-09-25-cluster-v2.md`, `…-cluster-v2-cv22.md`.
4. **Ganadores (v2, `cv2.2`):** de 20,782 clústeres con ≤2 proveedores ("ganadores ingenuos"), el modelo bayesiano deja **16,961 candidatos** con tasa esperada de falsos ganadores 2.6 %. En el build anterior (`cv2.1`, sin scorer) eran 13,427; descartaba 7,388 ingenuos, de los cuales 7,275 tenían parecidos de otros proveedores sin resolver (7,008 de ellos, fragmentos probables de productos con más proveedores). Evidencia: `docs/evidencia/2026-09-25-winners-v2.md`, `…-winners-v2-cv22.md`.
5. **La afirmación honesta:** la lista mide la saturación **dentro de los 26k listados scrapeados**. Si Dropi tiene ~160k productos (cifra no verificada), la cobertura sería ~16 % y ningún "único" se puede certificar hoy; con cobertura 25 % el modelo deja 0 candidatos (H-017, H-078). Cerrar esa incógnita exige el scraper completo y la sonda de búsqueda en Dropi, que quedaron **bloqueados** esta noche (§5).
6. **Bloqueo externo:** el clasificador de permisos del entorno negó tres veces cualquier uso de las credenciales de Dropi (citar, portar el login, ejecutar el scraper existente de DropTools). No hubo login ni scraping nuevo (H-019, D-008).
7. **Investigación:** cuatro revisiones bibliográficas con 48–68 fuentes cada una (`docs/research/01…04`) sustentan cada decisión de diseño.
8. **Trazabilidad:** bitácora con hallazgos H-001…H-199 y decisiones D-001…D-174 (ID por actor), cronología, README/arquitectura v2/runbook, evidencia reproducible por script en cada fase, dos revisiones de código y una auditoría del propio informe.

## 2. Qué se construyó (por fase)

| Fase | Qué hace | Evidencia | Estado |
|---|---|---|---|
| 0 Higiene | limpia HTML, normaliza títulos (`title_clean`, `title_core`, señales de variante), detecta placeholders físicos (peso 1.00 en 43.5 %), marca listados no vendibles (29 "envío", 17 prueba, 8 servicio) | `2026-09-24-higiene.md`, `…-dataset-report.md` | ✅ 25,958 normalizados |
| 0b Calibración | fusión 0.6·visual + 0.4·título AUC 0.986; zona gris visual [0.783, 0.953); componentes conexas encadenan hasta 2,039 productos, average-linkage con cannot-link limita a 19 | `2026-09-24-similarity-study.md` | ✅ |
| 0c Hashes | pHash/dHash de 62,120 imágenes (97.5 %); 939 pares "misma foto" entre proveedores tras filtrar fotos genéricas (747 con ≤2 bits, ~95 % de precisión revisada a mano) | `2026-09-24-image-hashes.md` | ✅ |
| 0d Juez LLM | juicio por pares/lista con caché; el prompt v1 está sesgado a "distinto"; gemma3:4b descartado; qwen3:8b único juez; pj-v2 sube el recall (70 % vs 60 % en títulos idénticos) sin llegar al 90 % | `2026-09-24-judge-benchmark.md` | ✅ con límites conocidos |
| 1 Concepto | LLM extrae {dominio, tipo, función, usuario, concepto, variantes}; qwen3:8b acierta dominio 87–93 % en 60 productos y separa térmico/juguete/mascota; JSON válido en ~560 respuestas | `2026-09-24-concept-v2.md` | ✅ código; cobertura parcial (§4) |
| 2 Recuperación | 746,806 pares candidatos (701,545 entre proveedores) por 5 carriles con todas las señales, en 17 min | `2026-09-25-retrieval-v2.md` | ✅ |
| 3 Clustering | bandas → juez priorizado → average-linkage con vetos → PRODUCT ⊆ FAMILY, proveedores distintos, tiers | `2026-09-25-cluster-v2.md` | ✅ `cv2.1` |
| 3b Scorer | Decider v2: LightGBM + isotónica sobre 4,901 etiquetas libres con enmascaramiento antifuga; AUC 0.963 ± 0.010 (validación por grupos), ECE 0.014; integrado como fuente de banda: zona gris 159,617 → 74,602 (−53 %) | `2026-09-25-pair-scorer-v2.md`, `…-cluster-v2-cv22.md` | ✅ `cv2.2` |
| 4 Ganadores | prior empírico-Bayes, P(S≤2) con error de clustering y cobertura, FDR, estado y base de verificación, ranking sin empates | `2026-09-25-winners-v2*.md` | ✅ |
| 5 API + UI | `/api/v2/…` y páginas "Ganadores v2", "Familias", "Revisión de pares"; QA con datos reales y 5 defectos corregidos (cola de revisión de 17 s a 0.12 s) | `2026-09-25-ui-v2*.md` | ✅ |
| Revisiones | 15 + 12 correcciones con test; auditoría del informe (111 afirmaciones) | `…-code-review-1.md`, `…-code-review-2.md`, `…-auditoria-informe.md` | ✅ |

## 3. Qué dicen los datos sobre "productos ganadores"

- **Los duplicados entre proveedores son frecuentes y los títulos no bastan:** de los productos que parecen únicos por título y tienen imagen (17,809), el 32.8 % (5,834) tiene un candidato de otro proveedor con similitud visual ≥0.90; 3,256 pasarían a ≥3 proveedores con la regla de aceptación (H-105). Por eso v1 fabricaba ganadores.
- **Tus casos (H-005) en v2:** "proyector astronauta" → 31 proveedores repartidos en 12 clústeres con un núcleo de 9 (HIGH); "cepillo secador one step" → núcleo de 6; "cámara espía A9" → núcleo de 4; "audífonos F9" → núcleo de 4 más 4 sueltos que probablemente son el mismo; los dos "Baby Yoda" quedan juntos. Es decir: v2 no mezcla productos distintos en estos casos, pero todavía **fragmenta** el mismo producto cuando cambia mucho la foto o el título. Ese es el error caro para tu objetivo (H-018).
- **La zona gris es enorme para un modelo local:** en `cv2.1`, 159,711 pares grises (≈510 h de GPU con qwen3:8b; la cola prioritaria de 149,453 costaría ≈477 h). Esta noche el juez juzgó 235 pares y decidió 94 (16 aceptados, 78 rechazados); 146 siguieron grises. El scorer calibrado redujo la zona gris a 74,602 en `cv2.2`.
- **Estado de los 16,961 candidatos de `cv2.2`:** VERIFIED 5,777 (1 por juez, 1,455 solo por rechazos del scorer, 4,321 sin ningún par dudoso), PENDING 8,483, UNVERIFIED 2,701. La UI distingue "verificado (juez)" de "verificado (scorer)".
- **Top-10 del ranking vigente (`cv2.2`, `winner_score` wv2.2; todos con 1 proveedor):** pin de uñas (pendiente); power sex; control remoto smart tv curvo; royal-winter-cap; super removedor de uñas; esfero encauchetado dinosaurio; calzado zapato ortopédico versalles; reloj pulsera tipo joya en estuche; malla metálica pajarito de 1/2 x 30 mts; billetera cuero castell trama. Aviso: "pin de uñas" (1) y "pin uñas" (12) son del mismo proveedor y probablemente el mismo producto sin fusionar (H-176). Tabla top-50 en `…-winners-v2-cv22.md`.
- **Por qué 16,961 y no 13,427:** +1,721 por los rechazos del scorer en las bandas y +1,813 por usar `q = p_same` en la probabilidad de duplicados pendientes. Ambos dependen de la calibración de ps1, hecha sin etiquetas humanas: si p se multiplicara por 5 quedarían 14,271 candidatos.
- **Lo que no se puede afirmar todavía:** que un producto con 1 proveedor en los 26k tenga 1 proveedor en todo Dropi (investigación 04: con muestra parcial, "ganador" es la etiqueta incierta; "saturado" con ≥3 vistos es la segura). No hay señal de demanda en los datos (H-075): el ranking usa saturación, margen, foto, listados y stock.

## 4. Lo que quedó corriendo (automático)

- **Extracción de concepto priorizada** (D-016) sobre los 6,337 listados de clústeres con ≥2 proveedores, con `qwen3:8b`, hasta ~06:50; a las 05:35 llevaba 4,677 fichas LLM + 775 propagadas por título. Al terminar se encadenan `retry-failed` → `canonicalize_concepts` → `propagate_concepts --evaluate` → build **`cv2.3`** (familias con la cobertura nueva) → `score_winners_v2 --build cv2.3` → reporte `docs/evidencia/2026-09-25-winners-v2-cv23.md` (≈5.5 min sin GPU). Si al abrir la UI el build vigente sigue siendo `cv2.2`, la cadena no terminó o `cv2.3` no se publicó: revisar `docs/bitacora/estado-actual.md`.

## 5. Cómo destrabar el scraper y la validación en Dropi (acción tuya)

El clasificador de permisos de Claude Code bloqueó todo uso de las credenciales ("Credential Exploration"). Dos caminos:

1. **Ejecutarlo tú:** desde `C:\Users\guerr\Documents\DropTools\backend`, el comando del scraper de DropTools apuntando la salida a este proyecto (variante del que aparece en tu `settings.json` de permisos):
   ```
   POSTGRES_HOST=localhost POSTGRES_PORT=5433 PYTHONIOENCODING=utf-8 PYTHONUTF8=1 DROPI_NO_PROXY=1 SCRAPER_HEADLESS=1 DROPI_LOGIN_DIRECT=true RAW_DIR=C:/Users/guerr/Documents/market-saturation-engine/raw_data ../venv/Scripts/python.exe manage.py unified_product_winner --stage scraper --one-cycle
   ```
   Sin `DROPI_SCRAPER_USER_ID`: con `=1` el scraper abortó porque exige la cuenta admin (docker usa `=2`); según su código resuelve el primer admin si no se fija. Luego, en este repo: `py manage.py unified_product_winner --stage loader --one-cycle` y el runbook (`docs/runbook-v2.md`).
2. **Autorizar a Claude Code:** añadir en tu `settings.json` una regla `Bash(...)` para ese comando y relanzar la sesión; con eso también se puede construir la sonda de búsqueda (`dropi_search`) que valida proveedores por concepto en Dropi.

## 6. Cómo ver los resultados ahora

```
docker start market-saturation-engine-db-1        # BD en el puerto 5434 (D-007)
py manage.py runserver 0.0.0.0:8011
cd frontend && npm run dev                          # http://localhost:5174 → "Ganadores v2", "Familias", "Revisión de pares"
```
API: `GET /api/v2/overview/`, `/api/v2/winners/?candidate=1&status=VERIFIED&ordering=rank`, `/api/v2/clusters/{id}/`, `/api/v2/families/`, `/api/v2/review/pairs/?strategy=winners`.

## 7. Qué te pido revisar en la mañana (30–40 minutos que valen mucho)

1. **"Revisión de pares"** (teclas 1/2/3/4), cola `winners`: 50–100 etiquetas. Son la primera verdad-terreno humana; con ellas se calibran umbrales, se mide el juez y se reentrena el scorer (`pair_labels` está vacía).
2. `docs/evidencia/concept-v2/review_sample.csv`: 60 productos con el concepto de qwen3 y gemma3; marca errores.
3. `docs/evidencia/similarity-study/review_pairs.csv`: 120 pares por banda visual, sin etiquetar.
4. Top-50 de `…-winners-v2-cv22.md`: ¿reconoces productos que en Dropi tienen más proveedores? Eso mide la cobertura π.

## 8. Próximos pasos recomendados (en orden)

1. Scraper completo + sonda de búsqueda en Dropi (cierra π).
2. Etiquetas humanas (§7) → congelar umbrales, medir B-cubed y el juez, reentrenar `ps2` (añadir negativos "combo vs componente", D-149).
3. Juez con `docs/evidencia/winners-v2/cola-juez-cv2.2.csv` (ordenada por valor): los 1,000 primeros candidatos ≈3.5 h de GPU.
4. Concepto: completar cobertura en ventanas diurnas; recalibrar la canonicalización (~0.87).
5. Señal de demanda (stock, variaciones, antigüedad) y colapso de duplicados del mismo proveedor en el ranking (H-176).
6. Recomendaciones abiertas de las revisiones: D-149 (2–5), D-163, H-191, H-195…H-198.

## 9. Índice de evidencia y documentación

- Bitácora: `README.md`, `plan-v2.md`, `decisiones.md`, `hallazgos.md`, `cronologia.md`, `estado-actual.md`.
- Evidencia: `docs/evidencia/2026-09-24-*.md` y `docs/evidencia/2026-09-25-*.md` (auditoría v1, DropTools, importación, higiene, dataset, similitud, hashes, juez, concepto, recuperación, UI, clustering, ganadores, scorer, cv2.2, revisiones 1 y 2, UI con datos reales y correcciones, docs, auditoría del informe).
- Investigación: `docs/research/01…04`.
- Guías: `docs/{hygiene,image-hashes,retrieval-v2,pair-judge,concept-v2,cluster-v2,winners-v2,pair-scorer-v2,ui-v2,architecture-v2,runbook-v2}.md`.

## 10. Cierre (06:35, hora real)

- **Build publicado: `cv2.3`** (`py manage.py publish_build --list`): mismos 21,436 clústeres de producto que `cv2.2` (el scorer y la caché del juez no cambiaron) y **3,884 familias**, de las cuales 1,409 se forman por concepto (antes 1,140), 741 por concepto + título y 1,734 solo por título. Candidatos 16,961 (α = 0.10, FDR 0.026). Evidencia: `docs/evidencia/cluster-v2/summary-cv2.3.json`, `docs/evidencia/2026-09-25-winners-v2-cv23.md`.
- **Concepto:** corrida nocturna completa sobre los 6,337 listados priorizados (0 fallos, 1,952 productos/h; H-021) + post-corrida (H-022): 6,979 fichas y 3,476 conceptos canónicos. La propagación kNN por título no sirve para el concepto fino (precisión 54.5 %) y sí para el dominio (89.7 %): la cobertura del resto del catálogo debe venir del LLM (≈8–10 h de GPU). Una corrida de 2 h sobre el resto quedó en marcha al cierre (reanudable; ver `estado-actual.md`).
- **Endurecimiento** (`docs/evidencia/2026-09-25-hardening-1.md`): publicación explícita y atómica de builds (la UI ya no muestra builds a medio escribir), caché del juez validada por hash, procedencia de `pair_scores`, cola de revisión sin etiquetados fantasma, claves de concepto estables entre corridas. Migraciones hasta 0022.
- **Estado final del repo:** rama `desarrollo` en 734434f o posterior, 827 tests en verde, sin worktrees pendientes, 19 ramas de agentes fusionadas. `main` intacto. Nada se subió a `origin` (no se pidió); `git push origin desarrollo` cuando quieras.
