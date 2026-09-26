# 05 · Revisión bibliográfica: los pasos que faltan entre el clasificador y el clusterizador

> **Fecha:** 2026-09-25, 21:49–22:25 (hora local) · **Autor:** agente-investigacion (IDs H-280…H-289, D-250…D-259)
> **Rama / BD:** `desarrollo`, checkout principal; `mse_dev` y `raw_data/` solo en lectura.
> **Pregunta del dueño:** ¿qué pasos le faltan al pipeline entre el clasificador de pares (bandas + `ps2` + juez +
> etiquetas CLAUDE) y el clusterizador (average-linkage con vetos), y qué dice la literatura de cada error que ya medimos?
> **Método:** WebSearch y WebFetch; texto de los PDF extraído con `pypdf` cuando la página no bastaba (CSLS, Katzir et al.,
> MT-Bench, WDC, Sparkly, QECC, hubness). Cada ficha dice qué se leyó. **(secundaria)** = la cifra sale de un resumen de
> terceros porque la fuente primaria no se pudo abrir. **(no verificado)** = no se confirmó en ninguna fuente.
> **Qué no repite:** las revisiones [01](01-product-matching-sota.md) (Shopee, DoorDash, Ditto, WDC Products, LLM para
> matching, SigLIP/DINOv2, pHash), [02](02-clustering-jerarquico-para-resolucion-de-entidades.md) (HAC, correlation
> clustering y Leiden-CPM, MCL, B-cubed, TransClean, GraLMatch), [03](03-clasificacion-y-entendimiento-de-concepto-de-producto.md)
> (concepto, prompts locales, autoconsistencia) y [04](04-estadistica-de-saturacion-y-criterio-de-ganador.md) (Chao, Good–Turing,
> Chapman, empírico-Bayes, FDR). Aquí se citan solo para enlazar.
> **Mediciones propias** que sostienen H-280…H-282: [anexo](05-anexo-mediciones-2026-09-25.md) (scripts y salidas).

---

## 0. Resumen ejecutivo

1. **El hueco principal está entre el clasificador y el clusterizador.** Hoy un par recibe la banda de la *primera regla
   que aplica*. Las etiquetas, el juez y el scorer se superponen por precedencia, y el clusterizador recibe pesos con pisos
   fijos (0.88 / 0.90 / 0.95), no probabilidades. La literatura de supervisión débil (Snorkel, Dawid–Skene; Wu et al.,
   2023 para ER) y la teoría clásica de enlace (Fellegi–Sunter) proponen justo lo que falta: **un paso de fusión de
   evidencia**. Ese paso estima la exactitud de cada fuente (regla, scorer, juez, etiqueta) y entrega una **probabilidad
   calibrada por par**, que el clusterizador consume como log-odds. Nuestras cifras lo piden: `TITLE_EXACT` acierta 65.7 %,
   `VISUAL_TITLE` 66.7 % y las reglas de REJECT ~100 % (H-240, H-242). `p_same` es subconfiado (H-243).
2. **El segundo hueco es la geometría del espacio de similitud.** Los falsos ACCEPT por títulos plantilla y fotos
   genéricas son el fenómeno de *hubness* (Radovanović et al., 2010): en alta dimensión algunos puntos son vecinos de
   todos. CSLS (Conneau et al., 2018) y el *burstiness* de Jégou et al. (2009) lo corrigen restando la densidad local.
   Sparkly (Paulsen et al., 2023) y SoftTFIDF (Cohen et al., 2003) muestran que el peso IDF de los tokens raros es un
   bloqueador y comparador fuerte. Ninguna de esas señales está en `psf-v1`, y H-242 dice que con `psf-v1` no hay umbral
   que separe los errores de `VISUAL_TITLE`.
3. **El juez está mal usado, no solo mal calibrado.** La confianza verbalizada es sobreconfiada (Xiong et al., 2024;
   nuestro H-020) y aun así decide vetos (DIFFERENT_MODEL con confianza ≥ 0.8). Ollama 0.34.4 ya devuelve logprobs
   (**H-282**, verificado en el equipo), así que P(SAME) puede salir del token (Kadavath et al., 2022), corregirse del
   sesgo del prompt (Zhao et al., 2021) y exigir consistencia al invertir el orden A/B (Zheng et al., 2023). La cola
   debería elegir los pares por valor de consulta y transitividad (Wang et al., 2013; García-Soriano et al., 2020), no
   por `fused` descendente (H-066).
4. **Hecho nuevo (H-280): el catálogo de Dropi tiene ≈ 243,000 productos y ≈ 7,180 cuentas de proveedor.** La
   captura–recaptura entre las dos pasadas `deep` da 242,977 [241,307–244,646]; los otros seis estimadores dan entre
   236,800 y 248,000. El orden «aleatorio» se comporta como **muestreo con reemplazo**, así que una pasada completa por
   offset cubre ≈ 63 %, no ≈ 80 %: la «segunda pasada desde 0» de D-186 subirá la cobertura acumulada a ≈ 86 %, no al
   100 %. Un recorrido proveedor por proveedor (H-211) llega al 100 % con un total verificable, pero cuesta ≈ 24 h
   (≈ 9,700 peticiones, una por proveedor como mínimo). Además, `cv2.5` se puntuó con π = 1 (`winners-cv2.5.json`): sus
   P(S ≤ 2) = 0.9994 describen la foto, no Dropi. El π medido para su universo es ≈ 0.44.
5. **Hecho nuevo (H-281): hay una señal de demanda en el índice que no usamos.** `private_product_inventories` (stock de
   usuarios distintos del proveedor) está en el 2.4 % de los productos, y esos clústeres tienen 2.3 veces más ≥ 3
   identidades (12.0 % frente a 5.2 % en `cv2.5`). Es coherente con la literatura de entrada competitiva (Zhu y Liu, 2018).
   La semántica del campo hay que confirmarla con el dueño.
6. **Propuestas (§3), por impacto / coste:**
   - P1: fusión de evidencia calibrada.
   - P2: señales de *hubness* e IDF (`psf-v2`).
   - P3: juez con logprobs, doble orden y cola por valor de consulta.
   - P4: π medido y un recorrido del catálogo que lo suba.
   - P5: re-ranker cross-encoder para la zona gris.
   - P6: correlation clustering con restricciones duras sobre log-odds.
   - P7: identidad de proveedor con Fellegi–Sunter.
   - P8: selección activa de los lotes de etiquetas.
7. **Esta noche (§4):**
   - Solo CPU (≈ 2.5 h): E1 fusión de evidencia, E2 señales de hubness/IDF, E5 sensibilidad a π y E7 columna de demanda.
   - GPU (≈ 3 h): E3 juez con logprobs y doble orden sobre 200 pares etiquetados, E4 cross-encoder *zero-shot*.
   - Todo se mide contra las etiquetas CLAUDE, con folds agrupados: las 600 de `b01`–`b02` más las 300 de `b03`, importadas
     a las 22:03 (87 SAME, 17 VARIANT, 190 DIFFERENT, 6 UNSURE; cronología).

---

## 1. De nuestros errores a la literatura

| error medido (bitácora) | dónde nace | qué dice la literatura | fuentes | paso propuesto |
|---|---|---|---|---|
| Recobrado de duplicados 28–42 % en pares difíciles (H-247; `bands-v2` + `ps2` 28.4 %, `cv2.3` 42.1 %) | bandas conservadoras + `p_same` subconfiado + juez que casi nunca dice SAME (H-092) | a igual precisión, el recall sube combinando fuentes débiles con un modelo de etiquetas y usando la zona gris como «posible enlace» a revisar. Mercado Libre reporta ≈ 95 % de precisión con recall > 50 % **(secundaria)** | S2, S6–S8, S12 | P1, P3, P5 |
| Falsos ACCEPT por títulos genéricos (12 de 35 `TITLE_EXACT`, H-240) y `VISUAL_TITLE` 5/10 (H-242) | similitud coseno cruda en zonas densas; reglas sin peso por frecuencia | *hubness* y *burstiness*: normalizar por densidad local (CSLS) y pesar tokens por rareza (TF-IDF, SoftTFIDF) | S5, S14–S16, S29 | P2 |
| `p_same` subconfiado: 8 % / 31 % / 80 % de positivos en [0.0038, 0.05) / [0.05, 0.2) / [0.2, 0.5) (H-243) | isotónica ajustada con etiquetas libres fáciles | recalibrar sobre una muestra del estrato donde se usa (isotónica o *temperature scaling*) | S10, S11 | P1 |
| Confianza del juez sin valor (H-020, H-092, H-094) | confianza verbalizada; prompt que empuja a DIFFERENT_MODEL | la confianza verbalizada es sobreconfiada; la del token y la consistencia discriminan mejor; hay sesgo de etiqueta y de posición | S23–S27 | P3 |
| 842,129 pares GRAY en `cv2.5` y 11.5 s por juicio (H-067, H-277) | cola del juez por `fused` descendente (H-066) | *correlation clustering* con presupuesto de consultas; transitividad para no preguntar lo deducible | S21, S22 | P3, P6 |
| El orden aleatorio de Dropi (H-211, H-217) y π ≈ cobertura parcial (H-214) | muestreo con reemplazo sin estimador de N | captura–recaptura, colisiones (Katzir et al.) y Schnabel sobre las repeticiones | S28 (+ Chapman en 04) | P4 |
| Cuentas duplicadas de proveedor (H-212, H-248, H-253) | reglas duras `sg-v1` (teléfono, URL, nombre + ciudad) | modelo Fellegi–Sunter con pesos m/u estimados por EM y ajuste por frecuencia de valores; SoftTFIDF para nombres; E.164 para teléfonos | S2, S29–S31 | P7 |
| Sin señal de demanda (H-075, H-264) | el índice no trae ventas | proxies: rango→cantidad, variación de stock, tendencias de búsqueda, entrada de competidores | S32–S35, H-281 | §3.9 |

---

## 2. Fuentes por tema

Formato de cada ficha: **qué resuelve · método · resultado · aplicación aquí (paso, cambio, coste) · evidencia nuestra
que lo motiva · qué se leyó**. La numeración `S#` se usa en §3 y §4.

### 2.1 Emparejamiento de productos y resolución de entidades

**S1 · Primpeli, Peeters y Bizer (2019). WDC Training Dataset and Gold Standard for Large-Scale Product Matching.**
- *Resuelve:* la falta de datos de entrenamiento grandes para *product matching*.
- *Método:* supervisión distante. Agrupa ofertas de 43,000 tiendas que publican anotaciones schema.org con un
  identificador de producto (GTIN o MPN).
- *Resultado:* 20 millones de pares positivos en el subconjunto en inglés y un *gold standard* de 2,200 pares verificados.
  Con esos datos, los *matchers* con embeddings superan a los simbólicos en datos poco estructurados.
- *Aplicación:* en Dropi **no hay identificadores universales**: `bar_code` y `external_code` están vacíos en los 161,783
  activos y `external_id` en los 147,382 de las pasadas ([anexo §D](05-anexo-mediciones-2026-09-25.md)). La supervisión
  distante tiene que salir de señales internas de alta precisión: pHash sin fotos genéricas (PHASH acierta 5/6, H-249),
  `title_core` poco frecuente (13/13 con frecuencia ≤ 4, H-240) y, sobre todo, **códigos de modelo compartidos**. Un
  conflicto de códigos da DIFFERENT en 24/24 (H-246), así que coincidir en un código raro es el análogo del GTIN. Coste:
  bajo, solo SQL y regex (`bands.model_codes` ya existe).
- *Leído:* resumen del PDF.

**S2 · Fellegi y Sunter (1969). A theory for record linkage.**
- *Resuelve:* cómo combinar comparaciones de campos en una decisión de enlace con errores controlados.
- *Método:* cada patrón de comparación recibe el peso log(m/u), con m = P(patrón | mismo) y u = P(patrón | distinto).
  Los pesos se suman (independencia condicional) y dos umbrales definen tres regiones: enlace, **posible enlace**
  (revisión humana) y no-enlace. La regla minimiza la región de revisión para errores fijados.
- *Resultado:* es la base de la vinculación probabilística. Splink (S30) la implementa con EM.
- *Aplicación:* nuestras bandas ACCEPT / GRAY / REJECT son las tres regiones de Fellegi–Sunter, pero sin pesos: cada regla
  decide sola. Dos cambios. (1) Sumar la evidencia de las reglas como pesos log-verosimilitud en vez de «la primera que
  aplica» (P1). (2) Pasar al clusterizador **log(p/(1−p))** en vez de pisos fijos: la revisión 02 §1.2 ya dedujo que ese
  es el peso correcto para la partición MAP. Coste: bajo.
- *Leído:* ficha y resumen (JASA 64(328)); el contenido es el clásico, sin cifras nuevas.

**S3 · Papadakis, Skoutas, Thanos y Palpanas (2020). Blocking and filtering techniques for entity resolution: A survey.**
- *Resuelve:* cómo evitar comparar todo con todo.
- *Método:* organiza el campo en *blocking*, *filtering* e híbridos. Incluye el *blocking* independiente del esquema y el
  procesamiento de bloques. Que ese procesamiento abarque la poda de bloques sobredimensionados y el *meta-blocking*
  **(no verificado en el texto completo)**.
- *Aplicación:* nuestros carriles (kNN visual, MiniLM, bge-m3, `title_core`, pHash) son *blocking* sin esquema con filtro
  kNN. El `title_core` con > 4 listados (guarda D-210) es un bloque sobredimensionado. La literatura lo trata **antes** de
  comparar (poda del bloque); nosotros, **después** (guarda de banda). Coste: nulo, es un cambio de lugar.
- *Leído:* resumen de arXiv 1905.06167.

**S4 · McCallum, Nigam y Ungar (2000). Canopies.**
- *Método:* una distancia barata forma «doseles» solapados y la distancia cara solo se calcula dentro de cada uno.
- *Aplicación:* ya es nuestro diseño: carriles baratos, y juez y scorer caros. El valor práctico es recordar que los
  doseles **se solapan**. Hoy la FAMILY (concepto) no puede mezclar conceptos, así que un error del extractor de concepto
  corta un producto en dos. Un par entre conceptos distintos con visual ≥ 0.95 no debería vetarse por concepto.
- *Leído:* ficha (KDD 2000).

**S5 · Paulsen, Govind y Doan (2023). Sparkly: A simple yet surprisingly strong TF/IDF blocker for entity matching.**
- *Resuelve:* recall del *blocking*.
- *Método:* *top-k* por TF/IDF (Lucene), con selección automática de atributos y tokenizadores.
- *Resultado:* supera a 8 bloqueadores del estado del arte, incluidos los profundos, con recall entre 86.57 % y 99.96 %.
  Los autores piden usar *top-k* TF/IDF como línea base.
- *Aplicación:* (a) una **feature `title_tfidf_cos`** (n-gramas de caracteres 3–5, IDF sobre los ~160k títulos) para
  `psf-v2`. El IDF resta peso a «reloj», «original», «dama» (el `title_core` plantilla de los Naviforce, H-240) y se lo da
  a «nf9250». (b) Un **carril BM25 top-k** para los ≈ 6,700 listados solo-texto de `cv2.5` (H-275), donde MiniLM falla con
  títulos cortos (H-069). Coste: CPU, minutos (scikit-learn; no hace falta Lucene).
- *Leído:* resumen del PDF (PVLDB 16(6)).

**S6 · Ratner et al. (2017). Snorkel: Rapid training data creation with weak supervision.**
- *Resuelve:* entrenar sin etiquetas manuales, combinando heurísticas de exactitud desconocida.
- *Método:* los usuarios escriben funciones de etiquetado; un **modelo generativo** estima su exactitud y sus
  correlaciones sin verdad-terreno y produce etiquetas probabilísticas.
- *Resultado:* +132 % de media sobre las heurísticas previas; a 3.60 % de media de lo que rinden grandes conjuntos
  etiquetados a mano; en el estudio con usuarios, modelos 2.8 veces más rápidos.
- *Aplicación:* nuestras reglas (`TITLE_EXACT`, `PHASH`, `VISUAL_TITLE`, `PRICE_GAP`, `LOW_SIGNAL`, guardas), el juez,
  `ps2` y las etiquetas CLAUDE **son** funciones de etiquetado. Hoy se combinan por precedencia fija; un modelo de etiquetas
  las pondera por exactitud estimada (P1).
- *Leído:* resumen de arXiv 1711.10160.

**S7 · Dawid y Skene (1979). Maximum likelihood estimation of observer error-rates using the EM algorithm.**
- *Método:* EM que estima la matriz de confusión de cada observador sin conocer la respuesta verdadera.
- *Aplicación:* la versión mínima de P1. Los observadores son regla, `ps2` discretizado, juez, CLAUDE y (cuando exista)
  HUMAN. Las 600 etiquetas CLAUDE fijan el EM (semi-supervisado) y sirven para comprobarlo. Coste: CPU, segundos (≈ 5
  millones de pares × ≈ 6 votos).
- *Leído:* ficha y resumen (JRSS C 28(1)).

**S8 · Wu, Bendeck, Chu y He (2023). Ground truth inference for weakly supervised entity matching.**
- *Resuelve:* el modelo de etiquetas para ER, donde los pares **no son independientes** (transitividad).
- *Método:* modelo de etiquetas general con restricciones de transitividad propias del ER.
- *Resultado:* 9 % más de F1 de media que el mejor método previo. Un DeepMatcher entrenado con sus etiquetas rinde como uno
  entrenado con decenas de miles de etiquetas reales.
- *Aplicación:* P1 con la restricción de que un triángulo A=B, B=C, A≠C no es consistente. Es la versión probabilística
  del «crítico de consistencia» de TransClean (revisión 01 [19]).
- *Leído:* resumen de arXiv 2211.06975.

**S9 · Genossar, Gal y Shraga (2023). The Battleship approach to the low resource entity matching problem.**
- *Resuelve:* qué pares etiquetar cuando hay pocas etiquetas.
- *Método:* aprendizaje activo que usa la representación del par **en relación con los demás pares** (consideraciones
  espaciales, componentes del grafo) para elegir los más informativos.
- *Resultado:* supera a las soluciones de aprendizaje activo previas y, con menos muestras, se acerca a algoritmos
  totalmente entrenados. El resumen no da cifras.
- *Aplicación:* los lotes `b03+` de D-186 (4). Elegir pares donde `ps2` y la fusión de evidencia discrepan, repartidos por
  el espacio de features, en vez de por colas fijas (P8). Coste: el de anotar.
- *Leído:* resumen de arXiv 2311.15685.

**S10 · Zadrozny y Elkan (2002). Transforming classifier scores into accurate multiclass probability estimates.**
- *Método:* regresión isotónica (PAV) sobre las puntuaciones de cualquier clasificador que ordene bien.
- *Aplicación:* es lo que usa `pair_scorer/calibrate.py`. El problema de H-243 no es el método sino **con qué muestra**
  se ajusta: etiquetas libres fáciles (pHash, `title_core`) en vez del estrato gris donde se decide. Recalibrar con las
  colas probabilísticas `gray` + `random` (342 pares decididos) y validar con CV agrupada (P1). Coste: CPU, segundos.
- *Leído:* resumen (KDD '02).

**S11 · Kamsteeg et al. (2025). Confidence calibration in large language model-based entity matching.**
- *Método:* compara *temperature scaling*, *Monte Carlo dropout* y ensambles sobre un *matcher* RoBERTa en Abt-Buy
  (productos), DBLP-ACM, iTunes-Amazon y Company.
- *Resultado:* el modelo sin calibrar es algo sobreconfiado (ECE 0.0043–0.0552). *Temperature scaling* es lo más eficaz:
  hasta −23.83 % de ECE en Abt-Buy. Dropout y ensambles mejoran de forma poco consistente.
- *Aplicación:* con 95 positivos, un calibrador de **un solo parámetro** (temperatura o Platt) sobre el logit de `ps2` es
  menos frágil que una isotónica con muchos escalones. Probar los dos en E1.
- *Leído:* HTML de arXiv 2509.19557v2. Aparece en ACL Anthology como UncertaiNLP 2025.

**S12 · Mercado Libre (2025). «Tale of a prompt development» (blog técnico) · (secundaria).**
- *Método:* candidatos por ANN con embeddings abiertos, un modelo de ML que da la probabilidad de match y una capa de
  decisión con varios LLM orquestados (consenso, prompts adaptativos).
- *Resultado:* precisión 95 %, recall «50 %+» y menos de US$0.001 por petición.
- *Aplicación:* confirma la cascada v2 (D-009) y da una referencia de industria. Con ≈ 95 % de precisión, su recall es
  ≈ 1.8 veces el nuestro (28 %). La diferencia está en la capa final (consenso de modelos) y en tener un catálogo con
  GTIN, que Dropi no tiene (S1).
- *Leído:* **solo el resumen de ZenML LLMOps Database**; Medium respondió 403. Tratar las cifras como no auditadas.

**S13 · Smith, Sesodia, Lindenberg y Schroeder de Witt (2026). OpenSanctions Pairs.**
- *Resuelve:* un benchmark grande de *matching* de personas y organizaciones: 755,540 pares de 293 fuentes y 45
  jurisdicciones.
- *Resultado:* GPT-4o 98.95 F1. DeepSeek-R1-Distill-Qwen-14B 98.23. Llama-3.1-8B pasa de 94.05 a 95.94 con optimización
  del prompt (MIPROv2). Las reglas de producción dan 91.33 y **sobre-emparejan**. El 8B tarda ≈ 25 s por ejemplo frente a
  ≈ 70 s del 14B. Conclusión de los autores: el *matching* por pares se acerca a un techo práctico y el trabajo debe
  pasar al *blocking* y al **clustering**.
- *Aplicación:* dos lecciones. (1) Para identidad de proveedor (organizaciones, S29–S31), un 8B local bien instruido es
  viable en los casos dudosos de `sg-v1`. (2) Su conclusión coincide con la intuición del dueño: el margen está en los
  pasos que rodean al clasificador de pares.
- *Leído:* HTML de arXiv 2603.11051v2.

### 2.2 Recuperación visual y de texto

**S14 · Radovanović, Nanopoulos e Ivanović (2010). Hubs in space: Popular nearest neighbors in high-dimensional data.**
- *Resuelve:* explica por qué en alta dimensión unos pocos puntos (*hubs*) aparecen en las listas kNN de muchísimos otros.
- *Resultado:* la distribución de las k-ocurrencias se vuelve muy asimétrica al crecer la dimensión. Es una propiedad
  inherente de los datos en espacios de alta dimensión y afecta a todo método basado en distancias.
- *Aplicación:* SigLIP (1152-d) y bge-m3 (1024-d) están en ese régimen. Las fotos genéricas (fondo blanco, logos,
  «PRIVADO», H-213) y los títulos plantilla son *hubs*. Medida de diagnóstico barata: la k-ocurrencia de cada producto en
  los carriles kNN de `candidate_pairs`. Un producto que aparece en 200 listas no aporta evidencia específica. Coste: una
  consulta SQL.
- *Leído:* resumen del PDF (JMLR 11).

**S15 · Conneau, Lample, Ranzato, Denoyer y Jégou (2018). Word translation without parallel data (CSLS).**
- *Método:* `CSLS(x, y) = 2·cos(x, y) − r(x) − r(y)`, donde `r(·)` es la similitud media con los K vecinos más cercanos.
  Sube la similitud de los puntos aislados y baja la de los que están en zonas densas.
- *Resultado:* mejora mucho la recuperación sin ajustar parámetros. El resultado es casi igual con K = 5, 10 y 50 (usan
  K = 10).
- *Aplicación:* features `csls_visual` y `csls_bge` en `psf-v2`, con `r(·)` = media del coseno de los 10 primeros vecinos
  de cada producto (ya están en `candidate_pairs`: `rank_*`). Ataca los errores de `VISUAL_TITLE`: una lámpara solar en una
  zona con cientos de lámparas casi iguales tiene `r` alto, y su 0.85 vale menos que el 0.85 de un producto raro (H-242).
  Coste: CPU, < 30 min a 8 millones de pares.
- *Leído:* PDF, ecuaciones 5–6 y elección de K.

**S16 · Jégou, Douze y Schmid (2009). On the burstiness of visual elements.**
- *Resuelve:* los elementos visuales que se repiten más de lo que predice la independencia corrompen la similitud.
- *Método:* descontar los elementos en ráfaga en la medida de similitud.
- *Aplicación:* a nivel de galería. `visual_max_img` toma el máximo sobre pares de imágenes, así que una tabla de tallas,
  un banner de envío o la misma foto de modelo compartida por muchos productos basta para dar un 0.95. D-104 filtra hashes
  genéricos por frecuencia de pHash. La extensión es contar, por imagen, cuántos productos **distintos** tienen una imagen
  con coseno ≥ 0.95, y excluir o pesar por 1/log(frecuencia) antes del máximo. Coste: CPU/GPU, ≈ 1 h sobre ≈ 163,000
  embeddings de imagen.
- *Leído:* resumen (CVPR 2009).

**S17 · Moreira et al. (2024). NV-Retriever: Improving text embedding models with effective hard-negative mining.**
- *Resuelve:* los falsos negativos al minar negativos duros.
- *Resultado:* con *top-k* ingenuo, el 38.8 % (NQ) y el 47 % (StackExchange) de los negativos duros eran positivos. El
  método *TopK-PercPos* (descartar negativos con puntuación > 95 % de la del positivo) minó 57 % y 50 % menos falsos
  negativos y fue el mejor (NDCG@10 60.55).
- *Aplicación:* si se afina SigLIP o una proyección con nuestros pares, **los vecinos kNN no son negativos seguros**: en el
  estrato visual [0.80, 0.95) hay 11.2 % de positivos (H-247) y los mismos 20 falsos ACCEPT muestran que la frontera es
  fina. Regla: un negativo minado solo cuenta si su coseno es < 0.95 × el del positivo del ancla y no tiene etiqueta ni
  veredicto SAME. Coste: parte del entrenamiento de P5.
- *Leído:* HTML de arXiv 2407.15831.

**S18 · Wortsman et al. (2022). Robust fine-tuning of zero-shot models (WiSE-FT).**
- *Método:* interpolar los pesos del modelo afinado con los del *zero-shot*: `α·θ_ft + (1−α)·θ_zs`.
- *Resultado:* +4 a +6 puntos bajo cambio de distribución y +1.6 en ImageNet, sin coste extra.
- *Aplicación:* con 600 etiquetas y ~5,500 débiles (`ps2`), afinar SigLIP entero sería arriesgado; afinar una proyección o
  LoRA e interpolar con α elegido por CV protege las categorías que no están en las etiquetas (el catálogo cuadruplicó su
  tamaño hoy, H-277). Coste: GPU, 1–3 h para una proyección; no para esta noche.
- *Leído:* resumen de arXiv 2109.01903.

**S19 · BAAI (2024). bge-reranker-v2-m3 (model card).**
- *Qué es:* un cross-encoder multilingüe destilado de BGE-M3: 568 M de parámetros, 2.27 GB, Apache-2.0. Da una
  puntuación de relevancia (sigmoide en [0, 1]) para un par de textos.
- *Aplicación:* cross-encoder de títulos + inicio de la descripción para la zona gris, como feature de `ps3` (P5). La
  revisión 01 recoge que los cross-encoders superan a los bi-encoders en *matching* (Zhang et al., 2026, [17] de 01); este
  es el candidato local más directo. Coste:
  - *zero-shot* sobre las 600 etiquetas: minutos;
  - los 842,129 GRAY: ≈ 1–2 h en la RTX 4060 (estimación por FLOPs, **no medida**);
  - no puede compartir la GPU con un modelo de Ollama cargado.
- *Leído:* model card (Hugging Face) y documentación BGE.

### 2.3 Agrupamiento con restricciones y presupuesto de consultas

La revisión 02 cubre HAC, *correlation clustering*, Leiden-CPM, MCL, B-cubed y la derivación «CPM con γ = 0.5 = correlation
clustering con probabilidades». Aquí van las piezas que faltaban: **restricciones duras** y **presupuesto de consultas al
juez**.

**S20 · van Zuylen y Williamson (2009). Deterministic pivoting algorithms for constrained ranking and clustering problems.**
- *Método:* *pivoting* guiado por una relajación LP. Admite **restricciones** (*must-link* / *cannot-link*) en
  *correlation clustering* y en clustering jerárquico (ultramétricas).
- *Resultado:* aproximaciones con garantía para las versiones restringidas, en algunos casos mejores que las de las no
  restringidas.
- *Aplicación:* nuestros vetos (REJECT de juez o humano, `PRICE_GAP`) son *cannot-link*; SAME/VARIANT de HUMAN o CLAUDE son
  *must-link*. Hoy el average-linkage los impone con pesos 0/∞ y pisos. Un *correlation clustering* con restricciones
  sobre log-odds (P6) los trata formalmente y deja de depender del corte 0.85 y de los pisos (D-062). Coste: medio (1–2
  días de desarrollo; CPU, minutos).
- *Leído:* resumen (Math. of OR 34(3)).

**S21 · García-Soriano, Kutzkov, Bonchi y Tsourakakis (2020). Query-efficient correlation clustering.**
- *Resuelve:* *correlation clustering* cuando cada similitud es una consulta cara (un oráculo).
- *Resultado:* con un presupuesto de Q consultas, el error esperado es ≤ 3·OPT + O(n³/Q), en tiempo O(Q) y sin
  adaptatividad (todas las consultas se pueden lanzar en paralelo). El compromiso es óptimo salvo constantes.
- *Aplicación:* el juez es un oráculo de 11.5 s por consulta. Pivot con presupuesto: se toma un pivote (el candidato a
  ganador), se consulta al juez contra sus vecinos grises y se reparte el presupuesto por vecindario. Es la versión con
  garantía de la «cola por valor» de H-079/D-149 (P3). Coste: bajo (cambia el orden de la cola).
- *Leído:* resumen del PDF (WWW '20).

**S22 · Wang, Li, Kraska, Franklin y Feng (2013). Leveraging transitive relations for crowdsourced joins.**
- *Resuelve:* reducir las preguntas a humanos en *matching*.
- *Método:* no preguntar lo que la transitividad ya decide (A=B y B=C ⇒ A=C; A=B y B≠C ⇒ A≠C) y ordenar las preguntas para
  maximizar lo deducido. Prueban el orden óptimo en un caso ideal y dan una heurística.
- *Resultado:* ahorran mucho dinero y tiempo con poca pérdida de calidad. El resumen no da cifras.
- *Aplicación:* la cola de clase «a» del juez (≈ 153,000 pares en la corrida en seco de H-252 sobre 49,725 listados; en
  `cv2.5`, con 842,129 GRAY, muchos más) tiene muchos pares que la transitividad resuelve una vez juzgados unos pocos. Aplicar la deducción antes de cada llamada; el orden, de más a menos probable de ser
  SAME (el orden que sugieren los autores para maximizar la deducción positiva, **según mi lectura del resumen**). Coste:
  bajo.
- *Leído:* resumen de arXiv 1408.6916.

### 2.4 LLM como juez de pares y como extractor de concepto

**S23 · Xiong et al. (2024). Can LLMs express their uncertainty? An empirical evaluation of confidence elicitation in LLMs.**
- *Resultado:* los LLM son **sobreconfiados** al verbalizar su confianza, quizá porque imitan cómo la expresan los humanos.
  La calibración mejora con la escala, pero sigue lejos de lo ideal. La consistencia entre muestras y una mejor agregación
  ayudan, sin que ningún método gane siempre, y todos fallan en tareas que piden conocimiento experto.
- *Aplicación:* explica H-020 (qwen3 dijo «alta» en 8 de 8, con 4 errores) y H-092 (nunca UNSURE). Hoy la regla del
  clusterizador veta con «DIFFERENT_MODEL y confianza ≥ 0.8» (cluster-v2 §3): **esa confianza no debería decidir un
  veto** (P3, D-252).
- *Leído:* resumen (ICLR 2024).

**S24 · Kadavath et al. (2022). Language models (mostly) know what they know.**
- *Resultado:* los modelos grandes están bien calibrados en preguntas de opción múltiple y verdadero/falso **si se les
  presentan en el formato adecuado**. La probabilidad P(True) de su propia respuesta rinde bien y escala.
- *Aplicación:* no pedir un número al modelo; leer la probabilidad del token de la decisión (SAME / VARIANT / DIFFERENT…).
  Ollama local lo permite (H-282). Luego se calibra con isotónica sobre las etiquetas (S10). Advertencias: qwen3:8b no es
  «grande» en el sentido del paper, y con esquema JSON la gramática puede renormalizar la distribución (anexo §C). Ambas
  cosas se miden en E3.
- *Leído:* resumen de arXiv 2207.05221.

**S25 · Zhao, Wallace, Feng, Klein y Singh (2021). Calibrate before use: Improving few-shot performance of language models.**
- *Resuelve:* el sesgo del modelo hacia ciertas respuestas (las del final del prompt, las frecuentes en preentrenamiento).
- *Método:* *calibración contextual*: se mide la predicción con una entrada sin contenido («N/A») y se ajustan parámetros
  para que esa predicción sea uniforme.
- *Resultado:* hasta +30.0 puntos absolutos de exactitud en GPT-3 y GPT-2.
- *Aplicación:* el juez qwen3 con `pj-v1` está sesgado a DIFFERENT_MODEL (4 %, 0 % y 0 % de «mismo» en las bandas
  0.80–0.95, H-092) y gemma3 hacia SAME (65 % de «mismo» en negativos duros, H-091). Estimar el sesgo con 5–10 pares sin
  contenido (títulos «N/A», sin foto) y corregir los logprobs de E3. Coste: minutos.
- *Leído:* resumen (ICML 2021).

**S26 · Zheng et al. (2023). Judging LLM-as-a-judge with MT-Bench and Chatbot Arena.**
- *Resultado:* identifican sesgos de posición, verbosidad y auto-preferencia. Al intercambiar el orden de las dos
  respuestas, GPT-4 fue consistente solo en el 65.0 % de los casos, GPT-3.5 en el 46.2 % y Claude-v1 en el 23.8 % (tabla
  2). Aun así, los jueces fuertes coinciden > 80 % con humanos.
- *Aplicación:* nuestro juicio de «mismo producto» debería ser simétrico, pero nadie lo ha medido. En E3, juzgar (A, B) y
  (B, A): si el veredicto cambia, el par es UNSURE. Su tasa de inconsistencia es la mejor alarma de que el prompt está mal
  planteado. Coste: ×2 llamadas, así que solo en muestra o para candidatos a entregar.
- *Leído:* PDF, §3.3 y tabla 2. Ojo: el MT-Bench compara respuestas, no productos; la cifra solo ilustra la magnitud.

**S27 · Ollama (2025–2026). API `generate` y notas de la versión 0.12.11 (logprobs).**
- *Qué es:* desde v0.12.11 las API nativa y compatible con OpenAI devuelven `logprobs` y `top_logprobs` (0–20).
- *Aplicación:* hace posible S24–S25 sin cambiar de motor. **Verificado en el equipo** con la 0.34.4 (H-282, anexo §C).
- *Leído:* documentación y notas de la versión; prueba local.

### 2.5 ¿Cuántos proveedores ofrecen X? Cobertura incompleta y orden aleatorio

La revisión 04 ya trae Good–Turing, Chao1/Chao2, Chapman, el modelo binomial con prior empírico-Bayes y la FDR. Faltaba
**medir** N y π; ahora está medido (H-280).

**S28 · Katzir, Liberty y Somekh (2011). Estimating sizes of social networks via biased sampling.**
- *Resuelve:* estimar el tamaño de una población a la que solo se accede por una API, contando **colisiones** (elementos
  repetidos) en una muestra.
- *Método:* con muestreo uniforme se esperan `C ≈ r²/2n` colisiones tras r extracciones, así que `n̂ = r²/2C` (efecto
  «cumpleaños»; basta O(√n) muestras). Para muestreo sesgado conocido, `n̂ = Ψ₁·Ψ₋₁ / 2C`.
- *Resultado:* converge con menos muestras que los métodos previos (Facebook, IMDB, DBLP).
- *Aplicación:* el orden «Aleatorio» de Dropi (H-211, H-217) **es** ese muestreo. El log del modo `deep` no guarda los
  pares repetidos (C), pero sí `+nuevos` y `dup` por página, que alcanzan para la versión de ocupación y para Schnabel. Con
  eso (anexo §A):

  | estimador | N̂ (productos) |
  |---|---:|
  | Chapman entre pasadas (run1 × run2; 75,467 y 103,603 únicos, 32,178 en ambas) | **242,977** [241,307–244,646] |
  | Chapman `smoke` × run1 / `smoke` × run2 | 236,754 / 244,528 |
  | ocupación iid dentro de run1 / run2 | 243,001 / 245,723 |
  | Schnabel, últimas 300 páginas de run1 / run2 | 242,556 / 248,028 |
  | primer offset vacío del modo `deep` (referencia, H-214) | 239,056 |

  Cuentas de proveedor: Chapman 7,179 [7,143–7,216], con 6,954 ya vistas (96.9 %).
- *Implicaciones:*
  1. La cobertura de la unión de pasadas es 60.5 %. Una pasada completa por offset (r ≈ N avistamientos) cubre
     `1 − e^(−r/N)` ≈ 63 %; dos, ≈ 86 %; llegar al 90 % pide r = N·ln 10 ≈ 560,000 avistamientos (≈ 27 h al ritmo actual).
  2. El universo de `cv2.5` (106,964) es π ≈ 0.44 del catálogo. `score_winners_v2` corre con `--pi 1.0` por defecto, así
     que la P(S ≤ 2) de `cv2.5` describe la foto. H-078 mostró que con el prior re-ajustado los candidatos se desploman
     con π bajo (π = 0.25 → 0 candidatos en `cv2.1`).
  3. Los proveedores están casi censados: el sesgo por muestreo viene de los **productos** de cada proveedor, no de
     proveedores ocultos. Eso favorece un π **por proveedor** (productos vistos / `total_products` de su ficha, H-211)
     frente a un π global.
- *Leído:* PDF (§2–3: `n ≈ r²/2C` y la fórmula sesgada). Chapman, con las fórmulas de la revisión 04.

### 2.6 Identidad de proveedores (cuentas duplicadas)

**S29 · Cohen, Ravikumar y Fienberg (2003). A comparison of string distance metrics for name-matching tasks.**
- *Resultado:* entre métricas de edición, heurísticas (Jaro-Winkler), de tokens (TF-IDF) e híbridas, la mejor es
  **SoftTFIDF**: TF-IDF que acepta tokens casi iguales por Jaro-Winkler.
- *Aplicación:* los enlaces por nombre de `sg-v1` son la parte débil (H-253: pares genéricos fuera, cuentas perdidas). Con
  SoftTFIDF, «distribuidora», «store», «tienda», «importadora», «sas» pesan poco (son frecuentes) y «Alma Verde» o
  «Drupow» pesan mucho, con tolerancia a «IPBK MOTORS» / «IPBK_MOTORS» (H-212). Coste: CPU, segundos (≈ 7,000 cuentas).
- *Leído:* ficha y resumen (IIWeb-03).

**S30 · Linacre et al. (2022). Splink: Free software for probabilistic record linkage at scale.**
- *Método:* implementa Fellegi–Sunter (S2) con EM (herencia de fastLink) sobre motores SQL (DuckDB, Spark…), con
  comparaciones por niveles y ajustes por frecuencia del valor.
- *Aplicación (P7):* `sg-v2` = modelo Splink sobre las cuentas con estas comparaciones:
  - teléfono E.164 exacto;
  - URL de tienda (sin `app.dropi.co`);
  - nombre de tienda SoftTFIDF por niveles;
  - persona de contacto;
  - ciudad;
  - bodega compartida.

  El **ajuste por frecuencia** resuelve solo los *hubs* que hoy se excluyen a mano: `app.dropi.co` (66 cuentas), la bodega
  7582 (20 cuentas, H-248). Un valor compartido por 20 cuentas tiene u alto y peso bajo. Las 113 identidades de `sg-v1` y
  sus enlaces por teléfono sirven de validación. Coste: medio día; CPU, segundos.
- *Leído:* resumen y ficha (IJPDS 7(3)).

**S31 · Google. libphonenumber.**
- *Qué es:* biblioteca para analizar, formatear y validar números a E.164, con tipo de número y un nivel de confianza de
  que dos números sean el mismo.
- *Aplicación:* normalizar los teléfonos de `suppliers` antes de agruparlos. Hay versión Python (`phonenumbers`, port no
  oficial, **no verificado aquí**). Distingue fijo / móvil y detecta los números de relleno. Coste: bajo.
- *Leído:* README del repositorio.

### 2.7 Señales de demanda y «producto ganador» sin datos de ventas

No encontré literatura académica revisada por pares sobre selección de productos en *dropshipping*: la búsqueda solo
devuelve guías de herramientas comerciales (ya citadas en 04 §4.2). Lo aprovechable viene de la economía de plataformas y
del *forecasting* de productos nuevos.

**S32 · Chevalier y Goolsbee (2003). Measuring prices and price competition online: Amazon.com and BarnesandNoble.com.**
- *Método:* sin datos de cantidades, convierten el **rango de ventas** público de ~20,000 libros en cantidades suponiendo
  una distribución de Pareto, y estiman elasticidades.
- *Aplicación:* Dropi no publica un rango. El análogo observable es el **stock**: `warehouse_product[].stock` y
  `variations[].stock` vienen en cada pasada. La caída de stock entre dos pasadas (sin contar reposiciones) es un proxy de
  unidades vendidas, como proponía la revisión 04 §4.3. Hoy es posible porque hay dos pasadas del mismo día, pero el
  intervalo es corto (horas), así que habrá mucho ruido y ceros. Coste: CPU; hay que guardar el stock por pasada
  (`product_stock_log` sigue vacío, H-075).
- *Leído:* resumen (QME 1(2)).

**S33 · Choi y Varian (2012). Predicting the present with Google Trends.**
- *Resultado:* añadir la intensidad de búsqueda mejora el *nowcasting* de indicadores (ventas de autos, desempleo,
  viajes, confianza del consumidor).
- *Aplicación:* señal **por concepto**, no por listado. Consultar Google Trends (Colombia, 12 meses) solo para los
  `concept_key` de los ~200 primeros entregables. Da pendiente (creciente / estable / en caída) y volumen relativo como
  columna del tester. Coste: bajo, pero con límite de tasa y sin API oficial estable (**no verificado** qué cliente usar).
- *Leído:* resumen (Economic Record 88(s1)).

**S34 · Skenderi, Joppi, Denitto y Cristani (2024). Well googled is half done.**
- *Método:* GTM-Transformer combina series de Google Trends con la imagen y los metadatos de un producto **nuevo** para
  pronosticar sus ventas. Publica el dataset VISUELLE: 5,577 productos de moda rápida, 2016–2019.
- *Resultado:* la información exógena mejora la exactitud un 1.5 % en WAPE. La ganancia es modesta: la tendencia ayuda,
  pero no basta.
- *Aplicación:* respalda S33 como **prior** débil y avisa de no darle mucho peso en el ranking (una bonificación acotada,
  como las de ranking-v2). No hay ventas propias para entrenar nada parecido.
- *Leído:* resumen de arXiv 2109.09824.

**S35 · Zhu y Liu (2018). Competing with complementors: An empirical look at Amazon.com.**
- *Resultado:* Amazon entra con más probabilidad en los espacios de producto **exitosos** y con menos en los que exigen
  más esfuerzo del vendedor. Su entrada desanima a los terceros afectados y aumenta la demanda.
- *Aplicación:* la **entrada de competidores** es a la vez señal de demanda y aviso de saturación. Aquí sirven dos
  observables. (1) Usuarios con **inventario privado** del producto (H-281): los clústeres con inventario privado tienen
  12.0 % de ≥ 3 identidades frente a 5.2 %. (2) Proveedores nuevos en el concepto entre pasadas (la «tasa de entrada» de la
  revisión 04). Un ganador ideal combina demanda revelada (inventario privado > 0) con pocas identidades. Hay ≈ 600
  clústeres entregables de `cv2.5` así (anexo §B).
- *Leído:* resumen (SMJ 39(10)).

---

## 3. Pasos que faltan entre el clasificador y el clusterizador

Hoy (cluster-v2 §2–§4, §9–§10), por par:
1. bandas por la primera regla que aplica;
2. etiquetas HUMAN/CLAUDE por encima;
3. juez en clase «a» por `fused`;
4. `ps2` para lo que sigue GRAY;
5. average-linkage con pisos y corte 0.85.

Propuesta (los pasos nuevos en negrita):

```mermaid
flowchart LR
    CP["candidate_pairs<br/>(carriles + BM25 nuevo)"] --> F2["**P2 features psf-v2**<br/>CSLS, TF-IDF, conflictos,<br/>imágenes en ráfaga"]
    F2 --> SC["scorer ps3"]
    X["**P5 cross-encoder**<br/>(GRAY)"] --> SC
    SC --> LM["**P1 fusión de evidencia**<br/>reglas + ps3 + juez + etiquetas<br/>→ P(mismo) calibrada"]
    J["**P3 juez**: logprobs, doble orden,<br/>cola por valor + transitividad"] <--> LM
    LM --> CC["**P6** clustering con restricciones<br/>sobre log-odds"]
    CC --> ID["**P7** identidad sg-v2<br/>(Fellegi–Sunter)"]
    ID --> CNT["conteo S + **P4** π medido"]
    CNT --> W["ganadores + demanda (§3.9)"]
    AL["**P8** aprendizaje activo<br/>lotes b03+"] --> LM
```

Orden por impacto / coste (el coste incluye desarrollo y cómputo en esta máquina):

### 3.1 P1 · Fusión de evidencia calibrada (modelo de etiquetas) — impacto alto, coste bajo
- **Qué:** un paso nuevo entre las bandas y el clustering. Cada fuente emite un voto por par:
  - la regla que aplicaría (`TITLE_EXACT`, `PHASH`, `VISUAL_*`, `PRICE_GAP`, `LOW_SIGNAL`…, guardas incluidas);
  - `ps2` (logit);
  - el juez (P(SAME) de P3, o su veredicto);
  - CLAUDE / HUMAN.

  Un modelo Dawid–Skene semi-supervisado (S7), o regresión logística apilada con CV agrupada si los votos están muy
  correlacionados, estima la exactitud de cada fuente y da `P(mismo)`. Después se calibra sobre la muestra probabilística
  (S10, S11) y se imponen restricciones de transitividad (S8).
- **Cambio de datos:** `pair_decisions.p_fused` (o `p_same` con `band_source = 'FUSION'`) y bandas por precisión objetivo:
  ACCEPT si el límite inferior de Wilson de la precisión en la muestra es ≥ 0.95.
- **Por qué:** las precisiones medidas por regla (65.7 % / 66.7 % / 83.3 % / ~100 %, H-240, H-242) y la subconfianza de
  `p_same` (H-243) son justo los parámetros que el modelo estima. Hoy el clusterizador no los usa.
- **Fuentes:** S2, S6, S7, S8, S10, S11.
- **Medir:** recobrado con precisión ≥ 95 % sobre las etiquetas (línea base: `bands-v2` + `ps2` 96.4 % / 28.4 %;
  `bands-v2vt` 83.7 % / 37.9 %), ECE en `gray` + `random`, y co-agrupación sin etiquetas (método de builds-lab).
- **Coste:** medio día de desarrollo; CPU, minutos.

### 3.2 P2 · Señales de densidad y de especificidad (`psf-v2`) — impacto alto, coste bajo
- **Qué:** features nuevas del scorer:
  - `csls_visual`, `csls_bge` (S15, K = 10);
  - k-ocurrencia de cada lado (S14);
  - `title_tfidf_cos` de n-gramas de caracteres (S5, S29);
  - `title_core_freq` y `model_code_conflict` / `model_code_shared` (hoy son guardas de banda, H-246);
  - `visual_max_img` sin imágenes en ráfaga (S16).
- **Por qué:** H-242 dice que con `psf-v1` ningún umbral separa los errores de `VISUAL_TITLE`, y H-244 que más etiquetas no
  mejoran la AUC (0.875 → 0.877). El techo lo ponen las features, no las etiquetas.
- **Fuentes:** S5, S14, S15, S16, S29.
- **Medir:** AUC en CV agrupada con las 600 etiquetas; en particular, los 51 pares etiquetados de `TITLE_EXACT` y
  `VISUAL_TITLE` y los 20 falsos ACCEPT.
- **Coste:** medio día; CPU, < 1 h de cálculo sobre 7.6 millones de pares (respetar H-279: correr solo).

### 3.3 P3 · Juez calibrado y planificado — impacto alto, coste bajo a medio
- **Qué:**
  - P(SAME) desde logprobs en vez de la confianza verbalizada (S23, S24, S27);
  - calibración contextual contra el sesgo del prompt (S25);
  - doble orden A/B en una muestra y en todo candidato a entregar (S26);
  - la confianza verbalizada deja de decidir vetos;
  - cola por **valor de consulta**: pivote = candidato entregable, consultas a sus vecinos grises, deducción transitiva
    antes de cada llamada (S21, S22).
- **Por qué:** H-020, H-091…H-094; 842,129 GRAY frente a ≈ 300 juicios/h; H-066 (el orden por `fused` gasta el
  presupuesto en pares sin foto).
- **Fuentes:** S21–S27.
- **Medir:** AUC y ECE del juez frente a CLAUDE; consistencia bajo intercambio; juicios ahorrados por transitividad;
  candidatos entregables verificados por hora de GPU.
- **Coste:** medio día; la GPU que ya se gasta en el juez, más un 20 % por el doble orden en muestra.

### 3.4 P4 · π medido y un recorrido que lo suba — impacto alto, coste bajo
- **Qué:**
  1. Pasar `--pi` a `score_winners_v2` con la cobertura medida: ≈ 0.44 para el universo de `cv2.5`, y la que dé la
     captura–recaptura en cada build.
  2. Mejor aún, π **por proveedor** = productos vistos / `total_products` de la ficha del proveedor (H-211), porque los
     proveedores ya están censados al 97 % (H-280).
  3. Saber que la «segunda pasada desde 0» de D-186 deja la cobertura en ≈ 86 %, no en 100 %. Para el censo, un
     **recorrido proveedor por proveedor** (100 %, sin repetidos, ≈ 24 h por las ≈ 9,700 peticiones) da además el total
     por proveedor que necesita el π por proveedor. Si el código de DropTools lo permite, puede ir después de la segunda
     pasada y solo para los proveedores con productos sin ver.
- **Por qué:** el top-10 de `cv2.5` tiene P(S ≤ 2) = 0.9994 con π = 1 (H-277). La revisión 04 ya advertía que una muestra
  no certifica un ganador; ahora π está medido.
- **Fuentes:** S28 y 04 (Chapman, modelo binomial).
- **Medir:** candidatos y entregables con π medido (E5, en seco) y su solapamiento con el top actual.
- **Coste:**
  - el `--pi` es inmediato;
  - π por proveedor: medio día (hay que capturar `total_products`);
  - el recorrido por proveedor toca DropTools: el clasificador de permisos ya denegó cambios en el modo `deep`
    (cronología 09:05), así que lo decide el dueño.

### 3.5 P5 · Re-ranker cross-encoder para la zona gris — impacto medio-alto, coste medio
- **Qué:** `bge-reranker-v2-m3` (S19) sobre título + 200 caracteres de descripción de cada par GRAY, como feature de `ps3`.
  Primero *zero-shot*. Si aporta, se afina con CLAUDE + juez calibrado + negativos minados con *TopK-PercPos* (S17). Si se
  afina SigLIP, con interpolación WiSE-FT (S18).
- **Por qué:** los pares sin foto (≈ 6,700 listados solo-texto en `cv2.5`, H-275) y los títulos cortos (H-069) son donde
  MiniLM y bge fallan. La revisión 01 muestra que los cross-encoders son la pieza central de las cascadas de producción
  (DoorDash).
- **Fuentes:** S17, S18, S19 (+ 01 [17], [18]).
- **Medir:** AUC *zero-shot* frente a `title_cos_bge` sobre las 600 etiquetas; ganancia en CV de `ps3`.
- **Coste:** *zero-shot*, < 1 h; los 842k GRAY, ≈ 1–2 h de GPU (no medido); afinar, 1 día.

### 3.6 P6 · Clustering con restricciones duras sobre log-odds — impacto medio, coste medio
- **Qué:** sustituir el average-linkage con corte 0.85 y pisos (D-062) por *correlation clustering* (pivot + búsqueda
  local, o Leiden-CPM γ = 0.5 como en 02 §1.2). Pesos log(p/(1−p)) de P1, **cannot-link** = vetos, **must-link** = SAME o
  VARIANT de HUMAN/CLAUDE.
- **Por qué:** con probabilidades calibradas, los pisos y el corte fijo sobran, y los vetos pasan a ser restricciones
  formales.
- **Fuentes:** S20, S21 (+ 02).
- **Medir:** B-cubed y co-agrupación sobre las etiquetas frente a average-linkage con los mismos pesos.
- **Coste:** 1–2 días; CPU, minutos.

### 3.7 P7 · Identidad de proveedor `sg-v2` con Fellegi–Sunter — impacto medio, coste bajo
- **Qué:** Splink (S30) con E.164 (S31), SoftTFIDF de nombres (S29) y ajuste por frecuencia en lugar de listas de *hubs*.
- **Por qué:** 40 de los 437 candidatos de 2 proveedores de `cv2.3` eran uno (H-248); en `cv2.5`, 246 clústeres pasan a ≤ 2
  al contar identidades (refresco §7.1). Los enlaces por nombre son débiles (H-253).
- **Medir:** acuerdo con los 113 grupos de `sg-v1` (sobre todo los de teléfono) y revisión a mano de los grupos nuevos.
- **Coste:** medio día; CPU, segundos.

### 3.8 P8 · Selección activa de los lotes de etiquetas — impacto medio, coste bajo
- **Qué:** lotes `b03+` (D-186 (4)) elegidos por desacuerdo entre fuentes (P1) y por diversidad en el espacio de
  features (S9), con una fracción fija aleatoria para mantener estimadores insesgados (04 §5, PPI).
- **Por qué:** 95 positivos es poco para calibrar (P1) y para las colas `winners` / `intra`.
- **Coste:** CPU, minutos; el coste real es la anotación.

### 3.9 Después del clusterizador: demanda (no es un «paso faltante» del clasificador, pero el ganador lo necesita)
- Columna **«inventario privado»** (usuarios y unidades) en la exportación del tester y bonificación acotada en
  ranking-v2 **tras** confirmar con el dueño qué significa el campo (H-281; S35).
- Serie de stock por pasada → Δstock por concepto (S32). Tendencia de búsqueda para los ~200 primeros conceptos (S33, S34).
- Tasa de entrada de proveedores por concepto entre pasadas (S35).

---

## 4. Experimentos recomendados para esta noche

Recursos:
- **GPU:** RTX 4060 de 8 GB, un modelo a la vez; el vectorizador y el juez del orquestador tienen prioridad (D-186).
- **RAM:** 15.6 GB, con Docker reteniendo ≈ 12 GB tras los builds; los pasos pesados corren solos (H-279).
- **Verdad-terreno:** las 600 etiquetas CLAUDE de `b01`–`b02` (95 positivas; 429 con `ps2` en el build de pares actual,
  H-277/acuerdo) más el lote `b03` de `cv2.5` (300 pares, 104 positivos), importado a las 22:03. Con ≈ 200 positivos,
  E1–E3 ganan potencia: usar las 900 y separar `b03` como prueba cuando el diseño se haya fijado con `b01`–`b02`.
- **Rigor:** todo en ramas `exp/*` o en el scratchpad, con CV agrupada por componentes (como `calib_scorer_cv.py`) y sin
  escribir en builds publicados. Con 95 positivos, los intervalos son anchos: reportar Wilson y no adoptar por diferencias
  de 1–2 pares.

| # | experimento | recurso | tiempo realista | criterio de éxito | propuesta |
|---|---|---|---|---|---|
| E1 | **Fusión de evidencia:** matriz de votos (regla de `band_initial`/`reason`, logit de `ps2`, veredicto del juez en caché, guardas) para los pares de `cv2.5`; Dawid–Skene semi-supervisado y logística apilada con CV agrupada; calibración isotónica frente a temperatura en `gray` + `random` | CPU (≈ 2–3 GB) | 30 min de código + 10 min de cálculo | recobrado ≥ 35 % con precisión ≥ 95 % (Wilson inferior ≥ 85 %), o ECE < la de `ps2`, sin perder positivos en REJECT | P1 |
| E2 | **Hubness e IDF:** `r₁₀` visual y bge por producto desde `candidate_pairs` (`rank_* ≤ 10`), CSLS por par, k-ocurrencia, TF-IDF 3–5-gramas de `title_clean`, `title_core_freq`, `model_code_*`; reentrenar `ps2 + nuevas` en CV agrupada | CPU (≈ 6 GB en el pico; correr solo) | 1 h | AUC +0.02, o ≥ 5 de los 20 falsos ACCEPT por debajo de 0.5 sin bajar positivos | P2 |
| E3 | **Juez con logprobs + doble orden + calibración contextual:** 200 pares etiquetados (100 positivos + 100 negativos estratificados por cola y lote); `pj-v2` en (A,B) y (B,A); 10 pares sin contenido para el sesgo. Primero, 5 min para comprobar qué devuelven los logprobs con `format` (anexo §C) | GPU, qwen3:8b | 400 × 11.5 s ≈ 1 h 20 min + 10 min | AUC(P_SAME) > AUC(confianza verbalizada) + 0.05; consistencia bajo intercambio ≥ 90 %; ECE tras isotónica ≤ 0.10 | P3 |
| E4 | **Cross-encoder *zero-shot*:** `bge-reranker-v2-m3` (≈ 2.3 GB de descarga) en el venv de DropTools (torch CUDA) sobre título + 200 caracteres de las 600 etiquetas; medir el rendimiento en 10,000 pares GRAY para extrapolar a 842k | GPU sin Ollama cargado | 45–60 min | AUC ≥ la de `title_cos_bge` + 0.03 en pares sin visual; ≥ 300 pares/s para que valga en toda la zona gris | P5 |
| E5 | **Sensibilidad a π:** `score_winners_v2 --build cv2.5 --pair-scores-version ps2 --pi 0.44 --dry-run --json-out …` (y 0.60) | CPU (≈ 5.7 GB; correr solo) | 2 × 10 min | no hay umbral: informar cuántos candidatos y entregables sobreviven y cuántos del top-100 actual | P4 |
| E6 | **Actualizar H-280** al terminar la pasada (≈ 23:05) y tras cada pasada nueva: el script del anexo; si se lanza la segunda pasada desde 0, será la tercera ocasión (Chapman por pares y Chao para heterogeneidad) | CPU | 2 min | que N̂ siga estable (± 2 %); si con tres ocasiones el estimador de Chao para heterogeneidad (M_h) da bastante más, 243,000 era una cota inferior | P4 |
| E7 | **Columna de demanda:** unir `private_product_inventories` a los 100 entregables de la lista del tester de `cv2.5` (sin tocar la BD) y contar cuántos de los ≈ 600 entregables con inventario privado están en el top-500 | CPU | 10 min | informativo: el veredicto del tester sobre esos productos valida o no H-281 | §3.9 |

**Orden sugerido:**
1. Ahora, en CPU mientras el vectorizador usa la GPU: E6 (en cuanto acabe la pasada), E1, E7, E5, E2. E5 y E2 van uno
   detrás del otro, no a la vez (memoria).
2. En la primera ventana de GPU del orquestador: E3 dentro de su «benchmark del juez sobre las 600 etiquetas» (D-186 (2);
   mismo modelo y mismo `num_ctx`, sin recargas).
3. En la siguiente ventana sin Ollama: E4.

Total: ≈ 2.5 h de CPU y ≈ 2.5–3 h de GPU.

**Qué no hacer esta noche:**
- afinar SigLIP (P5 completo) y el clustering con restricciones (P6): necesitan antes P1 y P2;
- el juez de visión sobre toda la zona gris: con `pj-v1` no discriminó, H-097; si se prueba, solo sobre los 15 pares
  `VISUAL_TITLE` etiquetados y los 54 positivos GRAY, ≈ 20 min.

---

## 5. Lo que no se pudo verificar y los límites de esta revisión

- **Mercado Libre (S12):** solo el resumen de ZenML; el blog de Medium respondió 403. Las cifras (95 % / 50 %+ / <
  US$0.001) no están auditadas.
- **Papadakis et al. (S3):** que el *block processing* incluya el *meta-blocking* sale de mi lectura, no del texto
  completo.
- **Wang et al. (S22):** el orden «de más a menos probable» es mi lectura del resumen; el paper prueba un orden óptimo
  ideal que no revisé en detalle.
- **Rendimiento de `bge-reranker-v2-m3`** en la RTX 4060 y cliente de Google Trends: estimaciones, no mediciones.
- **Semántica de `private_product_inventories`** (H-281): inferida de la estructura del JSON; hay que confirmarla con el
  dueño o el tester.
- **Logprobs con `format`** (H-282): falta comprobar si son de antes o de después de la máscara de la gramática.
- **H-280** supone población cerrada y probabilidad de aparición igual para todos. Con heterogeneidad, N̂ es una **cota
  inferior**; el acuerdo entre cinco estimadores no la descarta, porque todos comparten el supuesto.
- **Autoría:** en la bibliografía, Kadavath et al. (2022) va abreviado (36 autores). Las páginas que no confirmé se
  omiten en lugar de inventarlas.
- **Sin literatura académica específica** de selección de productos en *dropshipping* (§2.7): lo citado es economía de
  plataformas y *forecasting*, aplicado por analogía.

---

## 6. Registrado en la bitácora

- **Hallazgos:**
  - H-280: tamaño del catálogo y cuentas por captura–recaptura; una pasada cubre ≈ 63 %.
  - H-281: `private_product_inventories` como señal de demanda.
  - H-282: Ollama local devuelve logprobs.
- **Decisiones, todas propuestas:**
  - D-250: fusión de evidencia calibrada.
  - D-251: `psf-v2` con hubness e IDF.
  - D-252: el juez decide por logprobs calibrados y doble orden; la confianza verbalizada no veta.
  - D-253: cola del juez por valor de consulta y transitividad.
  - D-254: π medido en `score_winners_v2` y recorrido proveedor por proveedor.
  - D-255: identidad `sg-v2` con Fellegi–Sunter.
  - D-256: inventario privado en la lista del tester antes de usarlo en el ranking.

---

## Bibliografía

Formato APA 7. «Leído» indica qué parte de la fuente se consultó el 2026-09-25.

- BAAI. (2024). *bge-reranker-v2-m3* [Model card]. Hugging Face. https://huggingface.co/BAAI/bge-reranker-v2-m3 (leído: model card y documentación BGE).
- Chevalier, J., & Goolsbee, A. (2003). Measuring prices and price competition online: Amazon.com and BarnesandNoble.com. *Quantitative Marketing and Economics, 1*(2), 203–222. https://doi.org/10.1023/A:1024634613982 (leído: resumen).
- Choi, H., & Varian, H. (2012). Predicting the present with Google Trends. *Economic Record, 88*(s1), 2–9. https://doi.org/10.1111/j.1475-4932.2012.00809.x (leído: resumen).
- Cohen, W. W., Ravikumar, P., & Fienberg, S. E. (2003). A comparison of string distance metrics for name-matching tasks. En *Proceedings of the IJCAI-03 Workshop on Information Integration on the Web* (pp. 73–78). https://dl.acm.org/doi/10.5555/3104278.3104293 (leído: ficha y resumen).
- Conneau, A., Lample, G., Ranzato, M., Denoyer, L., & Jégou, H. (2018). Word translation without parallel data. En *International Conference on Learning Representations (ICLR 2018)*. https://arxiv.org/abs/1710.04087 (leído: PDF, §2.3).
- Dawid, A. P., & Skene, A. M. (1979). Maximum likelihood estimation of observer error-rates using the EM algorithm. *Journal of the Royal Statistical Society: Series C (Applied Statistics), 28*(1), 20–28. https://doi.org/10.2307/2346806 (leído: ficha y resumen).
- Fellegi, I. P., & Sunter, A. B. (1969). A theory for record linkage. *Journal of the American Statistical Association, 64*(328), 1183–1210. https://doi.org/10.1080/01621459.1969.10501049 (leído: ficha).
- García-Soriano, D., Kutzkov, K., Bonchi, F., & Tsourakakis, C. (2020). Query-efficient correlation clustering. En *Proceedings of The Web Conference 2020 (WWW '20)*. ACM. https://doi.org/10.1145/3366423.3380220 (leído: resumen del PDF, arXiv 2002.11557).
- Genossar, B., Gal, A., & Shraga, R. (2023). The Battleship approach to the low resource entity matching problem. *Proceedings of the ACM on Management of Data, 1*(4). https://doi.org/10.1145/3626711 (leído: resumen, arXiv 2311.15685).
- Google. (s. f.). *libphonenumber* [Software]. GitHub. https://github.com/google/libphonenumber (leído: README).
- Jégou, H., Douze, M., & Schmid, C. (2009). On the burstiness of visual elements. En *2009 IEEE Conference on Computer Vision and Pattern Recognition* (pp. 1169–1176). https://doi.org/10.1109/CVPR.2009.5206609 (leído: resumen).
- Kadavath, S., Conerly, T., Askell, A., et al. (2022). *Language models (mostly) know what they know* [Preprint]. arXiv. https://arxiv.org/abs/2207.05221 (leído: resumen; 36 autores, lista abreviada).
- Kamsteeg, I., Cardenas-Cartagena, J., van Beers, F., ten Holt, G., Tashu, T. M., & Valdenegro-Toro, M. (2025). Confidence calibration in large language model-based entity matching. En *Proceedings of the Workshop on Uncertainty-Aware NLP (UncertaiNLP 2025)*. ACL. https://aclanthology.org/2025.uncertainlp-main.12v1.pdf · https://arxiv.org/abs/2509.19557 (leído: HTML de arXiv v2).
- Katzir, L., Liberty, E., & Somekh, O. (2011). Estimating sizes of social networks via biased sampling. En *Proceedings of the 20th International Conference on World Wide Web (WWW '11)* (pp. 597–606). ACM. https://archives.iw3c2.org/www2011/proceedings/proceedings/p597.pdf (leído: PDF, §2–3).
- Linacre, R., Lindsay, S., Manassis, T., Slade, Z., Hepworth, T., Kennedy, R., & Bond, A. (2022). Splink: Free software for probabilistic record linkage at scale. *International Journal of Population Data Science, 7*(3). https://doi.org/10.23889/ijpds.v7i3.1794 (leído: resumen).
- McCallum, A., Nigam, K., & Ungar, L. H. (2000). Efficient clustering of high-dimensional data sets with application to reference matching. En *Proceedings of the Sixth ACM SIGKDD International Conference on Knowledge Discovery and Data Mining*. ACM. https://www.semanticscholar.org/paper/8856b09c032ed4f10ef8367a8f7088fbb891ec2b (leído: resumen).
- Mercado Libre Tech. (2025). *Tale of a prompt development* [Blog]. Medium. https://medium.com/mercadolibre-tech/tale-of-a-prompt-development-c133081bca1e (**secundaria**: no accesible, 403; cifras tomadas de ZenML LLMOps Database, https://www.zenml.io/llmops-database/multi-llm-orchestration-for-product-matching-at-scale).
- Moreira, G. de S. P., Osmulski, R., Xu, M., Ak, R., Schifferer, B., & Oldridge, E. (2024). *NV-Retriever: Improving text embedding models with effective hard-negative mining* [Preprint]. arXiv. https://arxiv.org/abs/2407.15831 (leído: HTML, métodos y resultados).
- Ollama. (2025). *v0.12.11 release notes* y *Generate a response* [Documentación de API]. https://newreleases.io/project/github/ollama/ollama/release/v0.12.11 · https://docs.ollama.com/api/generate (leído: notas; verificado localmente con la 0.34.4).
- Papadakis, G., Skoutas, D., Thanos, E., & Palpanas, T. (2020). Blocking and filtering techniques for entity resolution: A survey. *ACM Computing Surveys, 53*(2), Article 31. https://doi.org/10.1145/3377455 (leído: resumen, arXiv 1905.06167).
- Paulsen, D., Govind, Y., & Doan, A. (2023). Sparkly: A simple yet surprisingly strong TF/IDF blocker for entity matching. *Proceedings of the VLDB Endowment, 16*(6), 1507–1519. https://doi.org/10.14778/3583140.3583163 (leído: resumen e introducción del PDF).
- Primpeli, A., Peeters, R., & Bizer, C. (2019). The WDC training dataset and gold standard for large-scale product matching. En *Companion Proceedings of the 2019 World Wide Web Conference (WWW '19 Companion)*. ACM. https://doi.org/10.1145/3308560.3316609 (leído: resumen del PDF).
- Radovanović, M., Nanopoulos, A., & Ivanović, M. (2010). Hubs in space: Popular nearest neighbors in high-dimensional data. *Journal of Machine Learning Research, 11*, 2487–2531. https://jmlr.org/papers/v11/radovanovic10a.html (leído: resumen del PDF).
- Ratner, A., Bach, S. H., Ehrenberg, H., Fries, J., Wu, S., & Ré, C. (2017). Snorkel: Rapid training data creation with weak supervision. *Proceedings of the VLDB Endowment, 11*(3). https://doi.org/10.14778/3157794.3157797 (leído: resumen, arXiv 1711.10160).
- Skenderi, G., Joppi, C., Denitto, M., & Cristani, M. (2024). Well googled is half done: Multimodal forecasting of new fashion product sales with image-based Google Trends. *Journal of Forecasting*. https://doi.org/10.1002/for.3104 (leído: resumen, arXiv 2109.09824).
- Smith, C., Sesodia, M., Lindenberg, F., & Schroeder de Witt, C. (2026). *OpenSanctions Pairs: A large-scale dataset for pairwise entity matching* [Preprint, v2]. arXiv. https://arxiv.org/abs/2603.11051 (leído: HTML v2).
- van Zuylen, A., & Williamson, D. P. (2009). Deterministic pivoting algorithms for constrained ranking and clustering problems. *Mathematics of Operations Research, 34*(3). https://doi.org/10.1287/moor.1090.0385 (leído: resumen).
- Wang, J., Li, G., Kraska, T., Franklin, M. J., & Feng, J. (2013). Leveraging transitive relations for crowdsourced joins. En *Proceedings of the 2013 ACM SIGMOD International Conference on Management of Data* (pp. 229–240). https://doi.org/10.1145/2463676.2465280 (leído: resumen, arXiv 1408.6916).
- Wortsman, M., Ilharco, G., Kim, J. W., Li, M., Kornblith, S., Roelofs, R., Gontijo-Lopes, R., Hajishirzi, H., Farhadi, A., Namkoong, H., & Schmidt, L. (2022). Robust fine-tuning of zero-shot models. En *Proceedings of the IEEE/CVF Conference on Computer Vision and Pattern Recognition (CVPR 2022)*. https://openaccess.thecvf.com/content/CVPR2022/html/Wortsman_Robust_Fine-Tuning_of_Zero-Shot_Models_CVPR_2022_paper.html (leído: resumen, arXiv 2109.01903).
- Wu, R., Bendeck, A., Chu, X., & He, Y. (2023). Ground truth inference for weakly supervised entity matching. *Proceedings of the ACM on Management of Data, 1*(1). https://doi.org/10.1145/3588712 (leído: resumen, arXiv 2211.06975).
- Xiong, M., Hu, Z., Lu, X., Li, Y., Fu, J., He, J., & Hooi, B. (2024). Can LLMs express their uncertainty? An empirical evaluation of confidence elicitation in LLMs. En *International Conference on Learning Representations (ICLR 2024)*. https://openreview.net/forum?id=gjeQKFxFpZ (leído: resumen).
- Zadrozny, B., & Elkan, C. (2002). Transforming classifier scores into accurate multiclass probability estimates. En *Proceedings of the Eighth ACM SIGKDD International Conference on Knowledge Discovery and Data Mining (KDD '02)*. https://doi.org/10.1145/775047.775151 (leído: resumen).
- Zhao, Z., Wallace, E., Feng, S., Klein, D., & Singh, S. (2021). Calibrate before use: Improving few-shot performance of language models. En *Proceedings of the 38th International Conference on Machine Learning* (PMLR 139). https://proceedings.mlr.press/v139/zhao21c.html (leído: resumen).
- Zheng, L., Chiang, W.-L., Sheng, Y., Zhuang, S., Wu, Z., Zhuang, Y., Lin, Z., Li, Z., Li, D., Xing, E. P., Zhang, H., Gonzalez, J. E., & Stoica, I. (2023). Judging LLM-as-a-judge with MT-Bench and Chatbot Arena. En *Advances in Neural Information Processing Systems 36 (Datasets and Benchmarks Track)*. https://arxiv.org/abs/2306.05685 (leído: PDF, §3.3 y tabla 2).
- Zhu, F., & Liu, Q. (2018). Competing with complementors: An empirical look at Amazon.com. *Strategic Management Journal, 39*(10), 2618–2642. https://doi.org/10.1002/smj.2932 (leído: resumen).

Fuentes de revisiones anteriores reutilizadas aquí sin volver a leerlas: Chapman / Lincoln–Petersen, Good–Turing, Chao
(revisión 04); DoorDash «Retrieve, Match, Escalate» y Zhang et al. «Beyond Scale and Generation» (01 [17], [18]); TransClean
(01 [19]); B-cubed y la derivación CPM = *correlation clustering* (02).
