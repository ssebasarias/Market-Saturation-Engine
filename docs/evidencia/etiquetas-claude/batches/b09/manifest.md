# Lote `b09` para el anotador Claude

- Generado: 2026-09-28 11:29 · BD `mse_dev` · build `cv2.8`
- Comando: `py scripts/export_review_pairs.py --batch-id b09 --queues verif --build cv2.8 --top 100 --verif-max-per-identity 2 --verif-min-title 0.65 --verif-min-visual 0.28 --verif-nbr-visual 5 --verif-nbr-title 5 --verif-per-candidate 22 --cache-dir C:/Users/guerr/Documents/market-saturation-engine/raw_data/label_cache`
- Excluye pares con etiqueta de: HUMAN, CLAUDE; pares de otros lotes: sí (2600 pares)
- Pares: **1112** · imágenes: 1320 disponibles (260 de caché, 1060 descargadas), 9 fallidas · pares con algún lado sin foto: 4
- Protocolo: `docs/etiquetas-claude.md`. Salida esperada: `labels.csv` con `pair_id,pid_a,pid_b,label,confidence,reason`.

## Pares por cola

| cola | pedidos | obtenidos | fuente de la cola | respaldo |
|---|---:|---:|---|---|
| verif | 1600 | 1112 | pair_decisions | no |

## Pares por origen (lo que se guarda en `pair_labels.origin`)

| origen | pares |
|---|---:|
| `verif:nbr` | 851 |
| `verif:text` | 24 |
| `verif:top` | 237 |

## Cola `verif` (verificación de la cabeza, D-282 / D-320)

- Candidatos: **100** de los 100 pedidos, orden `rank_v2`; con al menos un par: **100**; sin ningún par que revisar: 0.
- Pares: **1112** (`verif:top` 237, `verif:text` 24); con foto en los dos lados: 1108.
- Identidad de proveedor: `sg-v2`. Topes: 22 por candidato (texto ≤ 5, uno por identidad), 1600 en total; REJECT solo con visual o título ≥ 0.85; kNN `bge` con coseno ≥ 0.8 y visual < 0.85 o desconocido.
- Candidatos recortados por el tope por candidato: 14; tope total alcanzado: no; pares excluidos por etiqueta u otro lote: 21; repetidos con un candidato mejor: 1; vecinos de texto descartados por tener par visual: 0.
- `verif:text`: 24 ya eran pares candidatos; 0 con el otro listado fuera del build (cargado después del corte).
- Cola más estrecha (D-455): tope por identidad 2 (0 = sin tope), piso de título 0.65, piso de visual 0.28 (0.0 = sin piso); pares descartados por el tope de identidad: 244; por los pisos: 4.

| banda del par (`verif:top`) | pares |
|---|---:|
| REJECT | 237 |

| motivo de la banda (`verif:top`) | pares |
|---|---:|
| `LOW_SIGNAL` | 178 |
| `PRICE_GAP` | 49 |
| `SCORER_REJECT` | 10 |

| banda del par en el build (`verif:text`; None = no es par del build) | pares |
|---|---:|
| REJECT | 24 |

| pares por candidato | candidatos |
|---:|---:|
| 2 | 1 |
| 4 | 1 |
| 6 | 4 |
| 7 | 5 |
| 8 | 3 |
| 9 | 15 |
| 10 | 43 |
| 11 | 9 |
| 12 | 1 |
| 13 | 1 |
| 14 | 1 |
| 15 | 1 |
| 16 | 2 |
| 18 | 3 |
| 21 | 1 |
| 22 | 9 |

### Pares por candidato

| rango | clúster | título | `verif:top` | `verif:text` |
|---:|---:|---|---:|---:|
| 1 | 687415 | dropi cup tenis mcqueen stars + caja | 0 | 0 |
| 2 | 691245 | t5 deportivo cronógrafo set 4 p | 0 | 1 |
| 3 | 622147 | reloj kairos dama pulso en acero | 11 | 0 |
| 4 | 625955 | reloj reward metal cronografo | 1 | 0 |
| 5 | 627163 | dispensador papel dropi cup | 0 | 0 |
| 6 | 629302 | k5 reloj matrix + linterna y multiherram | 0 | 0 |
| 7 | 629603 | smarth g force | 0 | 0 |
| 8 | 633008 | chaqueta italiana importada | 0 | 0 |
| 9 | 643093 | 2 combo reloj + perfume | 2 | 2 |
| 10 | 656761 | camilla masaje profesional plegable | 0 | 0 |
| 11 | 666892 | semi gaban formal grecia | 0 | 0 |
| 12 | 669551 | chaqueta beisbolera california | 0 | 0 |
| 13 | 679059 | casco deportivo motocross enduro bicicle | 1 | 0 |
| 14 | 680559 | cubrelecho unifaz | 0 | 0 |
| 15 | 682205 | reposabrazos ajustable giratorio 360 | 2 | 0 |
| 16 | 687229 | calzado enfermería fit 030 | 0 | 0 |
| 17 | 688292 | chaqueta beisbolera ocklajoma | 12 | 0 |
| 18 | 690621 | combo reloj casio edifice + perfume gold | 0 | 0 |
| 19 | 724074 | colageno con citrato madre pag 2 lleve 3 | 0 | 0 |
| 20 | 641318 | bolso para dama 20241 | 2 | 0 |
| 21 | 664380 | kit reflector solar 1000w control cyber | 0 | 0 |
| 22 | 667939 | combo bye bye grasa | 0 | 1 |
| 23 | 725996 | kit 2x1 reflector solar 400w cyber days | 0 | 5 |
| 24 | 676033 | combo instant virgin 5 | 0 | 0 |
| 25 | 680139 | nusport pre energy | 0 | 0 |
| 26 | 696838 | 3 super gol + crema | 0 | 0 |
| 27 | 703773 | maleta 114 mas tenis force one | 0 | 0 |
| 28 | 735659 | nuevas zapatillas dama comodas 2026 | 0 | 0 |
| 29 | 611866 | smart watch serie 6 w 26 plus 2022 | 0 | 0 |
| 30 | 612131 | marcadores vinilo x9 punta plana | 1 | 0 |
| 31 | 612384 | chaqueta en cuero tex m20 para hombre | 16 | 0 |
| 32 | 612391 | bies bolera en gamuza para hombre | 0 | 0 |
| 33 | 612393 | chaqueta cazadora en gamuza para hombre | 6 | 0 |
| 34 | 619619 | kit mascotas-neceser canino | 17 | 0 |
| 35 | 622144 | reloj kairos dama pulso en acero | 13 | 0 |
| 36 | 627166 | 1953g dig reloj joefox metalico hombre | 0 | 0 |
| 37 | 630253 | camion montable truck andadera | 9 | 0 |
| 38 | 630334 | soplete encendedor antorcha flameador fl | 0 | 1 |
| 39 | 630547 | soporte bicicletas para camioneta | 4 | 1 |
| 40 | 631358 | lampara colgante techo decorativa modern | 3 | 0 |
| 41 | 631379 | tenis puma | 12 | 5 |
| 42 | 635265 | bolso bandolero + i8 ultrabig2.0 | 0 | 0 |
| 43 | 636027 | protector puerta carro anti portazo x1 | 0 | 0 |
| 44 | 636893 | 5 paletas de sombras x 240.000 pesos | 0 | 0 |
| 45 | 638611 | combo gomas te matcha 3 unds | 1 | 0 |
| 46 | 639274 | play boy 2.0 | 0 | 0 |
| 47 | 639351 | homepod mini | 0 | 0 |
| 48 | 640640 | sagrada familia l 08 | 1 | 0 |
| 49 | 640673 | jesus lienzo 13 | 0 | 0 |
| 50 | 640759 | lienzos modernos 04 | 0 | 0 |
| 51 | 641624 | combo ke-ma capsulas + drenador | 0 | 0 |
| 52 | 641757 | combo centro educativo | 0 | 0 |
| 53 | 642090 | bolso nerea | 15 | 1 |
| 54 | 643708 | pulidor sml inalámbrico m7 | 0 | 0 |
| 55 | 643829 | combo cariñosito + carpa camping | 1 | 0 |
| 56 | 644161 | reloj smartwatch gs ultra 8 ultima gen | 16 | 1 |
| 57 | 644512 | mast ram 12 inflable dong | 0 | 0 |
| 58 | 644625 | entire proteína | 1 | 0 |
| 59 | 644959 | unidad solida kingston 2.5 a400 480gb | 0 | 0 |
| 60 | 645709 | peluche cobija safari | 2 | 2 |
| 61 | 646213 | tv stick netflix + disney + otros gratis | 0 | 0 |
| 62 | 646291 | bus del deportivo cali | 0 | 0 |
| 63 | 646716 | bus nacional vamos todos juntos | 0 | 0 |
| 64 | 646769 | kit lampara solar 400w control cyber | 0 | 0 |
| 65 | 647063 | bus cali estrellas | 1 | 0 |
| 66 | 647353 | bus nacional verede-blanco | 1 | 0 |
| 67 | 647382 | kit cuidado integral curly chontaduro | 0 | 0 |
| 68 | 647458 | bus junior tiburon caricatura | 0 | 0 |
| 69 | 648497 | cortina blackout 100% anti luz 2 panele | 0 | 0 |
| 70 | 648568 | ropon ovejero piel durazno unicolor ca | 2 | 0 |
| 71 | 648794 | combo bolso bota vélez | 13 | 0 |
| 72 | 649359 | reloj nepic pulso metalico | 7 | 0 |
| 73 | 650339 | bus cootranshuila un piso | 0 | 0 |
| 74 | 651260 | combo 3 lady g force + estuche original | 0 | 0 |
| 75 | 652517 | g force automatic romanos | 0 | 0 |
| 76 | 652924 | combo escaleras bebes + tapete infantil | 1 | 0 |
| 77 | 653342 | kit masajeador + crema depilatoria cara | 0 | 0 |
| 78 | 654082 | combo de halloween | 12 | 1 |
| 79 | 655433 | combo rasurador dama + limpiador facial | 5 | 0 |
| 80 | 657529 | maleta con pantalla smart led | 0 | 1 |
| 81 | 659119 | combo tableta dino + organeta teclado | 8 | 0 |
| 82 | 660429 | seis estrellas enojadas | 0 | 0 |
| 83 | 660775 | cartera dama corcho | 17 | 0 |
| 84 | 661876 | forro zebra karl lagerfeld iphone 16 pro | 0 | 0 |
| 85 | 663138 | balenciaga cargo | 0 | 0 |
| 86 | 663254 | bus cootransmayo | 0 | 0 |
| 87 | 664202 | bus independiente medellin un piso | 0 | 0 |
| 88 | 664216 | bus atletico nacional un piso | 0 | 0 |
| 89 | 664998 | ramo spiderman a crochet 02 | 0 | 0 |
| 90 | 665243 | derman combo 2 | 0 | 2 |
| 91 | 665697 | gabán paño clásico hombre t36c | 0 | 0 |
| 92 | 665720 | chaqueta gamuza ovejera t21a black day | 2 | 0 |
| 93 | 665741 | chaqueta columbian de hombre h136 | 8 | 0 |
| 94 | 665857 | busos ovejeros n139 | 0 | 0 |
| 95 | 666088 | chaqueta jeasn licrada tipo levis n30 | 6 | 0 |
| 96 | 668377 | peluche gata mery | 1 | 0 |
| 97 | 669646 | reloj skmei 2202 deportivo para hombre | 1 | 0 |
| 98 | 670390 | reloj marine cuero + dr-10 reloj | 0 | 0 |
| 99 | 671503 | taladro y pulidora brushless 68v edicion | 0 | 0 |
| 100 | 673044 | combo quita orquilla + cepillo vapor | 3 | 0 |

## Imágenes fallidas (9)

| producto | foto | error |
|---|---|---|
| 122048 | main | HTTP 403 |
| 1580696 | g1 | HTTP 403 |
| 1676129 | g1 | HTTP 403 |
| 1911619 | main | HTTP 403 |
| 1911619 | g1 | HTTP 403 |
| 1911619 | g2 | HTTP 403 |
| 1961804 | g1 | HTTP 403 |
| 1961804 | g2 | HTTP 403 |
| 1985209 | g1 | HTTP 403 |

Pares con algún lado sin ninguna foto (etiquetar solo por texto o UNSURE): `122048-349190`, `847970-2270568`, `969773-1911619`, `969928-1911619`
