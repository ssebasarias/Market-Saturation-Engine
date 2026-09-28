# Impacto de `bands-v4` en `cv2.7` (sin reconstruir el build)

- Generado: 2026-09-27 22:59 por `py scripts/analysis/bands_v4_impacto.py report --build cv2.7` sobre la foto de solo lectura de 2026-09-27T22:41:14 (`snapshot`, `raw_data/bands-v4/cv2.7/`, fuera de git).
- Universo: 167,740 productos, 116,310 clústeres PRODUCT; fotos principales marcador hoy: 1,303. `winners_v2`: {'clusters': 116310, 'candidates': 49802, 'deliverables': 22710}.
- Juez: solo la caché vigente (`pair_judgments` de confianza, `qwen3:8b` · `pj-v2`, con `input_hash` al día): {'rows_total': 1194, 'rows_on_pairs': 67, 'n_checked': 67, 'n_fresh': 2, 'n_stale': 65, 'n_no_hash': 0, 'n_product_missing': 0, 'trusted_pairs': 1}. El juez en vivo de un build nuevo (60 min ≈ 346 pares) no se simula.

## 1. Pares que cambian de banda

Control: las reglas de `bands-v3` recalculadas hoy dan el motivo guardado en 241,320 de 241,321 pares (100.00%); las diferencias vienen de fotos marcador, precios o títulos que cambiaron después del build:

| motivo guardado | `PHASH` | `PRICE_GAP` | `VISUAL_TITLE` |
|---|---:|---:|---:|
| `PRICE_GAP` | 0 | 5,084 | 0 |
| `VISUAL_TITLE` | 1 | 0 | 236,236 |

Con `bands-v4` (reglas; después caché del juez y `ps2 · psb-v2` con el `p_same` guardado sobre lo que queda GRAY):

| motivo en cv2.7 | motivo reglas v4 | banda final v4 | motivo final v4 | pares | % del motivo |
|---|---:|---:|---:|---:|---:|
| `PRICE_GAP` | `PRICE_GAP` | REJECT | `PRICE_GAP` | 2,680 | 52.7% |
| `PRICE_GAP` | `GRAY_SAME_PHOTO_PRICE` | GRAY | `GRAY_SAME_PHOTO_PRICE` | 2,310 | 45.4% |
| `PRICE_GAP` | `GRAY_SAME_PHOTO_PRICE` | REJECT | `SCORER_REJECT` | 94 | 1.8% |
| `VISUAL_TITLE` | `GRAY_VISUAL_TITLE` | GRAY | `GRAY_VISUAL_TITLE` | 200,821 | 85.0% |
| `VISUAL_TITLE` | `GRAY_GENERIC_TITLE` | GRAY | `GRAY_GENERIC_TITLE` | 11,052 | 4.7% |
| `VISUAL_TITLE` | `GRAY_VISUAL_TITLE` | REJECT | `SCORER_REJECT` | 9,940 | 4.2% |
| `VISUAL_TITLE` | `GRAY_VISUAL_TITLE` | ACCEPT | `SCORER_ACCEPT` | 6,959 | 2.9% |
| `VISUAL_TITLE` | `VISUAL_JACCARD` | ACCEPT | `VISUAL_JACCARD` | 6,932 | 2.9% |
| `VISUAL_TITLE` | `GRAY_TITLE_LOW_VISUAL` | GRAY | `GRAY_TITLE_LOW_VISUAL` | 433 | 0.2% |
| `VISUAL_TITLE` | `GRAY_GENERIC_TITLE` | REJECT | `SCORER_REJECT` | 57 | 0.0% |
| `VISUAL_TITLE` | `GRAY_GENERIC_TITLE` | ACCEPT | `SCORER_ACCEPT` | 23 | 0.0% |
| `VISUAL_TITLE` | `GRAY_PLACEHOLDER_PHOTO` | GRAY | `GRAY_PLACEHOLDER_PHOTO` | 17 | 0.0% |
| `VISUAL_TITLE` | `GRAY_TITLE_LOW_VISUAL` | REJECT | `SCORER_REJECT` | 1 | 0.0% |
| `VISUAL_TITLE` | `GRAY_VISUAL_TITLE` | REJECT | `JUDGE_DIFFERENT` | 1 | 0.0% |
| `VISUAL_TITLE` | `PHASH` | ACCEPT | `PHASH` | 1 | 0.0% |

Scorer sobre los GRAY de `bands-v4`: {'gray_before': 231707, 'gray_with_score': 231707, 'accept': 6982, 'reject': 10092, 'gray_after': 214633, 'gray_without_score': 0, 'accept_blocked': 89}; veredictos de la caché aplicados: 1.

## 2. Partición

Control: el average-linkage repetido con las 1,004,094 aristas y vetos guardados de `cv2.7` (NO reproduce la partición publicada; nodos en clústeres que no casan 1:1: 147; 7 s).

`bands-v4`: se quitan 222,322 aristas `VISUAL_TITLE` (quedan 13,915 de esos pares como ACCEPT por otra vía); partición repetida en 3 s.

- Clústeres PRODUCT: `bands-v3` 116,312 → `bands-v4` 128,000 (+11,688); multi-miembro 27,371 → 24,718; con ≥ 2 identidades 21,028 → 17,397.
- Clústeres de `bands-v3` que `bands-v4` parte: 11,844 (en 29,713 piezas); clústeres de `bands-v4` que juntan piezas de dos de `bands-v3` (average-linkage con otro orden): 5,180.
- Productos que cambian de compañía (su clúster v4 no es su clúster v3): 40,962.

| identidades k (vendibles hoy) | clústeres `bands-v3` | clústeres `bands-v4` | diferencia |
|---|---:|---:|---:|
| 0 | 0 | 0 | 0 |
| 1 | 95,284 | 110,603 | 15,319 |
| 2 | 13,627 | 12,225 | -1,402 |
| 3 | 3,841 | 3,117 | -724 |
| 4 | 1,551 | 1,144 | -407 |
| 5 | 751 | 435 | -316 |
| ≥ 6 | 1,258 | 476 | -782 |

- Juez: de los 214,633 pares que `bands-v4` deja GRAY, 177,420 serían de clase «a» (entre dos clústeres, uno con ≤ 2 identidades; aproximado con la partición final) con fusionado mediano 0.878. La cola «a» de `cv2.7` ya tenía 2,204,077 pares y el juez en vivo resolvió 346 en 60 min: la cola nueva no cabe en el presupuesto y la deciden el scorer y el modelo de ganadores (q = `p_same`).

### 2.1 Co-agrupación de los pares etiquetados que `cv2.7` no usó (b05–b08, importados después del build)

Sin circularidad: esas 1,338 etiquetas se crearon después de que `cv2.7` leyera las suyas (1,262, a las 08:50 UTC del 26). «Juntos» = los dos listados quedan en el mismo clúster PRODUCT. Precisión = positivos / decididos entre los pares juntos; recobrado = positivos juntos / positivos.

| pares | decididos | positivos | `bands-v3`: precisión juntos | `bands-v3`: recobrado | `bands-v4`: precisión juntos | `bands-v4`: recobrado |
|---|---:|---:|---:|---:|---:|---:|
| todos (b05–b08) | 1,263 | 166 | 30/40 = 75.0 % [60–86] | 30/166 = 18.1 % | 19/21 = 90.5 % [71–97] | 19/166 = 11.4 % |
| `rule:visual_title` | 99 | 43 | 18/27 = 66.7 % [48–81] | 18/43 = 41.9 % | 1/1 = 100.0 % [21–100] | 1/43 = 2.3 % |
| `rule:price_gap` | 83 | 30 | — | 0/30 = 0.0 % | — | 0/30 = 0.0 % |
| `rule:visual_high` | 97 | 87 | 12/13 = 92.3 % [67–99] | 12/87 = 13.8 % | 18/20 = 90.0 % [70–97] | 18/87 = 20.7 % |
| `rule:low_signal` | 98 | 4 | — | 0/4 = 0.0 % | — | 0/4 = 0.0 % |
| b05 + b08 (verif top-100 / top-300) | 886 | 2 | — | 0/2 = 0.0 % | — | 0/2 = 0.0 % |

## 3. Candidatos y entregables de `cv2.7` que toca el cambio

| clústeres de cv2.7 | clústeres | candidatos | entregables | con k ≥ 3 (no candidatos) |
|---|---:|---:|---:|---:|
| partidos por `bands-v4` | 11,844 | 29 | 14 | 5,482 |
| con un par nuevo GRAY de `VISUAL_TITLE` | 22,309 | 141 | 91 | 6,544 |
| con un par nuevo GRAY de `PRICE_GAP` misma foto | 1,584 | 23 | 6 | 775 |

| clúster v3 candidato | k del clúster v3 | clústeres v3 | piezas v4 | piezas con k ≤ 2 | piezas con k = 1 |
|---|---:|---:|---:|---:|---:|
| no | 1 | 143 | 257 | 255 | 243 |
| no | 2 | 6,047 | 11,228 | 10,824 | 9,688 |
| no | 3 | 2,451 | 5,165 | 4,722 | 3,060 |
| no | ≥ 4 | 2,961 | 9,221 | 6,609 | 4,120 |
| sí | 1 | 28 | 53 | 53 | 53 |

Tiempo total del informe: 16 s.
