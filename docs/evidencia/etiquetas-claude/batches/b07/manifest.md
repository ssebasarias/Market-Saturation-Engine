# Lote `b07` para el anotador Claude

- Generado: 2026-09-26 09:01 · BD `mse_dev` · build `cv2.7`
- Comando: `py scripts/export_review_pairs.py --batch-id b07 --build cv2.7 --per-queue 100 --queues rule:VISUAL_HIGH --cache-dir C:/Users/guerr/Documents/market-saturation-engine/raw_data/label_cache --out-dir docs/evidencia/etiquetas-claude/batches`
- Excluye pares con etiqueta de: HUMAN, CLAUDE; pares de otros lotes: sí (1854 pares)
- Pares: **100** · imágenes: 233 disponibles (12 de caché, 221 descargadas), 0 fallidas · pares con algún lado sin foto: 0
- Protocolo: `docs/etiquetas-claude.md`. Salida esperada: `labels.csv` con `pair_id,pid_a,pid_b,label,confidence,reason`.

## Pares por cola

| cola | pedidos | obtenidos | fuente de la cola | respaldo |
|---|---:|---:|---|---|
| rule:VISUAL_HIGH | 100 | 100 | pair_decisions | no |

## Pares por origen (lo que se guarda en `pair_labels.origin`)

| origen | pares |
|---|---:|
| `rule:visual_high` | 100 |

## Colas por regla (estratos de `pair_decisions.reason`, D-314)

Muestra aleatoria por `md5(semilla:pid_a:pid_b)`, semilla `d314`. «población» = pares del build con ese motivo, entre proveedores distintos, con los dos listados vendibles hoy y los filtros de la regla; «abiertos» = de ellos, sin etiqueta de las fuentes excluidas ni en otro lote. Peso de un par del lote = abiertos / pares del lote.

| cola | origen | pares en el lote | población | abiertos | peso | filtros |
|---|---|---:|---:|---:|---:|---|
| rule:VISUAL_HIGH | `rule:visual_high` | 100 | 83,952 | 83,952 | 839.5 | — |

## Resultado (09:11)

Anotado por 2 anotadores Opus (partes de 50) e importado con `import_claude_labels.py --strict`: 100 etiquetas (74 SAME, 13 VARIANT, 10 DIFFERENT, 3 UNSURE). Precisión del ACCEPT `VISUAL_HIGH` 87/97 = 90 % (H-393); informe en `../../precision-reglas-cv2.7-b07.md`.
