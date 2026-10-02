# Recalibración de `p_same` de `ps2` para la `q` de ganadores (`cv2.9`)

- Generado: 2026-09-30 17:34 · rama `desarrollo` · commit `49838af` · solo lectura
- Comando: `py scripts/exp/q_recalibration.py --build cv2.9 --pairs-csv docs/evidencia/exp-fusion-psf2/e1-pares-oof.csv --out docs/evidencia/refresco-cv2.9/recalibracion-q-cv2.9.md --json-out docs/evidencia/refresco-cv2.9/recalibracion-q-cv2.9.json`
- Muestra: 297 pares etiquetados de las colas `gray` + `random` con `p_same` fuera de fold (63 positivos); pesos por estrato: visual [0.80, 0.95) = 4,127,551 pares candidatos entre proveedores, resto = 11,050,743. Tasa ponderada de positivos: 0.0959.

## 1. Calibración fuera de fold (5 folds agrupados; métricas ponderadas por estrato)

| probabilidad | ECE ponderado | log-loss ponderada | p media ponderada | tasa ponderada |
|---|---:|---:|---:|---:|
| ps2 (sin recalibrar) | 0.0660 | 0.2496 | 0.0299 | 0.0959 |
| Platt (a + b·logit p) | 0.0241 | 0.1816 | 0.0959 | 0.0959 |
| cambio de prior (a + logit p) | 0.0236 | 0.1795 | 0.0958 | 0.0959 |

## 2. Curvas ajustadas con toda la muestra

| curva | a | b |
|---|---:|---:|
| Platt (a + b·logit p) | 1.8867 | 1.0049 |
| cambio de prior (a + logit p) | 1.8713 | 1.0000 |

| p de ps2 | Platt (a + b·logit p) | cambio de prior (a + logit p) |
|---:|---:|---:|
| 0.0005 | 0.0032 | 0.0032 |
| 0.001 | 0.0063 | 0.0065 |
| 0.005 | 0.0313 | 0.0316 |
| 0.01 | 0.0612 | 0.0616 |
| 0.02 | 0.1167 | 0.1171 |
| 0.05 | 0.2550 | 0.2548 |
| 0.1 | 0.4204 | 0.4192 |
| 0.2 | 0.6210 | 0.6189 |
| 0.5 | 0.8684 | 0.8666 |
| 0.9 | 0.9836 | 0.9832 |

## 3. Efecto sobre los 3,146,180 pares GRAY de `cv2.9` (`pair_decisions.p_same`)

| probabilidad | Σ p (duplicados esperados) | p media | p ≥ 0.5 |
|---|---:|---:|---:|
| ps2 (guardado) | 214,782 | 0.0683 | 1,925 |
| Platt (a + b·logit p) | 767,659 | 0.2440 | 572,087 |
| cambio de prior (a + logit p) | 766,814 | 0.2437 | 572,075 |
