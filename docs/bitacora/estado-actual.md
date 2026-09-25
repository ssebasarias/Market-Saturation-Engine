# Estado actual (se sobreescribe)

**Última actualización:** 2026-09-24 23:20 — orquestador

## Datos
- BD de desarrollo `mse_dev` (docker `market-saturation-engine-db-1`, puerto host 5434): 25,958 productos reales de Dropi (mayo–junio 2026), 3,574 proveedores, 25,958 embeddings de texto, 19,407 embeddings visuales, 45,499 embeddings por imagen, 63,700 imágenes. 0 clústeres, 0 conceptos (se reconstruyen en v2).
- `mse_db` conserva el seed de 3k del repo.

## Funciona (con evidencia)
- Importación DropTools → MSE (`docs/evidencia/2026-09-24-import-droptools.txt`).
- Django en el host contra `mse_dev` (`.env` cargado por `settings.py`; puerto 5434).
- Loader en modo `--one-cycle`.
- Ollama local con gemma3:4b, qwen3:8b, qwen2.5vl:7b (benchmark en `plan-v2.md`).

## No funciona / bloqueado
- Pipeline v1 (clasificador, clusterizador, ganadores): diagnosticado como roto por diseño (H-006…H-015); se reemplaza por v2.
- Login/scraping de Dropi: bloqueado por el clasificador de permisos del entorno en esta sesión (H-019, D-008). Requiere acción del dueño.

## En curso (agentes, ramas)
- Investigación 03 (clasificación/concepto de producto) → `docs/research/03-…md`.
- `feat/data-hygiene` (higiene: títulos, físico, listing_kind, reporte del dataset).
- `feat/similarity-study` (calibración de umbrales, zona gris, encadenamiento).
- `feat/image-hashes` (pHash/dHash de 63k imágenes; pares idénticos entre proveedores).
- `feat/pair-judge` (juez LLM/VLM + benchmark de acuerdo).

## Siguiente
- Fusionar 0/0b/0c/0d en `desarrollo` (migración de merge), lanzar concepto v2, recuperación v2, clustering v2, ganadores v2, UI v2 (ver `plan-v2.md`).
