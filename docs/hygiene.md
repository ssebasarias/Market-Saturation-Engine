# Higiene de datos (`hygiene_version = h1`)

Este documento explica la capa de higiene que se aplica a los listings de Dropi
**antes** de vectorizar, bloquear o clusterizar: qué hace cada normalizador,
qué reglas usa, por qué, y cómo se vuelve a ejecutar.

Referencias:
- Auditoría del pipeline: `docs/evidencia/2026-09-24-auditoria-pipeline.md`
  (causas raíz #5 placeholders físicos, #7 listings ≠ proveedores, #10 HTML en los
  embeddings de texto) y el ruido no-producto de H-005 («ENVIO PRIORITARIO»).
- Números medidos: [`docs/evidencia/2026-09-24-dataset-report.md`](evidencia/2026-09-24-dataset-report.md)
  (generado por `scripts/dataset_report.py`; todas las cifras de este documento salen de ahí).
- Ejecución y tests: [`docs/evidencia/2026-09-24-higiene.md`](evidencia/2026-09-24-higiene.md).
- Decisiones D-030 … D-039 y hallazgos H-030 … H-039 en `docs/bitacora/`.

## Principios

1. **Las columnas crudas no se tocan.** La higiene escribe columnas derivadas nuevas
   (migración `0003_hygiene_fields`); se pueden borrar y recalcular en cualquier momento (D-030).
2. **Ante la duda, `NULL`/`PRODUCT`.** Un placeholder es «sin dato», nunca una señal;
   un listing solo se excluye cuando claramente no es un producto vendible (D-031, D-034).
3. **Funciones puras y probadas.** Los tres normalizadores no usan Django ni la BD y
   tienen tests unitarios con títulos reales (`tests/`).

## Columnas nuevas en `products`

| columna | tipo | origen | uso previsto |
|---|---|---|---|
| `title_clean` | text | `normalize_title(title, sku=sku)` | título legible sin ruido |
| `title_core` | text, índice | `title_core(title, sku=sku)` | **clave de identidad**: comparar / embeber |
| `description_clean` | text | `strip_html(description)` | texto a embeber en lugar del HTML |
| `title_signals` | jsonb | `extract_title_signals(title)` | cantidad, combo, tallas, colores |
| `listing_kind` | varchar(32), índice, default `PRODUCT` en BD | `classify_listing(...)` | excluir no-productos del conteo |
| `listing_kind_reason` | varchar(255) | idem | trazabilidad de la regla |
| `weight_kg_norm` | numeric(10,3) | `normalize_physical(...)` | peso en kg o `NULL` |
| `volume_cm3_norm` | numeric(14,2) | idem | L×A×H en cm³ o `NULL` |
| `hygiene_version` | varchar(16) | `HYGIENE_VERSION` | `NULL` = nunca procesado |

`listing_kind` conserva un `DEFAULT 'PRODUCT'` en PostgreSQL (`db_default`) porque el
loader (insert de SQLAlchemy) y `scripts/import_droptools_dataset.sh` (`\copy`) insertan
filas sin conocer la columna (D-036).

---

## 1. Texto — `saturation_engine/services/text_normalizer.py`

### 1.1 `strip_html(text)`
Quita `<script>/<style>/<noscript>/<head>` con su contenido, comentarios y todas las
etiquetas; decodifica entidades (`&nbsp;`, `&#241;`, `&uacute;`); repite una vez para el
HTML escapado (`&lt;p&gt;`); elimina caracteres de ancho cero y colapsa espacios.
Las etiquetas en línea (`span`, `b`, `i`, `a`…) se quitan sin separador y las de bloque
(`p`, `li`, `br`, `div`…) se sustituyen por un espacio para no pegar palabras.

**Por qué:** el 65.5 % de las descripciones tiene etiquetas HTML (94.7 % de las no vacías)
y el 64.0 % de los `text_source` de `product_text_embeddings` contiene HTML (H-032): el
modelo de texto está embebiendo `<p><span style="…">`. La longitud media baja de 1,422 a
1,071 caracteres al limpiar.

### 1.2 `normalize_title(title, *, sku=None)`
Pasos, en orden:
1. Unicode **NFKC** (letras de ancho completo, ligaduras, `½`).
2. **Prefijos privados de proveedor** (`SUPPLIER_PREFIXES = DI, DT, DZ, TE, UN, VA, VX, Z`):
   se quitan solo si van seguidos de una palabra en *Title case* («DI Bolso…»). Así «TE VERDE
   GREEN TEA» (té), «LA POCION», «UN PISO» se conservan. Evidencia (sección 10 del reporte):
   190 títulos; DI/DT/DZ/TE/UN/VA/VX los usan solo los proveedores 73779 y 215864, `Z` el 142287.
3. Minúsculas; `30*30*30` → `30x30x30`; emojis y símbolos (`✨`, `®`, `°`, `¡`, `|`…) → espacio.
4. **Referencias**: `Ref: BC2454BA`, `REF 25177`, `Referencia G236` se eliminan.
5. **Códigos tipo SKU** (se eliminan):
   - con guion y una racha de ≥ 3 dígitos: `DY-BW840`, `NOWR-8864M`, `HM-29060`, `TB092-TB099`;
   - compactos de longitud ≥ 5 con ≥ 3 dígitos seguidos y a lo sumo 4 letras seguidas:
     `UTP114180`, `WL2605`, `H5048`, `RF006`;
   - en primera posición, códigos cortos con relleno de ceros, ≥ 4 dígitos o letras finales:
     `A003`, `A021`, `ETN27L`, `TGR01I`, `K4544`;
   - el `sku` del propio listing si es un código (`ANL001`), nunca si es una palabra («Shake»)
     o solo dígitos («881»).
6. **Se conservan** nombres de modelo y especificaciones que son identidad: `F9`, `W26`,
   `T500`, `M10`, `QN-30`, `Q58`, `1400w`, `48v`, `1080p`, `4k`, `100mg`, `CoQ10`, `Vigor360`.
7. Pegados de paquete: `COMBOX2` → `combo x2`, `SETx4` → `set x4`, `1PERFUME` → `1 perfume`.
8. Puntuación: `.`/`,` solo entre dígitos (`2.6m`), `-` solo entre alfanuméricos (`wi-fi`),
   `+` normalizado a ` + `; espacios colapsados.
9. Si el título era solo un código («REF 3050», «T525») se devuelve el código en lugar de vacío.

Los acentos **se conservan** en `title_clean` (es texto legible).

### 1.3 `extract_title_signals(title)`
Devuelve `{quantity, is_combo, size_tokens, color_tokens, variant_tokens}`:
- **quantity** (primera regla que aplique): promo `2x1`; `x2`, `x 3`, `X8PCS`, `x200und`
  (no si sigue una unidad de medida: `x30 mt`); `pack/set/kit/combo/juego/caja de|x N`;
  `N unidades|und|pcs|piezas|pares`; `dúo` = 2, `trío` = 3; número inicial seguido de un
  sustantivo («12 Rollos»), excepto atributos («4 niveles», «3 en 1», «360 grados»).
  Dimensiones (`30x45cm`, `100x150`) nunca son cantidad.
- **is_combo**: `combo|kit|set|pack|paquete|dúo|trío`, un `+` entre productos o una promo `NxM`.
  «Juego de mesa» no es combo.
- **size_tokens**: tallas `XS…6XL` en cualquier caso, `talla S|M|L|38|única`, y `S/M/L`
  **en mayúscula** solo como último token o antes de un color («JOGGER HOMBRE NEGRO S»);
  medidas `40cm`, `1 litro`, `500ml`, `1m`, `2.6m`, `100 gramos`; dimensiones `30x45cm`.
- **color_tokens**: colores inequívocos con género y número (`negro/negra/negros`, `azul`,
  `dorado`, `black`…), compuestos (`azul marino`, `verde militar`, `palo de rosa`,
  `rose gold`). Las palabras **ambiguas** (rosa, vino, crema, café, oro, plata, naranja,
  lavanda, menta, coral, nude…) solo cuentan tras «color»/«tono» («COLOR NARANJA»), porque
  casi siempre son sustantivos («Set destapador para vino», «Crema hidratante»).
- **variant_tokens**: unión ordenada de tallas y colores.

### 1.4 `title_core(title, *, sku=None)`
`title_clean` sin los spans de cantidad, talla/medida y color (incluidas las palabras
«talla»/«color» que los introducen), sin conectores sueltos al inicio/fin («termo de 1 litro
azul» → «termo»), y **sin acentos** (`fold_accents`: á→a, ñ→n) para que «Audífonos F9» y
«AUDIFONOS F9» coincidan. Las palabras de paquete (combo, set, kit…) se conservan; si el
núcleo quedara formado solo por ellas («combo 2» → «combo») se usa el título limpio para no
fusionar listings sin relación.

**Es la clave que debe compararse o embeberse para la identidad de producto**
(el vectorizer debería embeber `title_core + description_clean`, no `title | HTML`).

> **Nota posterior (v2, H-147):** esta recomendación quedó superada. El estudio de similitud mostró que quitar
> códigos no mejora el emparejamiento y fusiona modelos distintos (H-049), así que el v2 embebe **`title_clean`**
> (conserva `F9`, `W26`, `Nf5062`) en `product_title_embeddings` y usa `title_core` solo para el carril exacto y el
> Jaccard (D-014, D-042, D-100). La descripción no se embebe. Ver [retrieval-v2.md](retrieval-v2.md) §1.

### 1.5 Limitaciones conocidas (medidas en el reporte)
- Quitar códigos fusiona modelos distintos con el mismo título genérico: «PARLANTE BLUETOOTH
  D2146-B», «Parlante Bluetooth Gts-1372» y «… MY571BT Verde Militar» comparten
  `parlante bluetooth` (5 proveedores).
- Quitar cantidades fusiona kits con distinto número de piezas: «Juego de herramientas 23 pcs /
  27 piezas / 37 piezas» → `juego de herramientas` (7 proveedores).
- Falsos positivos puntuales: «Radio BMW X6» da `quantity = 6`; «Organizador de zapatos
  transparente» pierde «transparente» (tratado como color).

Por eso `title_core` es una clave de **bloqueo/candidatos**, no un veredicto: la decisión de
«mismo producto» debe combinar imagen y embeddings (causas raíz #1–#6 de la auditoría).

---

## 2. Datos físicos — `saturation_engine/services/physical_normalizer.py`

`normalize_physical(weight, length, width, height) -> PhysicalNorm(weight_kg, volume_cm3,
weight_is_placeholder, dims_are_placeholder, weight_is_implausible, dims_are_implausible,
weight_unit, weight_reason, dims_reason)`.

### Reglas (D-031, D-032)
| regla | resultado | evidencia (reporte, sección 5) |
|---|---|---|
| peso ≤ 0 o exactamente 1.00 | `weight_kg = NULL` (placeholder) | 11,284 listings (43.5 %) con 1.00 |
| el mismo número en peso, largo, ancho y alto | peso y volumen `NULL` | 3,830 (14.8 %), p. ej. 20/20/20/20 «Set cubiertos» |
| alguna dimensión ≤ 0 o faltante (parcial) | volumen `NULL` | 3,562 con 0×0×0 |
| cubo 1×1×1 o 10×10×10 | volumen `NULL` | 3,324 y 2,286 |
| peso > 50 | **gramos** → ÷ 1000 | 5,390 (20.8 %); los valores más frecuentes son 1000, 100, 500, 200, 3000 |
| peso en kg > 100 tras convertir | `NULL` (implausible) | 4 casos, p. ej. «Pijama piel de durazno» = 10,019,101 |
| algún lado > 300 cm | volumen `NULL` (implausible) | 56 casos, p. ej. ajedrez 25×25×1,026,000 |
| resto | `volume_cm3 = L·A·H` (cm) | 9,217 volúmenes útiles |

**Heurística de unidad del peso.** Dropi no declara la unidad. Por encima de 50 los valores
son cantidades redondas de gramos (1000: 1,187 listings; 100: 838; 500: 401; 200: 278;
3000: 230) y los títulos lo confirman («Shilajit 250», «Prensa tipo C 3000», «Motobomba
25000» = 25 kg). Entre 1 y 50 el valor es ambiguo (1,879 listings: «Kit maderoterapia 2» es kg,
«Cintas amarracables 43» parecen gramos) y se deja en kg: es la banda de mayor error residual.
1000 g no se trata como placeholder aunque sea el segundo valor más frecuente.

**No se anulan** otros cubos uniformes (15³, 20³, 30³…: 2,577 listings); son sospechosos pero
el spec y la evidencia no bastan para declararlos placeholder.

**Resultado:** peso útil en 6,830 listings (73.7 % `NULL`) y volumen útil en 9,217 (64.5 %
`NULL`). El peso y el volumen **no sirven como señal fuerte de identidad**; donde se usen,
`NULL` debe significar «sin evidencia» (no «igual a otro `NULL`», el error de
`_ratio_min_max` señalado en la auditoría).

---

## 3. Tipo de listing — `saturation_engine/services/listing_filter.py`

`classify_listing(title, description, sale_price, raw_data) -> ListingClassification(kind, reason)`.
Si `title` o `sale_price` faltan se usan `raw_data['name']` / `raw_data['sale_price']`.

| tipo | reglas (sobre `title_clean` sin acentos) |
|---|---|
| `SHIPPING_FEE` | el título **empieza** por `envío/envio/flete/domicilio` (opcionalmente «costo/valor/pago de») y no dice «gratis»; «orden/pedido/despacho prioritario»; «despacho express\|prioritario\|asegurado» (uno o más, cualquier orden, «y»/«&» opcional entre ellos — H-415); «guía de envío/transporte»; «costo/servicio de transporte». Títulos cortos ambiguos («PRIORITARIO», «EXPRESS») solo si precio ≤ 100 o la descripción habla de envío. |
| `SERVICE_OR_ADJUSTMENT` | empieza por `garantía`, «cambios y garantías», «diferencia de precio/valor…», «ajuste de precio/pedido…», `pago/abono/anticipo/saldo/recaudo/reembolso/cobro/comisión/recargo`, «muestra gratis», «servicio de/técnico»; `obsequio/regalo/bono` solo con precio ≤ 100 COP; título completo `pedido(s)` (opcionalmente con un número, H-415). |
| `TEST_OR_PLACEHOLDER` | título vacío; `prueba`, `test`, `demo`, «producto prueba 1», «prueba N duplicación»; «prueba no pedir»; «prueba (de) envío…» (H-415, H-462); «sin nombre»; `varios`, «tu compra»; y con precio ≤ 100 COP: «producto (general/privado)», `general`, `artículo`, `item`, un número solo, o un nombre de tienda («PAKA STORE», «BODEGA MARYI»). |
| `DIGITAL` | el título **empieza** por `e-?book`, «libro digital/electrónico», «curso online/virtual/digital/en línea», `audio ?libro` o `infoproducto` (H-415, H-460). No es «no producto»: es un producto vendible real que compite en un eje distinto (stock infinito, sin cadena de suministro física) al que mide esta tubería, así que se excluye igual que los demás tipos no `PRODUCT`. |
| `PRODUCT` | todo lo demás (por defecto). |

**Conservador a propósito (D-034):** la palabra clave debe **encabezar** el título; por eso
siguen siendo `PRODUCT` «Envío gratis incluido – Audífonos F9», «7 BOXERS CALVIN KLEIN + ENVIO»,
«CAJA DE TRANSPORTE», «Guía peine corte», «Reloj … Tarjeta de garantía», «Parlante a prueba de
agua», «Creatina 72 servicios», «bicicleta prueba» (250,000 COP), «REF 3050», «Despacho Gafas»
(989878, un producto real), un combo de perfumería con un ebook de regalo pegado sin espacio
(«Kit … x2Ebook+3 perfumes…») y dos libros físicos reales de la tienda «Mercado Libros» que H-415
había confundido con productos digitales (H-461: sin `ebook/pdf/curso/audiolibro` en el título, sin
peso/dimensiones igual que el 84 % de los 251 productos de esa tienda, incluidos «El Principito» y
Harry Potter). También quedan `PRODUCT` a propósito «PRUEBA DE DIABETES 757», «prueba Base
moisture», «PRUEBA X MULTIBODEGA», «Prueba combo» y «PRUEBA PRODUCTO 3» (H-462: «prueba» no
seguido de un dígito, «no pedir» ni «envío», la única señal segura hoy). La descripción nunca marca
por sí sola un producto.

**Resultado (sección 6 del reporte, h1, 2026-09-24):** 25,904 PRODUCT, 29 SHIPPING_FEE (28 proveedores),
17 TEST_OR_PLACEHOLDER, 8 SERVICE_OR_ADJUSTMENT. Los 54 listings marcados se revisaron uno a
uno (lista completa en `docs/evidencia/2026-09-24-higiene.md`).

**Reglas h2 (2026-09-28, H-415/H-460, agente-higiene-3):** sobre los 194,566 listings activos
`PRODUCT` de esa corrida, exactamente 10 cambian de tipo con las reglas nuevas (0 falsos positivos
revisados a mano): 5 a `SHIPPING_FEE` («despacho express/asegurado»), 4 a `DIGITAL` (ebook) y 1 a
`SERVICE_OR_ADJUSTMENT` («PEDIDO»). Detalle, consultas y el caso de «Mercado Libros» en
[`docs/evidencia/2026-09-28-listing-kind-3.md`](evidencia/2026-09-28-listing-kind-3.md).
`HYGIENE_VERSION` sube a `h2`; falta correr `py manage.py normalize_products --only-missing` en el
refresco `cv2.8` para que la BD refleje estos 10 (más el backlog de productos nuevos que aún no han
pasado por la higiene).

**Reglas h3 (2026-09-28, H-415/H-462, D-470 (2), agente-higiene-3):** de los 16 títulos activos
`PRODUCT` que empiezan por «prueba» (universo completo revisado a mano), 6 cambian a
`TEST_OR_PLACEHOLDER` con las reglas nuevas («prueba N duplicación» — incluido el título nº 1 por
puntaje de H-514, «prueba no pedir», «prueba (de) envío…»); 8 quedan `PRODUCT` a propósito
(2 contraejemplos explícitos del encargo más 6 ambiguos sin patrón seguro). 0 falsos positivos.
Detalle en el anexo de [`docs/evidencia/2026-09-28-listing-kind-3.md`](evidencia/2026-09-28-listing-kind-3.md).
`HYGIENE_VERSION` sube a `h3`; misma acción pendiente (`normalize_products --only-missing`).

---

## 4. Métricas de saturación — `saturation_engine/services/saturation_metrics.py`

- `distinct_active_suppliers(product_ids)`: `COUNT(DISTINCT supplier_id)` sobre listings
  `is_active` con `listing_kind = 'PRODUCT'` y proveedor no nulo. Las variantes de un mismo
  proveedor y los «ENVIO PRIORITARIO» dejan de contar como competidores (causa raíz #7).
- `distinct_active_suppliers_by_cluster(cluster_ids=None)`: lo mismo agrupado por
  `product_cluster_membership`.
- `competition_tier(n)`: `NONE` (0), `UNIQUE` (1), `LOW` (2), `MEDIUM` (3–5), `HIGH` (6–10),
  `SATURATED` (> 10). Los cortes viven en `COMPETITION_TIER_CUTPOINTS` para poder calibrarlos
  (D-035). Es una medida de **oferta**, no de demanda.

**Advertencia:** «proveedor distinto» ≠ «negocio distinto». 43 `store_name` los comparten 89
`supplier_id` (p. ej. «DTS IMPORTADORES» = 35040 y 298547) y los proveedores 73779/215864 usan
los mismos prefijos privados (H-037). Deduplicar cuentas del mismo negocio es trabajo pendiente.

---

## 5. Cómo re-ejecutar

```bash
# 0) (opcional) el .env de la raíz se carga solo desde config/settings.py (python-dotenv)
py manage.py migrate                                # aplica 0003_hygiene_fields
py manage.py normalize_products --batch 2000        # todos los productos (~40–60 s para 25,958)
py manage.py normalize_products --only-missing      # solo filas con hygiene_version NULL o != h1
py scripts/dataset_report.py --out docs/evidencia/AAAA-MM-DD-dataset-report.md
py -m pytest -q                                     # tests puros + tests de BD (test_mse_<hash del checkout>)
```

- **Idempotente:** la salida depende solo de las columnas crudas y de la versión de reglas.
- **Al cambiar cualquier regla** sube `HYGIENE_VERSION` en
  `saturation_engine/management/commands/normalize_products.py` (`h1` → `h2`) y ejecuta con
  `--only-missing` (o sin flag) para recalcular.
- `updated_at` no se modifica (las columnas de higiene son datos derivados).
- Los tests de BD crean `test_mse_<hash de la ruta del checkout>` en el mismo servidor (una BD por worktree para
  que dos agentes no se borren la BD de pruebas entre sí, H-130; `MSE_TEST_DB_NAME` la fija) y se **saltan** si
  PostgreSQL no está accesible; los tests puros no necesitan BD.

## 6. Próximos pasos sugeridos
1. Vectorizer: embeber `title_core + ' | ' + description_clean` y recalcular los 25,958
   embeddings de texto (H-032). *Superado:* el v2 embebe `title_clean` en una tabla nueva (D-100, H-147).
2. Clusterizer / Decider: excluir `listing_kind <> 'PRODUCT'`, usar `weight_kg_norm` /
   `volume_cm3_norm` con `NULL` = sin evidencia, y `title_core` como carril de bloqueo.
3. Winner scoring: `total_competitors` = `distinct_active_suppliers_by_cluster`,
   `competition_tier` con los cortes de D-035.
4. Vectorizar el 25.2 % de productos sin embedding visual (H-036) y deduplicar cuentas de
   proveedor (H-037).
