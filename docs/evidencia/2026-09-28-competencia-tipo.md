# Competencia del tipo de producto y tipos «de catálogo» — 2026-09-28

- **Actor:** agente-competencia-tipo (Opus). **Rama:** `feat/competencia-tipo` (worktree `../mse-wt-tipo`, desde
  `desarrollo@efef532`). **BD:** `mse_dev` (puerto 5434). **Build medido:** `cv2.7` (publicado). **Identidades:**
  `sg-v2` (las filas `sg-v1` con las que se contó `cv2.7` ya no existen, H-430; aquí solo cuentan para el tipo).
- **Encargo:** D-472 (c) (medir la competencia del tipo), ampliado por D-473 (agrupar los tipos «de catálogo» y
  distinguirlos de los «héroe», ≈ 09:00) y D-515 (09:43: ganadores solo héroe; página aparte «Catálogo por tipo»).
- **Reglas de memoria:** nada en Python de > 500 MB con la memoria comprometida ≥ 50 GB (el build de `cv2.8` corría);
  cada corrida pesada se lanzó con la memoria medida en ese momento (cronología) y `OPENBLAS_NUM_THREADS=4` (con 16
  hilos OpenBLAS reserva ≈ 385 MB más al importar: 538 → 153 MB antes de la primera multiplicación, medido con psutil).
- Todas las tablas salen de scripts versionados (`scripts/analysis/type_competition_*.py`, `type_groups_explore.py`) y
  de la API; los juicios «mismo tipo sí/no» y «catálogo/héroe» de las revisiones a mano son de Claude (no del dueño) y
  se marcan como tales. Datos crudos en [`competencia-tipo/`](competencia-tipo/).

## 1. El pedido del dueño

«Son demasiado comunes y típicos»: aunque el modelo exacto tenga 1 proveedor, el **tipo** (reloj de dama en acero,
combo reloj + perfume) lo venden cientos y el cliente compara con todos. Luego (≈ 09:00): los relojes distintos «son
como camisetas verdes, rojas y azules: no son la misma, pero en esencia son lo mismo; eso se vende como catálogo, no
como producto único», sin caer en el error contrario («un peluche de oso de juguete y un peluche térmico para cólicos
son ambos peluches pero son productos distintos»). Y (09:43): los de catálogo van a una página aparte; la de
ganadores queda con los «héroe», en cientos.

## 2. La agrupación existente no sirve como «tipo» (H-525)

SQL de solo lectura (`sql_ro.py`) sobre `clusters_v2`:

| build | PRODUCT | con familia | familias | clústeres por familia p50 / p90 / p99 |
|---|---:|---:|---:|---|
| `cv2.7` | 116,310 | 69,389 (59.7 %) | 24,856 (8,580 con `concept_key`) | 2 / 5 / 11 |
| `cv2.8` | 142,465 | 87,718 (61.6 %) | 30,091 | — |

- Entregables de `cv2.7` con familia: vista 1 7,183 de 15,730 (46 %); proveedores de la familia p50 1–2, p90 3–7.
- Los ejemplos del dueño: la familia de «reloj kairos dama pulso en acero» (#473323) es «reloj de pulso en acero» con
  **1 proveedor y 2 listados**; «reloj reward metal cronografo» → «reloj cronógrafo», 3 proveedores; «camilla masaje» y
  varios «shilajit» no tienen familia. La familia une representantes a bge ≥ 0.80 (corte estricto, D-065): mide
  «casi el mismo producto», no el tipo.
- `product_concepts` (conceptos del LLM) cubre 18,974 productos (≈ 9 % del catálogo): no alcanza.

## 3. Tres candidatos para «tipo», comparados en los 28,510 entregables de «hasta 4» (H-527)

Vecinos de cada entregable: todos los listados vendibles del build (167,724, 7,127 identidades `sg-v2`) con coseno bge
de título ≥ 0.62 al centroide de títulos del clúster, con su coseno de foto SigLIP (`type_competition_hits.py`: 151 s,
4,847,018 pares). Identidades del tipo por regla (incluidas las propias; [resumen](competencia-tipo/reglas-bge-foto-resumen.json)):

| regla | p25 | p50 | p75 | p90 | p99 | ≤ 10 |
|---|---:|---:|---:|---:|---:|---:|
| bola bge ≥ 0.70 | 2 | 5 | 14 | 34 | 119 | 69.1 % |
| bola bge ≥ 0.80 | 1 | 1 | 2 | 4 | 24 | 96.6 % |
| bge ≥ 0.70 y foto ≥ 0.75 | 1 | 1 | 2 | 3 | 9 | 99.3 % |
| (bge + foto)/2 ≥ 0.72 | 1 | 2 | 4 | 8 | 32 | 92.4 % |
| **mismo sustantivo principal** (todo el sustantivo) | 13 | 48 | 137 | 247 | 478 | 21.7 % |
| **mismo sustantivo y bge ≥ 0.62** (`tipo-v1`) | 3 | 10 | 31 | 73 | 233 | 52.1 % |
| mismo sustantivo y bge ≥ 0.66 | 2 | 5 | 15 | 38 | 145 | 68.3 % |
| mismo sustantivo y bge ≥ 0.70 | 1 | 2 | 7 | 20 | 84 | 81.8 % |

Lo que se ve en los 12 del dueño ([bge y foto](competencia-tipo/reglas-bge-foto-dueno.md),
[sustantivo](competencia-tipo/sustantivo-dueno.md)):

- **La bola bge sola la mandan las palabras de ruido.** «dispensador papel dropi cup» tiene como vecinos más cercanos
  «Mug Prensa Coffee Dropi Cup» (0.81) y «TENSIOMETRO DROPI CUP» (0.76), mientras «Reloj de pulsera elegante para
  dama» está a 0.67 de «reloj kairos dama pulso en acero» (la marca Kairos aleja el título). Ningún τ único sirve.
- **La foto no separa tipos:** dos relojes de dama distintos están a 0.5–0.7 de coseno SigLIP, igual que productos sin
  relación; exigir foto ≥ 0.75 deja casi todo en 1 proveedor.
- **El sustantivo principal** (la palabra que el cliente busca: «reloj», «bolso», «shilajit») coincide con la
  intuición del dueño: 393 identidades venden algún reloj, 329 algún bolso, 301 algún dispensador, 77 sábanas, 54
  shilajit, 11 camillas, 6 gabanes. El coseno ≥ 0.62 **dentro** del sustantivo separa sus sentidos (consola de carro /
  de videojuegos, body de bebé / reductor, dispensador de papel / de agua) sin partir un tipo claro (gorras, bolsos,
  micrófonos).

## 4. `tipo-v1`: definición y revisión a mano de 30 tipos

- **Sustantivo principal** de un título (`head_noun`): la primera de sus 4 primeras palabras no genéricas (se saltan
  combo, kit, set, x2, números, códigos, adjetivos de venta, dama/hombre…) que abre títulos de ≥ 3 identidades del
  universo, en singular si el singular existe en el catálogo (relojes → reloj, cables → cable, luces → luz). 2,881
  sustantivos; 158,931 de 167,724 listados (94.8 %) tienen uno. El del clúster = el mayoritario de sus miembros.
- **Vecindario del tipo**: listados vendibles del build con el mismo sustantivo y coseno bge ≥ 0.62 al centroide de
  títulos del clúster, o coseno ≥ 0.80 con cualquier sustantivo. `type_suppliers` = identidades en el vecindario ∪ las
  propias; `type_listings` = listados. Nivel: **baja ≤ 10, media 11–40, alta > 40** (§5).
- **Sin sustantivo** (marca, código o palabra rara: «9pm inspiración 50ml», «parodontax encías», «homepod mini»): solo
  cuentan títulos casi idénticos y el conteo saldría bajo sea cual sea el tipo → nivel **«sin determinar»** (H-528).

Revisión a mano (Claude) de 30 entregables al azar estratificados por tamaño del vecindario, con hasta 8 vecinos de
otros proveedores repartidos por el rango de coseno y 6 títulos al azar del sustantivo
([hoja](competencia-tipo/sustantivo-muestra-30.md); semilla 20260928). Juicio: ¿el vecino es del mismo tipo (el
cliente los compararía)?

| # | clúster | título | sustantivo | vecinos del mismo tipo | ¿agrupación con sentido? |
|---:|---|---|---|---:|---|
| 1 | 566430 | peine capilar pro luz roja 4 en 1 | peine | 1/1 | sí |
| 2 | 545064 | slider piso agility | slider | — | sí (sliders de moto, 6 proveedores) |
| 3 | 508223 | cool oil | cool (marca) | 0/1 | no |
| 4 | 566630 | slider piso xmax 300 | slider | — | sí |
| 5 | 575595 | ultimate cover concealer porcelain | ultimate (marca) | 0/1 | no |
| 6 | 469356 | body mameluco soy el amor de mi tía | body (ambiguo) | — | no (1 proveedor; faltan los bodys de bebé) |
| 7 | 511068 | mistery box losto | mistery | 4/4 | sí |
| 8 | 486007 | reebok gl 6000 dama | reebok (marca) | 3/3 | parcial (cuenta Reebok, no todos los tenis) |
| 9 | 557492 | zero breath clorofila 60 caps | zero | 0/1 | no |
| 10 | 538227 | pila plana lithium 3v x4 | pila | 4/4 | sí |
| 11 | 507975 | vegan protein sachet | protein (inglés) | 0/2 | no |
| 12 | 534983 | sachet shampoo rizos 30 ml 24 unid | sachet | 3/3 | sí |
| 13 | 538217 | alcancía capibara con huella | alcancia | 5/5 | sí |
| 14 | 469100 | kit de renovación + antiemp + elim olor | — | — | no (sin sustantivo: «sin determinar») |
| 15 | 531953 | consola nissan + canbus negro | consola (ambiguo) | 0/6 | no (consolas de videojuegos) |
| 16 | 468907 | super combo de crecimiento | crecimiento | 8/8 | sí |
| 17 | 505348 | pista lavadero de carros metálicos | pista | 8/8 | sí |
| 18 | 565098 | tenis bounce 2.0 op | teni | 8/8 | sí |
| 19 | 560015 | gorra selección colombia azul | gorra | 8/8 | sí |
| 20 | 520049 | magnesio + ashwagandha 600mg combo x12 | magnesio | 8/8 | sí |
| 21 | 553261 | shampoo en barra x2 c-o | shampoo | 8/8 | sí |
| 22 | 540434 | peluche gengar 30 cm pokemon | peluche | 8/8 | sí |
| 23 | 558948 | tónico aclarante 155 ml | tonico (facial/capilar) | 4/8 | parcial |
| 24 | 578108 | gorra herradura black gold | gorra | 8/8 | sí |
| 25 | 573048 | bolso mano charol | bolso | 6/8 | sí |
| 26 | 483868 | reloj gato gatuno (de pared) | reloj (pulso/pared) | 2/8 | no |
| 27 | 477334 | dispensador papel dropi cup | dispensador | 2/8 | no |
| 28 | 499954 | pulsera ojo de tigre | pulsera | 8/8 | sí |
| 29 | 516821 | sandalia nike importada x2 | sandalia | 8/8 | sí |
| 30 | 579590 | micrófono inalámbrico mtf m-01 | microfono | 8/8 | sí |

- **Vecinos del mismo tipo: 122 de 151 (81 %).** Agrupación con sentido: **19 sí, 2 parcial, 9 no** de 30.
- Fallos: sustantivo equivocado por marca o palabra inglesa (cool, ultimate, zero, protein, reebok: 5), sustantivo
  ambiguo con vecinos de otro sentido que pasan el 0.62 (consola, reloj de pared, dispensador, body: 4), sin sustantivo
  (1). La hoja de la revisión se generó con el prototipo (`type_competition_nouns.py`), que para un clúster sin
  sustantivo contaba vecinos sin sustantivo; `tipo-v1` no lo hace (afecta solo al nº 14).

## 5. Distribución de `tipo-v1` en `cv2.7` (H-526, H-528)

`score_type_competition --build cv2.7` sobre los 61,303 clústeres de las vistas (61,297 con vector de título; 330 s en
seco, 488 s con escritura; [salida](competencia-tipo/score-type-cv2.7.json)). Identidades del tipo en los entregables
de «hasta 4» (28,510): p25 3, **p50 10**, p75 31, **p80 40**, p90 74, p99 233 → **baja ≤ 10 (la mitad), media 11–40,
alta > 40 (el 20 % más típico)**. Sensibilidad (todas las vistas): con τ del sustantivo 0.66 la mediana baja a 4 y el
p90 a 36; con 0.70, a 2 y 19.

Entregables (en la vista y con la compuerta de valor) por nivel ([informe](competencia-tipo/informe-cv2.7.md), generado
tras la escritura de las 09:14):

| vista | ganancia mínima | entregables | baja | media | alta | sin determinar |
|---|---|---:|---:|---:|---:|---:|
| 1 | — | 15,730 | 8,302 (53 %) | 4,000 (25 %) | 2,336 (15 %) | 1,092 |
| hasta 2 | — | 22,710 | 11,178 (49 %) | 6,159 (27 %) | 4,041 (18 %) | 1,332 |
| hasta 3 | — | 26,166 | 12,591 (48 %) | 7,198 (28 %) | 4,933 (19 %) | 1,444 |
| hasta 4 | — | 28,510 | 13,374 (47 %) | 8,026 (28 %) | 5,619 (20 %) | 1,491 |
| 1 | ≥ 20,000 | 12,614 | 6,674 (53 %) | 3,148 (25 %) | 1,898 (15 %) | 894 |
| hasta 2 | ≥ 20,000 | 18,194 | 8,944 (49 %) | 4,852 (27 %) | 3,296 (18 %) | 1,102 |
| hasta 3 | ≥ 20,000 | 20,896 | 10,040 (48 %) | 5,662 (27 %) | 3,989 (19 %) | 1,205 |
| hasta 4 | ≥ 20,000 | 22,745 | 10,674 (47 %) | 6,316 (28 %) | 4,513 (20 %) | 1,242 |

Los 12 del dueño: Kairos 49, Reward 153, dispensador «Dropi Cup» 65, bolso niños 206, bolso dama 116, combo reloj +
perfume 146 → **alta**; K5 + linterna 35, sábana bambú 32, shilajit 22 → **media**; camilla de masaje 6, gabán 1 →
**baja**; «smarth g force» 2 (error: sustantivo «force»).

- 5,495 clústeres de las vistas (9.0 %) no tienen sustantivo: nivel «sin determinar». Muestra de 25 (SQL
  `ORDER BY md5(cluster_id)`): «parka urbana», «kaido negra», «7 pecados capitales», «parodontax encías», «9pm
  inspiración 50ml dama», «skateboarding footwear», «mosquitera adhesiva»…: la mitad son tipos comunes con título de
  marca; llamarlos «baja» los promovería.

## 6. Grupos de tipo: «de catálogo» frente a «héroe» (D-473, H-529)

**Grupo de tipo:** los 116,297 clústeres PRODUCT de `cv2.7` con listados vendibles se agrupan por sustantivo principal
y, dentro de cada sustantivo, por enlace promedio (UPGMA, `scipy`) del coseno de sus centroides de título, con corte
**0.60** (`group_by_noun`); un clúster sin sustantivo o sin vector es su propio grupo. Resultado: 23,080 grupos
(16,251 con sustantivo). Cortes comparados en nueve sustantivos ([salida](competencia-tipo/grupos-sustantivos-cortes.md)):

- **0.55** junta demasiado: «peluche» mete los peluches que respiran (ansiedad) con los de juguete; «dispensador» es un
  solo grupo de 396 modelos (agua, aceite, cereal, pasta dental…).
- **0.60** separa los sentidos que pidió el dueño: consolas de carro (115 modelos, 1 proveedor) / de videojuegos (88,
  95 proveedores); peluche que respira (63) / Stitch (32) / cobija (20) / musicales (17); relojes de pulso (401 modelos,
  187 proveedores) / G-Force (292) / smartwatch (205) / combos reloj + audífonos (112); camisetas oversize (200) /
  básicas (190) / estampadas (136) / de fútbol (92); sábanas por juego / por hilos / infantiles.
- **0.65** parte los relojes de pulso por marca (Naviforce 182, G-Force 84, Curren 71, Q&Q 64…) y el Kairos deja de
  ser de catálogo (19 modelos, 12 proveedores, 1.67 modelos por proveedor).

**Clase del grupo** (`catalog_kind`, primera versión; la final añade «o ≥ 30 modelos», abajo): «de catálogo» si tiene **≥ 10 modelos (clústeres), ≥ 6 proveedores y ≥ 1.6
modelos por proveedor** (mpi: en un tipo de catálogo cada proveedor ofrece varios modelos; en un héroe cada proveedor
vende uno); si no, «héroe». Por qué cada umbral:

- ≥ 10 modelos: agrupar 2–3 modelos no ahorra tiempo al dropshipper (el problema son «cientos de clústeres únicos de
  relojes»).
- mpi ≥ 1.6: separa los relojes (Kairos 4.26, Reward 4.56, combos reloj 1.65), bolsos (2.78), sábanas (2.30) de los
  héroe con muchos vendedores (irrigador oral 1.25, brasier 1.26–1.32, cojín coxis 1.19–1.39, creatina 1.59, rizador
  1.24, silla 1.53).
- ≥ 6 proveedores: una línea de marca de pocos proveedores es un producto, no un catálogo (Chao Canas: 10 modelos de 5
  proveedores, mpi 2.4; shampoo en barra: 10 de 3; dispensadores «Dropi Cup»: 10 de 2).

Revisión a mano (Claude) de 30 grupos al azar estratificados por modelos (1, 2–4, 5–14, 15–49, ≥ 50), solo grupos con
algún entregable «hasta 2» con ganancia ≥ 20,000 ([hoja](competencia-tipo/grupos-muestra-30.md)):

| # | grupo | modelos / proveedores / mpi | juicio (Claude) | regla |
|---:|---|---|---|---|
| 1–6 | sérum La Roche, panel LED, kit dental, máquina sexual, tarot, termo amatista | 1 / 1 / 1.0 | héroe | héroe |
| 7 | arencia vitamina C | 4 / 5 / 1.0 | héroe | héroe |
| 8 | esculturas de resina | 2 / 1 / 2.0 | catálogo | héroe ✗ |
| 9 | cadenas con dije | 3 / 3 / 1.0 | catálogo | héroe ✗ |
| 10 | La Roche-Posay | 3 / 3 / 1.0 | héroe | héroe |
| 11 | motor de cortina | 2 / 2 / 1.0 | héroe | héroe |
| 12 | discos de freno | 2 / 1 / 2.0 | héroe | héroe |
| 13 | spray lipomas | 9 / 5 / 2.0 | héroe | héroe |
| 14 | fibra | 11 / 9 / 1.22 | héroe | héroe |
| 15 | móvil musical de cuna | 8 / 6 / 1.33 | héroe | héroe |
| 16 | anillos con caja | 13 / 6 / 2.33 | catálogo | catálogo |
| 17 | maletín de probadores | 10 / 9 / 1.33 | héroe | héroe |
| 18 | ampolleta capilar | 5 / 4 / 1.25 | héroe | héroe |
| 19 | crema corporal perfumada | 33 / 17 / 1.94 | catálogo | catálogo |
| 20 | rollo adhesivo mármol | 24 / 7 / 3.43 | catálogo | catálogo |
| 21 | scooter | 39 / 26 / 1.89 | héroe | catálogo ✗ |
| 22 | impermeable | 43 / 37 / 1.49 | catálogo | héroe ✗ |
| 23 | reloj Sanda | 39 / 9 / 6.67 | catálogo | catálogo |
| 24 | perfume réplica | 43 / 35 / 3.14 | catálogo | catálogo |
| 25 | rizador | 59 / 76 / 1.24 | héroe | héroe |
| 26 | camiseta oversize | 200 / 41 / 4.95 | catálogo | catálogo |
| 27 | bolsas al vacío | 102 / 73 / 2.16 | héroe | catálogo ✗ |
| 28 | creatina | 55 / 39 / 1.59 | héroe | héroe |
| 29 | gorra | 95 / 39 / 2.64 | catálogo | catálogo |
| 30 | silla | 101 / 122 / 1.53 | héroe | héroe |

- **Acuerdo 25/30.** Con los ejemplos del dueño: sus «típicos» Kairos, Reward, K5 + linterna, combo reloj + perfume,
  bolso niños, bolso dama y sábana bambú salen **de catálogo** (7/7); de sus héroe (H-535) Chao Canas, cojín de coxis,
  pasta dental de nanohidroxiapatita (Ceelike y otras), medias térmicas, DS Labs Splash Density, Crevip Relieve Sciatica, shampoo en barra con aceite de romero, camilla de
  masaje (y los virales brasier e irrigador oral) salen **héroe**; la **depiladora doble cabezal** sale de catálogo (su
  grupo: 130 modelos, 150 proveedores, mpi 1.68) ✗. Total 42/48 con el mínimo de 6 proveedores (40/48 sin él).
- En `cv2.7`, con la regla final (abajo): 798 grupos de catálogo con 46,430 de los 116,297 modelos (40%).

**Regla final** (`catalog_kind`, commit `2e61117`): de catálogo si tiene ≥ 10 modelos, ≥ 1.6 modelos por proveedor
y **≥ 6 proveedores o ≥ 30 modelos**. La excepción de 30 modelos devuelve al catálogo las tiendas de un solo proveedor
con decenas de modelos (190 sliders de moto de 4 proveedores, 115 consolas de carro de 1, 96 fundas de 2, 85 gorras de
1, 60 lienzos de 1, 42 relojes Joefox de 3); no cambia ningún grupo de la muestra de 30 ni los ejemplos del dueño
(Chao Canas y shampoo en barra tienen 10 modelos).

Entregables por clase en `cv2.7` (script de solo lectura con los grupos de la exploración, `group_by_noun` /
`group_stats` / `catalog_kind` del mismo commit; tras escribir `winners_v2` a las 10:39 el informe de la API da las mismas
cifras, [`informe-grupos-cv2.7.md`](competencia-tipo/informe-grupos-cv2.7.md)):

| vista | ganancia mínima | entregables | de catálogo (grupos) | héroe |
|---|---|---:|---:|---:|
| 1 | — | 15,730 | 4,957 (32 %; 618) | 10,773 |
| hasta 2 | — | 22,710 | 7,370 (32 %; 697) | 15,340 |
| hasta 3 | — | 26,166 | 8,648 (33 %; 719) | 17,518 |
| hasta 4 | — | 28,510 | 9,635 (34 %; 732) | 18,875 |
| 1 | ≥ 20,000 | 12,614 | 4,081 (32 %; 573) | 8,533 |
| **hasta 2** | **≥ 20,000** | **18,194** | **6,030 (33 %; 669 grupos)** | **12,164** |
| hasta 3 | ≥ 20,000 | 20,896 | 7,037 (34 %; 697) | 13,859 |
| hasta 4 | ≥ 20,000 | 22,745 | 7,813 (34 %; 713) | 14,932 |

Un tercio de lo que hoy se entrega como «ganador» son modelos de tipos de catálogo; agrupados, esos 6,030 ocupan 669
tarjetas y la lista pasa de 18,194 a 12,833 tarjetas; sin ellos (D-515) quedan 12,164 héroe.

## 7. En la lista

Mismo orden que la API (`_band_expr`/`_m_ordering` de `views/v2/winners.py`) sobre los 18,194 entregables de «hasta 2» con ganancia ≥ 20,000, con los grupos de la exploración (script de solo lectura; el informe con las respuestas de la API tras la escritura va en [`competencia-tipo/informe-grupos-cv2.7.md`](competencia-tipo/informe-grupos-cv2.7.md), generado tras la escritura final de las 10:39: las tres listas coinciden
fila por fila con estas).

#### Los 20 primeros de «hasta 2», ganancia ≥ 20,000, orden por defecto (`score_m`): lo que vio el dueño

| # | clúster | título | costo | ganancia | prov. | prov. tipo (nivel) | grupo |
|---:|---|---|---:|---:|---:|---|---|
| 1 | #473323 | reloj kairos dama pulso en acero | 97,580 | 127,420 | 1 | 49 (alta) | catálogo «reloj» 89 mod./23 prov. |
| 2 | #476360 | reloj reward metal cronografo | 90,000 | 90,000 | 1 | 153 (alta) | catálogo «reloj» 41 mod./9 prov. |
| 3 | #477334 | dispensador papel dropi cup | 40,000 | 160,000 | 1 | 65 (alta) | héroe «dispensador» 10 mod./2 prov. |
| 4 | #479058 | k5 reloj matrix + linterna y multiherram | 58,000 | 81,900 | 1 | 35 (media) | catálogo «reloj» 112 mod./81 prov. |
| 5 | #479296 | smarth g force | 190,000 | 90,000 | 1 | 2 (baja) | héroe «force» 8 mod./2 prov. |
| 6 | #482409 | bolso waterproof niños | 60,000 | 150,000 | 1 | 206 (alta) | catálogo «bolso» 560 mod./258 prov. |
| 7 | #488816 | bolso para dama 20241 | 67,000 | 83,000 | 1 | 116 (alta) | catálogo «bolso» 560 mod./258 prov. |
| 8 | #490238 | 2 combo reloj + perfume | 105,000 | 125,000 | 1 | 146 (alta) | catálogo «reloj» 112 mod./81 prov. |
| 9 | #501494 | camilla masaje profesional plegable | 359,900 | 240,100 | 1 | 6 (baja) | héroe «camilla» 5 mod./6 prov. |
| 10 | #506135 | sabana bambú 400 hilos gris oscuro | 175,430 | 128,470 | 1 | 32 (media) | catálogo «sabana» 34 mod./20 prov. |
| 11 | #508832 | combo shilajit electric original | 40,000 | 80,000 | 1 | 22 (media) | catálogo «shilajit» 73 mod./17 prov. |
| 12 | #509824 | semi gaban formal grecia | 103,000 | 82,000 | 1 | 1 (baja) | héroe «gaban» 2 mod./1 prov. |
| 13 | #519827 | casco deportivo motocross enduro bicicle | 274,900 | 83,000 | 1 | 17 (media) | héroe «casco» 9 mod./6 prov. |
| 14 | #521082 | cubrelecho unifaz | 54,394 | 88,917 | 1 | 3 (baja) | héroe «cubrelecho» 6 mod./5 prov. |
| 15 | #522460 | reposabrazos ajustable giratorio 360 | 90,000 | 90,000 | 1 | 2 (sin det.) | héroe (sin sustantivo) 1 mod./1 prov. |
| 16 | #526584 | calzado enfermería fit 030 | 84,000 | 96,000 | 1 | 24 (media) | catálogo «calzado» 10 mod./6 prov. |
| 17 | #529418 | combo reloj casio edifice + perfume gold | 120,000 | 80,000 | 1 | 57 (alta) | catálogo «reloj» 112 mod./81 prov. |
| 18 | #532159 | chocolatera portátil 4 en 1 eléctrica | 152,000 | 148,000 | 1 | 10 (baja) | héroe «chocolatera» 10 mod./10 prov. |
| 19 | #477331 | 1973g reloj joefox ana-dig metalico | 62,000 | 97,900 | 1 | 7 (baja) | catálogo «reloj» 42 mod./3 prov. |
| 20 | #477333 | 1320g reloj joefox ana-dig metalico | 62,000 | 97,900 | 1 | 11 (media) | catálogo «reloj» 42 mod./3 prov. |

#### Solo héroe (`exclude_catalog=1`, por defecto en Ganadores, D-515)

| # | clúster | título | costo | ganancia | prov. | prov. tipo (nivel) | grupo |
|---:|---|---|---:|---:|---:|---|---|
| 1 | #477334 | dispensador papel dropi cup | 40,000 | 160,000 | 1 | 65 (alta) | héroe «dispensador» 10 mod./2 prov. |
| 2 | #479296 | smarth g force | 190,000 | 90,000 | 1 | 2 (baja) | héroe «force» 8 mod./2 prov. |
| 3 | #501494 | camilla masaje profesional plegable | 359,900 | 240,100 | 1 | 6 (baja) | héroe «camilla» 5 mod./6 prov. |
| 4 | #509824 | semi gaban formal grecia | 103,000 | 82,000 | 1 | 1 (baja) | héroe «gaban» 2 mod./1 prov. |
| 5 | #519827 | casco deportivo motocross enduro bicicle | 274,900 | 83,000 | 1 | 17 (media) | héroe «casco» 9 mod./6 prov. |
| 6 | #521082 | cubrelecho unifaz | 54,394 | 88,917 | 1 | 3 (baja) | héroe «cubrelecho» 6 mod./5 prov. |
| 7 | #522460 | reposabrazos ajustable giratorio 360 | 90,000 | 90,000 | 1 | 2 (sin det.) | héroe (sin sustantivo) 1 mod./1 prov. |
| 8 | #532159 | chocolatera portátil 4 en 1 eléctrica | 152,000 | 148,000 | 1 | 10 (baja) | héroe «chocolatera» 10 mod./10 prov. |
| 9 | #465111 | smart watch serie 6 w 26 plus 2022 | 39,000 | 110,000 | 1 | 12 (media) | héroe «smart» 1 mod./1 prov. |
| 10 | #465316 | marcadores vinilo x9 punta plana | 131,139 | 80,761 | 1 | 43 (alta) | héroe «marcador» 15 mod./5 prov. |
| 11 | #465519 | chaqueta cazadora en gamuza para hombre | 909,990 | 690,000 | 1 | 28 (media) | héroe «chaqueta» 5 mod./3 prov. |
| 12 | #471293 | kit mascotas-neceser canino | 100,000 | 98,000 | 1 | 20 (media) | héroe «mascota» 20 mod./22 prov. |
| 13 | #479821 | camion montable truck andadera | 114,312 | 116,588 | 1 | 3 (baja) | héroe «camion» 1 mod./1 prov. |
| 14 | #483872 | bolso bandolero + i8 ultrabig2.0 | 100,000 | 80,000 | 1 | 102 (alta) | héroe «bolso» 3 mod./3 prov. |
| 15 | #484501 | protector puerta carro anti portazo x1 | 171,000 | 179,000 | 1 | 59 (alta) | héroe «protector» 70 mod./72 prov. |
| 16 | #486656 | combo gomas te matcha 3 unds | 114,000 | 85,900 | 1 | 5 (baja) | héroe «goma» 3 mod./3 prov. |
| 17 | #487247 | homepod mini | 399,900 | 240,000 | 1 | 1 (sin det.) | héroe (sin sustantivo) 1 mod./1 prov. |
| 18 | #488282 | sagrada familia l 08 | 140,000 | 100,000 | 1 | 4 (baja) | héroe «sagrada» 8 mod./4 prov. |
| 19 | #489075 | combo ke-ma capsulas + drenador | 69,000 | 95,000 | 1 | 1 (baja) | héroe «capsula» 1 mod./1 prov. |
| 20 | #489188 | combo centro educativo | 1,799,900 | 900,000 | 1 | 1 (baja) | héroe «centro» 1 mod./1 prov. |

Héroe: 12,164 de 18,194.

#### Agrupando los tipos de catálogo (`group_catalog=1`)

| # | clúster | título | costo | ganancia | prov. | prov. tipo (nivel) | grupo |
|---:|---|---|---:|---:|---:|---|---|
| 1 | #473323 | reloj kairos dama pulso en acero | 97,580 | 127,420 | 1 | 49 (alta) | catálogo «reloj» 89 mod./23 prov. · 17 en la lista |
| 2 | #476360 | reloj reward metal cronografo | 90,000 | 90,000 | 1 | 153 (alta) | catálogo «reloj» 41 mod./9 prov. · 9 en la lista |
| 3 | #477334 | dispensador papel dropi cup | 40,000 | 160,000 | 1 | 65 (alta) | héroe «dispensador» 10 mod./2 prov. |
| 4 | #479058 | k5 reloj matrix + linterna y multiherram | 58,000 | 81,900 | 1 | 35 (media) | catálogo «reloj» 112 mod./81 prov. · 23 en la lista |
| 5 | #479296 | smarth g force | 190,000 | 90,000 | 1 | 2 (baja) | héroe «force» 8 mod./2 prov. |
| 6 | #482409 | bolso waterproof niños | 60,000 | 150,000 | 1 | 206 (alta) | catálogo «bolso» 560 mod./258 prov. · 138 en la lista |
| 7 | #501494 | camilla masaje profesional plegable | 359,900 | 240,100 | 1 | 6 (baja) | héroe «camilla» 5 mod./6 prov. |
| 8 | #506135 | sabana bambú 400 hilos gris oscuro | 175,430 | 128,470 | 1 | 32 (media) | catálogo «sabana» 34 mod./20 prov. · 4 en la lista |
| 9 | #508832 | combo shilajit electric original | 40,000 | 80,000 | 1 | 22 (media) | catálogo «shilajit» 73 mod./17 prov. · 19 en la lista |
| 10 | #509824 | semi gaban formal grecia | 103,000 | 82,000 | 1 | 1 (baja) | héroe «gaban» 2 mod./1 prov. |
| 11 | #519827 | casco deportivo motocross enduro bicicle | 274,900 | 83,000 | 1 | 17 (media) | héroe «casco» 9 mod./6 prov. |
| 12 | #521082 | cubrelecho unifaz | 54,394 | 88,917 | 1 | 3 (baja) | héroe «cubrelecho» 6 mod./5 prov. |
| 13 | #522460 | reposabrazos ajustable giratorio 360 | 90,000 | 90,000 | 1 | 2 (sin det.) | héroe (sin sustantivo) 1 mod./1 prov. |
| 14 | #526584 | calzado enfermería fit 030 | 84,000 | 96,000 | 1 | 24 (media) | catálogo «calzado» 10 mod./6 prov. · 5 en la lista |
| 15 | #532159 | chocolatera portátil 4 en 1 eléctrica | 152,000 | 148,000 | 1 | 10 (baja) | héroe «chocolatera» 10 mod./10 prov. |
| 16 | #477331 | 1973g reloj joefox ana-dig metalico | 62,000 | 97,900 | 1 | 7 (baja) | catálogo «reloj» 42 mod./3 prov. · 25 en la lista |
| 17 | #465111 | smart watch serie 6 w 26 plus 2022 | 39,000 | 110,000 | 1 | 12 (media) | héroe «smart» 1 mod./1 prov. |
| 18 | #465316 | marcadores vinilo x9 punta plana | 131,139 | 80,761 | 1 | 43 (alta) | héroe «marcador» 15 mod./5 prov. |
| 19 | #465512 | chaqueta en cuero tex m20 para hombre | 70,990 | 89,000 | 1 | 24 (media) | catálogo «chaqueta» 120 mod./60 prov. · 22 en la lista |
| 20 | #465519 | chaqueta cazadora en gamuza para hombre | 909,990 | 690,000 | 1 | 28 (media) | héroe «chaqueta» 5 mod./3 prov. |

Tarjetas agrupando: 12,833.

Lectura: los relojes (Kairos, Reward, K5, combos reloj + perfume, Joefox), bolsos, sábanas, shilajit, calzado de enfermería y chaquetas de cuero pasan a **una tarjeta por tipo** con cuántos modelos tiene («17 en la lista»); los héroe de la cabeza son la camilla de masaje, el gabán, el casco de motocross, el cubrelecho, la chocolatera 4 en 1, el camión montable… Quedan errores visibles: «smarth g force» (un smartwatch con sustantivo «force») y «smart watch serie 6» (sustantivo «smart», grupo de 1) salen héroe; el dispensador de papel «Dropi Cup» es héroe con competencia del tipo alta (65); el orden dentro de los héroe sigue siendo el `score_m` del build (margen del proveedor), que `ranking-v4` reemplaza.

## 8. Coste

| paso | tiempo | pico privado | memoria comprometida al lanzar |
|---|---:|---:|---:|
| vecinos título + foto de 28,510 entregables (exploración) | 151 s | no medido (≈ 0.4 GB de diseño) | 46.0 GB |
| `score_type_competition` en seco, 61,303 clústeres, 16 hilos BLAS | 330 s | 1,598 MB | 52.4 GB (lanzada antes de leer la cifra; ver cronología 08:58) |
| ídem con escritura, 4 hilos | 488 s (200 s de escritura) | 992 MB | 49.7 GB |
| ídem con grupos de tipo (código final, 10:31–10:39) | 490 s (centroides de 116,297 modelos 75 s, grupos 10 s, vecindario 242 s, escritura 125 s) | 1,570 MB | 45.5 GB |

- API sobre `cv2.7` («hasta 2», entregables, ganancia ≥ 20,000), tres llamadas seguidas tras la escritura final: sin
  parámetros de tipo 2.1 / 1.3 / 1.3 s; `exclude_catalog=1` 1.4 / 1.3 / 1.2 s; `group_catalog=1` (funciones de ventana)
  1.5 / 1.4 / 2.0 s; `/api/v2/catalog/` 0.9 s. La primera consulta tras escribir 61k filas tardó 79 s (09:09) y otra
  11 s (10:40): caché fría.

## 9. Limitaciones

1. **Sustantivo equivocado** con títulos que empiezan por marca o en inglés (cool, ultimate, zero, protein, reebok,
   «smarth g force» → «force»): el tipo sale estrecho. Un sinónimo o una lista de marcas lo corregiría (`tipo-v2`).
2. **Sustantivos ambiguos**: el coseno ≥ 0.62 no separa del todo reloj de pared / de pulso ni dispensador de papel / de
   agua; títulos dominados por marca y código («1973g reloj joefox ana-dig metálico») quedan por debajo de 0.62 con los
   demás relojes (12 entregables «reloj» con competencia baja).
3. **9 % sin sustantivo** («sin determinar»): la mitad son tipos comunes con título de marca.
4. **Catálogo / héroe** 25/30 en la muestra: falla con tipos funcionales de muchos modelos (scooter, bolsas al vacío:
   catálogo de más) y con grupos chicos o de poca variedad por proveedor (impermeables, cadenas: catálogo de menos);
   la depiladora doble cabezal del dueño cae en un grupo amplio de depiladoras.
5. Los grupos son **por build** (ids propios de la medición) y el corte 0.60 es único para todos los sustantivos.
6. La foto no se usa (no separó tipos en §3); la dispersión de fotos dentro del grupo queda como señal posible.
7. Se mide sobre el universo del build (listados vendibles de sus clústeres); lo cargado después del corte no cuenta.

## 10. Cómo reproducir

Al fusionar con `desarrollo` (que ya trae `0026_product_categories`): `py manage.py makemigrations saturation_engine
--merge` antes de `migrate`; las dos 0026 ya están aplicadas en `mse_dev`.

```bash
# en el worktree (código) contra mse_dev; memoria comprometida < 50 GB
OPENBLAS_NUM_THREADS=4 py manage.py migrate saturation_engine 0026
OPENBLAS_NUM_THREADS=4 py manage.py score_type_competition --build cv2.7 --json-out <scratch>/tipo.json
py scripts/analysis/type_competition_report.py --build cv2.7 --m 2 --min-margin 20000 --top 20 --out informe.md
# exploración (solo lectura)
py scripts/analysis/type_competition_hits.py --build cv2.7 --out <scratch>/hits-cv2.7.npz
py scripts/analysis/type_competition_rules.py --hits <scratch>/hits-cv2.7.npz --clusters 473323,476360 --out r.md
py scripts/analysis/type_competition_nouns.py --build cv2.7 --hits <scratch>/hits-cv2.7.npz --sample 30 --out s.md
py scripts/analysis/type_groups_explore.py --build cv2.7 --cuts 0.55,0.60,0.65 --group-cut 0.60 --out <dir>
py -m pytest -q tests/test_type_competition.py tests/test_api_v2.py tests/test_winners_v2_explorer.py
```
