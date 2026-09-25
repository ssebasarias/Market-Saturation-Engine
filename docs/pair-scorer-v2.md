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
