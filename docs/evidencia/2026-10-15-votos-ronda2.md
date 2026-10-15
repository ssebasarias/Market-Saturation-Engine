# Muestra de la ronda 2 del «Tinder de productos» (2026-10-15)

- **Quién:** agente-votos-2 (Claude Sonnet 5.5), rango H-715…H-719 / D-695…D-699 (propuestas).
- **Rama:** `feat/votos-ronda2` desde `desarrollo@6b2881e`, worktree `../mse-wt-votos2`. Sin fusionar ni push.
- **BD:** `mse_dev`, solo lectura, una sola transacción `REPEATABLE READ` (`default_transaction_read_only=on`,
  `max_parallel_workers_per_gather=0`). No se escribió nada. Sin GPU; `OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1`.
- **Build:** `cv2.9`. `exito` se leyó una sola vez, en la primera consulta de la instantánea: **2026-10-15 07:55:46**,
  `exito-v1` en las 144,843 filas, todas con puntuación. La muestra guarda `exito_version` y `exito_score` de esa lectura
  aunque el agente concepto-v2 reescriba `exito` después. El universo, `concept_*` y los demás datos salen de la misma
  instantánea.
- **Encargo:** aprobado por el dueño el 2026-10-15 07:28 (cronología).

## 1. Archivos

| Qué | Dónde |
|---|---|
| Script | `scripts/analysis/votos_muestra_r2.py` (reutiliza `votos_muestra.py` y `votos_analisis.py`) |
| Tests (sin BD) | `tests/test_votos_muestra_r2.py`: 14 tests; con `test_votos_analisis.py` 28 pasan |
| Muestra | [`votos-ronda2/muestra-200.json`](votos-ronda2/muestra-200.json): mismo esquema que el de la ronda 1 y, además, `exito_version`, `exito_score`, `prob_si` y `estrato` con el estrato de la ronda 2 |
| Ids de la página | [`votos-ronda2/pagina-ids.json`](votos-ronda2/pagina-ids.json): `w001…w200` barajados |
| Fotos | `votos-ronda2/fotos/<product_id>.jpg`: 200 archivos, 480 px, JPEG calidad 80 |
| Composición | [`votos-ronda2/composicion.md`](votos-ronda2/composicion.md), generada por el script |
| Descartes | [`votos-ronda2/seleccion-log.json`](votos-ronda2/seleccion-log.json) |
| Motivos de «¿por qué no?» | [`votos-ronda2/motivos.json`](votos-ronda2/motivos.json) (8 opciones, escrito a mano con su fuente) |

Comando (≈ 7 min con la BD cargada):

```bash
cd C:/Users/guerr/Documents/mse-wt-votos2
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 py -W ignore scripts/analysis/votos_muestra_r2.py     # --dry-run: sin fotos ni escritura
py -W ignore -m pytest -q tests/test_votos_muestra_r2.py tests/test_votos_analisis.py          # 28 passed
```

El `psycopg` 3 binario de este equipo falla con «Una directiva de Control de aplicaciones bloqueó este archivo»
(`_psycopg`); el script usa `psycopg2` (H-715). Por eso `votos_muestra.py` de la ronda 1 no corre hoy tal cual, y la
ronda 2 solo importa sus funciones y constantes.

## 2. Método

**Universo y filtros.** Los de la ronda 1 (`votos_muestra.POOL_SQL`) sobre `cv2.9`: vigencia `vista`, `PRODUCT`, activo,
visto desde 2026-09-25, costo ≥ 1,000 COP, foto principal real (`foto-siglip-lr-v1`, embedding vigente) y sin contenido
adulto (categorías y títulos de la ronda 1, más `estimulación|erección|orgasmo|masturbador|pene|clítoris|potenciador
sexual`, H-719). Resultado: 134,088 clústeres elegibles, 130,731 sin contenido adulto.

**Orden «éxito».** El script replica `?orden=exito` (D-646, D-647): compuerta de valor aprobada, 1–4 proveedores, sin
catálogo ni insumos; orden puro por `exito_score` y los mismos desempates; puesto *k* dentro de la categoría
(`exito_breakdown.cat`); lista por `exito_score / √k`. Lo cumplen 63,604 clústeres; 58,866 son elegibles y no son de la
ronda 1 (ni comparten clúster de `cv2.9` con un producto de la ronda 1). `exito_order_key` y `exito_mixed_order` están
probadas con un caso a mano.

**Estratos** (200 exactos, todos con la restricción común: una identidad `sg-v3` aparece ≤ 2 veces, un `title_core` una
sola vez, foto distinta por pHash ≤ 8 y coseno SigLIP ≥ 0.93, y revisión a ojo):

| Estrato | n | Cómo |
|---|---|---|
| `apuesta` | 50 | Los primeros del orden «éxito» mezclado, uno por grupo de tipo; se salta el que repite concepto: título bge-m3 con coseno ≥ 0.80 frente a otro elegido (≥ 0.88 en la primera versión), o ≥ 2/3 de las raíces de 5 letras compartidas. Llega al puesto 72 de la mezcla. |
| `duda` | 70 | Probabilidad predicha de «sí» más cercana a la frontera (abajo), por categoría (reparto por raíz del tamaño, `votos_muestra.category_targets`). Se parte de los 3,000 candidatos más cercanos a la frontera según un modelo solo de estratos, se refina con el modelo completo y entre los 280 más inciertos se reparte por déficit de banda de costo, saturación, demanda y tipo. |
| `parecido` | 40 | 5 vecinos por ganador (los 8 de `analisis-2026-10-05`: dueño y dropshipper «sí»). Vecinos por pgvector exactos (600 por imagen SigLIP y 600 por título bge-m3, sin índice); similitud = media de los dos cosenos; entre 991 y 1,161 candidatos por ganador, 424–751 fuera del universo elegible. |
| `no_probable` | 25 | Cuartil inferior de `exito_score` entre los candidatos (corte 11.27; 15,120 candidatos), repartidos por categoría, banda de costo, saturación y demanda con el déficit de la ronda 1. |
| `control` | 15 | De la ronda 1, por voto del dueño: 7 sí (los 2 primeros, ganadores), 7 no, 1 duda (el dueño solo dudó una vez). Mezclan confirmados y no confirmados por el dropshipper. Deben seguir siendo elegibles hoy (los 15 lo eran) y no se distinguen en la tarjeta. |

**Modelo de P(sí) para la zona de duda** (`prob_si`). Regresión logística L2 sobre los votos de la ronda 1: etiqueta
graduada de `exito-v1` (0.75·dueño + 0.25·dropshipper; sí del dueño = 1, no = 0, la zona intermedia —duda del dueño— no
entrena): 199 productos, 48 sí. Rasgos: estratos de `cv2.9` (categoría, banda de costo, tipo, saturación, demanda, log
costo) y, aparte, imagen SigLIP de la foto principal y título bge-m3, con bloques de peso 1/√dim. Validación cruzada
5 × 5 (`votos_analisis.evaluate`):

| rasgos | AUC | AUC p5 | exactitud balanceada | Brier |
|---|---|---|---|---|
| solo estratos | 0.800 | 0.782 | 0.754 | 0.149 |
| estratos + imagen + título (elegido: mejora el p5 en 0.057) | 0.849 | 0.839 | 0.788 | 0.143 |

La **frontera** es el umbral que maximiza la exactitud balanceada de las probabilidades fuera de muestra: P(sí) =
**0.224** (exactitud balanceada 0.821). La muestra de duda queda entre 0.217 y 0.231. Los controles llevan su
probabilidad fuera de muestra (`prob_fuente = fuera_de_muestra`); los demás, la del ajuste completo. Es una
probabilidad de «sí del dueño» entre los productos de la ronda 1: no es una tasa del catálogo (la ronda 1 era
estratificada a propósito).

## 3. Composición lograda (de `composicion.md`)

| Estrato | n | meta |
|---|---|---|
| apuesta | 50 | 50 |
| duda | 70 | 70 |
| parecido | 40 | 40 |
| no_probable | 25 | 25 |
| control | 15 | 15 |

Categoría × estrato (n total por categoría): belleza 29, bienestar 25, hogar 20, mascotas 17, moda 16, tecnología 15,
salud 15, vehículos 12, juguetería 12, deportes 11, otros 10, bebé 9, herramientas 9. La tabla completa por estrato,
banda de costo, tipo, saturación y demanda está en [`composicion.md`](votos-ronda2/composicion.md). La lista barajada
mezcla los estratos (`w001…w200`, semilla 20261016).

Los parecidos son de la misma familia que su ganador (recogedores de heces, mascarillas de labios, sérums, cámaras de
reversa, multivitamínicos): es lo pedido, y lo dice la tabla de ganadores de `composicion.md` (5 por ganador).

Descartes durante la selección: 40 (tope por proveedor 21, `title_core` repetido 4, concepto parecido 5, título
parecido 2, foto duplicada SigLIP 2, descarga 403 2, revisión visual 2, grupo de tipo 1, mismo producto que el ganador
1).

## 4. Revisión a ojo

Se vieron 4 hojas de contacto de 50 fotos (y la de los 62 productos que cambiaron al rehacer la selección). Todas son
fotos de producto o de la publicación. Se rechazaron al elegir 2 (`REVISION_VISUAL_R2`): 2164790 (captura de pantalla de
un video) y 2203082 (dos ojos de dibujo animado en un suplemento). Además se encontró un vibrador sin categoría
(«Doble Estimulación Max», 2052703) que el filtro de la ronda 1 no cubre: se añadió el filtro de títulos (H-719). Hay
tarjetas de marca de imitación (Balenciaga, Adidas, Chanel), como en la ronda 1.

## 5. Limitaciones

- Los 8 «ganadores» salen de 3 votantes (uno por rol) y de 10 «sí» del dropshipper: una base pequeña. Los parecidos
  prueban si el criterio se repite en la familia, no si el producto es un ganador.
- «Mismo producto en otra cuenta» se detecta por clúster, `title_core`, foto (SigLIP ≥ 0.93) y título (bge-m3 ≥ 0.95); un
  mismo artículo con otra foto y otro título pasa (D-696). Los vecinos de un ganador suelen ser el mismo concepto de otra
  tienda, no un producto idéntico.
- La zona de duda hereda los sesgos del modelo (pocos «sí»: 48): prefiere sin demanda y saturación alta, donde hay
  muchos productos con la misma probabilidad. Las probabilidades se parecen más entre sí de lo que se parecerían los
  productos.
- Las apuestas dependen de `exito-v1`, que mueve la cabeza con un a priori de INVIMA (D-677): 9 de las 50 apuestas son de
  Bienestar, casi todas suplementos con INVIMA declarado sin verificar. Es justo lo que la ronda 2 mide.
- Ninguna foto de la ronda 2 se compara con las 200 de la ronda 1 (salvo los controles, que son esas fotos).
- La selección no es reproducible bit a bit sobre otra BD: `last_seen_at`, `photo_content` y `supplier_groups` cambian con
  el loader (las corridas de esta mañana dieron universos de 134,101 y 134,088 clústeres). La muestra
  publicada es el JSON.

## 6. Cronología

Filas añadidas en `docs/bitacora/cronologia.md` (08:0x, agente-votos-2).
