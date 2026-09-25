# 03 · Clasificación y entendimiento del concepto de producto

> **Alcance.** Revisión de literatura y práctica (2018–2026) más mediciones propias en el hardware del proyecto, para rediseñar la etapa *classifier*: asignar a cada aviso de Dropi un **concepto** que capture *qué es* el producto y *para qué sirve*. Así, un peluche térmico para cólicos no se mezcla con un oso teddy de juguete ni con un peluche para perro, mientras que osos, conejos y jirafas de peluche vendidos como la misma línea sí se agrupan.
>
> **Método.** Búsqueda web y lectura de papers y documentación (las cifras vienen de las páginas leídas; lo que no pude confirmar va marcado como **no verificado**). Además hice **experimentos locales** el 2026‑09‑24 en la máquina objetivo: RTX 4060 **Laptop** de 8 GB, Ollama 0.34.4 y unos 2 GB de VRAM ocupados por apps de escritorio. Las mediciones son indicativas porque usan muestras pequeñas (n = 5–10).
>
> **Estado de la base de datos al momento de la consulta:** 25.958 productos en `products`, **0** con `taxonomy_concept`.

---

## Resumen ejecutivo (recomendaciones ordenadas)

1. **Primero hay que arreglar la tubería, no cambiar de modelo.** En la prueba local, los cuatro modelos instalados (llama3.2 3B, gemma3:4b, llama3.1:8b y qwen3:8b) devolvieron **JSON válido en 5 de 5 casos** usando `format` con JSON Schema. Leyendo el código aparecen tres causas probables del 0/3000, todas **no verificadas**:
   - `TaxonomistAI._ensure_base_url()` guarda `None` **para siempre** si Ollama no respondió en el primer intento.
   - El timeout es de 30 s, pero solo la carga en frío de qwen3:8b tardó 28 s.
   - El prompt está en inglés, pide un `concept_name` libre y no trae enum ni ejemplos.
2. **Pasar de "clasificar el título" a "extraer una ficha de concepto".** El LLM llena un JSON `{tipo_producto, funcion_principal, dominio_uso (enum), usuario_objetivo (enum), mecanismo_diferencial, ejes_variante, valores_variante, concepto}`. La **función** va en campos propios y las **variantes** se aíslan para que no partan el concepto (base: AutoKnow, COSMO/FolkScope, VARM, schema.org `variesBy`).
3. **Modelo por defecto: `qwen3:8b` con `think:false`, temperatura 0, JSON Schema y 4–6 ejemplos en español.** Fue el único que resolvió bien los 5 casos de prueba (función y fusión de variantes). gemma3:4b es 1,6× más rápido, pero **no fusionó variantes** ("oso de peluche" frente a "peluche de jirafa").
4. **Canonizar las cadenas de concepto después de extraerlas.** Se embeben los `concepto` únicos (bge-m3) y se agrupan por aglomeración *dentro de cada `dominio_uso`*. La etiqueta canónica es la cadena más frecuente del grupo y la clave estable es `dominio_uso|concepto_canónico`. Hace falta porque el LLM genera sinónimos: "juguete de peluche para perro" y "peluche de juguete para perro".
5. **Mapear conceptos (no avisos) a la Google Product Taxonomy en español** con recuperación top‑10 más elección del LLM restringida por un *enum dinámico*. La GPT es‑ES tiene 5.595 nodos y ya separa función: `1259 Juegos y juguetes > … > Animales de peluche`, `6205 Salud y belleza > … > Terapias de frío y calor > Bolsas de calor` y `5010 … > Productos para perros > Juguetes para perros`. La evidencia a favor de RAG sobre taxonomía viene de Cheng et al. 2024, Luedecke et al. 2025 y la charla de GetYourGuide.
6. **Clasificación plana, no nivel por nivel.** Con LLM, el prompting jerárquico propaga errores (GPT‑4: 0,91 plano frente a 0,70 jerárquico en Icecat). En el Rakuten Data Challenge, el SVM plano (0,837) también superó al top‑down (0,817).
7. **Los ejemplos few‑shot son lo que más mueve la calidad.** Llama‑2‑70B pasó de 0,37 wF1 (zero‑shot) a 0,96 (few‑shot) en Icecat. Conviene elegir los ejemplos por kNN entre semillas validadas (Liu et al. 2022).
8. **La imagen sirve para el *tipo* (bolso frente a peluche) y para títulos crípticos, no para la *función*.** Un peluche térmico y un oso teddy se ven iguales. Usar un VLM pequeño como **generador de descripciones condicionadas al título** (patrón CASLIE) solo cuando el extractor marque `requiere_mas_contexto`.
9. **SigLIP zero‑shot solo como señal auxiliar.** El checkpoint actual (`siglip-so400m-patch14-384`, SigLIP v1) tiene una torre de texto centrada en inglés, así que los prompts deben ir en inglés, con ensamble de plantillas. Es útil para separar tipos visuales; es débil en retail de grano fino (Tur et al. 2024).
10. **Propagar etiquetas con cuidado.** Solo desde semillas etiquetadas por el LLM y solo cuando coinciden el kNN de texto *y* el de imagen. El consenso visual actual (1 vecino con sim > 0,88) puede propagar "peluche de juguete" a un peluche térmico.
11. **Reducir el trabajo antes de paralelizar.** Normalizar títulos, deduplicar y clasificar un representante por grupo. Con la configuración actual del servidor, 10 peticiones concurrentes rindieron **igual** que en serie (1.140 ítems/h con qwen3:8b).
12. **Presupuesto nocturno (medido):** qwen3:8b ≈ 1.140 ítems/h, gemma3:4b ≈ 1.800/h y llama3.2 ≈ 2.400/h. Los 26k productos actuales tardan ~23 h con qwen3:8b sin deduplicar. Un JSON más corto (~45 tokens) debería reducir el tiempo a la mitad, porque domina la generación (~30 tok/s).
13. **La confianza verbalizada no sirve.** qwen3 respondió "alta" en 8 de 8 títulos difíciles, incluidos 4 errores. Medir en su lugar el acuerdo entre dos modelos, la autoconsistencia y una revisión humana estratificada (~385 casos dan ±5 % con 95 % de confianza).
14. **Para descubrir conceptos nuevos:** usar el flujo de TnT‑LLM o "clustering como clasificación", con agrupamiento de embeddings y nombrado por LLM solo por grupo. bge-m3 embebe unos 72 títulos/s en local, lo que da ~12 min para 50k.
15. **A escala de 50k:** destilar las etiquetas del LLM en un clasificador ligero sobre embeddings (TnT‑LLM; Edwards & Camacho‑Collados 2024) y reservar el LLM para los casos inciertos. Es la misma lógica de enrutamiento por umbral de Cheng et al., que envía al LLM solo el 20 % del tráfico.

---

## 1. Categorización de productos con LLM/VLM

### Hallazgos

- **Referencias clásicas.**
  - *Rakuten Data Challenge (SIGIR eCom 2018)*: 800k títulos, 3.008 hojas, profundidad media 4. El mejor sistema logró 0,8513 wF1 con un ensamble de LSTM. Un SVM lineal plano llegó a 0,8366 y el top‑down a 0,8173 (Lin, Das & Datta 2018).
  - *MeLi Data Challenge 2019*: títulos en español y portugués, 1.588 categorías, métrica de *balanced accuracy*. El ganador obtuvo 0,917 en el leaderboard público con FastText entrenado en el propio corpus y modelos separados por idioma. Una referencia ULMFiT rondó 0,87.
  - Conclusión práctica: con millones de etiquetas, un modelo supervisado barato sobre títulos es muy fuerte. Nosotros **no tenemos etiquetas**.
- **LLM con aprendizaje en contexto.**
  - Gholamian et al. (EMNLP 2024, workshop CustomNLP4U) muestran que los LLM con ICL superan a los supervisados en datos limpios y son "significativamente más robustos" ante títulos abreviados o truncados.
  - Su tabla (reproducida en Luedecke et al. 2025) da para Llama‑2‑70B en Icecat: zero‑shot plano 0,37 wF1, jerárquico 0,39 y **few‑shot 0,96**. GPT‑4: plano 0,91, jerárquico 0,70 y few‑shot 0,99.
  - Mensaje: el modo jerárquico nivel por nivel **propaga errores** y los ejemplos son decisivos.
- **Recuperación de candidatos y LLM que elige.**
  - *Dual‑Expert* (Cheng et al., Amazon, 2024): un experto afinado propone **K = 10** categorías y Mixtral (temperatura 0) elige. El F1 macro sube de 0,782 (XLM‑R) a 0,925.
  - En el mismo trabajo, los nombres de categoría ambiguos ("accessory") inducen errores. Las descripciones de categoría **generadas por el propio LLM** suman +3–4 %.
  - Enrutar al LLM solo el 20 % incierto reduce el tráfico un 80 %.
  - Luedecke et al. (tesis Nova SBE, 2025) usan Mistral‑7B con RAG híbrido (grafo más vectores más reranker) y obtienen hF 0,915. Supera al ajuste fino (0,874) y al prompting multietapa sin recuperación (0,763) en WDC‑222.
  - GetYourGuide (PyData Berlin 2025) describe el mismo patrón en producción: embeddings para podar más de 1.000 categorías, LLM con salida JSON y procesamiento por lotes.
  - Shopify/MLPerf v6.0: título, descripción e imagen, y el VLM elige la categoría de un **conjunto dinámico de candidatas** con salida JSON. La referencia es hF1 ≈ 0,79 con Qwen3‑VL‑235B.
- **Coherencia jerárquica.** Chen et al. (COLING 2025) incrustan la taxonomía para evitar predicciones inconsistentes entre niveles.
- **Precisión esperable de modelos abiertos de 3B–8B.** **No encontré un benchmark público** de modelos de 3B–8B clasificando productos en español contra GPT/GPC. Las cifras disponibles son de 7B–70B, en inglés y con RAG o ajuste fino. Nuestras mediciones propias están en §5–6.
- **GS1 GPC** tiene cuatro niveles (Segmento > Familia > Clase > *Brick*). Está orientada a datos maestros de bienes de consumo y encaja peor con dropshipping que la GPT.

### Aplicación a nuestro pipeline

- Usar la **GPT es‑ES** (5.595 nodos, 21 raíces, profundidad ≤ 7, versión 2021‑09‑21) como vocabulario **de salida secundario**, no como lo único que debe producir el LLM.
- Recuperar el top‑10 por embedding de la ruta completa y dejar que el LLM elija con un `enum` que se genera para cada petición. Así la salida siempre es un ID válido.
- Hacerlo **por concepto canónico** (cientos), no por aviso (decenas de miles).
- Clasificación plana sobre candidatas. Nada de prompting nivel por nivel.

---

## 2. Clasificación multimodal (imagen + título)

### Hallazgos

- **VLM que caben en 8 GB (tamaños de la biblioteca de Ollama):**

  | Modelo | Tamaño | Notas verificadas |
  |---|---|---|
  | qwen2.5vl:3b / 7b | 3,2 / 6,0 GB | 7B: MMBench 82,6, MMMU 58,6, DocVQA 95,7; 28×28 px por token visual, rango configurable |
  | qwen3-vl:2b / 4b / 8b | 1,9 / 3,3 / 6,1 GB | Encoder basado en SigLIP‑2; 256K de contexto |
  | gemma3:4b | 3,3 GB | SigLIP 400M, 896×896 → **256 tokens fijos**; MMMU 48,8, DocVQA 75,8 |
  | gemma3:12b | 8,1 GB | **No cabe** en 8 GB sin descargar capas a CPU |
  | minicpm-v:8b (2.6) | 5,5 GB | SigLIP‑400M + Qwen2‑7B; OpenCompass 65,2 |
  | moondream:1.8b | 1,7 GB | 2K de contexto; su página advierte que le cuestan las instrucciones complejas |

  No encontré SmolVLM ni Florence‑2 en la biblioteca oficial de Ollama (**no verificado**). Florence‑2 es un modelo de tareas (descripción de imágenes, detección) y no uno conversacional.
- **Medición local** (descripción de 2 imágenes a 768 px):
  - **gemma3:4b**: 0,9–2,4 s por imagen, ~52 tok/s.
  - **qwen2.5vl:7b**: 50–58 s por imagen (~2 tok/s). La GPU tenía 7.746 de 8.188 MiB ocupados, ~2 GB de ellos por apps de escritorio. **No es concluyente**: repetir con la VRAM libre o probar qwen2.5vl:3b o qwen3‑vl:4b.
  - Calidad: en "MALETA TEDDY BEAR SPRAYGROUND PELUCHE", qwen2.5vl detectó "bolso/maleta" y gemma3:4b solo vio "ositos de peluche de colección".
- **Descripciones antes que píxeles.** *CASLIE* (Ling et al., IJCNLP‑AACL 2025):
  - Un VLM genera una **descripción condicionada al contexto** (el título).
  - Un comité de LLM pequeños (Llama‑3.2‑3B, Llama‑3.1‑8B, Mistral‑7B y otros) decide si la descripción aporta algo.
  - El texto resultante alimenta a un LLM de texto.
  - Resultado: +4,1 % frente a "usar siempre la imagen" y +4,9 % frente a solo texto.
- **SigLIP zero‑shot.**
  - Imagen y texto comparten espacio, así que se pueden embeber descripciones de concepto con la **torre de texto del mismo checkpoint** y clasificar por coseno.
  - El paper de SigLIP 2 distingue SigLIP (inglés) de mSigLIP (multilingüe). SigLIP 2 entrena con 90 % de pares en inglés y 10 % en otros idiomas, usa el tokenizador de Gemma, pasa el texto a minúsculas y limita a 64 tokens.
  - Consecuencia: con nuestro checkpoint v1, los prompts deben ir **en inglés** y con `padding="max_length"` (64).
  - El ensamble de plantillas es la práctica estándar de CLIP (Radford et al. 2021). Las cifras de +3,5 a 5 puntos en ImageNet vienen de fuentes secundarias (**no verificadas en el PDF**).
  - Las descripciones generadas por LLM (*CuPL*, Pratt et al. ICCV 2023) suman más de 1 punto.
  - En retail de grano fino, CLIP zero‑shot es "insatisfactorio" y combinar CLIP con DINOv2 o usar prototipos few‑shot lo supera (Tur et al. 2024).
  - Marqo‑Ecommerce‑L (652M parámetros) mejora +17,6 % MRR frente a ViT‑SO400M‑SigLIP en recuperación de producto.
- **Fusión y kNN.**
  - Gross et al. (IEEE BigData 2025): la fusión tardía con CLIP y un MLP da hF1 98,59 % en moda; la fusión temprana generaliza mejor entre plataformas.
  - Propagación de etiquetas: Zhu & Ghahramani 2002; Zhou et al. 2004; Iscen et al. CVPR 2019.

### Aplicación a nuestro pipeline

- **La función casi nunca se ve en la imagen.** SigLIP sirve para el *tipo* ("bag", "plush toy", "power drill", "phone case") y como verificador de contradicciones, no para decidir el concepto.
- **Zero‑shot SigLIP** como característica auxiliar:
  - Un prompt en inglés por *tipo* canónico con 3–5 plantillas ("a product photo of a {x}", "a {x} sold online").
  - Promediar los embeddings de texto, normalizar y aplicar coseno contra la imagen principal.
  - Si el tipo visual no coincide con `tipo_producto` del LLM, marcar el aviso para revisión.
- **VLM solo bajo demanda** para títulos crípticos ("JUANITA", "Dúo perfecto", "H-A SPRAY") o cuando `requiere_mas_contexto = true`. Usar gemma3:4b o qwen2.5vl:3b a ≤ 768 px con un prompt condicionado al título, y pasar la descripción al extractor de texto.
- **Propagación kNN desde semillas** sobre una similitud combinada: α·cos(bge‑m3 del título + descripción) + (1−α)·cos(SigLIP). Solo propagar si ambas modalidades superan el umbral y las semillas vecinas concuerdan. El consenso visual actual debe **exigir acuerdo textual**.

---

## 3. "Concepto" frente a "categoría"

### Hallazgos

- **Conceptos orientados a necesidades.** AliCoCo (Alibaba, SIGMOD 2020) introduce nodos de "concepto e‑commerce" como "Outdoor Barbecue" o "Keep Warm for Kids". Son puentes entre necesidades de usuario y productos, distintos de la categoría.
- **Relaciones de función.**
  - COSMO (Amazon, SIGMOD 2024) parte de *usedFor, capableOf, isA* y las refina en `used_for_function`, `used_for_event` y `used_for_audience`.
  - Filtra lo que genera el LLM con un clasificador de plausibilidad y tipicidad entrenado con 30k anotaciones.
  - Reporta +60 % en relevancia de búsqueda (F1 macro) y +0,7 % en ventas en un A/B.
  - FolkScope (ACL Findings 2023) sigue el mismo patrón: el LLM genera intenciones y luego vienen la anotación, el minado y la conceptualización.
- **Tipo de producto como nodo central.** AutoKnow (Amazon, KDD 2020) construye la ontología alrededor de **tipos de producto** (más de 11K) y descubre sinónimos y atributos de forma automática.
- **Extracción y normalización de atributos.**
  - OpenTag (KDD 2018): BiLSTM‑CRF con aprendizaje activo; F 83 % con 150 ejemplos.
  - MAVE (WSDM 2022): extracción de atributos desde varias fuentes.
  - Brinkmann, Baumann & Bizer (ADBIS 2024): GPT‑4 llega a F1 91 % en extracción y normaliza bien. Solo evaluaron modelos propietarios.
  - Sabeh et al. 2024: con LLaMA y Mistral, un enfoque en **dos pasos** mejora el zero‑shot.
- **Variantes.**
  - VARM (Herrero‑Vidal et al., Amazon 2024) detecta pares de variantes y usa un LLM con RAG para separar **atributos de variación** de **atributos comunes**.
  - schema.org `ProductGroup` modela esto con `variesBy`, `hasVariant` y `productGroupID`.

### Propuesta de esquema y canonización

**Definición operativa.** Dos avisos comparten concepto si coinciden en `dominio_uso`, `tipo_producto` normalizado y `funcion_principal`/`mecanismo_diferencial`. Los `valores_variante` (color, talla, tamaño, personaje o forma, sabor, pack, modelo compatible) **no** cuentan.

Pipeline:
1. **Extraer** la ficha JSON (§5) por aviso único o por representante de grupo.
2. **Normalizar las cadenas:** minúsculas, sin tildes, lematización ligera y eliminación de números y medidas.
3. **Embeber** `concepto` junto con `funcion_principal` usando bge‑m3, o qwen3‑embedding con una instrucción en inglés (qwen3‑embedding reporta +1–5 % al usar instrucción).
4. **Agrupar por aglomeración** con enlace promedio y umbral de coseno ajustable, **particionado por `dominio_uso`**. Con eso "peluche térmico" (salud) nunca se fusiona con "peluche de juguete" (juguetes).
5. **Etiqueta canónica** = la cadena más frecuente del grupo. En la zona gris, un LLM decide "¿mismo producto para el mismo uso?" con salida booleana.
6. Persistir `concept_alias → concept_id` para que la clave sea **estable** entre corridas: los alias nuevos se asignan por vecino más cercano antes de crear conceptos nuevos.

Viswanathan et al. (TACL 2024) muestran que concatenar al embedding del documento el embedding de *keyphrases generadas por un LLM* mejora el agrupamiento: +3,3 F1 en canonicalización de entidades (OPIEC59k). Además es unas 19 veces más barato que pedir restricciones por pares.

---

## 4. Inducción de taxonomía y descubrimiento de conceptos

### Hallazgos

- **TnT‑LLM** (Microsoft, KDD 2024) trabaja en dos fases:
  1. El LLM genera y refina una taxonomía iterando sobre minilotes de resúmenes.
  2. El LLM etiqueta muestras para entrenar clasificadores ligeros que luego sirven a escala.
- ***Text Clustering as Classification with LLMs*** (Huang & He, SIGIR‑AP 2025): el LLM propone etiquetas, **fusiona las semánticamente equivalentes** (paso clave para la granularidad) y luego clasifica. Iguala o supera al clustering por embeddings.
- **Otros trabajos.**
  - ClusterLLM (EMNLP 2023) usa tripletas del LLM para decidir la granularidad.
  - Chain‑of‑Layer (CIKM 2024) induce la taxonomía capa por capa con un filtro anti‑alucinación.
  - BERTopic permite nombrar temas con un LLM vía Ollama (API compatible con OpenAI) y 4 documentos representativos por tema por defecto.
- **Destilación.** Edwards & Camacho‑Collados (LREC‑COLING 2024): un modelo pequeño ajustado sigue superando al ICL de modelos grandes en clasificación de texto. Esto respalda la fase 2 de TnT‑LLM.

### Viabilidad para 3k–50k títulos en español

- **Embeddings (medido):** bge‑m3 ~72 títulos/s y qwen3‑embedding:0.6b ~47 títulos/s. 50k títulos toman ~12–18 min.
- **Agrupamiento:** UMAP + HDBSCAN o aglomeración sobre 50k×1024 es factible en CPU. El tiempo no está medido: estimo minutos.
- **Nombrado:** una llamada por grupo (cientos) tarda unos minutos.
- **Recomendación:** agrupar las **fichas de concepto**, no los títulos crudos. Así el agrupamiento hereda la separación por función.
- Los grupos sin correspondencia en el vocabulario existente se proponen como conceptos nuevos, con nombre del LLM y validación humana rápida.

---

## 5. Prompting para modelos locales pequeños

### Evidencia

- **Salidas estructuradas.** Ollama acepta un JSON Schema en `format` desde diciembre de 2024 y recomienda temperatura 0 y pedir JSON también en el prompt.
- **Efecto del formato en la calidad.**
  - Tam et al. (2024) reportan que las restricciones de formato degradan el razonamiento. Según resúmenes secundarios, pueden *mejorar* la clasificación.
  - La réplica de .txt muestra que, con prompts equivalentes, generar con estructura rinde igual o mejor (Llama‑3‑8B: 77 % estructurado, 73 % JSON sin restricción, 68 % lenguaje natural). Recomiendan poner los campos de razonamiento **antes** de la respuesta.
  - JSONSchemaBench (Geng et al. 2025) muestra que la cobertura de esquemas varía entre motores de decodificación restringida, llama.cpp incluido. Conviene un esquema **plano**, con `enum` y sin restricciones exóticas.
- **Truncado silencioso.** Si el prompt excede `num_ctx`, Ollama **recorta el inicio** y solo lo avisa en el log del servidor (issue #8099: 3.858 → 2.048 tokens). Hoy el valor por defecto es 4K con menos de 24 GB de VRAM. Hay que fijar `num_ctx` y registrar `prompt_eval_count`.
- **Modo de razonamiento.** qwen3 es un modelo con razonamiento; se desactiva con `think: false`.
- **Ejemplos.** Los ejemplos elegidos por kNN superan a los aleatorios (Liu et al. 2022).
- **Lotes y consistencia.**
  - *Batch prompting* (Cheng et al. 2023) reduce costo hasta 5× con 6 ítems por prompt, pero el rendimiento depende del tamaño del lote y de la complejidad.
  - Autoconsistencia: Wang et al. 2023.
  - Savage et al. (JAMIA 2024): la **consistencia entre muestras** es el mejor indicador de incertidumbre, y la confianza verbalizada es sobreconfiada.
  - Gilardi et al. (PNAS 2023): el acuerdo entre anotaciones del LLM supera al de trabajadores de crowdsourcing.

### Experimento local (5 títulos; mismo prompt y esquema de abajo; 4 ejemplos)

| Modelo | JSON OK | Térmico → salud | Oso = jirafa (misma línea) | Perro → mascotas | Generación | s/ítem |
|---|---|---|---|---|---|---|
| llama3.2 3B | 5/5 | ✗ (hogar) | ✓ | ✓ | ~67 tok/s | ~1,5 |
| gemma3:4b | 5/5 | ✓ | ✗ ("oso de peluche" frente a "peluche de jirafa") | ✓ | ~50 tok/s | ~2,0 |
| llama3.1:8b | 5/5 | ✓ | ✗ ("oso teddy de juguete") | ✓ | ~32 tok/s | ~2,9 |
| **qwen3:8b** (sin razonamiento) | 5/5 | ✓ | ✓ ("peluche de juguete") | ✓ | ~30 tok/s | ~3,1 |

Con 8 títulos reales difíciles de la base de datos, qwen3:8b **falló el dominio en 4**:
- "maleta teddy" y "máscara Halloween" salieron como mascotas;
- "bolso peluche" y "ramo de peluche" salieron como belleza.

Además marcó **todo** con confianza "alta". Qué aprendimos:
- El `enum` debe cubrir los dominios reales del catálogo, que incluye fiestas y disfraces, bolsos, joyería, adultos y "no es producto" (fletes).
- Los ejemplos no deben inclinar hacia un dominio.
- La confianza hay que medirla por acuerdo entre modelos o muestras, no pedirla al modelo.

### Prompt y esquema propuestos

**Reglas del prompt:**
- La parte estática (sistema y ejemplos) va **primero y sin cambios** entre peticiones, para aprovechar la caché de prefijo. En la medición, los ~800 tokens de prompt se evaluaron en décimas de segundo.
- Lo variable va al final.
- Opciones: `temperature: 0`, `num_ctx: 4096`, `num_predict: 200` y `think: false` para qwen3.

```text
[system]
Eres un catalogador de productos de e-commerce latinoamericano. Identifica el CONCEPTO del aviso:
QUÉ ES y PARA QUÉ SIRVE.
Reglas:
1. La FUNCIÓN separa conceptos: peluche térmico para cólicos (salud) ≠ peluche de juguete (juguetes)
   ≠ juguete de peluche para perro (mascotas).
2. Las VARIANTES no separan conceptos: color, talla, tamaño, personaje/forma (oso, conejo, jirafa),
   sabor/aroma, pack/cantidad, modelo compatible → van en valores_variante.
3. tipo_producto: sustantivo genérico en singular, en español, sin marca.
4. concepto: tipo_producto + el calificador funcional MÍNIMO; minúsculas; sin marca, medidas ni variantes.
5. Si el título no permite saber qué es o para qué sirve, requiere_mas_contexto=true. No inventes.
Responde solo con el JSON pedido.

[user/assistant × 6 ejemplos fijos + 2 ejemplos por kNN desde semillas validadas]
Ejemplos fijos que cubren los contrastes clave: almohadilla térmica eléctrica (salud) · conejo de peluche 40cm
(juguetes) · juguete de peluche con chillón para perro (mascotas) · camiseta básica negra talla M (ropa) ·
mochila con forma de oso de peluche (bolsos) · "JUANITA" (requiere_mas_contexto=true)

[user]
Título: {titulo}
Categorías marketplace: {categorias_dropi}
Descripción (300 caracteres): {descripcion_recortada}
Descripción visual (opcional): {caption_vlm}
```

```json
{
  "type": "object",
  "properties": {
    "evidencia": {"type": "string", "description": "palabras del aviso que indican uso/función (≤15 palabras)"},
    "tipo_producto": {"type": "string"},
    "funcion_principal": {"type": "string"},
    "dominio_uso": {"type": "string", "enum": [
      "juguetes_y_juegos", "salud_y_bienestar", "mascotas", "hogar_y_cocina", "herramientas_y_bricolaje",
      "belleza_y_cuidado_personal", "ropa_y_calzado", "bolsos_y_accesorios", "joyeria_y_bisuteria",
      "electronica_y_accesorios_celular", "deporte_y_aire_libre", "bebes_y_maternidad", "automotriz_y_motos",
      "oficina_y_papeleria", "fiestas_disfraces_y_regalos", "adultos", "alimentos_y_suplementos",
      "no_es_producto", "otro"]},
    "usuario_objetivo": {"type": "string", "enum": ["ninos", "bebes", "adultos", "mujeres", "hombres", "mascotas", "general"]},
    "mecanismo_diferencial": {"type": ["string", "null"]},
    "ejes_variante": {"type": "array", "items": {"type": "string", "enum": [
      "color", "talla", "tamano", "personaje_o_forma", "sabor_o_aroma", "cantidad_o_pack",
      "modelo_compatible", "material", "ninguno"]}},
    "valores_variante": {"type": "string"},
    "concepto": {"type": "string"},
    "requiere_mas_contexto": {"type": "boolean"}
  },
  "required": ["evidencia", "tipo_producto", "funcion_principal", "dominio_uso", "usuario_objetivo",
               "mecanismo_diferencial", "ejes_variante", "valores_variante", "concepto", "requiere_mas_contexto"]
}
```

**Fallos y reintentos:**
- Si el JSON no se puede parsear o un `enum` falla, reintentar una vez con la misma entrada.
- Si vuelve a fallar, pasar a `llama3.1:8b` y registrar el caso.
- Nunca guardar "UNKNOWN" sin la causa (`timeout`, `unreachable`, `parse`, `ambiguous`).
- Volver a resolver la URL de Ollama en cada fallo de conexión.
- Timeout de ≥ 120 s para la primera llamada, o precalentar el modelo con `keep_alive`.

### Medir calidad sin etiquetas

1. **Acuerdo entre modelos:** qwen3:8b frente a llama3.1:8b en ~300 avisos, con κ de Cohen sobre `dominio_uso` y sobre el concepto canónico.
2. **Autoconsistencia:** 3 muestras a temperatura 0,7 en una submuestra; el porcentaje de la moda sirve como confianza.
3. **Revisión humana estratificada** por dominio y por nivel de acuerdo. Con ~385 casos, el error del porcentaje de aciertos queda en ±5 % (95 %).
4. **Métricas de agrupamiento** sobre pares etiquetados:
   - "fusión indebida": pares de distinta función dentro del mismo concepto;
   - "partición indebida": variantes de la misma línea en conceptos distintos.

---

## 6. Rendimiento en RTX 4060 8 GB

- **Referencias publicadas** (RTX 4060 de escritorio, Ollama 0.5.11, Q4): llama3.1 8B 41,7 tok/s, qwen2.5 7B 42,2 tok/s y un modelo de 13B apenas 8 tok/s por falta de VRAM (DatabaseMart).
- **Nuestra medición en la versión Laptop:** ~30–32 tok/s en 8B, ~50 tok/s en gemma3:4b y ~67 tok/s en llama3.2 3B.
- **Concurrencia:**
  - `OLLAMA_NUM_PARALLEL` tiene valor por defecto 1 según la FAQ, y la memoria escala con NUM_PARALLEL × contexto.
  - En nuestra medición, 10 peticiones concurrentes rindieron **lo mismo** que en serie (1.150 frente a 1.140 ítems/h).
  - Una prueba de terceros en M1 midió 1,8× de rendimiento agregado con NUM_PARALLEL = 4 (**no verificado en este hardware**).
  - Si se prueba, usar `OLLAMA_KV_CACHE_TYPE=q8_0` para compensar la memoria del KV.

**Presupuesto (secuencial, ~90 tokens de salida por ítem):**

| Productos | qwen3:8b (1.140/h) | gemma3:4b (1.800/h) | llama3.2 (2.400/h) |
|---|---|---|---|
| 3.000 | 2,6 h | 1,7 h | 1,3 h |
| 26.000 (base actual) | 22,8 h | 14,4 h | 10,8 h |
| 50.000 | 43,9 h | 27,8 h | 20,8 h |

**Cómo recortar el tiempo:**
- Deduplicar títulos normalizados y clasificar un representante por grupo. El catálogo trae variantes como avisos separados (por ejemplo "JOGGER NIÑOS NEGRO 2/4/12…").
- Acortar el JSON.
- Enrutar solo lo incierto al LLM y destilar el resto (§4).
- El *batch prompting* aporta poco aquí: el prompt ya sale casi gratis gracias a la caché de prefijo, y el costo dominante es la generación.
- Los VLM solo bajo demanda (gemma3:4b ≈ 1–2,5 s por imagen).

---

## Bibliografía

| Título | Autores | Año | URL |
|---|---|---|---|
| Overview of the SIGIR 2018 eCom Rakuten Data Challenge | Y.-C. Lin, P. Das, A. Datta | 2018 | https://sigir-ecom.github.io/ecom18DCPapers/ecom18DC_paper_13.pdf |
| MeLi Data Challenge 2019 – 1st place solution | E. Garcia | 2019 | https://github.com/eduagarcia/meli-challenge-2019 |
| MeLi Data Challenge 2019 (1.588 categorías) | M. Lacosta | 2019 | https://github.com/mlacosta/MeLi-Data-Challenge-2019 |
| LLM-Based Robust Product Classification in Commerce and Compliance | S. Gholamian et al. | 2024 | https://arxiv.org/abs/2408.05874 |
| E-Commerce Product Categorization with LLM-based Dual-Expert Classification Paradigm | Z. Cheng et al. | 2024 | https://aclanthology.org/2024.customnlp4u-1.22/ |
| Enhancing Product Categorization with LLMs (tesis) | L. Luedecke et al. | 2025 | https://run.unl.pt/bitstream/10362/181471/1/Master_Thesis_FALL25_58411.pdf |
| Leveraging Taxonomy and LLMs for Improved Multimodal Hierarchical Classification | S. Chen et al. | 2025 | https://arxiv.org/abs/2501.06827 |
| Cross-Platform E-Commerce Product Categorization and Recategorization | L. Gross et al. | 2025 | https://arxiv.org/abs/2508.20013 |
| From Manual to LLMs: Scaling Product Categorization | G. Casolla, A. Grüne | 2025 | https://cfp.pydata.org/berlin2025/talk/3LDDAB/ |
| Qwen3-VL for MLPerf Inference v6.0 (Shopify Product Catalog) | MLCommons | 2026 | https://mlcommons.org/2026/02/vlm-inference-shopify/ |
| Campaign-2-PT-RAG: LLM-Guided Semantic Product Type Attribution | Y. Che et al. | 2026 | https://arxiv.org/abs/2602.10577 |
| Google Product Taxonomy (es-ES) | Google | 2021 | https://www.google.com/basepages/producttype/taxonomy-with-ids.es-ES.txt |
| How GPC works | GS1 | — | https://www.gs1.org/standards/gpc/how-gpc-works |
| Qwen2.5-VL Technical Report | Qwen Team | 2025 | https://arxiv.org/abs/2502.13923 |
| Qwen3-VL Technical Report | Qwen Team | 2025 | https://arxiv.org/abs/2511.21631 |
| Gemma 3 Technical Report | Gemma Team | 2025 | https://arxiv.org/abs/2503.19786 |
| Biblioteca Ollama: qwen2.5vl, qwen3-vl, gemma3, minicpm-v, moondream | Ollama | 2025–26 | https://ollama.com/library/qwen2.5vl |
| Captions Speak Louder than Images (CASLIE) | X. Ling et al. | 2025 | https://arxiv.org/abs/2410.17337 |
| SigLIP 2: Multilingual Vision-Language Encoders | M. Tschannen et al. | 2025 | https://arxiv.org/abs/2502.14786 |
| google/siglip-so400m-patch14-384 (model card) | Google | 2024 | https://huggingface.co/google/siglip-so400m-patch14-384 |
| Learning Transferable Visual Models From Natural Language Supervision | A. Radford et al. | 2021 | https://arxiv.org/abs/2103.00020 |
| What does a platypus look like? (CuPL) | S. Pratt et al. | 2023 | https://arxiv.org/abs/2209.03320 |
| Exploring Fine-grained Retail Product Discrimination with Zero-shot Object Classification Using VLMs | A. O. Tur et al. | 2024 | https://arxiv.org/abs/2409.14963 |
| Marqo Ecommerce Embeddings | Marqo | 2024 | https://github.com/marqo-ai/marqo-ecommerce-embeddings |
| Learning from Labeled and Unlabeled Data with Label Propagation | X. Zhu, Z. Ghahramani | 2002 | https://www.researchgate.net/publication/2475534_Learning_from_Labeled_and_Unlabeled_Data_with_Label_Propagation |
| Label Propagation for Deep Semi-supervised Learning | A. Iscen et al. | 2019 | https://openaccess.thecvf.com/content_CVPR_2019/papers/Iscen_Label_Propagation_for_Deep_Semi-Supervised_Learning_CVPR_2019_paper.pdf |
| AliCoCo: Alibaba E-commerce Cognitive Concept Net | X. Luo et al. | 2020 | https://arxiv.org/abs/2003.13230 |
| FolkScope: Intention Knowledge Graph Construction for E-commerce Commonsense Discovery | C. Yu et al. | 2023 | https://aclanthology.org/2023.findings-acl.76/ |
| COSMO: A Large-Scale E-commerce Common Sense Knowledge Generation and Serving System at Amazon | C. Yu et al. | 2024 | https://www.amazon.science/publications/cosmo-a-large-scale-e-commerce-common-sense-knowledge-generation-and-serving-system-at-amazon |
| AutoKnow: Self-Driving Knowledge Collection for Products of Thousands of Types | X. L. Dong et al. | 2020 | https://arxiv.org/abs/2006.13473 |
| OpenTag: Open Attribute Value Extraction from Product Profiles | G. Zheng et al. | 2018 | https://arxiv.org/abs/1806.01264 |
| MAVE: A Product Dataset for Multi-source Attribute Value Extraction | L. Yang et al. | 2022 | https://arxiv.org/abs/2112.08663 |
| Using LLMs for the Extraction and Normalization of Product Attribute Values | A. Brinkmann, N. Baumann, C. Bizer | 2024 | https://arxiv.org/abs/2403.02130 |
| Exploring Large Language Models for Product Attribute Value Identification | K. Sabeh et al. | 2024 | https://arxiv.org/abs/2409.12695 |
| Learning variant product relationship and variation attributes (VARM) | P. Herrero-Vidal et al. | 2024 | https://arxiv.org/abs/2410.02779 |
| Product variant structured data (ProductGroup, variesBy) | Google Search Central | — | https://developers.google.com/search/docs/appearance/structured-data/product-variants |
| TnT-LLM: Text Mining at Scale with Large Language Models | M. Wan et al. | 2024 | https://arxiv.org/abs/2403.12173 |
| Text Clustering as Classification with LLMs | C. Huang, G. He | 2024/25 | https://arxiv.org/abs/2410.00927 |
| Large Language Models Enable Few-Shot Clustering | V. Viswanathan et al. | 2024 | https://arxiv.org/abs/2307.00524 |
| ClusterLLM: Large Language Models as a Guide for Text Clustering | Y. Zhang, Z. Wang, J. Shang | 2023 | https://aclanthology.org/2023.emnlp-main.858/ |
| Chain-of-Layer: Iteratively Prompting LLMs for Taxonomy Induction | Q. Zeng et al. | 2024 | https://arxiv.org/abs/2402.07386 |
| BERTopic — LLM & Generative AI representation | M. Grootendorst | — | https://maartengr.github.io/BERTopic/getting_started/representation/llm.html |
| M3-Embedding (BGE-M3) | J. Chen et al. | 2024 | https://arxiv.org/abs/2402.03216 |
| Qwen3 Embedding (model card) | Y. Zhang et al. | 2025 | https://huggingface.co/Qwen/Qwen3-Embedding-0.6B |
| Language Models for Text Classification: Is In-Context Learning Enough? | A. Edwards, J. Camacho-Collados | 2024 | https://arxiv.org/abs/2403.17661 |
| Structured outputs (blog) | Ollama | 2024 | https://ollama.com/blog/structured-outputs |
| FAQ / Context length / Thinking (docs) | Ollama | 2026 | https://docs.ollama.com/faq |
| ollama run silently truncating prompt (#8099) | daniel-j-h | 2024 | https://github.com/ollama/ollama/issues/8099 |
| Let Me Speak Freely? Format Restrictions and LLM Performance | Z. R. Tam et al. | 2024 | https://arxiv.org/abs/2408.02442 |
| Say What You Mean: A Response to 'Let Me Speak Freely' | .txt | 2024 | https://blog.dottxt.ai/say-what-you-mean.html |
| JSONSchemaBench | S. Geng et al. | 2025 | https://arxiv.org/abs/2501.10868 |
| Batch Prompting: Efficient Inference with LLM APIs | Z. Cheng, J. Kasai, T. Yu | 2023 | https://arxiv.org/abs/2301.08721 |
| Self-Consistency Improves Chain of Thought Reasoning | X. Wang et al. | 2023 | https://iclr.cc/virtual/2023/poster/11718 |
| What Makes Good In-Context Examples for GPT-3? | J. Liu et al. | 2022 | https://aclanthology.org/2022.deelio-1.10.pdf |
| LLM uncertainty proxies: discrimination and calibration | T. Savage et al. | 2024 | https://pmc.ncbi.nlm.nih.gov/articles/PMC11648734/ |
| ChatGPT outperforms crowd workers for text-annotation tasks | F. Gilardi, M. Alizadeh, M. Kubli | 2023 | https://www.pnas.org/doi/10.1073/pnas.2305016120 |
| Nvidia RTX 4060 Ollama Benchmark | DatabaseMart | 2026 | https://www.databasemart.com/blog/ollama-gpu-benchmark-rtx4060 |
| Measuring Ollama NUM_PARALLEL (8 agents) | J. Kim (jangwook.net) | 2026 | https://jangwook.net/en/blog/en/local-llm-concurrent-requests-num-parallel-experiment/ |

**Notas de verificación.**
- Las cifras de ensamble de prompts de CLIP (+3,5 / +5 puntos) no las verifiqué en el PDF.
- El tamaño exacto del dataset de MeLi 2019 no está verificado.
- La cabida de gemma4 en 8 GB no está verificada: su página lista e4b con 9,6 GB.
- La ganancia de NUM_PARALLEL > 1 en esta GPU no está medida.
- Las causas del 0/3000 son hipótesis sacadas del código, sin reproducir.
- Los scripts de medición están en el scratchpad de la sesión y no forman parte del repo.
