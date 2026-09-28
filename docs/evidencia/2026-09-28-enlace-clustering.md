# Enlace del clustering: por qué `cv2.8` deja aceptaciones sin unir, variantes medidas y `cluster-v2` para `cv2.9` (D-516) · 2026-09-28

- Actor: agente-enlace (Claude Opus 5.5), rama `feat/enlace-clustering` (worktree `../mse-wt-enlace`, base
  `desarrollo@b1b01da`). BD `mse_dev` **solo lectura** (`enlace-clustering/scripts/db.py` = la conexión de `sql_ro.py` con
  `set_session(readonly=True)`); no se escribió nada en la BD ni se construyó ningún build. Del 2026-09-28 10:15 al ≈ 12:00
  (hora de Bogotá).
- Build medido: **`cv2.8`** (corte T 2026-09-28 05:40 −05, `bands-v4pg`, `ps2`, `sg-v2`, pares `rv2.3`, 142,465 clústeres
  PRODUCT). Se reutilizan sus decisiones de `pair_decisions` (bandas tras reglas, 2,551 etiquetas CLAUDE, juez y `ps2`); no
  se recalculan pares ni puntuaciones.
- Memoria: `score_winners_v2 --build cv2.8` (agente-refresco-cv28) ocupaba 11.8 GB al arrancar (comprometida 56.1/61.1 GB):
  hasta que terminó (≈ 10:27) solo se escribió código. Cada re-simulación es un proceso < 1.5 GB (`OPENBLAS_NUM_THREADS=1`),
  una a la vez. No se hizo un build `cv2.9-lab`: la comprometida siguió entre 46 y 54 GB (otros procesos) y un build pide
  ≈ 14.5 GB (cronología 07:01).
- Scripts en [`enlace-clustering/scripts/`](enlace-clustering/scripts/); datos y tablas en
  [`enlace-clustering/`](enlace-clustering/). Tablas generadas por `t1_tablas.py` → [`tablas.md`](enlace-clustering/tablas.md).

## Resumen para el dueño

1. **Por qué quedaban separadas copias ya aceptadas.** El agrupamiento une dos grupos solo si el *promedio* de parecido
   entre todos sus pares de listados llega a 0.85, y todo par que no está aceptado cuenta como 0. En `cv2.8`, de los pares
   que diluyen ese promedio, **el 29 % son pares en zona gris** (nadie decidió si son el mismo producto) y solo el 14 % son
   pares que la búsqueda nunca comparó; vetos y el tope de tamaño casi no pesan. Hasta 210 de los 211 pares que etiquetamos
   como «mismo producto» quedaron en grupos distintos por esa dilución.
2. **Lo que funciona: uniones obligatorias.** Si una etiqueta (nuestra revisión o la tuya) o el juez dicen «mismo producto»,
   los dos grupos se unen, salvo que otra etiqueta diga que dentro hay productos distintos o que el grupo pase de 200
   listados. En las fusiones nuevas que hace, un par al azar de listados de proveedores distintos es el mismo artículo el
   **79 %** de las veces; dentro de los grupos que ya existen hoy ese número es 60 %. Con etiquetas apartadas para medir,
   la precisión sube de 0.896 a 0.904 y el recobrado de 0.275 a 0.324. Es la opción `--cluster cluster-v2` para `cv2.9`,
   junto con `bands-v5`.
3. **Lo que no funciona** (medido): promediar solo sobre los pares que sí se compararon apenas une nada si la zona gris
   cuenta como 0, y si la zona gris cuenta como «no sé» une grupos que son el mismo artículo solo la mitad de las veces.
   Unir con cualquier aceptación (sin promedio) encadena productos distintos (396 grupos de más de 50 listados).
4. **Ceelike** no se arregla con ninguna regla de agrupamiento: entre sus 4 grupos no hay ninguna aceptación. Los 10 pares
   entre sus grupos, revisados a ciegas, son todos el mismo producto (7) o el pack x2 (3). **Si se importan esas etiquetas,
   `cv2.9` junta los 6 listados.**
5. **Qué cambia en tu lista** (proyección sobre las decisiones de `cv2.8`, sin reconstruir): 142,465 → 132,465 grupos;
   5,265 productos que aparecían con un solo proveedor dejan de estar solos. De los 26,890 entregables de `cv2.8`, 14
   pasan a 3 o más proveedores (ninguno del top-100), 57 «únicos» ganan un competidor y 321 quedan en el mismo grupo que otro
   entregable (dejan de salir repetidos).
6. **Aviso:** la otra cara también existe. Dentro de los grupos que ya tienen 2 o más proveedores, un par al azar es el
   mismo artículo solo el 60 % de las veces (combos frente a su componente, otro modelo de zapato, tensiómetro de brazo
   frente al de muñeca). Hay grupos mezclados además de grupos partidos (D-529).

## 1. Método: re-simulación con el código del build

- `c1_cargar.py` carga el universo de `cv2.8` (su membresía PRODUCT: 215,511 listados, cuenta e identidad `sg-v2`), las
  1,723,538 decisiones que son aristas (ACCEPT, SAME_SUPPLIER), vetos o etiquetas, y los 12,612,281 pares REJECT/GRAY
  observados (solo para las variantes «observadas»). 203 s, < 1 GB.
- `sim.py` arma un `bands.Decisions` y un `Graph` con eso y llama a **`products.cluster_products`** (el código del build:
  enlace promedio, variantes del mismo proveedor, unión de `bands-v5` y las opciones nuevas). Cada partición tarda 10–60 s.
- **Reproducción:** con `cluster-v1` + `bands-v4pg` da 142,465 clústeres, como `cv2.8`; 215,345 de 215,511 listados quedan en
  el mismo clúster y 166 (29 clústeres) cambian, por los pesos guardados con 6 decimales en `pair_decisions` y el orden de
  fusión junto a vetos. Todas las comparaciones van contra esta re-simulación (misma aproximación en los dos lados).
- **Apartar etiquetas** (`Data.decisions(revert=…)`): el par vuelve a `band_initial` (la banda de las señales); si era GRAY,
  a la del scorer `ps2 · psb-v2` con su `p_same` (≥ 0.50 ACCEPT, < 0.005 REJECT); pierde su veto y su unión obligatoria.
  Aproximaciones: no se re-aplica la caché del juez a esos pares ni la guarda `scorer_no_accept`; un ACCEPT de reglas
  revertido no cuenta como motivo fuerte para la unión de `bands-v5`; los pares que solo existían por la etiqueta desaparecen.

## 2. Causa exacta (`r0_diagnostico.py` → `diagnostico.json`; H-545)

De los 653,555 ACCEPT de `cv2.8`, 486,248 unen clústeres distintos. Son 102,340 pares de clústeres con ≥ 1 ACCEPT entre ellos:

| causa | pares de clústeres | aristas ACCEPT |
|---|---:|---:|
| enlace < 0.85 (dilución) | 102,187 | 482,550 |
| veto entre los dos clústeres | 153 | 3,698 |
| tope de 200 listados | 0 | 0 |

Composición de los |A|·|B| pares de los clústeres diluidos (media por par de clústeres; tabla completa por tamaño en
`tablas.md §1`):

| lado menor | pares de clústeres | enlace mediano | aristas | REJECT | **GRAY** | **ausentes** | pasaría con promedio observado |
|---|---:|---:|---:|---:|---:|---:|---:|
| 1 | 25,101 | 0.38 | 44 % | 15 % | 32 % | 9 % | 1,935 |
| 2 | 41,813 | 0.22 | 36 % | 13 % | 35 % | 16 % | 1,276 |
| 3–5 | 31,270 | 0.18 | 28 % | 11 % | 37 % | 23 % | 509 |
| 6–20 | 3,974 | 0.16 | 28 % | 7 % | 33 % | 32 % | 82 |
| 21–200 | 29 | 0.17 | 26 % | 1 % | 18 % | 55 % | 3 |

- Ponderado por aristas ACCEPT: aristas 48 %, **GRAY 29 %**, REJECT 8 % (64 % `LOW_SIGNAL`), **ausentes 14 %**. La hipótesis de
  D-516 («las aristas ausentes cuentan 0») es cierta pero menor: los pares GRAY también cuentan 0 y son el doble.
- Etiquetas SAME entre clústeres distintos: 211 de 407 (210 dilución, 1 veto); juez SAME: 87 de 181 (65 dilución, 22 veto).
- **Casos reales** (`diagnostico.json` → `cases`): etiqueta SAME 30960–46726, clústeres de 6 y 1 listados, 1 arista y 5
  REJECT (enlace 0.16); etiqueta SAME 91945–912042, clústeres de 13 y 28, 324 aristas, 37 GRAY, enlace 0.815 (se queda a
  0.035 del corte); juez SAME 387748–1890123, 37 aristas pero 2 vetos. Los entregables 633471 y 691576 de `cv2.7` (H-531)
  tienen su copia etiquetada a 1 listado: `bands-v5` ya los une (tabla 2, columna «muestra»).
- **Efecto de orden de UPGMA:** una arista de etiqueta pesa 0.95 y la del juez 0.90, más que casi todas las automáticas
  (`max(fused, 0.88)`), así que se fusiona primero y puede dejar a sus dos listados fuera de sus clústeres naturales (test
  `test_must_link_left_out_of_the_linkage_does_not_pull_a_member_out_of_its_cluster`). En `cv2.8`, 238 de los 588 pares
  obligatorios están juntos solo por su propia arista.

## 3. Variantes (`agglomerative.py`, `products.py`; todas apagadas en `cluster-v1`)

| id | qué hace | opción |
|---|---|---|
| **A1** | tras el enlace, los dos clústeres de cada par obligatorio (`HUMAN_SAME` de HUMAN o CLAUDE, `HUMAN_VARIANT`, `JUDGE_SAME`) se unen, salvo veto o tope (`merge_must_links`) | `must_link: {mode: post}` = **`cluster-v2`** |
| A2 | los pares obligatorios son grupos iniciales del enlace (y el tope no los parte) | `mode: pre` |
| A3 | como A1 pero la arista etiquetada no entra al enlace (evita el efecto de orden) | `exclude_from_linkage: true` |
| B0 | «enlace completo solo sobre vetos»: media de las aristas, sin ningún 0 (solo vetos y tope) | `linkage: {denominator: observed, observed_bands: []}` |
| B1 | promedio sobre pares observados: REJECT y GRAY cuentan 0, los ausentes no cuentan (lo literal de D-516) | `observed_bands: [REJECT, GRAY]` = `cluster-lab-obs` |
| B2 | como B1 pero GRAY tampoco cuenta (desconocido) | `observed_bands: [REJECT]` |
| B3 / B4 | B2 con evidencia mínima: aristas + REJECT ≥ 50 % / 75 % de |A|·|B| | `min_coverage` = `cluster-lab-obs-r75` (B4) |
| C1 / C2 | la unión de `bands-v5` para clústeres fuente de hasta 5 / de cualquier tamaño | `attach_accepted.max_source_size` |

Todas se miden sobre `bands-v5` (lo que `cv2.9` ya lleva, D-511) salvo las marcadas «sin bands-v5».

## 4. Medida sin circularidad (`r1_variantes.py` → `variantes.json`; `tablas.md §2`)

- **Etiquetas en validación cruzada:** las 2,551 etiquetas CLAUDE de `cv2.8` (407 SAME/VARIANT) en 4 pliegues por hash del
  par; en cada corrida el pliegue medido se revierte (sin etiqueta, sin veto, sin unión obligatoria) y el resto queda. La
  unión obligatoria de un par nunca cuenta como acierto propio. Precisión y recobrado de co-agrupación.
- **Muestra del agente-fusion:** los 1,420 pares clúster→vecino de `sobreparticion/pares.csv` con su etiqueta final (383 del
  detalle ciego), importados después de `cv2.8`: nunca entran a estas simulaciones. «Nuevos» = pares que la variante
  co-agrupa y `cv2.8` no; «arreglados» = clústeres S1–S4 partidos con ≥ 1 copia unida.
- **Cadenas sospechosas:** clústeres nuevos de ≥ 10 listados con ≥ 25 % de pares REJECT dentro o sin palabra común en la
  mitad de los títulos.

| variante | clústeres | máx. | ≥ 51 | etiquetas P | etiquetas R | nuevas bien/mal (etiquetas) | muestra nuevos +/− | arreglados | cadenas | s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `cv2.8` (base de los pliegues) | 142,465 | 90 | 1 | 0.897 | 0.214 | — | — | 0/51 | — | 11 |
| `bands-v5` | 132,724 | 92 | 8 | 0.896 | 0.275 | 25 / 3 | 22 / 7 | 11/51 | 23 | 10 |
| **A1 = v5 + `cluster-v2`** | 132,570 | 120 | 18 | **0.904** | **0.324** | 45 / 4 | 22 / 7 | 11/51 | 27 | 10 |
| A2 (pre) | 132,708 | 92 | 9 | 0.899 | 0.305 | 38 / 4 | 22 / 8 | 11/51 | 25 | 13 |
| A3 (fuera del enlace) | 132,517 | 120 | 19 | 0.901 | 0.334 | 49 / 5 | 23 / 7 | 11/51 | 30 | 14 |
| B0 enlace simple con vetos | 115,573 | 200 | 396 | 0.695 | 0.555 | 139 / 90 | 72 / 62 | 20/51 | 610 | 21 |
| B1 observado (GRAY = 0) | 131,388 | 107 | 11 | 0.911 | 0.275 | 27 / 3 | 20 / 9 | 10/51 | 43 | 54 |
| B2 observado (GRAY desconocido) | 124,480 | 200 | 122 | 0.823 | 0.423 | 93 / 28 | 40 / 23 | 15/51 | 83 | 53 |
| B3 (cobertura ≥ 50 %) | 128,802 | 115 | 37 | 0.825 | 0.359 | 61 / 21 | 34 / 15 | 16/51 | 35 | 35 |
| B4 (cobertura ≥ 75 %) | 131,222 | 92 | 23 | 0.877 | 0.315 | 41 / 10 | 28 / 9 | 11/51 | 27 | 30 |
| C1 (fuentes ≤ 5) | 131,033 | 92 | 40 | 0.841 | 0.337 | 50 / 16 | 34 / 6 | 12/51 | 42 | 11 |
| C2 (fuentes de cualquier tamaño) | 131,375 | 153 | 97 | 0.844 | 0.413 | 81 / 21 | 42 / 7 | 12/51 | 43 | 10 |
| A1 sin `bands-v5` | 142,233 | 110 | 5 | 0.915 | 0.265 | 21 / 0 | 2 / 0 | 0/51 | 4 | 10 |

(Combinaciones A1+B1, A1+B3, A1+C1, A3+C1 y B3 sin v5 en `tablas.md §2`: ninguna mejora a A1 sin perder precisión.)
Uniones obligatorias de A1: 588 pares, 246 fusiones, 324 ya juntos, 18 bloqueados por veto, 0 por tamaño.

## 5. Revisión ciega de las fusiones nuevas (`h1_muestra.py`, `a2_revision.py` → `revision-resultados.json`; H-546…H-548)

- Para cada variante, las **fusiones nuevas** frente a su referencia (clústeres que juntan ≥ 2 clústeres de la referencia),
  elegidas al azar con semilla 2026092811 (uniforme por fusión), y en cada una **un par al azar de listados de identidades
  distintas** de dos partes distintas. En A1/A3 nunca el par etiquetado o juzgado: se mide si el *resto* de los dos
  clústeres es el mismo artículo. Se excluyen los pares ya etiquetados. **Línea base:** 40 clústeres de `cv2.8` con ≥ 2
  identidades, un par al azar de identidades distintas.
- 275 pares a 6 anotadores Opus (`anotador-pares`, protocolo D-466) en paralelo, sin señales, sin variante (todos con origen
  `enlace:revision`) y en orden barajado. Control del agente: 8 pares de A1 decididos mirando las hojas antes de abrir las
  etiquetas, **8/8** de acuerdo (incluido un UNSURE sin foto).

| estrato | fusiones en la población | SAME | VARIANT | DIFFERENT | UNSURE | mismo artículo | IC 95 % |
|---|---:|---:|---:|---:|---:|---:|---|
| **línea base: dentro de clústeres de `cv2.8`** | 25,077 | 20 | 4 | 16 | 0 | **24/40 = 60 %** | 45–74 % |
| `bands-v5` frente a `cv2.8` | 5,632 | 11 | 5 | 13 | 1 | 16/29 = 55 % | 38–72 % |
| **A1 (`cluster-v2`) frente a v5** | 134 | 23 | 7 | 8 | 2 | **30/38 = 79 %** | 64–89 % |
| A3, fusiones que A1 no hace | 160 | 14 | 4 | 12 | 0 | 18/30 = 60 % | 42–75 % |
| C1 frente a v5 | 1,420 | 23 | 4 | 13 | 0 | 27/40 = 68 % | 52–80 % |
| C2 frente a C1 | 420 | 14 | 4 | 7 | 0 | 18/25 = 72 % | 52–86 % |
| B3 frente a v5 | 7,361 | 10 | 5 | 14 | 1 | 15/29 = 52 % | 34–69 % |
| B4 frente a v5 | 2,772 | 13 | 2 | 15 | 0 | 15/30 = 50 % | 33–67 % |
| Ceelike (pares entre sus clústeres) | — | 7 | 3 | 0 | 0 | 10/10 | 72–100 % |

- Errores típicos (razones de los anotadores en `revision-resultados.json` → `different_examples`): combo frente a
  componente (perfume + perfumero, rodilleras + tobillera), otro modelo del mismo tipo (tensiómetro de brazo y de muñeca,
  tenis de otra línea, otra fragancia de la misma casa), otra capacidad de un bien duradero (freidora 12 L y 8 L).
- **Elección: A1 = `cluster-v2`.** Es la única variante que sube el recobrado en las etiquetas apartadas sin bajar su
  precisión y cuyas fusiones nuevas superan la pureza de la línea base (79 % frente a 60 %). A3 recupera algo más en las
  etiquetas, pero lo que añade sobre A1 es el mismo artículo solo 60 % de las veces. B y C quedan por debajo o con señales
  contradictorias (C: 68–72 % en la revisión, precisión 0.84 en las etiquetas).
- La unión de `bands-v5` medida a nivel de miembro al azar da 55 %, frente al 81 % en la arista que la causa (H-532): el
  listado que se une suele ser el mismo artículo que su vecino, pero el destino ya está mezclado (H-548).

**Flag para `cv2.9`:**

```bash
py manage.py build_clusters_v2 --build cv2.9 --bands bands-v5 --cluster cluster-v2 --scorer-version ps2 \
    --supplier-identity sg-v2 --created-before <T> --pairs-build <rv2.x> --judge-budget-minutes 60
```

El resumen trae `clusters.partition.must_link` y `options.cluster_version`; el informe del comando, la línea «uniones
obligatorias (post): …».

## 6. Ceelike antes y después (H-549)

| | grupos de sus 6 listados (1935096, 2030744, 2036460, 2092953, 2074881, 2099543) |
|---|---|
| `cv2.8` | 4 (3 + 1 + 1 + 1) |
| cualquiera de las 15 variantes, con las etiquetas que usó `cv2.8` | 4 (3 + 1 + 1 + 1): no hay ACCEPT ni etiqueta entre sus clústeres |
| `bands-v5` (con o sin `cluster-v2`) + las 10 etiquetas ciegas de la revisión | **1 (6)** |

Las 10 etiquetas están en `ceelike-propuestas.csv` y dentro de `revision-etiquetas.csv` (formato de
`import_claude_labels.py`, validadas con `parse_labels_csv`: 275 filas, 0 rechazos). **No importadas** (D-528).

## 7. Efecto estimado en candidatos y entregables (`p1_proyeccion.py` → `proyeccion-cv2.9.json`)

Sobre las decisiones de `cv2.8` más las etiquetas de hoy (2,932 sin UNSURE: 279 pares nuevos y 102 actualizados frente a
`cv2.8`) y las 10 de Ceelike; ganadores = `winners_v2` de `cv2.8` (26,890 entregables, 65,430 candidatos) por su listado
representativo. Usa las etiquetas, así que es un antes/después, no una medida de precisión.

| | clústeres | singletons | máx. | 1 identidad | ≤ 2 identidades | ≥ 3 identidades |
|---|---:|---:|---:|---:|---:|---:|
| `cv2.8` (re-simulado) | 142,465 | 105,895 | 90 | 117,388 | 133,505 | 8,960 |
| `bands-v5` + etiquetas de hoy | 132,669 | 101,213 | 92 | 111,717 | 122,669 | 10,000 |
| **`bands-v5` + `cluster-v2` + etiquetas de hoy** | 132,465 | 101,192 | 120 | 111,667 | 122,596 | 9,869 |

| | «únicos» de `cv2.8` que dejan de serlo | entregables → ≥ 3 identidades | entregables únicos que ganan competidor | entregables en el grupo de otro entregable | candidatos → ≥ 3 |
|---|---:|---:|---:|---:|---:|
| `bands-v5` | 5,236 | 6 (top-100: 0) | 62 | 300 | 15 |
| **`bands-v5` + `cluster-v2`** | 5,265 | 14 (top-100: 0) | 57 | 321 | 26 |

- El efecto en la lista es pequeño porque el modelo de ganadores ya descontaba los ACCEPT sin unir (`q_accept_unmerged`
  0.5) y la mayor parte de la sobre-partición está en la zona gris (48 %, H-532), que ningún enlace resuelve.
- Ejemplos del top-500 que cambian (`proyeccion-cv2.9.json` → `ejemplos_top500`): nº 71 «combo bolso bota Vélez» se une a
  «combo bolso botín Vélez» (1 → 2 identidades); nº 212 «deshumificador absorbente de agua» pasa de 2 a 7 listados (misma
  identidad). **Anomalía:** el nº 8, «chaqueta italiana importada» (639522), usa la foto de una gorra de su mismo proveedor
  (pHash 0, visual 1.0) y `bands-v5` lo une a las dos gorras; la unión sigue a la foto, el título del listado es el error.

## 8. Limitaciones

- La re-simulación no repite juez ni scorer: las decisiones son las de `cv2.8`; en `cv2.9` el juez verá otra cola (el primer
  pase de `cluster_products` ya lleva las uniones). 166 listados difieren de `cv2.8` por redondeo.
- Etiquetas apartadas: aproximación de su banda sin etiqueta (§1). Las etiquetas vienen de colas sesgadas (ganadores,
  gris, reglas): por eso se añade la revisión al azar de fusiones.
- Revisión: 25–40 pares por estrato (IC anchos); un anotador por par (control 8/8). La línea base es por clúster, no por par.
- No se construyó `cv2.9-lab` (memoria); el camino completo del comando con `--cluster cluster-v2` se prueba en
  `tests/test_enlace_clustering.py` sobre el catálogo sintético de `test_cluster_v2_db`.

## 9. Código, tests y reproducción

| commit | qué |
|---|---|
| `dc8b6ee` | `merge_must_links`, `denominator="observed"` (+ `min_coverage`, `observed_pairs_in_reach`), `tighten_keeps_init`, claves `must_link` y `linkage` en `cluster_products` |
| `e9385f8` | `CLUSTER_V2` (`cluster-v2`), `CLUSTER_LAB_OBS`, `CLUSTER_LAB_OBS_R75`, `CLUSTER_CONFIGS`, `build_clusters_v2 --cluster`, `options.cluster_version`, `exclude_from_linkage` |

```bash
W=<carpeta de trabajo>; S=docs/evidencia/enlace-clustering/scripts   # OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
py $S/c1_cargar.py $W; py $S/c2_extra.py $W                     # decisiones de cv2.8, títulos, ganadores, etiquetas
py $S/r0_diagnostico.py $W $W/r0.json                           # §2
py $S/r1_variantes.py $W $W/r1.json --folds [--only A1_ml_post,…] # §4 (≈ 25 min todas)
py $S/h1_muestra.py $W $W/revision/pairs.json     # §5 (y --plan/--not-in/--skip/--intra); pairs.json no se versiona:
                                                  # lleva descripciones de proveedores (algunas con teléfonos)
py $S/a2_revision.py docs/evidencia/enlace-clustering docs/evidencia/enlace-clustering/revision-resultados.json
py $S/p1_proyeccion.py $W $W/p1.json --extra docs/evidencia/enlace-clustering/ceelike-propuestas.csv --cluster cluster-v2
py $S/t1_tablas.py docs/evidencia/enlace-clustering
```

Hallazgos H-545…H-549 y decisiones D-525…D-529 en `docs/bitacora/`.
