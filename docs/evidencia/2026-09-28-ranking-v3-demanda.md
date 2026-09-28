# Desempate por demanda en `ranking-v3` (D-468, H-500…H-503)

- **Fecha:** 2026-09-28. **Rama:** `feat/ranking-v3-demanda` (worktree `mse-wt-ranking4`, desde `desarrollo@b7039d0`).
- **Commits:** `7184e3e` (implementación: `ranking.py`, `score_winners_v2.py`, `ranking_report.py`, tests),
  `42ff209` (bitácora).
- **BD:** `mse_dev`, **solo lectura** (`.claude/skills/mse-contexto/scripts/sql_ro.py`, sesión `READ ONLY`, y un
  script Python que solo hace `SELECT`/ORM de lectura — ver §3). **No se ejecutó `score_winners_v2` sobre
  `mse_dev`** ni se reescribió `cv2.7`.

## 1. Qué se implementó

D-468 (contexto: H-483 — los 1,223 primeros puestos de `rank_v2` de `cv2.7` comparten solo 4 valores de
`winner_score_v2` y el empate lo decide hoy el `cluster_id`, arbitrario; H-414 — rotación del inventario privado
como primer indicio de demanda). Solo `ranking-v3` cambia: dentro del mismo `winner_score_v2`, desempata por

```
(1) rotación de demanda del clúster (Σ max(last_quantity_separed − stock, 0))     descendente
(2) usuarios con inventario privado del clúster (distintos, sin el proveedor)      descendente
(3) P(S ≤ 2) continuo (p_low)                                                      descendente
(4) product_id más antiguo del clúster                                             ascendente
(5) cluster_id                                                                     ascendente
```

registrado en `ranking_breakdown.order.tie_break` (`by`, `demand_rotation`, `demand_users`, `p_low`, `product_id`).
`ranking-v1`, `ranking-v2` y `ranking-v2m` **no cambian**: ignoran la demanda aunque se les pase (regresión probada,
§4) y siguen ordenando exactamente `p_low` desc, `product_id` asc, `cluster_id` asc, como hoy.

- `saturation_engine/services/winners_v2/ranking.py`: `load_demand_features(build, cluster_ids=None)` — **una
  consulta por build** (no por clúster), reutiliza `tester_export.summarize_private_inventory` /
  `PrivateInventory` / `EMPTY_PRIVATE` (no duplica la fórmula de rotación; el join que llega a
  `private_product_inventories` repite la forma de `explorer.attach_demand`, que calcula el mismo indicio para otro
  conjunto de clústeres, k ≤ 4). `rank_build(inputs, features, cfg, demand=None)`: el parámetro nuevo solo se lee
  cuando `cfg["version"] == RANKING_V3`.
- `saturation_engine/management/commands/score_winners_v2.py` (`_rank`): con `--ranking ranking-v3` (con o sin
  `--ranking-only`) carga la demanda de los candidatos con una consulta extra antes de llamar a `rank_build`;
  cualquier otro `--ranking` no la toca.
- `scripts/ranking_report.py` (`load`): misma regla, para que el informe en memoria coincida con lo que
  `score_winners_v2 --ranking ranking-v3` escribiría.

## 2. Tests

```
py -m pytest -q tests/test_winners_v2_ranking.py
# 35 passed (31 antes + 4 nuevos) en 4.13 s
py -m pytest -q
# 1341 passed en 74.53 s (suite completa del worktree; cifra exacta, sin fallos)
```

Nuevos (`tests/test_winners_v2_ranking.py`):

- `test_rank_build_ranking_v3_ties_break_by_demand_then_p_low_then_product_id` (pura): 4 clústeres con el mismo
  `winner_score_v2` bajo `ranking-v3`; verifica el orden completo de la cadena de desempate y el contenido exacto
  de `ranking_breakdown.order.tie_break`.
- `test_rank_build_ranking_v2_and_v2m_ignore_demand_even_if_given` (regresión): mismos datos de
  `test_rank_build_ranks_only_deliverable_candidates_with_tie_breaks`, con un `demand` que invertiría el orden si
  se usara — `ranking-v2` y `ranking-v2m` no cambian de orden ni de `tie_break`.
- `test_load_demand_features_from_the_database` (BD): `rotation`, `n_users`, `entries` contra un `private_product_
  inventories` de prueba; confirma que el proveedor del propio listado queda excluido y que `cluster_ids` filtra sin
  cambiar el resultado.
- `test_command_ranking_v3_demand_tie_break` (BD, extremo a extremo): dos candidatos con features idénticas
  (empate genuino de `winner_score_v2` bajo `score_winners_v2 --ranking ranking-v3`) que solo difieren en demanda;
  el de más rotación queda con `rank_v2` menor y el otro guarda el `tie_break` con los valores de demanda usados.

## 3. Medición sobre `cv2.7` (solo lectura, sin repuntuar)

**Método.** `cv2.7` está publicado con `ranking_version = ranking-v2m` (116,310 filas, 22,710 entregables; consulta
`SELECT ranking_version, count(*) ... GROUP BY 1` sobre `winners_v2`). La fórmula de `winner_score_v2` (banda +
cubeta de margen + señales + fracción de margen) es **idéntica byte a byte** entre `ranking-v2`, `ranking-v2m` y
`ranking-v3` — solo cambia la compuerta (D-393, ya medida en `2026-09-28-ranking-v3.md`) y, con D-468, el
desempate. Por eso esta medición reordena el **`rank_v2` ya persistido de `cv2.7`** (sin recalcular compuerta ni
puntaje) con la nueva cadena de desempate: aísla el efecto de D-468 sin mezclarlo con el efecto de D-393/D-405 (ya
reportado aparte).

Prueba de frontera: como el orden por `winner_score_v2` es siempre el primer criterio (más alto siempre gana,
cualquiera sea el desempate), un clúster con puntaje estrictamente mayor que el de la fila 100 actual **siempre**
queda en el top-100 nuevo, y uno con puntaje estrictamente menor **nunca** entra. Solo puede moverse el grupo que
comparte el valor exacto de `winner_score_v2` de la fila 100. En `cv2.7` ese valor es `3.5201` (140 filas, rangos
21…160; arriba, 20 filas con `3.5301`; abajo, 749 con `3.5101`) — así que bastó traer esas 160 filas.

```sql
-- distribución de winner_score_v2 cerca del puesto 100 (script en docs/evidencia/ranking-v3-demanda/)
SELECT winner_score_v2, count(*) AS n, min(rank_v2) AS rmin, max(rank_v2) AS rmax
FROM winners_v2 WHERE build_version='cv2.7' AND is_deliverable
GROUP BY winner_score_v2 ORDER BY winner_score_v2 DESC LIMIT 8;
--  3.5301 | 20  | 1   | 20     3.5201 | 140 | 21  | 160
--  3.5101 | 749 | 161 | 909    3.5001 | 314 | 910 | 1223   (H-483: los mismos 4 valores)
```

Script de solo lectura (`docs/evidencia/ranking-v3-demanda/ranking_v3_demand_sim.py`, ejecutado con
`py ranking_v3_demand_sim.py`, conexión Django normal a `mse_dev`): trae las 160 filas
(`cluster_id, rank_v2, winner_score_v2, p_low_saturation`), el `product_id` más antiguo de cada clúster (mismo
criterio que `ValueFeatures.min_product_id`: listados activos, `listing_kind='PRODUCT'`, `supplier_id` no nulo) y
la demanda con `rk.load_demand_features('cv2.7', cluster_ids)` (una sola consulta, reutiliza
`tester_export.summarize_private_inventory`). Reordena en memoria solo las 140 filas del grupo de empate con la
cadena de D-468 y arma el top-100 nuevo = 20 fijas + las 80 primeras del grupo reordenado. Nada se escribe.

**Resultado.**

| medición | valor |
|---|---:|
| Filas del grupo de empate en el límite del top-100 (`winner_score_v2 = 3.5201`) | 140 (rangos 21…160) |
| Cambian de conjunto en el top-100 (salen + entran) | **3 / 100 (3.0 %)** |
| Clústeres con **alguna** entrada de inventario privado (`entries > 0`) en el top-100 | actual **4** → nuevo **7** |
| Clústeres con **rotación > 0** en el top-100 | actual **1** → nuevo **1** (sin cambio: el único ya estaba dentro) |
| Del grupo de 140: con `entries > 0` / con `rotación > 0` | 6 / 140 · 1 / 140 |

`cluster_id` que salen del top-100: `528498, 529419, 530206` (sin ninguna entrada de inventario privado, rangos
97/99/100 actuales, perdían el desempate solo por `product_id`/`cluster_id`). Entran: `534598` (rank actual 105,
1 entrada, 1 usuario), `540346` (rank actual 114, 90 entradas, 1 usuario, 4,500 u en inventario), `566354` (rank
actual 133, 1 entrada, 1 usuario) — los tres con rotación 0 (inventario sostenido, sin indicio de venta neta), pero
con al menos un usuario que lo separó, lo que ya los adelanta a los 134 clústeres sin ninguna señal.

Las 7 filas con alguna entrada de inventario privado en el rango 1…160 (`rank_v2` actual, entradas, usuarios,
stock, rotación): `482409` (6, 3, 1, 598, 0) — ya en el top-20 fijo, `510672` (70, 13, 13, 20, **36**) — el único
con rotación > 0, `517333` (83, 1, 1, 800, 0), `520735` (85, 4, 1, 200, 0), `534598` (105, 1, 1, 500, 0), `540346`
(114, 90, 1, 4500, 0), `566354` (133, 1, 1, 472, 0).

**Lectura.** El efecto es real pero pequeño en `cv2.7`: la señal de demanda es escasa en la cabeza de la lista —
solo 7 de los 160 primeros clústeres tienen alguna entrada de inventario privado y 1 tiene rotación > 0 (coherente
con H-414: solo 4,615 de 193,870 productos activos del catálogo tienen alguna entrada). El desempate nunca degrada
bandas, compuerta ni el conjunto de entregables (`is_deliverable` no cambia; solo el orden dentro de un empate de
`winner_score_v2`); mueve 3 de 100 puestos y sube de 4 a 7 los clústeres del top-100 con algún indicio de demanda.
**Caveat:** igual que el resto de `ranking.py` (§12.6), la demanda se lee de `products.raw_data` **de hoy**, no de
la foto del momento en que se construyó `cv2.7`.

## 4. Regresión

`ranking-v1`, `ranking-v2` y `ranking-v2m` no se tocan: `test_rank_build_ranking_v2_and_v2m_ignore_demand_even_if_given`
prueba que, aunque se les pase un `demand` que invertiría el orden, el `rank_v2` y el `tie_break` quedan
byte-idénticos a como estaban antes de D-468. La suite completa del worktree (1,341 tests) pasa sin fallos.
