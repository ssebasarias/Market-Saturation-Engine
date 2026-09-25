# Lote `smoke` para el anotador Claude

- Generado: 2026-09-25 08:05 · BD `mse_dev` · build `cv2.3`
- Comando: `py scripts/export_review_pairs.py --out-dir docs/evidencia/etiquetas-claude/prueba --batch-id smoke --per-queue 3 --seed 42`
- Excluye pares con etiqueta de: HUMAN, CLAUDE; pares de otros lotes: sí (0 pares)
- Pares: **9** · imágenes: 31 disponibles (31 de caché, 0 descargadas), 4 fallidas · pares con algún lado sin foto: 2
- Protocolo: `docs/etiquetas-claude.md`. Salida esperada: `labels.csv` con `pair_id,pid_a,pid_b,label,confidence,reason`.

## Pares por cola

| cola | pedidos | obtenidos | fuente de la cola | respaldo |
|---|---:|---:|---|---|
| winners | 3 | 3 | pair_decisions | no |
| random | 3 | 3 | candidate_pairs | no |
| gray | 3 | 3 | candidate_pairs | no |

## Pares por origen (lo que se guarda en `pair_labels.origin`)

| origen | pares |
|---|---:|
| `candidate_pairs:gray` | 3 |
| `candidate_pairs:random` | 3 |
| `pair_decisions:winner_neighbor` | 3 |

## Imágenes fallidas (4)

| producto | foto | error |
|---|---|---|
| 1734847 | main | HTTP 403 |
| 2126502 | main | HTTP 403 |
| 2126502 | g1 | HTTP 403 |
| 2126502 | g2 | HTTP 403 |

Pares con algún lado sin ninguna foto (etiquetar solo por texto o UNSURE): `1880287-2126502`, `1121139-1734847`
