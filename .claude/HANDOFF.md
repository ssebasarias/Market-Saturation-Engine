# HANDOFF · 2026-09-28 00:12 (hora de Bogotá) — intermedio, sesión aún viva

**Escrito por:** orquestador-noche-27 (Claude Opus 5.5, rama `desarrollo`). Traspaso **intermedio** por si la sesión se
corta; se reescribe al cerrar. Cifras y porqués: [`docs/bitacora/`](../docs/bitacora/README.md) (cronología desde la
fila «Inicio de sesión autónoma (noche del 27…)», D-390…D-399, D-465, D-466) y [`estado-actual.md`](../docs/bitacora/estado-actual.md).

## 1. En una frase
Todo lo de la noche está fusionado en `desarrollo` (1,320+ tests en verde) y decidido para **`cv2.8`**: higiene h2,
`bands-v4pg`, `sg-v2` (con ajuste de diciembre 2023), `ranking-v3`, explorador `sat-v1`, cola `verif` estrecha; falta que
termine la segunda pasada del scraper (≈ 09:00) para construirlo. `cv2.7` sigue publicado.

## 2. Reglas del dueño para esta sesión (27 sep 22:00 y 22:17)
- DropTools: **usar sí, modificar nunca** (el scraper corre desde `DropTools-wt-scraper` con su venv; sus contenedores
  Docker no se paran). Memoria: `feedback-droptools-read-use-not-modify`.
- No preguntar (duerme), no tocar `main`, no hacer push. Decidir con evidencia; varias opciones → la mejor medida.

## 3. Procesos vivos (00:12)
| Proceso | Cómo reanudar si muere | Detalle |
|---|---|---|
| Segunda pasada `deep` del scraper (desde 22:17, página ≈ 2,150/4,688, 0×429) | comando de `mse-scraper-dropi` §3 (reanuda de `raw_data/deep_state/state.json`) | log `raw_data/logs/scraper-deep-pass2-20260927-221724-resume.log`; fin ≈ 09:00 |
| Loader daemon (`py … --stage loader`) | `RAW_DIR=… py manage.py unified_product_winner --stage loader` | `raw_data/logs/loader-daemon-20260927.log` |
| Vigilante del vectorizador `scripts/ops/vectorizer_watch.ps1 -StartBelowGB 50.5 -StopAboveGB 58.5 -IntervalSec 90` | relanzarlo igual (PowerShell en segundo plano) | arranca/para el vectorizador (`.venv`, D-391) según memoria; `raw_data/logs/vectorizer-watch.log` |
| Alineación de `image_hashes` (`--apply --scope gallery --concurrency 2 --max-rps 4`, desde 23:49) | repetir el mismo comando (idempotente) | 19,008 filas / 13,983 productos; `raw_data/logs/image-hashes-align-20260927b.log` |
| `runserver :8011` y `vite :5184` del agente-ui-filtros | — | el clasificador le denegó pararlos; **no** los para el orquestador (pendiente del dueño) |

## 4. Plan de `cv2.8` (cuando `state.json` diga `completo`)
Skill `mse-refresco` §2–§4 con estos flags (decisiones): pasos 3.1 higiene y 3.3 títulos **ya adelantados** a las 00:05
y 00:10 (repetir `--only-missing` para lo nuevo) · 3.2 `compute_image_hashes --only-missing` tras la alineación · 3.4
`build_supplier_groups --version sg-v2 --replace-version --compare-version sg-v1 …` (D-399) · 3.5 `rv2.3` · 3.6 `ps2` ·
3.7 `build_clusters_v2 --build cv2.8 --bands bands-v4pg --supplier-identity sg-v2 --scorer-version ps2 --created-before <T>
--pairs-build rv2.3` (D-398) · 3.8 `score_winners_v2 --build cv2.8 --pair-scores-version ps2 --ranking ranking-v3
--explorer --pi <π medido> --q-logit-shift <recalibrar>` (D-393, D-397) · `scripts/explorer_report.py --build cv2.8` ·
cola `verif` con `--verif-max-per-identity 2 --verif-min-title 0.65 --verif-min-visual 0.28` (D-465), anotación Opus
(D-466) · tester · `publish_build`. Aviso «sugerido > 5 × costo» en la lista (D-395).

## 5. Agentes en curso
- agente-recobrado (Opus): auditoría de copias perdidas en 60 entregables de `cv2.7` con búsqueda amplia (H-480…, D-460…;
  escribe directo en `desarrollo` solo documentación).

## 6. Pendientes del dueño
1. Login de Dropi en el navegador del MCP (el clasificador denegó buscar credenciales, 22:34).
2. Parar `runserver :8011` / `vite :5184` del agente-ui-filtros si molestan.
3. Los de antes: `UPDATE product_images` (D-184), DELETE de huérfanas (D-350), compactar `docker_data.vhdx`, orden estable del scraper.

## 7. Tras fusionar `fix/reembed` (agente-reembed, 28 sep; H-570…H-574, D-550…D-554)
- Ya hecho en `mse_dev`: migración `0029_image_embedding_freshness` (13:06) y marcado de 7,091 embeddings de imagen de
  fotos que la fila ya no tiene (13:07, `stale_since`; nada borrado). **Nada pendiente del dueño.**
- Orquestador: (1) `makemigrations --merge` si `feat/concepto` (`0028_winner_concept_competition`) está en `desarrollo`;
  (2) **reiniciar el loader** (marca solo las fotos que cambie la segunda pasada) y **el vectorizador** (el vigilante lo
  relanza cada 600 ciclos desde el checkout principal; al arrancar dice «cola de imágenes marcadas activa»); (3) GPU:
  la cola son ≈ 0.4–0.7 h (`VECTORIZER_STALE_SHARE=1` la vacía primero); (4) al vaciarse, `py manage.py
  mark_photo_content`; (5) mientras el loader corra con el código viejo, `py manage.py mark_stale_embeddings --apply`
  tras cada tanda del scraper (idempotente, ≈ 30 s). Evidencia: `docs/evidencia/2026-09-28-reembed.md`.
