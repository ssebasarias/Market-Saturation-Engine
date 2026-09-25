# Evidencia · Estudio de calibración de similitud para el nuevo clustering (agente-similitud, 2026-09-24)

> **Qué es:** un estudio empírico, sobre los 25,958 productos reales de `mse_dev`, para diseñar la nueva etapa de clustering. Pregunta central: qué señales separan «el mismo producto físico vendido por proveedores distintos» de «productos distintos», con qué umbrales, y cuánto encadenan las componentes conexas.
> **Cómo se hizo:** con un script reproducible, `scripts/similarity_study.py`, que **solo lee** la base de datos (la sesión se abre con `read_only = True`).
> **Trazabilidad:** todo número de este informe sale de un archivo generado por el script en `docs/evidencia/similarity-study/`. Cada cifra cita su fuente con esta notación:
> - (Tn) = tabla n de [`tablas.md`](similarity-study/tablas.md).
> - (C10) = [`componentes_top10.md`](similarity-study/componentes_top10.md).
> - (CL) = [`proxies_casos_limite.md`](similarity-study/proxies_casos_limite.md).
> - (Fn) = gráfica `similarity-study/NN_*.png`.

## Cómo reproducir

```bash
# desde la raíz del repo (worktree feat/similarity-study), BD docker en 127.0.0.1:5434
py scripts/similarity_study.py                 # corrida completa (la usada en este informe)
py scripts/similarity_study.py --sample 3000   # corrida rápida (~1 min con caché)
py scripts/similarity_study.py --help
```

- **Corrida usada:** `py scripts/similarity_study.py` sin argumentos, semilla 42, en frío (caché borrada antes).
- **Duración:** **577.3 s** (T13). Incluye:
  - cargar la BD;
  - calcular 2 × 25,958 embeddings solo-título en CPU;
  - kNN exactos;
  - descargar 3,000 imágenes para el pHash.
- **Caché:** `docs/evidencia/similarity-study/cache/` (en `.gitignore`). Guarda el snapshot de la BD, los embeddings, los kNN y los pHash. Una segunda corrida tarda unos 100 s (medido aparte, no aparece en T13).
- **Dependencias:** las del repo, más `matplotlib`, `imagehash` y `sentence-transformers`. El modelo es `paraphrase-multilingual-MiniLM-L12-v2`, el mismo de `ai_utils.py`.
- **Determinismo:** dos corridas completas dieron las mismas cifras en todas las tablas salvo T13 (tiempos).

## Resumen ejecutivo

1. **La señal visual es la principal:** AUC 0.975 [0.963–0.987] sin circularidad (E2, T7).
   - El umbral que da recall 0.90 es **vis ≥ 0.833**, con FPR 2.5 % (T9).
   - El coseno máximo imagen-imagen no mejora al centroide: AUC 0.969 (T7).
2. **El vector de texto almacenado casi no sirve para emparejar:** AUC 0.747, frente a **0.928** del embedding solo-título (E2, T7).
   - El 64 % de sus entradas (16,615/25,958) contiene HTML (T0).
   - Sus vecinos son del mismo proveedor casi el doble de veces que los del título (0.172 vs 0.094, T3).
   - **Recomendación:** reemplazarlo por un embedding solo-título (D-042).
3. **La zona gris visual es ancha:** [0.783, 0.953) (T11).
   - Contiene **171,792 pares entre proveedores**, que tocan 14,360 productos.
   - Aun después de resolver con el título, quedan **121,034** pares para un árbitro con la definición estricta.
   - Según cómo se definan los bordes, la cifra va de 12,337 a 121,034 (T11b).
   - Arbitrar todo no es viable; hay que priorizar (D-041).
4. **Las componentes conexas encadenan de forma grave** (T12, C10):
   - Con vis ≥ 0.85, una sola componente reúne **2,039 productos de 617 proveedores**: organizadores, medias, hervidoras, compresores…
   - Las reglas fusionadas con mejor F1 por pares producen una componente gigante de **11,936–18,228 productos**. Todas aceptan aristas con vis < 0.80 si el título coincide moderadamente. Entre ellas está f_max ≥ 0.825.
   - Incluso la regla escalonada de alta precisión (exige ttl ≥ 0.95 por debajo de vis 0.87) llega a una componente de 445.
5. **El average-linkage elimina el encadenamiento** (T12, C10):
   - Solo visual, τ = 0.85: máximo 90.
   - Con cannot-link suave entre listados del mismo proveedor: máximo **39** a 0.85 y **23** a 0.90.
   - Sobre la fusión 0.6·vis + 0.4·ttl con cannot-link a c = 0.85: máximo **19**. Los clústeres son de producto coherentes: «Proyector astronauta», «Cepillo secador one step», «Gorro gel migraña».
   - Es la configuración propuesta (D-040).
6. **La precisión real depende del prior, y el prior es bajo** (T9b):
   - Con un FPR de ~1 %, vis ≥ 0.90 da precisión 0.581 si solo el 2 % de los pares candidatos son el mismo producto.
   - En las mismas condiciones, la fusión f_w64 ≥ 0.90 da 0.876.
   - La hoja de revisión (`review_pairs.csv`, 120 pares) existe para medir ese prior.
7. **pHash:** es preciso pero de cobertura mínima (T6). Solo el **4 %** de los pares entre proveedores con vis ≥ 0.95 tiene la imagen principal casi idéntica (hamming ≤ 4), y el **0 %** por debajo de 0.95. Vale la pena solo si se calcula gratis dentro del vectorizador (D-043).
8. **Variantes e imágenes plantilla del mismo proveedor** (T7, CL, T12):
   - Los visuales no distinguen las variantes de un proveedor de los duplicados entre proveedores: AUC POS_T↔VAR = 0.638.
   - Hay proveedores que reutilizan la misma imagen en productos distintos (vis = 1.000).
   - Contar listados infla la competencia entre 1.43× y 1.79× en los métodos visuales sin cannot-link, y hasta 2.08× con reglas fusionadas y componentes conexas.
   - Hay que contar **proveedores distintos** (D-044).

## 1. Datos y señales

Datos (T0):
- 25,958 productos de 3,574 proveedores.
- 19,407 con centroide visual SigLIP. Los 6,551 restantes no tienen visual y solo pueden emparejarse por texto.
- 45,499 embeddings por imagen.
- 63,700 imágenes de galería.

Señales por par:

| señal | definición |
|---|---|
| `vis` | coseno del centroide visual |
| `vis_img_max` | máximo coseno entre las imágenes de ambos productos |
| `txt` | coseno del vector almacenado (título + HTML[:500] + atributos) |
| `ttl` | coseno de un embedding **solo-título** recalculado: minúsculas, sin códigos alfanuméricos largos (2,137 títulos cambian, T0) |
| `ttl_raw` | igual que `ttl`, pero sin quitar códigos |
| `jac` | Jaccard de tokens informativos del título (sin tildes, sin stopwords ni palabras de marketing) |
| `price` | min/max del precio de venta |
| `f_mean`, `f_min`, `f_w64`, `f_max` | fusiones de vis y ttl (media, mínimo, 0.6·vis + 0.4·ttl, máximo) |
| `f_w64_txt` | 0.6·vis + 0.4·txt, aproximación al puntaje del clusterizador legado |

## 2. Grafos kNN: distribuciones de similitud y grado (T1, T2, F01, F02)

**Top-30 (T1):** el vecino más cercano en visual tiene una mediana de coseno de 0.885; el décimo, 0.781; el trigésimo, 0.736. Los tres espacios tienen «hubs»:

| espacio | nodos cuyo vecino 30 ya supera 0.85 | … supera 0.90 |
|---|---|---|
| vis | 4.1 % | 0.7 % |
| txt | 4.8 % | 2.2 % |

En esos nodos, el top-30 **trunca** aristas válidas. Para el bloqueo conviene un umbral exacto, o un k mayor en los hubs.

**Grado exacto del grafo visual (T2), usando todos los pares:**

| τ | grado medio | p99 | máximo | productos aislados |
|---|---|---|---|---|
| 0.85 | 6.09 | 50 | 91 | 35.9 % |
| 0.90 | 2.60 | 24 | 84 | 56.1 % |

Otras cifras de tamaño:
- Hay 1,838,545 pares entre proveedores con vis ≥ 0.70, de un total de 187,088,223 pares entre proveedores (T11).
- El conjunto candidato C es la unión de todos los pares con vis ≥ 0.70 y de los kNN30 visual, de texto almacenado y de ambos solo-título. Contiene 2,929,894 pares entre proveedores (T11).
- C cubre 689 de los 700 positivos de evaluación (98.4 %, T5).
- El kNN30 visual encuentra 301 de 308 positivos por título (97.7 %) y 174 de 190 positivos por imagen (91.6 %, T5).

## 3. Texto almacenado vs solo-título (T3, T7, F03)

La comparación justa usa positivos definidos por imagen (POS_I). Así la definición no depende del texto.

| métrica | txt almacenado | ttl solo-título | ttl_raw |
|---|---|---|---|
| vecinos@10 del mismo proveedor (menos es mejor, T3) | 0.172 | **0.094** | 0.099 |
| recall@10 de POS_I (T3) | 0.595 | **0.740** | 0.740 |
| recall@30 de POS_I (T3) | 0.652 | **0.806** | 0.802 |
| AUC POS_I*↔NEG_CAT (T7) | 0.749 | **0.929** | 0.925 |
| AUC E2 (T7) | 0.747 | **0.928** | 0.924 |
| AUC E1 (T7) | 0.598 | **0.940** | 0.938 |

Lectura:
- El HTML (plantillas del proveedor, textos de envío) acerca listados **del mismo proveedor**, no del mismo producto.
- **Quitar códigos no aporta:** la diferencia de AUC es de 0.004 y los intervalos se solapan. Además fusiona modelos distintos: «Reloj Naviforce Original Nf5062» y «… Nf9258» quedan con ttl = 1.000 (CL, tabla NEG_CAT).
- **El Jaccard de tokens es la mejor señal textual sin circularidad:** AUC E2 0.962 (T7). Con jac ≥ 0.81 el FPR es 0.0000 y el recall 0.508 (T8.E2.jac), así que sirve como evidencia fuerte de coincidencia.

## 4. Etiquetas gratuitas (proxies): qué rinden y cuánto ruido tienen (T4, T5, T6, CL)

**Positivos (entre proveedores):**

- **POS_T — título normalizado idéntico.** La normalización es NFKC, minúsculas, sin tildes ni puntuación y espacios colapsados.
  - 1,070 pares crudos. Tras los filtros quedan 913 «laxos» y **582 «estrictos»**, en 447 grupos (T4).
  - Filtros: ruido «envío prioritario» (120 pares), títulos de menos de 2 tokens informativos, y grupos de más de 10 proveedores (genéricos).
  - «Estricto» significa 3 o más tokens informativos, o un token con dígito. Se toman como máximo 45 pares por grupo.
  - Solo 308 tienen visual en ambos lados (T5).
- **POS_F — mismo archivo de imagen.** Se compara el nombre original sin la marca temporal de subida de Dropi, y solo si es distintivo: contiene fecha/hora, un identificador largo o 2 o más palabras descriptivas.
  - 293 archivos compartidos generan **150 pares**; 91 de ellos comparten la imagen principal (T4).
  - Con el basename completo idéntico solo hay **7** pares, así que el criterio literal «mismo urlS3» es casi inútil: Dropi antepone un timestamp por subida.
- **POS_H — pHash casi idéntico de la imagen principal.**
  - Muestra de 3,000 productos: 2,944 descargas correctas, 56 errores y 439.8 kB de media por imagen (T4).
  - La muestra se estratificó por banda visual y se completó con productos de POS_T, de POS_F y al azar.
  - Resultado: **140 pares** con hamming ≤ 4, de ellos 123 idénticos.
- **POS_I = POS_F ∪ POS_H.** Son 227 pares; 190 con visual (T5).
  - **Ruido:** hay pares que comparten una imagen genérica o de plantilla pero son productos sin relación. Ejemplos: «FLORA LIV» ↔ «Rallador de queso», vis 0.325; «URO PROBIOTICOS» ↔ «OLIGO 400G» (CL).
  - Por eso E2 usa **POS_I\* = POS_I con vis ≥ 0.75**: 170 pares (T5).
  - Filtrar por lo visual no sesga las señales textuales, que es para lo único que se usa POS_I en E2 (bajo independencia condicional).
  - La columna «POS_I sin filtrar» de T7 muestra la sensibilidad: `ttl` baja de 0.928 a 0.879.

**Negativos (mismo proveedor, dentro del conjunto candidato C):** hay 166,635 pares (T4). El supuesto «mismo proveedor ⇒ distinto» **es falso para una parte**, así que se separan:

- **VAR — variantes** (misma talla/color): 1,941 pares con título idéntico, o idéntico al quitar tallas, colores y números de 1–2 dígitos.
  - Ejemplo: el proveedor 13296 con «JOGGER HOMBRE NEGRO S/M/L».
  - **No se usan como negativos.**
- **DIFF — título distinto** (Jaccard de tokens núcleo ≤ 0.2): 138,517 pares. Es circular para las señales de texto.
- **CAT — categorías Dropi disjuntas** (sin «Otro» y otras genéricas): 25,427 pares.
  - Es independiente del título y de la imagen.
  - El 94.9 % de estos pares (24,128) también es DIFF (T4), lo que valida cruzadamente los dos proxies.
- Se toman como máximo 2,000 pares por proveedor para diversificar: 57,479 DIFF y 12,796 CAT usados (T4).

**Cuidado con los negativos del mismo proveedor (CL):**
- Hay proveedores que usan **la misma imagen** para listados distintos: el 127604 con combos de bisutería, el 205052 con «RM X5», «Nb clic y compra.», «AW UPC», todos con vis = 1.000.
- Esos pares son negativos «duros» reales. Explican que el q99 de vis en NEG sea 0.953 (T11).

**Artefacto de muestreo:** la densidad de NEG en vis tiene un pico en 0.70 (F04, F07). Se debe a que C contiene todos los pares por encima de 0.70 y solo pares kNN por debajo. Los umbrales relevantes (≥ 0.78) no se ven afectados.

## 5. Separabilidad

### 5.1 Dos esquemas de evaluación, porque los proxies son circulares

- **E1 (empírico):** POS = POS_T ∪ POS_I contra NEG = DIFF ∪ CAT.
  - Es circular: POS_T favorece al texto, POS_I a lo visual, DIFF al texto.
- **E2 (compuesto, sin circularidad):** asume independencia condicional de las modalidades dado «match».
  - 20,000 positivos sintéticos. Las señales visuales se toman de POS_T (definido por texto) y las textuales de POS_I* (definido por imagen).
  - Negativos = CAT, definido por categorías, independiente de ambas modalidades.
  - El IC usa el n efectivo de cada fuente (T7).
- **Precisión:** se reporta con prior balanceado π = 0.5. La «precisión natural» de E2 no es interpretable. Para priors realistas, ver §5.5.

### 5.2 AUC (T7, F05) y distribuciones (F04)

| señal | AUC E1 | AUC E2 | nota |
|---|---|---|---|
| `vis` | 0.928 | **0.975** | POS_T↔NEG_CAT 0.974 (no circular) |
| `vis_img_max` | 0.910 | 0.969 | no mejora al centroide |
| `ttl` | 0.940 | 0.928 | POS_I*↔NEG_CAT 0.929 |
| `jac` | 0.966 | 0.962 | mejor señal textual |
| `txt` | 0.598 | 0.747 | débil |
| `price` | 0.699 | 0.776 | solo útil como veto débil |
| `f_w64` | 0.961 | **0.986** | |
| `f_max` | 0.961 | **0.990** | pero encadena, ver §6 |
| `f_min` | 0.940 | 0.933 | el AND pierde recall |
| `f_w64_txt` (≈ legado) | 0.851 | 0.955 | peor que la fusión con título |

Frente a VAR, lo visual casi no discrimina: POS_T↔VAR = 0.638 (T7). Las variantes de un proveedor se ven como duplicados entre proveedores.

### 5.3 Mejor umbral único (T8, T9, F06)

- **vis (E2):**
  - Por F1: umbral 0.785 (F1 0.949, recall 0.953, FPR 5.4 %).
  - **Precisión con recall 0.90:** umbral **0.833**, precisión 0.973, FPR 2.52 %.
  - A 0.90: recall 0.692, FPR 1.02 %.
  - A 0.95: recall 0.388 (T8.E2.vis).
- **ttl (E2):**
  - Por F1: umbral 0.620 (F1 0.873).
  - Con ttl ≥ 0.95: recall 0.565, FPR 0.16 % (T8.E2.ttl). Es un buen criterio de aceptación, no de rechazo.
- **f_w64 (E2):**
  - Por F1: umbral 0.690 (F1 0.939).
  - Con recall 0.90: umbral 0.735, FPR 3.3 % (T9).
  - A 0.85: recall 0.739, FPR 0.60 %.

### 5.4 Zona gris visual (T11, T11b, T14, F07)

- **Definición:** desde q05 de vis en POS_T hasta q99 de vis en NEG, es decir **[0.783, 0.953)**.
  - Por debajo de 0.783 cae el 5 % de los duplicados por título, que son productos iguales con fotos distintas. Ejemplos: «AUDIFONOS F9», vis 0.778; «CEPILLO SECADOR 5 EN 1», 0.771 (CL).
  - Por encima de 0.953 solo queda el 1 % de los negativos.
- **Tamaño:**
  - **171,792** pares entre proveedores sobre todos los pares, y 172,482 dentro de C, que tocan 14,360 productos.
  - Por encima de la banda hay 3,447 (T11).
- **Resolución por título dentro de la banda:**
  - Se aceptan los pares con ttl ≥ 0.867 (q99 de NEG_CAT): 5,264.
  - Se rechazan los pares con ttl < 0.329 (q05 de POS_I*): 46,184.
  - **Quedan 121,034 para el árbitro.**
- **Sensibilidad (T11b):** con bordes q10/q95 y rechazo a q10 de POS_I*, la banda es [0.833, 0.860) y quedan **12,337**. La carga del árbitro va de 12 k a 121 k pares, según cuánto recall se quiera conservar.
- **Sin etiquetas (T14):** incluso con vis en [0.95, 1.00], solo el 17.5 % de los pares tiene ttl ≥ 0.867 y el 24.8 % tiene ttl < 0.5.
  - Una similitud visual muy alta con títulos distintos es frecuente. Puede ser el mismo producto con otro nombre, o productos parecidos.
  - Solo la revisión etiquetada puede decir en qué proporción.
- **pHash en la banda (T11):** de los 104 pares POS_H con visual, 90 están por encima de la banda, 13 dentro y 1 por debajo.

### 5.5 Precisión según el prior de coincidencias (T9b)

Entre pares candidatos entre proveedores, la fracción π de verdaderos duplicados es desconocida y seguramente pequeña. Con π = 0.02:

| regla | precisión con π = 0.02 |
|---|---|
| vis ≥ 0.85 | 0.466 |
| vis ≥ 0.90 | 0.581 |
| vis ≥ 0.95 | 0.656 |
| **f_w64 ≥ 0.85** | **0.714** |
| **f_w64 ≥ 0.90** | **0.876** |
| ttl ≥ 0.95 | 0.875 |

**La fusión con el título es lo que hace viable la precisión con priors bajos.**

### 5.6 Reglas de 2 señales (T10, F08)

- **E2, mejor por F1:** `f_max ≥ 0.825` (F1 0.970, recall 0.977, FPR 3.9 %). E1 coincide en la familia (`f_max ≥ 0.895`).
- **E2, mejor precisión con recall ≥ 0.90:** `vis ≥ 0.87 O (vis ≥ 0.75 Y ttl ≥ 0.95)` (recall 0.905, FPR 1.66 %, precisión π = 0.5 0.982).
- **Las reglas AND** (`vis ≥ 0.77 Y ttl ≥ 0.31`, F1 0.934) pierden recall de forma multiplicativa: exigir las dos señales rechaza los duplicados con título distinto.
- **Estas cifras son por pares.** En §6 se ve que, aplicadas con componentes conexas, las reglas con mejor F1 son **las que más encadenan**. Una regla debe elegirse junto con el algoritmo de clustering.

## 6. Diagnóstico de encadenamiento (T12, C10, F09)

Solo se cuentan clústeres de tamaño ≥ 2. «Pureza» es la fracción de clústeres en los que ningún proveedor repite.

| método | τ / c | clústeres | productos | máx | p99 | >50 | pureza | listados/prov. |
|---|---|---|---|---|---|---|---|---|
| single-link (CC) vis | 0.85 | 1,418 | 12,436 | **2,039** | 73.8 | 20 | 0.537 | 1.73 |
| single-link (CC) vis | 0.90 | 1,745 | 8,519 | 105 | 35.0 | 13 | 0.606 | 1.67 |
| kNN mutuo (k=10) vis | 0.85 | 1,677 | 12,085 | 471 | 57.7 | 22 | 0.524 | 1.79 |
| single-link sin aristas mismo proveedor | 0.85 | 1,062 | 10,436 | 1,190 | 83.3 | 21 | 0.789 | 1.14 |
| average-linkage vis | 0.85 | 2,744 | 11,411 | 90 | 25.0 | 1 | 0.603 | 1.61 |
| average-linkage vis | 0.90 | 2,262 | 7,821 | 82 | 16.0 | 1 | 0.672 | 1.50 |
| average-linkage vis + cannot-link suave | 0.85 | 2,394 | 9,172 | **39** | 21.1 | 0 | 0.983 | 1.00 |
| average-linkage vis + cannot-link suave | 0.90 | 1,787 | 6,140 | **23** | 14.0 | 0 | 0.997 | 1.00 |
| average-linkage fusión 0.6·vis+0.4·ttl | 0.88 | 1,844 | 4,947 | 22 | 9.0 | 0 | 0.676 | 1.47 |
| **average-linkage fusión + cannot-link suave** | **0.85** | 1,751 | 5,138 | **19** | 10.0 | 0 | 1.000 | 1.00 |
| average-linkage fusión + cannot-link suave | 0.88 | 1,326 | 3,556 | 15 | 8.0 | 0 | 1.000 | 1.00 |
| regla F1 `f_max ≥ 0.825` + CC | – | 759 | 20,590 | **18,228** | 14.0 | 3 | 0.523 | 1.66 |
| `vis ≥ 0.77 Y ttl ≥ 0.31` + CC | – | 489 | 16,120 | **14,203** | 24.4 | 3 | 0.393 | 2.08 |
| escalonada F1 + CC | – | 796 | 14,983 | 11,936 | 34.3 | 5 | 0.466 | 1.86 |
| escalonada P@R90 + CC | – | 1,681 | 11,319 | 445 | 68.4 | 27 | 0.537 | 1.73 |

Lectura:

- **El encadenamiento es real y grave.** Con single-link a 0.85, el clúster 1 tiene 2,039 productos de 617 proveedores y mezcla organizadores, medias, una hervidora, una pistola de pintura y una báscula. El 2 tiene 1,047 productos: audífonos, cortapelos, bolsos, bebederos (C10).
  - Es el mismo fenómeno que el clúster «Arctic Air» del seed (auditoría §3).
- **El kNN mutuo solo alivia:** el máximo baja de 2,039 a 471 a 0.85.
- **El average-linkage** limita el tamaño (máximo 90 a 0.85) y **se calcula exacto y barato.** Todo clúster average-link a τ está dentro de una componente del grafo ≥ τ, y la mayor de esas componentes tiene 2,039 nodos a 0.85 y 130 en la fusión a 0.85 (`metrics.json`, `fusion_componente_previa_max`).
- **Sin cannot-link**, los clústeres mezclan catálogos de un solo proveedor con imágenes plantilla. Ejemplos a 0.85 (C10): el proveedor 32448 con 90 cuadros/lienzos distintos y el 118707 con 35 promociones de perfumes. La pureza no pasa de 0.603–0.744.
- **Con cannot-link suave** (+1.0 de distancia entre listados del mismo proveedor), la pureza es ≈ 1 por construcción. Lo informativo es el tamaño: máximo 39 → 23.
- **Granularidad:** con visual solo a 0.90 salen **líneas de producto** (C10): «Corrector de postura» con 23 proveedores y modelos distintos, «Marcadores» x48 junto a x120.
  - Con la fusión a 0.85 salen **productos**: «Proyector astronauta» (19 proveedores), «Cepillo secador one step», «Gorro gel migraña», «Cepillo secador aguacate» (C10).
- **Contar listados infla la competencia** entre 1.43× y 1.79× en los métodos visuales sin cannot-link, y entre 1.66× y 2.08× con reglas fusionadas y componentes conexas (columna «listados/prov.»).

## 7. Hoja de revisión (`similarity-study/review_pairs.csv`)

- **Contenido:** 120 pares entre proveedores, 30 por cada banda visual: [0.80–0.85), [0.85–0.90), [0.90–0.95) y [0.95–1.00].
  - Muestreo aleatorio con semilla 42.
  - Columnas: ids, títulos, proveedores, precios, URLs de imagen (ya normalizadas para abrirse) y todas las señales.
  - Las columnas `label` y `notas` quedan vacías. **No se etiquetó** nada.
- **Qué se puede estimar al etiquetarla** (con VLM y/o humano):
  1. el prior π por banda, que convierte T9b en precisión real;
  2. la frontera real de la zona gris;
  3. si la fusión a c = 0.85 separa bien producto de línea de producto.

## 8. Recomendaciones (propuestas; decide el orquestador)

**R1 → D-040. Algoritmo de clustering.** Reemplazar las componentes conexas por **average-linkage (UPGMA) exacto**, calculado dentro de cada componente del grafo de pares ≥ c.
- Similitud: **s = 0.6·vis + 0.4·ttl**.
- **Cannot-link suave** entre listados del mismo proveedor (+1.0 de distancia).
- **Corte c = 0.85** para el nivel «producto» y 0.88 si se busca un SKU más estricto.
- Comportamiento esperado: unos 1,751 clústeres multi-proveedor que cubren unos 5,138 productos, con máximo 19 y p99 10 (T12).
- Las componentes conexas quedan solo como diagnóstico, con alarma si una componente supera 50 productos.
- Alternativa solo-visual, que cubre más productos: average-linkage + cannot-link a τ = 0.90 (1,787 clústeres, 6,140 productos, máximo 23).
- Los 6,551 productos sin visual necesitan un camino solo-texto. Por T9b: ttl ≥ 0.95, o jac ≥ 0.81.

**R2 → D-041. Umbrales por pares y zona gris.**
- **Aceptar automáticamente** si se cumple alguna de estas:
  - vis ≥ 0.953;
  - pHash ≤ 4 (cuando exista);
  - vis ∈ [0.783, 0.953) y (ttl ≥ 0.867 o jac ≥ 0.81).
- **Rechazar automáticamente** si vis < 0.783 y ttl < 0.95 (la regla escalonada P@R90 de T10 usa 0.75/0.87/0.95).
- **Árbitro** (VLM con las dos imágenes y los títulos) para el resto de la banda. Son de 12 k a 121 k pares (T11b), **así que hay que priorizar:**
  1. primero los pares que tocan clústeres candidatos a «ganador» (pocos proveedores), porque el fallo principal de la auditoría es que un duplicado no resuelto se convierte en ganador falso;
  2. el resto, en lotes.
- Todos los umbrales se re-calibran con `review_pairs.csv` etiquetado.

**R3 → D-042. Texto.**
- **Dejar de usar** el vector almacenado (título + HTML + atributos) para emparejar: AUC 0.747 frente a 0.928 (T7).
- Usar un embedding **solo-título** con MiniLM y normalización mínima: NFKC, minúsculas, espacios.
- **No quitar códigos alfanuméricos**: la diferencia es nula (0.929 vs 0.925) y la eliminación fusiona modelos distintos (Naviforce, CL).
- Añadir el **Jaccard de tokens** como señal de alta precisión (T7, T8.E2.jac).
- Si más adelante se usa la descripción, limpiarla de HTML y embeberla aparte, nunca concatenada al título.

**R4 → D-043. pHash.**
- **No** montar una descarga separada: la etapa `2_proxies` tardó 247.8 s, casi todo en descargar 3,000 imágenes, y cada imagen pesa 439.8 kB de media (T4, T13). Extrapolado a 26 k productos serían unos 11 GB.
- Calcular pHash **dentro del vectorizador**, que ya descarga la imagen, y usarlo solo como aceptación automática (must-link).
- Su aporte marginal es pequeño: 4 % de los pares con vis ≥ 0.95 (T6), y rescata de la zona gris 13 de 104 pares con imagen idéntica (T11).

**R5 → D-044. Conteo de competidores y validación.**
- Contar **proveedores distintos** por clúster, nunca listados (T12, «listados/prov.»).
- Mantener el cannot-link suave del mismo proveedor, porque las variantes y las imágenes plantilla del mismo proveedor son indistinguibles visualmente (T7: POS_T↔VAR 0.638; CL).
- Etiquetar `review_pairs.csv` antes de congelar umbrales, y re-ejecutar este script como prueba de regresión.

## 9. Limitaciones y amenazas a la validez

- **Proxies sesgados hacia listados copiados.** Un título idéntico o una imagen idéntica suelen significar que un proveedor copió el anuncio de otro. Por eso los positivos son «fáciles».
  - El recall real con fotos y títulos independientes será menor que el medido.
  - La cola baja de POS_T en vis (CL) muestra que esos casos existen.
- **E2 supone independencia condicional** entre visual y texto dado «match».
  - En los datos hay correlación positiva (anuncios copiados), así que E2 es pesimista para las reglas AND y optimista para las OR.
  - E1, que sí conserva la correlación, lleva a las mismas conclusiones cualitativas (T7, T10).
- **Los negativos son del mismo proveedor**, que comparte estudio fotográfico y plantillas. Eso los hace más parecidos visualmente que un negativo típico entre proveedores.
  - El FPR medido probablemente **sobreestima** el FPR entre proveedores.
  - El prior π es desconocido (§5.5).
- **La muestra de pHash no es aleatoria:** está estratificada por banda visual y enriquecida con positivos. Los conteos de POS_H no se extrapolan al catálogo.
- **Las categorías Dropi las pone el proveedor** y pueden ser ruidosas. La validación cruzada con DIFF (94.9 %, T4) sugiere que CAT es fiable.
- **Nada se validó con etiquetas humanas o de VLM.** Todos los umbrales son provisionales hasta etiquetar `review_pairs.csv`.

## Archivos

- `scripts/similarity_study.py`: el script (`--help`).
- `docs/evidencia/similarity-study/tablas.md`: tablas T0–T14.
- `docs/evidencia/similarity-study/componentes_top10.md`: los 10 clústeres más grandes por método, con títulos y proveedores.
- `docs/evidencia/similarity-study/proxies_casos_limite.md`: auditoría del ruido de los proxies.
- `docs/evidencia/similarity-study/review_pairs.csv`: 120 pares para etiquetar.
- `docs/evidencia/similarity-study/metrics.json`: todas las métricas en bruto.
- Gráficas `docs/evidencia/similarity-study/01…10_*.png`:
  - F01: similitud del k-ésimo vecino;
  - F02: CCDF del grado;
  - F03: calidad de vecinos de texto;
  - F04: distribuciones por señal;
  - F05: ROC;
  - F06: P/R frente al umbral;
  - F07: zona gris;
  - F08: F1 de la regla AND;
  - F09: tamaños de clúster;
  - F10: pHash frente a visual.
