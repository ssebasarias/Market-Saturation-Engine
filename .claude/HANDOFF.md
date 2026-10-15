# HANDOFF · 2026-10-15 13:17 (hora de Bogotá) — cierre: todo detenido por petición del dueño

**Escrito por:** orquestador-15oct (Claude Opus 5.5, rama `desarrollo`). Las cifras y el porqué están en la
[bitácora](../docs/bitacora/README.md):

- la cronología del 15 oct;
- los hallazgos H-700…H-724;
- las decisiones D-680 y D-685…D-704.

## 1. Estado

- **Build publicado:** `cv2.9`.
  - Hoy se le escribió concepto-v2 con la regla «raise» (D-680): v2 en 150 clústeres, v1.1 en el resto.
  - También se volvió a correr `score_exito` (exito-v1), que es el orden de `?orden=exito`.
- **Fusionado hoy en `desarrollo`** (sin push; `main` intacto):
  - `feat/votos-ronda2`;
  - `feat/concepto-v2`;
  - `fix/psycopg-bloqueado`: `pg_compat`; el pipeline usa psycopg2 cuando Smart App Control bloquea psycopg 3.
- **Scraper:** la pasada 4 del modo `deep` está **completa** (11:15, fin del catálogo, 54,551 productos, 0×429) y
  cargada.
- **Ronda 2 del Tinder:** página `LV2` publicada, privada, en https://claude.ai/artifact/YHiNuuMxbyK1q5jfBTa1Wx.
  0 votos a las 12:42. El dueño debe compartirla con el enlace.

## 2. Refresco `cv2.10`: detenido a mitad, en un punto limpio

| Paso | Estado |
|---|---|
| Foto, higiene, hashes, títulos, `sg-v3`, categorías y captura-recaptura | hechos (11:42–11:54). Corte T = `2026-10-15T11:45:00-05:00` |
| Vectorizador | hecho (12:17); quedan 2,941 productos con foto sin embedding (H-303) |
| `build_candidate_pairs --rebuild --build-version rv2.5` | **terminó bien** a las 13:15 (rc=0, 17,047,219 pares) |
| Lo siguiente: `score_candidate_pairs` (ps2) de `rv2.5`, identidad, `build_clusters_v2 cv2.10`, puntuación, tipo, vend, invima, concepto v1.1 + v2 «raise» en el top 300, `score_exito`, informes y publicación | **no empezado** |

- El agente se detuvo a las 13:16, justo después de los pares; no quedó ningún paso a medias.
- `rv2.5` es una versión nueva de pares y no toca a `cv2.9`.
- Tiempos: `raw_data/logs/refresco-cv210-tiempos.log`.
- Evidencia parcial sin commit del agente: `docs/evidencia/refresco-cv2.10/`. Se añadió en el commit de cierre.

**Reanudar:** `docker start market-saturation-engine-db-1` y lanzar el agente-refresco con este punto de partida:

- rango H-725…H-734 / D-705…D-714;
- reutilizar el corte T y `rv2.5`;
- seguir desde `score_candidate_pairs`;
- la evidencia va en `docs/evidencia/2026-10-15-refresco-cv2.10.md`, que aún no existe.

## 3. Procesos: ninguno de MSE vivo (13:17)

| Proceso | Estado |
|---|---|
| Agente del refresco | detenido (TaskStop) |
| Partes horarios (cron) | cancelados |
| Loader | detenido (no había nada pendiente). Relanzar con `iniciar.ps1 -Solo loader` |
| Scraper | terminado por sí solo |
| Ollama `serve` | detenido |
| BD `market-saturation-engine-db-1` | detenida |
| API y web | no se levantaron hoy |
| Contenedores `droptools_*` | sin tocar; son de DropTools y del dueño |
| Contenedor `jolly_lamport` (`crystaldba/postgres-mcp`) | sin tocar; no lo arrancó esta sesión |

## 4. Pendientes del dueño

1. Compartir la página `LV2` y conseguir votos de la ronda 2.
2. Marcar «concepto lleno» en 30–50 productos de la cabeza nueva de «éxito». Las etiquetas de concepto-v2 son del
   orquestador o de Claude.
3. ¿Aceptar la máscara de labios en el puesto 3 del orden «éxito»? Es lleno según la sonda, pero v2 la da `mid`.
4. Opcional: una excepción de Smart App Control para
   `...\pythoncore-3.14-64\Lib\site-packages\psycopg_binary\` (D-700).
5. Siguen abiertos: el `.env` del censo, la clave `BRAVE_SEARCH_API_KEY`, los supuestos de precio y el login de Dropi
   para sondear la cabeza.
