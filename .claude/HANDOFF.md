# HANDOFF · 2026-09-26 09:30 (hora local, UTC−5)

**Escrito por:** orquestador (sesión Claude Fable 5.1, rama `desarrollo`), al cerrar por petición del dueño («detén el
proceso de manera segura y dame el reporte», 09:21). **Se sobreescribe** en cada cierre (D-272). Cifras y porqués:
[`docs/bitacora/`](../docs/bitacora/README.md) y [`docs/evidencia/`](../docs/evidencia/). Empiece por la skill
[`mse-contexto`](skills/mse-contexto/SKILL.md).

## 1. En una frase
`cv2.7` sigue siendo el build publicado y entregable (49,802 candidatos, 22,710 entregables; lista del tester en
`docs/evidencia/tester/cv2.7/`); **todo está parado limpiamente** (scraper con estado guardado, loader con 11 archivos por
cargar, vectorizador al día); hay 1,954 etiquetas CLAUDE y una medición nueva que manda: la regla de fusión automática
`VISUAL_TITLE` acierta 43 % (H-390) y la rama `feat/bands-v4` quedó a medias (commit `3b11fdf`). Lo primero de la sesión
siguiente: reanudar scraper + loader + vectorizador (§3), decidir con el dueño si se sigue con `bands-v4`, y construir
`cv2.8` cuando acabe la segunda pasada.

## 2. Procesos vivos (observados a las 09:23)
**Ninguno.** Sin procesos `python` ni `chrome-headless`; GPU 1.2 GB (escritorio); `ollama ps` vacío; sesión Dropi del
MCP cerrada. RAM disponible en el host ≈ 400–550 MB con la VM de Docker reteniendo 12 GB (H-219). Disco C: 17.6 GB libres.

| Proceso | Estado al parar (09:22) | Cómo reanudarlo | Detalle |
|---|---|---|---|
| Segunda pasada `deep` del scraper | página 1,671/≈ 4,688 (35.6 %), 79,396 productos vistos en la pasada, 0×429; `state.json` guardado en la página 1,662 (`cursor` 100,260; se pierden ≤ 9 páginas) | mismo comando de `mse-scraper-dropi` §3 sin `SCRAPER_DEEP_START` (reanuda desde `raw_data/deep_state/state.json`); log nuevo `raw_data/logs/scraper-deep-pass2-<ts>-resume.log` | fin estimado ≈ 9 h de scraping tras reanudar |
| Loader daemon | parado entre ciclos; **11 archivos `raw_data/*.jsonl` sin cargar** (≈ 9,000 productos) | `RAW_DIR=… py manage.py unified_product_winner --stage loader` (`mse-scraper-dropi` §8) | carga todo lo pendiente en el primer ciclo |
| Vectorizador SigLIP (GPU) | al día (últimos ciclos con 0 productos) | venv de DropTools + `VECTORIZER_TEXT_PER_CYCLE=0 VECTORIZER_COMPILE=false … --stage vectorizer --skip-checks --max-cycles 600` en bucle (`mse-refresco` §1) | lanzarlo después del loader |
| Alineación de `image_hashes` (`scripts/fix_image_hashes_alignment.py --apply --scope gallery`) | interrumpida a las 09:22 tras 34 min; filas escritas desconocidas (el script no imprime progreso); el `--dry-run` posterior no devolvió cifra (no verificado) | repetir `--dry-run --scope gallery` para ver cuántas quedan y luego `--apply --scope gallery --concurrency 4 --max-rps 6` (idempotente: solo toca filas desalineadas) | H-365, H-380 |
| Agentes de la sesión | todos terminados; agente-bandas-2 detenido con informe parcial | relanzar con su brief y el estado de `feat/bands-v4` | §5 |

## 3. Datos y builds
- Build publicado: `cv2.7` (05:59; repuntuado 06:39 con 1,554 etiquetas). No se volvió a repuntuar con b06/b07 (las
  etiquetas nuevas se aplican en el siguiente `score_winners_v2`). `publish_build --list` no se pudo verificar a las 09:23
  (comando lento; ver §8).
- BD `mse_dev` (08:50): **190,085 productos** (22,094 posteriores al corte de las 23:45), 7,662 cuentas de proveedor;
  `product_embeddings` fp16 175,943 (a las 08:41; el vectorizador siguió hasta quedar al día), `pair_scores` `ps2` 10.44 M.
- Etiquetas: **CLAUDE 1,954** (b01…b07), HUMAN 0. Lote `b08` (cola `verif` del top-300 de `cv2.7`) **exportado y sin
  anotar** en `docs/evidencia/etiquetas-claude/batches/b08/` (sin commit).
- Precisión de las reglas (`docs/evidencia/etiquetas-claude/precision-reglas-cv2.7-b07.md`): `VISUAL_HIGH` ACCEPT 90 %,
  `PHASH` 90 %, `TITLE_EXACT` 75 %, **`VISUAL_TITLE` ACCEPT 43 %**, `LOW_SIGNAL` REJECT 96–98 %, `PRICE_GAP` misma foto
  REJECT 64 %.

## 4. Ramas y worktrees
| Rama | Worktree | Dueño | Estado | Último commit |
|---|---|---|---|---|
| `desarrollo` | checkout principal | orquestador | al día; sin commit solo `batches/b08/` (exportación sin anotar) | ver `git log -1` |
| `feat/bands-v4` | `../mse-wt-bandas2` | agente-bandas-2 | **a medias**: análisis y borradores (`scripts/analysis/bands_v4_*.py`, `services/placeholder_frequency.py`, `docs/evidencia/2026-09-26-bands-v4.md`); `BANDS_V4` no existe en el código, sin tests, sin impacto medido | `3b11fdf` |
| DropTools `feat/scraper-catalog-deep` | `C:\Users\guerr\Documents\DropTools-wt-scraper` | agente-scraper-profundo | funciona; sin fusionar en DropTools (decisión del dueño) | `9ff5796b` |

## 5. A medias (y cómo seguir)
1. **`bands-v4` (D-371):** el agente propone quitar `VISUAL_TITLE` como ACCEPT (los pares quedarían en GRAY para `ps2` y el
   juez) y, para `PRICE_GAP` misma foto, rechazar solo con marcador o tokens de combo/réplica (30/32 = 94 % dentro de
   muestra). Falta: implementar `BANDS_V4` + tests, validación cruzada, comparar con todas las etiquetas y estimar el
   impacto en candidatos con SQL. Mientras no esté medido, `cv2.8` sale con `bands-v3` (recomendación del propio agente).
2. **Lote `b08`** (verif top-300 de `cv2.7`): anotar con la skill `mse-etiquetado` (anotadores de 60 pares, en tandas de 5
   por la RAM), importar y repuntuar `cv2.7` o dejar que lo recoja `cv2.8`.
3. **`cv2.8`** cuando termine la segunda pasada: skill `mse-refresco` (corte T = fin de la pasada, `--pi` = vendibles del
   universo / 243,200 ≈ 0.86, `--q-logit-shift 1.73`, `--bands bands-v3`, `--ranking ranking-v2m`), cola `verif` del
   top-100, exportación para el tester, `publish_build`.
4. Alineación de `image_hashes` (§2) y borrado de 44,239 filas huérfanas de `product_images` (D-350, dueño).
5. Experimentos GPU E3/E4 (juez con logprobs, reranker) cuando GPU y RAM estén libres.

## 6. Pendientes del dueño
| # | Qué | Por qué es suyo | Referencia |
|---|---|---|---|
| 1 | `UPDATE product_images SET url = replace(url, 'https://cdn.example.com/', 'https://d39ru7awumhhs2.cloudfront.net/') WHERE url LIKE 'https://cdn.example.com/%';` | UPDATE masivo denegado al agente | D-184, H-216 |
| 2 | DELETE de 44,239 filas huérfanas de `product_images` | borrado masivo | D-350 |
| 3 | `%USERPROFILE%\.wslconfig`: `[wsl2] memory=8GB autoMemoryReclaim=gradual` y reiniciar WSL/Docker | la VM retiene 12 GB y no los devuelve ni vaciando su caché (medido 08:47) | H-219 |
| 4 | Compactar `docker_data.vhdx` (234.6 GB; la BD ocupa 19 GB) parando Docker; opcional borrar `llama3.1:8b` y `llama3.2` de Ollama (≈ 7 GB) | parar Docker y borrar modelos son suyos | cronología 08:45 |
| 5 | Permisos del scraper: orden estable (`order_by`), recorrido por proveedor, ritmo más rápido | denegados por el clasificador (25 sep 09:05) | H-211, H-215 |
| 6 | Fusionar `feat/scraper-catalog-deep` en DropTools | repo suyo | evidencia scraper deep |
| 7 | Qué significa «inventario privado» en Dropi; etiquetar 50–100 pares en «Revisión de pares» | conocimiento del negocio / acuerdo humano | D-189 |
| 8 | Decidir si se sigue con `bands-v4` antes de `cv2.8` | cambia el criterio de fusión del build | D-371, H-390 |

## 7. Primeros pasos de la sesión siguiente
1. Leer `docs/bitacora/estado-actual.md`, D-370…D-371, H-390…H-393 y este archivo; comprobar que nada quedó vivo
   (`Get-CimInstance Win32_Process … python`).
2. Reanudar loader → scraper → vectorizador (§2), en ese orden, vigilando la RAM (un solo proceso pesado; alarma < 150 MB).
3. Reservar IDs (README: libres H-410+ / D-390+; H-400…H-409 / D-380…D-389 siguen sin usar por el agente-bandas-2).
4. Decidir `bands-v4` (§5.1) y anotar `b08` (§5.2) mientras corre la pasada.

## 8. No verificado al escribir este traspaso
- Cuántas filas de `image_hashes` escribió la alineación antes de pararla (el `--dry-run` de las 09:25 no devolvió cifra).
- `publish_build --list` a las 09:23 (timeout); se asume `cv2.7` publicado como a las 06:45.
- Si el vectorizador dejó algún producto posterior a las 09:20 sin embedding (el loader tenía 11 archivos sin cargar, así
  que esos productos aún no están en la BD).
