# HANDOFF · 2026-09-25 22:15 (hora local, UTC−5)

**Escrito por:** agente-skills (sesión Claude, rama `docs/claude-skills` sobre `desarrollo@b8d7d02`), primera versión.
**Se sobreescribe** en cada cierre; a partir de ahora lo mantiene el orquestador (D-272, propuesta). Cifras y porqués:
[`docs/bitacora/`](../docs/bitacora/README.md) (sobre todo [`estado-actual.md`](../docs/bitacora/estado-actual.md),
reescrito a las 22:05, y el plan de la noche D-186) y [`docs/evidencia/`](../docs/evidencia/). Empiece por la skill
[`mse-contexto`](skills/mse-contexto/SKILL.md).

## 1. En una frase

`cv2.5` está publicado (51,298 candidatos, 24,791 entregables, foto del catálogo con corte a las 15:00 y juez solo
caché); la pasada `deep` del catálogo termina hacia las 23:05 y la segunda noche autónoma (D-186) sigue con
vectorizador por ventanas, juez sobre la cola GRAY, etiquetas `b04+`, `ps3` y un build de la mañana hacia las 05:30.

## 2. Procesos vivos (observados entre las 21:50 y las 22:18)

Foto completa (procesos, memoria, GPU, estado de la pasada, git) en
[`docs/evidencia/claude-skills/entorno-2217.txt`](../docs/evidencia/claude-skills/entorno-2217.txt).

| Proceso | PID | Desde | Log | Estado | Detener sin perder trabajo | Reanudar |
|---|---|---|---|---|---|---|
| Pasada `deep` del scraper (venv de DropTools, `DropTools-wt-scraper/backend`) | 14368 (lanzador 30468) | 13:53 | `raw_data/logs/scraper-deep-full-20260925-135301-resume.log` | 22:17: página 4,445 de ≈ 4,688, `start` 266,640, 106,483 únicos en esta corrida, 0×429, ETA ≈ 45 min (≈ 23:05); `state.json` `en_curso` | Ctrl-C / SIGTERM (`interrumpido`); un kill tampoco pierde lo publicado | [`mse-scraper-dropi` §3](skills/mse-scraper-dropi/SKILL.md) (comando exacto; reanuda desde `start`) |
| Loader daemon | — (era 38888, lanzado 21:47) | — | `raw_data/logs/loader-daemon-20260925.log` | **no está vivo a las 22:17**: último ciclo a las 22:02:26, ninguno después; 11 `raw_data/*.jsonl` en cola. Causa no investigada (¿detenido por el orquestador o caído?) | — | [`mse-scraper-dropi` §8](skills/mse-scraper-dropi/SKILL.md): relanzarlo es seguro (procesa la cola) |
| Bucle del vectorizador (bash, espera RAM física > 2.5 GB y corre ventanas de 90 min) | 64652 | 21:47 | `raw_data/logs/vectorizer-night.log` (aún no creado a las 22:18: sigue esperando RAM) | último vectorizador real: 19:36 (`vectorizer-20260925.log`); 17,071 productos con fotos sin `fp16` a las 21:55 | matar el bucle; el vectorizador reanuda solo | [`mse-refresco` §1](skills/mse-refresco/SKILL.md) (bucle exacto) |
| CV de `ps3` (agente-ps3) | 20432 | 22:15 | `raw_data/ps3_cv/run-cv.log` | 4.3 GB privados a las 22:17 | lo decide su agente | — |
| Benchmark kNN sintético (agente-ingenieria) | 14932 | 22:17 | `docs/evidencia/ingenieria-refresco-2/` | 3.5 GB privados a las 22:17 | lo decide su agente | — |
| Cobertura de la auditoría 2 (agente-arquitectura) | 59708 | 22:16 | — | 1.1 GB | lo decide su agente | — |
| Ollama | 16560 | 24/09 | — | servidor arriba, **sin modelos cargados** (`/api/ps` vacío); GPU 1.4 GB de 8 GB en uso | — | — |
| MCP de Playwright (Edge) | 32976 | 07:25 | — | navegador de la sesión; la sesión de Dropi de las 08:19 puede haber caducado | — | re-login solo con autorización del día |

Máquina: RAM física libre 0.36–1.05 GB y memoria comprometida libre 9.9–17 GB (21:57–22:17); disco C: **15 GB
libres**. Con la RAM así, el bucle del vectorizador no arranca (regla de D-186) y los pasos pesados paginan (H-274,
H-279).

Agentes de la noche (no sobreviven a la sesión; su estado está en su rama):

| Agente | Rama / worktree | Qué |
|---|---|---|
| agente-investigacion | checkout principal (solo `docs/research/05-*`) | revisión bibliográfica 05 (ya hay `05-revision-bibliografica-2026-09-25.md` y `05-anexo-mediciones-2026-09-25.md`) |
| agente-arquitectura | `docs/auditoria-pipeline-2` en `../mse-wt-arq` (`110cd18`) | auditoría 2 con `cv2.5`, pasos que faltan |
| agente-ingenieria | `fix/refresco-2` en `../mse-wt-ing` (`0d0d859`) | enriquecimiento dentro de los pares (D-246), informes con el scorer del build (H-278), fuga del vectorizador (H-218) |
| agente-ps3 | `desarrollo` (modelos y evidencia) | scorer `ps3` con 900 etiquetas, `psb-v3` |
| revisor-bitacora | notas en `docs/evidencia/revisiones-bitacora/` | revisión de las 22:00 → D-187 |
| agente-skills | `docs/claude-skills` en `../mse-wt-skills` | esta carpeta `.claude/` |

## 3. Datos y builds

- Publicado **`cv2.5`** (21:43, D-244). `ready`: `cv2.4-lab`, `cv2.4-lab-v1` (laboratorio, no publicar), `cv2.3`, `cv2.2`,
  `cv2.1`, `cv2.1-nj`; `demo` (`publish_build --list`, 21:53).
- `mse_dev` a las 21:55 (`foto-bd.sql`): 160,992 productos, 7,274 cuentas de proveedor, 137,941 embeddings
  `fp16`, 199,251 imágenes y 177,080 hashes, 135,489 títulos embebidos, 8,133,187 pares `rv2.1` (19:47), `pair_scores`
  `ps2` 7,587,298 (21:02) y `ps1` 701,545 (**obsoleto**, de los pares de la noche: H-272), 18,974 fichas de concepto.
- Etiquetas: **900 CLAUDE**, **0 HUMAN** (22:15). Juicios del juez en caché: 848 (último 02:32).
- Modelos del scorer en disco: solo `models/pair_scorer/ps2` (H-304).

## 4. Ramas y worktrees (22:13)

| Rama | Worktree | Dueño | Estado |
|---|---|---|---|
| `docs/auditoria-pipeline-2` | `../mse-wt-arq` | agente-arquitectura | en curso, sin fusionar |
| `fix/refresco-2` | `../mse-wt-ing` | agente-ingenieria | en curso, sin fusionar |
| `docs/claude-skills` | `../mse-wt-skills` | agente-skills | lista para fusionar (commit final en el informe del agente) |

Checkout principal (`desarrollo@b8d7d02`): 4 archivos con cambios sin commit a las 22:13 (del orquestador; no
tocarlos). DropTools: `feat/scraper-catalog-deep` (`9ff5796b`) sin fusionar en DropTools. `main` intacto; nada
subido a `origin`.

## 5. A medias (y cómo seguir)

1. **Pasada `deep`:** al terminar (`status: completo`), medir la cobertura en la BD
   ([`mse-scraper-dropi` §7](skills/mse-scraper-dropi/SKILL.md)) y lanzar la **segunda pasada desde 0** (D-186 (1), §6
   de la skill). Ojo con las sondas: `SCRAPER_DEEP_START` reemplaza el estado (H-302).
2. **Vectorizador:** ventanas ≤ 90 min cuando haya RAM; «No hay pendientes» no significa 0 en SQL (H-303).
3. **Juez:** benchmark de modelos y prompts sobre las 900 etiquetas y juez en vivo sobre la cola GRAY de candidatos
   (D-186 (2)); **no verificado hoy** en esta cadena (`cv2.5` fue solo caché).
4. **Etiquetas:** lote `b04` sobre `cv2.5` ([`mse-etiquetado`](skills/mse-etiquetado/SKILL.md)); `ps3` del agente-ps3.
5. **Build de la mañana (≈ 05:30, D-186 (2)):** [`mse-refresco`](skills/mse-refresco/SKILL.md) con corte nuevo, `ps3`
   si se adopta y lo que se fusione de `fix/refresco-2`; disco ≥ 10 GB antes (D-187 (4)).
6. **Informe de la mañana:** `docs/bitacora/informe-dia-2026-09-25.md` + página HTML; se entrega solo a petición del
   dueño (D-186 (6)).
7. **Evidencia del agente-scraper-profundo** (H-300): `docs/evidencia/2026-09-25-scraper-deep.md` y H-230…H-239 no
   existen aunque el README de la bitácora los enlaza; escribirla con los logs `scraper-deep-smoke-*` y la cronología
   08:19, o corregir el enlace.

## 6. Pendientes del dueño

| # | Qué | Por qué es suyo | Referencia |
|---|---|---|---|
| 1 | `UPDATE product_images SET url = replace(url, 'https://cdn.example.com/', 'https://d39ru7awumhhs2.cloudfront.net/') WHERE url LIKE 'https://cdn.example.com/%';` — opcional: los lectores ya resuelven el dominio; quedaban 18,782 filas (21:58), todas de productos cargados antes del arreglo, y bajan con la pasada | el clasificador denegó el `UPDATE` masivo (10:08) | D-184, H-216, H-305 |
| 2 | Reglas de permiso, si quiere autorizar lo que el clasificador denegó: orden estable (`order_by`) y ritmo más rápido en el modo `deep` (09:05); `UPDATE` masivo (10:08); que un agente detenga un proceso de otro (12:24); exportar el estado de sesión del navegador (memoria de sesión). No se reintentó nada; cómo interactúa una regla con el clasificador **no está verificado** | decisión de permisos | cronología 09:05, 10:08, 12:25 |
| 3 | Etiquetar en «Revisión de pares» (≥ 50 pares, primero de la cola `random` ya etiquetados por Claude) para medir HUMAN–CLAUDE | la retirada de CLAUDE depende de ello | D-194 |
| 4 | Disco: 15 GB libres; un build a 240k necesita ≈ 8 GB más; mover la BD o borrar builds viejos | datos del dueño | H-279, D-187 (4) |
| 5 | `torch` con CUDA en el `py` global (hoy el vectorizador depende del venv de DropTools) | cambia el entorno de todos los procesos | D-242 |
| 6 | Autorización del login de Dropi por el MCP para la sesión siguiente (es por día; con captura como prueba) | autorización personal | memoria de sesión, D-003 |
| 7 | Revisar la lista del tester `docs/evidencia/tester/cv2.5/` (réplicas de marca y adultos sin marcar) | criterio de negocio | H-264 |
| 8 | Push de `desarrollo` y cualquier cosa hacia `main` | solo el dueño | D-001 |

## 7. Primeros pasos de la sesión siguiente

1. Skill `mse-contexto` §1 y §2 de [`mse-handoff`](skills/mse-handoff/SKILL.md): comparar esta foto con la realidad
   (procesos, `state.json`, `publish_build --list`, cronología desde las 22:15).
2. Si el loader no está vivo, relanzarlo (hay `jsonl` en cola desde las 22:02). Si la pasada terminó: cobertura en la
   BD y segunda pasada. Si abortó: reanudar.
3. Leer las ramas nuevas fusionadas durante la noche (sobre todo `fix/refresco-2`) y actualizar las skills
   `mse-refresco` y `mse-calibracion` si cambiaron flags.
4. `py .claude/skills/mse-bitacora/scripts/bitacora_lint.py` tras las fusiones de la noche.

## 8. No verificado al escribir este traspaso

- Por qué desapareció el loader entre las 22:02 y las 22:17 (su log no muestra error).
- Que el agente-ps3 y el agente-ingenieria sigan vivos: sus ramas y archivos existen; su estado interno no se consultó.
- La UI (`runserver` + Vite) no estaba levantada; no se comprobó.
