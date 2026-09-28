# Foto válida sin descarga: detector SigLIP texto-imagen y regla `sin_foto` de `ranking-v4f` (2026-09-28)

- Actor: agente-foto. Rama `feat/foto-valida` (worktree `../mse-wt-foto`, desde `desarrollo@4bf20c8`; código en `5878613` y `b3c58fd`). BD `mse_dev`
  (puerto 5434). IDs H-565…H-569, D-545…D-549 (propuestas).
- Origen: H-537 — 4 «ganadores» del top-100 de `cv2.8` sin ninguna foto real (logo, «PRIVADO», captura de pantalla).
- Escrituras en la BD: solo la tabla nueva `photo_content` (migración `0028_photo_content`). Todo lo demás, lectura.
- Memoria: la comprometida estuvo en 53.5–54.8 GB de 61.1 toda la sesión (vectorizador del `.venv` 5 GB, VM de WSL,
  servidores y otros agentes). Por eso la torre de texto se cargó en **bf16** (≈ 0.9 GB, < 1.5 GB) y no en fp32
  (≈ 1.8 GB); no se usó la GPU (el vectorizador la ocupa). Todos los procesos con `OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1`.
- Datos crudos: [`foto-valida/`](foto-valida/) (etiquetas por imagen, validación por producto con hojas de contacto,
  informe y lista de los que caen en `cv2.8`).

## 1. ¿Sirve el espacio texto-imagen con los embeddings guardados? Sí (H-565)

- **Mismo espacio, por código.** El vectorizador guarda `normalize(get_image_features(...).pooler_output)`
  (`workers/vectorizer_components/embedding_generator.py`); en `transformers` 5.17 `pooler_output` de la torre de
  visión es la salida de su cabeza (MAP), lo mismo que `SiglipModel.forward` usa como `image_embeds`. El texto es
  `get_text_features` = `text_model(...).pooler_output` (último token → `head`), el `text_embeds` del modelo. SigLIP
  calcula `logit = cos · exp(logit_scale) + logit_bias`, con `exp(logit_scale) = 112.33` y `logit_bias = −16.546`
  (leídos del `model.safetensors` del caché). `get_text_features` se calcula con `padding="max_length"` (64 tokens).
- **Por datos.** Coseno de las 241,164 imágenes guardadas con 42 frases, en PostgreSQL (`-(embedding <#> t)`), 72 s.
  Las 4 fotos de H-537 caen claramente del lado «no es producto», con la frase que las describe arriba:
  123027 (594600) «a screenshot of a sales dashboard», 68374 (639522) «the words PRODUCTO PRIVADO» (logit +7.1),
  369976 (1898059) «a store logo with its name», 140634 (2203793) «text that says PRIVADO» (+3.2).
- **Pero la clasificación directa (zero-shot) no basta:** con el margen «máx. logit no-producto − máx. logit producto»
  el AUC es 0.977 (42 frases) y 0.982 (64 frases) sobre 514 imágenes etiquetadas, pero en la franja media hay muchas
  fotos reales con aspecto de gráfico: portadas de libro, lienzos y cajas blancas, telas lisas, anuncios de perfume,
  infografías. Precisión estimada en la población (muestra estratificada, ponderada, ruidosa): margen ≥ 3 → 0.65 con
  42 frases, 0.92 con 64 frases pero recobrado 0.61.

## 2. Etiquetas (vistas a mano sobre la foto de hoy, descargada del CDN)

Hojas de contacto de 4 × 4 miniaturas (`image_urls.image_url_candidates`, al scratchpad), abiertas una a una. Criterio:
**N** = la imagen no muestra el producto (logo, letrero «PRIVADO»/candado, captura de pantalla o de hoja de cálculo,
solo texto, imagen vacía o textura lisa, icono de «sin imagen», clip-art genérico); **P** = foto o render del producto
(también con texto encima, collage, modelo que lo usa, infografía con el producto); **A** = dudoso (no se usa).
Archivo: [`foto-valida/etiquetas-imagenes.csv`](foto-valida/etiquetas-imagenes.csv) (`image_id`, `label`, `source`, URL).

| fuente | cómo se eligió | N | P | A | sin descarga |
|---|---|---:|---:|---:|---:|
| `annot` | todas las imágenes con embedding de los 225 productos que los anotadores de b01…b09 describieron como logo, «PRIVADO», captura, panel, candado… (regex sobre `reason`, `annot_cands.py`) | 85 | 212 | 2 | 4 |
| `rand` | 96 imágenes al azar de `image_embeddings` (`setseed(0.28)`) | 0 | 93 | 1 | 2 |
| `strat` | 32 por franja del margen zero-shot de 42 frases: [−1, 2), [2, 4), [4, 8), ≥ 8 | 61 | 65 | 2 | 0 |
| `val` (**no se usó para ajustar**) | 48 con score ≥ 2 del detector final, 32 en [0, 2) y 32 en [−3, 0), sin repetir imágenes ya vistas | 51 | 56 | 3 | 2 |

En la muestra al azar ninguna imagen es N (0/93; IC 95 % superior 3.9 %): la prevalencia es baja (≈ 1.5 %, §4).

## 3. Detector `foto-siglip-lr-v1` (H-567, D-545)

- **Frases:** 64 ([`photo_detectors/prompts/prompts-v1.json`](../../saturation_engine/services/photo_detectors/prompts/prompts-v1.json)):
  30 de producto (genéricas y por tipo: ropa, reloj, perfume, portada de libro, lienzo blanco, tela, infografía con
  medidas, producto en su caja…) y 34 de no-producto en 6 clases (logo, captura, privado, texto, vacío, sin imagen).
- **Modelo:** regresión logística L2 (`C = 0.1`, clases balanceadas) sobre `exp(logit_scale) · cos(imagen, frase)`,
  ajustada con `annot + rand + strat` (515 imágenes con embedding: 146 N, 369 P). Como es lineal en el embedding, se
  colapsa a un vector: `score = v · embedding + b` con `v = scale · Σ w_k t_k` (1152 números) y `b = −4.84`. El JSON
  ([`photo_detectors/foto-siglip-lr-v1.json`](../../saturation_engine/services/photo_detectors/foto-siglip-lr-v1.json))
  guarda frases, pesos, `v`, `b`, umbral, métricas y el SHA-256 del CSV de etiquetas.
- **Validación cruzada** (5 pliegues agrupados por producto, fuera de muestra): AUC **0.996**; umbral 2 → precisión
  0.993, recobrado 0.952 (tp 139, fp 1, fn 7); umbral 4 → precisión **0.992**, recobrado **0.877** (tp 128, fp 1, fn 18).
- **Validación apartada** (`val`, 107 imágenes P/N, nunca vistas por el ajuste):

  | franja del score | N | P | lectura |
  |---|---:|---:|---|
  | ≥ 4 | 42 | 1 | precisión 0.977 (IC 95 % 0.88–1.00) |
  | [2, 4) | 2 | 3 | |
  | [0, 2) | 7 | 21 | se escapan: guía de tallas, podio vacío, clip-art de engranajes, «producto exclusivo», capturas de comentarios |
  | [−3, 0) | 0 | 31 | |

  Recobrado estimado en la población (franjas ponderadas por su tamaño): ≈ 0.86 de las imágenes no-producto con score
  ≥ −3; por debajo de −3 no se encontró ninguna en 93 al azar, pero la cota es débil (no medido con precisión).
- **Umbral 4, no 2** (decidido con la validación por producto de §5): en imágenes cuesta poco (val: 42 de 51 N frente
  a 44 de 51) y quita la mayoría de los falsos positivos por producto.
- **Independiente de las etiquetas:** de los productos cuya foto principal marca la regla por pHash de D-331/D-332
  (`placeholder_main_images`, 1,701), el detector marca «sin ninguna foto real» 533/576 por nombre de archivo, 146/179
  logos reutilizados, 723/887 pHash compartidos, 40/50 planos y 9/9 conocidos (la regla por pHash mira solo la foto
  principal: un producto con logo de portada y fotos reales en la galería no debe caer). De los 75 productos anotados
  cuyas imágenes son todas N, marca 70; de los 143 con alguna P, ninguno (en muestra).

## 4. Tabla `photo_content` y comando `mark_photo_content` (D-545)

```bash
cd C:/Users/guerr/Documents/mse-wt-foto
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 py manage.py migrate saturation_engine 0028
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 py manage.py mark_photo_content            # idempotente
```

- Una fila por (imagen, versión del detector): `score`, `is_product_photo` (score < umbral), versión y `processed_at`
  del embedding. El score se calcula en PostgreSQL (`-(embedding_visual <#> v) + b`), 50,000 `image_id` por
  sentencia; no descarga nada ni carga el modelo. Solo escribe lo pendiente (sin fila o embedding rehecho); borra las
  filas cuyo embedding desapareció.
- Tiempos en `mse_dev`: primera pasada 245,045 imágenes en 136 s; `--rescore` (cambio de umbral) 81 s; pasada
  incremental 68 imágenes en 2.7 s; sin pendientes 0.4 s. Tamaño 101 MB (con las filas muertas del `--rescore`).
- Resultado (umbral 4, 12:22): **245,349 imágenes, 3,642 no muestran el producto (1.5 %); 3,171 de 219,170 productos
  sin ninguna foto real** (3,007 activos PRODUCT). De esos 3,171, 1,720 no los ve la regla por pHash (1,451 comunes).
- Ajuste reproducible (con el venv del vectorizador; lee la BD, no escribe en ella):
  ```bash
  OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 HF_HUB_OFFLINE=1 C:/Users/guerr/Documents/market-saturation-engine/.venv/Scripts/python.exe \
    manage.py fit_photo_detector --detector foto-siglip-lr-v1 --labels docs/evidencia/foto-valida/etiquetas-imagenes.csv \
    --sources annot,rand,strat --text-dtype bfloat16 --C 0.1 --threshold 4.0
  ```
  (Aquí se pasó `--text-embeddings` con los embeddings bf16 ya calculados por `encode_prompts.py` del scratchpad, el
  mismo cálculo: torre de texto sola, `padding="max_length"`.) La comparación fp32 frente a bf16 quedó **sin medir**
  (memoria > 50 GB toda la sesión).

## 5. Validación por producto en `cv2.8` (H-568)

Con el umbral inicial 2, de los entregables de `cv2.8` (ranking persistido `ranking-v3`) que la regla dejaría sin foto
se revisaron **60 clústeres** (los 12 del top-1000 y 48 al azar de los otros 243), mirando **todas** las fotos de hoy
de sus listados ([hojas](foto-valida/validacion-producto-cv2.8-00.jpg), [CSV](foto-valida/validacion-producto-cv2.8.csv)):

- 46 aciertos (logos de tienda, «PRIVADO», capturas, texturas vacías, frascos genéricos «Producto Privado»);
  el sombrero dibujado de 750783 cuenta como acierto: el archivo se llama «Imagen para Logo».
- **13 falsos positivos**: 3 buses de juguete, bandera de Bogotá, vinilo de mármol (la textura es el producto),
  3 etiquetas de sobres de semillas con la foto de la fruta, sobre de semillas en la mano, pila Sony, collage de
  camisetas, razuradora de nariz, camiseta de portero puesta. Score mínimo 2.1–3.6, salvo el sobre en la mano (5.5).
- 1 dudoso (silueta de zorro en «imanes para nevera»).
- Con **umbral 4**: 38 aciertos y 1 falso positivo entre los que siguen marcados → precisión por producto **0.97**
  (IC 95 % ≈ 0.87–1.00); en el top-1000 los 7 que quedan son aciertos.
- Por qué es peor por producto que por imagen: los entregables («parecen únicos») concentran tipos raros —juguetes a
  escala, semillas, banderas— cuya foto se parece a un gráfico; el filtro de valor ya quitó muchos logos obvios.
- Los embeddings de los falsos positivos son recientes (25–26 sep): no son de H-566, son errores del detector.

## 6. Efecto en `cv2.8` (H-569)

```bash
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 py scripts/foto_valida_report.py --build cv2.8 \
  --out docs/evidencia/foto-valida/informe-cv2.8.md --csv docs/evidencia/foto-valida/caen-cv2.8.csv   # 43 s, lectura
```

Sobre el ranking persistido (`ranking-v3`) más la regla `exclude_non_product_photo` (umbral 4):

| | total | sin foto real (caen) |
|---|---:|---:|
| entregables | 26,890 | **175 (0.7 %)** |
| top-100 | 100 | **4** — rangos 1 (1898059), 8 (639522), 28 (2203793) y 41 (594600): exactamente los de H-537 |
| top-1000 | 1,000 | **7** — además 244 (750783, «Imagen para Logo»), 674 (1736332, logo «cuadrosymás») y 758 (1959369, «Captura.PNG») |

- Lista completa: [`foto-valida/caen-cv2.8.csv`](foto-valida/caen-cv2.8.csv). Informe: [`informe-cv2.8.md`](foto-valida/informe-cv2.8.md).
- Con `ranking-v4` (D-474, fase B de `cv2.8` bloqueada por memoria a las 12:16) cambian los entregables: la cifra
  exacta con `ranking-v4f` queda **sin medir** hasta que se pueda repuntuar (≈ 12 GB según el agente-refresco-cv28).

## 7. `ranking-v4f` (D-546)

`ranking-v4` + `gate.exclude_non_product_photo = True` + `gate.photo_detector = "foto-siglip-lr-v1"`. Un listado cuyas
imágenes clasificadas no muestran ninguna el producto cuenta como sin foto (como un marcador de D-332); si ningún
listado del clúster con URL tiene foto, el estado es `no_producto` y falla `sin_foto`. Un listado sin imágenes
clasificadas no se juzga por esta regla. Mismo orden, compuerta y desempate que `ranking-v4`. Las versiones existentes
no leen la clave (sus configuraciones no cambian; test de regresión). `gate.values.photo_not_product` solo aparece en
`ranking-v4f`. La foto que se muestra del clúster sale de un listado con foto real cuando lo hay.

Comando para `cv2.8` (en lugar del `--ranking ranking-v4` de D-474, desde el checkout principal tras fusionar):

```bash
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 py manage.py migrate saturation_engine 0028   # ya aplicada en mse_dev
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 py manage.py mark_photo_content               # segundos si no hay pendientes
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 py manage.py score_winners_v2 --build cv2.8 --ranking ranking-v4f --ranking-only
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 py manage.py score_winners_v2 --build cv2.8 --explorer-only --explorer-gate ranking-v4f
```

## 8. Limitación: embeddings por imagen desactualizados (H-566)

El loader reescribe `product_images.url` por `(product_id, position)` y el vectorizador no vuelve a vectorizar un
producto que ya tiene embedding: el embedding de una imagen puede describir la foto que ocupaba esa posición al
vectorizar. Medido: de 5,898 pares de imágenes del mismo producto con la **misma URL de hoy** y vectorizadas en el
mismo lote, 3,256 (55 %) tienen coseno < 0.9 (una misma foto da ≈ 1: 971 pares > 0.99); con el mismo pHash de hoy,
2,871 de 6,295. Afecta a todo uso por imagen de `image_embeddings` (emparejamiento visual incluido), no solo a este
detector. La validación de §3 y §5 se hizo contra la foto de hoy, con este ruido dentro.

## 9. Tests

`py -m pytest -q` en el worktree: **1,487 passed** (1,471 de `desarrollo` + 16 nuevos en `tests/test_photo_content.py`:
detector puro, JSON versionado, marcado idempotente y re-clasificación al rehacer el embedding, versiones que no se
mezclan, `products_without_real_photo`, comandos `mark_photo_content` y `fit_photo_detector` con vectores sintéticos,
configuración de `ranking-v4f` y regresión de las demás, estado `no_producto`, `load_value_features` y
`score_winners_v2 --ranking ranking-v4f`).
