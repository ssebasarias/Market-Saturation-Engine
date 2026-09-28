# 07 · Método del dropshipper de contraentrega y «puntaje héroe»

- **Autor:** agente-investigacion-4 (Claude Opus 5.5), sesión autónoma del 2026-09-28 (10:33–≈ 11:40, hora de Bogotá).
- **Rango de IDs:** H-555…H-559, D-535…D-539 (anotado en `docs/bitacora/README.md` por el orquestador a las 10:30).
- **Rama:** `docs/research-07`, worktree `../mse-wt-research4` desde `desarrollo@0c0a7e1`.
- **Pregunta del dueño (10:20):** «Seguir calibrando la predicción de hallazgos más orientado a lo que es el objetivo y
  el método de marketing que usan los dropshippers: entender qué son, qué hacen y cómo lo hacen».
- **Método:** búsqueda web y lectura directa de páginas (≈ 45 consultadas; §7), SQL de **solo lectura** contra
  `mse_dev` (`.claude/skills/mse-contexto/scripts/sql_ro.py`; consultas en el anexo A). Sin credenciales ni login en
  Dropi, sin escrituras en la BD, sin tocar DropTools. **No se cargó ningún modelo en Ollama:** a las 10:50 la memoria
  comprometida estaba en 49.4/61.1 GB con procesos pesados de otros agentes (regla de H-432 y de la evidencia de
  competencia de tipo: nada > 500 MB por encima de ≈ 50 GB); el piloto del juez queda como propuesta (D-536).
- **No repite:** la economía del pedido contraentrega (research 06 §2.2, H-424), las herramientas Minea/PiPiADS/
  Dropispy/Sell The Trend/Dropdata (research 04 §4.2), Bresnahan y Reiss (04 §4.1) ni Chevalier–Goolsbee/Google Trends
  (05 §2.7). Los cita cuando hace falta.

## Resumen ejecutivo

| # | Pregunta | Respuesta corta |
|---|---|---|
| 1 | ¿Qué hace un dropshipper de contraentrega con Dropi? | Elige 2–4 productos del catálogo (mira costo, stock, proveedor, fotos/videos y, con extensiones como Dropkiller o Dropdata, ventas inferidas del stock), les pone precio (≈ 2–3× el costo, ticket de 60,000–150,000 COP), los anuncia en Meta/TikTok con videos cortos hacia una landing o WhatsApp con formulario contraentrega, **confirma cada pedido por WhatsApp o llamada antes de generar la guía**, y en 3–7 días decide si sigue o descarta. Cada prueba cuesta **0.56–2.1 M COP en Meta** o **0.8–1.5 M en TikTok**; lo normal es probar **2–4 productos** antes de dar con uno rentable (H-555). |
| 2 | ¿Qué criterios de «producto ganador» usan y cuáles tienen evidencia? | Resuelve un problema, efecto «wow», demostrable en video, no se consigue en tiendas, compra por impulso, margen 2–3×, liviano, sin estacionalidad, demanda visible y poca competencia. **Solo «demostrable en video» tiene evidencia experimental** (video frente a foto: +14.5 % de ventas en un experimento de campo; más preferencia y disposición a pagar en productos hedónicos). Lo demás es práctica de mentores y herramientas sin método publicado; los umbrales discrepan (margen 2×, 2.5× o 3×; saturación con 5–6, 15–20 o 30 anunciantes) (H-558). |
| 3 | ¿Cómo detectan la saturación? | Por el lado de la **demanda publicitaria**: cuántos anunciantes activos hay en la Biblioteca de anuncios de Meta (solo muestra anuncios activos, sin gasto fuera de la UE), si los creativos son «pulidos» y llevan semanas corriendo, y la tendencia de ventas de 14–30 días. Por el lado de Dropi: proveedores «pocos y creciendo» frente a «cientos estancados». Revalidan cada semana: «un ganador de hace dos meses puede estar saturado o muerto hoy» (Dropdata). |
| 4 | ¿Qué cambia en MSE? | El dropshipper compite por **concepto** (lo que escribiría en el buscador de Dropi o de la Biblioteca de anuncios), no por clúster. En los 10 conceptos que valoró el dueño, la búsqueda por concepto en nuestra copia del catálogo encuentra **1–143 identidades de proveedor** repartidas en **1–67 clústeres** de `cv2.7`: la pasta de nanohidroxiapatita que la hoja mostraba como «1 proveedor, 96 %» la venden **13 identidades en 12 clústeres** (H-556). La valoración del dueño tiene **dos ejes** que el puntaje debe separar: calidad de héroe (le gustaron 8 conceptos con 1–32 identidades) y saturación publicitaria (marcó «viral» un concepto con 143 identidades y otro con solo 4, que MSE no puede ver desde el lado de la oferta) (H-559). |

### Recomendaciones, ordenadas por impacto esperado sobre el duplicado no fusionado (H-018)

| # | Recomendación (ID) | Qué cambia en MSE | Cómo se prueba (datos del proyecto) | Costo |
|---|---|---|---|---|
| 1 | **Competencia por concepto con «búsqueda simulada»** (D-535) | Para cada candidato, 2–3 términos de búsqueda como los escribiría un dropshipper («irrigador oral», «hidroxiapatita», «cojín coxis»); se cuentan las identidades `sg-v2` del catálogo local que los contienen (léxico + bge, sinónimos de research 06 §3.2). Nueva columna «N proveedores venden este concepto» y penalización en el orden. **No depende del clustering**: suma los fragmentos que la sobre-partición (44 %, H-530) deja sueltos. | Conteo manual de los 10 conceptos de H-535 (anexo B) y de 50 candidatos de la cabeza de `cv2.8` con anotación Opus; rama `exp/busqueda-concepto`, build `-lab` solo de columnas. Éxito: conteo automático a ±30 % del manual en ≥ 80 % y los conceptos con ≥ 10 identidades fuera del top-100. | Términos por reglas (`title_core` + sustantivo de `tipo-v1`): CPU, minutos. Con qwen3:8b para los términos: ≈ 1,140 ítems/h (research 03) → top-3,000 ≈ 2.6 h de GPU. |
| 2 | **Sonda de anunciantes para la cabeza** (D-539) | Para el top-50, contar anunciantes distintos con anuncios activos del concepto en la Biblioteca de anuncios de Meta (país Colombia) y la fecha de inicio del más antiguo; alerta «viral» con ≥ 6 anunciantes (umbral de Andrey Business, a calibrar). Marca también «Dropi Cup» y «kit de marketing del proveedor» como señales de muchos dropshippers. | Los 12 de H-535 (el dueño ya dijo cuáles son virales) y el top-50 de `cv2.8`; rama `exp/sonda-anuncios`. Éxito: el irrigador y el brasier quedan marcados; ≤ 20 % de alertas en los 8 que le gustaron. | Manual ≈ 2 min por producto (≈ 2 h para 50) o navegador sin sesión; sin GPU. La API oficial no sirve para anuncios comerciales fuera de la UE (§3.1). |
| 3 | **Juez de concepto héroe** (texto + foto) (D-536) | Seis preguntas cerradas por candidato: ¿qué problema concreto resuelve y para quién?, ¿es demostrable en un video corto?, ¿se consigue en supermercado/droguería/almacén de cadena?, ¿es de talla/moda?, ¿es estacional?, ¿está regulado (suplemento, cosmético, dispositivo)? Salida JSON con confianza por token (H-508), no verbalizada. Sus términos de búsqueda alimentan D-535. | Piloto de 200 candidatos (incluye los 12 de H-535 y los 47 del lote) contra anotación Opus ciega y 50 del dueño; rama `exp/juez-heroe`. Éxito: κ ≥ 0.6 por pregunta frente a Opus. | 200 × (≈ 3 s texto + ≈ 4.4 s foto, H-505) ≈ 25 min de GPU; top-3,000 ≈ 6 h. |
| 4 | **Puntaje `hero-v1`** (D-537) | Orden secundario dentro de la compuerta de `ranking-v4` (no la cambia): 55 puntos de concepto héroe (juez + `tipo-v1`), 30 de oportunidad (P(S≤2) del clúster y competencia por concepto), 10 de demanda (rotación de inventario privado), 5 de ventana de precio. Pesos iniciales = priors, se reajustan con las valoraciones del dueño. | §4.3: componentes calculables hoy sobre los 12 de H-535 (anexo B); después, el lote ciego de D-538. | `score_winners_v2 --ranking-only` sobre un build `-lab`; CPU, minutos (sin contar el juez). |
| 5 | **Validación con el dueño y con el tiempo** (D-538) | Lote ciego de 120 (40 cabeza `hero-v1`, 40 cabeza `ranking-v4`, 40 al azar) con tres preguntas («¿lo probarías?», «¿es héroe o catálogo?», «¿ya lo viste viral?»); y validación temporal: guardar el stock por pasada (`product_stock_log` está vacío) y ver si `hero-v1` de `cv2.8` anticipa rotación y nuevos usuarios de inventario privado en 2–4 semanas. | Éxito: precisión@50 de «lo probaría» ≥ 0.6 y ≥ 15 puntos sobre `ranking-v4`; Spearman ≥ 0.2 con la rotación futura. | Tiempo del dueño ≈ 40 min; CPU. |

Las recomendaciones 1 y 2 atacan H-018 de frente: cuentan la competencia al nivel en que la ve el comprador del
servicio (concepto y anuncios) y no heredan los errores del clustering. La 3 y la 4 mejoran la calidad de la cabeza
(menos pruebas perdidas por productos «de catálogo» o sin gancho), y la 5 es condición para adoptar la 4.

## Notación y grados de evidencia

- **[V]** leído en la página (WebFetch o texto de un PDF extraído con `pypdf`); **[B]** resultado de búsqueda sin
  lectura directa confirmada (la página devolvió 403/404/TLS o no contenía la frase); **[D]** dato propio (SQL de solo
  lectura, anexo A); **[C]** cálculo propio a partir de cifras citadas; **[I]** inferencia propia.
- Grados de evidencia de un criterio: **E1** experimento o estudio revisado por pares; **E2** datos de plataforma o de
  una herramienta con método descrito; **E3** práctica que enseñan mentores o herramientas, sin método publicado;
  **E4** no verificado.
- **Concepto** (en este documento): lo que un dropshipper escribiría en un buscador para encontrar el producto y a sus
  competidores directos («irrigador oral», «pasta dental con hidroxiapatita»). Está entre el **clúster** (mismo
  artículo, P(S≤m)) y el **tipo** de `tipo-v1` (sustantivo principal + bge ≥ 0.62, D-505…D-509).
- **Identidad** = grupo `sg-v2` de cuentas de proveedor (D-430…D-439); COP = pesos colombianos.

---

## 1. Qué hace un dropshipper de contraentrega con Dropi

### 1.1 El flujo (lo que describen las guías)

Andrey Rojas (operador de contraentrega en Colombia, Andrey Business, 15-04-2026, act. 16-09-2026) describe el flujo en
Dropi en 11 pasos [V]: registrarse; explorar el catálogo mirando costo, precio sugerido, stock, proveedor y su
calificación, ubicación de la bodega, fotos y videos del proveedor y material de marketing (paráfrasis); fijar el
precio «calculando su utilidad sobre el costo del producto y el envío»; conectar Shopify o WooCommerce; recibir el
pedido sincronizado; **confirmarlo en Dropi, lo que genera la guía**; la transportadora recoge, entrega y recauda; el
dropshipper gestiona las «novedades»; el proveedor gestiona garantías y devoluciones; Dropi descuenta costo, envío y
comisión y deposita la ganancia en la billetera (2–7 días hábiles). Cifras que da el mismo autor: entrega 70–80 %,
envío 10,000–20,000 COP, margen bruto 30–50 % antes de publicidad.

Christian Chávez (@ChrisXavo, Ecuador; libro de notas en PDF alojado en `ecommerce100k.com`, ruta de octubre de 2025)
da el procedimiento más concreto que se encontró [V, texto extraído]:

> «lo que hacemos es elegir por lo menos 3 Productos con Potencial. […] 1) Revisar que el producto tenga por lo menos
> 50 items en stock. 2) Ver que el producto haya logrado más de 50 ventas. 3) Suma el costo del proveedor para $19, así
> obtienes el precio mínimo al que debes vender el producto […] Al tener tus 3 productos, lo que tienes que hacer es
> promocionarlos y después de una semana podrás determinar cuál es el más fácil de vender, este es tu Producto
> Ganador».

El mismo documento: presupuesto inicial de «$6 dólares por día por producto», precio de venta ideal de «$25-$30
dólares», y el orden «primero los Anuncios enviarán a tu WhatsApp. Luego los Anuncios enviarán hacia tu Tienda
Online». Ojo: el autor vende sus propios productos desde su bodega a los dropshippers («¡Ya los tengo listos para ti en
mis bodegas!»): el mentor y el proveedor son la misma persona, un conflicto de interés típico de este mercado [I].

### 1.2 Cómo elige producto

- **Del catálogo, por señales visibles de venta.** Chávez pide «más de 50 ventas» y stock ≥ 50 [V]. Las herramientas
  del mercado LatAm venden justo eso: Dropkiller se describe como herramienta para rastrear ventas y stock de
  proveedores como Dropi, Aliclick y Mastershop [B, ficha de Chrome Web Store; la página principal solo confirma
  «+520K productos» y «+100K anuncios» [V]]; Dropdata actualiza «diariamente el
  top de productos Dropi según variaciones de stock y ventas inferidas» [V]. Es decir, las herramientas **infieren
  ventas por caída de stock** (método no publicado) — lo mismo que proponían research 04 §4.3 y 05 §2.7 y que MSE no
  puede hacer mientras `product_stock_log` esté vacío [D].
- **Dropi ofrece su propio «Evaluador de Producto Ganador con IA»** («Evalúa con IA si un producto tiene potencial de
  ser ganador antes de invertir»), además de calculadoras de break-even de anuncios y de precio psicológico [V,
  dropi.co/herramientas]. Las herramientas piden sesión; **sus criterios no se pudieron leer** (E4).
- **Criterios que enseñan:** §2.

### 1.3 Cómo lo prueba y cuándo lo descarta

| Fuente | Presupuesto | Duración | Regla de corte |
|---|---|---|---|
| Andrey Business, «Detectar producto ganador…» (17-04-2026) [V] | 10–20 USD/día | 3–5 días | «Si el CAC supera los $10-$12 USD en testeo, el producto es descartado» |
| Andrey Business, «Marketing digital…» (15-04-2026) [V] | 100–200 USD por producto/campaña | — | CPAC objetivo 2.50–7.00 USD; confirmación 65–85 %; no entrega 10–25 % |
| Andrey Business, «15 mejores del 2026» (15-01-2026) [V] | 20 USD/día (Facebook), 15 USD/día (TikTok) | — | ticket mínimo recomendado 100,000 COP («el flete cuesta lo mismo» a 50,000 que a 100,000) |
| Sebas Duncan (01-06-2026) [V] | 0.56–2.1 M COP (Meta) o 0.8–1.5 M COP (TikTok) **por producto** | 3–7 días | la mayoría prueba 2–4 productos antes de encontrar uno que funcione (paráfrasis) |
| Christian Chávez (PDF) [V] | 6 USD/día por producto, 3 productos | 1 semana | se queda con «el más fácil de vender» y escala a «+10 ventas/día» |
| Laudem Media (Ivan Valero, 12-07-2026; Europa/EE. UU.) [V] | 20–30 €/día TikTok, 30–50 €/día Meta; 3 ganchos por producto, video vertical UGC de 15–30 s | ciclo de 4 semanas | 0–24 h: cortar si hay clics y ninguna conversión; ROAS ≥ 1.5× para seguir, > 2× para escalar; «Un producto ganador → construye catálogo a su alrededor» |

Lectura para MSE [I]: el usuario de MSE paga **una prueba de 0.56–2.1 M COP por cada candidato que prueba** y suele
necesitar 2–4. Un falso héroe (saturado por concepto, o de catálogo sin gancho) cuesta una prueba entera; uno que no
aparece en la lista cuesta poco, porque hay miles más. Lo caro es la **precisión de la cabeza**, no el recobrado: eso
respalda D-515 («cientos, con la misma exigencia») siempre que el orden ponga arriba lo que sobrevive a una prueba.

### 1.4 Tienda de un producto, landing y WhatsApp

- Andrey Business no compara tienda de un producto frente a general; su página «Product Page vs Landing Page» no trata
  el tema pese al título [V]. DoDropshipping (act. 11-08-2026) [V] lista, sin cifras: la tienda de un producto facilita
  optimizar campañas y construir marca, pero depende de un solo ganador y no permite venta cruzada; la de nicho permite
  recompra y contenido; la general se adapta a tendencias pero retiene mal.
- El gancho de conversión en LatAm es el **formulario contraentrega de un clic** (Releasit, EasySell) sobre Shopify
  [B] o directamente **WhatsApp** (Chávez; ONE%: «un producto ganador que la gente realmente quiera comprar por
  WhatsApp») [V].
- «Producto héroe» / *hero SKU* (marcas DTC): «the single product […] that a beauty brand leads with across marketing»;
  debe tener un «punto de diferencia claro» comunicable en 10 segundos y suele ser el de mayor tasa de prueba, no el de
  mayor volumen (Beauty 2.0, glosario) [V]. Andrey aconseja lo contrario al empezar: «No te cases con un solo producto.
  Prueba múltiples productos» [V]. Las dos cosas encajan [I]: el dropshipper **prueba varios y se casa con el que
  sobrevive**; MSE aporta la lista de prueba, y cada candidato debe traer su gancho (problema, público, ángulo de video).

### 1.5 Contraentrega, confirmación y devoluciones

| Cifra | Valor | Fuente |
|---|---|---|
| Entrega efectiva | 65–80 % | Andrey, guía definitiva [V] |
| Entrega efectiva | 70–80 % | Andrey, cómo funciona Dropi [V] |
| No entrega típica | 20–35 % | Dropdata, guía definitiva (22-06-2026) [V] |
| Devoluciones | 15–30 % según nicho; la confirmación con IA o llamada las reduce 40–60 % | Talkyria (06-04-2026) [V] |
| Pedidos que se pagan al recibir | 60–85 % «de pedidos colombianos» | Talkyria [V, sin fuente] |
| Riesgo por demora | «si un cliente espera más de 10 días hábiles, el riesgo de rechazo […] se dispara» | Talkyria [V] |
| Regla operativa | «cada pedido sin confirmar es un riesgo de devolución. Una confirmación por WhatsApp antes de generar la guía baja los rechazos» | ONE% [V] |

**Contradicción con la estadística formal.** La Cámara Colombiana de Comercio Electrónico (informe 2025-I) dice que «las
tarjetas de crédito/débito dominaron con más del 60 % de participación, mientras que el pago en efectivo (puntos de
recaudo o contra entrega) continúa en descenso» [V]; un resultado de búsqueda da 4.2 % para el efectivo en el primer
trimestre de 2025 [B]. Las guías de dropshipping hablan de 60–85 % sin citar fuente. Las dos cosas pueden ser ciertas
[I]: la CCCE mide el comercio electrónico formal; el contraentrega es el canal del **comprador por impulso que llega
desde un anuncio en redes**, sin tarjeta o sin confianza en la tienda. Estudios de otros mercados apuntan a lo mismo:
en Pakistán el contraentrega se explica por riesgo percibido y confianza (Anjum y Chai 2020) [B], y en Jordania
(560 usuarios) aparece como señal que reduce la incertidumbre de compra [B]; en India, entre 25 % y 30 % de los pedidos
contraentrega vuelven al origen según prensa sectorial (Dazeinfo 2024) [B].

Consecuencia para el producto [I]: con contraentrega el cliente decide **dos veces** (al pedir y al recibir), y el
rechazo cuesta flete de ida y vuelta (research 06 §2.2: 15,000–35,000 COP por devolución). Un producto cuyo valor se
entiende al verlo en el anuncio y se confirma al abrir el paquete rechaza menos que uno que el cliente no sabe si
necesita; eso es lo que las guías llaman «resuelve un problema» y «efecto wow».

### 1.6 Dos señales del mercado que están en nuestros datos

- **«Dropi Cup».** Es una competencia de Dropi entre dropshippers (junio–agosto de 2026, 10 países, cuenta solo
  pedidos entregados) [B: dropicup.com no se pudo leer, error TLS]. En nuestro catálogo, **980 títulos activos llevan
  «Dropi cup»**, de **76 cuentas de proveedor**, y tienen inventario privado de otros usuarios el **5.1 %** de las veces frente al
  **2.4 %** del resto [D]. Interpretación [I]: son productos que el proveedor empujó para que muchos dropshippers los
  vendieran durante la competencia; señal de **competencia publicitaria**, no de oferta.
- **Kit de marketing del proveedor.** La foto de «Crevip Relieve Sciatica» en la hoja H-535 dice «Landing, Imágenes,
  videos GRATIS». Es el modelo de Dropi: **un proveedor, muchos dropshippers**. Solo el 2.9 % de los listados tiene
  descripción de más de 50 caracteres; en ellas, 174 mencionan landing, creativos, material publicitario o UGC [D]. La
  señal existe pero se lee mejor en la foto (juez visual) que en el texto.

---

## 2. Criterios de «producto ganador»: evidencia frente a folklore

| Criterio | Quién lo enseña (umbral) | Evidencia | Qué dice la evidencia / lectura para MSE |
|---|---|---|---|
| **Resuelve un problema o un deseo concreto** | Andrey [V]; Rocketfy (12-09-2024) [V]; Dropdata («Resuelve un problema o genera deseo inmediato») [V]; Minea («items solving a visible daily annoyance» [B]) | E3 | No se encontró un estudio que lo pruebe como criterio de venta. Encaja con la «compra por impulso por sugerencia» de Stern (1962): el consumidor ve un producto desconocido y «convinces themselves that they need the item» (Wikipedia, *Impulse purchase*) [V]. Es la definición de héroe del dueño (D-473: función distintiva para el comprador). |
| **Efecto «wow» / demostrable en video** | Andrey («apto para venta impulsiva a través de videos cortos») [V]; Dropdata («Permite contenido visual atractivo») [V]; ProductLair («wow 7+ de 10») [V]; Minea («Wow effect matters, but timing matters more», 26-08-2026) [V] | **E1** | Kumar y Tan (2015, *Management Science*), experimento aleatorizado en la web de un minorista de ropa: «introducing a video resulted in a 14.5 % increase in apparel sales and a 28.3 % increase in accessories sales» [V]. Roggeveen et al. (2015, *Journal of Marketing*): el formato dinámico (video) supera a la foto para productos de disfrute y la gente paga más por ellos (resumen de la AMA) [V]. Gao, Zeng y Cheng (2022, *Frontiers in Psychology*, 379 encuestas y 3 experimentos, China): la presencia social y la co-presencia en videos cortos aumentan la intención de compra impulsiva (β 0.330 y 0.373, p < 0.001) a través de la «inspiración» [V]. ProductLair publica una correlación de 0.48 entre su puntaje de «wow» y la exclusividad de mercado con datos propios sin método [V, E3]. |
| **No se consigue en tiendas físicas** | Andrey [V]; Rocketfy («productos únicos […] que solo puedan adquirirse en tu tienda») [V]; Dropdata [V] | E3 | La necesidad de unicidad (Tian, Bearden y Hunter 2001) es un rasgo del consumidor, no del producto [B]; Huang, Lurie y Mitra (2009) muestran que Internet borra la diferencia entre bienes de búsqueda y de experiencia [B]. Para MSE: pregunta al juez «¿se consigue en supermercado, droguería o almacén de cadena en Colombia?» y penalizar marcas masivas. |
| **Compra por impulso / rango de precio** | Andrey: ticket 60,000–150,000 COP [V], mínimo 100,000 COP [V], 20–50 USD [V]; Chávez: 25–30 USD [V]; Unidrop (Argentina): ticket medio 15,000–60,000 ARS [V] | E3 | Stern (1962) asocia la compra por impulso al precio bajo, entre otros factores [B]. Con costo × 2.5–3, la ventana de venta de 60,000–150,000 COP corresponde a un **costo de ≈ 20,000–60,000 COP** [C]. Todos los productos que le gustaron al dueño cuestan 15,500–39,677 COP [D]. |
| **Margen** | Rocketfy: «venderlo por tres veces su costo» [V]; Dropdata: «al menos 2.5x sobre el costo» [V]; Minea: «Buy at 10, sell at 20 is a workable floor» [V]; Chávez: costo + 19 USD [V] | E3 | Ya lo recoge `ranking-v4` (D-501: `baratija` si costo + 30,500 > 3.2 × costo de referencia). No hace falta otra regla. |
| **Público claro** | Ecommerce Fastlane («alineación problema-solución con la audiencia») [V]; Beauty 2.0 («punto de diferencia claro fácil de comunicar en 10 segundos») [V] | E3 | Pregunta al juez: «¿para quién es?» (mujeres con canas, personas con ciática). |
| **Liviano, resistente, envío rápido** | Dropdata [V]; Rocketfy («bajo peso») [V]; Talkyria (> 10 días hábiles dispara el rechazo) [V] | E3 | Peso solo en el 8.3 % de los listados [D]; lo decide mejor el juez («¿frágil o voluminoso?») y la bodega. |
| **Demanda constante, no estacional** | Rocketfy [V]; Andrey Chile («demanda estable a lo largo del año») [V] | E3 | Pregunta al juez y lista de términos (Navidad, Halloween, día de la madre, útiles escolares). |
| **Demanda visible** | Chávez (> 50 ventas, stock ≥ 50) [V]; Dropdata («ventas diarias estables mínimo 2 semanas», «tendencia de 14 a 30 días») [V] | E2–E3 | MSE: rotación de inventario privado (H-414) y, cuando exista, caída de stock por pasada. |
| **Poca saturación** | §3 | E3–E4 | Umbrales contradictorios; ProductLair mide correlación competencia–margen r = 0.08 en sus datos [V, E3]. |
| **Regulación y política de anuncios** | — (casi ninguna guía lo menciona) | Norma (verificable) | Meta exige segmentar a mayores de 18 años los anuncios de productos de salud, peso y cosméticos y prohíbe «statements of inferiority about physical appearance» (política *Health and Wellness*, act. 22-07-2026) [V]. INVIMA: «todos los productos terminados ya sean cosméticos y/o productos de higiene doméstica requieren para su comercialización de la Notificación Sanitaria Obligatoria» [V]; los suplementos requieren registro sanitario [B]. 6 de los 8 conceptos que le gustaron al dueño son de salud, belleza o bienestar [D]: se muestra como insignia, no se excluye. |

Conclusión de la sección (H-558): el único criterio con evidencia experimental es el video; «resuelve un problema»,
«no en tiendas» y «público claro» son consenso de práctica y coinciden con la definición de héroe del dueño; los
umbrales numéricos (margen, precio, anunciantes) no tienen método publicado y discrepan entre fuentes. Por eso el
puntaje de §4 usa esos criterios como **preguntas cerradas a un juez** y deja los pesos como priors a reajustar con
las valoraciones del dueño, en lugar de copiar umbrales.

---

## 3. Cómo se detecta la saturación en la práctica

### 3.1 Por el lado de los anuncios (lo que más miran)

- **Biblioteca de anuncios de Meta.** Contiene «anuncios de cualquier tipo que estén activos actualmente»; los
  inactivos solo se guardan si tratan temas sociales, electorales o políticos (Ayuda de Facebook) [V]. Shopify (21-05-
  2026): si una marca mantiene un anuncio durante mucho tiempo, puede indicar que ha resultado efectivo (paráfrasis)
  [V]. Gasto y alcance solo se publican para anuncios sociales, electorales o políticos (Transparency Center de Meta)
  [V]; que la API no devuelva anuncios comerciales de fuera de la UE lo dicen varias guías [B].
- **Umbrales que circulan** (todos E3/E4): «Si encuentras más de cinco anuncios, es momento de reconsiderar», con un
  máximo de 5–6 competidores activos en publicidad pagada (Andrey Business, Chile, 07-04-2026) [V]; «más de 15-20 anunciantes activos» o «más de 30
  anuncios activos con creativo parecido» [B, blogs en inglés; dropshipseek.com no resolvió]; Minea: puntaje de
  saturación > 90 con anuncios de > 30 días [B, research 04]. Andrey añade una señal cualitativa: creativos «pulidos» =
  mercado saturado; creativos poco pulidos = fase temprana [V]. Varias guías matizan que importa más **cuán parecidos**
  son los anuncios que cuántos hay [B].
- **TikTok Creative Center, «Top Products»:** según guías de terceros, «Popularity» es el número de creativos que
  muestran el producto, con CTR, CVR y CPA por producto [B]; la página oficial no mostró las definiciones ni si cubre
  Colombia [V].

### 3.2 Por el lado de Dropi

- Dropdata: «Número de vendedores: “Pocos y creciendo” es señal positiva; “cientos estancados” es bandera roja»;
  «Guerra de precios al piso indica sobreoferta»; «Un ganador de hace dos meses puede estar saturado o muerto hoy. El
  catálogo de Dropi cambia cada semana» → revalidar al menos cada semana [V].
- Vida útil: no se encontró una medida publicada para productos de dropshipping. El único dato empírico cercano es un
  estudio de memes como modas pasajeras (Ward 2026) donde la atención extra se disipa en 1–2 semanas [B, 403].

### 3.3 Lo que MSE mide y lo que no ve (datos propios)

MSE mide la **oferta** (proveedores del mismo artículo, P(S≤m)); el dropshipper teme la **competencia publicitaria**
(cuántos anuncian el mismo concepto). En Dropi un solo proveedor abastece a muchos dropshippers, así que las dos
medidas pueden divergir. Tres observaciones sobre la hoja H-535 (anexo B):

1. **La búsqueda por concepto cuenta mucho más que el clúster** [D, cálculo propio con expresiones regulares sobre los
   títulos activos e identidades `sg-v2`]:

   | Concepto (búsqueda) | Valoración del dueño | Listados | Identidades | Clústeres de `cv2.7` | Lo que mostraba la hoja |
   |---|---|---:|---:|---:|---|
   | irrigador oral | viral | 205 | **143** | 67 | 2 proveedores, 0 % |
   | medias térmicas | le gustó | 39 | 32 | 16 | 1 proveedor, 85 % |
   | cojín/almohada coxis | le gustó | 20 | 15 | 10 | 2 proveedores, 0 % |
   | depiladora doble cabezal/punta | le gustó | 18 | 13 | 12 | 1 proveedor, 19 % |
   | pasta dental con (nano)hidroxiapatita | le gustó | 17 | **13** | 12 | **1 proveedor, 96 %** |
   | Chao Canas | le gustó | 22 | 7 | 13 | 1 proveedor, 97 % |
   | Relieve Sciatica / Crevip | le gustó | 6 | 6 | 3 | 1 proveedor, 53 % |
   | brasier reafirmante sin varilla | viral | 8 | **4** | 5 | 1 proveedor, 60 % |
   | shampoo en barra | le gustó | 18 | 4 | 9 | 1 proveedor, 93 % |
   | DS Labs Splash Density | le gustó | 2 | 1 | 2 | 1 proveedor, 83 % |

   Un mismo concepto aparece partido en hasta 67 clústeres. Parte son productos distintos (otras marcas de pasta con
   hidroxiapatita), pero para el dropshipper son **competencia directa**: mismo gancho, mismo público, mismos anuncios.
   El conteo por concepto suma esos fragmentos aunque el clustering los deje sueltos (H-530: 44 % de sobre-partición;
   H-536: Ceelike en 4 clústeres).
2. **`tipo-v1` se queda corto con sinónimos.** El «Bra Reafirmante sin Varilla» (clúster del producto 2098020) sale con
   **3** identidades de tipo, nivel «bajo», porque el sustantivo es «bra» y no «brasier/sostén/sujetador» [D]. La tabla
   de sinónimos de research 06 §3.2 aplica también al tipo.
3. **La valoración del dueño tiene dos ejes.** Le gustaron conceptos con 1 a 32 identidades (el cojín de coxis, con 15
   identidades y P(S≤2) = 0, incluido); marcó «viral» uno con 143 identidades (el irrigador, bien detectado por la
   oferta) y otro con solo 4 (el brasier), cuya viralidad **no se ve en Dropi**: viene de los anuncios. Un solo número
   no puede representar las dos cosas (H-559).

**Antigüedad del listado.** El índice de Dropi no trae fecha de creación (H-281) y
`created_at` es la fecha de carga en MSE [D]. Pero `product_id` crece con el tiempo: el mayor `product_id` visto por
primera vez fue 2,152,920 el 18-05, 2,165,589 el 02-06, 2,281,245 el 25-09 y 2,282,751 el 28-09 [D], es decir
≈ 850–1,000 IDs nuevos por día entre mayo y septiembre de 2026 [C]. Sirve como **orden de antigüedad** (no como fecha
para IDs anteriores a mayo). El irrigador tiene el listado más antiguo de los 10 conceptos (ID 89,204), pero el brasier
reafirmante sin varilla empieza en el 1,731,249, más reciente que el cojín de coxis (145,169), las medias térmicas
(357,705), la hidroxiapatita (557,231) o el shampoo en barra (903,500): con 10 conceptos no hay patrón, solo la
propuesta de medirlo (D-538).

---

## 4. Traducción a MSE

### 4.1 Señales disponibles hoy (y las que no hay)

| Dato | Cobertura (activos `PRODUCT`, 28-09) | Fuente |
|---|---|---|
| Título, categoría de Dropi limpia, costo, stock, proveedor | ≈ 100 %, 97.8 % categoría | H-518, [D] |
| Foto | **1 por producto** (`product_images` p50 = p90 = 1) | [D] |
| Descripción de > 50 caracteres | **2.9 %** (6,494 de 224,876) | [D] |
| Variaciones | 18.5 %; con talla: 12.6 % de los entregables de tipo «catálogo» frente a 8.5 % de los «héroe» (`cv2.7`) | [D] |
| Peso | 8.3 % | [D] |
| Inventario privado (usuarios, rotación) | ≈ 2.4 % de los listados | H-414, [D] |
| Stock por pasada (ventas por caída de stock) | **vacío** (`product_stock_log` = 0 filas) | [D] |
| Fecha de creación en Dropi | no existe; `product_id` como orden | §3.3 |

Consecuencia: el juez de concepto trabaja con **título + una foto**; la descripción casi nunca está. En los entregables
de `cv2.7` quedan **9,706** clústeres de tipo héroe, con costo de 15,000–50,000 COP y P(S≤2) ≥ 0.8 [D]: demasiados
para revisarlos a mano y sin nada que los ordene por calidad de concepto. Ese hueco es el que llena el juez.

### 4.2 Criterio → señal, con prioridad

Prioridad = impacto esperado (sobre H-018 y sobre la precisión de la cabeza) × facilidad. «Hoy» = ya calculado en
`winners_v2` o en la BD.

| # | Criterio del dropshipper | Señal en MSE | Cómo se calcula | Estado | Impacto | Dificultad | Prioridad |
|---:|---|---|---|---|---|---|---|
| 1 | Poca competencia (la que ve el dropshipper) | **Identidades que venden el concepto** | búsqueda simulada: 2–3 términos por candidato → coincidencia léxica con sinónimos + bge ≥ τ sobre el catálogo → identidades `sg-v2` | nuevo (D-535) | alto (H-018) | baja–media | **1** |
| 2 | Poca competencia publicitaria | anunciantes activos del concepto en la Biblioteca de anuncios (top-50); «Dropi Cup»; kit de marketing en la foto; usuarios de inventario privado ≥ 5 | sonda manual o navegador sin sesión; regex del título; juez visual | nuevo (D-539); «Dropi Cup» y usuarios, hoy | alto para la cabeza | media (manual) | **2** |
| 3 | Resuelve un problema concreto, para alguien | `juez.problema` (texto) + `juez.publico` | LLM sobre título (+ foto si el título es críptico) | nuevo (D-536) | alto (calidad) | media | **3** |
| 4 | Demostrable en video / efecto wow | `juez.video` | VLM sobre la foto + título: «¿se puede mostrar el resultado o el funcionamiento en 15 s?» | nuevo (D-536) | alto (E1) | media | **3** |
| 5 | Producto único, no de catálogo | `type_kind` (`tipo-v1`), talla/color en variaciones | hoy; añadir sinónimos al sustantivo | hoy | medio | baja | 4 |
| 6 | No se consigue en tiendas físicas | `juez.tienda_fisica`; marca masiva conocida | LLM | nuevo (D-536) | medio | media | 5 |
| 7 | Pocos proveedores del mismo artículo | P(S≤2) del clúster | hoy | hoy | medio (hereda la sobre-partición) | — | hoy |
| 8 | Demanda visible | rotación de inventario privado; luego caída de stock por pasada | hoy / guardar stock por pasada | hoy / D-538 | medio | baja | 6 |
| 9 | Precio de impulso y margen | ventana de costo 15,000–60,000 COP; compuerta de `ranking-v4` | hoy | hoy | bajo (ya filtrado) | — | hoy |
| 10 | Liviano / no frágil | `juez.fragil_voluminoso`; peso si existe | LLM | nuevo | bajo | baja | 7 |
| 11 | No estacional | `juez.estacional` + términos | LLM / regex | nuevo | bajo | baja | 7 |
| 12 | Regulado / política de anuncios | `juez.regulado` (suplemento, cosmético, dispositivo médico, sex shop) | LLM + categoría de Dropi | nuevo | insignia informativa | baja | 7 |
| 13 | «Pocos y creciendo» | entrada de identidades al concepto entre builds; antigüedad por `product_id` | comparar `cv2.8` → `cv2.9` | nuevo | por medir | media | 8 |

### 4.3 Puntaje héroe propuesto (`hero-v1`)

Se aplica **después** de la compuerta de `ranking-v4` (D-474; no cambia quién es entregable) y ordena la vista de
ganadores héroe de D-515. Cada componente vale 0–1; el total, 0–100.

```
hero_v1 = 20·problema            # juez: problema concreto y para quién (1 = sí, con confianza de token ≥ 0.6)
        + 15·video               # juez visual: demostrable en un video corto
        + 10·(1 − tienda_fisica) # juez: se consigue en supermercado/droguería/almacén de cadena
        + 10·tipo_heroe          # tipo-v1: 1 si type_kind = 'hero', 0 si 'catalog'
        + 15·P(S≤2)              # clúster (winners_v2.p_le2)
        + 15·conc                # competencia por concepto (D-535): ≤ 3 → 1; 4–6 → 0.6; 7–12 → 0.3; > 12 → 0
        + 10·dem                 # min(1, log10(1 + rotación de inventario privado) / 3)
        +  5·precio              # costo 15,000–60,000 → 1; 60,001–100,000 → 0.5; resto → 0.2
insignias (sin peso al inicio): «muchos dropshippers» (Dropi Cup, kit de marketing, ≥ 5 usuarios de inventario
privado, ≥ 6 anunciantes en la sonda), «regulado», «estacional», «talla».
```

Por qué así [I]: 55 puntos al concepto porque es el objetivo explícito del dueño (D-473, D-515) y el orden de las
guías (problema/wow antes que competencia); 30 a la oportunidad, repartidos entre el artículo (P(S≤2)) y el concepto,
para no depender solo del clustering; 10 a la demanda porque es la única señal de ventas que hay; 5 al precio porque
`ranking-v4` ya filtró lo peor. Las insignias no pesan al empezar: la rotación alta y los muchos usuarios de inventario
privado son a la vez demanda y competencia (Chao Canas: 8 usuarios; el dueño lo quiso), y solo las valoraciones dirán
hacia dónde pesan. Los pesos son **priors**: con ≥ 150 valoraciones del dueño se reajustan con una regresión logística
sobre «¿lo probarías?» y se publica `hero-v2`.

**Qué da hoy la parte calculable** (sin juez; anexo B, cálculo propio): la suma de oportunidad + demanda + precio
(máximo 45) queda Mammoth 44.7, DS Labs 42.5, Vitarox 39.2, shampoo en barra 38.0, Chao Canas 34.1, brasier 33.0,
Crevip 32.0, pasta de hidroxiapatita 29.4, medias térmicas 27.8, depiladora 17.9, cojín de coxis 15.0 e irrigador 15.0.
El irrigador cae al fondo, como pidió el dueño; el brasier **no** (solo 4 identidades por concepto: su viralidad solo la
vería la sonda de anuncios, D-539); el cojín de coxis cae junto al irrigador aunque le gustó: 15 identidades lo venden,
un dato que hoy no se le muestra.

### 4.4 El juez de concepto (D-536)

- **Modelos:** `qwen3:8b` (`think:false`, JSON Schema, temperatura 0) para las preguntas de texto; `qwen2.5vl:7b` para
  la foto (H-505: ≈ 4.4 s por par de imágenes; una imagen debería tardar menos, **no medido**). Uno a la vez en la GPU
  (D-016), descargando con `keep_alive: 0`.
- **Confianza:** la verbalizada no sirve (research 03 §13; H-508); usar `exp(logprob)` del token de cada respuesta y
  dejar en «no sé» lo que quede < 0.6.
- **Preguntas (JSON):** `problema` (texto corto o `null`), `publico` (texto corto o `null`), `video` (sí/no:
  «¿se puede mostrar en un video de 15 segundos el resultado o el funcionamiento — antes/después, demostración de
  uso?»), `tienda_fisica` (sí/no: «¿se compra normalmente en un supermercado, droguería o almacén de cadena en
  Colombia?»), `talla_moda` (sí/no), `estacional` (ninguna / fecha), `regulado` (ninguno / suplemento / cosmético /
  dispositivo / adulto), `busquedas` (2–3 términos como los escribiría un dropshipper; alimentan D-535).
- **Ejemplos few-shot** (research 03 §7): los 8 que le gustaron al dueño como positivos; relojes, camisetas y colonias
  (D-473) como catálogo; el peluche térmico para cólicos frente al oso de peluche (contraejemplo del dueño).

### 4.5 Cómo validarlo (D-538)

1. **Prueba de humo (hoy, sin juez):** anexo B. Esperado con el juez: los 8 que le gustaron con `problema` = sí; el
   irrigador abajo por concepto; el brasier marcado solo si la sonda de anuncios lo ve.
2. **Lote ciego del dueño (120):** 40 de la cabeza de `hero-v1`, 40 de la cabeza de `ranking-v4` sin `hero-v1` y 40 al
   azar de los entregables de «hasta 4», mezclados, sin puntaje ni proveedores a la vista; tres preguntas: «¿lo
   probarías con anuncios?», «¿héroe o catálogo?», «¿ya lo has visto viral?». Métricas: precisión@20 y @50 de «lo
   probaría», AUC héroe/catálogo, tasa de «ya lo vi viral» en la cabeza. Éxito: precisión@50 ≥ 0.6 y ≥ 15 puntos sobre
   `ranking-v4`.
3. **Acuerdo del juez:** κ por pregunta entre `qwen3:8b`/`qwen2.5vl:7b` y anotadores Opus ciegos (D-466) en 200
   candidatos; 50 de ellos también con el dueño. Éxito: κ ≥ 0.6 en `problema`, `video` y `tienda_fisica`.
4. **Validación temporal:** guardar el stock de cada pasada en `product_stock_log` (hoy vacío) y medir, 2–4 semanas
   después, si `hero-v1` de `cv2.8` anticipa rotación y nuevos usuarios de inventario privado (Spearman ≥ 0.2). Es la
   forma de que el puntaje «prediga hallazgos» y no solo reproduzca el gusto del dueño.

### 4.6 Otras recomendaciones (sin ID)

- **Ficha de prueba en la tarjeta:** problema y público (juez), 2–3 términos de búsqueda, «N proveedores venden este
  concepto», ventana de precio sugerida (2.5–3× el costo, sin usar el sugerido del proveedor: D-472 (a)) y **CPA de
  equilibrio** = tasa de entrega × (precio − costo − flete − comisiones) − (1 − tasa de entrega) × costo de devolución,
  con los rangos de H-424 como parámetros. Es lo que el dropshipper calcula con las herramientas de Dropi antes de
  probar.
- **Sinónimos en `tipo-v1`** (brasier/bra/sostén/sujetador, morral/maleta/canguro): tabla de research 06 §3.2.
- **Revalidación semanal** de la cabeza (Dropdata): repetir la búsqueda por concepto en cada pasada y avisar si el
  número de identidades sube.

---

## 5. Registrado en la bitácora

Hallazgos (`hallazgos.md`): **H-555** economía y flujo de la prueba de producto; **H-556** competencia por concepto frente
al clúster en los 10 conceptos del dueño; **H-557** señales disponibles (descripción 2.9 %, una foto, stock por pasada
vacío, `product_id` como orden de antigüedad, «Dropi Cup»); **H-558** evidencia frente a folklore; **H-559** los dos
ejes de la valoración del dueño.

Decisiones (propuestas, `decisiones.md`): **D-535** búsqueda simulada por concepto; **D-536** juez de concepto héroe;
**D-537** puntaje `hero-v1`; **D-538** validación con el dueño y temporal; **D-539** sonda de anunciantes para la cabeza.

## 6. Lo que quedó sin verificar

1. **Los criterios del «Evaluador de Producto Ganador con IA» de Dropi**: la herramienta pide sesión y no se inició
   sesión (D-003).
2. **Si el catálogo de Dropi muestra ventas por producto** (Chávez pide «más de 50 ventas»): el índice que baja MSE no
   las trae; puede que las muestre la ficha o solo las extensiones. No verificado.
3. **Dropi Cup**: la descripción viene de un resultado de búsqueda; dropicup.com falló por TLS.
4. **La proporción de pagos contraentrega** en el comercio colombiano: la CCCE dice que el efectivo baja y las tarjetas
   pasan del 60 %; el 4.2 % es un resultado de búsqueda; el 60–85 % de Talkyria no cita fuente.
5. **Los umbrales de saturación por anunciantes** (5–6, 15–20, 30): ninguna fuente da método ni datos.
6. **Stern (1962), Tian et al. (2001), Huang et al. (2009), Anjum y Chai (2020), el estudio de Jordania y Ward (2026)**:
   citados por resúmenes o resultados de búsqueda (403 en las editoriales); no se leyó el texto.
7. **Las cifras de segunda mano** de Ecommerce Fastlane (supervivencia de tiendas según Shopify, conversión según
   Baymard, First Round Capital) no se verificaron en la fuente primaria; no se usan.
8. **El conteo por concepto del anexo B** es una expresión regular hecha a mano por concepto: sobrecuenta productos
   distintos del mismo gancho (que para el dropshipper sí compiten) y puede perder sinónimos; es una ilustración, no la
   señal de D-535.
9. **Los tiempos del juez visual con una sola imagen** no se midieron (no se cargó ningún modelo).
10. Un «filtro de 3 puntos» (wow / problema / no en supermercado) que un resultado de búsqueda atribuía a Unidrop no
    está en la página leída; se descartó como cita.

## 7. Bibliografía

Consultado el 2026-09-28 (10:35–11:30, hora de Bogotá). Fecha de publicación cuando la página la trae.

### Práctica de dropshipping en LatAm (E3)

1. Andrey Rojas, Andrey Business — «Detectar Producto Ganador Antes de Viralizarse en Dropshipping LATAM 2026»,
   17-04-2026 (act. 16-09-2026). https://www.andreybusiness.com/blog/detectar-producto-ganador-antes-viral-2026 [V]
2. Andrey Rojas, Andrey Business — «Marketing Digital Dropshipping Contra Entrega: Estrategias Operativas», 15-04-2026
   (act. 16-09-2026). https://www.andreybusiness.com/blog/marketing-digital-dropshipping-contra-entrega-2026 [V]
3. Andrey Rojas, Andrey Business — «Dropshipping Contra Entrega: Guía Definitiva 2026 para LATAM», 15-04-2026 (act.
   16-09-2026). https://www.andreybusiness.com/blog/dropshipping-contra-entrega-guia-definitiva-2026 [V]
4. Andrey Rojas, Andrey Business — «Cómo Funciona Dropi Paso a Paso 2026: Flujo Operativo Completo», 15-04-2026 (act.
   16-09-2026). https://www.andreybusiness.com/blog/como-funciona-dropi-paso-a-paso-2026 [V]
5. Andrey Rojas, Andrey Business — «Productos Ganadores Dropshipping: Los 15 Mejores del 2026», 15-01-2026 (act.
   06-05-2026). https://www.andreybusiness.com/blog/productos-ganadores-dropshipping-los-mejores-del-ano-2026 [V]
6. Andrey Rojas, Andrey Business — «Identificar Productos Ganadores con Técnicas de Expertos (Chile)», 07-04-2026 (act.
   21-05-2026). https://www.andreybusiness.com/chile/blog/identificar-productos-ganadores-con-tecnicas-de-expertos [V]
7. Andrey Business — «Product Page Vs Landing Page Aumenta Tus Conversiones Dentro de Shopify (Colombia)».
   https://www.andreybusiness.com/colombia/blog/product-page-vs-landing-page-aumenta-tus-conversiones-dentro-de-shopify
   [V: no trata la comparación que anuncia]
8. Christian Chávez (@ChrisXavo) — «Libro de notas: Mis primeros 100K con Dropshipping y Ecommerce», PDF de 19 páginas.
   https://ecommerce100k.com/wp-content/uploads/2025/10/Libro-Notas-Dropi_compressed.pdf [V, texto extraído con `pypdf`]
9. Sebas Duncan — «¿Cuánto cuesta empezar dropshipping en Colombia? (2026)», 01-06-2026.
   https://sebasduncan.lat/blog/articulos/cuanto-cuesta-empezar-dropshipping-colombia.html [V]
10. Talkyria — «Dropshipping en Colombia: Guía Completa 2026», 06-04-2026.
    https://talkyria.com/blog/dropshipping-colombia-guia-completa [V]
11. ONE% — «Dropshipping contra entrega en LatAm» (academia). https://www.onepercent.bot/academia/dropshipping-cod [V]
12. mcodform — «Dropshipping contraentrega: Guía práctica para Colombia», 15-01-2026.
    https://mcodform.com/informacion-relevante/dropshipping-contra-entrega/ [V: promocional, sin cifras]
13. Rocketfy — «Cómo encontrar productos ganadores de Dropshipping», 12-09-2024.
    https://www.rocketfy.com/blog/productos-ganadores-dropshipping/ [V]
14. Unidrop — «Cómo elegir productos ganadores para dropshipping» (Argentina).
    https://www.unidrop.com.ar/blog/como-elegir-productos-ganadores-dropshipping [V]
15. Mastershop — «Top 5 Plataformas de Dropshipping en Colombia para 2026».
    https://mastershop.com/blog/plataformas-dropshipping-colombia [B]
16. Andrey Business — «Plataformas Dropshipping Contra Entrega LATAM: Comparativa 2026».
    https://www.andreybusiness.com/blog/plataformas-dropshipping-contra-entrega-latam-comparativa-2026 [B]
17. Releasit — «Shopify Cash on Delivery (COD) Apps: EasySell COD Form & Upsells vs Control Contraentrega Colombia».
    https://www.releas.it/blogs/compare/shopify-cash-on-delivery-cod-apps-easysell-cod-form-upsells-vs-control-contraentrega-colombia [B]

### Dropi y herramientas sobre Dropi

18. Dropi — «Soluciones para Dropshippers». https://www.dropi.co/soluciones-para-dropshippers [V]
19. Dropi — «Herramientas para Ecommerce & Dropshippers». https://dropi.co/herramientas y https://dropi.co/cl/herramientas/
    [V; las herramientas piden sesión]
20. Dropi — «Curso de Dropshipping Gratis en Español (2026)». https://dropi.co/curso-de-dropshipping/ [V]
21. Dropi — «Expowinners 2026» (12–13-09-2026, Bogotá). https://dropi.co/expowinners [V]
22. Dropi — «¿Qué es el Dropshipping y Cómo Funciona? Colombia 2026». https://dropi.co/blog/que-es-dropshipping-colombia/ [V]
23. Dropi — «Las mejores plataformas de dropshipping en Colombia (2026): guía completa».
    https://dropi.co/blog/las-mejores-plataformas-de-dropshipping-en-colombia/ [V]
24. Dropi — «Pago Contra Entrega en Colombia…». https://dropi.co/blog/pago-contra-entrega-colombia/ [intento: HTTP 404,
    igual que en research 06]
25. Dropi Cup LATAM 2026. https://dropicup.com/ [B; lectura fallida por TLS]
26. Dropdata — «Productos ganadores en Dropi: guía definitiva», 22-06-2026.
    https://www.dropdata.app/blog/productos-ganadores-dropi-guia-definitiva [V]
27. Dropdata — «Productos ganadores en Dropi 2026 — ranking de ventas por país».
    https://www.dropdata.app/productos-ganadores-dropi [V]
28. Dropkiller — página principal. https://www.dropkiller.com/ [V]; ficha en Chrome Web Store
    https://chromewebstore.google.com/detail/dropkiller-esp%C3%ADa-tiendas/jadkpbgjjkffbpijalbeoaacjppljnld [B]

### Herramientas y guías internacionales

29. Minea (Baptistin) — «Winning Dropshipping Products 2026: Criteria & Categories», 26-08-2026.
    https://www.minea.com/dropshipping-winning-products [V]
30. ProductLair (Anders Myrmel) — «Dropshipping Product Saturation: 5 Data Signals», 28-02-2026.
    https://productlair.com/blog/dropshipping-product-saturation [V]
31. DoDropshipping (Richard) — «General vs. Niche vs. One-Product Dropshipping Store», act. 11-08-2026.
    https://dodropshipping.com/general-vs-niche-dropshipping-store/ [V]
32. Laudem Media (Ivan Valero) — «Dropshipping 2026: Guía Completa para Vender en Europa y USA», 12-07-2026.
    https://www.laudemmedia.com/guia-dropshipping-2026/ [V]
33. DropshipSeek — «How to Tell If a Dropshipping Product Is Saturated (2026 Checklist)».
    https://dropshipseek.com/blog/how-to-tell-if-dropshipping-product-is-saturated [B; el dominio no resolvió]
34. Beauty 2.0 — «Hero SKU — Beauty Brand Glossary». https://beauty2point0.com/knowledge/hero-sku [V]
35. Ecommerce Fastlane (Steve Hutt) — «Hero Product Strategy: How To Launch A Successful E-commerce Store With Just 2-5
    Products», 28-08-2025. https://ecommercefastlane.com/hero-product-strategy/ [V; sus cifras son de segunda mano]
36. Creatify — «TikTok Creative Center - Complete Guide and Hacks for 2026». https://creatify.ai/blog/tiktok-creative-center [B]
37. TikTok — Creative Center, «Top Products». https://ads.tiktok.com/business/creativecenter/top-products/pc/en [V: no
    muestra las definiciones]

### Plataformas de anuncios y regulación

38. Meta — Ayuda de Facebook, «¿Qué es la Biblioteca de anuncios de Meta y cómo puedo buscar en ella?».
    https://www.facebook.com/help/259468828226154 [V]
39. Meta — Transparency Center, «Meta Ad Library tools». https://transparency.meta.com/researchtools/ad-library-tools [V]
40. Meta — Transparency Center, Advertising Standards, «Health and Wellness», act. 22-07-2026.
    https://transparency.meta.com/policies/ad-standards/restricted-goods-services/health-wellness/ [V]
41. Shopify (Alexandra Sheehan) — «Meta Ads Library: 9 Ways To Use It in 2026», 21-05-2026.
    https://www.shopify.com/blog/ad-library-facebook [V]
42. INVIMA — «Preguntas frecuentes – cosméticos». https://www.invima.gov.co/cosmeticos-aseo-plaguicidas/preguntas-frecuentes [V]
43. Cámara Colombiana de Comercio Electrónico — «Informe Trimestral del Comercio Electrónico en Colombia 2025-I».
    https://ccce.org.co/noticias/informe-trimestral-del-comercio-electronico-en-colombia-2025-i/ [V; el 4.2 % es B]

### Literatura académica

44. A. Kumar, Y. Tan (2015). «The Demand Effects of Joint Product Advertising in Online Videos». *Management Science*
    61(8):1921–1937. https://doi.org/10.1287/mnsc.2014.2086 — PDF leído en
    https://www.ceibs.edu/sites/portal.prod1.dpmgr.ceibs.edu/files/2015%20MS%20Online%20Video.pdf [V]
45. A. L. Roggeveen, D. Grewal, C. Townsend, R. Krishnan (2015). «The Impact of Dynamic Presentation Format on Consumer
    Preferences for Hedonic Products and Services». *Journal of Marketing*. https://journals.sagepub.com/doi/10.1509/jm.13.0521
    — resumen de la AMA: https://www.ama.org/2017/04/12/dynamic-presentation-formats-shape-consumer-preferences/ [V
    resumen; la cifra «más del 79 %» de un resultado de búsqueda es B]
46. P. Gao, Y. Zeng, Y. Cheng (2022). «The Formation Mechanism of Impulse Buying in Short Video Scenario: Perspectives
    From Presence and Customer Inspiration». *Frontiers in Psychology*. https://pmc.ncbi.nlm.nih.gov/articles/PMC9275553/ [V]
47. J. Peck, T. L. Childers (2003). «Individual Differences in Haptic Information Processing: The “Need for Touch”
    Scale». *Journal of Consumer Research* 30(3):430–442. https://academic.oup.com/jcr/article-abstract/30/3/430/1790623
    [V resumen; la relación negativa con comprar por Internet es B]
48. H. Stern (1962). «The Significance of Impulse Buying Today». *Journal of Marketing* 26(2).
    https://journals.sagepub.com/doi/10.1177/002224296202600212 [B]; Wikipedia, «Impulse purchase»,
    https://en.wikipedia.org/wiki/Impulse_purchase [V]
49. P. Huang, N. H. Lurie, S. Mitra (2009). «Searching for Experience on the Web: An Empirical Examination of Consumer
    Behavior for Search and Experience Goods». *Journal of Marketing* 73(2):55–69.
    https://journals.sagepub.com/doi/abs/10.1509/jmkg.73.2.55 [B]
50. K. T. Tian, W. O. Bearden, G. L. Hunter (2001). «Consumers’ Need for Uniqueness: Scale Development and Validation».
    *Journal of Consumer Research* 28(1):50–66. https://academic.oup.com/jcr/article-abstract/28/1/50/1851184 [B]
51. S. Anjum, J. Chai (2020). «Drivers of Cash-on-Delivery Method of Payment in E-Commerce Shopping: Evidence From
    Pakistan». *SAGE Open*. https://journals.sagepub.com/doi/full/10.1177/2158244020917392 [B; 403]
52. «Boosting Online Purchase Intention in High-Uncertainty-Avoidance Societies: A Signaling Theory Approach» (2022).
    *Journal of Open Innovation* 8(3):136. https://www.mdpi.com/2199-8531/8/3/136 [B; 403]
53. M. R. Ward (2026). «Internet Meme Marketing over the Fad Cycle». https://journals.sagepub.com/doi/10.1177/10949968251320612 [B; 403]
54. Dazeinfo — «Over 25% of COD Orders Fail: A Major Dent in India’s E-commerce Business», 05-06-2024.
    https://dazeinfo.com/2024/06/05/over-25-of-cod-orders-fail-a-major-dent-in-indias-e-commerce-business/ [B]

### Fuentes internas

- `docs/research/04…` §4 (herramientas, HHI, Bresnahan–Reiss), `05…` §2.7 (señales de demanda), `06…` §2 (economía del
  pedido contraentrega, H-424) y §3.2 (sinónimos).
- Hallazgos H-018, H-414, H-424, H-505, H-508, H-518, H-525…H-529, H-530, H-535, H-536; decisiones D-472, D-473, D-474,
  D-501, D-505…D-509, D-515.
- `docs/evidencia/informe-28/05-heroe-con-demanda.png` y `.sql`, `06-heroe-lote.sql` y `.txt`.
- `docs/evidencia/2026-09-28-competencia-tipo.md` (rama `feat/competencia-tipo`, `tipo-v1`).

---

## Anexo A · Consultas SQL (solo lectura, 28-09, `mse_dev`)

Cobertura de señales (§4.1; 11 s):

```sql
SELECT count(*) AS activos,
 count(*) FILTER (WHERE description IS NOT NULL AND length(description)>50) AS con_descr_50,
 count(*) FILTER (WHERE jsonb_array_length(COALESCE(raw_data->'variations','[]'::jsonb))>0) AS con_variaciones,
 count(*) FILTER (WHERE weight IS NOT NULL AND weight>0) AS con_peso,
 min(created_at), max(created_at)
FROM products WHERE is_active AND listing_kind='PRODUCT';
-- 224,876 | 5,578 (description) / 6,494 (description_clean) | 41,614 | 18,681 | 2026-05-18 | 2026-09-28
SELECT count(*) FROM product_stock_log;                                         -- 0
SELECT percentile_cont(0.5) WITHIN GROUP (ORDER BY n), percentile_cont(0.9) WITHIN GROUP (ORDER BY n)
FROM (SELECT product_id, count(*) n FROM product_images GROUP BY product_id) s;  -- 1 | 1
```

`product_id` frente a la fecha de primera carga (§3.3; 23 s): `SELECT date_trunc('day', created_at AT TIME ZONE
'America/Bogota')::date, count(*), max(product_id) FROM products WHERE is_active GROUP BY 1 ORDER BY 1 DESC;` → 18-05:
2,152,920; 02-06: 2,165,589; 25-09: 2,281,245; 28-09: 2,282,751.

«Dropi Cup» e inventario privado (§1.6; 20 s): títulos con `dropi cup` 980 (76 `supplier_id`), fracción con algún
usuario de inventario privado distinto del proveedor 0.051 frente a 0.024.

Talla por clase de tipo (§4.1; 17 s): entregables de `cv2.7` (`is_deliverable`), representante por clúster (menor
`product_id`), `raw_data->'variations'` con `attribute_name` TALLA/SIZE/TAMA: catálogo 7,370 (12.6 %), héroe 15,340
(8.5 %).

Ventana de costo (§4.1; 21 s): entregables de `cv2.7` 22,710; `type_kind='hero' AND value_sale_price BETWEEN 15000 AND
50000 AND p_le2>=0.8` → 9,706.

## Anexo B · Los 12 productos de la hoja H-535: concepto y componentes calculables de `hero-v1`

Conteo por concepto (10 s; `supplier_groups` versión `sg-v2`; expresiones con límites de palabra `\m…\M`):

```sql
WITH c(concepto, rx) AS (VALUES
 ('chao canas','\mchao ?canas\M'), ('relieve sciatica','\mrelieve sciatica\M|\mcrevip\M'),
 ('depiladora doble','\mdepiladora\M.*\mdoble (cabezal|punta)\M|\mdoble (cabezal|punta)\M.*\mdepiladora\M'),
 ('coxis','\m(coj[ií]n|almohada)\M.*\mcoxis\M'), ('medias termicas','\mmedias? t[eé]rmic'),
 ('shampoo en barra','\m(sham?poo|champ[uú]) en barra\M'), ('splash density','\msplash density\M'),
 ('irrigador','\mirrigador\M'), ('brasier reafirmante','\m(brasier|bra|brassier)\M.*\mreafirmante'),
 ('vitarox','\mvitarox\M'), ('mammoth','\mmammoth\M')),
p AS (SELECT p.product_id, p.title, COALESCE(g.group_id::text,'s'||p.supplier_id) ident
      FROM products p LEFT JOIN supplier_groups g ON g.supplier_id=p.supplier_id AND g.version='sg-v2'
      WHERE p.is_active AND p.listing_kind='PRODUCT'),
mm AS (SELECT product_id, cluster_id FROM cluster_membership_v2 WHERE level='PRODUCT' AND build_version='cv2.7')
SELECT c.concepto, count(p.product_id), count(DISTINCT p.ident), count(DISTINCT mm.cluster_id), min(p.product_id)
FROM c JOIN p ON p.title ~* c.rx LEFT JOIN mm ON mm.product_id=p.product_id GROUP BY 1;
-- hidroxiapatita, aparte: title ~* '\mnano ?-?h[iy]dro' OR title ~* 'hidroxiapatita|hydroxyapatite|hidroxipatita'
--   → 17 listados, 13 identidades, 12 clústeres (incluye «crema dental nanohydroaptatite», el de la hoja)
```

Componentes de `hero-v1` calculables sin juez (cálculo propio; P(S≤2), costo, rotación y usuarios de `winners_v2` de
`cv2.7` para el producto que salía en la hoja; `conc` con la tabla de §3.3):

| Producto de la hoja | Dueño | P(S≤2) | Identidades del concepto | `conc` | Rotación | Usuarios inv. priv. | Costo | `tipo-v1` | 15·P + 15·conc + 10·dem + 5·precio |
|---|---|---:|---:|---:|---:|---:|---:|---|---:|
| Mammoth | sin valorar | 0.98 | 1 | 1 | 2,318 | 21 | 29,900 | 1, héroe | 44.7 |
| DS Labs Splash Density | le gustó | 0.83 | 1 | 1 | 1,084 | 4 | 20,000 | 11, medio | 42.5 |
| Vitarox entrenador | sin valorar | 0.61 | 1 | 1 | 1,197 | 2 | 39,677 | 5, bajo | 39.2 |
| Shampoo en barra + aceite | le gustó | 0.93 | 4 | 0.6 | 1,117 | 1 | 20,000 | 25, medio | 38.0 |
| Chao Canas | le gustó | 0.97 | 7 | 0.3 | 4,551 | 8 | 20,000 | 3, bajo | 34.1 |
| Brasier reafirmante | **viral** | 0.60 | 4 | 0.6 | 1,041 | 1 | 16,500 | — | 33.0 |
| Crevip Relieve Sciatica | le gustó | 0.53 | 6 | 0.6 | 3,514 | 1 | 25,000 | 5, bajo | 32.0 |
| Pasta de nanohidroxiapatita | le gustó | 0.96 | 13 | 0 | 1,000 | 1 | 15,500 | 28, medio | 29.4 |
| Medias térmicas («Dropi cup») | le gustó | 0.85 | 32 | 0 | 1,124 | 1 | 22,000 | 10, bajo | 27.8 |
| Depiladora doble cabezal | le gustó | 0.19 | 13 | 0 | 3,500 | 2 | 23,000 | — | 17.9 |
| Cojín de coxis | le gustó | 0.00 | 15 | 0 | 1,448 | 1 | 37,000 | — | 15.0 |
| Irrigador oral | **viral** | 0.00 | 143 | 0 | 1,080 | 1 | 17,000 | — | 15.0 |

`dem` = 1 y `precio` = 1 en los 12 (todos tienen rotación ≥ 1,000 y costo de 15,500–39,677 COP), así que aquí solo
ordenan P(S≤2) y el concepto. El costo es `value_sale_price` de `winners_v2`; la hoja mostraba el del listado
representativo (p. ej. 16,800 en el irrigador). «—» en `tipo-v1`: clúster fuera de las vistas del explorador (sin tipo calculado).
