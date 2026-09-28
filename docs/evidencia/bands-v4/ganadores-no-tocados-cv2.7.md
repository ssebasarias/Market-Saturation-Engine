# Clústeres no tocados por `bands-v4`: efecto del prior en `cv2.7` (muestra)

- Generado: 2026-09-27 23:25 por `py scripts/analysis/bands_v4_winners.py untouched --build cv2.7 --n 8000` (semilla 20260928) sobre las fotos de `raw_data/bands-v4/cv2.7/`.
- Población: 90,480 clústeres con k ≤ 2 con los mismos miembros en las dos particiones y sin ningún par que cambie; muestra al azar de 8,000. Prior `bands-v3`: 1.443 proveedores medios; `bands-v4`: 1.287.
- Control: la repetición A coincide con `winners_v2` de `cv2.7` (candidato sí/no) en 7,963 de 8,000; candidatos guardados en la muestra 4,362, en A 4,399.

| escenario | candidatos en la muestra | estimado en la población [Wilson] |
|---|---:|---:|
| A: `bands-v3` (partición y prior v3) | 4,399 | 4399 → 49,753 [48,764–50,737] |
| B: `bands-v4` (partición y prior v4) | 4,550 | 4550 → 51,460 [50,476–52,439] |
| C: partición v4 con el prior v3 | 4,439 | 4439 → 50,205 [49,218–51,188] |

| cambio A → B | clústeres de la muestra | estimado en la población [Wilson] | de ellos entregables (muestra) |
|---|---:|---:|---:|
| nuevos candidatos | 153 | 153 → 1,730 [1,479–2,024] | 79 |
| candidatos que se pierden | 2 | 2 → 23 [6–82] | 1 |
| solo por el prior (C → B nuevos) | 111 | 111 → 1,255 [1,044–1,509] | — |
| solo por los vecinos (A → C nuevos) | 87 | 87 → 984 [799–1,212] | — |

`p_low` medio en la muestra: A 0.661, B 0.677 (diferencia media +0.016; mediana +0.004).

## Solo la parte `PRICE_GAP` de `bands-v4` (partición y prior de `bands-v3`)

Clústeres con k ≤ 2 que tocan los 2,404 pares `PRICE_GAP` que dejan de ser REJECT de regla: 931. Candidatos 97 → 79; entregables 37 → 32. (Sin la parte `VISUAL_TITLE`, la partición y el prior no cambian.)

Tiempo: 239 s.
