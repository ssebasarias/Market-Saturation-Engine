# Lote `prueba-rule` para el anotador Claude

- Generado: 2026-09-26 08:26 · BD `mse_dev` · build `cv2.7`
- Comando: `py scripts/export_review_pairs.py --batch-id prueba-rule --out-dir C:/Users/guerr/AppData/Local/Temp/claude/c--Users-guerr-Documents-market-saturation-engine/37ab6582-444c-46f1-bcd7-6aad4bf710e8/scratchpad/lotes --build cv2.7 --per-queue 3 --no-images --queues rule:VISUAL_HIGH,rule:VISUAL_TITLE,rule:LOW_SIGNAL --rule-visual-min 0.68 --rule-title-min 0.85`
- Excluye pares con etiqueta de: HUMAN, CLAUDE; pares de otros lotes: sí (0 pares)
- Pares: **9** · imágenes: 0 disponibles (0 de caché, 0 descargadas), 0 fallidas · pares con algún lado sin foto: 9
- Protocolo: `docs/etiquetas-claude.md`. Salida esperada: `labels.csv` con `pair_id,pid_a,pid_b,label,confidence,reason`.

## Pares por cola

| cola | pedidos | obtenidos | fuente de la cola | respaldo |
|---|---:|---:|---|---|
| rule:VISUAL_HIGH | 3 | 3 | pair_decisions | no |
| rule:VISUAL_TITLE | 3 | 3 | pair_decisions | no |
| rule:LOW_SIGNAL | 3 | 3 | pair_decisions | no |

## Pares por origen (lo que se guarda en `pair_labels.origin`)

| origen | pares |
|---|---:|
| `rule:low_signal` | 3 |
| `rule:visual_high` | 3 |
| `rule:visual_title` | 3 |

## Colas por regla (estratos de `pair_decisions.reason`, D-314)

Muestra aleatoria por `md5(semilla:pid_a:pid_b)`, semilla `d314`. «población» = pares del build con ese motivo, entre proveedores distintos, con los dos listados vendibles hoy y los filtros de la regla; «abiertos» = de ellos, sin etiqueta de las fuentes excluidas ni en otro lote. Peso de un par del lote = abiertos / pares del lote.

| cola | origen | pares en el lote | población | abiertos | peso | filtros |
|---|---|---:|---:|---:|---:|---|
| rule:VISUAL_HIGH | `rule:visual_high` | 3 | 83,952 | 83,952 | 27,984.0 | — |
| rule:VISUAL_TITLE | `rule:visual_title` | 3 | 236,237 | 236,236 | 78,745.3 | — |
| rule:LOW_SIGNAL | `rule:low_signal` | 3 | 202,048 | 202,025 | 67,341.7 | {"visual_cos_min": 0.68, "title_cos_minilm_min": 0.85} |

Pares con algún lado sin ninguna foto (etiquetar solo por texto o UNSURE): `2050606-2133312`, `1718495-2181632`, `927616-1947423`, `1628566-1822439`, `374135-2003824`, `1909494-2057485`, `2072261-2092104`, `1009568-1644244`, `853290-1185427`
