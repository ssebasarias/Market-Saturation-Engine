# Casos límite de los proxies

Generado por `scripts/similarity_study.py`. Sirve para auditar el ruido de las etiquetas gratuitas: positivos con la señal *no* definitoria baja y negativos con la señal alta.

## POS_T (título idéntico) con menor coseno visual

| pid a | pid b | prov a | prov b | título a | título b | vis | ttl | precio |
|---|---|---|---|---|---|---|---|---|
| 1625011 | 1684375 | 13790 | 22343 | Aire acondicionado portatil | Aire acondicionado portatil | 0.590 | 1.000 | 0.267 |
| 1214314 | 1677471 | 320651 | 434757 | Shilajit Original Con Invima Promo X2und | Shilajit Original con invima Promo x2Und | 0.590 | 1.000 | 0.929 |
| 445156 | 1915700 | 93931 | 17053 | CORRECTOR DE POSTURA INTELIGENTE | CORRECTOR DE POSTURA INTELIGENTE | 0.629 | 1.000 | 0.400 |
| 2140265 | 2151059 | 72889 | 17053 | Audífono Amplificador Sonido Recargable | AUDIFONO AMPLIFICADOR SONIDO RECARGABLE | 0.631 | 0.973 | 0.890 |
| 1252828 | 1916747 | 94839 | 632711 | OMNIA CORAL + PERFUMERO | OMNIA CORAL +PERFUMERO | 0.643 | 0.987 | 0.978 |
| 437872 | 769570 | 106612 | 20505 | Reloj Inteligente T900 Ultra | Reloj Inteligente T900 Ultra | 0.665 | 1.000 | 0.960 |
| 1254268 | 1580147 | 214703 | 37384 | Sabana Tipo Algodón Cama Queen | Sabana Tipo Algodón Cama Queen | 0.670 | 1.000 | 0.971 |
| 74081 | 2030093 | 9664 | 73965 | Pantalon bota campana | PANTALON BOTA CAMPANA | 0.678 | 1.000 | 0.857 |
| 719147 | 1323464 | 111667 | 144205 | MOLDE PARA SUSHI 012-1 | Molde para sushi 012-1 | 0.706 | 1.000 | 0.740 |
| 298104 | 1018571 | 48014 | 250051 | Lápiz dental Blanqueador | Lápiz Dental Blanqueador | 0.722 | 1.000 | 0.600 |
| 1869157 | 1951202 | 73779 | 298547 | Cesta Ropa Sucia 4 Puestos | CESTA ROPA SUCIA 4 PUESTOS | 0.745 | 1.000 | 0.979 |
| 1709598 | 1885941 | 346940 | 353696 | PROSTATE PLUS X 90 CAPSULAS | Prostate Plus X 90 Capsulas | 0.757 | 1.000 | 0.933 |
| 1685707 | 1916387 | 469966 | 501369 | CEPILLO SECADOR 5 EN 1 | CEPILLO SECADOR 5 EN 1 | 0.771 | 1.000 | 0.867 |
| 1646598 | 1687977 | 151037 | 162728 | Midnight feromonas formen | Midnight feromonas formen | 0.775 | 1.000 | 1.000 |
| 556531 | 618771 | 128025 | 52498 | AUDIFONOS F9 | AUDIFONOS F9 | 0.778 | 1.000 | 0.641 |

## POS_I (misma imagen, sin filtrar) con menor coseno solo-título

| pid a | pid b | prov a | prov b | título a | título b | vis | ttl | precio |
|---|---|---|---|---|---|---|---|---|
| 1872369 | 1916643 | 593132 | 293239 | URO PROBIOTICOS VAGINALES PARA MUJERES | OLIGO 400G | 0.542 | 0.068 | 0.673 |
| 2044382 | 2088875 | 366908 | 522610 | Polo Ralph Drop | CONVERSE ZAPATO VERDE MILITAR imp | 0.653 | 0.071 | 0.556 |
| 1872890 | 1916643 | 593132 | 293239 | Resveratrol en Gomas con colageno | OLIGO 400G | 0.567 | 0.078 | 0.663 |
| 784605 | 862613 | 193492 | 33580 | FLORA LIV | Rallador de queso | 0.325 | 0.131 | 0.126 |
| 1545186 | 1821710 | 38458 | 120432 | Collar Te amo Corazon +CajaREGALO | FENOGRECO + AGUAJE HINOJO | 0.350 | 0.155 | 0.338 |
| 240985 | 473552 | 33580 | 69935 | Linterna taser eléctrica recargable | LINTERNA TASER | 0.918 | 0.198 | 0.956 |
| 1984883 | 2055128 | 482181 | 780328 | ARMANY | Tenis Adidas Bounce | 0.726 | 0.222 | 0.846 |
| 1570015 | 2129548 | 384900 | 797942 | MASAJEADOR ELECTRICO DE CUELLO | masajeador parche mariposa | 0.980 | 0.225 | 0.636 |
| 1657466 | 2106409 | 35040 | 409447 | MALETA DE MAQUILLAJE | cosmetiquera profecional con espejo | 0.963 | 0.231 | 0.940 |
| 1627549 | 1984883 | 157609 | 482181 | REF: 164 ADIDAS CHINAX | ARMANY | 0.783 | 0.260 | 0.846 |
| 1847364 | 2090409 | 346940 | 346800 | Regulador Hormonal Femenino | BIOTINA GS X3 | 0.661 | 0.263 | 0.338 |
| 1672790 | 2135009 | 355505 | 740986 | SOPORTE PC EN ACRILICO | MOTO GP-4942 | 0.369 | 0.273 | 0.000 |
| 1872221 | 2117694 | 88099 | 3598 | Taladro inalámbrico de mano 2 Bateria | Taladro de Mano mas Alicates 5 En 1 | 0.903 | 0.283 | 0.633 |
| 1888812 | 1892372 | 192984 | 32016 | Bocina Portatil Inalambrica Cuadrada Est | PARLANTE BLUETOOTH X911 | – | 0.294 | 0.587 |
| 1846189 | 1890889 | 527312 | 606227 | Nike R1 Blanco Gris | Nike Air Jordan 1 Paris Blanco | 0.938 | 0.298 | 1.000 |

## POS_I* (misma imagen y vis ≥ 0.75) con menor coseno solo-título

| pid a | pid b | prov a | prov b | título a | título b | vis | ttl | precio |
|---|---|---|---|---|---|---|---|---|
| 240985 | 473552 | 33580 | 69935 | Linterna taser eléctrica recargable | LINTERNA TASER | 0.918 | 0.198 | 0.956 |
| 1570015 | 2129548 | 384900 | 797942 | MASAJEADOR ELECTRICO DE CUELLO | masajeador parche mariposa | 0.980 | 0.225 | 0.636 |
| 1657466 | 2106409 | 35040 | 409447 | MALETA DE MAQUILLAJE | cosmetiquera profecional con espejo | 0.963 | 0.231 | 0.940 |
| 1627549 | 1984883 | 157609 | 482181 | REF: 164 ADIDAS CHINAX | ARMANY | 0.783 | 0.260 | 0.846 |
| 1872221 | 2117694 | 88099 | 3598 | Taladro inalámbrico de mano 2 Bateria | Taladro de Mano mas Alicates 5 En 1 | 0.903 | 0.283 | 0.633 |
| 1846189 | 1890889 | 527312 | 606227 | Nike R1 Blanco Gris | Nike Air Jordan 1 Paris Blanco | 0.938 | 0.298 | 1.000 |
| 1859603 | 1891686 | 527312 | 606227 | Nike Air Jordan 1 Paris Blanco | Nike R1 Blanco Gris | 0.962 | 0.298 | 1.000 |
| 2109539 | 2155954 | 623605 | 317019 | VESTIDO CON PEDRERIA | Body Manga Sisa Ref:6051 C | 1.000 | 0.314 | 0.000 |
| 2067640 | 2155954 | 623605 | 317019 | CONJUNTO NIÑO CON CREMALLERA | Body Manga Sisa Ref:6051 C | 1.000 | 0.314 | 0.000 |
| 250844 | 1139129 | 39271 | 303542 | Masajeador de pies | Tapete Masajeador Electro-estimulador | 0.978 | 0.347 | 0.400 |
| 1751136 | 1752006 | 95718 | 178340 | Cortador de papa francesa | Cortador De Papas | 0.983 | 0.347 | 1.000 |
| 1627549 | 2055128 | 157609 | 780328 | REF: 164 ADIDAS CHINAX | Tenis Adidas Bounce | 0.808 | 0.379 | 1.000 |
| 2010478 | 2010865 | 184231 | 220482 | OLLA X3 GRANDE PULIDA ALUCASA | COMBO SUPER GRANDOTAS | 0.963 | 0.391 | 0.582 |
| 729396 | 768740 | 185960 | 198583 | ARGOLLAS PLATA Y ORO 🎇🤩 | BRAZALETE BISMARK 18K | 0.814 | 0.397 | 0.400 |
| 605265 | 1970049 | 78620 | 174332 | Mini Plancha Vapor De Ropa Viajera Porta | Plancha Vapor Eléctrica Vertical Portati | 0.877 | 0.401 | 0.199 |

## NEG (mismo proveedor, distinto) con mayor coseno visual

| pid a | pid b | prov a | prov b | título a | título b | vis | ttl | precio |
|---|---|---|---|---|---|---|---|---|
| 1845846 | 2102833 | 205052 | 205052 | RM X5 | Nb clic y compra. | 1.000 | 0.093 | 0.524 |
| 1845846 | 2103649 | 205052 | 205052 | RM X5 | AW UPC | 1.000 | 0.289 | 0.069 |
| 2102833 | 2103649 | 205052 | 205052 | Nb clic y compra. | AW UPC | 1.000 | 0.229 | 0.132 |
| 1628996 | 1688758 | 281764 | 281764 | Diversi Store RN | Priv Naturvital u | 1.000 | 0.386 | 0.500 |
| 1688758 | 1693684 | 281764 | 281764 | Priv Naturvital u | Diversi MNC | 1.000 | 0.651 | 0.309 |
| 1688758 | 1751928 | 281764 | 281764 | Priv Naturvital u | Diversi G GOMAS | 1.000 | 0.545 | 1.000 |
| 1073398 | 1077129 | 166844 | 166844 | Forro para celular | Audífonos profesionales Prueba | 1.000 | 0.527 | 0.500 |
| 1940804 | 1992403 | 127604 | 127604 | PULSERA PANDO | CAMANDULA BOLA DE FUEGO NV | 1.000 | 0.583 | 0.800 |
| 1940838 | 1992403 | 127604 | 127604 | PULSERA COLOMBIA NEOP | CAMANDULA BOLA DE FUEGO NV | 1.000 | 0.328 | 0.750 |
| 2026866 | 2031694 | 127604 | 127604 | COMBO DIOS GUCCI DIAMAN | MILITAR ROSA DIA DIJE VIRGE | 1.000 | 0.404 | 0.947 |
| 2026866 | 2047465 | 127604 | 127604 | COMBO DIOS GUCCI DIAMAN | COMBO HERRADURA IMPERIAL 2X1 | 1.000 | 0.446 | 0.750 |
| 2026866 | 2048157 | 127604 | 127604 | COMBO DIOS GUCCI DIAMAN | COMBO FUTBOL (SANTA FE) | 1.000 | 0.650 | 0.867 |
| 2026866 | 2099886 | 127604 | 127604 | COMBO DIOS GUCCI DIAMAN | COMBO FE 2.0 | 1.000 | 0.557 | 0.833 |
| 2031694 | 2047465 | 127604 | 127604 | MILITAR ROSA DIA DIJE VIRGE | COMBO HERRADURA IMPERIAL 2X1 | 1.000 | 0.285 | 0.792 |
| 2031694 | 2048157 | 127604 | 127604 | MILITAR ROSA DIA DIJE VIRGE | COMBO FUTBOL (SANTA FE) | 1.000 | 0.464 | 0.821 |

## NEG_CAT (categorías disjuntas) con mayor coseno solo-título

| pid a | pid b | prov a | prov b | título a | título b | vis | ttl | precio |
|---|---|---|---|---|---|---|---|---|
| 1872728 | 2120549 | 215864 | 215864 | VX Termo 80158 | VX Termo TR2508-19 | – | 1.000 | 0.928 |
| 418035 | 418072 | 12108 | 12108 | Maquina Peluqueria Cortadora Wa-3036 | Maquina Peluqueria Cortadora Wa-3039 | 0.919 | 1.000 | 1.000 |
| 1939822 | 1941209 | 12108 | 12108 | Reloj Naviforce Original Nf5062 Analogo | Reloj Naviforce Original Nf9258 Analogo | – | 1.000 | 0.941 |
| 1939833 | 1941209 | 12108 | 12108 | Reloj Naviforce Original Nf5062 Analogo | Reloj Naviforce Original Nf9258 Analogo | 0.803 | 1.000 | 0.941 |
| 1939835 | 1941209 | 12108 | 12108 | Reloj Naviforce Original Nf5062 Analogo | Reloj Naviforce Original Nf9258 Analogo | 0.843 | 1.000 | 0.941 |
| 1941209 | 1941300 | 12108 | 12108 | Reloj Naviforce Original Nf9258 Analogo | Reloj Naviforce Original Nf5052 Analogo | 0.820 | 1.000 | 0.941 |
| 1941209 | 1941464 | 12108 | 12108 | Reloj Naviforce Original Nf9258 Analogo | Reloj Naviforce Original Nf8070 Analogo | 0.678 | 1.000 | 0.773 |
| 1941209 | 1941466 | 12108 | 12108 | Reloj Naviforce Original Nf9258 Analogo | Reloj Naviforce Original Nf8070 Analogo | 0.696 | 1.000 | 0.773 |
| 1941209 | 1941471 | 12108 | 12108 | Reloj Naviforce Original Nf9258 Analogo | Reloj Naviforce Original Nf8070 Analogo | 0.745 | 1.000 | 0.773 |
| 1941209 | 1947471 | 12108 | 12108 | Reloj Naviforce Original Nf9258 Analogo | Reloj Naviforce Original Nf9235 Analogo | 0.720 | 1.000 | 0.773 |
| 1941209 | 1947477 | 12108 | 12108 | Reloj Naviforce Original Nf9258 Analogo | Reloj Naviforce Original Nf9235 Analogo | – | 1.000 | 0.773 |
| 1941209 | 1948103 | 12108 | 12108 | Reloj Naviforce Original Nf9258 Analogo | Reloj Naviforce Original Nf8057 Analogo | 0.733 | 1.000 | 0.773 |
| 1941209 | 1949143 | 12108 | 12108 | Reloj Naviforce Original Nf9258 Analogo | Reloj Naviforce Original Nf6103 Analogo | 0.776 | 1.000 | 0.823 |
| 1941209 | 1949148 | 12108 | 12108 | Reloj Naviforce Original Nf9258 Analogo | Reloj Naviforce Original Nf6103 Analogo | 0.815 | 1.000 | 0.823 |
| 347672 | 347679 | 73788 | 73788 | DESENGRASANTE MAMA CLEAN 2L Y MEDIO | DESENGRASANTE MAMA CLEAN 2LITROS Y MEDIO | 1.000 | 0.987 | 1.000 |
