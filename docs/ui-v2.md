# UI/API v2 (fase 5 del plan v2)

La API y la interfaz v2 exponen los resultados del pipeline v2 —clústeres en dos niveles, saturación medida en
**proveedores distintos**, ganadores con **incertidumbre explícita** y **estado de verificación**— y le dan al dueño
una pantalla rápida para **etiquetar pares** de listados, que son la semilla del conjunto de evaluación.

- Contrato de datos: `saturation_engine/models/clustering_v2.py` (D-013): `ClusterV2` (FAMILY ⊇ PRODUCT),
  `ClusterMembershipV2`, `WinnerV2`, `PairLabel`.
- Código: `saturation_engine/views/v2/` (API), `frontend/src/views/v2/` (UI), `saturation_engine/management/commands/seed_v2_demo.py`.
- Tests: `tests/test_api_v2.py` (33 casos, pytest + DRF `APITestCase`).
- Evidencia: [`docs/evidencia/2026-09-25-ui-v2.md`](evidencia/2026-09-25-ui-v2.md).
- Decisiones D-110 … D-119 y hallazgos H-110 … H-119 en `docs/bitacora/`.

## Cómo levantarlo

```bash
py manage.py seed_v2_demo            # opcional: build de demostración (build_version='demo')
py manage.py runserver 0.0.0.0:8011  # API
cd frontend && npm run dev           # UI en http://localhost:5174 (proxy /api → 8011)
```

`py manage.py seed_v2_demo --clear` borra el demo y **solo** el demo (filas con `build_version='demo'`).

## Principios de la API

1. **Un build a la vez.** Todas las tablas v2 llevan `build_version`. Por defecto se muestra el build más reciente
   que **no** sea `demo`; el demo solo aparece si no hay otro (D-111). Cualquier endpoint acepta `?build=<versión>`.
   Los ganadores se filtran por el build **de su clúster**, no por `WinnerV2.build_version` (D-117).
2. **Tablas opcionales sin romper nada.** `candidate_pairs`, `pair_judgments`, `product_concepts` y `concepts` las
   producen otras ramas. Se leen con SQL crudo tras comprobar `to_regclass(...)` y las columnas en
   `information_schema` en **cada** petición (aparecen mientras el servidor corre). Si faltan, los campos salen
   `null`/vacíos y un bloque `available` lo dice (D-112).
3. **Solo lectura, salvo etiquetas.** El único POST crea/actualiza `PairLabel` con `source=HUMAN`.
4. **Permisos:** `IsAdminRole` en todo `/api/v2/` (superficie del dueño; `DEMO_OPEN_API=1` la abre en local) (D-110).
   Con una sesión de Django (p. ej. tras entrar a `/admin`) DRF exige CSRF: la UI envía `X-CSRFToken` (cookie
   `csrftoken`) y `CSRF_TRUSTED_ORIGINS` incluye los orígenes de Vite 5173/5174 (H-134).
5. **Paginación:** 24 por página (`?page=`, `?page_size=` hasta 96). Respuesta: `count, page, num_pages, page_size,
   next, previous, build_version, ordering, results`.
6. **Errores de parámetros → 400** con un mensaje por parámetro (`{"status": "Valores inválidos …"}`).

## Endpoints

| Método y ruta | Qué devuelve |
|---|---|
| `GET /api/v2/overview/` | Conteos: listados y vendibles, proveedores, clústeres por nivel, distribución de tiers (nivel PRODUCT), ganadores por estado, builds, dominios, cobertura de concepto, pares candidatos, juicios, etiquetas |
| `GET /api/v2/winners/` | Tarjetas de ganadores (paginadas) |
| `GET /api/v2/clusters/{id}/` | Detalle de un clúster PRODUCT o FAMILY con miembros, padre/hijos, ganador y evidencia |
| `GET /api/v2/families/` | Familias con el resumen de sus clústeres PRODUCT (paginadas) |
| `GET /api/v2/review/pairs/` | Cola de pares para etiquetar |
| `POST /api/v2/review/pairs/` | Guarda una etiqueta humana |
| `GET /api/v2/review/stats/` | Conteos de etiquetas |

### `GET /api/v2/winners/`
Parámetros: `status` (UNVERIFIED, PENDING, VERIFIED, REJECTED; admite lista separada por comas),
`tier` (UNIQUE, LOW, MEDIUM, HIGH, SATURATED, NONE; si `competition_tier` es nulo se deriva de `n_suppliers` con los
cortes de `services/saturation_metrics.py`), `dominio`, `q` (título canónico, `title_core` del representante sin
acentos, `concept_key` y `concepts.nombre_canonico`), `min_p` (0–1, sobre P(S≤2)), `candidate=1|0`,
`ordering` = `score` (defecto) · `p_low` · `rank` · `suppliers` · `margin` · `price` (prefijo `-` invierte), `build`.

Cada tarjeta: `winner_id, cluster_id, canonical_title, image, n_suppliers, n_suppliers_verified, competition_tier,
p_low_saturation, s_upper90, verification_status, price_min, price_median, price_max, margin_est, winner_score, rank,
is_candidate, dominio_uso, concept_key, concept_name, n_listings, supplier_names (≤3), family_id, family_title,
build_version`.

`margin_est` se interpreta como **fracción** (0.35 = 35 %); la UI tolera porcentajes (D-118).

### `GET /api/v2/clusters/{id}/`
Campos de resumen + `coherence_mean/min`, `representative_product_id`, `parent` (si es PRODUCT), `children` y
`n_children` (si es FAMILY), `members` (hasta 300: producto, proveedor, precio, imagen, galería ≤3, `join_method`,
`join_confidence`), `winner_detail` (incluye `breakdown` y `verification_log`) y `evidence`:

- `pair_signals`: señales de `candidate_pairs` entre miembros (visual, título MiniLM/BGE, pHash, razón de precio, carriles).
- `judgments`: veredictos del juez (`pair_judgments`) entre miembros.
- `labels`: etiquetas humanas/LLM entre miembros.
- `outside_candidates` (solo PRODUCT): los 12 productos **activos y vendibles de otros proveedores fuera del clúster** (H-127) más parecidos a
  algún miembro, uno por producto, con su clúster actual. Son los posibles duplicados no encontrados: el error caro de
  un ganador (plan v2, principio 1).
- `available`: si existen `candidate_pairs` y `pair_judgments`.

### `GET /api/v2/families/`
Parámetros: `q` (familia o cualquiera de sus productos), `dominio`, `ordering` = `products` · `suppliers` ·
`winners` · `title`, `build`. Cada familia: `n_products` (clústeres PRODUCT hijos), `total_suppliers` (proveedores
distintos activos vendibles entre todos sus listados), `n_listings`, `winners_inside`, `candidates_inside`, rango de
precio y `children` (hasta 50, ganadores primero).

### `GET /api/v2/review/pairs/`
Parámetros: `strategy` = `gray` (defecto) · `winners` · `random`; `limit` (1–100, defecto 20); `skip` (pares ya
vistos en la sesión, `a-b,c-d`, hasta 500); `vmin`/`vmax` (banda de `gray`, defecto [0.80, 0.95)); `build`.

| Estrategia | Pares | Orden |
|---|---|---|
| `gray` | `candidate_pairs` entre proveedores distintos con `visual_cos` ∈ [0.80, 0.95) | pseudoaleatorio estable (`md5` del par): recargar muestra el mismo siguiente par |
| `winners` | pares que tocan clústeres ganadores: ¾ vecinos **fuera** del clúster (¿duplicado no encontrado?) por similitud descendente, ≥¼ pares **dentro** (¿la fusión es correcta?) | fuerza de la señal / prioridad del ganador |
| `random` | cualquier par candidato entre proveedores distintos | aleatorio (`TABLESAMPLE` + respaldo) |
| sin `candidate_pairs`, o la tabla está vacía | pares con `title_core` idéntico entre proveedores (`winners` conserva los pares internos) | `fallback: true` y `note` |

Siempre se excluyen pares con etiqueta humana, pares del mismo proveedor y listados no vendibles. Cada par trae los
dos productos (título, precio, proveedor, imagen principal, galería ≤3, `title_core`), `signals`, `judgments`,
`origin` (cola de la que salió) y `context` (clúster de cada lado, si comparten clúster, ganador involucrado).

### `POST /api/v2/review/pairs/`
Cuerpo JSON (`Content-Type: application/json`; un formulario urlencoded/multipart → **415**, H-122):
`{pid_a, pid_b, label: SAME|VARIANT|DIFFERENT|UNSURE, notes?, labeled_by?, origin?}`.

- Los ids se normalizan (`pid_a < pid_b`); `pid_a == pid_b`, productos inexistentes, etiquetas desconocidas o
  `labeled_by` > 128 caracteres → **400**.
- `labeled_by` por defecto `"dueño"` (con NULL la restricción única no deduplica en PostgreSQL) (D-114).
- Misma persona + mismo par → **actualiza** (200, `created: false`); nuevo → **201**.
- `origin` (p. ej. `candidate_pairs:gray`) se guarda en la columna `PairLabel.origin` (migración 0011; la
  `0016_review_backfill_label_origin`, que en la revisión se llamaba 0014 (H-141), rellena las etiquetas anteriores
  desde `notes`) y, por compatibilidad, también como prefijo `[origen=…]` de
  `notes` (D-116, H-123). Reetiquetar sin `origin` conserva la cola original. `review/stats` lee la columna y, si
  está vacía, el prefijo.

### `GET /api/v2/review/stats/`
`total, human, by_label, by_source, by_labeled_by, by_origin, eval_ready (SAME+VARIANT+DIFFERENT), positives,
negatives, last_labeled_at`.

## Páginas (menú «v2»)

| Ruta | Página | Qué permite |
|---|---|---|
| `/overview` | **Resumen v2** (fila nueva arriba) | listados vendibles, clústeres producto/familias, ganadores por estado, cobertura de concepto, pares candidatos/juicios/etiquetas, barra de tiers, build activo |
| `/v2/ganadores` | **Ganadores v2** | tarjetas con imagen, tier, «N proveedores» + estado (verificado / sin verificar / pendiente / rechazado), barra P(S≤2) con S₉₀, rango de precio, margen, dominio/concepto; filtros estado/competencia/dominio/búsqueda/solo candidatos; orden puntaje/P(S≤2)/rank/…; clic → panel de detalle |
| (panel) | **Detalle del clúster** | miembros con método de unión, familia padre / productos hijos navegables, posibles duplicados fuera del clúster, señales y veredictos entre miembros, etiquetas, bitácora de verificación, desglose del puntaje |
| `/v2/familias` | **Familias** | lista desplegable familia → clústeres producto → listados (miniatura, proveedor, precio, `join_method`) |
| `/v2/revision` | **Revisión de pares** | dos productos lado a lado (imagen grande + galería), señales y veredictos del juez; teclas **1** mismo · **2** variante · **3** distinto · **4** no sé · **→** siguiente; selector de estrategia, contador de sesión y totales, nota opcional |

La barra de acciones de la revisión es fija abajo y todo cabe en 1280×900. Los atajos no actúan mientras se escribe
en un campo ni se repiten al mantener la tecla (H-133). La cola precarga las imágenes de los dos pares siguientes y pide más pares cuando quedan ≤3, enviando
los ya vistos en `skip`. El nombre del etiquetador y la estrategia se recuerdan en `localStorage`. Si el POST falla,
el par vuelve al frente de la cola y se avisa.

## Cómo las etiquetas alimentan el conjunto de evaluación

Cada etiqueta es una fila de `pair_labels` (`source='HUMAN'`, `labeled_by`, `origin`, `notes` con `[origen=…]`).

| Etiqueta | Significado | Uso en evaluación |
|---|---|---|
| `SAME` | mismo artículo físico | positivo a nivel PRODUCT |
| `VARIANT` | mismo artículo en otra variante (color, talla, personaje, cantidad) | positivo a nivel PRODUCT (las variantes van en el mismo clúster PRODUCT, D-013) y marca de variante |
| `DIFFERENT` | artículos distintos | negativo |
| `UNSURE` | no se puede decidir | se excluye de las métricas; señala pares que necesitan más evidencia |

Usos previstos (fase 6 del plan):
1. **Calibrar umbrales y bandas** del emparejamiento (aceptar / rechazar / escalar al juez) con pares de la cola
   `random` —muestra sin sesgo— y afinar la zona gris con la cola `gray`.
2. **Medir al juez LLM/VLM**: acuerdo entre `pair_judgments` y las etiquetas humanas en los mismos pares.
3. **B-cubed / precisión y recall de pares** de los clústeres v2: un par `SAME/VARIANT` separado en dos clústeres
   es un duplicado no encontrado; un par `DIFFERENT` dentro del mismo clúster es una fusión errónea.
4. **Verificar ganadores**: la cola `winners` pone primero los vecinos de otros proveedores más parecidos a cada
   ganador; un `SAME` ahí sube el número real de proveedores y puede tumbar el ganador.

Las métricas deben ponderar por la cola de origen (`by_origin`): los pares `gray` y `winners` están sesgados hacia
casos difíciles, los `random` estiman la tasa real.

## Build de demostración (`seed_v2_demo`)

Mientras el clusterizador v2 no publica su build, `seed_v2_demo` crea con **productos reales** 6 familias, 15
clústeres PRODUCT (cada uno un grupo exacto de `title_core` entre proveedores), 45 membresías PRODUCT + 45 FAMILY
(`PROPAGATED`) y 8 ganadores con estados mixtos. El método de unión sale de señales reales cuando existen (`PHASH`
si pHash ≤ 4, `AUTO_ACCEPT` si visual ≥ 0.95, `JUDGE_TEXT` si el juez dijo «mismo», si no `TITLE_EXACT`;
`SINGLETON` para clústeres de un listado). P(S≤2), S₉₀, el puntaje y la bitácora son **ilustrativos** (marcados
`"demo": true`); la bitácora cita vecinos reales de `candidate_pairs`. La UI muestra un aviso cuando el build activo
es el demo.

## Limitaciones conocidas
- ~~`PairLabel` no tiene columna de origen ni `updated_at`~~: resuelto por la migración 0011 y la revisión
  (H-123): la API llena `origin`.
- `outside_candidates` y la cola `winners` dependen de `candidate_pairs`; sin esa tabla solo se usan `title_core` idénticos.
- La banda `gray` usa `visual_cos`; los pares sin embedding visual (≈36 % de `candidate_pairs`) nunca entran en ella (H-112).
- La API no expone todavía las tarjetas de concepto de `product_concepts` por producto (solo la cobertura).
