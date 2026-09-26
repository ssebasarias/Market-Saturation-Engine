---
name: mse-scraper-dropi
description: Úsala para operar el scraper del catálogo de Dropi que alimenta a MSE (repo DropTools, modo deep por API) y su carga en MSE - comprobar si una pasada sigue viva, lanzarla, reanudarla tras un 400/429, sondear un offset, empezar una pasada nueva, vigilar repetidos del orden aleatorio, operar el loader daemon, y hacer sondas de búsqueda con sesión real en Dropi. También para medir la cobertura cuando una pasada termina.
---

# Scraper de Dropi (modo `deep`) y loader de MSE

El scraper **vive en DropTools**; MSE solo consume `raw_data/*.jsonl` con el loader (D-180). Manual técnico completo:
el docstring de `deep_catalog.py` (variables `SCRAPER_DEEP_*`) y el del worker `scraper.py`.

| Pieza | Dónde |
|---|---|
| Código del modo `deep` | `C:/Users/guerr/Documents/DropTools-wt-scraper/backend/core/domains/winner_products/workers/scraper_components/deep_catalog.py` (rama `feat/scraper-catalog-deep` de DropTools, `9ff5796b`, **sin fusionar en DropTools**) |
| Tests | `DropTools-wt-scraper/backend/core/tests/test_deep_catalog.py` (sin red) |
| Salida | `market-saturation-engine/raw_data/raw_products_<UTC>_deep_s<ini>-<fin>.jsonl` (tramos de 20 páginas, publicación atómica `.partial` → `os.replace`) |
| Estado reanudable | `raw_data/deep_state/state.json` (`start` = último offset publicado, `cursor`, `status`, `pages_done`, `products_estimate`) |
| Metadatos del catálogo | `raw_data/deep_state/catalog_meta.json` (endpoint `POST https://api.dropi.co/api/products/v4/index`, claves del body, `products_estimate` ≈ 239,056, primer offset vacío ≈ 281,280) |
| Logs | `raw_data/logs/scraper-deep-full-<AAAAMMDD-HHMMSS>[-resume].log`, `scraper-deep-probe-<offset>.log`, `scraper-deep-smoke-*.log` |

## 1. Reglas duras

- **Credenciales:** viven solo en DropTools (cuenta admin, usuario id 2 de `droptools_db`); el scraper las lee él
  mismo y el lanzamiento oculta el correo en el log (§3). Nunca las lea, cite, imprima ni copie al repo, la bitácora o un mensaje (D-003).
- **Una sola pasada a la vez** y nada del modo estándar en paralelo: el enriquecimiento de detalle comparte el cupo
  del usuario con `v4/index` y provoca 429 (H-210).
- **Ritmo:** esperas de 2–4 s entre páginas (así corrió todo el 2026-09-25: 0×429, `X-RateLimit-Remaining` 43–49 de
  50). El clasificador de permisos **denegó** acelerar a 1.2–2.6 s y fijar `order_by=created_at` («Third-Party
  Attack», cronología 09:05): no se reintenta; lo decide el dueño.
- **Sin enriquecimiento** por defecto (`SCRAPER_DEEP_ENRICH=0`): el detalle se hará después y solo para candidatos (D-180 (3)).

## 2. ¿Sigue viva la pasada? (solo lectura)

```powershell
Get-CimInstance Win32_Process -Filter "Name='python.exe'" | Where-Object { $_.CommandLine -like '*--stage scraper*' } |
  Select-Object ProcessId, CreationDate, CommandLine
```
```bash
MSE=C:/Users/guerr/Documents/market-saturation-engine
tail -3 "$(ls -t $MSE/raw_data/logs/scraper-deep-full-*.log | head -1)"
py -c "import json;s=json.load(open('$MSE/raw_data/deep_state/state.json'));s.pop('files');print(s)"
ls $MSE/raw_data/*.jsonl $MSE/raw_data/*.partial 2>/dev/null | tail -3      # tramos aún no cargados
```

Cómo leer una línea del log:
`[deep] page 4300/~4688 start=257940 +29 dup=23 total=102136 429=0 eta=1h12m rl=47/50`
= página (numerada por offset / 60) de ≈ 4,688 estimadas; offset; ítems nuevos; repetidos en esa página; únicos
**de esta corrida del proceso**; 429 acumulados; ETA; `X-RateLimit-Remaining`/límite.

Fin normal: `Página vacía en start=… → fin del catálogo` y `status: completo` en `state.json`. Aborto: `Pasada
abortada (abortado_http_400)` o similar; el tramo parcial se publica igual (13:49 del 2026-09-25: `s104400-104700`).

## 3. Lanzar o reanudar una pasada

Desde el worktree del scraper, con el Python del venv de DropTools, en segundo plano (herramienta Bash con
`run_in_background: true`). Es el comando **exacto** de la pasada en curso, leído de la línea de comandos del proceso
vivo (22:18 del 2026-09-25; se lanzó a las 13:53):

```bash
cd "C:/Users/guerr/Documents/DropTools-wt-scraper/backend" && export POSTGRES_HOST=localhost POSTGRES_PORT=5433 \
  PGCLIENTENCODING=LATIN1 PYTHONIOENCODING=utf-8 PYTHONUTF8=1 DROPI_NO_PROXY=1 BOT_BANDWIDTH_FILTER_ENABLED=false \
  BOT_KILL_ANIMATIONS_ENABLED=false SCRAPER_HEADLESS=true \
  RAW_DIR="C:/Users/guerr/Documents/market-saturation-engine/raw_data" \
  SCRAPER_MODE=deep SCRAPER_DEEP_MIN_WAIT=2 SCRAPER_DEEP_MAX_WAIT=4 && \
C:/Users/guerr/Documents/DropTools/venv/Scripts/python.exe manage.py unified_product_winner --stage scraper 2>&1 \
  | sed -u -E 's/[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}/<email-oculto>/g' \
  > "C:/Users/guerr/Documents/market-saturation-engine/raw_data/logs/scraper-deep-full-$(date +%Y%m%d-%H%M%S)-resume.log"; \
echo "EXIT=$?"
```

- Doble protección del correo de la cuenta: el modo `deep` añade `RedactSecretsFilter` (correos y JWT) al logger
  `WinnerScraper`, y el `sed` cubre cualquier otra salida. No quite el `sed`.
- Sin `DROPI_SCRAPER_USER_ID`: el scraper resuelve la cuenta admin y **rechaza** cualquier otra (con `=1` abortó, informe
  de la noche §5).
- **Reanudar = relanzar el mismo comando.** Si `state.json` no está en `completo` y `start > 0`, sigue desde `start`
  (`Reanudando pasada (estado previo=…)`); los `.partial` huérfanos se borran y sus páginas se vuelven a pedir.
- Comprobación a los 2 min: `LOGIN EXITOSO`, `Plantilla capturada: POST /api/products/v4/index`,
  `Paginando … desde start=<el esperado>` y líneas `page …` con `429=0`.
- Parada limpia: SIGINT/SIGTERM deja `interrumpido` (reanudable). Si hay que matar el proceso, no se pierde nada
  publicado; se repiten las páginas del tramo sin publicar.

## 4. Cuando aborta

| Síntoma | Qué es | Qué hacer |
|---|---|---|
| `HTTP 400 … Error SQL desconocido [1001][9999]` en un offset | transitorio del servidor de Dropi, no un tope (H-217) | relanzar (reanuda en el mismo `start`); si repite en el mismo offset, sonda §5 60 posiciones más adelante |
| 429 en racha | cupo agotado (H-210) | el backoff interno espera (60 s × intento, pausas de 300 s, aborta tras 3); no acelere; revise que no corra nada más contra Dropi |
| 401/403 | sesión caducada | el modo `deep` los reintenta (con re-login); si aborta, relanzar |
| `orden_inestable` | ≥ 80 % de repetidos 3 páginas seguidas (`SCRAPER_DEEP_UNSTABLE_*`) | la corrida para; relanzar reanuda desde `start` (solo `completo` vuelve a 0); revise H-217 antes de insistir |

Mejora pendiente en DropTools (H-217): reintentar el mismo offset ante un 400 antes de abortar (hoy solo reintenta
429/401/403/red).

## 5. Sonda de un offset (y su trampa)

```bash
# el comando de §3 con tres variables más en el `export` (y el mismo `| sed …`), y otro nombre de log:
export … SCRAPER_MODE=deep SCRAPER_DEEP_MIN_WAIT=2 SCRAPER_DEEP_MAX_WAIT=4 \
  SCRAPER_DEEP_START=104760 SCRAPER_DEEP_MAX_PAGES=4 SCRAPER_DEEP_CHUNK_PAGES=4 && \
C:/Users/guerr/Documents/DropTools/venv/Scripts/python.exe manage.py unified_product_winner --stage scraper 2>&1 \
  | sed -u -E '…' > "C:/Users/guerr/Documents/market-saturation-engine/raw_data/logs/scraper-deep-probe-104760.log"
```

**Trampa (H-302):** `SCRAPER_DEEP_START` crea una **pasada nueva** y reemplaza `state.json` (contadores,
`started_at`, `pages_done`). El 2026-09-25 funcionó porque la sonda terminó en `max_pages` justo en el offset donde se
quería seguir (105,000) y la corrida siguiente reanudó desde ahí; los 60 ítems de 104,700–104,759 quedaron sin pedir.
Úsela solo en el offset donde quiere reanudar; si no, copie antes `state.json`.

Prueba corta (validación) sin tocar una pasada en curso: no la hay; con `SCRAPER_DEEP_MAX_PAGES=3` la corrida avanza
la pasada guardada 3 páginas (así se hicieron los smokes de las 08:00–08:13, con las esperas por defecto 3.5–7.5 s).

## 6. Pasada nueva completa (D-186 (1))

Cuando `state.json` dice `completo`, relanzar §3 empieza desde 0 (`Estado previo=completo … → pasada nueva desde 0`);
`SCRAPER_DEEP_START=0` lo fuerza. Motivo: el orden «Aleatorio» del índice repite ítems (≈ 20 % a las 13:49 y 21–30 de
60 por página hacia las 21:49) y una pasada cubre ≈ 75–80 % del tramo (H-217). El loader deduplica por `product_id`
(upsert), así que las repeticiones no inflan proveedores.

Estrategias con cobertura verificable, **no implementadas**: recorrer por proveedor (`supplier_id` en el body,
`getDataProductsSuplier.total_products`, H-211) o particionar por palabra clave (`DROPI_CATALOG_URL` con `search=`,
H-217). Fijar el orden fue denegado (§1).

## 7. Cobertura al terminar (lo que cuenta es la BD)

`total=` del log y `seen_total` de `state.json` cuentan solo la corrida actual del proceso (H-302). La cobertura se
mide en `mse_dev`:

```bash
echo "SELECT count(*) AS productos, count(DISTINCT supplier_id) AS cuentas FROM products WHERE is_active;" \
  | py .claude/skills/mse-contexto/scripts/sql_ro.py
```

Compare con `products_estimate` de `catalog_meta.json` y anótelo en la cronología y en la evidencia (π, H-214).

## 8. Loader daemon (MSE)

```bash
cd C:/Users/guerr/Documents/market-saturation-engine
RAW_DIR=C:/Users/guerr/Documents/market-saturation-engine/raw_data PYTHONIOENCODING=utf-8 \
  py manage.py unified_product_winner --stage loader >> raw_data/logs/loader-daemon-$(date +%Y%m%d).log 2>&1
# un ciclo y sale (el loader sí respeta --one-cycle aunque el --help diga «vectorizer y winner_scorer»):
RAW_DIR=… py manage.py unified_product_winner --stage loader --one-cycle
```

- Ciclo de 5 min: lee `raw_data/*.jsonl`, hace upsert y archiva en `processed/*.jsonl.gz` (fallidos en `failed/`).
- `.env` debe tener `LOADER_SKIP_SATURATED_CLUSTER/MASS_SUPPLIER/RECENT=false` e `IMAGE_CDN_BASE`; el arranque
  registra `Base de imágenes (IMAGE_CDN_BASE): …` y avisa si es el relleno (H-216, D-184). `RAW_DIR` no está en el
  `.env`: páselo siempre.
- **Reinícielo tras fusionar cambios del loader** (se reinició a las 10:33 por D-184 y a las 21:47).
- Si falla con `duplicate key … product_images_pkey`: secuencia (runbook §6, H-087).
- Crea cuentas de proveedor en cada ciclo: `build_supplier_groups` va justo antes de cada build (H-254).
- Ritmo observado: ≈ 9,600–15,000 productos/h según la pasada (refresco §1, D-243).

## 9. Sonda de búsqueda con sesión real (MCP de Playwright)

- Solo con **autorización explícita del dueño ese día**; el login (correo, contraseña, 2FA por TOTP) lo escribe la
  sesión en el navegador del MCP (`msedge`) y el dueño exige una **captura** del panel como prueba antes de afirmar
  que hay sesión. El método quedó en la memoria de sesión, no en el repo. No exporte el estado de sesión (denegado).
- Consulta: `https://app.dropi.co/dashboard/search?search=<consulta>&search_type=simple`, 6.5–8.5 s entre consultas,
  extraer las tarjetas con `page.evaluate` (`mcp__playwright__browser_run_code_unsafe`) — ver
  `docs/evidencia/2026-09-25-sonda-dropi.md` (el nombre del proveedor va en la línea siguiente a «Provider:»).
- Límite: la búsqueda «simple» es por frase casi exacta (0–4 tarjetas): sirve para «¿sigue listado?, ¿mismo
  proveedor?», **no** como censo de un concepto (H-215).

## 10. Qué está verificado

| Qué | Estado |
|---|---|
| `unified_product_winner --help` de DropTools (venv) y de MSE | verificado (22:00) |
| Proceso de la pasada vivo, `state.json`, `catalog_meta.json`, formato del log | leídos a las 21:49–22:04 |
| Lógica de reanudación, sonda y fin de pasada | leída en `deep_catalog.py` (`_init_state`, bucle principal) |
| Comando de lanzamiento de §3 | leído de la línea de comandos del proceso vivo (22:18); no relanzado por el agente-skills |
| Estrategias por proveedor o por palabra clave | **no implementadas** |
| Sonda de búsqueda por el MCP | ejecutada por el orquestador a las 08:58; **no verificada** en esta sesión |
