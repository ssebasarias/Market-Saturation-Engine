# Hallazgos

## H-001 · 2026-09-24 · El clasificador nunca pobló `taxonomy_concept`
- `select taxonomy_concept, count(*) from products group by 1` → 3000 filas con concepto vacío.
- Implicación: el clusterizador no tiene bloqueo por concepto real; cualquier bloqueo por taxonomía degenera a un solo bloque o a ninguno.

## H-002 · 2026-09-24 · Solo 296 clústeres, todos `competition_tier = LOW`
- Distribución de `total_competitors`: 161 con 1, 57 con 2, 25 con 3, … 1 con 52. Aun así todos quedaron en tier LOW → el cálculo del tier está roto o no se ejecutó.
- Un clúster de 52 "competidores" marcado LOW es un falso ganador garantizado.

## H-003 · 2026-09-24 · Cobertura de clústeres
- (pendiente de medir: cuántos de los 3000 productos tienen membresía en algún clúster; ver cronología).

<!-- agente-similitud: H-040 … H-049. Fuente: docs/evidencia/2026-09-24-similarity-study.md; (Tn) = docs/evidencia/similarity-study/tablas.md -->

## H-040 · 2026-09-24 · Grafo visual denso, con hubs que truncan el top-30
- **Tamaño:** 1,838,545 pares entre proveedores tienen coseno visual ≥ 0.70 (T11).
- **Grado exacto** (T2):

  | τ | grado medio | p99 | máximo |
  |---|---|---|---|
  | 0.85 | 6.09 | 50 | 91 |
  | 0.90 | 2.60 | 24 | 84 |

- **Hubs:** en el 4.1 % de los nodos visuales, y en el 4.8 % de los de texto, el vecino nº 30 ya supera 0.85 (T1).
- **Consecuencia:** un bloqueo top-30 pierde aristas en los hubs. Hay que usar un umbral exacto, o un k mayor en esos nodos.

## H-041 · 2026-09-24 · El vector de texto almacenado sirve poco para emparejar
- **Origen del ruido:** el vector se calcula sobre título + HTML + atributos, y el 64 % de las entradas contiene HTML (16,615 de 25,958, T0).
- **Comparación sin circularidad** (esquema E2, T7): el texto almacenado tiene AUC 0.747; el embedding solo-título, 0.928.
- **Vecinos del mismo proveedor:** 0.172 con el texto almacenado frente a 0.094 con el solo-título (T3).
- **Recall@10 de pares con imagen compartida:** 0.595 frente a 0.740 (T3).
- **Por qué:** el HTML contiene plantillas de cada proveedor, así que acerca listados de un mismo proveedor en vez del mismo producto.

## H-042 · 2026-09-24 · Cuánto rinden las etiquetas gratuitas, y cuánto ruido traen
- **Título normalizado idéntico entre proveedores:** 1,070 pares crudos, 582 tras filtros («estrictos»); solo 308 tienen visual en ambos lados (T4, T5).
- **Mismo archivo de imagen:** 150 pares con nombre de archivo distintivo, pero solo 7 con el basename completo idéntico. Dropi antepone un timestamp a cada subida, así que el criterio literal «mismo urlS3» casi no encuentra nada.
- **pHash casi idéntico:** 140 pares en una muestra de 3,000 imágenes (T4).
- **Ruido en los positivos por imagen:** algunas imágenes genéricas o de plantilla se comparten entre productos sin relación, p. ej. «FLORA LIV» ↔ «Rallador de queso», con coseno visual 0.325. Ver `proxies_casos_limite.md`.
- **El supuesto «mismo proveedor ⇒ producto distinto» falla en parte.** Hay 166,635 pares del mismo proveedor en el conjunto candidato (T4), que se separan así:
  - 1,941 son variantes (talla o color);
  - 138,517 tienen título distinto;
  - 25,427 tienen categorías Dropi disjuntas. De estos, el 94.9 % también tiene título distinto (T4).

## H-043 · 2026-09-24 · La señal visual es la principal; precio y máximo por imagen aportan poco
AUC sin circularidad (E2, T7):

| señal | AUC E2 |
|---|---|
| coseno del centroide visual | 0.975 |
| coseno máximo imagen-imagen | 0.969 (no mejora al centroide) |
| ratio de precio | 0.776 |
| fusión 0.6·visual + 0.4·título | 0.986 |

- Con coseno visual ≥ 0.833 el recall es 0.90 y el FPR 2.5 %. Con ≥ 0.90, recall 0.692 y FPR 1.0 % (T8, T9).

## H-044 · 2026-09-24 · La zona gris visual es ancha
- **Banda:** coseno visual en [0.783, 0.953) (T11).
- **Tamaño:** 171,792 pares entre proveedores, que tocan 14,360 productos.
- **Resolución por título:** se aceptan 5,264 pares, se rechazan 46,184 y **quedan 121,034 para un árbitro** (T11).
- **Sensibilidad:** según cómo se definan los bordes, el árbitro recibe entre 12,337 y 121,034 pares (T11b).

## H-045 · 2026-09-24 · Similitud visual alta no significa misma foto ni mismo título
- **pHash:** entre los pares entre proveedores con coseno visual ≥ 0.95, solo el 4 % tiene la imagen principal casi idéntica (hamming ≤ 4). Por debajo de 0.95, el 0 % (T6).
- **Título**, en la banda [0.95, 1.00]:
  - solo el 17.5 % de los pares tiene un título casi seguro coincidente (coseno ≥ 0.867);
  - el 24.8 % tiene títulos muy distintos (coseno < 0.5) (T14).

## H-046 · 2026-09-24 · Las componentes conexas encadenan productos sin relación
- **Solo visual:** con coseno ≥ 0.85, una sola componente reúne 2,039 productos de 617 proveedores, que mezclan organizadores, medias, hervidoras, compresores… (T12, `componentes_top10.md`).
- **Reglas fusionadas:** las de mejor F1 por pares aceptan aristas con coseno visual < 0.80 cuando el título coincide moderadamente, y producen una componente gigante de 11,936 a 18,228 productos (T12). Entre ellas está f_max ≥ 0.825.
  - Incluso la regla escalonada de alta precisión (exige coseno de título ≥ 0.95 por debajo de visual 0.87) llega a una componente de 445.
- **kNN mutuo (k=10):** solo reduce el máximo de 2,039 a 471.

## H-047 · 2026-09-24 · El average-linkage acota el tamaño de los clústeres
Tamaño máximo de clúster según el método (T12):

| método | corte | tamaño máximo |
|---|---|---|
| average-linkage, solo visual | 0.85 | 90 |
| + cannot-link suave (mismo proveedor) | 0.85 | 39 |
| + cannot-link suave (mismo proveedor) | 0.90 | 23 |
| fusión 0.6·visual + 0.4·título + cannot-link | 0.85 | 19 |

- La última configuración da clústeres de producto coherentes: «Proyector astronauta», «Cepillo secador one step» (`componentes_top10.md`).
- **Coste bajo:** es exacto calcularlo dentro de cada componente del grafo ≥ τ, y la mayor de esas componentes tiene 2,039 nodos (130 en la fusión).

## H-048 · 2026-09-24 · Variantes e imágenes plantilla del mismo proveedor inflan el conteo
- **Lo visual no separa** las variantes de un mismo proveedor de los duplicados entre proveedores: AUC 0.638 (T7).
- **Imágenes plantilla:** hay proveedores que usan la misma imagen para productos distintos, con coseno visual = 1.000 (`proxies_casos_limite.md`).
- **Inflación:** sin cannot-link, cada proveedor aporta de media entre 1.43 y 1.79 listados por clúster (T12). Contar listados infla la competencia en esa proporción.

## H-049 · 2026-09-24 · Quitar códigos del título no aporta; el Jaccard de tokens sí
- **Códigos:** el embedding solo-título con códigos quitados y sin quitar da el mismo resultado (AUC 0.929 vs 0.925, T7).
  - Quitarlos fusiona modelos distintos: «Naviforce Nf5062» y «Nf9258» quedan con coseno 1.000 (`proxies_casos_limite.md`).
- **Jaccard de tokens del título:** es la mejor señal textual, con AUC E2 0.962 (T7).
  - Con Jaccard ≥ 0.81 el FPR es 0 y el recall 0.508 (T8.E2.jac), así que sirve como evidencia de alta precisión.
