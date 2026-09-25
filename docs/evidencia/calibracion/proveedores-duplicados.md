# Cuentas duplicadas de proveedor (H-212)

- Generado: 2026-09-25 09:23 · BD `mse_dev` · build `cv2.3`
- Comando: `py scripts/supplier_duplicates_report.py --build cv2.3 --out docs/evidencia/calibracion/proveedores-duplicados.md`
- Normalización y criterios: `saturation_engine/services/supplier_identity.py` (`GROUPING_V1`, propuesta D-214). Nombre: minúsculas, sin tildes ni puntuación, sin palabras de razón social («distribuidora», «sas», «store», «importadora», «tienda»…). Teléfono: dígitos sin 57, 7–10 dígitos, sin repeticiones ni secuencias. URL: host (+ ruta en redes sociales).
- Los teléfonos se muestran solo con sus 4 últimos dígitos.
- Tres niveles: **teléfono/URL** (solo identificadores duros); **estricto** (`sg-v1`, la propuesta) = teléfono, URL, o mismo nombre + (ciudad o nombre de persona en común); **amplio** = estricto + mismo nombre sin más apoyo. Una clave compartida por más de 4 cuentas es un «hub» y no enlaza.

## 1. Cobertura de `suppliers`

| campo | cuentas con dato | % |
|---|---:|---:|
| teléfono válido | 2,715 | 60.1 % |
| URL de tienda útil | 318 | 7.0 % |
| nombre de tienda útil | 3,141 | 69.6 % |
| ciudad | 3,020 | 66.9 % |
| nombre de persona | 4,515 | 100.0 % |
| **total de cuentas** | 4,515 | 100 % |

## 2. Claves compartidas

| clave | valores compartidos por ≥ 2 cuentas | cuentas implicadas | hubs (> 4 cuentas) | máx. cuentas por valor |
|---|---:|---:|---:|---:|
| teléfono | 90 | 192 | 0 | 4 |
| URL | 3 | 70 | 1 | 66 |
| nombre | 96 | 202 | 0 | 3 |

Hubs de URL (no enlazan): `app.dropi.co` (66)

## 3. Grupos resultantes

| criterio | cuentas | identidades | grupos con ≥ 2 cuentas | cuentas en esos grupos | cuentas sobrantes | % sobrantes | tamaños (cuentas: grupos) | enlaces por tipo |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| teléfono/URL | 4,515 | 4,413 | 90 | 192 | 102 | 2.3 % | 2: 81, 3: 6, 4: 3 | phone 117, url 2, name 0 |
| estricto (sg-v1) | 4,515 | 4,383 | 113 | 245 | 132 | 2.9 % | 2: 98, 3: 12, 4: 2, 5: 1 | phone 117, url 2, name 60 |
| amplio | 4,515 | 4,334 | 153 | 334 | 181 | 4.0 % | 2: 130, 3: 19, 4: 3, 5: 1 | phone 117, url 2, name 116 |

### 3.1 Mayores grupos (estricto; top 25 por cuentas y listados activos)

| supplier_group_id | cuentas | cuentas «tienda» | teléfonos | ciudades | enlace | listados activos |
|---|---:|---:|---:|---:|---:|---:|
| 205,052 | 5 | 205052 «LIFE & NATURA» · 281694 «LIFE & NATURA» · 281764 «Nutravida» · 346800 «Distribuidora explora tu vid» · 346940 «Distribuidora Explora Tu Vid» | ···3796 · ···6362 | BOGOTA | name+phone | 233 |
| 320,651 | 4 | 320651 «Sex Love Potion» · 322336 «Andreina Briceño» · 472000 «Natural One World» · 548225 «Rossy cosmetics» | ···0259 | BOGOTA | phone | 92 |
| 4,203 | 4 | 4203 «» · 33977 «» · 434826 «Importadora de Belleza» · 442804 «IMPORTADORA DE BELLEZA» | ···6710 | BARRANQUILLA, BOGOTA, MEDELLIN · MEDELLI | name+phone | 47 |
| 3,598 | 3 | 3598 «Compras de Verdad» · 10929 «» · 88099 «IMPORTADORA A&N» | ···2574 | BOGOTA | phone | 157 |
| 23,987 | 3 | 23987 «PERFUMERIA MAYORISTA» · 513124 «Perfumeria Mayorista» · 608117 «Perfumeria Mayorista» | ···1178 · ···3779 | BOGOTA · BOGOTA, CALI | name+phone | 153 |
| 5,076 | 3 | 5076 «GRAVIFLY» · 167740 «GRAVIFLY» · 207761 «GRAVIFLY» | ···5388 | LA UNION | name+phone | 151 |
| 289,273 | 3 | 289273 «Distribuidora Suple UP» · 350805 «Alma Verde Naturals» · 355798 «Distribuidora Alma Verde Nat» | ···2263 | VILLAVICENCIO | name+phone | 144 |
| 54,262 | 3 | 54262 «Stockeado Andrey Business» · 64834 «Stockeado + Andrey Business» · 155501 «Fabricalzado» | ···1381 | BOGOTA, BUCARAMANGA, FLORIDABLANCA, JAMU | name+phone | 95 |
| 39,510 | 3 | 39510 «DTech Tecnologia» · 64425 «Tu Click» · 97015 «DTech Tecnologia» | ···0451 · ···4138 | BOGOTA | name+phone | 49 |
| 5,381 | 3 | 5381 «BELLEZA PRO» · 121975 «BELLEZA PRO» · 264884 «Asiati» | ···2221 | BARRANQUILLA, BOGOTA, LA ESTRELLA, MEDEL | name+phone | 47 |
| 73,965 | 3 | 73965 «Tienda Auge» · 106766 «Auge Tienda» · 496158 «Moda Viva» | ···6515 · ···9171 | CALI | name+phone | 29 |
| 10,777 | 3 | 10777 «Sokany Bogota» · 268586 «SOKANY» · 373538 «Sokany» | ···1472 · ···3336 · ···9117 | BOGOTA | name | 18 |
| 1,381 | 3 | 1381 «MODA LANDAZURY» · 14341 «MODA LANDAZURY» · 679852 «LANDAZURY IMPORTACIONES» | ···7506 | BOGOTA · BOGOTA, CALI, CUCUTA | name+phone | 13 |
| 580,361 | 3 | 580361 «Drupow Prime» · 614533 «Drupow Prime» · 806227 «Drupow Partners» | ···1648 | COTA | name+phone | 12 |
| 303,527 | 3 | 303527 «null» · 303542 «null» · 303554 «null» | ···6021 | MEDELLIN | phone | 9 |
| 35,040 | 2 | 35040 «DTS IMPORTADORES» · 298547 «DTS IMPORTADORES» | ···9139 | BOGOTA | name+phone | 412 |
| 42,478 | 2 | 42478 «TV MARKET ONLINE» · 72962 «Tu San Victorino» | ···4201 | BOGOTA | phone | 339 |
| 5,935 | 2 | 5935 «» · 109032 «GGP» | ···5244 | BOGOTA | phone | 278 |
| 47 | 2 | 47 «ADMA» · 22786 «ADMA» | ···4771 · ···5231 | BOGOTA, CALI, LOS PATIOS, MEDELLIN · CAL | name | 141 |
| 4,454 | 2 | 4454 «BCOMPANY» · 301051 «MottaStore» | ···4161 | BOGOTA | phone | 134 |
| 38,537 | 2 | 38537 «Bogoclock» · 177132 «BOGOCLOCK» | ···2822 | BOGOTA | name+phone | 124 |
| 245,830 | 2 | 245830 «IPBK MOTORS» · 245925 «IPBK_MOTORS» | ···3186 | BOGOTA | name+phone | 103 |
| 72,363 | 2 | 72363 «2024Store» · 147584 «Mds Store» | ···8754 | CUCUTA | phone | 83 |
| 151,037 | 2 | 151037 «JEASENSE» · 740986 «JEASENSE» | ···4177 | BOGOTA, PEREIRA · PEREIRA | name | 72 |
| 121,731 | 2 | 121731 «TecnoGar» · 166172 «TecnoGar» | ···6868 | BOGOTA, GIRON | name+phone | 67 |

### 3.2 Lo que solo junta el criterio amplio (mismo nombre sin ciudad ni persona en común): 45 grupos

| grupo amplio | cuentas | cuentas «tienda» [ciudad] |
|---|---:|---:|
| 73,965 | 4 | 73965 «Tienda Auge» [CALI] · 106766 «Auge Tienda» [CALI] · 358873 «Moda Viva» [MEDELLIN] · 496158 «Moda Viva» [CALI] |
| 12,685 | 3 | 12685 «Productos naturales Onli» [BARBOSA] · 50965 «DAC» [BOGOTA] · 642073 «Inversiones DAC» [BARBOSA] |
| 16,763 | 3 | 16763 «La Bodega» [BOGOTA] · 148835 «Bodega virtual medellin» [BELLO] · 151971 «Bodega Bogota» [BOGOTA] |
| 157,609 | 3 | 157609 «A UN SOLO CLICK» [CUCUTA] · 176071 «EN UN SOLO CLICK» [BOGOTA, BUCARAMANGA,] · 286651 «A UN SOLO CLICK» [BOGOTA] |
| 161,334 | 3 | 161334 «ECOM SHOPS» [] · 264143 «Ecom+» [MEDELLIN] · 518646 «Importaciones Ecom Shop» [VILLAVICENCIO] |
| 305,164 | 3 | 305164 «VITALCOM» [] · 405636 «VITALCOM» [BOGOTA, CALI, MEDELL] · 417894 «VITALCOM» [] |
| 373,492 | 3 | 373492 «Shopping Online Colombia» [BOGOTA] · 647503 «shopping» [PEREIRA] · 728106 «Shopping.co» [BOGOTA] |
| 441,247 | 3 | 441247 «CONTAINER IMPORTACIONES » [] · 452698 «Container importaciones» [CUCUTA] · 564146 «THE CONTAINER» [] |
| 792,460 | 3 | 792460 «GLOBAL STORE» [] · 878637 «GLOBAL COMPANY IMPORTACI» [BOGOTA, MANIZALES] · 941692 «IMPORTADORA GLOBAL» [] |
| 20,270 | 2 | 20270 «nova» [] · 943455 «NOVA» [] |
| 23,739 | 2 | 23739 «CEREZA» [BOGOTA, MEDELLIN] · 103763 «cereza» [CUCUTA] |
| 29,756 | 2 | 29756 «DISTRIBUCIONES MAYORISTA» [BUGA, CALI, PALMIRA,] · 104214 «MAYORISTAS» [YUMBO] |
| 33,177 | 2 | 33177 «Tienda Moda» [LA ESTRELLA, MEDELLI] · 86288 «Colombia moda Online» [BOGOTA] |
| 37,980 | 2 | 37980 «Luxus Importaciones» [] · 223374 «Luxus Store» [BOGOTA] |
| 39,743 | 2 | 39743 «Partner Shop» [CALI] · 345583 «Partner Shop» [] |

## 4. Clústeres de `cv2.3` con varias cuentas del mismo grupo

| n_suppliers | clústeres | candidatos | teléfono/URL: con cuentas del mismo grupo | … candidatos | … pasan de > 2 a ≤ 2 | estricto: con cuentas del mismo grupo | … candidatos | … pasan de > 2 a ≤ 2 | amplio: con cuentas del mismo grupo | … candidatos | … pasan de > 2 a ≤ 2 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 2 | 1,954 | 437 | 60 | 31 | 0 | 74 | 40 | 0 | 75 | 41 | 0 |
| 3 | 452 | 0 | 18 | 0 | 18 | 22 | 0 | 22 | 22 | 0 | 22 |
| 4 | 131 | 0 | 4 | 0 | 0 | 4 | 0 | 0 | 4 | 0 | 0 |
| 5 | 43 | 0 | 2 | 0 | 0 | 2 | 0 | 0 | 2 | 0 | 0 |
| 6 | 18 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| > 6 | 10 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |

`n_suppliers` = el guardado en el build; las cuentas se leen hoy de los listados activos del clúster. En la fila `n_suppliers` = 2, «con cuentas del mismo grupo» = clústeres de 2 proveedores que en realidad son **uno**; «… candidatos» = de ellos, candidatos a ganador del build.

Ejemplos (estricto, candidatos con 2 proveedores que son una sola identidad):

| cluster_id | rank | cuentas |
|---|---:|---:|
| 201,386 | 15,298 | 47 «ADMA» · 22786 «ADMA» |
| 202,454 | 14,452 | 5381 «BELLEZA PRO» · 121975 «BELLEZA PRO» |
| 203,611 | 16,654 | 37384 «MC» · 214703 «MC - HOGAR» |
| 203,705 | 15,082 | 185960 «Linda Joyas» · 198583 «Lindas Joyas» |
| 203,746 | 16,408 | 185960 «Linda Joyas» · 198583 «Lindas Joyas» |
| 205,334 | 16,824 | 95718 «DISTRIBUCIONES ROMAN S.A.S» · 178340 «Distribuciones Román» |
| 207,012 | 15,614 | 184231 «ALUCASA» · 220482 «ALUCASA» |
| 208,550 | 14,242 | 266924 «AGROSTOCK GROUP SAS» · 589952 «Agrostock Group» |
| 208,604 | 14,371 | 94883 «Le tengo» · 531826 «Le tengo» |
| 208,858 | 14,151 | 42478 «TV MARKET ONLINE» · 72962 «Tu San Victorino» |
| 209,089 | 13,822 | 350805 «Alma Verde Naturals» · 355798 «Distribuidora Alma Verde N» |
| 209,288 | 15,135 | 205052 «LIFE & NATURA» · 281764 «Nutravida» |
| 209,688 | 13,952 | 320651 «Sex Love Potion» · 472000 «Natural One World» |
| 209,741 | 16,310 | 205052 «LIFE & NATURA» · 281764 «Nutravida» |
| 209,751 | 13,951 | 322336 «Andreina Briceño» · 472000 «Natural One World» |
| 210,430 | 13,646 | 302619 «Alimentos Nutricionales Na» · 348116 «Alimentos Nutricionales Na» |
| 210,680 | 16,339 | 92193 «Orux Colombia» · 231393 «ORUX - Joyeria Oro 18k lam» |
| 211,055 | 16,499 | 289273 «Distribuidora Suple UP» · 350805 «Alma Verde Naturals» |
| 211,508 | 13,834 | 205052 «LIFE & NATURA» · 346940 «Distribuidora Explora Tu V» |
| 212,135 | 14,436 | 281694 «LIFE & NATURA» · 346940 «Distribuidora Explora Tu V» |

## 5. Pares etiquetados cuyos dos lados son la misma identidad

| cola | pares | misma identidad (estricto) | … de ellos positivos | positivos | misma identidad (amplio) | misma identidad (teléfono/URL) |
|---|---:|---:|---:|---:|---:|---:|
| (todas) | 600 | 16 | 10 | 95 | 16 | 14 |
| candidate_pairs:gray | 250 | 1 | 0 | 28 | 1 | 1 |
| candidate_pairs:random | 100 | 0 | 0 | 3 | 0 | 0 |
| clusters_v2:intra | 62 | 12 | 10 | 35 | 12 | 10 |
| pair_decisions:winner_neighbor | 188 | 3 | 0 | 29 | 3 | 3 |

Casos de H-212: 348116/302619 sí; 205052/281694 sí; 5076/167740 sí; 245830/245925 sí; 355798/350805 sí (estricto).
