# HANDOFF · 2026-10-05 17:40 (hora de Bogotá) — cierre: todo detenido por petición del dueño

**Escrito por:** orquestador-05oct (Claude Opus 5.5, rama `desarrollo`). Las cifras y el porqué están en
[`docs/bitacora/`](../docs/bitacora/README.md): cronología del 5 oct, H-640…H-699 y D-620…D-679.

## 1. Estado

- **Build publicado:** `cv2.9`.
- **Escrito sobre `cv2.9`:**
  - tipo-v2.1: la ferretería de Herramientas pasa a insumo «oficio»;
  - aviso `precio-v1`;
  - `exito-v1`, que es el que usa `?orden=exito`: votos del dueño + dropshipper, factor de concepto y prioridad INVIMA;
  - `invima-v0`;
  - `meta-v0`: cola asistida y `ad_probes`;
  - `comp-v0`: competidores y precio competitivo.
- **Ramas:** todas fusionadas en `desarrollo`, sin push y con `main` intacto. Migraciones hasta `0040_merge`.
- **BD:** `ALTER DATABASE mse_dev SET max_parallel_workers_per_gather = 0`, porque `/dev/shm` tiene 64 MB (H-676).

## 2. Procesos: ninguno vivo (17:40)

| Proceso | Estado | Reanudar |
|---|---|---|
| Pasada 4 del scraper `deep` | murió a las 16:27 sin error en el log; esta sesión no lo detuvo. `state.json` en_curso, start 60,000 | `powershell -File scripts/ops/flujo/iniciar.ps1 -Solo scraper` (reanuda) |
| Loader | muerto a las 16:27; **18 JSONL sin cargar** en `raw_data/` | `iniciar.ps1 -Solo loader` |
| API `:8013` y vite `:5187` | detenidos | `iniciar.ps1 -Solo api`, luego `-Solo web`, uno por llamada; si React da «Invalid hook call», borrar `frontend/node_modules/.vite` |
| BD `market-saturation-engine-db-1` | detenida | `docker start market-saturation-engine-db-1` (antes, arrancar Docker Desktop si está apagado) |
| Navegador del MCP | cerrado; la sesión de Dropi de la cuenta 2 (dropshipper «Sebastian») caduca | el dueño vuelve a iniciar sesión |

## 3. Pendientes del dueño

1. **Ronda 2 del Tinder (200 productos por muestreo activo):** apuestas 50, zona de duda 70, parecidos a los 8 ganadores 40, probables «no» 25, control 15. Está propuesta y espera su visto bueno sobre el reparto y sobre el botón «¿por qué no?». Después: generar la página nueva, con prefijo de código `LV2`.
2. **Meta y Shopify:** en pausa. El dueño tiene ideas para el buscador y para Meta. Lo hecho queda listo; falta la clave `BRAVE_SEARCH_API_KEY` si se usa Brave.
3. **Censo por proveedor:** necesita que el dueño copie `DropTools-wt-scraper/.env` a `DropTools-wt-censo/.env`. El clasificador lo denegó a un agente el 5 oct a las 07:14.
4. **Supuestos de precio:** ¿20,000 COP de pauta por venta? ¿Peso de INVIMA en el orden «éxito» (hoy mueve mucho la cabeza)?

## 4. Siguiente trabajo (fase 1, solo Dropi)

- **concepto-v2:** `concept_level` no ve los conceptos llenos (H-676).
- **Ronda 2 de votos** y reajuste de `exito`.
- **Sondear en Dropi** los 11 recién llegados a la cabeza de `exito-v1`.
- **Al reanudar:** cargar los 18 JSONL y reanudar la pasada 4. Al terminarla, refrescar `cv2.10` con la skill `mse-refresco`: paso 3.9 de categorías, tipo-v2.1, vend-v1, `score_exito`, `mark_invima`.
