# UI/API v2 (fase 5 del plan v2)

La API y la interfaz v2 exponen los resultados del pipeline v2 —clústeres en dos niveles, saturación medida en
**proveedores distintos**, ganadores con **incertidumbre explícita** y **estado de verificación**— y le dan al dueño
una pantalla rápida para **etiquetar pares** de listados, que son la semilla del conjunto de evaluación.

- Contrato de datos: `saturation_engine/models/clustering_v2.py` (D-013): `ClusterV2` (FAMILY ⊇ PRODUCT),
  `ClusterMembershipV2`, `WinnerV2`, `PairLabel`.
- Código: `saturation_engine/views/v2/` (API), `frontend/src/views/v2/` (UI), `saturation_engine/management/commands/seed_v2_demo.py`.
- Tests: `tests/test_api_v2.py` (pytest + DRF `APITestCase`).
- Evidencia: [`docs/evidencia/2026-09-25-ui-v2.md`](evidencia/2026-09-25-ui-v2.md) (demo),
  [`2026-09-25-ui-v2-datos-reales.md`](evidencia/2026-09-25-ui-v2-datos-reales.md) (QA sobre `cv2.1`, H-150…H-154) y
  [`2026-09-25-ui-v2-fixes.md`](evidencia/2026-09-25-ui-v2-fixes.md) (correcciones, D-150…D-154).
- Decisiones D-110 … D-119 y D-150 … D-154, hallazgos H-110 … H-119 y H-150 … H-154 en `docs/bitacora/`.

## Ganador, candidato y clúster (D-151)

`score_winners_v2` escribe una fila `WinnerV2` por **cada** clúster PRODUCT del build (21,464 en `cv2.1`). Esa fila
es la **puntuación** del clúster, no un ganador. Un **ganador** es un **candidato**: `is_candidate = true`, el
clúster pasó la selección por FDR bayesiana (13,427 en `cv2.1`, `docs/winners-v2.md` §4) y tiene `rank`. El resto
son **clústeres** con su nivel de competencia (Único, Baja, Media…) y, si tienen ≤ 2 proveedores, su estado de
verificación. En la UI:

- solo los candidatos llevan la insignia violeta **«candidato #rank»**;
- el estado (verificado, pendiente…) se muestra a candidatos y a clústeres de ≤ 2 proveedores; un clúster de 3 o más
  proveedores no es elegible y muestra solo su nivel;
- «Ganadores v2» lista por defecto solo candidatos; «ver todos los clústeres» muestra todas las filas puntuadas.

## Cómo levantarlo

```bash
py manage.py seed_v2_demo            # opcional: build de demostración (build_version='demo')
py manage.py runserver 0.0.0.0:8011  # API
cd frontend && npm run dev           # UI en http://localhost:5174 (proxy /api → 8011)
```

`py manage.py seed_v2_demo --clear` borra el demo y **solo** el demo (filas con `build_version='demo'`).

## Principios de la API

1. **Un build a la vez.** Todas las tablas v2 llevan `build_version`. Por defecto se muestra el build
   **publicado** en `build_registry` (`py manage.py publish_build --build <b>`, D-170). Si no hay ninguno, el build
   `ready` (o sin registro) más reciente **con ganadores**; después, el más reciente sin ganadores; el demo solo si
   no hay otro. Un build `building` (se está escribiendo) o `failed` **nunca** es el de por defecto (H-135, H-149).
   Reemplaza la regla «el más reciente» de D-111. Cualquier endpoint acepta `?build=<versión>`.
   Los ganadores se filtran por el build **de su clúster**, no por `WinnerV2.build_version` (D-117).
2. **Tablas opcionales sin romper nada.** `candidate_pairs`, `pair_judgments`, `product_concepts` y `concepts` las
   producen otras ramas. Se leen con SQL crudo tras comprobar `to_regclass(...)` y las columnas en
   `information_schema` en **cada** petición (aparecen mientras el servidor corre). Si faltan, los campos salen
   `null`/vacíos y un bloque `available` lo dice (D-112).
3. **Solo lectura, salvo etiquetas.** El único POST crea/actualiza `PairLabel` con `source=HUMAN`. Las etiquetas
   de Claude (`source=CLAUDE`) no entran por la API sino por `scripts/import_claude_labels.py`.
4. **Permisos:** `IsAdminRole` en todo `/api/v2/` (superficie del dueño; `DEMO_OPEN_API=1` la abre en local) (D-110).
   Con una sesión de Django (p. ej. tras entrar a `/admin`) DRF exige CSRF: la UI envía `X-CSRFToken` (cookie
   `csrftoken`) y `CSRF_TRUSTED_ORIGINS` incluye los orígenes de Vite 5173/5174 (H-134).
5. **Paginación:** 24 por página (`?page=`, `?page_size=` hasta 96). Respuesta: `count, page, num_pages, page_size,
   next, previous, build_version, ordering, results`.
6. **Errores de parámetros → 400** con un mensaje por parámetro (`{"status": "Valores inválidos …"}`).

## Endpoints

| Método y ruta | Qué devuelve |
|---|---|
| `GET /api/v2/overview/` | Conteos: listados y vendibles, proveedores, clústeres por nivel, distribución de tiers (nivel PRODUCT), `winners` (`total` y `by_status` = clústeres puntuados; `candidates` y `candidates_by_status` = ganadores), `build` (el build mostrado y su estado, ver abajo), `published_build`, `builds` (cada uno con `status`, `has_winners`, `published_at`), dominios (`n_winners` = candidatos), categorías de Dropi limpias (`categorias`, D-472 (b), misma forma que `dominios`), cobertura de concepto, pares candidatos, juicios, etiquetas (`labels = {total, human, claude}`: todas las filas de `pair_labels` y las de cada fuente de confianza, D-190) |
| `GET /api/v2/builds/` | El build por defecto (`current`), el publicado (`published`) y todos los builds con su estado; barato (≈ 40 ms), lo lee la cabecera de la UI |
| `GET /api/v2/winners/` | Tarjetas de ganadores (paginadas) |
| `GET /api/v2/clusters/{id}/` | Detalle de un clúster PRODUCT o FAMILY con miembros, padre/hijos, ganador y evidencia |
| `GET /api/v2/families/` | Familias con el resumen de sus clústeres PRODUCT (paginadas) |
| `GET /api/v2/review/pairs/` | Cola de pares para etiquetar |
| `POST /api/v2/review/pairs/` | Guarda una etiqueta humana |
| `GET /api/v2/review/stats/` | Conteos de etiquetas |

### `GET /api/v2/builds/` y el bloque `build` del overview (D-170)
`current` (y `build` en el overview) = `{build_version, selection, status, has_winners, published_at, finished_at,
winners_scored_at}`:

- `selection`: `published` · `latest_ready_with_winners` (no hay build publicado) · `latest_ready` (ni publicado ni
  con ganadores) · `demo` · `requested` (`?build=`) · `none`;
- `status`: `published` · `ready` · `building` · `failed` · `null` (build sin fila en `build_registry`: escrito antes
  de la migración 0022 o por código viejo; cuenta como `ready`).

Ejemplo real sobre `mse_dev` (2026-09-25 05:49, tras la migración 0022):
`{"current": {"build_version": "cv2.2", "selection": "published", "status": "published", …}, "published": "cv2.2"}`
([evidencia](evidencia/hardening-1/api-builds.json)).

### `GET /api/v2/winners/`
Parámetros: `status` (UNVERIFIED, PENDING, VERIFIED, REJECTED; admite lista separada por comas),
`tier` (UNIQUE, LOW, MEDIUM, HIGH, SATURATED, NONE; si `competition_tier` es nulo se deriva de `n_suppliers` con los
cortes de `services/saturation_metrics.py`), `dominio`, `q`, `min_p` (0–1, sobre P(S≤2)), `candidate=1|0`
(sin el parámetro, la API devuelve todos los clústeres puntuados; la UI envía `candidate=1` por defecto),
`basis` (`judge`, `scorer`, `claude`, `mixed`, `none`; lista separada por comas; ver abajo),
`deliverable=1|0` (compuerta de valor de ranking-v2, ver abajo; otro valor → 400),
`ordering` = `score` (defecto) · `p_low` · `rank` · `suppliers` · `margin` · `price` · `rank_v2` · `score_v2` (prefijo
`-` invierte), `build`.

Cada tarjeta: `winner_id, cluster_id, canonical_title, image, n_suppliers, n_suppliers_verified, competition_tier,
p_low_saturation, s_upper90, verification_status, verification_basis, n_pairs_claude, price_min, price_median, price_max, margin_est,
winner_score, rank, is_candidate, dominio_uso, category_primary, concept_key, concept_name, n_listings, supplier_names (≤3), family_id, family_title,
build_version, n_accounts, supplier_identity_version, is_deliverable, winner_score_v2, rank_v2, ranking_version,
gate_failed`. La página trae además `ranking_version` (la de las filas del build; `null` si no se ordenó con ranking-v2).
`category_primary` es la categoría de Dropi limpia del clúster (D-472 (b), ver más abajo); `dominio_uso` sigue siendo
la taxonomía LLM de concept-v2, sin relación una con otra.

**ranking-v2: compuerta de valor y orden (D-230…D-235, propuesta; [winners-v2.md §12](winners-v2.md)).** Con
`score_winners_v2 --ranking ranking-v2` (o `--ranking-only` sobre un build ya puntuado) cada candidato lleva
`is_deliverable` (pasa la compuerta: precio del proveedor ≥ 17,000 COP, margen relativo ≥ 0.20 con sugerido plausible,
stock > 0, título con ≥ 2 palabras informativas, foto válida, listado `PRODUCT`), `winner_score_v2` (orden
lexicográfico: banda de riesgo P(S≤2) > margen acotado > señales de producto establecido) y `rank_v2` (1…M entre los
entregables); `gate_failed` lista las reglas que lo excluyen (`precio_bajo`, `margen_bajo`, `margen_desconocido`,
`sin_stock`, `titulo_generico`, `sin_foto`, `listing_kind`). Los no candidatos llevan `is_deliverable = false`. En un
build no ordenado con ranking-v2 las cinco son `null`/`[]` y `?deliverable=1` devuelve 0 filas. `rank`, `winner_score`,
`is_candidate` y `verification_status` siguen siendo los de v1. `?deliverable=1&ordering=rank_v2` es la lista
«Entregables»; `ordering=rank_v2` pone al final las filas sin `rank_v2`.

**Identidades de proveedor (D-221, D-223).** Desde la migración 0023, `n_suppliers` cuenta **identidades** de proveedor
(cuentas de Dropi del mismo negocio agrupadas en `supplier_groups`, [supplier-identity.md](supplier-identity.md)) cuando
el build se hizo con ellas; `n_accounts` = cuentas distintas detrás (de `breakdown.n_accounts` del ganador o, si falta,
de `clusters_v2.n_accounts`) y `supplier_identity_version` = la versión (`sg-v1`). En builds anteriores a 0023 los dos
son `null` y `n_suppliers` son cuentas. La tarjeta muestra «1 proveedor (2 cuentas)» cuando hay más cuentas que
identidades. `supplier_names` sigue listando las cuentas.

`margin_est` se interpreta como **fracción** (0.35 = 35 %); la UI tolera porcentajes (D-118).
`n_suppliers_verified` es el del clusterizador o, si es nulo (casi siempre en `cv2.1`), el del paso `result` de
`verification_log` (VERIFIED/REJECTED) (D-154).

**Base de la verificación (`verification_basis`, D-149 (1), D-321).** Dice quién resolvió los pares dudosos entre
proveedores del clúster. Desde `wv2.4` la escribe `score_winners_v2` en `breakdown.verification_basis` con la fuente de
cada veredicto ([winners-v2.md §13](winners-v2.md)); en filas anteriores se deriva de `breakdown.pending`;
`verification_status` no cambia por ella:

| valor | regla | en `cv2.2` (candidatos VERIFIED) |
|---|---|---|
| `judge` | solo el juez (pares grises) o etiquetas humanas | 1 |
| `scorer` | solo el scorer calibrado (`SCORER_*`, D-147) en pares grises | 1,455 |
| `claude` | solo etiquetas CLAUDE (cualquier banda; la cola `verif`) — `wv2.4` | — |
| `mixed` | más de una de las anteriores | 0 |
| `none` | ninguna: no quedaba ningún par dudoso (las reglas rechazaron todos los parecidos) o nadie lo miró | 4,321 |

En filas anteriores a `wv2.4` las claves que faltan cuentan como 0 y `claude` no aparece. El filtro `?basis=` hace lo
mismo en SQL (la base guardada o, si falta, los conteos); se combina con `status=VERIFIED` para ver «verificado por el
scorer» o «verificado por Claude». `n_pairs_claude` = pares externos decididos por una etiqueta CLAUDE (`null` antes de
`wv2.4`). Base y conteo también están en `winner` de los resúmenes y en `winner_detail` de `/api/v2/clusters/{id}/`. La
UI muestra «verificado (juez)», «verificado (scorer)» (borde discontinuo ámbar: más débil que un veredicto del juez),
«verificado (Claude)», «verificado (varias fuentes)» o «verificado (sin pares dudosos)» (borde punteado), y la lista de
ganadores tiene el filtro «Resueltos por».

**Explorador por saturación (`sat-v1`, D-420…D-429, propuesta; [winners-v2.md §14](winners-v2.md)).** Con
`score_winners_v2 --explorer` (o `--explorer-only` sobre un build ya puntuado) cada clúster con 1 ≤ k ≤ 4 guarda
P(S ≤ m) para m = 1…4, la vista mínima que lo contiene y la compuerta de valor. **Sin `max_suppliers` nada cambia**
(test `test_saturation_explorer_filters_and_order`); los parámetros nuevos son:

| parámetro | qué hace |
|---|---|
| `max_suppliers` = 1…4 | vista «≤ m proveedores»: `sat_view_m ≤ m` (seleccionados por la FDR con P(S ≤ j), j ≤ m; la vista 2 contiene la lista del tester). Otro valor → 400 |
| `scope` = `view` (defecto) · `all` | `all`: todos los clústeres con explorador y k ≤ m, pasen o no la selección («incluir los inseguros») |
| `min_p` | con `max_suppliers` se aplica a P(S ≤ m); sin él, a P(S ≤ 2) como siempre |
| `deliverable` = 1 · 0 | con `max_suppliers`, la compuerta de valor del explorador (`gate_passed`, evaluada en todo k ≤ 4); sin él, `is_deliverable` de ranking-v2 |
| `suppliers` | k observado exacto (lista: `2,3`) |
| `min_margin`, `min_margin_pct` | margen por venta en COP (mediana de sugerido − venta) y relativo (0–1); también sin `max_suppliers` (las filas sin explorador quedan fuera). Sale del sugerido del proveedor, no verificado (D-472 (a)): la UI ya no lo aplica por defecto |
| `max_position` (0–1) | con la compuerta `ranking-v4`: posición de precio máxima entre productos parecidos de otros proveedores (`explorer_breakdown.gate.values.price_position`; 0 = el más barato); los clústeres sin parecidos comparables no tienen posición y quedan fuera (D-504) |
| `min_price`, `max_price` | precio del proveedor (mediana de los listados vendibles, COP) |
| `min_demand` | mínimo de dropshippers con inventario privado del producto |
| `ordering` | `score_m` (defecto con `max_suppliers`: banda de riesgo de P(S ≤ m) + `value_score`, la forma de `winner_score_v2`), `p_m` (P(S ≤ m)), `margin_abs`, `margin_pct`, `demand`, `cost` (costo ascendente) y `position` (posición de precio ascendente, sin posición al final; D-504); `score_m`/`p_m` sin `max_suppliers` → 400 |
| `explorer_counts=1` | añade al meta los conteos por m (la UI lo pide una vez para los chips) |

Cada tarjeta (y `winner_detail`) trae el bloque `explorer` (o `null`): `p_le` (`{"1": …, "4": …}`), `s_ci90` (intervalo
creíble 90 % del número real de proveedores), `p_source`, `view_m`, `not_eligible` (motivo por m), `gate_passed`,
`gate_failed`, `sale_price`, `suggested_price`, `margin_abs`, `margin_rel`, `margin_bounded`, `markup`, `stock`,
`established`, `signals`, `value_score`, `score_m` (con `max_suppliers`), `demand_users`, `demand_units`, `image` (la
foto que usó la compuerta; la tarjeta la toma si no tenía) y, con la compuerta `ranking-v4` (D-472 (a),
[winners-v2.md §12.10](winners-v2.md)), `value_basis` (`price_position` o `margin`), `n_peers`, `peer_cost_median`,
`price_position` y `price_ratio`. La tarjeta muestra **Costo**, **Parecidos** y la posición; el sugerido y la ganancia
van en gris como «del proveedor, no verificado». El meta trae `explorer_version`, `max_suppliers` y, con
`max_suppliers` o `explorer_counts=1`, `explorer_counts = {"1": {"view", "deliverable"}, …}`. Filtros y orden van
sobre columnas (migración 0025, índice parcial `(build_version, sat_view_m)`).

**Competencia del tipo (`tipo-v1`, D-505…D-507, propuesta; [winners-v2.md §15](winners-v2.md)).** Con
`score_type_competition --build <b>` cada clúster de las vistas guarda cuántos proveedores venden productos del mismo
tipo. Parámetros: `type_level` = `low`, `mid`, `high` (lista; baja ≤ 10, media 11–40, alta > 40 proveedores del tipo;
otro valor → 400), `max_type_suppliers` (≥ 1) y `ordering` = `score_type` (con `max_suppliers`: banda de seguridad,
luego menos competencia del tipo, luego `value_score`; «sin determinar» cuenta como media) o `type` (menos proveedores
del tipo primero, sin medir al final). Ambos filtros entran también en `explorer_counts`. Cada tarjeta y `winner_detail`
traen `type_competition` (o `null`): `version`, `suppliers`, `listings`, `level` (`null` = tipo sin determinar),
`noun`, `noun_suppliers`, `own_identities`, `nearest_other_sim`, `examples` (hasta 5 listados de otros proveedores:
`product_id`, `title`, `sim`). El meta trae `type_version` y, con `max_suppliers` o `type_counts=1`,
`type_counts = {"low", "mid", "high", "none", "kind_catalog", "kind_hero", "kind_none", "catalog_groups"}` de la lista
**sin** el filtro `type_level` (para los selectores). La UI muestra la línea «Competencia del tipo …» en la tarjeta,
la sección con ejemplos en el panel y el selector «Competencia del tipo» y dos órdenes nuevos en la barra del
explorador.

**Competencia por concepto (`concepto-v1`, D-540…D-544, propuesta; [winners-v2.md §17](winners-v2.md)).** Cada tarjeta
y `winner_detail` traen `concept_competition` (o `null`): `suppliers` (identidades que venden el concepto en todo el
catálogo, las propias incluidas), `listings`, `level` (`low` ≤ 3, `mid` 4–6, `high` 7–12, `saturated` > 12; `null` =
sin determinar), `queries` (las búsquedas de un dropshipper), `kind`, `method`, `noun`, `hook`, `clusters` y hasta 5
`examples`. Filtros `concept_level` (lista; `unknown` = sin determinar) y `max_concept_suppliers` (solo conceptos
determinados); órdenes `score_concept` (banda → nivel del concepto → valor; por defecto en la UI) y `concept`;
`meta.concept_version` y `meta.concept_counts`. La UI muestra «Buscando «…» en Dropi hay N proveedores» en la tarjeta
y el selector «Concepto: ≤ 3 / ≤ 6 / ≤ 12 / saturado / sin determinar» en el explorador y en «todos».

**Tipos «de catálogo» y «héroe» (D-473, D-515, D-507).** Cada clúster medido trae su grupo de tipo
(`type_competition.group`: `id`, `noun`, `label` = título del modelo más central, `models`, `identities`, `mpi`,
`kind` = `catalog` / `hero`, `in_list`) y `type_competition.kind`. Parámetros: `exclude_catalog=1` (quita los de
catálogo; conserva los no medidos), `group_catalog=1` (una tarjeta por grupo de catálogo: su mejor fila en el orden de
la lista, con `in_list` = filas del grupo en la lista), `type_group=<id>` (los modelos de un grupo; desactiva la
agrupación) y `type_kind=catalog|hero`. La página de Ganadores manda `exclude_catalog=1` por defecto (casilla «incluir
tipos de catálogo», que los muestra agrupados con «ver los N»). `GET /api/v2/catalog/` («Catálogo por tipo», ruta
`/v2/catalogo`): una fila por grupo de catálogo con `models_in_list` (modelos en las vistas con los filtros),
`deliverable`, `models_in_build`, `identities`, `mpi`, `price_min`, `price_max`, `image`, `example_title`,
`example_cluster_id`; parámetros `max_suppliers`, `deliverable`, `min_margin`, `q` (sustantivo, etiqueta o título) y
`ordering=models|suppliers|price`; al abrir un tipo, la UI pide `/api/v2/winners/?max_suppliers=m&type_group=<id>`.

**Vista «todos, de menos a más saturados» (`?scope=todos`, D-530…D-534, propuesta; [winners-v2.md §16](winners-v2.md)).**
Pedido del dueño (28 sep, 10:20): sin límite, mejores primero, bajando por saturación hasta los descartables,
paginado. Es la vista inicial de `/v2/ganadores` desde esta propuesta (reemplaza a «hasta 2» de D-470).
`scope=todos` ignora `max_suppliers`: la base es todo clúster PRODUCT del build con fila en `winners_v2` (no solo
candidatos ni solo los que pasan la compuerta). Cada tarjeta lleva `nivel` (`muy_baja` · `baja` · `media` · `alta` ·
`descartable`, siempre presente, con cualquier `scope`) y `nivel_label` (el texto para mostrar). El orden por
defecto (`ordering=nivel`, el único valor que exige `scope=todos`; no admite `-nivel`) es: nivel ascendente,
competencia del tipo (`x_type`, D-506) y «puntaje vigente» (banda de P(S ≤ vista propia del clúster) + `value_score`)
descendente. `meta.nivel_resumen` = `[{nivel, etiqueta, n, pagina_inicio}, …]` con la página de inicio de cada
nivel al `page_size` pedido (la UI pide `page_size=48`, no 24). Los filtros de categoría, `suppliers`, costo,
posición de precio, `exclude_catalog`/`type_group`/`group_catalog` y `deliverable` (= «ocultar descartables»: con
`scope=todos` filtra `gate_passed`, igual que con `max_suppliers`) se combinan sin parámetros nuevos. Sin
explorador en el build, `scope=todos` da lista vacía (`explorer_version` `null` en el meta), igual que
`max_suppliers` lo haría.

**Búsqueda (`q`, también en `families`).** El texto se parte en palabras (hasta 8) y **todas** deben coincidir, en
cualquier orden, con el título canónico, el `concept_key`, o el título / `title_core` (sin acentos) del listado
representativo: «astronauta proyector» y «proyector astronauta» dan lo mismo (14 clústeres en `cv2.1`). Además, la
frase completa se busca en `concepts.nombre_canonico` (D-154).

**Categoría de Dropi limpia (`?categoria=`, D-472 (b), agente-categorias; H-515…H-519).** El dueño pidió filtrar por
categoría («salud, cuidado y belleza con ≤ 2 proveedores», «juguetes») y el filtro existente estaba vacío en la
práctica: usaba `cluster.dominio_uso` (taxonomía LLM de concept-v2), que en `cv2.8` solo cubre el 5 % de los clústeres
PRODUCT (8,602/172,556, H-515) porque la extracción con LLM no ha corrido sobre todo el catálogo. `products.raw_data`
sí trae las categorías que el propio proveedor marcó en Dropi (`raw_data['categories']`, solo `name`, sin `id` ni
jerarquía) para el 98.5 % de los activos — pero no son una taxonomía limpia: 130 grafías distintas se pliegan en 98
categorías reales (mayúsculas/acentos), y un 0.86 % de los listados traen 11–30 categorías a la vez («marcar todo»
para visibilidad, sin relación con el título, H-516).

`services/product_categories.py` calcula una **categoría principal** por listado (`products.category_primary`,
migración 0026) con 5 reglas — ver el docstring del módulo y la evidencia
([2026-09-28-categorias.md](evidencia/2026-09-28-categorias.md)) para la cobertura y la muestra revisada a mano:

1. Sin categorías -> `None` (sin cambio: sigue «sin categoría»).
2. 1 categoría -> esa (trivial; caso del 61 % de los listados activos con categoría).
3. ≥ 2 categorías con una coincidencia clara con el título (todas las palabras de una categoría, y solo una,
   aparecen en el título) -> esa gana siempre.
4. Si no, con ≤ 3 categorías -> la globalmente más rara del catálogo (proxy de especificidad: «Cocina» sobre
   «Hogar»); heurística imperfecta cuando ninguna aparece en el título, medida y documentada con contraejemplos
   reales en la evidencia, no oculta.
5. Si no, con > 3 categorías (patrón de relleno) -> **no se adivina por rareza sobre una lista ruidosa**; se usa
   la moda del proveedor (`manage.py compute_product_categories`, dos pasadas) y, si tampoco hay, queda sin
   categoría — más honesto que una categoría inventada.

`manage.py compute_category_rollup --build <version>` calcula la categoría del **clúster** como la moda de
`category_primary` entre sus listados vendibles (`clusters_v2.category_primary`, misma migración; índice
`CREATE INDEX CONCURRENTLY` porque `clusters_v2` tiene escrituras concurrentes de un refresco en curso). El
explorador filtra y muestra **esta** columna, no `dominio_uso` (que sigue existiendo, sin cambios, para quien la use
directamente vía `/api/v2/clusters/`).

`?categoria=` en `/api/v2/winners/` (lista separada por comas, como `status`/`tier`/`basis`: «Salud y
Bienestar,Belleza» trae clústeres con cualquiera de las dos) filtra por `cluster.category_primary`; la tarjeta trae
`category_primary` (además de `dominio_uso`, que no se quita). `/api/v2/overview/` trae `categorias` (misma forma que
`dominios`: `{category_primary, n, n_winners}`) para poblar el filtro y sus conteos. En el explorador (vista por
defecto desde D-470), la tarjeta muestra `category_primary` si lo hay, si no `dominio_uso`, si no «sin categoría»; el
selector «Categoría» es un multi-select (`MultiSelect` en `shared.jsx`, `<details>` con casillas, sin JS de
clic-afuera) — reemplaza ahí al `<select>` de un solo valor que antes filtraba por `dominio_uso`. La lista del
tester (`?vista=tester`) no cambia: sigue con el `<select>` de `dominio_uso`.

Llenado en la BD (idempotente, `--only-missing`, `--dry-run` primero): `compute_product_categories` corre una vez por
catálogo (no por build, columna de `products`); `compute_category_rollup --build <version>` corre por build, **después**
de que `build_clusters_v2` lo deje `ready` (mientras construye, escribe `clusters_v2` y correr el rollup a la vez
competiría por las mismas filas). Para `cv2.8`: pendiente hasta que el refresco en curso publique el build (evidencia,
§ «Estado en `cv2.8`»).

### `GET /api/v2/clusters/{id}/`
Campos de resumen (incluidos `n_accounts` y `supplier_identity_version`) + `coherence_mean/min`,
`representative_product_id`, `parent` (si es PRODUCT), `children` y `n_children` (si es FAMILY), `members` (hasta 300:
producto, proveedor, `group_id`, precio, imagen, galería ≤3, `join_method`, `join_confidence`), `winner_detail`
(incluye `n_accounts`, `verification_basis`, `breakdown`, `verification_log`, `is_deliverable`, `rank_v2` y `ranking`
= `{version, is_deliverable, winner_score_v2, rank_v2, breakdown}` con las reglas de la compuerta que fallaron, los
valores que miró y los términos del orden, o `null` sin ranking-v2; el log solo trae entradas que son objetos) y
`evidence`:

- `members[].group_id` = la identidad de proveedor de la cuenta del listado (`supplier_groups.group_id`; la propia
  `supplier_id` si la cuenta no tiene fila, p. ej. llegó después de `build_supplier_groups`). Dos listados con el mismo
  `group_id` y distinto `supplier_id` son el mismo proveedor con dos cuentas. Todo `ProductBrief` de la API (revisión
  de pares, candidatos de fuera) trae el mismo campo.


- `pair_signals`: señales de `candidate_pairs` entre miembros (visual, título MiniLM/BGE, pHash, razón de precio, carriles).
- `judgments`: veredictos del juez (`pair_judgments`) entre miembros.
- `labels`: etiquetas humanas/LLM entre miembros.
- `outside_candidates` (solo PRODUCT): los 12 productos **activos y vendibles de otros proveedores fuera del clúster** (H-127) más parecidos a
  algún miembro, uno por producto, con su clúster actual. Son los posibles duplicados no encontrados: el error caro de
  un ganador (plan v2, principio 1). `strength` es el coseno más alto (foto o título), **no** una probabilidad; desde
  D-513 la API lo parte en `visual_sim` / `title_sim` con `strength_kind` (`visual` | `title`) y trae `decision`
  (`pair_decisions` del build del clúster: `band`, `reason`, `p_same` calibrado del scorer, `scorer_version`,
  `band_source`; `null` sin fila). El panel dice «parecido de título 93 % · foto 54 %», avisa que no es una
  probabilidad y muestra aparte «prob. mismo producto (ps2) 1 %» y lo que hizo el build («el build los separó (foto y
  título poco parecidos)»). Textos en `frontend/src/views/v2/outsideCandidate.js`.
- `available`: si existen `candidate_pairs` y `pair_judgments`.

### `GET /api/v2/families/`
Parámetros: `q` (familia o cualquiera de sus productos), `dominio`, `ordering` = `products` · `suppliers` ·
`winners` (cuenta solo candidatos) · `title`, `build`. Cada familia: `n_products` (clústeres PRODUCT hijos),
`total_suppliers` (proveedores distintos activos vendibles entre todos sus listados; identidades si el build las usó),
`total_accounts` (cuentas distintas), `n_listings`, `winners_inside`
(hijos **puntuados**; nombre heredado), `candidates_inside` (hijos **candidatos**: es el número que muestra la UI),
rango de precio y `children` (hasta 50: candidatos primero por rank, luego el resto por puntaje).

### `GET /api/v2/review/pairs/`
Parámetros: `strategy` = `gray` (defecto) · `winners` · `random` · `verif`; `limit` (1–100, defecto 20); `skip` (pares que el
cliente quiere excluir, `a-b,c-d`, hasta 500; la UI manda hasta 300: los omitidos, los que esperan su POST y los que
ya tiene en cola; los etiquetados los excluye el servidor, H-195); `vmin`/`vmax` (banda de `gray`, defecto [0.80, 0.95));
`include_judged=1` (solo `winners`); `top` (1–5000, defecto 100), `per_candidate` (defecto 12) y `text_k` (0–50;
**defecto 0 en la API**: el kNN de títulos tarda minutos, H-352; el script de exportación pide 5) (solo `verif`); `build`.

| Estrategia | Pares | Orden |
|---|---|---|
| `gray` | `candidate_pairs` entre proveedores distintos con `visual_cos` ∈ [0.80, 0.95) | pseudoaleatorio estable (`md5` del par): recargar muestra el mismo siguiente par |
| `winners` | pares que tocan **candidatos** (`is_candidate`) del build: vecinos **fuera** del clúster (¿duplicado no encontrado?) en las bandas pendientes de `pair_decisions` (GRAY, ACCEPT sin fusionar; sin decisiones del build, `candidate_pairs` con visual ≥ 0.783, título ≥ 0.867 o `title_core` igual) y, al menos ¼ de la página, pares **dentro** de candidatos de 2 proveedores (¿la fusión es correcta?). Sin pares con foto principal genérica (`PRIVADO.png`, archivo < 3 KB o pHash compartido por ≥ 6 productos con títulos incoherentes) ni pares con veredicto del juez de confianza ≥ 0.8 (salvo `include_judged=1`) | `rank` del candidato; dentro del rank, `judge_priority` (a, b) y `fused` descendente; los internos, el enlace más débil primero |
| `random` | cualquier par candidato entre proveedores distintos | aleatorio (`TABLESAMPLE` + respaldo) |
| `verif` | verificación de la cabeza de la lista (D-320, [etiquetas-claude.md §2.5](etiquetas-claude.md)): para los `top` **entregables** por `rank_v2`, sus pares de `pair_decisions` con otra identidad fuera del clúster que ninguna etiqueta decidió, en cualquier banda (REJECT solo con visual o título ≥ 0.85; origen `verif:top`), y hasta `text_k` vecinos de título (kNN bge-m3, coseno ≥ 0.80) sin par visual (origen `verif:text`); ≤ `per_candidate` por candidato | `rank_v2` del candidato; dentro, los no REJECT primero por `p_same`, luego los vecinos de texto por coseno |
| sin `candidate_pairs`, o la tabla está vacía | pares con `title_core` idéntico entre proveedores (`winners` conserva los pares internos) | `fallback: true` y `note` |

Siempre se excluyen pares con etiqueta humana, pares del mismo proveedor y listados no vendibles. Los pares con
etiqueta **solo de Claude** (`source = 'CLAUDE'`) **no** se excluyen: el dueño y el tester re-etiquetan una muestra
para medir el acuerdo (D-192, [etiquetas-claude.md](etiquetas-claude.md)). Cada par trae los
dos productos (título, precio, proveedor, imagen principal, galería ≤3, `title_core`), `signals`, `judgments`,
`claude_label` (la etiqueta CLAUDE más reciente del par, `{label, notes, labeled_by, created_at}`, o `null`),
`origin` (cola de la que salió) y `context` (clúster de cada lado, si comparten clúster, candidato involucrado:
`winner_cluster_id`, `winner_cluster_title`, `winner_rank`, `winner_is_candidate`, y para `winners` la `band`,
`judge_priority` y `fused` del par). La respuesta de `winners` añade `winners: {include_judged,
excluded_generic_products}`; la de `verif` añade `verif: {options, order, n_candidates_found,
identity_version, stats}` (pares por origen, banda y motivo, recortes, excluidos, repetidos). Con `text_k > 0`, `verif`
es lenta: el kNN de títulos recorre `product_title_embeddings` (sin índice vectorial) una vez por cada 20 candidatos y,
con bge-m3, tardó ≈ 7 min en la exportación de `b04` (H-352); por eso la API y la UI piden `text_k = 0` y los vecinos
de texto salen del script.

**Rendimiento de `winners` (D-150).** Recorre los candidatos en orden de rank con el índice parcial
`winners_v2_cand_rank_idx` y busca sus pares pendientes con `pair_dec_pend_a_idx` / `pair_dec_pend_b_idx`
(migración `0019_review_indexes`); PostgreSQL corta en el `LIMIT` (Incremental Sort). Las consultas corren con
`SET LOCAL jit = off` y los pares juzgados entran por la lista `skip`. En `cv2.1`: 0.11–0.14 s por curl (antes
17–20 s).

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
negatives, last_labeled_at` — las claves de arriba describen las etiquetas **HUMAN** (contrato de la UI, sin cambios).
Además (D-192):

- `claude`: filas con `source = 'CLAUDE'`;
- `by_source_detail`: `{HUMAN: {...}, CLAUDE: {...}}`, cada uno con `total, by_label, by_labeled_by, by_origin,
  eval_ready, positives, negatives, last_labeled_at`;
- `human_vs_claude`: `{pairs_both, decisive_both, agree_binary, agree_exact}` sobre los pares con las dos fuentes
  (la etiqueta más reciente de cada una; binario = SAME/VARIANT frente a DIFFERENT). El informe completo, con κ,
  es `scripts/label_agreement_report.py`.

## Páginas (menú «v2»)

| Ruta | Página | Qué permite |
|---|---|---|
| (cabecera) | **Build activo** | píldora «build cv2.2 · publicado» (verde); ámbar si el build mostrado no está publicado («listo, sin publicar», «sin registro»), roja si está `building`/`failed` (solo con `?build=`); el `title` explica por qué se eligió (D-170). Se ve desde 1250 px de ancho |
| `/overview` | **Resumen v2** (fila nueva arriba) | listados vendibles, «Clústeres de producto» (familias y puntuados), «Ganadores v2 (candidatos)» con sus estados, cobertura de concepto, pares candidatos/juicios/etiquetas, barra de tiers, build activo y su estado |
| `/v2/ganadores` | **Ganadores v2** | por defecto solo candidatos; «ver todos los clústeres» muestra el resto. Tarjetas con imagen, «candidato» + `#rank`, tier, «N proveedores» (→ N tras verificar), estado (solo candidatos y clústeres de ≤ 2 proveedores; VERIFIED dice «(juez)», «(scorer)», «(juez + scorer)» o «(sin pares dudosos)»), barra P(S≤2) con S₉₀, rango de precio, margen, dominio/concepto; filtros estado/«Resueltos por»/competencia/dominio/búsqueda; orden puntaje/P(S≤2)/rank/…/«Ranking v2 (valor)»; casilla «entregables» (solo los que pasan la compuerta de ranking-v2, pasa a orden `rank_v2`) y chips «entregable · v2 #N» / «excluido: <reglas>» (D-234); clic → panel de detalle |
| `/v2/ganadores` (chips) | **Explorador por saturación** (D-424) y vista «todos» (D-530, propuesta) | fila «¿Cuántos proveedores aceptas como máximo?»: «Todos (de menos a más saturados)» (**vista inicial** desde D-530, 28 sep; `scope=todos`, reemplaza a «hasta 2» de D-470) · «Lista del tester» (la vista de siempre; URL directa `?vista=tester`) · «1 proveedor» · «hasta 2» · «hasta 3» · «hasta 4», cada chip con su conteo (entregables si «solo con margen real» está marcada). Con «Todos»: resumen «Muy baja: N · Baja: N · …» arriba con salto directo a la página de cada nivel, encabezado de sección en la grilla al cambiar de nivel, ayuda desplegable, filtros compartidos con el explorador (categoría, costo, proveedores vistos, posición de precio, incluir tipos de catálogo) y «ocultar descartables». Con un chip de «hasta m»: ayuda desplegable en lenguaje de dropshipper, filtros de búsqueda, categoría (multi-select, «elige varias», D-472 (b)), seguridad mínima (80/90/95/99 %), margen en pesos y en %, precio del proveedor desde/hasta, proveedores vistos, orden (puntaje, más seguro, más margen, demanda, precio), «solo con margen real» (marcada: descarta baratijas) e «incluir los inseguros» (`scope=all`). Tarjeta (ambas): puntaje ★ (entero = seguridad, 1.er decimal = margen, 2.º = señales), «tester» si también es candidato, **proveedores vistos en grande** con «probable: 1–2 (90 %)», barra «Seguridad ≤ m» (con «todos», la vista propia del clúster), costo / sugerido / ganas (COP y %), stock, señales, dropshippers con inventario propio y «descartado: …» si no pasa la compuerta; sin explorador para el clúster (k = 0 o ≥ 5), «sin evaluar por el explorador» |
| (panel) | **Detalle del clúster** | con explorador: fila P(S≤1…4) (en verde las vistas que lo contienen), «probable: a–b proveedores (90 %)», dropshippers con inventario y «sugerido > 5 × costo»; «candidato #rank», estado guardado en «Proveedores» (p. ej. «verificado»), miembros con método de unión, familia padre / productos hijos navegables, posibles duplicados fuera del clúster, señales y veredictos entre miembros (oculto en clústeres de un listado), etiquetas, bitácora de verificación, desglose del puntaje |
| `/v2/familias` | **Familias** | lista desplegable familia → clústeres producto → listados (miniatura, proveedor, precio, `join_method`); «N candidatos» por familia; orden «Más candidatos» |
| `/v2/revision` | **Revisión de pares** | dos productos lado a lado (imagen grande + galería), señales, banda/prioridad del par y veredictos del juez; «candidato #rank» en el lado que es el clúster candidato; teclas **1** mismo · **2** variante · **3** distinto · **4** no sé · **→** siguiente; selector de estrategia (Zona gris, Ganadores, Aleatorio, Verificación), «incluir juzgados» (cola Ganadores), contador de sesión y totales, nota opcional |

Todos los números de la UI v2 (y los KPI v1 del Overview) usan `toLocaleString('es-CO')`: «21.464», «0,31 %»,
«0,92»; los plurales se concuerdan («1 listado») (D-154).

La barra de acciones de la revisión es fija abajo y todo cabe en 1280×900. Los atajos no actúan mientras se escribe
en un campo ni se repiten al mantener la tecla (H-133). La cola precarga las imágenes de los dos pares siguientes y pide
más pares cuando quedan ≤3. Cada petición lleva un `AbortController`: cambiar de estrategia o desmontar la página cancela
la anterior, así que el doble montaje de `React.StrictMode` en desarrollo ya no duplica la espera (H-150). El nombre del etiquetador y la estrategia se recuerdan en `localStorage`. Si el POST falla,
el par vuelve al frente de la cola y se avisa.

Robustez de la cola (H-195, `frontend/src/views/v2/reviewQueue.js`, probado con `npm test`):

- `skip` lleva solo lo que el servidor no puede excluir: pares omitidos con **→**, etiquetas cuyo POST no ha llegado y
  pares ya en cola. Antes también llevaba los etiquetados y el tope de 300 se llenaba con ellos; la cola se daba
  por agotada con miles de pares disponibles.
- «No quedan pares» solo aparece si el servidor responde **vacío**. Si responde solo con pares ya vistos (se omitieron
  más de los que caben en `skip`), la página dice «Se alcanzó el límite de pares omitidos, recarga» y el botón
  «Recargar» vacía la lista de omitidos ([captura](evidencia/hardening-1/ui-revision-limite-omitidos.png)).
- Sin un par visible (cola vacía, cargando, error o límite de omitidos) no hay escucha de teclado: 1–4 y → no hacen
  nada. El segundo clic de un doble clic se ignora (etiquetaría el par siguiente sin verlo).
- Una respuesta vieja nunca pisa a una nueva: las estadísticas usan un número de petición; Ganadores, Familias y el
  panel de detalle cancelan la petición anterior (`AbortController`), así que el 404 de la página N con filtros
  nuevos ya no reemplaza los resultados.

## Cómo las etiquetas alimentan el conjunto de evaluación

Cada etiqueta es una fila de `pair_labels` (`source='HUMAN'`, `labeled_by`, `origin`, `notes` con `[origen=…]`).
Las de Claude usan los mismos significados con `source='CLAUDE'` y cuentan igual en clustering, ganadores y scorer,
salvo que un humano haya etiquetado el mismo par (gana la humana, D-191).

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
4. **Verificar ganadores**: la cola `winners` pone primero los pares pendientes de los candidatos mejor rankeados;
   un `SAME` ahí sube el número real de proveedores y puede tumbar el ganador.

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
- El filtro de fotos genéricas de la cola `winners` agrupa solo pHash **exactos** (Hamming 0); una variante del banner
  re-comprimida con otro pHash pasaría. `find_generic_images` (Hamming ≤ 4) es más completo pero recorre todos los
  hashes y no cabe en una petición.
- `WinnerCard` sigue llamándose así y `/api/v2/winners/` sin `candidate` devuelve todos los clústeres puntuados
  (contrato estable); la UI siempre distingue candidato de clúster.
- La banda `gray` usa `visual_cos`; los pares sin embedding visual (≈36 % de `candidate_pairs`) nunca entran en ella (H-112).
- La API no expone todavía las tarjetas de concepto de `product_concepts` por producto (solo la cobertura).
- Los conteos por dominio del filtro de Ganadores siguen siendo de candidatos aunque se marque «ver todos los
  clústeres» (resto menor de H-195).
- `category_primary` (D-472 (b)) no es una taxonomía real, es la mejor categoría de una lista plana sin jerarquía
  que el proveedor marcó en Dropi: con ≤ 3 categorías y ninguna coincidencia de título usa la más rara del catálogo
  como proxy de especificidad, que falla quedamente cuando la categoría correcta no es la más rara (ejemplos reales
  medidos en la evidencia, no ocultos). `cv2.8`: `clusters_v2.category_primary` no se ha llenado todavía porque el
  build seguía construyéndose cuando se escribió esto (`compute_category_rollup` no corre a la vez que
  `build_clusters_v2`); el filtro funciona sobre `cv2.7` (el build publicado) desde ya.

## Revisión de usabilidad para el dropshipper (agente-ux, 2026-09-28)

Recorrido de `/v2/ganadores` con Playwright sobre `cv2.7` (1366 px y 390 px), pensado para el dropshipper que entra
a decidir qué vender (H-510…H-514, D-490…D-494; evidencia y capturas antes/después en
[2026-09-28-ux-explorador.md](evidencia/2026-09-28-ux-explorador.md)). Hallazgo central: **la página tiene dos
vistas con estándares distintos**. El explorador sat-v1 (chips «1 proveedor / hasta 2 / 3 / 4», D-420…D-429) ya
habla en español de dropshipper — «proveedor visto», «sin categoría», «excluido: precio bajo (baratija)», ayuda
desplegable, aviso de sugerido alto — porque se construyó para esto (D-393/D-395). Pero **la vista que carga por
defecto** («Lista del tester», pensada para que el equipo revise candidatos, no para decidir qué vender) no tenía
esas traducciones: mostraba `excluido: precio_bajo` crudo, «sin dominio», «1 proveedor» sin calificar y un puntaje
★ que se veía igual en las primeras ~20 tarjetas por redondeo. Se corrigieron los cuatro (D-490…D-493, bajo
riesgo, solo texto/formato/CSS):

1. **Móvil roto en toda la app, no solo aquí** (H-510): el `<nav>` (7 enlaces sin `flex-wrap` ni scroll propio)
   forzaba `document.documentElement.scrollWidth = 1152` px dentro de un viewport de 390 px — la página entera se
   desplazaba de lado, comprobado también en `/overview`. Arreglado con un `@media (max-width: 700px)` que da al
   nav su propio scroll horizontal contenido (`frontend/src/views/v2/v2.css`) y `overflow-x: hidden` en `html,
   body` como cinturón de seguridad (`frontend/src/styles.css`). Ningún cambio de contenido.
2. **Jerga sin traducir en la vista por defecto** (H-511): `WinnerCard` (`WinnersV2.jsx`) no importaba el
   `GATE_LABEL` que `SaturationExplorer.jsx::ExplorerCard` ya usaba. Se movió `GATE_LABEL` a `shared.jsx` (fuente
   única para las dos vistas, con `margen_absoluto_bajo` añadido) y `WinnerCard` ahora dice «excluido: precio bajo
   (baratija), …» y «sin categoría» (antes «sin dominio»).
3. **«Observado», no solo en el explorador** (H-511, aplica D-467(2) fuera de sat-v1): `WinnerCard` decía «1
   proveedor» a secas junto a una insignia «verificado»; el panel de detalle (`ClusterDrawer`) decía «PROVEEDORES
   1 · verificado (Claude)» justo encima de una sección «posibles duplicados fuera del clúster» con coincidencias
   al 90 %+ sin fusionar — mensaje contradictorio en la misma pantalla. Ahora dicen «1 proveedor visto» / «N
   proveedores vistos» y «Proveedores vistos», igual que el explorador. No cambia `n_suppliers` ni
   `verification_status`: solo la etiqueta.
4. **El puntaje ★ no diferenciaba nada a simple vista** (H-512): `WinnerCard` redondeaba `winner_score` a 2
   decimales; en `cv2.7` las primeras ~20 tarjetas por puntaje caen entre 1.0105 y 1.0138, así que todas mostraban
   «★1,01». `ClusterDrawer` ya usa 3 decimales para el mismo campo (`num(w.winner_score, 3)`); `WinnerCard` ahora
   hace lo mismo.

**No se tocó** (D-494, propuesta, no es un arreglo de bajo riesgo):
- Cuál vista carga por defecto (sat-v1 vs. «Lista del tester») — es un cambio de flujo, no de texto. **Resuelto después:** D-470 (02:53 del 28) hace del explorador «hasta 2» la vista inicial; implementado en `feat/ux-explorador` (`7e1250b`).
- El empate genuino de `explorer.score_m` en la cabeza del explorador sat-v1 (H-513: `3.5301` idéntico en los 15
  primeros candidatos de `max_suppliers=2&ordering=score_m`, coherente con H-483/H-501) — es granularidad del
  ranking, más decimales no lo resuelven.
- Una fila de prueba/depuración («prueba 4 duplicación») en el puesto #1 por puntaje y banners promocionales de
  tienda como foto principal de varias tarjetas de la cabeza (H-514) — calidad de datos/filtro de fotos genéricas
  (ya documentado arriba), no algo que el frontend pueda arreglar.
