# Evidencia · Calibración con las 600 etiquetas CLAUDE — 2026-09-25

- **Rama:** `feat/calibracion-etiquetas` (worktree `../mse-wt-calib`, desde `desarrollo@ba0484e`); agente-calibracion.
  IDs: H-240…H-249, D-210…D-216.
- **BD:** `mse_dev` (docker `market-saturation-engine-db-1`, puerto 5434), compartida con el loader (el catálogo pasó de
  ~29,000 a ~39,000 listados activos durante la sesión) y con la extracción de conceptos en la GPU.
- **Qué se escribió en la BD** (nada se borró; `cv2.3` y `candidate_pairs` no se tocaron; sin GPU):
  - `pair_scores` con `model_version = 'ps2'`: 701,545 filas (`score_candidate_pairs --version ps2`; `ps1` intacto);
  - builds `cv2.4-lab-v1` y `cv2.4-lab` (clústeres, membresías, `pair_decisions`, `winners_v2`, `build_registry` en
    `ready`), **no publicados**.
- **Fuera de git:** `models/pair_scorer/ps2/` (modelo `ps2`, en el worktree) y `raw_data/calib_cv/` (modelos de los folds).
- Todas las tablas salen de los scripts citados; las cifras de este documento se copian de sus salidas.

## 0. Comandos (en este orden)

```bash
py scripts/label_rule_precision_report.py --build cv2.3 --out docs/evidencia/calibracion/precision-reglas-cv2.3.md
py scripts/calib_scorer_cv.py --weights 1,5,20 --out docs/evidencia/calibracion/scorer-cv.md \
    --oof-csv docs/evidencia/calibracion/scorer-cv-oof.csv                       # ~2 min, CPU
py manage.py train_pair_scorer --version ps2 --human-weight 1                     # -> docs/evidencia/pair-scorer/manifest-ps2.json
py manage.py score_candidate_pairs --version ps2 --summary-json docs/evidencia/calibracion/score-ps2-summary.json
py scripts/bands_v2_eval_report.py --build cv2.3 --out docs/evidencia/calibracion/bands-v2-etiquetas.md
bash scripts/calib_lab_builds.sh                                                  # cv2.4-lab-v1 y cv2.4-lab + ganadores
py scripts/calib_build_compare.py --reference cv2.3 --lab cv2.4-lab-v1,cv2.4-lab --out docs/evidencia/calibracion/builds-lab.md
py scripts/supplier_duplicates_report.py --build cv2.3 --out docs/evidencia/calibracion/proveedores-duplicados.md \
    --groups-csv docs/evidencia/calibracion/proveedores-grupos.csv
py -m pytest -q
```

Salidas: [`calibracion/`](calibracion/) (informes `.md`, `scorer-cv-oof.csv`, `summary-*.json`, `winners-*.json`, logs
`run-*.txt`). `cv2.4-lab` se reconstruyó una vez tras añadir la guarda de variantes (H-245); su log y su resumen son los
de la segunda corrida.

## 1. Precisión por regla de `cv2.3` ([precision-reglas-cv2.3.md](calibracion/precision-reglas-cv2.3.md))

La regla de cada par se recalcula con `BANDS_V1` sobre `candidate_pairs`: 0 diferencias con `band_initial` guardado.
Precisión de ACCEPT = (SAME + VARIANT) / (SAME + VARIANT + DIFFERENT); UNSURE aparte; Wilson 95 % entre corchetes.

| regla (señales) | pares | SAME / VARIANT / DIFFERENT / UNSURE | precisión | pares en `cv2.3` |
|---|---:|---:|---:|---:|
| `TITLE_EXACT` | 36 | 10 / 13 / 12 / 1 | 23/35 = 65.7 % [49–79] | 1,855 |
| `PHASH` | 7 | 4 / 1 / 1 / 1 | 5/6 = 83.3 % [44–97] | 855 |
| `VISUAL_TITLE` | 15 | 7 / 3 / 5 / 0 | 10/15 = 66.7 % [42–85] | 4,585 |
| `TEXT_ONLY` | 4 | 0 / 1 / 2 / 1 | 1/3 = 33.3 % [6–79] | 1,246 |
| `VISUAL_HIGH`, `VISUAL_JACCARD` | 0 | — | sin medir | 2,791 / 28 |
| `PRICE_GAP` (REJECT) | 33 | 0 / 0 / 32 / 1 | 32/32 = 100 % [89–100] | 111,380 |
| `LOW_SIGNAL` (REJECT) | 24 | 0 / 0 / 23 / 1 | 23/23 = 100 % [86–100] | 228,485 |
| `NO_VISUAL_LOW_TITLE` (REJECT) | 30 | 0 / 0 / 30 / 0 | 30/30 = 100 % [89–100] | 190,609 |
| `SCORER_ACCEPT` (`ps1`) | 1 | 1 / 0 / 0 / 0 | 1/1 | 133 |
| `SCORER_REJECT` (`ps1`) | 103 | 0 / 1 / 101 / 1 | 101/102 = 99.0 % [95–100] | 84,882 |

- Todas las reglas de ACCEPT: 39/59 = 66.1 % [53–77]; **20 falsos ACCEPT**. Las reglas de REJECT no rechazan ningún
  positivo; el scorer rechaza uno (VARIANT).
- Por cola (§2 del informe): los 12 `TITLE_EXACT` falsos y los 2 `TEXT_ONLY` falsos son de la cola `intra` (pares dentro
  de candidatos de 2 proveedores); los 5 `VISUAL_TITLE` falsos, de la cola `gray` (5/10 correctos allí).
- **Estimación poblacional** (§5, colas `gray` + `random` como muestras de probabilidad): en el estrato visual [0.80,
  0.95) (111,761 pares) hay 11.2 % [8–16] de positivos, ~12,500 [8,900–17,400] pares del mismo producto, y `cv2.3` acepta
  8 de los 30 muestreados; `VISUAL_TITLE` acepta 4,002 pares de ese estrato con precisión 5/10 → **~2,001 falsos ACCEPT
  [947–3,055]** (H-242, H-247). Fuera del estrato la muestra `random` tiene 1 positivo de 74: no se estima nada útil.
- `PHASH` (§7): ningún par etiquetado comparte su foto con otro producto de su propio proveedor (el falso, Oxylaky, la
  comparte con 2 productos de otros): la guarda de «foto plantilla por proveedor» no habría actuado (H-249). No se
  implementó.
- Cobertura del visual (§8): de 39,222 listados activos, 19,374 tienen foto y no tienen embedding (6,231 anteriores a
  hoy; 5,858 sin filas en `product_images`). Los 1,246 `TEXT_ONLY` y 1,013 de los 1,855 `TITLE_EXACT` de `cv2.3` no
  tienen visual (H-241).

Los 20 falsos ACCEPT, con títulos y señales, están en §6.1 del informe; los 54 positivos GRAY, en §6.3.

## 2. Scorer `ps2` ([scorer-cv.md](calibracion/scorer-cv.md), [manifest-ps2.json](pair-scorer/manifest-ps2.json))

`train_pair_scorer --version ps2 --human-weight 1`: 5,549 etiquetas (1,573 positivas, 3,976 negativas), de ellas
`pos_human` 95 y `neg_human` 486 de CLAUDE (`human_label_counts.by_source`); 2 conflictos descartados. `pair_scores`:
701,545 filas, `model_sha1 = fccb9d05…`, `pairs_build_version = rv2.1`, mediana de p 0.00096.

Validación cruzada **sobre las etiquetas CLAUDE** (5 folds agrupados por componentes conexas; en cada fold el scorer
completo se entrena sin ninguna fila de los pares de prueba):

| modelo | AUC | ACCEPT p ≥ 0.90 | REJECT p < 0.00378 · FNR | GRAY | p medio SAME/VARIANT | p medio DIFFERENT |
|---|---:|---:|---:|---:|---:|---:|
| `ps1` (guardado) | 0.875 | 10 · 10/10 | 182 · 1/95 | 68.0 % | 0.194 | 0.017 |
| libre (CV, sin CLAUDE) | 0.870 | 4 · 4/4 | 177 · 3/95 | 69.8 % | 0.183 | 0.017 |
| **`ps2` (peso 1)** | **0.877** | 0 | 142 · 1/95 | 76.3 % | 0.219 | 0.024 |
| peso 5 | 0.860 | 0 | 102 · 1/95 | 83.0 % | 0.284 | 0.043 |
| peso 20 | 0.848 | 0 | 88 · 1/95 | 85.3 % | 0.293 | 0.054 |

- **Casi no mejora la discriminación** (H-244). Por cola (§1.1): `gray` 0.906 → 0.914; `winner_neighbor` 0.736 → 0.763;
  `intra` 0.770 → 0.670. Frente al juez pj-v2 (280 pares), el modelo sin etiquetas del juez baja de 0.865 (`ps1`) a 0.838.
- **Importancia (ganancia, modelo final):** `ps2` visual_cos 0.522, visual_max_img 0.181, title_cos_bge 0.085, n_lanes
  0.047, price_ratio 0.029, rank_title 0.026, token_jaccard 0.022, rank_visual 0.022; `ps1` visual_cos 0.526,
  visual_max_img 0.185, title_cos_bge 0.075, n_lanes 0.051, price_ratio 0.043. Las mismas features mandan.
- **Calibración (H-243):** en la muestra probabilística (§2.1), `ps1` en [0.00378, 0.05) → 10/121 positivos (8 %), en
  [0.05, 0.2) → 9/29 (31 %), en [0.2, 0.5) → 8/10 (80 %). `p_same` es subconfiado donde importa.
- **`psb-v2`** (§3 del informe y `oof.csv` del modelo final): para `ps2`, ACCEPT `p ≥ 0.50` (17/17 correctos fuera de
  fold; FPR 0.17 % en los negativos duros de todas las etiquetas, 4 de 2,403) y REJECT `p < 0.005` (FNR 1/95 CLAUDE; 1.78 %
  de todas las positivas fuera de fold; el manifiesto da `reject_below_fnr` 0.00548). Con `ps1` esos umbrales rechazan 7/95
  positivos: son de la escala de `ps2`. El `scoring.json` de `ps2` sigue diciendo `psb-v1` (lo escribe `train_pair_scorer`);
  los umbrales `psb-v2` viven en `SCORER_V2` del clusterizador.

## 3. `bands-v2` sobre las 600 etiquetas ([bands-v2-etiquetas.md](calibracion/bands-v2-etiquetas.md))

Guardas (D-210): `TITLE_EXACT` visual ≥ 0.80 y sin re-aceptación por `VISUAL_JACCARD`; `title_core` compartido por > 4
listados → `TITLE_EXACT` solo con visual ≥ 0.90; códigos de modelo distintos → ninguna regla de texto (y, dentro de un
proveedor, ni arista ni variante); `TEXT_ONLY` solo si un lado no tiene foto; `VISUAL_TITLE` apagada. Lo detenido queda
GRAY. Sin etiquetas ni juez; `ps2` fuera de fold para los pares etiquetados.

| combinación | ACCEPT correctos / falsos | precisión ACCEPT | recobrado | positivos en REJECT | GRAY | falsos ACCEPT de `cv2.3` corregidos | positivos GRAY de `cv2.3` aceptados |
|---|---:|---:|---:|---:|---:|---:|---:|
| `bands-v1` + `ps1 · psb-v1` (= `cv2.3`) | 40 / 20 | 66.7 % [54–77] | 42.1 % | 1 | 347 | 0/20 | 0/54 |
| `bands-v2` solo reglas | 22 / 1 | 95.7 % [79–99] | 23.2 % | 0 | 488 | 19/20 | 0/54 |
| `bands-v2` + `ps1 · psb-v1` | 23 / 1 | 95.8 % [80–99] | 24.2 % | 1 | 383 | 19/20 | 0/54 |
| **`bands-v2` + `ps2 · psb-v2`** | **27 / 1** | **96.4 % [82–99]** | **28.4 %** | **1** | **402** | **19/20** | **3/54** |
| `bands-v2` con `VISUAL_TITLE` + `ps2 · psb-v2` | 36 / 7 | 83.7 % [70–92] | 37.9 % | 1 | 388 | 13/20 | 3/54 |

- Por guarda (§3): `GRAY_MODEL_CODE` 8 pares (8 DIFFERENT); `GRAY_GENERIC_TITLE` 10 (3 DIFFERENT, 7 VARIANT: relojes con
  título plantilla entre 12108 y 44131); `GRAY_TEXT_IMAGE_PENDING` 3 (2 DIFFERENT, 1 UNSURE); `GRAY_TITLE_LOW_VISUAL` 1
  (DIFFERENT); `GRAY_VISUAL_TITLE` 15 (5 DIFFERENT, 10 positivos). El falso que queda es el `PHASH` de Oxylaky (H-249).
- Ablación (§1): sin la guarda de título genérico, 29/33 = 87.9 %; sin la de foto pendiente, 22/25 = 88.0 %; con
  `TITLE_EXACT` a 0.70, 22/24; la guarda de códigos no cambia el total de pares aceptados porque los 8 Naviforce también
  son título genérico (sí cambia su motivo y protege los pares con visual).
- Por lote (§2.2; las guardas se diseñaron sobre todo con los errores de b01): b01 16/17 correctos, b02 11/11.
- En la población (§5): ACCEPT de las reglas 11,360 → 4,923 (`VISUAL_TITLE` → GRAY 4,323; `TEXT_ONLY` → foto pendiente
  1,145; `TITLE_EXACT` → genérico 332, códigos 285, visual < 0.80 150); con `ps2 · psb-v2`, 931 `SCORER_ACCEPT` y 64,826
  `SCORER_REJECT` (con `ps1 · psb-v1`: 133 y 84,899); GRAY final 74,679 → 100,391.

## 4. Builds de laboratorio frente a `cv2.3` ([builds-lab.md](calibracion/builds-lab.md))

Universo común = los 25,904 productos de `cv2.3` (los ~13,000 cargados después no tienen pares en `rv2.1`). La réplica en
memoria de `bands-v1` + `ps1` reproduce `cv2.3` exactamente (3,143/3,143 clústeres multi idénticos): el método es válido y
la carga nueva no toca ese universo.

**Sin etiquetas** (medida no circular; `ps2` fuera de fold para los pares etiquetados):

| corrida | clústeres (≥ 2 listados) | pares co-agrupados | precisión de la co-agrupación (etiquetas) | recobrado | falsos ACCEPT de `cv2.3` aún juntos | positivos GRAY de `cv2.3` ya juntos |
|---|---:|---:|---:|---:|---:|---:|
| `cv2.3` / réplica | 21,436 (3,143) | 6,666 | 40/65 = 61.5 % [49–72] | 42.1 % | 16/20 | 3/54 |
| `bands-v2` sin guarda de variantes | 22,654 (2,399) | 4,637 | 22/27 = 81.5 % [63–92] | 23.2 % | 5/20 | 1/54 |
| `bands-v2` con `VISUAL_TITLE` | 21,935 (2,817) | 5,819 | 31/35 = 88.6 % [74–95] | 32.6 % | 4/20 | 1/54 |
| **`bands-v2` + `ps2 · psb-v2`** | **22,765 (2,335)** | **4,416** | **22/23 = 95.7 % [79–99]** | **23.2 %** | **1/20** | **1/54** |

- **H-245:** sin la guarda de variantes, 4 de los 5 falsos que seguían juntos eran relojes Naviforce: un clúster de 10
  listados (8 modelos) formado por un `JUDGE_SAME` correcto NF6103–NF6103 más aristas `SAME_SUPPLIER` de `fused` 1.0 (títulos
  idénticos sin visual) y el adjunto de variantes (D-063). Con `SAME_SUPPLIER_MODEL_CODE` queda 1/20 (Oxylaky).
- Pares co-agrupados de `cv2.3` que se conservan: 3,391 de 6,666; clústeres multi idénticos 1,478 de 3,143.

**Con etiquetas** (persistidos; las etiquetas deciden sus propios pares, **circular** en ellos, H-221):

| build | reglas + scorer | clústeres (universo común) | co-agrupación de las etiquetas | candidatos (todos) | candidatos con 2 proveedores | productos del universo común en candidatos |
|---|---|---:|---:|---:|---:|---:|
| `cv2.3` | v1 + `ps1` | 21,436 | 40 correctos / 25 falsos | 16,961 | 437 | 18,132 |
| `cv2.4-lab-v1` | v1 + `ps1` + etiquetas | 21,417 | 83 / 0 | 27,479 | 453 | 18,116 |
| `cv2.4-lab` | v2 + `ps2 · psb-v2` + etiquetas | 22,726 | 82 / 0 | 30,454 | 250 | 18,998 |

- Los candidatos «todos» de los builds nuevos incluyen los ~10,000–13,000 listados cargados hoy, casi todos singletons: no
  se comparan con `cv2.3`; se compara la columna del universo común.
- `cv2.4-lab` frente a `cv2.3` (universo común): 17,606 productos en candidatos en los dos, 526 solo en `cv2.3`, 1,392 solo
  en `cv2.4-lab`. Top 100 por rank: 100 de sus 112 productos también están en el top 100 de `cv2.3` (114).
- `cv2.4-lab`: VERIFIED 5,040, PENDING 10,185 (frente a 5,777 y 8,483 en `cv2.3`): menos fusiones automáticas → más pares
  GRAY pendientes → más candidatos sin verificar. Con la `q = p_same` subconfiada (H-243), esos pendientes cuentan poco en
  P(S ≤ 2): el aumento de candidatos es en parte un efecto de la calibración (D-216).
- Las etiquetas solas (`cv2.4-lab-v1`) cambian poco la partición (3,114/3,143 clústeres idénticos) pero juntan 45 de los 54
  positivos GRAY y separan los 20 falsos ACCEPT.

## 5. Cuentas duplicadas de proveedor ([proveedores-duplicados.md](calibracion/proveedores-duplicados.md))

- Cobertura de `suppliers` (4,515 cuentas en la corrida final; el loader sigue añadiendo cuentas sin enriquecer): teléfono
  válido 60.1 %, nombre de tienda útil 69.6 %, ciudad 66.9 %, URL útil 7.0 % (`app.dropi.co` la comparten 66 cuentas: hub, no identidad). `raw_data->'user'` no añade nombres: de las 1,109
  cuentas sin `store_name` (consulta de las 08:55), ninguna lo tiene en el `raw_data` de su último producto (consulta a mano:
  `SELECT count(*) FILTER (WHERE COALESCE(s.store_name,'') = '' AND COALESCE(u.rsn,'') <> '') FROM suppliers s LEFT JOIN
  (SELECT DISTINCT ON (supplier_id) supplier_id, raw_data->'user'->>'store_name' rsn FROM products ORDER BY supplier_id,
  updated_at DESC) u USING (supplier_id)` → 0).
- Grupos: solo teléfono/URL 90 (192 cuentas); **`sg-v1` (teléfono, URL, o nombre + ciudad/persona) 113 grupos, 245
  cuentas, 132 sobrantes (2.9 %)**; amplio (nombre solo) 153 grupos. Los teléfonos del informe van enmascarados (4 últimos
  dígitos). Mayores: LIFE & NATURA / Nutravida / Explora tu vida
  (5 cuentas), Sex Love Potion / Natural One World / Rossy cosmetics / Andreina Briceño (4), Importadora de Belleza (4),
  GRAVIFLY (3), Perfumería Mayorista (3). Los 5 casos de H-212 quedan agrupados.
- En `cv2.3`: de los 1,954 clústeres con 2 proveedores, 74 son una sola identidad (60 solo por teléfono/URL); **de los 437
  candidatos con 2 proveedores, 40 son un solo proveedor** (31 por teléfono/URL; 41 con el criterio amplio). 22 clústeres
  de 3 proveedores bajan a ≤ 2 identidades (no son candidatos hoy).
- En las etiquetas: 16 pares entre cuentas de la misma identidad, 12 de ellos en la cola `intra` (10 positivos de los 35 de
  esa cola).
- Propuesta `supplier_group_id` (D-214, sin implementar): componente conexa con enlaces por teléfono, URL o nombre +
  ciudad/persona; hubs (> 4 cuentas por clave) fuera; `n_suppliers` y ganadores contarían grupos. Las bodegas no sirven: la
  7582 la usan 20 cuentas (entre ellas 12108 y 44131, que por eso publican los mismos relojes con el mismo título).
- Lista completa de cuentas agrupadas: [`proveedores-grupos.csv`](calibracion/proveedores-grupos.csv).

## 6. Documentación, bitácora y tests

- `docs/cluster-v2.md` §10 (`bands-v2`, `--bands`, `--no-labels`, builds de laboratorio) y `docs/pair-scorer-v2.md`
  (`ps2`, `psb-v2`), ambos como **propuestas**. `docs/etiquetas-claude.md` y `protocolo-anotador.md`: criterio de capacidad
  alineado (D-215).
- Bitácora: rango en el README; D-210…D-216 en `decisiones.md`; H-240…H-249 en `hallazgos.md`; filas en `cronologia.md`.
- Tests nuevos: `tests/test_bands_v2.py` (17: los falsos ACCEPT reales, `bands-v1` sin cambios con y sin contexto, guardas
  nunca REJECT, contexto obligatorio, códigos de modelo, contexto de catálogo, variantes del mismo proveedor),
  `tests/test_label_calibration.py` (8), `tests/test_pair_scorer_claude_labels.py` (3: CLAUDE como `pos_human`/`neg_human`,
  `drop_pairs`, `human_weight`), `tests/test_supplier_identity.py` (27). Resultado de `py -m pytest -q`: ver §9.

## 7. Recomendación

1. **Adoptar las guardas de alta precisión de `bands-v2`** (códigos de modelo, también entre variantes del mismo
   proveedor; título genérico; foto pendiente; `TITLE_EXACT` ≥ 0.80): en las etiquetas quitan 14 de los 20 falsos ACCEPT
   (12 `TITLE_EXACT` + 2 `TEXT_ONLY`) perdiendo 7 VARIANT de títulos plantilla que no se pueden distinguir sin foto.
2. **Apagar `VISUAL_TITLE`** (acierta 5/10 en la muestra; ~2,000 falsos en la población) **solo junto con** una `q`
   recalibrada para ganadores (D-216 (1)): sin ella, sus ~2,000 aciertos pasan a GRAY y los candidatos pendientes crecen
   (+1,392 productos en candidatos en `cv2.4-lab`). Si no se recalibra `q`, la opción intermedia es `bands-v2` con
   `VISUAL_TITLE` (88.6 % de precisión de co-agrupación, 32.6 % de recobrado).
3. **`ps2` + `psb-v2`: adoptar los umbrales, no esperar mejora del modelo.** `ps2` iguala a `ps1` en AUC; su valor es
   ACCEPT a 0.50 (5 aciertos más, ninguno falso en las etiquetas) y REJECT a 0.005. Mantener `ps1` para auditar.
4. **No adoptar todavía `supplier_group_id`** sin revisar a mano los 113 grupos (sobre todo los enlazados solo por nombre
   + ciudad); sí medirlo en cada build (40 de 437 candidatos de 2 proveedores son uno).
5. Siguiente trabajo con más retorno: vectorizar las 6,231+ fotos sin embedding (GPU), features `psf-v2` (códigos de
   modelo, frecuencia de título) y ≥ 200 pares `random` etiquetados para π_T.

## 8. Qué no se hizo y por qué

- **Juez en vivo y visión:** prohibido hoy (GPU ocupada con conceptos); los builds usan solo la caché (52 veredictos
  obsoletos por listados cambiados no se aplican).
- **`candidate_pairs` no se reconstruyó** (prohibido): los ~13,000 listados cargados hoy no tienen pares; los builds de
  laboratorio los tratan como singletons y la comparación se restringe al universo de `cv2.3`.
- **Precisión de `VISUAL_HIGH` y `VISUAL_JACCARD`:** sin pares etiquetados (la cola `gray` corta en 0.95; `random` no cayó en
  ellas). Queda sin medir.
- **Guarda de «foto plantilla» de `PHASH`:** no se implementó; los datos no la apoyan (H-249).
- **`supplier_group_id`:** solo medido y propuesto (toca migración, `saturation_metrics` y ganadores).
- **Acuerdo HUMAN–CLAUDE:** 0 etiquetas humanas; todo lo medido aquí supone que Claude acierta (D-194 sigue pendiente).
- `ps2` guarda sus artefactos en el worktree (`models/` no se versiona): copiarlos al checkout principal antes de borrar el
  worktree, o reentrenar con el mismo comando (la CV dio OOF idénticos en dos corridas).

## 9. Tests

```
$ py -m pytest -q
910 passed, 3 warnings in 43.00s
```

910 = 855 de la línea base (mismo comando en el worktree recién creado: `855 passed, 3 warnings in 47.10s`) + 55 nuevos
(17 + 8 + 3 + 27). Las 3 advertencias son las de siempre (`RemovedInDjango60Warning` de `models/eval.py`).
