# Identidad de proveedor `sg-v2`: cuentas del mismo negocio por catálogo compartido (H-450…H-458, D-430…D-434)

- **Actor:** agente-proveedores-2 (sesión autónoma de la noche del 27 al 28 de septiembre de 2026).
- **Rama:** `feat/supplier-identity-v2` (worktree `mse-wt-proveedores2`, desde `desarrollo@2093378`). Código en
  `12b55a0`; este documento, las etiquetas y el guion de validación en los commits siguientes de la rama.
- **BD:** `mse_dev` (puerto 5434), **solo lectura**: `build_supplier_groups --dry-run`, el guion de validación y SQL con
  `sql_ro.py`. `supplier_groups` no se tocó (sigue con las filas de `sg-v1`; ver D-433).
- **Horas:** 22:34–23:25 (UTC−5). Las cifras de cuentas cambian un poco entre corridas porque el loader sigue creando
  cuentas (7,702 → 7,736 entre las 22:46 y las 23:16); cada informe dice con cuántas se hizo.
- Datos y salidas: [`supplier-identity-v2/`](supplier-identity-v2/).

## 1. Por qué

`sg-v1` une cuentas por teléfono, URL o nombre de tienda (+ persona o ciudad). En el lote `b08` los anotadores
señalaron 13 parejas de cuentas que son el mismo negocio (14 si el trío del reloj «Ultra 8» se cuenta como 3 parejas) y
`sg-v1` solo une 2 (H-413). Si dos cuentas de un negocio no se unen, un producto de un proveedor cuenta como 2 y se
pierde como candidato (en `cv2.7` ningún clúster con k = 2 es candidato, H-410).

## 2. Qué separa a las parejas del mismo negocio (hallazgos)

### 2.1 La hora de subida está en el nombre del archivo (H-450)

La galería de cada producto guarda `colombia/products/<id>/<epoch de 10 dígitos><nombre original>`: el reloj del lote
`b08` son `916378/1718472231X8 2.jpg` (cuenta 39512), `916381/1718472375X8 2.jpg` (125258) y
`916382/1718472385X8 2.jpg` (78620): la misma foto, el mismo archivo y el mismo precio subidos en 154 s con IDs
consecutivos. `products.created_at` no sirve (es la hora de carga en MSE). El 86 % de las fotos lleva la hora (muestra
de 1 de cada 20 productos: 8,336 de 9,711 a las 23:20;
[`formato-nombres-archivo.sql`](supplier-identity-v2/formato-nombres-archivo.sql) →
[`.txt`](supplier-identity-v2/formato-nombres-archivo.txt)).

Densidad de pares de productos de cuentas distintas que comparten un pHash exacto (de 2–10 cuentas), por la diferencia
entre sus primeras subidas ([`densidad-co-subidas.sql`](supplier-identity-v2/densidad-co-subidas.sql) →
[`.txt`](supplier-identity-v2/densidad-co-subidas.txt)):

| diferencia | pares (cuentas que `sg-v1` no une) | pares por segundo | pares (ya unidas en `sg-v1`) |
|---|---:|---:|---:|
| 0–1 min | 1,144 | 19.07 | 306 |
| 1–10 min | 1,550 | 2.87 | 329 |
| 10–60 min | 1,109 | 0.37 | 242 |
| 1–6 h | 343 | 0.019 | 158 |
| 6–24 h | 202 | 0.0031 | 85 |
| 1–7 días | 743 | 0.0014 | 493 |
| 7–30 días | 1,156 | 0.00058 | 464 |
| 30–365 días | 6,499 | 0.00022 | 1,827 |

Con la densidad de fondo de 1–7 días (0.0014 pares/s), en 10 min se esperan ≈ 1 par por azar; hay 2,694. Dos negocios
distintos comparten fotos de fábrica, pero **no las suben una y otra vez en el mismo minuto**: la co-subida es una
señal de operación común, no de catálogo común.

### 2.2 Otras pistas medidas

- **Nombres cruzados** (H-457): «UNMERCO» es la tienda de 22984 y la **persona de contacto** de 556521; «King
  Jackets» igual (114790 / 268744); «TIENDA NIIX» es la persona de la cuenta VYLEX. `sg-v1` solo compara tienda con
  tienda. Un nombre solo (sobre todo una persona de contacto) no basta: en `sg-v2` cuenta si además comparten
  catálogo (§3).
- **Menciones** (evidencia de validación, no regla): la descripción de 796149 dice «¡somos mejoronline!» (37945
  MejorOnline); la de 147195 lleva el banner «derocha store» (45331); 354615 sube «calostro amarantta.jpg» y la persona
  de 464743 es «amarantta natu…». Hay 31 menciones del teléfono de otra cuenta en descripciones o títulos (28 parejas de
  cuentas; 18 ya unidas en `sg-v1`) ([`menciones-telefono.sql`](supplier-identity-v2/menciones-telefono.sql) →
  [`.txt`](supplier-identity-v2/menciones-telefono.txt)). Un revendedor puede copiar la descripción de su mayorista,
  así que no se usa como regla.
- **Listados idénticos sin co-subida no bastan** (H-453): 359 parejas comparten al menos un listado idéntico (foto +
  precio + título casi igual); las que más, sin ninguna co-subida, son perfumerías con fotos de marca (80 listados
  idénticos, 61 % del catálogo menor, subidos con meses de diferencia) y no se pueden decidir. `sg-v2` no une por
  proporción de catálogo.
- **Las bodegas no sirven** (H-455): de 7,150 bodegas, 7,128 son de una sola cuenta; de las 157 parejas que `sg-v1`
  une (mismo teléfono en su mayoría), 134 tienen bodega las dos y solo 4 comparten una
  ([`bodegas.sql`](supplier-identity-v2/bodegas.sql) → [`.txt`](supplier-identity-v2/bodegas.txt)).
- **SKU**: las cuentas de un mismo negocio a veces comparten SKU descriptivos («RELOJ SMARTWATCH X8») o prefijos
  privados (73779 / 215864, H-037), pero la red de Cali de §4 usa un esquema de SKU distinto en cada cuenta. No se usa.

## 3. Reglas `sg-v2` (implementadas; propuesta D-430)

`sg-v2` = todas las reglas de `sg-v1` (sin cambios) + dos enlaces por catálogo
(`services/supplier_identity.GROUPINGS["sg-v2"]`):

1. **`co_upload`**: al menos **3** productos (del lado con menos) subidos por las dos cuentas **a ≤ 10 min** con la
   misma foto exacta (pHash de ≤ 10 cuentas) o el mismo archivo original de nombre no genérico (se descartan «1.jpg»,
   «image.png», «portada.png»…; `generic_upload_name`).
2. **`name_catalog`**: un nombre distintivo común entre tienda y/o persona de contacto (persona no genérica; el nombre
   de ≤ 4 cuentas) **y** al menos una foto exacta en común o una co-subida; si el nombre solo coincide entre
   personas de contacto, hace falta un listado idéntico (foto + precio + título) o una co-subida.

Los grupos siguen siendo componentes conexas (el `group_id` = menor `supplier_id`). Una foto de fábrica sola no une
nada.

## 4. Validación ([`validacion-parejas.csv`](supplier-identity-v2/validacion-parejas.csv), escrita a mano)

188 parejas revisadas con títulos, precios, horas de subida, IDs, nombres, ciudades y textos
(dossiers generados en el scratchpad de la sesión; lo relevante está en la columna `nota`):

| conjunto | parejas | cómo se eligieron |
|---|---:|---|
| `b08` | 14 | las del lote (el trío del reloj como 3 parejas); SAME por definición |
| `pos_indep` | 32 | halladas con evidencia que no sale del catálogo: mención del nombre o el teléfono de la otra cuenta (8), mismas ciudades poco comunes (2), mismo nombre (22) |
| `nuevo_v2` | 49 | los demás enlaces nuevos de `sg-v2` (todos revisados) |
| `k2` | 13 | los que solo entrarían con 2 co-subidas |
| `dificil` | 20 | 18 de las 25 parejas con más listados idénticos y < 3 co-subidas que `sg-v1` no une (las otras 7 ya están en otros conjuntos) + 2 con una mención dudosa |
| `neg_azar` | 60 | al azar (semilla 20260928) entre las 6,941 parejas que comparten un pHash con otro precio o título |

**Criterio de la revisión.** SAME con evidencia fuera del catálogo (lote, mención, nombre, ciudades), o por catálogo
solo si la operación es claramente una: ≥ 10 co-subidas con mediana ≤ 120 s o ≥ 80 % idénticas, o co-subidas en el
mismo instante (mediana ≤ 10 s e IDs a ≤ 10; 2 de las 16 SAME por catálogo se marcaron por el contexto de su grupo).
UNSURE si las co-subidas son sueltas (minutos) o los precios y títulos cambian, sin otra evidencia; DIFF si hay
evidencia de negocios distintos (en `neg_azar`: una sola foto de fábrica, otro título o precio, meses de diferencia).

Resultado ([`evaluacion.md`](supplier-identity-v2/evaluacion.md), `scripts/analysis/supplier_identity_v2_eval.py`):

| conjunto | parejas | unidas por `sg-v1` | unidas por `sg-v2` |
|---|---:|---:|---:|
| `b08` | 14 | 2 | **12** |
| `b08` sin la débil (Discomercial / TIENDAS TOP) | 13 | 2 | 11 |
| positivas por mención o ciudades (evidencia que ninguna regla usa) | 10 | 0 | **6** |
| positivas por nombre (no independiente: `sg-v2` usa el nombre) | 22 | 0 | 21 |
| negativas al azar | 60 | 0 | **0** |
| difíciles (sin decidir) | 20 | 0 | 0 |

Enlaces nuevos directos de `sg-v2` (los que `sg-v1` no tenía): **86**: SAME 54, UNSURE 32, **DIFF 0** → precisión
estricta (UNSURE como error) 0.63; sobre las decididas 1.00 (54/54; con 54 de 54 el intervalo de Wilson al 95 % va de
0.93 a 1). `co_upload`: 33 SAME / 28 UNSURE; `name_catalog`: 23 / 4. Perdidas de `b08`: «pppp» / CUADRA2.DROP (no
comparten ninguna foto en la BD) y «estilo distribuidora» / «distribuidora estilo» (1 listado idéntico, nombre
genérico «estilo»).

**¿Qué son las 28 UNSURE de `co_upload`?** (H-452) El guion mide el mismo perfil en las 28 parejas que `sg-v1` ya une
por teléfono, URL o nombre y tienen ≥ 3 co-subidas (el mismo negocio por otra vía): solo 7 pasan el criterio estricto;
su mediana de Δt es 174 s y la de % idénticas 0.50, como las UNSURE (189 s; 0.60). Es decir, los negocios
confirmados suben a la vez con minutos de diferencia y con precios o títulos distintos entre cuentas; el criterio de la
revisión es conservador y las UNSURE se parecen a negocios confirmados. El riesgo que queda (H-454) son las **redes
de tiendas aliadas**: TIENDAS TOP, MAEVA SHOP, PERLAZA SHOP y Discomercial (Cali) suben los mismos cosméticos
importados, con los mismos precios, intercalados en minutos (IDs 2137644–2137667 para «Pretty Glow Box»), pero cada
cuenta tiene su esquema de SKU y su bodega: puede ser un importador con cuatro vitrinas o cuatro revendedores de un
importador. `sg-v2` los une (4 cuentas).

Variantes (misma tabla, §3 de la evaluación):

| variante | enlaces nuevos | SAME | UNSURE | b08 | mención | neg. |
|---|---:|---:|---:|---:|---:|---:|
| **`sg-v2` (K = 3, 10 min)** | 86 | 54 | 32 | 12/14 | 6/10 | 0/60 |
| K = 2 | 103 | 59 | 44 | 12/14 | 9/10 | 0/60 |
| K = 4 | 78 | 51 | 27 | 12/14 | 6/10 | 0/60 |
| K = 5 | 74 | 49 | 25 | 12/14 | 5/10 | 0/60 |
| ventana 5 min | 81 | 54 | 27 | 12/14 | 6/10 | 0/60 |
| ventana 30 min | 94 | 56 | 37 (+1 sin etiqueta) | 12/14 | 7/10 | 0/60 |
| solo `co_upload` | 61 | 33 | 28 | 10/14 | 5/10 | 0/60 |
| solo `name_catalog` | 27 | 23 | 4 | 4/14 | 1/10 | 0/60 |

K = 2 añade 17 enlaces de los que 12 son dudosos; K = 4 quita 8 (5 dudosos, 3 SAME). Se queda K = 3 y 10 min.

## 5. Cuántas cuentas se unen de más frente a `sg-v1` (H-456)

[`build-sg-v2-dryrun.md`](supplier-identity-v2/build-sg-v2-dryrun.md) §6b (7,736 cuentas a las 23:16, las dos
agrupaciones en memoria sobre las mismas cuentas):

| versión | identidades | grupos con ≥ 2 cuentas | cuentas en esos grupos | cuentas sobrantes |
|---|---:|---:|---:|---:|
| `sg-v1` | 7,603 | 114 | 247 | 133 |
| `sg-v2` | 7,532 | 165 | 369 | 204 |

`sg-v2` une **71 identidades** más: 140 cuentas cambian de grupo, 98 parejas de cuentas pasan a ser el mismo
proveedor, **0** dejan de serlo. El grupo mayor sigue siendo el de 5 cuentas de `sg-v1` (LIFE & NATURA); de los 59 grupos que crecen o aparecen,
44 tienen 2 cuentas, 8 tienen 3 y 7 tienen 4 (entre ellos la red de Cali y Geeka / Igniz / Hornet / cuenta de Heidy):
la transitividad no forma cadenas largas. `reason` de las cuentas
agrupadas: phone 192, `co_upload` 80, `name_catalog` 42, name_person 28, name_city 27.

## 6. Efecto en `cv2.7` (sin reconstruirlo ni repuntuarlo; H-456)

k = identidades distintas entre las cuentas con listados vendibles activos hoy de cada clúster PRODUCT, con `sg-v1`
y con `sg-v2` (mismas cuentas, mismos listados). Fuente: §9 de `build-sg-v2-dryrun.md` y §4 de `evaluacion.md`.

| k con `sg-v1` | clústeres | bajan de k | → k = 1 | → k = 2 | → k = 3 | candidatos hoy |
|---|---:|---:|---:|---:|---:|---:|
| 1 | 95,281 | — | — | — | — | 49,802 |
| 2 | 13,632 | 1,952 | 1,952 | — | — | 0 |
| 3 | 3,838 | 803 | 134 | 669 | — | 0 |
| 4 | 1,551 | 474 | 43 | 83 | 348 | 0 |
| 5 | 750 | 278 | 0 | 15 | 48 | 0 |
| 6 | 453 | 176 | 0 | 0 | 6 | 0 |
| > 6 | 805 | 379 | 0 | 0 | 1 | 0 |
| **total** | 116,310 | **4,062** | **2,129** | 767 | 403 | 49,802 |

- 4,062 clústeres bajan de k; **2,129 llegan a k = 1** (hoy ninguno es candidato: con k = 2 no hay candidatos, H-410)
  y 944 pasan de k > 2 a k ≤ 2.
- Por la etiqueta de la unión que los baja: 3,048 (1,600 a k = 1) solo por uniones SAME; 1,014 (529 a k = 1) por
  alguna unión UNSURE; 0 por DIFF.
- **Cuántos pasarían a ser candidatos: no medido** (hace falta re-puntuar). Referencia
  ([`candidatos-k1-cv2.7.sql`](supplier-identity-v2/candidatos-k1-cv2.7.sql) →
  [`.txt`](supplier-identity-v2/candidatos-k1-cv2.7.txt)): en `cv2.7` los clústeres con k = 1 y 2 listados son
  candidatos en un 50 % (2,384 / 4,745) y, de ellos, los que ya tienen más cuentas que identidades por `sg-v1`, en un
  33 % (338 / 1,022). Si los 2,129 se comportaran igual, serían del orden de 700–1,070 candidatos más.
- Para el explorador de 1–4 proveedores (rama `feat/saturacion-n`): 669 clústeres pasan de 3 a 2, 348 de 4 a 3.

## 7. Implementación y tests

- `services/supplier_identity.py`: `parse_upload_name`, `generic_upload_name`, `title_similarity`,
  `ProductPair` / `CatalogPair`, `catalog_evidence` (pura), `name_keys`, `load_product_pairs` +
  `load_catalog_evidence` (SQL de solo lectura, ≈ 10–25 s en `mse_dev`), `GROUPINGS["sg-v2"]` y el parámetro
  `catalog` de `group_suppliers`. `sg-v1` no cambia (test `test_sg_v2_without_catalog_is_sg_v1`) y sigue siendo la
  versión por defecto.
- `build_supplier_groups`: `--version sg-v2` (lee la evidencia de catálogo), `--compare-version sg-v1` (§6b del
  informe), transición de k en `--impact-build` (§9), y **no reemplaza filas de otra versión sin `--replace-version`**
  (D-431).
- `scripts/analysis/supplier_identity_v2_eval.py`: la validación de §4–§6.
- Tests: `tests/test_supplier_identity_v2.py` (puras) y dos tests de BD nuevos en `tests/test_supplier_groups_db.py`
  (lectura del catálogo con productos, galerías y pHash de prueba; la guarda de versión). Resultado: los 7 archivos
  de tests que tocan la identidad, **124 passed**; la suite completa del worktree, **1,214 passed** en 78 s (§9).

## 8. Qué no se hizo y por qué

- **`sg-v2` no se escribió en `mse_dev`** (D-433): `supplier_groups` tiene `supplier_id` como clave primaria (una
  versión a la vez); escribir `sg-v2` reemplazaría las filas de `sg-v1` con las que se contó `cv2.7`
  (`score_winners_v2 --supplier-identity build` dejaría de encontrarlas y la API mostraría otros `group_id`). Todo se
  midió en memoria (`--dry-run`, guion).
- No se re-puntuó `cv2.7` (candidatos nuevos: no medido).
- Las 32 UNSURE no se resolvieron con fotos: las del mismo archivo son la misma foto por construcción; lo que falta
  saber (¿una empresa o una red de aliados?) no está en las fotos.

## 9. Comandos exactos

```bash
git -C C:/Users/guerr/Documents/market-saturation-engine worktree add ../mse-wt-proveedores2 -b feat/supplier-identity-v2 desarrollo
cd C:/Users/guerr/Documents/mse-wt-proveedores2
py manage.py build_supplier_groups --version sg-v2 --dry-run --compare-version sg-v1 --impact-build cv2.7 --top 25 \
    --report-out docs/evidencia/supplier-identity-v2/build-sg-v2-dryrun.md \
    --json-out docs/evidencia/supplier-identity-v2/build-sg-v2-dryrun.json          # 23:16, 36 s (primera corrida: 23:01)
py scripts/analysis/supplier_identity_v2_eval.py --labels docs/evidencia/supplier-identity-v2/validacion-parejas.csv \
    --build cv2.7 --out docs/evidencia/supplier-identity-v2/evaluacion.md \
    --json-out docs/evidencia/supplier-identity-v2/evaluacion.json                 # 23:08, 54 s
py .claude/skills/mse-contexto/scripts/sql_ro.py -f docs/evidencia/supplier-identity-v2/densidad-co-subidas.sql
py .claude/skills/mse-contexto/scripts/sql_ro.py -f docs/evidencia/supplier-identity-v2/menciones-telefono.sql
py .claude/skills/mse-contexto/scripts/sql_ro.py -f docs/evidencia/supplier-identity-v2/bodegas.sql
py .claude/skills/mse-contexto/scripts/sql_ro.py -f docs/evidencia/supplier-identity-v2/formato-nombres-archivo.sql
py .claude/skills/mse-contexto/scripts/sql_ro.py -f docs/evidencia/supplier-identity-v2/candidatos-k1-cv2.7.sql
py -m pytest -q tests/test_build_scorer.py tests/test_supplier_groups_db.py tests/test_supplier_identity.py \
    tests/test_supplier_identity_counts.py tests/test_supplier_identity_report_sample.py \
    tests/test_supplier_identity_v2.py tests/test_verif_queue.py                    # 124 passed (23:17)
py -m pytest -q -x                                                                  # 1,214 passed, 78 s (23:18–23:20)
```

Para generar `sg-v2` en `mse_dev` cuando se adopte (antes de construir un build con ella; reemplaza `sg-v1`):

```bash
py manage.py build_supplier_groups --version sg-v2 --replace-version --compare-version sg-v1 \
    --report-out docs/evidencia/<carpeta>/supplier-groups-sg-v2.md --json-out docs/evidencia/<carpeta>/supplier-groups-sg-v2.json
py manage.py build_clusters_v2 ... --supplier-identity sg-v2
```

## 10. Filas de cronología

- 2026-09-27 22:34 — worktree `mse-wt-proveedores2` (`feat/supplier-identity-v2`).
- 2026-09-27 23:01 — dry-run de `sg-v2` sobre `mse_dev` con `--compare-version sg-v1 --impact-build cv2.7`.
- 2026-09-27 23:08 — validación sobre 188 parejas etiquetadas a mano.
- 2026-09-27 23:16 — segunda corrida del dry-run (informe con §6b; las cifras de este documento).
- 2026-09-27 23:17 — documentación, bitácora y commits.
- 2026-09-27 23:20 — tests: 124 passed en identidad, 1,214 passed en la suite; fusión de prueba sin conflictos.

## 11. Ajuste de la migración de diciembre de 2023 (D-434, rama `fix/sg-v2-dic2023`)

El agente-cuentas encontró (H-471, [verificación §4](2026-09-27-sg-v2-verificacion.md)) que en diciembre de 2023 Dropi
reescribió en lote las galerías de los productos antiguos: para los productos con `product_id` ≤ 404,010, la hora del
nombre de archivo es la de la migración (6 días: 2023-12-06, 07, 11, 12, 19 y 20, hora de Bogotá), no la de su subida.
Dos productos con la misma foto e IDs parecidos parecen co-subidos sin serlo. Con todos los productos activos, los
bloques de 50,000 IDs por debajo de 400,000 tienen el 79–93 % de sus horas en esos días; el de 400,000–449,999, el 4 %;
los de 450,000 en adelante, 0–12 % (subidas reales de diciembre de 2023)
([`migracion-por-bloques.sql`](supplier-identity-v2/migracion-por-bloques.sql) →
[`.txt`](supplier-identity-v2/migracion-por-bloques.txt), 23:59). Por eso la ventana exige también `product_id` ≤ 404,010.

**Cambio** (`services/supplier_identity.py`, D-451 → D-434): `MIGRATION_DAYS`, `MIGRATION_MAX_PRODUCT_ID = 404_010`,
`migration_time(product_id, ts)` (pura: día en Bogotá, UTC−5 fijo) y el parámetro `migration_max_id_gap` de
`catalog_evidence`: si la hora de **alguno** de los dos productos de una co-subida es de la migración, el par solo cuenta
como co-subida si los `product_id` distan ≤ 20. `GROUPINGS["sg-v2"]["migration_max_id_gap"] = 20`. Fotos comunes y
listados idénticos no cambian; `sg-v1` no cambia. D-451 decía «las dos horas»; se toma «alguna» porque una hora de
migración no fecha la subida de su producto y, entonces, solo la contigüidad de IDs dice algo. Sobre los datos de hoy
las dos lecturas dan lo mismo: de los 3,977 pares de productos a ≤ 10 min (`load_product_pairs` + `migration_time`
en memoria, 23:59), ninguno tiene una sola hora de migración;
67 tienen las dos (33 con IDs a > 20, que dejan de contar, y 34 contiguos, que se quedan).

**Efecto medido** (23:54–23:56, 7,759 cuentas, 26,520 pares de productos; mismos datos para las dos versiones;
[`evaluacion-dic2023.md`](supplier-identity-v2/evaluacion-dic2023.md) §5 y
[`build-sg-v2-dic2023-dryrun.md`](supplier-identity-v2/build-sg-v2-dic2023-dryrun.md)):

| | identidades | enlaces nuevos frente a `sg-v1` | clústeres de `cv2.7` que bajan de k | … llegan a k = 1 | … de k > 2 a ≤ 2 |
|---|---:|---:|---:|---:|---:|
| `sg-v2` del 27 (sin ajuste) | 7,554 | 87 | 4,068 | 2,131 | 946 |
| `sg-v2` (con ajuste) | 7,556 | 84 | 4,059 | 2,126 | 946 |

- **Caen 3 enlaces**, los que anunció el agente-cuentas: 65024 / 65102 (DIFFERENT en su verificación), 10156 / 12067
  (UNSURE) y 24933 / 32477 (SAME: su grupo sigue entero por 24933 / 29544 y 29544 / 32477). **Ningún grupo se parte**;
  se deshacen los dos grupos de 2 cuentas 10156 / 12067 y 65024 / 65102 (+2 identidades). No aparece ningún enlace.
- En `cv2.7`, 10 clústeres suben 1 de k frente al `sg-v2` del 27; 9 dejan de bajar de k frente a `sg-v1` y 5 dejan de
  llegar a k = 1.
- Se quedan las co-subidas de la migración con IDs contiguos: 15048 / 22728 (Δid 9–12) y 19953 / 30954 (Δid 1–7),
  SAME en las dos revisiones (tests con los productos reales).
- Deriva de los datos: frente a los 86 enlaces de §4 (23:16), el `sg-v2` del 27 tiene hoy 87 porque la cuenta 7689 /
  73017 (conjunto `k2`, UNSURE) llegó a 3 co-subidas con un producto cargado después; no toca la migración. Con el
  ajuste quedan **84** enlaces nuevos: 53 SAME, 31 UNSURE, 0 DIFF por la revisión del autor.
- Las co-subidas con ≥ 1 par pasan de 166 a 153 parejas de cuentas y las de ≥ 3, de 89 a 87 (§5b del dry-run).

**Tests:** `tests/test_supplier_identity_v2.py` añade `test_migration_time` (días de Bogotá, tope de ID),
`test_catalog_evidence_ignores_migration_co_uploads_unless_ids_are_contiguous` y
`test_sg_v2_drops_the_migration_link_and_keeps_contiguous_ones` con las co-subidas reales de 65024 / 65102 (desaparece),
15048 / 22728 y 19953 / 30954 (se quedan) y el grupo 24933 (no se parte). Archivos de identidad: **135 passed**; suite
completa: **1,331 passed** en 75 s (23:57–23:58).

**Comandos:**

```bash
py manage.py build_supplier_groups --version sg-v2 --dry-run --compare-version sg-v1 --impact-build cv2.7 --top 25 \
    --report-out docs/evidencia/supplier-identity-v2/build-sg-v2-dic2023-dryrun.md \
    --json-out docs/evidencia/supplier-identity-v2/build-sg-v2-dic2023-dryrun.json                    # 23:54
py scripts/analysis/supplier_identity_v2_eval.py --labels docs/evidencia/supplier-identity-v2/validacion-parejas.csv \
    --build cv2.7 --out docs/evidencia/supplier-identity-v2/evaluacion-dic2023.md \
    --json-out docs/evidencia/supplier-identity-v2/evaluacion-dic2023.json                            # 23:56
py -m pytest -q -x                                                                                  # 1,331 passed
```

`supplier_groups` no se tocó (sigue con `sg-v1`); el refresco genera `sg-v2` con `--replace-version` (D-399).


> **Nota del orquestador (revisión 5, 28 sep):** la línea base «`sg-v2` del 27 sin ajuste» da 4,062 / 2,129 clústeres (medición de las 23:16) y 4,068 / 2,131 (tabla del ajuste, 23:54–23:56). La diferencia es de deriva de datos entre las dos mediciones (el loader cargó productos y cuentas nuevas en esos 40 min, el mismo motivo del paso de 86 a 87 enlaces explicado arriba); no es un error de cálculo. Para comparar el ajuste, vale la tabla de las 23:54–23:56, donde las dos versiones se midieron sobre los mismos datos.
