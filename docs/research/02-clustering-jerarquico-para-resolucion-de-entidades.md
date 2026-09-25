# Clustering jerárquico para resolución de entidades: de probabilidades por pares a «concepto → producto»

> **Documento de investigación 02** · 2026-09-24
> **Alcance:** cómo convertir señales por pares (Decider LightGBM, SigLIP 1152-d, MiniLM 384-d, título, precio, peso/dimensiones, proveedor, LLM local) en una jerarquía de dos niveles —(a) **concepto/categoría** y (b) **producto** con variantes agrupadas— para contar proveedores distintos por producto en Dropi.
> **Convenciones:** toda afirmación externa lleva fuente (detalle completo en la *Bibliografía*). «(no verificado)» = no lo pude confirmar en una fuente primaria durante esta revisión. «(derivación propia)» = razonamiento nuestro, no tomado de un paper. Los umbrales numéricos marcados como «heurística» deben calibrarse con el gold set.

---

## Resumen ejecutivo (recomendaciones ordenadas por prioridad)

1. **Retirar las componentes conexas como paso final.** Es el peor algoritmo en todos los estudios comparativos consultados ([Hassanzadeh 2009](http://www.vldb.org/pvldb/vol2/vldb09-1025.pdf), [Draisbach 2019](https://dl.acm.org/doi/10.1145/3352591), [Christophides 2020](https://arxiv.org/abs/1905.06397)): un solo falso positivo fusiona dos clústeres completos.
2. **Baseline inmediato: HAC *average linkage* con umbral, sobre un grafo kNN disperso**, con distancia infinita en los pares vetados. Lo usan [dedupe](https://docs.dedupe.io/en/latest/how-it-works/Grouping-duplicates.html) (centroide) y [Shopify](https://shopify.engineering/catalog-clustering) (UPGMA, umbral 0.25, tope 200). Cortar el dendrograma a dos umbrales da una jerarquía anidada concepto ⊇ producto.
3. **Contendiente principal: *correlation clustering* sobre las p del Decider**, vía Pivot + búsqueda local o Leiden-CPM con γ=0.5 (mismo objetivo, derivación propia §1.2). Aprovecha la evidencia negativa.
4. **Probar MCL (inflación 2.0) como alternativa barata:** está entre los dos mejores en ambos benchmarks de duplicados.
5. **El concepto se decide por la *función*, no por la forma visual** (Shopify: *«What is the buyer primarily purchasing this product for?»*; taxonomía de *product types* en AutoKnow). El LLM extrae {tipo, función, público} y se agrupa sobre esa clave.
6. **El producto (variantes agrupadas) necesita una «clave de familia»** sin color, animal ni talla, como el *family name* de [Home Depot](https://arxiv.org/abs/2104.05504) o el `brand:model` de Shopify, más compatibilidad de precio y medidas. La imagen sola separa oso, conejo y jirafa.
7. **Alinear la etiqueta del Decider con la granularidad buscada.** Si se entrenó con «mismo SKU», dará p baja a las variantes y ningún clustering lo corregirá.
8. **Fusionar como el 1.er lugar de Shopee:** normalizar cada modalidad antes de concatenar, y aceptar la **unión** de match fuerte por imagen, fuerte por texto y moderado en ambos. El LB pasó de 0.724 a 0.753 y luego a 0.776 ([write-up](https://www.kaggle.com/competitions/shopee-product-matching/writeups/upstage-making-ai-beneficial-1st-place-solution-fr)).
9. **Usar un kNN con k ≥ tamaño máximo de clúster** (Shopee 51, Shopify 100) y búsqueda exacta offline. Ojo con HNSW+filtro en [pgvector](https://github.com/pgvector/pgvector): con un filtro del 10 % devuelve unas 4 filas.
10. **Vetos:** ratio de precio unitario >2–2.5× (heurística), peso o volumen incompatibles. «Mismo proveedor» sólo como *cannot-link* **suave**, porque los proveedores publican variantes por separado.
11. **Métricas:** B-cubed F1 como principal (la única que cumple las restricciones formales de [Amigó 2009](https://link.springer.com/article/10.1007/s10791-008-9066-8)), pairwise P/R como secundaria y el **error en el n.º de proveedores distintos por producto** como métrica de negocio.
12. **Gold set por clústeres completos, no por pares** ([Binette 2023](https://arxiv.org/abs/2210.01230)): unos 60 clústeres estratificados, etiquetados en la UI de auditoría. El LLM-juez sólo tras calibrarlo con humanos.
13. **El LLM como *crítico de clústeres*, no como desempate de pares** (etapa *critique* de Shopify; [LLM-CER](https://arxiv.org/abs/2506.02509) logra más calidad con hasta 5× menos llamadas).
14. **Orden sugerido:** (C) HAC + crítico LLM → (B) Decider + CC/Leiden-CPM → (A) HDBSCAN como baseline. Se elige por B-cubed en *test* (§6).

---

## 1. De probabilidades por pares a clústeres

### 1.1 El fallo de las componentes conexas (clausura transitiva)

Hassanzadeh et al. (PVLDB 2009) compararon clausura transitiva, CENTER, MERGE-CENTER, Star, Ricochet, correlation clustering, MCL, cut y *articulation point*. Conclusiones: la clausura «results in poor quality of duplicate groups», peor incluso que algoritmos igual de eficientes; MCL es «among the most accurate algorithms for this task and is also very efficient»; correlation clustering y cut rindieron **menos** que CENTER/MERGE-CENTER, y correlation clustering mejora con umbrales bajos porque necesita información negativa.

Draisbach, Christen y Naumann (JDIQ 2019) cuantifican el daño: con clústeres de 238 y 149 registros (CORA), un solo par mal clasificado produce 238×149 = **35.462** pares erróneos. Transitive Closure «is inferior to most of the other clustering algorithms, especially for the precision»; con clústeres grandes ganan su EMCC (*Extended Maximum Clique Clustering*) y MCL. El survey de Christophides et al. (CSUR 2020) lo confirma: Connected Components «is rather sensitive to noise… exhibits the worst accuracy» y MCL «consistently achieves top performance».

**Por qué nos afecta más:** hay cadenas naturales de similitud entre objetos de la misma forma (peluche juguete ~ térmico ~ para mascota), y cada error del árbitro LLM en la zona gris del Decider (0.30 < p < 0.85) se propaga transitivamente. La bitácora registra 110 títulos con «peluche» de 70 proveedores y funciones distintas.

### 1.2 Alternativas: comportamiento, coste y ruido

| Algoritmo | Idea | Coste | Con probabilidades ruidosas | Evidencia |
|---|---|---|---|---|
| Componentes conexas | Clausura de aristas ≥ t | O(n+m) | 1 FP fusiona clústeres; ignora negativos | Peor en [Hassanzadeh09], [Draisbach19] |
| CENTER / MERGE-CENTER | Una pasada sobre pares ordenados; cada miembro debe ser similar al centro | O(m log m) | Robusto (exige similitud con el centro); depende del orden | «Comparable, si no mejor» que CC y cut [Christophides20] |
| Star | Centros por grado; clústeres solapados | O(m + n log n) | Los *hubs* (fotos genéricas) atraen de más | [Hassanzadeh09] |
| **MCL** | *Random walks*: expansión + inflación | Multiplicación dispersa iterada; manejó 100 k registros y 386 k aristas en el estudio | Muy robusto; la poda de aristas débiles casi no le afecta | Top en [Hassanzadeh09]; top-2 en [Draisbach19] |
| **Correlation clustering** (Pivot/KwikCluster) | Minimizar desacuerdos: + dentro, − fuera | NP-hard; Pivot ≈ O(m) esperado. 3-aprox. sin pesos; **5-aprox.** con pesos que cumplen w⁺+w⁻=1 (probabilidades) [Ailon05, Teor. 10] | Usa negativos; necesita p calibradas. Es aleatorio: varias semillas + búsqueda local, que «always improves over greedy» [Elsner09] | Inferior en [Hassanzadeh09] con umbral alto |
| **Aglomerativo average/centroid + umbral** | Fusiona mientras la similitud media ≥ t | O(n²) en denso; con matriz de conectividad kNN escala | Resiste el encadenamiento: una sola arista no basta | dedupe (centroide), Shopify (UPGMA); MSM usa single linkage + ∞ |
| HDBSCAN | Jerarquía por densidad + selección por estabilidad | ~O(n log n) en baja dimensión | Rinde peor por encima de ~50–100 dimensiones ([FAQ](https://hdbscan.readthedocs.io/en/latest/faq.html)); marca «ruido» | [Campello13], [McInnes17] |
| Louvain / greedy modularity (CNM) | Maximiza modularidad | Casi lineal; CNM O(m·d·log n) | **Límite de resolución**: fusiona comunidades pequeñas [Fortunato07]; Louvain puede dejar comunidades desconectadas (hasta 16 %) [Traag19] | No recomendado para ER |
| **Leiden-CPM** | Q = Σ_c [e_c − γ·C(n_c,2)] | Casi lineal | Sin límite de resolución [Traag11]; γ = densidad interna mínima ([leidenalg](https://leidenalg.readthedocs.io/en/stable/reference.html)) | Ver derivación abajo |
| EMCC / GECG | Clique máxima extendida / consistencia de triángulos | Sub-exponencial | Alta precisión; EMCC no necesita pesos | [Draisbach19] |

**Derivación propia (verificar empíricamente):** correlation clustering con probabilidades maximiza Σ_dentro p_ij + Σ_fuera (1−p_ij). Eso equivale a una constante más Σ_dentro (2p_ij − 1), es decir, **CPM con pesos p_ij y γ = 0.5**, tomando los pares no candidatos como p=0. Si en su lugar se busca la partición MAP bajo aristas independientes, los pesos correctos son log(p/(1−p)). Consecuencia práctica: `leidenalg.CPMVertexPartition(weights=p, resolution_parameter=0.5)` es un optimizador rápido del objetivo de correlation clustering.

**Matiz del grafo bloqueado:** que falte una arista no es evidencia negativa. Tratar los no-candidatos como p≈0 fuerza clústeres casi-clique, que es justo lo que evita el encadenamiento, pero exige que el kNN tenga k ≥ tamaño real del clúster.

### 1.3 Qué hacen las herramientas de ER

- **Splink**: sólo ofrece componentes conexas a un umbral (`cluster_pairwise_predictions_at_threshold`) y lo compensa con métricas de grafo para cazar falsos positivos: densidad, centralidad y `is_bridge`, porque un puente entre dos subclústeres densos es la señal clásica de FP ([docs](https://moj-analytical-services.github.io/splink/topic_guides/evaluation/clusters/graph_metrics.html)).
- **dedupe**: *«hierarchical clustering with centroid linkage gave us the best results»*, porque *«the estimated pairwise probabilities are not transitive»*.
- **JedAI / grupo Papadakis**: menú de *entity clustering* para Dirty ER (Center, Merge-Center, Ricochet, Markov, Cut, Correlation). En multi-fuente, SplitMerge y **CLIP** son los mejores; CLIP asume fuentes sin duplicados internos y garantiza como mucho una descripción por fuente en cada clúster ([Saeedi et al., ADBIS 2017](https://link.springer.com/chapter/10.1007/978-3-319-66917-5_19); [ESWC 2018](https://link.springer.com/chapter/10.1007/978-3-319-93417-4_37)).
- **Zingg** devuelve clústeres directamente; su algoritmo interno no está documentado en lo consultado (no verificado). **Magellan/DeepMatcher** son *matchers* de pares y no prescriben clustering ([Konda 2016](https://dl.acm.org/doi/10.14778/2994509.2994535); [Mudgal 2018](https://dblp.org/rec/conf/sigmod/MudgalLRDPKDAR18.html)). El tutorial de [Getoor & Machanavajjhala (VLDB 2012)](http://vldb.org/pvldb/vol5/p2018_lisegetoor_vldb2012.pdf) es marco general (no revisé sus diapositivas).
- **Industria**: Shopify construye un grafo HNSW de 100 vecinos y aplica *sparse average linkage* (UPGMA; umbral 0.25, chunk máximo 200) para que los clústeres no «salten» por el grafo sin evidencia fuerte (paráfrasis).
- **GraLMatch** ([EDBT 2025](https://arxiv.org/abs/2406.15015)) corta aristas (corte mínimo, *edge betweenness*) hasta que ningún grupo supera μ = número de fuentes; sin esa limpieza la precisión en empresas caía casi a 0.

**Aplicación a nuestro pipeline.**
- Sustituir las componentes conexas de `cluster_builder.py` por un modo configurable (`hac_average`, `pivot_cc`, `leiden_cpm`, `mcl`) y conservarlas sólo como diagnóstico, con alarma de «componente gigante».
- Parche inmediato: eliminar puentes (`networkx.bridges`) y partir las componentes que superen un tope (estilo GraLMatch).
- Añadir aristas **negativas** explícitas (p < 0.3) dentro del conjunto candidato; correlation clustering y CPM las aprovechan.

---

## 2. Clustering jerárquico en dos niveles coherentes

**Opciones:**
1. **Doble corte de un dendrograma (HAC).** Las particiones salen anidadas por construcción: con un corte laxo (t_concepto) y otro estricto (t_producto), cada producto cae en exactamente un concepto. Límite: se usa la misma métrica en ambos niveles, cuando el concepto necesita similitud *funcional* y el producto similitud de *línea de producto*.
2. **Árbol condensado de HDBSCAN.** `eom` tiende a clústeres grandes y `leaf` produce «many small homogeneous clusters» ([docs](https://hdbscan.readthedocs.io/en/latest/parameter_selection.html)). `cluster_selection_epsilon` ([Malzer & Baum, 2019](https://arxiv.org/abs/1911.02282)) evita la microfragmentación. Hay que reducir SigLIP/MiniLM a unas 10–50 dimensiones (UMAP/PCA, como hace [BERTopic](https://arxiv.org/abs/2203.05794)). Con `min_cluster_size=2`, los productos de un solo proveedor quedan como «ruido», lo cual está bien: son singletons legítimos.
3. **Cluster-then-subcluster (recomendado).** El nivel 1 clasifica con el LLM en un vocabulario controlado y fusiona sinónimos; el nivel 2 agrupa dentro de cada concepto con imagen + clave de familia + Decider. La coherencia está garantizada porque el nivel 2 nunca cruza conceptos. Es el patrón de la industria:
   - Home Depot exige misma marca y categoría y luego mismo *product family name* ([West et al., WWW'20 Companion](https://arxiv.org/abs/2104.05504)).
   - En AutoKnow (Amazon), la taxonomía de *product types* vertebra el grafo, con 87,7 % de exactitud en tipos ([Dong et al., KDD 2020](https://arxiv.org/abs/2006.13473)).
   - Shopify encadena chunk → LLM extrae `brand:model` → crítica que detecta intrusos.
   - eBay plantea la *Product Level Equivalency* (listing → producto), con unos 25 k listings etiquetados ([eBay](https://innovation.ebayinc.com/tech/research/building-a-product-catalog-ebays-university-machine-learning-competition)).
4. **Granularidad guiada por LLM.**
   - [ClusterLLM (EMNLP 2023)](https://aclanthology.org/2023.emnlp-main.858/) elige el corte de la jerarquía más consistente con preguntas del tipo «¿A y B son de la misma categoría?», a unos 0,6 US$ por dataset.
   - [Viswanathan et al. (TACL 2024)](https://arxiv.org/abs/2307.00524) encuentran mejoras al usar el LLM *antes* del clustering (expandir rasgos) y *durante* (restricciones por pares).

Sobre **Mercado Libre**: su catálogo agrupa a todos los vendedores de un mismo producto en una página, pero no encontré publicación técnica sobre su algoritmo de unificación (no verificado).

**Definición operativa de granularidad.** La regla de Shopify es: si un atributo no cambia *para qué* se compra el producto, es una variante; si lo cambia, es otro producto. Aplicada a nuestro caso:
- «Peluche térmico para cólicos» (alivio del bebé), «peluche juguete» (juego/regalo) y «peluche para mascota» (juguete de perro) son **conceptos distintos**.
- Oso, conejo y jirafa del mismo peluche térmico son **variantes del mismo producto**.

De ahí salen tres niveles latentes: concepto → línea de producto → SKU exacto. La métrica de negocio (proveedores por producto) vive en el nivel *línea de producto*. El nivel SKU se puede conservar como subnivel de auditoría (casi-duplicados de imagen).

**Aplicación a nuestro pipeline.**
- **Nivel 1 (concepto).** Es prioritario porque `taxonomy_concept` está vacío (bitácora H-001).
  - qwen3:8b extrae un JSON `{tipo_objeto, funcion, publico, material}` con pocos ejemplos, usando título y descripción.
  - `concepto = funcion + publico + tipo_objeto` se normaliza y se embebe con MiniLM.
  - Los sinónimos se fusionan con HAC *average* (por ejemplo, «almohada térmica bebé» ≈ «peluche térmico cólicos»).
- **Nivel 2 (producto).** Dentro de cada concepto, con alguno de los pipelines de §6.
- **Decider.** Reetiquetar para que «variante del mismo producto» cuente como MATCH en el nivel 2 (o entrenar dos modelos: SKU y línea).

---

## 3. Evaluar la calidad de los clústeres con pocas o ninguna etiqueta

**Métricas con referencia:**
- **B-cubed** ([Bagga & Baldwin, 1998](https://www.semanticscholar.org/paper/Algorithms-for-Scoring-Coreference-Chains-Bagga-Baldwin/4b512f10838e05f5b2eee94bfbd20f3d9c4ecb9b)): precisión y recall por ítem, promediados. Amigó et al. demuestran que es la única familia que satisface homogeneidad, completitud, *rag bag* y tamaño-vs-cantidad.
- **CEAF** ([Luo, 2005](https://aclanthology.org/H05-1004.pdf)): alineamiento 1-a-1 óptimo entre clústeres (Kuhn-Munkres). Responde a «¿cuántos productos acertamos?».
- **Pairwise P/R/F1**: estándar en ER, pero lo dominan los clústeres grandes (el ejemplo de 35.462 pares). [Hand & Christen (2018)](https://link.springer.com/article/10.1007/s11222-017-9746-6) critican la F-measure en *record linkage*; conviene reportar P y R por separado.
- **GMD** ([Menestrina et al., VLDB 2010](https://vldb.org/pvldb/vol3/R18.pdf)): distancia de *splits* y *merges* con costes configurables. El paper muestra que las medidas existentes pueden ordenar los algoritmos de forma contradictoria.
- **ARI/AMI** ([Vinh et al., JMLR 2010](https://www.jmlr.org/papers/volume11/vinh10a/vinh10a.pdf)): corregidas por azar. Con muchos singletons hay que interpretarlas con cautela.

**Diagnósticos sin etiquetas:**
- **Distribución de tamaños**: tamaño máximo, p95, % del mayor clúster, % de singletons y coeficiente de Gini.
- **Métricas de grafo** de Splink: densidad, puentes y centralidad.
- **Consistencia transitiva** ([TransClean, 2025](https://arxiv.org/abs/2506.04006)): puntuar con el Decider los pares *implícitos* dentro de cada clúster, es decir, los que nunca se evaluaron. Una media de p baja delata un sobre-merge. El paper reporta +24,42 puntos de F1 frente al matching por pares.
- **Pureza por proveedor**: en nivel SKU es el análogo de la hipótesis de CLIP, GraLMatch y MSM (fuentes sin duplicados). En nivel línea de producto **es un proxy débil**, porque un proveedor puede publicar oso, conejo y jirafa por separado; como el negocio cuenta proveedores *distintos*, esas fusiones no inflan la métrica. El riesgo real es fusionar productos distintos de un mismo proveedor. Se usa como alarma combinada: ≥2 listings del mismo proveedor **y** similitud de imagen baja ⇒ revisar.

**Construir un gold set pequeño:**
- **Muestrear clústeres, no pares.** Binette et al. (PatentsView, *The American Statistician* 2023) muestrean clústeres verdaderos, los etiquetan completos y usan estimadores corregidos por sesgo de muestreo (insesgados bajo muestreo aleatorio de clústeres). El paquete [ER-Evaluation](https://joss.theoj.org/papers/10.21105/joss.05619) ofrece herramientas de evaluación de ER (no verifiqué en detalle qué estimadores incluye).
- **Muestreo por importancia**: [OASIS (VLDB 2017)](https://arxiv.org/abs/1703.00617) reduce hasta un 83 % las etiquetas necesarias para estimar la F-measure.
- **Aprendizaje activo**: ALIAS ([Sarawagi & Bhamidipaty, KDD 2002](https://dl.acm.org/doi/10.1145/775047.775087)) elige pares inciertos. [Kasai et al. (ACL 2019)](https://aclanthology.org/P19-1586/) combinan transferencia y AL. [DIAL (VLDB 2022)](https://arxiv.org/abs/2104.03986) aprende a la vez el *blocker* y el *matcher*.
- **LLM como juez**: Shopify usa jueces LLM «calibrated against human annotations». [Peeters et al. (EDBT 2025)](https://arxiv.org/abs/2310.11244) encuentran que los mejores LLM igualan a PLMs afinados con miles de ejemplos y son más robustos ante entidades no vistas, aunque «the prompt needs to be tuned for each model/dataset combination». [Wang et al. (COLING 2025)](https://aclanthology.org/2025.coling-main.8/) señalan que el *match* binario ignora la consistencia global y proponen combinar las estrategias *match*, *compare* y *select* (ComEM).

**Aplicación a nuestro pipeline** (protocolo de etiquetado, unas 4–6 h):
1. Elegir unos 60 listings semilla, estratificados por concepto (dentro del concepto «peluche» incluido) y por tamaño de clúster predicho.
2. Para cada semilla, expandir candidatos con la unión del kNN de imagen y texto (k=50) y una búsqueda por título dentro del concepto.
3. Etiquetar en la UI de auditoría existente cada candidato como *mismo producto* / *mismo concepto, otro producto* / *otro concepto*. Así se obtiene la membresía completa en ambos niveles.
4. Aparte, etiquetar unos 300 pares de la zona gris para medir el acuerdo (κ) de qwen3:8b y llama3.1:8b frente al humano. El LLM sólo se usa como juez si κ ≥ 0,7 (heurística).
5. Dividir los clústeres del gold set 50/50 en *dev* y *test*.

---

## 4. Combinar modalidades (imagen + texto) y construir el grafo kNN

**Shopee, 1.er lugar** ([write-up en Kaggle](https://www.kaggle.com/competitions/shopee-product-matching/writeups/upstage-making-ai-beneficial-1st-place-solution-fr), fuente primaria):
- **Fusión.** Normalizar cada embedding y luego concatenar es lo mismo que promediar la similitud de imagen y la de texto. La **unión** de *comb matches* + *image matches* + *text matches* fue «much better»: acepta lo que la imagen sugiere con fuerza, lo que el texto sugiere con fuerza y lo que ambos sugieren moderadamente.
- **min2.** Garantiza al menos un vecino no-self (el concurso lo aseguraba); el segundo vecino sólo se rechaza si supera un umbral alto.
- **INB (*Iterative Neighborhood Blending*).** kNN con faiss (k=51) y umbral coseno; cada embedding se reemplaza por la suma de sus vecinos ponderada por similitud y se renormaliza; se repite en tres etapas con umbrales `[[0 (comb), 0.15 (img), 0.15 (txt)], 0.16, 0.12]`. Los umbrales bajan en cada iteración porque los ítems cercanos se acercan todavía más.
- **Entrenamiento conjunto.** Entrenar imagen y texto juntos «was always inferior» a entrenarlos por separado.

Otras posiciones (fuentes secundarias: [Kashiwagi](https://masatakashiwagi.com/blog/kaggle-shopee-solution/), [GO Tech Blog](https://techblog.goinc.jp/entry/2021/05/27/090000)): 2.º GAT + LightGBM con rasgos de grafo; 3.º CatBoost por pares + clustering aglomerativo; 4.º validación recíproca «rank2»; 10.º normalización L2 antes de concatenar y α-QE sobre el top-2.

**Literatura de fusión.** [Pollack, Köpcke & Rahm (2024)](https://dbs.uni-leipzig.de/files/research/publications/2024-5/pdf/gvdb2024_cameraReady.pdf) distinguen fusión temprana, tardía e intermedia. La intermedia (RoBERTa + Swin) supera a los modelos unimodales y a la fusión tardía en WDC Shoes y Zalando, y la rama de texto supera a la de imagen.

Reglas de fusión tardía:

| Regla | Efecto |
|---|---|
| Suma ponderada (≈ concatenación) | Equilibrada |
| Mínimo | Ambas señales deben coincidir → más precisión |
| Máximo / unión | Más recall |
| Producto | Castiga el desacuerdo |

El Decider ya es una fusión *aprendida* (22 rasgos). Conviene que incluya los dos cosenos y su diferencia.

**Construir el grafo kNN.** Para 3 k–26 k ítems, la búsqueda exacta (`faiss.IndexFlatIP` o numpy) es trivial offline ([Faiss](https://arxiv.org/abs/2401.08281)). En línea, pgvector HNSW admite `vector` de hasta 2.000 dimensiones (SigLIP, con 1152, entra; por defecto `m=16`, `ef_construction=64`, `ef_search=40`). Como el filtrado se aplica *después* del índice, hay que activar *iterative index scans* o subir `ef_search` al bloquear por concepto.

**Vecinos mutuos.** Jarvis-Patrick ([1973](https://www.semanticscholar.org/paper/Clustering-Using-a-Similarity-Measure-Based-on-Near-Jarvis-Patrick/026826a0cfe545df8bb860c2484524d7494e76bd)) une dos ítems si están en la lista del otro y comparten ≥ k_t vecinos; *k-reciprocal* ([Zhong et al., CVPR 2017](https://openaccess.thecvf.com/content_cvpr_2017/html/Zhong_Re-Ranking_Person_Re-Identification_CVPR_2017_paper.html)) reordena con la distancia de Jaccard entre vecindarios recíprocos. Ambos podan las aristas de *hubs*, como las fotos genéricas con fondo blanco.

**Aplicación a nuestro pipeline.**
- Construir tres listas kNN dentro de cada concepto (imagen, texto y comb = [img/‖img‖ ; txt/‖txt‖]/√2) con k=50.
- Quedarse sólo con las aristas **mutuas** (o SNN ≥ 3).
- Candidatos = unión de las tres listas. Así se sustituye el tope actual de unos 200 candidatos sin filtro de reciprocidad.
- Probar INB de una sola iteración sobre *comb* como mejora de recall, con los umbrales recalibrados.

---

## 5. Heurísticas de dominio del marketplace

**Normalización de títulos** (apoyada en *product codes* de [Köpcke et al., EDBT 2012](https://openproceedings.org/2012/conf/edbt/KopckeTTR12.pdf), *model words* de MSM y *family name* de Home Depot):

| Acción | Tokens (ejemplos) | Motivo |
|---|---|---|
| **Quitar para la clave de familia** | colores (rojo, rosado…), formas/personajes cuando no cambian la función (oso, conejo, jirafa, unicornio), talla (S/M/L), marketing («oferta», «envío gratis», «original», «premium»), emojis, códigos internos del proveedor | Son atributos de variante |
| **Extraer como número** | cantidades («x2», «pack 3», «kit», «set», «combo») → `pack_size`; medidas (cm, ml, mAh, W) → numéricos | Permiten comparar precio unitario y dimensiones; Home Depot trata el *pack size* como variante |
| **Conservar (define el concepto)** | función (térmico, masajeador, antiestrés), público (bebé, niño, mascota, perro, gato), forma de uso (mochila, cojín, alfombra), material | Cambian *para qué* se compra |

**Precio.** En [ProMap (2023)](https://arxiv.org/abs/2309.06882), los *close non-matches* tienen misma marca, nombre parecido y ≤20 % de diferencia de precio; los *matches* sólo pueden diferir en color. Por tanto, el precio sirve para **refutar**, no para confirmar.
- Veto propuesto: ratio de precio **unitario** (precio proveedor / `pack_size`) mayor que 2–2,5×. Es una heurística: se fija en el percentil 99 de los pares positivos del gold set.
- Peso y volumen: veto análogo, por ejemplo ratio de peso >2× o de volumen >3× (heurística, no verificado).

**Restricciones (clustering con restricciones).** COP-KMeans introdujo *must-link* y *cannot-link* ([Wagstaff et al., ICML 2001](https://dl.acm.org/doi/10.5555/645530.655669)). [Davidson & Ravi (PKDD 2005)](https://link.springer.com/chapter/10.1007/11564126_11) muestran que en HAC algunas combinaciones de restricciones vuelven NP-completo el problema de factibilidad; con *cannot-link* puros basta en la práctica con no fusionar si se viola alguno, que es lo que MSM implementa como distancia infinita entre ofertas de la misma tienda. CLIP y GraLMatch asumen como mucho un registro por fuente. También hay enfoques semi-supervisados, como IDEC con una muestra anotada ([Martinek et al., 2024](https://arxiv.org/abs/2402.10091)).

**Aplicación a nuestro pipeline.**
- Vetos duros (p := 0 o distancia ∞) por precio unitario, peso y volumen, y por concepto distinto en el nivel 2.
- Proveedor:
  - En nivel SKU, *cannot-link* suave (p := min(p, 0,05)).
  - En nivel línea de producto no hay *cannot-link*. Las fusiones dentro de un mismo proveedor sólo se permiten si coincide la clave de familia.

---

## 6. Propuesta concreta: tres pipelines candidatos

**Pasos comunes (0):**
1. Concepto por LLM (§2).
2. Normalización y clave de familia (§5).
3. `pack_size` y precio unitario.
4. kNN mutuo exacto dentro del concepto (§4).
5. Decider reetiquetado a granularidad «línea de producto» y calibrado (isotónico) con el gold set.

**(A) HDBSCAN dentro del concepto.**
1. Representar cada listing con `comb` (vector concatenado imagen+texto).
2. Reducir con UMAP (coseno) a 15–30 dimensiones, o usar la distancia precomputada 1 − cos.
3. Ejecutar `HDBSCAN(min_cluster_size=2, min_samples=1–2, cluster_selection_method='leaf', cluster_selection_epsilon=ε)`.
4. El ruido pasa a singletons y después se aplican los vetos.

- *Pros:* no requiere entrenamiento, es rápido y trae árbol jerárquico.
- *Contras:* ignora el Decider y las restricciones, sufre en alta dimensión, UMAP es estocástico y la densidad varía entre conceptos.

**(B) Grafo + Decider + correlation clustering / Leiden-CPM.**
1. Tomar las aristas candidatas (unión mutua img/txt/comb) con su p del Decider, que ya incluye vetos y la penalización de proveedor.
2. Ejecutar `leidenalg` CPM con `weights=p` y γ≈0,5 (barrer 0,3–0,7), unas 10 semillas, y quedarse con la partición de mayor Q. Alternativas: Pivot + búsqueda local, o MCL con inflación 2,0.

- *Pros:* aprovecha la mejor señal, tiene un objetivo explícito, usa negativos y escala a más de 100 k.
- *Contras:* exige p calibradas y reetiquetado, tiene aleatoriedad y es más difícil de depurar.

**(C) HAC *average linkage* + LLM crítico.**
1. Distancia d = 1 − p (o 1 − sim_comb donde no haya p), ∞ en los vetos, con conectividad kNN.
2. Cortar en t_producto; el concepto sale del corte en t_concepto o del LLM.
3. Enviar al LLM los clústeres con distancia de enlace dentro de ±δ del umbral, o de tamaño mayor que s. qwen3:8b recibe hasta 15 títulos y precios y responde con un JSON de esquema fijo qué miembros no comparten función y línea de producto; esos se separan.

- *Pros:* simple, determinista, jerarquía anidada, probado en producción (Shopify, dedupe) y con pocas llamadas al LLM.
- *Contras:* coste O(n²) en denso (3 k bien; 26 k, mejor por concepto), el umbral hay que ajustarlo y dos grupos densos unidos por muchas aristas mediocres pueden fusionarse.
- Relacionado: la cascada de [Wang et al. (2026)](https://arxiv.org/abs/2608.25037) resuelve automáticamente el 68 % con un *cross-encoder* calibrado al 98 % de precisión y escala el resto a un VLM, subiendo la cobertura al 77 %.

**Evaluación offline (unos 3.000 productos).** Barrido de hiperparámetros en *dev* por B-cubed F1. En *test* se reportan B-cubed P/R/F1, pairwise P/R, CEAF-e, MAE del número de proveedores distintos por clúster verdadero, % de singletons, tamaño máximo, tiempo y llamadas al LLM, con intervalos por *bootstrap* sobre clústeres del gold set. Criterio de aceptación sugerido: precisión B-cubed ≥ 0,90 (Home Depot sólo publicó las categorías con precisión ≥ 90 %) con el mejor recall posible.

**Recomendación:** implementar primero (C), que cabe en 1–2 días reusando el Decider; después (B) como contendiente, y (A) como línea base. Hay que comparar los tres contra las componentes conexas actuales para cuantificar la mejora.

---

## Bibliografía

| # | Título | Autores | Año / venue | URL |
|---|---|---|---|---|
| 1 | Framework for Evaluating Clustering Algorithms in Duplicate Detection | O. Hassanzadeh, F. Chiang, H. C. Lee, R. J. Miller | 2009, PVLDB 2(1) | http://www.vldb.org/pvldb/vol2/vldb09-1025.pdf |
| 2 | Transforming Pairwise Duplicates to Entity Clusters for High-quality Duplicate Detection | U. Draisbach, P. Christen, F. Naumann | 2019, ACM JDIQ 12(1) | https://dl.acm.org/doi/10.1145/3352591 |
| 3 | An Overview of End-to-End Entity Resolution for Big Data | V. Christophides, V. Efthymiou, T. Palpanas, G. Papadakis, K. Stefanidis | 2020, ACM CSUR 53(6) | https://arxiv.org/abs/1905.06397 |
| 4 | Correlation Clustering | N. Bansal, A. Blum, S. Chawla | 2004, Machine Learning 56 | https://link.springer.com/article/10.1023/B:MACH.0000033116.57574.95 |
| 5 | Aggregating Inconsistent Information: Ranking and Clustering | N. Ailon, M. Charikar, A. Newman | 2005, STOC (JACM 2008) | https://dl.acm.org/doi/10.1145/1060590.1060692 |
| 6 | Bounding and Comparing Methods for Correlation Clustering Beyond ILP | M. Elsner, W. Schudy | 2009, Workshop ILP for NLP | https://aclanthology.org/W09-1803/ |
| 7 | Parallel Correlation Clustering on Big Graphs | X. Pan, D. Papailiopoulos, S. Oymak, B. Recht, K. Ramchandran, M. I. Jordan | 2015, NeurIPS | https://arxiv.org/abs/1507.05086 |
| 8 | Graph Clustering by Flow Simulation (tesis) | S. van Dongen | 2000, Univ. Utrecht | https://micans.org/mcl/sec_thesisetc.html |
| 9 | Density-Based Clustering Based on Hierarchical Density Estimates | R. Campello, D. Moulavi, J. Sander | 2013, PAKDD | https://link.springer.com/chapter/10.1007/978-3-642-37456-2_14 |
| 10 | hdbscan: Hierarchical density based clustering | L. McInnes, J. Healy, S. Astels | 2017, JOSS | https://joss.theoj.org/papers/10.21105/joss.00205 |
| 11 | A Hybrid Approach To Hierarchical Density-based Cluster Selection | C. Malzer, M. Baum | 2019, arXiv | https://arxiv.org/abs/1911.02282 |
| 12 | hdbscan docs: Parameter Selection / FAQ | hdbscan developers | docs | https://hdbscan.readthedocs.io/en/latest/parameter_selection.html |
| 13 | From Louvain to Leiden: guaranteeing well-connected communities | V. Traag, L. Waltman, N. J. van Eck | 2019, Scientific Reports | https://www.nature.com/articles/s41598-019-41695-z |
| 14 | Narrow scope for resolution-limit-free community detection | V. Traag, P. Van Dooren, Y. Nesterov | 2011, Phys. Rev. E 84 | https://arxiv.org/abs/1104.3083 |
| 15 | leidenalg reference (CPMVertexPartition) | V. Traag | docs | https://leidenalg.readthedocs.io/en/stable/reference.html |
| 16 | Resolution limit in community detection | S. Fortunato, M. Barthélemy | 2007, PNAS 104(1) | https://www.pnas.org/doi/10.1073/pnas.0605965104 |
| 17 | Fast unfolding of communities in large networks | V. Blondel, J.-L. Guillaume, R. Lambiotte, E. Lefebvre | 2008, J. Stat. Mech. | https://ui.adsabs.harvard.edu/abs/2008JSMTE..10..008B/abstract |
| 18 | Finding community structure in very large networks | A. Clauset, M. E. J. Newman, C. Moore | 2004, Phys. Rev. E 70 | https://aaronclauset.github.io/courses/5352/readings/Clauset_Newman_Moore_04_FindingCommunityStructureInVeryLargeNetworks.pdf |
| 19 | Splink: Clustering API / Graph metrics | UK Ministry of Justice (Splink team) | docs | https://moj-analytical-services.github.io/splink/topic_guides/evaluation/clusters/graph_metrics.html |
| 20 | dedupe: Grouping Duplicates | dedupe.io | docs | https://docs.dedupe.io/en/latest/how-it-works/Grouping-duplicates.html |
| 21 | JedAI Toolkit | G. Papadakis et al. | repositorio | https://github.com/scify/JedAIToolkit |
| 22 | Zingg | Zingg.AI | repositorio | https://github.com/zinggAI/zingg |
| 23 | Entity Resolution: Theory, Practice & Open Challenges | L. Getoor, A. Machanavajjhala | 2012, PVLDB 5(12) (tutorial) | http://vldb.org/pvldb/vol5/p2018_lisegetoor_vldb2012.pdf |
| 24 | Magellan: Toward Building Entity Matching Management Systems | P. Konda et al. | 2016, PVLDB 9(12) | https://dl.acm.org/doi/10.14778/2994509.2994535 |
| 25 | Deep Learning for Entity Matching: A Design Space Exploration | S. Mudgal et al. | 2018, SIGMOD | https://dblp.org/rec/conf/sigmod/MudgalLRDPKDAR18.html |
| 26 | Comparative Evaluation of Distributed Clustering Schemes for Multi-source Entity Resolution | A. Saeedi, E. Peukert, E. Rahm | 2017, ADBIS | https://link.springer.com/chapter/10.1007/978-3-319-66917-5_19 |
| 27 | Using Link Features for Entity Clustering in Knowledge Graphs (CLIP) | A. Saeedi, E. Peukert, E. Rahm | 2018, ESWC | https://link.springer.com/chapter/10.1007/978-3-319-93417-4_37 |
| 28 | GraLMatch: Matching Groups of Entities with Graphs and Language Models | F. de Meer Pardo et al. | 2025, EDBT | https://arxiv.org/abs/2406.15015 |
| 29 | TransClean: Finding False Positives in Multi-Source Entity Matching… via Transitive Consistency | F. de Meer Pardo, B. Hadji Misheva, M. Braschler, K. Stockinger | 2025, arXiv | https://arxiv.org/abs/2506.04006 |
| 30 | In-context Clustering-based Entity Resolution with Large Language Models: A Design Space Exploration | J. Fu, H. Tang, A. Khan, S. Mehrotra, X. Ke, Y. Gao | 2025, PACMMOD / SIGMOD 2026 | https://arxiv.org/abs/2506.02509 |
| 31 | Entity Matching using Large Language Models | R. Peeters, A. Steiner, C. Bizer | 2025, EDBT | https://arxiv.org/abs/2310.11244 |
| 32 | Match, Compare, or Select? An Investigation of Large Language Models for Entity Matching | T. Wang et al. | 2025, COLING | https://aclanthology.org/2025.coling-main.8/ |
| 33 | Clustering billions of products for agentic commerce with Catalog API | Shopify Engineering | 2026, blog | https://shopify.engineering/catalog-clustering |
| 34 | Interpretable Methods for Identifying Product Variants | R. West, K. Al Jadda, U. Ahsan, H. Qu, X. Cui | 2020, WWW Companion | https://arxiv.org/abs/2104.05504 |
| 35 | AutoKnow: Self-Driving Knowledge Collection for Products of Thousands of Types | X. L. Dong et al. | 2020, KDD | https://arxiv.org/abs/2006.13473 |
| 36 | Building a Product Catalog: eBay's University Machine Learning Competition | eBay (S. Padmanabhan) | blog | https://innovation.ebayinc.com/tech/research/building-a-product-catalog-ebays-university-machine-learning-competition |
| 37 | Retrieve, Match, Escalate: Accurate and Scalable Product Linking with VLM-Distilled Cross-Encoders and Agentic VLMs | J. Wang et al. | 2026, arXiv | https://arxiv.org/abs/2608.25037 |
| 38 | ClusterLLM: Large Language Models as a Guide for Text Clustering | Y. Zhang et al. | 2023, EMNLP | https://aclanthology.org/2023.emnlp-main.858/ |
| 39 | Large Language Models Enable Few-Shot Clustering | V. Viswanathan, K. Gashteovski, C. Lawrence, T. Wu, G. Neubig | 2024, TACL | https://arxiv.org/abs/2307.00524 |
| 40 | BERTopic: Neural topic modeling with a class-based TF-IDF procedure | M. Grootendorst | 2022, arXiv | https://arxiv.org/abs/2203.05794 |
| 41 | A comparison of extrinsic clustering evaluation metrics based on formal constraints | E. Amigó, J. Gonzalo, J. Artiles, F. Verdejo | 2009, Information Retrieval 12 | https://link.springer.com/article/10.1007/s10791-008-9066-8 |
| 42 | Algorithms for Scoring Coreference Chains | A. Bagga, B. Baldwin | 1998, LREC Workshop | https://www.semanticscholar.org/paper/Algorithms-for-Scoring-Coreference-Chains-Bagga-Baldwin/4b512f10838e05f5b2eee94bfbd20f3d9c4ecb9b |
| 43 | On Coreference Resolution Performance Metrics | X. Luo | 2005, HLT/EMNLP | https://aclanthology.org/H05-1004.pdf |
| 44 | Evaluating Entity Resolution Results | D. Menestrina, S. E. Whang, H. Garcia-Molina | 2010, PVLDB 3(1) | https://vldb.org/pvldb/vol3/R18.pdf |
| 45 | A note on using the F-measure for evaluating record linkage algorithms | D. Hand, P. Christen | 2018, Statistics and Computing 28 | https://link.springer.com/article/10.1007/s11222-017-9746-6 |
| 46 | Information Theoretic Measures for Clusterings Comparison | N. X. Vinh, J. Epps, J. Bailey | 2010, JMLR 11 | https://www.jmlr.org/papers/volume11/vinh10a/vinh10a.pdf |
| 47 | Estimating the Performance of Entity Resolution Algorithms: Lessons Learned Through PatentsView.org | O. Binette, S. A. York, E. Hickerson, Y. Baek, S. Madhavan, C. Jones | 2023, The American Statistician | https://arxiv.org/abs/2210.01230 |
| 48 | ER-Evaluation: End-to-End Evaluation of Entity Resolution Systems | O. Binette, J. P. Reiter | 2023, JOSS | https://joss.theoj.org/papers/10.21105/joss.05619 |
| 49 | In Search of an Entity Resolution OASIS: Optimal Asymptotic Sequential Importance Sampling | N. G. Marchant, B. I. P. Rubinstein | 2017, PVLDB 10(11) | https://arxiv.org/abs/1703.00617 |
| 50 | Interactive deduplication using active learning | S. Sarawagi, A. Bhamidipaty | 2002, KDD | https://dl.acm.org/doi/10.1145/775047.775087 |
| 51 | Low-resource Deep Entity Resolution with Transfer and Active Learning | J. Kasai et al. | 2019, ACL | https://aclanthology.org/P19-1586/ |
| 52 | Deep Indexed Active Learning for Matching Heterogeneous Entity Representations (DIAL) | A. Jain et al. | 2022, PVLDB 15(1) | https://arxiv.org/abs/2104.03986 |
| 53 | 1st Place Solution – From Embeddings to Matches (Shopee – Price Match Guarantee) | Limerobot, YoonSoo (harangdev) | 2021, Kaggle | https://www.kaggle.com/competitions/shopee-product-matching/writeups/upstage-making-ai-beneficial-1st-place-solution-fr |
| 54 | Kaggle-Shopee コンペの振り返りとソリューション (resumen de soluciones top) | M. Kashiwagi | 2021, blog | https://masatakashiwagi.com/blog/kaggle-shopee-solution/ |
| 55 | Shopee – Price Match Guarantee, 10.º puesto | GO Inc. Tech Blog | 2021, blog | https://techblog.goinc.jp/entry/2021/05/27/090000 |
| 56 | Intermediate Fusion for Multimodal Product Matching | J. Pollack, H. Köpcke, E. Rahm | 2024, GvDB Workshop | https://dbs.uni-leipzig.de/files/research/publications/2024-5/pdf/gvdb2024_cameraReady.pdf |
| 57 | Sigmoid Loss for Language Image Pre-Training (SigLIP) | X. Zhai, B. Mustafa, A. Kolesnikov, L. Beyer | 2023, ICCV | https://arxiv.org/abs/2303.15343 |
| 58 | The Faiss library | M. Douze et al. | 2024, arXiv | https://arxiv.org/abs/2401.08281 |
| 59 | pgvector (README: HNSW, filtrado, iterative scans) | pgvector | repositorio | https://github.com/pgvector/pgvector |
| 60 | Clustering Using a Similarity Measure Based on Shared Near Neighbors | R. A. Jarvis, E. A. Patrick | 1973, IEEE Trans. Computers C-22 | https://www.semanticscholar.org/paper/Clustering-Using-a-Similarity-Measure-Based-on-Near-Jarvis-Patrick/026826a0cfe545df8bb860c2484524d7494e76bd |
| 61 | Re-ranking Person Re-identification with k-reciprocal Encoding | Z. Zhong, L. Zheng, D. Cao, S. Li | 2017, CVPR | https://openaccess.thecvf.com/content_cvpr_2017/html/Zhong_Re-Ranking_Person_Re-Identification_CVPR_2017_paper.html |
| 62 | Tailoring entity resolution for matching product offers | H. Köpcke, A. Thor, S. Thomas, E. Rahm | 2012, EDBT | https://openproceedings.org/2012/conf/edbt/KopckeTTR12.pdf |
| 63 | Multi-component similarity method for web product duplicate detection | R. van Bezu, S. Borst, R. Rijkse, J. Verhagen, D. Vandic, F. Frasincar | 2015, ACM SAC (detalle de clustering tomado de las diapositivas del autor) | https://dl.acm.org/doi/10.1145/2695664.2695818 |
| 64 | ProMap: Datasets for Product Mapping in E-commerce | K. Macková, M. Pilát | 2023, arXiv | https://arxiv.org/abs/2309.06882 |
| 65 | Constrained K-means Clustering with Background Knowledge | K. Wagstaff, C. Cardie, S. Rogers, S. Schrödl | 2001, ICML | https://dl.acm.org/doi/10.5555/645530.655669 |
| 66 | Agglomerative Hierarchical Clustering with Constraints: Theoretical and Empirical Results | I. Davidson, S. S. Ravi | 2005, PKDD | https://link.springer.com/chapter/10.1007/11564126_11 |
| 67 | Text-Based Product Matching – Semi-Supervised Clustering Approach | A. Martinek, S. Łukasik, A. H. Gandomi | 2024, arXiv | https://arxiv.org/abs/2402.10091 |
| 68 | scikit-learn User Guide: Clustering (linkage, connectivity, HDBSCAN) | scikit-learn developers | docs | https://scikit-learn.org/stable/modules/clustering.html |
