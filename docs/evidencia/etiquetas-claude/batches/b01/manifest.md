# Lote `b01` para el anotador Claude

- Generado: 2026-09-25 08:13 · BD `mse_dev` · build `cv2.3`
- Comando: `py scripts/export_review_pairs.py --batch-id b01 --queues winners,random,gray --per-queue 100 --seed 1`
- Excluye pares con etiqueta de: HUMAN, CLAUDE; pares de otros lotes: sí (0 pares)
- Pares: **300** · imágenes: 1215 disponibles (0 de caché, 1215 descargadas), 29 fallidas · pares con algún lado sin foto: 13
- Protocolo: `docs/etiquetas-claude.md`. Salida esperada: `labels.csv` con `pair_id,pid_a,pid_b,label,confidence,reason`.

## Pares por cola

| cola | pedidos | obtenidos | fuente de la cola | respaldo |
|---|---:|---:|---|---|
| winners | 100 | 100 | pair_decisions | no |
| random | 100 | 100 | candidate_pairs | no |
| gray | 100 | 100 | candidate_pairs | no |

## Pares por origen (lo que se guarda en `pair_labels.origin`)

| origen | pares |
|---|---:|
| `candidate_pairs:gray` | 100 |
| `candidate_pairs:random` | 100 |
| `clusters_v2:intra` | 25 |
| `pair_decisions:winner_neighbor` | 75 |

## Imágenes fallidas (29)

| producto | foto | error |
|---|---|---|
| 918021 | g1 | HTTP 403 |
| 1072430 | main | HTTP 403 |
| 1072430 | g1 | HTTP 403 |
| 1072430 | g2 | HTTP 403 |
| 1512982 | main | HTTP 403 |
| 1512982 | g1 | HTTP 403 |
| 1512982 | g2 | HTTP 403 |
| 1849807 | main | HTTP 403 |
| 1849807 | g1 | HTTP 403 |
| 1849807 | g2 | HTTP 403 |
| 1894244 | main | HTTP 403 |
| 1894244 | g1 | HTTP 403 |
| 1894244 | g2 | HTTP 403 |
| 1894463 | main | HTTP 403 |
| 1908915 | g2 | HTTP 403 |
| 1942924 | main | HTTP 403 |
| 1983888 | main | HTTP 403 |
| 2073866 | main | HTTP 403 |
| 2073866 | g1 | HTTP 403 |
| 2073866 | g2 | HTTP 403 |
| 2105968 | main | HTTP 403 |
| 2139535 | main | HTTP 403 |
| 2139535 | g1 | HTTP 403 |
| 2139535 | g2 | HTTP 403 |
| 2141317 | main | HTTP 403 |
| 2141317 | g1 | HTTP 403 |
| 2141317 | g2 | HTTP 403 |
| 2156781 | main | HTTP 403 |
| 2156781 | g1 | HTTP 403 |

Pares con algún lado sin ninguna foto (etiquetar solo por texto o UNSURE): `427242-2073866`, `921041-1990679`, `1944064-2139535`, `193361-1849807`, `349571-1990004`, `2105948-2105968`, `2095865-2096244`, `1983888-2127573`, `1664280-2141317`, `1072430-2158955`, `1936032-1990456`, `585170-1512982`, `1894244-1920838`
