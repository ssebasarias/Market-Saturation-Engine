# Evidencia · Carpeta `.claude/` (skills, agentes y traspaso) — 2026-09-25

- **Actor:** agente-skills (IDs H-300…H-309, D-270…D-279). Rama `docs/claude-skills` en el worktree
  `../mse-wt-skills`, desde `desarrollo@263d314` y al día con `desarrollo@b8d7d02` (fusión `130c036`; en el README de
  la bitácora se tomó la versión de `desarrollo`, D-187 (2)). BD `mse_dev` (solo lectura). Sin GPU. Solo documentos y
  scripts de apoyo; no se tocó código del pipeline, por eso no se corrió la suite de tests.
- **Encargo** (D-186 (3)): que el conocimiento operativo no viva solo en la sesión: `.claude/` con skills, agentes y
  traspaso, con la evidencia de cada decisión y marcando lo no verificado.

## 1. Qué se creó

| Ruta | Qué |
|---|---|
| `.claude/README.md` | qué hay, orden de lectura (bitácora primero), reglas de la carpeta |
| `.claude/HANDOFF.md` | traspaso a las 22:15–22:18: procesos vivos, datos, ramas, a medias, pendientes del dueño |
| `.claude/skills/mse-contexto/` | orientación, rangos, ramas, evidencia, mapa, entorno, qué no hacer; `scripts/sql_ro.py` |
| `.claude/skills/mse-scraper-dropi/` | pasada `deep`: estado, lanzar/reanudar (comando exacto), abortos, sondas, pasada nueva, cobertura, loader, sonda de búsqueda |
| `.claude/skills/mse-refresco/` | cadena completa con flags vigentes y tiempos medidos; `scripts/run_step.sh`, `memwatch.ps1`, `foto-bd.sql`, `pendientes-corte.sql`, `resumen-build.sql` |
| `.claude/skills/mse-etiquetado/` | lotes, anotadores en paralelo, importación, control de calidad; `brief-anotador.md`, `scripts/contact_sheet.py`, `merge_parts.py`, `spotcheck_sheets.py` |
| `.claude/skills/mse-calibracion/` | precisión por regla, CV y reentreno del scorer, bandas, builds de laboratorio |
| `.claude/skills/mse-bitacora/` | hallazgos, decisiones, cronología, evidencia, fusiones; `scripts/bitacora_lint.py` |
| `.claude/skills/mse-handoff/` | cierre y apertura de sesión; `plantilla-HANDOFF.md` |
| `.claude/agents/*.md` | orquestador, anotador-pares, agente-calibracion, agente-refresco, agente-scraper, agente-investigacion, revisor-bitacora, agente-hotfix |

Fuentes leídas: README, estado-actual (09:35 y 22:05), informe de la noche, plan-v2 de la bitácora; runbook-v2,
architecture-v2, etiquetas-claude, supplier-identity; evidencias del 2026-09-25 (refresco `cv2.5`, calibración,
etiquetas, sonda, image-cdn); H-210…H-218, H-240…H-279; D-180…D-187, D-190…D-194, D-210…D-246; docstrings de
`deep_catalog.py` y `scraper.py` (DropTools, `9ff5796b`); `workers/vectorizer.py` y `workers/loader.py` de MSE; la
memoria de sesión (sin credenciales).

## 2. Comandos verificados

- `--help` de 15 comandos de `manage.py` y 14 scripts de `scripts/` citados en las skills, más
  `unified_product_winner --help` de DropTools con su venv: todos con código 0 (21:52–22:00). Líneas `usage`:
  [`claude-skills/help-verificado.txt`](claude-skills/help-verificado.txt).
- Scripts nuevos probados:
  - `sql_ro.py`: lectura correcta y un `UPDATE` rechazado con `ReadOnlySqlTransaction` (21:54).
  - `foto-bd.sql` (47.9 s), `pendientes-corte.sql` (2.7 s), `resumen-build.sql` (3.4 s; reproduce las cifras de `cv2.5`
    frente a `cv2.3` de la evidencia del refresco §7.3: 78,619 / 62,292 / 51,298 / 24,791): salidas en
    [`claude-skills/foto-bd-2155.txt`](claude-skills/foto-bd-2155.txt).
  - `run_step.sh` con un comando trivial (tiempos y log escritos, aviso de worktree sin `models/`); `memwatch.ps1` 11 s
    sobre el loader.
  - `contact_sheet.py` (2 pares de `b02`; hoja abierta y revisada), `spotcheck_sheets.py` (4 pares de `b01`),
    `merge_parts.py` sobre `b02` a un archivo aparte: 300 filas, idéntico al `labels.csv` guardado;
    `import_claude_labels.py … b02 --dry-run`: 300 aceptadas, «sin cambios 300».
  - `bitacora_lint.py`: [`claude-skills/lint-2223.txt`](claude-skills/lint-2223.txt).
- Comandos leídos de procesos vivos (Win32_Process, 22:18): la pasada `deep` (lanzada 13:53, con el `sed` que oculta
  correos) y el bucle nocturno del vectorizador (21:47). Foto del entorno:
  [`claude-skills/entorno-2217.txt`](claude-skills/entorno-2217.txt).

## 3. Lo que se encontró (hallazgos H-300…H-305)

| ID | Resumen | Fuente |
|---|---|---|
| H-300 | El agente-scraper-profundo no dejó evidencia ni IDs en MSE: `2026-09-25-scraper-deep.md` no existe (enlace roto del README) y H-230 se cita sin definirse | `lint-2223.txt`, `grep -rn H-230 docs/` |
| H-301 | Las herramientas operativas del día vivían solo en el scratchpad de la sesión (rutas fijas, `.env` de otro worktree) | listado del scratchpad, 21:50 |
| H-302 | `SCRAPER_DEEP_START` crea una pasada nueva y reemplaza `state.json`; los contadores del log y del estado son de la corrida | `deep_catalog.py` `_init_state`; log de la sonda 13:51; `state.json` |
| H-303 | «No hay pendientes» del vectorizador excluye su lista en memoria de productos fallidos (1,695 a las 19:35) | `workers/vectorizer.py`; `vectorizer-20260925.log` |
| H-304 | Solo existe `models/pair_scorer/ps2`; `ps1` no está en ningún checkout | `entorno-2217.txt` |
| H-305 | Las filas de `product_images` con el dominio de relleno bajan (18,782 a las 21:58) y todas son de productos cargados antes del arreglo | `foto-bd-2155.txt` |

## 4. Qué no se verificó

- Lanzar el scraper, el loader o el vectorizador (estaban en manos del orquestador); la exportación de un lote nuevo; los
  scripts de calibración sobre `cv2.5` y 8.1 M pares; el juez en vivo; la UI.
- Por qué el loader (PID 38888) no está vivo a las 22:17 (último ciclo 22:02:26, 11 archivos en cola): observado, no
  investigado (HANDOFF §2).
- Que las skills se carguen solas en una sesión nueva de Claude Code: la estructura sigue el formato
  (`.claude/skills/<nombre>/SKILL.md` con `name` y `description`; `.claude/agents/<rol>.md` con `name`, `description`,
  `tools`, `model`), pero no se abrió una sesión nueva para comprobarlo.

## 5. Cronología

Filas del agente-skills en [`cronologia.md`](../bitacora/cronologia.md) (21:51, 22:22).
