# Cola `dropi`: lote `b10` de pares a partir de las sondas del buscador de Dropi (2026-09-30)

- **Quién:** agente-cola-dropi (Claude Opus 5.5), rango H-605…H-609 / D-585…D-589.
- **Rama:** `feat/cola-dropi` desde `desarrollo@abc7137`, worktree `../mse-wt-cola-dropi`. El lote `b10` se exportó
  al checkout principal y se confirmó en `desarrollo` (`63eb297`, solo `pairs.json`, `manifest.md` y el brief).
- **BD:** `mse_dev` (solo lectura). Build `cv2.8` (publicado), identidad `sg-v2`.
- **No se entró en Dropi** ni se usaron credenciales: la entrada son las sondas del 28 sep
  ([evidencia](2026-09-28-sonda-dropi-sesion.md), `sonda-dropi-28/lote*.json`).
- **Datos:** [`cola-dropi/`](cola-dropi/): `pares-b10.csv` (entrada de la exportación), `estratos-b10.csv` (grupo,
  modo, consulta, puesto y parecido de cada par; **no** es para los anotadores), `resumen-b10.md` (embudo y conteos
  por candidato) y `comprobacion-b10.md` (comprobación del lote exportado). Todo generado por script.

## 1. Qué se hizo y por qué

El 28 sep el orquestador encontró 19 falsos únicos (H-540) y 6 más «saturados por nombre» en la cabeza de `cv2.8`:
Dropi muestra el mismo producto en varias identidades que ya están en `mse_dev`, pero el emparejamiento no las une.
Este lote convierte esas búsquedas en pares para el anotador: el candidato frente a los listados de **otra identidad**
que devolvió Dropi, para enseñar a unir el mismo producto de varios proveedores, y un ≈ 25 % de negativos (los únicos
confirmados frente a lo más parecido que encontró Dropi) para enseñar a no unir lo que solo se parece.

## 2. Comandos

```bash
# 1) pares (worktree; lee mse_dev y los lotes b01…b09 del checkout principal)
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 py scripts/exp/dropi_probe_pairs.py \
    --out-csv docs/evidencia/cola-dropi/pares-b10.csv --out-strata docs/evidencia/cola-dropi/estratos-b10.csv \
    --out-summary docs/evidencia/cola-dropi/resumen-b10.md                                   # 13:09
# 2) exportación con fotos (código del worktree; lote y fotos en el checkout principal)
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 py scripts/export_review_pairs.py --batch-id b10 --queues dropi --build cv2.8 \
    --pairs-csv docs/evidencia/cola-dropi/pares-b10.csv \
    --out-dir C:/Users/guerr/Documents/market-saturation-engine/docs/evidencia/etiquetas-claude/batches \
    --cache-dir C:/Users/guerr/Documents/market-saturation-engine/raw_data/label_cache        # 13:11, 106 s
# 3) comprobación del lote
py scripts/exp/dropi_batch_check.py --pairs C:/Users/guerr/Documents/market-saturation-engine/docs/evidencia/etiquetas-claude/batches/b10/pairs.json \
    --csv docs/evidencia/cola-dropi/pares-b10.csv --strata docs/evidencia/cola-dropi/estratos-b10.csv \
    --parts 0-63,64-127,128-191,192-255,256-320,321-385 --examples 2 > docs/evidencia/cola-dropi/comprobacion-b10.md
# 4) hojas de contacto de la parte 1 (prueba de fotos)
py .claude/skills/mse-etiquetado/scripts/contact_sheet.py --pairs docs/evidencia/etiquetas-claude/batches/b10/pairs.json \
    --from 0 --to 63 --out <scratchpad>/prueba_b10_part1/hojas
```

## 3. Cómo se eligen los pares (D-586, propuesta)

- **Entrada:** 209 consultas de 141 candidatos (`lote1`–`lote8` y `lote10`; `lote9` no trae filas). Por fila:
  `[product_id, supplier_id, proveedor, precio, stock, título]`.
- **Par elegible:** (candidato, listado devuelto) con el listado en `products`, `PRODUCT` activo y de otra identidad
  `sg-v2` (una cuenta sin fila es su propia identidad; la identidad se toma de la BD, no de la sonda). Fuera los pares
  con etiqueta en `pair_labels` (cualquier fuente) y los de `b01`…`b09`. Si el mismo listado sale en varios modos,
  cuenta el de más prioridad del grupo.
- **Grupos**, con los veredictos a mano del orquestador (listas de `scripts/exp/brand_probe_validate.py`):
  - `pos:falso_unico`: los 24 falsos únicos (H-540 y lote 7) y el magnesio con ashwagandha (1085004), corregido a
    saturado en H-577. Orden Clásica > IA > foto. Tope 10 por candidato.
  - `pos:otro`: los demás candidatos con resultados, sin veredicto (sin concluir, nicho, cabeza de `cv2.8`). Mismo
    orden. Tope 4.
  - `neg:unico`: los 27 únicos confirmados que quedan de H-541 y los 2 héroes rescatados de H-577 (Peti Poop 494596 y
    chaleco de brazos 1829898). Orden IA > Clásica > foto: lo más parecido que Dropi encontró con otras palabras.
    Tope 3.
  - `neg:tipo`: únicos por modelo en un tipo saturado (H-541: FAN-20, GT1, YBH-13, Cleanhome, La Patrona). Como
    `neg:unico`.
- **Dentro de cada modo**, más parecido de título primero: coseno bge de `product_title_embeddings`; sin embedding,
  `difflib` sobre `title_core` o el título (18 pares). Primero un listado por identidad rival; si sobran huecos, un
  segundo (≤ 2 por identidad). Un par ya elegido para un candidato no se repite en otro.
- **Orden del lote:** pseudoaleatorio con semilla (`md5("b10":pid_a:pid_b)`), para que cada parte mezcle candidatos y
  grupos.
- **Lo que ve el anotador:** `origin` = `dropi:cls`, `dropi:sem` o `dropi:img` (va a `pair_labels.origin`) y
  `queue = dropi`. El grupo esperado no está en `pairs.json` (comprobado: 0 apariciones de `pos:`, `neg:`, `grupo` y
  `p_same`). La hoja de contacto no muestra `origin` y el brief pide ignorarlo (D-193).

## 4. Resultado (H-605, H-606)

Embudo (copiado de `cola-dropi/resumen-b10.md`, generado):

| paso | filas |
|---|---:|
| filas de las sondas | 2,267 |
| el propio candidato | 146 |
| el listado no está en `mse_dev` | 278 |
| no vendible hoy | 0 |
| misma identidad `sg-v2` que el candidato | 296 |
| pares elegibles (distintos) | 1,523 |
| ya con etiqueta | 2 |
| en otro lote (`b01`…`b09`) | 0 |
| **elegidos** | **386** |

Por grupo y modo:

| grupo | Clásica | IA | foto | total | % |
|---|---:|---:|---:|---:|---:|
| `pos:falso_unico` | 172 | 55 | 5 | 232 | 60.1 |
| `pos:otro` | 24 | 16 | 12 | 52 | 13.5 |
| `neg:unico` | 4 | 45 | 38 | 87 | 22.5 |
| `neg:tipo` | 0 | 15 | 0 | 15 | 3.9 |
| **total** | 200 | 131 | 55 | 386 | 100 |

- **Positivos esperados:** 232 de los falsos únicos (+ 52 sin veredicto). **Negativos:** 102 (26.4 %).
- **Candidatos:** 80 de 141 con al menos un par (25 falsos únicos, 21 sin veredicto, 29 únicos confirmados o
  rescatados, 5 de tipo saturado). De los 61 sin par, 20 solo se buscaron por ID (`lote8`: Dropi devuelve el propio
  listado). Los otros 41 solo tienen búsquedas por nombre sin otra identidad vendible en `mse_dev` (libros, cuadernos,
  herbicidas de Zupertools, ToroX, Muqi…). Detalle por candidato en `resumen-b10.md`.
- Solo 1 de los 386 pares comparte clúster en `cv2.8`.
- **Exportación** (`b10/manifest.md`): 386 de 386 filas del CSV en el lote (0 inválidas, 0 con etiqueta, 0 de otro
  lote, 0 sin ficha). Fotos: 500 pedidas para 463 productos; 497 disponibles (11 de caché, 486 descargadas) y **3
  fallidas** (HTTP 403: `2100866/g1`, `2136078/g1`, `2136078/g2`). **4 pares** tienen un lado sin ninguna foto porque
  el listado no tiene URL de imagen en la BD (1989616, 1990093, 2040961, 2186129): henna Piluss, remolacha softgel y
  un mini shaver. 725 de 772 lados traen una sola foto.

## 5. Parecido de título por grupo (H-607)

Coseno bge (de `comprobacion-b10.md`, generado):

| grupo | modo | pares con bge | mediana | p25 | p75 |
|---|---|---:|---:|---:|---:|
| `neg:tipo` | IA | 14 | 0.701 | 0.621 | 0.754 |
| `neg:unico` | Clásica | 4 | 0.599 | 0.545 | 0.656 |
| `neg:unico` | foto | 36 | 0.469 | 0.451 | 0.563 |
| `neg:unico` | IA | 45 | 0.607 | 0.576 | 0.681 |
| `pos:falso_unico` | Clásica | 162 | 0.730 | 0.668 | 0.831 |
| `pos:falso_unico` | foto | 5 | 0.509 | 0.494 | 0.556 |
| `pos:falso_unico` | IA | 51 | 0.631 | 0.514 | 0.688 |
| `pos:otro` | Clásica | 23 | 0.663 | 0.611 | 0.738 |
| `pos:otro` | foto | 12 | 0.424 | 0.331 | 0.467 |
| `pos:otro` | IA | 16 | 0.657 | 0.535 | 0.750 |

- Los negativos de tipo (otro modelo del mismo tipo, mediana 0.701) se parecen en título casi tanto como los falsos
  únicos por nombre (0.730). Los cuartiles se solapan.
- El título solo no separa «mismo producto» de «mismo tipo». Hacen falta fotos y etiquetas.

## 6. Partes para los anotadores

Seis partes de 64–65 pares (de `comprobacion-b10.md`):

| parte | índices | pares | `pos:falso_unico` | `pos:otro` | `neg:unico` | `neg:tipo` | Clásica | IA | foto | sin foto en un lado |
|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | 0–63 | 64 | 35 | 14 | 15 | 0 | 34 | 17 | 13 | 0 |
| 2 | 64–127 | 64 | 41 | 8 | 14 | 1 | 33 | 23 | 8 | 1 |
| 3 | 128–191 | 64 | 36 | 10 | 14 | 4 | 31 | 22 | 11 | 0 |
| 4 | 192–255 | 64 | 41 | 7 | 14 | 2 | 36 | 21 | 7 | 2 |
| 5 | 256–320 | 65 | 42 | 6 | 12 | 5 | 35 | 22 | 8 | 0 |
| 6 | 321–385 | 65 | 37 | 7 | 18 | 3 | 31 | 26 | 8 | 1 |

- **Brief:** `batches/b10/brief-anotador-b10.md`. Es la plantilla de la skill rellena. El orquestador pasa el texto
  entero precedido de `PARTE=<N>`; la tabla del brief da el rango, la carpeta de trabajo
  (`<scratchpad>/anotador_b10_part<N>/`) y el CSV (`labels-part<N>.csv`).
- Respecto a la plantilla, el brief quita `origin` de los campos descritos, pide ignorar `origin` y `queue`, avisa de
  que un listado puede salir en varios pares y añade «otra fórmula o producto de la misma marca» a DIFFERENT.
- **Prueba de fotos:** las 64 hojas de la parte 1 se generaron con `rc=0`, sin marcas `FALTA` ni `ERR`. Se revisaron
  con Read dos hojas:
  - 0003: dos tubos Ceelike 120 ml frente a uno; se ven las fotos de los dos lados.
  - 0005: gorra Travel Hair con 3 fotos frente a una camisa de otra identidad, que salió en la búsqueda por foto.

## 7. Ejemplos

Primeros del lote por grupo y modo (de `comprobacion-b10.md`):

| grupo | modo | índice | A | B |
|---|---|---:|---|---|
| `pos:falso_unico` | Clásica | 2 | Mini Joyero De Lujo Organizador De Joyas | DI Mini Joyero Circular |
| `pos:falso_unico` | Clásica | 3 | KIT. X2 CEELIKE NanoHydroxyapatite 120ml | CEELIKE P |
| `pos:falso_unico` | IA | 4 | Feromona Love Bombed 100 ML | Perfume Feromonas Pheromen |
| `pos:falso_unico` | foto | 24 | super magnesio y ashwagandha IMVIMA | Magnesio Complex 8 en 1 - 1000 mg |
| `neg:unico` | IA | 1 | Extensión Multicarg Enrollable | CARGADOR INALÁMBRICO 3 EN 1 PLEGABLE |
| `neg:unico` | IA | 36 | Flosser Palillo Hilo Dental X50 | Pato Dispensador de Palillos de Dientes |
| `neg:unico` | foto | 5 | GORRA DE MUJER TRAVEL HAIR | CAMISA MC CROP TOP JULIANA |
| `neg:unico` | Clásica | 211 | GUMMIES SOURSOP | summervibes Qizfyzz Soursop Bitters Liqu |
| `neg:tipo` | IA | 125 | SET X3 DE CEPILLOS CLEANHOME | KIT DE CEPILLOS DE LIMPIEZA |
| `neg:tipo` | IA | 137 | lonchera electrica | Lonchera Ybh-13 - Compacta Y Práctica |

## 8. Límites (lo que no está medido)

- «Positivo esperado» es el grupo del candidato, **no** una etiqueta. Sus resultados incluyen productos distintos:
  - Truly: 10 productos de la marca (cremas, aceites, kits).
  - Shampoo en barra: aceites de romero, porque la consulta IA iba del aceite del combo.
  - Love Bombed: perfumes de feromonas de otras marcas.
  - La proporción real de SAME/VARIANT la darán las etiquetas, por grupo y modo (`estratos-b10.csv`).
- Los negativos por foto a veces son triviales, por ejemplo una gorra frente a una camisa. La búsqueda por foto
  devuelve el mismo estilo de foto, no el mismo producto (H-541).
- La cobertura de este embudo es de filas de sonda, no de publicaciones únicas. No es comparable con el 22/23…25/26 de
  H-540.
- Las sondas del 30 sep (`docs/evidencia/sonda-dropi-30/`, del orquestador, sin confirmar) no se usaron.
- No se lanzaron anotadores (lo hace el orquestador) ni se importaron etiquetas.

## 9. Código (rama `feat/cola-dropi`)

- `saturation_engine/views/v2/csv_queue.py`: lectura y filtro del CSV (cola `dropi`).
- `scripts/export_review_pairs.py`: `--queues dropi --pairs-csv FILE`.
- `saturation_engine/services/claude_labels.py`: sección del manifiesto con el embudo del CSV.
- `scripts/exp/dropi_probe_pairs.py`: el constructor de pares.
- `scripts/exp/dropi_batch_check.py`: la comprobación del lote.
- `tests/test_csv_queue.py`: 6 tests.
- Suites relacionadas: `test_csv_queue`, `test_claude_labels_scripts`, `test_rule_queue` y `test_verif_queue` dan
  41 passed; `test_api_v2`, `test_pair_scorer_claude_labels` y `test_winners_v2_claude_basis` dan 99 passed. La suite
  completa no se corrió (memoria compartida con el scraper y el vectorizador).
