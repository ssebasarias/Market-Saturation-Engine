# 06 · Inventario privado, criterio de «baratija» y nombres distintos de un mismo producto

- **Autor:** agente-investigacion-3 (Claude Sonnet 5), sesión autónoma del 2026-09-27/28.
- **Rango de IDs:** H-420…H-429, D-400…D-409 (reservado en `docs/bitacora/README.md`).
- **Rama:** `docs/research-06`, worktree `../mse-wt-research3` desde `desarrollo@8f7b2bf`.
- **Método:** SQL de **solo lectura** contra `mse_dev` (`.claude/skills/mse-contexto/scripts/sql_ro.py`) para las tres
  preguntas; búsqueda web y lectura de páginas públicas para la pregunta 1 y 2. Ninguna credencial de Dropi, ningún
  login, ningún cambio de código ni de BD.
- **Ojo con H-414 y H-415:** mientras se investigaba esta pregunta, el orquestador-noche-27 escribió H-414 (22:36 del
  27, `private_product_inventories` como indicio de rotación/ventas) y H-415 (evidencia con casos concretos sobre la
  compuerta de valor). Este documento **cita y amplía ambos**, no los repite.

## Resumen ejecutivo

Tres preguntas, en el orden del encargo, pero las recomendaciones se ordenan más abajo por su **impacto esperado
sobre el duplicado no fusionado (H-018)**, que es el error caro del proyecto.

| # | Pregunta | Respuesta corta |
|---|---|---|
| 1 | ¿Qué es el «inventario privado»? | Con datos propios: es una reserva de **stock** que otro usuario (no el proveedor) aparta dentro del mismo listado (H-281, H-414, H-420). Con fuentes públicas: **no se encontró** ningún artículo de Dropi que use el término ni que documente el campo; la pieza pública más parecida es de un competidor (Hoko) y **no se pudo verificar leyendo la página directamente** (H-421). No hay indicio de que sea una restricción de «quién puede vender» — al contrario, el listado sigue bajo el proveedor original. |
| 2 | ¿Qué es una «baratija»? | La compuerta actual (precio ≥ 17,000 COP, margen relativo ≥ 0.20) dejó pasar a 22,710 entregables en `cv2.7`; el 43.6 % tiene menos de 30,000 COP de margen absoluto (H-423), y el piso de precio excluye casos concretos con margen absoluto enorme y demanda alta (H-415, H-422: «medias terapia magnética», 43,900 COP de margen absoluto a 6,000 COP de precio). La economía externa (flete + comisión + CPA + rechazo, fuentes no oficiales, H-424) sugiere que lo que define la baratija es el margen **absoluto**, no el precio de costo. |
| 3 | ¿Cómo nombran proveedores distintos el mismo producto? | 38 pares SAME/VARIANT etiquetados (fuente CLAUDE) no comparten ninguna palabra de título; 6 patrones (sinónimo regional, marca/genérico, código de proveedor persistente, error tipográfico, cantidad/empaque, título no informativo) con ejemplos verificables en la BD (H-426…H-428). |

### Recomendaciones, ordenadas por impacto esperado sobre H-018 (duplicado no fusionado)

| # | Recomendación | Qué cambia en MSE | Con qué se prueba | Costo |
|---|---|---|---|---|
| 1 | **Señal de código de proveedor compartido** (D-402) | Nueva bandera de alta prioridad para el juez cuando dos listados de distinto proveedor comparten un token alfanumérico corto (tipo SKU: `a9`, `k9`) aunque el resto del título no comparta nada | Medir precisión de la regla sobre las 377 etiquetas CLAUDE existentes antes de tocar producción; 2 casos ya confirmados en H-427 | Sin GPU; script + SQL, build `-lab`; horas |
| 2 | **Diccionario de sinónimos** para sondas del buscador y, si mide bien, para normalizar `title_clean` antes del embedding (D-403) | Aumenta el recall del carril `title_knn_bge` para pares que hoy caen fuera del radio 0.65 por sinónimo regional (morral/maleta), español/inglés (freidora de aire/air fryer) o marca/genérico | Repetir `embed_titles` sobre una muestra (≤ 500 títulos) con y sin normalización y comparar el coseno de los 38 pares de H-426 | Ollama compartido, minutos; sin GPU dedicada |
| 3 | **Medir si el inventario privado (≥ 3 usuarios) es un canal de competencia invisible al clusterizador** (D-408) | Ninguna todavía: primero medir si esos clústeres tienen más error de sub-fusión que el resto, con etiquetas ya existentes | Comparar clústeres con y sin inventario privado en la base `verif`/CLAUDE ya anotada | Solo SQL, sin GPU; horas |
| 4 | **Mostrar el inventario privado en la ficha de producto de la UI** (D-400), sin excluir | Transparencia para el dropshipper: cuántos usuarios y unidades aparta otra gente en ese mismo listado | El bloque ya existe en la exportación del tester (`tester_export.py`); falta en `/v2/ganadores` | Frontend, sin GPU; horas |
| 5 | **Reemplazar el piso de precio por un piso de margen absoluto** en la compuerta de valor (D-404, D-405) | `margin_abs ≥ 20,000 COP` y `margin_rel ≥ 0.20`, probando primero **sin** el piso de precio de 17,000 COP (los casos de H-415/H-422 muestran que ese piso excluye productos baratos con margen absoluto grande y demanda alta) | Simulado con SQL de solo lectura sobre `cv2.7` (H-429): de 22,710 a 16,130–20,457 entregables según la variante; validado contra 2 casos concretos de H-415 (H-422) | `score_winners_v2 --ranking-only`, sin GPU; minutos |

Las recomendaciones 1–3 tocan directamente el error de fusión (H-018: dos listados del mismo producto que deberían
contar como 1 identidad y no como 2+). Las recomendaciones 4–5 no cambian el clustering ni la fusión: son filtros y
transparencia posteriores, de menor impacto sobre H-018 pero de impacto directo sobre lo que el dropshipper ve.

## Notación

- **COP**: pesos colombianos. **CPA**: costo por adquisición/compra (costo por pedido generado por publicidad).
- **`sale_price`** (campo de `products` y de `ranking_breakdown.gate.values`): precio al que el **proveedor** vende
  el producto al dropshipper (el «precio de venta» de Dropi); **no** es el precio al consumidor final. `winners-v2.md
  §12.2` lo llama «precio del proveedor» / «venta»; `suggested_price` es el precio sugerido al consumidor final.
  `margin_abs = suggested_price − sale_price`; `margin_rel = margin_abs / suggested_price` (confirmado en
  `saturation_engine/services/winners_v2/ranking.py:219-266`).
- **Jaccard de palabras** entre dos títulos = |intersección de tokens ≥ 3 letras| / |unión|. Jaccard = 0 significa
  que ninguna palabra de ≥ 3 letras se repite entre los dos títulos. Cálculo propio (SQL), no de una fuente externa.
- **(no verificado)**: no se encontró una fuente que lo confirme o niegue; se distingue de una cifra medida.

---

## 1. ¿Qué es el «inventario privado»?

### 1.1 Lo que dicen nuestros propios datos

Dos campos distintos en `products.raw_data`, confirmados con SQL de solo lectura (27 sep):

**(a) `private_product_inventories`** (H-281, H-346, H-414): una lista de entradas, una por usuario que aparta stock
del listado. Estructura exacta (muestra de 5 productos, 27 sep):

```
{'user': {'id': 693927, 'name': 'Cristian'}, 'stock': 97, 'user_id': 693927,
 'product_id': 2123924, 'variation_id': None, 'last_quantity_separed': 100}
```

`user_id` es casi siempre **distinto** del `supplier_id` de la fila (E7 y H-414 ya filtran así): el listado sigue
bajo la marca del proveedor original; la entrada solo añade que otro usuario (`Cristian`, en el ejemplo) apartó 100
unidades y le quedan 97. El nombre del campo en la API de Dropi (`last_quantity_separed`, «separado» = apartado) y su
estructura (una fila por usuario, con su propio stock restante) son compatibles con una **reserva de stock por
usuario**, no con una lista de «quién tiene permiso de vender esto».

Cifras (H-414, ampliadas 27 sep): 193,634 productos activos, **4,615 (2.38 %)** con ≥ 1 entrada de inventario
privado, 18,055 entradas, 2,950 usuarios distintos, mediana 1 usuario y 100 unidades separadas por producto,
**máximo 23 usuarios distintos apartando stock del mismo producto** (un caso extremo: mucha gente reservando el
mismo artículo a la vez). H-414 ya mostró que `separado − stock` (rotación estimada) es ≥ 200 unidades en 564
productos, con 8.0 usuarios de media frente a 3.2–3.5 en el resto: más usuarios de inventario privado va con más
rotación, coherente con la hipótesis de H-414 (separado − stock ≈ ventas, **no confirmado con Dropi**).

**(b) `privated_product`** (booleano, a nivel de producto, distinto del anterior): de 193,870 productos con esta
clave, **solo 1 la tiene en `True`** (H-420: producto 2135953, «Ocuz Lumina Kojic», proveedor 879201, `sale_price` y
`suggested_price` = 1.00 COP — precios de marcador, no reales). Es coherente con la muestra de 5,356 productos del
índice que citó el orquestador (todos `False`): el campo existe pero casi nunca se usa. Con un solo caso no se puede
confirmar qué significa; la hipótesis más simple, dado el precio de 1 COP, es que marca un **borrador** del
proveedor (producto aún no terminado de configurar), no una restricción de venta — pero esto es **inferencia con
n = 1, no verificada**.

**Conclusión con datos propios:** ninguno de los dos campos indica que «solo ciertas personas puedan vender» un
producto. El primero (`private_product_inventories`) es, con la evidencia disponible, una reserva de stock dentro de
un listado que sigue siendo del proveedor de siempre; el segundo (`privated_product`) es casi inexistente en la
práctica y su significado no se pudo confirmar.

### 1.2 Lo que dicen las fuentes públicas (H-421)

Se buscó el término «inventario privado» y variantes («producto privado», «stock privado», «apartar stock»,
«separar stock») en: el sitio y blog de Dropi (dropi.co, dropi.mx, dropi.cl, dropi.ec, dropi.ar), sus términos y
condiciones, su centro de ayuda (no se encontró un dominio de soporte indexado), su academia (academiadropi.co,
academy.dropi.co), YouTube, foros/redes y una documentación de su API publicada en Scribd.

- **No se encontró ningún artículo, video o cláusula de Dropi que use el término «inventario privado»** ni que
  explique el campo `private_product_inventories`. El intento de leer la documentación de la API en Scribd
  (`es.scribd.com/document/683043719/...` y `.../804372978/...`) no permitió obtener el cuerpo del documento con
  WebFetch (solo la portada del listado); un resultado de búsqueda anterior sugirió que el campo aparecía «vacío»
  en un ejemplo, pero **no se pudo verificar leyendo la fuente** — se descarta como cita.
- Los términos y condiciones de Dropi Chile (URL de una revisión de nov-2025) devolvieron 404 al intentar leerlos
  directamente; no se pudo confirmar su contenido.
- **Analogía con un competidor**: un resultado de búsqueda (no verificado con lectura directa de la página; dos
  intentos de `WebFetch` sobre páginas candidatas de Hoko y de un blog de reseñas no reprodujeron la cita) describe
  que Hoko, otra plataforma de dropshipping contraentrega en Colombia, ofrece «stocks privados»: apartar inventario
  en la bodega de un proveedor para un producto que vende bien, garantizando disponibilidad. Esto **es** compatible
  con la estructura de `last_quantity_separed` de Dropi, pero la fuente concreta no se pudo confirmar por lectura
  directa — se marca **(no verificado)**.
- Ninguna fuente pública (ni la analogía con Hoko) sugiere que el inventario privado limite quién puede vender un
  producto o que haga falta pedir permiso al proveedor para acceder a él.

### 1.3 Cruce con la saturación (H-281, H-346, réplica)

En `cv2.5`, los clústeres PRODUCT con algún miembro con inventario privado tienen **más** identidades de proveedor
que el resto (1.63 de media frente a 1.27; 12.0 % con ≥ 3 identidades frente a 5.2 %) y son candidatos y entregables
con **menos** frecuencia (59.1 %/25.0 % frente a 65.4 %/31.7 %). En la lista del tester de `cv2.5`, 606 de 24,791
entregables (2.4 %) tienen inventario privado, con 3 en el top-100 y 9 en el top-500 (H-346): el orden actual no los
favorece ni los castiga.

### 1.4 Conclusión práctica para MSE

1. **No hay evidencia de que sea una barrera de venta.** El listado sigue apareciendo en el catálogo general bajo
   el proveedor original (1.1); ningún dropshipper necesita "pedir acceso" a nada distinto de lo normal.
2. **Es, con la evidencia disponible, una señal doble**: de demanda (otros dropshippers ya apostaron por ese
   producto, H-414) y de competencia potencial (esos mismos dropshippers pueden estar vendiéndolo ya, aunque MSE no
   los cuenta como identidad de proveedor porque no tienen un listado propio — este punto es **inferencia propia, no
   confirmada**: no se verificó si un usuario de inventario privado revende bajo su propia tienda o solo participa
   del mismo pedido a través de Dropi).
3. **Recomendación**: **mostrarlo marcado, no excluirlo.** Excluir descartaría ≈ 600 entregables de `cv2.7`
   (2.4 %, con presencia en el top-100) sin evidencia de que sean peor oportunidad; la correlación con más
   identidades ya la captura, en parte, `P(S≤2)`. Ver D-400, D-401, D-408.

---

## 2. ¿Qué es una «baratija»?

### 2.1 La compuerta de valor actual (`docs/winners-v2.md §12.2`)

Un candidato es entregable si pasa, entre otras, dos reglas de valor: **`precio_bajo`** (precio del proveedor,
`sale_price`, ≥ 17,000 COP) y **`margen_bajo`** (`margin_rel = (suggested_price − sale_price)/suggested_price` ≥
0.20). Ambos umbrales salen de percentiles del catálogo (p20 de precio, p25 del cociente sugerido/venta), no de una
economía de pedido.

### 2.2 Economía de un pedido contraentrega en Colombia (fuentes secundarias, **no oficiales de Dropi**)

No se encontró una fuente oficial de Dropi con esta economía completa; las cifras siguientes vienen de blogs
especializados en dropshipping contraentrega LATAM (bibliografía, §5) y **no están auditadas**. Se citan como
punto de partida, no como verdad medida:

| Costo | Cifra citada | Fuente |
|---|---|---|
| Flete urbano (hasta 1 kg) | 10,500–15,000 COP | Andrey Business (tarifas Interrapidísimo 2026) |
| Flete zona especial/rural | 18,000–25,000 COP | ídem |
| Comisión de la transportadora por recaudo contraentrega | 3–5 % del valor declarado, mínimo ≈ 3,000 COP | ídem |
| Comisión de la plataforma (Dropi) | 3–7 % del valor del producto | Andrey Business (tarifas Dropi) |
| Costo por compra (CPA) en Meta/TikTok Ads | 15,000–30,000 COP por pedido; un caso citado 18,000–28,000 COP para productos de 90,000–180,000 COP | ídem |
| Costo de confirmar un pedido (manual o con IA) | 1,000–5,000 COP (≈ 2,000 con herramientas de IA) | ídem |
| Tasa de entrega exitosa | 65–80 % con confirmación previa; 50–60 % sin ella | Talkyria (resultado de búsqueda, no verificado con lectura directa) |
| Costo logístico de una devolución/rechazo | 15,000–35,000 COP | ídem |
| Ejemplo propio de un autor: costo de «novedades» (pedidos no entregados) distribuido entre los sí entregados, con 75 % de entrega exitosa | 26,831 COP (un caso: masajeador de cuello) | Andrey Business |

Con estas cifras, un pedido **entregado** carga, en el peor caso razonable, ≈ 25,000 (flete) + 6,300 (comisión
plataforma, 7 % de 90,000) + 4,500 (comisión contraentrega) + 30,000 (CPA) ≈ **65,800 COP** de costos antes de
ganancia; en el mejor caso, ≈ 10,500 + 2,000 + 3,000 + 15,000 ≈ **30,500 COP**. Esto es un cálculo propio a partir de
las cifras de la tabla, no una fuente única — se ofrece como rango, no como cifra exacta.

### 2.3 Lo que hay hoy en `cv2.7` (SQL de solo lectura, 27 sep)

De los **22,710 entregables** de `cv2.7`, la distribución de `margin_abs` (mediana de `suggested_price − sale_price`
por clúster):

| percentil / umbral | valor |
|---|---:|
| p10 | 13,000 COP |
| p25 | 20,000 COP |
| p50 (mediana) | 30,900 COP |
| < 10,000 COP | 1,070 (4.7 %) |
| < 15,000 COP | 2,716 (12.0 %) |
| < 20,000 COP | 4,516 (19.9 %) |
| < 25,000 COP | 7,738 (34.1 %) |
| < 30,000 COP | 9,903 (43.6 %) |
| < 40,000 COP | 13,923 (61.3 %) |

Comparado con el rango de la §2.2 (≈ 30,500–65,800 COP de costos por pedido entregado), **entre el 44 % y el 61 % de
los entregables actuales tienen un margen absoluto que, en el mejor caso, apenas cubre esos costos** — la compuerta
actual filtra por proporción (margen relativo) y por un precio mínimo, pero no impone un piso en pesos que se pueda
comparar contra el costo real de vender por contraentrega. Esto es, con las fuentes disponibles, lo más parecido a
una definición operativa de «baratija»: un producto cuyo margen absoluto no alcanza a cubrir flete + comisiones +
publicidad + rechazo de un pedido típico, sin importar qué tan alto sea su margen relativo.

### 2.4 Por qué el precio mínimo pesa menos que el margen relativo — y a veces excluye buenos productos

Sobre el pool de 49,802 candidatos de `cv2.7` (SQL de solo lectura):

| grupo (excluido solo por esta regla) | candidatos | mediana `margin_abs` | ≥ 20,000 COP | ≥ 15,000 COP |
|---|---:|---:|---:|---:|
| `precio_bajo` (precio < 17,000, margen relativo ya ≥ 0.20) | 8,004 | 11,000 COP | 28.3 % | 38.2 % |
| `margen_bajo` (margen relativo < 0.20, precio ya ≥ 17,000) | 7,698 | 5,000 COP | 20.8 % | 25.0 % |

El filtro de margen relativo deja fuera, en mediana, productos con **menos** plata real por unidad que el de precio
mínimo. El orquestador aportó evidencia adicional con casos concretos (H-415, ampliada en H-422) sobre 792 clústeres
de 1 proveedor con rotación de inventario privado ≥ 50 unidades (H-414: señal de demanda revelada): de esos, solo
117 son entregables en `cv2.7` y ≈ 296 los tumba la compuerta, 142 de ellos por `precio_bajo`. Dos ejemplos,
confirmados de forma independiente con SQL de solo lectura (27 sep):

| producto | precio proveedor | sugerido | margen absoluto | margen relativo | regla que lo excluye |
|---|---:|---:|---:|---:|---|
| 136588 «medias terapia magnética» (cluster 467532) | 6,000 COP | 49,900 COP | **43,900 COP** | 0.88 | solo `precio_bajo` |
| 2011689 «elimina células muertas» (cluster 541203) | 13,200 COP | 18,899 COP | 5,699 COP | 0.30 | solo `precio_bajo` |

El primero es, con 1,534 unidades rotadas de inventario privado (H-415) y P(S≤2) = 0.98, un producto barato con
mucho margen absoluto y demanda revelada: la compuerta actual lo excluye solo porque cuesta menos de 17,000 COP. El
segundo es barato y también queda fuera de precio, pero su margen absoluto (5,699 COP) es bajo — el candidato real
a «baratija». **El piso de precio no distingue entre los dos casos; el margen absoluto sí** (H-422).

### 2.5 Seis compuertas alternativas, medidas sobre `cv2.7`

Sobre el pool de 40,121 candidatos que pasan **todas** las demás reglas de la compuerta (título, foto, stock, tipo
de listado, sugerido plausible) — SQL de solo lectura, sin repuntuar nada:

| propuesta | regla | entregables (simulado) | Δ vs. actual | ¿rescata a 136588? | ¿deja fuera a 2011689? |
|---|---|---:|---:|---|---|
| **A** (actual) | precio ≥ 17,000 y margen relativo ≥ 0.20 | 22,710 | — | no | sí |
| **B** | precio ≥ 17,000 y margen absoluto ≥ 20,000 | 19,795 | −12.8 % | no | sí |
| **C** | precio ≥ 17,000 y margen absoluto ≥ 25,000 | 16,130 | −29.0 % | no | sí |
| **D** | precio ≥ 15,000, margen absoluto ≥ 20,000 y margen relativo ≥ 0.15 | 19,602 | −13.7 % | no | sí |
| **E** | margen absoluto ≥ 20,000 y margen relativo ≥ 0.20 (**sin piso de precio**) | 20,457 | −9.9 % | **sí** | sí |
| **F** | precio ≥ 17,000 y margen absoluto ≥ 30,000 | 13,819 | −39.1 % | no | sí |

Solo la propuesta **E** (quitar el piso de precio y exigir margen absoluto y relativo a la vez) deja pasar al
producto barato con margen y demanda real (136588) y sigue excluyendo al de poco margen (2011689). Riesgo medido de
quitar el piso de precio: de los 20,457 candidatos que pasarían con E, **57 (0.28 %) tienen precio del proveedor
< 5,000 COP** — conviene revisarlos a mano antes de aplicar la propuesta, porque H-415 advierte de pseudoproductos
(«DESPACHO EXPRESS», «PEDIDO» a 1 COP) y productos digitales (libros) que podrían tener un `suggested_price`
distorsionado y colarse con un margen absoluto artificialmente alto.

### 2.6 Propuesta

La evidencia (H-415, H-422) apunta a que el margen **absoluto** es el criterio correcto para «baratija», y que el
piso de precio actual (17,000 COP) es, en el mejor de los casos, redundante y, en el peor, descarta productos
buenos. Se recomienda probar la **propuesta E** en un build de laboratorio, con la revisión manual previa de los 57
casos de riesgo, antes de decidir si sustituye a la compuerta A en producción (D-404, D-405, D-409).

---

## 3. Un mismo producto con nombres distintos

### 3.1 Universo etiquetado

De 377 pares con etiqueta CLAUDE (280 SAME, 97 VARIANT, 1,498 DIFFERENT, 79 UNSURE — `pair_labels`, SQL de solo
lectura), **38 pares SAME/VARIANT tienen Jaccard de palabras = 0**: ni una palabra de ≥ 3 letras se repite entre los
dos títulos. Es decir, en el 10 % de los pares SAME/VARIANT etiquetados, el título por sí solo no da ninguna pista
léxica de que es el mismo producto (los anotadores decidieron con la foto).

### 3.2 Seis patrones (con ejemplos verificables por `product_id`)

| patrón | ejemplo (`pid_a` ↔ `pid_b`, título A ↔ título B) | regla de búsqueda sugerida |
|---|---|---|
| **Sinónimo regional** (bolsos) | 884797↔2002160 «bolso de seguridad morral anti robo» ↔ «canguro antirrobo»; 620530↔680823 «bolso... pechero» ↔ «maleta antirobo usb candado»; 1383194↔2219192 «morral amazon zapatero» ↔ «maleta viajera 808» | buscar también por «canguro», «maleta», «morral», «bolso» como sinónimos entre sí |
| **Sinónimo regional** (audio, afeitado, organizadores) | 2209273↔2222461 y 2220832↔2222468 «audífonos» ↔ «auriculares»; 458795↔1382152, 100177↔750580, 156706↔2021177 «máquina de afeitar»/«patillera» ↔ «afeitadora»; 921746↔1426569 «estante/repisa» ↔ «bandeja organizadora» | tratar como sinónimos intercambiables al buscar |
| **Español/inglés** | 469589↔911417 «freidora de aire» ↔ «air fryer»; 60597↔1244930 «pistola de masaje» ↔ «masajeador facial gun» | incluir el término en inglés al buscar |
| **Marca vs. genérico** | 911371↔1772904 «bahara king» (con error) ↔ «perfume bharara king edp»; 2222057↔2231479 «concha qlion» ↔ «potenciador cápsula q-lion»; 156706↔2021177 «geemy 3en1» ↔ «...gm566» | buscar por el token de marca solo, y también sin él |
| **Código de proveedor persistente** | 274796↔399371 comparten «a9» («mini cámara espía a9 gravador voz wifi» ↔ «camara a9 con imán y wifi, recargable»); 1724282↔1923992 comparten «k9» («micrófono inalámbrico k9» ↔ «microfono solapa sencillo k9 tipo c + p») | extraer tokens cortos alfanuméricos (letra+dígitos) y usarlos como ancla de búsqueda |
| **Error tipográfico / transliteración** | 1863525↔1961118 «comprensor» ↔ «compresor»; 1827411↔1862389 «ashawagandha» ↔ «ashawanda» (ambas mal escritas de «ashwagandha») | tolerar distancia de edición ≤ 2 en el término ancla |
| **Cantidad/empaque** (VARIANT) | 418075↔1905758 «camara espia a9» ↔ «dos mini cámaras espía inalámbricas» (x1 vs. x2) | separar el núcleo del producto de x1/x2/kit/combo al comparar |
| **Título no informativo** (higiene, no sinónimo) | 670768↔1236427 «en modificacion» ↔ «cama para mascotas en dona antiestres»; 603040↔1840784 frase publicitaria ↔ «exprimidor de naranja eléctrico» | si el título no describe el producto, buscar por categoría + imagen, no por texto |

### 3.3 Uso previsto y limitación actual

Esta tabla se preparó para las «sondas con el MCP» que menciona el encargo (comparar cómo el buscador de Dropi
encuentra el mismo producto con nombres distintos). **A las 22:34 del 27 de septiembre el orquestador registró que
el clasificador de permisos denegó explorar credenciales para el login del MCP** («Credential Exploration»); las
sondas quedan pendientes de que el dueño autorice el login del día (D-003, D-008). Esta tabla queda lista para
cuando esa autorización llegue.

### 3.4 Señal no explotada: código de proveedor compartido

De los 38 pares, 2 comparten un código corto (tipo SKU) que persiste igual en ambos títulos aunque el resto cambie
del todo (H-427). No es una muestra grande, pero es una señal barata (una expresión regular) que hoy no participa ni
en `retrieval-v2` ni en las bandas de `bands-v3`/`bands-v4`. Es la recomendación con más impacto esperado sobre
H-018 de este documento: puede rescatar fusiones que hoy se pierden precisamente porque el título cambió por
completo (D-402).

---

## 4. Lo que quedó sin verificar

1. **Si «inventario privado» es de verdad una reserva pagada de antemano o solo una anotación de interés/apartado
   sin cobro** — no se encontró ninguna fuente de Dropi que lo explique (§1.2).
2. **Si un usuario de inventario privado revende el producto por su cuenta (tienda propia) o solo participa del
   mismo pedido dentro de Dropi** — es la base de la hipótesis de «competencia invisible al clusterizador» (D-408)
   y no se pudo confirmar ni con fuentes públicas ni con datos propios.
3. **Qué significa `privated_product` = `True`** — solo hay 1 caso en todo el catálogo; la hipótesis de «borrador
   sin publicar» es plausible por el precio de 1 COP pero no está confirmada.
4. **La cita de Hoko sobre «stocks privados»** — viene de un resultado de búsqueda, no de una lectura directa de la
   página (dos intentos de `WebFetch` no la reprodujeron). Se mantiene en el documento marcada como no verificada
   porque es, aun así, la pieza pública más cercana al mecanismo que muestran nuestros propios datos.
5. **Las cifras de economía de pedido (§2.2)** — ninguna es de Dropi directamente; todas son de blogs
   independientes, sin auditoría conocida. Sirven de punto de partida, no de umbral definitivo.
6. **Cuántos productos en todo el catálogo tienen un título no informativo** tipo «en modificación» — solo se vio en
   la muestra de 377 pares etiquetados (2 casos); no se dimensionó en todo el catálogo (D-406).
7. **Si los 57 candidatos de precio < 5,000 COP que pasarían con la propuesta E son pseudoproductos o productos
   reales** — no se revisaron uno por uno (D-404 lo deja como paso previo obligatorio).

## 5. Bibliografía

Consultado el 2026-09-27 salvo que se indique otra fecha. Se marca **[fetch directo]** cuando se leyó la página con
WebFetch y **[resultado de búsqueda]** cuando la cita viene de un snippet de búsqueda sin lectura directa confirmada.

1. Dropi Colombia — «Inicia tu negocio con Dropshipping». https://www.dropi.co/soluciones-para-dropshippers
   **[resultado de búsqueda]**.
2. Dropi — «Qué es Dropshipping: Todo lo que Necesitas Saber para Empezar desde Cero». Blog de Dropi.
   https://dropi.co/blog/que-es-dropshipping-guia-principiantes/ **[resultado de búsqueda]**.
3. Dropi — «Soluciones para Marca Propia». https://dropi.co/soluciones-para-marca-propia **[fetch directo]**: no
   detalla mecánica de inventario ni reserva de stock.
4. Dropi Chile — Contrato de términos y condiciones para dropshippers (v2.0, nov-2025).
   https://dropi.co/cl/wp-content/uploads/2026/02/V2.0-DEFINITIVO-CONTRATO-DE-TERMINOS-Y-CONDICIONES-DROPSHIPPERS-NOV-2025-1.pdf
   — intento de **[fetch directo]**: HTTP 404, no accesible.
5. Andrey Business — «Dropi Cómo Funciona 2026: Guía Real (Dropshipper + Proveedor)».
   https://www.andreybusiness.com/blog/dropi-como-funciona-2026-guia-para-dropshipper-proveedor-y-emprendedor
   **[fetch directo]**: sin mención de inventario privado ni reserva de stock.
6. Andrey Business — «Tarifas Dropi: Calcula Costos y Rentabilidad en Dropshipping».
   https://www.andreybusiness.com/blog/tarifas-dropi-calcular-costos-rentabilidad-dropshipping-2026 **[fetch
   directo]**: comisión Dropi 3–7 %, flete 10,000–25,000 COP, CPA 15,000–30,000 COP (18,000–28,000 en un caso real
   del autor), confirmación 1,000–5,000 COP, fórmula `PV = CTOV/(1−MGD)`, margen bruto recomendado 35–45 %, margen
   neto objetivo 20–30 %.
7. Andrey Business — «Dropshipping Contra Entrega: Guía Definitiva 2026 para LATAM».
   https://www.andreybusiness.com/blog/dropshipping-contra-entrega-guia-definitiva-2026 **[fetch directo]**: tasa de
   entrega 65–80 %, margen neto realista 15–25 %, ticket típico en Colombia 60,000–150,000 COP.
8. Andrey Business — «Tarifas Interrapidísimo 2026: Precios Envío Dropshipping LATAM».
   https://www.andreybusiness.com/blog/interrapidisimo-tarifas-precio-envio-2026 **[fetch directo]**: tarifas por
   zona y peso (10,500–25,000 COP), comisión contraentrega 3–5 % (mínimo ≈ 3,000 COP); el propio artículo advierte
   que son «precios de referencia», no oficiales.
9. Talkyria — «Dropshipping Contraentrega: Como Funciona y Como Evitar Devoluciones».
   https://talkyria.com/blog/dropshipping-contra-entrega-como-funciona **[resultado de búsqueda]**: tasas de rechazo
   10–40 % según confirmación, costo logístico de una devolución 15,000–35,000 COP.
10. Hoko (vía un artículo o reseña de terceros) — función de «stocks privados» (apartar inventario de un producto
    que vende bien). **[resultado de búsqueda, no verificado]**: dos intentos de `WebFetch` sobre páginas candidatas
    (`hoko.com.co/blog/como-tener-mi-tienda-en-linea-dropshipping-con-hoko/4` y `el-socio.com/dropshipping/hoko/`,
    esta última inalcanzable) no reprodujeron la cita.
11. Scribd — «Documentación API de Dropi». https://es.scribd.com/document/683043719/Documentacion-de-Dropi-docx-7
    — intento de **[fetch directo]**: solo devolvió la portada del documento, sin cuerpo legible; no se pudo citar
    contenido.
12. Scribd — «Documentación API de Integraciones Dropi».
    https://es.scribd.com/document/804372978/Integrations-Core-Dropi-2 — mismo resultado que (11).
13. Dropi — «Pago Contra Entrega en Colombia: Qué es, Cómo Funciona y Por Qué Triplica tus Ventas».
    https://dropi.co/blog/pago-contra-entrega-colombia/ — intento de **[fetch directo]**: HTTP 404.

### Fuentes internas (datos propios del proyecto, no bibliografía externa)

- `docs/bitacora/hallazgos.md`: H-281, H-346, H-390…H-393, H-410…H-415.
- `docs/evidencia/exp-fusion-psf2/e7-inventario-privado-cv2.5.md` y `docs/evidencia/2026-09-26-experimentos-fusion-psf2.md` §6 (E6/E7).
- `docs/evidencia/2026-09-27-demanda-inventario-privado-top30.txt` (H-415, evidencia del orquestador).
- `docs/winners-v2.md` §12 (compuerta de valor).
- `saturation_engine/services/winners_v2/ranking.py`, `scripts/exp/private_inventory_report.py`.
- Consultas SQL de solo lectura de este documento: registradas en `docs/bitacora/cronologia.md` (filas del 27 sep,
  agente-investigacion-3).
