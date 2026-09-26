# E2 · Análisis complementario de `psf-v2` (OOF)

- Generado: 2026-09-26 00:51 · commit `b48e1f5` · `py scripts/exp/psf_v2_extra.py --oof docs/evidencia/exp-fusion-psf2/e2-oof.csv --out docs/evidencia/exp-fusion-psf2/e2-psf-v2-extra.md`

## 1. Dentro de los pares aceptados por las reglas de `cv2.3` (`TITLE_EXACT` + `VISUAL_TITLE`)

- AUC ps2 (referencia): 0.525
- AUC ps2r (CV): 0.678
- AUC psx1 (CV): 0.818
- solo `TITLE_EXACT` (35 pares, 23 positivos): ps2 (referencia) 0.498, ps2r (CV) 0.841, psx1 (CV) 0.862
- solo `VISUAL_TITLE` (14 pares, 10 positivos): ps2 (referencia) 0.562, ps2r (CV) 0.425, psx1 (CV) 0.650
- 49 pares (33 positivos); ΔAUC `psx1` − `ps2r` = **+0.140**, bootstrap pareado 95 % [+0.013, +0.266] (2,000 réplicas).

## 2. Los 19 falsos ACCEPT de `cv2.3` al mismo recobrado de positivos

Umbral de cada scorer = el cuantil que deja por encima ese recobrado de los positivos etiquetados.

| recobrado | ps2 (referencia): falsos ACCEPT bajo el umbral · DIFFERENT por encima | ps2r (CV): falsos ACCEPT bajo el umbral · DIFFERENT por encima | psx1 (CV): falsos ACCEPT bajo el umbral · DIFFERENT por encima |
|---:|---|---|---|
| 50% | 8/19 · 37 | 14/19 · 41 | 14/19 · 50 |
| 60% | 4/19 · 68 | 10/19 · 64 | 13/19 · 75 |
| 70% | 3/19 · 118 | 8/19 · 128 | 11/19 · 146 |

## 3. AUC por lote

| lote | pares | positivos | ps2 (referencia) | ps2r (CV) | psx1 (CV) |
|---|---:|---:|---:|---:|---:|
| (sin lote) | 347 | 13 | 0.850 | 0.827 | 0.825 |
| b01 | 185 | 35 | 0.879 | 0.851 | 0.851 |
| b02 | 228 | 58 | 0.821 | 0.823 | 0.832 |
| b03 | 294 | 104 | 0.821 | 0.822 | 0.812 |
