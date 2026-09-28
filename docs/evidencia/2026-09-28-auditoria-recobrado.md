# Auditoría de recobrado: copias no emparejadas de los ganadores de `cv2.7` · 2026-09-28

- Actor: agente-recobrado (Claude Opus 5.5), rama `desarrollo` (base `cebdbd1`), BD `mse_dev` **solo lectura**
  (`db.py` = la conexión de `sql_ro.py` con `set_session(readonly=True)`; todas las transacciones terminan en
  `rollback`). Del 2026-09-27 23:47 al 2026-09-28 00:30 (hora de Bogotá).
- Nada de código de producción. Scripts de la auditoría en [`auditoria-recobrado/scripts/`](auditoria-recobrado/scripts/);
  tablas generadas por `s9_tablas.py` ([`tablas.md`](auditoria-recobrado/tablas.md)); el juicio visual y las notas
  del cribado son míos y se dicen como tales.
- Memoria comprometida al empezar: 47.9 GB (< 50 GB). Carga propia: consultas kNN de una en una en PostgreSQL y
  ≈ 1,800 fotos reducidas a 512 px en el scratchpad; ningún proceso de Python pasó de unos cientos de MB.

## Resumen

1. **11 de los 60 ganadores muestreados (18 %) tienen en otra identidad `sg-v1` el mismo artículo (SAME o VARIANT)
   sin emparejar**: top-20 3/20 (15 %, IC 95 % Wilson 5–36 %), puestos 21–2,000 1/20 (5 %, 1–24 %), resto 7/20
   (35 %, 18–57 %). Estimación estratificada para los 22,710 entregables: **≈ 32 % (IC 13–51 %)**; 28 % (9–46 %)
   contando solo copias cargadas antes del corte T del build. Si los 4 ganadores que solo tienen pares UNSURE fueran
   copias, subiría a 15 / 20 / 40 %.
2. Las copias sobran para romper el «≤ 2 proveedores» en 4 de 60 (k real ≥ 3: ranks 6, 12994, 20876 y 21276); el
   caso extremo, «maleta parlante» (rank 20876, k = 1 en `cv2.7`), lo venden al menos 10 identidades más (8 antes del corte).
3. **Causa**: la foto de la copia es otra (fondo, banner, fotos de uso), así que el coseno SigLIP de centroides de las
   copias (mediana 0.738, solo 3/25 ≥ 0.78) no se distingue del de los vecinos que son otro producto (mediana 0.725).
   De los 22 pares perdidos que ya estaban cargados antes del corte, 12 nunca se recuperaron (piso visual 0.78 de `rv2`,
   o sin embedding visual y bge < 0.65), 8 se recuperaron por título y los rechazó `LOW_SIGNAL` (visual < 0.783 y MiniLM < 0.95) y 2 se
   quedaron en GRAY. `ps2` dio `p_same` ≤ 0.043 a los 10 pares con decisión.
4. **Lo que sí funciona es el puesto, no el coseno**: en 9 de los 11 ganadores la copia es el **vecino visual nº 1**
   de otra identidad. Con los 3 primeros vecinos por foto y los 3 primeros por título bge (≈ 6 pares por ganador),
   se habrían encontrado 10 de los 11 ganadores con copia, con una tasa de positivos del 3.9 %: seis veces la del
   lote `b08` (0.6 %, H-412). La cola `verif` actual no mira vecinos visuales y exige coseno ≥ 0.85 (REJECT) o
   bge ≥ 0.80 (texto), por eso `b08` no vio ninguna de estas copias en el top-300.
5. Pares juzgados, listos para importar (**no importados**):
   [`auditoria-recobrado/pares-juzgados.csv`](auditoria-recobrado/pares-juzgados.csv) (58 pares: 14 SAME,
   12 VARIANT, 24 DIFFERENT, 8 UNSURE; columna `origin` = `recobrado:<carril>`).

## 1. Pregunta

¿Qué fracción de los entregables de `cv2.7` (todos con k = 1, H-410) tienen en realidad otro proveedor con el mismo
artículo que el pipeline no emparejó? H-412 midió la **precisión** de los pares que la recuperación ya proponía
(`b08`: 0 SAME en 646 pares). Aquí se mide el **recobrado**: se busca en todo el catálogo activo, no en `candidate_pairs`.

## 2. Muestra (paso 1, `s1_muestra.py`)

- `winners_v2` con `build_version = 'cv2.7' AND is_deliverable`, ordenados por `rank_v2` (1…22,710, sin huecos).
  Semilla fija `random.Random(20260928)`: top-20 completo; 20 al azar de los puestos 21–2,000 y 20 de 2,001–22,710.
- Listados vendibles: `cluster_membership_v2` con `level = 'PRODUCT'` del build; identidad =
  `COALESCE(supplier_groups.group_id, products.supplier_id)` con `version = 'sg-v1'` (la del build). Los 60 son de
  una identidad; 56 con 1 listado, 3 con 2, 1 con 3 (65 listados).
- De paso: los 1,223 primeros puestos de `rank_v2` comparten solo 4 valores de `winner_score_v2` (3.5301 ×20,
  3.5201 ×140, 3.5101 ×749, 3.5001 ×314); dentro de cada empate el orden sale del `cluster_id`. El «top-20» es un
  top por empate, no por mérito (no se corrige aquí; H-483).
- Archivos: [`muestra.csv`](auditoria-recobrado/muestra.csv), [`muestra-resultados.csv`](auditoria-recobrado/muestra-resultados.csv).

## 3. Búsqueda amplia (pasos 2 y 5, `s2_busqueda.py`, `s5_manual.py`)

Universo: `products.is_active` (198,117 activos; todos los `listing_kind`), cualquier fecha de carga. Otra identidad
= `COALESCE(g.group_id, p.supplier_id) <> <identidad del ganador>`. Una consulta a la vez, búsqueda exacta (no hay
índice vectorial; `pg_trgm` no está instalada).

Foto (15 vecinos por listado del ganador; mediana 1.08 s, la primera en frío 12.1 s):

```sql
WITH q AS (SELECT embedding_visual AS v FROM product_embeddings
           WHERE product_id = %(pid)s AND model_version = 'siglip-so400m-patch14-384-fp16-v1')
SELECT e.product_id, 1 - (e.embedding_visual <=> q.v) AS cos
FROM q, product_embeddings e
JOIN products p ON p.product_id = e.product_id
LEFT JOIN supplier_groups g ON g.supplier_id = p.supplier_id AND g.version = 'sg-v1'
WHERE p.is_active AND e.model_version = 'siglip-so400m-patch14-384-fp16-v1'
  AND COALESCE(g.group_id, p.supplier_id) <> %(ident)s
ORDER BY e.embedding_visual <=> q.v
LIMIT 15;
```

Título (5 vecinos por `emb_bge`; mediana 1.25 s): la misma consulta sobre `product_title_embeddings.emb_bge` con
`t.emb_bge IS NOT NULL`.

Palabras clave (automático): las 2 palabras más raras del `title_core` (≥ 4 letras, fuera de una lista de palabras
vacías, frecuencia medida con `SELECT count(*) FROM products WHERE is_active AND title_core ILIKE '%<palabra>%'`) en
AND, o un código alfanumérico raro del título (2–200 apariciones); de los que coinciden, los 5 más cercanos por foto:

```sql
... WHERE p.is_active AND COALESCE(g.group_id, p.supplier_id) <> %(ident)s
      AND ((p.title_core ILIKE %(w1)s AND p.title_core ILIKE %(w2)s) OR p.title ILIKE %(c1)s)
ORDER BY e.embedding_visual <=> (SELECT v FROM q) NULLS LAST LIMIT 5;
```

Solo dio candidatos en 19 de 65 listados. Por eso añadí una búsqueda **manual** con términos que elegí mirando la foto
de cada ganador ([`terminos-busqueda-manual.json`](auditoria-recobrado/terminos-busqueda-manual.json); OR de grupos
AND sobre el título sin tildes; 8 más cercanos por foto).

Resultado: **1,359 pares (ganador, candidato) distintos** (carriles: foto 890, título 305, clave 67, manual 281;
se solapan); 186 candidatos cargados después del corte T de `cv2.7` (`2026-09-25T23:45-05:00`); 489 ya estaban en
`candidate_pairs` `rv2.2` y 455 tenían decisión en `cv2.7` (414 REJECT, 41 GRAY, ninguno ACCEPT); **ninguno en el
mismo clúster**; 53 con etiqueta previa (51 DIFFERENT, 2 UNSURE, casi todos del top-20 por `b05`/`b08`), contados
aparte. Dos listados de ganador no tienen embedding visual (1610379, que tiene hermanos con foto, y **1889503**,
rank 17162, que solo pudo buscarse por texto). Todo en [`cribado.csv`](auditoria-recobrado/cribado.csv).

## 4. Juicio (pasos 4 y 6)

- **Cribado**: una hoja por ganador con sus fotos (principal + 2 de galería por listado) y la foto principal de cada
  candidato, más la lista de títulos, precios y cosenos; 60 hojas + 13 de la búsqueda manual. Marqué para detalle todo
  candidato que pudiera ser el mismo artículo o una variante (misma forma, mismo empaque, mismo concepto muy concreto);
  descarté a simple vista los de otro tipo de producto u otro modelo evidente. Las notas por ganador están en
  [`notas-cribado.json`](auditoria-recobrado/notas-cribado.json). Los descartados **no** se exportan como etiquetas.
- **Detalle**: 63 pares con `contact_sheet.py` (hasta 5 fotos por lado), protocolo
  [`protocolo-anotador.md`](etiquetas-claude/protocolo-anotador.md) (D-215, D-370). Juicios en
  [`juicios.txt`](auditoria-recobrado/juicios.txt) (índice = fila de `pares-juzgados-detalle.csv`).
- 5 de los 63 ya tenían etiqueta (3 DIFFERENT de `claude-fable-5.1`, 2 UNSURE de `claude-opus-5.5` en `b08`): coincidí
  en los 5 y se excluyen del CSV y de las tasas. Quedan 58: 14 SAME (10 alta, 4 media), 12 VARIANT (media),
  24 DIFFERENT, 8 UNSURE.

## 5. Resultados

### Tabla 1 · Ganadores con al menos una copia SAME/VARIANT de otra identidad `sg-v1` no emparejada

| estrato | n | con copia (todo el catálogo) | IC 95 % Wilson | con copia cargada antes del corte T | IC 95 % | + los que solo tienen UNSURE (cota alta) | con ≥ 2 identidades extra (k real ≥ 3) | identidades extra por ganador (media) | por ganador con copia |
|---|---:|---:|---|---:|---|---|---:|---:|---:|
| top20 | 20 | 3 | 15 % [5 %–36 %] | 3 | 15 % [5 %–36 %] | 3 → 15 % [5 %–36 %] | 1 (5 % [1 %–24 %]) | 0.20 | 1.33 |
| 21-2000 | 20 | 1 | 5 % [1 %–24 %] | 1 | 5 % [1 %–24 %] | 4 → 20 % [8 %–42 %] | 0 (0 % [0 %–16 %]) | 0.05 | 1.00 |
| 2001-22710 | 20 | 7 | 35 % [18 %–57 %] | 6 | 30 % [15 %–52 %] | 8 → 40 % [22 %–61 %] | 3 (15 % [5 %–36 %]) | 0.90 | 2.57 |

Estimación estratificada para los 22,710 entregables (pesos 20 / 1,980 / 20,710): con copia **32 %** (IC 95 %
normal 13 %–51 %); solo copias cargadas antes del corte 28 % (9 %–46 %). Las identidades extra son una **cota
inferior** (se miraron 15 + 5 vecinos, más la búsqueda manual).

Ganadores con copia o con UNSURE (de `muestra-resultados.csv`):

| estrato | rank_v2 | clúster | título canónico | SAME | VARIANT | UNSURE | identidades extra (antes del corte) |
|---|---:|---:|---|---:|---:|---:|---|
| top20 | 6 | 482409 | bolso waterproof niños | 2 | 0 | 0 | 2 (2) |
| top20 | 11 | 508832 | combo shilajit electric original | 0 | 1 | 0 | 1 (1) — posible mismo negocio, §7 |
| top20 | 18 | 532159 | chocolatera portátil 4 en 1 eléctrica | 1 | 0 | 0 | 1 (1) |
| 21-2000 | 594 | 529421 | rotomartillo inalambrico 128v mw | 0 | 0 | 1 | 0 |
| 21-2000 | 1146 | 554791 | silla gerencial | 0 | 0 | 2 | 0 |
| 21-2000 | 1471 | 484581 | reloj g force lona cronografo tipo diese | 0 | 4 | 0 | 1 (1) |
| 21-2000 | 1993 | 477571 | camara web para computador 2039 | 0 | 0 | 3 | 0 |
| 2001-22710 | 2820 | 516394 | amortiguador monoshock endurance fz16 | 1 | 0 | 0 | 1 (1) |
| 2001-22710 | 2954 | 534293 | soy isoflavones | 1 | 0 | 0 | 1 (0) |
| 2001-22710 | 10520 | 559239 | convertidor tipo c a hdtv harvic | 0 | 0 | 1 | 0 |
| 2001-22710 | 12994 | 473897 | humificador conejo con unicornios | 0 | 2 | 0 | 2 (2) |
| 2001-22710 | 17762 | 570688 | farola 7 pulgadas 13 lentes | 1 | 0 | 0 | 1 (1) |
| 2001-22710 | 18763 | 561300 | toma gfci blanca de seguridad | 1 | 0 | 0 | 1 (1) |
| 2001-22710 | 20876 | 529090 | maleta parlante | 6 | 4 | 0 | 10 (8) |
| 2001-22710 | 21276 | 520121 | jabón uro x 1 und | 1 | 1 | 1 | 2 (1) |

### Tabla 2 · Pares SAME/VARIANT hallados (sin etiqueta previa, ninguno en el mismo clúster)

«Puesto» = posición del otro listado entre los vecinos visuales de **otros proveedores** (cuentas), por centroide
SigLIP, contada hoy (`s8_senales.py`).

| rank_v2 | ganador | copia | identidad copia | etiqueta | cos visual (centroide) | puesto de la copia en el kNN visual del ganador | puesto del ganador en el de la copia | bge | en `candidate_pairs` rv2.2 | banda `cv2.7` (motivo, p_same) | causa |
|---:|---:|---:|---:|---|---:|---:|---:|---:|---|---|---|
| 6 | 651725 | 1012777 | 151329 | SAME alta | 0.7779 | 1 | 60 | 0.6112 | no | — | no_recuperado |
| 6 | 651725 | 1635037 | 13544 | SAME alta | 0.7565 | 2 | 23 | 0.6058 | no | — | no_recuperado |
| 11 | 1653953 | 1654136 | 434757 | VARIANT media | 0.7393 | 1 | 138 | 0.6840 | sí (title_knn_bge) | REJECT (LOW_SIGNAL, 0.005) | banda_REJECT |
| 18 | 1939016 | 2145000 | 13544 | SAME media | 0.6444 | 18327 | 2 | 0.7602 | sí (title_knn_bge) | REJECT (LOW_SIGNAL, 0.001) | banda_REJECT |
| 1471 | 727514 | 723916 | 12108 | VARIANT media | 0.7776 | 1 | 84 | 0.6940 | sí (title_knn_bge,title_knn_minilm) | REJECT (LOW_SIGNAL, 0.008) | banda_REJECT |
| 1471 | 727514 | 723918 | 12108 | VARIANT media | 0.7409 | 6 | 57 | 0.6940 | sí (title_knn_bge,title_knn_minilm) | REJECT (LOW_SIGNAL, 0.006) | banda_REJECT |
| 1471 | 727514 | 723915 | 12108 | VARIANT media | 0.7305 | 11 | 17 | 0.6940 | sí (title_knn_bge,title_knn_minilm) | REJECT (LOW_SIGNAL, 0.004) | banda_REJECT |
| 1471 | 727514 | 723917 | 12108 | VARIANT media | 0.7032 | 26 | 263 | 0.6940 | sí (title_knn_bge,title_knn_minilm) | REJECT (LOW_SIGNAL, 0.002) | banda_REJECT |
| 2820 | 1773658 | 1084095 | 234817 | SAME media | 0.7376 | 3 | 1 | 0.7653 | sí (title_knn_bge,title_knn_minilm) | REJECT (LOW_SIGNAL, 0.030) | banda_REJECT |
| 2954 | 1957313 | 1930726 | 433868 | SAME alta | 0.7454 | 1 | 11 | — | no | — | post_corte |
| 12994 | 369026 | 1969201 | 71123 | VARIANT media | 0.7660 | 1 | 4 | 0.6626 | no | — | no_recuperado |
| 12994 | 369026 | 659248 | 162214 | VARIANT media | 0.6964 | 8 | 1014 | 0.6169 | no | — | no_recuperado |
| 17762 | 2226766 | 1359354 | 42879 | SAME media | 0.7954 | 1 | 16 | 0.8449 | sí (title_knn_bge,visual_knn) | GRAY (GRAY_VISUAL, 0.043) | banda_GRAY |
| 18763 | 2169462 | 1390650 | 36567 | SAME media | — | — | — | 0.6271 | no | — | no_recuperado |
| 20876 | 1916227 | 2093406 | 655110 | SAME alta | 0.8113 | 1 | 16 | 0.5691 | sí (visual_knn) | GRAY (GRAY_VISUAL, 0.030) | banda_GRAY |
| 20876 | 1916227 | 2056928 | 453650 | SAME alta | 0.7767 | 2 | 9 | 0.6158 | no | — | no_recuperado |
| 20876 | 1916227 | 1921993 | 624246 | SAME alta | 0.7466 | 3 | 282 | 0.8233 | sí (title_knn_bge,title_knn_minilm) | — | post_corte |
| 20876 | 1916227 | 2032295 | 13615 | SAME alta | 0.7313 | 4 | 342 | 0.6249 | no | — | no_recuperado |
| 20876 | 1916227 | 2257454 | 948991 | SAME alta | 0.7061 | 7 | 61 | 0.5800 | no | — | no_recuperado |
| 20876 | 1916227 | 1892571 | 335582 | SAME alta | 0.7021 | 8 | 180 | 0.6974 | no | — | no_recuperado |
| 20876 | 1916227 | 2014451 | 215864 | VARIANT media | 0.7109 | 5 | 267 | 0.4486 | no | — | post_corte |
| 20876 | 1916227 | 2014452 | 73779 | VARIANT media | 0.7109 | 6 | 268 | 0.4486 | no | — | no_recuperado |
| 20876 | 1916227 | 2078347 | 85343 | VARIANT media | 0.6720 | 10 | 329 | 0.5620 | no | — | no_recuperado |
| 20876 | 1916227 | 2078494 | 537179 | VARIANT media | 0.6720 | 10 | 330 | 0.5620 | no | — | no_recuperado |
| 21276 | 1840634 | 1006795 | 5381 | SAME alta | 0.8149 | 3 | 1 | — | no | — | post_corte |
| 21276 | 1840634 | 1999773 | 4203 | VARIANT media | 0.6986 | 35 | 2 | 0.7431 | sí (title_knn_bge) | REJECT (LOW_SIGNAL, 0.004) | banda_REJECT |

El coseno máximo entre imágenes sueltas (`image_embeddings`) no ayuda: en 21 de los 25 pares con foto en los dos
lados coincide con el del centroide (±0.005; la mayoría de listados tiene 1 foto), sube en 2 (723916 0.778 → 0.792,
2093406 0.811 → 0.818) y baja en 2 (`senales.json`, `vmax_img`).

### Tabla 3 · Causas por par y por ganador

| causa | pares | ganadores (causa de su copia «más cercana a entrar») |
|---|---:|---:|
| banda_GRAY | 2 | 2 |
| banda_REJECT | 8 | 5 |
| no_recuperado | 12 | 3 |
| post_corte | 4 | 1 |
| total | 26 | 11 |

`no_recuperado`: 11 pares con coseno visual < 0.78 (piso del carril `visual_knn`), aunque en los 11 la copia está
entre los 10 primeros vecinos visuales del ganador (puestos 1–10), y con bge < 0.65 y MiniLM < 0.70 salvo 2 (bge 0.663
y 0.697, puestos 78 y 120 en la lista bge del ganador medidos hoy: fuera del top-50 del carril de título); 1 par (18763) sin embedding visual del candidato y bge 0.627 < 0.65. `banda_REJECT`: los 8 son `LOW_SIGNAL`
(`bands.py`: visual < 0.783 y MiniLM < 0.95 → REJECT), recuperados por los carriles de título. `banda_GRAY`: visual
en la banda gris pero `ps2` con `p_same` 0.030–0.043 y sin juez. `post_corte`: 4 copias cargadas después de T
(2954 solo tiene esa).

### Tabla 4 · Cuántas copias caen en los primeros puestos de cada carril (60 ganadores, 1,359 candidatos)

| selección | candidatos | SAME/VARIANT | tasa | ganadores con copia | de ellos con copia anterior al corte |
|---|---:|---:|---:|---:|---:|
| foto, puesto 1 | 60 | 9 | 15.0 % | 9 | 7 |
| foto, puestos 1–3 | 179 | 12 | 6.7 % | 9 | 7 |
| foto, puestos 1–10 | 593 | 20 | 3.4 % | 9 | 7 |
| foto, puestos 1–15 | 890 | 22 | 2.5 % | 9 | 7 |
| foto con coseno ≥ 0.78 (umbral de rv2) | 120 | 3 | 2.5 % | 3 | 2 |
| título bge, puestos 1–5 | 305 | 6 | 2.0 % | 6 | 5 |
| foto 1–10 ∪ título 1–5 | 874 | 23 | 2.6 % | 11 | 10 |
| foto 1–3 ∪ título 1–3 | 357 | 14 | 3.9 % | 10 | 9 |
| todos los carriles (incl. palabras clave y búsqueda manual) | 1359 | 26 | 1.9 % | 11 | 10 |

Coseno visual de centroides: copias SAME/VARIANT mediana 0.738 (mín 0.644, máx 0.815, 3/25 ≥ 0.78); vecinos del
carril de foto descartados o DIFFERENT mediana 0.725 (14 % ≥ 0.78). La búsqueda por palabras clave y la manual no
añadieron ningún ganador con copia: todo lo hallado estaba ya en los 15 vecinos visuales o en los 5 de título.

## 6. Por qué los perdió el pipeline

1. **El coseno absoluto no separa aquí.** Una copia suele usar otra foto del mismo artículo (banner con el nombre de
   la tienda, fondo azul, foto puesta en una persona, caja): el centroide SigLIP de esas fotos queda a 0.64–0.82 del
   ganador, en la misma franja que los productos parecidos pero distintos. Los umbrales absolutos (`visual_min 0.78`
   en la recuperación, `reject_visual_below 0.783` en `LOW_SIGNAL`, `gray_visual_min 0.783`) tiran esos pares.
2. **El puesto sí separa, en una dirección.** La copia es el vecino visual nº 1 de otra identidad en 9 de 11
   ganadores (Tabla 4). La relación no es mutua: el ganador cae en el puesto 9–1,014 de la lista de la copia
   (Tabla 2), así que exigir kNN mutuo (`mutual_visual`) también la perdería.
3. **`LOW_SIGNAL` es preciso por par pero caro por ganador.** De los 414 candidatos con REJECT en esta muestra, 8
   eran copias (≈ 2 %; los demás los descarté en el cribado o en el detalle, en línea con el 96–98 % de precisión de
   `LOW_SIGNAL` de `precision-reglas-cv2.7-b07.md`), pero un
   ganador solo sobrevive si **todos** sus pares se rechazan: con ≈ 20 vecinos por ganador, un 2 % de error por par
   se lleva 5 de 60 ganadores.
4. **El scorer tampoco los habría salvado**: `ps2` puso `p_same` entre 0.0005 y 0.043 a los 10 pares con decisión
   (Tabla 2); sus rasgos son los mismos cosenos.
5. **La cola `verif` no los propone** (`verif_queue.py`): los REJECT entran solo con coseno visual o de título ≥ 0.85
   y los vecinos de texto solo con bge ≥ 0.80; no hay vecinos visuales sin par. Los pares del top-20 (ranks 6, 11, 18)
   tienen visual 0.64–0.78 y bge 0.61–0.76: ninguno podía llegar a `b08`. Además, el piso `--verif-min-title 0.65` de
   D-455/D-465 quitaría 11 de los 26 pares positivos de esta auditoría (título < 0.65; otros 2 no tienen embedding de
   título) si se aplicara a una cola de vecinos visuales, entre ellos todas las copias de los ranks 6 y 18763.
6. **Corte T**: 4 de 26 copias se cargaron después del corte (en 2954, la única copia). No es un error del
   emparejamiento sino de frescura: la lista se publica días después con el catálogo creciendo.

## 7. Identidad: copias que podrían ser del mismo negocio

- 2014451 (cuenta 215864) y 2014452 (cuenta 73779), rank 20876: foto principal subida con 1 s de diferencia
  (`1764778987…` / `1764778988…` en el nombre del archivo); es una de las parejas de cuentas que H-413 señala como un mismo negocio. Con
  `sg-v2` (señal `co_upload`) contarían como una identidad: 10 → 9 extra (8 antes del corte, igual).
- 1653953 (cuenta 320651) y 1654136 (cuenta 434757), rank 11: mismo combo y precio, fotos del mismo diseño (nombres
  «Shilajit Electric frio/Hot Gummies …-Photoroom.png»), subidas con 19 días de diferencia. Puede ser el mismo
  negocio o el mismo fabricante que reparte las artes; **no verificado**. Si fuera el mismo negocio, el top-20 bajaría
  a 2/20 (10 %, IC 3–30 %).
- El resto de copias son de cuentas sin relación aparente (distintos nombres, precios y fotos propias).

## 8. Qué cambio las habría encontrado

- **Una sub-cola `verif:visual` por puesto** (D-460): para cada entregable de la cabeza, los 3 primeros vecinos
  visuales de otra identidad **sin piso de coseno** más los 3 primeros por título bge **sin piso** (hoy 0.80), fuera
  del clúster y sin etiqueta, al anotador Claude. En esta muestra: 357 pares para 60 ganadores (≈ 6 por ganador),
  10 de 11 ganadores con copia encontrados, tasa de positivos 3.9 % frente al 0.6 % de `b08`. Para el top-300 serían
  ≈ 1,800 pares, del orden de `b08` (646 pares, ≈ 1.6 M tokens) por tres. Sin los pisos de D-455 en esta sub-cola.
- **Recuperación por puesto** (D-461): en `build_candidate_pairs`, conservar los 3 primeros vecinos visuales de otros
  proveedores aunque el coseno sea < 0.78 (hoy ese piso deja fuera 11 de los 12 pares no recuperados). Por sí solo no
  basta: `LOW_SIGNAL` los rechazaría.
- **Excepción de puesto en `LOW_SIGNAL`** (D-462): un par cuyo candidato está entre los 3 primeros vecinos (foto o
  título) del otro va a GRAY con motivo propio en vez de REJECT, al menos cuando toca a un clúster candidato a ganador.
  Aquí rescataría los 8 REJECT (5 ganadores); coste en volumen de GRAY **no medido**.
- **Rasgos de puesto para el scorer** (D-463): `candidate_pairs` ya guarda `rank_visual`, `rank_title` y `lane_ranks`;
  `ps2` no los aprovecha para este caso.
- La mejora que más copias rescata sola es **D-460**: 10 de 11 ganadores con ≈ 6 pares por ganador y sin tocar las
  bandas del build; D-461 + D-462 harían lo mismo dentro del build, pero con un coste en pares y en GRAY sin medir.

## 9. Limitaciones

- n = 20 por estrato: los IC son anchos. La cifra global depende casi entera del estrato 2,001–22,710 (91 % del peso).
- El cribado se hizo con la foto principal del candidato; una copia con una principal muy distinta y título poco
  parecido pudo pasar sin marcar. Las identidades extra son una cota inferior (15 + 5 vecinos + búsqueda manual).
- Un solo anotador (yo) sin segunda revisión; los VARIANT de confianza media (colores de un mismo reloj, combos con
  la misma pieza, humidificadores con carrusel y otras orejas) son los más discutibles. Las 5 coincidencias con
  etiquetas previas (5/5) son la única comprobación externa.
- Los embeddings y el catálogo son los de hoy, no los del 26 de septiembre; el vectorizador sigue añadiendo filas.
  Los puestos de la Tabla 2 se contaron hoy por cuenta de proveedor, como hace `rv2`, no por identidad.
- El ganador 1889503 (rank 17162) no tiene embedding visual: solo se buscó por texto.

## 10. Archivos y reproducción

Carpeta [`auditoria-recobrado/`](auditoria-recobrado/): `muestra.csv`, `muestra-resultados.csv`, `cribado.csv`
(1,359 candidatos con carril, cosenos, banda y veredicto del cribado), `pares-juzgados.csv` (58, formato de
`import_claude_labels.py`), `pares-juzgados-detalle.csv` (63, con señales y causa), `juicios.txt`, `senales.json`,
`resultados.json`, `tablas.md`, `notas-cribado.json`, `terminos-busqueda-manual.json`, `scripts/` (`s1`…`s9`, `db.py`).
Las fotos y hojas de contacto quedaron en el scratchpad de la sesión (no versionadas).

```bash
W=<carpeta de trabajo>; S=docs/evidencia/auditoria-recobrado/scripts
py $S/s1_muestra.py $W                       # muestra (semilla 20260928)
py $S/s2_busqueda.py $W                      # kNN foto/título + palabras clave (≈ 5 min)
py $S/s5_manual.py $W                        # búsqueda manual (manual_terms.json)
py $S/s3_enriquecer.py $W candidatos_raw_all.json
py $S/s4_fotos.py $W                         # fotos y hojas de cribado
py $S/s6_detalle.py $W                       # pairs_detalle.json para contact_sheet.py
py $S/s7_resultados.py $W <out>; py $S/s8_senales.py <out>; py $S/s9_tablas.py $W <out>
```

Importación (la decide el orquestador; **no hecha**):

```bash
py scripts/import_claude_labels.py docs/evidencia/auditoria-recobrado/pares-juzgados.csv --labeled-by claude-opus-5.5 --dry-run
```

Validación hecha: `claude_labels.parse_labels_csv` lee las 58 filas sin rechazos.

Hallazgos H-480…H-484 y decisiones propuestas D-460…D-464 en `docs/bitacora/`.
