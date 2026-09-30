# Validación de vend-v1 en cv2.8

## Resumen por grupo

| grupo | pid | en el build | puntuación p50 | media | min–max | stock > 0 | inv. privado > 0 | precio en banda | categoría p50 |
|---|---|---|---|---|---|---|---|---|---|
| unico_cuidado | 12 | 12 | 66.9 | 67.1 | 24.5–100.0 | 1 | 7 | 8 | 0.99 |
| unico_gadget | 10 | 10 | 77.8 | 73.5 | 40.4–97.9 | 3 | 9 | 7 | 0.63 |
| saturado | 19 | 19 | 64.8 | 61.1 | 22.9–100.0 | 3 | 10 | 13 | 0.57 |
| modelo_unico | 6 | 6 | 52.0 | 57.8 | 34.8–88.1 | 0 | 3 | 5 | 0.51 |
| corregido_b10 | 5 | 5 | 87.9 | 80.5 | 34.8–98.9 | 2 | 4 | 5 | 0.63 |
| rescatado | 3 | 3 | 39.7 | 48.4 | 28.5–77.0 | 0 | 1 | 2 | 0.49 |
| cabeza_consumo | 33 | 33 | 54.8 | 46.9 | 24.5–77.3 | 2 | 0 | 21 | 0.99 |
| cabeza_variedades_b2b | 39 | 39 | 34.8 | 38.9 | 19.6–55.0 | 1 | 1 | 30 | 0.51 |

## Comparaciones (AUC = P(puntuación del primero > la del segundo))

| primero | segundo | n | AUC |
|---|---|---|---|
| cabeza_consumo | cabeza_variedades_b2b | 33×39 | 0.67 |
| saturado | cabeza_variedades_b2b | 19×39 | 0.70 |
| unico_cuidado | cabeza_variedades_b2b | 12×39 | 0.85 |
| unico_gadget | cabeza_variedades_b2b | 10×39 | 0.94 |
| saturado | unico_cuidado | 19×12 | 0.44 |
| saturado | unico_gadget | 19×10 | 0.37 |

## Cada grupo frente a todos los entregables de cv2.8 (n = 38,047; p50 38.6)

| grupo | n | AUC frente a los entregables |
|---|---|---|
| unico_cuidado | 12 | 0.87 |
| unico_gadget | 10 | 0.95 |
| saturado | 19 | 0.71 |
| modelo_unico | 6 | 0.74 |
| corregido_b10 | 5 | 0.88 |
| rescatado | 3 | 0.60 |
| cabeza_consumo | 33 | 0.71 |
| cabeza_variedades_b2b | 39 | 0.53 |

## Qué componente separa las cabezas de consumo de las de variedades/B2B (AUC por componente)

| componente | AUC consumo > variedades/B2B |
|---|---|
| stock | 0.52 |
| privado | 0.49 |
| precio | 0.43 |
| categoría | 0.79 |
| puntuación | 0.67 |

## Cabezas por categoría (plan-cabeza.json)

| categoría | consumo p50 (n) | variedades/B2B p50 (n) |
|---|---|---|
| Belleza | 32.0 (11) | 42.0 (1) |
| Bienestar | 55.0 (11) | 55.0 (1) |
| Salud | 54.8 (11) | 54.8 (1) |
| Herramientas | — (0) | 55.0 (12) |
| Tecnologia | — (0) | 34.8 (12) |
| Hogar | — (0) | 40.4 (12) |

## Detalle

| grupo | pid | cluster | título | cat. | tipo | entreg. | k | punt. | stock | privado | precio | categ. | u. bajadas | usuarios inv. | costo |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| unico_cuidado | 256322 | 618472 | mammoth | Bienestar | hero | no | 1 | 100.0 | — | 1.00 | 1.00 | 1.00 | sin medir | 21 | 29900.0 |
| unico_cuidado | 2137858 | 723295 | umex bálsamo reparador | Bienestar | hero | sí | 1 | 97.4 | — | 0.94 | 1.00 | 1.00 | sin medir | 7 | 21000.0 |
| unico_cuidado | 2222301 | 740104 | serum premium nad + peptide | Bienestar | hero | sí | 1 | 55.0 | 0.00 | 0.00 | 1.00 | 1.00 | 0.0 | 0 | 17500.0 |
| unico_cuidado | 1891878 | 686485 | faja para piernas hinchadas vitality | Salud | hero | sí | 1 | 74.1 | 0.00 | 0.82 | 0.30 | 0.99 | 0.0 | 1 | 9500.0 |
| unico_cuidado | 2023726 | 706633 | dermamag magnesium spray | Salud | hero | sí | 1 | 44.8 | 0.00 | 0.00 | 0.60 | 0.99 | 0.0 | 0 | 11900.0 |
| unico_cuidado | 2098795 | 715937 | alpha bites gomas 60 uni | Bienestar | hero | sí | 1 | 75.4 | 0.00 | 0.45 | 1.00 | 1.00 | 0.0 | 5 | 25000.0 |
| unico_cuidado | 2151741 | 726150 | mascarilla labial glizen x 1 | Bienestar | hero | sí | 1 | 100.0 | 0.00 | 1.00 | 1.00 | 1.00 | 0.0 | 1 | 16000.0 |
| unico_cuidado | 973647 | 646308 | gorra de mujer travel hair | Belleza | hero | sí | 1 | 24.5 | 0.00 | 0.00 | 0.30 | 0.57 | 0.0 | 0 | 9900.0 |
| unico_cuidado | 1084719 | 649525 | sachet 7 dias capsulas ke-ma | Salud | hero | sí | 1 | 44.8 | 0.00 | 0.00 | 0.60 | 0.99 | 0.0 | 0 | 13500.0 |
| unico_cuidado | 2103724 | 716875 | multivitaminico colvid | Salud | hero | sí | 1 | 54.8 | 0.00 | 0.00 | 1.00 | 0.99 | 0.0 | 0 | 17000.0 |
| unico_cuidado | 2217542 | 739416 | gummies soursop | Salud | hero | sí | 1 | 63.8 | — | 0.20 | 1.00 | 0.99 | sin medir | 1 | 20000.0 |
| unico_cuidado | 1744080 | 672503 | 135099 base de maquillaje serum 10 | Belleza | hero | sí | 1 | 70.1 | 0.15 | 0.56 | 1.00 | 0.57 | 1.0 | 1 | 15970.0 |
| unico_gadget | 1944096 | 694798 | filtro eléctrico silencioso para acuario | Mascotas | hero | no | 1 | 88.5 | 0.93 | 0.97 | 1.00 | 0.62 | 73.0 | 4 | 38500.0 |
| unico_gadget | 932016 | 645371 | lector de código de barras bluetooth | Tecnologia | hero | sí | 1 | 64.9 | 0.00 | 0.89 | 0.60 | 0.33 | 0.0 | 2 | 70000.0 |
| unico_gadget | 1929226 | 692132 | extensión multicarg enrollable | Bisutería | hero | sí | 1 | 87.2 | 0.75 | 0.84 | 1.00 | 0.63 | 31.0 | 1 | 30500.0 |
| unico_gadget | 2054923 | 710451 | tirador de mano con cable multifunción | Herramientas | hero | no | 1 | 81.1 | 0.00 | 0.80 | 0.60 | 1.00 | 0.0 | 1 | 80000.0 |
| unico_gadget | 1671237 | 666553 | arepera 6 puestos | Cocina | hero | sí | 1 | 74.6 | 0.00 | 0.83 | 1.00 | 0.41 | 0.0 | 1 | 35750.0 |
| unico_gadget | 1723556 | 670211 | pato dispensador de palillos de dientes | Bisutería | hero | sí | 1 | 83.1 | 0.00 | 0.87 | 1.00 | 0.63 | 0.0 | 1 | 15000.0 |
| unico_gadget | 1342992 | 654533 | rompecabezas metal puzzle 20 pcs iq test | Jugueteria | catalog | sí | 1 | 63.1 | — | 0.81 | 1.00 | 0.06 | sin medir | 1 | 32000.0 |
| unico_gadget | 2004308 | 704032 | adhesivo de masilla de hierro x2 | Herramientas | hero | sí | 1 | 54.0 | 0.00 | 0.20 | 0.60 | 1.00 | 0.0 | 2 | 14900.0 |
| unico_gadget | 618148 | 632223 | espejo joyero con luz led | Hogar | catalog | sí | 1 | 40.4 | 0.00 | 0.00 | 1.00 | 0.51 | 0.0 | 0 | 15000.0 |
| unico_gadget | 2039946 | 708959 | spray de algas | Salud | hero | sí | 1 | 97.9 | 0.60 | 0.89 | 1.00 | 0.99 | 15.0 | 1 | 15000.0 |
| saturado | 1306883 | 653798 | proyector de estrellas astronauta led | Hogar | catalog | sí | 1 | 64.8 | 0.00 | 0.54 | 1.00 | 0.51 | 0.0 | 1 | 26500.0 |
| saturado | 1478125 | 659009 | afeitadora eléctrica portátil mini-shave | Belleza | catalog | sí | 1 | 32.0 | 0.00 | 0.00 | 0.60 | 0.57 | 0.0 | 0 | 10000.0 |
| saturado | 2135468 | 722755 | bolso mano libre multifuncional | Tecnologia | catalog | sí | 1 | 34.8 | 0.00 | 0.00 | 1.00 | 0.33 | 0.0 | 0 | 25000.0 |
| saturado | 1867478 | 682575 | truly aceite y crema priv | Belleza | catalog | sí | 1 | 87.0 | 0.00 | 1.00 | 1.00 | 0.57 | 0.0 | 1 | 25000.0 |
| saturado | 1453186 | 658078 | tapete antideslizante | Bienestar | catalog | sí | 1 | 45.0 | 0.00 | 0.00 | 0.60 | 1.00 | 0.0 | 0 | 11000.0 |
| saturado | 2050496 | 652315 | medias termicas dropi cup | Bienestar |  | no | 2 | 100.0 | 0.00 | 1.00 | 1.00 | 1.00 | 0.0 | 2 | 22000.0 |
| saturado | 1919232 | 690696 | vacumterapia manual 6 ventosas | Salud | hero | sí | 1 | 54.8 | 0.00 | 0.00 | 1.00 | 0.99 | 0.0 | 0 | 20000.0 |
| saturado | 2125196 | 720666 | audifonod bluetooth ultrapods pro | Tecnologia | hero | sí | 1 | 34.8 | — | 0.00 | 1.00 | 0.33 | sin medir | 0 | 20000.0 |
| saturado | 313938 | 620593 | mata cucarachas 5 gramos | Hogar | hero | sí | 1 | 22.9 | 0.00 | 0.00 | 0.30 | 0.51 | 0.0 | 0 | 9000.0 |
| saturado | 1862306 | 681667 | mini joyero de lujo organizador de joyas | Belleza | catalog | sí | 1 | 32.0 | 0.00 | 0.00 | 0.60 | 0.57 | 0.0 | 0 | 10500.0 |
| saturado | 2146601 | 725068 | suplemento rainbow light 90caps | Salud | hero | sí | 1 | 99.8 | 0.59 | 1.00 | 1.00 | 0.99 | 14.0 | 1 | 23500.0 |
| saturado | 2130096 | 721693 | chao canas home natural | Belleza | hero | sí | 1 | 87.0 | — | 1.00 | 1.00 | 0.57 | sin medir | 8 | 20000.0 |
| saturado | 2074881 | 711747 | kit x2 ceelike nanohydroxyapatite 120ml | Bienestar | hero | sí | 1 | 94.5 | 0.39 | 0.80 | 1.00 | 1.00 | 5.0 | 1 | 26000.0 |
| saturado | 448688 | 627027 | porta cuchillos magnetico | Hogar | hero | sí | 1 | 30.4 | — | 0.00 | 0.60 | 0.51 | sin medir | 0 | 11500.0 |
| saturado | 1642464 | 664608 | feromona love bombed 100 ml | Belleza | catalog | sí | 1 | 80.6 | — | 0.86 | 1.00 | 0.57 | sin medir | 3 | 27000.0 |
| saturado | 2098020 | 715761 | bra reafirmante sin varilla | Moda | hero | sí | 1 | 74.5 | 0.00 | 0.80 | 1.00 | 0.46 | 0.0 | 1 | 16500.0 |
| saturado | 2196198 | 734546 | henna para cejas perfect eyebrows-kit p | Belleza | hero | sí | 1 | 24.5 | 0.00 | 0.00 | 0.30 | 0.57 | 0.0 | 0 | 7000.0 |
| saturado | 2240702 | 744163 | extractor de golpes para vehiculo | Vehículos | hero | sí | 1 | 75.4 | — | 0.95 | 1.00 | 0.25 | sin medir | 3 | 35000.0 |
| saturado | 2053992 | 710328 | shampoo en barra x2 + 1 aceite rosemary | Belleza | hero | sí | 1 | 87.0 | 0.35 | 1.00 | 1.00 | 0.57 | 4.0 | 1 | 20000.0 |
| modelo_unico | 2032959 | 707738 | ventilador portátil abanico fan-20 fly | Tecnologia | catalog | sí | 1 | 34.8 | 0.00 | 0.00 | 1.00 | 0.33 | 0.0 | 0 | 15881.0 |
| modelo_unico | 2095923 | 715337 | reloj gt1 | Tecnologia | catalog | sí | 1 | 34.8 | 0.00 | 0.00 | 1.00 | 0.33 | 0.0 | 0 | 41000.0 |
| modelo_unico | 2089650 | 714247 | lonchera ybh-13 compacta y práctica | Hogar | hero | sí | 1 | 40.4 | 0.00 | 0.00 | 1.00 | 0.51 | 0.0 | 0 | 18000.0 |
| modelo_unico | 535357 | 629540 | set x3 de cepillos cleanhome | Hogar | hero | sí | 1 | 63.6 | 0.00 | 0.74 | 0.60 | 0.51 | 0.0 | 1 | 11502.0 |
| modelo_unico | 1920162 | 690824 | matacucarachas la patrona | Camping | hero | sí | 1 | 88.1 | 0.00 | 1.00 | 1.00 | 0.61 | 0.0 | 1 | 21500.0 |
| modelo_unico | 1085004 | 649530 | super magnesio y ashwagandha imvima | Salud | hero | sí | 1 | 84.9 | — | 0.67 | 1.00 | 0.99 | sin medir | 1 | 18000.0 |
| corregido_b10 | 1920577 | 690876 | cortador de ceramica | Herramientas | catalog | sí | 1 | 94.0 | 0.00 | 0.87 | 1.00 | 1.00 | 0.0 | 1 | 26000.0 |
| corregido_b10 | 1871450 | 683442 | vaso snack duo | Tecnologia | hero | sí | 1 | 34.8 | 0.00 | 0.00 | 1.00 | 0.33 | 0.0 | 0 | 20000.0 |
| corregido_b10 | 1562046 | 660671 | esqueleto humano armable | Bisutería | catalog | sí | 1 | 87.0 | 0.00 | 0.95 | 1.00 | 0.63 | 0.0 | 1 | 35000.0 |
| corregido_b10 | 2208962 | 737239 | kit x 10 tiras colorantes de ropa | Bisutería | hero | sí | 1 | 87.9 | 0.75 | 0.90 | 1.00 | 0.63 | 30.0 | 1 | 19700.0 |
| corregido_b10 | 2181660 | 731722 | colla smile collagen powder 60ml | Bienestar | hero | sí | 1 | 98.9 | 0.72 | 0.91 | 1.00 | 1.00 | 26.0 | 3 | 18250.0 |
| rescatado | 494596 | 628557 | eliminador olor baño peti poop-unidad | Otro | hero | sí | 1 | 28.5 | 0.00 | 0.00 | 1.00 | 0.12 | 0.0 | 0 | 15000.0 |
| rescatado | 1829898 | 678064 | chaleco moldeador de brazos 3 en 1 | Ropa Deportiva | hero | sí | 1 | 39.7 | — | 0.00 | 1.00 | 0.49 | sin medir | 0 | 21000.0 |
| rescatado | 1924860 | 691492 | dropi cuporiginal pájaro macuaconamuleto | Belleza | hero | sí | 1 | 77.0 | — | 1.00 | 0.60 | 0.57 | sin medir | 1 | 13500.0 |
| cabeza_consumo | 2026715 | 707005 | juan del dinero original + amuleto | Belleza | hero | sí | 1 | 32.0 | — | 0.00 | 0.60 | 0.57 | sin medir | 0 | 14000.0 |
| cabeza_consumo | 1963490 | 697286 | pincel angular makeup factory | Belleza | hero | sí | 1 | 32.0 | 0.00 | 0.00 | 0.60 | 0.57 | 0.0 | 0 | 14040.0 |
| cabeza_consumo | 2143614 | 724429 | lip gloss magic cherry girl huda matte | Belleza | hero | sí | 1 | 24.5 | 0.00 | 0.00 | 0.30 | 0.57 | 0.0 | 0 | 8000.0 |
| cabeza_consumo | 1948977 | 695621 | pure dreams mini splash | Belleza | catalog | sí | 1 | 32.0 | 0.00 | 0.00 | 0.60 | 0.57 | 0.0 | 0 | 12000.0 |
| cabeza_consumo | 2145907 | 724926 | shimmer body mist coconut 200ml gembliss | Belleza | catalog | sí | 1 | 42.0 | 0.00 | 0.00 | 1.00 | 0.57 | 0.0 | 0 | 18000.0 |
| cabeza_consumo | 2182308 | 731860 | skala tratamiento gelatina x1000gr | Belleza | hero | sí | 1 | 42.0 | 0.00 | 0.00 | 1.00 | 0.57 | 0.0 | 0 | 25000.0 |
| cabeza_consumo | 2143250 | 724355 | pestañina con ácido hialurónico + aplica | Belleza | hero | sí | 1 | 24.5 | — | 0.00 | 0.30 | 0.57 | sin medir | 0 | 9900.0 |
| cabeza_consumo | 1839443 | 679286 | exfoliante de naranja durazno 1000ml | Belleza | hero | sí | 1 | 42.0 | 0.00 | 0.00 | 1.00 | 0.57 | 0.0 | 0 | 21500.0 |
| cabeza_consumo | 2036035 | 708305 | jabón despicmentant aclarante de glúteos | Belleza | hero | sí | 1 | 24.5 | 0.00 | 0.00 | 0.30 | 0.57 | 0.0 | 0 | 7800.0 |
| cabeza_consumo | 987008 | 646600 | dropi cup jabon de feromonas for her | Belleza | hero | sí | 1 | 32.0 | 0.00 | 0.00 | 0.60 | 0.57 | 0.0 | 0 | 13000.0 |
| cabeza_consumo | 987012 | 646601 | dropi cup jabon de feromonas for men | Belleza | hero | sí | 1 | 32.0 | 0.00 | 0.00 | 0.60 | 0.57 | 0.0 | 0 | 13000.0 |
| cabeza_consumo | 2208510 | 737065 | circulan x1000 ml total nuticion | Bienestar | hero | sí | 1 | 55.0 | — | 0.00 | 1.00 | 1.00 | sin medir | 0 | 16000.0 |
| cabeza_consumo | 2170771 | 729641 | santa cruz paleo zinc + cooper caps | Bienestar | hero | sí | 1 | 55.0 | 0.00 | 0.00 | 1.00 | 1.00 | 0.0 | 0 | 25000.0 |
| cabeza_consumo | 2206040 | 736419 | acondicionador biotina colageno elasti | Bienestar | hero | sí | 1 | 55.0 | 0.00 | 0.00 | 1.00 | 1.00 | 0.0 | 0 | 17600.0 |
| cabeza_consumo | 2205376 | 736237 | enfermedad de la mujer cap x100 natura | Bienestar | hero | sí | 1 | 45.0 | 0.00 | 0.00 | 0.60 | 1.00 | 0.0 | 0 | 14500.0 |
| cabeza_consumo | 1415000 | 657263 | fit tea hca | Bienestar | hero | sí | 1 | 55.0 | 0.00 | 0.00 | 1.00 | 1.00 | 0.0 | 0 | 25000.0 |
| cabeza_consumo | 2162740 | 728397 | energia rendimiento maca ginseng | Bienestar | hero | sí | 1 | 55.0 | 0.00 | 0.00 | 1.00 | 1.00 | 0.0 | 0 | 24000.0 |
| cabeza_consumo | 2208567 | 737101 | lutein 20mg x100 caps herbalic | Bienestar | hero | sí | 1 | 55.0 | 0.00 | 0.00 | 1.00 | 1.00 | 0.0 | 0 | 35000.0 |
| cabeza_consumo | 2246641 | 745518 | barberine clean nutrition | Bienestar | hero | sí | 1 | 55.0 | 0.00 | 0.00 | 1.00 | 1.00 | 0.0 | 0 | 17500.0 |
| cabeza_consumo | 2177665 | 731100 | uisin tratamiento anti reflujo acido | Bienestar | hero | sí | 1 | 45.0 | 0.00 | 0.00 | 0.60 | 1.00 | 0.0 | 0 | 10500.0 |
| cabeza_consumo | 2205277 | 736166 | super macho jarabe x1000 ml total nut | Bienestar | hero | sí | 1 | 55.0 | — | 0.00 | 1.00 | 1.00 | sin medir | 0 | 15000.0 |
| cabeza_consumo | 2191011 | 733721 | cosamin asu joint healt | Bienestar | hero | sí | 1 | 55.0 | — | 0.00 | 1.00 | 1.00 | sin medir | 0 | 26000.0 |
| cabeza_consumo | 2116789 | 719094 | jarabe vita kids x 400 ml | Salud | hero | sí | 1 | 54.8 | 0.00 | 0.00 | 1.00 | 0.99 | 0.0 | 0 | 15000.0 |
| cabeza_consumo | 1894557 | 686964 | pain relief spray de abeja | Salud | hero | sí | 1 | 37.3 | — | 0.00 | 0.30 | 0.99 | sin medir | 0 | 7900.0 |
| cabeza_consumo | 2184090 | 732203 | melenadeleon x 60 discos mastivables | Salud | hero | sí | 1 | 54.8 | 0.00 | 0.00 | 1.00 | 0.99 | 0.0 | 0 | 22000.0 |
| cabeza_consumo | 2217964 | 739546 | gotas flora digestion ligera | Salud | hero | sí | 1 | 77.3 | 0.50 | 0.00 | 1.00 | 0.99 | 9.0 | 0 | 17000.0 |
| cabeza_consumo | 2255457 | 747147 | capsulas berberine + biox-cell | Salud | hero | sí | 1 | 54.8 | — | 0.00 | 1.00 | 0.99 | sin medir | 0 | 21900.0 |
| cabeza_consumo | 2193700 | 734080 | inositol equilibrio hormonal + obsequio | Salud | hero | sí | 1 | 54.8 | — | 0.00 | 1.00 | 0.99 | sin medir | 0 | 17900.0 |
| cabeza_consumo | 2256307 | 747341 | enf-fem prame x 100 cápsulas | Salud | hero | sí | 1 | 54.8 | 0.00 | 0.00 | 1.00 | 0.99 | 0.0 | 0 | 20000.0 |
| cabeza_consumo | 2007782 | 704067 | spirulina chlorella microingredients | Salud | hero | sí | 1 | 54.8 | — | 0.00 | 1.00 | 0.99 | sin medir | 0 | 15000.0 |
| cabeza_consumo | 2144668 | 724673 | serum elevador de gluteos | Salud | hero | sí | 1 | 44.8 | — | 0.00 | 0.60 | 0.99 | sin medir | 0 | 13500.0 |
| cabeza_consumo | 1550388 | 660422 | artrefin articulaciones fuertes | Salud | hero | sí | 1 | 61.6 | 0.15 | 0.00 | 1.00 | 0.99 | 1.0 | 0 | 15000.0 |
| cabeza_consumo | 2253093 | 746908 | rubor mate og daily crush | Salud | hero | sí | 1 | 54.8 | 0.00 | 0.00 | 1.00 | 0.99 | 0.0 | 0 | 37100.0 |
| cabeza_variedades_b2b | 2154722 | 726675 | bolsa en yute mirka | Belleza | hero | sí | 1 | 42.0 | 0.00 | 0.00 | 1.00 | 0.57 | 0.0 | 0 | 19792.0 |
| cabeza_variedades_b2b | 1977891 | 699445 | cubierta de pitillo para termo x2 | Bienestar | hero | sí | 1 | 55.0 | 0.00 | 0.00 | 1.00 | 1.00 | 0.0 | 0 | 15000.0 |
| cabeza_variedades_b2b | 651925 | 633488 | cuellero barberia x5 | Salud | hero | sí | 1 | 54.8 | 0.00 | 0.00 | 1.00 | 0.99 | 0.0 | 0 | 20000.0 |
| cabeza_variedades_b2b | 2107804 | 717619 | sobre maiz vitaminico x10 tabletas | Herramientas | insumo | sí | 1 | 29.6 | 0.00 | 0.00 | 1.00 | 0.15 | 0.0 | 0 | 19000.0 |
| cabeza_variedades_b2b | 393473 | 624165 | cuña bomba aire para abrir puerta carro | Herramientas | hero | sí | 1 | 55.0 | 0.00 | 0.00 | 1.00 | 1.00 | 0.0 | 0 | 19500.0 |
| cabeza_variedades_b2b | 1896645 | 687227 | sonda pasacables pesca de cables | Herramientas | hero | sí | 1 | 37.5 | 0.00 | 0.00 | 0.30 | 1.00 | 0.0 | 0 | 8600.0 |
| cabeza_variedades_b2b | 1819616 | 620729 | aerosol limpiador electrónico removedor | Herramientas | hero | sí | 1 | 55.0 | 0.00 | 0.00 | 1.00 | 1.00 | 0.0 | 0 | 22750.0 |
| cabeza_variedades_b2b | 2149613 | 725646 | toallero con ventosa y barra expandible | Herramientas | hero | sí | 1 | 55.0 | 0.00 | 0.00 | 1.00 | 1.00 | 0.0 | 0 | 17900.0 |
| cabeza_variedades_b2b | 907816 | 643412 | cautin maquina para soldaduras 30w profe | Herramientas | hero | sí | 1 | 55.0 | 0.00 | 0.00 | 1.00 | 1.00 | 0.0 | 0 | 22900.0 |
| cabeza_variedades_b2b | 1933462 | 692924 | balde recolector de 18 litros herragro | Herramientas | hero | sí | 1 | 55.0 | 0.00 | 0.00 | 1.00 | 1.00 | 0.0 | 0 | 22000.0 |
| cabeza_variedades_b2b | 2015081 | 705371 | careta esmerilar policarbonato total | Herramientas | hero | sí | 1 | 55.0 | 0.00 | 0.00 | 1.00 | 1.00 | 0.0 | 0 | 21000.0 |
| cabeza_variedades_b2b | 892995 | 642558 | cautin tipo lapiz de 60w naranja | Herramientas | hero | sí | 1 | 55.0 | 0.00 | 0.00 | 1.00 | 1.00 | 0.0 | 0 | 25000.0 |
| cabeza_variedades_b2b | 1735400 | 671659 | valvula solenoide abierta 12v 1/2 | Herramientas | insumo | sí | 1 | 29.6 | — | 0.00 | 1.00 | 0.15 | sin medir | 0 | 36000.0 |
| cabeza_variedades_b2b | 2140630 | 723819 | tapa tanque fumigadora tu26 | Herramientas | insumo | sí | 1 | 29.6 | 0.00 | 0.00 | 1.00 | 0.15 | 0.0 | 0 | 25000.0 |
| cabeza_variedades_b2b | 1003764 | 646975 | mimbre plastico x 50 metros y 500gramos | Herramientas | insumo | sí | 1 | 19.6 | 0.00 | 0.00 | 0.60 | 0.15 | 0.0 | 0 | 13600.0 |
| cabeza_variedades_b2b | 95092 | 613073 | adhesivo refelectivo para carros | Tecnologia | hero | sí | 1 | 24.8 | 0.00 | 0.00 | 0.60 | 0.33 | 0.0 | 0 | 13200.0 |
| cabeza_variedades_b2b | 722210 | 635858 | cases de diseños para iphone | Tecnologia | catalog | sí | 1 | 24.8 | 0.00 | 0.00 | 0.60 | 0.33 | 0.0 | 0 | 10000.0 |
| cabeza_variedades_b2b | 333897 | 621415 | estuche 360 para oppo reno 6 lite | Tecnologia | catalog | sí | 1 | 34.8 | 0.00 | 0.00 | 1.00 | 0.33 | 0.0 | 0 | 19900.0 |
| cabeza_variedades_b2b | 565973 | 630334 | soplete encendedor antorcha flameador fl | Tecnologia | hero | sí | 1 | 34.8 | 0.00 | 0.00 | 1.00 | 0.33 | 0.0 | 0 | 38000.0 |
| cabeza_variedades_b2b | 991531 | 646687 | case con correa diseño flores-caritas | Tecnologia | catalog | sí | 1 | 34.8 | 0.00 | 0.00 | 1.00 | 0.33 | 0.0 | 0 | 15000.0 |
| cabeza_variedades_b2b | 2280682 | 752303 | aire comprimido air duster 450ml | Tecnologia | hero | sí | 1 | 34.8 | — | 0.00 | 1.00 | 0.33 | sin medir | 0 | 20000.0 |
| cabeza_variedades_b2b | 767460 | 637357 | luxury iphone case estuche para iphone | Tecnologia | catalog | sí | 1 | 34.8 | 0.00 | 0.00 | 1.00 | 0.33 | 0.0 | 0 | 15000.0 |
| cabeza_variedades_b2b | 20957 | 610765 | carcasa xiaomi redmi note 9s pro pro max | Tecnologia | catalog | sí | 1 | 34.8 | — | 0.00 | 1.00 | 0.33 | sin medir | 0 | 19900.0 |
| cabeza_variedades_b2b | 283751 | 619394 | huawei y9 prime funda estuche forro kr g | Tecnologia | catalog | sí | 1 | 34.8 | 0.00 | 0.00 | 1.00 | 0.33 | 0.0 | 0 | 25000.0 |
| cabeza_variedades_b2b | 2270058 | 750580 | peluche zorrito naranja con vestido | Tecnologia | catalog | sí | 1 | 34.8 | — | 0.00 | 1.00 | 0.33 | sin medir | 0 | 58153.0 |
| cabeza_variedades_b2b | 1917733 | 690426 | tarjeta adaptadora jeyi m 2 pcie x4 | Tecnologia | insumo | sí | 1 | 25.0 | 0.00 | 0.00 | 1.00 | 0.00 | 0.0 | 0 | 28000.0 |
| cabeza_variedades_b2b | 2135481 | 722759 | carcasa macbook pro 13 touchbar mate | Tecnologia | catalog | sí | 1 | 34.8 | 0.00 | 0.00 | 1.00 | 0.33 | 0.0 | 0 | 26990.0 |
| cabeza_variedades_b2b | 1953676 | 696331 | llavero tractor case ih autonomous conce | Hogar | catalog | sí | 1 | 40.4 | — | 0.00 | 1.00 | 0.51 | sin medir | 0 | 45000.0 |
| cabeza_variedades_b2b | 723600 | 635957 | desmanchador de pisos y juntas ion | Hogar | hero | sí | 1 | 30.4 | — | 0.00 | 0.60 | 0.51 | sin medir | 0 | 12000.0 |
| cabeza_variedades_b2b | 2155137 | 726806 | abre botellas | Hogar | hero | sí | 1 | 30.4 | 0.00 | 0.00 | 0.60 | 0.51 | 0.0 | 0 | 10000.0 |
| cabeza_variedades_b2b | 929192 | 645199 | cordones elásticos broche sin amarrar | Hogar | hero | sí | 1 | 22.9 | 0.00 | 0.00 | 0.30 | 0.51 | 0.0 | 0 | 9900.0 |
| cabeza_variedades_b2b | 1964197 | 697420 | brilla pisos lt | Hogar | hero | sí | 1 | 49.5 | 0.00 | 0.20 | 1.00 | 0.51 | 0.0 | 1 | 24000.0 |
| cabeza_variedades_b2b | 2190248 | 733533 | individuales diseño nature | Hogar | catalog | sí | 1 | 40.4 | 0.00 | 0.00 | 1.00 | 0.51 | 0.0 | 0 | 24000.0 |
| cabeza_variedades_b2b | 369240 | 622961 | fruta manzana decorativa de cerámica pe | Hogar | catalog | sí | 1 | 40.4 | 0.00 | 0.00 | 1.00 | 0.51 | 0.0 | 0 | 18000.0 |
| cabeza_variedades_b2b | 1947466 | 695399 | cuadro navideño 01 | Hogar | catalog | sí | 1 | 30.4 | 0.00 | 0.00 | 0.60 | 0.51 | 0.0 | 0 | 95000.0 |
| cabeza_variedades_b2b | 2213907 | 738322 | individuales rectangulares arte moderno | Hogar | catalog | sí | 1 | 40.4 | 0.00 | 0.00 | 1.00 | 0.51 | 0.0 | 0 | 24000.0 |
| cabeza_variedades_b2b | 2212361 | 738075 | papel estilo vitra arboles | Hogar | catalog | sí | 1 | 30.4 | 0.00 | 0.00 | 0.60 | 0.51 | 0.0 | 0 | 14000.0 |
| cabeza_variedades_b2b | 1924472 | 691417 | llavero tractor massey ferguson 7499 | Hogar | catalog | sí | 1 | 40.4 | — | 0.00 | 1.00 | 0.51 | sin medir | 0 | 42750.0 |
| cabeza_variedades_b2b | 2215091 | 738706 | all cleaning rosa xlitro | Hogar | hero | sí | 1 | 51.2 | 0.24 | 0.00 | 1.00 | 0.51 | 2.0 | 0 | 15000.0 |
