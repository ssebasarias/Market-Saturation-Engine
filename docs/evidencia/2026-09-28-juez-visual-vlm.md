# Juez visual local `qwen2.5vl:7b`: ¿sirve para verificar vecinos sin gastar tokens de Claude? · 2026-09-28

- Actor: agente-vlm (Sonnet 5), rama `exp/vlm-judge` (worktree `../mse-wt-vlm`, base `desarrollo@dc0ae93`). Solo
  experimento: nada de código de producción tocado; BD no usada (todo lee etiquetas y fotos ya exportadas a disco).
- Modelo: `qwen2.5vl:7b` vía Ollama (`localhost:11434`, Q4_K_M, 8.3B), GPU RTX 4060 8 GB, un solo modelo cargado a
  la vez (verificado con `api/ps`/`nvidia-smi` antes de empezar; descargado con `keep_alive:0` al terminar).
- Código: [`scripts/exp/vlm_judge_eval.py`](../../scripts/exp/vlm_judge_eval.py). Datos crudos en
  [`juez-visual-vlm/`](juez-visual-vlm/): `dataset.csv` (356 pares con su split) y `preds-*.json`/`metrics-*.json`
  por configuración y split.

## Resumen

1. **Sí sirve como filtro previo, no como juez único.** Con el prompt ganador (`A`, dos imágenes, sin título) sobre
   el **30 % apartado** (n=89): exactitud binaria **77.5 % [68–85 %]**, precisión **74.2 % [62–83 %]**, recobrado
   del positivo **92.0 % [81–97 %]**, **4.4 s/par**.
2. **En el subconjunto que motivó el encargo** (los 26 pares SAME/VARIANT de la auditoría de recobrado — copias con
   **otra foto** del mismo artículo, `docs/evidencia/2026-09-28-auditoria-recobrado.md`, H-480…H-484), el juez
   visual las encuentra con **recobrado 80.8 % [62–91 %]** (21/26), exactitud binaria sobre los 50 pares no-UNSURE
   de ese conjunto 80.0 % [67–89 %].
3. **La confianza verbalizada no sirve** (el modelo casi siempre dice 0.8 o 0.9, acierte o no), pero la
   **confianza por token del `label`** (logprobs, H-282) sí separa aciertos de errores (media 0.65 en aciertos vs.
   0.55 en errores, train). Con ella se arma un **filtro seguro**: descartar (no mandar a Claude) solo lo que el
   juez dice `DIFFERENT` con confianza de token ≥ 0.6 ahorra **21.3 % de los pares del 30 % apartado** (25.8 % con
   umbral 0.5) al precio de perder **4.0 % de los positivos reales** (2/50); en el conjunto de auditoría (el caso
   real que importa) ahorra 24.0 % y pierde 3.8 % (1/26).
4. **Punto débil: los negativos difíciles (productos distintos pero visualmente parecidos).** Especificidad sobre
   negativos duros 33–41 % con el prompt ganador (dice `SAME` a la mitad o más de los productos-distintos-pero-
   parecidos de `VISUAL_HIGH`/`PRICE_GAP`); sube a 79–89 % con un prompt que añade el título, pero ese prompt pierde
   recobrado (57.6–84.6 % según split). Ningún prompt probado alcanza una precisión que permita usarlo como
   **juez final sin revisión**.
5. **Modo de imagen**: pasar las dos fotos principales como dos imágenes separadas dio más recobrado y más
   exactitud que componer una sola imagen con las galerías lado a lado (piloto de 50 pares: acc 66.0 % vs. 60.0 %,
   recobrado 70.0 % vs. 46.7 %); se usó el modo «dos imágenes» para todo lo demás.
6. **Tiempo estimado para el top-500** (retrieval `verif:nbr` de agente-verif-3, H-495…H-498, + juicio visual de
   este experimento): **≈ 3.7 horas de cómputo local** (≈ 61 min de consultas kNN + ≈ 160 min de juicio VLM sobre
   ≈ 2,200 pares candidatos), sin gastar tokens de Claude en el ≈ 20–25 % que el filtro descarta con seguridad.

## 1. Pregunta y contexto

La auditoría de recobrado (H-480…H-484) halló que ≈ 1/3 de los ganadores de `cv2.7` tiene una copia de otro
proveedor con el mismo artículo, casi siempre con **otra foto**, y que el coseno visual absoluto no la distingue
de un vecino que es otro producto (mediana 0.738 vs. 0.725). El puesto sí la distingue (la copia es el vecino
visual nº 1 de otra identidad en 9 de 11 ganadores con copia). El plan de rescate (D-460…D-463) propone mirar los
3 primeros vecinos por foto y por título de cada entregable — pero eso multiplica los pares que hay que revisar
(H-497: ≈ 210 consultas kNN solo para el top-20 «bien elegido»). La pregunta de este experimento: **¿puede
`qwen2.5vl:7b`, corriendo en la GPU local sin costo de tokens, decidir SAME/VARIANT/DIFFERENT sobre esos pares
con acierto suficiente para filtrar antes de mandarlos a Claude?**

## 2. Datos

Fuentes con verdad de referencia (etiquetas CLAUDE, Opus):

| fuente | pares no-UNSURE | SAME | VARIANT | DIFFERENT | rol |
|---|---:|---:|---:|---:|---|
| `auditoria-recobrado/pares-juzgados.csv` | 50 (+8 UNSURE) | 14 | 12 | 24 | conjunto **audit** (el caso real: «otra foto del mismo artículo»), **apartado por completo** de la selección de prompt/modo |
| `etiquetas-claude/batches/b06` (regla `PRICE_GAP`) | 280 | 59 | 18 | 203 | eval principal |
| `etiquetas-claude/batches/b07` (regla `VISUAL_HIGH`) | 97 | 74 | 13 | 10 | eval principal (negativos duros por construcción) |
| `etiquetas-claude/batches/b08` (cola `verif`) | 626 | 0 | 4 | 622 | eval principal (mayoría negativos fáciles) |

**Conjunto principal** (298 pares): todos los positivos disponibles de b06+b07+b08 (168 = 133 SAME + 35 VARIANT) +
130 negativos: los 10 `DIFFERENT` de `VISUAL_HIGH` (duros por construcción) + 60 `DIFFERENT` de b06 con mayor
`visual_cos` (duros) + 20 de b06 al azar (fáciles) + 20 de b08 con mayor `visual_cos` (duros) + 20 de b08 al azar
(fáciles) — 90 marcados `hard_neg`. Split estratificado por (fuente, etiqueta) con semilla fija (20260928): **train
209 / test 89 (70/30)**. Un piloto de 50 pares (18 SAME/12 VARIANT/20 DIFFERENT, del train) se usó solo para
elegir el modo de imagen.

**Conjunto `audit`**: los 58 pares de la auditoría de recobrado completos, con las fotos que ya estaban descargadas
en el scratchpad de la sesión de la auditoría (`main.jpg` de cada listado; sin galería en la mayoría). Se evaluó
**solo con la configuración ganadora** (elegida en train), nunca se usó para elegir prompt/modo — es la validación
independiente del escenario real.

Todas las imágenes ya existían en disco (`raw_data/label_cache/<pid>/{main,g1,g2}.jpg` para b06-b08;
`<scratchpad>/work/img/<pid>/main.jpg` para `audit`); ningún archivo nuevo se descargó de Dropi.

## 3. Método

`POST /api/generate` (`format` = esquema JSON `{label, confidence, reason}`, `temperature:0`, `logprobs:true,
top_logprobs:3`). Dos ejes probados:

- **Modo de imagen**: `two` (las dos fotos principales como `images:[main_a, main_b]`) vs. `composite` (una sola
  imagen: columna A a la izquierda con hasta 3 fotos de galería apiladas, columna B a la derecha, generada con
  Pillow). Comparados en el piloto de 50 pares con el prompt `B`.
- **Prompt** (los tres sobre el modo ganador `two`, texto completo en el script):
  - **A** — genérico corto (4 líneas de reglas SAME/VARIANT/DIFFERENT/UNSURE), sin título.
  - **B** — basado en `docs/evidencia/etiquetas-claude/protocolo-anotador.md`: marca/modelo distinto = DIFFERENT,
    combo vs. componente = DIFFERENT, variante de color/talla/pack/consumible = VARIANT, foto genérica = UNSURE
    (nunca DIFFERENT). Sin título.
  - **C** — prompt B + título A/B del listado.

La **confianza por token** se lee buscando, en el stream de `logprobs`, el primer token cuyo texto es el valor de
`label` inmediatamente después de la clave `"label":`, y tomando `exp(logprob)` de ese token (H-282; el campo
`format` no impide leer logprobs). La confianza **verbalizada** (`confidence` del JSON) se pidió igual pero no se
usó para nada porque no varía (ver §5.3).

## 4. Resultados

### 4.1 Piloto — modo de imagen (50 pares del train, prompt B)

| modo | exactitud | precisión | recobrado | espec. negativos duros (n=14) | s/par |
|---|---:|---:|---:|---:|---:|
| **two** (elegido) | 66.0 % [52–78] | 72.4 % [54–85] | 70.0 % [52–83] | 42.9 % [21–67] | 3.65 |
| composite | 60.0 % [46–72] | 77.8 % [55–91] | 46.7 % [30–64] | 71.4 % [45–88] | 2.38 |

`composite` es más preciso pero pierde más de la mitad del recobrado (probablemente por la resolución reducida al
comprimir dos productos en una imagen de 320 px por celda). Para un filtro que no debe perder copias, se prefirió
`two` (mayor recobrado y exactitud) pese a ser ~1.3 s/par más lento.

### 4.2 Comparación de prompts (train, 70 %, n=209, modo `two`)

| prompt | exactitud | precisión | recobrado | espec. negativos duros (n=63) | s/par |
|---|---:|---:|---:|---:|---:|
| **A** (elegido) | **73.2 % [67–79]** | 71.0 % [63–78] | **89.0 % [82–93]** | 33.3 % [23–46] | 4.37 |
| B (protocolo) | 69.9 % [63–76] | 70.4 % [62–77] | 80.5 % [72–87] | 36.5 % [26–49] | 3.74 |
| C (protocolo + título) | 67.9 % [61–74] | **80.0 % [70–87]** | 57.6 % [49–66] | **77.8 % [66–86]** | 3.86 |

Elegido por exactitud y F1 (A: 0.79, B: 0.75, C: 0.67): **prompt A**, el más simple. Añadir las reglas del
protocolo (B) no mejoró nada sobre el genérico; añadir el título (C) sube mucho la precisión y la especificidad en
negativos duros (porque el título desempata combo/componente y marca/modelo) pero cuesta un tercio del recobrado —
se reporta como alternativa «precisión primero» en la tabla de abajo, no como ganador.

### 4.3 Resultado final — 30 % apartado y conjunto `audit` (prompt A, modo `two`)

| conjunto | n (bin.) | exactitud | precisión | recobrado positivo | espec. neg. duros | s/par |
|---|---:|---|---|---|---|---:|
| **test (30 % apartado)** | 89 | 77.5 % [67.8–85.0] | 74.2 % [62.1–83.5] | **92.0 % [81.2–96.9]** | 40.7 % [24.5–59.3] (n=27) | 4.43 |
| **audit** (recobrado, «otra foto») | 50/58 | 80.0 % [67.0–88.8] | 80.8 % [62.1–91.5] | **80.8 % [62.1–91.5]** (n=26) | 79.2 % [59.5–90.8] (n=24) | 4.20 |

El recobrado del positivo en `audit` (80.8 %, 21/26) **es** el acierto en «otra foto del mismo artículo» que pedía
el encargo. Nótese que la especificidad en negativos duros es mucho mejor en `audit` (79.2 %) que en el conjunto
principal (40.7 %): los `DIFFERENT` de la auditoría (otros productos que aparecieron en el kNN visual de un
ganador) resultan más fáciles de descartar para el juez que los `DIFFERENT` de `VISUAL_HIGH`/`PRICE_GAP` (pares
de la misma categoría elegidos justamente por ser visualmente parecidos).

Para comparar, el prompt `C` (precisión primero) sobre los mismos splits, **sin haber sido el elegido por train**
(informativo, no es el resultado principal):

| conjunto | exactitud | precisión | recobrado positivo | espec. neg. duros |
|---|---|---|---|---|
| test | 71.9 % [61.8–80.2] | 85.7 % [70.6–93.7] | 60.0 % [46.2–72.4] | 88.9 % [71.9–96.2] |
| audit | 74.0 % [60.4–84.1] | 71.0 % [53.4–83.9] | 84.6 % [66.5–93.9] | 62.5 % [42.7–78.8] |

### 4.4 Matriz de confusión (prompt A, test, n=89)

| verdad \ predicho | SAME | VARIANT | DIFFERENT |
|---|---:|---:|---:|
| SAME (40) | 35 | 3 | 2 |
| VARIANT (10) | 4 | 4 | 2 |
| DIFFERENT (39) | 14 | 2 | 23 |

Los errores dominantes son `DIFFERENT → SAME` (14/39, 36 %): productos de la misma categoría con forma parecida
(sillas de oficina, humidificadores con forma de animal, mochilas con parlante, botas militares) que el modelo
confunde por similitud de silueta sin fijarse en detalles de marca/diseño. Ejemplos reales del conjunto `audit`
(confianza de token entre paréntesis): `2110961-2128726` sillas de oficina distintas → dijo SAME (0.46);
`369026-603228` humidificadores «conejo» de diseños distintos → SAME (0.35); `1916227-2043988` bolso-parlante de
otro proveedor → SAME (0.66). Los tres tienen confianza de token ≤ 0.66, coherente con el umbral de filtro de §5.

## 5. Confianza por token y umbral de filtro

### 5.1 La confianza verbalizada no sirve

`confidence` del JSON solo toma dos valores en la práctica (0.8 en 40–48 % de los pares, 0.9 en el resto,
independientemente de si acertó) — no separa aciertos de errores.

### 5.2 La confianza por token sí separa (parcialmente)

`exp(logprob)` del token del `label` (rango observado 0.34–0.98):

| split | media en aciertos | media en errores |
|---|---:|---:|
| train | 0.654 | 0.555 |
| test | 0.661 | 0.545 |
| audit | 0.551 | 0.493 |

### 5.3 Filtro: descartar solo lo que el juez dice `DIFFERENT` con confianza ≥ umbral

Umbral elegido en train (0.6: ahorra 15.8 %, pierde 1.7 % de los positivos) y validado en los apartados:

| split | n (bin.) | umbral | pares descartados (no van a Claude) | positivos reales perdidos |
|---|---:|---:|---|---|
| train (elección) | 209 | 0.6 | 33 (15.8 %) | 2/118 (1.7 %) |
| **test** | 89 | 0.6 | 19 (21.3 %) | 2/50 (**4.0 %**) |
| **audit** | 50 | 0.6 | 12 (24.0 %) | 1/26 (**3.8 %**) |

Con umbral 0.5 el ahorro sube (test 25.8 %, audit 28.0 %) por una pérdida similar (test 4.0 %, audit 3.8 %); con
0.7 el ahorro baja a la mitad pero la pérdida en test llega a 0 (0/50) — a costa de auditarlo con más cuidado en
producción antes de fijarlo. No se afinó más por el presupuesto de tiempo del encargo.

## 6. Recomendación

1. **Úsalo como filtro previo, no como juez final.** La especificidad en negativos duros (33–41 % con el prompt
   ganador) es demasiado baja para decidir solo: la mitad o más de los pares «mismo tipo de producto, otro
   artículo» los marcaría SAME. Como juez único metería falsos positivos en la lista de ganadores.
2. **Filtro recomendado**: correr `qwen2.5vl:7b` (prompt A, modo `two`, umbral de confianza de token 0.6) sobre
   los pares candidatos de `verif:nbr` (D-467/D-475, agente-verif-3) **antes** de exportarlos a la cola de Claude.
   Descarta silenciosamente solo los `DIFFERENT` de alta confianza: en el conjunto que más importa (`audit`, el
   caso real de «otra foto») eso ahorra **24 % del volumen de Claude por ~4 % de recobrado perdido** de copias
   reales — una relación razonable dado que el punto de partida (sin ningún filtro) ya pierde 100 % de esas copias
   porque `verif` hoy no las propone (H-480…H-484).
3. **Todo lo demás (SAME, VARIANT, UNSURE, y DIFFERENT con confianza < 0.6) sigue yendo a Claude.** No se ahorra
   nada en los pares donde el juez dice que sí hay coincidencia — ahí el riesgo de falso positivo (0.33–0.41 de
   especificidad) es demasiado alto para decidir sin revisión.
4. **Complementa, no reemplaza, la mejora de recobrado de retrieval** (D-460, `verif:nbr` de H-495…H-498): ese
   trabajo ya mide que K=3 vecinos por foto/título recobra 53.8 % de las copias reales y K=10 el 88.5 % —
   el juez visual de este experimento decide **qué hacer con esos pares una vez recuperados**, no los encuentra.

## 7. Tiempo estimado para el top-500 (3 vecinos por foto + 3 por título)

Dos piezas medidas por separado, ambas en la GPU/CPU local (sin tokens de Claude):

- **Retrieval** (`verif:nbr`, H-495…H-498, agente-verif-3): ≈ 3.5 s por consulta kNN sin índice vectorial; el
  top-20 de `cv2.7` (≈ 21 miembros vendibles × 2 lentes ≈ 40 consultas) tardó 150 s medidos. Extrapolando
  linealmente (como hizo esa evidencia para el top-100 → 12–13 min): **top-500 ≈ 525 miembros vendibles
  (500 × 1.05, razón medida en H-352) × 2 lentes ≈ 1,050 consultas ≈ 61 min**.
- **Juicio visual** (este experimento): 4.2–4.4 s/par con el prompt ganador. La proporción medida en el dry-run
  de `verif:nbr` es ≈ 4.4 pares por candidato (88 pares / 20 candidatos, top-20 de `cv2.7`); para 500 candidatos
  ≈ **2,200 pares candidatos → 2,200 × 4.35 s ≈ 160 min**.

**Total ≈ 3.7 horas de cómputo local** (secuencial; retrieval y juicio podrían solaparse en pipeline y bajar el
tiempo de reloj, no medido aquí) para generar y juzgar los vecinos del top-500 completo. De esos ≈ 2,200 pares, el
filtro de §5.3 evitaría mandar a Claude ≈ 20–25 % (440–550 pares) reteniendo ≈ 96 % del recobrado de copias reales
medido en `audit`. El costo de tokens de Claude evitado no se midió aquí (fuera de alcance: no se llamó a la API
de Claude en este experimento); D-460 estima el volumen total sin filtrar en el mismo orden de magnitud que
`b08` × 3 (≈ 1,800 pares ≈ 4.8 M tokens para el top-300), así que el ahorro del filtro sobre un volumen
proporcional al top-500 sería significativo pero debe medirse aparte antes de fijarlo como cifra.

## 8. Limitaciones

- Muestras de negativos duros con `n` moderado (14 en el piloto, 24–27 en test/audit): los IC de especificidad son
  anchos (±15–20 puntos). La cifra de especificidad en negativos duros es la menos precisa del informe.
- El conjunto `audit` tiene solo 26 positivos y 24 negativos (58 con UNSURE): los IC del recobrado «otra foto»
  (62–91 %) son anchos; no se puede afirmar más que «probablemente entre 6 y 9 de cada 10».
- Solo se probaron 3 prompts y 2 modos de imagen, sin barrido de temperatura ni few-shot (fuera del presupuesto de
  2 h de GPU). El modo `composite` se probó con imágenes de 320 px por celda; una resolución mayor podría cambiar
  el resultado del piloto.
- El umbral de confianza de token se validó una sola vez en cada split (sin repetición/bootstrap del umbral); los
  números de §5.3 en test/audit son una validación honesta (el umbral se fijó mirando solo train) pero de un único
  punto de corte.
- No se llamó a la API de Claude en este experimento: la comparación de costo de tokens en §7 es una referencia
  cruzada a D-460, no una medición propia.
- Las etiquetas de verdad (CLAUDE, un solo anotador por lote, D-215/D-370) tienen su propio error de fondo,
  documentado en cada lote (`manifest.md`); este experimento hereda esa incertidumbre.

## 9. Archivos y reproducción

```bash
cd C:/Users/guerr/Documents/mse-wt-vlm
py scripts/exp/vlm_judge_eval.py build-dataset                              # arma dataset.csv (semilla 20260928)
py scripts/exp/vlm_judge_eval.py run --config b_two --split pilot           # piloto modo de imagen
py scripts/exp/vlm_judge_eval.py run --config b_composite --split pilot
py scripts/exp/vlm_judge_eval.py run --config a_two --split train           # 3 prompts en el 70 %
py scripts/exp/vlm_judge_eval.py run --config b_two --split train
py scripts/exp/vlm_judge_eval.py run --config c_two --split train
py scripts/exp/vlm_judge_eval.py run --config a_two --split test            # ganador en el 30 % apartado
py scripts/exp/vlm_judge_eval.py run --config a_two --split audit           # ganador en el conjunto real
py scripts/exp/vlm_judge_eval.py eval --pred docs/evidencia/juez-visual-vlm/preds-a_two-test.json
```

Datos: [`juez-visual-vlm/dataset.csv`](juez-visual-vlm/dataset.csv) (356 filas: pair_id, pid_a/b, label verdad,
fuente, título, `visual_cos`, `hard_neg`, split, rutas de imagen); `preds-<config>-<split>.json` (predicción, gt,
confianza verbalizada y de token, razón, segundos) y `metrics-<config>-<split>.json` por cada una de las 9
corridas (2 piloto + 3×train + 2×test + 2×audit).

Hallazgos H-505…H-509 y decisiones propuestas D-485…D-489 en `docs/bitacora/` (las adopta el orquestador).
