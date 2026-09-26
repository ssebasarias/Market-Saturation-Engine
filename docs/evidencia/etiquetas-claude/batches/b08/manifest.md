# Lote `b08` para el anotador Claude

- Generado: 2026-09-26 09:22 · BD `mse_dev` · build `cv2.7`
- Comando: `py scripts/export_review_pairs.py --batch-id b08 --queues verif --build cv2.7 --top 300 --cache-dir C:/Users/guerr/Documents/market-saturation-engine/raw_data/label_cache --out-dir docs/evidencia/etiquetas-claude/batches`
- Excluye pares con etiqueta de: HUMAN, CLAUDE; pares de otros lotes: sí (1954 pares)
- Pares: **646** · imágenes: 739 disponibles (68 de caché, 671 descargadas), 0 fallidas · pares con algún lado sin foto: 6
- Protocolo: `docs/etiquetas-claude.md`. Salida esperada: `labels.csv` con `pair_id,pid_a,pid_b,label,confidence,reason`.

## Pares por cola

| cola | pedidos | obtenidos | fuente de la cola | respaldo |
|---|---:|---:|---|---|
| verif | 1600 | 646 | pair_decisions | no |

## Pares por origen (lo que se guarda en `pair_labels.origin`)

| origen | pares |
|---|---:|
| `verif:text` | 76 |
| `verif:top` | 570 |

## Cola `verif` (verificación de la cabeza, D-282 / D-320)

- Candidatos: **300** de los 300 pedidos, orden `rank_v2`; con al menos un par: **122**; sin ningún par que revisar: 178.
- Pares: **646** (`verif:top` 570, `verif:text` 76); con foto en los dos lados: 640.
- Identidad de proveedor: `sg-v1`. Topes: 12 por candidato (texto ≤ 5, uno por identidad), 1600 en total; REJECT solo con visual o título ≥ 0.85; kNN `bge` con coseno ≥ 0.8 y visual < 0.85 o desconocido.
- Candidatos recortados por el tope por candidato: 27; tope total alcanzado: no; pares excluidos por etiqueta u otro lote: 267; repetidos con un candidato mejor: 0; vecinos de texto descartados por tener par visual: 0.
- `verif:text`: 63 ya eran pares candidatos; 12 con el otro listado fuera del build (cargado después del corte).

| banda del par (`verif:top`) | pares |
|---|---:|
| REJECT | 545 |
| GRAY | 25 |

| motivo de la banda (`verif:top`) | pares |
|---|---:|
| `LOW_SIGNAL` | 329 |
| `PRICE_GAP` | 166 |
| `SCORER_REJECT` | 44 |
| `GRAY_VISUAL` | 16 |
| `GRAY_NO_VISUAL` | 9 |
| `NO_VISUAL_LOW_TITLE` | 6 |

| banda del par en el build (`verif:text`; None = no es par del build) | pares |
|---|---:|
| REJECT | 64 |
| None | 12 |

| pares por candidato | candidatos |
|---:|---:|
| 0 | 178 |
| 1 | 38 |
| 2 | 16 |
| 3 | 10 |
| 4 | 5 |
| 5 | 3 |
| 6 | 6 |
| 7 | 4 |
| 8 | 4 |
| 9 | 3 |
| 10 | 3 |
| 11 | 2 |
| 12 | 28 |

### Pares por candidato

| rango | clúster | título | `verif:top` | `verif:text` |
|---:|---:|---|---:|---:|
| 1 | 473323 | reloj kairos dama pulso en acero | 9 | 0 |
| 8 | 490238 | 2 combo reloj + perfume | 0 | 2 |
| 23 | 465512 | chaqueta en cuero tex m20 para hombre | 12 | 0 |
| 24 | 465519 | chaqueta cazadora en gamuza para hombre | 11 | 0 |
| 25 | 471293 | kit mascotas-neceser canino | 12 | 0 |
| 26 | 479821 | camion montable truck andadera | 12 | 0 |
| 27 | 480686 | lampara colgante techo decorativa modern | 0 | 1 |
| 49 | 494931 | combo bolso bota vélez | 8 | 0 |
| 57 | 503423 | combo tableta dino + organeta teclado | 10 | 0 |
| 59 | 504802 | cartera dama corcho | 12 | 0 |
| 65 | 508208 | patillera babyliss pro profesional | 0 | 1 |
| 74 | 513626 | taladro y pulidora brushless 68v edicion | 0 | 1 |
| 77 | 516243 | cuadro personalizado | 0 | 1 |
| 93 | 526384 | conjunto oversize | 2 | 5 |
| 94 | 526531 | apoyabrazos de carro con iluminacion | 9 | 0 |
| 95 | 526532 | apoyabrazos de carro cubierta deslizable | 9 | 0 |
| 98 | 528498 | pistola de impacto dw | 12 | 0 |
| 100 | 530206 | nike zoom vomero 5 roam blanco | 2 | 1 |
| 102 | 531460 | loney ferrari | 1 | 1 |
| 103 | 531841 | kit mancuernas 20kg + rusa + obs cyberdays | 0 | 1 |
| 104 | 532197 | reloj smartwatch big 2.1 carga inalambri | 12 | 0 |
| 106 | 534710 | batido verde en polvo | 3 | 2 |
| 107 | 535444 | tablero borrable 240x120 cm cuadriculado | 1 | 0 |
| 108 | 537780 | chaqueta hombre termica cold | 2 | 0 |
| 109 | 537947 | perforadora 2 huecos x70 hojas | 2 | 1 |
| 110 | 538169 | juguete infantil elefante interactivo mu | 7 | 0 |
| 115 | 541197 | tableta infantil labubu | 0 | 3 |
| 116 | 541811 | pistola de hidrogel g36 con llama y luz | 8 | 0 |
| 123 | 549936 | dólar negro-muñeca | 2 | 0 |
| 124 | 550984 | caja misteriosa de accesorios para mu | 3 | 5 |
| 125 | 553034 | kit menopausia | 5 | 0 |
| 131 | 562095 | trio ejecutivo casual caballero en cuero | 0 | 1 |
| 134 | 569288 | combo 2 skinny chicle x3 | 0 | 1 |
| 137 | 576836 | mini bolso ataud | 12 | 0 |
| 138 | 579621 | batería musical infantil de madera | 2 | 1 |
| 139 | 557852 | joefox plateado | 1 | 0 |
| 140 | 491468 | entire proteína | 6 | 0 |
| 141 | 517702 | tenis casual cora + caja | 12 | 0 |
| 142 | 534260 | reloj richard mille goma | 4 | 2 |
| 143 | 489444 | bolso nerea | 9 | 3 |
| 144 | 491086 | reloj smartwatch gs ultra 8 ultima gen | 8 | 4 |
| 145 | 487187 | play boy 2.0 | 1 | 0 |
| 146 | 554969 | combo completo caña pesca efectiva 180cm | 2 | 0 |
| 147 | 495393 | reloj nepic pulso metalico | 10 | 0 |
| 148 | 569422 | combo 6 tendencia diva denim | 1 | 2 |
| 149 | 477337 | 1953g dig reloj joefox metalico hombre | 2 | 0 |
| 150 | 529417 | combo reloj + perfume supreme pack | 3 | 1 |
| 151 | 495210 | x4 almohadas cervicales altas + cojín | 2 | 1 |
| 152 | 539074 | carro pistola | 12 | 0 |
| 153 | 549930 | dólar morado degradado | 1 | 0 |
| 154 | 549951 | dólar dorado-pato | 1 | 0 |
| 155 | 554013 | camiseta colombia portero 2026 | 12 | 0 |
| 156 | 480704 | tenis puma | 7 | 5 |
| 157 | 488311 | jesus lienzo 13 | 6 | 1 |
| 158 | 505541 | panty sutil | 10 | 0 |
| 159 | 526381 | conjunto oversize | 7 | 5 |
| 160 | 519646 | combo premiun 1 | 8 | 0 |
| 161 | 464401 | jean tipo palazzo | 4 | 0 |
| 162 | 465056 | kit vitae plus | 1 | 0 |
| 164 | 465598 | combo rostro | 10 | 2 |
| 171 | 469943 | gafas para piscina estuch acri paq x 20 | 12 | 0 |
| 172 | 469945 | termo metalico 750 ml paquete x 10 unid | 9 | 3 |
| 173 | 470154 | lovense max 2 masturbador masculino | 1 | 2 |
| 176 | 472632 | mini deshumidificador portátil silencios | 0 | 2 |
| 178 | 473584 | brillo labial smooth gloss favor beauty | 0 | 1 |
| 180 | 475142 | convertido tv stick st10 4k | 4 | 0 |
| 181 | 476927 | muñeco papa noel grande decorativo 1mt | 1 | 0 |
| 182 | 478593 | kit antimanchas | 5 | 0 |
| 187 | 479933 | ángel macramé hecho a mano para navidad | 11 | 0 |
| 190 | 481321 | silla plegable de 6 puestos | 7 | 5 |
| 192 | 483109 | aceite con cannabidiol cbd | 0 | 1 |
| 196 | 484723 | piscina infantil | 2 | 2 |
| 197 | 484724 | piscina mediana | 1 | 2 |
| 199 | 485189 | bomba compresor maquina laser | 1 | 0 |
| 202 | 486461 | kit 5 piezas para emplatar | 6 | 0 |
| 203 | 487246 | promo 2 spray antisudoral | 1 | 0 |
| 204 | 487286 | manta de tiburón para niños | 1 | 0 |
| 206 | 488132 | elefante lienzo 02 | 12 | 0 |
| 207 | 488133 | elefante lienzo 05 | 12 | 0 |
| 208 | 488134 | elefante lienzo 06 | 12 | 0 |
| 209 | 488136 | elefante lienzo 09 | 12 | 0 |
| 210 | 488137 | elefante lienzo 10 | 12 | 0 |
| 211 | 488138 | elefante lienzo 12 | 12 | 0 |
| 212 | 488139 | elefante lienzo 14 | 12 | 0 |
| 213 | 488140 | elefante lienzo 15 | 12 | 0 |
| 214 | 488141 | elefante lienzo 16 | 12 | 0 |
| 215 | 488142 | rostro lienzo 02 | 6 | 0 |
| 216 | 488143 | rostro lienzo 03 | 12 | 0 |
| 217 | 488144 | rostro lienzo 04 | 1 | 0 |
| 218 | 488145 | rostro lienzo 05 | 6 | 0 |
| 219 | 488146 | rostro lienzo 08 | 6 | 0 |
| 222 | 488151 | rostro lienzo 14 | 1 | 0 |
| 223 | 488152 | bodegones lienzo 01 | 3 | 0 |
| 224 | 488153 | bodegones lienzo 02 | 1 | 0 |
| 226 | 488156 | bodegones lienzo 07 | 2 | 0 |
| 241 | 488174 | abstractos lienzo 01 | 3 | 0 |
| 242 | 488175 | abstractos lienzo 02 | 2 | 0 |
| 243 | 488176 | abstractos lienzo 03 | 2 | 0 |
| 244 | 488177 | abstractos lienzo 04 | 1 | 0 |
| 245 | 488178 | abstractos lienzo 05 | 1 | 0 |
| 246 | 488179 | abstractos lienzo 06 | 2 | 0 |
| 247 | 488180 | abstractos lienzo 07 | 2 | 0 |
| 248 | 488181 | abstractos lienzo 08 | 1 | 0 |
| 249 | 488182 | abstractos lienzo 09 | 2 | 0 |
| 250 | 488183 | abstractos lienzo 11 | 4 | 0 |
| 251 | 488184 | abstractos lienzo 12 | 2 | 0 |
| 252 | 488185 | abstractos lienzo 16 | 1 | 0 |
| 253 | 488186 | abstractos lienzo 17 | 1 | 0 |
| 260 | 488198 | jesús niños lienzo 01 | 7 | 0 |
| 266 | 488208 | virgen niños lienzo 03 | 1 | 0 |
| 273 | 488215 | ciudades lienzo 02 | 0 | 1 |
| 274 | 488218 | ciudades lienzo 06 | 1 | 0 |
| 275 | 488219 | ciudades lienzo 08 | 1 | 0 |
| 276 | 488222 | ciudades lienzo 15 | 0 | 1 |
| 277 | 488223 | ciudades lienzo 16 | 1 | 1 |
| 278 | 488225 | ciudades lienzo 21 | 0 | 1 |
| 280 | 488228 | ciudades lienzo 25 | 1 | 0 |
| 283 | 488236 | perros lienzo 22 | 2 | 0 |
| 286 | 488253 | perros lienzo 29 | 1 | 0 |
| 289 | 488257 | virgen lienzo 03 | 1 | 0 |
| 290 | 488259 | virgen lienzo 06 | 1 | 0 |
| 291 | 488260 | virgen lienzo 07 | 1 | 0 |

Pares con algún lado sin ninguna foto (etiquetar solo por texto o UNSURE): `1992305-2003802`, `2095864-2096272`, `2095864-2096307`, `1579981-2124144`, `85849-1990188`, `240243-369157`
