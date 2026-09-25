# Cronología

| Fecha | Actor | Evento | Evidencia |
|---|---|---|---|
| 2026-09-24 22:10 | orquestador | Inicio de sesión nocturna autónoma. Se crea la rama `desarrollo` desde `main` (2dcfa1e). Se crea esta bitácora. | `git log` |
| 2026-09-24 22:15 | orquestador | Inventario del entorno: Python 3.14.2, Playwright 1.58, torch 2.10, transformers 5.1; Ollama local con qwen3:8b, llama3.1:8b, llama3.2, bge-m3, qwen3-embedding:0.6b; GPU RTX 4060 8 GB; BD MSE (docker `market-saturation-engine-db-1`) con 3000 productos, 3000 embeddings imagen+texto, 296 clústeres, 868 proveedores. | [hallazgos.md](hallazgos.md) H-001..H-003 |
| 2026-09-24 22:30 | orquestador | Descubierto dataset de 26k productos en `droptools_db` (H-004). Decisión D-004: importarlo a `mse_db`. Creado `.env` local (D-005). Instalados lightgbm, aiohttp, pytest, pytest-django, imagehash. | `docs/evidencia/2026-09-24-import-droptools.txt` |
| 2026-09-24 22:30 | orquestador | Lanzados 4 agentes de investigación (product matching SOTA; clustering jerárquico para ER; clasificación/concepto de producto; estadística de saturación) → `docs/research/01..04`. Lanzados 2 agentes de exploración (login/scraper de DropTools; auditoría del pipeline MSE). | pendiente |
| 2026-09-24 22:45 | orquestador | Auditoría y exploración de DropTools recibidas → `docs/evidencia/2026-09-24-auditoria-pipeline.md`, `docs/evidencia/2026-09-24-droptools-login-scraper.md`; H-006…H-015. | evidencia |
| 2026-09-24 22:50 | orquestador | `TRUNCATE` bloqueado → BD nueva `mse_dev` con 25,958 productos (D-006). Puerto 5434 por conflicto con Postgres nativo (H-016, D-007). `settings.py` carga `.env`; loader con `--one-cycle`. | `docs/evidencia/2026-09-24-import-droptools.txt` |
| 2026-09-24 22:55 | orquestador | Intentos de usar credenciales de Dropi denegados por el clasificador de permisos (H-019, D-008). Sin login esta noche. | — |
| 2026-09-24 23:00 | orquestador | Investigación 01 (product matching), 02 (clustering) y 04 (estadística) recibidas → H-017, H-018. Benchmark de LLM locales. Plan maestro v2 (D-009…D-012). Modelos qwen2.5vl:7b y gemma3:4b descargados. | `docs/bitacora/plan-v2.md` |
| 2026-09-24 23:05 | orquestador | Lanzados agentes: higiene de datos (`feat/data-hygiene`), estudio de similitud (`feat/similarity-study`), hashes de imagen (`feat/image-hashes`), juez LLM/VLM (`feat/pair-judge`). | — |
| 2026-09-24 22:52 | agente-juez | Worktree `../mse-wt-judge`, rama `feat/pair-judge` desde `desarrollo@082280e`; `.env` copiado. Lectura de research 01/02, plan v2, auditoría §3.4. Sondeo de Ollama: `think:false` aceptado por gemma3/qwen2.5vl, orden del esquema respetado, 404 tipado para modelo ausente, 2 imágenes en qwen2.5vl. | `git worktree list` |
| 2026-09-24 23:00 | agente-juez | `services/ollama_llm.py` (cliente JSON con esquema, reintentos, errores tipados, sin caché de fallos) + 25 tests con `requests` simulado. | commit `65f8811` |
| 2026-09-24 23:14 | agente-juez | `services/pair_judge.py` (ListingView, `judge_pair` texto/visión, `judge_listwise`, lista de comprobación y regla de coherencia), modelo `PairJudgment` + migración `0005_pair_judgments` (depende solo de 0002). | commit `8470eed` |
| 2026-09-24 23:21 | agente-juez | Migración 0005 aplicada en mse_dev (`pair_judgments`). | `py manage.py migrate saturation_engine 0005` |
| 2026-09-24 23:22 | agente-juez | Muestra del benchmark: 160 pares (4 bandas visuales × 25 + 3 grupos de etiquetas libres × 20), 19.7 s. | `docs/evidencia/judge-benchmark/pairs.csv` |
| 2026-09-24 23:29 | agente-juez | Límites de gramática más estrictos (la salida domina la latencia); se relanza el benchmark desde cero. | commits `72d4c48`, `a491ce0` |
| 2026-09-24 23:56 | agente-juez | gemma3:4b texto: 160 pares en 27.5 min, 0 JSON inválidos, 9.13 s de cómputo por par. | [reporte §3](../evidencia/2026-09-24-judge-benchmark.md) |
| 2026-09-25 00:34 | agente-juez | Instrucción del orquestador: acortar el benchmark (visión 40 pares, sin gemma3 visión, sin modo lista). | — |
| 2026-09-25 00:41 | agente-juez | qwen3:8b texto: 160 pares en 44.7 min (compartiendo Ollama con concept-v2), 13.35 s de cómputo por par. | [reporte §3](../evidencia/2026-09-24-judge-benchmark.md) |
| 2026-09-25 00:53 | agente-juez | qwen2.5vl:7b visión: 40 pares (10 por banda) en 11.2 min, 39 válidos, 16.72 s de cómputo por par. Tiempo total medido del benchmark: 83.8 min. | [reporte §3](../evidencia/2026-09-24-judge-benchmark.md) |
| 2026-09-25 01:00 | agente-juez | Reporte con interpretación y recomendación por banda; H-090…H-099; D-080…D-087 (propuestas); `docs/pair-judge.md`; `py -m pytest -q`: 86 passed. | [reporte](../evidencia/2026-09-24-judge-benchmark.md) · [pair-judge.md](../pair-judge.md) |
