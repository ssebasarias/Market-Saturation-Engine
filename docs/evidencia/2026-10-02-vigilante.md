# Vigilante del vectorizador y `embed_titles` (agente-hotfix-vigilante, 2026-10-02)

Rama `fix/vigilante-2`. Hallazgos H-650…H-652, decisiones (propuesta) D-630…D-632. No se lanzó el vigilante real ni
el vectorizador; no se corrió la suite completa (en el checkout principal corría `score_winners_v2 --build cv2.9`).

## 1. Vigilante (`scripts/ops/vectorizer_watch.ps1`)
- **Defectos** (de `2026-09-30-refresco-cv2.9.md` y `.claude/HANDOFF.md` §5): solo paraba por commit > 58.5 GB; el
  patrón era una lista de nombres sin `score_candidate_pairs`; relanzó el vectorizador a las 17:50 con
  `score_winners_v2` vivo.
- **Arreglo:** la lógica sale a `vectorizer_watch_lib.ps1` (funciones puras) y el bucle solo las usa.
  - `Get-HeavyReason`: `manage.py <cmd>` es pesado salvo `unified_product_winner --stage loader|vectorizer` y
    `runserver`; `scripts/**/*.py` (p. ej. `explorer_report.py`, informes, bench, entrenos) también, salvo
    `vectorizer_memory_probe` (sonda del propio vectorizador). Criterio: un informe de `scripts/` abre la BD y carga
    matrices, así que compite por RAM igual que un `manage.py`. `pytest` y otros `py -m` no cuentan.
  - `Get-HeavyProcesses`: solo procesos `python/pythonw/py`; excluye `$PID` y cualquier línea con `vectorizer_watch`.
  - `Get-WatchDecision`: corriendo + pesado -> para; corriendo + commit > tope -> para; parado + pesado -> espera;
    parado + commit >= umbral -> espera; si no, arranca.
  - Log: `PARA …: paso pesado vivo (pid N manage.py X)`, `espera: …`, `ARRANCA …` con el motivo.
- **Pruebas:** Pester instalado es 3.4.0 (sintaxis antigua), así que se usó el script plano
  `scripts/ops/vectorizer_watch.tests.ps1` (30 PASS, 0 FAIL). Salida completa:
  `docs/evidencia/vigilante/vectorizer_watch.tests.salida.txt`.
- **Humo (`-Smoke`):** lanza `py -c "import time; time.sleep(60)  # manage.py score_winners_v2 --build cv2.9"`, lo
  busca con la consulta real `Win32_Process`, comprueba que se ve (`manage.py score_winners_v2`; el lanzador `py` y el
  `python` hijo salen ambos), que con el vectorizador corriendo la decisión es `stop`, que parado es `wait`, y que
  muerto el falso deja de verse. Solo mata el proceso que lanzó.

## 2. `embed_titles`
- **Causa:** con Ollama caído `OllamaEmbedder` agota reintentos y lanza `OllamaUnavailable`; el comando lo capturaba,
  ponía `bge_failed=True` y terminaba normalmente (rc 0).
- **Arreglo:** tras escribir lo pendiente y registrar el resumen, `CommandError` (rc 1) con mensaje claro si falló
  Ollama, o si había pendientes y no se escribió ninguno.
- **Pruebas** (`tests/test_retrieval_db.py`, sin red): se actualizó la prueba que toleraba el fallo; nuevas:
  `test_embed_titles_fails_when_ollama_unreachable_without_network` (transporte simulado con `URLError`) y
  `test_embed_titles_fails_when_nothing_written_with_pending`. `py -m pytest -q tests/test_retrieval_db.py`: 21 passed.

## 3. Pendiente para el orquestador
- Tras fusionar, relanzar el vigilante (no está corriendo):
  `powershell -File scripts/ops/vectorizer_watch.ps1 -StartBelowGB 50.5 -StopAboveGB 58.5 -IntervalSec 120`
  y solo cuando no haya pasos pesados (de todos modos no arrancará el vectorizador mientras haya uno).
- Cualquier script que encadene `embed_titles` ahora recibe rc 1 si Ollama está caído.
- Pester 3.4: si se actualiza, las pruebas pueden migrarse; no hay urgencia.
