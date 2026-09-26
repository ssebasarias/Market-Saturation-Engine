# Acuerdo de las etiquetas de confianza (CLAUDE / HUMAN)

- Generado: 2026-09-25 21:28 · BD `mse_dev` · build `cv2.5` · scorer `ps2`
- Comando:`py scripts/label_agreement_report.py --build cv2.5 --scorer-version ps2 --out docs/evidencia/etiquetas-claude/acuerdo-cv2.5.md`
- Filas de `pair_labels` de confianza: 600 (HUMAN 0, CLAUDE 600); pares distintos: HUMAN 0, CLAUDE 600
- Por anotador: CLAUDE/`claude-fable-5.1` 600
- Cada par cuenta una vez por fuente (su etiqueta más reciente). UNSURE nunca cuenta como acuerdo ni desacuerdo binario.

## 1. Distribución de etiquetas por cola

### HUMAN (0 pares)

Sin etiquetas HUMAN.

### CLAUDE (600 pares)

| origen | SAME | VARIANT | DIFFERENT | UNSURE | total |
|---|---:|---:|---:|---:|---:|
| `candidate_pairs:gray` | 19 | 9 | 217 | 5 | 250 |
| `candidate_pairs:random` | 2 | 1 | 94 | 3 | 100 |
| `clusters_v2:intra` | 16 | 19 | 24 | 3 | 62 |
| `pair_decisions:winner_neighbor` | 18 | 11 | 151 | 8 | 188 |
| **total** | 55 | 40 | 486 | 19 | 600 |

Por confianza declarada (`[conf=…]` en `notes`):

| etiqueta | alta | media | baja | total |
|---|---:|---:|---:|---:|
| SAME | 37 | 18 | 0 | 55 |
| VARIANT | 23 | 17 | 0 | 40 |
| DIFFERENT | 423 | 61 | 2 | 486 |
| UNSURE | 1 | 17 | 1 | 19 |
| **total** | 484 | 113 | 3 | 600 |

Las colas `gray` y `winners` están sesgadas hacia pares difíciles; solo `candidate_pairs:random` estima tasas del universo de pares candidatos (D-115, D-123).

## 2. Acuerdo con el juez (`pair_judgments`)

Regla: el veredicto más reciente del par entre los de confianza ≥ 0.7 (cualquier modelo); SAME/VARIANT → positivo, DIFFERENT_MODEL/DIFFERENT → negativo.

### HUMAN: 0 de 0 pares tienen veredicto ≥ 0.7

### CLAUDE: 0 de 600 pares tienen veredicto ≥ 0.7

## 3. Acuerdo con el scorer (`pair_scores`, `ps2`)

Filas de `ps2` calculadas sobre el build de pares vigente (rv2.1). Bandas del clusterizador (`SCORER_V1`): REJECT p < 0.00378, ACCEPT p ≥ 0.9, el resto GRAY.

### HUMAN: 0 de 0 pares con puntuación

### CLAUDE: 429 de 600 pares con puntuación

| etiqueta \ banda | REJECT | GRAY | ACCEPT | sin puntuación | total |
|---|---:|---:|---:|---:|---:|
| SAME | 0 | 45 | 10 | 0 | 55 |
| VARIANT | 0 | 35 | 3 | 2 | 40 |
| DIFFERENT | 75 | 245 | 0 | 166 | 486 |
| UNSURE | 1 | 15 | 0 | 3 | 19 |
| **total** | 76 | 340 | 13 | 171 | 600 |

- bandas decididas (ACCEPT = positivo, REJECT = negativo): **88/88 = 100.0 %** de acuerdo binario (ambos positivos 13, ambos negativos 75; etiqueta positiva y el otro negativo 0; etiqueta negativa y el otro positivo 0).
- `p_same` medio por etiqueta: SAME 0.266 (n=55); VARIANT 0.190 (n=38); DIFFERENT 0.022 (n=320); UNSURE 0.033 (n=16).

## 4. Acuerdo con `pair_decisions` del build `cv2.5`

`band` = decisión final del build; `band_initial` = la de las señales (antes de etiquetas, juez y scorer). Un par decidido por la propia etiqueta (`band_source` HUMAN/CLAUDE) se aparta: compararlo sería circular.

### HUMAN: 0 pares; 0 con decisión en el build; 0 decididos por una etiqueta (apartados)

### CLAUDE: 600 pares; 600 con decisión en el build; 581 decididos por una etiqueta (apartados)

Banda final:

| etiqueta \ band | ACCEPT | REJECT | GRAY | SAME_SUPPLIER | sin decisión | total |
|---|---:|---:|---:|---:|---:|---:|
| SAME | 0 | 0 | 0 | 0 | 0 | 0 |
| VARIANT | 0 | 0 | 0 | 0 | 0 | 0 |
| DIFFERENT | 0 | 0 | 0 | 0 | 0 | 0 |
| UNSURE | 2 | 6 | 11 | 0 | 0 | 19 |
| **total** | 2 | 6 | 11 | 0 | 0 | 19 |

- banda final decidida (ACCEPT = positivo, REJECT = negativo): 0 pares con los dos lados decididos.

Banda de las señales (`band_initial`, todos los pares con decisión):

| etiqueta \ band_initial | ACCEPT | REJECT | GRAY | SAME_SUPPLIER | sin decisión | total |
|---|---:|---:|---:|---:|---:|---:|
| SAME | 22 | 0 | 33 | 0 | 0 | 55 |
| VARIANT | 11 | 2 | 27 | 0 | 0 | 40 |
| DIFFERENT | 6 | 219 | 261 | 0 | 0 | 486 |
| UNSURE | 2 | 4 | 13 | 0 | 0 | 19 |
| **total** | 41 | 225 | 334 | 0 | 0 | 600 |

## 5. HUMAN frente a CLAUDE

Ningún par tiene a la vez etiqueta HUMAN y CLAUDE (600 CLAUDE, 0 HUMAN): no se mide.
