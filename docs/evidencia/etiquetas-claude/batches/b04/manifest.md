# Lote `b04` para el anotador Claude

- Generado: 2026-09-25 23:39 · BD `mse_dev` · build `cv2.5`
- Comando: `py scripts/export_review_pairs.py --batch-id b04 --queues verif --build cv2.5 --top 100 --cache-dir C:/Users/guerr/Documents/market-saturation-engine/raw_data/label_cache`
- Excluye pares con etiqueta de: HUMAN, CLAUDE; pares de otros lotes: sí (900 pares)
- Pares: **362** · imágenes: 529 disponibles (13 de caché, 516 descargadas), 10 fallidas · pares con algún lado sin foto: 7
- Protocolo: `docs/etiquetas-claude.md`. Salida esperada: `labels.csv` con `pair_id,pid_a,pid_b,label,confidence,reason`.

## Pares por cola

| cola | pedidos | obtenidos | fuente de la cola | respaldo |
|---|---:|---:|---|---|
| verif | 1600 | 362 | pair_decisions | no |

## Pares por origen (lo que se guarda en `pair_labels.origin`)

| origen | pares |
|---|---:|
| `verif:text` | 37 |
| `verif:top` | 325 |

## Cola `verif` (verificación de la cabeza, D-282 / D-320)

- Candidatos: **100** de los 100 pedidos, orden `rank_v2`; con al menos un par: **56**; sin ningún par que revisar: 44.
- Pares: **362** (`verif:top` 325, `verif:text` 37); con foto en los dos lados: 355.
- Identidad de proveedor: `sg-v1`. Topes: 12 por candidato (texto ≤ 5, uno por identidad), 1600 en total; REJECT solo con visual o título ≥ 0.85; kNN `bge` con coseno ≥ 0.8 y visual < 0.85 o desconocido.
- Candidatos recortados por el tope por candidato: 16; tope total alcanzado: no; pares excluidos por etiqueta u otro lote: 2; repetidos con un candidato mejor: 1; vecinos de texto descartados por tener par visual: 0.
- `verif:text`: 35 ya eran pares candidatos; 22 con el otro listado fuera del build (cargado después del corte).

| banda del par (`verif:top`) | pares |
|---|---:|
| REJECT | 281 |
| GRAY | 44 |

| motivo de la banda (`verif:top`) | pares |
|---|---:|
| `LOW_SIGNAL` | 196 |
| `PRICE_GAP` | 68 |
| `GRAY_VISUAL` | 43 |
| `SCORER_REJECT` | 14 |
| `NO_VISUAL_LOW_TITLE` | 3 |
| `GRAY_NO_VISUAL` | 1 |

| banda del par en el build (`verif:text`; None = no es par del build) | pares |
|---|---:|
| None | 22 |
| REJECT | 15 |

| pares por candidato | candidatos |
|---:|---:|
| 0 | 44 |
| 1 | 5 |
| 2 | 12 |
| 3 | 6 |
| 5 | 6 |
| 6 | 3 |
| 7 | 1 |
| 8 | 1 |
| 9 | 4 |
| 12 | 18 |

### Pares por candidato

| rango | clúster | título | `verif:top` | `verif:text` |
|---:|---:|---|---:|---:|
| 1 | 362252 | lipoblue boost | 2 | 0 |
| 2 | 366707 | reloj kairos dama pulso en acero | 11 | 1 |
| 5 | 369435 | 1320g reloj joefox ana-dig metalico | 5 | 0 |
| 8 | 378203 | 2 combo reloj + perfume | 4 | 2 |
| 9 | 381959 | cepillo de dientes eléctrico sónico | 7 | 5 |
| 13 | 400766 | reposabrazos ajustable giratorio 360 | 11 | 1 |
| 15 | 405664 | combo reloj casio edifice + perfume gold | 1 | 2 |
| 16 | 408152 | silla de comedor gongga tapizada | 9 | 0 |
| 17 | 376215 | tenis running zoomx vaporfly next 3 | 1 | 0 |
| 18 | 368400 | reloj joefox rin giratorio | 3 | 0 |
| 19 | 399802 | cubrelecho unifaz | 1 | 0 |
| 20 | 369439 | reloj joefox metalico hombre dig | 9 | 0 |
| 21 | 369454 | reloj joefox metalico hombre dig | 9 | 0 |
| 22 | 398927 | casco deportivo motocross enduro bicicle | 5 | 0 |
| 23 | 424825 | colageno con citrato madre pag 2 lleve 3 | 2 | 0 |
| 24 | 391331 | jeans caballero diesel h8 | 2 | 0 |
| 25 | 411749 | calzado mocasín confort titanium slip-on | 3 | 0 |
| 26 | 408138 | billetera cuero castell trama | 2 | 1 |
| 27 | 367845 | asador tipo barril pequeño en acero inox | 3 | 0 |
| 28 | 361255 | vibrador conejo barry recargable | 2 | 1 |
| 29 | 381950 | cama ortopedica para mascotas | 4 | 1 |
| 30 | 377245 | bolso para dama 20241 | 11 | 1 |
| 31 | 388276 | kit reloj + audifonos pro2 + estuche + consola | 5 | 0 |
| 32 | 407618 | chocolatera portátil 4 en 1 eléctrica | 2 | 0 |
| 33 | 411598 | reloj cartier hombre r2 | 2 | 0 |
| 34 | 389255 | sabana bambú 400 hilos gris oscuro | 11 | 1 |
| 35 | 378766 | calzado zapato ortopédico versalles | 12 | 0 |
| 38 | 361425 | chaqueta en cuero tex m20 para hombre | 12 | 0 |
| 39 | 361432 | chaqueta cazadora en gamuza para hombre | 12 | 0 |
| 40 | 365307 | kit mascotas-neceser canino | 12 | 0 |
| 41 | 371146 | camion montable truck andadera | 12 | 0 |
| 42 | 371741 | tenis puma | 7 | 5 |
| 43 | 373243 | camas para perro y gato anti-estres m | 6 | 0 |
| 45 | 375769 | combo gomas te matcha 3 unds | 5 | 0 |
| 46 | 375913 | peluche gato lucyfer | 11 | 1 |
| 48 | 376903 | sagrada familia l 08 | 2 | 0 |
| 52 | 378545 | pulidor sml inalámbrico m7 | 2 | 0 |
| 59 | 381313 | ropon ovejero piel durazno unicolor ca | 1 | 0 |
| 62 | 384083 | kit masajeador + crema depilatoria cara | 0 | 1 |
| 63 | 384512 | combo de halloween | 12 | 0 |
| 64 | 385270 | combo rasurador dama + limpiador facial | 4 | 1 |
| 66 | 387372 | combo tableta dino + organeta teclado | 12 | 0 |
| 69 | 388331 | cartera dama corcho | 12 | 0 |
| 76 | 391217 | memoria ram ddr4 16gb 2666 pc | 9 | 0 |
| 77 | 391338 | chaqueta jeasn licrada tipo levis n30 | 12 | 0 |
| 79 | 393484 | reloj skmei 2202 deportivo para hombre | 1 | 0 |
| 80 | 393579 | ref sm-16 bicicleta para niña rin 16 | 2 | 0 |
| 82 | 394561 | taladro y pulidora brushless 68v edicion | 0 | 2 |
| 83 | 395435 | combo quita orquilla + cepillo vapor | 7 | 0 |
| 85 | 396372 | cuadro personalizado | 1 | 1 |
| 86 | 396491 | combo masajeador piel + cepillo capilar | 6 | 2 |
| 89 | 396563 | combo impermable + compresor inalambrico | 2 | 0 |
| 93 | 397369 | combo portarollo + gramera vaso | 2 | 0 |
| 94 | 398743 | peluquera pet | 10 | 2 |
| 95 | 398793 | combo premiun 2 | 3 | 3 |
| 99 | 400114 | puma palermo negro | 9 | 3 |

## Imágenes fallidas (10)

| producto | foto | error |
|---|---|---|
| 75964 | g1 | HTTP 403 |
| 122048 | main | HTTP 403 |
| 670711 | main | HTTP 403 |
| 670711 | g1 | HTTP 403 |
| 670711 | g2 | HTTP 403 |
| 1851195 | main | HTTP 403 |
| 1851195 | g1 | HTTP 403 |
| 1851195 | g2 | HTTP 403 |
| 2140433 | g1 | HTTP 403 |
| 2140433 | g2 | HTTP 403 |

Pares con algún lado sin ninguna foto (etiquetar solo por texto o UNSURE): `122048-349276`, `122048-452523`, `1610392-1851195`, `594600-2190675`, `670711-1236427`, `314656-670711`, `670711-1474781`
