# Evidencia · Modo `deep` del scraper de catálogo de Dropi (agente-scraper-profundo, 2026-09-25)

> Escrita por el orquestador a partir del informe del agente-scraper-profundo (el código vive en el repo DropTools,
> no en este). Sin credenciales ni correos. Cubre H-230 (tamaño del catálogo) citado en `estado-actual.md`.

## Dónde está el código
- Repo `C:\Users\guerr\Documents\DropTools`, rama **`feat/scraper-catalog-deep`**, worktree `C:\Users\guerr\Documents\DropTools-wt-scraper`, commit final del agente `9ff5796b` (6 commits sobre `14f090b9`; sin fusionar ni push).
- Nuevo: `backend/core/domains/winner_products/workers/scraper_components/deep_catalog.py` (paginación, ritmo, reintentos 429/401/403/red, estado reanudable, publicación por tramos, navegación «humana», ocultado de email/JWT en el log) y `backend/core/tests/test_deep_catalog.py` (40 tests con `test_scraper.py`).
- Modificados: `scraper.py` (`SCRAPER_MODE=deep` / `--mode deep`; el modo estándar no cambia), `product_normalizer.py` (`bump_page_param_in_body` acepta `startData`/`pageSize`, `offset`, `skip`, `pageNumber`…), `constants.py`, `scraper_components/__init__.py`.

## Cómo funciona
1. Login compartido con el reporter (contraseña + TOTP), un solo login por pasada.
2. Abre `/dashboard/search` y captura la **primera** petición real `POST https://api.dropi.co/api/products/v4/index` como plantilla del body (claves: `country, favorite, get_stock, no_count, pageSize, privated_product, search_type, startData, userVerified, with_collection`); solo avanza `startData` de 60 en 60. `no_count` se invierte en la primera página, pero Dropi devuelve `count: null` siempre (H-230).
3. Peticiones con `page.evaluate(fetch)` desde una página de app.dropi.co (cabeceras `accept, accept-language, content-type, x-authorization, x-captcha-token`); `context.request` daba 403.
4. Ritmo: espera uniforme 3.5–7.5 s entre páginas (hoy se usó 2–4 s), pausa larga 20–45 s cada 12–20 páginas, backoff 60 s × intento en 429 (máx 4; racha de 3 → 300 s), re-login en 401/403, 3 reintentos de red. Cada ≈ 15 páginas abre un detalle de producto al azar o hace scroll.
5. Publica `RAW_DIR/raw_products_<UTC>_deep_s<ini>-<fin>.jsonl` cada 20 páginas (`.partial` → `os.replace`) y guarda `RAW_DIR/deep_state/state.json` (`start`, `pages_done`, `seen_total`, `status`, archivos) para reanudar; `catalog_meta.json` con las claves observadas y la estimación del catálogo.
6. Sin enriquecimiento por defecto (`SCRAPER_DEEP_ENRICH=0`): el ítem del índice ya trae `id, sku, name, type, sale_price, suggested_price, gallery[].urlS3, user (proveedor con plan y tienda), categories, warehouse_product[].stock, variations`; no trae `stock` plano, `is_active`, fecha de creación ni ventas.

## Comando (desde `DropTools-wt-scraper/backend`)
```
export POSTGRES_HOST=localhost POSTGRES_PORT=5433 PGCLIENTENCODING=LATIN1 PYTHONIOENCODING=utf-8 PYTHONUTF8=1 DROPI_NO_PROXY=1 BOT_BANDWIDTH_FILTER_ENABLED=false BOT_KILL_ANIMATIONS_ENABLED=false SCRAPER_HEADLESS=true RAW_DIR="C:/Users/guerr/Documents/market-saturation-engine/raw_data" SCRAPER_MODE=deep [SCRAPER_DEEP_START=0] [SCRAPER_DEEP_MIN_WAIT=2 SCRAPER_DEEP_MAX_WAIT=4]
C:/Users/guerr/Documents/DropTools/venv/Scripts/python.exe manage.py unified_product_winner --stage scraper 2>&1 | sed -u -E 's/[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}/<email-oculto>/g' > raw_data/logs/scraper-deep-full-<ts>.log
```
Sin `SCRAPER_DEEP_START` reanuda desde `state.json`; con `SCRAPER_DEEP_START=N` empieza una pasada nueva desde ese offset (y sustituye el estado, H-302). Código de salida 0 en `completo`/`max_pages`/`orden_inestable`; 1 en `abortado_*`.

## Resultados del día (H-230, H-217)
| corrida | páginas | productos únicos | repetidos | 429 | duración | resultado |
|---|---:|---:|---:|---:|---|---|
| 3 pruebas de humo (08:00–08:16) | 24 | 1,257 (692 proveedores) | 0 | 0 | 10 min | 92 % no estaban en la BD |
| pasada completa 08:23 → 13:49 | 1,745 | 75,467 | 14,900 | 0 | 5 h 26 min | abortada por HTTP 400 transitorio en `startData = 104,700` |
| sonda 104,760–105,000 | 4 | 201 | 0 | 0 | 1 min | OK |
| reanudación 13:56 → ≈ 23:10 | ≈ 2,940 | ≈ 108,000 | creciente (≈ 50 % al final del rango) | 0 | ≈ 9 h | `completo` esperado con la primera página vacía |

- Tamaño del catálogo: primer offset vacío ≈ 281,280 → ≈ 239,000 productos (estimación del agente por sondeo); la captura–recaptura entre pasadas (H-280, `docs/research/05-anexo-mediciones-2026-09-25.md`) da **≈ 243,000** y ≈ 7,180 cuentas de proveedor.
- El orden «Aleatorio» se comporta como muestreo con reemplazo (H-217, H-280): una pasada completa cubre ≈ 63 %, dos ≈ 86 %. La cobertura completa exigiría recorrer proveedor por proveedor (≈ 9,700 peticiones, ≈ 24 h) u ordenar el índice (`order_by=created_at`, parche del agente denegado por el clasificador de permisos).
- Límite de Dropi observado: 50 peticiones por ventana (cabecera de rate limit); con esperas de 2–4 s se usaron ≈ 12/min sin ningún 429 en todo el día.

## Pendientes
- Reintentar el mismo offset ante HTTP 400 antes de abortar (hoy solo reintenta 429/401/403/red).
- Estrategia por proveedor (`SCRAPER_DEEP_STRATEGY=supplier`) u orden estable: requieren autorización del dueño (denegaciones del 25 de septiembre, cronología 09:05).
- Fusionar `feat/scraper-catalog-deep` en la rama de trabajo de DropTools (decisión del dueño; hoy corre desde el worktree).
