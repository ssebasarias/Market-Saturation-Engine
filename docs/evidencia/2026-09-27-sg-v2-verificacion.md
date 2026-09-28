# Verificación de los enlaces dudosos de `sg-v2` y de sus grupos de ≥ 3 cuentas (D-396; H-470…H-474, D-450…D-453)

- **Actor:** agente-cuentas (sesión autónoma, noche del 27 de septiembre de 2026).
- **Rama:** `desarrollo` en el checkout principal, solo documentación (este archivo,
  [`supplier-identity-v2/verificacion-cuentas.csv`](supplier-identity-v2/verificacion-cuentas.csv) y la bitácora).
  `desarrollo` estaba en `f8796be` al empezar y en `e7179ee` al hacer el commit; `services/supplier_identity.py` en `65a20a9`
  (sin cambios desde la fusión de `sg-v2`).
- **BD:** `mse_dev` (puerto 5434), **solo lectura**: sesión Django con `SET SESSION CHARACTERISTICS AS TRANSACTION READ
  ONLY` y `sql_ro.py`. No se tocó `supplier_groups` ni se usó `--replace-version`.
- **Horas:** 23:23–23:49 (UTC−5). Lista recalculada a las 23:25 con **7,744 cuentas** (la evidencia de `sg-v2` usó
  7,736: el loader sigue creando cuentas).
- **Etiquetas escritas a mano** (una sola revisora: esta sesión) tras leer, para cada pareja, un dossier generado por
  script (§8). Métricas del CSV y tablas de §0, §2 y §4 generadas por script (la de §7, copiada a mano de una consulta);
  las razones y la tabla de §3 son texto a mano.
- **Datos personales:** se citan nombres de tienda y nombres comerciales. No se citan personas de contacto (se dice
  «misma persona de contacto» o «nombre de pila frecuente»), teléfonos, correos ni documentos; una tienda cuyo nombre
  es un correo o el nombre de una persona se cita por su `supplier_id`.

## 0. Resultado

| conjunto | parejas | SAME_BUSINESS | DIFFERENT | UNSURE | decididas | acierto entre decididas | Wilson 95 % |
|---|---:|---:|---:|---:|---:|---:|---:|
| **32 enlaces UNSURE del autor** | 32 | 28 | 1 | 3 | 29 | **0.966** | 0.83–0.99 |
| parejas nuevas dentro de los 15 grupos ≥ 3 | 54 | 53 | 1 | 0 | 54 | 0.981 | 0.90–1.00 |
| … de ellas, enlaces directos que el autor marcó SAME | 26 | 26 | 0 | 0 | 26 | 1.000 | 0.87–1.00 |
| extra: SAME del autor que solo tienen co-subidas de la migración (§4) | 2 | 2 | 0 | 0 | 2 | 1.000 | 0.34–1.00 |
| **15 grupos ≥ 3 (el grupo entero)** | 15 | 14 | 1 | 0 | 15 | **0.933** | 0.70–0.99 |
| los 86 enlaces nuevos directos (etiqueta del autor salvo las revisadas aquí) | 86 | 82 | 1 | 3 | 83 | 0.988 | 0.93–1.00 |
| … con el ajuste de la migración (D-451): 83 enlaces | 83 | 81 | 0 | 2 | 81 | 1.000 | 0.95–1.00 |

- **D-396 se cumple**: 96.6 % entre las decididas de las 32 dudosas (28 de 29) y 98.8 % en los 86 enlaces nuevos
  (82 de 83). Con n = 29 el intervalo de las dudosas baja a 0.83; el de los 86 enlaces, a 0.93.
- El único **DIFFERENT** entre los enlaces nuevos (65024 / 65102) y una de las 3 UNSURE (10156 / 12067) salen de la
  misma causa: **co-subidas que no lo son**, porque la hora del nombre de archivo de esos productos es la de una
  migración de galerías de Dropi en diciembre de 2023 (H-471, §4). El ajuste D-451 los quita sin perder uniones de
  grupos.
- El único grupo ≥ 3 que no es un solo negocio (23987, «PERFUMERIA MAYORISTA») lo es por un enlace de **`sg-v1`**
  (nombre + ciudad), no por `sg-v2`: la unión que añade `sg-v2` (Perfumería Imperio) es correcta (H-474, §6).
- La red de Cali (H-454) **comparte stock**: sus agotados van sincronizados (23 parejas de productos con stock 0 en las
  dos cuentas frente a 3 con stock 0 en una sola; por azar se esperaban ≈ 0.4). Por el criterio de D-396 es un
  proveedor (H-472, §5). Sensibilidad: si se dejara como UNSURE, las dudosas darían 23 / 24 = 0.958; como DIFFERENT,
  23 / 29 = 0.79.
- **Veredicto para `cv2.8`: usar `sg-v2`** (D-450). El ajuste D-451 es recomendable y barato, pero no hace falta para
  pasar el umbral.

Por tipo de enlace (las 32 dudosas): `co_upload` 26 SAME_BUSINESS / 1 DIFFERENT / 1 UNSURE; `name_catalog` 2 / 0 / 2.
De las 28 SAME_BUSINESS, 23 son **un operador** que maneja varias cuentas y 5 son la **red de Cali con stock común**.

## 1. Qué se verificó y cómo

**Lista exacta.** Se recalculó `sg-v1` y `sg-v2` en memoria con las funciones del servicio
(`load_supplier_records`, `load_product_pairs(10, 3600)`, `catalog_evidence(pairs, 600, 0.7)`, `group_suppliers`),
lo mismo que hace `build_supplier_groups --version sg-v2 --dry-run --compare-version sg-v1` pero guardando la lista de
enlaces: 7,744 cuentas, 26,412 pares de productos con foto o archivo en común; `sg-v1` 7,611 identidades, `sg-v2`
7,540. **86 enlaces nuevos directos** (los mismos pares que [`validacion-parejas.csv`](supplier-identity-v2/validacion-parejas.csv):
54 SAME + 32 UNSURE del autor), **59 grupos que crecen o aparecen, 15 con ≥ 3 cuentas** (7 de 4 y 8 de 3). Los 12
grupos de ≥ 3 cuentas que ya existían en `sg-v1` y no cambian (de los 27 de `sg-v2`: LIFE & NATURA, GRAVIFLY…) no se
revisaron: no son uniones de `sg-v2`.

**Unidades.** 72 filas en el CSV: las 32 UNSURE del autor; las 54 parejas de cuentas que `sg-v2` une dentro de los 15
grupos ≥ 3 (16 de ellas son también UNSURE; 26 son enlaces directos SAME del autor; 12 quedan unidas solo por
transitividad o por `sg-v1`); y 2 SAME del autor fuera de esos grupos que dependen de co-subidas de la migración (§4).
Además, una etiqueta por grupo entero (§3).

**Dossier por pareja** (script, §8): productos activos de cada cuenta; fotos exactas comunes, listados idénticos,
co-subidas (y cuántas caen fuera de la migración), mediana de Δt y de Δ`product_id`, días distintos con co-subida,
% del mismo precio y título, stock de cada producto co-subido, **SKU «privados» comunes** (sin espacios, ≥ 4
caracteres útiles, no solo dígitos: excluye códigos de barras y SKU descriptivos), SKU descriptivos comunes,
**agotados sincronizados** (parejas de productos con foto común en stock 0 en las dos cuentas frente a solo en una),
bodegas (ninguna pareja comparte bodega: H-455), categorías, fechas de la primera y la última foto, y el listado
completo de las co-subidas con hora, IDs, precio, stock, título y nombre original del archivo. Para las redes se
consultó además quién más comparte sus fotos (§5) y el orden de subida de los productos (§7).

**Criterio** (D-396 y encargo). SAME_BUSINESS si hay evidencia de que comparten negocio o stock: el mismo operador
(IDs consecutivos en varias sesiones, archivos privados —capturas, imágenes de ChatGPT o de WhatsApp, nombres
tecleados al azar— subidos por las dos a los pocos minutos de crearse, SKU privados comunes, el mismo esquema de
SKU), el mismo nombre o contacto con catálogo común, o una red que sube el mismo catálogo a la vez **y** tiene el
mismo stock. DIFFERENT si hay señales de operadores independientes (convenciones distintas, subidas separadas, la
foto común es de plantilla o de fábrica). UNSURE si no hay con qué decidir. La confianza es subjetiva (0.5 = no se
sabe; 0.6 = decidida con poca evidencia; ≥ 0.7 = decidida con evidencia fuera de la regla).

**Fotos.** No se descargó ninguna: en `co_upload` las fotos son la misma por construcción (pHash o el mismo archivo)
y la pregunta —¿un negocio o dos?— se responde con los nombres de archivo, los IDs, los SKU y el stock (lo mismo que
anotó el autor, evidencia §8 de `sg-v2`).

## 2. Las 32 dudosas del autor

Tabla generada del CSV (razones completas en la columna `razon`):

| cuentas | enlace | co-subidas (fuera de la migración) | mediana Δt (s) | días | SKU privados comunes | etiqueta | conf. |
|---|---|---:|---:|---:|---:|---|---:|
| 75 / 157733 | `co_upload` | 5 (5) | 99 | 3 | 5 | SAME_BUSINESS | 0.8 |
| 75 / 174332 | `co_upload` | 5 (5) | 16 | 3 | 3 | SAME_BUSINESS | 0.8 |
| 839 / 27771 | `co_upload` | 3 (3) | 541 | 3 | 0 | SAME_BUSINESS | 0.8 |
| 839 / 62086 | `co_upload` | 5 (5) | 180 | 4 | 0 | SAME_BUSINESS | 0.8 |
| 3598 / 48587 | `co_upload` | 25 (25) | 222 | 22 | 2 | SAME_BUSINESS | 0.9 |
| 6606 / 677046 | `co_upload` | 5 (5) | 171 | 4 | 113 | SAME_BUSINESS | 0.8 |
| 10156 / 12067 | `co_upload` | 4 (0) | 248 | 1 | 0 | UNSURE | 0.5 |
| 10929 / 48587 | `co_upload` | 13 (13) | 390 | 13 | 2 | SAME_BUSINESS | 0.9 |
| 13615 / 13657 | `co_upload` | 7 (4) | 187 | 5 | 26 | SAME_BUSINESS | 0.85 |
| 27771 / 62086 | `co_upload` | 5 (5) | 269 | 4 | 0 | SAME_BUSINESS | 0.8 |
| 28373 / 553764 | `co_upload` | 13 (13) | 267 | 10 | 7 | SAME_BUSINESS | 0.9 |
| 29544 / 280688 | `co_upload` | 3 (3) | 61 | 3 | 0 | SAME_BUSINESS | 0.8 |
| 33580 / 112177 | `co_upload` | 15 (15) | 292 | 13 | 2 | SAME_BUSINESS | 0.9 |
| 33672 / 221445 | `co_upload` | 12 (12) | 502 | 12 | 5 | SAME_BUSINESS | 0.9 |
| 34338 / 74094 | `co_upload` | 7 (7) | 224 | 7 | 1 | SAME_BUSINESS | 0.85 |
| 36055 / 151319 | `co_upload` | 5 (5) | 237 | 4 | 0 | SAME_BUSINESS | 0.85 |
| 65024 / 65102 | `co_upload` | 3 (0) | 139 | 1 | 0 | DIFFERENT | 0.6 |
| 74030 / 74094 | `co_upload` | 9 (6) | 115 | 7 | 2 | SAME_BUSINESS | 0.85 |
| 92800 / 204867 | `co_upload` | 6 (6) | 192 | 4 | 83 | SAME_BUSINESS | 0.85 |
| 96165 / 100837 | `co_upload` | 4 (4) | 466 | 2 | 1 | SAME_BUSINESS | 0.75 |
| 111667 / 667801 | `co_upload` | 5 (5) | 108 | 3 | 0 | SAME_BUSINESS | 0.75 |
| 157733 / 174332 | `co_upload` | 14 (14) | 68 | 4 | 3 | SAME_BUSINESS | 0.8 |
| 157733 / 269883 | `co_upload` | 7 (7) | 129 | 3 | 7 | SAME_BUSINESS | 0.8 |
| 174332 / 269883 | `co_upload` | 12 (12) | 132 | 3 | 3 | SAME_BUSINESS | 0.8 |
| 198801 / 303552 | `name_catalog` | 0 (0) |  |  | 1 | SAME_BUSINESS | 0.8 |
| 220021 / 668029 | `name_catalog` | 0 (0) |  |  | 0 | UNSURE | 0.5 |
| 221445 / 249352 | `name_catalog` | 1 (1) | 465 | 1 | 0 | SAME_BUSINESS | 0.7 |
| 260567 / 617193 | `co_upload` | 3 (3) | 62 | 2 | 0 | SAME_BUSINESS | 0.8 |
| 290771 / 859966 | `co_upload` | 8 (8) | 248 | 6 | 273 | SAME_BUSINESS | 0.8 |
| 302330 / 303430 | `co_upload` | 3 (3) | 360 | 3 | 0 | SAME_BUSINESS | 0.7 |
| 409447 / 502547 | `name_catalog` | 0 (0) |  |  | 0 | UNSURE | 0.5 |
| 600636 / 804772 | `co_upload` | 9 (9) | 169 | 6 | 1 | SAME_BUSINESS | 0.85 |

Ejemplos de la evidencia que decide (escritos a mano; todos los casos en el CSV):

- **33672 / 221445 («Hecho con amor»)**: 12 co-subidas en 12 noches distintas de 2025 con las mismas fotos de
  MercadoLibre y el mismo precio; comparten los SKU privados «dtronik», «tronik» y «dgtech» (p. ej. en los productos
  2001129 / 2001132, a 3 IDs). La revisión del autor lo dejó en UNSURE por la mediana de 502 s.
- **28373 / 553764 (Ventas Margarita / Ventas JP)**: suben a la vez archivos tecleados al azar («asfasesse.jpg»,
  «capturabbnbn.jpg») y usan el mismo esquema de SKU numérico (30003, 30004, 30016…) en los mismos productos.
- **92800 / 204867 (SHOPLIC MARKET)** y **6606 / 677046 (Quality Tienda)**: la cuenta nueva usa 83 y 113 SKU privados
  de la antigua (sp2105150025…, bt002, bt010, «anundtiemprcom»…) y suben fotos seguidas del mismo teléfono
  (img_3385 / 3425 / 3435) o archivos «frente - 2026-06-25t085158.489.png» 3–7 min después de crearlos.
- **33580 / 112177 (On.L1ne)**: co-subidas en 13 días, varias de madrugada (02:36–04:39), con IDs consecutivos; la captura
  «screenshot_20240128_223041.jpg» subida por las dos entre 1 y 5 min después de tomarla; 112177 usa el prefijo de
  SKU «onl» de On.L1ne (onl197).
- **290771 / 859966 (Cero Tabú Sexshop / DeseOculto)**: DeseOculto repite el 92 % del catálogo de Cero Tabú (401 de
  437 productos con foto común; ninguna otra cuenta de la BD comparte más de 4 de esas fotos) con el 82 % de precios
  idénticos al peso (51,405; 65,780; 303,140). No es el catálogo de un mayorista con muchos revendedores.
- **65024 / 65102 (DIFFERENT)**: las tres co-subidas son de la migración (IDs a ≈ 1,370, no simultáneas); la foto
  común es una plantilla (en un par, «DIESEL CAPSULA ROJA» y «cedrat boise-mancera» sobre la misma foto); títulos,
  SKU y stock con convenciones distintas.
- **UNSURE que quedan**: 10156 / 12067 (co-subidas de la migración; mismos juguetes, precio, SKU descriptivo y stock
  1000 / 600 / 400 en cuentas de 12 y 8 productos, sin más señales); 220021 / 668029 («innovatech», solo la foto de
  fábrica del proyector HY300 a 400,000 frente a 139,000 COP, 15 meses de diferencia); 409447 / 502547 (nombre de pila
  frecuente; IMPERIUM lista 4 de los 16 kits de herramientas de 502547 seis meses después con otros títulos).

## 3. Los 15 grupos ≥ 3 que crecen o aparecen en `sg-v2`

| grupo | cuentas | etiqueta | conf. | por qué |
|---|---|---|---:|---|
| 75 | TIENDAS TOP · MAEVA SHOP · PERLAZA SHOP · Discomercial | SAME_BUSINESS | 0.8 | red de Cali con stock común (§5) |
| 839 | CALISHOP · tienda la herramienta · XPACEFY | SAME_BUSINESS | 0.8 | archivos propios (capturas, «chatgpt image 20 ago 2025, 16_34_39.png», «magensiodrop.png») subidos por dos o tres cuentas en minutos, en 4 sesiones de 16 meses |
| 3598 | Compras de Verdad · 10929 · Importadora Internacional · IMPORTADORA A&N | SAME_BUSINESS | 0.9 | 22 días con co-subidas en 2.5 años, archivos y códigos privados comunes (212001104005…) |
| 5935 | 5935 · GGP · Boost Drop | SAME_BUSINESS | 0.9 | SKU privados comunes (askvb1, atvs4k, ashvrt, canclen…) |
| 23987 | PERFUMERIA MAYORISTA · Perfumeria Mayorista (×2) · Perfumeria Imperio | **DIFFERENT** | 0.7 | la unión de `sg-v2` es correcta; 23987 entra por `sg-v1` y es otro negocio (§6) |
| 24933 | DEMIN · Eveluc Store · STEVEN STORE · 280688 | SAME_BUSINESS | 0.85 | IDs consecutivos, SKU con las mismas erratas, patrón de archivo «.p.p.png» |
| 30427 | GHORA MASTER (×3) | SAME_BUSINESS | 0.9 | nombre distintivo en las tres |
| 33672 | 33672 · 52203 · Hecho con amor · 249352 | SAME_BUSINESS | 0.7 | «Hecho con amor» con 33672/52203: 0.9; 249352 (3 productos): 0.7 |
| 34338 | 34338 · Teleproductos Bogotá (×2) · 74030 | SAME_BUSINESS | 0.85 | el mismo archivo subido por 3 cuentas con IDs 679632 / 679633 / 679635; SKU «m0230» |
| 36055 | 36055 · 51913 · 151319 | SAME_BUSINESS | 0.85 | las tres crean productos con IDs 2091554–2091559 el 22-feb-2026 entre las 21:29 y las 21:50; SKU «lindp», «dn bty» |
| 39512 | De Compras · Colombia Hogar · Shop Colombia | SAME_BUSINESS | 0.95 | trío del reloj X8 (`b08`) |
| 85343 | Geeka Market · Hornet Shop · Igniz Technology · 553114 | SAME_BUSINESS | 0.95 | copias en bloque, capturas «image_2026-01-30_23-52-00.png» subidas 2 min después; SKU privados |
| 121731 | TecnoGar (×2) · Innovatec | SAME_BUSINESS | 0.9 | sufijo privado «ma-001» en títulos; 40–68 SKU comunes |
| 216262 | SEENCOM FITOVIT · bodega fitovit App fácil · 639381 | SAME_BUSINESS | 0.9 | las mismas URL de Google Drive como SKU |
| 579070 | Nature Market · 641228 · 891839 | SAME_BUSINESS | 0.85 | contacto «NATURE MARKET»; el mismo esquema de SKU 000002… en los mismos productos |

Las 26 uniones directas que el autor marcó SAME dentro de estos grupos se confirman todas; ninguna regla de `sg-v2`
produce un grupo con una cuenta ajena. La transitividad no añade errores: las 12 parejas implícitas son del mismo
negocio salvo 23987 / 537023, que hereda el enlace de `sg-v1`.

## 4. La hora del nombre de archivo no es la subida en los productos antiguos (H-471)

La galería guarda `…/<epoch de 10 dígitos><nombre original>` (H-450), pero en diciembre de 2023 Dropi reescribió en
lote las galerías de los productos antiguos: su epoch es la hora de la migración, asignada en orden **descendente** de
`product_id`. Consulta (solo lectura, 1 de cada 20 productos activos; 23:42):

```sql
WITH g AS (
  SELECT p.product_id,
         (SELECT min(substring(regexp_replace(e->>'urlS3', '^.*/', '') from '^(\d{10})')::bigint)
            FROM jsonb_array_elements(CASE WHEN jsonb_typeof(p.raw_data->'gallery')='array' THEN p.raw_data->'gallery' ELSE '[]'::jsonb END) e) ts
  FROM products p WHERE p.is_active AND p.product_id % 20 = 0),
d AS (SELECT product_id, ts, to_char(to_timestamp(ts) AT TIME ZONE 'America/Bogota', 'YYYY-MM-DD') dia FROM g WHERE ts IS NOT NULL)
SELECT count(*) con_hora,
       count(*) FILTER (WHERE dia IN ('2023-12-06','2023-12-07','2023-12-11','2023-12-12','2023-12-19','2023-12-20')) en_migracion,
       max(product_id) FILTER (WHERE dia IN ('2023-12-06','2023-12-07','2023-12-11','2023-12-12','2023-12-19','2023-12-20')) max_id_migracion,
       count(*) FILTER (WHERE product_id <= 404010) id_hasta_404010,
       count(*) FILTER (WHERE product_id <= 404010 AND dia IN ('2023-12-06','2023-12-07','2023-12-11','2023-12-12','2023-12-19','2023-12-20')) de_ellos_en_migracion,
       round(corr(product_id, ts) FILTER (WHERE dia IN ('2023-12-06','2023-12-07','2023-12-11','2023-12-12','2023-12-19','2023-12-20'))::numeric, 3) corr_id_hora_migracion
FROM d;
```

| con hora | en los 6 días de la migración | máx. `product_id` en ellos | con `product_id` ≤ 404,010 | … en la migración | corr(ID, hora) en la migración |
|---:|---:|---:|---:|---:|---:|
| 8,402 | 728 (8.7 %) | 569,180 | 807 | **707 (88 %)** | **−0.793** |

Por día (primera consulta: 1 de cada 10 productos con ID < 450,000, activos o no): 2023-12-06 651, 12-07 79, 12-11 281, 12-12 162, 12-19 91,
12-20 131, y 0–1 los demás días de diciembre; el rango de IDs de esos días va de 220 a 404,010.

Consecuencia: dos productos con la misma foto y IDs parecidos (creados cerca, a veces con semanas de diferencia)
reciben horas a segundos o minutos: parecen co-subidos. Efecto en los enlaces nuevos (`step4_migracion.py`, §8):

- de los 61 enlaces nuevos con `co_upload`, **11** tienen alguna co-subida con las dos horas en esos días y **7**
  tienen menos de 3 fuera de ellos: 10156 / 12067 (UNSURE aquí), 65024 / 65102 (DIFFERENT), 15048 / 22728 y
  19953 / 30954 (SAME del autor, confirmadas aquí por productos con IDs consecutivos y el mismo SKU), 24933 / 29544,
  24933 / 32477 y 29544 / 32477 (SAME, grupo 24933);
- si en esos días solo cuenta la co-subida con |Δ`product_id`| ≤ 20 (creación contigua de verdad), caen 3 enlaces:
  **10156 / 12067, 65024 / 65102 y 24933 / 32477**; el grupo 24933 sigue entero por 29544. Con ≤ 10 cae además
  15048 / 22728 (SAME); con ≤ 50, los mismos 3 que con 20.

No se midió cuánto infla este efecto la tabla de densidad de H-450 (el cubo de 0–1 min incluye pares de la migración).

## 5. La red de Cali comparte stock (H-472)

TIENDAS TOP (75), MAEVA SHOP (157733), PERLAZA SHOP (174332) y Discomercial (269883):

- **Subida a la vez**: cada producto de la línea Truly / Pretty Glow / Her Loss / Turkesterona lo crean las cuatro
  cuentas con segundos o pocos minutos de diferencia (p. ej. «Pretty Glow Box Mediana»: IDs 2137644, 2137658, 2137665,
  2137667; «Aceite Truly After Shave 90 ml»: 2138280, 2138283, 2138285, 2138288), en 4 sesiones del 24 al 29 de abril de
  2026, con el mismo precio y título; las imágenes vienen de WhatsApp («whatsapp image 2026-04-24 at 3.08.31 pm (1).jpeg»
  subida entre las 16:22 y las 16:30).
- **Mismo stock**: de las 200 parejas de productos con foto común entre las cuatro, **23 tienen stock 0 en las dos
  cuentas y solo 3 en una**; cada cuenta tiene stock 0 en el 3–7 % de sus productos (75: 13 / 266; 157733: 9 / 257;
  174332: 9 / 278; 269883: 12 / 178), así que por azar se esperaban ≈ 0.4 (200 × el producto de las tasas). Cuando el producto se agota en una cuenta,
  se agota en las otras: el stock es uno.
- También comparten códigos de artículo del importador en productos antiguos (nb-311755, mc-1474, xy-3011, s-4085…),
  y cada cuenta conserva su bodega y su esquema de SKU propio: puede ser un importador con vitrinas o aliados que
  venden su stock. Para el dropshipper es **un proveedor** (D-396: comparten stock y catálogo subido a la vez).
- Solapamiento: 12–19 % del catálogo menor; fuera de la línea compartida cada tienda vende lo suyo. La unión de
  identidades solo cambia k en los clústeres donde aparecen dos de ellas, que son sobre todo esa línea.

## 6. Error heredado de `sg-v1` en el grupo 23987 (H-474)

`sg-v1` une 23987 («PERFUMERIA MAYORISTA», desde 2023, 418 productos) con 513124 y 608117 («Perfumeria Mayorista»,
2025) por nombre + ciudad (Bogotá). No comparten ningún SKU ni co-subidas; 513124 y 608117 tienen 18 y 3 pares de
productos con foto de 23987 (también sus combos armados), subidos una mediana de 6 meses después (de 0 a 19), con
precios una mediana de +57 % más altos (de −5 % a +110 %; p. ej. un perfume a 46,000 en 23987 y a 70,000 en las otras),
ningún stock igual (0 de 18), otro estilo de título y otra persona de contacto: patrón de revendedor que copia el
nombre de su mayorista y sube por separado (D-396: no es el mismo proveedor). `sg-v2` añade Perfumeria Imperio (537023) por la persona de contacto común con 513124 y 608117, que sí es el
mismo negocio (537023 copia el catálogo de 513124 con sus SKU privados, «1mimts33-a», «212-vip», a −5,000 COP). La
pareja implícita 23987 / 537023 es la única DIFFERENT de los grupos, y la causa es el enlace de `sg-v1`.

## 7. Qué delata a un operador que maneja varias cuentas (H-473)

- **Δt de minutos, no de segundos**: pasar de una cuenta a otra y volver a crear el producto lleva 2–10 min. De las 28
  dudosas de `co_upload`, 26 resultaron SAME_BUSINESS (21 por un operador, 5 por la red de Cali) con evidencia que la
  regla no usa; su mediana de Δt va de 16 a 541 s. El criterio estricto de la revisión del autor (mediana ≤ 120 s o ≥ 80 % idénticas) era demasiado conservador,
  como ya sugería su §3b.
- **Archivos privados**: capturas de pantalla, imágenes de ChatGPT o de WhatsApp y nombres tecleados al azar subidos
  por las dos cuentas a los pocos minutos de crearse (trío de Cali, 6606, 28373, 33580, 92800, 96165, 111667, 600636,
  85343…; no se contó en todas las parejas).
- **SKU privados comunes** (códigos sin espacios que no son códigos de barras): 6606 / 677046 113, 92800 / 204867 83,
  290771 / 859966 273, 13615 / 13657 26 (el esquema «<palabra>-11»), 33672 / 221445 5 («dtronik»…).
- **Secuencia estricta**: las cinco cuentas «IMPORTACIONES <apellido>» (300238, 302330, 303392, 303430, 303448; Medellín)
  suben cada producto una tras otra, cada 4–10 min y sin solaparse, en 10 días distintos entre abril de 2025 y abril
  de 2026. Consulta de solo lectura de sus productos por `product_id`, extracto:

  | producto | 300238 | 303392 | 302330 | 303430 | 303448 |
  |---|---|---|---|---|---|
  | Llave para apretar el tubo del freno (17-abr-2025) | 20:55 | 21:01 | 21:09 | — | 21:13 |
  | Corrector de postura (18-abr-2025) | 13:14 | — | 13:21 | 13:26 | 13:33 |
  | Tablero magnético (19-abr-2025) | 22:27 | — | 22:34 | 22:38 | 22:46 |
  | Escáner automotriz (13-mar-2026) | — | 16:51 | 17:04 | 16:58 | 16:40 |
  | Collar relajante (1-abr-2026) | 08:57 | 09:29 | 09:15 | 09:08 | — |

  Una clase de un curso subiría en paralelo, no por turnos; es un operador (o un servicio que opera las cinco con el
  mismo catálogo). `sg-v2` solo une 302330 / 303430 (3 co-subidas); las otras tres quedan fuera (recobrado, no
  precisión).

## 8. Comandos y guiones

Guiones en el scratchpad de la sesión (no versionados; lo esencial de cada uno está aquí):

1. `step1_links.py` (23:25, 12.7 s): `django.setup()`; `SET SESSION CHARACTERISTICS AS TRANSACTION READ ONLY`;
   `recs, meta = si.load_supplier_records()`; `pairs = si.load_product_pairs(10, 3600)`;
   `cat = si.catalog_evidence(pairs, 600, 0.7)`; `v1 = si.group_suppliers(recs, si.GROUPINGS["sg-v1"])`;
   `v2 = si.group_suppliers(recs, si.GROUPINGS["sg-v2"], cat)`; enlaces nuevos = los de `v2.links` de tipo
   `co_upload` / `name_catalog` cuyas cuentas no son una identidad en `v1` (la misma definición que
   `scripts/analysis/supplier_identity_v2_eval.py`); grupos que crecen = componentes de `v2` con cuentas de ≥ 2
   identidades de `v1`. Salida: 86 enlaces, 59 grupos, 15 con ≥ 3 cuentas, 140 cuentas implicadas.
2. `step2_products.py` (23:26, 3.3 s): los 35,296 productos activos de esas 140 cuentas (título, precios, SKU,
   `md5` de la descripción, primera hora y nombres de archivo de la galería, bodegas y stock de
   `raw_data->'warehouse_product'`, categorías) y `warehouses`.
3. `step3_dossier.py`: métricas por pareja (§1); SKU «privado» = `sku` sin espacios, no solo `[\d.,#-]`, ≥ 4
   caracteres alfanuméricos; stock = suma de `warehouse_product[].stock`.
4. `step4_migracion.py`: co-subidas con las dos horas en 2023-12-06/07/11/12/19/20 (hora de Bogotá), y cuántas quedan
   si en esos días se exige |Δ`product_id`| ≤ 10 / 20 / 50.
5. `step5_csv.py`: une las etiquetas escritas a mano con las métricas y escribe el CSV y las tablas de §0 (Wilson al 95 %).

SQL de solo lectura con `py .claude/skills/mse-contexto/scripts/sql_ro.py -f <archivo>`: el de §4; el de quién
comparte fotos con una red (`WITH base AS (SELECT DISTINCT ih.phash FROM image_hashes ih JOIN products p USING
(product_id) WHERE p.supplier_id IN (…) AND p.is_active) SELECT p.supplier_id, count(DISTINCT p.product_id) … GROUP BY 1
ORDER BY 3 DESC`: para 290771 / 859966 la tercera cuenta comparte 4 productos; para 302330 / 303430, las cinco
«IMPORTACIONES» comparten 6–15); y el listado por `product_id` de las cinco «IMPORTACIONES» de §7.

Memoria: el guion más grande ocupó < 0.5 GB; la memoria comprometida del equipo estaba en 54.5 GB por el
vectorizador y los procesos de otros agentes, así que no se lanzó nada pesado.

## 9. Qué no se hizo y límites

- **Una sola revisora** y etiquetas con confianza subjetiva; no hay segunda opinión. Las 26 SAME del autor fuera de
  los grupos ≥ 3 (salvo 2) no se revisaron de nuevo: en la cifra de los 86 enlaces cuentan con la etiqueta del autor.
- El stock es una foto (la del último scrape de cada producto): «agotados sincronizados» no prueba que el stock se
  mueva junto en el tiempo; no hay historial (`product_stock_log` está vacío).
- La red de Cali es SAME_BUSINESS por el criterio de D-396; si el dueño quisiera tratar las redes aparte, cambian 5
  parejas (sensibilidad en §0).
- No se descargaron fotos (§1). No se revisaron los grupos de `sg-v1` que no cambian.
- El ajuste D-451 y las señales de D-453 no están implementados: son propuestas.

## 10. Filas de cronología

Dos filas en [`cronologia.md`](../bitacora/cronologia.md), ambas a las 23:49 (hora de `date` al escribirlas): el resultado de la
verificación con el veredicto (D-450) y el hallazgo de la migración (H-471, D-451).
