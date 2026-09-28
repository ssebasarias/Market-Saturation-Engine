# Sobre-partición de `cv2.8`: medida, causa y corrección (D-472 (d)) · 2026-09-28

- Actor: agente-fusion (Claude Opus 5.5), rama `feat/sobreparticion` (worktree `../mse-wt-fusion`, base
  `desarrollo@efef532`). BD `mse_dev` **solo lectura** (`scripts/db.py` = la conexión de `sql_ro.py` con
  `set_session(readonly=True)`; todas las transacciones terminan en `rollback`). Del 2026-09-28 08:25 al 10:05 (hora de
  Bogotá).
- Build medido: **`cv2.8`** (corte T = 2026-09-28 05:40 −05, `bands-v4pg`, `ps2`, `sg-v2`, pares `rv2.3`); sus ganadores
  aún no estaban puntuados (paso 3.8 en curso), así que los estratos de entregables salen de **`cv2.7`** (la lista que vio
  el dueño) y se miden en su clúster de `cv2.8` (el del listado representativo).
- Memoria: kNN en PostgreSQL, una consulta a la vez (1–2 s; 30–90 s mientras corría el paso 3.8 del refresco); ningún
  proceso de Python pasó de ≈ 200 MB. GPU y Ollama sin tocar (no hizo falta el juez visual).
- Scripts en [`sobreparticion/scripts/`](sobreparticion/scripts/); datos en [`sobreparticion/`](sobreparticion/). Tablas
  generadas por `a1_analisis.py`, `a3_correccion.py`, `a4_acuerdo.py`, `e1_efecto_attach.py`, `t1…t3_marca*.py`. El
  cribado (juicio con la hoja de cada clúster) es mío y se dice como tal; el detalle es de 7 anotadores Opus ciegos.

## Resumen para el dueño

1. **Tenías razón: el catálogo está muy partido.** En una muestra al azar de clústeres PRODUCT de `cv2.8`, **el 44 %
   (IC 95 % 34–54 %) tiene el mismo artículo (SAME o VARIANT) en otro clúster de otro proveedor** entre sus 5 vecinos por
   foto y 5 por título; solo SAME, 38 % (28–48 %). Si se unieran, quedarían ≈ **101,500 grupos en vez de 142,465
   clústeres (−29 %; IC 91,800–111,200)**. Es una cota: solo se miraron 10 vecinos por listado.
2. En los **entregables** (la lista que ves) es menor: 3 de 15 en el top-100 de `cv2.7` y 3 de 14 en la cola (≈ 20 %),
   en línea con la auditoría de recobrado (32 %, IC 13–51 %; H-480). La partición grave está en productos con muchos
   vendedores (clústeres de ≥ 3 proveedores: 73 % partidos), que ya no salen como «hasta 2».
3. **Por qué:** en 48 % de los casos la copia está en la **zona gris** sin decidir (el juez no llega; el modelo de pares
   `ps2` le da una probabilidad baja), en 33 % el sistema **ya la había aceptado pero no la unió** (el agrupamiento por
   enlace promedio exige aristas con casi todos los miembros del otro clúster; hasta etiquetas humanas «SAME» quedaron sin
   unir), en 14 % la regla `LOW_SIGNAL` la rechazó y solo en 3 % la recuperación ni la encontró.
4. **Corrección propuesta para `cv2.9` (`--bands bands-v5`, D-511):** después del agrupamiento, un clúster de 1–2 listados
   se une al clúster mayor al que apuntan sus aceptaciones fuertes (foto casi igual, pHash, título exacto, modelo `ps2`,
   juez, etiqueta). Acierta 17 de 21 pares (81 %, IC 60–92 %; 9/10 en los estratos que no usé para diseñarla). En
   `cv2.8` uniría 9,743 clústeres (142,465 → 132,722) y 9,773 clústeres de ≤ 2 proveedores pasarían a ≥ 3. En tu lista
   cambia poco: 43 de los 22,710 entregables de `cv2.7`.
5. **Lo que no funciona** (medido, no propuesto): rescatar por puesto los vecinos que `LOW_SIGNAL` rechaza (7.6 % son la
   misma pieza), retener los 3 primeros vecinos visuales que la recuperación descarta (1.6 %), aceptar la «foto casi
   igual y vecino nº 1–3» (76 %) o bajar el umbral del modelo en esa zona (55 %). Tampoco una marca rara compartida
   (Ceelike, H-536): 79–86 % en pares etiquetados, pero ≈ 3 de 11 en la cabeza; sirve para priorizar al juez, no para unir.
6. **El 93 % del reloj no era una probabilidad** sino el parecido del título (la foto estaba en 0.68 y el modelo de pares
   daba < 1 %). El panel ahora dice «parecido de título 93 % · foto 68 %», avisa que no es una probabilidad y muestra
   aparte «prob. mismo producto (ps2) < 1 %» y lo que hizo el build (D-513).

## 1. Pregunta y diseño

¿Qué fracción de los clústeres PRODUCT tiene, entre sus vecinos más cercanos de **otro clúster** y **otra identidad**
`sg-v2`, el mismo artículo? ¿Cuántos grupos habría si se unieran? ¿Qué corrección los une sin unir lo que no es?

- **Muestra** (`p1_muestra.py`, semilla 2026092801): todos los clústeres PRODUCT de `cv2.8` estratificados por tamaño —
  S1 = 1 listado (105,893; n = 60), S2 = ≥ 2 listados de 1 identidad (11,493; 20), S3 = 2 identidades (16,122; 20),
  S4 = ≥ 3 identidades (8,957; 15) — más entregables de `cv2.7`: D1 = 15 al azar del top-100, D2 = 15 al azar de los
  puestos 101–22,710 (con la misma semilla; los S no cambian al añadirlos: `muestra-meta.json`, `muestra.csv`).
- **Vecinos** (`p2_vecinos.py`): por listado consultado (S1/S2 hasta 3 miembros, S3/S4/D solo el representativo), los 5
  más cercanos por centroide SigLIP y los 5 por bge-m3, **dentro del universo de `cv2.8`** (membresía PRODUCT), de otro
  clúster y de otra identidad que el listado consultado. 1,420 pares (clúster, candidato).
- **Señales** (`p3_enriquecer.py`): cosenos recalculados, fila de `candidate_pairs rv2.3` (carriles, puestos), decisión de
  `pair_decisions cv2.8` (banda, motivo, `p_same`) y etiquetas previas (solo 1 par ya etiquetado de 1,420: las 2,658
  etiquetas CLAUDE no cubren esta población).
- **Juicio en dos pasos:**
  1. Cribado (yo): una hoja por clúster (`p4_fotos.py`: fotos del clúster arriba, principal + 1 de galería de cada
     candidato), notas en `notas-cribado.jsonl`; sin marcar = DIFFERENT. Clústeres sin foto o con foto de logo/«PRIVADO»
     no evaluables (6).
  2. Detalle **ciego** (`p6_detalle.py`, protocolo `protocolo-anotador.md`, D-466): 383 pares a 7 anotadores Opus en dos
     lotes, sin señales ni juicio del cribado — todo lo que el cribado marcó SAME/VARIANT/UNSURE, todos los pares de las
     zonas de las correcciones y 70 de control descartados con visual ≥ 0.85. **La etiqueta del detalle manda** sobre la
     del cribado.
- **Acuerdo cribado–detalle** (`acuerdo.json`): 86.2 % binario sobre 340 pares decididos (κ 0.70). El cribado fue laxo con
  VARIANT (de 69, 42 siguieron SAME/VARIANT y 24 pasaron a DIFFERENT) y con UNSURE (24 de 37 a DIFFERENT); de sus 182
  SAME, 19 pasaron a DIFFERENT; de los 70 controles descartados, 69 siguieron DIFFERENT. Las tasas de abajo usan la
  etiqueta final (detalle si existe).

## 2. Tasa de clústeres partidos (Tabla 1, `tablas.md`)

| estrato | población | muestra | evaluables | con copia SAME | IC 95 % | con copia SAME/VARIANT | IC 95 % | + solo UNSURE | clústeres de otra copia por clúster (media) |
|---|---:|---:|---:|---:|---|---:|---|---:|---:|
| S1 · 1 listado | 105,893 | 60 | 55 | 19 (35 %) | 23–48 % | 23 (42 %) | 30–55 % | 26 (47 %) | 0.91 |
| S2 · ≥ 2 listados, 1 identidad | 11,493 | 20 | 20 | 7 (35 %) | 18–57 % | 8 (40 %) | 22–61 % | 9 (45 %) | 1.10 |
| S3 · 2 identidades | 16,122 | 20 | 20 | 9 (45 %) | 26–66 % | 9 (45 %) | 26–66 % | 9 (45 %) | 1.60 |
| S4 · ≥ 3 identidades | 8,957 | 15 | 15 | 10 (67 %) | 42–85 % | 11 (73 %) | 48–89 % | 12 (80 %) | 3.27 |
| D1 · entregables top-100 `cv2.7` | 100 | 15 | 15 | 2 (13 %) | 4–38 % | 3 (20 %) | 7–45 % | 3 (20 %) | 0.27 |
| D2 · entregables 101–22,710 | 22,610 | 15 | 14 | 2 (14 %) | 4–40 % | 3 (21 %) | 8–48 % | 3 (21 %) | 0.57 |

- **Estimación estratificada** (S1–S4, 142,465 clústeres): con copia SAME/VARIANT **44 % (34–54 %)**; solo SAME 38 %
  (28–48 %); contando los que solo tienen UNSURE 49 % (38–59 %).
- **Clústeres si se unieran:** Σ población × media de 1/(1 + nº de otros clústeres con copia) = **101,502** (IC 91,781–
  111,223) con SAME/VARIANT; 108,209 (99,125–117,292) solo SAME. Es una **cota superior** del número de grupos (se
  miraron 10 vecinos por listado; S4 tiene de media 3.3 clústeres más del mismo artículo).
- Entregables con copia: D1 633471 (rank 6, bolso impermeable: la copia de la auditoría **ya etiquetada SAME** sigue en
  otro clúster), 648794 (rank 49, combo morral + botín Vélez), 691576 (rank 100, Nike Vomero Roam: el negro, etiquetado
  VARIANT, sigue en otro clúster); D2 736281 (creatina GMN), 701122 (morral Sprayground), 720854 (perfume Whipped
  Pleasure: 6 clústeres más con el mismo frasco).

## 3. Dónde estaban las copias (mecanismo; `resultados.json`)

| mecanismo del par SAME/VARIANT | pares | % |
|---|---:|---:|
| GRAY pendiente (sobre todo `GRAY_VISUAL`) | 103 | 48 % |
| ACCEPT del build, pero en otro clúster | 70 | 33 % |
| REJECT `LOW_SIGNAL` | 30 | 14 % |
| no recuperado por `rv2.3` | 6 | 3 % |
| otros REJECT (`SCORER_REJECT` 2, `PRICE_GAP` 2, `NO_VISUAL_LOW_TITLE` 1, `JUDGE_DIFFERENT` 1) | 6 | 3 % |

Por clúster partido (el mecanismo de su copia «más cercana a entrar»; 57 clústeres): GRAY 27, ACCEPT sin unir 20,
`LOW_SIGNAL` 7, otros 3. En S4, 10 de 11.

- **ACCEPT sin unir** (H-531): el enlace promedio cuenta 0 cada arista ausente, así que un listado aceptado contra 1 de
  los 8 miembros de un clúster queda con enlace 0.88/8 = 0.11 < 0.85. En toda la población: **486,248 de los 653,555
  pares ACCEPT** de `cv2.8` unen clústeres distintos (36,661 clústeres; 12,825 de 1 listado), 175,529 de ellos por
  motivos fuertes (`q_aceptados_sin_unir.sql`, `e1_efecto_attach.py`). Afecta también a las etiquetas: 633471 y 691576
  tienen un par `HUMAN_SAME` (etiqueta CLAUDE) hacia otro clúster de 2 listados y siguen separados.
- **GRAY pendiente:** el modelo de ganadores ya los cuenta como duplicados posibles con q = `p_same` desplazado (+1.74 en
  `cv2.8`), y en promedio está bien calibrado, pero separa poco (Tabla 2, `calibracion-ps2.md`).

### Tabla 2 · `ps2` frente a lo observado en la muestra (pares decididos)

| grupo | pares | observado SAME/VARIANT | `p_same` medio | q con +1.74 |
|---|---:|---:|---:|---:|
| GRAY (todos) | 402 | 25.6 % | 0.081 | 26.0 % |
| GRAY, p < 0.02 | 133 | 12.0 % | 0.010 | 5.3 % |
| GRAY, 0.02 ≤ p < 0.05 | 115 | 20.9 % | 0.033 | 16.3 % |
| GRAY, 0.05 ≤ p < 0.10 | 50 | 40.0 % | 0.068 | 29.3 % |
| GRAY, 0.10 ≤ p < 0.20 | 29 | 24.1 % | 0.160 | 51.8 % |
| GRAY, p ≥ 0.20 | 75 | 48.0 % | 0.260 | 65.2 % |
| REJECT `LOW_SIGNAL` | 463 | 6.5 % | 0.006 | 3.1 % |
| ACCEPT sin unir (todos los motivos) | 102 | 67.6 % | 0.364 | 57.6 % |

(El modelo de ganadores usa `q_accept_unmerged` = 0.5 para las unidades ACCEPT sin unir; lo observado es 68 %.)

## 4. Correcciones medidas (`correccion.json`)

Zonas evaluadas sobre los pares clúster→vecino de la muestra (señales de `rv2.3`, decisión de `cv2.8`). «Ajuste» = S1+S2
(con los que elegí las reglas, cribado de 08:30–09:15); «apartado» = S3, S4, D1, D2 (no vistos al elegir).

| zona / regla | qué haría | todo: SAME-VAR / DIFF (precisión, IC 95 %) | ajuste | apartado |
|---|---|---|---|---|
| **unión (`attach_accepted`, D-511)**: ACCEPT fuerte desde un clúster de 1–2 listados hacia uno mayor | unir los clústeres | **17 / 4 (81 %, 60–92 %)** | 8 / 3 | **9 / 1 (90 %, 60–98 %)** |
| `TOP_VISUAL`: GRAY_VISUAL, visual ≥ 0.93, puesto visual ≤ 3 | ACCEPT | 13 / 4 (76 %, 53–90 %) | 8 / 3 | 5 / 1 |
| región del scorer: GRAY_VISUAL, visual ≥ 0.90, puesto ≤ 5, `p_same` ≥ 0.20 | ACCEPT del scorer | 26 / 21 (55 %, 41–69 %) | 13 / 6 | 13 / 15 |
| D-462: `LOW_SIGNAL` con puesto ≤ 3 en algún carril | a GRAY | 21 / 255 (7.6 %, 5.0–11.4 %) | 9 / 151 | 12 / 104 |
| D-461: vecino visual de puesto ≤ 3 que `rv2.3` no recuperó | recuperarlo | 2 / 126 (1.6 %, 0.4–5.5 %) | 0 / 74 | 2 / 52 |

- **A nivel de clúster** la unión arregla 6 de los 57 clústeres partidos evaluables (10.5 %, IC 4.9–21 %) y elige el
  destino correcto en 6 de 7. Recobra poco porque solo toca el mecanismo «ACCEPT sin unir» de clústeres pequeños; la
  partición mayor (GRAY) necesita un juez o etiquetas.
- Errores de la zona de unión (4): rodillera de 2 correas frente a la de 3 (misma foto de catálogo), jenga de 48 frente a
  54 piezas, difusor con otra rejilla, parche EMS frente a combo facial + parche. Son los errores conocidos de
  `VISUAL_HIGH` (misma foto, otra cantidad o combo; H-391). `VISUAL_TITLE` queda fuera de la unión: 8 de 12 en su zona.
- Con 76 % y 55 %, `TOP_VISUAL` y la región del scorer no llegan a una aceptación automática (D-512); D-461 y D-462
  añadirían cientos de miles de pares a la zona gris con 2–8 % de positivos.

### Efecto de la unión en `cv2.8` (`e1_efecto_attach.py`, sin reconstruir)

| | `max_source_size` 2 (bands-v5) | solo 1 listado |
|---|---:|---:|
| clústeres que se unen | 9,743 (4,615 de 1 listado + 5,128 de 2) | 4,974 |
| clústeres PRODUCT | 142,465 → **132,722** (−6.8 %) | 137,491 |
| clústeres con 1 identidad | 117,386 → 111,791 | — |
| clústeres con ≤ 2 identidades que pasan a ≥ 3 | 9,773 | 5,297 |
| entregables de `cv2.7` cuyo clúster de `cv2.8` pasaría a ≥ 3 | **43 de 22,710** (1 del top-100, 2 del top-1000) | — |

El código es el del build (`agglomerative.attach_accepted_clusters` sobre las decisiones y vetos de `pair_decisions`), así
que la partición PRODUCT coincide con la de un build `bands-v5` salvo desempates por número de etiqueta; familias y
ganadores no se recalculan aquí.

## 5. Caso Ceelike (H-536, encargo del orquestador) y la señal «marca rara compartida»

Pasta dental Ceelike de nanohidroxiapatita, 6 listados en 4 clústeres de `cv2.7` (y de `cv2.8`: 693225, 707459, 711747,
716097). Diagnóstico por par (`scripts/q_ceelike.sql`):

| par | visual | bge | MiniLM | `rv2.3` | `cv2.8` | por qué no se unió |
|---|---:|---:|---:|---|---|---|
| 2030744–2092953 | 0.786 | 0.863 | 0.882 | foto + título | ACCEPT `VISUAL_TITLE` | unidos (707459) |
| 2036460–2092953, 2074881–2092953 | 0.774 / 0.735 | 0.76 / 0.80 | 0.82 / 0.75 | título | REJECT `LOW_SIGNAL` | visual < 0.783 y MiniLM < 0.95 |
| 2099543 («CEELIKE PASTA DE DIENTES») con 2030744 / 2036460 | 0.798 / 0.807 | 0.66 / 0.61 | 0.22 / 0.21 | foto | GRAY `GRAY_VISUAL`, `p_same` 0.010 | el título no se parece; el juez no llega; `ps2` lo deja en 1 % |
| 2099543 con 2074881 / 2092953 | 0.781 / 0.739 | 0.63 / 0.67 | 0.20 / 0.29 | foto / título | REJECT `LOW_SIGNAL` | idem |
| 1935096 («crema dental nanohydroaptatite», mal escrito) con los demás | 0.71–0.79 | 0.50–0.57 | 0.46–0.71 | solo con 2099543 (GRAY, p 0.008) | — | sin marca en el título; bge < 0.65 y visual < 0.78 |
| 2074881 («KIT X2») con 2030744 / 2036460 | 0.876 / 0.956 | — | — | — | SAME_SUPPLIER | mismo proveedor, pack x2: `fused` 0.86 < 0.92 de las variantes |

La unión de bands-v5 **no** lo arregla (no hay ACCEPT fuerte). Una regla «comparten un token raro» sí uniría 3 de los 4:

| conjunto (`t1_marca.py`) | comparten token con df ≤ 10 | + visual ≥ 0.7 | + visual ≥ 0.8 | df ≤ 20 + visual ≥ 0.7 |
|---|---|---|---|---|
| (A) 2,658 etiquetas CLAUDE ya importadas | 32 / 8 (80 %) | 23 / 6 (79 %) | 18 / 3 (86 %) | 34 / 16 (68 %) |
| (B) 383 del detalle de esta medición | 13 / 0 | 7 / 0 | 4 / 0 | 14 / 1 |

- Recobra poco: 32 de 407 positivos de (A) (8 %), 13 de 215 de (B).
- **Volumen en `cv2.8`** (`t2_marca_poblacion.py`, df 2–10 sobre el universo del build): 76,419 pares de distinto
  proveedor y clúster comparten un token raro; 50,139 ni siquiera están en `candidate_pairs`; 12,444 son GRAY/REJECT con
  visual ≥ 0.7 (10,258 clústeres). A 80 % se unirían ≈ 2,500 pares equivocados.
- **En la cabeza de `cv2.7`** (`t3_marca_cabeza.py`, top-300): 61 entregables comparten un token raro con otro clúster de
  otra identidad, 11 con visual ≥ 0.7; por el título (sin mirar fotos) solo ≈ 3 parecen el mismo artículo (reposabrazos,
  Nike Vomero Roam, tenis Loney Ferrari); los demás son la marca en otro producto («Kairos» reloj y repisa, Faber colores
  y plumones, Revlon plancha y secador). **No verificado con fotos.**
- Conclusión (D-514): señal útil para **ordenar al juez y la cola de verificación**, no para unir.

## 6. Etiqueta del panel (D-513, commit `c1d9174`)

`views/v2/evidence.outside_candidates` devolvía `strength` = max(visual, visual máx. por imagen, MiniLM, bge) y el panel
lo pintaba como «93 %» con el tooltip «similitud más fuerte». Ahora la API parte `visual_sim` / `title_sim`, dice cuál
manda (`strength_kind`) y trae la decisión del build del clúster (`pair_decisions`: banda, motivo, `p_same`, versión del
scorer, fuente). Comprobado con el cliente de pruebas de Django sobre la BD real, clúster 473323 (reloj Kairos, `cv2.7`):

| vecino | antes | ahora (API) |
|---|---|---|
| 2013187 «Reloj Pulso Acero TPW» | 93 % | título 0.925, foto 0.682; REJECT `HUMAN_DIFFERENT`, `p_same` 0.00055 (`ps2`) |
| 577121 «8391 RELOJ HOMBRE CURREN PULSO ACERO» | 91 % | título 0.907, foto 0.548; REJECT `LOW_SIGNAL`, `p_same` 0.000016 |
| 2227647 «Reloj Geneva + Pulcera Acero» | 89 % | título 0.893, foto 0.612; sin fila en `pair_decisions` del build |

El panel muestra «parecido de título 93 % · foto 68 %», la nota «El porcentaje es cuánto se parecen la foto o el título,
no la probabilidad de que sea el mismo producto…», «el build los separó (etiqueta)» y «prob. mismo producto (ps2) < 1 %».
Textos en `frontend/src/views/v2/outsideCandidate.js` (3 tests de `node --test`); `npm run build` en verde. No se hizo
captura del navegador (no se levantaron servidores: memoria comprometida ≈ 51 GB).

## 7. Código de la rama

| commit | qué |
|---|---|
| `c1d9174` | fix(ui): panel «parecido de foto/título», `decision` con `p_same` aparte (D-513) |
| `6718348` | feat(retrieval): `--visual-keep-top` / `--title-keep-top` (D-461, D-510), apagados por defecto |
| `4101bbc` | feat(clustering): `bands-v5` = `bands-v4pg` + `attach_accepted` (D-511); opciones de laboratorio `top_visual_accept` y `scorer_region_accept` apagadas (D-512); `rank_visual` en `PairTable` |

**Flag para `cv2.9`:** `py manage.py build_clusters_v2 --build cv2.9 --bands bands-v5 --scorer-version ps2
--supplier-identity sg-v2 --created-before <T> --pairs-build <rv2.x>` (el resto como `cv2.8`). `bands-v5` clasifica los
pares igual que `bands-v4pg` (test); solo cambia la partición. El resumen trae `clusters.partition.n_attached_accepted`.

## 8. Limitaciones

- n = 15–60 por estrato: IC anchos. La cifra global la domina S1 (74 % del peso).
- 10 vecinos por listado (y solo el representativo en S3/S4/D): las copias fuera de ese radio no cuentan; el número de
  grupos es una cota superior.
- Un solo cribador (yo) para descartar; el detalle ciego cubre todo lo marcado y 70 controles (69 confirmados). Los
  VARIANT de la muestra son los más discutibles (color de tenis, pack con regalo, kit x2).
- Entregables de `cv2.7` medidos en la partición de `cv2.8` (los ganadores de `cv2.8` no existían aún).
- La precisión de la unión se mide por par; a nivel de clúster hay 7 casos.

## 9. Archivos y reproducción

[`sobreparticion/`](sobreparticion/): `muestra.csv`, `muestra-meta.json`, `pares.csv` (1,420 pares con señales, decisión,
etiqueta y fuente), `clusteres.json`, `notas-cribado.jsonl`, `detalle1-por-que.json`, `detalle2-por-que.json`,
`resultados.json`, `tablas.md`, `correccion.json`, `acuerdo.json`, `calibracion-ps2.md`, `efecto_attach_src{1,2}.json`,
`marca-precision.json`, `marca-poblacion-cv2.8.json`, `marca-cabeza-cv2.7.json`, **`pares-juzgados.csv`** (383 pares del
detalle ciego, formato de `import_claude_labels.py`, `origin` = `sobreparticion:<motivo>`; `parse_labels_csv` los lee sin
rechazos; **no importados**).

```bash
W=<carpeta de trabajo>; S=docs/evidencia/sobreparticion/scripts
py $S/p1_muestra.py $W [--winners-build cv2.7]    # muestra (semilla 2026092801)
py $S/p2_vecinos.py $W                            # kNN foto/título, una consulta a la vez
py $S/p3_enriquecer.py $W; py $S/p4_fotos.py $W   # señales; hojas de cribado (fotos en raw_data/label_cache)
py $S/p6_detalle.py $W $W/detalle1/pairs.json     # lote ciego para anotador-pares
py $S/a1_analisis.py $W $W/out; py $S/a3_correccion.py $W $W/out --reglas attach; py $S/a4_acuerdo.py $W $W/out <csv>
py $S/e1_efecto_attach.py <out.json> [--max-source 1|2] [--winners-build cv2.7]
py $S/t1_marca.py $W <out>; py $S/t2_marca_poblacion.py <out>; py $S/t3_marca_cabeza.py <out> --top 300
py scripts/import_claude_labels.py docs/evidencia/sobreparticion/pares-juzgados.csv --labeled-by claude-opus-5.5 --dry-run
```

Hallazgos H-530…H-534 y decisiones D-510…D-514 en `docs/bitacora/`.
