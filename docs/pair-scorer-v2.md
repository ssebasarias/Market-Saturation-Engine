# Decider v2 — scorer por pares calibrado (`services/pair_scorer`)

**Rama:** `feat/pair-scorer-v2` · **Evidencia:** [`evidencia/2026-09-25-pair-scorer-v2.md`](evidencia/2026-09-25-pair-scorer-v2.md)
· **Decisiones:** D-140…D-146 (propuestas) · **Hallazgos:** H-160…H-169.

## Qué hace

Da a cada par candidato entre proveedores (`candidate_pairs`) una **probabilidad calibrada de ser el mismo producto**,
`p_same`, y la guarda en `pair_scores`. Sirve para dos cosas:

1. **Encoger la zona gris** de las bandas a mano (`BANDS_V1`): aceptar lo muy probable, rechazar lo muy improbable y
   dejar al juez solo lo dudoso.
2. **Dar `q` por par a la fase de ganadores:** proveedores extra esperados de un clúster = Σ p de sus pares pendientes.

## Cómo se ejecuta

```bash
py manage.py migrate                                   # incluye 0018_pair_scores (no use `migrate saturation_engine 0018`: desaplica las migraciones posteriores)
py manage.py train_pair_scorer --version ps1            # ~25 s en CPU; --force para re-entrenar
py manage.py score_candidate_pairs --version ps1        # ~20 s; reemplaza las filas de ps1 (idempotente)
# Repetir score_candidate_pairs tras cada build_candidate_pairs --rebuild y tras train_pair_scorer --force.
# Cada fila guarda su procedencia (migración 0022): pairs_build_version (--pairs-build), features_hash
# (SHA-1 del vector de features que vio el modelo) y model_sha1 (model.txt + scoring.json). El clusterizador
# y ganadores avisan si leen filas de otro build de pares o sin procedencia; no las descartan (D-164, D-172).
py scripts/pair_scorer_report.py --version ps1 --build cv2.1   # tablas de evidencia
```

`train_pair_scorer` escribe `models/pair_scorer/<versión>/` (no versionado: `model.txt` de LightGBM, `scoring.json`
con features, nudos de la isotónica, priors y bandas, `manifest.json`, `oof.csv`) y el manifiesto con todas las
métricas en `docs/evidencia/pair-scorer/manifest-<versión>.json` (versionado). `--variants main,no_mask` limita las
ablaciones. Solo lee `candidate_pairs`, `products`, `image_hashes`, `pair_judgments`, `pair_labels` y
`product_concepts`; no usa la GPU.

## Piezas

| módulo | contenido |
|---|---|
| `config.py` | `LABELS_V1` (fuentes de etiquetas), `MODEL_V1` (LightGBM, monotonía, enmascarado, copias sin foto), `PRIOR_V1`, `BANDS_PS_V1` |
| `features.py` | `build_features` (19 features `psf-v1`; NaN = faltante), `pseudo_cross_ranks` (rangos del mismo proveedor recalculados entre otros proveedores), cargadores de BD |
| `labels.py` | `build_labels` (8 fuentes con procedencia por fila, conflictos, topes), `apply_masking` (none / naive / balanced por patrón) |
| `train.py` | folds (GroupKFold sobre componentes conexas del grafo de pares etiquetados), copias sin foto, pesos por estrato, CV de 8 variantes, modelo final, priors, bandas, control con el juez, artefactos |
| `calibrate.py` | isotónica con encogimiento por bloque, validación cruzada de la calibración, cambio de prior, EM de Saerens, MPE, fiabilidad, ECE, umbrales por FPR/FNR |
| `predict.py` | `Scorer.load`, `Scorer.p_same`, `score_pairs`, `write_pair_scores` (COPY en una transacción) |
| `models/pair_score.py` | `PairScore` (`pair_scores`: `pid_a < pid_b`, `p_same`, `model_version`, `features_version`, `scored_at`; único por par y versión) |

## Etiquetas y anti-fuga (resumen)

- **Positivas:** pHash ≤ 2 entre proveedores sin fotos genéricas; `title_core` idéntico + visual ≥ 0.70; juez qwen3:8b
  SAME/VARIANT ≥ 0.7; humanas. **Negativas:** mismo proveedor con categorías Dropi disjuntas (tope 200 por proveedor,
  sin misma foto); claras (visual < 0.60 y MiniLM < 0.50, tope = nº de positivas); juez pj-v2 DIFFERENT_MODEL ≥ 0.8 con
  conflicto; humanas. Un par con fuentes contradictorias se descarta salvo etiqueta humana.
- **Enmascarado (E2):** el grupo de título es NaN en las positivas por `title_core`, el de pHash en las positivas por
  pHash, y cada negativa recibe un patrón de enmascarado sacado de los de las positivas de su estrato (con/sin foto):
  el NaN no delata la clase.
- **Sesgos de las fuentes:** rangos del mismo proveedor recalculados «como si fuera entre proveedores»; monotonía en
  peso y volumen (cajas repetidas de un proveedor); pesos balanceados por estrato con/sin foto y copias sin foto; sin
  `same_dominio` (cobertura no aleatoria).

## Calibración

`p_same = shift(isotónica(score), π_L → π_T[estrato])`: isotónica ajustada sobre las puntuaciones fuera de fold (mezcla
de las etiquetas π_L ≈ 0.30) y cambio de prior a la población de pares candidatos entre proveedores, por estrato con/sin
foto. `π_T` = fracción del estrato que aceptan las reglas `BANDS_V1` (2.05 % con foto, 0.88 % sin foto); el EM y el MPE
se reportan al lado (el EM colapsa, H-166).

## Bandas `psb-v1`

- ACCEPT si `p_same ≥ 0.90` (FPR en negativos duros 0.05 %).
- REJECT si `p_same < 0.00378` (umbral por FNR: ≤ 2 % de las positivas debajo) — **propuesto** (D-144). El nominal
  `p < 0.05` rechaza el 25 % de las positivas etiquetadas y 7 de 12 pares SAME del juez.
- El resto sigue GRAY (juez).

## Cómo debería consumirlo el clustering (propuesta, D-145)

1. Las reglas duras siguen mandando: ACCEPT/REJECT de `BANDS_V1`, veredictos del juez y etiquetas humanas **no** se
   tocan (sin etiquetas humanas no se sabe quién acierta cuando ps1 contradice a las reglas).
2. Para cada par `GRAY`: `p_same ≥ accept_at` → ACCEPT con `join_method = "SCORER"`, peso de arista `max(fused, 0.88)`
   (mismo piso que las aceptaciones automáticas, D-062); `p_same < reject_below_fnr` → REJECT **sin veto** (no es un
   *cannot-link*: GRAY y REJECT valen 0 en la media); el resto sigue GRAY.
3. Cola del juez: ordenar los GRAY restantes por ganancia esperada para los candidatos a ganador (p × proveedores nuevos
   que aportaría a un clúster con ≤ 2 proveedores) en lugar de `fused` (evita H-066).
4. Fase 4: `q` de un par pendiente = `p_same`; por proveedor nuevo, `1 − Π(1 − p)`; `pair_decisions` guarda la versión del
   scorer (`scorer_version`) para auditar.
5. Leer `pair_scores` filtrando `model_version` y comprobar que `features_version` coincide con `FEATURES_VERSION`.

## Reentrenar con etiquetas humanas

Las etiquetas de confianza de `pair_labels` (HUMAN y CLAUDE; HUMAN gana si un par tiene las dos, D-191) entran solas
como `pos_human`/`neg_human` y deciden los conflictos; `stats.human_label_counts.by_source` las separa en el manifiesto.
Ojo: un scorer entrenado con etiquetas de Claude no sirve para medir el acuerdo con Claude (H-221). Para medir la
precisión real hace falta la cola `random` (D-123) y una cola de desacuerdos reglas ↔ ps1 (D-146). Con ≥ 200 etiquetas
aleatorias se puede estimar `π_T` directamente y dejar el ancla de reglas.

## `ps2` y bandas `psb-v2` — **propuesta** (agente-calibracion, D-211, D-212)

Evidencia: [`evidencia/2026-09-25-calibracion-etiquetas.md`](evidencia/2026-09-25-calibracion-etiquetas.md) §3 y
[`evidencia/calibracion/scorer-cv.md`](evidencia/calibracion/scorer-cv.md). **Vigente solo si el orquestador lo adopta**:
el clusterizador sigue usando `ps1` / `psb-v1` por defecto (`SCORER_V1`).

- **Qué es.** `ps1` reentrenado con las 600 etiquetas CLAUDE como `pos_human` (95) / `neg_human` (486) además de las
  etiquetas libres `psl-v1`; mismas features `psf-v1`, mismo modelo, misma calibración (isotónica + prior anclado en las
  reglas). `MODEL_V1["human_weight"]` multiplica el peso de esas filas (1.0 = `ps1`); `ps2` usa 1.0, el mejor de 1 / 5 / 20
  en la validación cruzada.

  ```bash
  py manage.py train_pair_scorer --version ps2 --human-weight 1      # ~20 s en CPU; manifiesto docs/evidencia/pair-scorer/manifest-ps2.json
  py manage.py score_candidate_pairs --version ps2                   # 701,545 filas de pair_scores (ps1 no se toca)
  py scripts/calib_scorer_cv.py --weights 1,5,20 \
      --out docs/evidencia/calibracion/scorer-cv.md --oof-csv docs/evidencia/calibracion/scorer-cv-oof.csv
  ```

- **Evaluación honesta** (`calib_scorer_cv.py`): 5 folds agrupados por componentes conexas de los 600 pares CLAUDE; en
  cada fold se entrena el scorer completo sin **ninguna** fila de los pares de prueba (tampoco sus etiquetas libres) y se
  puntúan con `Scorer.p_same`. `ps1` es el `p_same` guardado (sin CLAUDE, pero con las etiquetas libres de esos pares).

  | modelo | AUC | ACCEPT p ≥ 0.90 | REJECT p < 0.00378 (FNR) | GRAY |
  |---|---:|---:|---:|---:|
  | `ps1` | 0.875 | 10 (10/10 correctos) | 182 (1/95) | 68.0 % |
  | libre (CV, sin CLAUDE) | 0.870 | 4 (4/4) | 177 (3/95) | 69.8 % |
  | `ps2` (w = 1) | 0.877 | 0 | 142 (1/95) | 76.3 % |
  | w = 5 / w = 20 | 0.860 / 0.848 | 0 / 0 | 102 / 88 (1/95) | 83.0 % / 85.3 % |

  Las etiquetas CLAUDE casi no mejoran la discriminación con las features `psf-v1` (H-244): los pares difíciles no se
  separan con visual/título/precio (los errores de `VISUAL_TITLE` y de títulos plantilla tienen las mismas señales que
  los aciertos).
- **Calibración (H-243).** En la zona difícil `p_same` es **subconfiado**: en la muestra de probabilidad (colas `gray` +
  `random`), los pares con `ps1` en [0.05, 0.2) son positivos el 31 % de las veces (9/29) y en [0.2, 0.5) el 80 % (8/10).
  Por eso ACCEPT a 0.90 casi no dispara y la `q = p_same` de ganadores (D-148) subestima los proveedores pendientes.
- **Bandas `psb-v2`** (para `ps2`; `SCORER_V2` en `clustering_v2/config.py`):
  - ACCEPT si `p ≥ 0.50`: fuera de fold, 17/17 correctos sobre las etiquetas CLAUDE (Wilson 82–100 %) y FPR 0.17 % en los
    negativos duros de todas las etiquetas (D-144 pide ≤ 1 %);
  - REJECT si `p < 0.005`: FNR 1/95 sobre las positivas CLAUDE fuera de fold y 1.8 % sobre todas las positivas fuera de
    fold (`reject_below_fnr` del manifiesto = 0.00548); el criterio de D-144 (FNR ≤ 2 %) se mantiene;
  - con `ps1` estos umbrales **no** sirven (su escala es más baja: rechazaría 7/95 positivos).
- **Qué falta para que el scorer ayude de verdad** (propuesto): features `psf-v2` con el contexto de `bands-v2`
  (códigos de modelo distintos —24/24 pares etiquetados con conflicto son DIFFERENT, H-246—, frecuencia del
  `title_core`, foto pendiente), y recalibrar `p_same` con una muestra aleatoria etiquetada mayor (D-143 pedía ≥ 200).
- **Artefactos.** `models/pair_scorer/ps2/` vive en el worktree `mse-wt-calib` (no versionado); `pair_scores` guarda
  `model_sha1` y `pairs_build_version = rv2.1` (D-164, D-172). Copiar la carpeta al checkout principal antes de borrar el
  worktree o reentrenar con el mismo comando.

## `ps3` y bandas `psb-v3` — **propuesta, no adoptada** (agente-ps3, D-300, D-301)

Evidencia: [`evidencia/2026-09-26-scorer-ps3.md`](evidencia/2026-09-26-scorer-ps3.md) e informe generado
[`evidencia/scorer-ps3/scorer-cv-ps3.md`](evidencia/scorer-ps3/scorer-cv-ps3.md). El clusterizador sigue con `ps2` ·
`psb-v2` (D-183, D-188); `ps3` está registrado pero **no puntuado** en `pair_scores`.

- **Qué es.** El protocolo de `ps2` (features `psf-v1`, etiquetas `psl-v1`, CLAUDE como `pos_human`/`neg_human`,
  `human_weight` 1, isotónica + prior anclado en las reglas) reentrenado sobre los pares de hoy (`rv2.1` de las 19:47,
  8.1 M) con las 900 etiquetas CLAUDE (b01–b03), de las que 729 siguen en `candidate_pairs` (H-330).

  ```bash
  py manage.py train_pair_scorer --version ps3 --human-weight 1 --pairs-build rv2.1
  # con la memoria al límite se lanzó igual pero con el cargador por streaming del script de evidencia:
  py docs/evidencia/scorer-ps3/ps3_cv.py --stage command --cmd train_pair_scorer \
      --cmd-args "--version ps3 --human-weight 1 --pairs-build rv2.1 --force"
  py docs/evidencia/scorer-ps3/ps3_cv.py --stage provenance --chosen ps3-w1   # procedencia en el manifiesto
  ```

- **Evaluación** (`ps3_cv.py --stage cv`, protocolo de `scripts/calib_scorer_cv.py`: 5 folds por componentes conexas de
  los pares CLAUDE, el scorer completo sin ninguna fila de los pares de prueba):

  | modelo | AUC (729) | AUC b03 | bandas | ACCEPT · precisión · recobrado | REJECT · FNR | GRAY |
  |---|---:|---:|---|---:|---:|---:|
  | `ps2` guardado (dentro de muestra en b01/b02) | 0.868 | 0.821 | `psb-v2` 0.50 / 0.005 | 47 · 95.7 % · 22.8 % | 130 · 2.0 % | 75.7 % |
  | `ps3` (peso 1, fuera de fold) | 0.823 | 0.815 | `psb-v3` 0.55 / 0.015 | 47 · 95.7 % · 22.3 % | 108 · 1.5 % | 78.7 % |
  | pesos 3 / 10 / 20 | 0.818 / 0.799 / 0.785 | 0.806 / 0.791 / 0.788 | — | — | — | — |

  No mejora a `ps2` (H-331): las etiquetas CLAUDE no separan mejor con `psf-v1`; el peso solo compra recobrado con
  falsos ACCEPT. Sí corrige la escala: `ps2` guardado subestima P(mismo) unas 3.5 veces sobre los pares de hoy porque su
  prior se ancló en los de la noche (H-332, D-303).
- **`psb-v3`** (escala de `ps3`, π_T 0.0402 / 0.0217): ACCEPT p ≥ 0.55 (FPR 2/510 sobre los DIFFERENT CLAUDE fuera de
  fold), REJECT p < 0.015 (FNR 3/197). Vive en `models/pair_scorer/ps3/manifest.json` (`provenance.bands_proposed`);
  `scoring.json` sigue diciendo `psb-v1` y `SCORER_CONFIGS` no tiene `ps3` (usar `--scorer-accept/--scorer-reject`).
- **Procedencia** (claves nuevas del manifiesto, también en `evidencia/pair-scorer/manifest-ps3.json`):
  `pairs_build_version` `rv2.1`, `features_hash` (SHA-1 de las líneas `pid_a:pid_b:features_hash` de las 105,982 filas
  de entrenamiento), `model_sha1` `d6eb808b…`, etiquetas CLAUDE por lote (totales, con features y usadas).
- **Ojo al reentrenar sobre ≥ 8 M pares:** la CV interna de `train_pair_scorer` pone el 87 % de las etiquetas en un fold
  (componente conexa gigante, H-334): la isotónica y los umbrales del manifiesto salen de un modelo entrenado con el 13 %.
  Propuesta D-302. La carga de 8 M pares con el cursor de cliente falla con la memoria al límite (H-335, D-304).
