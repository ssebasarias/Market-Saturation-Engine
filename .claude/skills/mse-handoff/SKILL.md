---
name: mse-handoff
description: Úsala al cerrar una sesión de trabajo en MSE (o antes de que se agote el contexto) y al abrir la siguiente - qué actualizar en la bitácora y en .claude/HANDOFF.md, cómo inventariar procesos vivos (scraper, loader, vectorizador, Ollama, agentes) y cómo reanudarlos, qué ramas y worktrees quedan, y qué espera decisión del dueño. Incluye la plantilla de HANDOFF.md.
---

# Cerrar una sesión y abrir la siguiente

`.claude/HANDOFF.md` es el **traspaso operativo**: procesos vivos, cómo reanudarlos, ramas a medias, pendientes del
dueño y el primer paso de la sesión siguiente. No sustituye a la bitácora: las cifras y el porqué siguen en
`docs/bitacora/` y `docs/evidencia/`, y el HANDOFF enlaza allí. Se **sobreescribe** en cada cierre (como
`estado-actual.md`) y lo mantiene el orquestador (D-272, propuesta).

## 1. Cerrar (orquestador; ≈ 15 min)

1. **Inventario de procesos** (con hora):
   ```powershell
   Get-CimInstance Win32_Process | Where-Object { $_.ProcessId -ne $PID -and $_.Name -match 'python|ollama|node' } |
     Select-Object ProcessId, Name, CreationDate, @{n='MB';e={[int]($_.PrivatePageCount/1MB)}}, CommandLine | Format-List
   ```
   ```bash
   curl -s http://localhost:11434/api/ps; nvidia-smi --query-gpu=memory.used,utilization.gpu --format=csv
   tail -2 "$(ls -t raw_data/logs/scraper-deep-full-*.log | head -1)"; tail -2 raw_data/logs/loader-daemon-$(date +%Y%m%d).log
   ```
   Para cada proceso: qué es, desde cuándo, log, cómo se detiene sin perder trabajo y **el comando exacto para
   reanudarlo** (skills `mse-scraper-dropi` y `mse-refresco`). Decida qué queda vivo: lo que no tenga dueño en la
   sesión siguiente se detiene limpio (el scraper y el vectorizador reanudan solos).
2. **Datos y builds:** `py manage.py publish_build --list` y la foto de la BD (`foto-bd.sql`, skill `mse-refresco`).
3. **Ramas y worktrees:** `git worktree list`; `git branch --no-merged desarrollo`; para cada una: dueño, estado
   (lista para fusionar / a medias / abandonar) y último commit. `git status --short` del checkout principal: los
   cambios sin commit de la bitácora o la evidencia se confirman antes de cerrar (el 2026-09-25 a las 22:00 había 7
   archivos modificados y 14 sin seguimiento en el checkout principal).
4. **Bitácora:** filas de cronología del cierre; hallazgos y decisiones pendientes de escribir; `estado-actual.md`
   sobreescrito; informe para el dueño si toca (D-186 (6): se entrega solo cuando lo pida);
   `py .claude/skills/mse-bitacora/scripts/bitacora_lint.py`.
5. **Pendientes del dueño:** acciones que el clasificador de permisos denegó (con la hora de la cronología),
   autorizaciones que caducan (login de Dropi por el MCP: por día), decisiones de entorno (disco, `torch` con CUDA en `py`),
   fusiones a `main` o push.
6. **Escriba `.claude/HANDOFF.md`** con la [plantilla](plantilla-HANDOFF.md) y haga commit
   (`docs(claude): handoff AAAA-MM-DD HH:MM`).

## 2. Abrir la sesión siguiente (≈ 10 min)

1. Skill `mse-contexto` §1 (orden de lectura) empezando por `.claude/HANDOFF.md`.
2. Compare el HANDOFF con la realidad: ¿siguen vivos los procesos? ¿terminó la pasada (`state.json` `completo`)?
   ¿hay builds nuevos? Si no cuadra, manda la realidad; anótelo en la cronología.
3. Confirme con el dueño lo que caduca (autorización del login de Dropi del día; memoria de sesión).
4. Reserve rangos de IDs para los agentes que vaya a lanzar (tabla del README) antes de lanzarlos.
5. Primera fila de la cronología: inicio de sesión, objetivo, rangos.

## 3. Reanudar los procesos de siempre

| Proceso | Cómo saber si vive | Reanudar | Detalle |
|---|---|---|---|
| Pasada `deep` del scraper | `python.exe … --stage scraper` (venv de DropTools); `state.json` `en_curso` | relanzar el mismo comando: sigue desde `start` | `mse-scraper-dropi` §3 |
| Loader daemon | `python.exe … --stage loader`; `loader-daemon-*.log` cada 5 min | `RAW_DIR=… py manage.py unified_product_winner --stage loader` | `mse-scraper-dropi` §8 |
| Vectorizador SigLIP | `python.exe … --stage vectorizer` (venv de DropTools) | venv de DropTools + `VECTORIZER_TEXT_PER_CYCLE=0 VECTORIZER_COMPILE=false … --skip-checks`; ciclos ≤ 90 min | `mse-refresco` §1 |
| Juez / conceptos | `ollama ps` con `qwen3:8b` cargado; `extract_concepts` en la lista | los comandos reanudan solos (`--only-missing`, caché del juez) | `mse-refresco` §3, §5 |
| Agentes de la sesión | no sobreviven a la sesión | relanzar con su brief (`.claude/agents/`) y el estado de su rama | README de `.claude/` |

## 4. Qué NO dejar a medias

- Un `build_clusters_v2` o `score_winners_v2` interrumpido deja el build en `building` (se reconstruye con
  `--rebuild`, D-170); nunca cierre con el build publicado a medio reconstruir.
- Un `build_candidate_pairs --rebuild` interrumpido deja `candidate_pairs` vacía o parcial: repítalo entero.
- Procesos en segundo plano lanzados por la sesión que nadie vigilará y que llenan disco o RAM (vectorizador sin
  reinicio: H-218).
