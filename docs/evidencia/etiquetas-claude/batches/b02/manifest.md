# Lote `b02` para el anotador Claude

- Generado: 2026-09-25 08:27 · BD `mse_dev` · build `cv2.3`
- Comando: `py scripts/export_review_pairs.py --batch-id b02 --queues winners,gray --per-queue 150 --seed 2`
- Excluye pares con etiqueta de: HUMAN, CLAUDE; pares de otros lotes: sí (300 pares)
- Pares: **300** · imágenes: 1213 disponibles (54 de caché, 1159 descargadas), 43 fallidas · pares con algún lado sin foto: 14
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

## Imágenes fallidas (43)

| producto | foto | error |
|---|---|---|
| 835884 | g1 | UnidentifiedImageError: cannot identify image file <_io.BytesIO object at 0x000002BE07358FE0> / UnidentifiedImageError: cannot identify image file <_io.BytesIO object at 0x000002BE0731B6A0> |
| 1423224 | main | HTTP 403 |
| 1423224 | g1 | HTTP 403 |
| 1423224 | g2 | HTTP 403 |
| 1452341 | g1 | ConnectionError: HTTPSConnectionPool(host='cdn.example.com', port=443): Max retries exceeded with url: /colombia/products/1452341/1731094232730cef99-4f29-4119-8d50-25fb1c257607.66c57690a73119003d081d230ccd238b.webp (Caused by NameResolutionError("HTTPSConnection(host='cdn.example.com', port=443): Fa |
| 1556547 | main | HTTP 403 |
| 1591555 | main | HTTP 403 |
| 1591555 | g2 | HTTP 403 |
| 1684375 | main | HTTP 403 |
| 1767404 | main | HTTP 403 |
| 1841933 | main | HTTP 403 |
| 1851195 | main | HTTP 403 |
| 1851195 | g1 | HTTP 403 |
| 1851195 | g2 | HTTP 403 |
| 1859113 | main | HTTP 403 |
| 1859113 | g1 | HTTP 403 |
| 1859113 | g2 | HTTP 403 |
| 1878577 | main | HTTP 403 |
| 1878577 | g1 | HTTP 403 |
| 1878577 | g2 | HTTP 403 |
| 1940961 | main | HTTP 403 |
| 1940961 | g1 | HTTP 403 |
| 1940961 | g2 | HTTP 403 |
| 1948424 | main | HTTP 403 |
| 1948424 | g1 | HTTP 403 |
| 1948424 | g2 | HTTP 403 |
| 2074121 | main | HTTP 403 |
| 2074121 | g1 | HTTP 403 |
| 2074121 | g2 | HTTP 403 |
| 2093931 | g1 | HTTP 403 |
| 2100866 | main | HTTP 403 |
| 2100866 | g1 | HTTP 403 |
| 2111474 | main | HTTP 403 |
| 2111474 | g1 | HTTP 403 |
| 2111474 | g2 | HTTP 403 |
| 2122839 | main | HTTP 403 |
| 2122839 | g1 | HTTP 403 |
| 2122839 | g2 | HTTP 403 |
| 2128087 | main | HTTP 403 |
| 2128087 | g1 | HTTP 403 |
| 2128087 | g2 | HTTP 403 |
| 2161348 | g1 | HTTP 403 |
| 2161348 | g2 | HTTP 403 |

Pares con algún lado sin ninguna foto (etiquetar solo por texto o UNSURE): `1940961-2036227`, `2099540-2111474`, `270660-1748311`, `1851195-1919946`, `1373811-1859113`, `1556547-2052278`, `1992250-2074121`, `1400907-1878577`, `926366-1423224`, `2088360-2122839`, `1292857-1948424`, `926160-1841933`, `258151-1684375`, `1859317-2128087`
