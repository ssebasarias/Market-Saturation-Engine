# Señales de vendibilidad desde Dropi: medición y `vend-v1` (2026-09-30, 16:11–16:48)

- **Quién:** agente-senales (Claude Opus 5.5), rama `feat/vendibilidad` desde `desarrollo@492b6e6`, worktree
  `../mse-wt-senales`. BD `mse_dev` (solo lectura, salvo la migración `0034` y las columnas `sellability_*` de
  `cv2.8`). Rango H-630…H-634 / D-610…D-614; las decisiones son **propuestas**.
- **Pedido:** el dueño aprobó cinco señales de «se vende en caliente en dropshipping» frente a «tienda de variedades»,
  pero primero hay que medir si cada una se puede obtener de forma confiable (16:09, cronología).
- **Fuentes:**
  - `products.raw_data` (solo guarda la **última** observación de cada producto);
  - los 719 JSONL archivados del scraper (`raw_data/processed/*.jsonl.gz`, pasadas del 25 al 30 de septiembre);
  - 3 JSONL de mayo y junio que DropTools dejó en `raw_data/failed/` (717 observaciones; solo lectura);
  - `winners_v2`, `clusters_v2` y `cluster_membership_v2` de `cv2.8` (38,047 entregables, `ranking-v4f`, `tipo-v2`).
- **Scripts y SQL:** [`senales-vendibilidad/`](senales-vendibilidad/). Las tablas salen de esos scripts. Lo escrito a
  mano se marca como tal: la etiqueta consumo o variedades de las 72 cabezas y las conclusiones.
- **Memoria:** el refresco de `cv2.9` corría a la vez. Todo en streaming o por consulta: la extracción de los 719
  JSONL tardó 141 s y el comando, 50–80 s. La memoria comprometida estuvo entre 48 y 51 GB de 61.3.
- **No se entró a Dropi ni se usaron credenciales**; `droptools_db` no se consultó.

## Resumen: viabilidad de las cinco señales

Coberturas sobre los **38,047 entregables** de `cv2.8`.

| # | Señal | ¿Tenemos el dato? | Cobertura en entregables | Confiabilidad | Riesgos | Cómo se calcula | ¿Implementada? |
|---|---|---|---|---|---|---|---|
| 1 | Rotación de stock entre pasadas | **Parcial.** La BD solo guarda la última foto; la historia está en los JSONL archivados. `product_stock_log` tiene 0 filas | Medible en 77.0 % (29,304). **Con alguna baja: 3.1 % (1,169)**. En la ventana 25–30 sep, el 95.5 % de los listados no movió el stock | **Alta en precisión, baja en recobrado.** Las bajas son 8.7 veces más frecuentes donde hay rotación de inventario privado ≥ 50 (31.3 % frente a 3.6 %). Solo el 2.4 % son cargas en bloque de un proveedor. Stock idéntico en todas las variaciones: 0.3 % de las bajas | Un producto que se agota desaparece del índice: 1 solo producto con stock 0 en la última observación; las caídas a 0 no se ven. Relleno (≥ 10,000 o 999/1000/9999) en el 5.9 %. Ventana de 5 días. Mide ventas por **cualquier** canal: la cabeza trae repuestos B2B con 100–300 u bajadas | Σ bajas de stock entre observaciones separadas ≥ 6 h, sin relleno ni caídas a 0 desde > 20, por listado vendible; suma por clúster → `min(1, log10(1+u)/2)` | **Sí** (`sellability_stock`). Crece con el censo diario (D-523) |
| 2 | Inventario privado | **Sí**, en `raw_data.private_product_inventories` (`user_id`, `stock`, `last_quantity_separed`, `variation_id`, `product_id`, `user`) | 3.15 % con usuarios (1,198); 2.16 % con rotación > 0 (822); 421 con ≥ 50 u | **Media-alta.** La semántica sigue inferida (H-414, H-421), pero hoy la corrobora el stock: las bajas de stock del catálogo son 8.7 veces más frecuentes con rotación privada ≥ 50. El stock privado también baja entre pasadas (543 de 7,756 pares) | Escasa. Es a la vez demanda y competencia entre dropshippers (H-281). 12,479 de 22,560 entradas tienen stock = separado (rotación 0) | Ya lo calculan `demand_users`/`demand_units` (sat-v1). `vend-v1` lo recalcula con `ranking.load_demand_features` → `min(1, log10(1+rot)/3)`, piso 0.2 si hay algún usuario | **Sí** (`sellability_private`) |
| 3 | Banda de precio que paga la pauta | **Sí.** Costo = `value_sale_price` (mediana del precio del proveedor); el sugerido no se usa (D-472 (a)) | 100 % con costo. **73.6 % en la banda 15,000–60,000** (28,018); 7.8 % por debajo; 15.2 % entre 60 y 100k; 3.4 % entre 100 y 150k | **Alta como dato.** Como señal de demanda, **no**: lo barato rota más (bajas de stock: 5.1 % a 10–15k, 3.6 % a 30–60k, 2.7 % a 100–150k). La banda es un prior económico (ticket contraentrega 60–150k, research 07), no una medición de ventas | Castiga lo barato que sí rota (belleza de 8–14k). En la validación el precio separa al revés (AUC 0.43) | 15–60k → 1; 10–15k y 60–100k → 0.6; 5–10k y 100–150k → 0.3; resto → 0.1 | **Sí** (`sellability_price`), con peso 0.25 y marcada como prior |
| 4 | Presentación del proveedor | **Casi no.** `deep` trae 1 foto (máx. 1 en los 611,592 ítems) y ninguna descripción. El índice no trae video ni `image_ia` (solo aparece en la búsqueda IA, H-539). Las galerías solo vienen de la importación de junio (55 % con ≥ 2 fotos, frente a 0.0 % en las altas `deep`) | Dropi Cup en el título: 318 (0.8 %). Galería: solo las altas de junio (10.8 % del catálogo). Descripción > 50 caracteres: 2.7 %. `user_verified`: se conoce en 273 de 8,181 cuentas | **Baja.** Dropi Cup se asocia a más ventas (7.5 % con bajas frente a 3.9 %), pero cubre 0.8 %. La galería está confundida con el origen. El plan «SUPPLIER PREMIUM» lo tiene el 97.5 % de los productos. `photo_content` marca «no es foto de producto» en el 1.4 %, que rota **más** (8.6 %, 10.7 % con inventario privado): son las fotos «PRIVADO» de productos reservados | Sesgo de origen, nulos que no son «no» | — | **No.** Solo `dropi_cup` va al desglose, sin peso |
| 5 | Categoría y público | **Sí.** `clusters_v2.category_primary` y `type_kind` (`tipo-v2`) | 98.0 % con categoría (760 sin ella); 100 % con afinidad (la de «sin categoría» también se midió) | **Media.** La tabla sale de dos tasas medidas por categoría: inventario privado y bajas de stock, encogidas hacia la global. Ninguna categoría grande depende de pocos proveedores (top-1 ≤ 12.5 %), salvo Sex Shop (60 %) y Ferretería y Cacharro (13 cuentas) | Mide la categoría, no el artículo: los repuestos de Herramientas heredan la afinidad alta de la categoría si `tipo-v2` no los marca insumo | afinidad = √(razón inv. privado × razón bajas), encogida con A = 300; × 0.41 si `type_kind = insumo` → `clip((af − 0.5)/1.0, 0, 1)` | **Sí** (`sellability_category`) |

**Puntuación combinada `vend-v1`** (0–100; pesos **prior** a recalibrar con los votos humanos del agente-muestra-votos):

```
demanda = 1 − (1 − stock)·(1 − privado)          # «o» ruidoso: las dos miden unidades que salen
sellability_score = 100·(0.45·demanda + 0.30·categoría + 0.25·precio)
```

## 1. Rotación de stock entre pasadas (señal 1)

### 1.1 Dónde está el stock

- `products.raw_data` guarda el ítem del índice `v4/index` de la **última** pasada. El loader lo sobrescribe.
  - Stock en `warehouse_product[].stock` (SIMPLE) y en `variations[].stock` y
    `variations[].warehouse_product_variation[].stock` (VARIABLE).
  - No hay `stock` ni `total_stock` de primer nivel: `total_stock` solo lo trae la búsqueda IA (H-539).
  - Muestra: [`00-claves-raw-data.txt`](senales-vendibilidad/00-claves-raw-data.txt) y
    [`01-stock-en-bd.txt`](senales-vendibilidad/01-stock-en-bd.txt).
- `product_stock_log`: **0 filas** (01).
- La historia está en los **JSONL archivados**, uno por tramo de offsets, con `capture_timestamp` por ítem.
  - [`extraer_observaciones.py`](senales-vendibilidad/extraer_observaciones.py) los lee en streaming y saca una fila
    por observación: 611,592 observaciones de 233,045 productos en 141 s
    ([`extraer-log.txt`](senales-vendibilidad/extraer-log.txt); claves en
    [`claves-jsonl.tsv`](senales-vendibilidad/claves-jsonl.tsv)).
  - El CSV (13 MB) queda fuera de git: se rehace con el script.
- Importación de junio: en la BD solo quedan con la foto de junio los 7,870 productos que el `deep` no volvió a ver.
  El resto se sobrescribió. De mayo y junio solo hay 717 observaciones (JSONL fallidos de DropTools).

### 1.2 Cobertura

De [`07-rotacion.md`](senales-vendibilidad/07-rotacion.md), con [`analizar_rotacion.py`](senales-vendibilidad/analizar_rotacion.py):

| Pasada | Observaciones | Productos | Desde–hasta (UTC) |
|---|---:|---:|---|
| junio | 717 | 717 | 05-17 – 06-01 |
| p1 | 190,203 | 154,102 | 09-25 12:35 – 09-26 04:05 |
| p2 | 208,816 | 154,509 | 09-26 04:07 – 09-28 12:49 |
| p3 | 211,856 | 154,651 | 09-28 12:50 – 09-30 20:20 |

- Cada pasada ve ≈ 66 % de los productos (orden aleatorio).
- **≥ 2 pasadas: 169,283 productos (72.6 %)**; ≥ 3 pasadas: 61,506 (26.4 %); las tres `deep` y junio: 145.
- Separación mediana entre observaciones consecutivas: 42.5 h (p10 7.7 h, p90 66.7 h).
- En los entregables de `cv2.8` ([`08-rotacion-calidad.md`](senales-vendibilidad/08-rotacion-calidad.md) §3):
  96.6 % tienen algún listado observado y **77.1 % algún listado medible**.

### 1.3 Deltas y calidad

- **Pares válidos: 297,448** (≥ 6 h, sin relleno):
  - 96.6 % iguales;
  - **2.9 % bajan** (8,494): 1–9 u 2.1 %, 10–49 u 0.6 %, ≥ 50 u 0.2 %;
  - 0.5 % suben (1,502 reposiciones).
- Bajas: p50 3 u, p90 33 u. Subidas: p50 2 u, p90 157 u.
- Por producto, 95.5 % sin movimiento. **Con alguna baja: 6,634 (3.9 %)**; con ≥ 10 u, 1,975 (1.2 %); con ≥ 50 u,
  581 (0.3 %).
- Entre los que bajan: p50 1.3 u/día, p90 15.3 u/día.
- **Caídas a 0: ninguna.** Solo 1 producto tiene stock 0 en su última observación: el índice no lista lo agotado, así
  que un producto que se vende hasta 0 desaparece y la venta más grande no se ve.
- Relleno: 5.9 % de los productos (exactamente 1000: 3.4 %; ≥ 10,000: 2.0 %).
- Valores más repetidos: 100 (39,245 productos), 200, 1000, 99, 500.
- Repetidos dentro de una pasada (< 6 h, mediana 4.1 h): 98.6 % iguales y 1.2 % bajan (08 §1).
- **Actualización a mano o en bloque** (08 §2): solo 204 de 8,494 bajas (2.4 %) vienen de un proveedor que, en el mismo
  intervalo, bajó ≥ 50 % de sus ≥ 5 productos observados (45 casos proveedor × intervalo). Hay 1,241 proveedores con
  alguna baja; los 10 primeros aportan el 11.6 % de las bajas y los 50 primeros, el 32.3 %.
- **Stock compartido entre variaciones** ([`18-variaciones.txt`](senales-vendibilidad/18-variaciones.txt)): 23 de
  6,634 productos con bajas (0.3 %) y 1.1 % de las unidades.
  - Los VARIABLE con el mismo stock en todas las variaciones casi nunca bajan (0.2 %): es stock de relleno sin mantener.
  - Los VARIABLE con stock por variación bajan en el 8.8 %, y los SIMPLE en el 3.4 %.

### 1.4 Validación con casos (07 §6)

| Grupo | Productos medibles | Con alguna baja | Bajas ≥ 10 u |
|---|---:|---:|---:|
| Sin inventario privado | 165,227 | 3.6 % | 1.0 % |
| Inventario privado, rotación 0 | 1,297 | 5.1 % | 1.5 % |
| Rotación privada 1–49 | 1,575 | 15.4 % | 5.0 % |
| **Rotación privada ≥ 50** | 1,262 | **31.3 %** | **18.9 %** |

- **Inventario privado:** las dos señales se corroboran (8.7 veces más bajas; 19 veces más bajas ≥ 10 u).
- **Más proveedores:**
  - Por **listado**, no rota más: k = 1 3.8 %, k = 2 4.3 %, k 3–4 4.2 %, k 5–10 4.2 %, k > 10 3.0 %.
  - Por **clúster**, sí ([`17-resultado-cv28.txt`](senales-vendibilidad/17-resultado-cv28.txt) (b)): con alguna baja
    entre los medibles, k = 1 4.1 %, k = 2 7.3 %, k = 3 9.7 %, k = 4 12.6 %, k ≥ 5 19.3 %.
  - Las ventas de un producto se reparten entre sus proveedores: lo saturado vende más en total, no por listado.
- **Tipo** (entregables): héroe 4.3 % con bajas, catálogo 3.2 %, insumo 2.9 %. Con ≥ 10 u: 1.4 %, 0.9 % y 0.1 %.

### 1.5 Conclusión

- **Usable ya como señal escasa y precisa.** Donde hay una baja, casi siempre es una venta:
  - la corrobora el inventario privado;
  - pocas bajas vienen en bloque;
  - el ruido a 4 h es de 1.2 %.
- Pero en 5 días solo el 3.1 % de los entregables muestra alguna. La ausencia de baja no es evidencia de que no se
  venda: puede ser relleno, que se agotó y salió del índice, o que la ventana es corta.
- Con el censo diario por proveedor (D-523) la ventana crece y el recobrado sube; el comando es el mismo.
- **Riesgo:** mide ventas por cualquier canal. En la cabeza de `vend-v1` salen repuestos y herramientas B2B con
  100–300 u bajadas: «caja de clavo roscado x100», «kit reparador de bisagras», «máscara de soldadura».

## 2. Inventario privado (señal 2)

De [`03-inventario-privado-cv28.txt`](senales-vendibilidad/03-inventario-privado-cv28.txt).

- Campos de cada entrada: `user_id`, `user` (id y nombre del dropshipper), `stock`, `last_quantity_separed`,
  `variation_id`, `product_id`. El nombre del usuario nunca sale de la BD.
- Catálogo activo `PRODUCT`: 5,688 de 240,317 productos (2.37 %) con entradas; 22,560 entradas de 3,366 usuarios.
  - Stock menor que lo separado: 9,901 entradas; igual: 12,479; mayor: 178. Stock 0: 1,922.
  - Del propio proveedor: 3.
  - Separado: p50 100 u, p90 1,000 u.
- Entregables de `cv2.8` (`demand_*` de sat-v1): 1,199 con usuarios (3.15 %), 822 con rotación > 0 (2.16 %), 421 con
  ≥ 50 u. Entre los que tienen usuarios: 1 usuario en la mediana (p99 6); rotación p50 11 u, p90 300 u.
- **Significado:** stock que un dropshipper separa del proveedor para venderlo él. Se infiere de la forma de los datos
  (H-414); ninguna fuente pública lo explica (H-421).
- **Relación con la rotación:** la más fuerte medida (§1.4). Además, el stock privado baja entre pasadas en 543 de 7,756
  pares (7.0 %) y sube en 90 ([07 §7](senales-vendibilidad/07-rotacion.md)).
- También es competencia: H-281 midió 12.0 % de clústeres con ≥ 3 identidades entre los que tienen inventario privado,
  frente a 5.2 %.

## 3. Banda de precio que paga la pauta (señal 3)

De [`04-banda-precio-cv28.txt`](senales-vendibilidad/04-banda-precio-cv28.txt).

- **Banda propuesta:** costo de 15,000 a 60,000 COP. Con un precio de venta de 2.5–4 veces el costo, el ticket
  contraentrega queda en 37,500–240,000 COP. Research 07 da una ventana de venta de 60,000–150,000 y un costo de
  ≈ 20,000–60,000. Los productos que le gustaron al dueño cuestan 15,500–39,677 COP.
- **Entregables de `cv2.8`:**
  - 28,018 en la banda (73.6 %);
  - 2,976 por debajo de 15k (7.8 %);
  - 5,773 entre 60 y 100k (15.2 %);
  - 1,280 por encima de 100k (3.4 %);
  - ninguno sobre 150k, porque la compuerta de `ranking-v4f` ya los saca.
- **Por categoría** (04, tabla completa):
  - dentro de la banda: Bienestar 85.6 %, Ropa Deportiva 82.5 %, Mascotas 82.6 %, Salud 78.8 %;
  - fuera, sobre todo por arriba: Moda 66.3 % (mediana 46,000), Deportes 61.5 % (45,000), Bisutería 66.5 %;
  - fuera por abajo: Belleza (533 bajo 15k, mediana 25,000) y Libros (97 bajo 15k).
- **¿La banda separa demanda?**
  - Clústeres con 1 ≤ k ≤ 4 con rotación privada ≥ 50: < 15k 1.65 %, 15–60k 1.14 %, 60–100k 0.63 %,
    100–150k 0.50 %, > 150k 0.32 %.
  - Listados con bajas de stock: 5–10k 4.6 %, 10–15k 5.1 %, 15–30k 4.4 %, 30–60k 3.6 %, 60–100k 3.7 %,
    100–150k 2.7 %.
  - Lo caro rota menos, como en H-521, pero **lo barato rota más, no menos**. El piso de 15k no sale de la demanda: es
    economía de la pauta (flete y CPA fijos frente a un ticket bajo).

## 4. Presentación del proveedor (señal 4)

De [`05-presentacion-catalogo.txt`](senales-vendibilidad/05-presentacion-catalogo.txt),
[`10-presentacion-banderas.md`](senales-vendibilidad/10-presentacion-banderas.md) y
[`11-proveedor-verificado.txt`](senales-vendibilidad/11-proveedor-verificado.txt).

| Campo | Existe | Cobertura (activos `PRODUCT`) | ¿Se asocia a ventas? (bajas de stock entre medibles) |
|---|---|---|---|
| Fotos de la galería | solo altas de junio | junio: 55 % con ≥ 2 fotos; `deep`: 0.0 % (33 de 214,413) | en junio, 1 foto 2.0 % frente a 5+ fotos 4.0 %; confundido con el origen |
| Video | **no** en el índice | — | (341 ítems con «video» en el texto, p. ej. «cámara de video») |
| Descripción | `deep` no la trae (0 con > 50 caracteres en los 611,592 ítems) | 2.7 % (junio) | 3.9 % frente a 3.9 %: no |
| `image_ia` | **no** en el índice (solo búsqueda IA) | — | — |
| «Dropi Cup» en el título | sí | 1,039 (0.4 %); 318 entregables | **7.5 % frente a 3.9 %**; inv. privado 3.0 % frente a 1.7 % |
| «premium/exclusivo/original» en el título | sí | 1.1 % | 5.9 % frente a 3.9 % |
| Plan del proveedor | sí | «SUPPLIER PREMIUM» en el 97.5 % | sin variación útil |
| `suppliers.user_verified` | 273 cuentas con valor; 7,908 NULL | 18.9 % de productos con verificado = sí | 6.0 % frente a 3.4 %, pero NULL ≠ no (solo se enriquecieron cuentas de junio) |
| `photo_content` (`foto-siglip-lr-v1`) | sí | 219,447 productos; 1.4 % «no es foto de producto» | **al revés**: 8.6 % con bajas y 10.7 % con inv. privado. Son fotos «PRIVADO» de productos reservados |

- **Conclusión:** no hay una señal de presentación confiable con los datos de hoy.
- Para medirla hace falta el detalle del producto (galería, video y descripción: endpoint de detalle o importación
  tipo junio) o la búsqueda IA (`image_ia`, `total_stock`).
- «Dropi Cup» queda como dato informativo en `sellability_breakdown.info`.

## 5. Categoría y público (señal 5)

De [`13-afinidad.md`](senales-vendibilidad/13-afinidad.md) (tabla completa) y
[`16-concentracion-categoria.txt`](senales-vendibilidad/16-concentracion-categoria.txt), con
[`afinidad_categoria.py`](senales-vendibilidad/afinidad_categoria.py) → `saturation_engine/services/sellability_params/vend-v1.json`.

| Categoría | Clústeres k 1–4 | % inv. privado | % con baja de stock | Afinidad | Puntaje | Entregables |
|---|---:|---:|---:|---:|---:|---:|
| Herramientas | 5,857 | 5.09 % | 6.6 % | 1.59 | 1.00 | 1,234 |
| Bienestar | 8,184 | 4.91 % | 6.2 % | 1.51 | 1.00 | 2,868 |
| Salud | 5,319 | 5.28 % | 5.7 % | 1.49 | 0.99 | 1,513 |
| Libros | 560 | 4.82 % | 6.5 % | 1.35 | 0.85 | 417 |
| Bisutería | 6,460 | 3.36 % | 5.0 % | 1.14 | 0.64 | 2,451 |
| Mascotas | 2,068 | 4.45 % | 3.8 % | 1.12 | 0.62 | 455 |
| Belleza | 15,505 | 4.14 % | 3.6 % | 1.07 | 0.57 | 3,650 |
| Hogar | 13,365 | 3.19 % | 4.2 % | 1.01 | 0.51 | 2,423 |
| Moda | 17,363 | 2.84 % | 4.2 % | 0.96 | 0.46 | 5,324 |
| Cocina | 6,754 | 3.06 % | 3.5 % | 0.92 | 0.42 | 823 |
| Tecnología | 13,016 | 2.94 % | 3.0 % | 0.83 | 0.33 | 2,560 |
| Sex Shop | 3,143 | 4.01 % | 1.7 % | 0.77 | 0.27 | 1,033 |
| Vehículos | 6,429 | 2.24 % | 3.1 % | 0.75 | 0.25 | 2,618 |
| Otro | 6,116 | 1.80 % | 2.6 % | 0.62 | 0.12 | 1,335 |
| Juguetería | 6,653 | 2.07 % | 1.8 % | 0.56 | 0.06 | 2,009 |
| Piñatería | 867 | 0.92 % | 1.0 % | 0.46 | 0.00 | 200 |
| Ferretería y Cacharro | 1,195 | 0.08 % | 0.0 % | 0.20 | 0.00 | 399 |

(Selección hecha a mano de la tabla completa; los números son los del script.)

- **Método:**
  - dos tasas medidas por categoría: inventario privado por clúster (1 ≤ k ≤ 4) y alguna baja de stock por listado
    medible;
  - cada una se encoge hacia la global (3.28 % y 3.94 %) con 300 pseudo-observaciones y se divide por ella;
  - afinidad = media geométrica de las dos razones;
  - puntaje = `clip((afinidad − 0.5)/1.0, 0, 1)`: afinidad 1.0 → 0.5.
- **Público (`tipo-v2`):** factor medido igual:
  - héroe 1.06 (3.54 % inv. privado, 4.1 % bajas);
  - catálogo 0.81 (2.50 %, 3.4 %);
  - **insumo 0.41** (0.49 %, 2.1 %).
  - Solo se aplica el de insumo, el público B2B. Catálogo frente a héroe ya lo separa la vista de `tipo-v2`.
- **Concentración (16):** la tasa de Herramientas no viene de pocos proveedores (155 proveedores con inventario
  privado, top-1 6.0 %, top-5 18.5 %); la de Bienestar tampoco (top-1 9.0 %). Sex Shop sí (top-1 60.3 %) y Ferretería
  y Cacharro tiene 13 cuentas: el encogimiento modera esas dos.
- **Lectura:** los datos no respaldan «Herramientas = variedades». Es la categoría con más inventario privado y más
  bajas, y no depende de pocos proveedores. Los repuestos, baldes y caretas se separan dentro de la categoría, con
  `tipo-v2` (insumo), no con la categoría (§8).

## 6. Implementación `vend-v1`

- **Migración `0034_winner_sellability`**, después de la hoja `0033_merge_20260928_1713` (comprobada con
  `showmigrations` a las 16:36). Añade a `winners_v2`, nullable y sin default:
  - `sellability_score` (0–100);
  - `sellability_stock`, `sellability_private`, `sellability_price` y `sellability_category` (0–1);
  - `sellability_version` y `sellability_breakdown` (JSON).
  - Aplicada en `mse_dev` a las 16:36: `py manage.py migrate saturation_engine 0034`.
- **Servicio:** `saturation_engine/services/winners_v2/sellability.py`; parámetros en
  `saturation_engine/services/sellability_params/vend-v1.json`, generados por `afinidad_categoria.py`.
- **Comando:**
  `score_sellability --build <b> [--version vend-v1] [--history-dir raw_data/processed] [--no-stock] [--dry-run] [--clear] [--json-out]`.
  - Idempotente, un `UPDATE` por lote.
  - Solo escribe `sellability_*` del build pedido.
  - `--version` reemplaza la opción de Django, como `build_supplier_groups`.
  - Sin `raw_data/processed` (un worktree), avisa y deja `sellability_stock` en NULL.
- **API:** `sellability` en la tarjeta (`/api/v2/winners/`) y en `winner_detail` (`/api/v2/clusters/<id>/`):
  `{version, score, stock, private, price, category, breakdown}`. `None` si el build no se midió.
  - **No cambia el orden ni los filtros.** El test lo comprueba: el último de la lista con puntuación 99 no se mueve.
- **Tests:** `tests/test_sellability.py`, 13 tests:
  - funciones puras: stock de un ítem, relleno, pares, puntajes, afinidad e insumo, combinación;
  - historia desde gz;
  - comando: todas las señales, idempotencia, que no toca `rank_v2` ni `winner_score`, `--dry-run`, `--no-stock`,
    `--clear`, errores;
  - API.
  - 154 passed en las suites de API, vigencia, explorador y ranking; **suite completa: 1,733 passed** en 106.7 s (16:43–16:45).

## 7. Resultado en `cv2.8`

- Escritura a las 16:37: 142,465 filas en 60.5 s ([`cv2.8/escritura.json`](senales-vendibilidad/cv2.8/escritura.json)).
  El dry-run previo está en `cv2.8/dry-run.json`.
- **Idempotencia:** segunda corrida con `--batch-size 3000` a las 16:39. Huella md5 de las columnas `sellability_*`
  igual antes y después: `d70f71fe1a9d86e97e48f0ab6570f290` ([`14-checksum.txt`](senales-vendibilidad/14-checksum.txt)).
- **Entregables** ([`17-resultado-cv28.txt`](senales-vendibilidad/17-resultado-cv28.txt) (a)):
  - stock medible 77.0 %; con baja 3.07 % (1,169);
  - inventario privado 3.15 % (1,198); alguna de las dos, **5.75 % (2,188)**; ambas, 179;
  - precio en banda 28,018; Dropi Cup 318.
- **Puntuación en los entregables:** p10 25.0, p50 38.6, p90 55.0, máximo 100.
  - Por tipo, p50: héroe 38.6, catálogo 38.6, insumo 25.0.
  - Por categoría, p50: Bienestar 55.0, Salud 54.8, Herramientas 55.0, Belleza 42.0, Tecnología 34.8,
    Juguetería 26.8.
- **Frente al orden actual:** correlación de Pearson con −`rank_v2` de 0.07. Media: top-100 44.1, top-1000 40.1,
  todos 37.8. Es información nueva, casi independiente del orden de `ranking-v4f`.
- **Cabeza por puntuación** (17 (e)): suplementos con 100–190 u bajadas o varios usuarios de inventario privado
  («clean nutra thyroid support», «cayenne pepper», «colla smile», «umex bálsamo», «spray de algas»). También
  herramientas B2B con 100–300 u bajadas (clavos, bisagras, máscara de soldadura): el riesgo de §1.5.

## 8. Validación rápida

De [`15-validacion.md`](senales-vendibilidad/15-validacion.md), con
[`validar_vendibilidad.py`](senales-vendibilidad/validar_vendibilidad.py). Los veredictos son del orquestador
(`scripts/exp/dropi_probe_page.py`). La etiqueta consumo o variedades de las 72 cabezas es **a mano** del
agente-senales, leyendo solo el título, antes de mirar la puntuación.

| Grupo | n | Puntuación p50 | AUC frente a los 38,047 entregables |
|---|---:|---:|---:|
| 12 únicos confirmados, cuidado | 12 | 66.9 | 0.87 |
| 10 únicos confirmados, gadgets | 10 | 77.8 | 0.95 |
| 19 falsos únicos (saturados en Dropi: se venden) | 19 | 64.8 | 0.71 |
| Cabezas de consumo (belleza, bienestar, salud) | 33 | 54.8 | 0.71 |
| Cabezas de variedades o B2B (fundas, repuestos, baldes, decoración) | 39 | 34.8 | 0.53 |

- **Consumo frente a variedades/B2B en las cabezas: AUC 0.67.** Por componente:
  - categoría 0.79;
  - stock 0.52 y privado 0.49: casi ninguna cabeza tiene evidencia de demanda (3 con bajas, 1 con inventario privado
    de 72);
  - **precio 0.43**, al revés: 8 de las 11 cabezas de consumo de Belleza cuestan 7,800–14,040 y caen bajo la banda.
- **Belleza** (p50 32.0) queda **por debajo** de las cabezas de Herramientas (p50 55.0). Balde recolector, cautín,
  careta, sonda pasacables y cuña de bomba de aire puntúan 55.0 (categoría 1.0 y precio 1.0) sin ninguna evidencia de
  demanda.
  - Solo bajan los 4 que `tipo-v2` marca insumo: maíz vitamínico, válvula solenoide, tapa de fumigadora y mimbre
    (19.6–29.6).
  - Tecnología (fundas, carcasas) queda en 24.8–34.8 y Hogar (llaveros, individuales, cuadro) en 22.9–51.2.
- **Los saturados** (proyector astronauta, Truly, medias térmicas…) puntúan por encima del entregable típico
  (AUC 0.71): lo que muchos venden, se vende.
- **Los únicos confirmados** puntúan todavía más alto (0.87–0.95), pero hay **sesgo de selección**: salieron del lote
  «héroe con demanda» de `cv2.7`, y 16 de 22 tienen inventario privado.
- **Veredicto:** la puntuación ordena en la dirección esperada entre grupos amplios. No cumple «belleza por encima de
  baldes» en las cabezas de hoy, por dos causas medidas:
  1. la afinidad de Herramientas, que los datos respaldan;
  2. la banda de precio, que es un prior, no una medición.
  - Los pesos y el piso de precio no se retocaron sobre estas 72 cabezas para no sobreajustar: eso lo deciden los
    votos humanos (D-613).

## 9. Qué no se hizo y por qué

- **Presentación (señal 4):** no hay dato con cobertura. Ver §4.
- **No se tocó el orden ni los filtros de la API**, como pidió el orquestador.
- **`cv2.9`:** no se corrió. Hay que correr `score_sellability --build cv2.9` después de `score_winners_v2`,
  sat-v1 y `tipo-v2`, desde el checkout principal (necesita `raw_data/processed`). Tarda ≈ 1 min y ≈ 0.3 GB. Un
  `score_winners_v2 --rebuild` borra las columnas junto con la fila.
- `droptools_db` (la foto de junio antes de sobrescribirse) no se consultó: pide credenciales de la BD de DropTools.

## 10. Reproducción

```bash
# medición (desde el worktree; los JSONL del checkout principal)
S=<scratchpad>
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 py docs/evidencia/senales-vendibilidad/extraer_observaciones.py \
  --raw-dir C:/Users/guerr/Documents/market-saturation-engine/raw_data --extra <3 JSONL de DropTools/…/failed> \
  --out $S/obs.csv.gz --census-out $S/claves.tsv
PYTHONIOENCODING=utf-8 py .claude/skills/mse-contexto/scripts/sql_ro.py \
  -f docs/evidencia/senales-vendibilidad/06-mapa-producto-cluster-cv28.sql > $S/mapa_cv28.txt
cd docs/evidencia/senales-vendibilidad
py analizar_rotacion.py --obs $S/obs.csv.gz --mapa $S/mapa_cv28.txt --per-product $S/rot_por_producto.csv > 07-rotacion.md
py analizar_rotacion_2.py --obs $S/obs.csv.gz --por-producto $S/rot_por_producto.csv --mapa $S/mapa_cv28.txt > 08-rotacion-calidad.md
py analizar_presentacion.py $S/banderas.txt $S/rot_por_producto.csv > 10-presentacion-banderas.md   # banderas = salida de 10-*.sql
py afinidad_categoria.py 12-afinidad-entrada.txt $S/rot_por_producto.csv 09-categoria-inventario-privado.txt \
  --out ../../../saturation_engine/services/sellability_params/vend-v1.json > 13-afinidad.md
py analizar_variaciones.py $S/obs.csv.gz $S/rot_por_producto.csv > 18-variaciones.txt
# implementación
py manage.py migrate saturation_engine 0034
py manage.py score_sellability --build cv2.8 --version vend-v1 \
  --history-dir C:/Users/guerr/Documents/market-saturation-engine/raw_data/processed --json-out …/cv2.8/escritura.json
PYTHONPATH=scripts/exp py docs/evidencia/senales-vendibilidad/validar_vendibilidad.py --build cv2.8 > …/15-validacion.md
```
