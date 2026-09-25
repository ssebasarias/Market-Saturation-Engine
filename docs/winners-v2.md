# Ganadores v2: saturación con incertidumbre explícita

Fase 4 del plan v2 (`docs/bitacora/plan-v2.md`). Reemplaza el puntaje de ganadores v1, que según la auditoría §5 marcaba como candidato todo clúster de un listado, contaba listados en vez de proveedores y no expresaba incertidumbre ni verificación. El modelo de v2 cuenta **proveedores distintos activos con listados vendibles** en cada clúster PRODUCT. Con eso estima la probabilidad de que el número **real** de proveedores sea ≤ 2, teniendo en cuenta los errores del clustering y el muestreo. Luego ordena por esa probabilidad con bonificaciones acotadas (§5) y asigna a cada clúster un estado de verificación.

- **Código:**
  - `saturation_engine/services/winners_v2/`: `stats.py` (estadística pura), `evidence.py` (reglas de bandas y unidades pendientes), `scoring.py` (carga, puntuación y persistencia), `config.py` (todos los parámetros).
  - `saturation_engine/management/commands/score_winners_v2.py`.
  - `scripts/winners_report.py`.
- **Especificación:** `docs/research/04-estadistica-de-saturacion-y-criterio-de-ganador.md` (en adelante, R04).
- **Decisiones y hallazgos:** D-070…D-079 y H-070…H-079 en `docs/bitacora/`.
- **Evidencia con cifras:**
  - `docs/evidencia/2026-09-25-winners-v2-nj.md` (build sin juez `cv2.1-nj`).
  - `docs/evidencia/2026-09-25-winners-v2.md` (build final con juez `cv2.1`, con comparación frente a `cv2.1-nj`).
- **Tests:** `tests/test_winners_v2_stats.py` (números calculados a mano, incluida la tabla de R04 §2.2), `tests/test_winners_v2_evidence.py` y `tests/test_winners_v2_db.py`.

## 1. Qué se mide

Regla del dueño: un producto es **ganador si y solo si S ≤ 2**, donde `S` es el número real de proveedores distintos que venden el mismo artículo físico. El sistema no observa `S`. Solo observa:

| símbolo | significado | fuente |
|---|---|---|
| `k` | proveedores distintos con listados activos `PRODUCT` en el clúster PRODUCT; desde 0023, **identidades de proveedor** si el build las usó (§11) | recuento sobre los miembros cargados con la regla de `saturation_metrics.distinct_active_suppliers`; el valor guardado en `clusters_v2.n_suppliers` no se da por bueno, y las diferencias se registran |
| pares candidatos | pares entre proveedores que tocan el clúster desde fuera: un lado es miembro y el otro no | `pair_decisions` (bandas del clusterizador v2 y veredictos del juez); si falta, `candidate_pairs` más las bandas D-041 más `pair_judgments` y las etiquetas humanas |

Contar listados en vez de proveedores fue la causa raíz nº 7 de la auditoría, y aquí no se hace. Tampoco se usa en ningún sitio el número de listados como señal de demanda.

## 2. Modelo generativo

```
S            ~ 1 + BinNeg(r, μ)                          prior empírico-Bayes           (R04 §2.2)
K | S        ~ Binomial(S, π),  K ≥ 1                     muestreo del catálogo          (R04 §2.2)
K̃ | K       = 1 + Binomial(K − 1, ρ) + Poisson(λ)        error de clustering, «ancla»   (R04 §6.2)
# k = proveedores observados en el clúster; K̃ = los que tendría si se fusionaran los duplicados pendientes
K̃           = k + D,   D = Σ_j tamaño_j · Bernoulli(q_j) pares pendientes             (R04 §6.3)
```

- **Ancla.** Un clúster siempre contiene al menos un proveedor real de su propio producto. Por eso pueden perderse los `K − 1` restantes, no todos. Es la lectura por ítem del recall B-cubed con el que R04 §6.2 estima `ρ`. La fórmula literal `Binom(K, ρ)` permitiría explicar un clúster de un solo proveedor como si estuviera formado solo por intrusos.
- **Pendientes explícitas.** Cada **unidad pendiente** `j` es otro clúster, o un proveedor sin clúster, que podría ser el mismo producto y que nadie resolvió:
  - un par gris sin juzgar;
  - un par aceptado por las reglas que quedó en otro clúster;
  - un par que el juez juzgó igual pero que no se fusionó.

  Cada unidad pendiente tiene una probabilidad `q_j` de ser un duplicado real. Si lo es, añade `tamaño_j` proveedores nuevos. Si la unidad es un clúster de 4 proveedores, un duplicado real lleva el producto a ≥ 5 proveedores: es el caso «fragmento de un producto saturado» de H-018. La incertidumbre se propaga como mezcla:

  ```
  P(S | datos) = Σ_d P(D = d) · P(S | K̃ = k + d)
  ```

  Con esto, `ρ` solo tiene que cubrir los duplicados que la recuperación nunca encontró.
- **Posterior exacto.** Se enumera `S = 1…S_max` y la verosimilitud de cada `K̃` se guarda en caché. Puntuar 21k clústeres tarda unos 10 s.

### Salidas por clúster (`winners_v2`)

| campo | definición |
|---|---|
| `n_suppliers` | `k` (recuento) |
| `p_low_saturation` | `P(S ≤ 2 \| datos)` con los parámetros nominales (R04 §2.3, `p_gan`) |
| `s_upper90` | cota superior creíble del 90 %: el menor `s` con `P(S ≤ s) ≥ 0.9` (R04 §2.3, `U90`) |
| `breakdown.p_low_lb` | **cota conservadora**: el mismo posterior calculado con `ρ` en el percentil 10 y cada `q_j` en el percentil 90 de una Beta con 30 pseudo-observaciones, y con `λ = 0` |
| `margin_est` | mediana, sobre los miembros vendibles, de `(sugerido − venta)/sugerido`, recortada a [0, 1]. Es una **fracción** (D-118). Se descartan los precios < 1,000 COP y los márgenes brutos > 0.90 (D-078) |
| `winner_score` | clave de orden, explicada en la §5 |
| `is_candidate`, `rank` | selección por FDR bayesiana (§4); `rank` va de 1 a N entre los candidatos |
| `verification_status`, `verification_log` | §3 |
| `breakdown` | todos los componentes y todos los parámetros usados (`params`), el prior, las unidades pendientes (hasta 10), la FDR, el desglose del puntaje y `family`: el clúster FAMILY y sus proveedores distintos, que son una cota superior de la saturación **dentro del concepto**. Es contexto, no una restricción del posterior: las familias parten productos reales (H-068), y el 68 % de los clústeres PRODUCT no tiene familia |

`ClusterV2.competition_tier` se actualiza desde el recuento con `saturation_metrics.competition_tier`. `ClusterV2.n_suppliers` y `n_suppliers_verified` pertenecen al clusterizador y no se tocan.

## 3. Estados de verificación

Se aplica la primera regla que se cumpla:

| estado | regla |
|---|---|
| `REJECTED` | el juez (o un humano) confirmó duplicados de otros proveedores que llevan un clúster de ≤ 2 proveedores a ≥ 3 (`k + nuevos ≥ 3`) |
| `PENDING` | quedan pares **grises** entre proveedores que tocan el clúster sin juzgar, o el juez no estuvo seguro |
| `UNVERIFIED` | la búsqueda de duplicados no pudo examinar el clúster: no hay tablas de pares, o **ningún miembro tiene embedding visual**. El camino solo-texto ve el 18 % de los duplicados reales (H-072) |
| `VERIFIED` | se juzgaron todos los pares grises entre proveedores, o no había ninguno. En un build sin juez significa «no había nada dudoso», no que el juez lo confirmara |

**Quién verificó (D-149 (1)).** Desde `wv2.3` un par gris también queda resuelto por un `SCORER_REJECT` del
clusterizador (D-147, D-148), así que VERIFIED puede no tener ningún veredicto del juez. La API expone
`verification_basis` sin tocar el estado: `judge` (`breakdown.pending.gray_judged > 0`, sin `gray_scored`),
`scorer` (solo `gray_scored > 0`), `mixed` (ambos) o `none` (no había pares grises). En `cv2.2`, de los candidatos
VERIFIED, 1 es `judge`, 1,455 `scorer` y 4,321 `none` (H-175). La UI marca «verificado (scorer)» aparte y la lista
filtra con `?basis=` ([ui-v2.md](ui-v2.md), `GET /api/v2/winners/`).

Solo se cuentan los pares que podrían **añadir** un proveedor. Un par con un listado de un proveedor que ya está en el clúster no cambia el conteo.

`verification_log` es una lista que la UI v2 (`ClusterDrawer`) muestra paso a paso:

- `recount`;
- `candidates`: pares grises, juzgados, pendientes, aceptados sin fusionar y unidades;
- hasta 5 pares de ejemplo (`judge`/`pending`) con `pid_a`, `pid_b`, banda, veredicto (`QUEUED` si está pendiente), `visual_cos`, `title_cos` y `fused`;
- `result`: estado y, si es VERIFIED o REJECTED, `n_suppliers_verified`.

## 4. Selección de candidatos (FDR bayesiana)

1. **Elegibles:**
   - `1 ≤ k ≤ 2`;
   - al menos `--min-listings` listados vendibles;
   - estado distinto de REJECTED;
   - algún listado con precio de venta ≥ 1,000 COP. Con un precio de 1 COP, la regla PRICE_GAP del clusterizador rechaza todos los parecidos del listado, que parece único por construcción (H-073).
2. **FDR bayesiana** (R04 §2.3; Efron 2010). La tasa de falso descubrimiento local es `lfdr = 1 − p_low`. Los clústeres se ordenan por `p_low` y se toma el prefijo más largo cuya media de `lfdr` sea ≤ α (0.10 por defecto). La tasa esperada de falsos ganadores del conjunto es esa media, y se guarda en `breakdown.fdr.set_fdr`.
3. **Tope local** `lfdr ≤ 2·α` (0.2 con α = 0.10, el umbral de reporte de Efron). Sin este tope, miles de clústeres casi seguros «arrastran» dentro del conjunto a clústeres con `p_low = 0.38` (H-074). El tope recorta el mismo prefijo, así que la FDR del conjunto sigue siendo ≤ α. `--lfdr-max 1.0` reproduce la regla literal.

**Tamaño de la lista (H-070).** En `cv2.1` salen 13,427 candidatos con α = 0.10. 6,799 de ellos no tienen ningún parecido pendiente: 4,322 son VERIFIED, con foto y todos sus pares rechazados por las bandas, y 2,477 son UNVERIFIED, sin foto ni pares grises. Por eso ningún `q` baja la lista a cientos: con `q = 0.3` para todo par gris quedan 9,283. Solo la cobertura externa π la reduce de verdad: con el prior re-ajustado, π = 0.25 deja 0 candidatos. La lista mide la saturación dentro de la foto scrapeada; para actuar, lo que cuenta es el orden (`rank`). Verificar la cabeza de la lista es barato: los 1,000 primeros PENDING necesitan 1,099 juicios (H-079).

## 5. Orden: `winner_score` (versión `wv2.2`, D-153)

`winner_score` ordena a los candidatos: `rank` = 1…N por `winner_score` descendente. La selección
(`is_candidate`, §4) no depende de él.

1. **Base: `p_low`** (`p_low_saturation`, P(S ≤ 2 | datos)).
2. **Bonificaciones pequeñas y acotadas**, que solo reordenan clústeres cuyo `p_low` difiere en menos de 0.046:

   ```
   winner_score = p_low
                + 0.02  · clip(margen, 0, 1)                                  margen = margin_est
                + 0.01  · hay_foto                                            algún listado vendible con embedding visual
                + 0.005 · log1p(min(listados, 20))                            listados vendibles del clúster
                − 0.005 · sin_pares                                           ningún par de candidate_pairs entre proveedores toca el clúster
                + 0.001 · min(log1p(stock), log1p(10000)) / log1p(10000)      unidades en stock (desempate)
   ```

   El resultado se recorta a [0, 1.05): el máximo teórico es 1 + 0.02 + 0.01 + 0.005·log1p(20) + 0.001 = 1.0462.
   Es monótono en `p_low` y en cada bonificación. Un margen o un stock desconocidos cuentan como 0. `sin_pares`
   solo penaliza cuando existe la tabla `candidate_pairs`: un clúster al que la recuperación no le encontró ningún
   vecino no fue verificado de verdad (el rank 1 de `wv2.1`, #123882, era VERIFIED por «no había ningún par gris»,
   H-153).
3. **Orden estricto.** `rank` sigue `(−winner_score, −p_low, cluster_id)`. Si dos candidatos siguen empatados
   (listados casi idénticos: mismo `p_low`, margen, foto, listados y stock), el segundo queda 1e-9 por debajo del
   anterior y el ajuste se guarda en `breakdown.score.tie_break`. `winner_score` se guarda con 9 decimales.
4. `breakdown.score` guarda la fórmula, `version`, las entradas (`p_low`, `margin`, `has_photo`, `n_listings`,
   `has_pairs`, `stock`), cada término (`terms`), los pesos (`weights`) y, si aplica, `tie_break`. Los pesos se
   pueden cambiar con `score_weights` en la config (`None` = `stats.SCORE_WEIGHTS`).
5. **No hay señal de demanda.** `product_stock_log` está vacío. El stock de una sola foto del catálogo indica
   disponibilidad, no ventas, y el 100 % de los listados SIMPLE activos tiene stock (H-075). Por eso el stock solo
   desempata (peso 0.001). El campo `breakdown.score.demand_proxy` vale `null` hasta que el scraper guarde series de
   stock.

**Por qué cambió (H-153).** La clave de `wv2.1` ponía `p_low_lb` en una cubeta de la serie 1-2-5 de riesgo y
desempataba dentro de ella con `0.8 · min(margen, 0.70)/0.70 + 0.2 · hay_stock`. En `cv2.1` saturaba: 245 candidatos
de un proveedor, con foto, margen ≥ 0.70 y stock compartían 0.998999, y el rank entre ellos era el `cluster_id`. Con
`wv2.2` los 13,427 candidatos tienen 13,427 puntajes distintos (evidencia
[UI v2 fixes §5](evidencia/2026-09-25-ui-v2-fixes.md)). La función anterior se conserva como
`stats.wilson_like_rank_key` (sin uso en el puntaje).

## 6. Parámetros (config `WINNERS_V1`, versión `wv2.2`)

| parámetro | valor | fuente |
|---|---|---|
| `π` (`--pi`) | 1.0 | «saturación dentro de la foto scrapeada». La cobertura externa de Dropi es **desconocida** hasta que el scraper vuelva a correr (D-008). R04 §2.2: con π = 0.115, `P(S≤2 \| k=1)` cae a 0.31 con el prior ilustrativo |
| `ρ` visual | 0.88 | recall del carril visual sobre positivos plata (0.922, evidencia de recuperación §9) × 95 % de los duplicados por encima del borde de rechazo 0.783 (estudio de similitud §5.4) |
| `ρ` solo-texto | 0.18 | de 3,897 duplicados entre proveedores definidos por imagen, un carril de título recupera el 71.1 %, pero solo el 18.3 % pasa la regla de banda sin visual (título ≥ 0.867 o Jaccard ≥ 0.81) (H-072) |
| `λ` | `0.10 · media(k − 1)` | el 10 % de los proveedores enlazados son intrusos (1 − precisión del enlace aceptado). Así, `P(par falso \| k = 2) ≈ 0.10`. La constante 0.05 del encargo es incompatible con los datos (H-071, D-072). `λ = 0` en clústeres cuyos otros proveedores entraron todos por el juez o por un humano |
| `q` gris | Beta(2, 18) por tramo: sin foto / con foto y fused < 0.75 / con foto y fused ≥ 0.75. Se actualiza con los pares grises juzgados de cada tramo, con el número de SAME **dividido por la sensibilidad del juez (0.5)** | el juez de texto dice «mismo» al 60–70 % de los pares de título idéntico y al 20–40 % de la banda visual ≥ 0.95 (benchmark del juez §6, §8b). Su tasa cruda subestima los duplicados. No se resta su tasa de falso «mismo» (5–10 %), lo que es conservador. El 80 % de los pares juzgados no tiene foto (H-066), así que un `q` único describiría otros pares (H-076) |
| `q` aceptado sin fusionar | Beta(5, 5), actualizada con los pares ACCEPT juzgados (≈ 0.5) | T9b: precisión de visual ≥ 0.95 con prior 2 % = 0.656 |
| `q` juzgado SAME sin fusionar | 0.9 | precisión del juez; no es 1 porque son modelos locales pequeños |
| prior | MLE marginal sobre el **estrato visual** del build (≥ 200 clústeres); si el build es menor, sobre los grupos de `title_core` exacto (D-039) | D-071 |
| α, tope local | 0.10, 2·α | D-076 |
| cota conservadora | percentiles 10/90 de una Beta con 30 pseudo-observaciones; `λ = 0` | D-077 |

Modelo alternativo `--error-model rho` (atajo del encargo): no hay unidades pendientes y `ρ` baja de `ρ_base` a `ρ_base − 0.17` en proporción a los pares grises sin resolver. Se incluye en la sensibilidad, que muestra por qué no basta: casi todos los ganadores ingenuos siguen pasando.

## 7. Cómo interpretar un ganador

- **`p_low` 0.99 y VERIFIED:** en la foto scrapeada no hay ningún parecido de otro proveedor sin resolver, y el recall visual es alto. Es el mejor candidato posible **dentro del catálogo scrapeado**.
- **`p_low` 0.95 y UNVERIFIED:** el producto no tiene imagen. El modelo apenas puede buscar duplicados (ρ = 0.18) y el número se apoya casi solo en el prior: la mayoría de los productos del catálogo tienen 1 proveedor. Hay que tratarlo como hipótesis.
- **PENDING con `p_low` 0.85:** hay parecidos sin juzgar. La cifra ya descuenta la probabilidad de que sean duplicados, pero el juez o una revisión humana puede subirla o bajarla mucho. Es la cola natural del juez (prioridad «a» del clusterizador).
- **`s_upper90 = 1`:** con 90 % de credibilidad hay un solo proveedor. **`s_upper90 = 3`** con `p_low` alto: la cola admite competencia.
- **La diferencia entre `p_low` y `p_low_lb`** indica cuánto depende la cifra de los supuestos (`ρ`, `q`). Si es grande, el candidato es frágil.

## 8. Cómo re-ejecutar

```bash
py manage.py score_winners_v2 --build cv2.1                  # escribe winners_v2 (idempotente)
py manage.py score_winners_v2 --build cv2.1 --alpha 0.10 --pi 1.0 --min-listings 1 --rebuild
py manage.py score_winners_v2 --build cv2.1 --dry-run --json-out resumen.json
#   --error-model {explicit,rho} --lam 0.05 --lfdr-max 1.0 --decisions-build cv2.1-nj --prior-source {auto,build,title_core}
py scripts/winners_report.py --build cv2.1 --out docs/evidencia/2026-09-25-winners-v2.md     --compare-build cv2.1-nj --queue-out docs/evidencia/winners-v2/cola-juez-cv2.1.csv [--notes notas.md] [--no-pin]
py -m pytest -q tests/test_winners_v2_stats.py tests/test_winners_v2_evidence.py tests/test_winners_v2_db.py
```

El reporte fija `q` a la de la corrida persistida: `pair_judgments` crece mientras trabajan los jueces, y el reporte tiene que describir exactamente lo que escribió el comando. Su §9 cuenta cuántos pares grises hay que juzgar para verificar los N mejores candidatos PENDING. `--queue-out` escribe esa cola en orden de valor: es la entrada recomendada para el juez (H-079).

**Después de cada `build_clusters_v2 --rebuild` hay que volver a ejecutar `score_winners_v2`.** El rebuild borra los clústeres y, en cascada, sus filas de `winners_v2`; el comando tarda ≈ 45 s. El comando necesita que existan clústeres PRODUCT del build. `pair_decisions` se lee con `build_version` igual al build de clústeres; si ese build no tiene filas, se usa el más reciente (o el indicado en `--decisions-build`). Tiempos en `cv2.1-nj`: carga ≈ 27 s, puntuación ≈ 9 s, escritura ≈ 11–40 s. El reporte, con 20 corridas de sensibilidad, tarda ≈ 5 min.

## 9. Limitaciones

1. **La cobertura externa de Dropi es desconocida.** Todo `p_low` con π = 1 describe la saturación **dentro de los 26k listados scrapeados**. Con π < 1 el candidato empeora (sensibilidad en la evidencia), y R04 §3.2 muestra que solo un censo del concepto certifica «≤ 2». La verificación externa (sonda de búsqueda en Dropi, D-009, R04 §5) sigue pendiente del acceso (D-008).
2. **Unidades pendientes independientes.** Un producto con 17 parecidos grises de baja similitud acumula riesgo como si cada uno fuese una moneda independiente. Si los parecidos están correlacionados (todos son «otros productos de la misma categoría»), el riesgo real es menor. El juez resuelve el caso; la sensibilidad a `q × 0.5` / `q × 2` acota el efecto.
3. **`q` sale de un juez pequeño** (gemma3:4b / qwen3:8b) con pocos cientos de pares, sin etiquetas humanas todavía (`pair_labels` vacío). Cuando el dueño etiquete la cola de revisión, `q` y `ρ` se re-estiman solos con los mismos priors Beta.
4. **El prior es global.** No depende de la categoría ni de la familia. Un «smart watch» y un ángel de macramé hecho a mano comparten prior. R04 §5.6 propone calibrar con regresión Binomial Negativa por categoría cuando existan sondas.
5. **Sin prueba de estabilidad** τ ± δ (R04 §6.3) ni distancia al clúster vecino. Parte de ese papel lo cumplen las unidades «aceptado sin fusionar».
6. **Sin demanda.** El orden usa margen, foto, listados vendibles y stock (solo como desempate); nunca el número de listados como demanda. La oportunidad de R04 §4.3 (`p_gan × P(demanda) × margen`) queda para cuando existan series de stock.
7. **Precios del proveedor.** El precio sugerido lo fija el proveedor. Los márgenes > 0.70 se tratan como iguales al desempatar, y los > 0.90 se descartan.
8. **Parecidos rechazados por precio.** La regla PRICE_GAP (ratio < 0.25) del clusterizador rechaza 14,875 pares que por sus señales serían grises o aceptados. Tocan a 5,636 ganadores ingenuos. Una muestra de 14 con visual ≥ 0.85 son casi todos productos distintos de la misma categoría: botas Caterpillar frente a una bota genérica, perfume frente a atomizador, combo de lámpara frente a lámpara, parlantes de modelos distintos. Se tratan como resueltos; su error residual queda en `ρ`.

## 10. `q` desde el scorer calibrado (`wv2.3`, D-145 (4) → D-148)

Desde `wv2.3`, la `q` de un par gris pendiente es su probabilidad calibrada `p_same` de `pair_scores` (versión
`ps1`), en lugar de la `q` de su tramo (§6). El `winner_score` sigue siendo el de wv2.2.

- **Por par:** `q = p_same`. `ps1` está calibrado a la población de pares candidatos entre proveedores, con un
  prior por estrato con o sin foto ([`pair-scorer-v2.md`](pair-scorer-v2.md)).
- **Por unidad pendiente** (otro clúster o un proveedor sin clúster): `q = 1 − Π(1 − p)` sobre sus pares grises
  pendientes con puntuación. Si la unidad tiene también pares sin puntuación, el más fuerte entra con la `q` de su
  tramo: `q = 1 − (1 − q_tramo) · Π(1 − p)`. Una unidad sin ningún par puntuado se trata como en wv2.2. La unidad
  se sigue representando por su par de mayor `fused`.
- **Configuración:**
  - `USE_PAIR_SCORES = True` en `config.py`.
  - `WINNERS_V1`: `use_pair_scores`, `pair_scores_version` = `"ps1"` y `pair_scores_features_version` =
    `"psf-v1"`. Las filas de otra versión de features se ignoran.
  - Sensibilidad: `q_gray_scale` escala p (con tope en 1) y `q_gray_override` desactiva el uso de `p_same`.
- **Carga:** `winners_v2/pair_scores.attach_pair_scores(data, cfg)` copia `p_same` en los `PairEvidence` entre
  `load_build` y `score_build`. Lo llaman `score_winners_v2` y `scripts/winners_report.py`. Opciones:
  `--pair-scores-version` y `--no-pair-scores`. El resumen JSON del comando trae `pair_scores` (pares con
  puntuación) y `model_version`.
- **Decisiones del scorer del clusterizador** (`SCORER_ACCEPT` / `SCORER_REJECT`, D-147): el cargador lee «la banda
  salió de GRAY» como un veredicto, pero el scorer no es el juez. Por eso `evidence.summarize_cluster` las trata así:
  - `SCORER_REJECT` queda **resuelto**, como un REJECT de reglas. Si ya no le quedan pares grises pendientes, el
    clúster puede quedar VERIFIED.
  - Un `SCORER_ACCEPT` que el average-linkage no fusionó es una unidad «aceptado sin fusionar» (`q_accept`).
    Nunca es «juzgado SAME» y nunca vuelve REJECTED un clúster.
  - `breakdown.pending` añade `gray_scored`, `scorer_accept_pairs`, `scorer_reject_pairs` y
    `pending_units_scored`. Los pares del `verification_log` llevan `p_same`.
- **Efecto en `cv2.2`** ([evidencia](evidencia/2026-09-25-cluster-v2-cv22.md) §3):
  - Los candidatos con α = 0.10 pasan de 13,427 (`cv2.1`) a **16,961**. De ellos, +1,721 vienen del clustering con
    scorer y +1,813 de `q = p_same`.
  - VERIFIED pasa de 4,346 a 5,826 y PENDING de 14,619 a 12,886.
  - 1,455 candidatos VERIFIED lo son solo por rechazos del scorer.
  - Con p × 5 quedan 14,271 candidatos y con p × 10, 12,944: **la lista depende de la calibración de ps1**, cuyo
    prior no es identificable sin etiquetas humanas (H-166).

Limitaciones propias de esta sección:

1. **1 − Π(1 − p) supone pares independientes.** Los pares de una misma unidad están correlacionados, porque si
   las dos unidades son el mismo producto, todos sus pares son duplicados. Por eso la cifra es conservadora
   frente a falsos ganadores.
2. **Los duplicados que el scorer rechaza ya no entran en `q`.** En `cv2.2` suman Σ p = 152.5 sobre los
   candidatos. Queda implícito en ρ, que no se re-estimó.
3. **Re-puntuar un build viejo cambia sus números.** Si se re-puntúa `cv2.1` con wv2.3, sus pares grises también
   reciben `p_same`: 16,842 candidatos. Para reproducir wv2.2, usar `--no-pair-scores`.

## 11. Identidades de proveedor (`sg-v1`, D-183 (4) → D-221)

Varias cuentas de Dropi pueden ser el mismo negocio (H-212, H-248). Con `supplier_groups` construida
(`build_supplier_groups --version sg-v1`, [supplier-identity.md](supplier-identity.md)) y un build de clústeres que la
usó, `score_winners_v2` cuenta **identidades**:

- `k` = identidades distintas con listados activos vendibles; `n_accounts` = cuentas. `winners_v2.n_suppliers` guarda
  `k`; `breakdown.n_accounts` y `breakdown.supplier_identity_version` dicen cuántas cuentas hay detrás y con qué versión
  (también en el paso `recount` del `verification_log`: «2 proveedores… (almacenado: 2; 3 cuentas, identidad sg-v1)»).
- El otro lado de cada par externo se traduce a su identidad: un par gris hacia otra cuenta de la **misma identidad**
  ya no es una unidad pendiente (no puede añadir proveedor). El prior por `title_core` y la regla «verificado por el
  juez» (λ) también cuentan identidades.
- `--supplier-identity build` (defecto): la versión que registró el clusterizador en
  `clusters_v2.supplier_identity_version` (cuentas en los builds anteriores a 0023); `auto`, `none` o una versión
  explícita para medir (`--dry-run`). Si el build registró una versión que ya no tiene filas, el comando falla.
- El control de recuento compara `n_suppliers` guardado con la misma unidad que registró el build (identidades de su
  versión, o cuentas).

**Efecto medido en `cv2.3`** (solo lectura, `scripts/supplier_identity_report.py`, 10:01; la config por defecto):
candidatos 16,961 → **17,037** (entran 78, salen 2); 74 clústeres de 2 cuentas son 1 identidad y sus 40 candidatos
siguen siéndolo con P(S ≤ 2) media 0.915 → 0.992 (los 15 primeros pasan de los puestos 13,540–14,372 a 50–4,273); 22 clústeres de 3 cuentas
pasan a ≤ 2 identidades; 55 candidatos entran sin cambiar `k` porque desaparecen unidades pendientes hacia la misma
identidad; VERIFIED 5,826 → 5,877. Detalle: [evidencia](evidencia/2026-09-25-supplier-identity.md), H-252.

Límite: una identidad unida por nombre + ciudad puede ser falsa (marcas revendidas, «Sokany»); el ganador que sube
por una identidad así debe mirarse en el detalle (`group_id` por listado, [ui-v2.md](ui-v2.md)).
