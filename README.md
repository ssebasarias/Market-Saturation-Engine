# market-saturation-engine

> Motor de descubrimiento de productos consciente de la saturación. Toma el catálogo de un marketplace de
> dropshipping (Dropi), reconoce cuándo proveedores distintos venden **el mismo artículo físico**, cuenta
> cuántos **proveedores distintos** lo venden y marca como «ganador» solo lo que, con evidencia, tiene
> **≤ 2 proveedores**, diciendo cuánta confianza merece esa afirmación.

**Estado:** pipeline **v2** en la rama `desarrollo` (construido la noche del 2026-09-24/25). `main` sigue con el
v1 y solo recibe lo que el dueño apruebe (D-001). Foto del sistema: [docs/bitacora/estado-actual.md](docs/bitacora/estado-actual.md);
resumen de la noche para el dueño: [docs/bitacora/informe-noche-2026-09-25.md](docs/bitacora/informe-noche-2026-09-25.md).

Toda cifra de este README cita su fuente: un archivo de [`docs/evidencia/`](docs/evidencia/) o un ID de la
bitácora (`H-NNN` = hallazgo en [hallazgos.md](docs/bitacora/hallazgos.md), `D-NNN` = decisión en
[decisiones.md](docs/bitacora/decisiones.md)).

---

## Qué hace el motor (v2)

Dos preguntas deciden si vale la pena vender un producto:

1. **¿Es el mismo producto?** El mismo artículo aparece como decenas de listados de proveedores distintos, con
   títulos, fotos y precios distintos. Hay que reunirlos (resolución de entidades sobre datos ruidosos).
2. **¿Está saturado?** Una vez reunidos, se cuentan los **proveedores distintos activos** que lo venden. La
   regla del dueño: ganador ⇔ S ≤ 2 proveedores reales.

El v1 respondía mal a las dos: sus «ganadores» eran sobre todo pares que el modelo no supo decidir y que
quedaban como clústeres de un listado, contaba listados en vez de proveedores y encadenaba productos distintos
con componentes conexas ([auditoría](docs/evidencia/2026-09-24-auditoria-pipeline.md), H-006…H-015). El v2 se
rediseñó alrededor de un hecho medido: **el error caro es el duplicado no encontrado**, porque fragmenta un
producto saturado en trozos que parecen ganadores (H-018, H-105).

```mermaid
flowchart LR
    A["Catálogo<br/>25,958 listados"] --> H["Higiene<br/>title_core · listing_kind"]
    H --> R["Recuperar<br/>kNN visual + título + pHash<br/>746,806 pares"]
    R --> E["Emparejar<br/>bandas aceptar / rechazar / gris"]
    E --> J["Escalar<br/>juez qwen3:8b en la zona gris"]
    J --> C["Agrupar<br/>average-linkage con vetos<br/>PRODUCT ⊆ FAMILY"]
    C --> W["Verificar<br/>proveedores distintos · P(S≤2) · S₉₀<br/>VERIFIED / PENDING / …"]
```

| Pieza | Qué hace | Detalle |
|---|---|---|
| **Higiene** | Limpia títulos (`title_clean`, `title_core`), marca no-productos («ENVIO PRIORITARIO», garantías, pruebas) y anula placeholders físicos. 54 de 25,958 listados no son productos ([higiene §2](docs/evidencia/2026-09-24-higiene.md), H-033). | [hygiene.md](docs/hygiene.md) |
| **Recuperar** | Une cinco carriles (kNN visual SigLIP, kNN de título MiniLM y bge-m3, `title_core` idéntico, pHash) con umbrales de recall. 746,806 pares candidatos; solo el 2.2 % de los productos queda sin candidato de otro proveedor (H-101). | [retrieval-v2.md](docs/retrieval-v2.md) |
| **Emparejar** | Bandas por par con los umbrales del estudio de similitud (visual ≥ 0.953 acepta; < 0.783 con título bajo rechaza; el resto es zona gris) (D-014, D-041). | [cluster-v2.md](docs/cluster-v2.md) |
| **Escalar** | El juez LLM local (`qwen3:8b`, prompt `pj-v2`) decide pares grises que tocan candidatos a ganador; un «distinto» sin conflicto concreto no rechaza (D-015, D-017). | [pair-judge.md](docs/pair-judge.md) |
| **Agrupar en dos niveles** | Average-linkage exacto con vetos (nunca componentes conexas) → clúster **PRODUCT** (mismo artículo; variantes juntas) dentro de una **FAMILY** (línea o concepto) (D-013, D-014). | [cluster-v2.md](docs/cluster-v2.md) |
| **Proveedores distintos** | Solo cuentan proveedores distintos con listados activos de tipo `PRODUCT` (D-035). | [hygiene.md](docs/hygiene.md) §4 |
| **P(S≤2) y verificación** | Modelo empírico-Bayes que propaga el error del clustering y los pares pendientes; cota S₉₀; selección por FDR bayesiana; estado `VERIFIED` / `PENDING` / `UNVERIFIED` / `REJECTED` por ganador. | [winners-v2.md](docs/winners-v2.md) |
| **Concepto** | Ficha por LLM (dominio de uso de 25, tipo, función, usuario, variantes) para separar por **función** (peluche térmico ≠ peluche de juguete ≠ peluche para perro). | [concept-v2.md](docs/concept-v2.md) |
| **Revisión humana** | Pantalla para etiquetar pares en segundos; las etiquetas entran al siguiente build como aristas o vetos y son la semilla del conjunto de evaluación. | [ui-v2.md](docs/ui-v2.md) |

### Resultados sobre los 26k listados

**Clustering, build `cv2.1`** ([evidencia de clustering](docs/evidencia/2026-09-25-cluster-v2.md)):

- De 701,545 pares entre proveedores, el 1.62 % se acepta, el 22.77 % queda en la zona gris y el 75.62 % se
  rechaza (H-060).
- 21,464 clústeres PRODUCT: 18,346 singletons, 2,583 con ≥ 2 proveedores y 649 con ≥ 3. Ningún clúster pasa de
  13 listados; con las mismas aristas, las componentes conexas del v1 habrían formado un grupo de 215 que mezcla
  cepillos, secadores, rizadores y planchas (H-062).
- Tiers: UNIQUE 18,881 · LOW 1,934 · MEDIUM 621 · HIGH 28. El 88 % UNIQUE **no** son ganadores: son productos
  cuyos posibles duplicados siguen en la zona gris (H-063).
- El juez (qwen3:8b, `pj-v2`) juzgó 235 pares en 45 min: 16 aceptados y 78 rechazados con veto; 17 listados
  cambiaron de tier (H-067). Juzgar toda la zona gris que toca candidatos costaría ≈ 477 h de GPU.

**Ganadores, build `cv2.1`** ([evidencia de ganadores](docs/evidencia/2026-09-25-winners-v2.md), H-070):

- La regla ingenua (≤ 2 proveedores) marcaría como ganador a 20,815 de 21,464 clústeres (97 %). El v2 deja
  **13,427 candidatos** (α = 0.10, FDR bayesiana esperada 0.042) y descarta 7,388 (35.5 %): 7,008 porque tienen
  parecidos sin resolver con un clúster que aportaría ≥ 2 proveedores, es decir, probables fragmentos de un
  producto saturado.
- Estado de los candidatos: 4,322 `VERIFIED` (con foto y todos sus parecidos de otros proveedores rechazados por
  las bandas), 6,628 `PENDING` (parecidos sin juzgar; su P(S≤2) ya descuenta ese riesgo) y 2,477 `UNVERIFIED`
  (sin foto). El juez marcó 3 clústeres `REJECTED`.
- **Lectura correcta de la lista:** mide la saturación **dentro de los 26k listados scrapeados** (π = 1). Si la
  foto cubriera solo una cuarta parte del catálogo de Dropi (π = 0.25, prior re-ajustado), no quedaría ningún
  candidato (H-078). Lo accionable es el **orden** (`rank`): verificar con el juez los 1,000 primeros `PENDING`
  cuesta 1,099 juicios, ≈ 3.5 h (H-079).
- Un candidato es un producto con poca competencia de **proveedores**, no un producto que se venda: no hay señal
  de demanda (H-075).

Arquitectura completa: [docs/architecture-v2.md](docs/architecture-v2.md).

---

## Inicio rápido

Guía paso a paso, con tiempos medidos y problemas conocidos: **[docs/runbook-v2.md](docs/runbook-v2.md)**.
Resumen (Windows, Python como `py`):

```bash
# 1) Configuración: copiar la plantilla y fijar al menos
#    MSE_DB_PORT=5434  POSTGRES_PORT=5434  POSTGRES_DB=mse_dev  POSTGRES_PASSWORD=mse_secret
#    IMAGE_CDN_BASE=https://d39ru7awumhhs2.cloudfront.net/  OLLAMA_BASE_URL=http://localhost:11434
#    DEMO_OPEN_API=1 (solo en local)
cp .env.example .env

# 2) Base de datos (PostgreSQL 17 + pgvector en docker, puerto del host ${MSE_DB_PORT})
docker compose up -d db
docker exec market-saturation-engine-db-1 createdb -U mse_admin mse_dev
py -m pip install -r requirements.txt
py manage.py migrate

# 3) Datos: el dataset de DropTools (26k) o un scrape nuevo (runbook §3)
DST_DB=mse_dev bash scripts/import_droptools_dataset.sh

# 4) Pipeline v2, en orden
py manage.py normalize_products
py manage.py compute_image_hashes
py manage.py embed_titles
py manage.py build_candidate_pairs --rebuild
py manage.py enrich_candidate_pairs --visual-max-img --phash
py manage.py build_clusters_v2 --build cv2.1-nj --no-judge
py manage.py build_clusters_v2 --build cv2.1 --judge-budget-minutes 45
py manage.py score_winners_v2 --build cv2.1
#    opcional (GPU): conceptos para el nivel FAMILY
py manage.py extract_concepts --only-missing --model qwen3:8b --max-minutes 60 --unload-others
py manage.py canonicalize_concepts
py manage.py propagate_concepts

# 5) API + UI
py manage.py runserver 0.0.0.0:8011              # así se verificó la UI; expone la API a la red local (H-137)
cd frontend && npm install && npm run dev      # http://localhost:5174/v2/ganadores
```

Modelos de Ollama: `qwen3:8b` (juez y concepto) y `bge-m3` (embeddings); opcionales `gemma3:4b` y `qwen2.5vl:7b`.
Tests: `py -m pytest -q`.

---

## API v2 y páginas de la UI

Todo bajo `/api/v2/` (paquete `saturation_engine/views/v2/`), solo lectura salvo las etiquetas, con permiso
`IsAdminRole` (`DEMO_OPEN_API=1` lo abre en local) y un build a la vez (`?build=`; por defecto el build publicado con
`py manage.py publish_build`, D-170). Detalle de parámetros y respuestas: [docs/ui-v2.md](docs/ui-v2.md).

| Método y ruta | Devuelve |
|---|---|
| `GET /api/v2/overview/` | conteos: listados vendibles, proveedores, clústeres por nivel, tiers, ganadores por estado, builds, cobertura de concepto, pares, juicios, etiquetas |
| `GET /api/v2/winners/` | tarjetas de ganadores (filtros `status`, `tier`, `dominio`, `q`, `min_p`, `candidate`; orden `score`, `p_low`, `rank`…) |
| `GET /api/v2/clusters/{id}/` | detalle de un clúster PRODUCT o FAMILY: miembros con método de unión, evidencia, posibles duplicados fuera del clúster, bitácora de verificación |
| `GET /api/v2/families/` | familias con sus clústeres PRODUCT |
| `GET /api/v2/review/pairs/` | cola de pares para etiquetar (`strategy` = `gray` · `winners` · `random`) |
| `POST /api/v2/review/pairs/` | guarda una etiqueta humana (JSON: `pid_a`, `pid_b`, `label`, `notes?`, `labeled_by?`, `origin?`) |
| `GET /api/v2/review/stats/` | conteos de etiquetas por tipo, cola y autor |

| Página (UI en español) | Ruta | Para qué |
|---|---|---|
| Resumen v2 | `/overview` (fila superior) | salud del build activo: clústeres, ganadores por estado, pares, juicios, etiquetas |
| Ganadores v2 | `/v2/ganadores` | lista de ganadores con proveedores distintos, P(S≤2), S₉₀, estado y margen; clic → detalle |
| Detalle del clúster | panel lateral | miembros, familia, señales, veredictos, **posibles duplicados fuera del clúster**, bitácora de verificación |
| Familias | `/v2/familias` | familia → clústeres producto → listados |
| Revisión de pares | `/v2/revision` | dos productos lado a lado; teclas 1 mismo · 2 variante · 3 distinto · 4 no sé |

La API y la UI v1 (`/api/gold-mine/`, `/gold-mine`, `/lab`…) siguen funcionando, pero leen las tablas del v1.

---

## Honestidad: qué está verificado y qué no

### Verificado con evidencia

| Afirmación | Evidencia |
|---|---|
| 25,958 listados reales de Dropi de 3,574 proveedores, importados a `mse_dev` | [import](docs/evidencia/2026-09-24-import-droptools.txt), H-004 |
| Higiene h1 aplicada a todos; 54 no-productos revisados uno a uno | [higiene](docs/evidencia/2026-09-24-higiene.md) §2–§3 |
| La señal visual separa bien (AUC 0.975); el vector de texto v1 no (0.747, por el HTML); las componentes conexas encadenan hasta 2,039 productos y el average-linkage lo acota | [estudio de similitud](docs/evidencia/2026-09-24-similarity-study.md), H-041, H-043, H-046, H-047 |
| 62,120 de 63,700 imágenes con hash perceptual; 939 pares de misma foto entre proveedores tras filtrar genéricas | [hashes](docs/evidencia/2026-09-24-image-hashes.md), H-080, H-082 |
| 746,806 pares candidatos; 1 de cada 3 productos «únicos por título» con embedding visual tiene un gemelo visual ≥ 0.90 de otro proveedor | [recuperación](docs/evidencia/2026-09-25-retrieval-v2.md), H-101, H-105 |
| El juez devuelve JSON válido en el benchmark (0 inválidos en 359 veredictos; en modo lista hubo truncados, corregido en H-065) (0 inválidos en 359 juicios) y su costo está medido | [benchmark del juez](docs/evidencia/2026-09-24-judge-benchmark.md), H-090, H-096 |
| El extractor de concepto separa por función en la muestra (dominio correcto 87 % estricto / 93 % aceptable en 60 productos) | [concepto](docs/evidencia/2026-09-24-concept-v2.md), H-050 |
| API y UI v2 responden y se ven como se describe | [UI v2](docs/evidencia/2026-09-25-ui-v2.md) §3–§4 |
| 15 defectos de la revisión de código corregidos, cada uno con una prueba que fallaba antes (458 tests en verde tras la revisión; 703 en la rama de ganadores tras fusionar `desarrollo`) | [revisión 1](docs/evidencia/2026-09-25-code-review-1.md), [cronología](docs/bitacora/cronologia.md) 03:00 |
| Clústeres v2 sin encadenamiento (máximo 13 listados; 0 discrepancias en el conteo de proveedores distintos, verificado en SQL) y ganadores con P(S≤2), FDR y estado de verificación | [clustering](docs/evidencia/2026-09-25-cluster-v2.md) §0, §3, §9 · [ganadores](docs/evidencia/2026-09-25-winners-v2.md) §0, §5, §7 |

### Qué no está verificado y límites conocidos

- **Sin acceso a Dropi en esta sesión.** El entorno bloqueó el uso de las credenciales (H-019, D-008): no hubo
  scrape nuevo ni sonda de búsqueda en Dropi. Todo P(S≤2) describe la saturación **dentro de los 26k listados
  scrapeados** (2026-05-18 → 2026-06-02, H-004); la cobertura real del catálogo es desconocida y una muestra no
  puede certificar un ganador (H-017). Cómo destrabarlo: [runbook §3](docs/runbook-v2.md#3-refrescar-los-datos-tras-correr-el-scraper-de-droptools).
- **Sin gold set humano todavía.** Los umbrales vienen de etiquetas gratuitas (título idéntico, misma foto,
  mismo proveedor) y del juez, no de etiquetas humanas (D-014, H-144). El acuerdo del juez con humanos no se ha
  medido; entre modelos es κ = 0.53 (H-094).
- **El juez tiene recall limitado.** Con `pj-v2`, qwen3:8b solo dice «mismo» en el 70 % de los pares con título
  idéntico entre proveedores (objetivo ≥ 90 %) y en el 40 % de la banda visual ≥ 0.95 (D-088). Por eso un
  «distinto» sin conflicto concreto no rechaza (D-015). gemma3:4b quedó fuera (H-091) y la visión no aportó con
  `pj-v1` (H-097).
- **La zona gris no se juzga entera.** Hay más de 100,000 pares grises entre proveedores (121,034 en el estudio de
  similitud, H-044; 111,761 con `visual_cos` ∈ [0.80, 0.95), H-111) y el juez local cuesta 3.71 GPU·h por 1,000 pares (H-096); la pasada se limita a los pares que tocan candidatos a
  ganador (D-015, D-016). Lo no juzgado se refleja como `PENDING` y baja P(S≤2).
- **Cobertura de concepto parcial.** La extracción completa cuesta ≈ 15.1 h de GPU dedicada con qwen3:8b (H-058);
  esta noche se priorizaron los candidatos a ganador (D-016). Sin concepto, el nivel FAMILY se forma por
  similitud de título. La precisión del concepto se midió contra un oro del propio agente, que el dueño no ha
  validado, y la muestra también sirvió para ajustar el prompt (H-059).
- **Un cuarto del catálogo no tiene embedding visual** (6,551 productos, H-036) y el título solo recupera ≈ 0.4–0.6
  de los duplicados (H-102): esos productos salen `UNVERIFIED`.
- **Proveedor distinto ≠ negocio distinto.** Hay cuentas del mismo negocio (H-037); no se deduplican.
- **Sin señal de demanda.** El orden de los ganadores usa margen y stock, no ventas ([winners-v2.md](docs/winners-v2.md) §5).
- **Operación:** la publicación de builds no es atómica (H-135, D-125 propuesta); el modo demo abre la API a la red
  local (H-137); el arranque desde un clon limpio no se probó de principio a fin (H-142).

---

## Capturas

### Pipeline v2 (UI v2 sobre el build `demo`)

Capturas de la verificación de la UI v2 (Playwright, 1280×900). Muestran el build de demostración: productos
reales, pero P(S≤2), S₉₀ y la bitácora son **ilustrativos** (D-119). Puntuados con el modelo real, esos
«ganadores» del demo resultan ser productos saturados (0 de 8 pasan a candidato, H-077). Las capturas con el build
real `cv2.1` están en `docs/evidencia/ui-v2/real-*.png` (fusionadas a las 03:39; la UI muestra ahora el build `cv2.2`).

| Ganadores v2 | Detalle del clúster |
|---|---|
| ![Ganadores v2](docs/evidencia/ui-v2/2-ganadores-v2.png) | ![Detalle del clúster](docs/evidencia/ui-v2/3-detalle-cluster.png) |
| **Revisión de pares** | **Familias** |
| ![Revisión de pares](docs/evidencia/ui-v2/6-revision-pares.png) | ![Familias](docs/evidencia/ui-v2/5-familias.png) |

### Pipeline v1 (histórico)

Capturas del v1 sobre el seed de ~3,000 productos. **Las cifras que muestran no son fiables**: la auditoría
encontró que la mayoría de esos «ganadores» eran pares indecisos guardados como clústeres de un listado (H-006) y
que los competidores se contaban por listados (H-011).

**Overview (v1):** métricas del pipeline calculadas en vivo desde la BD.

![Overview v1](docs/screenshots/mse-01-overview.png)

**Gold Mine (v1):** conceptos ordenados por `winner_score` = baja saturación × margen.

![Gold Mine v1](docs/screenshots/mse-02-goldmine.png)

**Match Lab (v1):** revisión humana de pares dudosos del Decider.

![Match Lab v1](docs/screenshots/mse-03-matchlab.png)

---

## Índice de documentación

| Documento | Qué contiene |
|---|---|
| **Pipeline v2 (vigente)** | |
| [docs/architecture-v2.md](docs/architecture-v2.md) | componentes, flujo de datos, tablas, `build_version`, cadena de migraciones, modelos y GPU |
| [docs/runbook-v2.md](docs/runbook-v2.md) | del clon limpio a la lista de ganadores, refresco de datos, etiquetado, juez, problemas conocidos |
| [docs/hygiene.md](docs/hygiene.md) | fase 0: `title_clean`, `title_core`, `listing_kind`, físico normalizado |
| [docs/image-hashes.md](docs/image-hashes.md) | fase 0c: pHash/dHash/aHash y filtros de fotos genéricas |
| [docs/retrieval-v2.md](docs/retrieval-v2.md) | fase 2: embeddings de título y pares candidatos |
| [docs/pair-judge.md](docs/pair-judge.md) | fase 0d: juez LLM/VLM, prompts `pj-v1`/`pj-v2`, caché |
| [docs/concept-v2.md](docs/concept-v2.md) | fase 1: ficha de concepto, canonización y propagación |
| [docs/cluster-v2.md](docs/cluster-v2.md) | fase 3: bandas, juez, average-linkage, PRODUCT y FAMILY |
| [docs/winners-v2.md](docs/winners-v2.md) | fase 4: P(S≤2), S₉₀, FDR, verificación |
| [docs/ui-v2.md](docs/ui-v2.md) | fase 5: API y UI v2, colas de revisión, semántica de las etiquetas |
| **Investigación** | |
| [docs/research.md](docs/research.md) | resumen curado de las cuatro revisiones y bibliografía |
| [docs/research/01-product-matching-sota.md](docs/research/01-product-matching-sota.md) | product matching: estado del arte, Shopee, industria, LLM como juez |
| [docs/research/02-clustering-jerarquico-para-resolucion-de-entidades.md](docs/research/02-clustering-jerarquico-para-resolucion-de-entidades.md) | de pares a clústeres jerárquicos |
| [docs/research/03-clasificacion-y-entendimiento-de-concepto-de-producto.md](docs/research/03-clasificacion-y-entendimiento-de-concepto-de-producto.md) | concepto de producto con LLM locales |
| [docs/research/04-estadistica-de-saturacion-y-criterio-de-ganador.md](docs/research/04-estadistica-de-saturacion-y-criterio-de-ganador.md) | estadística de saturación y criterio de ganador |
| **Bitácora** | |
| [docs/bitacora/README.md](docs/bitacora/README.md) | cómo usar la bitácora, rangos de IDs, cómo continuar una sesión |
| [docs/bitacora/plan-v2.md](docs/bitacora/plan-v2.md) | plan maestro v2 |
| [docs/bitacora/estado-actual.md](docs/bitacora/estado-actual.md) | foto del estado del sistema |
| [docs/bitacora/informe-noche-2026-09-25.md](docs/bitacora/informe-noche-2026-09-25.md) | informe de la noche v2 para el dueño: resultados, bloqueos, qué revisar |
| [docs/bitacora/decisiones.md](docs/bitacora/decisiones.md) | decisiones D-NNN |
| [docs/bitacora/hallazgos.md](docs/bitacora/hallazgos.md) | hallazgos H-NNN |
| [docs/bitacora/cronologia.md](docs/bitacora/cronologia.md) | línea de tiempo |
| **Evidencia** | |
| [auditoría del pipeline v1](docs/evidencia/2026-09-24-auditoria-pipeline.md) | por qué se rehízo el pipeline |
| [importación del dataset](docs/evidencia/2026-09-24-import-droptools.txt) · [login y scraper de DropTools](docs/evidencia/2026-09-24-droptools-login-scraper.md) | datos de partida y cómo scrapea DropTools |
| [reporte del dataset](docs/evidencia/2026-09-24-dataset-report.md) · [higiene](docs/evidencia/2026-09-24-higiene.md) | fase 0 |
| [estudio de similitud](docs/evidencia/2026-09-24-similarity-study.md) | fase 0b: umbrales, zona gris, encadenamiento |
| [hashes de imagen](docs/evidencia/2026-09-24-image-hashes.md) | fase 0c |
| [benchmark del juez](docs/evidencia/2026-09-24-judge-benchmark.md) | fase 0d |
| [concepto v2](docs/evidencia/2026-09-24-concept-v2.md) | fase 1 |
| [recuperación v2](docs/evidencia/2026-09-25-retrieval-v2.md) | fase 2 |
| [clustering v2](docs/evidencia/2026-09-25-cluster-v2.md) | fase 3 |
| [ganadores v2](docs/evidencia/2026-09-25-winners-v2.md) | fase 4 |
| [UI v2](docs/evidencia/2026-09-25-ui-v2.md) | fase 5 |
| [revisión de código 1](docs/evidencia/2026-09-25-code-review-1.md) | 20 hallazgos, 15 corregidos |
| **Pipeline v1 (histórico)** | |
| [docs/architecture.md](docs/architecture.md) | arquitectura v1 |
| [docs/data-flow.md](docs/data-flow.md) | recorrido de un producto en el v1 |
| [docs/saturation-detection.md](docs/saturation-detection.md) | `winner_score` y `market_opportunity_score` del v1 |
| [docs/the-decider.md](docs/the-decider.md) | el Decider LightGBM del v1 |
| **Otros** | |
| [docs/scraping-technique.md](docs/scraping-technique.md) | técnica de ingesta: capturar la API JSON, no el HTML |
| [docs/tech-stack.md](docs/tech-stack.md) | tecnologías del proyecto (escrito para el v1) |

---

## Estructura del repositorio

```
saturation_engine/
├── models/                 # v1 + v2: clustering_v2.py, retrieval.py, judge.py, concept.py, image_hash.py
├── services/               # higiene, hashes, retrieval, juez (pair_judge, ollama_llm), concepto,
│   ├── clustering_v2/      #   clustering v2 (bandas, árbitro, aglomerativo, familias)
│   └── winners_v2/         #   ganadores v2 (estadística, evidencia, puntuación)
├── management/commands/    # normalize_products, compute_image_hashes, embed_titles, build_candidate_pairs,
│                           # enrich_candidate_pairs, extract_concepts, canonicalize_concepts, propagate_concepts,
│                           # build_clusters_v2, score_winners_v2, seed_v2_demo, unified_product_winner (v1)…
├── views/v2/               # API v2 (/api/v2/)
├── workers/                # etapas v1: loader, vectorizer, classifier, clusterizer, scorers
└── migrations/             # 0001 … 0022 (ver docs/architecture-v2.md §6)
frontend/src/views/v2/      # UI v2 en español
scripts/                    # reportes de evidencia, benchmark del juez, importación del dataset
tests/                      # pytest + pytest-django
docs/                       # documentación, bitácora, evidencia, investigación
```

## Stack

Python + Django 5 + DRF · PostgreSQL 17 + `pgvector` · SigLIP so400m (visual) · MiniLM-L12 y bge-m3 (título) ·
`imagehash` · Ollama local con qwen3:8b (juez y concepto), gemma3:4b y qwen2.5vl:7b (opcionales) · numpy
(kNN exacto) · React + Vite. Todo corre en local, sin APIs en la nube. Detalle del stack v1:
[docs/tech-stack.md](docs/tech-stack.md).

## Alcance

El adaptador del marketplace, las credenciales y el flujo de login **no** están en el repositorio (D-003); los
datos vienen del scraper de DropTools, que el dueño ejecuta aparte. El paquete `_compat/` marca dónde se enchufa
una aplicación anfitriona (auth, lock de orquestación).

## Licencia

[MIT](LICENSE)
