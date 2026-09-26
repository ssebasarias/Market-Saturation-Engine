---
name: mse-refresco
description: Úsala para refrescar el pipeline v2 de MSE sobre el catálogo que va cargando el loader y publicar un build nuevo de clústeres y ganadores (cv2.N) - vectorizador SigLIP en GPU con el Python correcto, corte del catálogo, higiene, hashes, embed_titles, pares, ps2, identidad de proveedor, build_clusters_v2 con los flags vigentes, score_winners_v2 con ranking-v2, informes, exportación para el tester y publish_build. Incluye tiempos medidos el 2026-09-25 a ≈ 145,000 productos y qué vigilar (RAM, GPU, disco, bloqueos).
---

# Refresco completo del pipeline (build `cv2.N`)

Fuente principal: [`docs/evidencia/2026-09-25-refresco-cv2.5.md`](../../../docs/evidencia/2026-09-25-refresco-cv2.5.md)
(agente-refresco, build `cv2.5`, publicado a las 21:43, D-244) y [runbook §3](../../../docs/runbook-v2.md). Todo se
ejecuta **desde el checkout principal** `C:/Users/guerr/Documents/market-saturation-engine` (ahí están `models/` y
`raw_data/`). Registre cada paso con `run_step.sh` (tiempos) y, para los pesados, `memwatch.ps1` (memoria).

Flags vigentes (D-183, D-185, D-240, D-243): `--bands bands-v2vt --scorer-version ps2 --supplier-identity sg-v1`,
`--created-before <T con zona>`, ganadores con `--pair-scores-version ps2 --ranking ranking-v2`. Los defectos de los
comandos **no** son los vigentes (`--bands` = `bands-v1`, scorer = `ps1`, ranking = `ranking-v1`, D-222): páselos siempre.

> **Cambios en camino (22:15 del 2026-09-25):** la rama `fix/refresco-2` (agente-ingenieria, H-320…/D-290…) calcula
> `visual_max_img` y `phash` dentro de `build_candidate_pairs` (D-246; el paso 3.5 dejaría de hacer falta y D-106 queda
> superada al fusionarla, D-187), hace que los informes usen el scorer del build (H-278) y ataca la fuga del
> vectorizador (H-218). Si ya está fusionada, compruebe con `--help` qué flags cambiaron y actualice esta skill.
> El agente-ps3 (H-330…/D-300…) entrena `ps3` con umbrales `psb-v3`: si se adopta, cambia `--scorer-version`.

## 0. Antes de empezar

```bash
cd C:/Users/guerr/Documents/market-saturation-engine
S=.claude/skills; Q="py $S/mse-contexto/scripts/sql_ro.py"
$Q -f $S/mse-refresco/scripts/foto-bd.sql -v desde=$(date +%F) | tee docs/evidencia/refresco/foto-$(date +%Y%m%d-%H%M).txt
py manage.py publish_build --list
df -h /c | tail -1                     # ≥ 10 GB libres: un build a 145k añadió ≈ 8.5 GB a la BD (H-279)
curl -s http://localhost:11434/api/ps  # modelos de Ollama cargados
nvidia-smi --query-gpu=memory.used,memory.total,utilization.gpu --format=csv
```

- Elija el nombre del build: el siguiente libre (`cv2.6`, …). No pise el publicado; los de laboratorio llevan
  `-lab` y no se publican (D-213).
- Memoria libre (PowerShell): `Get-CimInstance Win32_OperatingSystem | Select FreePhysicalMemory, FreeVirtualMemory`
  (en KB). Los pasos pesados necesitan 6–7 GB cada uno y no caben junto al vectorizador y Docker (H-274, H-279).

## 1. Vectorizador SigLIP (GPU) — el paso que más tarda

```bash
# 1) liberar la GPU: descargar cada modelo que liste /api/ps
curl -s http://localhost:11434/api/generate -d '{"model":"qwen3:8b","keep_alive":0}'
# 2) prueba de un ciclo con el Python del venv de DropTools (torch CUDA); NUNCA con `py` (H-270)
PYTHONIOENCODING=utf-8 VECTORIZER_TEXT_PER_CYCLE=0 VECTORIZER_COMPILE=false \
  C:/Users/guerr/Documents/DropTools/venv/Scripts/python.exe manage.py unified_product_winner \
  --stage vectorizer --skip-checks --one-cycle >> raw_data/logs/vectorizer-$(date +%Y%m%d).log 2>&1
grep -a "GPU:\|model_version\|Cycle 1 " raw_data/logs/vectorizer-$(date +%Y%m%d).log | tail -3
```

3) Daemon en segundo plano (`run_in_background`) en **ventanas de 90 min** con espera de RAM: es el bucle exacto de
la noche del 2026-09-25 (lanzado a las 21:47, leído de la línea de comandos del proceso a las 22:18; D-186 (1)):

```bash
cd C:/Users/guerr/Documents/market-saturation-engine && \
until [ "$(powershell -NoProfile -Command "[int]((Get-CimInstance Win32_OperatingSystem).FreePhysicalMemory/1024)")" -gt 2500 ]; do sleep 120; done; \
echo "RAM ok $(date +%H:%M)"; export PYTHONIOENCODING=utf-8 PYTHONUTF8=1 VECTORIZER_TEXT_PER_CYCLE=0 VECTORIZER_COMPILE=false; \
while true; do
  echo "=== vectorizer start $(date +%H:%M) ===" >> raw_data/logs/vectorizer-night.log
  timeout 5400 C:/Users/guerr/Documents/DropTools/venv/Scripts/python.exe manage.py unified_product_winner \
    --stage vectorizer --skip-checks >> raw_data/logs/vectorizer-night.log 2>&1
  echo "=== vectorizer exit rc=$? $(date +%H:%M) ===" >> raw_data/logs/vectorizer-night.log
  sleep 30
done
```

El bucle no descarga Ollama: si en su ventana hay un modelo cargado (juez, conceptos), descárguelo antes o no lo
lance (GPU para un solo modelo).

Comprobaciones: el log dice `GPU: NVIDIA GeForce RTX 4060 Laptop GPU`, `dtype=torch.float16, device=cuda` y
`model_version=siglip-so400m-patch14-384-fp16-v1`; en la BD no aparece ninguna fila `fp32`:
`echo "SELECT model_version, count(*) FROM product_embeddings GROUP BY 1;" | $Q`.

- Ritmo medido: ciclos de ≈ 50 productos en 6–15 s, ≈ 15,800–18,500 productos/h, limitado por la descarga
  (refresco §3). En CPU: 0.23 productos/s y re-vectoriza todo lo `fp16` (inviable, H-270).
- **Fuga de memoria (H-218):** ≈ 2 GB/h; tras 6 h dejó 321 MB libres y ralentizó todo. Por eso las ventanas de
  90 min (`timeout 5400`) del bucle de arriba: reanuda solo. Nota: la RAM **física** libre rara vez supera 2.5 GB con
  Docker, el scraper y otros agentes vivos (0.36–1.05 GB entre las 21:57 y las 22:17): el bucle puede esperar horas.
- **«No hay pendientes» ≠ 0 pendientes (H-303):** el vectorizador salta en memoria los productos que fallan 3 veces
  (`VECTORIZER_MAX_FAILS`, sin imágenes válidas); a las 19:35 eran 1,695 y la consulta del corte seguía viendo 1,534.
  Esa lista se pierde al reiniciar (se reintentan). Espere a «No hay pendientes» o al plazo, no a cero en SQL.
- Se toma los pendientes por `product_id` ascendente (el de Dropi), no por orden de carga (H-275).

## 2. Corte del catálogo T (D-240, D-243)

Con el loader en marcha, fije T (hora de la última línea «No hay pendientes», o un T acordado con el orquestador) y
espere a que lo anterior a T tenga embedding:

```bash
$Q -f $S/mse-refresco/scripts/pendientes-corte.sql -v "T=2026-09-25 15:00:00-05"   # repetir cada 2–5 min
```

El 2026-09-25: 41,928 pendientes a las 14:57 → 1,534 a las 19:30 (plazo final); curva en
`docs/evidencia/refresco/espera-corte.txt`. Sin corte, el build mete ≈ 10,000 listados sin pares por hora de separación
(H-271).

## 3. Cadena tras el vectorizador (medida a ≈ 145,000 productos)

Detenga el vectorizador antes de los pasos 3.3–3.8 si la memoria comprometida libre baja de ≈ 10 GB (H-274).
`R="bash $S/mse-refresco/scripts/run_step.sh"`; `L=raw_data/logs/refresco-<paso>-$(date +%H%M).log`.

| # | Comando (desde la raíz del checkout principal) | Tiempo 2026-09-25 | Pico de memoria | Qué comprobar |
|---|---|---:|---:|---|
| 3.1 | `py manage.py normalize_products --only-missing` | 28–43 s (10–27k filas) | — | filas `h1`; 0 sin higiene en el universo |
| 3.2 | `py manage.py compute_image_hashes --only-missing` y luego `--retry-errors` | 557 s / 12,490 img (22.5 img/s); reintento 232 s | cae con `rc=139` si no hay memoria (reintentar) | 403 reales ≈ 1,500 (sin arreglo, H-080) |
| 3.3 | `py manage.py embed_titles --only-missing` | 1,449 s (MiniLM 27k en CPU + bge-m3 109k filas, 70.8 textos/s) | `MemoryError` a los 8 s con el vectorizador vivo (H-274) | necesita `bge-m3` en Ollama; si la GPU está ocupada deja MiniLM y se repite (D-108) |
| 3.4 | `py manage.py build_candidate_pairs --rebuild --chunk 1024 --stats-json docs/evidencia/refresco/pairs-stats-cv2.N.json` | 1,093 s; 8,133,187 pares | 6.6 GB | `TRUNCATE`: bloquea la cola de revisión de la UI mientras corre (H-135); el nombre es siempre `rv2.1` (D-241) |
| 3.5 | `py manage.py enrich_candidate_pairs --visual-max-img --phash` | **4,104 s** (el cuello: `UPDATE` de 7.5 M filas) | 2.9 GB | la tabla dobla su tamaño (5.3 GB); propuesta D-246 |
| 3.6 | `py manage.py score_candidate_pairs --version ps2 --pairs-build rv2.1 --summary-json docs/evidencia/refresco/score-ps2-cv2.N.json` | 425 s; 7,587,298 filas | 7.4 GB | procedencia: `scored_at` > `candidate_pairs.created_at` y filas = pares entre proveedores (H-272); `ps1` queda obsoleto |
| 3.7 | `py manage.py build_supplier_groups --version sg-v1 --report-out docs/evidencia/refresco/supplier-groups-cv2.N.md --json-out docs/evidencia/refresco/supplier-groups-cv2.N.json` | 10 s (7,104 cuentas) | — | **justo antes** del build: el loader crea cuentas en cada ciclo (H-254) |
| 3.8 | `py manage.py build_clusters_v2 --build cv2.N --bands bands-v2vt --scorer-version ps2 --supplier-identity sg-v1 --created-before 2026-09-25T15:00:00-05:00 --judge-cache-only --summary-json docs/evidencia/cluster-v2/summary-cv2.N.json` | 486 s (107k listados, solo caché) | 6.5 GB | % de clústeres de un listado, GRAY, veredictos obsoletos del juez; `build_registry` en `ready` |
| 3.9 | `py manage.py score_winners_v2 --build cv2.N --pair-scores-version ps2 --ranking ranking-v2 --json-out docs/evidencia/refresco/winners-cv2.N.json` | 617 s | 5.7 GB | candidatos, entregables, `UNVERIFIED`; avisa si hay candidatos sin `hygiene_version` |

Juez en vivo en vez de `--judge-cache-only` (GPU libre, un solo modelo): `--judge-budget-minutes N` (qwen3:8b, `pj-v2`,
≈ 11.5–13.4 s por par, 3.71 GPU·h por 1,000 pares, H-096); `--judge-classes a,b` amplía la cola. **No verificado
hoy**: `cv2.5` se hizo solo con caché (D-243).

Total del 2026-09-25 desde el fin de la espera hasta publicar: **2 h 13 min**. Extrapolación a ≈ 240,000 productos:
cadena ≈ 5–6 h más el juez; `candidate_pairs` ≈ 9 GB; pasos de ≈ 11–12 GB que deben correr solos (refresco §9).

## 4. Informes, lista del tester y publicación

```bash
py scripts/ranking_report.py --build cv2.N --all-builds --out docs/evidencia/ranking-v2/informe-cv2.N.md            # 18 s
py scripts/label_agreement_report.py --build cv2.N --scorer-version ps2 --out docs/evidencia/etiquetas-claude/acuerdo-cv2.N.md   # 36 s
py scripts/supplier_identity_report.py --build cv2.N --out docs/evidencia/refresco/identidad-cv2.N.md              # 788 s
$Q -f $S/mse-refresco/scripts/resumen-build.sql -v b=cv2.N -v old=cv2.5 > docs/evidencia/refresco/resumen-sql-cv2.N.txt
py scripts/export_winners_for_tester.py --build cv2.N --top 100 --deliverable-only --out docs/evidencia/tester/cv2.N/  # 12 s
py -m pytest -q tests/test_api_v2.py                                        # 64 passed el 2026-09-25
py manage.py publish_build --build cv2.N --notes "<quién>: corte T=…, juez …, bands-v2vt + ps2 + sg-v1 + ranking-v2"
py manage.py publish_build --list
```

- **H-278:** `supplier_identity_report.py` puntúa con `ps1` (obsoleto tras el rebuild de pares): sus cifras absolutas
  no son las del build, solo la diferencia cuentas → identidades. `label_agreement_report.py` rotula los umbrales de
  `psb-v1` (0.9 / 0.00378) aunque puntúe `ps2` (`psb-v2` = 0.50 / 0.005).
- Lista del tester: compruebe que las 100 fotos responden 200 a un `HEAD` (así se hizo en `cv2.3` y `cv2.5`,
  `docs/evidencia/refresco/fotos-head-cv2.5.txt`). Réplicas de marca y productos para adultos siguen sin marcar (H-264).
- Criterio para publicar (D-244): tests de API en verde, `is_deliverable` calculado, cifras sin absurdos (candidatos
  ≠ 0, % de un listado por debajo del build anterior, `UNVERIFIED` no disparado), verificación SQL sin discrepancias.
  Publicar despublica el anterior; reconstruir el publicado lo despublica (D-170).
- `ranking-v2` lee los listados de hoy: tras refrescar precios o hashes, `score_winners_v2 --build cv2.N --ranking
  ranking-v2 --ranking-only` (≈ 30 s en `cv2.3`, H-265).

## 5. Conceptos (opcional, GPU, ventanas)

```bash
py manage.py extract_concepts --only-missing --model qwen3:8b --order groups --max-minutes 240 --unload-others
py manage.py canonicalize_concepts          # 653 s el 2026-09-25 (9,175 conceptos)
py manage.py propagate_concepts             # 1,622 s; a esta escala asigna solo 3.5 % (H-273)
```

≈ 2,000 productos/h con qwen3:8b y la GPU dedicada (cronología 11:46). Priorice los productos de clústeres candidatos
(`--ids-file`, D-016); para que las familias usen los conceptos, repita 3.8–4 con un build nuevo.

## 6. Qué vigilar mientras corre

| Riesgo | Señal | Respuesta | Fuente |
|---|---|---|---|
| RAM / memoria comprometida | `MemoryError`, `rc=139`, Git Bash «fork: Resource temporarily unavailable» | parar el vectorizador; un paso pesado a la vez; `memwatch.ps1` | H-274, H-279 |
| GPU ocupada | Ollama `evicting`, `embed_titles` sin avanzar | descargar modelos (`keep_alive: 0`), agrupar por modelo | runbook §6 |
| Disco | < 10 GB libres en C: | no construir otro build; borrar builds viejos lo decide el dueño | H-279 |
| Bloqueos | la UI de revisión se cuelga durante 3.4; `--rebuild` borra ganadores en cascada | no abrir la UI; repetir 3.9 y publicar | H-135, D-079, D-170 |
| `docker exec` colgado | consultas sin respuesta | `sql_ro.py` (TCP) | refresco, cabecera |
| Procedencia del scorer | `[scorer] AVISO: … otro build de candidate_pairs` | re-puntuar 3.6; con `rv2.1` repetido el aviso **no** salta: comprobar a mano | D-164, H-272 |
| Juez obsoleto | `[juez] caché: N veredictos obsoletos` | esperado (listado cambió); una pasada con GPU los repide | H-193 |

## 7. Registro

Cronología: una fila por paso relevante (inicio de espera, pares, `ps2`, build, ganadores, publicación) con enlace a
la evidencia `docs/evidencia/AAAA-MM-DD-refresco-cv2.N.md`; copie `raw_data/logs/refresco-tiempos.log` a
`docs/evidencia/refresco/tiempos.txt` (los logs no se versionan). Hallazgos y decisiones en su rango (skill `mse-bitacora`).

## 8. Qué está verificado

| Qué | Estado |
|---|---|
| `--help` de todos los comandos y scripts de esta skill (flags de la tabla) | verificado 21:52–22:00 en `desarrollo@263d314` |
| `foto-bd.sql`, `pendientes-corte.sql`, `resumen-build.sql` con `sql_ro.py` | ejecutados 21:55–21:57 (el resumen reproduce las cifras de `cv2.5`) |
| `run_step.sh`, `memwatch.ps1` | probados con un comando trivial y con el loader (21:57) |
| Tiempos de la tabla §3 | medidos por el agente-refresco (evidencia citada), no re-ejecutados |
| Bucle del vectorizador (§1) | leído de la línea de comandos del proceso vivo (22:18); en espera de RAM, **no verificado** en marcha por el agente-skills |
| Juez en vivo, conceptos | **no verificados hoy** por el agente-skills |
