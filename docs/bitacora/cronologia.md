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
| 2026-09-24 23:01 | agente-hashes | Worktree `feat/image-hashes` desde `desarrollo@082280e`. Servicio `image_hashing` (pHash/dHash/aHash, URLs, descargador aiohttp cortés) con tests. | commit 8123987 |
| 2026-09-24 23:06 | agente-hashes | Modelo `ImageHash` + migración `0004_image_hashes` aplicada en `mse_dev` (se reparó `django_migrations_id_seq`, H-087). Servicio `image_duplicates` (SQL exacto + multi-índice). | commits b524afa, a4f724d |
| 2026-09-24 23:11 | agente-hashes | Corregida lectura truncada del descargador (prueba: 273/300 `DECODE_ERROR`). Comando `compute_image_hashes`; corrida completa lanzada. | commit f0dbab0 |
| 2026-09-24 23:59 | agente-hashes | Corrida completa: 63,700 imágenes en 47.7 min, 62,120 OK (H-080). | `docs/evidencia/2026-09-24-image-hashes.md` §2 |
| 2026-09-25 00:14 | agente-hashes | Reporte, inspección visual de 160 pares, filtros de fondo plano y fotos genéricas, `free_positive_pairs()`: 939 pares / 1,387 productos (H-082…H-086, D-045…D-049). | commits f3ba055, c518686; evidencia §5–§8 |
