---
name: mse-contexto
description: Úsala al empezar cualquier sesión o tarea en market-saturation-engine (MSE), al retomar el proyecto después de otra sesión, o cuando no sepas dónde está algo. Da el orden de lectura (bitácora primero), los rangos de IDs, la política de ramas y worktrees, las reglas de evidencia, el mapa de rutas (repo, DropTools, BD, modelos, logs), los hechos del entorno (Python, GPU, Ollama, RAM, disco) y la lista de lo que NO hay que hacer y por qué.
---

# Contextualizarse en MSE

**Qué es el proyecto.** Encontrar «productos ganadores» en el catálogo de Dropi (Colombia): un producto físico que
venden **≤ 2 proveedores distintos** (identidades, no cuentas ni listados). El pipeline v2 es
«recuperar → emparejar → escalar → verificar» ([plan-v2](../../../docs/bitacora/plan-v2.md),
[architecture-v2](../../../docs/architecture-v2.md)). El dueño (sebasarias) delega las decisiones, sigue el trabajo
a distancia y quiere avances breves, en español y con evidencia.

Esta skill no repite cifras: las cifras viven en la bitácora y en `docs/evidencia/`. Aquí está el «cómo orientarse».

## 1. Orden de lectura (la bitácora primero)

1. [`.claude/HANDOFF.md`](../../HANDOFF.md): qué procesos quedaron vivos, qué está a medias, qué espera al dueño.
2. [`docs/bitacora/README.md`](../../../docs/bitacora/README.md): tabla de rangos de IDs, política de ramas, reglas
   de evidencia, recursos compartidos. **Es la norma**; esta skill la resume.
3. [`docs/bitacora/estado-actual.md`](../../../docs/bitacora/estado-actual.md) y el informe más reciente
   (`informe-noche-2026-09-25.md`; `informe-dia-2026-09-25.md` cuando exista, D-186 (6)). Ojo: `estado-actual.md`
   puede ir por detrás de la cronología (el 2026-09-25 a las 21:50 aún decía 09:35): si no cuadran, manda la cronología.
4. Las últimas filas de la cronología: `tail -30 docs/bitacora/cronologia.md`.
5. Las decisiones **vigentes** de su tema (busque, no lea en orden):
   `grep -n "^## D-" docs/bitacora/decisiones.md | grep -i <tema>`. Una decisión de un agente es **propuesta**
   hasta que el orquestador la adopta en otra (D-181 adopta D-190…D-194; D-183 adopta D-210…; D-185 adopta D-230…).
6. Los hallazgos que esas decisiones citan (`grep -n "^## H-2[0-9][0-9]" docs/bitacora/hallazgos.md`) y su evidencia.
7. [`docs/runbook-v2.md`](../../../docs/runbook-v2.md) (comandos) y la skill de la tarea:
   `mse-scraper-dropi`, `mse-refresco`, `mse-etiquetado`, `mse-calibracion`, `mse-bitacora`, `mse-handoff`.

Comprobaciones de arranque (solo lectura, ≈ 1 min):

```bash
cd C:/Users/guerr/Documents/market-saturation-engine
git status --short | head; git worktree list; git log --oneline -8 desarrollo
py manage.py publish_build --list                                    # builds y cuál muestra la API
py .claude/skills/mse-contexto/scripts/sql_ro.py -f .claude/skills/mse-refresco/scripts/foto-bd.sql -v desde=$(date +%F)
py .claude/skills/mse-bitacora/scripts/bitacora_lint.py              # IDs duplicados, enlaces rotos, propuestas sin adoptar
```

Procesos vivos (PowerShell; excluye su propio proceso, ver §7):

```powershell
Get-CimInstance Win32_Process | Where-Object { $_.ProcessId -ne $PID -and $_.Name -match 'python|ollama' } |
  Select-Object ProcessId, CreationDate, @{n='MB';e={[int]($_.PrivatePageCount/1MB)}}, CommandLine | Format-List
```

## 2. Rangos de IDs

- Cada actor escribe hallazgos `H-NNN` y decisiones `D-NNN` **solo en su rango**; así dos ramas nunca crean el mismo ID.
- Pida un rango libre al orquestador (o al dueño) y **anótelo en la tabla del README antes del primer ID**, en un
  commit propio. La fila «libres» de la tabla dice qué queda; la cronología registra las reservas recientes (p. ej.
  21:52 del 2026-09-25: agente-skills H-300…/D-270…, agente-arquitectura H-310…/D-280…).
- Si dos entradas comparten ID por error, no se renumera la antigua: se anota en la nueva (H-146).
- El README no es de unión: al fusionar, su versión de `desarrollo` gana (D-187 (2)); si su rama también añadió la
  fila, quédese con la de `desarrollo`.
- Los agentes de `.claude/agents/` traen un rango **sugerido** que siempre se confirma con el orquestador.

## 3. Ramas, worktrees y dónde se ejecuta cada cosa

- `main` es intocable (D-001). `desarrollo` es la integración y solo la toca el orquestador al fusionar.
- Una tarea = una rama desde `desarrollo` (`feat/…`, `fix/…`, `docs/…`, `exp/…` para experimentos, D-186 (3)) en su
  worktree hermano:
  ```bash
  git -C C:/Users/guerr/Documents/market-saturation-engine worktree add ../mse-wt-<nombre> -b <rama> desarrollo
  cp C:/Users/guerr/Documents/market-saturation-engine/.env C:/Users/guerr/Documents/mse-wt-<nombre>/.env
  ```
- Commits pequeños con prefijo (`feat(…)`, `fix(…)`, `docs(…)`, `test(…)`) y la línea `Co-Authored-By` de la sesión.
  Un agente **no fusiona ni hace push**: deja la rama lista y lo dice en su informe.
- **El pipeline sobre `mse_dev` se ejecuta desde el checkout principal**
  (`C:/Users/guerr/Documents/market-saturation-engine`): `models/`, `raw_data/` y `datasets/` no están en git y un
  worktree no los tiene (el 2026-09-25 el modelo `ps2` vivía primero solo en `mse-wt-calib`, cronología 09:27). Los
  worktrees sirven para código, tests y documentos.
- Migraciones: numere después de la última hoja de `desarrollo` (hoy `0024_winner_ranking_v2`); en `mse_dev` aplique
  solo las suyas: `py manage.py migrate saturation_engine <NNNN>` (README §4).
- Tests: `py -m pytest -q` crea una BD de pruebas por checkout (D-121). Última cifra en la cronología.

## 4. Reglas de evidencia (resumen del README §5)

1. Ninguna cifra sin fuente: un archivo de `docs/evidencia/` (salida de comando, script, SQL) o un hallazgo que lo cite.
2. Evidencia en `docs/evidencia/AAAA-MM-DD-<tema>.md` con fecha real, rama, BD, comandos exactos y commit; datos
   crudos en `docs/evidencia/<tema>/`. Tablas generadas por script; lo escrito a mano se dice.
3. **Vigente** ≠ **propuesta**. Lo no medido se dice («no medido», «no verificado hoy»), nunca se estima en silencio.
4. Cronología: una fila por hito, con la hora de `date` (UTC−5, hora de Bogotá; la BD guarda UTC).
5. Credenciales nunca en el repositorio, la bitácora, los logs ni los mensajes (D-003).

## 5. Mapa de rutas

| Qué | Dónde |
|---|---|
| Repo MSE (checkout principal, rama `desarrollo`) | `C:/Users/guerr/Documents/market-saturation-engine` |
| Worktrees de tareas | `C:/Users/guerr/Documents/mse-wt-<nombre>` |
| DropTools (dueño del scraper y de las credenciales de Dropi) | `C:/Users/guerr/Documents/DropTools`; venv con CUDA: `DropTools/venv/Scripts/python.exe` |
| Scraper modo `deep` (rama `feat/scraper-catalog-deep` de DropTools, sin fusionar allí) | `C:/Users/guerr/Documents/DropTools-wt-scraper/backend/core/domains/winner_products/workers/scraper_components/deep_catalog.py` (docstring = manual) |
| JSONL del scraper y estado de la pasada | `raw_data/*.jsonl` → `raw_data/processed/*.jsonl.gz`; `raw_data/deep_state/state.json`, `catalog_meta.json` |
| Logs de procesos (fuera de git) | `raw_data/logs/` (`scraper-deep-full-*.log`, `loader-daemon-*.log`, `vectorizer-*.log`, `refresco-*.log`) |
| Fotos de los lotes de etiquetas | `raw_data/label_cache/<product_id>/` |
| Modelos del scorer (no versionados) | `models/pair_scorer/<versión>/` del checkout principal (hoy solo `ps2`, H-304) |
| BD del proyecto | `mse_dev` en docker `market-saturation-engine-db-1`, puerto del host **5434** (5432 es un PostgreSQL nativo, H-016) |
| BD de DropTools | `droptools_db`, puerto **5433** (la usa el scraper para leer la cuenta de Dropi) |
| API / UI v2 | `py manage.py runserver 0.0.0.0:8011`; `cd frontend && npm run dev` → `http://localhost:5174/v2/ganadores` |
| Documentos por fase | `docs/{hygiene,image-hashes,retrieval-v2,pair-judge,concept-v2,cluster-v2,pair-scorer-v2,winners-v2,supplier-identity,etiquetas-claude,ui-v2}.md` |
| Investigación | `docs/research/01…05` |

Consultas SQL: `py .claude/skills/mse-contexto/scripts/sql_ro.py` (solo lectura, por TCP, lee el `.env`). El
2026-09-25 `docker exec … psql` se colgaba desde las 13:00 (cabecera de la evidencia del refresco).

## 6. Entorno (medido el 2026-09-25)

| Pieza | Hecho | Fuente |
|---|---|---|
| `py` | Python 3.14.2 global con `torch` **solo CPU** (pip: 2.10.0) | H-270 |
| venv de DropTools | Python 3.14.2 con `torch` CUDA (pip: `2.11.0+cu128`; H-270 cita `2.12.0.dev+cu128`); sin `imagehash` ni `sentence_transformers` | H-270, D-242 |
| GPU | RTX 4060 Laptop 8 GB: **un modelo a la vez** (Ollama o SigLIP) | D-016, H-054 |
| Ollama | `localhost:11434`: `qwen3:8b` (juez y concepto, `think:false`), `gemma3:4b`, `qwen2.5vl:7b`, `bge-m3` (embeddings) | plan-v2 |
| RAM | 15.6 GB; memoria comprometida máx. 61.3 GB (46 GB de paginación); Docker/WSL retiene 9–12 GB | H-274, D-186 |
| Pasos pesados | 6–7 GB cada uno; vectorizador 9–10.6 GB y pierde ≈ 2 GB/h | H-279, H-218 |
| Disco | C: con 16 GB libres a las 21:43; la BD creció a 15 GB (≈ 8.5 GB por build a esta escala) | H-279 |
| Hora | local UTC−5; `build_clusters_v2 --created-before` exige ISO con zona (D-240) | D-240 |

## 7. Qué NO hacer (y por qué)

| No | Por qué / fuente |
|---|---|
| Tocar `main`, hacer push o fusionar en `desarrollo` siendo agente | D-001, README §2 |
| Leer, citar, imprimir o guardar credenciales de Dropi; exportar el estado de sesión del navegador | D-003; el clasificador lo denegó como «Unauthorized Persistence» (memoria de sesión 2026-09-25) |
| Usar el login de Dropi por el MCP sin la autorización **del día** del dueño, o afirmar «entré» sin captura | memoria de sesión 2026-09-25 (el dueño exige captura) |
| Correr el vectorizador con `py` | CPU, versión `fp32` que re-vectoriza todo, RAM agotada (H-270) |
| Lanzar PyTorch en GPU con un modelo de Ollama cargado | la VRAM no alcanza; descargar antes con `keep_alive: 0` (runbook §6) |
| Correr pasos pesados a la vez que el vectorizador | memoria comprometida agotada, `MemoryError`, `rc=139` (H-274, H-279) |
| Construir un build sin `--created-before` con el loader en marcha | clústeres de un listado sin verificar (H-271, D-240) |
| `build_clusters_v2 --rebuild` del build publicado sin volver a puntuar y publicar | borra `winners_v2` en cascada y lo despublica (D-079, D-170) |
| Leer `pair_scores` `ps1` tras un rebuild de pares | describen los pares viejos con el mismo nombre `rv2.1` (H-272, H-278) |
| `TRUNCATE`, borrados o `UPDATE` masivos fuera de su build | BD compartida (README §6); el clasificador denegó el `UPDATE` de `product_images` (D-184: acción del dueño) |
| Reintentar una acción que el clasificador de permisos denegó | se documenta en la cronología y se escala al dueño (lista en `.claude/HANDOFF.md`) |
| Detener procesos de otro actor | denegado al agente-refresco a las 12:24; se pide al orquestador |
| Medir a Claude contra un build o un scorer que ya usan sus etiquetas | circular (H-221, D-213) |
| Entregar al tester listas de `cv2.3` | π ≈ 0.11: listados únicos de una muestra (H-214) |
| Bucles de espera que buscan un patrón en `Win32_Process` sin excluir su propio proceso | el bucle se encuentra a sí mismo y no termina nunca (memoria de sesión) |
| Heredocs largos con apóstrofos en la herramienta Bash | se rompen; use la herramienta Write (memoria de sesión) |
| Renumerar o borrar filas de la bitácora | es histórica; se anota (H-146) |

## 8. Herramientas versionadas en `.claude/`

| Script | Para qué |
|---|---|
| `skills/mse-contexto/scripts/sql_ro.py` | SQL de solo lectura por TCP (`-f archivo.sql`, `-v clave=valor`) |
| `skills/mse-refresco/scripts/foto-bd.sql`, `pendientes-corte.sql`, `resumen-build.sql` | foto de la BD, espera del corte T, resumen de un build frente a otro |
| `skills/mse-refresco/scripts/run_step.sh`, `memwatch.ps1` | tiempos de cada paso y picos de memoria |
| `skills/mse-etiquetado/scripts/contact_sheet.py`, `merge_parts.py`, `spotcheck_sheets.py` | hojas de contacto, unión y validación de partes, control de calidad |
| `skills/mse-bitacora/scripts/bitacora_lint.py` | IDs duplicados, enlaces rotos, IDs sin encabezado, propuestas sin adoptar |

## 9. Verificación de esta skill

- Rutas de §5 comprobadas con `ls` el 2026-09-25 ≈ 22:00. `sql_ro.py` probado contra `mse_dev` (lectura y rechazo
  de un `UPDATE`: `ReadOnlySqlTransaction`). `publish_build --list` corrido a las 21:53.
- La tabla de §6 se copia de los hallazgos citados; las versiones de `torch` salen de `pip show` (22:00).
