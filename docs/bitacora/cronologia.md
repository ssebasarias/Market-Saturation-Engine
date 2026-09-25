# Cronología

| Fecha | Actor | Evento | Evidencia |
|---|---|---|---|
| 2026-09-24 22:10 | orquestador | Inicio de sesión nocturna autónoma. Se crea la rama `desarrollo` desde `main` (2dcfa1e). Se crea esta bitácora. | `git log` |
| 2026-09-24 22:15 | orquestador | Inventario del entorno: Python 3.14.2, Playwright 1.58, torch 2.10, transformers 5.1; Ollama local con qwen3:8b, llama3.1:8b, llama3.2, bge-m3, qwen3-embedding:0.6b; GPU RTX 4060 8 GB; BD MSE (docker `market-saturation-engine-db-1`) con 3000 productos, 3000 embeddings imagen+texto, 296 clústeres, 868 proveedores. | [hallazgos.md](hallazgos.md) H-001..H-003 |
| 2026-09-24 22:50 | agente-similitud | Worktree `../mse-wt-simstudy` (rama `feat/similarity-study` desde `desarrollo`). Exploración de solo lectura de `mse_dev`: 25,958 productos, 19,407 con embedding visual. Diseño de las etiquetas gratuitas (proxies). | `docs/evidencia/similarity-study/tablas.md` T0 |
| 2026-09-24 23:41 | agente-similitud | Corrida completa en frío de `scripts/similarity_study.py`: kNN, proxies, pHash sobre 3,000 imágenes, separabilidad, zona gris, encadenamiento, `review_pairs.csv`. Resultados deterministas (dos corridas dan las mismas cifras). | [2026-09-24-similarity-study.md](../evidencia/2026-09-24-similarity-study.md) |
| 2026-09-24 23:56 | agente-similitud | Informe en español y bitácora: hallazgos H-040..H-049 y decisiones D-040..D-044 (estado: propuesta; decide el orquestador). | [hallazgos.md](hallazgos.md), [decisiones.md](decisiones.md) |
