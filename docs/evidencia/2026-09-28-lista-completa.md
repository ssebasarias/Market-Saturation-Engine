# Lista completa de ganadores «todos, de menos a más saturados» (agente-lista, 28 sep)

Rama `feat/lista-completa` (worktree `../mse-wt-lista`, desde `desarrollo@0c0a7e1`, fusionada después con
`desarrollo` para traer `feat/competencia-tipo`). Rango de esta rama: H-550…H-554, D-530…D-534 (propuestas).
BD: `mse_dev`, consultas de solo lectura con `.claude/skills/mse-contexto/scripts/sql_ro.py`. Commits:
`8ea0f6e` (backend de niveles), `ee9f9e6` (fusión de `desarrollo`), `d64393b` (frontend), `a6f1fab` (arreglo
de rendimiento).

## 0. Pedido del dueño (28 sep, 10:20)

> «Que no haya un límite: que se muestren todos los que se encuentren, primero los mejores, y de ahí vaya
> bajando a los productos con más saturación de proveedores hasta llegar a los que ya son descartables. Una
> lista con varias páginas, no un top-20 o 50, pero de manera controlada y organizada, que se vea que hay
> opciones para el dropshipper, mostrando los únicos con pocos proveedores de primero.»

## 1. Niveles: regla y distribución real en `cv2.7` (el build publicado)

Universo: **todos** los clústeres PRODUCT del build con una fila en `winners_v2` (no solo los candidatos ni
solo los que pasan la compuerta) — 116,310 en `cv2.7`. El nivel se deriva de columnas que el explorador
`sat-v1` ya persiste (`gate_passed`, `sat_view_m`, `explorer_version`), sin migración ni columna nueva:

```python
def saturation_level(w):
    if w.gate_passed:
        if w.sat_view_m == 1: return "muy_baja"
        if w.sat_view_m == 2: return "baja"
        if w.sat_view_m in (3, 4): return "media"
        return "alta"          # pasa la compuerta pero no seleccionado por la FDR en ninguna vista (1..4)
    return "descartable"       # compuerta fallida, o el explorador nunca lo evaluó (k = 0 o k ≥ 5)
```

Medido con la consulta exacta que usa la API (`docs/evidencia/lista-completa/niveles-cv2.7.sql`, resultado
`niveles-cv2.7-resultado.txt`):

| nivel | etiqueta | n | % del build |
|---|---|---:|---:|
| muy_baja | Muy baja (casi seguro 1 proveedor) | 15,730 | 13.5 % |
| baja | Baja (hasta 2 proveedores) | 6,980 | 6.0 % |
| media | Media (hasta 3–4 proveedores) | 5,800 | 5.0 % |
| alta | Alta (probablemente más de 4 proveedores) | 30,872 | 26.6 % |
| descartable | Descartable (compuerta fallida o ya muy saturado) | 56,928 | 49.0 % |
| **total** | | **116,310** | **100 %** |

`descartable` se compone de dos poblaciones (H-553): **54,920** clústeres con `gate_passed = False` (la
compuerta de valor los rechazó: sin costo, costo alto, baratija, caro frente a parecidos, sin stock, título
genérico o sin foto — el motivo va en `gate_failed`, visible en la tarjeta) y **2,008** que el explorador
**nunca evaluó** (`explorer_version` nulo: `sat-v1` solo puntúa 1 ≤ k ≤ 4; estos 2,008 tienen k = 5–9 (1,700)
o k ≥ 10 (308), es decir, claramente saturados, o (ninguno en `cv2.7`) k = 0, sin listados vendibles).

`alta` (30,872) son clústeres con la compuerta de valor **aprobada** pero cuya P(S ≤ 4) no alcanzó el corte de
la FDR bayesiana (§14.1 de `winners-v2.md`): «probablemente más de 4 proveedores», no una certeza — la
tarjeta muestra P(S ≤ 4) igual que las demás, nunca como verificado.

Ajuste sobre los niveles «propuestos» del encargo: el nombre «Alta (5+ …)» se cambió a «Alta (probablemente
más de 4)» porque, medido, **ningún** clúster de este nivel tiene *k* observado ≥ 5 (esos van todos a
`descartable`, `explorer_version` nulo) — la ambigüedad de la redacción original quedó resuelta con datos
reales, documentada aquí en vez de en silencio.

## 2. Orden: nivel primero, «puntaje vigente» después

Dentro de cada nivel: **competencia del tipo** (`x_type`, D-505/D-506, baja antes que sin determinar antes que
alta) y después el **puntaje vigente** — `banda(P(S ≤ vista propia del clúster)) + value_score`, la misma
forma que `score_m`/`winner_score_v2` (§12.3/§14.2 de `winners-v2.md`), pero leída en la vista del propio
clúster (1, 2, 3 o 4 según `sat_view_m`; P(S ≤ 4) en «alta») en vez de un `max_suppliers` fijo para toda la
lista. En `descartable`, los que sí tienen `value_score` (compuerta evaluada y fallida) van antes que los sin
evaluar (sin `value_score`), y estos últimos se ordenan por `n_suppliers` ascendente — la narrativa «de menos
a más saturado» sigue incluso dentro del último nivel. SQL exacto en `winners.py:_level_expr` /
`_effective_p_expr`; prueba de paridad Python/SQL: `TodosLevelTests.test_saturation_level_python_matches_sql_for_every_branch`.

Cruce con competencia del tipo (H-552, H-554; `docs/evidencia/lista-completa/nivel-tipo-cv2.7.sql`):

| nivel | catálogo | héroe | sin medir | total |
|---|---:|---:|---:|---:|
| muy_baja | 4,957 (31.5 %) | 10,773 | 0 | 15,730 |
| baja | 2,413 (34.6 %) | 4,567 | 0 | 6,980 |
| media | 2,265 (39.1 %) | 3,535 | 0 | 5,800 |
| **alta** | **0** | **0** | **30,872 (100 %)** | 30,872 |
| descartable | 9,842 | 22,945 | 24,141 | 56,928 |

`score_type_competition` corrió solo sobre los 61,297 clústeres de las 4 vistas de `cv2.7` (los seleccionados
por la FDR), no sobre el universo con compuerta aprobada: por eso «alta» tiene el 100 % sin medir. Como
`?exclude_catalog=1` deja pasar `type_kind` nulo (`Q(type_kind__isnull=True) | ~Q(type_kind="catalog")`), esos
30,872 no desaparecen con el filtro por defecto — pero tampoco se benefician del desempate por competencia del
tipo (quedan con `x_type = 1`, el valor neutro de «no medido»). Documentado; no es un error, es cobertura
parcial de una medición aparte (H-552).

Con `?exclude_catalog=1` (por defecto, «solo héroe»): muy_baja pierde el 31.5 % de sus filas, baja el 34.6 %,
media el 39.1 % — el interruptor «incluir tipos de catálogo» los trae de vuelta agrupados (`group_catalog`,
una tarjeta por tipo).

## 3. Paginación (48/página) y salto por nivel

`meta.nivel_resumen` (calculado con el `page_size` de la página pedida): `pagina_inicio = offset // page_size + 1`
del primer clúster de ese nivel, `null` si el nivel no tiene filas con los filtros actuales. Con la
distribución de arriba y 48/página:

| nivel | n | página de inicio |
|---|---:|---:|
| muy_baja | 15,730 | 1 |
| baja | 6,980 | 328 |
| media | 5,800 | 474 |
| alta | 30,872 | 594 |
| descartable | 56,928 | 1,238 |

Total: **2,424 páginas** de 48 (sin filtros). Probado con `page_size = 1` en
`TodosLevelTests.test_nivel_resumen_counts_and_jump_pages` (6 filas de prueba, 6 páginas, cada una con la fila
del nivel correcto) y `test_pagination_is_stable_across_pages` (sin huecos ni repetidos al recorrer todas las
páginas). El frontend (`Pager` en `shared.jsx`) añade «ir a la página N» cuando hay más de 5 páginas, y
`NivelResumen` (arriba de la grilla) salta directo a `pagina_inicio` de cada nivel.

## 4. Rendimiento: hallazgo y arreglo (H-551, D-531)

La primera medición de la consulta de «todos» (página 1, `cv2.7`, filtro por `cluster__build_version` —
el código original del endpoint) tardó **35.0 s** (`EXPLAIN ANALYZE`: 13.6 s de ejecución real, el resto en
`sql_ro.py`/red); una página profunda (offset 59,000) no se llegó a medir con el filtro viejo por ser
impráctico. `EXPLAIN` mostró la causa: el `JOIN winners_v2 ⋈ clusters_v2` se resolvía con un **Parallel Seq
Scan de `winners_v2` entero** (todos los builds, 110,947 páginas leídas), ignorando el índice de
`build_version` de las dos tablas.

`winners_v2` ya tiene su propia columna `build_version` (indexada, `NOT NULL`, la escribe `score_build` junto
con cada fila) — filtrar por ella en vez de por `cluster__build_version` da exactamente las mismas filas
(comprobado: 116,310 = 116,310, 0 discrepancias, `docs/evidencia/lista-completa/verificacion-build-version.sql`)
y usa el índice `winners_v2_build_version_88905aff`:

| consulta | filtro viejo (`cluster__build_version`) | filtro nuevo (`build_version`) |
|---|---:|---:|
| página 1 (nivel, `cv2.7`) | 35.0 s (13.6 s de ejecución) | 1.0 s |
| página profunda (offset 59,000, inicio de «alta») | no medida (impráctica) | 0.8 s |

Arreglado en `winners.py` (`WinnersV2View.get` y `explorer_counts`): un cambio de una línea, **sin migración
ni índice nuevo** (D-531) — el índice ya existía, solo no se usaba. El arreglo alcanza a **todo** el endpoint
`/api/v2/winners/`, no solo a `scope=todos`: la lista de candidatos y las vistas «hasta m» hacían el mismo
JOIN ineficiente. No se midió el efecto en esas otras vistas (fuera del alcance de este encargo), pero la
causa es la misma consulta base.

No se creó ningún índice nuevo (`CREATE INDEX CONCURRENTLY`): con esta corrección no hizo falta. Si una
medición futura (con `cv2.9`, más filas) muestra que 1 s por página sigue siendo lento, un índice compuesto
`(build_version, gate_passed, sat_view_m)` en `winners_v2` sería el siguiente paso — no se creó porque no
está probado que se necesite (regla del proyecto: no migrar si no es imprescindible).

## 5. Filtros combinados (categoría, proveedores, costo, posición de precio)

Probado en `TodosLevelTests.test_filters_combine_with_scope_todos`: `categoria`, `suppliers` (número de
proveedores observados, independiente del nivel), `min_price`/`max_price` (costo) y `deliverable=1`
(«ocultar descartables») combinados con `scope=todos` dan los subconjuntos esperados. `max_position`
(posición de precio) reutiliza el filtro existente del explorador sin cambios (misma columna
`explorer_breakdown.gate.values.price_position`).

## 6. Tests

- Backend: `TodosLevelTests` (`tests/test_api_v2.py`, 9 casos: niveles y su prioridad — la compuerta manda
  sobre la vista seleccionada —, orden de menos a más saturado, resumen y salto por nivel con nivel vacío,
  paginación estable, filtros combinados, `ordering=nivel` exige `scope=todos` y rechaza `-nivel`, paridad
  Python/SQL de `saturation_level`). Suite completa del backend: **1,471 passed** (antes de esta rama: 1,462
  con `feat/competencia-tipo` ya fusionada en `desarrollo`).
- Frontend: `npm run build` (verde) y `npm test` (`node --test`, 12/12 verdes; no hay pruebas de componentes
  React en este proyecto, solo de lógica pura — `WinnersV2.jsx` no tiene test propio, igual que antes de esta
  rama).
- No se pudieron tomar capturas con Playwright: ver §7.

## 7. Sin capturas (bloqueo del clasificador de permisos)

Con memoria comprometida en 46.7 GB (< 50 GB) y el paso 3.8 del refresco de `cv2.8` ya cerrado en la
cronología (10:31), intenté levantar mis propios servidores (`py manage.py runserver 0.0.0.0:8015`, API; vite
en `:5189` habría seguido) para tomar capturas con el MCP de Playwright. El clasificador de permisos **denegó**
la orden `runserver` («Interfere With Workloads»); por la regla del proyecto no se reintenta. El resto del
encargo (backend, frontend, tests, esta evidencia) no depende de las capturas y queda completo; las capturas
quedan pendientes de que el dueño o el orquestador levanten los servidores.

## 8. Documentos actualizados

- `docs/winners-v2.md` §15 (nueva): la vista «todos, de menos a más saturados».
- `docs/ui-v2.md`: `?scope=todos` en la tabla de parámetros de `/api/v2/winners/`, `nivel`/`nivel_label` en la
  tarjeta, `meta.nivel_resumen`.
- `docs/bitacora/hallazgos.md`: H-550…H-554.
- `docs/bitacora/decisiones.md`: D-530…D-534 (propuestas).
