# Competencia por marca o nombre propio `marca-v1` y guarda «uso distinto» (2026-09-28)

- **Quién:** agente-marca (Claude Opus 5.5), rango H-580…H-584 / D-560…D-564.
- **Rama:** `feat/marca` (worktree `../mse-wt-marca`, desde `desarrollo@b606975`). Commits al final (§9).
- **BD:** `mse_dev` (docker, puerto 5434), build publicado `cv2.8`, identidades `supplier_groups` `sg-v2`.
- **Encargo:** H-540 / D-524 (19 falsos únicos de la cabeza, casi todos marcas o nombres propios; `concepto-v1` falla
  con las marcas) y la ampliación del dueño (28 sep): ningún héroe enterrado por parecerse en concepto a algo
  saturado (su caso del peluche térmico para cólicos frente a los peluches de juguete), la marca solo cuenta si es un
  nombre propio o de modelo y nunca una palabra de uso o función, y casos fijos en los tests.
- **Datos crudos:** [`competencia-marca/`](competencia-marca/). Todas las tablas salen de scripts (se dice cuál);
  nada se copió a mano salvo las cifras de este texto, que remiten a esos archivos.

## 1. Método `marca-v1` (D-560, propuesta)

Código: `saturation_engine/services/winners_v2/brand_search.py`. Por clúster PRODUCT:

1. **Nombre del título.** El título se parte en palabras plegadas (sin tildes, minúsculas); las unidas por un guion,
   un punto o un apóstrofo forman una unidad («g-shock», «mini-shave», «ke-ma»). Una unidad es un **nombre** si:
   - no es una palabra española corriente: léxico `marca-lexico-es.json`, las palabras de los títulos que conoce el
     diccionario hunspell `es_CO` de LibreOffice (12,301), sus cognados ingleses (365: «collagen», «vitality»,
     «magnesium»…) y compuestos (1,893: «rotomartillo», «matacucarachas»), más terminaciones derivativas españolas
     («armable», «reafirmante», «multivitaminico») y prefijo + palabra; lo genera
     `scripts/analysis/build_brand_lexicon.py`;
   - no es una palabra genérica: ruido y audiencia de `concept_search`, sustantivos de los grupos de sinónimos,
     palabras inglesas de producto (`EN_GENERIC`: «spray», «snack», «hair»…), palabras de función, préstamos e
     ingredientes (`FUNCTION_WORDS`: «oversize», «leggins», «perfumero», «biotina», «shilajit»…);
   - no es una **palabra de uso** (`USE_WORDS` de `concept_search`: «cólicos», «acuario», «várices»…; regla del dueño);
   - no tiene dígitos (códigos y medidas) y tiene ≥ 4 letras (≥ 4 en total si va unida: «ke-ma»).
   Candidatos: cada nombre y cada par de unidades vecinas con al menos un nombre («rainbow light», «love bombed»). Dos
   palabras españolas nunca forman un nombre (son una descripción: eso lo mide el concepto). En el título de un
   repuesto o accesorio («Inducido para rotomartillo Bosch»), lo que va tras «para» es la marca del aparato, no del
   producto, y se ignora.
2. **Búsqueda tolerante.** Un listado activo vendible contiene el nombre si alguna concatenación de 1 a 4 palabras
   seguidas de su título es igual al nombre sin espacios: «G-SHOCK», «G SHOCK» y «GSHOCK» casan igual.
3. **Conteo con guardas.** De los listados de otras identidades con el nombre, cuentan los que:
   - son **coherentes** con el clúster: coseno bge-m3 del título al representante ≥ 0.65 (la foto no se exige);
   - son del **mismo tipo de producto** (guarda del «gancho»): si el título tiene un sustantivo de tipo (abre ≥ 5
     títulos y ≥ 15 % de los que lo usan, no es adjetivo ni palabra de categoría), el listado debe compartirlo o no
     tener tipo propio; sin tipo en el título, cuenta el tipo dominante (≥ 50 %) de los listados coherentes, y si no
     hay dominante solo los listados sin tipo («capibara» en bolsos, termos y sombrillas es un diseño);
   - llevan el **uso** del producto (guarda del dueño): las palabras de uso del título que el nombre no incluye
     («Stitch» + «cólicos»: los peluches Stitch de juguete no cuentan).
   `brand_suppliers` = identidades `sg-v2` distintas, la propia incluida; gana el candidato con más identidades (en
   empate, el par inglés o de dos nombres, luego el nombre solo, luego «español + nombre»).
4. **Columnas** (`0032_winner_brand_competition`, depende de `0030_merge_20260928_1331`): `brand_phrase`,
   `brand_suppliers`, `brand_listings`, `brand_version` (`marca-v1`) y `brand_breakdown` (conteo léxico → coherente →
   del tipo → con uso, guardas, candidatos y 5 ejemplos). Comando `score_brand_competition --build cv2.N` (alcance por
   defecto: compuerta de valor aprobada, los cuatro mejores niveles de la vista «todos»), idempotente.

## 2. Validación contra las sondas de Dropi (H-580)

```bash
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 py scripts/exp/brand_probe_validate.py --build cv2.8 \
    --out docs/evidencia/competencia-marca/validacion-sondas
```

Tabla por caso: [`competencia-marca/validacion-sondas.md`](competencia-marca/validacion-sondas.md) (y `.json`).
Verdad de campo: las 109 consultas «Clásica» (108 candidatos) de los lotes 1, 2, 4, 5 y 7 (identidades `sg-v2`, la del candidato
incluida) y los veredictos del orquestador (evidencia 2026-09-28-sonda-dropi-sesion §2 y cronología 14:36). Cada
candidato se mide como en producción: su clúster de `cv2.8` con sus miembros y su representante.

Resumen (corrida final 17:05, código `996a583`, después de reescribir `concepto-v1.1`):

| medida | `marca-v1` | concepto (`concepto-v1.1`, columnas de `cv2.8`) |
|---|---:|---:|
| (a) falsos únicos que pasan a ≥ 3 identidades | **9/24** | 21/24 |
| (a) de ellos, con marca o nombre propio | **8/10** | — |
| (b) únicos confirmados que quedan en ≤ 2 (el resto son falsas alarmas) | **28/28** (0 falsas alarmas) | 19/28 (9) |
| casos del dueño que nunca pueden subir, sin subir | **8/8** | el concepto no mueve el nivel (D-562) |
| casos del dueño que deben subir, con ≥ 3 y nivel subido | **4/4** | — |
| frase igual a la consulta del orquestador, conteo a ±30 % del de Dropi | 22/27 | — |

- Falsos únicos: los 19 de H-540 y los 6 «saturados por nombre» de la cabeza de `cv2.8` (cronología 14:36; Ultrapods
  está en los dos). Con marca o nombre propio, 10: Truly, Rainbow Light, Ceelike, Love Bombed, Ultrapods, G-Shock,
  Mini-shave, Chao Canas, Colon Clean y Azúcar Glow. Suben 8; fallan Colon Clean y Azúcar Glow (§8). Los 14 genéricos
  (proyector astronauta, tapete antideslizante…) no son nombres propios: no suben por marca, por diseño.
- Casos del dueño que deben subir: Truly 25 identidades (Dropi 28) → «alta»; Rainbow Light 8 (9) → «alta»; Ultrapods 18
  (21) → «alta»; G-Shock 3 (5) → «media».
- Casos del dueño que nunca suben: 1941117 y 1992320 (bolsa térmica para cólicos, peluche), 2146201 y 2147882 (con
  Stitch), 1891878 (faja para piernas hinchadas Vitality), 2023726 (DermaMag), 1871450 (vaso snack dúo) y 1944096 (filtro
  silencioso para acuario): ninguno tiene nombre que cuente ≥ 3. En 2146201 el nombre «peluche stitch» casa con 30
  identidades coherentes, pero solo 2 lo venden para cólicos: la guarda de uso lo deja en 2
  ([`casos-cv2.8.txt`](competencia-marca/casos-cv2.8.txt), consulta de las 17:09 sobre las columnas escritas).

## 3. `cv2.8` completo: cuántos cambian de nivel y cuántos protegen las guardas (H-581, H-582)

```bash
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 py manage.py score_brand_competition --build cv2.8 \
    --json-out docs/evidencia/competencia-marca/score-cv2.8.json
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 py scripts/exp/brand_level_report.py --build cv2.8 \
    --out docs/evidencia/competencia-marca/cv2.8-niveles
```

Resultado (16:52; [`score-cv2.8.json`](competencia-marca/score-cv2.8.json),
[`cv2.8-niveles.md`](competencia-marca/cv2.8-niveles.md) y `.json`):

- 92,417 clústeres medidos (compuerta aprobada), 36,445 con nombre; `brand_suppliers`: 1 → 14,417; 2 → 5,434;
  3–4 → 4,630; 5–12 → 6,110; > 12 → 5,854. 134 s (`timing_s_total`); 1.1–1.2 GB de memoria privada durante la medida
  (líneas de progreso del comando).
- **Cambian de nivel 5,302 entregables** (todos por el piso de la marca): muy baja → media 1,335, muy baja → alta
  1,689, baja → media 455, baja → alta 703, media → alta 1,120. Niveles de la vista «todos» (todo el build): muy baja
  30,988 → 27,964; baja 7,059 → 5,901; media 8,639 → 9,309; alta 45,731 → 49,243; descartable sin cambio (50,048).
- **Protección** (guardas del dueño): 943 clústeres con k ≤ 2 en «muy baja»/«baja» tenían ≥ 3 identidades coherentes
  con el nombre pero se quedan por debajo porque esas identidades venden otro tipo de producto (874) o no llevan el uso
  del producto (69). No cambian de nivel.
- 1,365 nombres distintos suben algún nivel; el top-60 con ejemplos está en `cv2.8-niveles.md`.

Cómo se llegó a estas reglas (tres corridas en seco sobre los 92,417 clústeres con compuerta aprobada; resúmenes en
[`dry-runs-resumen.txt`](competencia-marca/dry-runs-resumen.txt), nombres en
[`dry-run-1-frases.txt`](competencia-marca/dry-run-1-frases.txt) y [`dry-run-3-frases.txt`](competencia-marca/dry-run-3-frases.txt),
generados con `scripts/exp/brand_dump_phrases.py`):

| corrida | reglas | con nombre | ≥ 3 identidades | cambian de nivel | protegidos (k ≤ 2) |
|---|---|---:|---:|---:|---:|
| 1 | léxico + coherencia + uso | 40,210 | 22,307 | 8,937 | 118 (uso) |
| 2 | + préstamos e ingredientes, guarda de tipo | 37,242 | 17,613 | 5,874 | 781 |
| 3 | + adjetivos, tipo dominante, diseños, palabras inglesas comunes | 36,444 | 16,619 | 5,303 | 876 |

La primera corrida la dominaban préstamos y palabras de función que el diccionario no trae («oversize» 414 clústeres,
«perfumero» 149, «leggins» 114, «dildo» 100, «pantaloneta» 75, «shilajit» 69, «biotina» 57) y nombres de personaje o
de moto aplicados a productos distintos («hello» 56, «labubu» 54, «gixxer» 39). Tras las reglas 2 y 3 dominan marcas
reales con muchos vendedores: perfumes (Lattafa 93, Yara 49, Invictus 43, Khamrah 39), relojes (Joefox 47, Casio 46,
Naviforce 46, Rolex 42), Truly 81, Stanley 25.

## 4. `concepto-v1.1`: «bolsa» ≠ «bolso», vetos de sinónimos y «uso distinto» (H-583, D-562)

Código: `concept_search.py` (`CONCEPT_VERSION = "concepto-v1.1"`).

- **«bolsa» ≠ «bolso».** `stem()` quitaba la vocal de género y «bolsa» caía en el grupo cartera/bolso/handbag: la bolsa
  térmica para cólicos 1941117 contaba 31 identidades con las búsquedas «bolso agua» y «cartera agua» (H-575). Ahora
  `KEEP_GENDER` conserva «bolsa» y «medio» (que caía en «medias»).
- **Vetos de sinónimos** (`SYNONYM_VETO`), mismo riesgo: un sustantivo pierde su grupo cuando el título lo hace otro
  producto: «reloj» de pared, despertador o arena; «suero» oral; «bocina» de carro o moto; «franela» de limpieza;
  «tablero» de ajedrez o eléctrico; «tableta» de chocolate o pastillas; «lentes» de contacto o de cámara; «fragancia»
  para carro o ambiente; «saco» de boxeo o dormir; «gomas» de pelo o de borrar; «tenis» de mesa; «banano» fruta.
- **Guarda «uso distinto».** `use_words()`: hasta 2 palabras tras «para»/«contra» y cada palabra de `USE_WORDS` («cólicos»,
  «várices», «acuario»…) o «anti…» con la palabra que la sigue; solo palabras españolas o de uso (nunca inglesas
  genéricas). Se leen del título canónico, del representante y, si no tienen, de los miembros (el mismo producto).
  `use_mismatch` = el concepto cuenta > 3 identidades y ≤ 3 lo venden con esas palabras.
- **Escrito en `cv2.8`** (alcance `explorer`, todos los clústeres con 1 ≤ k ≤ 4, para medir también los de «alta» que
  no estaban medidos): `score_concept_competition --build cv2.8 --scope explorer --identity-version sg-v2` (16:52–17:04,
  [`concepto-v1.1-score-cv2.8.json`](competencia-marca/concepto-v1.1-score-cv2.8.json)). Antes y después
  ([`concepto-v1.1.md`](competencia-marca/concepto-v1.1.md), `scripts/exp/concept_v11_compare.py`; el volcado previo de
  78,701 filas quedó en el scratchpad, no se versiona por tamaño):
  - de 78,701 clústeres medidos con `concepto-v1`, 881 cambian de nivel de concepto y 77,820 no; 61,218 se miden por
    primera vez (139,919 en total);
  - **3,586 conceptos con «uso distinto»**, 843 de ellos en clústeres con k ≤ 2 en «muy baja»/«baja» (los que la regla
    del dueño protege); 2,696 tenían un concepto de 7–12 o > 12 identidades. Ninguno cambia de nivel (D-562): en la
    vista dejan de ir al final de su nivel.
- Casos del dueño con el concepto nuevo:

  | product | antes | ahora | uso pedido | identidades con el uso | uso distinto |
  |---:|---|---|---|---:|---|
  | 1941117 | 31, «bolso agua», «cartera agua» | 28, «bolsa agua» | colicos, peluche | 3 | sí |
  | 1992320 | sin medir | 46, «bolsa termica» | colicos, peluche | 2 | sí |
  | 2146201 | sin medir | 46, «bolsa termica» | colicos, peluche | 2 | sí |
  | 2147882 | sin medir | 25, «bolsa agua» | colic | 7 | no |
  | 1891878 | 6, «faja piernas» | igual | hinchadas | 1 | sí |
  | 2023726 | 5, «magnesium spray» | igual | — | 5 | no |
  | 1871450 | 2, «vaso snack» | igual | — | 2 | no |
  | 1944096 | 1, «filtro acuario» | igual | — | 1 | no |

  (copiada de `concepto-v1.1.md`). 2147882: 7 identidades venden bolsas de agua para cólicos, así que el concepto
  para su uso es 7–12 y no se neutraliza; sigue en «alta» por `sat-v1`. DermaMag queda en 5 («4–6»; el buscador IA de
  Dropi mostró 2 sprays parecidos, H-575): sin palabra de uso en el título, la guarda no aplica. Ninguno de los 8
  sale de su nivel.

## 5. Integración en la API y la UI (D-561, D-562)

- `builders.saturation_level` = máximo del nivel `sat-v1` y el piso de la marca (≥ 3 → «media», ≥ 5 → «alta»), solo
  con la compuerta aprobada; `winners.py:_level_expr` hace lo mismo en SQL con `GREATEST` (prueba: Python = SQL por
  fila, `test_brand_floor_raises_the_level_and_python_matches_sql`).
- La competencia por concepto **no** mueve el nivel (D-562). Un concepto con «uso distinto» cuenta como 4–6 en el orden
  de la vista (`x_conc = 1`, ni sube ni entierra) y `ordering=concept` usa las identidades que lo venden para ese uso.
- JSON del ganador: bloque `brand_competition` (`phrase`, `suppliers`, `listings`, `lexical_suppliers`, `use_words`,
  `protected`, `raises_level`, `level_without`, `clusters`, `examples`) en la tarjeta y el detalle; `concept_competition`
  gana `use_words`, `use_suppliers` y `use_mismatch`; `meta.brand_version`.
- Tarjeta (`SaturationExplorer.jsx`, `BrandLine`): «Con el nombre «truly» hay 25 proveedores en el catálogo · sube de
  muy baja» (con 2 o más identidades o una guarda aplicada); el concepto con uso distinto dice «Concepto concurrido,
  uso distinto · «bolsa agua» N; para «colicos» 1».
- Precalculado: la lista no hace consultas nuevas por petición (una columna entera más en el `CASE` del nivel).

Tiempos con el código de la rama contra `mse_dev` (Django `Client`, 3 peticiones por consulta, 17:05;
[`api-tiempos.json`](competencia-marca/api-tiempos.json), `scripts/exp/winners_api_timing.py`) frente al mismo script
con el código de `desarrollo@be7de01` en el checkout principal (17:07;
[`api-tiempos-desarrollo.json`](competencia-marca/api-tiempos-desarrollo.json)):

| consulta | rama (s) | `desarrollo` (s) |
|---|---|---|
| `scope=todos&exclude_catalog=1&page_size=48` (vista por defecto) | 14.65 (fría), 2.43, 2.67 | 5.71 (fría), 2.39, 2.39 |
| la misma, página 40 | 4.12, 2.94, 2.82 | 3.05, 2.83, 2.87 |
| `…&deliverable=1` | 2.81, 2.69, 2.99 | 2.50, 2.48, 2.52 |
| `max_suppliers=2&ordering=score_concept` | 2.62, 3.31, 2.39 | 2.30, 2.38, 2.27 |

En caliente la diferencia es 0–0.3 s (dentro del ruido de una máquina con 55 GB de memoria comprometida, el scraper y
el vectorizador en marcha); la primera petición en frío tardó más en la rama (no medido por qué; probablemente páginas
de `winners_v2` recién reescritas). La vista por defecto (`exclude_catalog=1`) pasa de muy baja 19,784 / baja 4,144 /
media 4,636 / alta 45,731 a 17,956 / 3,484 / 5,302 / 47,553.

## 6. Migración

`py manage.py migrate saturation_engine 0032_winner_brand_competition` en `mse_dev` a las 15:21: «Applying
saturation_engine.0032_winner_brand_competition... OK». `django_migrations` ya tenía `0031_winner_vigencia` (otro
agente, 14:58) y Django no se quejó por las dos hojas: el orquestador añade la migración de unión al fusionar.

## 7. Tests

- `tests/test_brand_search.py` (23): claves tolerantes, clases de palabra, léxico (cognados, terminaciones,
  compuestos), casos fijos del dueño que nunca suben (bolsa térmica para cólicos, con y sin Stitch; faja Vitality;
  DermaMag; vaso snack; filtro de acuario), marcas que suben (Truly, Rainbow Light, G-Shock, Ultrapods), guardas de tipo
  y de uso, `concepto-v1.1` (bolsa/bolso, vetos, «uso distinto») y el comando (solo `brand_*`, idempotente, `--clear`).
- `tests/test_api_v2.py`: piso de nivel por marca (Python = SQL, `nivel_resumen`, detalle) y concepto con uso distinto
  neutral en el orden.
- `py -m pytest -q` en el worktree: **1583 passed en 88 s (16:53, `996a583`)**. Frontend: `npx vite build` sin errores y `npm test` 0 fallos.

## 8. Limitaciones y pendientes

- Solo nombres propios: los falsos únicos genéricos (proyector astronauta, tapete antideslizante, medias térmicas,
  bolso manos libres…) no son marcas y siguen siendo trabajo del concepto; «vacumterapia», «glicinato de magnesio» y
  «remolacha» caen fuera por la regla del dueño (palabra de función o ingrediente).
- «azúcar glow» y «colon clean» (español + palabra inglesa genérica) no se detectan: admitir esos pares traía
  descripciones como «gel aloe» o «shampoo keratina».
- El léxico es el cruce con el vocabulario de hoy: una palabra corriente nueva se tratará como posible nombre hasta
  regenerarlo (las guardas siguen actuando). `FUNCTION_WORDS` y `EN_GENERIC` son listas revisadas a mano sobre los
  nombres que más niveles subían; conviene revisar el informe de nombres (`brand_level_report.py`) en cada refresco.
- La marca cuenta la **marca** con el mismo tipo de producto (Truly aceite y Truly crema cuentan juntos; la base Truly
  no); perfumes y relojes réplica quedan casi todos en «alta», como los ve un dropshipper en Dropi.
- Personajes con licencia (Hello Kitty, Barbie, Kuromi) cuentan dentro del mismo tipo de producto: una pijama Hello
  Kitty compite con otras pijamas Hello Kitty. No verificado en Dropi.
- D-555 propone además una cola «posibles héroes escondidos» (1 proveedor y concepto alto, a verificar con el buscador
  IA de Dropi). No la construí (no estaba en mi encargo). Tamaño en `cv2.8`: 37,558 clústeres con k = 1 en «muy baja»/
  «baja» de `sat-v1`, 15,751 con concepto de 7–12 o > 12, 585 de ellos «uso distinto» y 13,716 sin piso de marca
  ([`posibles-heroes-escondidos.txt`](competencia-marca/posibles-heroes-escondidos.txt)): hay que priorizarla (la cabeza
  por categoría, D-522) antes de verificar.
- La coherencia usa el vector de título del representante; con 0 vectores el conteo queda en la identidad propia
  (0 casos en `cv2.8`).

## 9. Commits y cronología

- `f5dd836` fix(concepto): «bolsa» ≠ «bolso», vetos de sinónimos por contexto y guarda «uso distinto» (concepto-v1.1)
- `5534cc0` feat(marca): competencia por marca o nombre propio marca-v1, migración 0032 y comando score_brand_competition
- `b29a0e4` feat(marca): la vista «todos» no deja en muy baja/baja un clúster con ≥ 3 identidades del mismo nombre
- `8bd5f26` feat(marca): validación de marca-v1 contra las sondas «Clásica» de Dropi y los casos fijos del dueño
- `848309e` test(marca): casos fijos del dueño (cólicos, Vitality, DermaMag, vaso snack, acuario) y marcas que suben (Truly, Rainbow Light, Ultrapods, G-Shock)
- `c7f61b8` feat(marca): la tarjeta dice «Con el nombre «truly» hay N proveedores en el catálogo» y marca el concepto con uso distinto
- `8aca75e` chore(marca): informes de niveles y tiempos de la API; docstring de marca-v1 con las guardas de tipo y uso
- `29213c1` fix(concepto): la palabra de uso lleva la siguiente («de cólicos peluche»), como la frase tras «para»
- `b5d3bf0` fix(marca): las guardas de uso leen también los títulos de los miembros del clúster (mismo producto)
- `996a583` fix(marca): las palabras de uso son españolas o de uso, nunca inglesas genéricas («chao canas home» pide «canas», no «home»)
- Este documento y la bitácora: el commit `docs(marca)` siguiente a `996a583`.
- Rama `feat/marca` sin fusionar ni subir. Con `desarrollo@be7de01` (que ya trae `feat/vigencia`) hay 3 conflictos de
  texto, todos «quedarse con los dos lados»: los campos `vigencia*` y `brand_*` en `models/clustering_v2.py`, las claves
  `vigencia`/`last_seen_max` y `brand_competition` en `winner_detail` (`builders.py`), y las importaciones de
  `SaturationExplorer.jsx` (`Tag` y `VigenciaBadge`). Tras fusionar hacen falta la migración de unión 0031 + 0032 y los
  tests.

Filas de cronología de este trabajo: 15:21, 15:28, 16:52, 17:04, 17:05 y 17:11 (agente-marca).
