# Ganadores v2: saturación con incertidumbre explícita

Fase 4 del plan v2 (`docs/bitacora/plan-v2.md`). Reemplaza el puntaje de ganadores v1, que según la auditoría §5 marcaba como candidato todo clúster de un listado, contaba listados en vez de proveedores y no expresaba incertidumbre ni verificación. El modelo de v2 cuenta **proveedores distintos activos con listados vendibles** en cada clúster PRODUCT. Con eso estima la probabilidad de que el número **real** de proveedores sea ≤ 2, teniendo en cuenta los errores del clustering y el muestreo. Luego ordena por esa probabilidad con bonificaciones acotadas (§5) y asigna a cada clúster un estado de verificación.

- **Código:**
  - `saturation_engine/services/winners_v2/`: `stats.py` (estadística pura), `evidence.py` (reglas de bandas y unidades pendientes), `scoring.py` (carga, puntuación y persistencia), `config.py` (todos los parámetros).
  - `saturation_engine/management/commands/score_winners_v2.py`.
  - `scripts/winners_report.py`.
- **Especificación:** `docs/research/04-estadistica-de-saturacion-y-criterio-de-ganador.md` (en adelante, R04).
- **Decisiones y hallazgos:** D-070…D-079 y H-070…H-079 en `docs/bitacora/`; ranking-v2 (propuesta, §12): D-230…D-235 y H-260…H-267.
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
| `REJECTED` | el juez o una etiqueta (HUMAN / CLAUDE) confirmó duplicados de otros proveedores que llevan un clúster de ≤ 2 proveedores a ≥ 3 (`k + nuevos ≥ 3`) |
| `PENDING` | quedan pares **grises** entre proveedores que tocan el clúster sin decidir (ni juez, ni etiqueta, ni scorer), o el juez no estuvo seguro |
| `UNVERIFIED` | la búsqueda de duplicados no pudo examinar el clúster: no hay tablas de pares, o **ningún miembro tiene embedding visual** y ninguna etiqueta decidió uno de sus pares externos. El camino solo-texto ve el 18 % de los duplicados reales (H-072) |
| `VERIFIED` | se decidieron todos los pares grises entre proveedores (juez, etiqueta o scorer), o no había ninguno; desde `wv2.4`, también un clúster solo texto cuyos vecinos examinó una etiqueta (cola `verif`, D-321). En un build sin juez ni etiquetas significa «no había nada dudoso», no que alguien lo confirmara: mírese `verification_basis` |

**Quién verificó (D-149 (1)).** Desde `wv2.3` un par gris también queda resuelto por un `SCORER_REJECT` del
clusterizador (D-147, D-148), así que VERIFIED puede no tener ningún veredicto del juez. La API expone
`verification_basis` sin tocar el estado: `judge` (`breakdown.pending.gray_judged > 0`, sin `gray_scored`),
`scorer` (solo `gray_scored > 0`), `mixed` (ambos) o `none` (no había pares grises). En `cv2.2`, de los candidatos
VERIFIED, 1 es `judge`, 1,455 `scorer` y 4,321 `none` (H-175). La UI marca «verificado (scorer)» aparte y la lista
filtra con `?basis=` ([ui-v2.md](ui-v2.md), `GET /api/v2/winners/`). Desde `wv2.4` hay además `claude` (pares
decididos por etiquetas del anotador Claude, en cualquier banda) y la base se guarda en `breakdown.verification_basis`
con `breakdown.n_pairs_claude` (§13).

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
(`is_candidate`, §4) no depende de él. En `cv2.3` este orden lo decide el término de margen relativo y premia sugeridos
inflados (H-260); la propuesta ranking-v2 (§12) añade una compuerta de valor y un segundo orden (`rank_v2`) sin tocarlo.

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
#   --q-logit-shift 1.73 (q recalibrada, §10.1)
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

### 10.1 Recalibración de la `q` (`--q-logit-shift`, **propuesta** del agente-experimentos, D-312)

`p_same` de `ps2` es subconfiado en la población de pares de hoy (H-243, H-332, H-342): en la muestra probabilística de
etiquetas CLAUDE (colas `gray` + `random`, ponderadas por estrato) la tasa de positivos es 6.8 % y la `p` media de `ps2`,
2.2 %. `score_winners_v2 --q-logit-shift s` usa como `q` de cada par gris pendiente `σ(logit(p_same) + s)` (antes de
`q_gray_scale`); `s = +1.73` es el cambio de prior ajustado fuera de fold (ECE ponderado 0.046 → 0.009,
[e1-recalibracion-q.md](evidencia/exp-fusion-psf2/e1-recalibracion-q.md)). El defecto es 0 (`wv2.3` sin cambios); el
valor usado queda en `breakdown.params.q_gray_logit_shift`. Efecto medido en seco sobre `cv2.5` (versión ligera de E5,
[e5-pi-qrecal-cv2.5-lite.md](evidencia/exp-fusion-psf2/e5-pi-qrecal-cv2.5-lite.md)): candidatos 51,298 → 40,533 y
entregables 24,791 → 19,053 con π = 1; el top-100 entregable sigue entregable.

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

## 12. ranking-v2 y compuerta de valor (**propuesta**, D-230…D-235)

Propuesta del agente-ranking; queda como **propuesta** hasta que el orquestador la adopte. No cambia la definición de
saturación (≤ 2 identidades de proveedor), ni `p_low_saturation`, `is_candidate`, `rank`, `winner_score` o
`verification_status`: añade una compuerta y un segundo orden sobre los candidatos. Código:
`saturation_engine/services/winners_v2/ranking.py`; comando `score_winners_v2 --ranking ranking-v2 [--ranking-only]`;
informe `scripts/ranking_report.py`; exportación `scripts/export_winners_for_tester.py`. Evidencia:
[2026-09-25-ranking-v2.md](evidencia/2026-09-25-ranking-v2.md) e [informe sobre `cv2.3`](evidencia/ranking-v2/informe-cv2.3.md).

### 12.1 El problema (H-214, H-260)

En `cv2.3` los 50 primeros candidatos por `rank` son artículos baratos (precio del proveedor p50 = 7,250 COP frente a
39,600 de todos los candidatos) con un precio sugerido inflado (sugerido / venta p50 = 7.14; los 50 están por encima del
p95 del catálogo, 3.21, y 47 por encima del p99, 5.23). La causa está en §5: con `P(S ≤ 2)` en su techo (0.9995) para
miles de candidatos, el término `0.02 · margen` decide el orden, y el margen **relativo** más alto lo tienen los
artículos de 1,000–10,000 COP con un sugerido de 6–10 ×. Solo 8 de esos 50 pasan la compuerta de abajo. En señales del
listado (VARIABLE, fotos, VERIFIED) no son peores que el «grupo de valor» (precio ≥ 30,000 y margen ≥ 0.40): lo que les
falta es valor por venta.

### 12.2 Compuerta de valor (`value_gate`, D-231, D-232)

Un candidato es **entregable** (`is_deliverable`) si ninguna regla lo excluye; `ranking_breakdown.gate.failed` guarda
**todas** las que fallan. Umbrales en `RANKINGS["ranking-v2"]["gate"]`. Cifras de `cv2.3` (16,961 candidatos,
escritura de las 11:19, [JSON](evidencia/ranking-v2/score-cv2.3-ranking-only.json)):

| regla (`gate.failed`) | umbral | justificación | excluye (solo ella) |
|---|---|---|---:|
| `listing_kind` | listado representativo `PRODUCT` y ≥ 1 listado vendible | higiene (docs/hygiene.md); los candidatos ya son `PRODUCT` por construcción: es una guarda | 0 (0) |
| `precio_bajo` | precio del proveedor (mediana de los listados vendibles) ≥ **17,000 COP** | p20 del precio de los candidatos de `cv2.3` (el ejemplo del encargo) | 3,275 (2,550) |
| `margen_bajo` | (sugerido − venta) / sugerido (`margin_est`) ≥ **0.20** | 0.20 = sugerido 1.25 × venta, el p25 del cociente en el catálogo (1.251): se excluye el cuartil inferior | 3,445 (2,668) |
| `margen_desconocido` | hay un sugerido plausible (≥ 1,000 COP y margen ≤ 0.90) | sin sugerido no hay margen que mostrar al tester | 894 (680) |
| `sin_stock` | stock total > 0 (`warehouse_product[].stock` + `variations[].stock`) | nada que vender hoy; casi nunca ocurre (H-075) | 3 (0) |
| `titulo_generico` | ≥ **2** palabras informativas (≤ 1 es genérico) | D-232: con el «≤ 2» del encargo habría 1,551 entregables menos, en su mayoría productos concretos («cepillo exfoliante», «ventilador pedestal 10»; muestra del informe §4.2) | 952 (556) |
| `sin_foto` | algún listado con foto resoluble (`image_urls.resolve_image_url`) cuyas descargas de hoy no fallaron todas | una foto rota o ausente no se puede evaluar; las descargas de hoy (`image_hashes`) pesan más que un embedding visual antiguo (H-266) | 466 (187) |

**Entregables en `cv2.3`: 9,182 de 16,961 (54.1 %).** Palabra informativa: ≥ 3 caracteres, ≥ 2 letras, no está en
`ranking.UNINFORMATIVE` (palabras funcionales, unidades y marketing: «super», «nuevo», «original», «promo»…), sin
repetir; sobre el `title_core` del listado representativo o el título canónico si da más. Foto: `ok` (un hash OK hoy,
o embedding visual sin descargas fallidas), `unchecked` (URL resoluble nunca descargada: pasa), `broken` (todas las
descargas de hoy fallaron, aunque haya embedding) o `none`. La foto mostrada es la primera que descargó bien (la
principal primero); si no hay, la principal resuelta.
Sensibilidad de cada umbral: [informe §4.1](evidencia/ranking-v2/informe-cv2.3.md).

**Economía externa de un pedido contraentrega en Colombia (D-409, H-424; fuentes secundarias, no auditadas).**
Ninguna cifra de esta tabla sale de Dropi ni de datos propios de MSE: son de blogs especializados en dropshipping
contraentrega LATAM (bibliografía completa en
[research 06 §2.2](research/06-inventario-privado-baratijas-nombres-2026-09-28.md)), citadas aquí para que la
próxima sesión no rehaga la búsqueda y quede explícito qué falta verificar con datos propios (una campaña real de
MSE o del dueño):

| concepto | rango citado (COP) | fuente |
|---|---:|---|
| flete urbano, hasta 1 kg | 10,500–15,000 | blogs de dropshipping contraentrega LATAM |
| flete zona especial / rural | 18,000–25,000 | ídem |
| comisión de la transportadora por recaudo contraentrega | 3–5 % del valor declarado (mínimo ≈ 3,000) | ídem |
| comisión de la plataforma (Dropi) | 3–7 % del valor del producto | ídem |
| costo por compra (CPA), Meta/TikTok Ads | 15,000–30,000 (un caso: 18,000–28,000 para productos de 90,000–180,000) | ídem |
| costo de confirmar un pedido | 1,000–5,000 | ídem |
| tasa de entrega | 65–80 % con confirmación previa; 50–60 % sin ella | ídem |
| costo logístico de una devolución | 15,000–35,000 | ídem |
| costo de las novedades por pedido entregado (ejemplo propio de un autor, 75 % de entrega) | 26,831 | un caso citado, no un promedio del sector |

**Cálculo propio (no de una fuente única), a partir de las filas de arriba:** un pedido entregado carga entre
≈ 30,500 y ≈ 65,800 COP de costos antes de ganancia. Comparado con la mediana de margen absoluto de los 22,710
entregables de `cv2.7` (30,900 COP, H-423): la mitad de los entregables actuales apenas cubriría esos costos en el
mejor de los casos. Es el contexto que motivó el piso `margin_abs_min_cop` de `ranking-v3` (§12.9): 20,000 COP queda
por debajo del rango citado a propósito (es un **mínimo** — «no baratija» —, no una meta de rentabilidad; ver H-424 y
D-393). **No verificado con datos propios de MSE ni de Dropi**: una campaña real es el siguiente paso si se quiere
una cifra propia en vez de citada.

### 12.3 Orden `winner_score_v2` (D-233)

Lexicográfico, codificado en un número para que la API pueda ordenar:

```
winner_score_v2 = banda + cubeta_margen / 10 + señales / 100 + fracción_margen / 10⁴
rank_v2 = 1…M entre los entregables por (−winner_score_v2, −P(S≤2), product_id más antiguo, cluster_id)
```

| nivel | valores | qué es y por qué |
|---|---|---|
| (i) `banda` | 5…1 | riesgo de saturación: lfdr = 1 − P(S ≤ 2) ≤ 0.01, 0.02, 0.05, 0.10, 0.20 (serie 1-2-5; la FDR ya limita a lfdr ≤ 0.20). Va **primero**: la regla del dueño es la saturación, y un candidato de una banda más segura siempre queda delante. Dentro de una banda el riesgo difiere en menos de un factor 2-2.5, que no justifica anteponerlo al valor |
| (ii) `cubeta_margen` | 0…5 | margen **absoluto acotado** por venta: mediana de `min(sugerido, 3.2 × venta) − venta`. 3.2 = p95 del cociente sugerido / venta del catálogo: el sugerido lo pone el proveedor y por encima de ese cociente no se cree. Cubetas que se duplican: ≥ 5,000 · 10,000 · 20,000 · 40,000 · 80,000 COP; 80,000 = p95 del margen acotado de los candidatos, el tope. Duplicar el margen es una diferencia que un dropshipper nota; dentro de un factor 2 deciden las señales |
| (iii) `señales` | 0…4 | producto establecido, una por señal: VARIABLE con ≥ 2 variaciones; proveedor `user_verified`; ≥ 3 fotos (`product_images`); stock total ≥ 100 (la mediana de los candidatos, 104). El plan del proveedor **no** es señal: 97.5 % de los proveedores y 98 % de los candidatos son «SUPPLIER PREMIUM» (H-263). «stock > 0» ya lo exige la compuerta |
| (iv) `fracción_margen` | [0, 1) | margen acotado / 80,000 (≤ 0.999999): entre dos candidatos de la misma banda, cubeta y señales, el de más margen |
| desempate | — | P(S ≤ 2) (continuo) y luego el `product_id` más antiguo del clúster (el id crece con el tiempo: el listado que lleva más tiempo activo), `cluster_id`. Se registra en `ranking_breakdown.order.tie_break`, nunca en el puntaje |

No hay pesos: cada nivel solo cuenta cuando los anteriores empatan, y los cortes salen de percentiles medidos (catálogo
o candidatos) o de la serie 1-2-5 / ×2. Consecuencia buscada: un candidato de la banda 4 con un margen enorme queda
detrás de cualquiera de la banda 5; una réplica barata con un sugerido de 10 × ya no sube, porque su margen se acota a
2.2 × su precio.

### 12.4 Persistencia, comando y API (D-230, D-234)

- Migración `0024_winner_ranking_v2`: `winners_v2.is_deliverable`, `winner_score_v2`, `rank_v2`, `ranking_version`,
  `ranking_breakdown` (todas nulas = el build no se ordenó con ranking-v2) e índice parcial
  `(build_version, rank_v2) WHERE is_deliverable`.
- `score_winners_v2 --ranking ranking-v1` (defecto): el comportamiento de siempre; tras una repuntuación las columnas
  nuevas quedan en `NULL` (describirían otra puntuación). `--ranking ranking-v2`: además calcula y escribe las cinco.
  `--ranking-only` (con `ranking-v2`): **no repuntúa**; lee `is_candidate` y `p_low_saturation` de las filas guardadas y
  escribe solo las cinco columnas (ni `updated_at`): así se ordenó `cv2.3`, publicado, sin tocar su v1 (huella md5 de las
  columnas v1 idéntica antes y después, evidencia §3).
- `ranking_breakdown`: `version`, `candidate`, `gate` (`passed`, `failed`, `values`: precio, sugerido, márgenes,
  cociente, stock, palabras del título, estado y URL de la foto, tipos, variaciones, fotos, verificado, listados) y
  `order` (fórmula, banda, lfdr, margen acotado, cubeta, fracción, señales y, si aplica, `tie_break`). Va en su propia
  columna para no reescribir `breakdown` de un build publicado.
- API: `/api/v2/winners/?deliverable=1|0` y `ordering=rank_v2|score_v2`; tarjetas con `is_deliverable`,
  `winner_score_v2`, `rank_v2`, `ranking_version`, `gate_failed`; el detalle trae el bloque `ranking`
  ([ui-v2.md](ui-v2.md)). UI: casilla «entregables» y orden «Ranking v2 (valor)».

### 12.5 Resultado en `cv2.3` (H-267)

Top-10 antes y después (copiado de las §6–§7 del [informe](evidencia/ranking-v2/informe-cv2.3.md), 11:19; precios en
COP del proveedor / sugerido; todos tienen 1 proveedor y 1 cuenta):

| # | v1 (`rank`) | precio / sugerido | v2 (`rank_v2`) | precio / sugerido |
|---:|---|---|---|---|
| 1 | pin de uñas | 2,500 / 25,000 | reloj joefox metálico hombre | 62,000 / 159,900 |
| 2 | power sex | 4,000 / 40,000 | nike air | 78,000 / 160,000 |
| 3 | control remoto smart tv curvo | 6,900 / 59,900 | camiseta centen + balón fut | 68,000 / 200,000 |
| 4 | royal-winter-cap | 10,000 / 89,900 | vibrador conejo recargable | 67,600 / 174,000 |
| 5 | super removedor de uñas | 1,000 / 10,000 | lipoblue boost | 65,000 / 150,000 |
| 6 | esfero encauchetado dinosaurio | 2,500 / 23,000 | asador tipo barril acero inox | 500,000 / 625,000 |
| 7 | calzado zapato ortopédico versalles | 64,900 / 640,900 | reloj joefox rin giratorio | 75,000 / 159,900 |
| 8 | reloj pulsera tipo joya en estuche | 17,000 / 79,900 | reloj reward metal cronógrafo | 90,000 / 180,000 |
| 9 | malla metálica pajarito 1/2 x 30 m | 20,000 / 200,000 | k5 reloj matrix + linterna | 58,000 / 139,900 |
| 10 | billetera cuero castell trama | 38,000 / 135,600 | smarth g force | 190,000 / 280,000 |

Los 10 de v2 están en la banda 5 y la cubeta 5 con 3–4 señales. Solo 2 clústeres coinciden entre los top-50. El
top-100 entregable, con foto, enlace a Dropi y columnas para el veredicto, está en
[tester/cv2.3/ganadores.md](evidencia/tester/cv2.3/ganadores.md); sus 100 fotos respondieron 200 a un `HEAD` a las 11:21
([lista](evidencia/ranking-v2/fotos-head-cv2.3.txt)). Es una **prueba del script**: `cv2.3` no se entrega al tester
(H-214).

### 12.6 Limitaciones

1. **Lee los listados de hoy.** Precio, stock, fotos y hashes salen de `products` / `image_hashes` en el momento de
   correr, no de la foto del build: entre las 10:52 ([borrador](evidencia/ranking-v2/informe-cv2.3-1052-borrador.md)) y
   las 10:57 (primera escritura) los entregables de `cv2.3` pasaron de 9,231 a 9,265 y `sin_foto` de 314 a 257 mientras
   corrían el loader y los hashes (H-265); con la regla de foto corregida (H-266), las escrituras de las 11:10 y las 11:19
   dejan 9,184 y 9,182. `ranking_breakdown.gate.values` guarda lo que
   se usó. Repetir `--ranking-only` tras cada refresco.
2. **No hay demanda.** El orden sigue sin ventas ni series de stock (§9.6); «señales de producto establecido» son
   indicios de inversión del proveedor, no de ventas.
3. **Réplicas de marca y productos con restricciones de anuncios** (relojes «Rolex», «Cartier», polos «Lacoste», juguetes
   sexuales) llegan arriba (H-264): la compuerta no los detecta y pueden ser inviables para pautar. El tester lo dirá; una
   regla de marcas es el siguiente paso si se confirma.
4. **El sugerido lo pone el proveedor.** El margen acotado corta el sugerido a 3.2 × el precio, pero no detecta un sugerido
   bajo que el dropshipper puede superar: un listado con margen sugerido < 0.20 queda fuera aunque se pueda vender más caro.
5. **Título genérico** es una heurística léxica: «creatina», «batidora» (1 palabra) quedan fuera y «cable auxiliar»
   (2 palabras) pasa esta regla (lo excluye el precio).
6. **π ≈ 0.11** (H-214): la compuerta no arregla que `cv2.3` se construyó sobre el 11 % del catálogo; la lista útil es la
   del build sobre el catálogo completo.

### 12.7 `ranking-v2m`: la compuerta `sin_foto` ve las fotos marcador (**propuesta**, D-332)

`RANKINGS["ranking-v2m"]` = ranking-v2 con `gate.exclude_placeholder_photo = True` (lo único distinto; el orden no cambia).
Un listado cuya foto principal es un marcador («PRODUCTO PRIVADO», «imagen no disponible», logo de tienda, tabla de medidas,
cuadro en blanco; la misma detección que `bands-v3`, `image_duplicates.placeholder_main_images(small_files=False)`,
[cluster-v2.md §10.2](cluster-v2.md)) no cuenta como foto:

- si otro listado del clúster tiene foto válida, el candidato pasa y la tarjeta muestra esa foto;
- si todos los listados con URL tienen marcador, `photo_status = placeholder` y el candidato falla `sin_foto`;
- `ranking_breakdown.gate.values.photo_placeholders` cuenta los listados con marcador (con ranking-v2 vale 0: la detección solo
  corre con la compuerta activa); el resumen del comando trae `ranking.photo_placeholder` (candidatos con algún listado marcador,
  con todos, y si la compuerta los contó).

En `cv2.5` (24,791 entregables de ranking-v2): 211 tienen algún listado con foto marcador y **204 dejarían de ser entregables**,
ninguno del top-100 (H-364; [evidencia §5.3](evidencia/2026-09-26-bands-v3.md)). `ranking-v2` no cambia: sus filas escritas
siguen significando lo mismo (`ranking_version` distingue las dos). Uso: `score_winners_v2 --build <b> --ranking ranking-v2m
[--ranking-only]`; se recomienda junto con `--bands bands-v3` en el build (D-333): la guarda de marcador de las bandas puede
soltar candidatos cuya única foto es el banner y esta compuerta los saca de la lista.

### 12.8 Cómo re-ejecutar (ranking-v2 y ranking-v2m)

```bash
py manage.py migrate saturation_engine 0024
py manage.py score_winners_v2 --build cv2.3 --ranking ranking-v2 --ranking-only [--dry-run] [--json-out r.json]
py manage.py score_winners_v2 --build cv2.5 --ranking ranking-v2          # build nuevo: v1 + ranking-v2
py scripts/ranking_report.py --build cv2.3 --top 50 --all-builds --out docs/evidencia/ranking-v2/informe-cv2.3.md
py scripts/export_winners_for_tester.py --build cv2.3 --top 100 --deliverable-only --out docs/evidencia/tester/cv2.3/
py manage.py score_winners_v2 --build cv2.5 --ranking ranking-v2m --ranking-only --dry-run   # D-332 (propuesta)
py -m pytest -q tests/test_winners_v2_ranking.py tests/test_api_v2.py tests/test_placeholder_photos.py
```

### 12.9 `ranking-v3`: sin piso de precio, con piso de margen absoluto de 20,000 COP (D-393, adopta D-404/D-405)

`RANKINGS["ranking-v3"]` = `ranking-v2m` con dos cambios en la compuerta (el orden no cambia):
`gate.sale_price_min_cop = None` (la regla se apaga entera: el motivo `precio_bajo` **nunca** sale, ni siquiera
cuando el precio de venta es desconocido — eso ya lo cubre `margen_desconocido`) y un gate nuevo
`gate.margin_abs_min_cop = 20,000.0` (motivo nuevo `margen_absoluto_bajo`, añadido al final de `GATE_REASONS` /
`REASON_LABELS` para no romper el orden de columnas de los informes existentes): si `f.margin_abs` (mediana cruda de
`sugerido − venta` sobre los listados vendibles, sin el `markup_cap` del orden) es conocido y menor a 20,000, el
candidato queda excluido. `margin_rel_min` sigue en 0.20, sin cambios frente a `ranking-v2m`.

**Por qué (research 06, H-414, H-415, H-420…H-429).** `sale_price_min_cop` (17,000 COP) confundía «barato» con
«baratija»: el producto 136588 («medias terapia magnética», H-415/H-422) cuesta 6,000 COP, se sugiere a 49,900
(margen absoluto 43,900 COP, relativo 0.88) y tenía 1,534 unidades rotadas de inventario privado (H-414, señal de
demanda no confirmada con Dropi) — quedaba excluido **solo** por el piso de precio. De seis compuertas alternativas
simuladas (H-429), solo quitar el piso de precio y exigir margen absoluto ≥ 20,000 COP (además del relativo ≥ 0.20)
rescata ese caso sin rescatar también uno de margen real bajo (2011689, margen absoluto 5,699 COP, H-422). El piso de
20,000 es un **mínimo** («no baratija»), no una meta de rentabilidad: queda por debajo del rango de costos externos
citado en H-424 (§12.2); la UI deja subirlo (explorador del agente-ui-filtros).

**Validación D-405 sobre `cv2.7`, solo lectura** (simulada desde `ranking_breakdown` de `ranking-v2m` ya persistido,
sin repuntuar; comandos, SQL y salidas completas en
[2026-09-28-ranking-v3.md](evidencia/2026-09-28-ranking-v3.md)):

| medición | `ranking-v2m` (hoy) | `ranking-v3` (simulado) |
|---|---:|---:|
| Entregables de `cv2.7` (49,802 candidatos) | 22,710 | **20,457** (−9.9 %; 4,516 pierden, 2,263 ganan) — confirma H-429(E) exacto |
| De los 792 clústeres de 1 proveedor con rotación de inventario privado ≥ 50 (H-414/H-415) | 117 (confirma H-415) | **129** (+12 netos: 36 ganan, todos por `precio_bajo` solo y con margen absoluto sano 20,000–76,000; 24 pierden, incl. el de mayor rotación del conjunto, 4,248 unidades, margen absoluto 15,500) |
| Entregables con costo del proveedor < 5,000 COP | — | **57** (0.28 %; confirma H-422/H-429 exacto) |

Los 36 rescates de alta rotación cumplen el criterio de D-405 (margen absoluto sano, no un rescate solo por precio
bajo). Revisión a ojo de los 57 baratos: 53 son bisutería/ferretería menor plausible; 2 dudosos (un título que
describe un empaque de envío, no el producto; un título con un carácter roto). **Patrón no resuelto (H-468,
propuesta D-445, no implementada):** las 57 filas baratas deben su margen absoluto a un sugerido inflado 5.0–10.0×
la venta — por encima del `markup_cap` (3.2×) que el propio orden ya usa para no creerle al sugerido más allá de ese
punto (§12.3) — así que si el piso se aplicara al margen **acotado** en vez del crudo, ninguna de las 57 pasaría (y
tampoco una parte de los 36 rescates de rotación, que tienen un patrón más moderado pero igual mayoría por encima de
3.2×). Queda como medición pendiente antes de decidir si el piso necesita esa guarda.

Uso: `score_winners_v2 --build <b> --ranking ranking-v3 [--ranking-only]`; el informe y la exportación al tester
(`ranking_report.py --ranking ranking-v3`, `export_winners_for_tester.py`, que lee el `ranking_version` persistido)
ya lo reconocen sin cambios propios. Tests: `tests/test_winners_v2_ranking.py` (compuerta pura y comando de extremo
a extremo); los 134 tests preexistentes de ranking/API/fotos-marcador no cambian de resultado (regresión).

### 12.9.1 Desempate por demanda del inventario privado (D-468, H-500…H-503; **propuesta** D-480)

Dentro del mismo `winner_score_v2`, **solo `ranking-v3`** cambia el desempate del §12.3 (`p_low` desc, `product_id`
más antiguo, `cluster_id`) por esta cadena, evaluada antes de `p_low`:

```
(1) rotación de demanda del clúster (H-414: Σ max(last_quantity_separed − stock, 0))   descendente
(2) usuarios con inventario privado del clúster (distintos, sin el proveedor)           descendente
(3) P(S ≤ 2) continuo (p_low)                                                           descendente
(4) product_id más antiguo del clúster                                                  ascendente
(5) cluster_id                                                                          ascendente
```

registrado en `ranking_breakdown.order.tie_break` (`demand_rotation`, `demand_users`, `p_low`, `product_id`).
`ranking-v1`, `ranking-v2` y `ranking-v2m` **no cambian**: ordenan exactamente igual que antes de D-468 (regresión
probada: `test_rank_build_ranking_v2_and_v2m_ignore_demand_even_if_given`). `load_demand_features` (`ranking.py`)
trae la demanda con **una sola consulta por build** (no por clúster), reutilizando `tester_export.
summarize_private_inventory` / `PrivateInventory` en vez de duplicar la fórmula de rotación (mismo join que
`explorer.attach_demand`, D-425, sobre otro conjunto de clústeres); `score_winners_v2` y `ranking_report.py` la
cargan solo cuando `--ranking ranking-v3`.

**Por qué (H-483, H-414).** El orden de `winner_score_v2` es grueso: en `cv2.7` los 1,223 primeros puestos de
`rank_v2` comparten solo 4 valores, y hoy el empate lo decide el `cluster_id` — arbitrario. La rotación del
inventario privado (H-414) es el primer indicio de demanda real que tiene el pipeline sin ventas de Dropi.

**Medición sobre `cv2.7`, solo lectura, sin repuntuar** (simulación en memoria con `rank_v2`/`winner_score_v2`
persistidos de `ranking-v2m` — la fórmula del puntaje es idéntica en `ranking-v2`/`v2m`/`v3` — más la demanda
calculada hoy; método y script completos en
[2026-09-28-ranking-v3-demanda.md](evidencia/2026-09-28-ranking-v3-demanda.md)):

| medición | valor |
|---|---:|
| Filas del grupo de empate en el límite del top-100 (único que puede moverse; `winner_score_v2 = 3.5201`) | 140 (rangos 21…160) |
| Cambian de conjunto en el top-100 (salen + entran) | **3 / 100 (3.0 %)** |
| Clústeres con alguna entrada de inventario privado en el top-100 | actual 4 → nuevo **7** |
| Clústeres con rotación > 0 en el top-100 | actual 1 → nuevo 1 (el único ya estaba dentro) |

Efecto pequeño porque la demanda es escasa en la cabeza de `cv2.7` (7 de los 160 primeros clústeres tienen alguna
entrada, 1 tiene rotación > 0), pero nunca perverso: solo adelanta candidatos con alguna señal de demanda real
frente a otros sin ninguna, nunca al revés, y no toca bandas, compuerta ni el conjunto de entregables. D-480
(propuesta): que `cv2.8` use este desempate junto con `ranking-v3` (D-393/D-405), sin un flag adicional. Tests:
`py -m pytest -q tests/test_winners_v2_ranking.py` → 35 passed (31 antes + 4 nuevos); suite completa del worktree
`feat/ranking-v3-demanda` → 1,341 passed.

### 12.10 `ranking-v4`: valor por costo y posición de precio, sin el precio sugerido (D-472 (a); **propuesta** D-500…D-504)

Pedido del dueño (28 sep): el sugerido del proveedor —y la «ganancia» que sale de él— suele estar inflado; solo es
fiable lo que el proveedor cobra. Medido (H-520, [evidencia](evidencia/2026-09-28-ranking-v4.md) §1): sugerido/costo
p50 1.55×, p95 3.20×, pero p90 8.46× bajo 5,000 COP y > 3.2× en el 22 % de lo que cuesta < 10,000; entre proveedores
del **mismo** producto (17,645 clústeres de `cv2.7` con ≥ 2 identidades) el sugerido varía **más** que el costo (máx/mín
mediano 1.545 frente a 1.379; más disperso en el 60.9 %) y la ganancia prometida difiere ≥ 20,000 COP en la mitad de
los clústeres. No es un precio de mercado; no se usa para filtrar ni ordenar, y no se deriva de él ningún «precio de
mercado estimado».

`RANKINGS["ranking-v4"]` = `ranking-v3` sin ninguna regla ni término que lea el sugerido:

- **Compuerta**: las reglas de v2m sin precio (`listing_kind`, `sin_stock`, `titulo_generico`, `sin_foto` con fotos
  marcador) y `gate.cost`: `costo_desconocido` (sin listado ≥ 1,000 COP); `costo_alto` (> 150,000: el ticket típico
  contraentrega, research 06); `baratija` (costo + 30,500 > 3.2 × costo de referencia — 30,500 = costo mínimo de un
  pedido contraentrega entregado, H-424; 3.2 = p95 de los propios sugeridos; referencia = mediana de los parecidos si son
  comparables, si no el propio costo —entonces costo < 13,864—; dispensada con rotación ≥ 50); `caro_para_su_tipo`
  (≥ 10 parecidos y costo ≥ 2 × su mediana). Sin `margen_bajo`, `margen_desconocido` ni `margen_absoluto_bajo`.
- **Parecidos** (`ranking.load_price_peers`, H-522): vecinos de `candidate_pairs` por carriles de título
  (`title_knn_bge`, `title_knn_minilm`, `title_core_exact`) de los listados vendibles del clúster, vendibles, fuera del
  clúster y de **otra** identidad. **Comparables** si son ≥ 5 y el costo es ≥ 0.5 × su mediana (solo el 1.1 % de los
  proveedores del mismo producto están por debajo; más barato que eso es otro producto). 94 % de los candidatos de
  `cv2.7` tienen ≥ 5 parecidos (mediana 67); 75 % son comparables.
- **Orden**: `winner_score_v2 = banda + cubeta_posición/10 + señales/100 + fracción_posición/10⁴`; cubeta 5 = entre el
  20 % más barato de sus parecidos … 1 = el 20 % más caro; 3 = neutra (sin parecidos comparables). Señales: las 4 de v2
  + `demand` (rotación ≥ 1). Desempate de §12.9.1 (demanda, luego `p_low`, `product_id`).
- **Datos secundarios**: `gate.values` conserva sugerido, márgenes y markup, y añade `n_peers`, `peer_cost_median`,
  `peer_cost_p25/p75`, `price_ratio`, `comparable`, `price_position` (solo si comparable) y la demanda. La UI los muestra
  como «Sugerido proveedor* (no verificado)» en gris; la columna principal es **Costo** y **Parecidos**.

**Efecto en `cv2.7`** (simulación de solo lectura, sin repuntuar; [evidencia §4](evidencia/2026-09-28-ranking-v4.md)):

| | `ranking-v3` | `ranking-v4` |
|---|---:|---:|
| Entregables (49,802 candidatos) | 20,457 | **29,032** (siguen 14,458 · salen 5,999 · entran 14,574) |
| De alta rotación (H-415; 418 candidatos de 799 clústeres) | 130 | **328** |
| Costo p50 de los entregables | 42,800 | 32,000 |
| Entregables con sugerido ≥ 5× el costo | 2.2 % | 0.6 % |

Un primer diseño (`tipo_baratija` = mediana de los parecidos < 14,000, posición sin la regla de comparables) daba 35,105
entregables con un top-20 de artículos de 1,000–2,500 COP «más baratos que su tipo» porque sus vecinos eran otros
productos (H-523); se reemplazó. `ranking-v1`…`v3` no cambian (regresión: `tests/test_winners_v2_ranking*.py`).

Uso: `score_winners_v2 --build <b> --ranking ranking-v4 [--ranking-only]` y `--explorer-only --explorer-gate
ranking-v4`; API `ordering=cost|position`, `max_position`. Con `OPENBLAS_NUM_THREADS=1` el proceso compromete ≈ 1 GB
menos (H-524). Tests: `tests/test_winners_v2_ranking_v4.py` (33), `tests/test_api_v2.py`.

### 12.11 `ranking-v4f`: `sin_foto` también ve los listados sin ninguna foto real (**propuesta** D-545…D-548)

H-537: ganadores cuya única foto es un logo, un letrero «PRIVADO» o una captura de pantalla; la regla por pHash de
D-332 no los ve y, sin foto, no se emparejan con nada (parecen únicos). `ranking-v4f` = `ranking-v4` +
`gate.exclude_non_product_photo` + `gate.photo_detector` (`foto-siglip-lr-v1`): un listado cuyas imágenes clasificadas
en `photo_content` no muestran ninguna el producto se trata como un marcador; si no queda ningún listado del clúster
con foto, el estado es `no_producto` y falla `sin_foto` (`gate.values.photo_not_product` cuenta esos listados). Un
listado sin imágenes clasificadas no se juzga por esta regla. Nada más cambia.

El detector (`services/photo_content.py`, H-565, H-567) no descarga nada: una regresión logística sobre la similitud
texto-imagen de SigLIP entre el embedding guardado de cada imagen y 64 frases («a company logo», «the words PRODUCTO
PRIVADO», «a screenshot of a sales dashboard», «a photo of a physical product»…), colapsada en un vector que
PostgreSQL aplica con pgvector. `mark_photo_content` llena la tabla (idempotente); `fit_photo_detector` lo reajusta.
Umbral 4: precisión 0.98 por imagen (muestra apartada) y 0.97 por producto (entregables de `cv2.8`, H-568). En
`cv2.8` caen 175 de 26,890 entregables, los 4 de H-537 en el top-100 y 7 en el top-1000 (H-569). Limitación: H-566.

Uso: `mark_photo_content`, luego `score_winners_v2 --build <b> --ranking ranking-v4f [--ranking-only]` y
`--explorer-only --explorer-gate ranking-v4f`; informe `scripts/foto_valida_report.py --build <b>`. Tests:
`tests/test_photo_content.py` (16). Evidencia: [2026-09-28-foto-valida.md](evidencia/2026-09-28-foto-valida.md).

## 13. Base de verificación `claude` y etiquetas superpuestas al build (`wv2.4`, **propuesta** D-321)

**Problema.** En `cv2.5` el 39 % de los candidatos (20,200) sale VERIFIED o UNVERIFIED sin que nadie haya mirado un par, y
de los VERIFIED la base es `none` en 18,638 (auditoría 2, H-31x). La cola `verif` ([etiquetas-claude.md §2.5](etiquetas-claude.md),
D-320) lleva al anotador Claude los pares de la cabeza de la lista; `wv2.4` hace que esas etiquetas cuenten y se vean.

**Qué cambia en `score_winners_v2`** (`services/winners_v2/scoring.py`, `evidence.py`, `stats.py`):

1. **Fuente de cada veredicto.** `PairEvidence.verdict_source` = `JUDGE`, `HUMAN` o `CLAUDE`. En el camino con
   `pair_decisions`, una razón `HUMAN_*` es `CLAUDE` si `band_source = 'CLAUDE'` (si no, `HUMAN`: builds anteriores a la
   columna); el resto de veredictos son del juez. En el camino de respaldo, la fuente sale de `pair_labels`.
2. **Etiquetas superpuestas (`label_overlay`, defecto; `--no-label-overlay` lo apaga).** Las etiquetas HUMAN y CLAUDE de
   `pair_labels` que existen **al puntuar** (HUMAN > CLAUDE, mayoría dentro de cada fuente, como el clusterizador)
   deciden sus pares aunque el build no las viera: SAME/VARIANT ⇒ ACCEPT `HUMAN_SAME` (unidad «juzgada igual»),
   DIFFERENT ⇒ REJECT `HUMAN_DIFFERENT` (resuelto). Un par etiquetado que el build no cargó (un REJECT de regla, un vecino
   de texto que no es par candidato) se añade con su `band_initial` y señales si existen. Así un lote `verif` importado
   después del build decide a sus candidatos **sin reconstruir los clústeres** (los clústeres no cambian: un SAME entre
   dos clústeres queda como unidad pendiente con q = `q_judged_same` = 0.9, igual que un SAME del juez sin fusionar).
   `summary.label_overlay` = `{enabled, labels, overridden, added, by_source}`.
3. **Estado.** Sin cambios para los pares grises (PENDING mientras quede uno sin decidir); un clúster solo texto
   (UNVERIFIED) pasa a VERIFIED si una etiqueta decidió alguno de sus pares externos (`verification_status(...,
   n_label_examined)`): la cola `verif` le buscó vecinos por título y los miró con fotos.
4. **Base** (`evidence.verification_basis`, guardada en `breakdown.verification_basis`):

| base | cuándo |
|---|---|
| `judge` | solo veredictos del juez en pares grises o etiquetas HUMAN (cualquier banda) |
| `scorer` | solo `SCORER_*` en pares grises |
| `claude` | solo etiquetas CLAUDE (cualquier banda: también REJECT de regla y vecinos de texto de la cola `verif`) |
| `mixed` | más de una de las tres |
| `none` | ninguna: no había nada dudoso, o nadie lo miró |

   `breakdown.pending` añade `pairs_claude`, `gray_claude`, `pairs_human`, `gray_human` y `pairs_labeled`;
   `breakdown.n_pairs_claude` = pares externos decididos por Claude; el paso `candidates` del log lo dice y cada ejemplo
   lleva `verdict_source`. `summary.candidates_by_basis` cuenta los candidatos por `estado:base`.
5. **Versión** `wv2.4` en `breakdown.params.version` (con `params.label_overlay`); la puntuación y la selección son las
   de `wv2.3` salvo por las etiquetas que ahora cuentan.

**API y tester.** La API toma `breakdown.verification_basis` si está y, en filas anteriores, la deriva de los conteos
(`?basis=claude` solo encuentra filas de `wv2.4`); tarjetas, resúmenes y detalle traen `n_pairs_claude`
([ui-v2.md](ui-v2.md)). `export_winners_for_tester.py` añade las columnas `base_verificacion` y `pares_claude`, la tabla
muestra «VERIFIED (claude)» y la cabecera cuenta las bases.

**Riesgos.** (1) Circularidad: Claude verifica con el mismo criterio con que se miden las etiquetas; la prueba externa es
el tester y el acuerdo HUMAN–CLAUDE (D-194). (2) Repuntuar un build **publicado** con etiquetas nuevas cambia su lista
(candidatos REJECTED, `p_low` y `rank_v2`): correr antes con `--dry-run --json-out` y anotarlo en la cronología;
`--no-label-overlay` reproduce `wv2.3`. (3) Un SAME con un listado cargado después del corte (vecino de texto fuera del
build) cuenta como proveedor nuevo: es un proveedor real hoy, pero la foto del build no lo tenía (π).

```bash
py manage.py score_winners_v2 --build cv2.5 --ranking ranking-v2 --dry-run --json-out <scratch>/wv24.json
py manage.py score_winners_v2 --build cv2.5 --ranking ranking-v2 [--no-label-overlay]
py -m pytest -q tests/test_winners_v2_claude_basis.py tests/test_verif_queue.py
```

## 14. Explorador por saturación `sat-v1`: P(S ≤ m) para m = 1…4 (**vigente** desde D-397; vista inicial de `/v2/ganadores` desde D-470)

Propuesta del agente-ui-filtros (noche del 27→28 de septiembre). Pedido del dueño: «pocos proveedores» es relativo
(unos dropshippers aceptan 2, otros 3 o 4) y la página debe dejar elegir y filtrar por puntaje, número de proveedores y
margen, descartando baratijas. En `cv2.7` todos los candidatos tienen k = 1 (H-410): el producto solo ofrecía «un
proveedor». No cambia nada de v1 ni de ranking-v2: `p_low_saturation`, `is_candidate`, `rank`, `winner_score`,
`verification_status` y las columnas de ranking siguen como se escribieron. Código:
`saturation_engine/services/winners_v2/explorer.py`, `stats.p_le` / `stats.s_credible_interval`, comando
`score_winners_v2 --explorer | --explorer-only`, API `?max_suppliers=` ([ui-v2.md](ui-v2.md)). Evidencia:
[2026-09-28-explorador-saturacion.md](evidencia/2026-09-28-explorador-saturacion.md).

### 14.1 Modelo: el mismo posterior leído en m

- **P(S ≤ m | datos)** = la función de distribución del posterior de la §2 en `m` (`stats.p_le`): mismo prior, π,
  ρ, λ, unidades pendientes `q_j` e identidades `sg-v1`. `P(S ≤ 2)` es exactamente `p_low_saturation`. No hay
  parámetros nuevos.
- **Intervalo creíble 90 % del número real de proveedores** (`stats.s_credible_interval`, colas iguales): `[lo, hi]`
  con `P(S < lo) ≤ 0.05` y `P(S ≤ hi) ≥ 0.95`. La UI lo muestra como «probable: 1–2 (90 %)». Con λ > 0 un clúster de
  k = 2 puede empezar en 1 (un intruso).
- **Elegible para m** (`explorer.eligibility`): lo de v1 con el umbral `m` en vez de 2: ≥ 1 proveedor vendible,
  `min_listings`, algún listado vendible con precio ≥ 1,000 COP (v1 no lo comprobaba detrás de «k > 2»; aquí se
  comprueba siempre), `k ≤ m` y no *rechazado para m* (`k + proveedores_juzgados_iguales ≥ m + 1`; para m = 2 es el
  REJECTED de v1).
- **Seleccionado para m**: la FDR bayesiana de la §4 (α = 0.10, tope local lfdr ≤ 2α = 0.20) sobre los elegibles con
  `p = P(S ≤ m)`. **Para m = 2 la selección es la de v1 (`is_candidate`)**: la vista 2 contiene exactamente la lista
  del tester.
- **Vista «≤ m proveedores»** = clústeres seleccionados para algún `j ≤ m` (`sat_view_m` = el menor): las vistas están
  anidadas, «hasta 3» siempre contiene todo lo de «1» y «hasta 2». La tasa esperada de falsos de la vista bajo «S ≤ m»
  (media de `1 − P(S ≤ m)`) se informa por m (`view_fdr`); como cada miembro seleccionado para `j ≤ m` tiene
  `P(S ≤ m) ≥ P(S ≤ j)`, nunca supera la del conjunto seleccionado para j.

### 14.2 Valor, orden y demanda

- **Compuerta de valor en todo clúster con 1 ≤ k ≤ 4** (la del `ranking_version` del build; `ranking-v2m` en `cv2.7`),
  sea candidato o no: `gate_passed` y los valores (`value_sale_price`, `value_margin_abs`, `value_margin_rel`). Un
  candidato ya evaluado por el ranking conserva esa evaluación (`ranking_breakdown`), así que los entregables de la vista
  2 son los `is_deliverable` del build; el resto se evalúa con los listados de hoy (§12.6, límite 1).
- **Orden de la vista m** (`score_m`, D-422): `banda(P(S ≤ m)) + value_score`, con `value_score = cubeta_margen/10 +
  señales/100 + fracción_margen/10⁴`: la misma forma lexicográfica de `winner_score_v2` (§12.3) con la banda de riesgo
  calculada sobre `1 − P(S ≤ m)`. Sin pesos nuevos. La UI lo llama «puntaje ★» (5,43 = seguridad 5, margen 4, 3 señales).
- **Indicio de demanda** (D-425, H-414): por clúster, dropshippers distintos (que no son el proveedor del listado) con
  el producto en un inventario privado de Dropi (`demand_users`) y unidades que salieron de esos inventarios
  (`demand_units` = Σ max(`last_quantity_separed` − `stock`, 0); semántica inferida, no confirmada). Solo conteos:
  los usuarios nunca salen de la BD. Es orden y filtro opcional (`ordering=demand`, `min_demand`), no entra en
  `score_m`: muchos dropshippers con inventario también es más competencia entre dropshippers.

### 14.3 Dos maneras de calcularlo

1. `score_winners_v2 --explorer` (builds nuevos, p. ej. `cv2.8`): del posterior de la propia corrida; exacto. El
   `breakdown` de cada ganador añade `p_le` y `s_ci90`.
2. `score_winners_v2 --explorer-only` (build ya puntuado, **sin repuntuar**): reconstruye cada posterior desde el
   `breakdown` guardado (k, ρ, λ, prior, π, soporte y las unidades `(q, tamaño)`). `breakdown.pending.units` guarda **como
   mucho 10 unidades** (§8): para esos clústeres las unidades guardadas dan una **cota superior** de P(S ≤ m) (las que
   faltan solo añaden proveedores). Un clúster truncado cuya cota todavía podría entrar en una vista se **re-puntúa**
   con la evidencia de hoy y los parámetros fijados del build (prior, λ, `q` por tramo, `q_accept`, π, recalibración,
   `ps2`; solo los `p_same` de sus pares); los demás conservan la cota (`p_source = upper_bound`) y **no entran en
   ninguna vista** salvo la 2 (la de v1). En todos, `p_le2` es el `p_low_saturation` guardado (exacto). Escribe solo las
   columnas del explorador; un `score_winners_v2` normal sin `--explorer` las borra (describirían otra puntuación).

Persistencia: migración `0025_winner_saturation_explorer` (columnas nulas `p_le1…p_le4`, `sat_view_m`, `gate_passed`,
`value_sale_price`, `value_margin_abs`, `value_margin_rel`, `value_score`, `demand_users`, `demand_units`,
`explorer_version`, `explorer_breakdown`; índice parcial `(build_version, sat_view_m)` creado con `CONCURRENTLY`).
`build_registry.summary["explorer"]` guarda los conteos por m.

### 14.4 Resultado en `cv2.7` (escrito el 27 sep a las 23:21, [evidencia](evidencia/2026-09-28-explorador-saturacion.md))

| m | en la vista | por k | entregables | … con ganancia ≥ 20,000 COP | FDR de la vista |
|---:|---:|---|---:|---:|---:|
| 1 | 34,144 | k=1 | 15,730 | 12,614 | 0.100 |
| 2 | 49,802 (= candidatos v1) | k=1 | 22,710 (= `is_deliverable`) | 18,194 | 0.055 |
| 3 | 56,567 | k=1: 55,486 · k=2: 1,081 | 26,166 | 20,896 | 0.039 |
| 4 | 61,303 | k=1: 59,729 · k=2: 1,574 | 28,510 | 22,745 | 0.030 |

- Con π = 0.69 un clúster de k = 1 sin parecidos pendientes tiene P(S ≤ 1, 2, 3, 4) = 0.908, 0.978, 0.994, 0.9985: el
  catálogo que no vimos (31 %) puede esconder otro proveedor. Los k = 2 entran recién con m = 3 (669 entregables) y m = 4
  (959). **Ningún k = 3 o 4 entra en «hasta 4»**: su P(S ≤ 4) media es 0.049 / 0.008 y ninguno llega a 0.8 (H-440). Para
  verlos igual, «incluir los inseguros» (`scope=all`) los lista con su probabilidad.
- m = 1 lo limita la FDR del conjunto (0.100, corte 0.837); m = 2…4, el tope local lfdr ≤ 0.20 (corte 0.800). Las vistas
  salen anidadas sin necesidad de la unión (ningún clúster entra solo por anidamiento).
- Huella md5 de las columnas v1 y ranking-v2 de los 116,310 ganadores igual antes y después de escribir; la API por
  defecto devuelve las mismas tarjetas.

### 14.5 Limitaciones

1. **π manda.** Con π = 0.6897 (D-340, D-360) los k ≥ 3 nunca son «pocos» con 80 % de seguridad. Si π sube con el censo
   (segunda pasada del scraper), las vistas 3 y 4 crecen solas; el explorador no fija π.
2. **Identidades.** k cuenta identidades `sg-v1`, que une pocas cuentas del mismo negocio (H-413): algunos k = 2 son un
   solo proveedor con dos cuentas («King Jackets» / «king Jackets COL»). `sg-v2` (D-430…D-433, fusionada después de esta
   rama) debería mejorarlo al repuntuar.
3. **`--explorer-only` sobre un build viejo** mezcla la foto del build (73,723 clústeres exactos) con la evidencia de hoy
   en los 3,398 truncados re-puntuados (deriva de P(S ≤ 2) máx. 0.059 por etiquetas nuevas) y los 37,181 con cota que no
   entran en ninguna vista salvo la 2: alguno podría entrar en la 1, 3 o 4 con la cuenta exacta. `--explorer` en el build
   nuevo no tiene este límite.
4. **La compuerta de los no candidatos** se evalúa con los listados de hoy (§12.6.1); los candidatos conservan la del
   ranking. La compuerta es la de la versión de ranking del build (hoy `ranking-v2m`; con `ranking-v3`, D-393, cambia sola
   al repuntuar): el código no la fija.
5. **Demanda** es un indicio de semántica inferida (H-414) y también mide competencia entre dropshippers; no entra en el
   puntaje.
6. `winners_v2.breakdown` sigue guardando solo 10 unidades pendientes; el explorador de builds nuevos no lo necesita.

### 14.6 Cómo re-ejecutar

```bash
py manage.py migrate saturation_engine 0025
py manage.py score_winners_v2 --build cv2.8 --pair-scores-version ps2 --ranking ranking-v3 --pi <π> --q-logit-shift 1.73 --explorer
py manage.py score_winners_v2 --build cv2.7 --explorer-only [--dry-run] [--explorer-no-reload] [--explorer-gate ranking-v2m] --json-out r.json
py scripts/explorer_report.py --build cv2.7 --min-margin 20000 --sample 10 --out docs/evidencia/explorador-saturacion/informe-cv2.7.md
py -m pytest -q tests/test_winners_v2_explorer.py tests/test_api_v2.py
```

`--explorer-only` sobre `cv2.7` tardó 442 s (reconstrucción 131 s, re-puntuación de 3,398 truncados ≈ 197 s, compuerta de
64,500 clústeres ≈ 50 s) más 639 s de escritura, con ≈ 2.4 GB de memoria; comprobar antes la memoria comprometida
(regla del orquestador: lanzar solo con < 50 GB comprometidos).

## 15. Competencia del tipo de producto `tipo-v1` y tipos «de catálogo» (**propuesta**, D-505…D-509)

Pedido del dueño (D-472 (c), D-473, D-515): aunque el modelo exacto tenga 1 proveedor, el **tipo** (relojes de dama,
combos reloj + perfume) lo venden cientos y el cliente compara con todos; y los modelos intercambiables de un mismo
tipo («camisetas verdes, rojas y azules») son **catálogo**, no un producto único con el que casarse. Código:
`services/winners_v2/type_competition.py`, comando `score_type_competition`, API `views/v2/winners.py` y
`views/v2/catalog.py`, UI `SaturationExplorer.jsx`, `WinnersV2.jsx`, `CatalogV2.jsx`. Evidencia:
[2026-09-28-competencia-tipo.md](evidencia/2026-09-28-competencia-tipo.md). No cambia v1, ranking ni `sat-v1`.

### 15.1 Competencia del tipo (por clúster de las vistas)

- **Sustantivo principal** del título (`head_noun`): la primera de sus 4 primeras palabras no genéricas (sin combo, kit,
  x2, códigos, dama/hombre…) que abre títulos de ≥ 3 identidades del build, en singular. El del clúster es el
  mayoritario de sus miembros. La familia `family-v1` no sirve (H-525) y una bola de embeddings sola la mandan las
  palabras de ruido (H-527).
- **Vecindario**: listados vendibles del build con el mismo sustantivo y coseno bge-m3 ≥ **0.62** al centroide de
  títulos del clúster, o coseno ≥ **0.80** con cualquier sustantivo. `type_suppliers` = identidades de proveedor del
  vecindario más las propias; `type_listings` = listados; `type_breakdown` guarda el sustantivo, las identidades de todo
  el sustantivo («393 venden algún reloj»), la rejilla τ = 0.62 / 0.66 / 0.70, el otro proveedor más parecido y hasta
  5 ejemplos.
- **Nivel** (`type_level`): baja ≤ 10, media 11–40, alta > 40 (mediana y ≈ p80 de los entregables de `cv2.7`, H-526);
  NULL («sin determinar») si el título no tiene sustantivo (9 %, H-528).
- Revisión a mano de 30 tipos: 81 % de los vecinos son del mismo tipo; 19 + 2 parciales de 30 agrupaciones con sentido.

### 15.2 Grupos de tipo: «de catálogo» o «héroe» (D-473)

- **Grupo de tipo** (`type_group`): todos los clústeres PRODUCT del build con el mismo sustantivo, partidos por enlace
  promedio (UPGMA) del coseno de sus centroides de título con corte **0.60** (separa consola de carro / de videojuegos,
  peluche de juguete / que respira, reloj de pulso / smartwatch / de pared). Ids propios de cada medición.
- **Clase** (`type_kind`): **catálogo** con ≥ 10 modelos, ≥ 1.6 modelos por proveedor y ≥ 6 proveedores o ≥ 30 modelos (en un tipo de
  catálogo cada proveedor ofrece varios modelos: relojes, camisetas, perfumes, bolsos, gorras); si no, **héroe**
  (H-529: 25/30 en una muestra revisada a mano; 17/18 con los ejemplos del dueño).

### 15.3 Uso en la lista (API y UI)

| parámetro de `/api/v2/winners/` | qué hace |
|---|---|
| `type_level=low,mid,high` | nivel de competencia del tipo (también en los conteos de los chips) |
| `max_type_suppliers=N` | como mucho N proveedores del tipo |
| `ordering=score_type` | con `max_suppliers`: banda de seguridad, luego menos competencia del tipo, luego valor (D-506) |
| `ordering=type` | menos proveedores del tipo primero |
| `exclude_catalog=1` | quita los tipos de catálogo (la UI de Ganadores lo manda por defecto, D-515) |
| `group_catalog=1` | una tarjeta por grupo de catálogo: su mejor fila en el orden de la lista, con `in_list` |
| `type_group=<id>`, `type_kind=` | los modelos de un grupo; solo héroe o solo catálogo |

`GET /api/v2/catalog/` («Catálogo por tipo», D-515): los grupos de catálogo con sus modelos únicos en las vistas
(`max_suppliers`, `deliverable`, `min_margin`, `q`, `ordering=models|suppliers|price`). La UI: en Ganadores, línea
«Competencia del tipo …» en la tarjeta, sección con ejemplos en el panel, selector de nivel, casilla «incluir tipos de
catálogo»; ruta nueva `/v2/catalogo`.

### 15.4 Resultado en `cv2.7`

- Competencia del tipo en los entregables de «hasta 2» con ganancia ≥ 20,000 (18,194): baja 8,944 (49 %), media 4,852
  (27 %), alta 3,296 (18 %), sin determinar 1,102. Relojes y bolsos del dueño: alta (49–206 proveedores del tipo).
- Grupos: 116,297 modelos → 23,080 grupos; 798 de catálogo. De los 18,194 entregables, **6,030 (33 %) son de tipos de
  catálogo** en 669 grupos; quedan **12,164 héroe**; agrupados, 12,833 tarjetas.
- Validación a mano: 81 % de vecinos del mismo tipo (30 tipos); catálogo/héroe 25/30 grupos y 17/18 ejemplos del dueño.

### 15.5 Limitaciones y cómo re-ejecutar

Sustantivo equivocado con marcas o palabras inglesas, sustantivos ambiguos, 9 % sin sustantivo, un solo corte de
grupo para todos los sustantivos y la foto sin usar (evidencia §9; mejoras en D-509). Los grupos no dependen de la
puntuación: `score_winners_v2` sin `--rebuild` los conserva; con `--rebuild` hay que volver a medir.

```bash
py manage.py migrate saturation_engine 0026
OPENBLAS_NUM_THREADS=4 py manage.py score_type_competition --build cv2.8 [--dry-run] [--scope views|explorer|deliverable] --json-out r.json
py scripts/analysis/type_competition_report.py --build cv2.8 --m 2 --min-margin 20000 --top 20 --out informe.md
py -m pytest -q tests/test_type_competition.py tests/test_api_v2.py
```

### 15.6 `tipo-v2`: líneas de variedad de un proveedor e insumos B2B (**propuesta**, D-590…D-594)

`services/winners_v2/variety.py` se aplica encima del `tipo-v1` guardado. Solo cambia `type_kind`, `type_group`,
`type_version` y `type_breakdown`; los conteos de competencia no se tocan. Por clúster, en este orden:

1. **Insumo** (`type_kind = 'insumo'`, nuevo): repuestos de máquina y de moto o carro por modelo, agro y veterinarios,
   granel y empaques, componentes eléctricos.
2. **Familia de variedad** con nombre legible: fundas por modelo, vinilos, llaveros, individuales, cuadros, libros,
   ropa estampada, cuadernos, mugs, fragancias, ropa de cama, peluches, bisutería y decoración.
3. **Línea o surtido de un proveedor:** misma plantilla de título que solo cambia en un modelo, diseño, personaje,
   letra o código; o ≥ 8 títulos del mismo sustantivo de moda.
4. **Protección de héroes (D-555):** el uso propio o una forma rara en su grupo devuelven a «héroe».
5. Si no, `tipo-v1`.

En la API, `exclude_catalog=1` saca también los insumos; `include_insumo=1`, `exclude_insumo=1` y `type_kind=insumo`
los manejan, y `/api/v2/catalog/?kind=insumo` lista sus grupos. En la UI hay una casilla «incluir insumos y repuestos».

Medido a ciegas: precisión 0.82 y recobrado 0.50 de lo que no es héroe, frente a 0.79 y 0.31 con `tipo-v1`. En
`cv2.8`: 3,714 entregables salen de la vista de héroes y 137 vuelven
([evidencia](evidencia/2026-09-30-catalogo-2.md)).

```bash
py manage.py score_type_competition --build cv2.8 --type-version tipo-v2 [--dry-run | --undo] --json-out r.json
py scripts/analysis/type_v2_eval.py --build cv2.8        # precisión y recobrado sobre la muestra etiquetada
py -m pytest -q tests/test_type_variety.py
```

Se corre después de `tipo-v1`, y otra vez tras un `tipo-v1` nuevo o un `score_winners_v2 --rebuild`. Es idempotente:
guarda `tipo-v1` en `type_breakdown.v1`.

## 16. Vista «todos, de menos a más saturados» (**propuesta**, D-530…D-534)

Pedido del dueño (28 sep, 10:20): «que no haya un límite… primero los mejores, y de ahí vaya bajando… hasta llegar
a los que ya son descartables», paginado y organizado, no un top-20 o 50. Es la vista inicial de `/v2/ganadores`
desde esta propuesta (antes «hasta 2» del explorador, D-470). Código: `views/v2/winners.py` (`_level_expr`,
`_effective_p_expr`, `_nivel_resumen`), `views/v2/builders.py` (`saturation_level`, `LEVEL_*`), API
`?scope=todos`, UI `SaturationExplorer.jsx` (`NivelResumen`, `NivelHeader`, `TodosHelp`), `WinnersV2.jsx`. Evidencia:
[2026-09-28-lista-completa.md](evidencia/2026-09-28-lista-completa.md). No cambia v1, ranking, `sat-v1` ni `tipo-v1`.

### 16.1 Universo y niveles

`?scope=todos` ignora `max_suppliers`: la base es **todo** clúster PRODUCT del build con fila en `winners_v2` (no
solo los candidatos ni solo los que pasan la compuerta — a diferencia de `?max_suppliers=m`, que ya recorta a
`sat_view_m ≤ m`). Cada fila lleva un nivel derivado de columnas que el explorador ya persiste
(`gate_passed`, `sat_view_m`, `explorer_version`), sin columnas nuevas:

| nivel | regla | en `cv2.7` |
|---|---|---:|
| `muy_baja` — casi seguro 1 proveedor | `gate_passed` True, `sat_view_m` = 1 | 15,730 (13.5 %) |
| `baja` — hasta 2 proveedores | `gate_passed` True, `sat_view_m` = 2 | 6,980 (6.0 %) |
| `media` — hasta 3–4 proveedores | `gate_passed` True, `sat_view_m` ∈ {3, 4} | 5,800 (5.0 %) |
| `alta` — probablemente más de 4 | `gate_passed` True, `sat_view_m` nulo | 30,872 (26.6 %) |
| `descartable` — compuerta fallida o ya muy saturado | cualquier otro caso | 56,928 (49.0 %) |

`descartable` junta dos poblaciones (H-553): compuerta fallida (`gate_passed` False, motivo en `gate_failed`, 54,920
en `cv2.7`) y nunca evaluado por el explorador (`explorer_version` nulo — `sat-v1` solo puntúa 1 ≤ k ≤ 4 — 2,008 en
`cv2.7`, todos con k ≥ 5 observado). `alta` no tiene *k* ≥ 5 observado en ningún caso medido: son clústeres con
1 ≤ k ≤ 4 cuya P(S ≤ 4) no alcanzó la FDR bayesiana de ningún `m` (§14.1); «probablemente más de 4» es honesto con
esa incertidumbre, nunca una certeza.

### 16.2 Orden

Dentro de cada nivel: **competencia del tipo** (`x_type`, D-505/D-506 — baja antes que sin determinar antes que
alta) y después el **puntaje vigente**: `banda(P(S ≤ vista propia del clúster)) + value_score`, la misma forma que
`score_m`/`winner_score_v2` (§12.3/§14.2), leída en `sat_view_m` de cada fila (P(S ≤ 4) en `alta`, que no tiene vista
seleccionada) en vez de un `max_suppliers` único para toda la lista. En `descartable`, las filas con compuerta
evaluada (aunque fallida) van antes que las nunca evaluadas, y estas por `n_suppliers` ascendente — la lista sigue
«de menos a más saturado» hasta el final. `ordering=nivel` (el valor por defecto de `scope=todos`) no admite `-`
(invertir el nivel no tiene un caso de uso claro todavía); los demás valores de `ordering` (`cost`, `position`,
`demand`…) siguen disponibles y ordenan sobre todo el universo de `scope=todos`, sin agrupar por nivel.

### 16.3 Paginación, resumen y rendimiento

`page_size=48` (el resto del endpoint sigue en 24 por defecto). `meta.nivel_resumen` =
`[{nivel, etiqueta, n, pagina_inicio}, …]`, calculado con el `page_size` de la petición
(`pagina_inicio = offset // page_size + 1`, `null` si el nivel no tiene filas con los filtros actuales) — una
consulta `GROUP BY` extra por respuesta, no por página, aplicada después de todos los filtros (incluida la
competencia del tipo) y antes del agrupado por catálogo. En `cv2.7`, sin filtros y 48/página: 2,424 páginas en
total; `muy_baja` empieza en la página 1, `baja` en la 328, `media` en la 474, `alta` en la 594, `descartable` en la
1,238. La UI (`NivelResumen`) salta directo a la página de cada nivel; `Pager` gana «ir a la página N» con más de 5
páginas.

**Rendimiento (H-551, D-531):** la consulta base del endpoint filtraba el build por `cluster__build_version`
(fuerza un JOIN); Postgres lo resolvía con un `Parallel Seq Scan` de `winners_v2` **entero** (todos los builds), no
solo del build pedido — 35 s la página 1 de «todos» en `cv2.7` (13.6 s de ejecución; `EXPLAIN ANALYZE` en la
evidencia). `winners_v2.build_version` (columna propia, indexada, `NOT NULL`, la escribe `score_build`) da las
mismas filas (0 discrepancias) y usa su índice: 1.0 s la página 1, 0.8 s una página profunda (offset 59,000). Sin
migración ni índice nuevo — el arreglo (`WinnersV2View.get`, `explorer_counts`) alcanza a todo el endpoint, no solo
a `scope=todos`.

### 16.4 Filtros compartidos y competencia del tipo

Categoría, número de proveedores vistos (`suppliers`), costo (`min_price`/`max_price`) y posición de precio
(`max_position`) son los mismos filtros del explorador por `m` — se combinan con `scope=todos` sin código nuevo
(probado, `TodosLevelTests.test_filters_combine_with_scope_todos`). `deliverable=1` (`gate_field = "gate_passed"`
con `scope=todos`) oculta en la práctica todo el nivel `descartable`: la UI lo llama «ocultar descartables».

`exclude_catalog`, `type_group` y `group_catalog` (D-473/D-515) también se combinan sin cambios: la UI manda
`exclude_catalog=1` por defecto («solo héroe»), igual que el explorador por `m`. Medido en `cv2.7`: el 31.5 % de
`muy_baja`, 34.6 % de `baja` y 39.1 % de `media` son tipos de catálogo (H-554) — el interruptor «incluir tipos de
catálogo» los trae de vuelta, agrupados por tipo. `score_type_competition` solo corrió sobre las 4 vistas
seleccionadas por la FDR (61,297 clústeres de `cv2.7`), no sobre el universo con compuerta aprobada: el 100 % de
`alta` (30,872) tiene `type_kind` nulo — `exclude_catalog=1` no los oculta (nulo pasa el filtro) pero tampoco los
prioriza por competencia del tipo en el orden (H-552).

### 16.5 Limitaciones

1. `alta` no distingue «casi llega a la vista 4» de «claramente muchos más de 4 pero con 1–4 observados»: solo dice
   que P(S ≤ 4) no alcanzó el corte. `descartable` tampoco distingue sus dos causas en el resumen (H-553): un
   desglose por motivo dentro del nivel queda como mejora posible, no implementada.
2. `min_p` con `scope=todos` sigue filtrando sobre `p_low_saturation` (P(S ≤ 2), fija), no sobre la P(S ≤ vista
   propia) de cada fila — comportamiento heredado de cuando no hay `max_suppliers`, no adaptado para esta vista.
3. `group_catalog=1` con `scope=todos` no se probó con datos reales (solo se verificó que la consulta no mezcla la
   función de ventana con el `GROUP BY` del resumen por nivel, calculando este último antes de esa ventana).
4. No hay capturas de pantalla de esta vista (bloqueo del clasificador al intentar levantar servidores propios,
   ver la evidencia §7): las cifras de esta sección salen de consultas SQL de solo lectura contra `mse_dev`, no de
   la API en vivo.

### 16.6 Cómo re-ejecutar

```bash
curl 'http://localhost:8011/api/v2/winners/?scope=todos&page_size=48&page=1'
py -m pytest -q tests/test_api_v2.py -k TodosLevelTests
```

## 17. Competencia por concepto `concepto-v1`: «buscando … en Dropi hay N proveedores» (**propuesta**, D-540…D-544)

Encargo D-518 (1) / D-535 (research 07, H-555…H-559): el dropshipper no mira nuestros clústeres; busca en Dropi el
**concepto** («pasta dental hidroxiapatita», «cojín coxis», «irrigador oral») y cuenta cuántos proveedores lo
venden. Código: `services/winners_v2/concept_search.py`, comando `score_concept_competition`, migración `0028`
(`winners_v2.concept_suppliers`, `concept_listings`, `concept_level`, `concept_queries`, `concept_version`,
`concept_breakdown`), API `views/v2/winners.py` + `builders.winner_concept`, UI `SaturationExplorer.jsx`
(`ConceptLine`) y `WinnersV2.jsx`. Evidencia: [2026-09-28-busqueda-concepto.md](evidencia/2026-09-28-busqueda-concepto.md).
No cambia v1, ranking, `sat-v1` ni `tipo-v1`.

### 17.1 Medida

- **Índice de búsqueda** en memoria sobre todo el catálogo activo vendible (no solo el build): raíces de palabra con
  variantes de escritura, plural y género; errores de 1–3 letras, compuestos y truncados; 51 grupos de sinónimos y
  traducciones.
- **Concepto por reglas**: segmento principal del título (sin «combo», cortado en «+»/«más»/«gratis»), sustantivo
  (frase de sinónimos o palabra que abre títulos de ≥ 3 identidades; nunca genérica), colocación («chao canas»),
  **gancho** (primera palabra con el sustantivo en ≥ 2 identidades, ≤ 30 % de las del sustantivo, lift ≥ 0.5; nunca
  material, potencia, color ni prefijo suelto), gancho solo si es raro y casi siempre va con el sustantivo.
- **Conteo**: identidades `sg-v2` de los listados que casan con alguna búsqueda + las del clúster, sin accesorios
  («boquillas para…», «funda para…»), más los listados del sustantivo con coseno bge-m3 ≥ 0.85 al clúster.
- **Nivel** (`concept_level`): ≤ 3 `low` · 4–6 `mid` · 7–12 `high` · > 12 `saturated` (cortes de `conc` de
  `hero-v1`, D-537). NULL = «sin determinar»: título que es solo un nombre o una marca, o una combinación que nadie más
  vende con ese sustantivo, salvo que aun así encuentre > 6 identidades (cota inferior).
- **LLM opcional** (`--llm-terms`, `scripts/analysis/concept_llm_terms.py`): qwen3:8b (o qwen2.5vl:7b con la foto)
  propone sustantivo, sinónimos, gancho y marca; el conteo es el mismo. Implementado, **no medido** (GPU y memoria
  ocupadas el 28-09).

### 17.2 Uso

- API: bloque `concept_competition` en cada tarjeta (`suppliers`, `level`, `queries`, `kind`, `method`, `clusters`,
  `examples`); filtros `?concept_level=low,mid[,high,saturated,unknown]` y `?max_concept_suppliers=N` (solo conceptos
  determinados); órdenes `score_concept` (banda de seguridad → nivel del concepto, sin determinar como 4–6 → valor) y
  `concept`; `meta.concept_version`, `meta.concept_counts`. En la vista «todos» (§16) el nivel del concepto desempata
  dentro de cada nivel de saturación, antes que la competencia del tipo.
- UI: línea «Buscando «pasta dental hidroxiapatita» en Dropi hay 13 proveedores en 14 productos», filtro «Concepto:
  ≤ 3 / ≤ 6 / ≤ 12 / saturado / sin determinar» y orden por defecto «Puntaje, menos proveedores del concepto primero»
  (D-541).
- Refresco: tras `score_type_competition`, `score_concept_competition --build cv2.N` (≈ 10 min, < 1 GB con los
  vectores bge).

### 17.3 Validación y límites (28-09, `cv2.7`)

- Anexo B de research 07: 10/12 dentro de ±30 %. Anotadores ciegos en la cabeza vieja: 15/40 dentro de ±30 % (55 %
  en su rango); **dos anotadores entre sí, 73 %**: el criterio «±30 % en ≥ 80 %» está por encima del acuerdo humano
  (el nivel de generalidad del concepto — nombre o tipo — decide el número). 0 falsos héroe en la muestra.
- Héroe «hasta 2» con valor: 35.8 % con concepto de > 6 identidades, 23.3 % con > 12, 32 % sin determinar.
- **Cabeza reordenada contada a mano: 16 de 92 filas del top-100 con ≥ 10 identidades** (≈ 38 % en la cabeza vieja):
  ordenar por la medida promueve sus errores (marcas y modelos tomados como gancho, ganchos débiles). El criterio de
  D-535 no se cumple solo con reglas; D-544 propone el paso con LLM en la cabeza y la validación ciega de cada cabeza
  nueva antes de publicar el orden.

### 17.4 `concepto-v2`: competencia por función (**propuesta**, D-685…D-687)

Encargo del orquestador-15oct (H-675/H-676: v1.1 daba `low`/`mid` a 8 de 8 conceptos llenos de la sonda en Dropi).
Código: `services/winners_v2/concept_v2.py`, `score_concept_competition --version concepto-v2`. Evidencia:
[2026-10-15-concepto-v2.md](evidencia/2026-10-15-concepto-v2.md).

- **Medida:** el LLM local (qwen3:8b) dice qué es el producto, para qué sirve y 4–6 búsquedas por función (genérico,
  sinónimos, principio activo, inglés; sin marca). Los candidatos salen del índice de v1.1 (mismas raíces, variantes y
  vetos de sinónimos) más los vecinos bge-m3 del título; un juez (el mismo modelo) etiqueta cada candidato «mismo /
  parecido / otro» dos veces, con la lista al derecho y al revés. Conteo = media de los dos órdenes de
  propias + «mismo» + ½ «parecido»; niveles con los cortes de v1 (≤ 3 / 4–6 / 7–12 / > 12).
- **Validación:** H-675 7/8 llenos detectados (v1.1 0/8) y 7/7 fuertes conservados; verdad ampliada 20/26 frente a
  6/26, con 13/15 fuertes frente a 15/15; validación etiquetada por Claude 11/21 frente a 7/21 (H-708).
- **Coste y alcance:** ≈ 12 s por clúster con la GPU libre: se mide una lista (cabeza de `?orden=exito`), el resto del
  build conserva v1.1 (`concept_version` dice cuál tiene cada fila). La API y `score_exito` no cambian: leen
  `concept_level`.
- **Límites:** títulos que son solo una marca (el LLM adivina, H-710); el juez es ruidoso (H-707); el catálogo cambia
  con el loader y las respuestas no son exactamente repetibles.
- **Refresco:** `score_concept_competition` (v1.1) → `score_exito` → `score_concept_competition --build cv2.N --version
  concepto-v2 --top-exito 300 --llm-cache raw_data/concepto-v2/llm-cache-cv2.N.json` → `score_exito` otra vez (la
  cabeza que se mide sale de `exito_score` con v1.1).
