# Identidad de proveedor (`supplier_groups`, versión `sg-v1`; `sg-v2` propuesta en §5, `sg-v3` propuesta en §6)

Un mismo negocio aparece en Dropi con varias cuentas (`supplier_id` distintos): «GRAVIFLY» publica con 5076, 167740 y
207761; «LIFE & NATURA», «Nutravida» y «Explora tu vida» son cinco cuentas con dos teléfonos. El motor medía la
saturación como **cuentas** distintas, así que un producto vendido por dos cuentas del mismo negocio contaba como S = 2
(H-212). Desde la migración `0023_supplier_identity` el motor cuenta **identidades de proveedor**: las cuentas que
comparten teléfono, URL de tienda o nombre de tienda (con persona o ciudad) son un solo proveedor.

- Propuesta: D-214 (agente-calibracion, H-248). Adopción: D-183 (4). Implementación: D-220…D-223 (agente-proveedores).
- Código: `saturation_engine/services/supplier_identity.py` (reglas, puras), `models/supplier_identity.py`
  (`SupplierGroup`), comando `build_supplier_groups`, y el conteo en `services/clustering_v2/` y
  `services/winners_v2/scoring.py`.
- Evidencia: [`evidencia/2026-09-25-supplier-identity.md`](evidencia/2026-09-25-supplier-identity.md).

## 1. Qué es

`supplier_groups` tiene una fila por cuenta de `suppliers` (en el momento de construirla):

| columna | qué guarda |
|---|---|
| `supplier_id` | la cuenta (PK y FK a `suppliers`) |
| `group_id` | la identidad = el **menor `supplier_id`** de la componente conexa de cuentas enlazadas (determinista) |
| `version` | versión de las reglas (`sg-v1`) |
| `reason` | el enlace más fuerte de la cuenta con otra de su grupo: `phone` > `url` > `name_person` > `name_city`; `self` si está sola |
| `evidence` | JSON: `key` (valor normalizado que unió), `with` (la otra cuenta), `links` (hasta 10 enlaces `[tipo, clave, cuenta]`), `n_links` |
| `created_at` | cuándo se calculó la asignación actual de la fila (una fila que no cambia conserva su hora) |

Solo hay **una versión materializada a la vez** (`supplier_id` es la clave primaria): construir otra versión reemplaza
las filas (desde `sg-v2`, solo con `--replace-version`, §5.4). Una cuenta que el loader creó después de la última construcción no tiene fila y cuenta como **su propia
identidad** hasta la siguiente corrida.

## 2. Reglas `sg-v1`

Dos cuentas se **enlazan** si:

1. **`phone`** — el mismo teléfono normalizado;
2. **`url`** — la misma URL de tienda normalizada;
3. **`name_person`** — el mismo nombre de tienda normalizado **y** la misma persona de contacto, que no es genérica;
4. **`name_city`** — el mismo nombre de tienda normalizado, distintivo, **y** al menos una ciudad en común.

Los grupos son las componentes conexas (union-find): el enlace es transitivo (A ~ B por teléfono y B ~ C por URL →
A, B y C son una identidad). Una clave compartida por **más de 4 cuentas** (teléfono, URL o nombre) es un «hub»
(agencia, teléfono de plantilla, nombre genérico) y no enlaza; el informe la lista.

Configuración (`GROUPINGS["sg-v1"]`): `max_phone_share` 4, `max_url_share` 4, `max_name_share` 4,
`max_person_share` 10, `link_name` `"strong"`.

### 2.1 Normalización

| señal | regla | ejemplo |
|---|---|---|
| nombre de tienda | minúsculas, sin tildes ni puntuación; se quitan las palabras de razón social y relleno (`NAME_STOPWORDS`: distribuidora, distribuciones, comercializadora, importadora, importaciones, sas, s.a.s, sa, ltda, limitada, eu, cia, store, tienda, shop, oficial, online, virtual, grupo, inversiones, «colombia», «bogota», «medellin», «cali»…); vacío si queda < 3 letras o es un marcador (`null`, `undefined`, `n/a`) | «Distribuidora Alma Verde Naturals S.A.S.» → `alma verde naturals`; «IPBK_MOTORS» → `ipbk motors` |
| nombre distintivo | ≥ 2 palabras, o una sola que no esté en `GENERIC_STORE_WORDS` (novedades, variedades, bodega, shopping, belleza, chic, moda, hogar, mayorista, ofertas, market, outlet, tecnología, accesorios, perfumería, cosméticos…) | `novedades` no es distintivo; `belleza pro` y `gravifly` sí |
| persona de contacto (`suppliers.name`) | misma normalización que el nombre (sin palabras de razón social) | «Roman S.A.S» → `roman`; «Importadora» → vacío |
| persona genérica | todas sus palabras son nombres de pila comunes (`GENERIC_FIRST_NAMES`: juan, josé, luis, carlos, andrés, maría, john, jhon, diego, daniel, sandra…) o el nombre lo comparten más de 10 cuentas | «JUAN» (174 cuentas), «Juan Carlos» son genéricos; «Helmunt» no |
| teléfono | solo dígitos; quita el 57 de un número de 12 dígitos; válido con 7–10 dígitos, no un solo dígito repetido ni una secuencia | «+57 324 308 5388» → `3243085388`; «0000000000» → vacío |
| URL | minúsculas, sin esquema, `www.` ni `ww.`, sin consulta; el host; en redes sociales y plataformas (`PATH_HOSTS`) host + la ruta que identifica la cuenta | `https://www.gloint.com.co/` → `gloint.com.co`; `instagram.com/mi.tienda?igsh=…` → `instagram.com/mi.tienda`; `admin.shopify.com/store/x` → igual |
| ciudad | minúsculas, sin tildes ni puntuación | «MEDELLÍN» → `medellin` |

### 2.2 Exclusiones (señales que no identifican a un negocio)

- **Enlaces de registro de afiliado** (`URL_EXCLUDED_HOSTS` y rutas `/auth/register`): `app.dropi.co/auth/register?afl=N`
  (67 cuentas; en 64 `afl` es la propia cuenta), `app.seventyblock.com`, `app.vendeovende.com`. En la calibración
  `app.dropi.co` ya caía como hub; ahora se descarta antes de contar.
- **URLs sin dominio** («Dhstore», «28088», un teléfono en el campo de URL).
- **Nombres de pila genéricos** como apoyo del nombre de tienda (ver §2.1).
- **Nombres de tienda de una sola palabra genérica** para el enlace por ciudad («Novedades» en Cali ≠ otra «Novedades» en
  Cali).
- **Hubs**: una clave compartida por más de 4 cuentas.
- **No se usan como señal**: las bodegas (`warehouse_product`; la 7582 la comparten 20 cuentas, H-248), la categoría,
  el plan de Dropi ni el logo. `user_verified` / `is_verified` tampoco: no dicen quién es quién.

## 3. Cómo se usa

```bash
py manage.py migrate saturation_engine 0023                    # tabla supplier_groups + columnas de clusters_v2
py manage.py build_supplier_groups --version sg-v1 --dry-run   # informe, no escribe
py manage.py build_supplier_groups --version sg-v1             # escribe/actualiza (idempotente)
py manage.py build_supplier_groups --version sg-v1 --impact-build cv2.3 \
    --report-out docs/evidencia/<fecha>-supplier-groups.md --json-out <ruta>.json
```

El informe trae la cobertura de cada señal, claves compartidas, hubs y exclusiones, los grupos (cuentas, identidades,
cuentas sobrantes, tamaños), la distribución por `reason`, los 20 grupos mayores (teléfonos enmascarados, 4 últimos
dígitos) y, con `--impact-build`, cuántos clústeres de un build tienen varias cuentas de una misma identidad. Una
segunda corrida sobre los mismos datos escribe 0 filas nuevas y 0 cambiadas.

**Orden en el pipeline:** `build_supplier_groups` justo **antes** de `build_clusters_v2` (runbook v2 §2.3 y §3),
porque el loader crea cuentas nuevas en cada ciclo.

### 3.1 Clustering (`build_clusters_v2 --supplier-identity`)

- `auto` (defecto): usa `sg-v1` si `supplier_groups` tiene filas de esa versión; si no, cuenta cuentas.
- `none`: cuenta cuentas (el comportamiento anterior a 0023).
- `sg-v1` (u otra versión): la exige; si no tiene filas, el comando falla antes de registrar el build.

Con identidad: `clusters_v2.n_suppliers` (PRODUCT y FAMILY), `n_suppliers_verified` y `competition_tier` cuentan
identidades; `clusters_v2.n_accounts` guarda las cuentas y `supplier_identity_version` la versión. Las clases de
prioridad del juez (clase `a` = toca un clúster de ≤ 2 proveedores) también cuentan identidades. **No cambian** las
bandas ni las aristas: `candidate_pairs.same_supplier`, las aristas `SAME_SUPPLIER` y el paso de variantes siguen
siendo por cuenta (D-221). La verificación SQL del final del build recuenta en la misma unidad.

### 3.2 Ganadores (`score_winners_v2 --supplier-identity`)

- `build` (defecto): la versión que registró el build en `clusters_v2.supplier_identity_version` (cuentas para los
  builds anteriores a 0023).
- `auto`, `none` o una versión: como en el clustering (sirve para medir un build viejo con identidades, en `--dry-run`).

Con identidad, `k` (proveedores observados), P(S ≤ 2), `s_upper90`, las unidades pendientes (un par gris hacia otra
cuenta de la misma identidad ya no añade proveedor), el prior de `title_core` y la regla «juez-verificado» cuentan
identidades. `winners_v2.n_suppliers` = identidades; `breakdown.n_accounts` y `breakdown.supplier_identity_version`
dicen cuántas cuentas hay detrás y con qué versión.

### 3.3 API y UI

- `/api/v2/winners/`: `n_accounts` y `supplier_identity_version` en cada tarjeta (nulos en builds anteriores a 0023).
- `/api/v2/clusters/{id}/`: `n_accounts`, `supplier_identity_version` y, en cada listado (`members`), `group_id` = la
  identidad de su cuenta (dos listados con el mismo `group_id` son el mismo proveedor).
- `/api/v2/families/`: `total_suppliers` en identidades y `total_accounts`.
- Tarjeta de ganador: «1 proveedor (2 cuentas)» cuando hay más cuentas que identidades.

## 4. Límites

- **Falsos positivos posibles por nombre + ciudad.** Un nombre de marca revendido por tiendas distintas de la misma
  ciudad se une: «Sokany Bogota», «SOKANY», «Sokany» (tres teléfonos distintos; dos comparten persona, la tercera entra
  solo por ciudad). `name_city` es el `reason` de 27 de las 236 cuentas agrupadas. Si un grupo resulta falso, la solución es una regla nueva
  (versión `sg-v2`) o una lista de excepciones, no editar filas a mano (la próxima corrida las reescribe).
- **Teléfonos distintos no vetan**: «LIFE & NATURA» (205052, 281694) tiene dos teléfonos y los anotadores confirmaron
  que es una sola empresa (H-212).
- **Falsos negativos**: 43.5 % de las cuentas no tiene teléfono válido y 94.8 % no tiene URL útil; dos cuentas del mismo
  negocio con nombres distintos y sin teléfono no se unen. Las bodegas compartidas no se usan (agencias logísticas).
- **Falsos negativos por la persona genérica**: «MODA LANDAZURY» 14341 (persona «Victor», sin ciudad) ya no se une a
  1381 como en la medición de la calibración, ni las dos cuentas «Ofertix» (persona «Fernando», compartida por más de 10
  cuentas); a cambio se separan «Novedades», «La Bodega», «Chic» y «Shopping» (nombres genéricos). Comparación completa:
  [compare-calibracion.md](evidencia/supplier-identity/compare-calibracion.md).
- **Una versión a la vez**: el `group_id` que muestra la API es el de las filas actuales, aunque el build se haya
  contado con una construcción anterior de la misma versión (el loader añade cuentas; la verificación SQL y el
  recuento de ganadores avisan si el conteo guardado ya no coincide).
- **Umbrales sin etiquetas**: los topes (4 cuentas por clave, 10 por persona) y las listas de palabras salen de la
  inspección de los datos de hoy (4,805 cuentas), no de un conjunto etiquetado de pares de cuentas.

## 5. `sg-v2`: cuentas del mismo negocio por catálogo compartido (propuesta D-430)

`sg-v1` une solo 2 de las 13 parejas de cuentas que los anotadores del lote `b08` señalan como un mismo negocio
(H-413): las demás no comparten teléfono ni nombre de tienda, pero publican **los mismos productos a la vez**.
`sg-v2` = las reglas de `sg-v1` (sin cambios) + dos enlaces por catálogo (`GROUPINGS["sg-v2"]`,
`load_catalog_evidence`). Evidencia: [`evidencia/2026-09-28-supplier-identity-v2.md`](evidencia/2026-09-28-supplier-identity-v2.md).

### 5.1 La señal: co-subidas

Dropi nombra cada foto de la galería `colombia/products/<id>/<epoch de 10 dígitos><nombre original>` (el 86 % de las
fotos): la hora de subida y el archivo original salen del nombre. Una **co-subida** es un par de productos de dos
cuentas con la misma foto exacta (pHash de ≤ 10 cuentas) o el mismo archivo original de nombre no genérico, cuyas
primeras subidas distan ≤ 10 min. Dos negocios distintos comparten fotos de fábrica, pero no las suben en el mismo
minuto: los pares de fotos compartidas a ≤ 10 min son ~1,000–3,000 veces más densos que el fondo de 6 h–7 días
(H-450). `products.created_at` no sirve (es la hora de carga en MSE).

### 5.2 Reglas nuevas

| enlace | regla | por qué |
|---|---|---|
| `co_upload` | ≥ **3** productos (del lado con menos) co-subidos por las dos cuentas | con 3, 0 de 60 parejas al azar que comparten una foto de fábrica; 2 añade 17 enlaces, 12 dudosos (H-452) |
| `name_catalog` | nombre distintivo común entre tienda y/o persona de contacto (≤ 4 cuentas; persona no genérica) **y** ≥ 1 foto exacta en común o una co-subida; si solo coincide la persona de contacto, un listado idéntico (foto + precio + título) o una co-subida | «UNMERCO» (tienda) = «Unmerco» (persona), «King Jackets», «TIENDA NIIX»: `sg-v1` solo compara tienda con tienda (H-457) |

**Migración de diciembre de 2023** (H-471, D-434): Dropi reescribió las galerías de los productos con `product_id` ≤
404,010 en 6 días (2023-12-06, 07, 11, 12, 19 y 20, hora de Bogotá), y la hora de su nombre de archivo es la de la
migración. Si alguno de los dos productos de una co-subida tiene esa hora (`migration_time`), solo cuenta con
`product_id` a ≤ 20 (`migration_max_id_gap`). Quita 3 de los 87 enlaces nuevos (65024 / 65102, 10156 / 12067,
24933 / 32477) sin partir ningún grupo.

No se usan: la proporción de catálogo idéntico sin co-subidas (perfumerías con fotos de marca: 80 listados idénticos
sin poder decidir, H-453), las bodegas (cada cuenta tiene la suya: 4 de 157 parejas de `sg-v1` comparten una, H-455),
los SKU y las menciones del teléfono o el nombre de otra cuenta en las descripciones (un revendedor copia el texto
de su mayorista; sirven para validar).

`reason` de `supplier_groups` admite `co_upload` y `name_catalog` (la columna es texto; las `choices` del modelo no se
tocaron para no crear una migración). `evidence.key` de un enlace `co_upload` = «N co-subidas».

### 5.3 Validación (188 parejas revisadas a mano)

| conjunto | parejas | `sg-v1` | `sg-v2` |
|---|---:|---:|---:|
| `b08` (el trío del reloj como 3 parejas) | 14 | 2 | 12 |
| positivas por mención o ciudades (ninguna regla lo usa) | 10 | 0 | 6 |
| negativas al azar (comparten una foto con otro precio o título) | 60 | 0 | 0 |

De los 86 enlaces nuevos: 54 SAME, 32 UNSURE, 0 DIFF. Las UNSURE (co-subidas con minutos de diferencia y precios o
títulos distintos) tienen el mismo perfil que las parejas que `sg-v1` ya une por teléfono (solo 7 de 28 pasarían el
criterio estricto de la revisión, H-452); el riesgo que queda son redes de tiendas aliadas que publican el catálogo de
un importador a la vez (la red de 4 cuentas de Cali, H-454). Frente a `sg-v1`: 71 identidades menos (7,603 → 7,532 con
7,736 cuentas), grupos de ≤ 4 cuentas nuevas (H-456).

### 5.4 Uso

```bash
py manage.py build_supplier_groups --version sg-v2 --dry-run --compare-version sg-v1 --impact-build cv2.7   # medir
py manage.py build_supplier_groups --version sg-v2 --replace-version                                       # escribir
py manage.py build_clusters_v2 ... --supplier-identity sg-v2
```

- La evidencia de catálogo se lee en cada corrida (≈ 10–25 s en `mse_dev`, ≈ 26,000 pares de productos).
- `--compare-version` agrupa también con otra versión **en memoria** sobre las mismas cuentas: §6b del informe (qué
  une de más) y, con `--impact-build`, §9 (transición de k por clúster con los listados de hoy).
- **Una versión a la vez**: escribir una versión distinta de la que tiene la tabla exige `--replace-version` (D-431);
  sin él, el comando falla antes de escribir. Reemplazar `sg-v1` por `sg-v2` deja a los builds contados con `sg-v1`
  (hoy `cv2.7`) sin sus filas: `score_winners_v2 --supplier-identity build` falla y la API muestra los `group_id`
  nuevos. Se hace justo antes del build que la use (D-433).
- `sg-v1` sigue siendo la versión por defecto (`auto`).

## 6. `sg-v3`: cuentas gemelas por catálogo espejo (propuesta D-595…D-599)

En las sondas de Dropi del 28 y el 30 de septiembre aparecen cuentas gemelas: el mismo título, precio y stock en dos
cuentas. `sg-v2` no une a varias porque no comparten ninguna foto: Botania sube imágenes generadas y VitalEcoms fotos
propias (H-615). `sg-v3` = las reglas de `sg-v2` (sin cambios) + el enlace `catalog_mirror` (`GROUPINGS["sg-v3"]`,
`load_mirror_evidence`). Evidencia: [`evidencia/2026-09-30-identidad-3.md`](evidencia/2026-09-30-identidad-3.md).

### 6.1 La señal y la regla

- **Listado espejo:**
  - título casi igual: Jaccard de palabras ≥ 0.8;
  - precio de proveedor a ≤ 3 %;
  - sin los productos comunes (espejo en más de 4 cuentas).
- **La foto no se exige.** Las gemelas vuelven a fotografiar; solo se informa (`n_same_photo`).
- **Stock informativo:** igual en las dos cuentas, ≥ 20 y no múltiplo de 50. 100, 200, 1000 o 4500 son stocks de
  relleno que usan también revendedores distintos.
- **Enlace:** ≥ 3 listados espejo (del lado con menos) y una de estas dos condiciones:
  - **≥ 30 % del catálogo de la cuenta menor** y un apoyo:
    - ≥ 3 stocks informativos iguales (inventario compartido);
    - ≥ 1 co-subida de `sg-v2`;
    - un nombre en común (`shared_name`);
    - o la misma persona de contacto, aunque sea un nombre de pila común;
  - **≥ 10 % con un nombre distintivo en común**:
    - la misma persona no genérica;
    - un nombre compacto contenido en el otro, de ≥ 6 letras;
    - o una palabra distintiva de ≤ 4 cuentas.
- **El espejo sin apoyo no enlaza.** En la revisión, 2 DIFF de 10, y las perfumerías con fotos de marca caen ahí
  (H-453).
- **`reason`** de `supplier_groups` admite `catalog_mirror`. `evidence.key` = «171 espejo (84 %): stock 108».

### 6.2 Validación y efecto (H-616…H-618)

- **Revisión a mano de 40 parejas:**
  - los 30 enlaces nuevos: 25 SAME, 5 UNSURE y 0 DIFF;
  - 10 de las 30 parejas de espejo alto sin apoyo: 5 SAME, 3 UNSURE y 2 DIFF.
- **Frente a `sg-v2`:** 25 identidades menos (7,964 → 7,939 con 8,175 cuentas), 36 parejas de cuentas nuevas y grupos
  de ≤ 5 cuentas.
- **En `cv2.8`, sin repuntuar:**
  - 135 de los 489 entregables con k = 2 pasan a k = 1: 123 por uniones SAME y 12 por UNSURE;
  - 398 clústeres pasan de 2 a 1 y 91 de 3 a 2.

### 6.3 Uso

```bash
py manage.py build_supplier_groups --version sg-v3 --dry-run --compare-version sg-v2 --impact-build cv2.8   # medir
py manage.py build_supplier_groups --version sg-v3 --replace-version                                       # escribir
py manage.py build_clusters_v2 ... --supplier-identity sg-v3
```

- El catálogo espejo se calcula en cada corrida: ≈ 7 s en `mse_dev`, sobre ≈ 239,000 listados.
- **Una versión a la vez.** `supplier_id` es la clave primaria. Escribir `sg-v3` reemplaza las filas `sg-v2` que usa
  `cv2.8`, así que se hace justo antes del build que lo use (D-433, D-597).
- **Informe.** La §5c lista los enlaces y el espejo alto sin apoyo. Con `--impact-build`, la §9 cuenta también los
  entregables que bajan de k.
