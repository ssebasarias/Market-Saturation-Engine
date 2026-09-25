# Acuerdo de las etiquetas de confianza (CLAUDE / HUMAN)

- Generado: 2026-09-25 08:23 · BD `mse_dev` · build `cv2.3` · scorer `ps1`
- Comando:`py scripts/label_agreement_report.py --out docs/evidencia/etiquetas-claude/acuerdo-b01.md`
- Filas de `pair_labels` de confianza: 300 (HUMAN 0, CLAUDE 300); pares distintos: HUMAN 0, CLAUDE 300
- Por anotador: CLAUDE/`claude-fable-5.1` 300
- Cada par cuenta una vez por fuente (su etiqueta más reciente). UNSURE nunca cuenta como acuerdo ni desacuerdo binario.

## 1. Distribución de etiquetas por cola

### HUMAN (0 pares)

Sin etiquetas HUMAN.

### CLAUDE (300 pares)

| origen | SAME | VARIANT | DIFFERENT | UNSURE | total |
|---|---:|---:|---:|---:|---:|
| `candidate_pairs:gray` | 6 | 2 | 91 | 1 | 100 |
| `candidate_pairs:random` | 2 | 1 | 94 | 3 | 100 |
| `clusters_v2:intra` | 9 | 8 | 7 | 1 | 25 |
| `pair_decisions:winner_neighbor` | 7 | 1 | 65 | 2 | 75 |
| **total** | 24 | 12 | 257 | 7 | 300 |

Por confianza declarada (`[conf=…]` en `notes`):

| etiqueta | alta | media | baja | total |
|---|---:|---:|---:|---:|
| SAME | 17 | 7 | 0 | 24 |
| VARIANT | 7 | 5 | 0 | 12 |
| DIFFERENT | 224 | 31 | 2 | 257 |
| UNSURE | 0 | 6 | 1 | 7 |
| **total** | 248 | 49 | 3 | 300 |

Las colas `gray` y `winners` están sesgadas hacia pares difíciles; solo `candidate_pairs:random` estima tasas del universo de pares candidatos (D-115, D-123).

## 2. Acuerdo con el juez (`pair_judgments`)

Regla: el veredicto más reciente del par entre los de confianza ≥ 0.7 (cualquier modelo); SAME/VARIANT → positivo, DIFFERENT_MODEL/DIFFERENT → negativo.

### HUMAN: 0 de 0 pares tienen veredicto ≥ 0.7

### CLAUDE: 0 de 300 pares tienen veredicto ≥ 0.7

## 3. Acuerdo con el scorer (`pair_scores`, `ps1`)

Filas de `ps1` calculadas sobre el build de pares vigente (rv2.1). Bandas del clusterizador (`SCORER_V1`): REJECT p < 0.00378, ACCEPT p ≥ 0.9, el resto GRAY.

### HUMAN: 0 de 0 pares con puntuación

### CLAUDE: 300 de 300 pares con puntuación

| etiqueta \ banda | REJECT | GRAY | ACCEPT | sin puntuación | total |
|---|---:|---:|---:|---:|---:|
| SAME | 0 | 20 | 4 | 0 | 24 |
| VARIANT | 0 | 11 | 1 | 0 | 12 |
| DIFFERENT | 118 | 139 | 0 | 0 | 257 |
| UNSURE | 2 | 5 | 0 | 0 | 7 |
| **total** | 120 | 175 | 5 | 0 | 300 |

- bandas decididas (ACCEPT = positivo, REJECT = negativo): **123/123 = 100.0 %** de acuerdo binario (ambos positivos 5, ambos negativos 118; etiqueta positiva y el otro negativo 0; etiqueta negativa y el otro positivo 0).
- `p_same` medio por etiqueta: SAME 0.238 (n=24); VARIANT 0.239 (n=12); DIFFERENT 0.016 (n=257); UNSURE 0.067 (n=7).

## 4. Acuerdo con `pair_decisions` del build `cv2.3`

`band` = decisión final del build; `band_initial` = la de las señales (antes de etiquetas, juez y scorer). Un par decidido por la propia etiqueta (`band_source` HUMAN/CLAUDE) se aparta: compararlo sería circular.

### HUMAN: 0 pares; 0 con decisión en el build; 0 decididos por una etiqueta (apartados)

### CLAUDE: 300 pares; 300 con decisión en el build; 0 decididos por una etiqueta (apartados)

Banda final:

| etiqueta \ band | ACCEPT | REJECT | GRAY | SAME_SUPPLIER | sin decisión | total |
|---|---:|---:|---:|---:|---:|---:|
| SAME | 9 | 0 | 15 | 0 | 0 | 24 |
| VARIANT | 9 | 0 | 3 | 0 | 0 | 12 |
| DIFFERENT | 9 | 126 | 122 | 0 | 0 | 257 |
| UNSURE | 1 | 2 | 4 | 0 | 0 | 7 |
| **total** | 28 | 128 | 144 | 0 | 0 | 300 |

- banda final decidida (ACCEPT = positivo, REJECT = negativo): **144/153 = 94.1 %** de acuerdo binario (ambos positivos 18, ambos negativos 126; etiqueta positiva y el otro negativo 0; etiqueta negativa y el otro positivo 9).

Banda de las señales (`band_initial`, todos los pares con decisión):

| etiqueta \ band_initial | ACCEPT | REJECT | GRAY | SAME_SUPPLIER | sin decisión | total |
|---|---:|---:|---:|---:|---:|---:|
| SAME | 9 | 0 | 15 | 0 | 0 | 24 |
| VARIANT | 9 | 0 | 3 | 0 | 0 | 12 |
| DIFFERENT | 9 | 69 | 179 | 0 | 0 | 257 |
| UNSURE | 1 | 1 | 5 | 0 | 0 | 7 |
| **total** | 28 | 70 | 202 | 0 | 0 | 300 |

## 5. HUMAN frente a CLAUDE

Ningún par tiene a la vez etiqueta HUMAN y CLAUDE (300 CLAUDE, 0 HUMAN): no se mide.
