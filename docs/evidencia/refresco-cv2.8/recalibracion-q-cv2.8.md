# Recalibración de `p_same` de `ps2` para la `q` de ganadores (`cv2.8`)

- Generado: 2026-09-28 08:25 · rama `desarrollo` · commit `efef532` · solo lectura
- Comando: `py scripts/exp/q_recalibration.py --build cv2.8 --pairs-csv docs/evidencia/exp-fusion-psf2/e1-pares-oof.csv --out docs/evidencia/refresco-cv2.8/recalibracion-q-cv2.8.md --json-out docs/evidencia/refresco-cv2.8/recalibracion-q-cv2.8.json`
- Muestra: 329 pares etiquetados de las colas `gray` + `random` con `p_same` fuera de fold (64 positivos); pesos por estrato: visual [0.80, 0.95) = 3,560,466 pares candidatos entre proveedores, resto = 9,756,935. Tasa ponderada de positivos: 0.0776.

## 1. Calibración fuera de fold (5 folds agrupados; métricas ponderadas por estrato)

| probabilidad | ECE ponderado | log-loss ponderada | p media ponderada | tasa ponderada |
|---|---:|---:|---:|---:|
| ps2 (sin recalibrar) | 0.0520 | 0.2075 | 0.0256 | 0.0776 |
| Platt (a + b·logit p) | 0.0184 | 0.1635 | 0.0767 | 0.0776 |
| cambio de prior (a + logit p) | 0.0142 | 0.1608 | 0.0767 | 0.0776 |

## 2. Curvas ajustadas con toda la muestra

| curva | a | b |
|---|---:|---:|
| Platt (a + b·logit p) | 1.7310 | 0.9958 |
| cambio de prior (a + logit p) | 1.7443 | 1.0000 |

| p de ps2 | Platt (a + b·logit p) | cambio de prior (a + logit p) |
|---:|---:|---:|
| 0.0005 | 0.0029 | 0.0029 |
| 0.001 | 0.0058 | 0.0057 |
| 0.005 | 0.0282 | 0.0279 |
| 0.01 | 0.0549 | 0.0546 |
| 0.02 | 0.1048 | 0.1046 |
| 0.05 | 0.2313 | 0.2315 |
| 0.1 | 0.3877 | 0.3887 |
| 0.2 | 0.5867 | 0.5886 |
| 0.5 | 0.8495 | 0.8512 |
| 0.9 | 0.9805 | 0.9810 |

## 3. Efecto sobre los 2,706,408 pares GRAY de `cv2.8` (`pair_decisions.p_same`)

| probabilidad | Σ p (duplicados esperados) | p media | p ≥ 0.5 |
|---|---:|---:|---:|
| ps2 (guardado) | 182,047 | 0.0673 | 1,642 |
| Platt (a + b·logit p) | 605,858 | 0.2239 | 483,136 |
| cambio de prior (a + logit p) | 606,580 | 0.2241 | 483,141 |
