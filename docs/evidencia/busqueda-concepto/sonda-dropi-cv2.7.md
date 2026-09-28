# `concepto-v1` frente a las sondas del buscador de Dropi (`cv2.7`)

Sondas del orquestador (28-09, 13:10–13:35; `sonda-dropi-28/`): «cls» = búsqueda Clásica por frase, «sem» = IA semántica (hasta 60 resultados). «Identidades Dropi» = identidades `sg-v2` de las cuentas devueltas. Acierto = medida dentro de ±30 % de la referencia, o mismo nivel (≤ 3 / 4–6 / 7–12 / > 12).

| candidato | clúster | título en `cv2.7` | búsqueda de la medida | medida | nivel | tipo | sonda (modo) | ident. Dropi | referencia | ±30 % | mismo nivel |
|---:|---:|---|---|---:|---|---|---|---:|---:|:-:|:-:|
| 2130096 | 555014 | chao canas home natural | «chao canas» | 7 | high | noun | chao canas (cls) | 7 | 7 (Clásica) | sí | sí |
| 2130096 | 555014 | chao canas home natural | «chao canas» | 7 | high | noun | shampoo para cubrir canas (sem) | 9 |  |  |  |
| 256322 | 470370 | mammoth | «mammoth» | 1 | sin det. | name | mammoth (cls) | 1 | 1 (único (2 cuentas Unmerco)) | sí | no |
| 256322 | 470370 | mammoth | «mammoth» | 1 | sin det. | name | potenciador masculino natural (sem) | 17 |  |  |  |
| 2146601 | 557740 | suplemento rainbow light 90caps | «suplemento rainbow» | 1 | sin det. | noun+unique | rainbow light (cls) | 9 | 9 (Clásica) | no | no |
| 2146601 | 557740 | suplemento rainbow light 90caps | «suplemento rainbow» | 1 | sin det. | noun+unique | multivitaminico para mujer en capsulas (sem) | 17 |  |  |  |
| 1867478 | 522777 | truly aceite y crema priv | «truly crema» | 7 | high | noun+hook | truly (cls) | 28 | 28 (Clásica) | no | no |
| 1867478 | 522777 | truly aceite y crema priv | «truly crema» | 7 | high | noun+hook | aceite y crema intima femenina (sem) | 12 |  |  |  |
| 2053992 | 545736 | shampoo en barra x2 + 1 aceite rosem | «shampoo barra» | 5 | mid | noun+hook | shampoo en barra (cls) | 4 | 4 (Clásica) | sí | sí |
| 2053992 | 545736 | shampoo en barra x2 + 1 aceite rosem | «shampoo barra» | 5 | mid | noun+hook | aceite de romero para el crecimiento del cabello (sem) | 15 |  |  |  |
| 2074881 | 546925 | kit x2 ceelike nanohydroxyapatite 12 | «ceelike nanohydroxyapatite» | 5 | mid | noun | ceelike (cls) | 6 | 6 (Clásica) | sí | sí |
| 2074881 | 546925 | kit x2 ceelike nanohydroxyapatite 12 | «ceelike nanohydroxyapatite» | 5 | mid | noun | hidroxiapatita (cls) | 2 |  |  |  |
| 2074881 | 546925 | kit x2 ceelike nanohydroxyapatite 12 | «ceelike nanohydroxyapatite» | 5 | mid | noun | crema dental con nano hidroxiapatita (sem) | 11 |  |  |  |
| 2181660 | 563184 | colla smile collagen powder 60ml | «colla collagen» | 2 | low | noun+hook | colla smile (cls) | 1 | 1 (único) | no | sí |
| 1642464 | 507944 | feromona love bombed 100 ml | «feromona love» | 7 | high | noun+hook | love bombed (cls) | 5 | 5 (Clásica) | no | no |
| 1642464 | 507944 | feromona love bombed 100 ml | «feromona love» | 7 | high | noun+hook | perfume con feromonas para atraer (sem) | 14 |  |  |  |
| 2098020 | 550195 | bra reafirmante sin varilla | «bra reafirmante» | 4 | mid | noun+hook | brasier reafirmante sin varilla (sem) | 10 | 5 (IA: 5 con el mismo título) | sí | sí |
| 1851530 | 521125 | kit moldeador chaleco-aceite-papel o | «moldeador chaleco» | 7 | high | noun+hook | chaleco moldeador reductor con aceite y papel osmotico (sem) | 13 |  |  |  |
| 2137858 | 556299 | umex bálsamo reparador | «balsamo reparador» | 1 | sin det. | noun+unique | umex (cls) | 5 |  |  |  |
| 2137858 | 556299 | umex bálsamo reparador | «balsamo reparador» | 1 | sin det. | noun+unique | balsamo reparador para piel agrietada (sem) | 11 |  |  |  |
| 2240702 | 573281 | extractor de golpes para vehiculo | «extractor golpes» | 9 | high | noun+hook | extractor de golpes (cls) | 4 | 4 (Clásica) | no | no |
| 2240702 | 573281 | extractor de golpes para vehiculo | «extractor golpes» | 9 | high | noun+hook | saca abolladuras para carro (sem) | 14 |  |  |  |
| 1920577 | 529627 | cortador de ceramica | «cortador ceramica» | 8 | high | noun+hook | cortador de ceramica (cls) | 1 | 1 (único) | no | no |
| 1920577 | 529627 | cortador de ceramica | «cortador ceramica» | 8 | high | noun+hook | cortador manual de baldosas y azulejos (sem) | 14 |  |  |  |
| 932016 | 492094 | lector de código de barras bluetooth | «lector codigo» | 2 | low | noun+hook | lector de codigo de barras (cls) | 1 | 1 (único) | no | sí |
| 932016 | 492094 | lector de código de barras bluetooth | «lector codigo» | 2 | low | noun+hook | escaner de codigo de barras inalambrico (sem) | 10 |  |  |  |
| 1929226 | 530684 | extensión multicarg enrollable | «extension multicarg» | 1 | sin det. | noun+unique | multicarg (cls) | 3 |  |  |  |
| 1929226 | 530684 | extensión multicarg enrollable | «extension multicarg» | 1 | sin det. | noun+unique | cable cargador retractil multiple 3 en 1 (sem) | 14 |  |  |  |
| 1944096 | 532899 | filtro eléctrico silencioso para acu | «filtro acuario» | 1 | sin det. | noun+unique | filtro acuario (cls) | 0 |  |  |  |
| 1944096 | 532899 | filtro eléctrico silencioso para acu | «filtro acuario» | 1 | sin det. | noun+unique | filtro silencioso para pecera (sem) | 13 |  |  |  |
| 1920162 | 529590 | matacucarachas la patrona | «patrona matacucarachas» | 1 | sin det. | noun+unique | matacucarachas (cls) | 2 |  |  |  |
| 1920162 | 529590 | matacucarachas la patrona | «patrona matacucarachas» | 1 | sin det. | noun+unique | veneno para matar cucarachas (sem) | 20 |  |  |  |
| 1756185 | 515419 | pack trampas raton | «trampas raton» | 7 | high | noun+hook | trampa para ratones (sem) | 10 |  |  |  |
| 1723556 | 512573 | pato dispensador de palillos de dien | «pato dispensador» | 2 | low | noun+hook | dispensador de palillos (cls) | 2 |  |  |  |
| 1723556 | 512573 | pato dispensador de palillos de dien | «pato dispensador» | 2 | low | noun+hook | palillero automatico de dientes (sem) | 13 |  |  |  |
| 1671237 | 509543 | arepera 6 puestos | «arepera puestos» | 1 | sin det. | name | arepera (cls) | 2 | 1 (único (ALUCASA, 2 cuentas)) | sí | no |
| 1562046 | 504714 | esqueleto humano armable | «esqueleto humano» | 1 | sin det. | noun+unique | esqueleto humano (cls) | 1 | 1 (único) | sí | no |
| 727876 | 484591 | cojín de viaje carro | «cojin viaje» | 19 | saturated | noun+hook | cojin almohada de viaje para carro (sem) | 14 |  |  |  |
| 2208962 | 567595 | kit x 10 tiras colorantes de ropa | «tiras colorantes» | 1 | sin det. | noun+unique | hojas atrapa color para lavadora (sem) | 17 |  |  |  |
| 2054923 | 545838 | tirador de mano con cable multifunci | «mano tirador» | 1 | sin det. | named | tirador de mano con cable multifuncion (sem) | 13 |  |  |  |
| 1342992 | 499680 | rompecabezas metal puzzle 20 pcs iq  | «rompecabezas puzzle» | 3 | low | noun+hook | puzzle metal (cls) | 0 |  |  |  |
| 2014852 | 541623 | hostas exoticas multicolor | «hostas exoticas» | 1 | sin det. | name | hostas (cls) | 1 | 1 (único (16 publicaciones)) | sí | no |
| 2039946 | 544610 | spray de algas | «spray algas» | 1 | sin det. | noun+unique | spray de algas (cls) | 1 | 1 (único) | sí | no |
| 2050496 | 545487 | medias termicas dropi cup | «medias termicas» | 48 | saturated | noun+hook | medias termicas (cls) | 24 | 24 (Clásica) | no | sí |

Con referencia: 17 consultas; medida dentro de ±30 %: **9/17**; mismo nivel: **7/17**.
