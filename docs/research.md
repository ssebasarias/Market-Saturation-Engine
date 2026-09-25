# Investigación y bibliografía

Lo difícil de este proyecto no es la fontanería, sino dos problemas de investigación: **resolver listados casi
duplicados** (resolución de entidades sobre datos ruidosos y multimodales) y **medir la saturación** de forma que
de verdad prediga oportunidad. Este documento resume la investigación que sostiene las decisiones de diseño.

Tiene dos partes:

1. **Las cuatro revisiones de la noche v2** (2026-09-24), que motivaron el rediseño: un resumen curado de cada
   una, qué se adoptó (con el ID de la decisión) y qué quedó pendiente. Los textos completos, con todas las
   citas y URLs, están en [`docs/research/`](research/).
2. **Los problemas originales del proyecto (v1)** con su bibliografía, conservada, y una nota de su estado en v2.

Convención heredada de las revisiones: lo que su autor no pudo confirmar en la fuente primaria va marcado como
**(no verificado)** en el documento original; este resumen no lo repite en cada línea, así que ante una cifra
dudosa consulte la revisión.

---

## Parte 1 · Las cuatro revisiones de la noche v2

| # | Revisión | Pregunta | Qué cambió en el pipeline |
|---|---|---|---|
| 01 | [Product matching: estado del arte](research/01-product-matching-sota.md) | ¿Cuándo dos publicaciones de proveedores distintos son el mismo producto físico? | recuperación por carriles, bandas + juez, pHash, juez con reglas y atributos |
| 02 | [Clustering jerárquico para resolución de entidades](research/02-clustering-jerarquico-para-resolucion-de-entidades.md) | ¿Cómo pasar de probabilidades por pares a una jerarquía concepto ⊇ producto? | average-linkage con vetos, dos niveles, cannot-link suave de proveedor |
| 03 | [Clasificación y concepto de producto](research/03-clasificacion-y-entendimiento-de-concepto-de-producto.md) | ¿Cómo asignar a cada aviso un concepto que capture qué es y para qué sirve? | ficha de concepto con dominio de lista cerrada, canonización, propagación |
| 04 | [Estadística de saturación y criterio de ganador](research/04-estadistica-de-saturacion-y-criterio-de-ganador.md) | ¿Qué se puede afirmar sobre «≤ 2 proveedores» con una muestra y un clustering con errores? | P(S≤2) empírico-Bayes, FDR bayesiana, estado de verificación |

### 01 · Product matching (estado del arte y aplicación)

**Conclusiones principales:**

- **El error caro para detectar ganadores es el match perdido.** Un ganador falso casi siempre es un producto
  fragmentado; umbrales conservadores como p ≥ 0.85 fabrican ganadores (§0; razonamiento propio del autor,
  después medido: H-018, H-105).
- **Un LLM de 7–8B por pares, sin ejemplos, se acerca al azar informado en productos difíciles:** Llama-3.1-8B
  ≈ 53 F1 en WDC Products; elegir entre una lista de candidatas (estrategias *compare/select*, ComEM) lo sube a
  ≈ 76; las reglas explícitas suben 3–17 F1 a los modelos abiertos; conviene extraer atributos antes de decidir
  y poner la decisión al final del JSON (§2.2).
- **Shopee 2021 (1.er puesto):** normalizar cada embedding antes de concatenar y aceptar la **unión** de matches
  fuertes por imagen, por texto y moderados en ambos subió el F1 de 0.724 a 0.776 sin entrenar nada nuevo;
  ningún equipo del top usó componentes conexas sin cortar puentes (§3).
- **DoorDash «Retrieve, Match, Escalate» (2026):** recuperación multicanal, tres bandas calibradas (aceptar,
  rechazar, escalar) y un VLM solo para la banda media; etiquetas por consenso de dos VLM; un atributo ausente es
  desconocido, nunca evidencia en contra (§4).
- **SigLIP es una buena base** para e-commerce; **pHash/dHash** son una señal barata y de alta precisión para
  fotos re-subidas, ciega al color (§5).
- **Calibrar sin etiquetas** es posible con distribuciones de referencia (mismo proveedor como nula, hash
  idéntico entre proveedores como positiva), pero hace falta un **gold set de 300–500 pares** humanos para medir
  cada cambio (§1, §6).

**Adoptado:** recuperación por unión de carriles con kNN exacto (D-100…D-104); bandas + juez solo en la zona gris
(D-010, D-015); juez con reglas explícitas, atributos antes de la decisión, modo lista y caché (D-080);
`qwen2.5vl:7b` como juez de visión opcional, desactivado por defecto porque no aportó con `pj-v1` (D-015, H-097); hashes perceptuales con filtros de fotos genéricas
(D-045…D-049); pares del mismo proveedor como negativos de calibración, con salvedades (D-105, H-042).

**Pendiente:** el gold set humano (la pantalla de revisión ya existe, [ui-v2.md](ui-v2.md)); destilar un
cross-encoder con etiquetas por consenso; comparar SigLIP2 / Marqo-Ecommerce en el gold set; re-ranking con
LightGlue para pares grises de imagen; features de atributos variacionales al estilo VarSpot.

### 02 · Clustering jerárquico para resolución de entidades

**Conclusiones principales:**

- **Retirar las componentes conexas:** son el peor algoritmo en todos los estudios comparativos consultados
  (Hassanzadeh 2009, Draisbach 2019, Christophides 2020); un solo falso positivo fusiona dos clústeres enteros.
- **Línea base inmediata: HAC *average linkage* con umbral sobre un grafo kNN disperso**, con distancia
  infinita en los pares vetados (lo usan dedupe y Shopify); cortar el dendrograma a dos umbrales da una jerarquía
  anidada concepto ⊇ producto.
- **El concepto se decide por la función, no por la forma visual** («¿para qué compra esto el comprador?»,
  Shopify); el producto necesita una **clave de familia** sin color, animal ni talla.
- **«Mismo proveedor» solo como *cannot-link* suave**, porque los proveedores publican variantes por separado.
- **kNN con k ≥ tamaño máximo de clúster** y búsqueda exacta offline; HNSW con filtro en pgvector puede devolver
  muy pocas filas.
- **Métricas:** B-cubed F1 como principal; pairwise P/R como secundaria; y el error en el número de proveedores
  distintos por producto como métrica de negocio. Gold set por clústeres completos (~60 estratificados).
- Contendientes para después: *correlation clustering* / Leiden-CPM sobre probabilidades calibradas, MCL, y el
  LLM como **crítico de clústeres** en lugar de desempate de pares.

**Adoptado:** average-linkage exacto sobre la fusión 0.6·visual + 0.4·título con corte 0.85 y cannot-link suave
de proveedor (D-040, D-014), medido en el estudio de similitud (tamaño máximo de clúster 19 frente a 2,039 con
componentes conexas, H-046, H-047); dos niveles FAMILY ⊇ PRODUCT (D-013); vetos por juez y por humano
([cluster-v2.md](cluster-v2.md)); kNN exacto en numpy (D-101).

**Pendiente:** B-cubed contra un gold set humano; comparar con Leiden-CPM y MCL; LLM crítico de clústeres.

### 03 · Clasificación y entendimiento del concepto de producto

**Conclusiones principales:**

- **El 0/3000 del clasificador v1 era un fallo de la tubería, no del modelo:** los cuatro modelos locales
  devolvieron JSON válido 5/5 con el esquema JSON en `format` de Ollama (H-020).
- **Extraer una ficha de concepto, no «clasificar el título»:** función, dominio de uso de una lista cerrada,
  usuario y variantes en campos propios, para que las variantes no partan el concepto.
- **`qwen3:8b` (`think:false`) fue el único que resolvió bien los 5 casos de prueba**; gemma3:4b es más rápido
  pero no fusionó variantes.
- **Canonizar después de extraer** (embeber los conceptos con bge-m3 y agrupar dentro de cada dominio), porque el
  LLM genera sinónimos.
- **Clasificación plana y ejemplos few-shot** pesan más que la jerarquía; la **confianza verbalizada no sirve**
  (qwen3 dijo «alta» en 8/8 títulos difíciles con 4 errores): hay que medir acuerdo entre modelos.
- La imagen ayuda con el **tipo** y con títulos crípticos, no con la **función**.

**Adoptado:** ficha con 25 dominios fijos impuestos por `enum` y «nunca adivinar» (D-050); claves cortas en la
salida (D-051); qwen3:8b por defecto para la corrida masiva (D-055, que modifica D-011); canonización por dominio y
propagación kNN conservadora (D-058); acuerdo entre modelos con `compare_concepts` (κ 0.746 en dominio, H-055).

**Pendiente:** corrida completa (≈ 15.1 h de GPU, H-058); mapear conceptos a la Google Product Taxonomy en
español; pasada con VLM para títulos crípticos; destilar las etiquetas a un clasificador ligero; revisión humana
de ~300–385 fichas (H-059).

### 04 · Estadística de saturación y criterio de ganador

**Conclusiones principales:**

- **Una muestra aleatoria no puede certificar un ganador; solo puede descartarlo.** Con una fracción de muestreo
  de ≈ 0.12, un concepto visto con 1 proveedor tiene solo 31–49 % de probabilidad de tener realmente ≤ 2; ver
  k ≥ 3 proveedores distintos sí prueba saturación (salvo sobre-fusión) (H-017).
- **Sustituir la regla binaria por P(S ≤ 2 | datos)**, con un modelo binomial de adelgazamiento y un prior
  Binomial Negativa ajustado por empirical Bayes.
- **Publicar ganadores controlando la FDR bayesiana** y **ordenar por una cota conservadora**, no por el conteo
  puntual.
- **Propagar el error del clustering:** K̃ = Binom(K, ρ) + Poisson(λ), con ρ y λ estimados a nivel proveedor.
- **Validar contra la búsqueda de Dropi** con una sonda estratificada; medir la completitud del scrape con
  Good–Turing / Chao1 y estimar el tamaño del catálogo por captura–recaptura.
- **El umbral ≤ 2 tiene respaldo económico:** Bresnahan & Reiss (1991) y Baye, Morgan & Scholten (2004).
- **Filtrar no-productos** antes de contar.

**Adoptado:** diseño en dos fases (D-009); P(S≤2), S₉₀, FDR bayesiana, orden por cota conservadora y el modelo de
error de clustering con «ancla» y unidades pendientes explícitas ([winners-v2.md](winners-v2.md)); filtro de
no-productos en la higiene (D-034).

**Pendiente (bloqueado por el acceso a Dropi, D-008):** la sonda de verdad contra la búsqueda de Dropi, la
cobertura del scrape y la estimación del tamaño del catálogo; mientras tanto los P(S≤2) usan π = 1, es decir,
saturación **dentro de lo scrapeado**.

---

## Parte 2 · Problemas originales del proyecto (v1) y su bibliografía

### Problema 1 · Emparejar productos de grano fino con un backbone visual genérico

**La barrera.** Un backbone visual de propósito general (SigLIP) entiende «mochila» como concepto amplio, pero
**no** separa las muchas sub-variantes casi idénticas del mismo producto que conviven en un marketplace. El coseno
entre dos variantes *distintas* sale demasiado alto, así que los vecinos visuales ingenuos fusionan de más.

**Enfoques estudiados.**
- Una **proyección lineal entrenada** sobre el backbone congelado, para especializar el espacio sin afinar toda
  la torre.
- **Aprendizaje contrastivo supervisado (SupCon)** con **muestreo consciente de la fuente**: dos listados del
  *mismo proveedor* casi nunca son el mismo SKU físico, así que sirven como negativos en el lote.
- **Conditional Similarity Networks** para aprender una «personalidad por concepto» a partir de los datos.

**Fuentes.**
- Caron et al., *Emerging Properties in Self-Supervised Vision Transformers (DINO)*, FAIR 2021 — arXiv:2104.14294.
- Peeters & Bizer, *Supervised Contrastive Learning for Product Matching*, 2022 — arXiv:2202.02098 (source-aware sampling; SOTA en Abt-Buy / Amazon-Google / WDC).
- Khosla et al., *Supervised Contrastive Learning*, 2020 — arXiv:2004.11362.
- Veit et al., *Conditional Similarity Networks*, CVPR 2017 — arXiv:1603.07810.
- Zhai et al., *Sigmoid Loss for Language Image Pre-Training (SigLIP)*, 2023 — arXiv:2303.15343.

**Estado en v2.** No se entrenó ninguna proyección: el v2 usa SigLIP congelado como señal principal (AUC 0.975
sin circularidad, H-043) y resuelve las variantes con el título, el pHash y el juez. La hipótesis «mismo proveedor
⇒ producto distinto» se midió y **falla en parte** en Dropi (variantes y re-publicaciones, H-042), por eso el v2
la usa como *cannot-link* suave y no como negativo duro. Revisión 01 §2.1 y §5 amplían estas fuentes.

---

### Problema 2 · Etiquetas sin un corpus etiquetado (arranque en frío)

**La barrera.** No existe un conjunto con verdad de campo «estos dos listados son el mismo producto» para un
marketplace nuevo.

**Enfoque del v1.** **Supervisión débil**: positivos ruidosos por título exacto y SKU/EAN entre proveedores
*distintos*, y negativos fáciles o difíciles por mismo proveedor o baja similitud; con eso se entrenaba el
Decider (`build_decider_dataset`).

**Direcciones para mejorar la calidad de las etiquetas.**
- **Aprendizaje activo** sobre la zona gris del modelo.
- **Propagación de etiquetas** sobre el grafo kNN de embeddings.

**Fuentes.** Las referencias de aprendizaje activo, supervisión débil (ZeroER, Splink) y etiquetado con LLM/VLM
están en la revisión 01 §6 y en su [bibliografía](research/01-product-matching-sota.md#9-bibliografía).

**Estado en v2.** La auditoría mostró que las etiquetas débiles del v1 eran circulares (111 filas, H-008). El v2
calibra umbrales con **etiquetas gratuitas independientes de la señal que se calibra** (título idéntico, misma
foto por pHash, mismo proveedor) en el [estudio de similitud](evidencia/2026-09-24-similarity-study.md) y en los
[hashes](evidencia/2026-09-24-image-hashes.md) (939 pares positivos, H-082), y recoge etiquetas humanas con la
pantalla de revisión, cuyas colas `gray` y `random` implementan el muestreo para aprendizaje activo y evaluación
sin sesgo (D-113, D-115).

---

### Problema 3 · Resolución de entidades como modelo por pares (el Decider)

**Enfoque del v1.** Tratar «¿mismo producto físico?» como **clasificación binaria por pares** con ~22 features
(coseno del centroide visual, distancias por imagen, coseno de texto, ratio de precio, peso y dimensiones,
proveedor, categorías, códigos), puntuadas con **LightGBM** y unidas en clústeres con **componentes conexas**; la
zona gris iba a un árbitro LLM local o a revisión humana. Detalle: [the-decider.md](the-decider.md).

**Fuentes.**
- Konda et al., *Magellan: Toward Building Entity Matching Management Systems*, VLDB 2016 (pipeline blocking → emparejamiento por pares).
- Mudgal et al., *Deep Learning for Entity Matching*, SIGMOD 2018.
- Ke et al., *LightGBM: A Highly Efficient Gradient Boosting Decision Tree*, NeurIPS 2017.

**Estado en v2.** El Decider no se usa (H-008, H-009); las componentes conexas se reemplazaron por
average-linkage con vetos (H-046, H-047, D-040). La revisión 02 §1 y su
[bibliografía](research/02-clustering-jerarquico-para-resolucion-de-entidades.md#bibliografía) cubren las
alternativas (HAC, correlation clustering, MCL, Leiden-CPM).

---

### Problema 4 · Evaluación honesta del clustering

**La barrera.** Es fácil engañarse con la calidad de un clustering; la exactitud por pares oculta la sobre- y la
sub-fusión.

**Enfoque previsto en el v1.** Un **conjunto de evaluación** de pares etiquetados a mano y **métricas a nivel de
clúster** (B-cubed, CEAFE) en lugar de la exactitud por pares, más un análisis de fuga de etiqueta.

**Fuentes.**
- Bagga & Baldwin, *Algorithms for scoring coreference chains (B-cubed)*, 1998.
- Luo, *On Coreference Resolution Performance Metrics (CEAF)*, HLT/EMNLP 2005.
- Amigó et al., *A comparison of extrinsic clustering evaluation metrics based on formal constraints*, Information Retrieval 2009.

**Estado en v2.** La evaluación del v1 **nunca se ejecutó** contra verdad de campo (H-015). El v2 todavía no
tiene gold set humano (H-144): las etiquetas de la pantalla de revisión son su semilla, con la semántica de D-115
(SAME/VARIANT positivos, DIFFERENT negativo, UNSURE fuera). La revisión 02 §3 recomienda B-cubed como métrica
principal y un gold set por clústeres completos.

---

### Problema 5 · La saturación del mercado como señal de oportunidad

**Enfoque del v1.** Tomar el **número de proveedores distintos** que venden un concepto como señal central de
saturación, mezclarlo con el margen en un `winner_score` y cruzarlo con la **demanda externa** en un
`market_opportunity_score`. Detalle: [saturation-detection.md](saturation-detection.md).

**Estado en v2.** El v1 contaba listados, no proveedores, y cualquier clúster de un listado salía candidato (H-011,
H-007). El v2 aplica la revisión 04: P(S≤2), cota superior S₉₀, FDR bayesiana y estado de verificación
([winners-v2.md](winners-v2.md)); la demanda externa queda fuera hasta que existan series de stock. Bibliografía:
[revisión 04](research/04-estadistica-de-saturacion-y-criterio-de-ganador.md#bibliografía).

---

## Bibliografía completa

Cada revisión trae su tabla de referencias con URL:

- [01 · Bibliografía](research/01-product-matching-sota.md#9-bibliografía)
- [02 · Bibliografía](research/02-clustering-jerarquico-para-resolucion-de-entidades.md#bibliografía)
- [03 · Bibliografía](research/03-clasificacion-y-entendimiento-de-concepto-de-producto.md#bibliografía)
- [04 · Bibliografía](research/04-estadistica-de-saturacion-y-criterio-de-ganador.md#bibliografía)

_Las citas son a publicaciones públicas; nada de lo anterior es específico de un solo marketplace salvo las
mediciones sobre Dropi, que citan su evidencia._
