# Lote `b03` para el anotador Claude

- Generado: 2026-09-25 21:55 · BD `mse_dev` · build `cv2.5`
- Comando: `py scripts/export_review_pairs.py --batch-id b03 --queues winners,gray --per-queue 150 --seed 3 --build cv2.5`
- Excluye pares con etiqueta de: HUMAN, CLAUDE; pares de otros lotes: sí (600 pares)
- Pares: **300** · imágenes: 614 disponibles (14 de caché, 600 descargadas), 3 fallidas · pares con algún lado sin foto: 2
- Protocolo: `docs/etiquetas-claude.md`. Salida esperada: `labels.csv` con `pair_id,pid_a,pid_b,label,confidence,reason`.

## Pares por cola

| cola | pedidos | obtenidos | fuente de la cola | respaldo |
|---|---:|---:|---|---|
| winners | 150 | 150 | pair_decisions | no |
| gray | 150 | 150 | candidate_pairs | no |

## Pares por origen (lo que se guarda en `pair_labels.origin`)

| origen | pares |
|---|---:|
| `candidate_pairs:gray` | 150 |
| `clusters_v2:intra` | 37 |
| `pair_decisions:winner_neighbor` | 113 |

## Imágenes fallidas (3)

| producto | foto | error |
|---|---|---|
| 1070941 | g1 | HTTP 403 |
| 1070941 | g2 | HTTP 403 |
| 2151388 | main | HTTP 403 |

Pares con algún lado sin ninguna foto (etiquetar solo por texto o UNSURE): `1738817-2040957`, `1738819-2040957`
