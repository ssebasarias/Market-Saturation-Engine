# Cronología

| Fecha | Actor | Evento | Evidencia |
|---|---|---|---|
| 2026-09-24 22:10 | orquestador | Inicio de sesión nocturna autónoma. Se crea la rama `desarrollo` desde `main` (2dcfa1e). Se crea esta bitácora. | `git log` |
| 2026-09-24 22:15 | orquestador | Inventario del entorno: Python 3.14.2, Playwright 1.58, torch 2.10, transformers 5.1; Ollama local con qwen3:8b, llama3.1:8b, llama3.2, bge-m3, qwen3-embedding:0.6b; GPU RTX 4060 8 GB; BD MSE (docker `market-saturation-engine-db-1`) con 3000 productos, 3000 embeddings imagen+texto, 296 clústeres, 868 proveedores. | [hallazgos.md](hallazgos.md) H-001..H-003 |
| 2026-09-24 22:44 | agente-higiene | Worktree `../mse-wt-hygiene`, rama `feat/data-hygiene` desde `desarrollo@1edbaa0`; `.env` copiado (gitignored). Exploración de mse_dev: placeholders físicos, prefijos privados de proveedor, listings no-producto. | `git worktree list` |
| 2026-09-24 22:52 | agente-higiene | `pytest.ini` + `tests/conftest.py` (tests de BD se saltan si no hay BD); `config/settings.py` carga `.env` con python-dotenv (D-037, D-038). | commit `726ac7e` |
| 2026-09-24 23:00 | agente-higiene | `services/text_normalizer.py`: `strip_html`, `normalize_title`, `extract_title_signals`, `title_core` (TDD, títulos reales) (D-033). | commit `956cd95` · `tests/test_text_normalizer.py` |
| 2026-09-24 23:01 | agente-higiene | `services/physical_normalizer.py`: placeholders → NULL, peso > 50 = gramos, valores implausibles → NULL (D-031, D-032). | commit `c38aca8` · `tests/test_physical_normalizer.py` |
| 2026-09-24 23:04 | agente-higiene | `services/listing_filter.py`: PRODUCT / SHIPPING_FEE / SERVICE_OR_ADJUSTMENT / TEST_OR_PLACEHOLDER, reglas conservadoras (D-034). Fix: títulos que son solo una referencia no quedan vacíos. | commits `6c74ba1`, `3e33144` |
| 2026-09-24 23:06 | agente-higiene | Migración `0003_hygiene_fields` aplicada a mse_dev; `listing_kind` con DEFAULT en BD (D-030, D-036). | [evidencia §1](../evidencia/2026-09-24-higiene.md) |
| 2026-09-24 23:07 | agente-higiene | `services/saturation_metrics.py`: competidores = proveedores distintos con listing activo PRODUCT; `competition_tier` con cortes en un dict (D-035). | commit `f538a93` |
| 2026-09-24 23:08 | agente-higiene | `manage.py normalize_products` sobre los 25,958 listings (40.6 s): 25,904 PRODUCT, 29 SHIPPING_FEE, 17 TEST_OR_PLACEHOLDER, 8 SERVICE_OR_ADJUSTMENT. | [evidencia §2](../evidencia/2026-09-24-higiene.md) |
| 2026-09-24 23:14 | agente-higiene | Ajuste de reglas h1 (`title_core` nunca queda en «combo»); re-ejecución completa (62.9 s) y `--only-missing` = 0 filas (idempotente). | commit `d670ba2` · [evidencia §2](../evidencia/2026-09-24-higiene.md) |
| 2026-09-24 23:16 | agente-higiene | `scripts/dataset_report.py` genera el reporte del dataset; hallazgos H-030 … H-039 (D-039). | [2026-09-24-dataset-report.md](../evidencia/2026-09-24-dataset-report.md) |
| 2026-09-24 23:18 | agente-higiene | `py -m pytest -q`: 229 passed (217 puros + 12 con BD). `docs/hygiene.md` escrito. | [evidencia §4](../evidencia/2026-09-24-higiene.md) · [hygiene.md](../hygiene.md) |
