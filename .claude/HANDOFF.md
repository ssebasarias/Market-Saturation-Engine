# HANDOFF · 2026-09-30 18:10 (hora de Bogotá) — cierre: todo detenido por petición del dueño

**Escrito por:** orquestador-30sep (Claude Opus 5.5, rama `desarrollo`). A las 17:58 el dueño pidió «páralo de forma
segura y ya lo reanudaremos en otro día» porque necesitaba el computador libre. Las cifras y el porqué están en
[`docs/bitacora/`](../docs/bitacora/README.md) (cronología del 30 sep) y en la evidencia de cada rama.

## 1. En una frase

`cv2.8` sigue publicado. `cv2.9` tiene los clústeres construidos (`ready`), pero `score_winners_v2` se cortó en la carga
y dejó 0 ganadores. Cuatro ramas terminadas esperan fusión y tests. La pasada 3 del scraper terminó completa a las 15:21
y ya no se lanza una cuarta (memoria `feedback-scraping-cadence`).

## 2. Procesos: ninguno vivo (comprobado a las 18:02–18:06)

| Proceso | Estado | Reanudar |
|---|---|---|
| Scraper deep | pasada 3 `completo` (`state.json` start 282,180; 550 páginas, 27,054 nuevos, 0×429) | no relanzar: solo el censo por proveedor y el incremental nocturno, cuando el dueño confirme |
| Loader | detenido; `raw_data/*.jsonl` vacío (lo último se archivó a las 15:24) | `scripts/ops/flujo/iniciar.ps1 -Solo loader` |
| Vectorizador y su vigilante `vectorizer_watch.ps1` | detenidos | relanzar solo tras fusionar `fix/vigilante-2` (ahora para ante cualquier paso pesado; H-650, D-630) |
| `score_winners_v2 --build cv2.9` | detenido a las ≈ 18:03, 0 filas | §4 |
| API y vite (`:8013`/`:5187` de MSE, `:8024`/`:5194` de tendencias) | detenidos | `iniciar.ps1 -Solo api,web` |
| Navegador del MCP (sesión de Dropi) | cerrado | el dueño vuelve a iniciar sesión (captura como prueba) |
| Ollama | sin modelos cargados; la app queda abierta | — |
| Docker | contenedor `market-saturation-engine-db-1` detenido al cerrar; los de DropTools siguen (no se tocan) | `docker start market-saturation-engine-db-1` |

## 3. Ramas por fusionar en `desarrollo` (todas sin push; `main` intacto)

| Rama (worktree) | Commits | Qué trae | Ojo |
|---|---|---|---|
| `fix/refresco-scorer-memoria` (`mse-wt-refresco-cv29`) | `76dc037`, `77acf7a` | `score_candidate_pairs` con cursor de servidor y `--chunk` (sin él, `ps2` de 16 M de pares se queda sin memoria); evidencia de `cv2.9` | fusionar primero: hace falta para reanudar |
| `feat/vendibilidad` (`mse-wt-senales`) | `19a40a1`, `71402b6` | `vend-v1`: 4 de las 5 señales (rotación de stock, inventario privado, banda de precio, categoría) y `score_sellability`; H-630…634, D-610…614 | la migración `0034_winner_sellability` ya está aplicada en `mse_dev` |
| `feat/muestra-votos` (`mse-wt-votos`) | `4ef0347`…`fa7773d` | muestra de 200 productos, `pagina-ids.json`, `votos_analisis.py` y los primeros votos reales (dueño y un comprador); H-635…637, D-615…618 | — |
| `feat/tendencias` (`mse-wt-tendencias`) | `5f5e28e`…`98480b5` (8) | Google Trends `tr-v1` por concepto, `concept_trends`, `fetch_trends`, bloque en la API; **a medias**: 11 de 60 candidatos medidos, solo 1 con serie útil; Google bloqueó 47 min tras ≈ 95 peticiones en 9 min (ahora 10–16 s entre peticiones); H-640…644 y D-620…624 sin escribir; reanudar con el §0 de su evidencia | trae **otra `0034`** (`0034_concept_trends`, también aplicada en `mse_dev`): hay que añadir una `0035_merge` al fusionar |

Tras fusionar: `py -m pytest -q` (la última cifra fue de 1,733 passed en `feat/vendibilidad`) y el lint de la bitácora.

## 4. Reanudar `cv2.9` (evidencia `docs/evidencia/2026-09-30-refresco-cv2.9.md` §3, en la rama del fix)

1. `docker start market-saturation-engine-db-1`; fusionar el fix. `ps2` de `rv2.4` ya está escrito en la BD.
2. `py manage.py score_winners_v2 --build cv2.9 --pair-scores-version ps2 --ranking ranking-v4f --explorer
   --explorer-gate ranking-v4f --pi 0.9545 --q-logit-shift 1.87 --json-out docs/evidencia/refresco-cv2.9/winners-cv2.9.json`.
   Lánzalo con `Start-Process`, porque las tareas en segundo plano mueren a los 30 min.
3. Después, en este orden:
   - `mark_photo_content`;
   - `score_type_competition`, primero con tipo-v1 y luego con `--type-version tipo-v2`;
   - `score_concept_competition --scope explorer`;
   - `score_brand_competition`;
   - `mark_vigencia`;
   - `score_sellability --build cv2.9 --version vend-v1`, con `feat/vendibilidad` fusionada;
   - los informes, `cabeza_api.py` y `pytest tests/test_api_v2.py`.
4. **No publicar** sin la verificación en Dropi de la cabeza de `cv2.9` (D-575); necesita que el dueño inicie sesión.
   Después, mandar al dueño el antes y el después con capturas.
5. Revisar dos decisiones del agente:
   - π = 0.9545 en vez de 0.9815, porque 7,868 listados no salieron en ninguna pasada;
   - no se hizo juez en vivo ni dry-run.

   Los IDs H-620…629 y D-600…609 están reservados y aún no se han escrito.

## 5. Incidentes del día

- **Tareas largas:** las tareas en segundo plano de Bash/PowerShell de esta sesión mueren a los 30 min. Los procesos
  largos se lanzan desacoplados con `scripts/ops/flujo/iniciar.ps1` o con `Start-Process`.
- **Vigilante del vectorizador:**
  - relanzó el vectorizador a las 17:50 con `score_winners_v2` en marcha;
  - solo lo para si el commit pasa de 58.5 GB y no reconoce `score_candidate_pairs`;
  - el vectorizador inactivo retiene 4.9–6.7 GB de RAM y ≈ 3 GB de VRAM.

  Hay que arreglarlo antes de volver a usarlo: que pare ante cualquier paso pesado.
- **`embed_titles`:** sale con rc 0 sin escribir nada cuando Ollama no está corriendo (pasó tras el reinicio del PC).

## 6. Páginas publicadas (artifacts)

- **«¿Lo venderías?»** (Tinder de productos): https://claude.ai/artifact/EgcXMnPTWb5sRNtR6THFPC. Es pública con
  el enlace.
  - Colecciones de la base de datos: `votos` (automático, solo con invitados), `externos` (códigos pegados en el panel
    del dueño).
  - Votos recibidos: dueño y Sergio (comprador), en `docs/evidencia/muestra-votos/votos-reales/`.
  - Pendiente: los votos del dropshipper.
  - Análisis: `votos_analisis.py --votos <códigos/CSV>`.
  - Mejora ofrecida al dueño sin respuesta: guardar el tiempo por voto.
- **Verificación en Dropi del 30 sep:** https://claude.ai/artifact/9xyqSnFC6Vuuc1YdTYRoHX (versión 3).

## 7. Pendientes del dueño

1. D-594 y la pregunta de vendibilidad: ¿el balde recolector, la careta de soldar y el cautín son insumos?
2. Confirmar el uso de la rama del censo por proveedor (DropTools) y la prueba con 3 proveedores.
3. Meta (research 08): quién consulta y cuántas horas; confirmar que no se automatiza; prueba de Dropkiller.
4. La banda de precio: `vend-v1` usa 15–60k con peso 0.25; en Belleza va al revés.
5. Memoria de Docker/WSL: sin cerrar Docker Desktop quedaban 1.9 GB libres de 15.3.

## 8. Primer paso de la sesión siguiente

Aplicar la skill `mse-handoff` §2. Luego:
1. `docker start market-saturation-engine-db-1`;
2. fusionar las ramas de §3 en ese orden, con la `0035_merge`, y correr los tests;
3. reanudar `cv2.9` (§4);
4. pedir al dueño el login de Dropi para la verificación de la cabeza;
5. sumar los votos nuevos del Tinder.
