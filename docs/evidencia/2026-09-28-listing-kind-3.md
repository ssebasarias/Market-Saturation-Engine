# Evidencia · `listing_kind` — despacho, pedido y productos digitales (agente-higiene-3, H-415)

Rama `fix/listing-kind-3` (worktree `C:\Users\guerr\Documents\mse-wt-higiene3`, desde `desarrollo@b29b66d`),
BD `mse_dev` (docker `market-saturation-engine-db-1`, puerto 5434). Todas las consultas de este documento son
de solo lectura (`py .claude/skills/mse-contexto/scripts/sql_ro.py`); no se escribió nada en la BD.
Código: `saturation_engine/services/listing_filter.py`. Documentación de reglas: [`docs/hygiene.md`](../hygiene.md) §3.

## 0. Punto de partida (H-415, 2026-09-27 22:41)

**193,601** listings activos `PRODUCT`; el hallazgo cita como ruido no marcado: 16 títulos con patrón de
servicio (despacho/envío prioritario/flete/pedido), 44 con patrón digital (ebook, pdf, libro digital, curso online,
audiolibro) y 297 con precio ≤ 100 COP. Da como ejemplos concretos: `156592` «DESPACHO EXPRESS & PRIORITARIO»,
`577848` «DESPACHO ASEGURADO», `1909466` «PEDIDO», `2244985` «40 días de viaje en silencio», `2245087` «Millonario
Instantaneo +40 Dias de Viaje».

## 1. Medición de daño (solo lectura)

### 1.1 «despacho …» que hoy quedan `PRODUCT`

```sql
SELECT product_id, title, sale_price, supplier_id FROM products
WHERE is_active AND listing_kind = 'PRODUCT' AND lower(title) ~ '^\s*(?:x\s+|\+\s*)?despacho\y'
ORDER BY product_id;
```
(Nota: PostgreSQL ARE usa `\y` para borde de palabra, no `\b` — `\b` es un carácter de retroceso literal y nunca
hace match contra texto normal; confirmado con `SELECT 'ab' ~ '^a\b'` → `false`, `'^a\y'` → `true`. `classify_listing`
usa el módulo `re` de Python, donde `\b` sí es borde de palabra; no hay error ahí.)

6 filas: `156592` DESPACHO EXPRESS & PRIORITARIO, `188091`/`359407`/`2077132` Despacho Express, `577848` DESPACHO
ASEGURADO, y **`989878` Despacho Gafas** (85,000 COP) — este último es un producto real (un despachador/estuche de
gafas), no una tarifa: no debe atraparse.

### 1.2 «PEDIDO» como título completo

```sql
SELECT product_id, title, sale_price FROM products
WHERE is_active AND listing_kind = 'PRODUCT'
  AND lower(trim(title)) ~ '^(?:x\s+|\+\s*)?pedidos?(\s+[0-9]+)?$'
ORDER BY product_id;
```
1 fila: `1909466` PEDIDO (18,200 COP). No hay «PEDIDO #NNN» ni «PEDIDOS» en el catálogo actual.

### 1.3 Productos digitales (ebook / libro digital / curso online / audiolibro / infoproducto)

Primero sin ancla, para ver qué produce ruido:
```sql
SELECT product_id, title, sale_price FROM products
WHERE is_active AND listing_kind = 'PRODUCT'
  AND lower(title) ~ '(ebook|e-book|pdf|curso\s+online|curso\s+virtual|audiolibro|libro\s+digital|libro\s+electronico|infoproducto)';
```
**49 filas**, casi todas ruido: «**Notebook**» (mesas, básculas, soportes — 20+), «**Reebook**»/«REBOOK» (calzado,
20+, la marca deportiva mal escrita), y kits de perfumería que incluyen un ebook de regalo pegado sin espacio
(«Kit 2 l **x2Ebook**+3 perfumes+perfumero», 10 variantes) — un combo físico real, no debe atraparse. Solo 4 son
ebooks genuinos: `249649`, `357059`, `695945`, `1804308`.

Con la regla que se implementó (la palabra clave **encabeza** el título, igual que el resto del archivo, D-034):
```sql
SELECT product_id, title, sale_price FROM products
WHERE is_active AND listing_kind = 'PRODUCT'
  AND lower(title) ~ '^(?:x\s+|\+\s*)?(?:e-?book|libro\s+digital|libro\s+electronico|curso\s+(?:online|virtual|digital|en\s+linea)|audio\s?libro|infoproducto|pdf)\y';
```
**Exactamente las mismas 4 filas** (el ancla al inicio ya descarta notebook/reebook/los combos de perfume sin tocar
nada más):

| product_id | title | sale_price |
|---|---|---|
| 249649 | E-book Familias Digitales Bien Conectada | 15,500 |
| 357059 | Ebook By DentiSalud | (vacío) |
| 695945 | ebook | 50,000 |
| 1804308 | E-book "Detailing Exprés" Digital | 1,500 |

`curso online/virtual`, `audiolibro`, `libro digital/electrónico`, `infoproducto` no tienen ningún título que
**empiece** por ellos hoy (0 filas cada uno); se dejaron en el código porque son la misma familia de producto y el
hallazgo los cita explícitamente — quedan listos para cuando aparezcan, sin encabezar hoy nada más y sin migración.

**Prueba adicional de falsos positivos** (sustantivos que contienen la subcadena sin encabezar el título):
```sql
SELECT product_id, title, sale_price FROM products
WHERE is_active AND listing_kind='PRODUCT'
  AND lower(title) ~ '(curso|audiolibro|audio\s?libro|descargable|libro\s+digital|libro\s+electronico|infoproducto|en\s+pdf)';
```
3 filas: `378330` «Gel Depilatoria Orgánica En Frío +CURSO» (combo físico con curso de regalo, no debe atraparse),
`393592` «Vital Procolágeno **PRECURSOR** del colágeno» (¡«precursor» contiene la subcadena «curso»! confirma por
qué el ancla al inicio es obligatoria), `2011590` «Paquete completo de cursos taladro» (1 COP, ambiguo — se deja
`PRODUCT` por el principio conservador del archivo, D-034).

### 1.4 Corrección de un supuesto de H-415: los dos «productos digitales» de ejemplo son libros físicos reales

`2244985` («40 días de viaje en silencio») y `2245087` («Millonario Instantaneo +40 Dias de Viaje») no contienen
ninguna palabra de la lista (ebook/pdf/curso/audiolibro/libro digital) y no deberían atraparse por una regla de
título. Se investigó por qué H-415 los describe como «producto digital»:

```sql
SELECT product_id, title, sale_price, raw_data->'user'->>'store_name' AS store, raw_data->'categories' AS cats,
       weight, length, width, height
FROM products WHERE is_active AND listing_kind='PRODUCT'
  AND raw_data->'user'->>'store_name' = 'Mercado Libros'
ORDER BY product_id;
```
**251 filas**, ambos productos entre ellas. La tienda «Mercado Libros» vende libros de autoayuda/ficción/negocios
reales y conocidos («El Principito», 4 tomos de Harry Potter, «Padre Rico Padre Pobre», «El Arte de la Guerra»…),
precios 10,900–75,000 COP típicos de un libro físico, y donde el peso/dimensiones existen son siempre el mismo
formato de bolsillo (`1.00 kg, 1×16×21 cm` en ~40 de las 251 filas; el resto sin dato, igual que estos dos). No hay
`description`, `weight` ni `dims` en ninguno de los dos casos — pero eso es la norma en esta tienda (≈ 84 % de sus
251 productos), no una señal de «digital»: usar «sin peso/dimensiones» como regla habría marcado la tienda entera
(incluidos Harry Potter y El Principito). **Conclusión: son libros físicos reales, se dejan `PRODUCT` a propósito**
(no es una laguna del código: es que el hallazgo original los caracterizó mal). Se documenta en H-461.

## 2. Reglas añadidas (`saturation_engine/services/listing_filter.py`)

| regla | tipo | patrón (sobre título normalizado, sin acentos) | encabeza el título |
|---|---|---|---|
| `dispatch_service_combo` | `SHIPPING_FEE` | `despacho` seguido de `express`/`prioritari[oa]`/`asegurado` (1 o más, en cualquier orden, con «y»/«&» opcional entre ellos) | sí |
| `order_placeholder` | `SERVICE_OR_ADJUSTMENT` | título completo `pedido(s)` opcionalmente con un número | sí (además ancla el final) |
| `ebook` / `digital_book` / `online_course` / `audiobook` / `infoproduct` | **`DIGITAL`** (kind nuevo) | `e-?book`, `libro (digital\|electronico)`, `curso (online\|virtual\|digital\|en linea)`, `audio ?libro`, `infoproducto` | sí |

`DIGITAL` es un `ListingKind` nuevo, no una reutilización de `TEST_OR_PLACEHOLDER`: un ebook **sí es un producto
vendible** con transacción real, solo que compite en un eje distinto (stock infinito, sin cadena de suministro
física) al que mide esta tubería (saturación de dropshipping físico). Al no ser `'PRODUCT'` queda excluido de
`ELIGIBLE_LISTING_KINDS` (única entrada, `services/saturation_metrics.py`) igual que los otros tres tipos, sin
tocar ningún otro archivo (ver §4).

## 3. Conteo exacto de lo que cambia (medido con la versión nueva del código, solo lectura)

Se volcó la lista completa de listings activos `PRODUCT` (`SELECT product_id, title, sale_price ...`, sin límite) y
se corrió `classify_listing` real (el del commit de esta rama) sobre cada título, en Python puro, sin tocar la BD:

```
rows processed: 194,566   (194,574 según el pie de la consulta; 8 filas sin `sale_price` numérico se
                            descartaron al parsear, no afectan el conteo de abajo)
kind counts: {'PRODUCT': 194,541, 'SHIPPING_FEE': 14, 'DIGITAL': 4, 'SERVICE_OR_ADJUSTMENT': 5, 'TEST_OR_PLACEHOLDER': 2}
```

(194,574 y no 193,601: el catálogo sigue creciendo por el scraper/loader en vivo entre las 22:41 del 27 y las 03:56
del 28; es esperado, no un error de esta medición.)

De esos 25 listings que ya no clasifican `PRODUCT`, **10 cambian por las reglas nuevas de esta rama** y **15 ya
deberían haber cambiado con las reglas viejas** (son backlog: entraron al catálogo después de la última corrida de
`normalize_products` y todavía tienen el `listing_kind='PRODUCT'` por `db_default`, no porque el código viejo los
dejara pasar — se corrigen solos en el próximo `normalize_products --only-missing`, sección 5).

**Los 10 que cambian por las reglas de esta rama** (0 falsos positivos revisados a mano, ver §1):

| product_id | título | precio | kind nuevo | regla |
|---|---|---|---|---|
| 156592 | DESPACHO EXPRESS & PRIORITARIO | 1 | SHIPPING_FEE | dispatch_service_combo |
| 188091 | Despacho Express | (vacío) | SHIPPING_FEE | dispatch_service_combo |
| 359407 | DESPACHO EXPRESS | 1,000 | SHIPPING_FEE | dispatch_service_combo |
| 577848 | DESPACHO ASEGURADO | 1 | SHIPPING_FEE | dispatch_service_combo |
| 2077132 | Despacho Express | 1 | SHIPPING_FEE | dispatch_service_combo |
| 1909466 | PEDIDO | 18,200 | SERVICE_OR_ADJUSTMENT | order_placeholder |
| 249649 | E-book Familias Digitales Bien Conectada | 15,500 | DIGITAL | ebook |
| 357059 | Ebook By DentiSalud | (vacío) | DIGITAL | ebook |
| 695945 | ebook | 50,000 | DIGITAL | ebook |
| 1804308 | E-book "Detailing Exprés" Digital | 1,500 | DIGITAL | ebook |

`989878` Despacho Gafas y los dos libros de «Mercado Libros» (§1.4) **no** están en esta lista: se revisaron a mano
y siguen `PRODUCT`, correctamente.

## 4. Precio ≤ 100 COP (no se toca)

```sql
SELECT count(*) FROM products WHERE is_active AND listing_kind='PRODUCT' AND sale_price <= 100;
```
→ 299 (era 297 el 27 a las 22:41; mismo crecimiento del catálogo). No se encontró una regla de título segura para
estos casos sin depender de margen/costo (que ya está en manos del agente-investigacion-3, D-404/D-405): se deja
**solo reportado**, sin cambio de código, como pide el encargo.

## 5. Impacto en el resto de la tubería (sin migración)

`listing_kind` es `varchar(32)` con `DEFAULT 'PRODUCT'` (migración `0003_hygiene_fields`); `"DIGITAL"` (7
caracteres) no requiere migración. Todo punto del pipeline que excluye no-producto lo hace comparando
`listing_kind = 'PRODUCT'` o filtrando por `ELIGIBLE_LISTING_KINDS = ("PRODUCT",)`
(`saturation_engine/services/saturation_metrics.py:43`, usado por `winners_v2/ranking.py`,
`winners_v2/scoring.py`, `clustering_v2/data.py`, `clustering_v2/persist.py`, `build_supplier_groups.py`,
`views/v2/*`, `pair_scorer/features_v2.py`, `label_calibration.py`, `seed_v2_demo.py`; grep completo en la
evidencia de este commit). Ninguno enumera los kinds "no producto" explícitamente, así que `DIGITAL` queda
excluido automáticamente sin tocar esos archivos. `HYGIENE_VERSION` sube de `h1` a `h2`
(`normalize_products.py`) para que `--only-missing` reprocese todo el catálogo la próxima vez que corra.

## 6. Tests

```
py -m pytest -q tests/test_listing_filter.py   → 101 passed
py -m pytest -q                                 → 1211 passed (incluye BD de pruebas D-121)
```
Se añadieron casos para `dispatch_service_combo`, `order_placeholder` y `DIGITAL` (positivos y contraejemplos:
combo de perfume con ebook pegado, guía en PDF de un producto real, los dos libros de «Mercado Libros», libro para
colorear/agenda/cuaderno/libro de cocina) en `tests/test_listing_filter.py`. Se actualizaron los 3 tests de
`tests/test_normalize_products_command.py` que fijaban `HYGIENE_VERSION == "h1"` (ahora `"h2"`).

## 7. Prueba real (solo lectura, sin escrituras)

No hay una "descarga"/URL/ciclo de worker externo aplicable a este cambio (es un clasificador puro de título); el
equivalente aquí es correr el código real —no una aproximación en SQL— contra **todos** los listings activos
`PRODUCT` de `mse_dev` (§3): 194,566 títulos reales procesados con `classify_listing()` de esta rama, sin ningún
`INSERT`/`UPDATE`/`DELETE` (los datos se leyeron con `sql_ro.py`, que abre la sesión `READ ONLY` y hace `rollback`
al final). Confirma exactamente los mismos 10 cambios que las consultas SQL de solo lectura del §1 y ningún otro.

## 8. Pendiente para el dueño / el orquestador

- **Re-etiquetado real:** no se escribió en `mse_dev` (regla del encargo). Cuando se fusione y llegue el refresco
  `cv2.8`, el paso de higiene debe correr:
  ```bash
  py manage.py normalize_products --only-missing
  ```
  (con `HYGIENE_VERSION=h2` reprocesará también el backlog de 15 filas de §3 que ya deberían tener las reglas
  viejas, más las 10 nuevas de esta rama). No hay `UPDATE` manual que dejar como sentencia del dueño: a diferencia
  del caso de imágenes (agente-cdn), aquí la higiene es siempre recalculable desde las columnas crudas
  (`docs/hygiene.md` principio 1) y el comando de arriba es la única acción necesaria.
- **Precio ≤ 100 COP** (299 listings): sin regla de título segura; queda para quien calibre la compuerta de valor
  (D-404/D-405, agente-investigacion-3).

---

# Anexo (2026-09-28, agente-higiene-3, rama `fix/listing-kind-4`) · h3: «prueba N duplicación», «prueba no pedir», «prueba (de) envío…»

Encargo D-470 (2): H-514 mostró «prueba 4 duplicación» como el nº 1 por puntaje del explorador en `cv2.7`. Rama
`fix/listing-kind-4` (worktree `../mse-wt-higiene4`, desde `desarrollo@c93f205`, que ya incluía h2 fusionado).
Solo lectura, sin escrituras en `mse_dev`.

## 9. Todos los títulos que empiezan por «prueba» (universo completo, dos mediciones separadas ~7 h)

```sql
SELECT product_id, title, sale_price FROM products
WHERE is_active AND listing_kind = 'PRODUCT' AND lower(title) ~ '^\s*(?:x\s+|\+\s*)?prueba'
ORDER BY product_id;
```
**16 filas, idénticas en ambas corridas** (≈ 23:0x del 27 y 02:53 del 28, hora de Bogotá; el agente escribió 02:53 (hora de Bogotá; el agente escribió 07:53 UTC) en UTC; no entró ningún «prueba» nuevo al catálogo en el
intervalo):

| product_id | title | sale_price | queda |
|---|---|---|---|
| 347751 | prueba Vanessa | 5,000 | `PRODUCT` (ambiguo, no coincide con ningún patrón del encargo; no se toca) |
| 564541 | prueba | 100 | `TEST_OR_PLACEHOLDER` (regla `test_listing` **ya existía** en h1/h2; backlog de higiene, no un cambio de esta rama) |
| **704185** | **prueba 2 duplicación** | 5,000 | `TEST_OR_PLACEHOLDER` — **nuevo (h3)** |
| **704190** | **prueba 4 duplicación** | 5,000 | `TEST_OR_PLACEHOLDER` — **nuevo (h3)**, es el título de H-514 |
| **704194** | **prueba 6 duplicación** | 5,000 | `TEST_OR_PLACEHOLDER` — **nuevo (h3)** |
| 890157 | PRUEBA X MULTIBODEGA | 10,000 | `PRODUCT` (ambiguo — nota interna de multibodega, no está en el patrón del encargo; no se toca) |
| **1639224** | **PRUEBA NO PEDIR** | 2,000 | `TEST_OR_PLACEHOLDER` — **nuevo (h3)** |
| **1669245** | **Prueba de ENVIO** | 100 | `TEST_OR_PLACEHOLDER` — **nuevo (h3)**, no estaba en la lista del orquestador pero encaja en el patrón «prueba env[ií]o…» que sí pidió |
| **1696213** | **Prueba Envió** | 28,000 | `TEST_OR_PLACEHOLDER` — **nuevo (h3)** |
| 1909673 | PRUEBA DE DIABETES 757 | 64,000 | `PRODUCT` (contraejemplo explícito del encargo — confirmado que no se atrapa) |
| 2085914 | prueba Base moisture | 12,900 | `PRODUCT` (contraejemplo explícito del encargo — confirmado que no se atrapa) |
| 2100895 | Pruebaaa | 20,000 | `PRODUCT` (typo/ambiguo, no está en el patrón del encargo; no se toca) |
| 2147091 | Prueba combo | 85,000 | `PRODUCT` (ambiguo, no está en el patrón del encargo; no se toca) |
| 2147540 | Prueba combo | 85,001 | `PRODUCT` (ídem) |
| 2165529 | PRUEBA PRODUCTO 3 | 200,000 | `PRODUCT` (ambiguo, «prueba» no seguido de un dígito ni de «no pedir»/«envio»; no se toca) |
| 2198858 | PRUEBA | 33,333 | `TEST_OR_PLACEHOLDER` (regla `test_listing` **ya existía**; backlog) |

**Conteo:** 16 títulos que empiezan por «prueba»; **6 cambian de tipo por las reglas nuevas de h3** (los 5 del
encargo más «Prueba de ENVIO», capturado por el mismo patrón «prueba env[ií]o…»); 2 ya deberían estar
`TEST_OR_PLACEHOLDER` desde h1 (backlog de higiene, no de esta rama); **8 quedan `PRODUCT` a propósito**, incluidos
los 2 contraejemplos explícitos del encargo. **0 falsos positivos.**

## 10. Reglas nuevas (`saturation_engine/services/listing_filter.py`)

| regla | patrón (sobre título normalizado) | notas |
|---|---|---|
| `test_listing` (extendida) | `^(?:producto (?:de )?)?(?:prueba\|pruebas\|test\|testing\|demo\|ejemplo)(?:\s+\d+)?(?:\s+duplicacion)?$` | se agregó el sufijo opcional «duplicacion» (fold_accents ya quita el acento de «duplicación») a la regla que ya existía |
| `test_no_pedir` | `^(?:x\s+\|\+\s*)?prueba\s+no\s+pedir$` | título completo, ancla ambos extremos |
| `test_shipping` | `^(?:x\s+\|\+\s*)?prueba\s+(?:de\s+)?envio\b` | ancla solo el inicio (permite texto después); no choca con `_SHIPPING_RULES` porque «prueba» no está en `_LEAD` |

Las tres van al mismo grupo `TEST_OR_PLACEHOLDER` que ya existía, en el mismo punto del orden de reglas (después de
envío/servicio/digital, como antes). `HYGIENE_VERSION` sube de `h2` a `h3`.

## 11. Prueba real (solo lectura, sin escrituras) sobre el catálogo completo

Se volcó de nuevo la lista completa de listings activos `PRODUCT` (crecimiento del catálogo por el
scraper/loader en vivo: 208,221 filas a las 02:53, frente a 194,566 hacia las 23:0x del 27; horas corregidas de UTC a Bogotá) y se corrió `classify_listing`
real de esta rama sobre cada título, en Python puro, sin tocar la BD:

```
rows processed: 208,221
NEW h3 rule changes: 6  (exactamente los del §9)
otros cambios (reglas h1/h2 ya existentes, backlog de higiene): 15
  shipping_keyword 6, test_listing 3, warranty 3, untitled 1, generic_title 1, digital_book 1
```
Confirma que las reglas nuevas de esta rama no tocan nada fuera de los 6 títulos del §9, y que el backlog de
higiene (listings nuevos sin `normalize_products` aún) sigue creciendo con el catálogo — se resuelve solo con
`normalize_products --only-missing`, no es un problema de esta rama.

## 12. Tests

```
py -m pytest -q tests/test_listing_filter.py tests/test_normalize_products_command.py   -> 120 passed
py -m pytest -q                                                                          -> 1362 passed
```
Casos nuevos: los 6 títulos reales de «prueba…» que cambian, y 6 contraejemplos (los 2 explícitos del encargo más
4 ambiguos que se dejan a propósito: «PRUEBA X MULTIBODEGA», «Prueba combo», «PRUEBA PRODUCTO 3»,
«prueba Vanessa») en `tests/test_listing_filter.py`; `HYGIENE_VERSION` en `tests/test_normalize_products_command.py`
actualizado de `h2` a `h3`.

## 13. Pendiente

Igual que el §8: no hay `UPDATE` manual que dejar (la higiene se recalcula desde columnas crudas). Cuando se
fusione y llegue `cv2.8`, correr `py manage.py normalize_products --only-missing` (recalcula también el backlog
de las secciones 3 y 11, no solo los 6 nuevos de h3).

