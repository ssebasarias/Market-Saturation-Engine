# Evidencia · Refresco de la mañana: build `cv2.7` publicado — 2026-09-26

- **Actor:** agente-refresco-manana (IDs H-370…H-379, D-340…D-349; usados H-370…H-375 y D-340…D-341). Checkout principal,
  rama `desarrollo`, sin cambios de código. HEAD al empezar: `5cd8584` (incluye `dbe4b27`, «merge: feat/bands-v3», fusionado
  por el orquestador a las 02:37, D-192). BD `mse_dev` (docker, puerto 5434). Consultas por `sql_ro.py` (TCP, solo lectura).
- **Resultado:** `cv2.7` construido con **corte T = 2026-09-25T23:45:00-05:00** y **publicado a las 05:59:25** (D-340):
  167,740 listados vendibles, `rv2.2` + `ps2 · psb-v2` + **`bands-v3`** + `sg-v1` + **juez en vivo 60 min (346 pares)**,
  ganadores `wv2.4` con 1,262 etiquetas CLAUDE, **`ranking-v2m`**, **π = 0.6897** y `--q-logit-shift 1.73`:
  **49,803 candidatos, 22,711 entregables**. `cv2.5` queda `ready` como comparación.
- Cambio de encargo a mitad de cadena (mensaje del orquestador, D-192): paso 7 con `--bands bands-v3` en vez de `bands-v2vt`
  y paso 8 con `--ranking ranking-v2m` en vez de `ranking-v2`, con `--dry-run` previo. Aplicado; `bands-v3` no falló.
- Horas locales de `date` (UTC−5). Tiempos: [`manana/tiempos.txt`](manana/tiempos.txt) (copia de
  `raw_data/logs/manana-tiempos.log`); memoria por paso: [`manana/memoria-pasos.txt`](manana/memoria-pasos.txt)
  (`memwatch.ps1`, máximo de memoria privada del proceso); salidas completas en `raw_data/logs/manana-<paso>.log` (fuera de git).

## 0. Resumen por paso

| # | paso | inicio | fin | duración | pico privado | cifra clave |
|---|---|---|---|---:|---:|---|
| 1 | `normalize_products --only-missing` | 02:37:04 | 02:38:13 | 69 s | — | 45,813 filas (PRODUCT 45,746, SHIPPING_FEE 51, TEST 13, SERVICE 3), 725 filas/s |
| 2 | `compute_image_hashes --only-missing --limit 80000` | 02:38:27 | 03:16:09 | 2,262 s | 1.44 GB | 42,502 imágenes (todas las pendientes), 18.8 img/s: ok 42,448; descarga 49 (`http_403` 19, `too_large` 19, `timeout` 11); decodificación 5. **0 productos anteriores a T sin fila de hash** |
| 3 | `embed_titles --only-missing` | 02:40:14 | 02:53:19 | 785 s | 2.51 GB | 45,813 filas: MiniLM 42,525 textos en 124 s (CPU); bge-m3 651 s, 65.3 textos/s. En paralelo con el paso 2 (red), ver §1 |
| 4 | `build_supplier_groups --version sg-v1 …` | 02:53:35 | 02:53:43 | 8 s | — | 7,547 cuentas → 7,415 identidades; 113 grupos (245 cuentas); 443 filas nuevas, 0 cambiadas |
| 5 | `build_candidate_pairs --rebuild --chunk 1024 --build-version rv2.2 …` | 03:16:43 | 03:32:05 | 922 s | 5.47 GB | **11,239,009 pares** `rv2.2` (universo 181,033); enriquecimiento dentro 27 s |
| 6 | `score_candidate_pairs --version ps2 --pairs-build rv2.2 …` | 03:32:44 | 03:41:00 | 496 s | 10.82 GB | 10,441,913 filas `ps2` (reemplaza 7,587,298) |
| 7a | `build_clusters_v2 --build cv2.7 --bands bands-v3 --dry-run …` | 03:41:41 | 03:49:30 | 469 s | 10.72 GB | bloque `bands_v3` (§4.1); nada escrito |
| 7 | `build_clusters_v2 --build cv2.7 --bands bands-v3 … --judge-budget-minutes 60` | 03:50:17 | 05:01:51 | 4,295 s | 10.87 GB | juez 3,609 s (346 pares); 116,310 PRODUCT, 24,856 FAMILY; `ready` |
| 8 | `score_winners_v2 --build cv2.7 … --ranking ranking-v2m --pi 0.6897 --q-logit-shift 1.73` | 05:02:24 | 05:25:27 | 1,383 s | 7.84 GB | **49,803 candidatos, 22,711 entregables** |
| 9a | `ranking_report.py --build cv2.7 --top 50` | 05:25:54 | 05:26:22 | 28 s | — | [informe](ranking-v2/informe-cv2.7.md) |
| 9b | `label_agreement_report.py --build cv2.7 --scorer-version ps2` | 05:26:23 | 05:26:39 | 16 s | — | [informe](etiquetas-claude/acuerdo-cv2.7.md) (1,262 etiquetas) |
| 9c | `supplier_identity_report.py --build cv2.7 --version sg-v1 --pair-scores-version ps2` | 05:26:52 | 05:46:53 | **1,201 s, cortado** | 8.34 GB | superó los 20 min del encargo (`timeout 1200`, rc 124): **sin informe** (H-373) |
| 9d | `scripts/exp/capture_recapture.py --raw-dir raw_data …` | 05:47:14 | 05:47:24 | 10 s | — | N̂ 243,202 (Chapman o1×o2), 243,651 (Schnabel, 4 ocasiones) (§3) |
| 10a | `export_winners_for_tester.py --build cv2.7 --top 100 --deliverable-only` | 05:47:36 | 05:48:25 | 49 s | — | 100 filas; 100/100 fotos responden 200 a un `HEAD` |
| 10b | `export_review_pairs.py --batch-id b05 --queues verif --build cv2.7 --top 100 …` | 05:53:50 | 05:57:15 | 205 s | 0.56 GB | **292 pares** de 52 candidatos (§8); sin anotar |
| 11 | `pytest -q tests/test_api_v2.py` · `publish_build --build cv2.7` | 05:57:32 | 05:59:25 | 16 + 5 s | — | **65 passed**; `cv2.7` publicado, `cv2.5` despublicado |

Cadena completa de 02:37 a 05:59: **3 h 22 min**, de ellos 60 min de juez y 20 min del informe de identidades cortado. Esperas
por RAM (`AvailableMBytes` < 400): 23 s antes del paso 3 y 258 s antes del 10b; ninguna llegó a los 10 min.

## 1. Comandos exactos

Desde `C:/Users/guerr/Documents/market-saturation-engine`, cada uno con
`RUN_STEP_TIMES=raw_data/logs/manana-tiempos.log bash .claude/skills/mse-refresco/scripts/run_step.sh <paso> raw_data/logs/manana-<paso>.log …`
y, en los pesados, `memwatch.ps1` en segundo plano:

```bash
py manage.py normalize_products --only-missing
py manage.py compute_image_hashes --only-missing --limit 80000
py manage.py embed_titles --only-missing
py manage.py build_supplier_groups --version sg-v1 --report-out docs/evidencia/manana/supplier-groups-cv2.7.md --json-out docs/evidencia/manana/supplier-groups-cv2.7.json
py manage.py build_candidate_pairs --rebuild --chunk 1024 --build-version rv2.2 --stats-json docs/evidencia/manana/pairs-stats-rv2.2.json
py manage.py score_candidate_pairs --version ps2 --pairs-build rv2.2 --summary-json docs/evidencia/manana/ps2-rv2.2.json
git -C C:/Users/guerr/Documents/market-saturation-engine log --oneline -1     # 5cd8584; dbe4b27 «merge: feat/bands-v3» es ancestro
py manage.py build_clusters_v2 --build cv2.7 --bands bands-v3 --dry-run --scorer-version ps2 --supplier-identity sg-v1 \
    --created-before 2026-09-25T23:45:00-05:00 --pairs-build rv2.2 --judge-cache-only --summary-json docs/evidencia/manana/summary-cv2.7-dryrun.json
py manage.py build_clusters_v2 --build cv2.7 --bands bands-v3 --scorer-version ps2 --supplier-identity sg-v1 \
    --created-before 2026-09-25T23:45:00-05:00 --pairs-build rv2.2 --judge-budget-minutes 60 --summary-json docs/evidencia/manana/summary-cv2.7.json
py manage.py score_winners_v2 --build cv2.7 --pair-scores-version ps2 --ranking ranking-v2m --pi 0.6897 --q-logit-shift 1.73 --json-out docs/evidencia/manana/winners-cv2.7.json
py scripts/ranking_report.py --build cv2.7 --top 50 --out docs/evidencia/ranking-v2/informe-cv2.7.md
py scripts/label_agreement_report.py --build cv2.7 --scorer-version ps2 --out docs/evidencia/etiquetas-claude/acuerdo-cv2.7.md
timeout 1200 py scripts/supplier_identity_report.py --build cv2.7 --version sg-v1 --pair-scores-version ps2 --out docs/evidencia/manana/identidad-cv2.7.md
py scripts/exp/capture_recapture.py --raw-dir raw_data --out docs/evidencia/manana/captura-recaptura.md --json-out docs/evidencia/manana/captura-recaptura.json
py scripts/export_winners_for_tester.py --build cv2.7 --top 100 --deliverable-only --out docs/evidencia/tester/cv2.7/
py scripts/export_review_pairs.py --batch-id b05 --queues verif --build cv2.7 --top 100 --cache-dir C:/Users/guerr/Documents/market-saturation-engine/raw_data/label_cache
py -m pytest -q tests/test_api_v2.py
py manage.py publish_build --build cv2.7 --notes "agente-refresco-manana: corte T=2026-09-25T23:45-05:00 (--created-before), pares rv2.2 con enriquecimiento, ps2 psb-v2, bands-v3 (D-192), sg-v1, juez en vivo qwen3:8b pj-v2 60 min (346 pares), wv2.4 con 1,262 etiquetas CLAUDE, ranking-v2m, pi 0.6897, q-logit-shift 1.73"
```

Además: `--pairs-build rv2.2` en los clústeres (la tabla solo tiene `rv2.2` tras el rebuild; lo hace explícito) y
`--summary-json`. **No** se ejecutó `enrich_candidate_pairs` (D-188). Los pasos 2 y 3 corrieron a la vez: los hashes están
limitados por la red (1.4 GB) y los títulos por la GPU (bge-m3 en Ollama) y MiniLM en CPU (2.5 GB); la memoria comprometida
libre no bajó de 14 GB. Antes del paso 3, `nvidia-smi`: 1,044 MiB de 8,188 en uso y Ollama sin modelos; bge-m3 se descargó
(`keep_alive: 0`) al terminar. Antes del paso 7: 1,041 MiB en uso, 6,917 MiB libres, Ollama vacío.

Fotos de la BD: [`manana/foto-inicio-0236.txt`](manana/foto-inicio-0236.txt) (181,302 productos, 154,795 embeddings
`fp16`, 219,582 imágenes / 177,080 hashes, 135,489 títulos, `rv2.1` 8,133,187 pares). Corte:
[`manana/corte-T-0316.txt`](manana/corte-T-0316.txt).

## 2. Corte T y universo del build

| medida (SQL 03:16, `created_at < T`) | valor |
|---|---:|
| productos anteriores a T | 167,991 |
| **vendibles activos (`PRODUCT`) = universo del build** | **167,740** |
| … con embedding visual | 154,578 |
| … con fotos y sin embedding visual (fotos que fallan) | 7,419 |
| … sin ninguna fila en `product_images` | 5,743 |
| … con bge-m3 de título | 167,740 (todos, tras el paso 3) |
| … sin higiene `h1` | 0 |
| productos con imagen sin fila en `image_hashes` | 0 |
| productos cargados después de T (fuera del build) | 13,311 |

`build_clusters_v2` confirmó el universo: «167,740 listings activos vendibles (154,578 con visual), cargados hasta
2026-09-25T23:45:00-05:00». Camino solo texto: 13,162 listados (7.8 % del universo; 6.5 % en `cv2.5`).

## 3. π y N̂

- **π = vendibles del universo / N̂ = 167,740 / 243,200 = 0.68972 → `--pi 0.6897`** (encargo, D-191/D-310).
- Captura–recaptura repetida tras el build ([`manana/captura-recaptura.md`](manana/captura-recaptura.md)): Chapman o1×o2
  **243,202** [241,659–244,745], o1×o3 245,065, o2×o3 244,411; Schnabel sobre 4 ocasiones **243,651**; Chao M_h 257,449 (cota
  inferior inflada por ocasiones de tamaños muy distintos, lo dice el propio informe). La unión de lo visto cubre el 69.3 % del
  catálogo (cuentas: 99.7 %). Con Schnabel, π = 0.6884: 0.2 % de diferencia, no se repuntuó.

## 4. Clústeres `cv2.7` ([resumen](manana/summary-cv2.7.json), log `raw_data/logs/manana-clusters.log`)

### 4.1 `--dry-run` con `bands-v3` (D-192)

[`manana/summary-cv2.7-dryrun.json`](manana/summary-cv2.7-dryrun.json), solo caché del juez. Bloque `bands_v3`:
**1,311 listados con foto principal marcador** (`hash_compartido` 670, `url` 438, `logo_reutilizado` 133, `hash_plano` 63,
`hash_conocido` 7); **141,322 pares con foto marcador**; **1,062,458 pares con señal de paquete**. Motivos nuevos:
`GRAY_PACK_PRICE` 1,213 (iniciales) / 1,172 (finales), `GRAY_PLACEHOLDER_PHOTO` 4,462 / 4,454; el scorer tuvo 967 aceptaciones
bloqueadas (`accept_blocked`). Sin errores: se siguió con `bands-v3`. El build real repitió las mismas cifras.

### 4.2 Build real

- Pares dentro del universo 9,916,425 (de 11,239,009); etiquetas de confianza 1,262 CLAUDE.
- Bandas iniciales entre proveedores: ACCEPT 365,776 · GRAY 2,692,776 · REJECT 6,154,884. Primera pasada: cola gris clase `a`
  **2,204,077** pares (`a_gain` 2,175,601), clase `b` 488,699.
- **Juez:** caché 848 filas; de 766 veredictos sobre pares del build, **547 obsoletos** (el listado cambió) y 60 aplicados
  (`weak_different` 32, `reject` 21, `unsure` 4, `accept` 3). **En vivo: 346 pares** en 44 lotes, `qwen3:8b`, prompt **`pj-v2`**
  (lista `pjl-v1`, `listwise=False`), sin visión, clase `a`; 10.42 s/par (p50 10.27, p90 11.53), 0 fallos, parada por
  presupuesto a los 3,609 s. Relaciones: DIFFERENT_MODEL 167, SAME 73, UNSURE 45, DIFFERENT 42, VARIANT 19. Cambios: `reject` 108,
  `weak_different` 101, `accept` 92, `unsure` 45.
- Scorer `ps2` (`psb-v2`: ACCEPT p ≥ 0.5, REJECT p < 0.005): de 2,692,552 grises, ACCEPT 15,196, REJECT 837,309, **siguen GRAY
  1,840,047**. Bandas finales: ACCEPT 381,067 · GRAY 1,840,047 · REJECT 6,992,322.
- **116,310 clústeres PRODUCT**: 88,939 de un listado (**76.5 %**; 79.2 % en `cv2.5`), 21,029 con ≥ 2 proveedores (63,107
  productos); máximo 69 listados; pureza (multi) 0.75; mayor componente conexa de ACCEPT 28,794 (13,612 en `cv2.5`).
  **24,856 familias** (concepto 4,926, concepto+bge 3,654, bge 16,276).
- Identidades `sg-v1`: 7,341 cuentas → 7,209 identidades en el universo; 2,104 clústeres con menos identidades que cuentas, 543
  pasan a ≤ 2.
- Verificación SQL del comando: 116,310 clústeres, **0 discrepancias** de `n_suppliers` y `n_accounts`; 167,740 membresías de
  167,740 productos distintos. Escritura 292 s (9,916,425 `pair_decisions`).

## 5. Ganadores `cv2.7` ([resumen](manana/winners-cv2.7.json))

- 116,310 clústeres; 108,913 con ≤ 2 identidades; 108,512 elegibles; **49,803 candidatos** (α 0.10, FDR del conjunto 0.0546,
  corte P(S ≤ 2) ≥ 0.80). Prior 1 + NegBin (r 0.143, μ 0.460) con π 0.6897, ρ 0.88, λ 0.036.
- `q`: 609 pares juzgados (SAME 108, DIFFERENT 405); 3,675,862 pares grises pendientes, todos con `p_same` `ps2` (procedencia
  `rv2.2`, 0 filas de otro build de pares), desplazados +1.73 en logit.
- Capa de etiquetas `wv2.4`: 1,222 etiquetas CLAUDE sobre pares de miembros; 0 decisiones cambiadas y 0 pares añadidos (el build
  ya las usó como etiquetas de confianza).
- Estados de los candidatos: VERIFIED 27,495 · PENDING 19,232 · UNVERIFIED 3,076 · (REJECTED 49 no candidatos). Por base:
  VERIFIED `none` 23,202 / `scorer` 4,185 / `claude` 76 / `mixed` 32; PENDING `none` 9,972 / `scorer` 9,086 / `mixed` 94 /
  `claude` 78 / `judge` 2; UNVERIFIED `none` 2,574 / `scorer` 502.
- **`ranking-v2m`: 22,711 entregables** (VERIFIED 12,581 · PENDING 9,050 · UNVERIFIED 1,080). Excluidos (una regla puede excluir
  junto con otras): precio bajo 11,388, margen bajo 11,040, margen desconocido 4,745, título genérico 3,781, sin foto 1,802 (551
  candidatos con todas sus fotos marcador), sin stock 4. Base de los entregables: `none` 16,664, `scorer` 5,918, `claude` 72,
  `mixed` 55, `judge` 2.
- Tiempo 1,383 s: carga 534 s, puntuación 557 s, ranking 22 s, escritura 269 s (`cv2.5`: 617 s con 1.68 M grises pendientes).

## 6. Comparación con `cv2.5` ([SQL](manana/resumen-sql-cv2.7.txt), [estado](manana/estado-ganadores-cv2.7.txt))

| medida | `cv2.5` (π = 1, `q` sin ajustar) | `cv2.7` (π = 0.6897, `q` +1.73) |
|---|---:|---:|
| corte T | 2026-09-25 15:00 | 2026-09-25 23:45 |
| listados en el universo | 106,964 | 167,740 |
| pares del build (`candidate_pairs`) | 8,133,187 (`rv2.1`) | 11,239,009 (`rv2.2`) |
| bandas | `bands-v2vt` | `bands-v3` |
| juez | solo caché (99 aplicados) | 60 de caché + 346 en vivo |
| GRAY al final | 842,129 | 1,840,047 |
| clústeres PRODUCT / de 1 listado | 78,619 / 62,292 (79.2 %) | 116,310 / 88,939 (76.5 %) |
| familias | 17,658 | 24,856 |
| clústeres con 1 / 2 / 3 / 4 / 5+ identidades | 65,858 / 8,488 / 2,310 / 907 / 1,056 | 95,281 / 13,632 / 3,838 / 1,551 / 2,008 |
| **candidatos** | **51,298** | **49,803** |
| … VERIFIED / PENDING / UNVERIFIED | 21,665 / 27,718 / 1,915 | 27,495 / 19,232 / 3,076 |
| … de 2 identidades | 1,156 | **0** |
| **entregables** | **24,791** (`ranking-v2`) | **22,711** (`ranking-v2m`) |
| … VERIFIED / PENDING / UNVERIFIED | 10,109 / 14,011 / 671 | 12,581 / 9,050 / 1,080 |
| P(S ≤ 2) de la cabeza (k = 1, sin pendientes) | 0.9994 | 0.9782 |

Con 57 % más universo hay menos candidatos (−2.9 %) y entregables (−8.4 %): π < 1 y la `q` recalibrada hacen caer los
candidatos de 2 identidades (como predijo H-343) y los que tienen muchos grises pendientes. `UNVERIFIED` sube (1,915 → 3,076
candidatos) en proporción al camino solo texto (6,999 → 13,162 listados sin visual en el universo, §2); no es el fallo del
corte de H-271 (en `cv2.4-lab` fueron 15,229).

### 6.1 Top-10 entregables (`rank_v2`; [lista](manana/top10-cv2.7.txt))

| # | título | venta / sugerido (COP) | margen | identidades / cuentas | P(S ≤ 2) | estado · base | puesto en `cv2.5` |
|---:|---|---|---:|---|---:|---|---:|
| 1 | reloj kairos dama pulso en acero | 97,580 / 225,000 | 0.566 | 1 / 1 | 0.9782 | VERIFIED · `claude` (12 pares) | 2 |
| 2 | reloj reward metal cronografo | 90,000 / 180,000 | 0.500 | 1 / 1 | 0.9782 | VERIFIED · `none` | 4 |
| 3 | k5 reloj matrix + linterna y multiherram | 58,000 / 139,900 | 0.585 | 1 / 1 | 0.9782 | VERIFIED · `none` | 6 |
| 4 | smarth g force | 190,000 / 280,000 | 0.321 | 1 / 1 | 0.9782 | VERIFIED · `scorer` | 7 |
| 5 | bolso waterproof niños | 60,000 / 210,000 | 0.714 | 1 / 1 | 0.9782 | VERIFIED · `none` (inventario privado 3) | — |
| 6 | camilla masaje profesional plegable | 359,900 / 600,000 | 0.400 | 1 / 1 | 0.9782 | VERIFIED · `none` | — |
| 7 | combo shilajit electric original | 40,000 / 120,000 | 0.667 | 1 / 1 | 0.9782 | VERIFIED · `none` | 11 |
| 8 | semi gaban formal grecia | 103,000 / 185,000 | 0.443 | 1 / 1 | 0.9782 | VERIFIED · `none` | 12 |
| 9 | reposabrazos ajustable giratorio 360 | 90,000 / 180,000 | 0.500 | 1 / 1 | 0.9782 | VERIFIED · `claude` (12 pares) | 13 |
| 10 | calzado enfermería fit 030 | 84,000 / 180,000 | 0.533 | 1 / 1 | 0.9782 | VERIFIED · `none` | — |

Top-10 de `cv2.5` en `cv2.7`: lipoblue boost (1) deja de ser candidato (§7); reloj kairos (2) → 1; joefox bambú (3) → 14,756
(PENDING, 0.930); reloj reward (4) → 2; 1320g joefox (5) → 17; k5 reloj (6) → 3; smarth g force (7) → 4; combo reloj + perfume
(8) → 18; cepillo sónico (9) → 14,760 (PENDING, 0.909); hoverboard (10) → 18,844 (PENDING, 0.847). Todos siguen siendo listados
de un proveedor dentro de lo scrapeado; varias réplicas o productos con restricciones (relojes de marca, suplementos) siguen sin
filtro (H-264).

### 6.2 Los 100 primeros de `cv2.5` en `cv2.7` ([tabla](manana/top100-cv2.5-en-cv2.7.txt), por el producto representativo)

| destino en `cv2.7` | n |
|---|---:|
| siguen en el top-100 entregable | **70** |
| entregables fuera del top-100 (todos PENDING, P(S ≤ 2) 0.80–0.955) | 21 |
| candidato no entregable (memoria RAM DDR4: `margen_bajo`, ahora 3 listados) | 1 |
| dejan de ser candidatos: 2 identidades por etiquetas de `b04` (§7) | 5 |
| dejan de ser candidatos: P(S ≤ 2) < 0.80 con 1 identidad (asador tipo barril 0.756, reloj cartier r2 0.767, globo mapa mundi 0.506; PENDING) | 3 |

Los 21 que bajan de la cabeza pasan a PENDING: el catálogo ampliado les dio pares grises pendientes y la `q` recalibrada les
da más peso. **No medido** cuánto se debe a cada una de las dos causas.

## 7. Candidatos del top-100 de `cv2.5` que cambiaron por las etiquetas de `b04`

`b04` (362 pares de la cola `verif` sobre `cv2.5`): 334 DIFFERENT, 15 UNSURE, 9 VARIANT, 4 SAME. Los pares SAME/VARIANT tocan 5
candidatos del top-100; en `cv2.7` (etiquetas como confianza en el build y capa `wv2.4`) los 5 tienen 2 identidades y dejan de
ser candidatos:

| puesto `cv2.5` | título | etiquetas SAME/VARIANT de `b04` | en `cv2.7` |
|---:|---|---|---|
| 1 | lipoblue boost | SAME con 2033915 (otro proveedor, «LIPOBLUE BOOST») | 2 identidades, 2 listados, P 0.480, no candidato |
| 31 | kit reloj + audífonos pro2 (KR-718) | 3 VARIANT con combos KR-718 de otros 3 proveedores | 2 identidades, REJECTED |
| 43 | camas para perro y gato anti-estrés | 4 VARIANT (cama en dona antiestrés) | 2 identidades, REJECTED |
| 46 | peluche gato lucyfer | 2 SAME (`verif:top` y `verif:text`) | 2 identidades, REJECTED |
| 99 | puma palermo negro | 1 SAME + 2 VARIANT (`verif:text` y `verif:top`) | 2 identidades, REJECTED |

Además, 19 de los 100 primeros de `cv2.7` tienen base `claude` (verificados o pendientes con pares etiquetados) y 11 `mixed`.

## 8. Lista del tester y cola `verif` `b05`

- **Lista:** [`tester/cv2.7/`](tester/cv2.7/ganadores.md) (`ganadores.csv`, `ganadores.md`, `hoja-de-etiquetado.md`), 100 entregables
  por `rank_v2` con columnas persistidas de `ranking-v2m`: 91 VERIFIED / 9 PENDING; base `none` 62, `claude` 19, `mixed` 11,
  `scorer` 8; **`inventario_privado` > 0 en 4** (puestos 5, 71, 84, 86). Las 100 fotos respondieron 200 a un `HEAD`
  ([lista](manana/fotos-head-cv2.7.txt)).
- **`b05`** ([manifiesto](etiquetas-claude/batches/b05/manifest.md)): **292 pares** (`verif:top` 259: REJECT 249, GRAY 10;
  `verif:text` 33, 8 con el otro listado cargado después del corte) de **52 candidatos**; 48 sin nada que revisar; 12 recortados
  por el tope de 12; excluidos por etiqueta u otro lote 1 (se excluyen los 1,262 etiquetados); 372 fotos (2 fallidas, HTTP 403).
  Motivos `verif:top`: `LOW_SIGNAL` 159, `PRICE_GAP` 72, `NO_VISUAL_LOW_TITLE` 9, `SCORER_REJECT` 9, `GRAY_NO_VISUAL` 5,
  `GRAY_VISUAL` 5. **No anotado** (lo hace el orquestador).

## 9. Informes

- [`ranking-v2/informe-cv2.7.md`](ranking-v2/informe-cv2.7.md): el script recalcula en memoria con `RANKINGS['ranking-v2']` (no
  tiene opción para `ranking-v2m`): cuenta 22,982 entregables frente a los **22,711 persistidos** con `ranking-v2m`; la diferencia
  (271) es la regla de la foto marcador.
- [`etiquetas-claude/acuerdo-cv2.7.md`](etiquetas-claude/acuerdo-cv2.7.md): 1,262 etiquetas CLAUDE (SAME 146, VARIANT 66,
  DIFFERENT 1,010, UNSURE 40), scorer y umbrales tomados del build (`ps2`, `psb-v2`).
- Identidades: **no generado** (H-373).
- [`manana/captura-recaptura.md`](manana/captura-recaptura.md) (§3).

## 10. Publicación (D-340)

Criterios de D-244: `pytest -q tests/test_api_v2.py` **65 passed** (05:57); `is_deliverable` calculado (22,711, `ranking-v2m`);
cifras sin absurdos (candidatos ≠ 0; 76.5 % de clústeres de un listado, por debajo del 79.2 % de `cv2.5`; `UNVERIFIED` explicado
en §6; 0 discrepancias en la verificación SQL del build y `recount_mismatches` 0 en ganadores). `publish_build` → «publicado cv2.7
(116,310 PRODUCT, 24,856 FAMILY, 49,803 candidatos) a las 2026-09-26T10:59:25+00:00; despublicado: cv2.5»
([antes](manana/publish-list-antes.txt), [después](manana/publish-list-despues.txt)). La API no se levantó: la UI no se comprobó.

## 11. Recursos

- Disco C: 14.78 GB libres a las 02:35 → 13.79 GB antes de los pares → **12.06 GB** al publicar. BD `mse_dev` **19 GB**
  (`candidate_pairs` 3.6 GB sin versiones muertas del `UPDATE`, `pair_decisions` 5.3 GB, `pair_scores` 4.5 GB, `winners_v2`
  1.6 GB; [tamaños](manana/tamanos-bd.txt)). Tamaño de la BD antes de la cadena: no medido.
- Memoria: `AvailableMBytes` entre 165 y 1,234 MB en las lecturas previas a cada paso; la VM de WSL con 9–11 GB privados.
  Picos por paso en §0.
  Durante el juez, `llama-server` (qwen3:8b) tenía **6.8 GB privados** y la memoria comprometida libre bajó a 5.2 GB con el build
  en 7.0 GB; se descargó el modelo en cuanto terminó su fase (04:53:16, vigilante en segundo plano) y la fase del scorer llegó a
  10.87 GB con 10 GB comprometidos libres (H-374, D-341).
- GPU: un solo modelo a la vez (bge-m3 en el paso 3, qwen3:8b en el 7); al terminar, Ollama vacío.

Vigilante usado en el paso 7 (Git Bash, en segundo plano; L = log del paso, T = log de tiempos):

```bash
until grep -qa "\] \[juez\] [0-9]* pares texto" $L || grep -qa "### END" $L; do sleep 10; done
curl -s http://localhost:11434/api/generate -d '{"model":"qwen3:8b","keep_alive":0}' >> $T
```

## 12. Lo que no se hizo y avisos

- **Informe de identidades** (`supplier_identity_report.py`): cortado a los 20 min (H-373).
- **`b05`** exportado, no anotado (encargo).
- Procesos ajenos observados y **no tocados** (regla: no detener procesos de otro actor): los bucles de espera del
  agente-experimentos (`scratchpad/e_chain.sh`, `e_chain2.sh`, `waitmem2.sh`, desde las 23:04–23:08) siguen vivos esperando 2 GB
  libres para lanzar `pi_sensitivity.py` y `psf_v2.py` desde `../mse-wt-exp`, que ya está vacío (worktree retirado): si la RAM
  sube, lanzarán `py` contra un archivo inexistente y fallarán en el acto cada 2 min. Conviene que el orquestador los termine.
- El loader daemon (PID 69340) siguió vivo sin cargar nada nuevo (13,311 productos posteriores a T, sin cambios entre las
  02:38 y las 03:16).
