# Acuerdo de las etiquetas de confianza (CLAUDE / HUMAN)

- Generado: 2026-09-25 08:05 · BD `mse_dev` · build `cv2.3` · scorer `ps1`
- Comando:`py scripts/label_agreement_report.py --out docs/evidencia/etiquetas-claude/acuerdo-0-etiquetas.md`
- Filas de `pair_labels` de confianza: 0 (HUMAN 0, CLAUDE 0); pares distintos: HUMAN 0, CLAUDE 0
- Cada par cuenta una vez por fuente (su etiqueta más reciente). UNSURE nunca cuenta como acuerdo ni desacuerdo binario.

**No hay etiquetas HUMAN ni CLAUDE en `pair_labels`: no hay nada que medir.** Las secciones siguen vacías a propósito.

## 1. Distribución de etiquetas por cola

### HUMAN (0 pares)

Sin etiquetas HUMAN.

### CLAUDE (0 pares)

Sin etiquetas CLAUDE.

Las colas `gray` y `winners` están sesgadas hacia pares difíciles; solo `candidate_pairs:random` estima tasas del universo de pares candidatos (D-115, D-123).

## 2. Acuerdo con el juez (`pair_judgments`)

Regla: el veredicto más reciente del par entre los de confianza ≥ 0.7 (cualquier modelo); SAME/VARIANT → positivo, DIFFERENT_MODEL/DIFFERENT → negativo.

### HUMAN: 0 de 0 pares tienen veredicto ≥ 0.7

### CLAUDE: 0 de 0 pares tienen veredicto ≥ 0.7

## 3. Acuerdo con el scorer (`pair_scores`, `ps1`)

Filas de `ps1` calculadas sobre el build de pares vigente (rv2.1). Bandas del clusterizador (`SCORER_V1`): REJECT p < 0.00378, ACCEPT p ≥ 0.9, el resto GRAY.

### HUMAN: 0 de 0 pares con puntuación

### CLAUDE: 0 de 0 pares con puntuación

## 4. Acuerdo con `pair_decisions` del build `cv2.3`

`band` = decisión final del build; `band_initial` = la de las señales (antes de etiquetas, juez y scorer). Un par decidido por la propia etiqueta (`band_source` HUMAN/CLAUDE) se aparta: compararlo sería circular.

### HUMAN: 0 pares; 0 con decisión en el build; 0 decididos por una etiqueta (apartados)

### CLAUDE: 0 pares; 0 con decisión en el build; 0 decididos por una etiqueta (apartados)

## 5. HUMAN frente a CLAUDE

Ningún par tiene a la vez etiqueta HUMAN y CLAUDE (0 CLAUDE, 0 HUMAN): no se mide.
