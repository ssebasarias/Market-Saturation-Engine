---
name: mse-refresco
description: Úsala para refrescar el pipeline v2 de MSE sobre el catálogo que va cargando el loader y publicar un build nuevo de clústeres y ganadores (cv2.N) - vectorizador SigLIP en GPU con el Python correcto y --max-cycles, corte del catálogo T, higiene, hashes, embed_titles, pares rv2.N con enriquecimiento dentro, ps2, identidad de proveedor, build_clusters_v2 con bands-v3 y juez en vivo, score_winners_v2 con ranking-v2m, π medido y q recalibrada, cola verif del top, informes, exportación para el tester y publish_build. Incluye tiempos medidos en cv2.7 (2026-09-26, 181k productos) y qué vigilar (RAM, GPU, disco, bloqueos).
---

# Refresco completo del pipeline (build `cv2.N`)

Fuente principal: [`docs/evidencia/2026-09-26-refresco-cv2.7.md`](../../../docs/evidencia/2026-09-26-refresco-cv2.7.md)
(agente-refresco-manana, `cv2.7`, publicado a las 05:59, D-340; cadena de 3 h 22 min) y, para lo anterior,
[`2026-09-25-refresco-cv2.5.md`](../../../docs/evidencia/2026-09-25-refresco-cv2.5.md) y [runbook §3](../../../docs/runbook-v2.md).
Todo se ejecuta **desde el checkout principal** `C:/Users/guerr/Documents/market-saturation-engine` (ahí están
`models/` y `raw_data/`). Registre cada paso con `run_step.sh` (tiempos) y, en los pesados, `memwatch.ps1` (memoria).

**Flags vigentes tras D-188, D-189 y D-360…D-362 (las decisiones nocturnas D-190…D-193 del orquestador se renumeraron a D-360…D-363, D-364)** (los defectos de los comandos **no** lo son: páselos siempre, D-222):

| Paso | Vigente | Decisión |
|---|---|---|
| pares | `build_candidate_pairs --rebuild --chunk 1024 --build-version rv2.N` (un nombre nuevo por rebuild; `cv2.7` usó `rv2.2`). El enriquecimiento (`visual_max_img`, `phash`) va **dentro**: no se corre `enrich_candidate_pairs` | D-188 (D-290, D-291) |
| scorer | `score_candidate_pairs --version ps2 --pairs-build rv2.N`; `ps3` **no** se adopta | D-183, D-300 |
| clústeres | `build_clusters_v2 --bands bands-v3 --scorer-version ps2 --supplier-identity sg-v1 --created-before <T con zona> --pairs-build rv2.N`, primero con `--dry-run`, luego con juez en vivo `--judge-budget-minutes 60` y el modelo del juez descargado al terminar su fase | D-361, D-362 (D-340, D-341) |
| ganadores | `score_winners_v2 --pair-scores-version ps2 --ranking ranking-v2m --pi <vendibles del universo / N̂> --q-logit-shift 1.73` (capa de etiquetas `wv2.4` por defecto) | D-189, D-360, D-361, D-362 (D-310, D-312) |
| vectorizador | venv de DropTools, bucle externo con `--max-cycles 600`; con corte T, `--prefer-created-before T` | D-188 (D-294, D-295) |
| cabeza de la lista | cola `verif` del top-100 exportada, anotada e importada; repuntuar los ganadores y reexportar la lista del tester | D-189, D-362 (3) |

## 0. Antes de empezar

```bash
cd C:/Users/guerr/Documents/market-saturation-engine
S=.claude/skills; Q="py $S/mse-contexto/scripts/sql_ro.py"
$Q -f $S/mse-refresco/scripts/foto-bd.sql -v desde=$(date +%F) | tee docs/evidencia/refresco/foto-$(date +%Y%m%d-%H%M).txt
py manage.py publish_build --list
df -h /c | tail -1                     # ≥ 10 GB libres; la BD pesaba 19 GB tras cv2.7 (H-279, D-187 (4))
curl -s http://localhost:11434/api/ps  # modelos de Ollama cargados
nvidia-smi --query-gpu=memory.used,memory.total,utilization.gpu --format=csv
powershell -NoProfile -Command "(Get-CimInstance Win32_PerfFormattedData_PerfOS_Memory).AvailableMBytes"
```

- Elija el nombre del build: el siguiente libre (`cv2.8`, …). No pise el publicado; los de laboratorio llevan `-lab`
  y no se publican (D-213).
- Memoria: la VM de WSL retiene 9–12 GB (H-219); un paso pesado a la vez. En `cv2.7` `AvailableMBytes` estuvo entre 165
  y 1,234 MB antes de cada paso y las esperas por RAM fueron cortas (refresco-cv2.7 §0).

## 1. Vectorizador SigLIP (GPU) — el paso que más tarda

```bash
# 1) liberar la GPU: descargar cada modelo que liste /api/ps
curl -s http://localhost:11434/api/generate -d '{"model":"qwen3:8b","keep_alive":0}'
# 2) bucle en segundo plano (run_in_background) con el venv de MSE `.venv` (torch CUDA, D-391); NUNCA con `py` (H-270)
cd C:/Users/guerr/Documents/market-saturation-engine && \
export PYTHONIOENCODING=utf-8 PYTHONUTF8=1 VECTORIZER_TEXT_PER_CYCLE=0 VECTORIZER_COMPILE=false; \
while true; do
  echo "=== vectorizer start $(date +%H:%M) ===" >> raw_data/logs/vectorizer-night.log
  .venv/Scripts/python.exe manage.py unified_product_winner --stage vectorizer \
    --skip-checks --max-cycles 600 >> raw_data/logs/vectorizer-night.log 2>&1      # + --prefer-created-before T
  echo "=== vectorizer exit rc=$? $(date +%H:%M) ===" >> raw_data/logs/vectorizer-night.log
  sleep 30
done
```

Es el bucle vivo desde las 06:40 del 2026-09-26 (línea de comandos del proceso, leída hacia las 07:55). Con un corte T
fijado, añada `--prefer-created-before 2026-09-25T23:45:00-05:00` (el T del build): atiende primero lo anterior a T
(H-275, H-325). `--max-cycles 600` ≈ 1–1.5 h por ronda y sale con código 0 (el `timeout 5400` de antes cortaba a mitad
de ciclo). El bucle no descarga Ollama: si hay un modelo cargado (juez, conceptos, bge-m3), descárguelo antes.

Comprobaciones: el log dice `GPU: NVIDIA GeForce RTX 4060 Laptop GPU`, `dtype=torch.float16, device=cuda` y
`model_version=siglip-so400m-patch14-384-fp16-v1`; ninguna fila `fp32`:
`echo "SELECT model_version, count(*) FROM product_embeddings GROUP BY 1;" | $Q`.

- Ritmo: ≈ 15,800–18,500 productos/h, limitado por la descarga (refresco-cv2.5 §3). En CPU es inviable (H-270).
- Memoria (H-218, H-324, H-328): arranca con ≈ 9.2 GB privados (CUDA y modelo) y crece ≈ 0.8 GB/h netos; cada línea
  «Cycle N OK» trae la memoria privada.
- **«No hay pendientes» ≠ 0 pendientes (H-303):** los productos que fallan 3 veces se saltan en memoria (fotos que no
  descargan: 7,419 en el universo de `cv2.7`). Espere a «No hay pendientes» o al plazo, no a cero en SQL.

## 2. Corte del catálogo T y π (D-240, D-243, D-310)

Con el loader en marcha, fije T (con zona) y espere a que lo anterior a T tenga embedding:

```bash
$Q -f $S/mse-refresco/scripts/pendientes-corte.sql -v "T=2026-09-25 23:45:00-05"   # repetir cada 2–5 min
py scripts/exp/capture_recapture.py --raw-dir raw_data --out docs/evidencia/<carpeta>/captura-recaptura.md \
    --json-out docs/evidencia/<carpeta>/captura-recaptura.json                          # 10 s: N̂ del catálogo
```

π = listados vendibles del universo del build (`build_clusters_v2` lo imprime: «N listings activos vendibles … cargados
hasta T») / N̂. `cv2.7`: 167,740 / 243,200 = **0.6897** (Schnabel daba 243,651: 0.2 % de diferencia, no se repuntuó).

## 3. Cadena tras el vectorizador (medida en `cv2.7`, 181,302 productos, universo 167,740)

`R="bash $S/mse-refresco/scripts/run_step.sh"`; `L=raw_data/logs/refresco-<paso>-$(date +%H%M).log`. Los pasos 3.2 y 3.3
pueden ir a la vez (red frente a GPU/CPU); del 3.5 en adelante, uno a la vez y sin el vectorizador si la memoria
comprometida libre baja de ≈ 10 GB (H-274).

| # | Comando (desde la raíz del checkout principal) | Tiempo `cv2.7` | Pico privado | Qué comprobar |
|---|---|---:|---:|---|
| 3.1 | `py manage.py normalize_products --only-missing` | 69 s (45,813 filas) | — | 0 sin higiene en el universo |
| 3.2 | `py manage.py compute_image_hashes --only-missing --limit 80000` (y `--retry-errors`) | 2,262 s (42,502 img, 18.8 img/s) | 1.44 GB | 0 productos anteriores a T sin fila de hash |
| 3.3 | `py manage.py embed_titles --only-missing` | 785 s (MiniLM 124 s CPU, bge-m3 651 s) | 2.51 GB | bge-m3 en Ollama; descargarlo al terminar (`keep_alive: 0`) |
| 3.4 | `py manage.py build_supplier_groups --version sg-v1 --report-out docs/evidencia/<c>/supplier-groups-cv2.N.md --json-out docs/evidencia/<c>/supplier-groups-cv2.N.json` | 8 s (7,547 cuentas → 7,415 identidades) | — | **justo antes** de los pares/clústeres: el loader crea cuentas (H-254) |
| 3.5 | `py manage.py build_candidate_pairs --rebuild --chunk 1024 --build-version rv2.N --stats-json docs/evidencia/<c>/pairs-stats-rv2.N.json` | 922 s (11,239,009 pares; enriquecimiento dentro 27 s) | 5.47 GB | `TRUNCATE`: la cola de revisión de la UI se bloquea (H-135); **sin** `enrich_candidate_pairs` (D-188) |
| 3.6 | `py manage.py score_candidate_pairs --version ps2 --pairs-build rv2.N --summary-json docs/evidencia/<c>/ps2-rv2.N.json` | 496 s (10,441,913 filas) | 10.82 GB | aviso de procedencia si quedan filas de otro build (D-164, D-291) |
| 3.7a | `py manage.py build_clusters_v2 --build cv2.N --bands bands-v3 --dry-run --scorer-version ps2 --supplier-identity sg-v1 --created-before <T> --pairs-build rv2.N --judge-cache-only --summary-json docs/evidencia/<c>/summary-cv2.N-dryrun.json` | 469 s | 10.72 GB | bloque `bands_v3` del resumen (marcadores, pares rescatados `GRAY_PACK_PRICE`) frente a la evidencia de `bands-v3` (D-333) |
| 3.7 | igual sin `--dry-run` y con `--judge-budget-minutes 60` en vez de `--judge-cache-only` (+ vigilante de abajo) | 4,295 s (juez 3,609 s: 346 pares, 10.4 s/par) | 10.87 GB | % de un solo listado, GRAY, veredictos obsoletos; `build_registry` en `ready` |
| 3.8 | `py manage.py score_winners_v2 --build cv2.N --pair-scores-version ps2 --ranking ranking-v2m --pi <π> --q-logit-shift 1.73 --json-out docs/evidencia/<c>/winners-cv2.N.json` | 1,383 s | 7.84 GB | candidatos, entregables, `UNVERIFIED`, `candidates_by_basis` |
| 3.9 | `py manage.py compute_product_categories --only-missing` y `py manage.py compute_category_rollup --build cv2.N` (D-498) | 24 s + 47 s (`cv2.9`) | — | **antes** de `score_type_competition --type-version tipo-v2.1` (desde el 5 oct, D-653) y de `score_sellability`; después de vend-v1 va `score_exito --build cv2.N` (D-646): los dos leen `clusters_v2.category_primary`. Sin él, la API filtra 0 filas por categoría y tipo-v2 no ve insumos ni familias (H-655) |

Vigilante del juez (D-341; Git Bash en segundo plano, `L` = log del paso 3.7, `T` = log de tiempos): el juez retiene
6.8 GB privados del host y la fase siguiente del build llega a 10.9 GB (H-374).

```bash
until grep -qa "\] \[juez\] [0-9]* pares texto" $L || grep -qa "### END" $L; do sleep 10; done
curl -s http://localhost:11434/api/generate -d '{"model":"qwen3:8b","keep_alive":0}' >> $T
```

El juez de texto a 10 s/par no escala a 2 M de pares GRAY (H-372): la verificación de la cabeza es la cola `verif` +
anotación (§4.1); el presupuesto del juez se reserva para candidatos (D-362 (4)). Extrapolación a ≈ 240,000 productos
y a π ≈ 0.86 tras la segunda pasada: no medida.

## 4. Informes, lista del tester y publicación

```bash
py scripts/ranking_report.py --build cv2.N --top 50 --out docs/evidencia/ranking-v2/informe-cv2.N.md           # 28–48 s
py scripts/label_agreement_report.py --build cv2.N --scorer-version ps2 --out docs/evidencia/etiquetas-claude/acuerdo-cv2.N.md  # 16 s
py scripts/supplier_identity_report.py --build cv2.N --sample 5000 --top 100 --out docs/evidencia/<c>/identidad-cv2.N.md
$Q -f $S/mse-refresco/scripts/resumen-build.sql -v b=cv2.N -v old=cv2.7 > docs/evidencia/<c>/resumen-sql-cv2.N.txt
py scripts/export_winners_for_tester.py --build cv2.N --top 100 --deliverable-only --out docs/evidencia/tester/cv2.N/  # 49 s
py -m pytest -q tests/test_api_v2.py                                        # 65 passed el 2026-09-26
py manage.py publish_build --build cv2.N --notes "<quién>: corte T=…, rv2.N, ps2 psb-v2, bands-v3, sg-v1, juez …, ranking-v2m, pi …, q-logit-shift 1.73"
py manage.py publish_build --list
```

- **`ranking_report.py`** (con `fix/ingenieria-2` fusionada, H-375): sin `--ranking` usa el ranking registrado en
  `winners_v2.ranking_version` del build y lo dice en la cabecera; `--ranking ranking-v1|ranking-v2|ranking-v2m` lo
  fuerza. Sobre `cv2.7` da **22,710 entregables = los persistidos** (antes de la rama recalculaba con `ranking-v2`:
  22,982).
- **`supplier_identity_report.py`** (con `fix/ingenieria-2`, H-373, H-381): el build entero no termina en 20 min a
  ≥ 160k listados; `--sample 5000 --top 100` puntúa una muestra estratificada (cabeza y clústeres con más cuentas que
  identidades en censo) y estima el build (FDR ponderada; π y `q` salen de `winners_v2.breakdown.params`). Tiempo y
  memoria medidos: evidencia `docs/evidencia/2026-09-26-ingenieria-2.md`. Sin la rama: correrlo aparte, con la máquina
  libre (D-341 (2)).
- Lista del tester: 100/100 fotos responden 200 a un `HEAD` en `cv2.7`. Réplicas de marca y suplementos sin filtrar (H-264).
- Criterio para publicar (D-244): tests de API en verde, `is_deliverable` calculado, cifras razonables frente al build
  anterior, verificación SQL sin discrepancias. Publicar despublica el anterior; reconstruir el publicado lo despublica
  (D-170).
- `ranking-v2m` lee los listados de hoy: tras refrescar precios o hashes, `score_winners_v2 --build cv2.N --ranking
  ranking-v2m --ranking-only` (H-265).

### 4.1 Verificación de la cabeza (cola `verif`, D-189, D-362 (3))

```bash
py scripts/export_review_pairs.py --batch-id b0N --queues verif --build cv2.N --top 100 \
    --cache-dir C:/Users/guerr/Documents/market-saturation-engine/raw_data/label_cache        # 205 s, 292 pares en b05
# anotar e importar (skill mse-etiquetado), luego repuntuar con la capa de etiquetas y reexportar:
py manage.py score_winners_v2 --build cv2.N --pair-scores-version ps2 --ranking ranking-v2m --pi <π> --q-logit-shift 1.73 \
    --json-out docs/evidencia/<c>/winners-cv2.N-b0N.json
py scripts/export_winners_for_tester.py --build cv2.N --top 100 --deliverable-only --out docs/evidencia/tester/cv2.N/
```

`cv2.7`: `b05` (292 pares de 52 candidatos) sacó 1 del top-100 (colchoneta para mascotas); el resto sigue VERIFIED o
PENDING (estado-actual 06:45).

## 5. Conceptos (opcional, GPU, ventanas)

```bash
py manage.py extract_concepts --only-missing --model qwen3:8b --order groups --max-minutes 240 --unload-others
py manage.py canonicalize_concepts          # 653 s el 2026-09-25 (9,175 conceptos)
py manage.py propagate_concepts             # 1,622 s; a esta escala asigna solo 3.5 % (H-273)
```

≈ 2,000 productos/h con qwen3:8b y la GPU dedicada. Priorice los productos de clústeres candidatos (`--ids-file`, D-016).

## 6. Qué vigilar mientras corre

| Riesgo | Señal | Respuesta | Fuente |
|---|---|---|---|
| RAM / memoria comprometida | `MemoryError`, `rc=139`, Git Bash «fork: Resource temporarily unavailable» | un paso pesado a la vez; `memwatch.ps1`; descargar el juez al terminar su fase | H-274, H-279, H-374 |
| GPU ocupada | Ollama `evicting`, `embed_titles` sin avanzar | descargar modelos (`keep_alive: 0`), agrupar por modelo | runbook §6 |
| Disco | < 10 GB libres en C: (12 GB tras `cv2.7`) | no construir otro build; borrar builds viejos lo decide el dueño | H-279 |
| Bloqueos | la UI de revisión se cuelga durante 3.5; `--rebuild` borra ganadores en cascada | no abrir la UI; repetir 3.8 y publicar | H-135, D-079, D-170 |
| `docker exec` colgado | consultas sin respuesta | `sql_ro.py` (TCP) | H-365 (nota) |
| Hashes desalineados | misma URL con pHash distintos en un producto | `scripts/fix_image_hashes_alignment.py` (con `fix/ingenieria-2`) | H-365, H-380 |
| Juez obsoleto | `[juez] caché: N veredictos obsoletos` (547 de 766 en `cv2.7`) | esperado (listado cambió) | H-193, H-372 |

## 7. Registro

Cronología: una fila por paso relevante con enlace a la evidencia `docs/evidencia/AAAA-MM-DD-refresco-cv2.N.md`; copie
`raw_data/logs/<prefijo>-tiempos.log` a la carpeta de evidencia (los logs no se versionan). Hallazgos y decisiones en su
rango (skill `mse-bitacora`).

## 8. Qué está verificado

| Qué | Estado |
|---|---|
| Comandos y tiempos de §2–§4.1 | los ejecutó el agente-refresco-manana en `cv2.7` (evidencia citada); copiados de su §1 y §0, no re-ejecutados |
| Bucle del vectorizador (§1) | línea de comandos del proceso vivo leída el 2026-09-26 hacia las 07:55 (agente-ingenieria-2) |
| `ranking_report.py` sin `--ranking` sobre `cv2.7` | ejecutado 06:49 en `fix/ingenieria-2`: `ranking-v2m`, 22,710 entregables |
| `supplier_identity_report.py --sample 5000 --top 100` sobre `cv2.7` | ejecutado en `fix/ingenieria-2`; tiempos en la evidencia de la rama |
| Scripts de `scripts/` de la skill (`foto-bd.sql`, `run_step.sh`, …) | verificados el 2026-09-25 (agente-skills); no re-ejecutados hoy |
| Conceptos (§5), extrapolación a 240k | **no verificados hoy** |
