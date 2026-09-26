# Acuerdo de las etiquetas de confianza (CLAUDE / HUMAN)

- Generado: 2026-09-26 05:26 · BD `mse_dev` · build `cv2.7` · scorer `ps2`
- scorer `ps2` (opción); umbrales `psb-v2` ACCEPT p ≥ 0.5, REJECT p < 0.005 (registrados por el build `cv2.7`).
- Comando:`py scripts/label_agreement_report.py --build cv2.7 --scorer-version ps2 --out docs/evidencia/etiquetas-claude/acuerdo-cv2.7.md`
- Filas de `pair_labels` de confianza: 1,262 (HUMAN 0, CLAUDE 1,262); pares distintos: HUMAN 0, CLAUDE 1,262
- Por anotador: CLAUDE/`claude-fable-5.1` 1,262
- Cada par cuenta una vez por fuente (su etiqueta más reciente). UNSURE nunca cuenta como acuerdo ni desacuerdo binario.

## 1. Distribución de etiquetas por cola

### HUMAN (0 pares)

Sin etiquetas HUMAN.

### CLAUDE (1,262 pares)

| origen | SAME | VARIANT | DIFFERENT | UNSURE | total |
|---|---:|---:|---:|---:|---:|
| `candidate_pairs:gray` | 51 | 15 | 324 | 10 | 400 |
| `candidate_pairs:random` | 2 | 1 | 94 | 3 | 100 |
| `clusters_v2:intra` | 51 | 20 | 25 | 3 | 99 |
| `pair_decisions:winner_neighbor` | 38 | 21 | 233 | 9 | 301 |
| `verif:text` | 2 | 1 | 27 | 7 | 37 |
| `verif:top` | 2 | 8 | 307 | 8 | 325 |
| **total** | 146 | 66 | 1,010 | 40 | 1,262 |

Por confianza declarada (`[conf=…]` en `notes`):

| etiqueta | alta | media | baja | total |
|---|---:|---:|---:|---:|
| SAME | 96 | 50 | 0 | 146 |
| VARIANT | 30 | 30 | 6 | 66 |
| DIFFERENT | 884 | 124 | 2 | 1,010 |
| UNSURE | 12 | 26 | 2 | 40 |
| **total** | 1,022 | 230 | 10 | 1,262 |

Las colas `gray` y `winners` están sesgadas hacia pares difíciles; solo `candidate_pairs:random` estima tasas del universo de pares candidatos (D-115, D-123).

## 2. Acuerdo con el juez (`pair_judgments`)

Regla: el veredicto más reciente del par entre los de confianza ≥ 0.7 (cualquier modelo); SAME/VARIANT → positivo, DIFFERENT_MODEL/DIFFERENT → negativo.

### HUMAN: 0 de 0 pares tienen veredicto ≥ 0.7

### CLAUDE: 0 de 1,262 pares tienen veredicto ≥ 0.7

## 3. Acuerdo con el scorer (`pair_scores`, `ps2`)

- scorer `ps2` (opción); umbrales `psb-v2` ACCEPT p ≥ 0.5, REJECT p < 0.005 (registrados por el build `cv2.7`).

Filas de `ps2` calculadas sobre el build de pares vigente (rv2.2). Bandas del scorer (`psb-v2`): REJECT p < 0.005, ACCEPT p ≥ 0.5, el resto GRAY.

### HUMAN: 0 de 0 pares con puntuación

### CLAUDE: 1,060 de 1,262 pares con puntuación

| etiqueta \ banda | REJECT | GRAY | ACCEPT | sin puntuación | total |
|---|---:|---:|---:|---:|---:|
| SAME | 4 | 99 | 41 | 2 | 146 |
| VARIANT | 4 | 54 | 6 | 2 | 66 |
| DIFFERENT | 370 | 446 | 2 | 192 | 1,010 |
| UNSURE | 17 | 17 | 0 | 6 | 40 |
| **total** | 395 | 616 | 49 | 202 | 1,262 |

- bandas decididas (ACCEPT = positivo, REJECT = negativo): **417/427 = 97.7 %** de acuerdo binario (ambos positivos 47, ambos negativos 370; etiqueta positiva y el otro negativo 8; etiqueta negativa y el otro positivo 2).
- `p_same` medio por etiqueta: SAME 0.334 (n=144); VARIANT 0.149 (n=64); DIFFERENT 0.020 (n=818); UNSURE 0.017 (n=34).

## 4. Acuerdo con `pair_decisions` del build `cv2.7`

`band` = decisión final del build; `band_initial` = la de las señales (antes de etiquetas, juez y scorer). Un par decidido por la propia etiqueta (`band_source` HUMAN/CLAUDE) se aparta: compararlo sería circular.

### HUMAN: 0 pares; 0 con decisión en el build; 0 decididos por una etiqueta (apartados)

### CLAUDE: 1,262 pares; 1,262 con decisión en el build; 1,222 decididos por una etiqueta (apartados)

Banda final:

| etiqueta \ band | ACCEPT | REJECT | GRAY | SAME_SUPPLIER | sin decisión | total |
|---|---:|---:|---:|---:|---:|---:|
| SAME | 0 | 0 | 0 | 0 | 0 | 0 |
| VARIANT | 0 | 0 | 0 | 0 | 0 | 0 |
| DIFFERENT | 0 | 0 | 0 | 0 | 0 | 0 |
| UNSURE | 1 | 23 | 16 | 0 | 0 | 40 |
| **total** | 1 | 23 | 16 | 0 | 0 | 40 |

- banda final decidida (ACCEPT = positivo, REJECT = negativo): 0 pares con los dos lados decididos.

Banda de las señales (`band_initial`, todos los pares con decisión):

| etiqueta \ band_initial | ACCEPT | REJECT | GRAY | SAME_SUPPLIER | sin decisión | total |
|---|---:|---:|---:|---:|---:|---:|
| SAME | 63 | 5 | 78 | 0 | 0 | 146 |
| VARIANT | 14 | 7 | 45 | 0 | 0 | 66 |
| DIFFERENT | 9 | 524 | 477 | 0 | 0 | 1,010 |
| UNSURE | 1 | 20 | 19 | 0 | 0 | 40 |
| **total** | 87 | 556 | 619 | 0 | 0 | 1,262 |

## 5. HUMAN frente a CLAUDE

Ningún par tiene a la vez etiqueta HUMAN y CLAUDE (1,262 CLAUDE, 0 HUMAN): no se mide.
