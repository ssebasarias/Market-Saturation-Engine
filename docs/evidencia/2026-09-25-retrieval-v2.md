# Evidencia — Recuperación v2: pares candidatos (`candidate_pairs`, build `rv2.1`)

- Fecha: 2026-09-25 00:04–00:31 (hora local). Agente: `agente-recuperacion`. Rama `feat/retrieval-v2`
  (worktree `../mse-wt-retrieval`, base `desarrollo@1dfb029`).
- BD: `mse_dev` en `localhost:5434` (25,958 productos; universo vendible = 25,904 activos `PRODUCT`).
- Diseño y cómo re-ejecutar: [`docs/retrieval-v2.md`](../retrieval-v2.md). Decisiones D-100…D-109 y
  hallazgos H-100…H-109 en `docs/bitacora/`.
- **Procedencia de las cifras:** las secciones 1–9 son la salida literal de
  `py scripts/retrieval_report.py` (SQL + numpy sobre `mse_dev`, 50 s) ejecutado después de la
  construcción final. Los tiempos (§0) salen de los logs de los comandos. Nada está escrito a mano.

## 0. Corrida y tiempos

Parámetros de la construcción final (`build_candidate_pairs --rebuild --chunk 1024`):
`k_visual = 50`, `k_title = 50`, `k_same = 10`, `visual_min = 0.78`, `title_min = 0.70` (MiniLM),
`title_min_bge = 0.65`, `phash_max = 6`, `phash_hub_max = 50`, `title_core_max_group = 200`,
`include_same_supplier = true`, `only_sellable = true`. `image_hashes` tenía 62,120 hashes `OK`
(1,565 `DOWNLOAD_ERROR`, 15 `DECODE_ERROR`) al construir.

| paso | comando | tiempo | detalle |
|---|---|---|---|
| MiniLM (1.ª versión, sobre `title_core`) | `embed_titles` | 95.6 s | 25,958 filas, 24,189 textos distintos, CPU. **Descartada** por el ajuste del orquestador (D-042/D-014: embeber `title_clean`). |
| bge-m3, 1.er intento | `embed_titles` (continuación) | detenido a los ~7 min | Ollama no programó `bge-m3` mientras `gemma3:4b`/`qwen3:8b` de otros agentes ocupaban la GPU: 0 respuestas; una sonda directa con `curl -m 60` también expiró. Se detuvo el proceso; MiniLM ya estaba guardado (H-100). |
| MiniLM sobre `title_clean` | `embed_titles --skip-bge` | **77.1 s** (77.3 s total) | 25,958 filas, 24,765 textos distintos, CPU (torch CPU, sin CUDA) ≈ 336 títulos/s incluida la carga del modelo. |
| bge-m3 sobre `title_clean` | `embed_titles --only-missing --keep-alive 10m --bge-timeout 120` | **828.4 s** | 24,765 textos distintos → 25,958 filas; **29.9 textos/s** (GPU compartida con `qwen3:8b` al 97 %), 0 reintentos. |
| construcción | `build_candidate_pairs --rebuild --chunk 1024` | **71.6 s** | cálculo 59.0 s (carga 7.7 s, kNN visual 8.2 s, MiniLM 6.4 s, bge 8.8 s, pHash 20.9 s, señales 6.5 s) + COPY 12.6 s de 746,806 filas. |
| enriquecimiento | `enrich_candidate_pairs --visual-max-img --phash` | **42 s** | `visual_max_img`: 746,806 pares, 45,097 imágenes, 475,131 rellenos (26.8 s). `phash_min_hamming`: 741,100 pares, 61,049 hashes (428 genéricos descartados), 458,118 rellenos (13.5 s). |
| reporte | `scripts/retrieval_report.py` | 50 s | incluye el recálculo del kNN de la §9. |

**Tiempo total de la canalización final: ≈ 17 min** (77 s + 828 s + 72 s + 42 s), por debajo del objetivo
de 30 min; el 81 % es bge-m3 limitado por la GPU compartida. Sin bge-m3 la canalización completa tarda
≈ 3.2 min.

Memoria: con solo ~1–2 GB de RAM libre en la máquina (otros agentes), el kNN se ejecutó con bloques de
1,024 filas (~100 MB por bloque) y los vectores se leen en binario por lotes de 4,096.

## 1. Embeddings de título (`product_title_embeddings`)

| concepto | valor |
|---|---|
| productos en `products` | 25,958 |
| filas en `product_title_embeddings` | 25,958 |
| con `emb_minilm` (MiniLM sobre `title_clean`) | 25,958 |
| con `emb_bge` (bge-m3 sobre `title_clean`) | 25,958 |
| textos distintos MiniLM (`text_used`) | 24,765 |
| textos distintos bge-m3 (`text_used_bge`) | 24,765 |

| MiniLM | entrada | dispositivo | bge | entrada bge | digest bge | filas |
|---|---|---|---|---|---|---|
| sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2 | title_clean | cpu | bge-m3 | title_clean | 790764642607 | 25,958 |

## 2. Pares candidatos: totales y carriles

Universo: 25,904 listings activos `PRODUCT`. Build: `rv2.1` = 746,806 pares (2026-09-25 05:29 UTC).

| concepto | pares | % |
|---|---|---|
| total de pares | 746,806 | 100 % |
| entre proveedores distintos | 701,545 | 93.9 % |
| mismo proveedor (variantes / negativos de calibración) | 45,261 | 6.1 % |

Pares por carril (un par puede venir de varios carriles; «solo este carril» = exclusivos):

| carril | pares | entre proveedores | mismo proveedor | solo este carril | % exclusivo |
|---|---|---|---|---|---|
| `visual_knn` (V) | 184,871 | 168,225 | 16,646 | 128,647 | 69.6 % |
| `title_knn_minilm` (M) | 409,943 | 389,093 | 20,850 | 297,176 | 72.5 % |
| `title_knn_bge` (B) | 308,393 | 284,768 | 23,625 | 180,990 | 58.7 % |
| `title_core_exact` (T) | 3,722 | 1,955 | 1,767 | 106 | 2.8 % |
| `phash` (H) | 5,706 | 2,440 | 3,266 | 2,354 | 41.3 % |

Combinaciones exactas de carriles (diagrama de Venn en forma de tabla; V = visual, M = MiniLM, B = bge-m3, T = title_core exacto, H = pHash):

| clave | carriles | pares | entre proveedores | % del total |
|---|---|---|---|---|
| M | title_knn_minilm | 297,176 | 288,168 | 39.8 % |
| B | title_knn_bge | 180,990 | 170,723 | 24.2 % |
| V | visual_knn | 128,647 | 119,521 | 17.2 % |
| MB | title_knn_bge, title_knn_minilm | 78,910 | 71,995 | 10.6 % |
| VB | title_knn_bge, visual_knn | 22,242 | 20,196 | 3.0 % |
| VMB | title_knn_bge, title_knn_minilm, visual_knn | 21,392 | 19,184 | 2.9 % |
| VM | title_knn_minilm, visual_knn | 8,349 | 7,508 | 1.1 % |
| H | phash | 2,354 | 1,177 | 0.3 % |
| MBT | title_core_exact, title_knn_bge, title_knn_minilm | 1,933 | 1,127 | 0.3 % |
| VH | phash, visual_knn | 1,519 | 364 | 0.2 % |
| VMBT | title_core_exact, title_knn_bge, title_knn_minilm, visual_knn | 916 | 524 | 0.1 % |
| VMBH | phash, title_knn_bge, title_knn_minilm, visual_knn | 700 | 399 | 0.1 % |
| VBH | phash, title_knn_bge, visual_knn | 528 | 303 | 0.1 % |
| VMBTH | phash, title_core_exact, title_knn_bge, title_knn_minilm, visual_knn | 294 | 140 | 0.0 % |
| BT | title_core_exact, title_knn_bge | 238 | 106 | 0.0 % |
| T | title_core_exact | 106 | 2 | 0.0 % |
| VMH | phash, title_knn_minilm, visual_knn | 105 | 32 | 0.0 % |
| VBT | title_core_exact, title_knn_bge, visual_knn | 104 | 47 | 0.0 % |
| BH | phash, title_knn_bge | 72 | 7 | 0.0 % |
| MH | phash, title_knn_minilm | 53 | 1 | 0.0 % |
| MBH | phash, title_knn_bge, title_knn_minilm | 47 | 12 | 0.0 % |
| VT | title_core_exact, visual_knn | 45 | 1 | 0.0 % |
| MT | title_core_exact, title_knn_minilm | 41 | 2 | 0.0 % |
| VBTH | phash, title_core_exact, title_knn_bge, visual_knn | 15 | 5 | 0.0 % |
| VMT | title_core_exact, title_knn_minilm, visual_knn | 11 | 1 | 0.0 % |
| MBTH | phash, title_core_exact, title_knn_bge, title_knn_minilm | 11 | 0 | 0.0 % |
| MTH | phash, title_core_exact, title_knn_minilm | 3 | 0 | 0.0 % |
| VMTH | phash, title_core_exact, title_knn_minilm, visual_knn | 2 | 0 | 0.0 % |
| VTH | phash, title_core_exact, visual_knn | 2 | 0 | 0.0 % |
| BTH | phash, title_core_exact, title_knn_bge | 1 | 0 | 0.0 % |

Solapamiento por pares de carriles (solo pares entre proveedores; diagonal = tamaño del carril):

| ∩ | V | M | B | T | H |
|---|---|---|---|---|---|
| `V` | 168,225 | 27,788 | 40,798 | 718 | 1,243 |
| `M` | 27,788 | 389,093 | 93,381 | 1,794 | 584 |
| `B` | 40,798 | 93,381 | 284,768 | 1,949 | 866 |
| `T` | 718 | 1,794 | 1,949 | 1,955 | 145 |
| `H` | 1,243 | 584 | 866 | 145 | 2,440 |

## 3. Pares por producto (grado en el grafo de candidatos)

| métrica | n | min | p10 | p25 | p50 | p75 | p90 | p95 | p99 | max | media | con 0 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| pares por producto (todos) | 25,904 | 0 | 7 | 18 | 46 | 83 | 124 | 153 | 228 | 548 | 57.7 | 290 |
| pares entre proveedores | 25,904 | 0 | 5 | 15 | 42 | 79 | 120 | 148 | 223 | 546 | 54.2 | 563 |

| con embedding visual | productos | sin ningún candidato de otro proveedor | % |
|---|---|---|---|
| sí | 19,373 | 368 | 1.9 % |
| no | 6,531 | 195 | 3.0 % |

## 4. Acuerdo entre carriles: los grupos de `title_core` exacto entre proveedores

Grupos de `title_core` idéntico con ≥ 2 proveedores distintos (universo vendible): **846**. Un grupo cuenta como «encontrado» por un carril si al menos uno de sus pares entre proveedores está en ese carril.

| carril | grupos encontrados | % de los grupos |
|---|---|---|
| `title_core_exact` (por construcción) | 846 | 100.0 % |
| `title_knn_minilm` (MiniLM sobre `title_clean`, con variantes) | 829 | 98.0 % |
| `title_knn_bge` (bge-m3 sobre `title_clean`, con variantes) | 846 | 100.0 % |
| `visual_knn` (independiente del texto) | 423 | 50.0 % |
| `visual_knn` ∪ `title_knn_bge` | 846 | 100.0 % |
| `visual_knn`, solo grupos con algún par con visual en ambos lados | 423 / 527 | 80.3 % |

A nivel de par (pares entre proveedores del carril `title_core_exact`):

| concepto | pares | % |
|---|---|---|
| pares `title_core_exact` entre proveedores | 1,955 | 100 % |
| … también en `title_knn_minilm` | 1,794 | 91.8 % |
| … también en `title_knn_bge` | 1,949 | 99.7 % |
| … con embedding visual en ambos | 942 | 48.2 % |
| … de ellos, también en `visual_knn` | 718 | 76.2 % |
| … también en `phash` | 145 | 7.4 % |
| … solo en `title_core_exact` | 2 | 0.1 % |

Coseno visual de los pares `title_core_exact` entre proveedores (¿el mismo título es la misma foto?):

| n | min | p10 | p25 | p50 | p75 | p90 | p95 | p99 | max |
|---|---|---|---|---|---|---|---|---|---|
| 942 | 0.371 | 0.696 | 0.788 | 0.875 | 0.940 | 0.971 | 0.994 | 1.000 | 1.000 |

## 5. Distribución de señales en pares entre proveedores

| señal | n | min | p10 | p25 | p50 | p75 | p90 | p95 | p99 | max |
|---|---|---|---|---|---|---|---|---|---|---|
| `visual_cos` | 443,547 | 0.078 | 0.482 | 0.585 | 0.706 | 0.802 | 0.851 | 0.888 | 0.948 | 1.000 |
| `visual_max_img` | 443,547 | 0.088 | 0.482 | 0.585 | 0.704 | 0.796 | 0.849 | 0.888 | 0.949 | 1.000 |
| `title_cos_minilm` | 701,545 | -0.164 | 0.352 | 0.523 | 0.712 | 0.768 | 0.824 | 0.859 | 0.929 | 1.000 |
| `title_cos_bge` | 701,545 | 0.155 | 0.433 | 0.515 | 0.610 | 0.681 | 0.735 | 0.776 | 0.872 | 1.000 |
| `token_jaccard` | 701,545 | 0.000 | 0.000 | 0.000 | 0.125 | 0.250 | 0.333 | 0.429 | 0.667 | 1.000 |
| `price_ratio` | 701,513 | 0.000 | 0.180 | 0.333 | 0.553 | 0.771 | 0.909 | 0.955 | 1.000 | 1.000 |

Histograma (pares entre proveedores):

| señal | [0.00,0.50) | [0.50,0.60) | [0.60,0.70) | [0.70,0.80) | [0.80,0.85) | [0.85,0.90) | [0.90,0.95) | [0.95,0.98) | [0.98,1.00] |
|---|---|---|---|---|---|---|---|---|---|
| `visual_cos` | 53,421 | 69,479 | 93,841 | 111,067 | 70,600 | 27,362 | 13,799 | 3,597 | 381 |
| `visual_max_img` | 53,495 | 70,412 | 94,197 | 121,087 | 60,509 | 26,203 | 13,426 | 3,422 | 796 |
| `title_cos_minilm` | 159,691 | 71,122 | 71,854 | 291,214 | 65,023 | 28,368 | 10,208 | 2,206 | 1,859 |
| `title_cos_bge` | 151,398 | 182,626 | 239,305 | 104,486 | 13,554 | 5,840 | 2,347 | 598 | 1,391 |

Medianas por carril (pares entre proveedores) y fracción de aristas mutuas:

| carril | visual_cos p50 | title_cos_minilm p50 | title_cos_bge p50 | token_jaccard p50 | mutual_visual | mutual_title |
|---|---|---|---|---|---|---|
| `visual_knn` | 0.816 | 0.471 | 0.562 | 0.111 | 75.3 % | 24.2 % |
| `title_knn_minilm` | 0.619 | 0.760 | 0.572 | 0.125 | 6.3 % | 58.0 % |
| `title_knn_bge` | 0.702 | 0.630 | 0.693 | 0.250 | 12.9 % | 72.2 % |
| `title_core_exact` | 0.875 | 1.000 | 1.000 | 1.000 | 36.1 % | 99.4 % |
| `phash` | 0.802 | 0.395 | 0.482 | 0.000 | 50.5 % | 35.4 % |

## 6. pHash

| concepto | valor |
|---|---|
| productos vendibles con ≥ 1 pHash OK (cobertura al momento del build/enrich) | 19,135 |
| pares con `phash_min_hamming` calculado | 463,824 |
| pares con `phash_min_hamming ≤ 4` | 4,643 |
| … entre proveedores distintos | 1,338 |
| … entre proveedores con distancia 0 (misma foto) | 605 |
| … entre proveedores que SOLO encontró el carril pHash | 316 |
| … entre proveedores fuera de `visual_knn` | 330 |

Pares entre proveedores con `phash_min_hamming ≤ 4` según su coseno visual de centroides (¿la foto casi idéntica confirma el producto?):

| banda visual_cos | pares | con distancia 0 | visual_max_img medio |
|---|---|---|---|
| 1. < 0.6 | 224 | 13 | 0.459 |
| 2. [0.6, 0.783) | 101 | 37 | 0.698 |
| 3. [0.783, 0.953) | 441 | 201 | 0.942 |
| 4. ≥ 0.953 | 567 | 352 | 0.984 |
| sin visual | 5 | 2 | — |

## 7. 20 ejemplos de `visual_knn ∩ title_knn` (entre proveedores)

Muestra pseudoaleatoria reproducible (orden por md5 con semilla 42) de los 48,339 pares entre proveedores que están en `visual_knn` y en algún carril de título.

| pid A (prov.) | título A | precio A | pid B (prov.) | título B | precio B | vis | vis_img | MiniLM | bge | core= | pH |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 1638288 (2521) | LAMPARA REPELENTE INSECTOS MOSQUITOS X2 | 18,900 | 1892123 (6338) | LAMPARA REPELENTE DE MOSQUITOS 309 | 4,500 | 0.95 | 0.95 | 0.90 | 0.78 | no | 28 |
| 596956 (10928) | Lonchera Eléctrica Portacomida | 25,900 | 1878276 (3897) | Lonchera Eléctrica | 28,608 | 0.92 | 0.92 | 0.95 | 0.85 | no | 32 |
| 1059514 (71362) | BATIDOR ELECTRICO | 6,000 | 1630703 (42478) | Batidor eléctrico 2 en 1 recargable | 26,000 | 0.92 | 0.92 | 0.73 | 0.74 | no | 20 |
| 313216 (45331) | Plantilla Talonera Ortopedica 3cm | 14,400 | 1863726 (43728) | Plantilla Ortopedica | 11,000 | 0.84 | 0.83 | 0.85 | 0.76 | no | 20 |
| 1027320 (155146) | Ejercitador de dedos | 8,000 | 1109449 (21472) | SET EJERCITADOR DE MANOS PREMIUM | 25,000 | 0.83 | 0.85 | 0.65 | 0.72 | no | 24 |
| 1497570 (205238) | CARRO A CONTROL TRANSFORMER ROBOT | 65,000 | 2072504 (13615) | Carro Transformer Control Remoto | 73,000 | 0.85 | 0.86 | 0.81 | 0.85 | no | 20 |
| 1643665 (33580) | Adaptador de corriente universal viajero | 24,000 | 1815539 (192984) | Adaptador Blanco Universal Carga | 15,900 | 0.97 | 0.98 | 0.59 | 0.75 | no | 6 |
| 1025332 (269442) | Set marcadores doble punta x36 | 26,100 | 2031651 (575149) | Set De Marcadores 48 Piezas | 29,000 | 0.83 | 0.87 | 0.76 | 0.69 | no | 24 |
| 918384 (45331) | Cosmetiquera expandible maquillaje | 16,000 | 1474142 (325736) | Bolso Cosmetiquera Para Dama Impermeabl | 47,320 | 0.85 | 0.85 | 0.49 | 0.67 | no | 34 |
| 428452 (69935) | CEPILLO SECADOR | 28,200 | 1812954 (192984) | Secador Profesional Cabello Suave Rojo | 307,900 | 0.79 | 0.77 | 0.66 | 0.66 | no | 20 |
| 2113492 (35040) | WALKIE TALKI KITS PILAS | 27,500 | 2113949 (816812) | Walkie talkie 3D | 30,000 | 0.85 | 0.78 | 0.78 | 0.59 | no | 18 |
| 752954 (61333) | ZAPATERO EN X 5 NIVELES | 22,000 | 1674205 (469966) | ZAPATERO 6 NIVELES | 208,000 | 0.88 | 0.87 | 0.91 | 0.85 | no | 24 |
| 1537883 (302862) | Soporte Para Celular  Carga Inalámbrica | 25,000 | 2101564 (362709) | Soporte para Celular Carro de Gravedad | 12,900 | 0.82 | 0.78 | 0.62 | 0.75 | no | 20 |
| 1749228 (8086) | CAMARA EXTERIOR DE SEGURIDAD | 65,000 | 2079569 (367018) | CAMARA SOLAR CON SIM CARD | 159,900 | 0.91 | 0.92 | 0.23 | 0.66 | no | 22 |
| 1912768 (36633) | AirPods 2 Pro ANC | 50,000 | 2091406 (153610) | AUNDIFONOS PRO 2DA GENERACION CON ANC | 41,900 | 0.85 | 0.84 | 0.42 | 0.70 | no | 26 |
| 1689058 (12510) | Organizador esquinero | 32,500 | 1857008 (27764) | ORGANIZADOR ESQUINERO 4 NIVELES | 47,000 | 0.81 | 0.85 | 0.73 | 0.81 | no | 24 |
| 2847 (917) | Pinza Rizadora Encrespador de cabello | 22,000 | 120719 (20505) | Plancha / Pinza De Cabello Ondas | 49,900 | 0.85 | 0.84 | 0.84 | 0.63 | no | 18 |
| 932335 (12108) | Lampara Oso Panda Traje Recargable Escri | 28,900 | 1951601 (627337) | LAMPARA LUZ LED ASTRONAUTA RECARGABLE | 22,500 | 0.82 | 0.80 | 0.47 | 0.72 | no | 16 |
| 1669457 (106656) | Extractor Removedor Pelusas Quita Motas | 23,000 | 2090185 (602246) | Eliminadores de pelusa JY-1 | 30,000 | 0.87 | 0.85 | 0.74 | 0.66 | no | 24 |
| 1653275 (39300) | Gorro Mascara De Gel Frío Control Migrañ | 15,000 | 1904632 (204867) | GORRO GEL FRIO CALOR ALIVIO MIGRAñA ANTI | 11,000 | 0.89 | 0.87 | 0.84 | 0.86 | no | 18 |

## 8. Candidatos a ganador afectados (riesgo H-018: duplicados perdidos)

Productos vendibles cuyo grupo de `title_core` exacto tiene ≤ 2 proveedores (por título serían UNIQUE/LOW). «Candidato nuevo» = candidato de un proveedor que **no** está ya en su grupo de `title_core`: un duplicado potencial que el conteo por título no ve.

| grupo title_core | productos | con visual | ≥1 candidato de otro proveedor visual_cos ≥ 0.90 | ≥1 candidato NUEVO visual_cos ≥ 0.90 | … NUEVO ≥ 0.953 (aceptación D-041) | NUEVO visual_max_img ≥ 0.95 | NUEVO phash ≤ 4 | NUEVO visual ≥ 0.90 o phash ≤ 4 (% de productos) | NUEVO que aceptaría D-041 (% de productos) |
|---|---|---|---|---|---|---|---|---|---|
| 1 proveedor(es) | 23,797 | 17,809 | 5,834 (32.8 %) | 5,834 (32.8 %) | 2,159 (12.1 %) | 2,593 | 1,335 | 6,154 (25.9 %) | 4,895 (20.6 %) |
| 2 proveedor(es) | 1,489 | 1,089 | 699 (64.2 %) | 551 (50.6 %) | 240 (22.0 %) | 304 | 101 | 562 (37.7 %) | 499 (33.5 %) |
| **total ≤ 2** | 25,286 | 18,898 | 6,533 (34.6 %) | 6,385 (33.8 %) | 2,399 (12.7 %) | 2,897 | 1,436 | 6,716 (26.6 %) | 5,394 (21.3 %) |

Regla de aceptación D-041 aplicada a los candidatos nuevos: `visual_cos ≥ 0.953` o `phash_min_hamming ≤ 4` o (`visual_cos ≥ 0.783` y (`title_cos_minilm ≥ 0.867` o `token_jaccard ≥ 0.81`)). Los porcentajes de las columnas visuales son sobre productos con visual.

Cambio de tier si los candidatos nuevos fuesen duplicados reales (sin juez): proveedores del grupo + proveedores nuevos distintos. Con `visual_cos ≥ 0.90` es una cota superior (precisión estimada 0.58 con prior 2 %, estudio de similitud T9b); con la regla D-041 es la estimación operativa.

| grupo title_core | productos | vis ≥ 0.90: pasarían a ≥ 3 proveedores | vis ≥ 0.90: pasarían a ≥ 6 | D-041: pasarían a ≥ 3 proveedores |
|---|---|---|---|---|
| 1 proveedor(es) | 23,797 | 4,079 (17.1 %) | 2,158 (9.1 %) | 2,757 (11.6 %) |
| 2 proveedor(es) | 1,489 | 551 (37.0 %) | 278 (18.7 %) | 499 (33.5 %) |
| **total ≤ 2** | 25,286 | 4,630 (18.3 %) | 2,436 (9.6 %) | 3,256 (12.9 %) |

## 9. Calibración de los umbrales de los carriles kNN

Se recalcula el kNN exacto entre proveedores (k = 50) de cada espacio y se mide, para cada umbral, el tamaño del carril (pares no ordenados entre proveedores) y su recall sobre **positivos plata independientes del texto**: pares entre proveedores con `visual_cos ≥ 0.953` o `phash_min_hamming ≤ 4` (aceptación automática de D-041). «Filas llenas» = fracción de productos cuyo vecino nº 50 ya supera el umbral (el top-k trunca).

Positivos plata: 4,227 pares.

| espacio | umbral | pares entre proveedores | recall positivos plata | filas llenas | p50 del vecino nº 1 |
|---|---|---|---|---|---|
| visual (centroide SigLIP) | 0.70 | 449,354 | 0.928 | 0.543 | 0.860 |
| visual (centroide SigLIP) | 0.75 | 272,565 | 0.924 | 0.279 | 0.860 |
| visual (centroide SigLIP) | 0.78 | 168,225 | 0.922 | 0.123 | 0.860 |
| visual (centroide SigLIP) | 0.80 | 115,305 | 0.919 | 0.057 | 0.860 |
| visual (centroide SigLIP) | 0.85 | 45,138 | 0.912 | 0.003 | 0.860 |
| MiniLM (`title_clean`) | 0.60 | 778,206 | 0.495 | 0.696 | 0.844 |
| MiniLM (`title_clean`) | 0.65 | 594,736 | 0.457 | 0.472 | 0.844 |
| MiniLM (`title_clean`) | 0.70 | 389,093 | 0.406 | 0.259 | 0.844 |
| MiniLM (`title_clean`) | 0.75 | 220,869 | 0.343 | 0.115 | 0.844 |
| MiniLM (`title_clean`) | 0.80 | 107,365 | 0.270 | 0.036 | 0.844 |
| bge-m3 (`title_clean`) | 0.60 | 561,824 | 0.705 | 0.446 | 0.776 |
| bge-m3 (`title_clean`) | 0.65 | 284,768 | 0.627 | 0.153 | 0.776 |
| bge-m3 (`title_clean`) | 0.70 | 127,428 | 0.513 | 0.037 | 0.776 |
| bge-m3 (`title_clean`) | 0.75 | 54,336 | 0.385 | 0.004 | 0.776 |
| bge-m3 (`title_clean`) | 0.80 | 23,726 | 0.266 | 0.000 | 0.776 |

Coseno de los positivos plata en cada espacio (cuánto se parecen los títulos de dos listings que comparten foto):

| espacio | n | p5 | p10 | p25 | p50 | p75 |
|---|---|---|---|---|---|---|
| visual (centroide SigLIP) | 4,222 | 0.588 | 0.890 | 0.955 | 0.961 | 0.970 |
| MiniLM (`title_clean`) | 4,227 | 0.208 | 0.294 | 0.453 | 0.641 | 0.812 |
| bge-m3 (`title_clean`) | 4,227 | 0.387 | 0.450 | 0.594 | 0.705 | 0.808 |


## 10. Filtro de imágenes genéricas en pHash (antes / después)

La primera construcción completa (00:21, mismos parámetros, sin filtro de imágenes genéricas; solo el
filtro de «hub» por vecindad > 50 productos) dio 1,855 pares entre proveedores con `phash_min_hamming ≤ 4`,
de los cuales **526 tenían `visual_cos < 0.6` y 241 estaban en [0.6, 0.783)**: 41 % contradichos por la
imagen. Las imágenes coincidentes de los 526 tenían mediana de **2,132 bytes**, y tres hashes explicaban 367
de 620 parejas de imágenes: `aba45c6d3d386293` (240 bytes, 268×180, 29 productos), `ddf2f6c8b084a155`
(2,132 bytes, 181×181, 26 productos) y `8000000000000000` (imagen plana, 17 productos de 7 proveedores).
Consultas en la cronología (00:25).

Con `generic_hash_mask` (hash degenerado ≤ 2 o ≥ 62 bits, archivo < 3 kB, o hash exacto compartido por
> 50 productos; 428 hashes descartados) la construcción final da **1,338** pares entre proveedores con
pHash ≤ 4, de los que 224 siguen con `visual_cos < 0.6` y 101 en [0.6, 0.783) (§6). Una muestra de 12 de
los 224 son **todos productos distintos** (champú / body splash, «Sikaflex» / monocontrol de lavamanos,
cortadora de cabello / lima para mascotas…): colisiones de pHash entre fotos de estructura parecida, no
fotos reutilizadas (H-104).

## 11. Lectura de los resultados

1. **Volumen manejable.** 746,806 pares (701,545 entre proveedores, 93.9 %; 45,261 del mismo proveedor),
   mediana de 46 pares por producto, p90 124, máximo 548 (§3). Solo 563 de 25,904 productos (2.2 %) se quedan
   sin ningún candidato de otro proveedor: 368 de los 19,373 con visual (1.9 %) y 195 de los 6,531 sin visual (3.0 %).
2. **Los carriles son complementarios.** El 69.6 % de los pares visuales, el 72.5 % de MiniLM y el 58.7 % de
   bge-m3 los encuentra solo ese carril (§2). Visual y título casi no se solapan: 27,788 pares V∩M y 40,798 V∩B
   entre proveedores frente a 168,225 visuales. Esto es lo que predice la unión de Shopee (research 01 §3).
3. **Los títulos del mismo producto se parecen poco.** En los pares que comparten foto (positivos plata, §9) la
   mediana del coseno de título es 0.641 (MiniLM) y 0.705 (bge-m3). A igual volumen, bge-m3 recupera mucho más:
   0.627 de recall con 284,768 pares a 0.65, frente a 0.406 con 389,093 pares de MiniLM a 0.70 (D-103). El
   carril visual recupera 0.922 a 0.78. Para los 6,531 productos sin imagen el techo de recall por título es
   ≈ 0.5–0.6 (H-102).
4. **Acuerdo con los 846 grupos de `title_core` exacto (control de cordura).** bge-m3 encuentra los 846 grupos
   (100 %) y MiniLM 829 (98.0 %); el carril visual, independiente del texto, 423 (50.0 %), pero solo 527 grupos
   tienen algún par con visual en ambos lados: **80.3 %** de los comprobables (76.2 % a nivel de par). El coseno
   visual de los pares con el mismo `title_core` tiene mediana 0.875 y p10 0.696: **título igual no implica foto
   igual** (títulos genéricos que agrupan modelos distintos, H-103).
5. **Riesgo H-018 medido (§8).** De los 23,797 productos cuyo `title_core` tiene un solo proveedor (serían
   UNIQUE por título), **5,834 de los 17,809 con visual (32.8 %)** tienen un candidato de otro proveedor con
   `visual_cos ≥ 0.90`, y 2,159 (12.1 %) con ≥ 0.953. La regla de aceptación D-041 aceptaría un candidato
   nuevo para 4,895 de ellos (20.6 %) y **2,757 (11.6 %) pasarían a ≥ 3 proveedores**. En los grupos de 2
   proveedores la proporción es mayor: 499 de 1,489 (33.5 %) llegarían a ≥ 3. En total, 3,256 de 25,286
   productos «UNIQUE/LOW por título» (12.9 %) dejarían de serlo con D-041: son los falsos ganadores que la
   recuperación v2 permite eliminar (H-105).
6. **pHash no es un positivo casi seguro por sí solo** (§6, §10, H-104). Incluso filtrando imágenes
   genéricas, 325 de 1,338 pares con pHash ≤ 4 entre proveedores están contradichos por el visual
   (< 0.783) y la muestra revisada es de productos distintos. La aceptación automática «pHash ≤ 4» de D-041
   debería exigir además `visual_cos ≥ 0.783` (o `visual_max_img` alto) — recomendación para la fase 3.
7. **`visual_max_img` ≈ centroide.** Las distribuciones en pares entre proveedores son casi idénticas
   (p50 0.704 vs 0.706, p99 0.949 vs 0.948; §5), en línea con el AUC del estudio de similitud (0.969 vs 0.975).
8. **Ejemplos (§7).** La mayoría de los 20 pares `visual_knn ∩ title_knn` son el mismo artículo con títulos
   distintos (lonchera eléctrica, gorro de gel para migraña, zapatero, carro transformer), pero hay productos
   distintos de la misma familia (cámara exterior vs cámara solar con SIM, cosmetiquera vs bolso cosmetiquera,
   cepillo secador vs secador profesional): son **candidatos**, no coincidencias; los resuelve la fase 3.
9. **Hubs de texto.** El producto con más pares («Gaban paño PARIS», 548 pares, 547 de MiniLM y 0 visuales)
   aparece en el top-50 de muchos títulos genéricos de ropa; `mutual_title` y los rangos permiten
   descontarlo (solo 58.0 % de las aristas MiniLM son mutuas, §5).

## 12. Tests

`py -m pytest -q` en el worktree (tras la construcción final):

```
259 passed, 3 warnings in 5.03s
```

(229 de la higiene + 30 nuevos: 23 puros en `tests/test_retrieval.py` —kNN exacto contra fuerza bruta,
exclusión de mismo proveedor, listas dentro del proveedor, rangos 1-based, mutual-kNN, orden canónico
`pid_a < pid_b` y deduplicación entre carriles, pares por `title_core`, Hamming y hubs, imágenes genéricas,
Jaccard, `price_ratio`, cosenos con faltantes, reducciones por galería— y 7 de BD en
`tests/test_retrieval_db.py` —`embed_titles` con codificadores falsos y Ollama caído, reintentos con backoff,
`build_candidate_pairs` de punta a punta, `--rebuild`, `--no-same-supplier`, enriquecimiento con una tabla
`image_hashes` ad hoc—.) Las 3 advertencias son preexistentes (`models/eval.py`, `CheckConstraint.check`).
