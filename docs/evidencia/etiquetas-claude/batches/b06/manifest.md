# Lote `b06` para el anotador Claude

- Generado: 2026-09-26 08:30 · BD `mse_dev` · build `cv2.7`
- Comando: `py scripts/export_review_pairs.py --batch-id b06 --build cv2.7 --per-queue 100 --queues rule:PRICE_GAP,rule:VISUAL_TITLE,rule:LOW_SIGNAL --rule-visual-min 0.68 --rule-title-min 0.85 --cache-dir C:/Users/guerr/Documents/market-saturation-engine/raw_data/label_cache`
- Excluye pares con etiqueta de: HUMAN, CLAUDE; pares de otros lotes: sí (1554 pares)
- Pares: **300** · imágenes: 689 disponibles (14 de caché, 675 descargadas), 3 fallidas · pares con algún lado sin foto: 0
- Protocolo: `docs/etiquetas-claude.md`. Salida esperada: `labels.csv` con `pair_id,pid_a,pid_b,label,confidence,reason`.

## Pares por cola

| cola | pedidos | obtenidos | fuente de la cola | respaldo |
|---|---:|---:|---|---|
| rule:PRICE_GAP | 100 | 100 | pair_decisions | no |
| rule:VISUAL_TITLE | 100 | 100 | pair_decisions | no |
| rule:LOW_SIGNAL | 100 | 100 | pair_decisions | no |

## Pares por origen (lo que se guarda en `pair_labels.origin`)

| origen | pares |
|---|---:|
| `rule:low_signal` | 100 |
| `rule:price_gap` | 100 |
| `rule:visual_title` | 100 |

## Colas por regla (estratos de `pair_decisions.reason`, D-314)

Muestra aleatoria por `md5(semilla:pid_a:pid_b)`, semilla `d314`. «población» = pares del build con ese motivo, entre proveedores distintos, con los dos listados vendibles hoy y los filtros de la regla; «abiertos» = de ellos, sin etiqueta de las fuentes excluidas ni en otro lote. Peso de un par del lote = abiertos / pares del lote.

| cola | origen | pares en el lote | población | abiertos | peso | filtros |
|---|---|---:|---:|---:|---:|---|
| rule:PRICE_GAP | `rule:price_gap` | 100 | 5,084 | 5,084 | 50.8 | {"misma_foto": {"visual_cos_min": 0.93, "phash_min_hamming_max": 2}} |
| rule:VISUAL_TITLE | `rule:visual_title` | 100 | 236,237 | 236,236 | 2,362.4 | — |
| rule:LOW_SIGNAL | `rule:low_signal` | 100 | 202,048 | 202,025 | 2,020.2 | {"visual_cos_min": 0.68, "title_cos_minilm_min": 0.85} |

## Imágenes fallidas (3)

| producto | foto | error |
|---|---|---|
| 1048954 | main | HTTP 403 |
| 1822850 | g1 | HTTP 403 |
| 1822850 | g2 | HTTP 403 |

## Resultado (09:02)

Anotado por 5 anotadores Opus (partes de 60) e importado con `import_claude_labels.py --strict`: 300 etiquetas (203 DIFFERENT, 59 SAME, 18 VARIANT, 20 UNSURE). Tres pares de la parte 1 reetiquetados a DIFFERENT/baja por D-370 (original vs réplica). Precisión por regla en `../../precision-reglas-cv2.7-b06.md`: `LOW_SIGNAL` 96 %, `VISUAL_TITLE` 43 % (H-390), `PRICE_GAP` misma foto 64 % (H-391).
