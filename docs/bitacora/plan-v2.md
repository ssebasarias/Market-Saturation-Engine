# Plan maestro v2 — "Recuperar → Emparejar → Escalar → Verificar"

**Autor:** orquestador · **Fecha:** 2026-09-24 23:10 · **Estado:** vigente (se actualiza al cerrar cada fase)

## Por qué v2 (resumen de la evidencia)
- La auditoría (H-006…H-015) muestra que el pipeline actual falla por diseño, no por falta de datos: zona gris → clústeres de 1 → "ganadores" automáticos; conteo de listados; componentes conexas; Decider entrenado con 111 filas circulares; clasificador sin taxonomía.
- La investigación (docs/research/01…04) converge en un patrón de producción: recuperación amplia de candidatos (imagen + texto + hash), emparejamiento calibrado con bandas aceptar/rechazar/escalar, juez LLM/VLM solo en la zona gris, clustering aglomerativo con vetos (nunca componentes conexas), concepto por **función**, y verificación explícita de cada candidato a ganador porque el error caro es el match perdido (H-017, H-018).

## Principios
1. **Recall primero para los candidatos a ganador.** Un ganador falso nace de un duplicado no encontrado. Todo candidato con ≤2 proveedores pasa por una búsqueda de duplicados más agresiva y por el juez antes de publicarse.
2. **Contar proveedores distintos activos de listados vendibles**, nunca listados.
3. **Sin componentes conexas.** Aglomerativo average-linkage sobre grafo kNN con vetos (mismo proveedor y título casi idéntico = variante, no duplicado entre competidores; concepto distinto; precio ratio > 3; par rechazado por el juez).
4. **Dos niveles:** familia/concepto (función + tipo de objeto, sin atributos de variante) ⊇ producto (mismo artículo físico, variantes de color/talla/personaje agrupadas).
5. **Todo umbral se calibra con datos** (estudio de similitud, etiquetas libres: mismo proveedor, título idéntico entre proveedores, hash de imagen idéntico) y **toda afirmación tiene evidencia** en `docs/evidencia/`.
6. **Incertidumbre explícita:** cada ganador lleva P(S≤2), cota superior de S, y estado `verificado` / `no verificado`.

## Fases y responsables
| Fase | Entregable | Rama | Estado |
|---|---|---|---|
| 0. Higiene | `title_clean/title_core/title_signals/listing_kind/physical norm` + migración 0003 + `normalize_products` + reporte del dataset | `feat/data-hygiene` | en curso |
| 0b. Estudio de similitud | umbrales, fusión, tamaño de zona gris, diagnóstico de encadenamiento | `feat/similarity-study` | en curso |
| 0c. Hash de imágenes | `image_hashes` (pHash/dHash por imagen) + pares idénticos entre proveedores | `feat/image-hashes` | por lanzar |
| 0d. Juez LLM/VLM | `services/pair_judge.py` (par y lista; texto y con imágenes), caché `pair_judgments`, benchmark de acuerdo y rendimiento | `feat/pair-judge` | por lanzar |
| 1. Concepto v2 | extracción JSON por LLM (gemma3:4b / qwen3:8b) de {tipo_objeto, función, usuario, categoría, atributos_variante, familia}; etiquetar representantes y propagar por kNN; tabla `product_concepts` | `feat/concept-v2` | tras fase 0 |
| 2. Recuperación v2 | `candidate_pairs`: unión top-k visual, top-k título, hash idéntico, título_core idéntico; mutual-kNN; señales por par | `feat/retrieval-v2` | tras 0/0b |
| 3. Emparejamiento + clustering v2 | score fusionado calibrado → bandas → juez en zona gris → aglomerativo con vetos → clústeres nivel producto y familia | `feat/cluster-v2` | tras 2 |
| 4. Saturación y ganadores v2 | proveedores distintos, P(S≤2) empírico-Bayes, cota superior, verificación de candidatos, tiers | `feat/winners-v2` | tras 3 |
| 5. API/UI | Gold Mine y auditoría leen v2 (concepto, proveedores distintos, confianza) | `feat/ui-v2` | tras 4 |
| 6. Evaluación | hoja de revisión (pares e imágenes) para el dueño; B-cubed sobre etiquetas del juez; métricas de negocio | continuo | — |

## Presupuesto de cómputo (medido 2026-09-24 23:00, RTX 4060 8 GB)
| Modelo | tok/s generación | uso previsto |
|---|---|---|
| gemma3:4b | 51 | extracción de concepto masiva (mejor JSON en la prueba), juez de texto rápido |
| qwen3:8b (think=false) | 29 | juez de texto en pares difíciles, listwise |
| qwen2.5vl:7b | 26 | juez con imágenes (zona gris más dura, candidatos a ganador) |
| llama3.1:8b | 32 | descartado: JSON pobre ("funcion": "comprar") |
Un producto ≈ 100 tokens generados → gemma3:4b ≈ 2 s/producto secuencial → 26k ≈ 14 h. Por eso la fase 1 etiqueta **representantes** (grupos de título_core idéntico / título casi idéntico) y propaga, y prioriza los productos de clústeres candidatos.

## Bloqueos conocidos
- **Login a Dropi:** bloqueado por el clasificador de permisos del entorno en esta sesión (H-019, D-008). El scraper nuevo y la sonda de búsqueda quedan para cuando el dueño lo autorice; el pipeline v2 se desarrolla y valida con los 26k productos ya scrapeados.

## Criterio de éxito de la noche
1. Pipeline v2 corriendo de punta a punta sobre `mse_dev` con evidencia numérica en cada fase.
2. Lista de ganadores v2 con proveedores distintos, confianza y estado de verificación, comparada contra la lista v1 (con ejemplos concretos de falsos ganadores eliminados y de ganadores nuevos).
3. Hoja de revisión para que el dueño valide 50–100 pares/clústeres en minutos.
4. Bitácora completa: decisiones, hallazgos, cronología, estado actual.
