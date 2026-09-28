# Censo del catálogo por proveedor: modo `census` del scraper (D-523)

- **Fecha:** 2026-09-28, 14:50–15:40 (hora de Bogotá). **Actor:** agente-censo (rango H-590…H-594, D-570…D-574).
- **Código (DropTools):** rama `feat/scraper-census-supplier`, creada desde `feat/scraper-catalog-deep@9ff5796b`, en el
  worktree `C:/Users/guerr/Documents/DropTools-wt-censo`. Commits `f365d53c` (refactor del deep, sin cambio de
  comportamiento), `f385aaa7` (modo census) y `5f9dabc7` (docstring). **Sin fusionar ni push.** No se tocó
  `DropTools-wt-scraper` ni el checkout `DropTools`, desde donde corre la pasada 3b.
- **Red:** ninguna petición a Dropi. Mientras tanto la pasada 3b corría con la misma cuenta (H-542).
- **BD:** `mse_dev`, solo lectura (`sql_ro.py`).
- **Tests:** `core/tests/test_census_supplier.py`: 27 passed. `test_deep_catalog.py`: 39 passed. En total, 66 en 2.4 s.
- **Datos crudos:** [`censo-proveedor/`](censo-proveedor/), generados por los scripts que están en esa misma carpeta.
  Este documento está escrito a mano a partir de esos archivos.

## 1. Diseño (D-570, D-571)

`SCRAPER_MODE=census` en el worker `scraper.py`, junto a `standard` y `deep`. Usa el mismo login y el mismo bootstrap,
que abre `/dashboard/search` y captura la primera petición a `v4/index` como plantilla. También comparte las esperas,
la política de 429/401/403/red y la navegación humana (`DeepConfig`, variables `SCRAPER_DEEP_*`). El manual completo
está en el docstring de `scraper_components/census_supplier.py`.

| Paso | Qué hace | Salida |
|---|---|---|
| A. Lista de proveedores | `GET https://api.dropi.co/api/users/getDataProductsSuplier?type_user=SUPPLIER&result_number=30&start=<k>&textToSearch=&user_verified=null&orderby=random&category_name=` (la URL que vio el orquestador en la web). Pagina `start` de 30 en 30 hasta `count` y deduplica por `id`. Como el orden es aleatorio, repite barridos hasta cubrir `count` con un 1 % de tolerancia. Para a los 6 barridos, o antes si un barrido aporta < 0.2 %. | `raw_data/deep_state/suppliers_<UTC>.json`: `{id: products_count}` más `count`, `unique`, `sweeps` y Σ `products_count`. Se reutiliza si tiene ≤ 12 h. |
| B. Catálogo por proveedor | El cuerpo capturado de `v4/index` más `supplier_id: <id>` detrás de `startData`, tal como lo arma la web (§2.1). Sin `order_by`, que es el «Aleatorio» de la web. Avanza `startData` de 60 en 60 y termina en una página vacía, o al pasar `products_count` con una página incompleta. Si faltan productos y el barrido trajo repetidos, hace un segundo barrido. Cola ordenada por `products_count` descendente; salta los que tienen 0. | JSONL en el **formato del deep** (`normalize_product`): `raw_data/raw_products_<UTC>_census_q<ini>-<fin>.jsonl` (`censusinc` en el incremental). Cada tramo tiene ~20 páginas y solo proveedores completos. |
| Estado | `raw_data/deep_state/census_state.json`: cola, `pos` publicado y, por proveedor, `done`/`failed` con esperados, obtenidos, páginas, repetidos, ajenos, estado y fecha. Reanudar = relanzar el mismo comando. | No toca `state.json` ni `catalog_meta.json` del deep. |
| Cobertura | Σ `products_count` frente a únicos obtenidos, por proveedor (`ok`, `corto`, `excede`, `vacio`, `sin_conteo`) y en total. Incluye los 50 mayores faltantes y los desaparecidos. | `raw_data/deep_state/census_coverage_<run>.json` |
| Incremental | `SCRAPER_CENSUS_INCREMENTAL=1`: rehace el paso A y censa solo los nuevos, los de conteo distinto al que tenían cuando se censaron (`done`) y los fallidos. Con `SCRAPER_CENSUS_MAX_AGE_DAYS=N` añade los censados hace más de N días. Informa los que desaparecieron de la lista. | `censusinc_q…` |

Salvaguardas (D-572):

- Si en la primera página de uno de los 3 primeros proveedores el 80 % o más de los ítems son de otro proveedor, el
  servidor ignora el filtro. La corrida aborta con `filtro_ignorado` en vez de bajar el catálogo aleatorio.
- Un 400 o un `isSuccess=false` se reintenta una vez en el mismo offset. Si vuelve a fallar, el proveedor pasa a
  `failed` y el censo sigue; 5 fallidos seguidos abortan. Esto implementa la mejora pendiente de H-217 para el censo.
- Solo se borran los `.partial` propios (`raw_products_*_census*_q*.jsonl.partial`), nunca los del deep.
- Sin enriquecimiento de detalle (H-210): `SCRAPER_DEEP_ENRICH` se ignora.

La prueba de 3 proveedores es una corrida de alcance **parcial**. Las corridas parciales (ids explícitos, tope de
proveedores o tope de páginas de la lista) nunca se reanudan como si fueran el censo y no dejan una instantánea
reutilizable: la suya se llama `…_parcial.json`. Sí conservan lo censado en `done`.

## 2. Lo verificado sin red

### 2.1 El filtro por proveedor está en el bundle público de Dropi (H-590)

Fuente: copia local de los chunks públicos de `app.dropi.co` bajados el 2026-09-25 por otra sesión (scratchpad
`37ab6582-…/scratchpad/chunks/6559.js` y `main.js`, fuera del repo). Los fragmentos están en
[`censo-proveedor/bundle-extractos.txt`](censo-proveedor/bundle-extractos.txt), generados con `extract_bundle.py`.

- **Cajón «productos del proveedor»** (chunk 6559, offset 109,176). El cuerpo es `{pageSize, startData,
  supplier_id: Number(this.supplierId), country, privated_product: false, userVerified: false, favorite: false,
  with_collection: true, get_stock: false, no_count: true, search_type: "simple"}`, con `pageSize = 30`. «Ver más» hace
  `startData += pageSize`, y el fin llega con la primera respuesta vacía. Lee `objects.products` u `objects`.
- **Página `/dashboard/provider/:id`** (offset 1,408,854). Su `getParams()` manda `supplier_id: this.id` más filtros
  opcionales y `order_by`/`order_type` del desplegable. El orden por defecto es `{name: "Aleatorio", value: undefined}`
  (offset 1,405,698), y `JSON.stringify` omite ese valor: **el «Aleatorio» de la web no manda `order_by`**. El censo
  tampoco lo manda, así que no cambia el orden (skill §1).
- **Lista de proveedores:**
  - `getDataProductsSuplier(type_user, result_number, start, textToSearch, user_verified, orderby, category_name,
    categories_id)` es un GET (`main.js`, offset 286,072).
  - `/dashboard/providers` usaba en ese bundle `POST /users/getDataProductsSuplierFilter` con `{start, result_number: 40,
    favorite, category, city_ids, textToSearch, category_user_id}`, sin `orderby` ni `count`. Queda como alternativa:
    `SCRAPER_CENSUS_LIST_SOURCE=filter`.
- **Logs de red del scraper** ([`red-proveedores.txt`](censo-proveedor/red-proveedores.txt), 14 archivos, 25–28 sep):
  - Hay 80 `GET getDataProductsSuplier` 200, todos con `start=0`, `result_number=30`, `orderby=random` y
    `categories_id` 1 o 6: son los carruseles del panel que la web carga sola.
  - Hay 454 `GET products/supplier/v1?user_id=…`.
  - `v4/index`: 11,980 × 200, 1 × 429 y 1 × 400.
  - Los logs **no guardan cuerpos**, así que `supplier_id` no se puede comprobar ahí.

### 2.2 `v4/index` nunca devuelve una página llena (H-592)

[`items-por-pagina.txt`](censo-proveedor/items-por-pagina.txt), generado con `items_por_pagina.py` (nuevos +
repetidos por línea `page` del log):

| Log | Páginas | Con 60 ítems | Mínimo | Moda |
|---|---:|---:|---:|---:|
| Pasada 1 (25 sep) | 1,745 | 0 | 42 | 52 |
| Pasada 3b (28 sep, hasta las 15:25) | 330 | 0 | 44 | 53 |

Con `pageSize = 60` el índice entrega de 42 a 59 ítems y el offset avanza 60: se ocultan ≈ 13 % de las filas de cada
página. Por eso el censo no toma una página corta como final: un proveedor termina en una página vacía o cuando
`startData` pasa su `products_count`. Si `products_count` cuenta esas filas ocultas, lo obtenido quedará ≈ 13 % por
debajo y la cobertura dirá `corto`. La prueba de §3.1 lo aclara con `products_count`, `api_count` y lo obtenido.

### 2.3 El catálogo nuevo de Dropi pagina con semilla, pero no para Colombia (H-594)

En el mismo bundle hay una ruta nueva del catálogo, `getProductListCatalogoGo`: `POST <api_go>/produit/<user_id>/search`.
Manda `seed` y guarda `data.seed` de la respuesta, así que el «Aleatorio» de esa ruta es reproducible entre páginas.
Solo la usan `countriesAllowedGoPath = [PARAGUAY]` y los betatesters. La cuenta de Colombia va por `v4/index`, sin
semilla, y eso explica las repeticiones del deep. No se usa: cambiar de ruta o de orden lo decide el dueño (skill §1).

### 2.4 Coste esperado (H-591)

- **Proveedores y productos en `mse_dev`** ([`censo-dist.txt`](censo-proveedor/censo-dist.txt), 15:22):
  - 8,101 cuentas y 231,719 productos.
  - Con páginas de 60 hacen falta Σ(n/60 + 1) = **10,711 peticiones** como mínimo.
  - 7,434 proveedores caben en una página; 46 tienen más de 600 productos.
  - Tamaño por proveedor: máximo 7,004, mediana 4, p90 48, p99 426.
- **Ritmo real de `v4/index`** con esperas de 2–4 s ([`ritmo-v4index.txt`](censo-proveedor/ritmo-v4index.txt)):

  | Log | Tramo | Mediana entre páginas | Media |
  |---|---|---:|---:|
  | Pasada 1, desde `start = 0` | 150 páginas | 8.85 s | 10.81 s |
  | Pasada 1 reanudada, desde 105,000 | 150 páginas | 8.89 s | 10.84 s |
  | Pasada 3b, desde 108,480 | 315 páginas | 9.54 s | 11.96 s |

  La respuesta tarda ≈ 5–6 s **con cualquier offset**: no es el `OFFSET` profundo, es la consulta aleatoria. No se sabe
  cuánto tarda con `supplier_id`.

| Corrida | Peticiones | Duración estimada (no medida) |
|---|---|---|
| Prueba de 3 proveedores (`spread`) | 1 de la lista + 3–15 del catálogo + 1 de bootstrap | 2–5 min más el login |
| Paso A, lista de proveedores | ⌈count/30⌉ por barrido (≈ 270–400 si hay 8–12 mil cuentas) × 1–6 barridos | 25–70 min por barrido; 1–6 h si la lista se re-baraja en cada petición |
| Censo completo | ≈ 10,700–12,500 peticiones (más un segundo barrido en los ≈ 46 grandes si su orden es aleatorio) | **18–38 h** (6–11 s por petición) |
| Primer censo «por huecos» (D-574) | lista + proveedores cuyo `products_count` ≠ productos activos en `mse_dev` | no estimable sin la lista; en proporción a los que difieren |
| Incremental nocturno | lista + cientos de proveedores cambiados | 1–2 h si la lista necesita un solo barrido; más si se re-baraja |

El censo completo no es más rápido que una pasada deep (15–17 h). A cambio **termina**, da cobertura verificable por
proveedor y deja la base para incrementales. El objetivo de 30–60 min para el incremental (D-523) depende de la lista.
Si un barrido basta, o si Dropi acepta un `result_number` mayor, se alcanza; si la lista se re-baraja en cada
petición, no.

### 2.5 Tests sin red (27)

Los tests simulan la lista de proveedores y un `v4/index` con el filtro: orden aleatorio de la lista, orden aleatorio
dentro de un proveedor, páginas con ítems ocultos, filtro ignorado y guiones de 400/429/`isSuccess=false`. Cubren:

- construcción de peticiones: URL de la lista idéntica a la de la web salvo `start`/`result_number`; `supplier_id`
  detrás de `startData` y nada más cambia; sin `order_by`; `no_count` invertido solo con `SCRAPER_CENSUS_COUNT`;
- paginación de la lista con `count` y sin él, con varios barridos si el orden es aleatorio (40 proveedores: 5 barridos
  y 20 páginas para llegar al 100 %);
- censo de un proveedor:
  - 130 productos: páginas 0, 60 y 120;
  - 60 productos: una página llena y otra vacía;
  - páginas incompletas a mitad del proveedor, que no lo terminan;
  - segundo barrido si hay repetidos (150 aleatorios: 140 tras 2 barridos, estado `corto`);
- formato JSONL igual al de `normalize_product`, nombres `census_q…` y tramos solo con proveedores completos;
- instantánea y cobertura;
- reanudación tras una parada: sigue en el proveedor siguiente sin volver a listar y sin ids duplicados;
- `SCRAPER_DEEP_MAX_PAGES` como tope entre proveedores;
- incremental: nuevos, cambiados, desaparecidos, sin cambios, línea base externa y `MAX_AGE_DAYS`;
- salvaguardas: filtro ignorado, 400 una vez (reintento), 400 dos veces (salta y el incremental lo reintenta),
  `isSuccess=false`, racha de fallos, 429 en la lista con el backoff del deep;
- `SCRAPER_CENSUS_LIST_ONLY` no toca `census_state.json`, y la limpieza respeta los `.partial` del deep;
- la corrida parcial `spread` elige mínimo, mediana y máximo y no se reanuda como total;
- `--mode census` en el worker.

Además, una mutación (quitar `supplier_id` del cuerpo) hace fallar los tests principales.

```bash
cd C:/Users/guerr/Documents/DropTools-wt-censo/backend
DEBUG=True C:/Users/guerr/Documents/DropTools/venv/Scripts/python.exe -m pytest \
  core/tests/test_census_supplier.py core/tests/test_deep_catalog.py -q -p no:cacheprovider
# 66 passed, 10 warnings in 2.42s
```

`DEBUG=True` hace falta porque el worktree nuevo no tiene `.env` y la configuración de producción pide `SECRET_KEY` y
la contraseña de la BD. Con `DEBUG=True` usa valores de desarrollo y no lee ningún secreto (H-593).

## 3. Comandos exactos (para el orquestador, **cuando termine la 3b**; una sola corrida a la vez)

### 3.0 Preparación (una vez)

El worktree nuevo necesita el mismo `.env` que usa la pasada. Se copia sin leerlo, como se hizo con
`DropTools-wt-scraper` el 25:

```bash
cp C:/Users/guerr/Documents/DropTools-wt-scraper/.env C:/Users/guerr/Documents/DropTools-wt-censo/.env
```

### 3.1 Prueba de 3 proveedores

La prueba usa una página de la lista y 3 proveedores repartidos por tamaño: mínimo, mediana y máximo de esa página.
Con `SCRAPER_CENSUS_COUNT=1` la primera página de cada proveedor pide el conteo:

```bash
cd "C:/Users/guerr/Documents/DropTools-wt-censo/backend" && export POSTGRES_HOST=localhost POSTGRES_PORT=5433 \
  PGCLIENTENCODING=LATIN1 PYTHONIOENCODING=utf-8 PYTHONUTF8=1 DROPI_NO_PROXY=1 BOT_BANDWIDTH_FILTER_ENABLED=false \
  BOT_KILL_ANIMATIONS_ENABLED=false SCRAPER_HEADLESS=true \
  RAW_DIR="C:/Users/guerr/Documents/market-saturation-engine/raw_data" \
  SCRAPER_MODE=census SCRAPER_DEEP_MIN_WAIT=2 SCRAPER_DEEP_MAX_WAIT=4 \
  SCRAPER_CENSUS_LIST_MAX_PAGES=1 SCRAPER_CENSUS_MAX_SUPPLIERS=3 SCRAPER_CENSUS_PICK=spread SCRAPER_CENSUS_COUNT=1 && \
C:/Users/guerr/Documents/DropTools/venv/Scripts/python.exe manage.py unified_product_winner --stage scraper 2>&1 \
  | sed -u -E 's/[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}/<email-oculto>/g' \
  > "C:/Users/guerr/Documents/market-saturation-engine/raw_data/logs/scraper-census-prueba3-$(date +%Y%m%d-%H%M%S).log"; \
echo "EXIT=$?"
```

Qué mirar en el log:

1. `LOGIN EXITOSO` y `Plantilla capturada: POST /api/products/v4/index`.
2. `[census] lista barrido 1 start=0 +30 … únicos=30/<count>`: `<count>` es el número de proveedores de Dropi.
3. `Instantánea suppliers_<UTC>_parcial.json`.
4. Tres líneas `[census] prov i/3 id=… esperados=… obtenidos=… ajenos=0 ok|corto`.
5. `Resumen census: estado=completo …`.

Si sale `filtro_ignorado`, el cuerpo del catálogo no filtra con `supplier_id`: **no lanzar el censo** y revisar el
cuerpo que manda la web en `/dashboard/provider/<id>`.

Después de la prueba, antes de decidir:

- **La lista:** en `raw_data/deep_state/suppliers_*_parcial.json` mirar si `products_count` viene en todos los
  proveedores.
- **La cobertura:** en `census_coverage_<run>.json`, `run.expected` frente a `run.got` y `api_count` por proveedor en
  `census_state.json` (`done`).
- **El ritmo:** los intervalos entre líneas `[census]` dan el tiempo de respuesta de `v4/index` con filtro, que
  decide la estimación de §2.4.

### 3.2 Lista de proveedores sola (mide los barridos de la lista; sin catálogo)

Es el mismo comando de §3.1, cambiando las cuatro variables `SCRAPER_CENSUS_*` por `SCRAPER_CENSUS_LIST_ONLY=1` y el
nombre del log por `scraper-census-lista-…`. En el log, cada `Barrido k de la lista: +n nuevos, d repetidos → U
únicos (x % de count)` dice si la lista se re-baraja: con `d ≈ 0` en el barrido 1, un barrido basta. Deja
`suppliers_<UTC>.json`, que el censo reutiliza durante 12 h.

### 3.3 Censo completo (reanudable)

Es el mismo comando de §3.1 con **solo** `SCRAPER_MODE=census` como variable del censo, y el log
`scraper-census-full-$(date +%Y%m%d-%H%M%S).log`. Si se corta, se relanza igual y reanuda en el proveedor de
`census_state.json` → `pos`. `SCRAPER_CENSUS_RESTART=1` descarta una corrida a medias.

### 3.4 Primer censo «por huecos» (opcional, D-574 propuesta)

En lugar del censo completo, se censa solo donde `products_count` difiere de lo que `mse_dev` ya tiene:

```bash
cd C:/Users/guerr/Documents/market-saturation-engine
py .claude/skills/mse-contexto/scripts/sql_ro.py -f docs/evidencia/censo-proveedor/baseline-mse.sql | sed -n 2p \
  > raw_data/deep_state/baseline_mse.json          # {supplier_id: productos activos}; 8,101 proveedores a las 15:2x
# y el comando de §3.1 con: SCRAPER_MODE=census SCRAPER_CENSUS_INCREMENTAL=1 \
#   SCRAPER_CENSUS_BASELINE="C:/Users/guerr/Documents/market-saturation-engine/raw_data/deep_state/baseline_mse.json"
```

### 3.5 Incremental nocturno

Es el comando de §3.1 con `SCRAPER_MODE=census SCRAPER_CENSUS_INCREMENTAL=1`. Opcionalmente se añade
`SCRAPER_CENSUS_MAX_AGE_DAYS=30` para re-censar cada mes lo que no cambió de conteo, porque las altas y bajas que se
compensan no mueven `products_count`.

### 3.6 Estado y cobertura (solo lectura)

```bash
MSE=C:/Users/guerr/Documents/market-saturation-engine
py -c "import json;s=json.load(open('$MSE/raw_data/deep_state/census_state.json'));[s.pop(k) for k in ('done','failed','queue','files')];print(json.dumps(s,ensure_ascii=False,indent=1))"
py -c "import json,glob;f=sorted(glob.glob('$MSE/raw_data/deep_state/census_coverage_*.json'))[-1];d=json.load(open(f));print(f,d['status'],d['run'],d['list'].get('count'),d['list'].get('sum_products_count'))"
# En mse_dev, después de que el loader cargue los census_q…: productos vistos desde el inicio del censo (UTC)
echo "SELECT count(*) AS vistos, count(*) FILTER (WHERE created_at >= '<started_at>') AS altas FROM products WHERE last_seen_at >= '<started_at>';" \
  | py $MSE/.claude/skills/mse-contexto/scripts/sql_ro.py
```

`<started_at>` es el de `census_state.json`, en UTC. La cifra se compara con Σ `products_count` de la instantánea y
con `products_estimate` de `catalog_meta.json`.

## 4. Lo no verificado y los riesgos

| Qué | Estado | Cómo se sabrá |
|---|---|---|
| Que `v4/index` aplique `supplier_id` con el cuerpo que captura el deep | **no verificado**. La web lo manda igual (§2.1). Si no se aplica, la salvaguarda aborta en la primera página | prueba §3.1 |
| Que la lista `getDataProductsSuplier` traiga `products_count` y `count`, y cuántas cuentas lista | lo vio el orquestador en el navegador (28 sep); **no medido** aquí | prueba §3.1 / §3.2 |
| Si `orderby=random` re-baraja en cada petición | desconocido; decide 1 o 6 barridos de la lista | §3.2 |
| Si `products_count` cuenta solo lo visible en el catálogo | desconocido. El índice oculta ≈ 13 % de cada página (H-592); si el conteo incluye esas filas, habrá `corto` sistemáticos, que la cobertura mostrará | prueba §3.1 (`products_count`, `api_count` y obtenidos) |
| Tiempo de respuesta con filtro | desconocido; la estimación va de 18 a 38 h por eso | prueba §3.1 |
| Orden aleatorio dentro de un proveedor grande | posible. Se cubre con un segundo barrido si hubo repetidos; los `corto` quedan en la cobertura | censo completo |
| `result_number` mayor que 30 en la lista | **no probado ni activado**. Reduciría las peticiones de la lista, pero se aparta de lo que manda la web: lo decide el dueño | — |
| Carga del catálogo sin palabra clave en el bootstrap | el censo la hace como el deep. Con otra pasada viva coincidió con un corte (H-542): **nunca en paralelo** | — |

## 5. Archivos

- DropTools (rama `feat/scraper-census-supplier`):
  - `backend/core/domains/winner_products/workers/scraper_components/census_supplier.py` (nuevo; el docstring es el
    manual);
  - `…/scraper_components/deep_catalog.py` (`open_catalog_session`; `_fetch_with_policy(fetch=…)`);
  - `…/workers/scraper.py` (`SCRAPER_MODE=census`, `--mode census`);
  - `…/scraper_components/__init__.py`;
  - `backend/core/tests/test_census_supplier.py` (nuevo).
- MSE: este documento y `docs/evidencia/censo-proveedor/`:
  - `bundle-extractos.txt` y `extract_bundle.py`;
  - `red-proveedores.txt` y `red_proveedores.py`;
  - `ritmo-v4index.txt` y `ritmo_v4index.py`;
  - `items-por-pagina.txt` y `items_por_pagina.py`;
  - `censo-dist.sql` y `censo-dist.txt`;
  - `baseline-mse.sql`.
