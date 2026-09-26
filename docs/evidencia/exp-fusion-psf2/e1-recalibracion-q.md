# Recalibración de `p_same` de `ps2` para la `q` de ganadores (`cv2.5`)

- Generado: 2026-09-26 00:27 · rama `exp/fusion-psf2` · commit `d3547da` · solo lectura
- Comando: `py scripts/exp/q_recalibration.py --build cv2.5 --pairs-csv docs/evidencia/exp-fusion-psf2/e1-pares-oof.csv --out docs/evidencia/exp-fusion-psf2/e1-recalibracion-q.md --json-out docs/evidencia/exp-fusion-psf2/e1-recalibracion-q.json`
- Muestra: 379 pares etiquetados de las colas `gray` + `random` con `p_same` fuera de fold (68 positivos); pesos por estrato: visual [0.80, 0.95) = 1,965,873 pares candidatos entre proveedores, resto = 5,621,425. Tasa ponderada de positivos: 0.0679.

## 1. Calibración fuera de fold (5 folds agrupados; métricas ponderadas por estrato)

| probabilidad | ECE ponderado | log-loss ponderada | p media ponderada | tasa ponderada |
|---|---:|---:|---:|---:|
| ps2 (sin recalibrar) | 0.0460 | 0.1915 | 0.0218 | 0.0679 |
| Platt (a + b·logit p) | 0.0094 | 0.1506 | 0.0683 | 0.0679 |
| cambio de prior (a + logit p) | 0.0094 | 0.1491 | 0.0685 | 0.0679 |

## 2. Curvas ajustadas con toda la muestra

| curva | a | b |
|---|---:|---:|
| Platt (a + b·logit p) | 1.7134 | 0.9954 |
| cambio de prior (a + logit p) | 1.7286 | 1.0000 |

| p de ps2 | Platt (a + b·logit p) | cambio de prior (a + logit p) |
|---:|---:|---:|
| 0.0005 | 0.0029 | 0.0028 |
| 0.001 | 0.0057 | 0.0056 |
| 0.005 | 0.0278 | 0.0275 |
| 0.01 | 0.0541 | 0.0538 |
| 0.02 | 0.1033 | 0.1031 |
| 0.05 | 0.2284 | 0.2287 |
| 0.1 | 0.3837 | 0.3849 |
| 0.2 | 0.5826 | 0.5848 |
| 0.5 | 0.8473 | 0.8492 |
| 0.9 | 0.9802 | 0.9807 |

## 3. Efecto sobre los 842,129 pares GRAY de `cv2.5` (`pair_decisions.p_same`)

| probabilidad | Σ p (duplicados esperados) | p media | p ≥ 0.5 |
|---|---:|---:|---:|
| ps2 (guardado) | 51,937 | 0.0617 | 0 |
| Platt (a + b·logit p) | 174,907 | 0.2077 | 124,012 |
| cambio de prior (a + logit p) | 175,178 | 0.2080 | 124,016 |
