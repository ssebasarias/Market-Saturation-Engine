---
name: mse-calibracion
description: Úsala para calibrar el emparejamiento de MSE con etiquetas - medir la precisión de cada regla de bandas contra las etiquetas CLAUDE/HUMAN, validar el scorer por validación cruzada, reentrenar el scorer (ps3…) y fijar sus umbrales, evaluar variantes de bandas, y comparar builds de laboratorio sin circularidad antes de proponer adoptar algo.
---

# Calibración: reglas, scorer y builds de laboratorio

Fuente: [`docs/evidencia/2026-09-25-calibracion-etiquetas.md`](../../../docs/evidencia/2026-09-25-calibracion-etiquetas.md)
(agente-calibracion, H-240…H-249, D-210…D-216) y [`pair-scorer-v2.md`](../../../docs/pair-scorer-v2.md),
[`cluster-v2.md` §10](../../../docs/cluster-v2.md). Adoptado: D-183 (guardas de `bands-v2` con `VISUAL_TITLE` activa =
`bands-v2vt`, `ps2` + `psb-v2`, `sg-v1`).

## 0. Regla de oro: sin circularidad (H-221, D-213)

Un build o un scorer que **usa** unas etiquetas las «acierta» por construcción. Por eso:

- reglas: se recalculan sobre `candidate_pairs` y se comparan con las etiquetas (no con el build que las usó);
- scorer: validación cruzada **agrupada** (en cada fold el scorer se entrena sin los pares de prueba) y `p_same` **fuera
  de fold** (`oof`) para evaluar bandas;
- builds: comparación en memoria con `--no-labels` (solo señales), y builds persistidos `…-lab*` que **no se publican**;
- la medida que decide si Claude es fiable es el acuerdo con humanos (D-194), aún sin datos.

Trabaje en una rama/worktree (`exp/…` o `feat/…`) para el código, pero ejecute contra `mse_dev` **desde el checkout
principal** o copie allí los artefactos: `models/` no se versiona y hoy solo existe `models/pair_scorer/ps2` (H-304).

## 1. Precisión por regla

```bash
py scripts/label_rule_precision_report.py --build cv2.5 --scorer ps2 --accept 0.50 --reject 0.005 \
    --out docs/evidencia/calibracion/precision-reglas-cv2.5.md
```

Lea precisión = (SAME + VARIANT) / (SAME + VARIANT + DIFFERENT), UNSURE aparte, con intervalo de Wilson. Separe por
cola: `gray` y `random` son muestras probabilísticas (estiman tasas poblacionales); `winners` e `intra` están
sesgadas hacia los casos difíciles (D-115, D-123). En `cv2.3`: ACCEPT por reglas 39/59 = 66.1 %; `TITLE_EXACT`
23/35; `VISUAL_TITLE` 5/10 en `gray`; REJECT sin errores de reglas (H-240…H-242).
**No verificado hoy con `cv2.5`** (el informe se escribió para `cv2.3`; los defectos del script son `cv2.3` y `ps1`).

## 2. Validación cruzada del scorer

```bash
py scripts/calib_scorer_cv.py --weights 1,5,20 --out docs/evidencia/calibracion/scorer-cv-<fecha>.md \
    --oof-csv docs/evidencia/calibracion/scorer-cv-oof-<fecha>.csv          # ≈ 2 min en CPU con 701k pares
```

- Resultado del 2026-09-25 (600 etiquetas): AUC `ps1` 0.875, `ps2` (peso 1) 0.877, peso 5 0.860, peso 20 0.848: las
  etiquetas casi no mejoran la discriminación con `psf-v1` (H-244); `p_same` subconfiado en [0.00378, 0.5) (H-243).
- Hoy los pares son 8.1 M (rebuild del refresco): tiempo y memoria de la CV a esa escala **no medidos**.
- Lo que sí movería la aguja (D-216): features `psf-v2` (conflicto de códigos de modelo H-246, frecuencia del
  `title_core`, «foto pendiente»), `q` recalibrada para ganadores y ≥ 200 pares `random` etiquetados.

## 3. Reentrenar (`ps3`…) y puntuar

```bash
py manage.py train_pair_scorer --version ps3 --human-weight 1          # → models/pair_scorer/ps3 + docs/evidencia/pair-scorer/manifest-ps3.json
py manage.py score_candidate_pairs --version ps3 --pairs-build rv2.1 --summary-json docs/evidencia/calibracion/score-ps3.json
```

- `--human-weight` = peso de las etiquetas HUMAN/CLAUDE (D-211 eligió 1 por CV). `--force` sobrescribe artefactos.
- En curso a las 22:15 del 2026-09-25: el agente-ps3 entrena `ps3` con las 900 etiquetas y umbrales `psb-v3`
  (evidencia prevista `docs/evidencia/2026-09-26-scorer-ps3.md`). Lea su resultado antes de repetir este paso.
- Umbrales: `SCORER_CONFIGS` en `saturation_engine/services/clustering_v2/config.py` solo conoce `ps1` (`psb-v1`: 0.90 /
  0.00378) y `ps2` (`psb-v2`: 0.50 / 0.005). Para `ps3`, pase `--scorer-accept/--scorer-reject` a `build_clusters_v2`
  o añada la versión a la config en una rama. Derívelos del `oof` (ACCEPT sin falsos en las etiquetas, REJECT con
  FNR ≤ 2 %), como `psb-v2` (D-212). El `scoring.json` del modelo dice `psb-v1` aunque sea `ps2`: manda la config.
- Puntuar 7.6 M pares tardó 425 s y 7.4 GB (refresco §6); no lo corra junto al vectorizador.
- `ps1` no está en disco (H-304): para compararlo sobre pares nuevos hay que reentrenarlo con
  `train_pair_scorer --version ps1` (reproducibilidad **no verificada**). Sus 701,545 filas en `pair_scores` son de los
  pares de la noche.

## 4. Evaluar bandas sobre las etiquetas

```bash
py scripts/bands_v2_eval_report.py --build cv2.5 --oof-csv docs/evidencia/calibracion/scorer-cv-oof-<fecha>.csv \
    --out docs/evidencia/calibracion/bandas-<fecha>.md
```

Tabla por combinación (reglas + scorer): ACCEPT correctos/falsos, precisión, recobrado, positivos en REJECT, GRAY.
Referencia (`cv2.3`): `bands-v2` + `ps2·psb-v2` 96.4 % de precisión y 28.4 % de recobrado; con `VISUAL_TITLE`
83.7 % / 37.9 %. Recuerde por qué D-183 prefirió recobrado en la lista final: el error caro es el duplicado no
fusionado (H-018); las guardas solo mueven a GRAY.

## 5. Builds de laboratorio y comparación

```bash
# persistidos, solo caché del juez, sin publicar (patrón de scripts/calib_lab_builds.sh; allí los nombres son fijos)
py manage.py build_clusters_v2 --build cv2.5-lab-x --judge-cache-only --rebuild --bands <bandas> --scorer-version <ps> \
    --supplier-identity sg-v1 --created-before <T de cv2.5> --summary-json docs/evidencia/calibracion/summary-cv2.5-lab-x.json
py manage.py score_winners_v2 --build cv2.5-lab-x --pair-scores-version <ps> --ranking ranking-v2 --rebuild \
    --json-out docs/evidencia/calibracion/winners-cv2.5-lab-x.json
py scripts/calib_build_compare.py --reference cv2.5 --lab cv2.5-lab-x --oof-csv <oof.csv> \
    --out docs/evidencia/calibracion/builds-lab-<fecha>.md
```

- Use el **mismo `--created-before`** que el build de referencia: si no, los listados nuevos entran como singletons y
  la comparación mezcla catálogo con método (H-271). El 2026-09-25 la comparación se restringió al universo de `cv2.3`.
- Para la medida no circular añada `--no-labels` (solo señales) al build de laboratorio.
- Cada build persistido ocupa ≈ 4 GB de `pair_decisions` a esta escala y quedan ≈ 15 GB en C: (H-279): no acumule
  builds de laboratorio; borrarlos lo decide el dueño.
- `calib_build_compare.py` se escribió con `cv2.3` como referencia; con `cv2.5` **no verificado hoy**.

## 6. Cómo se adopta algo

1. Evidencia `docs/evidencia/AAAA-MM-DD-<tema>.md` con comandos, tablas generadas por script y lo que no se midió.
2. Propuestas `D-NNN` en su rango con estado **propuesta**; hallazgos `H-NNN` con la cifra y el archivo.
3. El orquestador adopta (o no) en su propia decisión (como D-183) y fusiona; solo entonces cambian los flags de la
   skill `mse-refresco`.
4. D-186 (3): los experimentos van en ramas `exp/*` y solo se fusiona lo que mejore las métricas sobre las etiquetas o
   la calidad de los candidatos.

## 7. Qué está verificado

| Qué | Estado |
|---|---|
| `--help` de `label_rule_precision_report.py`, `calib_scorer_cv.py`, `bands_v2_eval_report.py`, `calib_build_compare.py`, `train_pair_scorer`, `score_candidate_pairs`, `build_clusters_v2`, `score_winners_v2` | verificado (21:52–21:55) |
| `SCORER_CONFIGS` (`ps1`, `ps2`) | leído en `clustering_v2/config.py` |
| `models/pair_scorer/`: solo `ps2` en el checkout principal | comprobado con `ls` (22:05) |
| Ejecución de los scripts de §1–§5 sobre `cv2.5` / 8.1 M pares | **no verificada hoy** |
