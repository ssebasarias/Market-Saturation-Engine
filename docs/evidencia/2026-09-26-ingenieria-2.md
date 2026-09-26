# Evidencia · agente-ingenieria-2: ranking con la versión del build, identidades por muestra, hashes desalineados, colas por regla y lote `b06` — 2026-09-26

- **Actor:** agente-ingenieria-2 (IDs H-380…H-389, D-350…D-359; usados H-380…H-384 y D-350…D-353). Rama
  `fix/ingenieria-2` en `../mse-wt-ing2`, desde `desarrollo@83bf3a5`; `.env` copiado. BD `mse_dev` (docker, puerto 5434):
  **solo lectura** salvo `image_hashes` en la prueba de §3 (`--apply --limit 500`). SQL por `sql_ro.py` (TCP, `READ ONLY`).
- Horas locales (UTC−5). Máquina compartida con la segunda pasada `deep`, el loader y el vectorizador GPU (7 GB privados):
  `AvailableMBytes` entre 137 y 1,182 MB. Los tests se corrieron por archivos; los picos de memoria de cada corrida, con un
  vigilante `psutil` (privada y de trabajo, árbol de procesos).
- `desarrollo` avanzó a `90956a7` durante la sesión (2 commits de bitácora: D-190…D-193 del orquestador → D-360…D-363,
  D-364). El clasificador de permisos denegó fusionar `desarrollo` en la rama (08:00, «Modify Shared Resources»); no se
  reintentó. Al fusionar la rama: en `docs/bitacora/README.md` gana `desarrollo` y se añade la fila de este agente. Las
  skills ya citan los IDs nuevos.

## 1. `ranking_report.py --ranking` (H-375 → H-383, D-352)

- `--ranking ranking-v1|ranking-v2|ranking-v2m`; sin la opción, el más frecuente de `winners_v2.ranking_version` del build
  (`resolve_ranking`); si el build no registra ninguno o se pide `ranking-v1` (sin compuerta), calcula `ranking-v2` como
  referencia frente al orden v1 (el uso original del script). La cabecera dice la versión y su origen («**Ranking usado:**
  `ranking-v2m` (winners_v2.ranking_version)»), los títulos y tablas llevan el nombre, la §8 compara entregables persistidos
  y recalculados con la misma compuerta y avisa si el build registra otra; `--all-builds` usa la de cada build.
- Comando: `py scripts/ranking_report.py --build cv2.7 --top 50 --out docs/evidencia/ranking-v2/informe-cv2.7.md` (06:49,
  commit `2f12e96`; 32 s, 1.45 GB privados).
- Resultado ([informe](ranking-v2/informe-cv2.7.md)): **22,710 entregables de 49,802 candidatos = los persistidos**
  (`manana/winners-cv2.7-b05.json`: 22,710); exclusiones por regla idénticas a las del resumen de `score_winners_v2`
  (precio 11,388, margen 11,040, margen desconocido 4,745, sin foto 1,802, título genérico 3,781, sin stock 4);
  `is_deliverable` distinto en 0 candidatos; `rank_v2` distinto en 1,715 (máx. |Δ| 1,712: los listados cambiaron desde la
  repuntuación de las 06:39); top-100 100/100. Antes: 22,982 con `ranking-v2`.
- Tests: `tests/test_ranking_report.py` (3): resolución (registrado, forzado, `ranking-v1`, desconocido), informe con
  `ranking-v2m` = persistidos y aviso con `--ranking ranking-v2` (un listado con foto «PRODUCTO-PRIVADO.png» entra solo con
  `ranking-v2`), build sin ranking con `--all-builds`.

## 2. Informe de identidades por muestra (H-373 → H-381, H-382, D-351)

**Diseño** (`scripts/supplier_identity_report.py --sample N --top N`):

- Estratos con datos baratos (listados de hoy + `winners_v2` persistido): `top` = los N primeros entregables por `rank_v2`
  (censo); `cuentas>identidades` con ≤ 2 identidades (censo si cabe en la mitad de la muestra); `candidato`
  (`is_candidate` persistido); `k≤2 no candidato`. Los 7,397 clústeres con ≥ 3 identidades no se puntúan: con k > 2 en las
  dos cuentas no son elegibles en ninguna; sus transiciones de k y los «≤ 2 proveedores» salen **exactos** de los listados.
  Asignación proporcional con mínimo 100 por estrato, semilla 20260926.
- `load_build(cluster_ids=…)`: membresía, `cluster_of`, familias y conteos del prior del build entero; pares, etiquetas y
  `paired_pids` solo de los miembros de la muestra; `population` = (k, foto) de todos los clústeres para que el prior sea
  el del build (modelo `explicit`). Candidatos por **FDR bayesiana ponderada** (N_h / n_h), que estima el corte del build;
  informe con cifras de la muestra y estimación Horvitz–Thompson. π y `q` de `winners_v2.breakdown.params` (0.6897, +1.73).
- Coste (H-381): pares por sonda de índice (`unnest` por lado) en vez de `ANY OR ANY` (recorría el build y hacía *hash* de
  todo `candidate_pairs`); `paired_pids` con `EXISTS`; `row_cache` compartido entre la carga de cuentas y la de identidades;
  `p_same` de la muestra leídos una vez; procedencia de `pair_scores` con 2,000 claves; sin cota pesimista
  (`compute_p_low_lb=False`); soporte del posterior para ≤ 60 proveedores (`smax_k_cap`, `--smax-k-cap 0` lo quita).
  `score_winners_v2` no cambia: las opciones nuevas tienen el comportamiento de antes por defecto.

| corrida | código | tiempo | pico de trabajo / privado | resumen |
|---|---|---:|---:|---|
| 07:46 | `c602950` (OR, cota pesimista, k del build en el soporte) | 1,031 s | 728 MB / 2.04 GB | [primera corrida](ingenieria-2/identidad-cv2.7-primera-corrida.md) |
| 08:12 | `0adaa3c` (sonda, cachés, sin cota) | 494 s | 825 MB / 1.91 GB | [sin tope](ingenieria-2/identidad-cv2.7-sin-tope.md): **resumen idéntico** (`diff`) a la primera |
| 08:18 | `6222909` (+ soporte ≤ 60) | 345 s | 825 MB / 1.89 GB | — |
| 08:24 | `d193340` (+ `p_same` una vez) | **278 s** | 808 MB / 1.84 GB | [informe](manana/identidad-cv2.7.md), [progreso](ingenieria-2/identidad-cv2.7-progreso.txt) |

Desglose de la corrida final: estratos 5 s; carga de cuentas 147 s (pares y etiquetas de 8,078 listados: 99 s de E/S);
`p_same` de 219,377 pares 100 s (E/S); puntuación 11 s; carga de identidades 6 s (caché); puntuación 10 s. Entre la corrida
de las 08:12 y la de las 08:24 el vectorizador re-embebió 779 listados de `cv2.7` (SQL `processed_at`): cambian
`has_visual` (7 UNVERIFIED menos) y el prior; el tope del soporte no mueve la P(S ≤ 2) de clústeres pequeños
(`test_smax_cap_does_not_move_p_low_of_small_clusters`) y deja ≈ 0 a los que tienen cientos de pendientes.

**Resultado** ([informe](manana/identidad-cv2.7.md), muestra de **5,000** clústeres: top 100/100, cuentas>identidades
1,624/1,624, candidato 1,508/49,329, k≤2 no candidato 1,768/57,860):

| medida | cuentas | identidades `sg-v1` |
|---|---:|---:|
| clústeres con ≤ 2 proveedores (exacto) | 108,370 | 108,913 |
| candidatos (≈ build) | ≈ 49,035 | ≈ 49,998 |
| entran / salen (≈ build) | — | ≈ 964 / 0 |
| clústeres con menos identidades que cuentas (exacto) | — | 2,104 |

- Comprobación: `is_candidate` coincide con la lista persistida (puntuada con identidades) en 4,994 de 5,000 clústeres;
  candidatos persistidos 49,802 frente a ≈ 49,998 estimados (+0.4 %).
- Transiciones exactas: 2 → 1: 1,083; 3 → 1: 95; 3 → 2: 369; 4 → 1: 20; 4 → 2: 40 (y las de ≥ 3 identidades en el informe).
  De los 1,083, 346 son candidatos con identidades y ninguno con cuentas.
- Cabeza: 98 de los 100 primeros entregables serían candidatos contando cuentas; `492789` (rank_v2 40) y `508208` (65) son
  2 cuentas de un proveedor.
- Tests: `tests/test_supplier_identity_report_sample.py` (7): asignación, muestra reproducible, FDR ponderada (= la de
  `stats` con pesos 1), estratos, `load_build` de una muestra con la misma P(S ≤ 2) y el mismo prior que el build entero,
  informe de muestra y del build entero, tope del soporte.

## 3. `image_hashes` desalineado (H-365 → H-380, D-350)

**Causa.** El loader (`workers/loader.py`, `_gallery_image_rows` + `ON CONFLICT (product_id, position) DO UPDATE SET url,
is_main, external_id`) reescribe la URL de cada posición y **nunca borra** las posiciones que ya no están en la galería;
`image_hashes` (por `image_id`) no se invalida. `compute_image_hashes` solo calcula filas sin hash. Ejemplo (SQL 07:00):
846397 tiene hoy una galería de 1 foto («PAISAJE-MAR-06.png») y 3 filas: posición 0 = PAISAJE con el pHash `f523…` de la
tabla de medidas; 1 = «FOTO CAJA 5 PIEZAS» (huérfana); 2 = PAISAJE con su pHash `f73b…` (huérfana, `is_main`). Los hashes de
0 y 2 se calcularon en la misma corrida (04:19 del 25) cuando eran fotos distintas.

| medida (SQL 07:05, [`h365-diagnostico.sql`](ingenieria-2/h365-diagnostico.sql)) | valor |
|---|---:|
| productos con filas en `product_images` | 177,391 |
| productos con filas huérfanas (posición ≥ longitud de la galería de hoy) | **14,296** (44,239 filas) |
| productos con ≥ 2 filas `is_main` | 10,697 |
| productos con una URL repetida y pHash distintos (H-365: 4,043 a las 00:05) | **4,626**, todos con huérfanas |
| `image_hashes` OK / DOWNLOAD_ERROR / DECODE_ERROR | 217,865 / 1,671 / 46 |

**Script** `scripts/fix_image_hashes_alignment.py` (`--dry-run` / `--apply`, `--limit N` en productos enteros, `--scope
dup|gallery`): `dup` = las filas de una URL repetida con ≥ 2 pHash distintos (recalcula todas desde su URL de hoy, una
descarga por URL); `gallery` = además las posiciones vigentes de los productos con huérfanas. Solo `UPDATE` de
`image_hashes` con los campos de `compute_image_hashes`; una descarga fallida no pisa el hash; `product_images` no se toca.

| corrida | resultado |
|---|---|
| `--dry-run` (sin descarga) | `dup`: 9,315 filas de 4,626 productos, 4,626 en la posición 0 ([json](ingenieria-2/fix-hashes-dryrun-dup.json)); `gallery`: 18,672 filas de 13,983 productos ([json](ingenieria-2/fix-hashes-dryrun-gallery.json)) |
| `--apply --limit 500` (07:13, 27 s, 208 MB de trabajo) | 500 filas de 250 productos: **250 corregidas (todas en la posición 0)**, 250 sin cambio (la copia huérfana), 0 errores; 250 escritas ([json](ingenieria-2/fix-hashes-apply-500.json)) |
| `--dry-run --scope gallery --limit 400` (46 s) | 400 filas del criterio `gallery`: 13 cambiarían (3.3 %) ([json](ingenieria-2/fix-hashes-dryrun-gallery-400.json)) |
| SQL 07:15 | 4,386 URLs repetidas con pHash distintos (4,626 − 250 + 10 nuevas del loader) |

**Queda para el orquestador:** `py scripts/fix_image_hashes_alignment.py --apply` (≈ 8,800 filas `dup`, ≈ 8 min al ritmo
medido) y, tras cada pasada, repetirlo. Las 44,239 filas huérfanas y el arreglo del loader: D-350. Tests:
`tests/test_fix_image_hashes_alignment.py` (5, fixture del caso 846397 y descarga falsa).

## 4. Colas `rule:<MOTIVO>` (D-314 → D-353)

- `saturation_engine/views/v2/rule_queue.py` + `review.queue_pairs` (la API no la ofrece) + `export_review_pairs.py`
  (`--queues rule:…`, `--rule-visual-min`, `--rule-title-min` para `LOW_SIGNAL`, `--rule-price-gap-visual-min` 0.93 y
  `--rule-price-gap-phash-max` 2 para `PRICE_GAP`, `--seed` = semilla, defecto `d314`). Estrato = `pair_decisions.reason`
  del build, pares entre proveedores con los dos listados vendibles hoy; orden `md5(semilla:pid_a:pid_b)`; excluye pares con
  etiqueta HUMAN/CLAUDE y de otros lotes; `origin` = `rule:<motivo>` (minúsculas: patrón de `pair_labels.origin`). El
  manifiesto trae por regla la población, los abiertos y el peso (abiertos / pares del lote).
- Prueba (08:27, 113 s, 558 MB privados; `--per-queue 3 --no-images`, salida en
  [`prueba-rule/`](ingenieria-2/prueba-rule/manifest.md)):

```bash
py scripts/export_review_pairs.py --batch-id prueba-rule --out-dir <scratchpad>/lotes --build cv2.7 --per-queue 3 --no-images \
    --queues rule:VISUAL_HIGH,rule:VISUAL_TITLE,rule:LOW_SIGNAL --rule-visual-min 0.68 --rule-title-min 0.85
```

| cola | tiempo | población | abiertos |
|---|---:|---:|---:|
| `rule:VISUAL_HIGH` | 30 s | 83,952 | 83,952 (ninguno etiquetado) |
| `rule:VISUAL_TITLE` | 25 s | 236,237 | 236,236 |
| `rule:LOW_SIGNAL` (visual ≥ 0.68, título ≥ 0.85) | 54 s | 202,048 | 202,025 |

- Motivos de `cv2.7` entre proveedores (SQL 07:50, 11.7 s): `LOW_SIGNAL` 4,252,727 · `GRAY_VISUAL` 1,672,673 · `PRICE_GAP`
  1,223,508 · `SCORER_REJECT` 837,309 · `NO_VISUAL_LOW_TITLE` 677,639 · `VISUAL_TITLE` 236,237 · `GRAY_NO_VISUAL` 122,089 ·
  `VISUAL_HIGH` 83,952 · `TITLE_EXACT` 25,960 · `PHASH` 16,935 · `SCORER_ACCEPT` 15,196 · `GRAY_TEXT_IMAGE_PENDING` 12,239 ·
  `GRAY_GENERIC_TITLE` 9,773 · `GRAY_TITLE_LOW_VISUAL` 9,136 · `GRAY_MODEL_CODE` 8,355 · `GRAY_PLACEHOLDER_PHOTO` 4,454 ·
  `VISUAL_JACCARD` 1,448 · `GRAY_PACK_PRICE` 1,172 · `TEXT_ONLY` 1,032 · `HUMAN_DIFFERENT` 1,010 · `HUMAN_SAME` 212 · juez 380.
- Tests: `tests/test_rule_queue.py` (3): nombres, filtros, estratos, semilla, exclusiones, `queue_pairs`, exportación y
  manifiesto.

## 5. Lote `b06` (D-283 + parte de D-314; sin anotar)

```bash
py scripts/export_review_pairs.py --batch-id b06 --build cv2.7 --per-queue 100 \
    --queues rule:PRICE_GAP,rule:VISUAL_TITLE,rule:LOW_SIGNAL --rule-visual-min 0.68 --rule-title-min 0.85 \
    --cache-dir C:/Users/guerr/Documents/market-saturation-engine/raw_data/label_cache
```

08:27–08:30 (205 s, 819 MB privados / 308 MB de trabajo; [log](ingenieria-2/export-b06.txt)). Salida:
[`etiquetas-claude/batches/b06/`](etiquetas-claude/batches/b06/manifest.md) (`pairs.json`, `manifest.md`), **300 pares**, 689
fotos (675 descargadas, 14 de caché, 3 fallidas por 403), todos los pares con foto en los dos lados; excluye las 1,554
etiquetas y los pares de `b01`–`b05`. Semilla `d314`. Las rutas de las fotos son del checkout principal
(`raw_data/label_cache`).

| cola (`origin`) | pares | población en `cv2.7` | peso | banda | visual p10 / p50 / p90 | título MiniLM p50 (mín.) |
|---|---:|---:|---:|---|---|---|
| `rule:PRICE_GAP` (`rule:price_gap`), misma foto | 100 | **5,084** (ninguno etiquetado) | 50.8 | REJECT | 0.932 / 0.946 / 0.990 | 0.502 (0.065) |
| `rule:VISUAL_TITLE` (`rule:visual_title`) | 100 | 236,237 | 2,362.4 | ACCEPT | 0.800 / 0.847 / 0.933 | 0.906 (0.867) |
| `rule:LOW_SIGNAL` (`rule:low_signal`), visual ≥ 0.68 y título ≥ 0.85 | 100 | 202,048 | 2,020.2 | REJECT | 0.693 / 0.731 / 0.773 | 0.885 (0.851) |

- `PRICE_GAP` «misma foto»: 97 con visual ≥ 0.93 y 7 con pHash ≤ 2 (3 solo por el pHash); cociente de precios p50 0.188
  (0.016–0.248). Con `bands-v3` son los `PRICE_GAP` de la misma foto **sin** señal de paquete ni cociente ≈ 10 (los que la
  tenían ya son `GRAY_PACK_PRICE`, 1,172): el lote mide si esa regla sigue rechazando mismos productos (criterio de D-283:
  ≥ 30 % SAME/VARIANT). D-283 pedía visual ≥ 0.90; aquí se usó la «misma foto» de `bands-v3` (0.93 o pHash ≤ 2), como el
  encargo.
- Sin anotar (encargo). Para anotarlo: skill `mse-etiquetado` §2–§4 con el brief del anotador; al importar, `origin` queda
  `rule:<motivo>` y el informe de precisión por regla puede ponderar con la población de esta tabla.

## 6. Skills y traspaso

- `.claude/skills/mse-refresco/SKILL.md`: tabla de flags vigentes (D-188, D-189, D-360…D-362): `rv2.N` con enriquecimiento
  dentro, `ps2`, `bands-v3` con `--dry-run` y juez en vivo que se descarga al terminar (vigilante), `ranking-v2m`, `--pi`,
  `--q-logit-shift 1.73`, vectorizador con `--max-cycles 600` y `--prefer-created-before`, cola `verif` y repuntuación;
  tiempos de `cv2.7`; informes con `--ranking` y `--sample`.
- `.claude/skills/mse-etiquetado/SKILL.md`: colas `verif` y `rule:*`, `--cache-dir` del checkout principal, 1,554 etiquetas,
  informe de acuerdo con el scorer del build.
- `.claude/HANDOFF.md`: reescrito con `estado-actual.md` de las 06:45 (versión de `desarrollo@90956a7`) y los procesos vistos
  hacia las 08:00 (disco C: 9.4 GB libres).

## 7. Tests y lo que no se hizo

**Tests (08:32, por archivos, [salida](ingenieria-2/pytest-archivos.txt)): 303 passed, 0 failed** en 16 archivos:
`test_ranking_report` 3 · `test_supplier_identity_report_sample` 7 · `test_fix_image_hashes_alignment` 5 · `test_rule_queue` 3
(nuevos, 18) · `test_verif_queue` 6 · `test_claude_labels_scripts` 13 · `test_claude_labels` 15 · `test_api_v2` 65 ·
`test_winners_v2_db` 17 · `test_winners_v2_ranking` 26 · `test_winners_v2_claude_basis` 9 · `test_winners_v2_stats` 40 ·
`test_winners_v2_evidence` 38 · `test_build_scorer` 7 · `test_supplier_identity_counts` 9 · `test_placeholder_photos` 40.
La suite entera no se corrió de un golpe (RAM, encargo).

**No hecho y por qué:**

- Corregir los ≈ 8,800 hashes restantes (`--apply` sin límite): el encargo lo deja al orquestador (una prueba de 500).
- Borrar las 44,239 filas huérfanas de `product_images` y cambiar el loader: `DELETE` masivo en una tabla compartida
  (dueño) y cambio del daemon en marcha (otro agente, con test); propuesta D-350.
- Anotar `b06`: fuera del encargo.
- Exponer las colas `rule:*` en la API/UI: una pasada por todas las decisiones de la regla tarda 25–60 s; solo script.
- Fusionar `desarrollo` en la rama: denegado por el clasificador de permisos (08:00); no se reintentó.
- `--sample` por debajo de 5 min con la máquina libre: no medido; el 70 % de los 278 s es E/S de la BD con ≈ 0.5 GB de RAM
  disponible.
- La precisión de las colas `rule:*` y de `PRICE_GAP` (D-283): necesita las etiquetas de `b06`.
