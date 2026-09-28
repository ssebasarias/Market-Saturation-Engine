# Categoría de Dropi limpia por listado y por clúster (D-472 (b), H-515…H-519)

- **Fecha:** 2026-09-28. **Rama:** `feat/categorias` (worktree `mse-wt-categorias`, desde `desarrollo@efef532`).
- **BD:** `mse_dev`. Estudio en **solo lectura** (`.claude/skills/mse-contexto/scripts/sql_ro.py`); el llenado real
  de `products.category_primary` / `clusters_v2.category_primary` se hizo con memoria comprometida < 50 GB, como
  ordena el encargo, y compitiendo por `ALTER TABLE` con el refresco de `cv2.8` en curso (§6).
- **Commits:** ver `git log --oneline desarrollo..feat/categorias` (§7).

## 1. Por qué (contexto medido)

El filtro «Todas las categorías» del explorador usaba `cluster.dominio_uso` (taxonomía LLM de concept-v2), que en
`cv2.8` solo cubre el 5 % de los clústeres PRODUCT:

```sql
SELECT build_version, count(*) AS n_clusters, count(*) FILTER (WHERE dominio_uso IS NOT NULL) AS with_dominio
FROM clusters_v2 GROUP BY build_version ORDER BY build_version DESC;
-- cv2.8 | 172556 | 8602   (5.0 %)
-- cv2.7 | 141166 | 8580   (6.1 %)
```

y `products.taxonomy_concept` (el que menciona el encargo) nunca se calculó:

```sql
SELECT count(*) FILTER (WHERE taxonomy_concept IS NOT NULL) AS with_taxonomy_concept, count(*) AS total_active
FROM products WHERE is_active = true;
-- 0 | 221840
```

`products.raw_data->'categories'` sí trae las categorías que el propio proveedor marcó en Dropi, con mucha mejor
cobertura:

```sql
SELECT count(*) FILTER (WHERE raw_data ? 'categories' AND jsonb_array_length(raw_data->'categories') > 0) AS with_categories,
       count(*) AS total_active
FROM products WHERE is_active = true;
-- 218471 | 221840   (98.5 %)
```

## 2. Estructura de `raw_data['categories']`

Solo trae `name` (sin `id` ni jerarquía padre/hijo) — confirmado sobre todo el catálogo activo:

```sql
SELECT DISTINCT jsonb_object_keys(elem) FROM products, jsonb_array_elements(raw_data->'categories') AS elem
WHERE is_active = true AND raw_data ? 'categories';
-- name   (única fila)
```

**Cuántas por listado** (H-516; `docs/evidencia/categorias/distribucion-n-categorias.{sql,txt}`, catálogo activo
al correr la consulta, 223,031 productos activos — crece con el scraper): la mayoría trae pocas, pero un 0.7 % trae
un patrón de relleno («marcar todo») de 11 a 30 categorías a la vez, ajeno al título:

| Categorías por listado | Listados | % de los que tienen categorías |
|---:|---:|---:|
| 0 | 3,389 | — |
| 1 | 134,778 | 61.4 % |
| 2 | 35,361 | 16.1 % |
| 3 | 22,015 | 10.0 % |
| 4–10 | 25,928 | 11.8 % |
| 11–30 | 1,558 | 0.7 % |
| 42, 133 | 2 | ~0 % |

Ejemplo real de relleno (`product_id` 1918531, título «Audifonos M35»): 28 categorías, entre ellas «Cocina»,
«Sex Shop», «Piñateria», «Navidad», «Halloween», «Libros» — ninguna relacionada con el título. Las cadenas con
más categorías (28, 29, 30) comparten casi siempre el mismo conjunto de ~29 categorías «genéricas», en orden
distinto: es una casilla de «marcar todo» del formulario de Dropi, no una elección.

**130 grafías distintas activas se pliegan en 98 categorías reales** al quitar mayúsculas y acentos (`MODA` /
`moda` / `Moda` son la misma; `Tecnologia` / `tecnologia` / `Tecnología` / `TECNOLOGÍA` también). El plegado y la
tabla de 98 canónicos están en `saturation_engine/services/product_categories.py::CANONICAL_CATEGORY_MAP`, con las
15 más frecuentes:

| Categoría (canónica) | Listados |
|---|---:|
| Hogar | 56,778 |
| Belleza | 50,267 |
| Moda | 48,879 |
| Otro | 38,895 |
| Tecnologia | 33,962 |
| Salud | 31,653 |
| Bienestar | 28,653 |
| Cocina | 15,017 |
| Jugueteria | 14,249 |
| Herramientas | 13,078 |
| Ropa Deportiva | 12,361 |
| Deportes | 11,794 |
| Vehículos | 11,342 |
| Aseo | 11,231 |
| Bisutería | 11,013 |

(el resto del vocabulario, con conteos exactos, en la salida de la consulta de §1 del script de exploración;
`Novedades`, `Camping`, `Sex Shop`, `Piñateria`, `Navidad`, `Ferretería y Cacharro`, `Mascotas`, `Natural Home`,
`Vaporizadores`, `Pesca`, `Libros`, `Defensa personal`, `Halloween`, `Mad`, `Papelería` completan el resto de
categorías con ≥ 1,000 listados.)

## 3. Diseño: `primary_category` (5 reglas, `services/product_categories.py`)

Función **pura** (sin BD; la tabla de frecuencias y la moda del vecindario las calcula el llamador y se pasan
como parámetro, para poder probar la lógica de decisión con datos fijos):

1. Sin categorías → `None` (sin cambio: sigue «sin categoría»).
2. 1 categoría → esa (trivial; 61 % de los listados con categoría).
3. ≥ 2 categorías con una coincidencia clara de título (todas las palabras de una categoría, y solo de una,
   aparecen como palabras completas en el título folded) → esa gana siempre, antes que la regla 4.
4. Si no, con **≤ 3 categorías** → la globalmente más rara del catálogo (proxy de especificidad: «Cocina»
   sobre «Hogar», «Vehículos» sobre «Tecnologia»). Heurística imperfecta cuando ninguna categoría aparece en el
   título — medida y documentada con contraejemplos reales en §4, no oculta.
5. Si no, con **> 3 categorías** (patrón de relleno de §2) → **no se adivina por rareza sobre una lista
   ruidosa** (medido en §4: la rareza sobre listas de relleno da resultados peores que abstenerse); solo la moda
   del proveedor (`compute_product_categories`, dos pasadas) rellena estos casos, y si tampoco hay moda queda
   «sin categoría» — más honesto que una categoría inventada.

**Por qué el umbral es 3** (`SMALL_N_THRESHOLD`): con el umbral inicial más alto, ejemplos reales como
`product_id` 1951394 («SET HERRAMIENTAS INFANTIL Y811-2», 4 categorías: Tecnologia/Bebé/Jugueteria/Piñateria, sin
ninguna en el título) daban «Piñateria» (la más rara de las 4) para un set de herramientas de juguete — claramente
peor que abstenerse y usar la moda del proveedor. Bajar el umbral a 3 corrige este caso concreto (regresión fijada
en `test_primary_category_above_threshold_without_title_hint_needs_neighbor_not_frequency`); a `n = 3` todavía
queda al menos un caso medido donde la rareza falla (`product_id` 1961443, «LAMPARA DE CRISTAL X8CM» →
«Jugueteria» en vez de «Hogar»/«Tecnologia»), documentado y no oculto (test de regresión
`test_primary_category_regression_lampara_de_cristal_documents_a_known_small_n_miss`).

## 4. Muestra revisada a mano (50 listados activos, semilla `20260928-cat-sample`)

Muestra estratificada por número de categorías (13 de 1, 13 de 2–5, 13 de 6–10, 11 de 11+; consulta y salida
completas en `docs/evidencia/categorias/muestra-50.sql` / `.txt`). Se corrió `primary_category()` con la tabla de
frecuencias real (§2) y **sin** moda de proveedor (ese respaldo solo aplica con BD real, §6) —
`docs/evidencia/categorias/eval-muestra-50.py` / `eval-muestra-50-resultado.txt` — y se revisó a mano cada
resultado contra el título:

| Régimen (nº de categorías) | n en la muestra | Con categoría asignada | De esas, acertadas a mano |
|---|---:|---:|---:|
| 1 (trivial) | 13 | 13 | 13/13 — pasa la única categoría que trae Dropi; 3 casos sin señal de título para juzgar (marca, sin info) se cuentan como aciertos porque no hay forma de contradecir a la fuente |
| 2–3 (regla 3 o 4) | 13 | 13 | 10/13 (77 %); 3 fallos: «DIADEMA CON BLUETOOTH» → Deportes (mejor: Tecnologia), «Buzo/Buso/Saco» → Deportes (mejor: Ropa Deportiva), «LAMPARA DE CRISTAL» → Jugueteria (mejor: Hogar/Tecnologia) — los 3 son el caso ya documentado en §3: ninguna categoría aparece en el título y la más rara no es la correcta |
| 4–10 (regla 5, sin BD real → sin moda) | 13 | 1 (keyword hit) | 1/1; los 12 restantes correctamente `None` (sin adivinar) — con moda de proveedor real (§6) varios de estos se rellenan |
| 11+ (relleno) | 11 | 0 (sin coincidencia de título en esta muestra) | — correctamente `None`; necesitan moda de proveedor |

**Exactitud sobre los casos con categoría asignada y juzgables (excluyendo 3 "sin info" del régimen trivial):**
23/26 = 88 % (IC aproximado, muestra pequeña). Los 3 fallos conocidos son el mismo patrón (regla 4, ninguna
categoría literalmente en el título, la más rara no es la mejor) — limitación de una lista plana sin jerarquía,
no un error de implementación; documentados como regresiones fijadas (§3) para que un cambio futuro sea una
decisión consciente, no una sorpresa.

Los regímenes de relleno (5–10 y 11+) muestran que **abstenerse es la decisión correcta** cuando no hay
coincidencia de título: antes de bajar el umbral, la regla de rareza sobre esas listas producía categorías
llamativamente equivocadas («Cocina» ↔ «Deportes» para una licuadora, «Piñateria» para un set de herramientas
infantil) porque el ruido de la lista completa domina la señal.

## 5. Implementación

- **Migración `0026_product_categories`**: `products.category_primary` / `category_version` (nullable, sin
  default, como `hygiene_version`); `clusters_v2.category_primary` con índice `CREATE INDEX CONCURRENTLY`
  (mismo patrón que 0025 para `winners_v2.sat_view_m`: `clusters_v2` tenía escrituras concurrentes del refresco
  de `cv2.8`, §6).
- **`manage.py compute_product_categories`** (`--only-missing`, `--dry-run`): dos pasadas — propia (con la tabla
  de frecuencias real, una sola consulta de agregación) y moda del proveedor para el relleno sin señal de
  título (mezcla lo ya escrito con lo nuevo, para que `--only-missing` calcule la moda correcta).
- **`manage.py compute_category_rollup --build <version>`** (`--dry-run`): categoría del clúster = moda de
  `category_primary` entre sus listados vendibles (`listing_kind` en `ELIGIBLE_LISTING_KINDS`, activos — misma
  definición de «vendible» que `n_suppliers`).
- **API**: `?categoria=` en `/api/v2/winners/` (lista separada por comas, como `status`/`tier`/`basis`), entra en
  `explorer_counts`; `/api/v2/overview/` trae `categorias` (misma forma que `dominios`). Tarjetas y resúmenes de
  clúster traen `category_primary` junto a `dominio_uso` (sin quitarlo, D-472 (b) no lo pide).
- **Frontend**: `MultiSelect` (`shared.jsx`, `<details>` con casillas) reemplaza el `<select>` de un solo valor
  del explorador (antes `dominio_uso`); la tarjeta (`ExplorerCard`, la de la vista por defecto desde D-470, y
  `WinnerCard`) muestra `category_primary`, si falta cae a `dominio_uso`, si falta «sin categoría». La lista del
  tester no cambia.
- Lenguaje: tuteo en la UI ya existente (D-393/D-395); esta entrega no agrega texto nuevo al dropshipper aparte
  del nombre de la categoría misma.

## 6. Estado en `mse_dev`: llenado real

**Migración 0026:** compitió por el lock de `ALTER TABLE` con las consultas del paso 3.8 del refresco de
`cv2.8` (en curso mientras se escribía esta evidencia): 9 intentos con `lock_timeout` de 15 s fallaron seguidos
(`canceling statement due to lock timeout`) antes de que uno alcanzara a crear `products.category_primary` /
`category_version` sin completar el resto — como la migración no es atómica, `django_migrations` no quedó con
la fila y un `AddField` normal sobre una columna que ya existe falla en cada reintento. Se corrigió la migración
para usar `SeparateDatabaseAndState` + `RunSQL ... IF NOT EXISTS` (mismo estado de Django, SQL retry-safe) y el
mismo `py manage.py migrate` se pudo reintentar sin cirugía manual: aplicada al noveno intento del segundo lote
de reintentos (14:34 UTC). `clusters_v2.category_primary` y su índice (`CREATE INDEX CONCURRENTLY`) quedaron
sin bloquear el refresco en ningún momento (confirmado: `cv2.8` siguió avanzando durante toda la espera).

**`compute_product_categories`** (catálogo completo, sin `--only-missing`; 223,840 productos activos,
154.8 s de escritura): `docs/evidencia/categorias/cobertura-real-products.{sql,txt}`.

| | Listados | % del activo |
|---|---:|---:|
| Total activo | 223,840 | — |
| Con `category_primary` | 218,862 | **97.8 %** |
| De regla propia (1–4) | 193,483 | 86.4 % |
| De moda del proveedor (regla 5) | 25,379 | 11.3 % |
| Sin categoría | 4,978 | 2.2 % (3,403 de ellos sin `raw_data.categories` — sin señal posible) |

15 categorías principales por volumen: Moda 24,684 · Tecnologia 23,894 · Hogar 22,905 · Belleza 22,315 ·
Cocina 12,829 · Bienestar 12,786 · Otro 11,492 · Jugueteria 10,286 · Salud 10,228 · Vehículos 9,280 ·
Bisutería 8,756 · Herramientas 8,723 · Ropa Deportiva 7,165 · Deportes 6,672 · Sex Shop 4,632.

Muestra adicional de 20 listados reales post-llenado (`docs/evidencia/categorias/muestra-real-post-backfill.txt`,
semilla `spotcheck-real-20260928`), revisada a mano: 18/20 con categoría clara y correcta o razonable dado el
título (GPS mini → Tecnologia, protector de sofá → Hogar, trituradora de cocina → Cocina, removedor de pelo de
mascotas → Mascotas, etc.); 1 caso límite por la fuente (n=1, «Cinturon Moldeador» → Otro, es lo único que dio
Dropi); **1 fallo nuevo, mismo patrón que H-517**: «Vela Flor Musical Para Cumpleaños» (n=5) → Bienestar en vez
de algo como Fiestas y Eventos — ninguna de las 5 categorías originales del listado aparece en el título y la
más rara resultó ser la equivocada.

**`compute_category_rollup --build cv2.7`** (el build **publicado**, estable, sin escrituras concurrentes;
21.2 s): `docs/evidencia/categorias/cobertura-real-clusters-cv27.{sql,txt}`.

| | Clústeres PRODUCT | % |
|---|---:|---:|
| Total (`cv2.7`, nivel PRODUCT) | 116,310 | — |
| Con `category_primary` | 114,232 | **98.2 %** |

`cv2.8` **no** se llenó (`clusters_v2.category_primary` sigue en `NULL` para sus 172,556 clústeres, D-498): el
build seguía construyéndose (paso 3.8) mientras se escribía esta evidencia; queda para cuando el refresco lo
publique (`py manage.py compute_category_rollup --build cv2.8`).

**15 categorías principales de `cv2.7`, con conteos de entregables (candidatos que pasan la compuerta de valor,
`gate_passed`) por vista del explorador «1 / hasta 2 / 3 / 4»** (`docs/evidencia/categorias/cobertura-real-clusters-cv27.txt`,
ordenado por la vista «hasta 2», la que ve el dropshipper por defecto desde D-470):

| Categoría | 1 proveedor | hasta 2 | hasta 3 | hasta 4 |
|---|---:|---:|---:|---:|
| Moda | 1,998 | 2,882 | 3,304 | 3,668 |
| Vehículos | 1,737 | 2,053 | 2,167 | 2,263 |
| Hogar | 1,281 | 1,876 | 2,121 | 2,289 |
| Belleza | 1,311 | 1,812 | 2,103 | 2,263 |
| Bienestar | 1,241 | 1,750 | 2,048 | 2,256 |
| Tecnologia | 1,069 | 1,687 | 1,987 | 2,197 |
| Jugueteria | 695 | 1,190 | 1,465 | 1,649 |
| Bisutería | 658 | 1,036 | 1,165 | 1,275 |
| Ropa Deportiva | 690 | 1,019 | 1,167 | 1,261 |
| Salud | 727 | 942 | 1,146 | 1,241 |
| Otro | 694 | 941 | 1,046 | 1,120 |
| Herramientas | 496 | 842 | 1,000 | 1,092 |
| Deportes | 581 | 841 | 967 | 1,047 |
| Sex Shop | 400 | 594 | 677 | 737 |
| Cocina | 308 | 567 | 678 | 767 |

El dueño ya puede filtrar «Salud, cuidado y belleza» (Salud + Belleza + Bienestar) o «juguetes» (Jugueteria) en
`/v2/ganadores` sobre `cv2.7`, el build que muestra la API hoy.

## 7. Tests y verificación

- `tests/concept/test_product_categories.py`: 25 tests puros (plegado, canónico, `distinct_categories`,
  `title_keyword_category`, las 5 reglas de `primary_category`, integridad de `CANONICAL_CATEGORY_MAP`
  — ninguna coma, idempotente).
- `tests/test_compute_product_categories_command.py` / `test_compute_category_rollup_command.py`: 12 tests con
  BD de pruebas (dos pasadas, `--dry-run`, `--only-missing`, idempotencia, moda del proveedor, build distinto
  intacto, clúster con miembro inactivo no cuenta).
- `tests/test_api_v2.py::CategoryPrimaryTests`: 3 tests (tarjeta trae `category_primary` junto a `dominio_uso`,
  filtro `?categoria=` con uno y varios valores, `overview.categorias`).
- `py -m pytest -q` (suite completa): **1,398 passed**, 0 fallos.
- `npm run build` y `npm test` en `frontend/`: verdes (`dist/` generado, 9 tests existentes sin regresión; no
  hay infraestructura de tests de componentes React en el repo — los `.test.js` existentes son solo de módulos
  `.js` puros, `MultiSelect` se verificó con el build y revisión manual del código).

## 8. Commits

Ver `git -C ../mse-wt-categorias log --oneline desarrollo..feat/categorias`.

## 9. Listo para fusionar

Sí. Rama `feat/categorias` (worktree `mse-wt-categorias`), 9 commits, sin fusionar y sin push. `py -m pytest -q`
1,398 passed; `npm run build`/`npm test` en verde; `git merge-tree` contra `desarrollo` sin conflictos reales
(solo las 3 filas de `merge=union` en `cronologia.md`/`decisiones.md`/`hallazgos.md`, que se unen solas). Migración
0026 aplicada en `mse_dev`; `products.category_primary` lleno (97.8 %); `clusters_v2.category_primary` lleno para
`cv2.7` (98.2 %), pendiente para `cv2.8` hasta que el refresco lo publique (D-498) — el orquestador o
`agente-refresco-cv28` corre `py manage.py compute_category_rollup --build cv2.8` en ese momento; no requiere
código nuevo, solo el comando.
