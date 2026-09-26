# Acuerdo de las etiquetas de confianza (CLAUDE / HUMAN)

- Generado: 2026-09-25 23:07 · BD `mse_dev` · build `cv2.5` · scorer `ps2`
- scorer `ps2` (build_registry de `cv2.5`: clústeres); umbrales `psb-v2` ACCEPT p ≥ 0.5, REJECT p < 0.005 (config del código para `ps2`).
- Comando:`py scripts/label_agreement_report.py --build cv2.5 --out docs/evidencia/ingenieria-refresco-2/acuerdo-cv2.5-scorer-del-build.md`
- Filas de `pair_labels` de confianza: 900 (HUMAN 0, CLAUDE 900); pares distintos: HUMAN 0, CLAUDE 900
- Por anotador: CLAUDE/`claude-fable-5.1` 900
- Cada par cuenta una vez por fuente (su etiqueta más reciente). UNSURE nunca cuenta como acuerdo ni desacuerdo binario.

## 1. Distribución de etiquetas por cola

### HUMAN (0 pares)

Sin etiquetas HUMAN.

### CLAUDE (900 pares)

| origen | SAME | VARIANT | DIFFERENT | UNSURE | total |
|---|---:|---:|---:|---:|---:|
| `candidate_pairs:gray` | 51 | 15 | 324 | 10 | 400 |
| `candidate_pairs:random` | 2 | 1 | 94 | 3 | 100 |
| `clusters_v2:intra` | 51 | 20 | 25 | 3 | 99 |
| `pair_decisions:winner_neighbor` | 38 | 21 | 233 | 9 | 301 |
| **total** | 142 | 57 | 676 | 25 | 900 |

Por confianza declarada (`[conf=…]` en `notes`):

| etiqueta | alta | media | baja | total |
|---|---:|---:|---:|---:|
| SAME | 96 | 46 | 0 | 142 |
| VARIANT | 27 | 26 | 4 | 57 |
| DIFFERENT | 578 | 96 | 2 | 676 |
| UNSURE | 2 | 21 | 2 | 25 |
| **total** | 703 | 189 | 8 | 900 |

Las colas `gray` y `winners` están sesgadas hacia pares difíciles; solo `candidate_pairs:random` estima tasas del universo de pares candidatos (D-115, D-123).

## 2. Acuerdo con el juez (`pair_judgments`)

Regla: el veredicto más reciente del par entre los de confianza ≥ 0.7 (cualquier modelo); SAME/VARIANT → positivo, DIFFERENT_MODEL/DIFFERENT → negativo.

### HUMAN: 0 de 0 pares tienen veredicto ≥ 0.7

### CLAUDE: 0 de 900 pares tienen veredicto ≥ 0.7

## 3. Acuerdo con el scorer (`pair_scores`, `ps2`)

- scorer `ps2` (build_registry de `cv2.5`: clústeres); umbrales `psb-v2` ACCEPT p ≥ 0.5, REJECT p < 0.005 (config del código para `ps2`).

Filas de `ps2` calculadas sobre el build de pares vigente (rv2.1). Bandas del scorer (`psb-v2`): REJECT p < 0.005, ACCEPT p ≥ 0.5, el resto GRAY.

### HUMAN: 0 de 0 pares con puntuación

### CLAUDE: 729 de 900 pares con puntuación

| etiqueta \ banda | REJECT | GRAY | ACCEPT | sin puntuación | total |
|---|---:|---:|---:|---:|---:|
| SAME | 2 | 100 | 40 | 0 | 142 |
| VARIANT | 2 | 48 | 5 | 2 | 57 |
| DIFFERENT | 122 | 386 | 2 | 166 | 676 |
| UNSURE | 4 | 18 | 0 | 3 | 25 |
| **total** | 130 | 552 | 47 | 171 | 900 |

- bandas decididas (ACCEPT = positivo, REJECT = negativo): **167/173 = 96.5 %** de acuerdo binario (ambos positivos 45, ambos negativos 122; etiqueta positiva y el otro negativo 4; etiqueta negativa y el otro positivo 2).
- `p_same` medio por etiqueta: SAME 0.337 (n=142); VARIANT 0.162 (n=55); DIFFERENT 0.030 (n=510); UNSURE 0.033 (n=22).

## 4. Acuerdo con `pair_decisions` del build `cv2.5`

`band` = decisión final del build; `band_initial` = la de las señales (antes de etiquetas, juez y scorer). Un par decidido por la propia etiqueta (`band_source` HUMAN/CLAUDE) se aparta: compararlo sería circular.

### HUMAN: 0 pares; 0 con decisión en el build; 0 decididos por una etiqueta (apartados)

### CLAUDE: 900 pares; 832 con decisión en el build; 581 decididos por una etiqueta (apartados)

Banda final:

| etiqueta \ band | ACCEPT | REJECT | GRAY | SAME_SUPPLIER | sin decisión | total |
|---|---:|---:|---:|---:|---:|---:|
| SAME | 40 | 1 | 30 | 0 | 16 | 87 |
| VARIANT | 1 | 1 | 11 | 0 | 4 | 17 |
| DIFFERENT | 3 | 18 | 123 | 0 | 46 | 190 |
| UNSURE | 2 | 6 | 15 | 0 | 2 | 25 |
| **total** | 46 | 26 | 179 | 0 | 68 | 319 |

- banda final decidida (ACCEPT = positivo, REJECT = negativo): **59/64 = 92.2 %** de acuerdo binario (ambos positivos 41, ambos negativos 18; etiqueta positiva y el otro negativo 2; etiqueta negativa y el otro positivo 3).

Banda de las señales (`band_initial`, todos los pares con decisión):

| etiqueta \ band_initial | ACCEPT | REJECT | GRAY | SAME_SUPPLIER | sin decisión | total |
|---|---:|---:|---:|---:|---:|---:|
| SAME | 62 | 0 | 64 | 0 | 16 | 142 |
| VARIANT | 12 | 2 | 39 | 0 | 4 | 57 |
| DIFFERENT | 9 | 222 | 399 | 0 | 46 | 676 |
| UNSURE | 2 | 4 | 17 | 0 | 2 | 25 |
| **total** | 85 | 228 | 519 | 0 | 68 | 900 |

## 5. HUMAN frente a CLAUDE

Ningún par tiene a la vez etiqueta HUMAN y CLAUDE (900 CLAUDE, 0 HUMAN): no se mide.
