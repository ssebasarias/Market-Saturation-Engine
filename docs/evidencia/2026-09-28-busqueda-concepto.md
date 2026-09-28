# Competencia por concepto `concepto-v1`: búsqueda como la haría un dropshipper (28-09-2026)

- **Actor:** agente-concepto (Claude Opus 5.5), encargo D-518 (1) / D-535. Rango H-560…H-564, D-540…D-544.
- **Rama:** `feat/concepto` (worktree `../mse-wt-concepto`, desde `desarrollo@02d301f`, avanzada sin conflictos a
  `desarrollo@74c69e4`). Commits: `a0d3531` (servicio, comando, migración 0028), `57df306` (API), `2044667` (UI),
  `5d7500e`, `14213cc`, `c6b9612`, `2670c76` (reglas revisadas; la escritura final de `cv2.7` es de `2670c76`), más
  los de documentación.
- **BD:** `mse_dev`; migración `0028_winner_concept_competition` aplicada (6 columnas `concept_*` nulas en
  `winners_v2`). **Build medido:** `cv2.7` (publicado, con `tipo-v1`); `cv2.8` estaba puntuado sin `tipo-v1` y sin
  la compuerta `ranking-v4` al empezar (§7).
- Todas las cifras salen de los scripts y archivos de [`busqueda-concepto/`](busqueda-concepto/). Lo escrito a mano
  se dice. Nada de esto usa fuentes externas (D-519): solo títulos del catálogo, identidades `sg-v2` y vectores bge-m3
  locales.

## 0. Resumen

1. **Medida.** Para cada clúster de las vistas del explorador, `concepto-v1` saca del título el **sustantivo** (con
   sinónimos y traducciones) y el **gancho** (la palabra que hace que sea *este* producto), arma 2–4 búsquedas
   («pasta dental hidroxiapatita», «crema dental hidroxiapatita», «hidroxiapatita») y cuenta las identidades de
   proveedor que las venden en **todo el catálogo activo** (228,471 listados), con variantes de escritura, filtro de
   accesorios y recuperación semántica bge-m3 (τ 0.85). Resultado en `winners_v2.concept_*`, API y tarjeta
   («Buscando «…» en Dropi hay N proveedores»).
2. **Validación ciega** (conteos a mano de anotadores Opus con la copia local del catálogo): anexo B de research 07
   **10/12 dentro de ±30 %** (cumple el 80 %); frente a los anotadores en la cabeza de la lista **15/40 (37.5 %)**
   (55 % dentro del rango del anotador ±30 %). **El criterio de ±30 % en ≥ 80 % no se cumple con los anotadores —
   y tampoco lo cumplen dos anotadores entre sí: 19/26 (73 %)** (H-561). En la muestra de la cabeza vieja: **0
   falsos héroe** (medida ≤ 3 con consenso > 6), 2 falsas saturaciones.
3. **Casos obligatorios:** pasta de hidroxiapatita (clúster de la hoja) 13 (a mano 13 · 15 · 16), irrigador 144
   (143 · 140 · 141), cojín de coxis 16 (15 · 15 · 15), depiladora doble cabezal 16 (13 · 44 · 20), brasier
   reafirmante 4 (4 · 9 · 21), Chao Canas 7 (7 · 54 · 45). El nivel de generalidad del concepto (nombre frente a
   tipo) es la fuente principal de desacuerdo, también entre anotadores.
4. **Efecto en `cv2.7`:** de los 15,340 héroe «hasta 2» con valor, **5,486 (35.8 %) tienen un concepto con > 6
   identidades y 3,579 (23.3 %) con > 12**; 4,951 (32 %) quedan «sin determinar» (título que es solo un nombre o
   combinación única con ≤ 6). Por la medida, el top-100 pasa de 25 conceptos con ≥ 10 identidades (`score_m`) a 0
   (`score_concept`).
5. **Pero el criterio de D-535 no se cumple contado a mano:** en el top-100 reordenado, **16 de las 92 filas
   contadas a mano (17 %) tienen un concepto con ≥ 10 identidades** (antes, ≈ 12 de 32 en una muestra del top-100
   viejo, 38 %). Ordenar por la medida **selecciona sus errores** (H-563): marcas y modelos tomados como gancho
   («reloj tsera», «vi king potencializadoras», «solo bar», «hoyadora stihl») y ganchos débiles («pijama celeste»,
   «tacón medio», «cabina pmpo»). Sin conocimiento del mundo (qué marcas conoce el público, qué producto es «Solo
   Bar») las reglas no los separan.
6. **Frente al buscador real de Dropi** (sondas del orquestador, 17 consultas con referencia): ±30 % en 9/17;
   falla con marcas que se buscan por su nombre (Truly 7 frente a 28, Rainbow Light 1 frente a 9) y con frases
   exactas únicas que tienen muchos parecidos (cortador de cerámica 8 frente a 1 en Clásica y 14 en IA) (§2.5).
7. **LLM:** el paso con qwen3:8b (y qwen2.5vl:7b con la foto) está implementado (`concept_llm_terms.py`,
   `--llm-terms`) pero **no se midió**: la GPU la ocupó el vectorizador todo el día (2.8–3.2 GB) y la memoria
   comprometida estuvo en 53–57 GB (> 50, la regla del encargo). Es el siguiente paso propuesto (D-544).

## 1. Método (`services/winners_v2/concept_search.py`)

| Paso | Qué hace | Por qué |
|---|---|---|
| Índice | Palabras del título en minúsculas y sin tildes → **raíz** (`stem`: y→i, z→s, v→b, k→c, ph→f, letras dobles, plural y género: «hydroxyapatite» = «hidroxiapatita», «térmicas» = «térmico»), índice invertido de los 228,471 listados activos vendibles, identidad `sg-v2` por listado | No hay índice de texto ni `pg_trgm` en `mse_dev`; crear uno es una escritura pesada en una BD compartida. En memoria tarda ≈ 15 s y ≈ 300 MB |
| Variantes | Una raíz de la consulta también casa con: errores de 1–3 letras según largo (`fuzzy_limit`), palabras más largas que empiezan por ella o tras un prefijo adjetivo («nanohidroxiapatita»), truncadas («hydroxyap»); corrección de palabras raras largas (`correct`: «nanohydroaptatite» → «nanohydroxyapatite») y truncadas (`complete`: «antides» → «antideslizante») | Así escriben los proveedores |
| Sinónimos | 51 grupos (`SYNONYM_GROUPS`): brasier/bra/sostén/sujetador, pasta/crema dental/toothpaste, cojín/almohada, irrigador/water flosser, audífonos/auriculares… | Research 06 §3.2, research 07 §3.3 |
| Segmento principal | Quita «combo/kit/x2» del inicio y corta en «+», «(», «más», «incluye», «gratis», «regalo», «kit» a mitad de título | En un combo el concepto es el artículo principal |
| Sustantivo | Frase de sinónimos del título («crema dental», «smart watch»), si no la primera de las 4 primeras palabras no genéricas que abre títulos de ≥ 3 identidades (como `tipo-v1`), saltando «máquina», «aparato» y palabras genéricas («digital», «portátil») | — |
| Colocación | La palabra siguiente se une al sustantivo si la usa ≥ 50 % de sus identidades («chao» + «canas») | Un nombre, no sustantivo + gancho |
| Gancho | La primera palabra (orden del título) que venden con el sustantivo ≥ 2 identidades, ≤ 30 % de las del sustantivo (si no, está implícita: «irrigador **oral**») y con lift ≥ 0.5 (P(palabra \| sustantivo) / P(palabra): «control», «deportivo», «sport» no son rasgos del producto); nunca materiales, potencia, acabado, colores ni prefijos sueltos («metálico», «recargable», «cómodas», «nano») | — |
| Gancho solo | Si el gancho lo usan ≤ 40 identidades y ≥ 25 % de ellas con el sustantivo, también se busca solo («hidroxiapatita» encuentra «CEELIKE Nano-Hydroxyapatite», que no dice «crema») | Títulos que empiezan por la marca |
| Sin gancho | Palabra real (≥ 3 identidades) que nadie más combina con un sustantivo de > 12 identidades → **combinación única, sin determinar** («cartera corcho», «tableta dino»); marca delante de un sustantivo amplio → **nombre, sin determinar** («Vitarox entrenador»); si no, el sustantivo solo («irrigador») | Las reglas no distinguen «único» de «detalle de diseño de un tipo lleno»; si la búsqueda estrecha aún encuentra > 6 identidades, ese nivel se conserva (cota inferior) |
| Conteo | Listados que casan con alguna búsqueda + los del propio clúster; fuera los que empiezan por un accesorio («boquillas para irrigador», «funda para cojín»); **recuperación semántica**: listados con el sustantivo y coseno bge-m3 ≥ 0.85 al clúster aunque no tengan el gancho | — |
| Nivel | ≤ 3 `low` · 4–6 `mid` · 7–12 `high` · > 12 `saturated` (los cortes de `conc` de `hero-v1`, D-537); NULL («sin determinar») para nombres, combinaciones únicas y títulos sin palabras que encuentran ≤ 6 | Un conteo de 1 por ser un nombre no es evidencia de poca competencia (como H-528 en `tipo-v1`) |

Paso opcional con LLM (`concept_from_terms`, `llm_terms`, `LLM_SCHEMA`): qwen3:8b devuelve `producto`,
`sustantivo`, `sinonimos`, `gancho`, `variantes_gancho`, `marca`, `nombre_conocido`; el conteo es el mismo. No
medido (§6).

## 2. Validación

### 2.1 Protocolo

- **Muestra 1** (`muestra.json`): 40 clústeres al azar (semilla 2026092860) de los 120 primeros de la lista héroe de
  `cv2.7` (API `max_suppliers=2&deliverable=1&exclude_catalog=1&ordering=score_m`) + los 12 de la hoja H-535.
- **Anotación ciega** (`anotaciones/instrucciones-anotadores.md`): 4 anotadores Opus (13 cada uno) buscan el concepto
  como un dropshipper en una copia local del catálogo (`anotaciones/buscar.py`, 225,747 listados activos del 28-09
  11:10, identidades `sg-v2`), revisan resultados y fotos, y cuentan identidades; dejan concepto, búsquedas,
  expresiones que reproducen el conteo, rango y confianza (`conteo-part1…4.json`). **Segundo anotador** ciego para 26
  (los 12 de la hoja + 14 al azar; `conteo-part5…6.json`). No vieron la medida ni el repositorio.
- **Muestra 2 — cabeza nueva** (`muestra-cabeza-nueva.json`): el top-100 reordenado con `score_concept` (reglas de
  `14213cc`) tiene 67 búsquedas distintas; un representante de cada una, contado por 5 anotadores ciegos
  (`conteo-part7…11.json`).
- Scripts: `scripts/analysis/concept_eval.py` (muestra 1 y 2), `concept_head_validate.py` (top-100 actual). La copia
  local del catálogo de los anotadores se regenera con `anotaciones/dump_catalogo.py` (`catalog.pkl`, ≈ 30 MB, no se
  versiona).

### 2.2 Muestra 1 (reglas finales `2670c76`, τ_sem 0.85; [`eval-reglas-final.json`](busqueda-concepto/eval-reglas-final.json))

| Métrica | Resultado |
|---|---|
| Anexo B de research 07 (12), ±30 % | **10/12 (83 %)**; fallan medias térmicas (47 frente a 32: la regex del anexo exigía «medias térmicas» seguidas) y Relieve Sciatica (8 frente a 6: parches «sciatica») |
| Anotador 1 en la cabeza (40), ±30 % | 15/40 (37.5 %) |
| Anotador 1 en la cabeza, dentro de su rango ±30 % | 22/40 (55 %) |
| Consenso (media de los anotadores) en la cabeza, ±30 % | 16/40 (40 %) |
| Mismo nivel (≤ 3 / 4–6 / 7–12 / > 12) que el consenso, cabeza | 16/40 (el resto: 13 «sin determinar» y desacuerdos) |
| Concepto determinado | 32/52 |
| **Anotador 2 frente a anotador 1** (26), ±30 % | **19/26 (73 %)**; dentro del rango del primero 24/26 (92 %) |
| Falsos héroe (medida ≤ 3, consenso > 6) | **0** |
| Falsas saturaciones (medida > 12, consenso ≤ 3) | 2 (protector de puerta «anti portazo»: el gancho está en una palabra que usa solo ese proveedor; trío ejecutivo) |

Matriz medida × consenso (52): `low|low` 6, `low|mid` 1, `mid|mid` 1, `mid|high` 3, `mid|saturated` 2, `high|high` 3,
`high|low` 1, `high|saturated` 2, `saturated|saturated` 10, `saturated|mid` 1, `saturated|low` 2; sin determinar:
low 6, mid 1, high 6, saturated 7.

Primera pasada (reglas de `a0d3531`, antes de ver los conteos): anexo B 10/12, anotador 1 en la cabeza 14/40, rango
20/40, 0 falsos héroe. Los cambios posteriores se hicieron mirando la cabeza reordenada y casos generales, no para
ajustar la muestra 1; aun así **las cifras de la muestra 1 no son una prueba independiente** de las reglas finales.

### 2.3 Casos obligatorios (reglas finales)

| Caso | Clúster `cv2.7` | Búsqueda | Medida | Anexo B | Anotador 1 | Anotador 2 |
|---|---:|---|---:|---:|---|---|
| Pasta dental hidroxiapatita (hoja H-535) | 531573 | «crema dental hydroxyapatite», «hydroxyapatite» | **13** (en 14 clústeres) | 13 | 15 [14, 16] | 16 [15, 19] |
| Irrigador oral | 521922 | «irrigador», «water flosser» | 144 | 143 | 140 | 141 |
| Brasier / bra reafirmante | 552216 | «brasier reafirmante», «bra reafirmante» | 4 | 4 | 9 [4, 20] | 21 [12, 24] |
| Cojín coxis | 510720 | «cojin coxis», «almohada coxis» | 16 | 15 | 15 | 15 |
| Chao Canas | 555014 | «chao canas» | 7 | 7 | 54 («shampoo cubre canas») | 45 |
| Depiladora doble cabezal | 533581 | «depiladora doble», «epilator doble» | 16 | 13 | 44 [36, 55] | 20 [18, 48] |

Ceelike / hidroxiapatita en los demás clústeres de `cv2.7` (H-536, consulta de solo lectura a `winners_v2` tras la
escritura final): 479684, 552050, 552455 y 568484 dan 12 («crema/pasta dental hidroxiapatita»), 559451 12 y 559585,
560577, 565512 8 (nombres «nano hidroxiapatita»: cota inferior), 550471, 558826 y 578289 8 (toman «ceelike» como
sustantivo), 546925 5; solo 545752 («beamach hydroxyapatite») y 558134 («crema dental ceelike», combinación única)
quedan sin determinar. Ninguno queda en «≤ 3»; antes de `c6b9612` dos salían «crema dental nano» = 3.

### 2.4 Muestra 2: la cabeza reordenada ([`cabeza-validada-cv2.7.md`](busqueda-concepto/cabeza-validada-cv2.7.md))

- Los 67 representantes están todos en «≤ 3» por la medida. A mano: ≤ 3 33 · 4–6 11 · 7–12 12 · > 12 11: **23 de 67
  (34 %) tienen > 6 identidades y 18 (27 %) ≥ 10**.
- En el top-100 actual (reglas finales `2670c76`), 92 filas tienen conteo a mano (propio o de la misma búsqueda): **16 con ≥ 10
  identidades**, 21 con > 6. En la muestra 1, de las 32 filas que caían en el top-100 viejo, 12 (38 %) tenían ≥ 10 y
  17 (53 %) > 6. **La reordenación reduce a menos de la mitad lo saturado de la cabeza, pero no lo lleva a 0.**
- Errores de la cabeza nueva (H-563): marca o modelo tomado como gancho (reloj **Tsera** 87 a mano, **Vi King**
  pastillas 59, **Yara/Amber** perfumes 35, vape **Solo Bar** 27, **Joefox** 11, **Stihl** 10, casco **Obsidian** 8,
  carro **Lamborghini** RC 7), ganchos débiles o de otra clase (pijama **celeste** 26, tacón **medio** 44, cabina
  **pmpo** 29, shampoo **acción** 15, chaqueta **licrada** 14, celular **smartphone** 13, camión **truck** 16) y
  diseños de un tipo lleno (disfraz diabla/gata 10, lienzo geometría 12). La cabeza nueva además está llena de
  variantes del mismo proveedor (26 buses a escala, 6 «arte pop lienzo»), que sí son únicas (1–2 a mano).
- La competencia del tipo (`tipo-v1`) no los separa: 14 de los 18 falsos «≤ 3» con ≥ 10 a mano tienen `type_level`
  «baja» (las dos medidas leen las mismas palabras del título).
- Solo penalizar (no promover los «≤ 3») sería peor: en la muestra 1, quitar de la cabeza lo que la medida marca > 6
  deja 9 de 28 (32 %) con ≥ 10 a mano; los «sin determinar» tienen 8 de 17 (47 %).

### 2.5 Verdad de campo del buscador de Dropi ([`sonda-dropi-cv2.7.md`](busqueda-concepto/sonda-dropi-cv2.7.md))

El orquestador buscó en Dropi con sesión real (28-09, 13:10–13:35; archivos de solo lectura en
`docs/evidencia/sonda-dropi-28/` del checkout principal) 44 consultas sobre 30 héroes de la cabeza, en modo «Clásica»
(frase) e «IA» (semántico, hasta 60 resultados); la cobertura local de esas publicaciones es ≈ 90 %. Script:
`scripts/analysis/concept_vs_dropi_probe.py` (medida del clúster del candidato en `cv2.7`, o calculada con las mismas
reglas si el clúster no está en ninguna vista).

- Con referencia (17 consultas): **medida dentro de ±30 % en 9/17; mismo nivel en 7/17** (los 5 únicos de verdad —
  Mammoth, arepera, esqueleto humano, hostas, spray de algas — dan 1, pero su nivel queda «sin determinar» por
  diseño: un nombre con 1 identidad no se declara «≤ 3»).
- Aciertos: Chao Canas 7 = 7; shampoo en barra 5 (4); Ceelike 5 (6); brasier reafirmante 4 (IA: 5 con el mismo
  título); lector de código de barras 2 y Colla Smile 2 (1: mismo nivel).
- Fallos: **marcas que se buscan por su nombre** — «Truly» 7 frente a 28 (la medida toma «truly» como sustantivo y
  «crema» como gancho) y «Rainbow Light» 1 frente a 9 (sustantivo «suplemento» + combinación única); **frases
  exactas** — cortador de cerámica 8 frente a 1 en Clásica (pero 14 en IA con «cortador manual de baldosas»: la
  medida queda entre la frase y la búsqueda semántica), extractor de golpes 9 frente a 4 (IA: 14), medias térmicas
  48 frente a 24 (Clásica exige la frase seguida; «medias veladas térmicas» no sale); Love Bombed 7 frente a 5.
- La búsqueda Clásica de Dropi es más estrecha que la medida (frase seguida) y la IA más amplia (tipo de producto):
  «N proveedores» de la tarjeta se parece más a lo que un dropshipper junta probando 2–3 frases que a una sola
  búsqueda. Observación del orquestador que no toca esta medida: «Cebo Cucarachas Control Plagas» sale en ≈ 10
  cuentas consecutivas (300238…303554) que `sg-v2` cuenta como identidades distintas.

## 3. bge-m3 no separa el concepto ([`bge-separacion.txt`](busqueda-concepto/bge-separacion.txt))

Coseno de título al centroide del clúster, sobre todos los listados del sustantivo (script `bge_separacion.py`,
catálogo de las 11:10): medias térmicas — los del concepto 0.51–0.58 (mediana 0.58) frente a «pares de medias SP-16
DROPI CUP» 0.84; Chao Canas — concepto 0.52–0.60 frente a «Adidas Guo Chao» 0.46–0.54; cojín de coxis — concepto
0.64–0.77 frente a cojines de silicona 0.72; depiladora doble — concepto 0.75–0.85 frente a «depiladora 2 en 1»
0.77. Las palabras de ruido («Dropi Cup») pesan más que el gancho. Por eso el concepto es léxico y bge solo añade
casi-idénticos (τ 0.85) dentro del mismo sustantivo: en `cv2.7` cambia el nivel de 599 de 61,303 clústeres (de
≤ 3 hacia más, p. ej. «toalla diseños cabello microfibra» 2 → 8) y de ninguno de la muestra 1; bajarlo a 0.70
quita 6 de los 23 falsos «≤ 3» de la cabeza nueva pero crea falsas saturaciones.

## 4. Efecto en `cv2.7` ([`concepto-cv2.7.json`](busqueda-concepto/concepto-cv2.7.json), [`cabeza-cv2.7.md`](busqueda-concepto/cabeza-cv2.7.md))

- 61,303 clústeres de las vistas: ≤ 3 10,309 · 4–6 7,219 · 7–12 7,669 · > 12 18,573 · sin determinar 17,533
  (sustantivo + gancho 30,892; sustantivo solo 12,185; combinación única 12,560; nombre 3,904 + 379; sin palabras
  1,383).
- **Héroe «hasta 2» con valor (vista por defecto de /v2/ganadores, 15,340):** ≤ 3 2,945 · 4–6 1,958 · 7–12 1,907 ·
  > 12 3,579 · sin determinar 4,951. **Concepto de > 6 identidades: 5,486 (35.8 %); > 12: 3,579 (23.3 %).**
- Top-100 por la medida: 25 conceptos con ≥ 10 con `score_m`, 0 con `score_concept` (a mano: §2.4).
- Top-40 antes y después con títulos: [`cabeza-cv2.7.md`](busqueda-concepto/cabeza-cv2.7.md) (reglas finales;
  [`cabeza-cv2.7-reglas.md`](busqueda-concepto/cabeza-cv2.7-reglas.md) es la de la primera versión, `a0d3531`, con
  ganchos como «digital contacto» o «manta niños» que motivaron los cambios). Antes: dispensador de
  papel (28), smartwatch (296), chocolatera (152), cortina blackout (23), escaleras de bebé (91), rasuradora (311)…
  Después: camilla de masaje (2; 1 a mano), casco motocross (2; 2), marcadores vinilo (3; 8), buses a escala (1),
  cuadros «arte pop» (2), cámara termográfica (2; 1)…

## 5. Tiempos y memoria

| Paso | Tiempo | Memoria |
|---|---|---|
| `score_concept_competition --build cv2.7` (final, `2670c76`) | 677 s: índice 19 s, vectores bge 180 s, medición 343 s, escritura 97 s (memoria comprometida 55.6 GB al lanzar; con 54 GB, 612 s) | privado 725 MB tras cargar los vectores, 917 MB al final de la medición; sin vectores (`--tau-sem 0`) 481 MB |
| API `/api/v2/winners/?max_suppliers=2&…&ordering=score_concept` | 1 página de 100 en ≈ 20 s en frío dentro del script (6 consultas de conteo) | — |
| Anotación ciega | 11 anotadores × 13–14 clústeres, 10–16 min cada uno | fuera de la BD (copia local) |

## 6. Lo no medido

1. **El paso con LLM** (qwen3:8b de texto, qwen2.5vl:7b con foto). La GPU la tuvo el vectorizador (vigilante
   arrancado a las 11:29; 2.8–3.2 GB de VRAM, un modelo a la vez, D-016) y la memoria comprometida estuvo en
   53–57 GB todo el día (> 50 GB, regla del encargo; qwen3:8b deja ≈ 6.6 GB privados, H-432). El código y el
   script están listos; el costo estimado es ≈ 2–3 s por producto con qwen3:8b (research 03: ≈ 1,140/h).
2. **`cv2.8`**: sin medir (no tenía `tipo-v1` ni la compuerta `ranking-v4` cuando se escribió `cv2.7`; §7).
3. La cabeza reordenada con las reglas finales tiene 8 filas sin conteo a mano (sus búsquedas no estaban en la
   cabeza de `14213cc`).
4. Los anotadores contaron sobre la copia del catálogo de las 11:10 (225,747 listados); la medida final, sobre el de
   las 13:12 (228,471: el loader sigue cargando la tercera pasada).

## 7. Cómo aplicarlo a `cv2.8`

1. Tras el explorador de `cv2.8` con la compuerta `ranking-v4` y `score_type_competition --build cv2.8` (D-517):
   `OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 py manage.py score_concept_competition --build cv2.8 --json-out
   docs/evidencia/busqueda-concepto/concepto-cv2.8.json` (≈ 10 min, < 1 GB; la migración 0028 ya está en `mse_dev`).
2. `py scripts/analysis/concept_head_report.py --build cv2.8 --out docs/evidencia/busqueda-concepto/cabeza-cv2.8.md`.
3. Si se aprueba D-544 y hay GPU: `py scripts/analysis/concept_llm_terms.py --build cv2.8 --clusters-file <top-300 de
   la cabeza> --out terms-cv2.8.json` y repetir el paso 1 con `--llm-terms terms-cv2.8.json`; validar la cabeza nueva
   con anotación ciega (`concept_head_validate.py`) antes de publicar el orden.
4. Un `score_winners_v2 --rebuild` recrea las filas: hay que volver a correr el paso 1.

### 7.1 Fusión

`desarrollo` recibió después `0028_photo_content` (agente-foto) y `0029_image_embedding_freshness` (agente-reembed):
al fusionar hay dos hojas (`0028_winner_concept_competition` y `0029_image_embedding_freshness`) y hace falta
`py manage.py makemigrations saturation_engine --merge` (sin operaciones). En `mse_dev` las tres ya están aplicadas
(`django_migrations`, consulta de solo lectura). `git merge-tree` contra `desarrollo@3c7a0eb` no da conflictos de
texto: esas ramas no tocan `winners.py`, `builders.py`, `clustering_v2.py` ni el frontend.

## 8. Comandos exactos

```bash
cd C:/Users/guerr/Documents/mse-wt-concepto
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
py manage.py migrate saturation_engine 0028
py manage.py score_concept_competition --build cv2.7 --json-out docs/evidencia/busqueda-concepto/concepto-cv2.7.json  # 677 s
py scripts/analysis/concept_eval.py --tau-sem 0.85 --out docs/evidencia/busqueda-concepto/eval-reglas-final.json
py scripts/analysis/concept_eval.py --sample muestra-cabeza-nueva.json --first 7,8,9,10,11 --second "" \
   --tau-sem 0.85 --out docs/evidencia/busqueda-concepto/eval-cabeza-nueva.json
py scripts/analysis/concept_head_report.py --build cv2.7 --out docs/evidencia/busqueda-concepto/cabeza-cv2.7.md
py scripts/analysis/concept_head_validate.py --build cv2.7 --out docs/evidencia/busqueda-concepto/cabeza-validada-cv2.7.md
py -m pytest -q
```
