# Identidad de proveedor `sg-v1` materializada, conteo de identidades y `bands-v2vt` — evidencia

- **Fecha:** 2026-09-25, 09:33–10:05 (hora local de la máquina, `date`).
- **Agente:** agente-proveedores (rango H-250…H-259 / D-220…D-229), encargo de D-183 (4) y (2).
- **Rama / worktree:** `feat/supplier-identity` en `../mse-wt-proveedores`, desde `desarrollo@58a4dd9`. Commits en
  `git log desarrollo..feat/supplier-identity`.
- **BD:** `mse_dev` (docker `market-saturation-engine-db-1`, puerto 5434), compartida con el loader (ciclo de 5 min) y la
  GPU (`extract_concepts`). No se usó la GPU, no se reconstruyó `candidate_pairs`, no se escribieron clústeres, ganadores
  ni builds: los builds y la puntuación de esta evidencia son `--dry-run` o en memoria. Solo se escribió
  `supplier_groups` (tabla nueva de la migración 0023).
- **Qué es y cómo se usa:** [supplier-identity.md](../supplier-identity.md). Datos crudos y salidas:
  [`supplier-identity/`](supplier-identity/).

## 0. Comandos, en orden

| hora | comando | resultado |
|---|---|---|
| 09:40 | `py manage.py migrate saturation_engine 0023` | `Applying saturation_engine.0023_supplier_identity... OK` (solo esta migración; 0001…0022 ya estaban) |
| 09:41 | `py manage.py build_supplier_groups --version sg-v1 --dry-run --impact-build cv2.3` | prueba del informe (4,640 cuentas; no escribe; salida no guardada) |
| 09:52 | `py manage.py build_supplier_groups --version sg-v1 --impact-build cv2.3 --report-out … --json-out …` | primera escritura (4,751 cuentas, 110 grupos). **Reemplazada** a las 09:59 tras corregir `wa.me/message` (§3) |
| 09:59:57 | `py manage.py build_supplier_groups --version sg-v1 --impact-build cv2.3 --report-out docs/evidencia/supplier-identity/build-sg-v1.md --json-out docs/evidencia/supplier-identity/build-sg-v1.json` | `suppliers` = **4,805** cuentas (`SELECT now(), count(*) FROM suppliers` → 14:59:59 UTC, 4,805); 54 filas nuevas, 2 cambiadas, 4,749 sin cambios |
| 10:00:00 | `py manage.py build_supplier_groups --version sg-v1` (segunda corrida) | 0 nuevas, 0 cambiadas, 4,805 sin cambios, 0 borradas ([build-sg-v1-rerun.txt](supplier-identity/build-sg-v1-rerun.txt)): **idempotente** |
| 10:00:14 | `py manage.py score_winners_v2 --build cv2.3 --dry-run --supplier-identity none --json-out docs/evidencia/supplier-identity/winners-cv2.3-accounts-dryrun.json` | 16,961 candidatos (= los persistidos de `cv2.3`) |
| 10:00:37 | `py manage.py score_winners_v2 --build cv2.3 --dry-run --supplier-identity sg-v1 --json-out docs/evidencia/supplier-identity/winners-cv2.3-sg-v1-dryrun.json` | 17,037 candidatos |
| 10:00:55 | `py scripts/supplier_identity_report.py --build cv2.3 --version sg-v1 --out docs/evidencia/supplier-identity/winners-cv2.3-identidad.md` | tablas del §4 |
| 10:01:23 | `py manage.py build_clusters_v2 --build dryrun-sg --dry-run --judge-cache-only --no-families --bands bands-v2vt --scorer-version ps2 --supplier-identity sg-v1 --summary-json docs/evidencia/supplier-identity/dryrun-clusters-bands-v2vt-ps2-sg-v1.json` | 12 s, no escribe; §5 |
| 10:02:02 | lo mismo con `--build dryrun-none --supplier-identity none` (`…-none.json`) | 12 s, no escribe; §5 |
| 10:01:37 | `py docs/evidencia/supplier-identity/compare_calibracion.py > docs/evidencia/supplier-identity/compare-calibracion.md` | §3 |
| 10:03 | `py -m pytest -q` | **959 passed** (910 antes; §6) |

El loader siguió creando cuentas durante la sesión (4,551 a las 09:31, 4,640 a las 09:41, 4,751 a las 09:52, 4,805 a
las 09:59): las cuentas posteriores a las 09:59:59 no tienen fila y cuentan como su propia identidad hasta la próxima
corrida (H-254).

## 1. Resultado de `build_supplier_groups` en `mse_dev` (09:59, 4,805 cuentas)

Tablas copiadas del informe que genera el comando ([build-sg-v1.md](supplier-identity/build-sg-v1.md), completo, con
la cobertura de cada señal y los 20 grupos mayores).

| cuentas | identidades | grupos con ≥ 2 cuentas | cuentas en esos grupos | cuentas sobrantes | % sobrantes | tamaños (cuentas: grupos) |
|---:|---:|---:|---:|---:|---:|---:|
| 4,805 | 4,678 | 109 | 236 | 127 | 2.6 % | 2: 95, 3: 11, 4: 2, 5: 1 |

Enlaces (pares de cuentas): phone 117, url 2, name_person 19, name_city 34.

| reason | qué significa | cuentas | % de las cuentas agrupadas |
|---|---|---:|---:|
| `phone` | mismo teléfono | 192 | 81.4 % |
| `url` | misma URL de tienda | 0 | 0.0 % |
| `name_person` | mismo nombre de tienda + persona | 17 | 7.2 % |
| `name_city` | mismo nombre de tienda + ciudad | 27 | 11.4 % |
| `self` | cuenta sola | 4,569 | — |

Grupos con ≥ 2 cuentas según el enlace más débil que contienen: phone 61, url 2, name_person 15, name_city 31. Los dos
enlaces por URL (`cycjeans.co` y un perfil de Facebook) unen cuentas que ya comparten teléfono, por eso ninguna cuenta
tiene `reason = url`.

Mayores grupos (teléfonos enmascarados; extracto del informe):

| group_id | cuentas | cuentas «tienda» | reasons | teléfonos | listados activos |
|---|---:|---|---|---|---:|
| 205052 | 5 | 205052 «LIFE & NATURA» · 281694 «LIFE & NATURA» · 281764 «Nutravida» · 346800 / 346940 «Distribuidora Explora Tu Vida» | phone+name_city | ···3796 · ···6362 | 279 |
| 320651 | 4 | «Sex Love Potion» · «Andreina Briceño» · «Natural One World» · «Rossy cosmetics» | phone | ···0259 | 113 |
| 4203 | 4 | 4203 · 33977 (sin nombre) · «Importadora de Belleza» · «IMPORTADORA DE BELLEZA» | phone | ···6710 | 57 |
| 3598 | 3 | «Compras de Verdad» · 10929 (sin nombre) · «IMPORTADORA A&N» | phone | ···2574 | 207 |
| 5076 | 3 | «GRAVIFLY» ×3 | phone | ···5388 | 182 |
| 23987 | 3 | «PERFUMERIA MAYORISTA» ×3 | phone+name_city | ···1178 · ···3779 | 180 |
| 289273 | 3 | «Distribuidora Suple UP» · «Alma Verde Naturals» · «Distribuidora Alma Verde Naturals» | phone | ···2263 | 171 |
| 10777 | 3 | «Sokany Bogota» · «SOKANY» · «Sokany» | name_person+name_city | ···1472 · ···3336 · ···9117 | 19 |

Los cinco casos de H-212 quedan agrupados (348116/302619, 205052/281694, 5076/167740, 245830/245925, 355798/350805).

## 2. Exclusiones y normalización (medidas en la misma corrida)

- URLs descartadas antes de enlazar: `app.dropi.co` 67 (enlaces `auth/register?afl=N`; en 64 `N` es la propia cuenta),
  `app.seventyblock.com` 1, `app.vendeovende.com` 1, sin dominio o inválidas 16. Solo 249 cuentas (5.2 %) tienen una
  URL útil.
- Hubs (> 4 cuentas por clave): ninguno tras las exclusiones (en la calibración, `app.dropi.co` era el único).
- Enlaces por nombre bloqueados: 3 por persona genérica sin ciudad en común; 5 por nombre de tienda de una sola palabra
  genérica con ciudad en común.
- Cobertura: teléfono válido 56.5 %, nombre de tienda útil 68.8 % (distintivo 67.9 %), ciudad 62.9 %, persona 98.9 %
  pero no genérica solo 55.0 % («juan» la usan 174 cuentas, H-251).

## 3. Frente a la medición de la calibración (mismas 4,805 cuentas)

[compare-calibracion.md](supplier-identity/compare-calibracion.md) (carga el módulo de `719a013` con `git show` y
agrupa las cuentas actuales con las dos reglas):

| reglas | identidades | grupos con ≥ 2 cuentas | cuentas en esos grupos | cuentas sobrantes |
|---|---:|---:|---:|---:|
| calibración (719a013, D-214) | 4,672 | 114 | 247 | 133 |
| sg-v1 materializada (D-220) | 4,678 | 109 | 236 | 127 |

13 cuentas cambian de grupo, todas por los enlaces por nombre: se separan «SHOP NOVEDADES CALI» / «NOVEDADES ONLINE
CALI», «La Bodega» / «Bodega Bogota», «IMPORTADORA LA CHIC» / «chic», «Shopping Online Colombia SAS» / «Shopping.co»
(nombre genérico) y, como coste, «MODA LANDAZURY» 14341 (persona «Victor», sin ciudad) y las dos «Ofertix» (persona
«Fernando», > 10 cuentas), que la calibración unía (H-253).

**Defecto corregido durante la sesión:** la primera escritura (09:52) unía «Clan» (3487) y «Tienda divina» (147387)
por la clave `wa.me/message`: la normalización tomaba solo el primer segmento de la ruta en los hosts de redes. Desde
`3a00a65` la clave llega hasta el primer segmento no genérico (`wa.me/message/<código>`); la corrida de las 09:59 las
separó (las 2 filas «cambiadas»). Test en `tests/test_supplier_identity.py`.

## 4. Efecto sobre los ganadores de `cv2.3` (solo lectura)

[winners-cv2.3-identidad.md](supplier-identity/winners-cv2.3-identidad.md) (tablas generadas por
`scripts/supplier_identity_report.py`; config por defecto de `score_winners_v2`, q de `pair_scores` `ps1`):

| medida | cuentas | identidades sg-v1 | diferencia |
|---|---:|---:|---:|
| clústeres con ≤ 2 proveedores | 20,782 | 20,804 | 22 |
| elegibles | 20,741 | 20,763 | 22 |
| candidatos (FDR bayesiana α 0.10) | 16,961 | 17,037 | 76 |
| estado VERIFIED | 5,826 | 5,877 | 51 |
| estado PENDING | 12,886 | 12,824 | -62 |
| clústeres con menos identidades que cuentas | 0 | 102 | — |

| cuentas | identidades | clústeres | candidatos antes | candidatos después |
|---:|---:|---:|---:|---:|
| 2 | 1 | 74 | 40 | 59 |
| 3 | 1 | 2 | 0 | 2 |
| 3 | 2 | 20 | 0 | 2 |
| 4 | 3 | 4 | 0 | 0 |
| 5 | 3 | 1 | 0 | 0 |
| 5 | 4 | 1 | 0 | 0 |

- Entran 78 candidatos y salen 2: 23 porque bajan de proveedores, 55 sin cambiar `k` porque desaparecen unidades
  pendientes hacia otra cuenta de la misma identidad (93,785 → 93,197 unidades; 146,617 → 145,986 pares grises
  pendientes); los 2 que salen quedan bajo el corte FDR.
- Los **40 candidatos de 2 cuentas que son un solo proveedor** (la cifra de H-248) siguen siendo candidatos con P(S ≤ 2)
  media 0.915 → 0.992 y suben en el orden (los 15 primeros del informe pasan de los puestos 13,540–14,372 a 50–4,273:
  «oxylaky pets regulador», 614533 · 806227 «Drupow», 13,540 → 50; «qb linaza x450 g», 302619 · 348116, 13,644 → 101).
- Los 22 clústeres de 3 cuentas que bajan a ≤ 2 identidades coinciden con la medición de la calibración (H-248).

## 5. Clustering con lo adoptado en D-183 (dry-run, 49,725 listados)

`--bands bands-v2vt --scorer-version ps2 --judge-cache-only --no-families`, con y sin identidad
([`dryrun-clusters-bands-v2vt-ps2-*.json`](supplier-identity/)):

| medida | `--supplier-identity none` | `sg-v1` |
|---|---:|---:|
| clústeres PRODUCT | 45,764 | 45,764 |
| con ≥ 2 proveedores | 2,289 | 2,212 |
| con ≤ 2 proveedores | 45,196 | 45,212 |
| … con pares grises pendientes | 13,438 | 13,395 |
| tiers UNIQUE / LOW / MEDIUM / HIGH | 43,475 / 1,721 / 534 / 34 | 43,552 / 1,660 / 519 / 33 |
| cola gris del juez, clase `a` / `b` | 152,757 / 8,665 | 153,013 / 8,409 |
| clústeres con menos identidades que cuentas | — | 97 (16 pasan a ≤ 2) |

La partición es idéntica (las bandas y aristas siguen por cuenta, D-221); cambian los conteos y la prioridad del juez.
El comando tardó 12 s en seco; `bands-v2vt` y `ps2` funcionan a escala (bandas iniciales GRAY 161,422 · REJECT 530,875 ·
ACCEPT 9,248; el scorer `ps2` deja 96,060 en GRAY). Los listados cargados hoy aún no tienen pares (`rv2.1` es de la noche),
por eso casi todos son singletons.

## 6. Tests

`py -m pytest -q` → **959 passed** (910 al empezar, 49 nuevos):

- `tests/test_supplier_identity.py` (27 → 61): normalización de URL con exclusiones y plataformas (`wa.me/message`,
  `admin.shopify.com/store`, afiliados de Dropi), persona genérica (lista y frecuencia), nombre distintivo, URL excluida
  que nunca enlaza, «JUAN» no apoya un enlace por nombre, nombre genérico + ciudad no enlaza, transitividad teléfono →
  URL con `group_id` = menor id, determinismo con el orden barajado, filas `self`, enmascarado.
- `tests/test_supplier_groups_db.py` (3): `--dry-run` no escribe y enmascara; una fila por cuenta, idempotente (segunda
  corrida: 0 nuevas / 0 cambiadas), cuenta nueva que comparte teléfono cambia el `group_id`; `resolve_version`,
  `load_group_map`, `snapshot_info`.
- `tests/test_supplier_identity_counts.py` (9): `map_identities`, prioridad del juez por identidades (clase `b` → `a`),
  `build_clusters_v2` con identidades por defecto (`n_suppliers` 2, `n_accounts` 4, tier LOW, verificación SQL en la
  misma unidad), `--supplier-identity none`, versión sin filas → error antes de registrar; ganadores (`k` 3 → 2, par gris
  hacia la misma identidad ignorado, `breakdown.n_accounts`, versión del build por defecto, error si faltan filas);
  API (tarjetas con `n_accounts`, `group_id` por listado, familias con `total_accounts`).
- `tests/test_bands_v2vt.py` (3): solo difiere de `bands-v2` en `visual_title_enabled` y `version`; acepta
  `VISUAL_TITLE` (LAMPARA y YERBA) y conserva las demás guardas; la guarda de códigos de modelo también la detiene.
- `tests/test_bands_v2.py`: `BANDS_CONFIGS` incluye `bands-v2vt`.
- UI: `npx vite build` y `npm test` (0 fallos) con el `node_modules` del repositorio principal enlazado temporalmente.

## 7. Qué no se hizo

- No se construyeron clústeres ni ganadores reales ni se publicó nada (lo hace el orquestador): `build_clusters_v2`
  y `score_winners_v2` solo en `--dry-run`.
- No se cambió el defecto de `--bands` (sigue `bands-v1`) ni el del scorer (`ps1`): D-222.
- `n_suppliers_verified` conserva su significado (D-067, conteo tras verificar con el juez), ahora en identidades; no
  se creó un conteo de «identidades con alguna cuenta `user_verified`» porque ese campo no lo usa el motor (D-221).
- Sin etiquetas de pares de cuentas: la precisión de `name_city` / `name_person` no está medida (H-253).
