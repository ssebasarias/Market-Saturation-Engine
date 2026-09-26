# Evidencia · Experimentos de la revisión 05: π medido, inventario privado, fusión de evidencia, `psf-v2`, captura–recaptura

- **Actor:** agente-experimentos (IDs H-340…H-349, D-310…D-319). **Rama:** `exp/fusion-psf2` (worktree `../mse-wt-exp`, desde
  `desarrollo@9214fb5`). Sesión 2026-09-25 22:20 → 2026-09-26 ≈ 01:15 (horas reales de `date`).
- **BD:** `mse_dev` (docker `market-saturation-engine-db-1`, puerto 5434), **solo lectura**: ningún `INSERT/UPDATE`, ninguna
  tabla nueva; ni `pair_scores`, ni `winners_v2`, ni builds. Sin GPU.
- **Fuera de git:** `models/pair_scorer/psx1/` (modelo de experimento, 9.8 MB, manifiesto copiado en
  [`exp-fusion-psf2/manifest-psx1.json`](exp-fusion-psf2/manifest-psx1.json)). Los modelos de los folds de E2
  (`raw_data/exp_psf2_cv/`, 98 MB) se borraron al final (disco justo, H-279).
- **Fusión:** la rama trae `desarrollo` fusionado (`8fca4b5`, conflictos resueltos en `score_winners_v2`, la exportación del
  tester y el README; 1,060 tests en verde tras la fusión).
- **Memoria (condiciona el diseño).** Toda la noche la RAM disponible estuvo entre 0.2 y 1.5 GB (la VM de WSL/Docker retiene
  ≈ 10–12 GB; el vectorizador ≈ 10 GB hasta las 23:50) y la memoria comprometida llegó al límite (fallos de `fork` y de
  PowerShell por archivo de paginación, 23:2x). El primer E5 completo cayó con `out of memory for query result` (22:40) y un
  primer E1 con `MemoryError` al leer el catálogo (22:44). Regla del encargo: nada de > 1.5 GB con < 2 GB libres; en 72 min
  de muestreo cada 30 s la RAM libre nunca llegó a 2 GB. Por eso: **E5 en versión ligera** (reconstruye el posterior desde
  lo persistido, < 1 GB, reproduce `cv2.5` con π = 1) y **E2 sobre un subconjunto** de `candidate_pairs` (pico 0.65 GB).
- Todas las tablas salen de los scripts de `scripts/exp/` (salidas en [`exp-fusion-psf2/`](exp-fusion-psf2/)); las cifras de
  este documento se copian de ellas.
- **Etiquetas:** las 900 CLAUDE del encargo (b01/b02 sobre `cv2.3`, b03 sobre `cv2.5`). Durante la sesión se importó `b04`
  (362 pares de la cola `verif` del top-100, H-350 del agente-verif): E1 lo usa como **prueba externa** (nada suyo entra en la
  CV ni en los umbrales); E2 lo incluye en sus folds (la carpeta del lote no está en esta rama: sale como «(sin lote)»).

## 0. Comandos (en este orden)

```bash
# E5 · π (versión ligera; la completa, scripts/exp/pi_sensitivity.py, necesita ≈ 5.7 GB y no pudo correr)
py scripts/exp/pi_sensitivity_lite.py --build cv2.5 --pis 1.0,0.86,0.75,0.60,0.44 --fixed-prior-pis 0.44,0.60 --top 50 \
    --out docs/evidencia/exp-fusion-psf2/e5-pi-cv2.5-lite.md --json-out docs/evidencia/exp-fusion-psf2/e5-pi-cv2.5-lite.json
py scripts/exp/pi_sensitivity_lite.py --build cv2.5 --pis 1.0,0.86,0.75,0.60,0.44 --top 50 --q-recal 1.7286,1.0 \
    --out docs/evidencia/exp-fusion-psf2/e5-pi-qrecal-cv2.5-lite.md --json-out docs/evidencia/exp-fusion-psf2/e5-pi-qrecal-cv2.5-lite.json
# E7 · inventario privado
py scripts/export_winners_for_tester.py --build cv2.5 --top 100 --deliverable-only --out docs/evidencia/tester/cv2.5-exp/
py scripts/exp/private_inventory_report.py --build cv2.5 --out docs/evidencia/exp-fusion-psf2/e7-inventario-privado-cv2.5.md
# E2 · psf-v2 y psx1 (subconjunto de candidate_pairs)
py scripts/exp/psf_v2.py --clear-frac 0.15 --pop-frac 0.00390625 --same-cat-max 2500 \
    --out docs/evidencia/exp-fusion-psf2/e2-psf-v2.md --oof-csv docs/evidencia/exp-fusion-psf2/e2-oof.csv \
    --model-dir models/pair_scorer/psx1 --manifest-out docs/evidencia/exp-fusion-psf2/manifest-psx1.json
py scripts/exp/psf_v2_extra.py --oof docs/evidencia/exp-fusion-psf2/e2-oof.csv --out docs/evidencia/exp-fusion-psf2/e2-psf-v2-extra.md
# E1 · fusión de evidencia (CV sobre b01–b03, prueba externa b04, psx1/ps2r de E2 como fuentes alternativas)
py scripts/exp/fusion_evidence.py --build cv2.5 --sample 20000 \
    --batches-dir ../market-saturation-engine/docs/evidencia/etiquetas-claude/batches \
    --out docs/evidencia/exp-fusion-psf2/e1-fusion.md --pairs-csv docs/evidencia/exp-fusion-psf2/e1-pares-oof.csv \
    --curves-csv docs/evidencia/exp-fusion-psf2/e1-curvas-pr.csv --json-out docs/evidencia/exp-fusion-psf2/e1-fusion.json \
    --extra-scorer "psx1=docs/evidencia/exp-fusion-psf2/e2-oof.csv:p_psx1" --extra-scorer "ps2r=docs/evidencia/exp-fusion-psf2/e2-oof.csv:p_ps2r"
py scripts/exp/plot_pr.py --curves docs/evidencia/exp-fusion-psf2/e1-curvas-pr.csv \
    --json docs/evidencia/exp-fusion-psf2/e1-fusion.json --out docs/evidencia/exp-fusion-psf2/e1-curvas-pr.png
py scripts/exp/q_recalibration.py --build cv2.5 --pairs-csv docs/evidencia/exp-fusion-psf2/e1-pares-oof.csv \
    --out docs/evidencia/exp-fusion-psf2/e1-recalibracion-q.md --json-out docs/evidencia/exp-fusion-psf2/e1-recalibracion-q.json
# E6 · captura–recaptura (se puede repetir tras cada pasada)
py scripts/exp/capture_recapture.py --raw-dir ../market-saturation-engine/raw_data \
    --out docs/evidencia/exp-fusion-psf2/e6-captura-recaptura.md --json-out docs/evidencia/exp-fusion-psf2/e6-captura-recaptura.json
py -m pytest -q
```

## 1. Resumen: criterio, resultado y veredicto

| exp. | criterio de éxito | resultado | veredicto |
|---|---|---|---|
| **E5** π medido | informativo: candidatos, entregables y top-50 con π = 0.44 / 0.60 (y 0.75 / 0.86) | con el prior re-ajustado, candidatos 51,298 → 50,016 (0.86) / 48,623 (0.75) / 47,028 (0.60) / 44,353 (0.44); entregables 24,791 → 24,084 / 23,271 / 22,405 / 20,997; los 1,156 candidatos de k = 2 desaparecen con π ≤ 0.75; el top-100 entregable persistido sigue entregable con todo π | **adoptar** π medido (D-310) |
| **E7** inventario privado | informativo | columna en la exportación del tester; 606 de 24,791 entregables (2.4 %) tienen inventario privado; 3 en el top-100, 9 en el top-500 | **adoptar** (solo columna, D-313) |
| **E1** fusión | `winners + intra`: recobrado ≥ 35 % con precisión ≥ 95 % a un umbral único, mejor que `bands-v2vt + ps2` | base 66/70 = 94.3 % [86–98], recobrado 50.8 %; fusión LR 48/50 = 96.0 %, 36.9 %; LR + interacción 51/53 = 96.2 %, 39.2 %; híbridos 94.8–95.0 %, 42–44 %; con la precisión de la base, la fusión recobra ≤ 48.5 % | **no adoptar** la fusión como decisión; **repetir con más datos** (D-311). Subproducto **adoptable**: `q` recalibrada (D-312) |
| **E2** `psf-v2` | AUC +0.02, o ≥ 5 de los 20 falsos ACCEPT de `cv2.3` separados sin perder positivos | ΔAUC `psx1` − `ps2r` = −0.002 [−0.015, +0.012]; a igual recobrado separa 3–4 falsos ACCEPT más, pero deja pasar más DIFFERENT; dentro de `VISUAL_TITLE` (reglas de `bands-v2vt`) AUC 0.598 frente a 0.562 de `ps2` | **no adoptar**; repetir si hay etiquetas dentro de `VISUAL_TITLE` (D-314) |
| **E6** H-280 | N̂ estable (± 2 %) | con la primera pasada completa y 14 archivos de la segunda: Chapman o1 × o2 243,202 [241,659–244,745]; con la tercera ocasión, 243,743 y 243,611; Schnabel 243,221; π(`cv2.5`) = 107,119 / 243,202 = 0.440 | estable: **N̂ ≈ 243,200** (D-310) |

## 2. E5 · Sensibilidad a π ([ligero](exp-fusion-psf2/e5-pi-cv2.5-lite.md), [con `q` recalibrada](exp-fusion-psf2/e5-pi-qrecal-cv2.5-lite.md))

**Método.** `score_winners_v2 --pi X --dry-run` ya existe (no hubo que implementarlo: el prior de S se re-ajusta con π en
la verosimilitud, R04 §2.3). Como la carga del build no cabía en memoria, `pi_sensitivity_lite.py` reconstruye el
posterior de cada clúster desde `winners_v2.breakdown` (k, ρ, λ, foto, unidades pendientes con `q` y proveedores nuevos,
elegibilidad) y reordena con `ranking_breakdown` (compuerta, cubeta de margen, señales; solo cambia la banda de lfdr), con
las mismas funciones del comando. `breakdown` guarda 10 unidades por clúster: en los 20,719 elegibles con más, las que
faltan se imputan con una `q` común calibrada para que P(S ≤ 2) con π = 1 sea la persistida. **Con π = 1 reproduce
`cv2.5`**: 51,298 candidatos y 24,791 entregables idénticos, |ΔP| máx 2.1e-4, `rank_v2` con |Δ| mediana 1 (p90 3; empates
exactos que se desempatan por P con las `q` redondeadas). `scripts/exp/pi_sensitivity.py` (la versión completa) queda
para cuando haya memoria.

| π (prior re-ajustado) | P(S≤2 \| k=1, sin pendientes) | candidatos | entregables | salen / entran (entregables) | top-50 / 100 / 500 comunes | candidatos k = 2 |
|---|---:|---:|---:|---|---|---:|
| 1.0 (persistido) | 0.9994 | 51,298 | 24,791 | — | 50 / 100 / 500 | 1,156 |
| 0.86 | 0.9948 | 50,016 | 24,084 | 707 / 0 | 42 / 92 / 437 | 598 |
| 0.75 | 0.9868 | 48,623 | 23,271 | 1,520 / 0 | 42 / 92 / 439 | 0 |
| 0.60 | 0.9672 | 47,028 | 22,405 | 2,386 / 0 | 45 / 95 / 477 | 0 |
| 0.44 (π de `cv2.5`) | 0.9305 | 44,353 | 20,997 | 3,794 / 0 | 46 / 96 / 482 | 0 |
| 0.44, prior fijo de π = 1 | 0.9447 | 46,094 | 21,922 | 2,869 / 0 | 48 / 98 / 469 | 0 |

- **Efecto moderado, no un derrumbe.** El prior de `cv2.5` está muy concentrado en S = 1 (r = 0.160, μ = 0.304; con π
  0.44, r = 0.121, μ = 0.499), así que un clúster aislado de 1 proveedor sigue con P ≈ 0.93. H-078 (π = 0.25 → 0
  candidatos en `cv2.1`) no se repite con estos datos. Salen sobre todo los candidatos de 2 identidades (todos con
  π ≤ 0.75: con un cuarto del catálogo sin ver, ver 2 proveedores deja probable un tercero) y los PENDING de P marginal.
- **La cabeza de la lista es robusta:** los 100 primeros entregables de `cv2.5` siguen entregables con todo π; el orden
  cambia poco hasta π = 0.75 (42/50, 92/100). Con π = 0.44 todas las P de la cabeza caen bajo 0.95 y quedan en la misma
  banda de lfdr: el orden pasa a decidirlo el margen (un PENDING del puesto 14,357 sube al 1; tabla 3 del informe). Las
  bandas de lfdr de ranking-v2 (0.01 / 0.02 / 0.05) están pensadas para π ≈ 1.
- **Con la `q` recalibrada** (E1, §4.3) y π = 1: 40,533 candidatos y 19,053 entregables (−21 % / −23 %); con π = 0.75,
  37,648 / 17,517; con π = 0.44, 32,797 / 15,063. El top-100 persistido sigue entregable salvo 2 (π = 0.60) o 4 (π = 0.44).
  Aproximación: la curva se aplica a la `q` de la unidad (1 − Π(1 − p)), no a cada par; `--q-logit-shift` (§4.3) lo hace
  por par.
- **π del build de la mañana** = listados vendibles del universo del build / N̂ (E6: 243,200). Con los 167,718 vendibles
  cargados a las 00:05 sería 0.69; la segunda pasada añade ≈ 330 páginas/h con ≈ 35 % de productos nuevos, así que con un
  corte entre las 03:00 y las 05:30 rondará 0.72–0.80.

## 3. E7 · Inventario privado ([informe](exp-fusion-psf2/e7-inventario-privado-cv2.5.md), [lista](tester/cv2.5-exp/ganadores.md))

- `scripts/export_winners_for_tester.py` añade al CSV `inventario_privado` (entradas de `private_product_inventories` de los
  listados vendibles del clúster, sin las del propio proveedor), `inventario_privado_stock` (unidades, stock negativo = 0),
  `inventario_privado_usuarios` (usuarios distintos) y las mismas cifras del listado representativo (`_rep`, `_rep_stock`);
  en `ganadores.md`, la columna «inv. privado» («3 (2 us.) · 541 u [rep. 2]»). **Nunca** los nombres de los usuarios (test).
  `n_identidades` / `n_cuentas` ya existían (`proveedores_identidades`, `cuentas`). El ranking no cambia.
- Réplica del anexo 05 §B (SQL de solo lectura): 2,425 clústeres PRODUCT con inventario privado: 1.63 identidades de media,
  **12.0 % con ≥ 3 identidades frente a 5.2 %**, candidatos 59.1 % frente a 65.4 %, entregables 25.0 % frente a 31.7 %.
- Entregables con inventario privado: **606 de 24,791 (2.4 %)**; por tramo de `rank_v2`: 3/100, 9/500, 20/1,000,
  141/5,000; mediana 1 usuario y 114 unidades. El orden actual ni los favorece ni los castiga. El mejor situado (puesto 78,
  clúster 392435) tiene 13 usuarios distintos con 20 unidades.
- Lo que falta: confirmar con el dueño o el tester qué es el campo (H-281) y, con sus veredictos sobre estas filas, decidir
  una bonificación acotada en `rank_v2`.

## 4. E1 · Fusión de evidencia calibrada ([informe](exp-fusion-psf2/e1-fusion.md), [curvas](exp-fusion-psf2/e1-curvas-pr.png))

**Fuentes por par** (`services/evidence_fusion.py`): (1) la **regla** de `bands-v2vt` recalculada sobre las señales con el
catálogo al corte de `cv2.5` (coincide con `band_initial` en 661/661 pares con señales), como categoría — su peso es el
log-odds de su precisión medida, re-estimada en cada fold; (2) `ps2` como logit, **fuera de fold** (OOF de la calibración
para b01/b02, entrenado sin ellos; el guardado para b03, que `ps2` no vio); (3) la identidad `sg-v1` de los dos proveedores;
(4) el juez — **0 veredictos sobre los 900 pares**, así que no puede entrar (136 en la muestra sin etiqueta). La etiqueta
CLAUDE es el objetivo, nunca una variable. **Combinadores:** regresión logística L2 (con y sin interacción logit × banda),
Dawid–Skene semisupervisado con 20,237 pares sin etiqueta (21 estratos de `pair_decisions`, peso N_h/n_h) e «híbridos»
(las reglas precisas de `bands-v2` — todo ACCEPT salvo `VISUAL_TITLE` — se quedan; lo demás lo decide la fusión).
**Protocolo:** 5 folds agrupados por componentes; umbral único de ACCEPT elegido **de forma anidada** (el menor con
precisión ≥ 95 % en el OOF interno de los otros 4 folds), REJECT con FNR ≤ 2 %.

### 4.1 Resultados (umbral anidado; UNSURE fuera)

| decisión | `winners + intra` (130 pos.) | todas (199 pos.) | positivos en REJECT (todas) |
|---|---|---|---:|
| `bands-v2vt + ps2 · psb-v2` (vigente) | 66/70 = **94.3 %** [86–98] · **50.8 %** | 80/90 = 88.9 % [81–94] · 40.2 % | 5 |
| `bands-v2 + ps2 · psb-v2` (D-210) | 55/58 = 94.8 % [86–98] · 42.3 % | 62/66 = 93.9 % [85–98] · 31.2 % | 5 |
| LR regla + `ps2` | 48/50 = 96.0 % [87–99] · 36.9 % | 52/55 = 94.5 % [85–98] · 26.1 % | 6 |
| LR + interacción `ps2` × banda | 51/53 = 96.2 % [87–99] · 39.2 % | 55/58 = 94.8 % [86–98] · 27.6 % | 5 |
| Dawid–Skene | 54/57 = 94.7 % [86–98] · 41.5 % | 57/60 = 95.0 % [86–98] · 28.6 % | 5 |
| híbrido reglas precisas + LR | 56/59 = 94.9 % [86–98] · 43.1 % | 59/63 = 93.7 % [85–98] · 29.6 % | 5 |
| híbrido reglas precisas + Dawid–Skene | 57/60 = 95.0 % [86–98] · 43.8 % | 60/63 = 95.2 % [87–98] · 30.2 % | 4 |
| híbrido reglas precisas + `ps2` (umbral anidado; control) | 55/58 = 94.8 % [86–98] · 42.3 % | 61/64 = 95.3 % [87–98] · 30.7 % | 5 |
| LR con identidad (ablación) | 16/20 = 80.0 % · 12.3 % | 18/22 = 81.8 % · 9.0 % | 5 |
| LR con `psx1` de E2 | 42/46 = 91.3 % · 32.3 % | 48/55 = 87.3 % · 24.1 % | 6 |

- **Criterio:** la LR (con o sin interacción) cumple «≥ 35 % con ≥ 95 %» en `winners + intra`, pero **no mejora** a
  `bands-v2vt + ps2`, que recobra 50.8 % con 94.3 %: a la misma precisión, el mejor combinador (curva OOF, oráculo) recobra
  43.1–48.5 %. Las diferencias de precisión (94.3 frente a 96 %) son de 1–2 pares y los intervalos se solapan enteros.
  Los híbridos quedan donde `bands-v2 + ps2`: la ganancia aparente es quitar `VISUAL_TITLE`, no la fusión.
- **Por qué:** dentro de cada regla, `ps2` separa poco — AUC 0.562 en `VISUAL_TITLE` (21 positivos / 8 DIFFERENT),
  0.684 en `PHASH`, 0.755 en `GRAY_VISUAL` (informe §1.1). Una combinación no puede corregir la regla con más aceptaciones
  de `cv2.5` (101,068 pares) con una fuente que no la ordena (confirma H-242 con 900 etiquetas). `psx1` y `ps2r` tampoco
  (0.598 y 0.545 dentro de `VISUAL_TITLE`).
- **Identidad:** empeora la AUC fuera de fold (0.868 → 0.849): su coeficiente va de −0.60 a +1.44 según el fold porque 36
  de los 75 pares entre cuentas de una identidad caen en el mismo fold (pocas identidades grandes). Queda fuera.

### 4.2 Precisión por regla (`bands-v2vt`, 900 etiquetas) y prueba externa `b04`

| motivo | decisivos | positivos | precisión / tasa [Wilson] | pares en `cv2.5` (muestra ponderada) |
|---|---:|---:|---|---:|
| `TITLE_EXACT` | 33 | 33 | 100 % [90–100] | 11,431 |
| `PHASH` | 21 | 19 | 90.5 % [71–97] | 8,124 |
| `VISUAL_TITLE` | 29 | 21 | 72.4 % [54–85] | 101,068 |
| `VISUAL_HIGH` | 2 | 2 | — | 37,527 |
| `GRAY_GENERIC_TITLE` | 10 | 7 | 70 % [40–89] | 3,702 |
| `GRAY_MODEL_CODE` | 8 | 0 | 0 % [0–32] | 4,649 |
| `GRAY_VISUAL` | 491 | 104 | 21.2 % [18–25] | 1,153,505 |
| REJECT (`PRICE_GAP`, `LOW_SIGNAL`, `NO_VISUAL_LOW_TITLE`) | 58 | 0 | 0 % [0–6] | 3,165,039 |

**Prueba externa `b04`** (362 pares de la cola `verif` alrededor del top-100: 13 positivos, 334 DIFFERENT; nada de ellos en
la CV ni en los umbrales): ninguna decisión acepta más de 1 positivo (el ACCEPT de la base es correcto) y **las REJECT
pierden positivos**: 9 de 13 con `bands-v2vt + ps2`, 6 con la LR. 8 de los 13 positivos caen en `LOW_SIGNAL` (visual
0.68–0.78, título MiniLM 0.72–0.93): duplicados de ganadores con otra foto, que la regla REJECT da por resueltos. En las
colas de las 900 la misma regla tenía 0/58. AUC: `ps2` 0.850, LR 0.831.

### 4.3 Calibración: la `q` de ganadores ([recalibración](exp-fusion-psf2/e1-recalibracion-q.md))

- En la muestra probabilística (`gray` + `random`, 487 decisivos, 69 positivos), ECE de `ps2` 0.093 (p media 0.048 frente a
  14.2 % de positivos) y de la LR 0.042 (p media 0.165).
- `q_recalibration.py` ajusta σ(a + b·logit p) sobre esa muestra **ponderada por estrato** (1,965,873 pares con visual en
  [0.80, 0.95) y 5,621,425 fuera, entre proveedores): tasa ponderada 6.8 % frente a p media de `ps2` 2.2 %. Fuera de fold
  (5 folds): ECE ponderado 0.046 → **0.009** con Platt (a = 1.713, b = 0.995) y con el cambio de prior de un parámetro
  (a = **1.729**, b = 1). Es el mismo orden que H-332 del agente-ps3 (≈ 3.5×).
- Sobre los 842,129 pares GRAY de `cv2.5`: Σ p = 51,937 con `ps2`, **175,178** recalibrado (Dawid–Skene 103,000; LR
  213,800). Los ganadores cuentan de menos a los proveedores pendientes: los PENDING de `cv2.5` son optimistas.
- **Implementado** en la rama: `score_winners_v2 --q-logit-shift 1.73` (config `q_gray_logit_shift`, por par, antes de
  `q_gray_scale`, en `breakdown.params`; defecto 0 = `wv2.3`; test). Efecto medido en seco en §2.

## 5. E2 · Features `psf-v2` y `psx1` ([informe](exp-fusion-psf2/e2-psf-v2.md), [complementario](exp-fusion-psf2/e2-psf-v2-extra.md))

**Features nuevas** (`services/pair_scorer/features_v2.py`, agregados por producto en SQL): CSLS visual / MiniLM / bge
(K = 10; los huecos de listas con < 10 vecinos cuentan como el mínimo del carril), k-ocurrencia visual y de título,
TF-IDF de n-gramas de caracteres 3–5 (IDF de los títulos activos, en bloques), frecuencia del `title_core` en el
catálogo, conflicto / coincidencia de códigos de modelo (`bands.model_codes`) y ráfaga de pHash exacto. Las de título se
enmascaran con el grupo de título y las de pHash con el de pHash (anti-fuga); las visuales se borran en las copias sin foto
(`train.prepare_rows` acepta esos grupos por configuración; `ps1`/`ps2` no cambian).

**Receta y validación:** la de `ps2` (`human_weight` 1; etiquetas libres `psl-v1` + CLAUDE; isotónica + prior anclado en
las reglas) sobre un **subconjunto** de 496,496 pares: todos los etiquetados, juzgados y de pHash libre (15,476), todas las
positivas por `title_core` (32,830), 15 % md5 de las negativas claras (38,293), 2,500 negativas del mismo proveedor con
**todos** sus pares entre proveedores (388,596, para los rangos pseudo-cruzados), y 1/256 md5 de los pares entre
proveedores (29,577) como población del prior. `ps2r` = esa receta con `psf-v1`; `psx1` = con `psf-v1` + `psf-v2`; 5 folds
agrupados sobre las 1,091 etiquetas CLAUDE del subconjunto (b01–b04).

| medida | `ps2` desplegado | `ps2r` (CV) | `psx1` (CV) |
|---|---:|---:|---:|
| AUC, 1,054 decisivos (210 pos.) | 0.871 | 0.867 | 0.865 |
| AUC `winners + intra` / `gray` / b03 | 0.837 / 0.816 / 0.821 | 0.845 / 0.807 / 0.822 | 0.831 / 0.823 / 0.812 |
| AUC en pares aceptados por las reglas de `cv2.3` (49; 33 pos.) | 0.525 | 0.678 | **0.818** |
| … solo `TITLE_EXACT` (35) / solo `VISUAL_TITLE` (14) | 0.498 / 0.562 | 0.841 / 0.425 | 0.862 / 0.650 |
| falsos ACCEPT de `cv2.3` bajo el umbral con recobrado 60 % · DIFFERENT por encima | 4/19 · 68 | 10/19 · 64 | 13/19 · 75 |
| … con recobrado 70 % | 3/19 · 118 | 8/19 · 128 | 11/19 · 146 |

- ΔAUC `psx1` − `ps2r` = **−0.002** [−0.015, +0.012] (bootstrap pareado): **sin ganancia global** (criterio +0.02: no).
- En los pares que aceptaban las reglas de `cv2.3`, +0.140 [+0.013, +0.266]; pero casi todo es `TITLE_EXACT`, que las
  guardas de `bands-v2` ya arreglan (33/33 correctos); en `VISUAL_TITLE` hay 14 pares. A igual recobrado separa 3 falsos
  ACCEPT más que `ps2r` y deja pasar 11–18 DIFFERENT más: el criterio «≥ 5 sin perder positivos» no se cumple.
- Importancia (ganancia): las de `psf-v1` siguen mandando (visual 0.539, `visual_max_img` 0.235, MiniLM 0.104); las
  nuevas suman ≈ 0.05 (`csls_visual` 0.013, TF-IDF 0.008, ráfaga 0.011, k-ocurrencia 0.012).
- Hallazgo lateral: el prior de la población con los pares de hoy es π_T = 0.042 (visual) / 0.022 (sin foto), el doble que
  el anclado en `ps2` (0.0205) — coincide con H-330 del agente-ps3 y explica la subconfianza de §4.3.
- Modelo final `psx1` (todas las etiquetas): `models/pair_scorer/psx1/` con `features_version = psf-v1+psf-v2x` y la nota
  «experimento: no puntuar `pair_scores`»; CV interna 0.9925 (etiquetas libres fáciles).

## 6. E6 · Captura–recaptura ([informe](exp-fusion-psf2/e6-captura-recaptura.md); [a las 23:05](exp-fusion-psf2/e6-captura-recaptura-2305.md))

| ocasiones (00:50) | n1 | n2 | m | N̂ [IC 95 %] |
|---|---:|---:|---:|---:|
| o1 × o2 (primera pasada: antes y después de la reanudación) | 75,467 | 113,296 | 35,156 | **243,202** [241,659–244,745] |
| o1 × o3 (o3 = segunda pasada, offsets 0–15,720, 13,212 únicos) | 75,467 | 13,212 | 4,090 | 243,743 [237,709–249,778] |
| o2 × o3 | 113,296 | 13,212 | 6,144 | 243,611 [239,279–247,943] |

- Schnabel sobre las 4 ocasiones: 243,221; ocupación dentro de la primera pasada: 243,001 y 242,785. **N̂ estable
  (± 0.2 %)**; cuentas de proveedor: 7,274 [7,239–7,309], vistas 7,132 (98.0 %).
- La tercera ocasión es independiente y da lo mismo que o1 × o2: por ahora no hay señal de heterogeneidad. El estimador de
  Chao M_h (273,303) no sirve con ocasiones tan desiguales (13k frente a 75k/113k; supone el mismo esfuerzo).
- Cobertura de la unión de todo lo visto (158,920): **65.3 %**. La segunda pasada empezó a las 23:06 (270 páginas entre
  las 23:59 y las 00:48, ≈ 330 páginas/h; ETA del log > 13 h): a las 05:30 llevará ≈ 40 % → cobertura acumulada ≈ 77 %
  (`1 − 0.347·e^(−0.40)`).
- π(`cv2.5`) = 107,119 listados cargados antes del corte (106,964 vendibles) / 243,202 = **0.440** (confirma H-280).
- El script se repite tal cual tras cada tanda de la segunda pasada; con ella completa (t = 3 comparable) el M_h ya discrimina.

## 7. Qué se propone para el build de la mañana (D-310…D-314)

1. **π medido** (D-310): `score_winners_v2 --pi <vendibles del universo / 243,200>` (≈ 0.72–0.80 según el corte; con los
   vendibles de las 00:05, 0.69). Correr antes `pi_sensitivity_lite.py --pis 1.0,<π>` sobre el build nuevo para el informe.
2. **`q` recalibrada** (D-312): `--q-logit-shift 1.73` si se fusiona esta rama; si no, declarar el límite (D-190 (3)).
   Juntas (π 0.75 + `q`) dejan ≈ 37,600 candidatos y ≈ 17,500 entregables en `cv2.5` (−27 % / −29 %), con el top-100 intacto.
3. Mantener `bands-v2vt` + `ps2 · psb-v2` (D-311: la fusión no mejora) y `ps2` (D-300/D-190; `psx1` no mejora, E2).
4. Exportación del tester con `inventario_privado` (D-313).
5. `b04` enseña que `LOW_SIGNAL` esconde duplicados de ganadores con otra foto (8 de 13 positivos): la cola `verif` sigue
   siendo necesaria antes de entregar (D-189), y el siguiente lote debería medir `LOW_SIGNAL` con visual ≥ 0.68 y título
   ≥ 0.72 junto a `VISUAL_HIGH` / `VISUAL_TITLE` (D-314).

## 8. Qué no se hizo y por qué

- **E5 completo** (`pi_sensitivity.py`, carga del build ≈ 5.7 GB): nunca hubo 2 GB libres; la versión ligera lo sustituye y
  reproduce `cv2.5` con π = 1. El script completo queda para una ventana con memoria.
- **Juez como fuente de E1 y E3/E4** (GPU): sin GPU en este encargo y sin veredictos sobre los pares etiquetados.
- **Receta completa de `ps2` sobre los 8.1 M de pares** en E2 (prohibido por memoria): subconjunto descrito en §5; afecta
  por igual a `ps2r` y `psx1`, así que la comparación entre ellos es limpia; no es la escala de `ps2` desplegado.
- **Restricciones de transitividad** (Wu et al., 2023) en la fusión y P6 (clustering con log-odds): la fusión no mejora la
  decisión por par, así que no se siguió.
- No se escribió nada en la BD ni se construyó ningún build; `models/pair_scorer/ps3` no se tocó.

## 9. Tests

```
$ py -m pytest -q          # 2026-09-26 01:00, worktree ../mse-wt-exp
1014 passed, 3 warnings in 53.36s
```

Nuevos (14): `tests/test_evidence_fusion.py` (7), `tests/test_pair_scorer_features_v2.py` (5),
`tests/test_winners_v2_ranking.py` (+1: inventario privado, sin nombres) y `tests/test_winners_v2_evidence.py` (+1:
`--q-logit-shift`). Las 3 advertencias son las de siempre (`RemovedInDjango60Warning`).
