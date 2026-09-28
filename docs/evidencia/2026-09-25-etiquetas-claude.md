# Evidencia · Etiquetas de Claude (fuente `CLAUDE`) — 2026-09-25

- **Rama:** `feat/claude-labels` (worktree `../mse-wt-labels`, desde `desarrollo@fc8be11`); agente-etiquetas.
- **BD:** `mse_dev` (docker `market-saturation-engine-db-1`, puerto 5434). **Solo lectura**: `pair_labels` tenía 0
  filas antes y 0 después (`SELECT count(*) FROM pair_labels`); no se escribió ni migró nada. Sin GPU; no se
  reconstruyeron pares ni clústeres.
- **Protocolo:** [etiquetas-claude.md](../etiquetas-claude.md). Decisiones D-190…D-194, hallazgos H-220 y H-221.
- Todas las cifras de este documento son salidas de los comandos citados (copiadas de la terminal).

## 1. Línea base

`py -m pytest -q` en el worktree recién creado: `827 passed, 3 warnings in 40.16s`.

## 2. Qué cambió

| Parte | Archivos | Commit |
|---|---|---|
| Rango de IDs | `docs/bitacora/README.md` | `5af4159` |
| A. Fuente `CLAUDE` y precedencia HUMAN > CLAUDE | `models/clustering_v2.py`, `services/labels_common.py` (nuevo), `clustering_v2/{data,bands,pipeline}.py`, `winners_v2/scoring.py`, `pair_scorer/labels.py`, `commands/train_pair_scorer.py` | `fc8eede` |
| A. API: `claude_label`, `queue_pairs`, conteos | `views/v2/{review,serializers,overview}.py` | `6197e51` |
| A. Tests | `tests/test_claude_labels.py` (15 tests) | `6e435a4` |
| B. Exportador de lotes | `services/claude_labels.py` (nuevo), `scripts/export_review_pairs.py` | `543f6ef` |
| C. Importador | `scripts/import_claude_labels.py` | `a44cb95` |
| D. Informe de acuerdo | `scripts/label_agreement_report.py` | `fb4feef` |
| B–D. Tests | `tests/test_claude_labels_scripts.py` (13 tests) | `43d22a2` |
| E. Documentación y bitácora | este archivo, `docs/etiquetas-claude.md`, `ui-v2.md`, `runbook-v2.md`, `cluster-v2.md`, `pair-scorer-v2.md`, `architecture-v2.md`, bitácora | ver `git log` |

Sin migración: `pair_labels.source` es un `CharField` libre y `pair_decisions.band_source` admite `CLAUDE` (16
caracteres).

## 3. Tests

```
$ py -m pytest -q
........................................................................ [  8%]
…
855 passed, 3 warnings in 42.77s
```

Las 3 advertencias son las de siempre (`RemovedInDjango60Warning` de `models/eval.py`). 855 = 827 + 28 nuevos
(`py -m pytest -q --co tests/test_claude_labels.py tests/test_claude_labels_scripts.py` → `28 tests collected`).

Qué cubren los nuevos:

- precedencia HUMAN > CLAUDE sin mirar fechas, UNSURE ignorado y sin tapar a la otra fuente, `LLM` y `pid_a = pid_b`
  fuera, lista blanca de fuentes para SQL (`labels_common`);
- clustering: `load_human_labels` / `load_trusted_labels` sobre la BD; bandas con `band_source = 'CLAUDE'`, veto y
  piso 0.95;
- ganadores: `_human_verdicts` (mayoría dentro de HUMAN, luego CLAUDE);
- scorer: una etiqueta CLAUDE decide un conflicto `pos_title` + `neg_judge`; `human_label_counts.by_source`;
- API: la cola `gray` conserva el par etiquetado por Claude con `claude_label` y lo quita tras un POST humano;
  `queue_pairs` con `label_sources` (incluida la cola `winners`); `random` repetible con `seed`; `review/stats`
  (`claude`, `by_source_detail`, `human_vs_claude`) y `overview.labels`;
- lotes: HTML y descripción ≤ 400, categorías, JPEG ≤ 512 px con transparencia, deduplicación de la galería,
  variante de URL codificada y reintentos (sesión HTTP falsa), caché por URL, registro sin juez ni `p_same`, lotes ya
  exportados;
- CSV: columnas, `pair_id` solo, discrepancias, etiquetas y confianzas inválidas, origen inválido, BOM;
- importación idempotente (creadas → sin cambios → actualizada conservando el origen), la etiqueta humana intacta;
- κ de Cohen (caso de libro: po 0.70, pe 0.50 → κ 0.40) y acuerdo binario;
- los tres scripts ejecutados en el proceso sobre datos de prueba (`export` sin red, `import` con `--dry-run` y
  `--strict`, informe con juez, scorer, decisiones —la circular apartada— y una etiqueta humana).

## 4. Prueba de humo del exportador (contra `mse_dev`)

Con la salida por defecto (`docs/evidencia/etiquetas-claude/batches/`):

```
$ py scripts/export_review_pairs.py --batch-id smoke --per-queue 3 --seed 42
[   0.0s] build cv2.3; colas ['winners', 'random', 'gray'] × 3; excluye etiquetas ['HUMAN', 'CLAUDE']; pares de otros lotes excluidos: 0
[   0.1s] cola winners: 3 pares (fuente pair_decisions)
[   0.2s] cola random: 3 pares (fuente candidate_pairs)
[   0.4s] cola gray: 3 pares (fuente candidate_pairs)
[   0.4s] fotos: 35 para 17 productos → C:\Users\guerr\Documents\mse-wt-labels\raw_data\label_cache
imagen 2126502/main no descargada (HTTP 403): https://d39ru7awumhhs2.cloudfront.net/colombia/products/2126502/1775790006825773.jpg
imagen 2126502/g1 no descargada (HTTP 403): https://d39ru7awumhhs2.cloudfront.net/colombia/products/2126502/1775790006825774.jpg
imagen 1734847/main no descargada (HTTP 403): https://d39ru7awumhhs2.cloudfront.net/colombia/products/1734847/1743111594169452062727d15ca76d9e14f2c8245d47d64a2af1-680x680.png
imagen 2126502/g2 no descargada (HTTP 403): https://d39ru7awumhhs2.cloudfront.net/colombia/products/2126502/1775790006825770.jpg
[   1.0s] imágenes 35/35
[   1.0s] lote smoke: 9 pares; fotos ok 31, fallidas 4 → C:\Users\guerr\Documents\mse-wt-labels\docs\evidencia\etiquetas-claude\batches\smoke
$ ls docs/evidencia/etiquetas-claude/batches/smoke
manifest.md
pairs.json
```

Esa carpeta se borró después para que `batches/` empiece vacía (sus 9 pares no deben saltarse en los lotes reales).
La copia que se versiona se exportó igual con `--out-dir docs/evidencia/etiquetas-claude/prueba` (misma semilla,
mismos 9 pares): [`prueba/smoke/pairs.json`](etiquetas-claude/prueba/smoke/pairs.json) y
[`prueba/smoke/manifest.md`](etiquetas-claude/prueba/smoke/manifest.md). Las rutas de `image_paths` apuntan al
worktree `mse-wt-labels`: en un lote real se exporta desde el checkout donde se va a etiquetar.

Comprobación de las fotos del lote versionado (`py -c` con Pillow sobre `pairs.json`):

```
pares 9 | rutas de fotos 32 | distintas 31 | todas JPEG <= 512 px: True
lados sin foto: 2
$ find raw_data/label_cache -name "*.jpg" | wc -l   →  31
$ du -sh raw_data/label_cache                       →  1.1M
```

- Las 4 fotos fallidas son 403 del CDN con cualquier variante de URL (`curl` las confirma; 2126502 también tiene
  `http_403` en `image_hashes`). Los pares `1880287-2126502` y `1121139-1734847` quedan con un lado sin foto: se
  etiquetan por texto o como UNSURE (el manifiesto los lista).
- Semilla: dos ejecuciones con `--seed 42` dieron los mismos 9 pares; la segunda sirvió todas las fotos desde la caché.
- En un sorteo anterior sin la variante de URL fallaron 4 de 34 fotos, 3 de ellas por la recodificación de claves
  ya codificadas (H-220); con la variante el siguiente sorteo bajó 38/38.

## 5. Importación en simulación (CSV de 2 filas)

[`prueba/smoke/labels-smoke.csv`](etiquetas-claude/prueba/smoke/labels-smoke.csv) (filas de prueba, no son
etiquetas reales):

```
$ py scripts/import_claude_labels.py docs/evidencia/etiquetas-claude/prueba/smoke/labels-smoke.csv \
      --batch-dir docs/evidencia/etiquetas-claude/prueba/smoke --dry-run
BD mse_dev · fuente CLAUDE · labeled_by=claude-fable-5.1 · SIMULACIÓN (no se escribió nada)
filas leídas 2: aceptadas 2, rechazadas 0 (formato 0, productos 0); duplicadas en el CSV 0 (gana la última)
se crearían 2 · se actualizarían 0 · sin cambios 0 · sin origen 0
por etiqueta: {'DIFFERENT': 1, 'UNSURE': 1}
por confianza: {'alta': 1, 'baja': 1}
por origen: {'pair_decisions:winner_neighbor': 2}
exit=0
```

Validación con un CSV malo (en el scratchpad, en simulación):

```
filas leídas 5: aceptadas 0, rechazadas 5 (formato 3, productos 2); duplicadas en el CSV 0 (gana la última)
  rechazada línea 2: pid_a y pid_b son el mismo producto
  rechazada línea 3: etiqueta 'MAYBE' fuera de ['SAME', 'VARIANT', 'DIFFERENT', 'UNSURE']
  rechazada línea 4: confianza 'segura' fuera de ['alta', 'media', 'baja']
  rechazada línea 5: producto(s) inexistente(s) [7, 999999999]
  rechazada línea 6: producto(s) inexistente(s) [8, 9]
exit=1
```

## 6. Informe de acuerdo con 0 etiquetas

```
$ py scripts/label_agreement_report.py --out docs/evidencia/etiquetas-claude/acuerdo-0-etiquetas.md
informe -> …\docs\evidencia\etiquetas-claude\acuerdo-0-etiquetas.md (0 etiquetas de confianza)
exit=0
```

[`acuerdo-0-etiquetas.md`](etiquetas-claude/acuerdo-0-etiquetas.md): build `cv2.3`, scorer `ps1` sobre el build de
pares `rv2.1`; las cinco secciones salen vacías y lo dicen («No hay etiquetas HUMAN ni CLAUDE en `pair_labels`: no hay
nada que medir»).

## 6b. API contra `mse_dev` (solo GET)

`DEMO_OPEN_API=1 py manage.py shell -c "…"` con `rest_framework.test.APIClient` (sin crear usuarios):

```
/api/v2/review/pairs/?strategy=winners&limit=5 200 0.20s 5 [('949629-1833324', None), ('950318-1833324', None), ('1462064-1650570', None)]
/api/v2/review/pairs/?strategy=gray&limit=5 200 0.16s 5 [('1474479-1681930', None), ('1379522-1723875', None), ('788716-1613071', None)]
/api/v2/review/stats/ 200 0.01s {'total': 0, 'human': 0, 'claude': 0, 'human_vs_claude': {'pairs_both': 0, 'decisive_both': 0, 'agree_binary': 0, 'agree_exact': 0}}
/api/v2/overview/ 200 1.52s {'total': 0, 'human': 0, 'claude': 0}
```

Cada par trae `claude_label` (`None`: aún no hay etiquetas de Claude); las colas responden en el mismo orden de
magnitud que antes del cambio (0.11–0.14 s por curl en `cv2.1`, D-150; aquí 0.16–0.20 s en proceso, sin calentar).

## 7. Lotes

El orquestador añade una fila por lote (comandos exactos en [etiquetas-claude.md §2](../etiquetas-claude.md#2-flujo)).

| Lote | Fecha | Exportación (colas × pares, build) | Fotos ok / fallidas | Importación (creadas / actualizadas / rechazadas) | Etiquetas (SAME / VARIANT / DIFFERENT / UNSURE) | Informe |
|---|---|---|---|---|---|---|

### Lote `b06` (colas `rule:PRICE_GAP` misma foto, `rule:VISUAL_TITLE`, `rule:LOW_SIGNAL`; 2026-09-26 08:30 → 09:02)

- Exportación por el agente-ingenieria-2 (D-353): `export_review_pairs.py --batch-id b06 --build cv2.7 --per-queue 100 --queues rule:PRICE_GAP,rule:VISUAL_TITLE,rule:LOW_SIGNAL --rule-visual-min 0.68 --rule-title-min 0.85` (muestra aleatoria con semilla por estrato; poblaciones 5,084 / 236,237 / 202,048). Anotación: 5 anotadores Opus (60 pares cada uno) con el brief `brief-anotador-b06.md` (nota sobre «misma foto, distinto precio»). Importadas 300 (0 rechazadas) tras aplicar D-370 a 3 pares.
- Resultado: **203 DIFFERENT, 59 SAME, 18 VARIANT, 20 UNSURE** (194 alta, 95 media, 11 baja). Acumulado b01…b06 = **1,854 etiquetas CLAUDE**.
- Por regla: `LOW_SIGNAL` (REJECT) 4 SAME / 94 DIFFERENT / 2 UNSURE → 96 % de precisión; `VISUAL_TITLE` (ACCEPT) 31 SAME / 12 VARIANT / 56 DIFFERENT / 1 UNSURE → **43 %** (H-390); `PRICE_GAP` misma foto (REJECT) 24 SAME / 6 VARIANT / 53 DIFFERENT / 17 UNSURE → 64 % (H-391).
- Lo que dicen los anotadores: los DIFFERENT de `VISUAL_TITLE` son casi siempre «misma familia, otro modelo» (lámparas solares, intercomunicadores, cámaras, reflector 500 W frente a 200 W, combo frente a componente); los SAME de `PRICE_GAP` son el mismo artículo con un precio absurdo en un lado (bolso antirrobo a 569k frente a 32k–40k; zapatero a 208k); 15 UNSURE son marcadores «PRODUCTO PRIVADO» en las dos fotos (H-392). Datos de contacto de negocio (WhatsApp) en varias descripciones; ningún par con el mismo `supplier_id` en los dos lados; cinco nombres comerciales con dos `supplier_id`.
- Informe completo: [precision-reglas-cv2.7-b06.md](etiquetas-claude/precision-reglas-cv2.7-b06.md).

### Lote `b07` (cola `rule:VISUAL_HIGH`; 2026-09-26 09:00 → 09:11)

- Exportación: `export_review_pairs.py --batch-id b07 --build cv2.7 --per-queue 100 --queues rule:VISUAL_HIGH` (población 83,952 pares; 233 fotos, 0 fallidas). Anotación: 2 anotadores Opus (50 pares cada uno) con el brief de `b06` adaptado. Importadas 100 (0 rechazadas).
- Resultado: **74 SAME, 13 VARIANT, 10 DIFFERENT, 3 UNSURE** (70 alta, 27 media, 3 baja). Acumulado b01…b07 = **1,954 etiquetas CLAUDE**. Precisión del ACCEPT `VISUAL_HIGH`: 87/97 = 90 % (H-393).
- Anotadores: los fallos son «mismo diseño, otro tamaño o generación» y combo frente a componente; títulos engañosos frecuentes («Boss Orange» con foto de Boss In Motion, «Airpods segunda generación» con foto de Pro 2); mismo nombre comercial con dos `supplier_id` (Bogoclock/BOGOCLOCK, Perfumeria Mayorista); un proveedor marca 27 categorías en un producto; WhatsApp de bodega en una descripción.
- Informe completo: [precision-reglas-cv2.7-b07.md](etiquetas-claude/precision-reglas-cv2.7-b07.md).

## 8. Pendiente

- La UI no muestra todavía `claude_label` ni los conteos de Claude (no se tocó `frontend/`); la API ya los entrega.
- Reentrenar `ps2` y reconstruir con las etiquetas: después de importar lotes y medir el acuerdo (D-194).
- El umbral de D-194 para retirar la fuente CLAUDE es una propuesta, no una medición.

### Lote `b01` (2026-09-25 08:13 → 08:25)

- Exportación: `py scripts/export_review_pairs.py --batch-id b01 --queues winners,random,gray --per-queue 100 --seed 1` (build `cv2.3`; 300 pares; 1,215 fotos, 29 fallidas por 403 del CDN).
- Anotación: 4 anotadores en paralelo (subagentes Claude Opus 5.5 bajo el protocolo del orquestador Fable 5.1, `protocolo-anotador.md`), 75 pares cada uno, mirando todas las fotos y sin ver `signals` ni `context`. Archivos `labels-part1..4.csv` → `labels.csv`.
- Importación: 300 creadas, 0 rechazadas (`import_claude_labels.py`, fuente CLAUDE, `labeled_by = claude-fable-5.1`).
- Resultado ([acuerdo-b01.md](etiquetas-claude/acuerdo-b01.md)): 257 DIFFERENT, 24 SAME, 12 VARIANT, 7 UNSURE; confianza alta 248. Por cola: `random` 3 positivos/100; `gray` 8/100; `winner_neighbor` 8/75; `intra` (pares dentro de candidatos de 2 proveedores) 17 positivos y **7 DIFFERENT de 25** (fusiones dudosas dentro de candidatos a ganador).
- Contra el scorer `ps1`: 100 % de acuerdo en las 123 bandas decididas, pero 175/300 quedan GRAY y el `p_same` medio de los SAME es 0.238 (el scorer subestima los positivos verdaderos).
- Contra `cv2.3`: 94.1 % en las 153 bandas decididas; **9 pares DIFFERENT aceptados por reglas** (4 `TITLE_EXACT` con títulos genéricos de cajas de reloj y bolsas de polvo, 2 `TEXT_ONLY` ≥ 0.96 sin imagen, 1 `PHASH` de plantilla de marca, 2 `VISUAL_TITLE` de modelos/generaciones distintas) y 15 SAME + 3 VARIANT sin fusionar (GRAY).
- Hallazgos de los anotadores: H-212 (cuentas duplicadas de proveedor), H-213 (ruido de datos).
- **Control de calidad del orquestador (D-182 (4))**: 20 pares de las colas `winner_neighbor` e `intra` (10 con etiqueta positiva, 10 negativas, 8 de ellas con confianza media/baja) revisados por el orquestador (Fable 5.1) con hojas de contacto de todas las fotos (`raw_data/spotcheck-b01/`, script `spotcheck_sheets.py`, semilla 7). Acuerdo exacto 20/20 (SAME/VARIANT/DIFFERENT), incluido el par dudoso 1363131-1908915 (gorro «+ rodillera» frente a gorro solo: DIFFERENT con confianza baja por la regla combo ≠ componente). Sin re-anotación.

### Lote `b02` (2026-09-25 08:31 → 08:50)

- Exportación: `py scripts/export_review_pairs.py --batch-id b02 --queues winners,gray --per-queue 150 --seed 2` (300 pares: 113 `winner_neighbor`, 37 `intra`, 150 `gray`).
- Anotación: 6 anotadores Opus en paralelo, 50 pares cada uno, con hojas de contacto de todas las fotos (`labels-part1..6.csv` → `labels.csv`). Importadas 300 (0 rechazadas).
- Resultado: 229 DIFFERENT, 31 SAME, 28 VARIANT, 12 UNSURE; 236 con confianza alta, 0 baja.
- Acumulado b01+b02 ([acuerdo-b01-b02.md](etiquetas-claude/acuerdo-b01-b02.md), 600 etiquetas): scorer `ps1` 99.5 % en 189 bandas decididas pero 408 GRAY; `cv2.3` 91.5 % en 247 bandas decididas, con **20 DIFFERENT aceptados por reglas de 63 ACCEPT** y 54 SAME/VARIANT en GRAY. Encargada la calibración (`ps2`, `bands-v2`, cuentas duplicadas) al agente-calibracion.
- Anomalías nuevas de los anotadores: más cuentas duplicadas de proveedor (Natural Health SAS 302619/348116, DTS Importadores 35040/298547, Stockeado Andrey Business 54262/64834, GAMUSHOP 44131 y Alanashop 12108 con títulos, precios y fotos idénticos, MAYRO´S 13296 y Confecciones Elite 637940); descripciones con JSON de editor enriquecido en crudo; teléfonos comerciales en descripciones; fotos negras en galerías; regla de capacidad de consumibles ambigua entre los dos documentos del protocolo (se alinea en la calibración).

### Lote `b03` (2026-09-25 22:00 → 22:35, sobre `cv2.5`)

- Exportación: `py scripts/export_review_pairs.py --batch-id b03 --queues winners,gray --per-queue 150 --seed 3 --build cv2.5` (300 pares: 113 `winner_neighbor`, 37 `intra`, 150 `gray`). Anotación: 6 anotadores Opus (50 pares cada uno). Importadas 300 (0 rechazadas).
- Resultado: **87 SAME, 17 VARIANT, 190 DIFFERENT, 6 UNSURE** (219 alta, 76 media, 5 baja): la cola `winners` de `cv2.5` es mucho más rica en positivos que la de `cv2.3` (29 % frente a 12 %), porque el catálogo ampliado trae los duplicados reales de los candidatos.
- Acumulado b01+b02+b03 = **900 etiquetas** ([acuerdo-cv2.5-b01-b03.md](etiquetas-claude/acuerdo-cv2.5-b01-b03.md)). Sobre los pares de b03 en `cv2.5`: scorer `ps2` 97.2 % en 144 bandas decididas (42 positivos aceptados: `psb-v2` ya decide positivos, frente a 10 con `ps1`); banda final del build 92.2 % en 64 decididas, pero **30 SAME + 11 VARIANT siguen en GRAY** (duplicados de candidatos sin fusionar = falsos ganadores potenciales) y 68 pares no tienen decisión en el build (productos posteriores al corte o fuera de los pares).
- Anomalías nuevas: **catálogos espejo** (MejorOnline/Luis, IMPERIO7/CONTAINER IMPORTACIONES: fotos, precios y pids consecutivos idénticos), GRAVIFLY con tres cuentas, Resiland, SEENCOM FITOVIT, ALUCASA, TecnoGar, Perfumería Mayorista, Importadora de Belleza con dos ids; réplicas de marca explícitas («REPLICA AAA»); ≈ 25 combos de suplementos que solo cambian el añadido.

### Lote `b04` (cola `verif` del top-100 de `cv2.5`; 2026-09-25 23:39 → 23:58)

- Exportación: `py scripts/export_review_pairs.py --batch-id b04 --queues verif --build cv2.5 --top 100` (362 pares: 325 `verif:top`, 37 `verif:text`; 56 de los 100 candidatos tenían algo que revisar). Anotación: 6 anotadores Opus (≈ 60 pares cada uno). Importadas 362 (0 rechazadas).
- Resultado: **334 DIFFERENT, 4 SAME, 9 VARIANT, 15 UNSURE** (319 alta, 41 media, 2 baja). Acumulado b01…b04 = **1,262 etiquetas CLAUDE**.
- Candidatos del top-100 que pierden la unicidad: LipoBlue Boost (#1; B2LAB frente a ULTRAPHARMA, otra edición del mismo suplemento), peluche gato Lucifer (≥ 3 proveedores), cama dona antiestrés (variantes de talla en otros 2 proveedores), Puma Palermo negro (2 proveedores más), kit KR-718 reloj + audífonos (3 proveedores más con otros personajes). Candidato 594600 «TENIS PUMA»: su única foto es una captura de un panel de analítica (12 UNSURE) → foto marcador, no debe salir como verificado (`bands-v3`, compuerta `sin_foto`).
- La mayoría de los pares `verif:top` son «mismo título, otra foto» por palabras genéricas («combo», «reloj», «memoria», «dama»): DIFFERENT en alta; confirma H-350.

### Lote `b05` (cola `verif` del top-100 de `cv2.7`; 2026-09-26 05:54 → 06:04)

- Exportación por el agente-refresco-manana: 292 pares (259 `verif:top`, 33 `verif:text`; 52 de los 100 candidatos con algo que revisar). Anotación: 5 anotadores Opus (≈ 59 pares cada uno). Importadas 292 (0 rechazadas).
- Resultado: **275 DIFFERENT, 1 SAME, 16 UNSURE** (242 alta, 45 media, 5 baja). Acumulado b01…b05 = **1,554 etiquetas CLAUDE**.
- Solo un candidato del top-100 de `cv2.7` pierde la unicidad (colchoneta ortopédica para mascotas 1091733: otro proveedor con la misma sesión de fotos). Los UNSURE se concentran en candidatos con foto de demostración genérica (cortina blackout 1052717: 10 pares; pistola de impacto 1912039: solo el estuche cerrado): casos para ampliar la detección de fotos marcador (`bands-v3`) o pedir foto real.
- Ruido de la cola `verif:top`: muchos vecinos solo comparten una palabra del título («giratorio 360», «combo», «carro»); el marco promocional «Dropi Cup» engaña a la similitud visual (varios pares). Propuesta: excluir del texto los términos de campaña y bajar el peso de vecinos de título sin ninguna señal visual.
