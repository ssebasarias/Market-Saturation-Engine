# Acuerdo de las etiquetas de confianza (CLAUDE / HUMAN)

- Generado: 2026-09-25 08:34 · BD `mse_dev` · build `cv2.3` · scorer `ps1`
- Comando:`py scripts/label_agreement_report.py --out docs/evidencia/etiquetas-claude/acuerdo-b01-b02.md`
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

## 3. Acuerdo con el scorer (`pair_scores`, `ps1`)

Filas de `ps1` calculadas sobre el build de pares vigente (rv2.1). Bandas del clusterizador (`SCORER_V1`): REJECT p < 0.00378, ACCEPT p ≥ 0.9, el resto GRAY.

### HUMAN: 0 de 0 pares con puntuación

### CLAUDE: 600 de 600 pares con puntuación

| etiqueta \ banda | REJECT | GRAY | ACCEPT | sin puntuación | total |
|---|---:|---:|---:|---:|---:|
| SAME | 0 | 46 | 9 | 0 | 55 |
| VARIANT | 1 | 38 | 1 | 0 | 40 |
| DIFFERENT | 178 | 308 | 0 | 0 | 486 |
| UNSURE | 3 | 16 | 0 | 0 | 19 |
| **total** | 182 | 408 | 10 | 0 | 600 |

- bandas decididas (ACCEPT = positivo, REJECT = negativo): **188/189 = 99.5 %** de acuerdo binario (ambos positivos 10, ambos negativos 178; etiqueta positiva y el otro negativo 1; etiqueta negativa y el otro positivo 0).
- `p_same` medio por etiqueta: SAME 0.227 (n=55); VARIANT 0.150 (n=40); DIFFERENT 0.017 (n=486); UNSURE 0.034 (n=19).

## 4. Acuerdo con `pair_decisions` del build `cv2.3`

`band` = decisión final del build; `band_initial` = la de las señales (antes de etiquetas, juez y scorer). Un par decidido por la propia etiqueta (`band_source` HUMAN/CLAUDE) se aparta: compararlo sería circular.

### HUMAN: 0 pares; 0 con decisión en el build; 0 decididos por una etiqueta (apartados)

### CLAUDE: 600 pares; 600 con decisión en el build; 0 decididos por una etiqueta (apartados)

Banda final:

| etiqueta \ band | ACCEPT | REJECT | GRAY | SAME_SUPPLIER | sin decisión | total |
|---|---:|---:|---:|---:|---:|---:|
| SAME | 22 | 0 | 33 | 0 | 0 | 55 |
| VARIANT | 18 | 1 | 21 | 0 | 0 | 40 |
| DIFFERENT | 20 | 186 | 280 | 0 | 0 | 486 |
| UNSURE | 3 | 3 | 13 | 0 | 0 | 19 |
| **total** | 63 | 190 | 347 | 0 | 0 | 600 |

- banda final decidida (ACCEPT = positivo, REJECT = negativo): **226/247 = 91.5 %** de acuerdo binario (ambos positivos 40, ambos negativos 186; etiqueta positiva y el otro negativo 1; etiqueta negativa y el otro positivo 20).

Banda de las señales (`band_initial`, todos los pares con decisión):

| etiqueta \ band_initial | ACCEPT | REJECT | GRAY | SAME_SUPPLIER | sin decisión | total |
|---|---:|---:|---:|---:|---:|---:|
| SAME | 21 | 0 | 34 | 0 | 0 | 55 |
| VARIANT | 18 | 0 | 22 | 0 | 0 | 40 |
| DIFFERENT | 20 | 85 | 381 | 0 | 0 | 486 |
| UNSURE | 3 | 2 | 14 | 0 | 0 | 19 |
| **total** | 62 | 87 | 451 | 0 | 0 | 600 |

## 5. HUMAN frente a CLAUDE

Ningún par tiene a la vez etiqueta HUMAN y CLAUDE (600 CLAUDE, 0 HUMAN): no se mide.
