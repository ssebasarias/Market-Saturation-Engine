# Lote `b10` para el anotador Claude

- Generado: 2026-09-30 13:11 · BD `mse_dev` · build `cv2.8`
- Comando: `py scripts/export_review_pairs.py --batch-id b10 --queues dropi --build cv2.8 --pairs-csv docs/evidencia/cola-dropi/pares-b10.csv --out-dir C:/Users/guerr/Documents/market-saturation-engine/docs/evidencia/etiquetas-claude/batches --cache-dir C:/Users/guerr/Documents/market-saturation-engine/raw_data/label_cache`
- Excluye pares con etiqueta de: HUMAN, CLAUDE; pares de otros lotes: sí (3712 pares)
- Pares: **386** · imágenes: 497 disponibles (11 de caché, 486 descargadas), 3 fallidas · pares con algún lado sin foto: 4
- Protocolo: `docs/etiquetas-claude.md`. Salida esperada: `labels.csv` con `pair_id,pid_a,pid_b,label,confidence,reason`.

## Pares por cola

| cola | pedidos | obtenidos | fuente de la cola | respaldo |
|---|---:|---:|---|---|
| dropi | 386 | 386 | csv | no |

## Pares por origen (lo que se guarda en `pair_labels.origin`)

| origen | pares |
|---|---:|
| `dropi:cls` | 200 |
| `dropi:img` | 55 |
| `dropi:sem` | 131 |

## Cola `dropi` (pares de un CSV)

- CSV: `docs\evidencia\cola-dropi\pares-b10.csv`; el orden del lote es el del CSV.

| paso | pares |
|---|---:|
| filas del CSV | 386 |
| inválidas | 0 |
| repetidas | 0 |
| con etiqueta | 0 |
| en otro lote | 0 |
| con un lado fuera de `products` | 0 |
| con un lado no vendible | 0 |
| misma cuenta | 0 |
| sin ficha al enriquecer | 0 |
| **en el lote** | **386** |

## Imágenes fallidas (3)

| producto | foto | error |
|---|---|---|
| 2100866 | g1 | HTTP 403 |
| 2136078 | g1 | HTTP 403 |
| 2136078 | g2 | HTTP 403 |

Pares con algún lado sin ninguna foto (etiquetar solo por texto o UNSURE): `1989616-2196198`, `2040961-2188255`, `1990093-2196198`, `1478125-2186129`
