# Lote `b05` para el anotador Claude

- Generado: 2026-09-26 05:57 · BD `mse_dev` · build `cv2.7`
- Comando: `py scripts/export_review_pairs.py --batch-id b05 --queues verif --build cv2.7 --top 100 --cache-dir C:/Users/guerr/Documents/market-saturation-engine/raw_data/label_cache`
- Excluye pares con etiqueta de: HUMAN, CLAUDE; pares de otros lotes: sí (1262 pares)
- Pares: **292** · imágenes: 372 disponibles (50 de caché, 322 descargadas), 2 fallidas · pares con algún lado sin foto: 3
- Protocolo: `docs/etiquetas-claude.md`. Salida esperada: `labels.csv` con `pair_id,pid_a,pid_b,label,confidence,reason`.

## Pares por cola

| cola | pedidos | obtenidos | fuente de la cola | respaldo |
|---|---:|---:|---|---|
| verif | 1600 | 292 | pair_decisions | no |

## Pares por origen (lo que se guarda en `pair_labels.origin`)

| origen | pares |
|---|---:|
| `verif:text` | 33 |
| `verif:top` | 259 |

## Cola `verif` (verificación de la cabeza, D-282 / D-320)

- Candidatos: **100** de los 100 pedidos, orden `rank_v2`; con al menos un par: **52**; sin ningún par que revisar: 48.
- Pares: **292** (`verif:top` 259, `verif:text` 33); con foto en los dos lados: 289.
- Identidad de proveedor: `sg-v1`. Topes: 12 por candidato (texto ≤ 5, uno por identidad), 1600 en total; REJECT solo con visual o título ≥ 0.85; kNN `bge` con coseno ≥ 0.8 y visual < 0.85 o desconocido.
- Candidatos recortados por el tope por candidato: 12; tope total alcanzado: no; pares excluidos por etiqueta u otro lote: 1; repetidos con un candidato mejor: 0; vecinos de texto descartados por tener par visual: 0.
- `verif:text`: 25 ya eran pares candidatos; 8 con el otro listado fuera del build (cargado después del corte).

| banda del par (`verif:top`) | pares |
|---|---:|
| REJECT | 249 |
| GRAY | 10 |

| motivo de la banda (`verif:top`) | pares |
|---|---:|
| `LOW_SIGNAL` | 159 |
| `PRICE_GAP` | 72 |
| `NO_VISUAL_LOW_TITLE` | 9 |
| `SCORER_REJECT` | 9 |
| `GRAY_NO_VISUAL` | 5 |
| `GRAY_VISUAL` | 5 |

| banda del par en el build (`verif:text`; None = no es par del build) | pares |
|---|---:|
| REJECT | 25 |
| None | 8 |

| pares por candidato | candidatos |
|---:|---:|
| 0 | 48 |
| 1 | 11 |
| 2 | 7 |
| 3 | 8 |
| 4 | 3 |
| 5 | 2 |
| 6 | 1 |
| 7 | 2 |
| 8 | 2 |
| 9 | 1 |
| 10 | 1 |
| 11 | 2 |
| 12 | 12 |

### Pares por candidato

| rango | clúster | título | `verif:top` | `verif:text` |
|---:|---:|---|---:|---:|
| 1 | 473323 | reloj kairos dama pulso en acero | 12 | 0 |
| 5 | 482409 | bolso waterproof niños | 0 | 3 |
| 9 | 522460 | reposabrazos ajustable giratorio 360 | 10 | 1 |
| 13 | 488816 | bolso para dama 20241 | 7 | 0 |
| 14 | 521082 | cubrelecho unifaz | 1 | 0 |
| 15 | 506135 | sabana bambú 400 hilos gris oscuro | 8 | 0 |
| 16 | 477331 | 1973g reloj joefox ana-dig metalico | 3 | 0 |
| 17 | 477333 | 1320g reloj joefox ana-dig metalico | 4 | 0 |
| 18 | 490238 | 2 combo reloj + perfume | 1 | 3 |
| 19 | 495653 | cama ortopedica para mascotas | 1 | 1 |
| 20 | 519827 | casco deportivo motocross enduro bicicle | 2 | 0 |
| 21 | 477334 | dispensador papel dropi cup | 4 | 2 |
| 22 | 465111 | smart watch serie 6 w 26 plus 2022 | 7 | 0 |
| 24 | 465512 | chaqueta en cuero tex m20 para hombre | 12 | 0 |
| 25 | 465519 | chaqueta cazadora en gamuza para hombre | 12 | 0 |
| 26 | 471293 | kit mascotas-neceser canino | 12 | 0 |
| 27 | 479821 | camion montable truck andadera | 12 | 0 |
| 28 | 480686 | lampara colgante techo decorativa modern | 7 | 1 |
| 32 | 486656 | combo gomas te matcha 3 unds | 2 | 0 |
| 34 | 488282 | sagrada familia l 08 | 2 | 0 |
| 38 | 490730 | pulidor sml inalámbrico m7 | 1 | 0 |
| 39 | 490819 | combo cariñosito + carpa camping | 2 | 0 |
| 45 | 493737 | bus nacional verede-blanco | 1 | 0 |
| 48 | 494698 | cortina blackout 100% anti luz 2 panele | 8 | 2 |
| 49 | 494757 | ropon ovejero piel durazno unicolor ca | 2 | 0 |
| 50 | 494931 | combo bolso bota vélez | 12 | 0 |
| 51 | 496215 | bus cootranshuila un piso | 1 | 0 |
| 54 | 498348 | combo escaleras bebes + tapete infantil | 3 | 0 |
| 55 | 498699 | kit masajeador + crema depilatoria cara | 0 | 2 |
| 56 | 500404 | combo rasurador dama + limpiador facial | 3 | 0 |
| 58 | 503423 | combo tableta dino + organeta teclado | 12 | 0 |
| 60 | 504802 | cartera dama corcho | 12 | 0 |
| 62 | 506719 | balenciaga cargo | 2 | 1 |
| 66 | 508208 | patillera babyliss pro profesional | 0 | 1 |
| 68 | 508854 | chaqueta gamuza ovejera t21a black day | 5 | 0 |
| 70 | 509156 | chaqueta jeasn licrada tipo levis n30 | 5 | 0 |
| 71 | 510672 | combo bye bye grasa | 3 | 0 |
| 72 | 511025 | peluche gata mery | 1 | 0 |
| 73 | 512092 | reloj skmei 2202 deportivo para hombre | 1 | 0 |
| 75 | 513626 | taladro y pulidora brushless 68v edicion | 0 | 1 |
| 76 | 514862 | combo quita orquilla + cepillo vapor | 3 | 0 |
| 78 | 516243 | cuadro personalizado | 0 | 1 |
| 79 | 516387 | combo masajeador piel + cepillo capilar | 6 | 3 |
| 82 | 516492 | combo impermable + compresor inalambrico | 1 | 0 |
| 89 | 522213 | combo najah + crema humectante fero | 1 | 0 |
| 90 | 524178 | bolso mini + charge 5 + reloj t900 | 0 | 4 |
| 94 | 526384 | conjunto oversize | 7 | 5 |
| 95 | 526531 | apoyabrazos de carro con iluminacion | 12 | 0 |
| 96 | 526532 | apoyabrazos de carro cubierta deslizable | 12 | 0 |
| 97 | 527142 | impresora x9 portatil termica | 11 | 0 |
| 98 | 528308 | anillo de grado corazón | 3 | 0 |
| 99 | 528498 | pistola de impacto dw | 10 | 2 |

## Imágenes fallidas (2)

| producto | foto | error |
|---|---|---|
| 1689091 | g1 | HTTP 403 |
| 1689091 | g2 | HTTP 403 |

Pares con algún lado sin ninguna foto (etiquetar solo por texto o UNSURE): `1760288-1865679`, `903797-1619980`, `69933-2203727`
