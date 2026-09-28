# Acuerdo de las etiquetas de confianza (CLAUDE / HUMAN)

- Generado: 2026-09-28 10:43 · BD `mse_dev` · build `cv2.8` · scorer `ps2`
- scorer `ps2` (opción); umbrales `psb-v2` ACCEPT p ≥ 0.5, REJECT p < 0.005 (registrados por el build `cv2.8`).
- Comando:`py scripts/label_agreement_report.py --build cv2.8 --scorer-version ps2 --out docs/evidencia/etiquetas-claude/acuerdo-cv2.8.md`
- Filas de `pair_labels` de confianza: 3,039 (HUMAN 0, CLAUDE 3,039); pares distintos: HUMAN 0, CLAUDE 3,039
- Por anotador: CLAUDE/`claude-fable-5.1` 1,954; CLAUDE/`claude-opus-5.5` 1,085
- Cada par cuenta una vez por fuente (su etiqueta más reciente). UNSURE nunca cuenta como acuerdo ni desacuerdo binario.

## 1. Distribución de etiquetas por cola

### HUMAN (0 pares)

Sin etiquetas HUMAN.

### CLAUDE (3,039 pares)

| origen | SAME | VARIANT | DIFFERENT | UNSURE | total |
|---|---:|---:|---:|---:|---:|
| `candidate_pairs:gray` | 51 | 15 | 324 | 10 | 400 |
| `candidate_pairs:random` | 2 | 1 | 94 | 3 | 100 |
| `clusters_v2:intra` | 51 | 20 | 25 | 3 | 99 |
| `pair_decisions:winner_neighbor` | 38 | 21 | 233 | 9 | 301 |
| `recobrado:clave` | 0 | 0 | 2 | 0 | 2 |
| `recobrado:foto` | 11 | 10 | 20 | 4 | 45 |
| `recobrado:manual` | 0 | 1 | 0 | 3 | 4 |
| `recobrado:titulo` | 2 | 1 | 2 | 1 | 6 |
| `rule:low_signal` | 4 | 0 | 94 | 2 | 100 |
| `rule:price_gap` | 24 | 6 | 53 | 17 | 100 |
| `rule:visual_high` | 74 | 13 | 10 | 3 | 100 |
| `rule:visual_title` | 31 | 12 | 56 | 1 | 100 |
| `sobreparticion:accept_fuera` | 62 | 8 | 33 | 1 | 104 |
| `sobreparticion:control_different` | 0 | 1 | 69 | 0 | 70 |
| `sobreparticion:cribado_same` | 93 | 4 | 12 | 3 | 112 |
| `sobreparticion:cribado_unsure` | 6 | 3 | 22 | 4 | 35 |
| `sobreparticion:cribado_variant` | 11 | 27 | 21 | 2 | 61 |
| `sobreparticion:top_visual` | 0 | 0 | 1 | 0 | 1 |
| `verif:text` | 3 | 4 | 116 | 23 | 146 |
| `verif:top` | 2 | 8 | 1,115 | 28 | 1,153 |
| **total** | 465 | 155 | 2,302 | 117 | 3,039 |

Por confianza declarada (`[conf=…]` en `notes`):

| etiqueta | alta | media | baja | total |
|---|---:|---:|---:|---:|
| SAME | 310 | 151 | 4 | 465 |
| VARIANT | 42 | 94 | 19 | 155 |
| DIFFERENT | 1,942 | 341 | 19 | 2,302 |
| UNSURE | 27 | 80 | 10 | 117 |
| **total** | 2,321 | 666 | 52 | 3,039 |

Las colas `gray` y `winners` están sesgadas hacia pares difíciles; solo `candidate_pairs:random` estima tasas del universo de pares candidatos (D-115, D-123).

## 2. Acuerdo con el juez (`pair_judgments`)

Regla: el veredicto más reciente del par entre los de confianza ≥ 0.7 (cualquier modelo); SAME/VARIANT → positivo, DIFFERENT_MODEL/DIFFERENT → negativo.

### HUMAN: 0 de 0 pares tienen veredicto ≥ 0.7

### CLAUDE: 1 de 3,039 pares tienen veredicto ≥ 0.7

| etiqueta \ juez | SAME | VARIANT | DIFFERENT_MODEL | DIFFERENT | total |
|---|---:|---:|---:|---:|---:|
| SAME | 0 | 0 | 1 | 0 | 1 |
| VARIANT | 0 | 0 | 0 | 0 | 0 |
| DIFFERENT | 0 | 0 | 0 | 0 | 0 |
| UNSURE | 0 | 0 | 0 | 0 | 0 |
| **total** | 0 | 0 | 1 | 0 | 1 |

- total: **0/1 = 0.0 %** de acuerdo binario (ambos positivos 0, ambos negativos 0; etiqueta positiva y el otro negativo 1; etiqueta negativa y el otro positivo 0).
- `qwen3:8b (pj-v2)`: **0/1 = 0.0 %** de acuerdo binario (ambos positivos 0, ambos negativos 0; etiqueta positiva y el otro negativo 1; etiqueta negativa y el otro positivo 0).

## 3. Acuerdo con el scorer (`pair_scores`, `ps2`)

- scorer `ps2` (opción); umbrales `psb-v2` ACCEPT p ≥ 0.5, REJECT p < 0.005 (registrados por el build `cv2.8`).

Filas de `ps2` calculadas sobre el build de pares vigente (rv2.3). Bandas del scorer (`psb-v2`): REJECT p < 0.005, ACCEPT p ≥ 0.5, el resto GRAY.

### HUMAN: 0 de 0 pares con puntuación

### CLAUDE: 2,728 de 3,039 pares con puntuación

| etiqueta \ banda | REJECT | GRAY | ACCEPT | sin puntuación | total |
|---|---:|---:|---:|---:|---:|
| SAME | 17 | 315 | 118 | 15 | 465 |
| VARIANT | 12 | 111 | 16 | 16 | 155 |
| DIFFERENT | 1,248 | 777 | 11 | 266 | 2,302 |
| UNSURE | 53 | 48 | 2 | 14 | 117 |
| **total** | 1,330 | 1,251 | 147 | 311 | 3,039 |

- bandas decididas (ACCEPT = positivo, REJECT = negativo): **1382/1422 = 97.2 %** de acuerdo binario (ambos positivos 134, ambos negativos 1248; etiqueta positiva y el otro negativo 29; etiqueta negativa y el otro positivo 11).
- `p_same` medio por etiqueta: SAME 0.331 (n=450); VARIANT 0.175 (n=139); DIFFERENT 0.025 (n=2036); UNSURE 0.044 (n=103).

## 4. Acuerdo con `pair_decisions` del build `cv2.8`

`band` = decisión final del build; `band_initial` = la de las señales (antes de etiquetas, juez y scorer). Un par decidido por la propia etiqueta (`band_source` HUMAN/CLAUDE) se aparta: compararlo sería circular.

### HUMAN: 0 pares; 0 con decisión en el build; 0 decididos por una etiqueta (apartados)

### CLAUDE: 3,039 pares; 3,029 con decisión en el build; 2,551 decididos por una etiqueta (apartados)

Banda final:

| etiqueta \ band | ACCEPT | REJECT | GRAY | SAME_SUPPLIER | sin decisión | total |
|---|---:|---:|---:|---:|---:|---:|
| SAME | 61 | 26 | 82 | 0 | 2 | 171 |
| VARIANT | 7 | 10 | 21 | 0 | 4 | 42 |
| DIFFERENT | 33 | 28 | 93 | 0 | 4 | 158 |
| UNSURE | 6 | 87 | 24 | 0 | 0 | 117 |
| **total** | 107 | 151 | 220 | 0 | 10 | 488 |

- banda final decidida (ACCEPT = positivo, REJECT = negativo): **96/165 = 58.2 %** de acuerdo binario (ambos positivos 68, ambos negativos 28; etiqueta positiva y el otro negativo 36; etiqueta negativa y el otro positivo 33).

Banda de las señales (`band_initial`, todos los pares con decisión):

| etiqueta \ band_initial | ACCEPT | REJECT | GRAY | SAME_SUPPLIER | sin decisión | total |
|---|---:|---:|---:|---:|---:|---:|
| SAME | 223 | 46 | 194 | 0 | 2 | 465 |
| VARIANT | 46 | 33 | 72 | 0 | 4 | 155 |
| DIFFERENT | 106 | 1,568 | 624 | 0 | 4 | 2,302 |
| UNSURE | 6 | 81 | 30 | 0 | 0 | 117 |
| **total** | 381 | 1,728 | 920 | 0 | 10 | 3,039 |

## 5. HUMAN frente a CLAUDE

Ningún par tiene a la vez etiqueta HUMAN y CLAUDE (3,039 CLAUDE, 0 HUMAN): no se mide.
