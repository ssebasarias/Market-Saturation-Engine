# 01 — Product matching / entity resolution: estado del arte y aplicación a nuestro pipeline

> **Fecha:** 2026-09-24 · **Alcance:** revisión de literatura y práctica (2018–2026) para decidir cuándo dos publicaciones de proveedores distintos en Dropi son el mismo producto físico. Stack local: SigLIP so400m, MiniLM-L12, pgvector, LightGBM, Ollama sobre RTX 4060 8 GB.
> **Método:** WebSearch, WebFetch, Firecrawl (writeups de Kaggle) y extracción de texto de PDFs de arXiv. Toda cita tiene una URL consultada o vista en resultados de búsqueda. Lo que no pude confirmar en la fuente primaria lleva la marca **(no verificado)**.

---

## 0. Diagnóstico previo: qué dice la literatura sobre el pipeline actual

Antes de las recomendaciones, tres hallazgos del código que ayudan a entender los "clusters malos" y los "ganadores falsos":

1. **Las etiquetas débiles son circulares.** `saturation_engine/services/dataset_builder.py` marca como positivo todo par con `visual_centroid ≥ 0.90 AND texto ≥ 0.85` y como negativo duro todo par con `visual_centroid ∈ [0.5, 0.75]`. Después entrena LightGBM con esas mismas features. El modelo solo puede reaprender los umbrales. Además, la zona 0.75–0.90, que es donde están los casos difíciles, no aparece en el entrenamiento, así que la probabilidad que da el Decider ahí no significa nada. El paper de DoorDash (2026) llega a una conclusión general parecida: "el techo de precisión de la cascada lo fijaron las etiquetas, no la arquitectura" [18].
2. **El árbitro LLM es demasiado débil para la tarea tal como está planteada.** `ollama_arbiter.py` usa por defecto `llama3.2` (3B), trabaja solo con texto y por pares, y el JSON pide `match` antes que `reasoning`, es decir, decide primero y justifica después. La instrucción además se contradice: exige "mismo SKU" y a la vez dice que "variantes muy cercanas cuentan como match". Como referencia, un 8B zero-shot por pares se queda en ~53 F1 en WDC Products [6]. Un 3B probablemente rinde menos (inferencia mía, **no verificado**).
3. **Connected components no tolera errores.** Una sola arista falsa une dos productos distintos. Ningún equipo del top de Shopee usó componentes conexos sin más: exigían aristas mutuas, cortaban puentes por *betweenness* o hacían clustering aglomerativo escalonado [23–27].

**Hipótesis clave sobre los "ganadores" (inferencia propia):** un ganador falso casi siempre es un producto **fragmentado**. Sus copias no se unieron y cada una aparece con 1–2 proveedores. Para detectar ganadores, el error caro es el **falso negativo** (matches no encontrados), no el falso positivo. Umbrales conservadores de precisión como p ≥ 0.85 fabrican ganadores.

---

## 1. Resumen ejecutivo: recomendaciones ordenadas por impacto/esfuerzo

1. **Verificar de forma dirigida cada cluster candidato a ganador** *(impacto muy alto / esfuerzo bajo)*. Se recuperan candidatos con alto recall (unión de top-k por imagen, top-k por texto, pHash y similitud léxica), se juzgan con un LLM/VLM y se recuentan proveedores. Como son pocos clusters, se puede usar el modelo más caro.
2. **Crear un gold set de 300–500 pares etiquetados a mano** *(muy alto / bajo)*. Se muestrean en todo el rango de similitud, con énfasis en 0.70–0.92, y se usan para medir cada cambio. Hay que dejar de etiquetar con umbrales sobre las mismas features que usa el modelo.
3. **Calcular pHash y dHash de todas las imágenes de la galería** *(alto / bajo)*. Una foto casi idéntica (Hamming ≤ ~6/64) compartida por proveedores distintos es un positivo casi seguro, porque suelen ser fotos reutilizadas de AliExpress/1688. En Shopee el hash venía incluso como columna, `image_phash` [22].
4. **Recuperar candidatos al estilo del 1.º puesto de Shopee** *(alto / medio)*. Hay que normalizar cada embedding antes de concatenar y hacer la unión de los matches solo-imagen, solo-texto y combinados, cada uno con su umbral. Encima van "min2" y *Neighborhood Blending* sobre los embeddings congelados [23].
5. **Sustituir connected components** *(alto / medio)*. La alternativa combina aristas mutuas, eliminación de puentes por betweenness y aglomerativo escalonado (0.8/0.7/0.3, como el 5.º puesto). Se completa con un chequeo de consistencia transitiva al estilo TransClean [24–27, 19].
6. **Rehacer el árbitro** *(alto / bajo)*. Usar `qwen3:8b`, extraer atributos antes de decidir (tipo, medidas, cantidad/piezas, material, color, compatibilidad) y darle reglas explícitas: el tipo y el tamaño deben coincidir, un atributo ausente no cuenta en contra y un bundle es otro producto. La respuesta final debe ser un sí/no forzado [5, 18].
7. **Pasar de pares a selección por lista** *(alto / medio)*. Se le da al LLM el ancla y hasta 8 candidatos ordenados por similitud, y se le pregunta cuáles son el mismo producto. En modelos de 7–8B, las estrategias "select/compare" superan a "match" por 15–30 F1 [14, 16].
8. **Añadir un VLM local** *(alto / medio)*: `qwen2.5vl:7b` (6.0 GB) o `qwen3-vl:8b` (6.1 GB). Haría de juez de imagen en la zona gris y en la verificación de ganadores, con consenso de dos modelos [18].
9. **Crear features de atributos variacionales** *(medio-alto / bajo)*. Con regex se extraen números y unidades (cm, ml, piezas, "4 en 1", "x2") y el color, se limpia el ruido SEO y se añaden features de conflicto numérico o de unidad. Es lo que separa variantes [31].
10. **Añadir features de grafo y densidad a LightGBM** *(medio / bajo)*: rango mutuo (qué puesto ocupa B en la lista de A y viceversa), media y desviación de las top-K similitudes de cada ítem como normalización local, y TF-IDF de n-gramas de caracteres [24, 25, 27].
11. **Calibrar sin etiquetas** *(medio / medio)*. Los pares del mismo proveedor dan la distribución nula y los pares con hash idéntico entre proveedores dan la positiva. Un GMM sobre el score, como en ZeroER, estima la precisión de cada umbral [21, 2].
12. **Destilar** *(alto / alto)*. Se etiquetan miles de pares con LLM+VLM por consenso y con eso se entrena un cross-encoder multilingüe o una proyección ligera sobre SigLIP. Las etiquetas pesan más que la arquitectura [18, 7].
13. **Comparar modelos de embedding en el gold set** *(medio / bajo)*. Para texto, probar `bge-m3` y `qwen3-embedding:0.6b` (ya están en local) contra MiniLM. Para imagen, SigLIP2 y Marqo-Ecommerce-L contra SigLIP. No hay que esperar saltos grandes [41, 42, 47].
14. **Re-rankear pares grises de imagen con keypoints locales (LightGlue)**, como hace PRISM *(bajo-medio / medio)*. Quitar el fondo no es prioritario porque la evidencia es mixta [48, 49].

---

## 2. Q1 — Estado del arte en product matching (2020–2026)

### 2.1 Benchmarks y matchers basados en PLM

- **WDC Products** (Peeters, Der y Bizer, EDBT 2024) [1] evalúa los matchers en tres dimensiones: la proporción de *corner cases*, la generalización a entidades **no vistas** y el tamaño del set de desarrollo. Su conclusión es que "todos los sistemas tienen dificultades con entidades no vistas" y que el aprendizaje contrastivo necesita menos datos que los cross-encoders. Nuestro caso cae en la peor celda: todas las entidades son nuevas y abundan los corner cases.
- **Ditto** (Li et al., PVLDB 2020) [8] trata el matching como clasificación de pares de secuencias con BERT/RoBERTa. Añade inyección de conocimiento de dominio (resaltar tokens clave), resumen de textos largos y *data augmentation*, y mejoró el SOTA de entonces hasta en 29 F1.
- **JointBERT** (Peeters y Bizer, PVLDB 2021) [3] combina el objetivo binario con la predicción del ID de entidad. Gana entre 1 y 5 F1 con productos *vistos*, pero **pierde con productos no vistos**, así que no sirve para nuestro caso.
- **SupCon para product matching** (Peeters y Bizer, WWW'22) [2] hace preentrenamiento contrastivo supervisado con *source-aware sampling* y alcanza 94.29 F1 en Abt-Buy y 79.28 en Amazon-Google. La hipótesis del muestreo está escrita tal cual: elimina el ruido de etiquetas entre fuentes "**siempre que las fuentes no contengan duplicados**". El preentrenamiento contrastivo *auto*supervisado **empeoró** los resultados por ruido de etiquetas.
- **HierGAT** (SIGMOD 2022) [10] aplica atención jerárquica sobre un grafo de tokens y atributos y reporta hasta +8.7 F1 sobre Ditto. **Sudowoodo** (ICDE 2023) [9] aprende representaciones contrastivas autosupervisadas sin etiquetas y luego las afina con pocas. **Unicorn** (SIGMOD 2023) [11] es un modelo multitarea con MoE y predicción zero-shot.
- **Beyond Scale and Generation** (Zhang et al., 2026) [17] analiza 1 215 fine-tunings con modelos Qwen3. Los cross-encoders **superan siempre** a los bi-encoders. Para bi-encoders, las variantes orientadas a *embedding* son mejor punto de partida. Los modelos generativos solo ganan cuando cambia la distribución, y según los autores "los modelos más grandes dependen más del aprendizaje por atajos".

### 2.2 LLMs: rendimiento de un 7–8B abierto

| Fuente | Modelo / estrategia | F1 en WDC Products |
|---|---|---|
| Peeters, Steiner y Bizer, EDBT 2025 [5] | GPT-4 zero-shot | 89.61 |
| ídem | GPT-4o / GPT-4o-mini | 87.64 / 81.15 |
| ídem | Llama-3.1-**70B** zero-shot | 83.67 |
| ídem | Mixtral-8x7B | 53.37 |
| Steiner, Peeters y Bizer, ICDEW 2025 [6] | **Llama-3.1-8B zero-shot** | **53.36** (Abt-Buy 56.57; Walmart-Amazon 42.04) |
| ídem | Llama-3.1-8B con fine-tuning (LoRA) | 69.19, y 74.37 eligiendo ejemplos por error |
| ídem | Llama-3.1-70B zero-shot (otro prompt) | 75.19 |

Lo que se puede aplicar de estos resultados:

- **Un 8B zero-shot por pares se acerca al azar informado en productos difíciles.** El fine-tuning le suma unos 16 F1 [6]. Con entidades no vistas, los PLMs caen entre 22 y 61 F1, mientras que los LLMs grandes aguantan mucho mejor [5].
- **No hay un prompt que gane siempre.** El formato forzado (sí/no) rinde más que la respuesta libre. Las demostraciones *relacionadas* ayudan a GPT-4 (en Amazon-Google con 10 ejemplos: 85.21 frente a 78.76 con ejemplos aleatorios). Los modelos abiertos, en cambio, rinden mejor con ejemplos aleatorios o elegidos a mano. Las reglas de matching le quitan 1–3 F1 a GPT-4 pero **le suman 3–17 F1 a Mixtral** [5]. Los modelos pequeños sí sacan partido de reglas explícitas.
- **Las explicaciones estructuradas mejoran el fine-tuning** en 3 de 4 modelos: atributos usados, su importancia y la similitud de cada valor. Las explicaciones textuales largas (~293 tokens) rinden peor que las cortas (~90) [6].
- **La estrategia pesa mucho.** ComEM (COLING 2025) [14] compara "match", "compare" y "select" y reporta estos F1 para modelos de 7–8B: Llama-3.1-8B 47.75 → 75.90 → 76.33; Qwen2-7B 62.11 → 78.34 → 74.93; Mistral-7B 45.91 → 54.82 → 73.80. Son promedios del paper que tomé del resumen de la tabla; **no revisé la tabla completa**. Elegir el match entre varios candidatos rinde mucho más que preguntar por un par aislado, aunque aparece un **sesgo de posición**. ComEM filtra con un modelo pequeño y luego selecciona entre el top-4 con uno más grande.
- **El razonamiento en varios pasos ayuda** (Bopardikar et al., 2025) [15]. Primero se identifican los tokens que coinciden y los que no, después los atributos que influyen y al final se decide. Mejora 3 de 4 datasets de productos (Amazon-Google pasa de 0.581 a 0.652) a cambio de 3–6× más tokens. Solo se probó con un GPT alojado.
- **Clustering en contexto** (LLM-CER, SIGMOD 2026) [16]. Se le pasa al LLM un *conjunto* de unos 9 registros que contiene unas 4 entidades, con los registros similares **en orden consecutivo**. Frente al enfoque por pares hace entre 12 y 108 veces menos llamadas y mejora la precisión (probado con GPT-4o-mini).
- **Hay alternativas pequeñas.** AnyMatch, un GPT-2 afinado, queda a 4.4 % de MatchGPT con GPT-4 con un coste 3 899× menor [12]. Jellyfish ajusta por instrucciones Mistral-7B, Llama-3-8B y un 13B para tareas de preparación de datos, incluido el EM, y dice ser competitivo con GPT-3.5/4 [13] **(no verificado en nuestro dominio)**. En "Using ChatGPT for EM", ChatGPT zero-shot llegó a 82.35 F1, lo mismo que un RoBERTa entrenado con 2 000 ejemplos [4].

### Aplicación a nuestro pipeline

- No usar el 8B zero-shot por pares como árbitro final. Conviene usarlo en modo *select*, con una lista ordenada de hasta 8 candidatos, y con **reglas explícitas**, que a los modelos abiertos les suben el F1.
- Plantear el prompt en dos pasos, o en uno con este orden de campos en el JSON: `{"atributos_A":{...},"atributos_B":{...},"coinciden":[...],"conflictos":[...],"decision":"si|no"}`. La `decision` va **al final**.
- Cambiar `llama3.2` por `qwen3:8b` y activar el *thinking* solo para verificar ganadores.
- A medio plazo, con unos 2–5 k pares etiquetados por consenso, afinar un **cross-encoder** multilingüe [17] o un LoRA sobre un Qwen3 pequeño [6, 7].

---

## 3. Q2 — Shopee Price Match Guarantee (Kaggle 2021)

**El problema** [22] es agrupar publicaciones de vendedores distintos que corresponden al mismo producto, usando imagen y título (en indonesio e inglés). Se evalúa con el **F1 medio por publicación**: cada fila predice su lista de matches, incluida ella misma. El test oculto tiene unas 70 000 publicaciones, los grupos tienen como máximo 50 y la columna `image_phash` viene dada. Es prácticamente nuestro problema.

**1.º puesto: "From Embeddings to Matches"** (harangdev y limerobot) [23].

Evolución en el leaderboard público:

| Paso | F1 |
|---|---|
| Solo imagen / solo texto | 0.70 / 0.64 |
| Concatenar y después normalizar | 0.724 |
| + min2 | 0.743 |
| Normalizar cada embedding y después concatenar | 0.753 |
| Unión de matches comb ∪ img ∪ txt + ajuste de umbrales | 0.776 |
| + INB | 0.784 |
| Final | 0.793 |

- **Modelos:** dos `eca_nfnet_l1` y cinco BERT (xlm-roberta, IndoBERT, mBERT) entrenados con **ArcFace**. El margen fue 0.8–1.0 en imagen y 0.6–0.8 en texto, subido de forma gradual. El modelo multimodal conjunto rindió siempre peor que las torres separadas, y la *triplet loss* nunca superó a ArcFace.
- **Unión de matches.** En palabras de los autores, se acepta lo que la imagen sugiere con fuerza, lo que el texto sugiere con fuerza y lo que ambos sugieren con fuerza moderada.
- **min2** garantiza al menos un match no trivial por ítem: el segundo vecino solo se descarta si su distancia supera un umbral alto.
- **INB (Iterative Neighborhood Blending)** deriva de QE/DBA. Se hace kNN con faiss (k = 51), se aplica un umbral y se recalcula `emb_i ← normalize(Σ sim_ij · emb_j)` sobre los vecinos, repitiendo 2–3 veces. Los umbrales en distancia coseno fueron `[[0 comb, 0.15 img, 0.15 txt], 0.16, 0.12]`, más bajos en cada iteración porque los clusters se van contrayendo.

**2.º puesto** (lyakaap y tkm2261) [24]. Trabaja en dos etapas:

1. **Similitudes:** NFNet y ViT entrenados con CurricularFace, varios BERT, TF-IDF y un modelo multimodal.
2. **Clasificador de pares:** LightGBM y GAT. Usa features de grafo (**media y desviación de las top-K similitudes**, normalizadas, y **PageRank**), la longitud del texto, Levenshtein y el tamaño de la imagen.

En el postproceso se quita de forma recursiva la arista con **mayor betweenness**, porque "los grupos deberían ser cliques y una arista sobrante hace de puente", y se **descartan las aristas no mutuas**. Para ensamblar, a cada modelo se le resta su umbral óptimo y se suman los resultados.

**3.º puesto** (btbpanda) [25]. Su *baseline*, **sin entrenar embeddings**, ya llegaba a **0.76+**. Usaba EfficientNet-B2, IndoBERT, LaBSE, varios TF-IDF y **CLIP**, con vecinos en radio fijo y un CatBoost de unas 500 features (distancias, **densidad alrededor de cada punto** y **rangos**). Al afinar los embeddings con triplet loss subió a 0.781. El paso final fue un **clustering aglomerativo sobre la probabilidad del GBM**, hasta alcanzar un tamaño medio de cluster objetivo, que lo llevó a 0.79.

**4.º puesto** (Watercooled) [26]. Promediaban, con pesos, los cosenos **al cuadrado** de imagen, BERT y TF-IDF (de caracteres y de palabras). En el postproceso usaban rank-2 mutuo, exigían "al menos un match salvo que el rank-2 sea muy bajo", aplicaban QE y volvían a emparejar los huérfanos. En validación, los falsos positivos **contaban doble**.

**5.º puesto** [27]. Usaron *weighted DBA* y un XGB con features de distancia y de **rango**. Terminaban con un **aglomerativo voraz**: con los pares ordenados por probabilidad, por encima de 0.8 se fusionan clusters, por encima de 0.7 un huérfano se une a un cluster y por encima de 0.3 se unen dos huérfanos.

**10.º puesto** [28]. El αQE con n = 2 fue "muy efectivo". En cambio, CLIP sin supervisión **no funcionó** como modelo principal.

**Tokens de tamaño, cantidad y color.** No encontré un tratamiento explícito en los writeups que leí. Quedaban cubiertos en parte por el TF-IDF de n-gramas de caracteres y por el meta-modelo **(no verificado para otras soluciones)**.

### Aplicación a nuestro pipeline (sin etiquetas, con SigLIP y MiniLM congelados)

1. Reemplazar `visual_centroid` como señal principal por la **unión de tres grafos kNN**: imagen (máximo por imagen), texto y combinado (normalizar y después concatenar), cada uno con su umbral. Es lo que más subió al 1.º puesto y no requiere entrenar.
2. **Adaptar min2.** En Dropi no está garantizado que cada producto tenga duplicado, así que el segundo vecino debe ser solo un *candidato* para el árbitro, nunca una aceptación automática.
3. **Aplicar Neighborhood Blending o αQE** sobre los embeddings congelados. Es barato, no necesita etiquetas y limpia los clusters. Hay que validarlo en el gold set.
4. **Añadir features de rango y densidad** a LightGBM: el rango de B para A y de A para B, si la relación es mutua y la media de las top-10 similitudes de cada ítem. Corrigen que en categorías densas (peluches, fundas) todo se parezca.
5. **Clusterizar con aristas mutuas, aglomerativo escalonado y corte de puentes** en lugar de connected components.
6. **Tener presente la lección del 3.º puesto:** embeddings congelados más un buen meta-modelo alcanzan ~96 % del mejor resultado, pero con etiquetas reales. Nuestro cuello de botella son las etiquetas (ver Q5).

---

## 4. Q3 — Industria: Amazon, Alibaba, Walmart, eBay, DoorDash, Mercado Libre

**Amazon**

- **MAPS** (Das et al., WACV 2022) [29] mide la similitud entre productos usando la **imagen como fuente principal**. El título guía la atención para ignorar el fondo. Consigue hasta +10 % de precisión, y una de sus motivaciones explícitas es evitar duplicados en el catálogo.
- **Bringing Multimodality to Amazon Visual Search** (Zhu et al., KDD 2024) [30] parte de que "el matching puro imagen-a-imagen sufre **falsos positivos por patrones visuales locales**". Lo corrigen con pérdidas de alineación entre imagen y título.
- **Contrastive Entity Linkage / VarSpot** (Embar et al., AKBC 2020) [31] sitúa en las **variaciones** el núcleo del problema: el mismo producto en otro tamaño o color. VarSpot extrae *sin supervisión* los atributos variacionales del texto no estructurado. Mejora hasta un 4 % de F1 en duplicados y hasta un 41 % en variaciones.
- **GNNs para clusters inconsistentes en ER incremental** (Barton, Neiman y Yuan, workshop de WWW 2021) [32] muestra que los errores del matcher por pares se propagan **transitivamente** al clustering. Plantea "¿hay que partir este cluster?" como un problema de clasificación de grafos.
- **AdaMEL** (PVLDB 2021) [33] hace linkage entre varias fuentes con atención por atributo y adapta el dominio a fuentes nuevas sin etiquetas (+8.21 % frente a los métodos supervisados).
- **Schema matching y detección de duplicados con LLMs** (workshop de KDD'25) [34] trabaja con duplicados de **atributos** (90.2 % F2), no de publicaciones.

**¿Qué paper de Amazon trata "mismo producto, distintos vendedores" y qué deja abierto?** Los más cercanos son MAPS [29] (duplicados en catálogo), CEL [31] (duplicados frente a variaciones) y el de clusters inconsistentes [32]. Según su resumen, este último **detecta** qué clusters son inconsistentes pero no dice cómo partirlos. Ese hueco lo cubren trabajos posteriores:

- el corte por betweenness del 2.º puesto de Shopee [24];
- **TransClean** (2025) [19], que elimina falsos positivos de forma iterativa midiendo la *consistencia transitiva* (+24.42 F1 de media en el escenario multi-fuente) con muy poco etiquetado;
- **Alper** (2026) [20], que integra matching y clustering en una propagación de etiquetas con llamadas selectivas al LLM.

La línea de MAPS y Visual Search sigue el mismo patrón: concluye que la imagen sola no basta, y CEL [31] y DoorDash [18] lo completan con atributos variacionales y verificación escalonada. *(Calificar de "incompleto" es mi interpretación del resumen; **no lo verifiqué en el texto completo**.)*

**Otros actores**

- **DoorDash, Retrieve, Match, Escalate** (2026) [18] es la referencia de producción más reciente y completa:
  - **Recuperación:** tres canales (ANN de texto, ANN de imagen y código de barras) fusionados con RRF, K = 20.
  - **Clasificación:** un **cross-encoder ModernBERT solo de texto** reparte los pares en tres bandas. En la ALTA (≥ 98 % de precisión) acepta automáticamente, en la BAJA rechaza y la MEDIA la escala.
  - **Escalado:** la banda media va a un **agente VLM** (Qwen3.6-35B-A3B) con búsqueda web.
  - **Etiquetas:** se generan por **consenso de dos VLMs**, conservando solo el 87 % de pares en que coinciden, y así obtienen 5.3 M pares.
  - **Reglas:** marca, tipo y tamaño deben coincidir; sub-marcas, ediciones y *bundles* cuentan como productos distintos; **un atributo ausente se trata como desconocido, nunca como evidencia en contra**.
  - **Límite:** en su dominio (productos de supermercado) el canal de imagen no aportó **ningún match que los otros canales no encontraran**. En dropshipping las fotos reutilizadas pesan mucho más, así que ese resultado no se puede extrapolar.
- **Alibaba, Same-Style Products Retrieval** (WWW 2023) [36] trata "productos iguales publicados por **proveedores** con imágenes y títulos distintos" en el B2B de 1688. Obtiene positivos de los logs de clics y usa una pérdida contrastiva conjunta de imagen, texto y combinado. Es el análogo más cercano a Dropi.
- **Walmart Labs** (Chaudhuri et al., IEEE BigData 2018) [37] detecta imágenes casi duplicadas combinando **pHash, dHash con bordes realzados e histograma HSV**. Lo justifican así: los embeddings de redes profundas "tienden a ser **ciegos a diferencias sutiles** entre dos imágenes del mismo objeto".
- **Otros trabajos industriales:**
  - **eBay** (Shah et al., NAACL 2018) [38]: fastText para clasificación extrema y una red siamesa BiLSTM.
  - **Tracz et al.** [39] (probablemente Allegro, **no verificado**): similarity learning con BERT y muestreo de negativos, en producción.
  - **Tóth et al. 2024** [35] (moda, varios vendedores): proyección contrastiva sobre encoders preentrenados que supera a CLIP; con un humano en el bucle alcanzan una precisión casi perfecta.
  - **Kulunk et al.** (IEEE BigData 2025) [40]: BERT de dominio más MAE reducidos a 128 dimensiones sobre Milvus, con macro-F1 de 0.90 sobre 200 M ítems.
- **Mercado Libre**: no encontré papers académicos sobre matching. Su práctica es obligar a usar un **catálogo con códigos universales (GTIN)** y "publicaciones con competencia" [61]. En Dropi no existe un código fiable de ese tipo.

### Aplicación a nuestro pipeline

- **Copiar la cascada de DoorDash a escala local:** recuperación multicanal (texto, imagen, pHash), un Decider con **tres bandas calibradas** y un juez LLM/VLM **solo para la banda media**.
- **Añadir atributos variacionales al estilo VarSpot.** Se minan sin supervisión los tokens que diferencian pares casi idénticos (números, colores, "pro/max/mini", "x2", "4 en 1") y se usan como features de conflicto.
- **Comprobar la consistencia de cada cluster** antes de contar proveedores, con una versión ligera de TransClean o de la GNN.

---

## 5. Q4 — Embeddings visión-lenguaje, hashing y galerías

- **SigLIP es una buena base.** En un benchmark de 6 datasets de e-commerce (Adevinta, 2025) [47], SigLIP fue el mejor modelo texto-imagen en 5 de ellos. DINOv2 quedó por debajo en la mayoría, y ajustar solo una capa final (*top-tuning*) sobre los embeddings congelados añadió ~5 %.
- **ILIAS** (CVPR 2025) [46] mide recuperación a nivel de *instancia* con 100 M distractores. En general los VLM como SigLIP superan a DINOv2 (31.3 frente a 15.3 mAP@1k con adaptación lineal; la cifra sale del resumen de búsqueda y **no la verifiqué en el PDF**). DINOv2 gana en algunas categorías, y el re-ranking con descriptores locales sigue siendo clave cuando el fondo está muy recargado.
- **La ventaja de DINOv2 en su propio paper** [45] es real pero de otro dominio: en *landmarks* saca 52.3 en Oxford-Hard frente a 19.7 de OpenCLIP.
- **SigLIP 2** [41] supera a SigLIP en todas las escalas y es multilingüe, lo que ayuda con texto en español en modo cross-modal.
- **Marqo-Ecommerce** [42] se basa en SigLIP y tiene licencia Apache 2.0, en dos tamaños: B (203 M parámetros, 768 dimensiones) y L (652 M, 1024 dimensiones). Mejora el MRR un 17.6 % frente a ViT-SO400M-SigLIP, pero **en búsqueda texto→imagen**. No publica resultados imagen→imagen ni de detección de duplicados. **GCL** [43] (contrastivo ponderado por ranking, con el dataset Marqo-GS-10M) y **FashionCLIP** [44] también están pensados para *búsqueda*, no para identificar instancias.
- **El hashing perceptual** es una señal barata y de alta precisión para fotos re-subidas [37, 22]. Tiene dos límites: pHash no distingue colores (por eso Walmart añade el histograma HSV) y falla con rotaciones o collages.
- **Quitar el fondo tiene evidencia mixta.** En el reto eBay eProduct, V2L (1.º puesto, 2022) [48] observó que **quitar el fondo empeoraba los resultados** porque "elimina información discriminativa"; en su caso tampoco funcionaron QE ni αQE. En cambio, PRISM (2025) [49] recupera el top-35 con SigLIP, segmenta con YOLO-E y compara con keypoints locales (**LightGlue**), y gana +4.21 % en top-1.
- **Galerías multi-imagen:** la práctica estándar es fusionar con el máximo elemento a elemento [50]. Nuestro `visual_max_per_image_cosine` ya cubre esa idea.

### Aplicación a nuestro pipeline

- **Mantener SigLIP** y evaluar SigLIP2-so400m y Marqo-Ecommerce-L **solo** en el gold set (ambos caben en 8 GB). DINOv2 puede servir como feature *complementaria*, no como sustituto.
- **Añadir pHash y dHash por imagen** con `imagehash` y guardarlos en la BD, con las features `n_pares_hash_iguales` y `min_hamming`. Un hash coincidente entre proveedores distintos cuenta como **positivo casi seguro para entrenar**. La excepción son los banners y las fotos genéricas: hay que filtrar los hashes que aparecen en más de N productos.
- **Enriquecer las features de galería:** número de pares de imágenes con coseno > 0.95, *mutual best match* entre galerías y máximo calculado sin las imágenes "genéricas" (las que tienen muchísimos vecinos en todo el catálogo, como tablas de tallas o banners de envío).
- **Reservar LightGlue y la segmentación** para pares grises de imagen o para verificar ganadores, no para el batch global.

---

## 6. Q5 — Supervisión débil y calibración sin etiquetas

- **ZeroER** (SIGMOD 2020) [21] parte de que los vectores de similitud de matches y de no-matches siguen distribuciones distintas. Un **GMM generativo** las separa sin etiquetas y se acerca a los métodos supervisados. **Splink** [53] aplica la misma idea con Fellegi-Sunter y EM.
- **Negativos casi seguros:** pares del mismo proveedor, bajo la hipótesis de que "las fuentes no contienen duplicados" [2]. En Dropi esa hipótesis **no se cumple del todo**: un proveedor publica variantes de color o vuelve a publicar el mismo producto. Hay que filtrar los pares del mismo proveedor con hash idéntico o coseno > 0.97.
- **Positivos casi seguros:** hash de imagen idéntico entre proveedores distintos, SKU con formato de EAN y título normalizado idéntico que *no sea genérico*.
- **LLM o VLM como etiquetador.** Steiner y Bizer (2026) [7] entrenan con etiquetas generadas por máquina y quedan a 1.78 F1 de los mismos modelos entrenados con etiquetas humanas. Lo que más ayudó en productos fue una pasada de **re-etiquetado con revisión de evidencia**. Aun así, con entidades no vistas (WDC), el LLM usado directamente supera a los modelos entrenados con sus etiquetas por ~15 F1. DoorDash [18] usa **consenso de dos VLMs** y trata el desacuerdo como señal de dificultad.
- **Modelos disponibles en Ollama:** `qwen2.5vl:7b` (6.0 GB) y `qwen3-vl:8b` (6.1 GB) caben en la 4060. `qwen3-vl:4b` (3.3 GB) puede servir de segundo votante barato [60].

### Aplicación: calibrar umbrales sin etiquetas (propuesta propia)

1. **Construir dos distribuciones de referencia.** La **nula** es el coseno de cada producto a su vecino más cercano *del mismo proveedor*, quitando los casi-duplicados por hash. La **positiva** son los pares entre proveedores con el mismo pHash.
2. **Ajustar un GMM de dos componentes** al score del Decider (o a cada similitud) sobre todos los pares candidatos, anclando cada componente con una de esas distribuciones. Así se estiman la precisión y el recall de cada umbral.
3. **Muestrear de forma estratificada por tramos de score** de 0.05, con 30 pares por tramo. Etiquetarlos por consenso entre `qwen3:8b` (texto con atributos) y `qwen2.5vl:7b` (imágenes), y revisar a mano los desacuerdos y un 10 % de los acuerdos. De ahí salen el gold set y un silver set.
4. **Reentrenar el Decider con ese set** y eliminar las etiquetas `weak_sim` y `neg_hard`, que se definían con umbrales sobre sus propias features.
5. **Elegir los umbrales según el objetivo:** una banda de auto-aceptación con precisión estimada ≥ 97 % y una banda de verificación amplia. Para los ganadores, optimizar el recall.

---

## 7. Q6 — Herramientas open-source y encaje con Django + pgvector

| Herramienta | Qué aporta | Encaje |
|---|---|---|
| **Splink** [53] | Fellegi-Sunter con EM sin etiquetas, sobre DuckDB, con gráficos de diagnóstico | Sirve para *calibrar* la combinación de comparaciones discretas (título, precio, peso, hash). No parece manejar embeddings de forma nativa **(no verificado)**. Puede actuar como segunda opinión barata. |
| **dedupe** [54] | Active learning por consola y clustering jerárquico | Útil para montar el gold set rápido. Está pensado para datos tabulares. |
| **Zingg** [55] | Active learning sobre Spark | Sobredimensionado para 10⁴–10⁵ filas. No lo recomiendo. |
| **pyJedAI** [56] | Pipeline completo de ER: embeddings, FAISS y varios algoritmos de *entity clustering* | Bueno para **probar offline** alternativas a connected components. |
| **sentence-transformers** [57] | `paraphrase_mining`, `community_detection` y entrenamiento de CrossEncoder | Base para el cross-encoder destilado de la recomendación 12. |
| **faiss** [59] | kNN exacto o aproximado en CPU y GPU | Con 10⁴–10⁵ ítems, un kNN **exacto** en batch (numpy o faiss `IndexFlatIP`) tarda segundos y evita la pérdida de recall de HNSW en el clustering. |
| **pgvector ≥ 0.8** [58] | HNSW con *iterative index scans* (filtros sin "overfiltering") y `halfvec` | Mantenerlo para consultas online, por ejemplo "vecinos de X excluyendo a su proveedor". El clustering global conviene hacerlo en batch, fuera de la BD. |

---

## 8. Riesgos y notas de verificación

- Las cifras de ComEM por modelo [14] y las de ILIAS (31.3/15.3) [46] vienen de resúmenes; **no las verifiqué** en las tablas completas.
- **No verifiqué** las afiliaciones de Tóth et al. [35] (¿Zalando?), Tracz et al. [39] (¿Allegro?) ni Kulunk et al. [40].
- Llama-3.1-70B da 83.67 en [5] y 75.19 en [6] sobre WDC Products; la diferencia se debe a que usan prompts distintos.
- Que los ganadores falsos se deban a fragmentación es un **razonamiento propio**. Para comprobarlo, hay que medir cuántos ganadores actuales tienen un vecino de otro proveedor con coseno > 0.85 que no se fusionó.

---

## 9. Bibliografía

| # | Título | Autores | Año / Venue | URL |
|---|---|---|---|---|
| 1 | WDC Products: A Multi-Dimensional Entity Matching Benchmark | Peeters, Der, Bizer | EDBT 2024 | https://arxiv.org/abs/2301.09521 |
| 2 | Supervised Contrastive Learning for Product Matching | Peeters, Bizer | WWW'22 Companion | https://arxiv.org/abs/2202.02098 |
| 3 | Dual-Objective Fine-Tuning of BERT for Entity Matching (JointBERT) | Peeters, Bizer | PVLDB 2021 | https://dl.acm.org/doi/10.14778/3467861.3467878 |
| 4 | Using ChatGPT for Entity Matching | Peeters, Bizer | ADBIS 2023 | https://arxiv.org/abs/2305.03423 |
| 5 | Entity Matching using Large Language Models | Peeters, Steiner, Bizer | EDBT 2025 | https://arxiv.org/abs/2310.11244 |
| 6 | Fine-tuning Large Language Models for Entity Matching | Steiner, Peeters, Bizer | ICDE Workshops 2025 | https://arxiv.org/abs/2409.08185 |
| 7 | Labeling Training Data for Entity Matching Using Large Language Models | Steiner, Bizer | arXiv 2026 | https://arxiv.org/html/2606.28823 |
| 8 | Deep Entity Matching with Pre-Trained Language Models (Ditto) | Li, Li, Suhara, Doan, Tan | PVLDB 2020 | https://arxiv.org/abs/2004.00584 |
| 9 | Sudowoodo: Contrastive Self-supervised Learning for Multi-purpose Data Integration and Preparation | Wang et al. (Megagon) | ICDE 2023 | https://arxiv.org/abs/2207.04122 |
| 10 | Entity Resolution with Hierarchical Graph Attention Networks (HierGAT) | Yao, Gu, Cong, Jin, Lv | SIGMOD 2022 | https://dl.acm.org/doi/10.1145/3514221.3517872 |
| 11 | Unicorn: A Unified Multi-tasking Model for Supporting Matching Tasks in Data Integration | Tu, Fan, Tang, Wang, Li, Du et al. | SIGMOD 2023 | https://dl.acm.org/doi/abs/10.1145/3588938 |
| 12 | AnyMatch – Efficient Zero-Shot Entity Matching with a Small Language Model | Zhang, Groth, Calixto, Schelter | arXiv 2024 | https://arxiv.org/abs/2409.04073 |
| 13 | Jellyfish: A Large Language Model for Data Preprocessing | Zhang et al. | EMNLP 2024 | https://arxiv.org/abs/2312.01678 |
| 14 | Match, Compare, or Select? An Investigation of Large Language Models for Entity Matching | Wang et al. | COLING 2025 | https://arxiv.org/abs/2405.16884 |
| 15 | Structured Multi-Step Reasoning for Entity Matching Using Large Language Model | Bopardikar, Wang, Zou | arXiv 2025 | https://arxiv.org/abs/2511.22832 |
| 16 | In-context Clustering-based Entity Resolution with Large Language Models: A Design Space Exploration | Fu, Tang, Khan, Mehrotra, Ke, Gao | SIGMOD 2026 | https://arxiv.org/abs/2506.02509 |
| 17 | Beyond Scale and Generation: Understanding Language Model-based Entity Matching | Zhang, Li, Calixto, Groth, Schelter | arXiv 2026 | https://arxiv.org/abs/2607.24688 |
| 18 | Retrieve, Match, Escalate: Accurate and Scalable Product Linking with VLM-Distilled Cross-Encoders and Agentic VLMs | Wang, Xu, Thete et al. (DoorDash) | arXiv 2026 | https://arxiv.org/abs/2608.25037 |
| 19 | TransClean: Finding False Positives in Multi-Source Entity Matching under Real-World Conditions via Transitive Consistency | de Meer Pardo, Hadji Misheva, Braschler, Stockinger | arXiv 2025 | https://arxiv.org/abs/2506.04006 |
| 20 | Adaptive Graph Refinement and Label Propagation with LLMs for Cost-Effective Entity Resolution (Alper) | Wang, Yang, Zheng, Ke | arXiv 2026 | https://arxiv.org/abs/2605.25814 |
| 21 | ZeroER: Entity Resolution using Zero Labeled Examples | Wu, Chaba, Sawlani, Chu, Thirumuruganathan | SIGMOD 2020 | https://arxiv.org/abs/1908.06049 |
| 22 | Shopee – Price Match Guarantee (competición: datos y evaluación) | Shopee / Kaggle | 2021 | https://www.kaggle.com/competitions/shopee-product-matching/data |
| 23 | 1st Place Solution – From Embeddings to Matches | harangdev (YoonSoo), limerobot | Kaggle 2021 | https://www.kaggle.com/competitions/shopee-product-matching/writeups/upstage-making-ai-beneficial-1st-place-solution-fr |
| 24 | 2nd place solution (matching prediction by GAT & LGB) | lyakaap, tkm2261 | Kaggle 2021 | https://www.kaggle.com/competitions/shopee-product-matching/writeups/lyaka-tkm-2nd-place-solution-matching-prediction-b |
| 25 | 3rd Place Solution (Triplet loss, Boosting, Clustering) | btbpanda | Kaggle 2021 | https://www.kaggle.com/competitions/shopee-product-matching/writeups/btbpanda-3rd-place-solution-triplet-loss-boosting- |
| 26 | 4th Place Solution | Singer, Pfeiffer, Henkel | Kaggle 2021 | https://www.kaggle.com/competitions/shopee-product-matching/writeups/watercooled-4th-place-solution |
| 27 | 5th Place Solution | Erdem, tereka, allvor | Kaggle 2021 | https://www.kaggle.com/competitions/shopee-product-matching/writeups/tereka-ahmet-alvor-5th-place-solution |
| 28 | Public 16th / Private 10th solution | shimacos | Kaggle 2021 | https://www.kaggle.com/competitions/shopee-product-matching/writeups/shimacos-public-16th-private-10th-solution |
| 29 | MAPS: Multimodal Attention for Product Similarity | Das, Joshi, Yenigalla, Agrwal (Amazon) | WACV 2022 | https://www.amazon.science/publications/maps-multimodal-attention-for-product-similarity |
| 30 | Bringing Multimodality to Amazon Visual Search System | Zhu, Huang, Ding et al. (Amazon) | KDD 2024 | https://arxiv.org/abs/2412.13364 |
| 31 | Contrastive Entity Linkage: Mining Variational Attributes from Large Catalogs for Entity Linkage | Embar, Sisman, Wei, Dong, Faloutsos, Getoor | AKBC 2020 | https://www.akbc.ws/2020/papers/fR44nF03Rb |
| 32 | Graph Neural Networks for Inconsistent Cluster Detection in Incremental Entity Resolution | Barton, Neiman, Yuan (Amazon) | WWW 2021 Workshop | https://www.amazon.science/publications/graph-neural-networks-for-inconsistent-cluster-detection-in-incremental-entity-resolution |
| 33 | Deep Transfer Learning for Multi-source Entity Linkage via Domain Adaptation (AdaMEL) | Jin, Sisman et al. (Amazon) | PVLDB 2021 | https://arxiv.org/abs/2110.14509 |
| 34 | Effective product schema matching and duplicate detection with large language models | Amazon | KDD'25 LLM4ECommerce | https://www.amazon.science/publications/effective-product-schema-matching-and-duplicate-detection-with-large-language-models |
| 35 | End-to-end multi-modal product matching in fashion e-commerce | Tóth, Wilson, Tsoukara, Moreu, Masalovich, Roemheld | arXiv 2024 | https://arxiv.org/abs/2403.11593 |
| 36 | Unified Vision-Language Representation Modeling for E-Commerce Same-Style Products Retrieval | Chen, Jin, Wang, Gao, Jiang, Ning (Alibaba) | WWW 2023 Industry | https://arxiv.org/abs/2302.05093 |
| 37 | A Smart System for Selection of Optimal Product Images in E-Commerce | Chaudhuri et al. (Walmart Labs) | IEEE BigData 2018 | https://arxiv.org/abs/1811.07996 |
| 38 | Neural Network based Extreme Classification and Similarity Models for Product Matching | Shah, Kopru, Ruvini (eBay) | NAACL 2018 Industry | https://aclanthology.org/N18-3002/ |
| 39 | BERT-based similarity learning for product matching | Tracz, Wójcik, Jasinska-Kobus, Belluzzo, Mroczkowski, Gawlik | EcomNLP 2020 | https://aclanthology.org/2020.ecomnlp-1.7/ |
| 40 | Optimizing Product Deduplication in E-Commerce with Multimodal Embeddings | Kulunk, Taskin, Eseoglu, Sahin | IEEE BigData 2025 | https://arxiv.org/abs/2509.15858 |
| 41 | SigLIP 2: Multilingual Vision-Language Encoders with Improved Semantic Understanding, Localization, and Dense Features | Tschannen et al. (Google DeepMind) | arXiv 2025 | https://arxiv.org/abs/2502.14786 |
| 42 | Marqo Ecommerce Embedding Models (model card y blog) | Marqo | 2024 | https://huggingface.co/Marqo/marqo-ecommerce-embeddings-L · https://www.marqo.ai/blog/introducing-marqos-ecommerce-embedding-models |
| 43 | Generalized Contrastive Learning for Multi-Modal Retrieval and Ranking | Zhu et al. (Marqo) | WWW 2025 Companion | https://arxiv.org/abs/2404.08535 |
| 44 | Contrastive language and vision learning of general fashion concepts (FashionCLIP) | Chia, Attanasio, Bianchi et al. | Scientific Reports 2022 | https://www.nature.com/articles/s41598-022-23052-9 |
| 45 | DINOv2: Learning Robust Visual Features without Supervision | Oquab et al. (Meta) | arXiv 2023 | https://arxiv.org/abs/2304.07193 |
| 46 | ILIAS: Instance-Level Image retrieval At Scale | Kordopatis-Zilos, Stojnić, Manko, …, Chum, Tolias | CVPR 2025 | https://arxiv.org/abs/2502.11748 |
| 47 | Benchmarking Image Embeddings for E-Commerce: Evaluating Off-the Shelf Foundation Models, Fine-Tuning Strategies and Practical Trade-offs | Czerwinska, Bircanoglu, Chamoux (Adevinta) | arXiv 2025 | https://arxiv.org/abs/2504.07567 |
| 48 | V²L: Leveraging Vision and Vision-language Models into Large-scale Product Retrieval | Wang, Sun, Yang, Yang | CVPR FGVC9 2022 | https://arxiv.org/abs/2207.12994 |
| 49 | PRISM: Product Retrieval In Shopping Carts using Hybrid Matching | Kabadayi, Chen, Velipasalar | arXiv 2025 | https://arxiv.org/abs/2509.14985 |
| 50 | Multi-View Product Image Search Using Deep ConvNets Representations | (autores no verificados) | arXiv 2016 | https://arxiv.org/abs/1608.03462 |
| 51 | Qwen3 Embedding: Advancing Text Embedding and Reranking Through Foundation Models | Zhang, Li, Long et al. | arXiv 2025 | https://arxiv.org/abs/2506.05176 |
| 52 | M3-Embedding (BGE-M3) | Chen, Xiao, Zhang, Luo, Lian, Liu | arXiv 2024 | https://arxiv.org/abs/2402.03216 |
| 53 | Splink | UK Ministry of Justice | software | https://moj-analytical-services.github.io/splink/index.html |
| 54 | dedupe | dedupe.io | software | https://github.com/dedupeio/dedupe |
| 55 | Zingg | Zingg.AI | software | https://github.com/zinggAI/zingg |
| 56 | pyJedAI: A Library with Resolution-Related Structures and Procedures for Products | Nikoletos, Papadakis, Koubarakis | INFORMS JoC / software | https://github.com/AI-team-UoA/pyJedAI |
| 57 | sentence-transformers: Paraphrase Mining | UKP / Hugging Face | docs | https://www.sbert.net/examples/sentence_transformer/applications/paraphrase-mining/README.html |
| 58 | pgvector 0.8.0 released | pgvector | 2024 | https://www.postgresql.org/about/news/pgvector-080-released-2952 |
| 59 | faiss | Meta AI | software | https://github.com/facebookresearch/faiss |
| 60 | Ollama library: qwen2.5vl / qwen3-vl | Ollama | 2025–2026 | https://ollama.com/library/qwen2.5vl · https://ollama.com/library/qwen3-vl |
| 61 | Everything you need to know about product's universal codes / Listings with competition | Mercado Libre | docs | https://sellers.mercadolibre.com/learning-center/news/everything-you-need-to-know-about-product-s-universal-codes |
| 62 | Cost-Aware Evaluation of Large Language Models for Ambiguous Product Entity Matching | Lin | Zenodo 2026 | https://zenodo.org/records/20089436 |
