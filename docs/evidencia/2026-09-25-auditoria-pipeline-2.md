# Evidencia · Auditoría 2 del pipeline con datos de `cv2.5`: flujo del dato, «vecino visual» frente a «mismo producto» y pasos que faltan — 2026-09-25

- **Actor:** agente-arquitectura (IDs H-310…H-319, D-280…D-289; usados H-310…H-319 y D-280…D-286).
- **Rama / worktree:** `docs/auditoria-pipeline-2` en `../mse-wt-arq`, desde `desarrollo` (`4ae31dd`, con `desarrollo` fusionado
  después para traer el lote `b03`, `65f25e7`). Sin fusionar ni subir.
- **BD:** `mse_dev` (docker `market-saturation-engine-db-1`, puerto 5434), **solo lectura**: cada script pone la sesión en
  `SET SESSION CHARACTERISTICS AS TRANSACTION READ ONLY`. Ningún `UPDATE`/`DELETE`/`INSERT`; sin GPU; sin builds.
- **Build auditado:** `cv2.5` (publicado a las 21:43, D-244): foto con corte T = 2026-09-25T15:00-05:00, 106,964 listados,
  `bands-v2vt` + `ps2` + `sg-v1`, juez solo caché ([refresco](2026-09-25-refresco-cv2.5.md)).
- **Verdad-terreno:** las etiquetas CLAUDE de `pair_labels`. El encargo hablaba de 600 (`b01`, `b02`); a las 22:03 el
  orquestador importó `b03` (300 pares sobre las colas `winners` y `gray` de `cv2.5`), así que se usan **900** y se separa
  `b03` donde importa: `b03` se etiquetó **después** de construir `cv2.5` y `ps2` no lo vio, así que es la única prueba
  limpia del build (H-221).
- **Relación con la revisión bibliográfica 05** (agente-investigacion, terminada a las 22:16 y fusionada en `desarrollo`): allí están
  los pasos P1…P8 y los experimentos E1…E7 con la literatura; aquí se **miden** con los datos de `cv2.5` y se responde a
  la intuición del dueño. Donde coinciden se cita la P/E de la revisión 05 en vez de repetirla.
- Horas locales (UTC−5) de `date`. Todas las tablas salen de los scripts de `scripts/analysis/auditoria2_*.py` y se
  guardan en [`auditoria-pipeline-2/`](auditoria-pipeline-2/); la única tabla hecha a mano es la revisión visual de los
  ejemplos (§2.6, [`revision-visual-ejemplos.csv`](auditoria-pipeline-2/revision-visual-ejemplos.csv)), y se dice.

## 0. Respuesta corta a la pregunta del dueño

> «Entre el clasificador y el clusterizador deben de haber más pasos; algo me está faltando.»

Sí faltan pasos, y los datos dicen cuáles:

1. **Hoy el clasificador no le habla al clusterizador.** La ficha de concepto (el «clasificador» v2) solo se usa al final,
   para agrupar FAMILY; el emparejamiento decide con coseno visual + título + `ps2`, sin saber qué es el producto ni cuán
   poblado está su vecindario (`clustering_v2/pipeline.py`: el concepto entra en el paso 7, familias). Y aunque entrara,
   no serviría como está: cubre el **16.7 %** del universo y está tan fragmentado (9,171 claves para 17,858 listados) que dos
   vecinos visuales ≥ 0.93 (el mismo producto ≈ 80 % de las veces) comparten `concept_key` solo el 18–23 % de las veces, y
   los positivos etiquetados con ficha en los dos lados, el 59 % (H-313).
2. **Su lógica del vecino visual es correcta en la dirección y hay que medirla, no aplicarla tal cual.** Un vecino visual de
   otro proveedor es el mismo producto el **4.5 %** de las veces con coseno 0.78–0.85, el **23 %** con 0.85–0.90, el **45 %**
   con 0.90–0.93, el **79 %** con 0.93–0.953 y el **97 %** por encima (H-311). El 45 % de los listados tiene ≥ 3 vecinos
   ≥ 0.85 («2 de 3 se parecen»), casi siempre porque su categoría es densa, no porque tenga competencia. Lo que sí separa
   «parecido» de «igual» es el **contexto del vecindario**: si b es el vecino n.º 1 de a y a el de b, es el mismo producto
   el 84 % de las veces; si b está más allá del puesto 50, el 17 %; si hay ≤ 2 parecidos ≥ 0.85 alrededor, el 74 %; si hay
   más de 30, el 30 % (H-312). Ese es el paso «contexto por vecindario» que usted describe, con una corrección: el vecindario
   dice «de qué categoría es» (dominio correcto 80–86 %) y «si el vecino sobresale del fondo», pero **no** «qué artículo es».
3. **Para la lista que va al tester, el vecino visual ya no es el problema.** Los 100 primeros entregables casi no tienen
   vecinos visuales fuertes (4 pares grises ≥ 0.85, ninguno ≥ 0.90): son productos sin gemelo visual en la foto. Su riesgo
   está en otro sitio: (a) duplicados con **otra foto** (el 53 % de los duplicados perdidos junto a candidatos tiene visual
   < 0.85 o no tiene foto, H-314), (b) la **cobertura** del catálogo (la foto tiene ≈ 44 % de Dropi; con π = 0.35 la FDR no
   deja ningún candidato, H-319), (c) reglas que esconden al mismo producto (paquetes y precios con un cero de más
   rechazados por `PRICE_GAP`; fotos «PRODUCTO PRIVADO», H-317).

Los pasos que faltan, en el orden en que los haría (diseño en §3, experimentos en §4): **verificar la cabeza de la lista**
con lo que sí distingue productos (el anotador Claude con fotos y texto, y búsqueda de duplicados por texto, no solo por
foto); **contexto de vecindario** como señales del scorer y de la cola del juez (no como bloqueo); **`PRICE_GAP` con
paquetes** y marcadores de foto fuera; **cobertura π medida** antes de entregar; y, más abajo en impacto para ≤ 2, cierre
transitivo controlado del grafo.

## 1. Mapa del flujo del dato, de `raw_data` a la tarjeta del ganador (medido en `cv2.5`)

Fuentes: [`flujo-cv2.5.md`](auditoria-pipeline-2/flujo-cv2.5.md) (script `auditoria2_flujo.py`, SQL en el propio informe),
[`cluster-v2/summary-cv2.5.json`](cluster-v2/summary-cv2.5.json), [refresco](2026-09-25-refresco-cv2.5.md), H-280.

| # | paso (código / comando) | entra | sale | qué se pierde o queda fuera en `cv2.5` | ¿decisión irreversible? |
|---|---|---|---|---|---|
| 1 | scraper `deep` (DropTools) | catálogo de Dropi ≈ 243,000 productos (H-280) | `raw_data/*.jsonl` | una pasada cubre ≈ 63 % (orden «aleatorio» con reemplazo, H-217, H-280) | **sí, para el build**: lo no visto no existe; solo lo modela π |
| 2 | loader (`workers/loader.py`) | jsonl | `products`, `suppliers`, `product_images` | galerías con dominio de relleno (H-216, se resuelven al leer) | no (upsert) |
| 3 | higiene `h1` (`normalize_products`) | `products` | `listing_kind`, `title_clean/core`, `title_signals` | 155 listados no vendibles antes de T (90 cobros de envío, 34 pruebas, 31 servicios) | sí, y correcto |
| 4 | foto con corte (`--created-before`, D-240) | activos `PRODUCT` con `created_at` ≤ T | universo de **106,964** | ≈ 42,500 cargados después de T (refresco §8) | por build |
| 5 | vectorizador SigLIP | fotos | `product_embeddings` | **6,731** sin visual (6.3 %): 5,257 sin galería + 1,474 con galería sin embedding → camino solo texto (ρ = 0.18, H-072) | no |
| 6 | hashes (`compute_image_hashes`) | fotos | `image_hashes` | 6,059 sin ningún hash OK | no |
| 7 | títulos (`embed_titles`) | `title_clean` | MiniLM + bge-m3 | 0 | no |
| 8 | concepto (`extract_concepts` → `canonicalize` → `propagate`) | título, descripción | `product_concepts` | **89,106 sin `concept_key` (83.3 %)**; el concepto **no entra en el emparejamiento** | — |
| 9 | recuperación (`build_candidate_pairs`, top-50 por carril) | embeddings, hashes, `title_core` | 8,133,187 pares (4,898,282 en el universo) | 693 listados sin ningún par con otro proveedor; **37.0 %** de los listados con visual tienen la lista visual llena (50) y el 4.4 % con el 50.º vecino ≥ 0.90 (H-315) | **sí**: un par no recuperado nunca se juzga (solo `ρ`) |
| 10 | `enrich_candidate_pairs`, `score_candidate_pairs ps2` | pares | `visual_max_img`, `phash_min_hamming`, `p_same` | — | no |
| 11 | bandas `bands-v2vt` (`clustering_v2/bands.py`) | pares + contexto de catálogo | ACCEPT 159,397 · GRAY 1,251,460 · REJECT 3,165,526 | REJECT por regla: `LOW_SIGNAL` 2,234,845, `PRICE_GAP` 632,851, `NO_VISUAL_LOW_TITLE` 297,344 | **sí, para ganadores**: un REJECT de regla no se carga como pendiente (`winners_v2/scoring.py`: `band <> 'REJECT' OR band_initial = 'GRAY'`) |
| 12 | etiquetas y juez en caché | GRAY | 581 decididos por CLAUDE; 99 veredictos aplicados (460 obsoletos) | juez en vivo: 0 | vetos |
| 13 | scorer en GRAY (`psb-v2`) | 1,251,418 GRAY | ACCEPT 6,948 · REJECT 402,341 · **GRAY 842,129** | el REJECT del scorer no veta, pero cuenta como «resuelto» para VERIFIED | a medias |
| 14 | average-linkage 0.85 (`agglomerative.py`) | aristas ACCEPT y `SAME_SUPPLIER` | **78,619** PRODUCT (62,292 de un listado, 79.2 %) | **116,853 de 166,353 aristas ACCEPT (70.2 %) quedan entre dos clústeres** (H-318) | no (quedan como unidades pendientes con q = 0.41) |
| 15 | identidades `sg-v1` | cuentas | 6,256 identidades en el universo | 1,079 clústeres con menos identidades que cuentas | — |
| 16 | familias (`families.py`) | concepto + bge | 17,658 FAMILY | solo 14,021 PRODUCT tienen concepto | — (contexto) |
| 17 | ganadores (`score_winners_v2`, π = 1, FDR α = 0.10) | 74,346 clústeres con ≤ 2 identidades (94.6 %) | **51,298 candidatos** | 22,808 elegibles fuera por la FDR | sí (lista) |
| 18 | verificación (`evidence.py`) | pares no rechazados por regla | VERIFIED 21,665 · PENDING 27,718 · UNVERIFIED 1,915 | **20,200 candidatos (39 %) no tienen ningún par externo que no rechazara una regla**: VERIFIED/UNVERIFIED sin que nadie mirara un par | — |
| 19 | ranking-v2 (compuerta de valor, `rank_v2`) | candidatos | **24,791 entregables** | la compuerta `sin_foto` no ve marcadores: 240 entregables con foto «PRODUCTO PRIVADO»/logo (H-317) | — |
| 20 | exportación del tester (`export_winners_for_tester.py`) | top-100 por `rank_v2` | tarjeta: foto, precios, identidades/cuentas, P(S ≤ 2), estado | — | — |

Cifras del encargo (misma fuente, §6 del informe de flujo):

- **Candidatos de un listado:** 47,478 de 51,298 (92.6 %); con k = 1 identidad, 50,142; con 2, 1,156.
- **`UNVERIFIED`:** 1,915 candidatos (671 entregables).
- **Pares GRAY sin decidir que tocan candidatos:** 140,696 pares distintos (Σ `p_same` = 2,938); contados por candidato,
  168,122 en 27,718 candidatos PENDING. Por `p_same`: 104,605 en [0.005, 0.02), 26,179 en [0.02, 0.05), 7,999 en [0.05, 0.2),
  1,913 en [0.2, 0.5) (con la subconfianza de H-243, la Σ subestima los duplicados).
- **Base de la verificación** (D-149) de los candidatos VERIFIED: 18,638 `none`, 3,010 `scorer`, 11 `judge`, 6 `mixed`.
- **Identidades y cuentas de los candidatos:** 49,751 (1 identidad, 1 cuenta), 362 (1, 2), 29 (1, 3–4), 1,133 (2, 2), 23 (2, 3–6).
  Todos los clústeres: 65,858 de 1 identidad, 8,488 de 2, 2,310 de 3, 907 de 4, 429 de 5, 627 de 6 o más.
- **Tamaño de clúster** (listados): 1 → 62,292; 2 → 10,618; 3 → 3,166; 4–5 → 1,759; 6–10 → 669; 11–20 → 108; 21–50 → 7.
- **Por listado** (pares entre proveedores en `pair_decisions`): 693 sin ningún par (0.6 %), 24,191 solo con REJECT (22.6 %),
  80,466 con algún GRAY (75.2 %), 44,075 con algún ACCEPT; mediana 79 pares.

**Contexto que cambia la lectura:** con el prior ajustado por el propio build (r = 0.160, μ = 0.304), **el 84.3 % de los
productos tiene un solo proveedor y el 93.2 % tiene ≤ 2**; con π = 0.45 serían 82.1 % y 90.1 % (salida de
`stats.Prior(r, mu).pmf`, comando en §6). La regla «≤ 2 proveedores» describe al producto típico de Dropi: filtra poco, y lo
que hace ganador a un candidato es que **tenga demanda y no tenga un gemelo escondido**, no que tenga pocos proveedores en la
foto.

## 2. Diagnóstico de la intuición del dueño

### 2.1 ¿Un vecino visual es el mismo producto? Por banda de coseno

Fuente: [`vecinos-etiquetas.md`](auditoria-pipeline-2/vecinos-etiquetas.md) §1 (script `auditoria2_vecinos.py`). El
coseno se calcula en la BD entre centroides SigLIP (`1 − (a <=> b)`), también para los 171 pares que el rebuild ya no
contiene. La cola `gray` es una muestra uniforme de los pares candidatos con visual en [0.80, 0.95) (b01–b02 sobre los pares
de la noche, b03 sobre los de `cv2.5`): da la tasa sin sesgo **dentro** de cada banda.

| visual | cola `gray` b01–b03 (probabilística) | solo b03 (pares de `cv2.5`) | todas las colas (sesgadas) |
|---|---:|---:|---:|
| < 0.78 | — | — | 3/59 = 5.1 % |
| 0.78–0.85 | 10/223 = **4.5 %** [2–8] | 8/69 = 11.6 % | 38/418 = 9.1 % |
| 0.85–0.90 | 25/109 = **22.9 %** [16–32] | 16/50 = 32.0 % | 48/165 = 29.1 % |
| 0.90–0.93 | 20/44 = **45.5 %** [32–60] | 11/23 = 47.8 % | 38/71 = 53.5 % |
| 0.93–0.953 | 11/14 = **78.6 %** [52–92] | 3/3 | 18/22 = 81.8 % |
| ≥ 0.953 | — | — | 28/29 = **96.6 %** [83–99] |
| sin visual | — | — | 26/111 = 23.4 % |

- **Vecino visual ≠ mismo producto** por debajo de 0.93: con 0.85–0.90, 3 de cada 4 vecinos son otro producto de la misma
  categoría (H-311).
- **Densidad en la población** (§4 del informe): de 106,964 listados, 61,305 (57.3 %) tienen ≥ 1 vecino de otro proveedor
  ≥ 0.85; **48,495 (45.3 %) tienen ≥ 3** («2 de 3 vecinos se parecen»); 23,244 (21.7 %) tienen uno ≥ 0.953. La mediana de
  vecinos ≥ 0.85 es 1 y el p90 es 56: el número de parecidos lo pone la densidad de la categoría. Un listado medio tiene 14.4
  vecinos en [0.85, 0.953); con las tasas de `gray`, ≈ 5.2 de ellos (36 %) serían el mismo producto.

### 2.2 ¿El concepto separa «parecido» de «igual»?

Fuentes: [`vecinos-etiquetas.md`](auditoria-pipeline-2/vecinos-etiquetas.md) §2 y
[`concepto-vecindario.md`](auditoria-pipeline-2/concepto-vecindario.md) (script `auditoria2_concepto.py`).

| relación de concepto entre los dos lados (pares decididos) | visual < 0.85 | 0.85–0.90 | ≥ 0.90 | sin visual | P(mismo) |
|---|---:|---:|---:|---:|---:|
| mismo `concept_key` | 4/18 | 4/11 | **17/18** | 16/23 | 41/70 = 58.6 % |
| mismo dominio y tipo, otra clave | 4/19 | 3/11 | 2/3 | 0/20 | 9/53 = 17.0 % |
| mismo dominio, otro tipo | 3/71 | 3/27 | 6/14 | 1/9 | 13/121 = 10.7 % |
| dominio distinto | 0/41 | 3/11 | 2/6 | 1/12 | 6/70 = 8.6 % |
| sin concepto en algún lado | 30/328 | 35/105 | 57/81 | 8/47 | 130/561 = 23.2 % |

- Con visual ≥ 0.90, compartir `concept_key` sube P(mismo) de 64 % a 94 % (17/18): el concepto **sí** ayuda cuando existe y
  coincide. Pero:
  - existe en los dos lados en 314 de 875 pares decididos, y en el universo solo el 16.7 % tiene clave;
  - de los 69 positivos con concepto en los dos lados, **28 tienen claves distintas** (41 comparten) y 6 tienen dominios
    distintos: como bloqueo, el concepto perdería el 41 % de los positivos con ficha;
  - en el modelo combinado de §2.3 no añade nada (0.8936 → 0.8928).
- **El concepto está fragmentado:** 9,171 `concept_key` para 17,858 listados; 6,578 claves con un solo listado; mediana 1;
  5,191 `tipo_objeto` distintos. Por eso, dejando uno fuera, los vecinos visuales ≥ 0.93 (que son el mismo producto el
  ≈ 80 % de las veces) aciertan el `concept_key` del producto solo el 18–23 % y el tipo el 37–42 %, pero el **dominio el
  80–86 %** (H-313). «Los vecinos dicen qué es» funciona para la categoría gruesa, no para el concepto fino: el problema es
  el vocabulario, no los vecinos.

### 2.3 El contexto del vecindario: ¿sobresale b del fondo de parecidos de a?

Fuente: [`vecinos-etiquetas.md`](auditoria-pipeline-2/vecinos-etiquetas.md) §3. Señales calculadas sobre los pares
candidatos actuales (145k productos): `r10` = media de los 10 cosenos visuales más altos hacia otros proveedores; CSLS =
2·cos − r10_a − r10_b (Conneau et al. 2018, research 05 S15); `gap` = cos − max(r10); rango mutuo = peor puesto de b entre los
vecinos de a y de a entre los de b; SNN = Jaccard de las listas top-50.

Con visual ≥ 0.85 (287 pares decididos):

| rango mutuo | P(mismo) | vecinos ≥ 0.85 del lado más denso | P(mismo) |
|---|---:|---|---:|
| 1 (los dos son el n.º 1 del otro) | 31/37 = **83.8 %** [69–92] | 0–2 | 31/42 = **73.8 %** [59–85] |
| 2–3 | 23/36 = 63.9 % | 3–10 | 36/56 = 64.3 % |
| 4–10 | 28/46 = 60.9 % | 11–30 | 18/31 = 58.1 % |
| 11–50 | 35/79 = 44.3 % | > 30 | 47/158 = **29.7 %** [23–37] |
| > 50 o fuera de la lista | 15/89 = **16.9 %** [10–26] | | |

AUC (SAME/VARIANT frente a DIFFERENT, visual ≥ 0.78, 705 pares, 170 positivos):

| señal / modelo | AUC | nota |
|---|---:|---|
| coseno visual (lo que usan las bandas) | 0.813 | |
| CSLS / gap / rango mutuo / SNN (solas) | 0.791 / 0.782 / 0.780 / 0.740 | ninguna gana sola al coseno |
| logística visual (5 × 5 folds) | 0.810 | |
| visual + título bge | 0.853 | |
| visual + vecindario (rango, densidad, SNN, gap) | 0.877 | |
| visual + título + vecindario | **0.893** | |
| … + mismo concepto | 0.893 | el concepto no añade |
| **prueba temporal: entrenar en b01–b02, evaluar en b03** (278 pares, 96 positivos) | visual 0.797 · +título 0.822 · +título+vecindario 0.824 · visual+vecindario 0.828 | `ps2` en b03 (fuera de muestra): 0.827 |

Lectura (H-312): el vecindario tiene la señal que el dueño intuía (rango mutuo 1 → 84 %, vecindario denso → 30 %), pero en
la prueba limpia de `b03` su ganancia sobre visual + título es pequeña (0.822 → 0.824): es en buena parte la misma
información que ya dan el título y los rangos de `psf-v1`. Sirve para **ordenar y explicar** (cola del juez, reglas de
aceptación «sobresale del fondo»: con visual ≥ 0.85 y gap ≥ 0.15, 31/33 = 93.9 % de precisión con 31 de 132 positivos), no
como sustituto del verificador. La prueba uno-a-uno por proveedor (propuesta g) da poco: si el proveedor del vecino tiene 0–1
listados cerca, 54.3 %; si tiene 2–3, 36.6 %; ≥ 4, 43.9 % (§3.2b).

### 2.4 Candidatos con vecinos visuales fuertes de OTRO proveedor que no se fusionaron

Fuente: [`candidatos-vecinos.md`](auditoria-pipeline-2/candidatos-vecinos.md) (scripts
`auditoria2_extraer_vecinos_candidatos.py` + `auditoria2_candidatos.py`; SQL en §6). Vecino = listado de otra identidad
`sg-v1`, en otro clúster, con visual ≥ 0.85; 34,852 pares.

| grupo | candidatos | vecino ≥ 0.85 | ≥ 0.90 | ≥ 0.93 | ≥ 0.953 |
|---|---:|---:|---:|---:|---:|
| todos los candidatos | 51,298 | 10,428 (20.3 %) | 2,259 (4.4 %) | 536 (1.0 %) | 115 (0.2 %) |
| entregables | 24,791 | 5,230 (21.1 %) | 1,119 (4.5 %) | 260 (1.0 %) | 50 (0.2 %) |
| top-100 del tester | 100 | 4 | 0 | 0 | 0 |
| VERIFIED | 21,665 | 258 (1.2 %) | 95 | 57 | 40 |

Decisión del build sobre esos pares: GRAY pendiente 26,873 (9,790 candidatos); `PRICE_GAP` 6,493 (1,637; **192 con visual
≥ 0.953**); `SCORER_REJECT` 1,327 (solo en 0.85–0.90); ACCEPT sin fusionar 121 (97); etiqueta DIFFERENT 38.

**Falsos ganadores esperados por esos vecinos** (q = tasa de `gray` en la banda del par más fuerte de cada clúster vecino; 0
si lo rechazó una etiqueta, el juez o `PRICE_GAP`; falso = k + identidades nuevas ≥ 3, calculado exacto por programación
dinámica): **1,831 de 51,298 (3.6 %)** frente a 1,406 (2.7 %) que estima el propio build (Σ 1 − P(S ≤ 2)); 1,035 candidatos con
P(falso) ≥ 0.5; entregables 854 (3.4 %) frente a 741; top-100, 0.05 frente a 0.12. 115 candidatos tienen un vecino ≥ 0.90 cuyo
clúster ya suma ≥ 2 identidades nuevas (el «fragmento de producto saturado» de H-018).

**Prueba limpia con `b03`** (etiquetado después del build; §3 del informe): los 113 pares `winner_neighbor` tocan 122
candidatos; **35 (29 %) tienen un duplicado no fusionado** (SAME/VARIANT), pero **ninguno pasa a ≥ 3 identidades**: todos suben
de 1 a 2 y siguen siendo ganadores por la regla ≤ 2. De los 59 positivos de la cola `winners` (b01–b03), **31 (53 %) tienen
visual < 0.85 o no tienen foto** (H-314): la mitad de los duplicados que se pierden junto a los candidatos no son «vecinos
visuales» y los encuentra solo quien lee título, descripción y fotos juntos. En la banda 0.78–0.85, el título bge ≥ 0.85 marca
6/8 positivos, pero solo 6 de los 38 positivos de esa banda llegan a ese título.

**Cola de verificación de la cabeza** (§2.1 del informe): top-100 entregables → 46 pares GRAY pendientes (todas las bandas), 4
de otra identidad ≥ 0.85; top-500 → 259 / 21; top-1,000 → 641 / 55; top-5,000 → 3,425 / 298; todos → 86,293 / 12,245 (≈ 39 h
del juez qwen3:8b solo para los ≥ 0.85, a 11.53 s por par, H-067).

### 2.5 Recuperación y grafo

- **Top-k saturado** (H-315): 37,044 de 100,233 listados con visual tienen su lista visual de otros proveedores llena (50);
  en 13,884 el 50.º vecino tiene coseno ≥ 0.85, en 4,429 ≥ 0.90 y en 1,309 ≥ 0.93. Ahí un duplicado real a 0.88 solo entra
  si lo trae otro carril. En las etiquetas el efecto aún es pequeño: el rebuild a 145k productos dejó fuera 2 de 199
  positivos (y 166 de 676 DIFFERENT).
- **Grafo de ACCEPT** ([`grafo-accept.md`](auditoria-pipeline-2/grafo-accept.md), script `auditoria2_grafo.py`; H-318):
  el 70.2 % de las aristas ACCEPT queda entre dos clústeres (`VISUAL_HIGH` 81.9 %, `VISUAL_TITLE` 70.7 %), el 85 % entre
  clústeres de varios miembros: el average-linkage con «arista ausente = 0» exige casi cliques. La componente conexa mayor
  tiene **13,612** listados con todas las aristas y **279** sin `VISUAL_TITLE`/`VISUAL_JACCARD`/`TEXT_ONLY`; en las 20
  mayores hay 2,699 puentes, 1,569 de `VISUAL_TITLE`. Un cierre transitivo sin control dejaría a 133 candidatos (78
  entregables) en componentes de ≥ 3 identidades; con solo aristas de alta precisión, 14 (9): **para la lista ≤ 2 el
  grafo pesa poco**; pesa en la pureza de los productos saturados.

### 2.6 Veinte ejemplos con foto (revisión visual del agente)

Fuente: [`candidatos-vecinos.md`](auditoria-pipeline-2/candidatos-vecinos.md) §4 (títulos, precios y URL resueltas con
`services/image_urls.resolve_image_url`) y [`ejemplos-vecinos.csv`](auditoria-pipeline-2/ejemplos-vecinos.csv). Muestra
estratificada: los entregables mejor ordenados por `rank_v2` cuyo vecino sin fusionar más fuerte está GRAY (visual ≥ 0.90), en
ACCEPT sin fusionar, o rechazado por `PRICE_GAP` (visual ≥ 0.93). **Veredicto escrito a mano** por el agente mirando las dos
fotos con el protocolo del anotador (fotos mandan; paquete de consumible = VARIANT, D-215; combo ≠ componente; foto genérica
→ UNSURE); no se guardó en `pair_labels` (sesión de solo lectura):
[`revision-visual-ejemplos.csv`](auditoria-pipeline-2/revision-visual-ejemplos.csv).

| rank_v2 | candidato | vecino (otra identidad) | visual | decisión del build | `p_same` | veredicto |
|---:|---|---|---:|---|---:|---|
| 1,141 | 2001553 Lienzo 5 piezas árbol de la paz rojo · 119,999 | 847167 «REFERENCIA SELECCIONADA 20» · 94,000 | 0.903 | GRAY | 0.043 | DIFFERENT (otro diseño) |
| 1,516 | 683447 Juego brocas corte cerámica 6–80 mm · 55,000 | 221638 Brocas diamantadas x4 · 13,900 | 0.903 | GRAY | 0.033 | DIFFERENT |
| 1,638 | 2095310 Varysbiotic Circulation Support · 26,500 | 2125578 VIL VarYs Biotic · 20,500 | 0.911 | GRAY | 0.071 | **SAME** |
| 1,785 | 2077947 Bolsa laminación oficio · 176,900 | 409784 Lámina para documentos · 500 | 0.912 | GRAY | 0.071 | **VARIANT** (caja/unidad) |
| 2,067 | 1860345 Kit cocina camping · 40,000 | 2109201 Porta set ollas camping DS101 · 35,000 | 0.916 | GRAY | 0.064 | DIFFERENT |
| 2,840 | 2207940 ASHWAN-D LIFE · 28,000 | 2214884 ASHWAN x3 · 84,000 | 0.900 | GRAY | 0.071 | **VARIANT** (×3) |
| 3,886 | 2125578 VIL VarYs Biotic · 20,500 | 2095310 Varysbiotic · 26,500 | 0.911 | GRAY | 0.071 | **SAME** (el mismo par que 1,638) |
| 5,233 | 2135549 Lámpara para hogar · 39,900 | 47684 «Astro Lamp Esfera» · 10,000 | 0.910 | GRAY | 0.064 | **SAME** (título del vecino no es su foto) |
| 16,009 | 2093755 DriveSafe Pro · 150,000 | 1817367 Deportivo SL-R117 · 61,000 | 1.000 | ACCEPT sin fusionar (`PHASH`) | 0.450 | UNSURE: las dos son «imagen no disponible» |
| 16,791 | 2255697 PRO Base Matte marrón claro · 60,450 | 2256797 PRO Base Matte · 60,450 | 0.979 | ACCEPT sin fusionar (`VISUAL_HIGH`) | 0.908 | **VARIANT** (tono) |
| 16,844 | 1716412 Bisglicinato de magnesio x1 · 24,000 | 1889022 Bisglicinato x3 · 77,000 | 0.887 | ACCEPT sin fusionar (`VISUAL_TITLE`) | 0.205 | **VARIANT** (×3) |
| 17,422 | 1864543 Vaso licuadora Oster reversible · 115,000 | 2137607 Vaso licuadora Oster expert · 70,000 | 0.874 | ACCEPT sin fusionar (`VISUAL_TITLE`) | 0.064 | DIFFERENT |
| 123 | 2010343 Aspiradora quita piojos · 26,000 | 2014051 Aspiradora mata piojos · 25,000 | 0.980 | `PRICE_GAP` | 0.310 | **SAME** (el precio cambió después del build de pares) |
| 463 | 1710049 Humidificador flores · 240,000 | 1335084 Humidificador floral · 24,000 | 0.992 | `PRICE_GAP` | 0.908 | **SAME** (cero de más) |
| 478 | 1763284 Combo primer día · 534,000 | 2100194 Tapete de agua para bebés · 9,500 | 0.970 | `PRICE_GAP` | 0.064 | DIFFERENT (combo) |
| 500 | 1876572 Jo Milano Game Royale «original» · 320,000 | 2217080 Game of Spades Royale · 60,000 | 0.987 | `PRICE_GAP` | 0.443 | UNSURE (original frente a posible réplica) |
| 674 | 2250472 Barca local 1.1 por docena · 672,000 | 2250355 Camiseta Barcelona local · 80,000 | 0.939 | `PRICE_GAP` | 0.064 | **VARIANT** (docena) |
| 843 | 1310076 Acqua di Gio Profondo 75 ml · 420,000 | 2187253 Acqua di Gio Profondo 100 ml · 52,000 | 0.958 | `PRICE_GAP` | 0.310 | UNSURE (original frente a réplica) |
| 1,792 | 260977 Sirena estroboscópica · 52,900 | 1862698 xMayor x5u sirena · 294,500 | 0.965 | `PRICE_GAP` | 0.310 | **VARIANT** (×5) |
| 2,350 | 1914424 Restaurador mármol (Corato) · 41,200 | 1763028 Gafas Corato · 2,500 | 0.970 | `PRICE_GAP` | 0.205 | UNSURE: las dos son «PRODUCTO PRIVADO» |

Resumen (H-316): **11 de 16 decididos son el mismo producto** (5 SAME, 6 VARIANT; 10 de 15 pares distintos), 5 DIFFERENT, 4
UNSURE. Por clase: GRAY 5/8, ACCEPT sin fusionar 2/3, `PRICE_GAP` 4/5. Los 12 `PRICE_GAP` siguientes de la misma lista
(revisados igual, en el CSV) suman **8 de 13 decididos positivos entre los 20 `PRICE_GAP`**, casi todos paquetes (x5, x10
cajas, x12, docena, caja de sachets), más 4 marcadores de foto y 3 «original frente a réplica». En casi todos los positivos
el scorer daba `p_same` 0.04–0.31: el duplicado estaba ahí y ninguna capa lo tomó.

### 2.7 Cobertura π

Fuentes: [`cobertura-pi.md`](auditoria-pipeline-2/cobertura-pi.md) y [`cobertura-pi-borde.md`](auditoria-pipeline-2/cobertura-pi-borde.md)
(script `auditoria2_cobertura.py`). Prior reajustado con `stats.fit_prior` sobre los 73,567 clústeres del estrato visual y
P(S ≤ 2) de los 74,106 elegibles recalculado con `stats.posterior_s` y sus unidades pendientes guardadas. Control con π = 1:
diferencia media 1.3·10⁻⁵ con el P(S ≤ 2) guardado. `breakdown` guarda como mucho 10 unidades (3,744 candidatos tienen más),
así que los candidatos son una cota superior.

| π | P(S ≤ 2 \| K̃ = 1) | P(S ≤ 2 \| K̃ = 2) | candidatos (cota sup.) | top-100 que siguen |
|---:|---:|---:|---:|---:|
| 1.00 | 0.999 | 0.930 | 53,057 (escritos: 51,298) | 100 |
| 0.80 | 0.991 | 0.766 | 50,859 | 100 |
| 0.60 | 0.967 | 0.596 | 48,849 | 100 |
| 0.45 | 0.933 | 0.468 | 46,093 | 100 |
| 0.40 | 0.918 | 0.426 | 41,454 | 100 |
| 0.35 | 0.900 | 0.384 | **0** | 0 |
| 0.30 | 0.878 | 0.343 | 0 | 0 |

- La lista **cae de golpe entre π = 0.40 y 0.35** (H-319): no porque los productos dejen de ser raros, sino porque con
  P(S ≤ 2 | k = 1) ≤ 0.90 ningún candidato cumple lfdr ≤ 0.10 y la FDR bayesiana no selecciona a nadie. La foto de `cv2.5`
  está en π ≈ 0.44 (H-280, D-254): justo encima del borde. El orden (`rank_v2`) casi no cambia; los candidatos de 2
  identidades caen primero (0.93 → 0.47).
- Otras medidas: cobertura de muestra de Chao–Jost sobre los k = 0.363; Chao1 = 292,525 productos (vistos 73,567);
  cobertura por proveedor (listados que tenemos / `suppliers.products_count`, dato de mayo–junio): p25 0.32, **p50 0.51**, p75
  0.69; el 44 % de los proveedores con dato está por debajo de 0.5.

## 3. Pasos que faltan (propuesta razonada)

Cada paso: problema (con la cifra de §1–§2), diseño en nuestro esquema, coste, riesgo, cómo medirlo con las etiquetas.
Donde la revisión 05 ya lo propone, se dice y se añade lo que miden los datos.

### (a) Contexto por vecindario — `product_context` (propuesta D-280)

- **Problema:** el emparejamiento mira el par aislado; el mismo coseno 0.90 significa «mismo producto» en un vecindario
  vacío (≤ 2 parecidos: 74 %) y «otro de la categoría» en uno denso (> 30: 30 %) (H-311, H-312). El concepto, que debería
  decir «qué es», cubre el 16.7 % y está fragmentado (H-313).
- **Diseño:** tabla `product_context` (migración nueva, versión `ctx-v1`), una fila por listado, la escribe
  `build_product_context` (CPU, lee `candidate_pairs` y `product_concepts`, sin GPU):
  - vecindario: `r10_visual`, `r10_bge`, `n_nb_085`, `n_nb_090` (otros proveedores), `top_nb` (jsonb: pid, coseno, identidad
    de los 10 primeros), k-ocurrencia (research 05 S14);
  - tipo por vecindario: `dominio_ctx` por voto 2-de-3 de vecinos visuales ≥ 0.85 con ficha LLM (dominio correcto 84–86 %) y
    `tipo_ctx` sobre un **vocabulario grueso** de tipos (canonizar los 5,191 `tipo_objeto` a unos cientos, `canonicalize_concepts`
    a umbral bajo por dominio), con `ctx_source` (`LLM` / `VISUAL_KNN` / `TITLE_KNN`) y `ctx_conf`;
  - por par, en `enrich_candidate_pairs`: `mutual_rank`, `gap`, `csls`, `snn`, `same_sup_close`, `same_dominio_ctx`.
  Consumidores: features `psf-v2` del scorer (junto a D-251), prioridad de la cola del juez (D-253), y una regla opcional de
  `bands-v3` «sobresale del fondo» (visual ≥ 0.85 y gap ≥ 0.15: 31/33 en las etiquetas; o rango mutuo 1: 31/37) que **solo** sube el
  par a la cabeza de la cola del verificador, no lo acepta.
- **Coste:** medio día de código; cálculo < 10 min en CPU (una pasada sobre `candidate_pairs`); una migración.
- **Riesgo:** ganancia pequeña fuera de muestra (b03: 0.822 → 0.824 sobre visual + título, H-312); `same_dominio` ya se
  quitó del scorer por cobertura no aleatoria (H-165): usar `dominio_ctx` (cobertura casi total) y no la ficha LLM; las
  señales de densidad dependen del tamaño del catálogo (hay que recalcularlas en cada rebuild de pares).
- **Medir:** AUC en `b03` entrenando con b01–b02 (hoy 0.797 visual / 0.827 `ps2`); precisión de ACCEPT ≥ 95 % con recobrado
  ≥ 50 % en la cola `winners`; LOO de `dominio_ctx`/`tipo_ctx` frente a las fichas LLM (tipo ≥ 70 % con cobertura ≥ 50 %).

### (b) Bloqueo / canopies por concepto + dominio antes del kNN — **no** (propuesta D-281: k adaptativo en su lugar)

- **Problema que querría resolver:** menos pares y menos «parecidos de otra categoría». Pero los datos van en contra: el
  41 % de los positivos con ficha tiene otra `concept_key` y el 9 % otro dominio (H-313); la regla de la casa es recobrado
  primero (H-018). Un bloqueo por concepto perdería duplicados reales para ahorrar pares que las bandas ya rechazan barato
  (`LOW_SIGNAL` 2.2 M).
- **Diseño alternativo:** el problema real del kNN es el tope fijo: el 4.4 % de los listados tiene más de 50 parecidos ≥ 0.90
  (H-315). `build_candidate_pairs --k-visual-adaptive`: si el 50.º vecino de otro proveedor tiene coseno ≥ 0.88, ampliar la
  lista hasta 200 mientras el coseno siga ≥ 0.88. El dominio entra como **feature** (`same_dominio_ctx`), nunca como filtro.
- **Coste:** CPU; el rebuild de pares (18 min y 6.6 GB a 145k, H-276) más ≈ 1–2 M pares (≈ 13,900 listados × ≤ 150).
- **Riesgo:** más memoria y más pares GRAY en categorías densas (relojes, perfumes); no correr con el vectorizador (H-274).
- **Medir:** positivos etiquetados recuperados (hoy faltan 2/199); pares GRAY nuevos que tocan candidatos y cuántos
  candidatos cambian.

### (c) Re-ranking / verificación de la zona gris de los candidatos (propuesta D-282)

- **Problema:** 140,696 pares GRAY tocan candidatos; `p_same` está subconfiado (H-243) y en la cabeza de la lista los
  duplicados perdidos no son vecinos visuales (53 % con visual < 0.85, H-314). El juez local no discrimina en esa zona
  (qwen3 `pj-v1` extremadamente conservador, H-092; qwen2.5vl 0 % «mismo» en 0.80–0.95, H-097).
- **Diseño, por capas de coste:**
  1. **Verificación de la cabeza con el anotador Claude** (la fuente de verdad que ya tenemos): antes de cada exportación del
     tester, un lote `verif-<build>` con, para cada uno de los N primeros entregables, (i) sus vecinos pendientes de otra
     identidad de **cualquier** banda (hasta 5, por `p_same` × identidades nuevas) y (ii) 3–5 vecinos de **texto**
     (bge ≥ 0.80 o `title_core`/palabras informativas iguales) de otra identidad sin vecino visual fuerte, para cazar el
     duplicado con otra foto. Mismo circuito que `b01`–`b03` (`export_review_pairs.py` → anotadores → `import_claude_labels.py`),
     con una cola nueva `verif`. Resultado: `verification_status` y `verification_basis = 'claude'` en la tarjeta.
  2. **Juez local calibrado** (research 05 P3/D-252: P(SAME) por logprobs, doble orden) para el resto de la zona gris de
     candidatos, ordenado por valor de consulta (D-253).
  3. **Cross-encoder** (research 05 P5) como feature de `ps3` para los pares sin foto.
- **Coste:** capa 1: top-200 → ≈ 1,000–1,600 pares; `b03` (300 pares, 6 anotadores) se exportó a las 21:55 y se importó a
  las 22:03 (cronología), así que ≈ 30–60 min de reloj; sin GPU. Capa 2: 1–2 h de GPU por lote de ≈ 400 pares. Capa 3: ver research 05.
- **Riesgo:** circularidad (Claude verifica con el mismo criterio con que se mide; el acuerdo con el tester es la prueba
  externa, D-194); coste de tokens; la cola de texto puede traer muchos DIFFERENT.
- **Medir:** tasa de candidatos del top-N con un duplicado confirmado que los lleve a ≥ 3 identidades (hoy: 0/122 en b03,
  pero sin buscar por texto) y con ≥ 1 duplicado (hoy 29 %); precisión de las etiquetas frente al tester.

### (d) Cierre transitivo controlado y detección de puentes (propuesta D-284)

- **Problema:** 70.2 % de las aristas ACCEPT sin fusionar y una componente de 13,612 listados que forma `VISUAL_TITLE`
  (H-318); `VISUAL_TITLE` acierta 5/10 en la muestra (H-242).
- **Diseño:** dos pasos en `clustering_v2`: (1) *must-link* por cierre transitivo **solo** con aristas de alta precisión
  (`VISUAL_HIGH` 28/29, `PHASH` sin fotos marcador, `TITLE_EXACT` con guardas, `SCORER_ACCEPT`, HUMAN/CLAUDE/juez SAME) y
  corte de puentes (`networkx.bridges` / articulación) cuando el puente es la única unión entre dos grupos densos;
  (2) average-linkage donde los pares **GRAY cuentan como desconocidos** (fuera de la media, con un mínimo de evidencia
  observada) en vez de 0, y `VISUAL_TITLE` solo como arista débil. A medio plazo, el *correlation clustering* sobre log-odds
  de research 05 P6.
- **Coste:** 1 día; CPU, minutos (`--dry-run --no-labels`).
- **Riesgo:** sobre-fusión (el error barato para ganadores, pero ensucia familias y la pureza de 0.777).
- **Medir:** co-agrupación sin etiquetas frente a las etiquetas (método `builds-lab`): recobrado ≥ 40 % con precisión ≥ 95 %
  (hoy 23–33 % con 88.6–95.7 %, D-183); candidatos que salen (≤ 133).

### (e) Colapso de variantes del mismo proveedor antes de contar — ya está; faltan dos piezas

- **Hecho:** paso de variantes D-063 (7,467 membresías `SAME_SUPPLIER` en `cv2.5`), guarda de códigos de modelo entre
  variantes (H-245), identidades `sg-v1` (1,079 clústeres con menos identidades que cuentas).
- **Falta:** (1) `sg-v2` con Fellegi–Sunter (research 05 P7, D-255); (2) cuentas del mismo importador que se copian el
  catálogo: medir por pares de identidades la fracción de catálogo con `VISUAL_HIGH`/`PHASH` entre ellas y llevar las de
  solape alto + misma bodega/ciudad a la cola de revisión de identidades (no fusionarlas solas: dos negocios que revenden al
  mismo importador sí compiten). El orquestador ya vio «catálogos espejo» en `b03` (cronología 22:03); sin cifra propia en
  esta auditoría (no medido).

### (f) Verificación externa automática de candidatos (parte de D-285)

- **Problema:** la búsqueda simple de Dropi es por frase casi exacta (0–4 tarjetas, H-215); la foto cubre ≈ 44 % (H-280).
- **Diseño:** en vez de buscar por título, **completar la cobertura donde importa**: para los N primeros entregables, recorrer
  el catálogo completo (`v4/index` con `supplier_id`, H-211) de las identidades que venden sus vecinos visuales y de texto
  (los proveedores con más probabilidad de tener el mismo producto), cargar esos listados, puntuarlos contra el candidato
  (SigLIP + título) y registrar el resultado en una tabla `external_probes` (candidato, proveedor, listados vistos, total,
  mejor coincidencia). La búsqueda por palabras informativas (no por frase) queda como comprobación puntual.
- **Coste:** ≈ 7 s por página a ritmo humano; top-100 × ≈ 10 proveedores × 1–5 páginas ≈ 1–2 h; toca DropTools (lo decide el
  dueño: el clasificador de permisos ya denegó cambios del modo `deep`, cronología 09:05).
- **Riesgo:** límites de tasa (H-210); proveedores con catálogos grandes.
- **Medir:** proveedores nuevos encontrados por candidato del top-100 y acuerdo con el veredicto del tester.

### (g) Negativos por catálogo de proveedor y copiadores de catálogo

- **Medido:** «dos listados del mismo proveedor casi nunca son el mismo producto» ya se usa como negativo de entrenamiento
  (`labels.py`, negativas del mismo proveedor con categorías disjuntas). La restricción **uno-a-uno** (si el proveedor del
  vecino tiene varios listados cerca, a lo sumo uno es el match) aparece en 3,681 de 24,964 combinaciones (listado candidato,
  identidad vecina) con visual ≥ 0.85, pero separa poco en las etiquetas (54.3 % frente a 36.6–43.9 %, H-312).
- **Propuesta:** solo como feature (`same_sup_close`) y como regla de la cola del verificador (mostrar el mejor listado de cada
  proveedor, no todos). Copiadores de catálogo: ver (e).

### (h) Estimador de cobertura π para corregir P(S ≤ 2) (parte de D-285)

- **Problema:** con π = 1 el build dice P(S ≤ 2) = 0.9994 a los mejores; con π medido (≈ 0.44) la lista baja de 53,057 a
  ≈ 46,000 (cota superior) y con π ≤ 0.35 desaparece entera (H-319).
- **Diseño:** research 05 P4/D-254 (captura–recaptura por pasada y π por proveedor) más: (1) `score_winners_v2 --pi` con el π̂
  de cada build entregable y la curva de §2.7 en la evidencia; (2) no entregar una lista con π̂ < 0.45 sin avisar de que está
  en el borde de la FDR; (3) π **local**: la cobertura de los proveedores del vecindario del candidato (paso f), que es la que
  importa para ese producto; (4) prior por dominio (`dominio_ctx`) en vez de global (winners-v2 §9.4): un producto de una
  categoría popular tiene más proveedores de los que dice el prior del catálogo.
- **Coste:** (1)–(2) minutos; (3) depende de (f); (4) medio día.
- **Riesgo:** π mal estimado con el orden «aleatorio» con reemplazo (H-217); `products_count` desactualizado.
- **Medir:** tras la segunda pasada `deep`, N̂ estable ± 2 % (E6 de research 05); candidatos y top-100 con π̂.

### (i) Añadido: `PRICE_GAP` consciente de paquetes y fotos marcador (propuesta D-283)

- **Problema:** `PRICE_GAP` rechaza 632,851 pares; entre los vecinos ≥ 0.90 de candidatos, 1,312 pares, el 27 % con señal de
  paquete o mayoreo y 149 con cociente ≈ 10 (cero de más); en la revisión visual, 8 de 13 decididos son el mismo producto
  (paquetes). Las etiquetas que avalan la regla (32/32) tienen visual < 0.90: ningún par etiquetado de `PRICE_GAP` supera
  0.90 (H-317). Además, 240 entregables tienen de foto principal un marcador («PRODUCTO PRIVADO», «imagen no disponible»,
  logos) que la compuerta `sin_foto` no ve, y esos marcadores fabrican vecinos ≥ 0.95 y aristas `PHASH` falsas.
- **Diseño:** en `bands.py`, `PRICE_GAP` no se aplica (el par queda GRAY, motivo `GRAY_PACK_PRICE`) si visual ≥ 0.93 y
  (a) alguno de los títulos tiene cantidad/paquete (`title_signals.quantity`, «docena», «x mayor», «caja», «paq», «N unid»)
  o (b) el cociente de precios está en 10 ± 15 % (error de un cero); el precio se compara por unidad cuando la cantidad es
  conocida. En ranking-v2, `generic_main_image_products` se añade a la regla `sin_foto`, y `PHASH`/`VISUAL_HIGH` no aceptan
  si alguna de las dos fotos es marcador.
- **Coste:** 2–3 h de código y tests; CPU.
- **Riesgo:** reabrir pares de réplica frente a original (3 de 20 en la revisión): quedan GRAY, no ACCEPT.
- **Medir:** lote de 100 pares `PRICE_GAP` con visual ≥ 0.90 etiquetados; éxito si ≥ 30 % son SAME/VARIANT y ningún falso
  ACCEPT nuevo; entregables que dejan de serlo.

## 4. Plan de experimentos priorizado (esta noche y mañana)

Recursos: GPU RTX 4060 8 GB compartida (el vectorizador del orquestador la usa ahora y pierde memoria, H-218), Ollama
(gemma3:4b, qwen3:8b, qwen2.5vl:7b), 15.6 GB de RAM con Docker reteniendo ≈ 12 GB (H-274; a las 22:30 quedaban 2–6 GB de
memoria comprometida libre), etiquetas CLAUDE b01–b03 (900, 199 positivas) con `b03` como prueba. Ramas `exp/*`; nada se
publica; builds en `--dry-run` o de laboratorio.

| orden | experimento | recurso · coste | criterio de éxito numérico | rama · quién | se relaciona con |
|---:|---|---|---|---|---|
| 1 | **X1 · Verificación de la cabeza con Claude:** lote `verif-cv2.5` para el top-200 entregables: vecinos pendientes de otra identidad (cualquier banda, ≤ 5 por candidato) + 3–5 vecinos de texto sin gemelo visual | sin GPU; ≈ 1,000–1,600 pares, 6 anotadores ≈ 30–60 min (b03: 300 pares, ≈ 8 min entre exportación e importación según la cronología) | medir la tasa de candidatos del top-200 con ≥ 1 duplicado y con ≥ 3 identidades (Wilson); éxito operativo: la lista del tester sale con esos retirados y la tasa de ≥ 3 identidades del top-100 ≤ 5 % | `exp/verif-cabeza` · agente-etiquetas / orquestador | (c), D-282 |
| 2 | **X2 · `PRICE_GAP` con paquetes + marcadores:** regla nueva en `bands-v2vt-pk` y compuerta de foto; lote de 100 pares `PRICE_GAP` con visual ≥ 0.90 | CPU · 3 h + 100 pares de anotación (≈ 20 min) | ≥ 30 % de los 100 son SAME/VARIANT; 0 falsos ACCEPT nuevos (la regla solo manda a GRAY); informar entregables que cambian | `exp/price-gap-paquetes` · agente-calibracion | (i), D-283 |
| 3 | **X3 · `psf-v2` con vecindario:** añadir `mutual_rank`, `r10`, `gap`, `snn`, `n_nb_085`, `same_sup_close`, `dominio_ctx` a las features de research 05 E2 (rama `exp/fusion-psf2`, ya abierta) y reentrenar `ps3` | CPU ≈ 1–2 h (correr solo, H-279) | AUC en `b03` (entrenado con b01–b02) ≥ 0.85 (hoy `ps2` 0.827); en la cola `winners`, precisión de ACCEPT ≥ 95 % con recobrado ≥ 50 % (hoy `bands-v2` + `ps2`: 96.4 % / 28.4 %) | `exp/fusion-psf2` · agente de esa rama | (a), D-280, D-251 |
| 4 | **X4 · Juez calibrado** (research 05 E3) sobre 200 pares etiquetados estratificados por banda, más el mismo lote con qwen2.5vl en 50 pares de visual 0.85–0.953 | GPU ≈ 1.5 h en la primera ventana libre | AUC de P(SAME) ≥ 0.85 en visual [0.78, 0.953) y sensibilidad ≥ 0.6 con precisión ≥ 0.9; si no, el juez local no verifica candidatos y queda solo X1 | rama del orquestador | (c), D-252 |
| 5 | **X5 · π medido** tras la pasada `deep`: captura–recaptura (research 05 E6) y `auditoria2_cobertura.py --pis <π̂>` | CPU ≈ 10 min por π | informar candidatos y top-100 con π̂; umbral de entrega: π̂ ≥ 0.45 (borde de la FDR en 0.35–0.40) | esta rama o el orquestador | (h), D-285 |
| 6 | **X6 · Cierre controlado:** build de laboratorio `--dry-run --no-labels` con *must-link* de alta precisión, puentes cortados y GRAY como desconocido | CPU ≈ 1 h de código + 10 min | co-agrupación: recobrado ≥ 40 % con precisión ≥ 95 % sobre las etiquetas (hoy 23–33 %); ≤ 133 candidatos afectados | `exp/cierre-controlado` · agente-cluster | (d), D-284 |
| 7 | **X7 · k adaptativo** en el carril visual | CPU ≈ 30 min + rebuild de pares (≈ 20 min, 7 GB; con el vectorizador parado) | recuperar los 2 positivos perdidos sin más de +25 % de pares; contar pares GRAY nuevos en candidatos | `exp/k-adaptativo` · agente-recuperacion | (b), D-281 |
| 8 | **X8 · Tipo por vecindario:** vocabulario grueso de `tipo_objeto` y voto 2-de-3 | CPU + bge ≈ 1 h | LOO: tipo ≥ 70 % con cobertura ≥ 50 % de las fichas LLM (hoy tipo exacto 30–42 %) | `exp/contexto-vecindario` | (a), D-280 |

Orden: X1 y X2 primero (actúan sobre la lista que ve el tester y no necesitan GPU); X3 en CPU en cuanto haya memoria; X4 en
la primera ventana de GPU; X5 al terminar la pasada; X6–X8 mañana.

## 5. Qué no se hizo y límites

- **Nada se escribió en la BD**: las etiquetas visuales de §2.6 viven en un CSV, no en `pair_labels`. Si el orquestador
  quiere usarlas, que pasen por el circuito de anotación (protocolo y QC de D-182).
- **Sin GPU**: no se probó el juez ni el cross-encoder; las cifras del juez son las de H-092…H-097.
- **`score_winners_v2 --dry-run --pi`** no se corrió (≈ 5.7 GB con la memoria comprometida al límite); la curva de π es un
  recálculo con las funciones del módulo y las unidades guardadas (cota superior para 3,744 candidatos con > 10 unidades).
- La tasa por banda de `gray` mezcla pares de la noche (26k) y de `cv2.5` (145k); en `b03` sola las tasas son algo mayores
  (0.85–0.90: 32 % frente a 15 % en b01–b02). El «falsos esperados» de §2.4 usa las tasas mezcladas y solo vecinos ≥ 0.85.
- Las señales de vecindario se calcularon con los pares actuales para etiquetas hechas sobre otro catálogo (b01–b02).
- `products_count` de `suppliers` es de un enriquecimiento de mayo–junio: orden de magnitud.
- (e) copiadores de catálogo y la precisión de `sg-v1` por nombre: no medidos aquí (H-253 sigue abierta).

## 6. Comandos, en orden (hora local)

```bash
# worktree y rango de IDs (21:5x)
git -C market-saturation-engine worktree add -b docs/auditoria-pipeline-2 ../mse-wt-arq desarrollo
cp market-saturation-engine/.env ../mse-wt-arq/.env
# análisis (solo lectura; salidas en docs/evidencia/auditoria-pipeline-2/)
py scripts/analysis/auditoria2_vecinos.py                      # 22:44, 36 s  -> vecinos-etiquetas.md/.json, vecinos-etiquetas-pares.csv
py scripts/analysis/auditoria2_concepto.py                     # 22:07, 27 s  -> concepto-vecindario.md/.json
py scripts/analysis/auditoria2_flujo.py                        # 22:11, 93 s  -> flujo-cv2.5.md/.json (SQL dentro)
py scripts/analysis/auditoria2_extraer_vecinos_candidatos.py --out <scratchpad>/vecinos_cand.csv   # 22:06, 189 s, 42,398 filas
py scripts/analysis/auditoria2_candidatos.py --neighbours <scratchpad>/vecinos_cand.csv            # 22:41, 20 s -> candidatos-vecinos.md/.json, ejemplos-vecinos.csv, candidatos-riesgo.csv.gz
py scripts/analysis/auditoria2_grafo.py                        # 22:44, 21 s  -> grafo-accept.md/.json
py scripts/analysis/auditoria2_cobertura.py                    # 22:40, ≈ 10 min -> cobertura-pi.md/.json
py scripts/analysis/auditoria2_cobertura.py --pis 0.4,0.35 --name cobertura-pi-borde                # 22:50
# prior de S (§1): stats.Prior(r, mu).pmf(400)
#   pi=1.0  r=0.15978 mu=0.30417 P(S=1)=0.8434 P(S<=2)=0.9317
#   pi=0.45 r=0.122   mu=0.493   P(S=1)=0.8209 P(S<=2)=0.9012
```

SQL principal de §2.4 (vecinos fuertes de candidatos; `auditoria2_extraer_vecinos_candidatos.py`):

```sql
WITH cand AS (SELECT w.cluster_id FROM winners_v2 w WHERE w.build_version = 'cv2.5' AND w.is_candidate),
mem AS (SELECT m.product_id, m.cluster_id FROM cluster_membership_v2 m JOIN cand USING (cluster_id)
        WHERE m.level = 'PRODUCT' AND m.build_version = 'cv2.5'),
e AS (
  SELECT mem.cluster_id, mem.product_id me, d.pid_b other, d.pid_a, d.pid_b, d.band, d.band_initial, d.reason,
         d.band_source, d.p_same, d.veto
  FROM pair_decisions d JOIN mem ON mem.product_id = d.pid_a
  WHERE d.build_version = 'cv2.5' AND NOT d.same_supplier
  UNION ALL
  SELECT mem.cluster_id, mem.product_id, d.pid_a, d.pid_a, d.pid_b, d.band, d.band_initial, d.reason,
         d.band_source, d.p_same, d.veto
  FROM pair_decisions d JOIN mem ON mem.product_id = d.pid_b
  WHERE d.build_version = 'cv2.5' AND NOT d.same_supplier)
SELECT e.*, cp.visual_cos, cp.title_cos_bge, cp.price_ratio, mo.cluster_id AS other_cluster,
       COALESCE(gm.group_id, pm.supplier_id) AS me_identity, COALESCE(go.group_id, po.supplier_id) AS other_identity
FROM e
JOIN candidate_pairs cp ON cp.pid_a = e.pid_a AND cp.pid_b = e.pid_b AND cp.visual_cos >= 0.85
JOIN products pm ON pm.product_id = e.me
JOIN products po ON po.product_id = e.other
LEFT JOIN supplier_groups gm ON gm.supplier_id = pm.supplier_id AND gm.version = 'sg-v1'
LEFT JOIN supplier_groups go ON go.supplier_id = po.supplier_id AND go.version = 'sg-v1'
LEFT JOIN cluster_membership_v2 mo ON mo.product_id = e.other AND mo.level = 'PRODUCT' AND mo.build_version = 'cv2.5';
```

El resto del SQL está en cada informe de [`auditoria-pipeline-2/`](auditoria-pipeline-2/) y en los scripts. La
bitácora: H-310…H-319 en [`hallazgos.md`](../bitacora/hallazgos.md), D-280…D-286 (propuestas) en
[`decisiones.md`](../bitacora/decisiones.md), filas en [`cronologia.md`](../bitacora/cronologia.md).
