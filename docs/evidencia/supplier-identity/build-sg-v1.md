# Identidad de proveedor `sg-v1` — informe de `build_supplier_groups`

- Generado: 2026-09-25 09:59 (hora local) · BD `mse_dev` · 4,805 cuentas en `suppliers` al leer · agrupación en 0.1 s
- Comando: `py manage.py build_supplier_groups --version sg-v1 --impact-build cv2.3`
- Reglas: `services/supplier_identity.GROUPINGS['sg-v1']` = `{"version": "sg-v1", "link_phone": true, "link_url": true, "link_name": "strong", "max_phone_share": 4, "max_url_share": 4, "max_name_share": 4, "max_person_share": 10}`
- Teléfonos enmascarados (4 últimos dígitos). Listados activos = `products` activos de tipo PRODUCT de la cuenta, hoy.

## 1. Cobertura de las señales

| señal | cuentas con dato | % |
|---|---:|---:|
| teléfono válido | 2,715 | 56.5 % |
| URL de tienda útil (sin excluidas) | 249 | 5.2 % |
| nombre de tienda útil | 3,304 | 68.8 % |
| … distintivo (no una sola palabra genérica) | 3,262 | 67.9 % |
| ciudad | 3,020 | 62.9 % |
| persona de contacto | 4,750 | 98.9 % |
| … no genérica (no nombre de pila común ni > 10 cuentas) | 2,645 | 55.0 % |
| **total de cuentas** | 4,805 | 100 % |

## 2. Claves compartidas, hubs y exclusiones

| clave | valores compartidos por ≥ 2 cuentas | cuentas implicadas | máx. cuentas por valor |
|---|---:|---:|---:|
| teléfono | 90 | 192 | 4 |
| URL | 2 | 4 | 2 |
| nombre de tienda | 98 | 206 | 3 |

- Hubs de teléfono (> 4 cuentas, no enlazan): ninguno
- Hubs de URL (> 4 cuentas, no enlazan): ninguno
- Hubs de nombre (> 4 cuentas, no enlazan): ninguno
- URLs descartadas antes de enlazar: `app.dropi.co` 67; `(sin dominio / inválida)` 16; `app.seventyblock.com` 1; `app.vendeovende.com` 1 (los enlaces de registro de afiliado apuntan a la propia cuenta, no a una tienda).
- Enlaces por nombre bloqueados: 3 con la misma persona pero de nombre genérico y sin ciudad en común con nombre distintivo; 5 con ciudad en común pero nombre de tienda de una sola palabra genérica.
- No se usan como señal: bodegas compartidas (`warehouse_product`), categoría, plan, logo.

## 3. Grupos resultantes

| cuentas | identidades | grupos con ≥ 2 cuentas | cuentas en esos grupos | cuentas sobrantes | % sobrantes | tamaños (cuentas: grupos) |
|---:|---:|---:|---:|---:|---:|---:|
| 4,805 | 4,678 | 109 | 236 | 127 | 2.6 % | 2: 95, 3: 11, 4: 2, 5: 1 |

Enlaces por tipo (pares de cuentas enlazados): phone 117, url 2, name_person 19, name_city 34

## 4. Distribución por `reason` (una fila por cuenta)

| reason | qué significa | cuentas | % de las cuentas agrupadas |
|---|---|---:|---:|
| `phone` | mismo teléfono | 192 | 81.4 % |
| `url` | misma URL de tienda | 0 | 0.0 % |
| `name_person` | mismo nombre de tienda + persona | 17 | 7.2 % |
| `name_city` | mismo nombre de tienda + ciudad | 27 | 11.4 % |
| `self` | cuenta sola | 4,569 | — |

`reason` de una cuenta = su enlace más fuerte con otra del grupo (teléfono > URL > nombre + persona > nombre + ciudad). Grupos con ≥ 2 cuentas según el enlace más débil que contienen: phone 61, url 2, name_person 15, name_city 31.

## 5. Los 20 grupos mayores (por cuentas y listados activos)

| group_id | cuentas | cuentas «tienda» | reasons | teléfonos | ciudades | listados activos |
|---|---:|---:|---:|---:|---:|---:|
| 205052 | 5 | 205052 «LIFE & NATURA» · 281694 «LIFE & NATURA» · 281764 «Nutravida» · 346800 «Distribuidora explora tu v» · 346940 «Distribuidora Explora Tu V» | phone+name_city | ···3796 · ···6362 | BOGOTA | 279 |
| 320651 | 4 | 320651 «Sex Love Potion» · 322336 «Andreina Briceño» · 472000 «Natural One World» · 548225 «Rossy cosmetics» | phone | ···0259 | BOGOTA | 113 |
| 4203 | 4 | 4203 «» · 33977 «» · 434826 «Importadora de Belleza» · 442804 «IMPORTADORA DE BELLEZA» | phone | ···6710 | BARRANQUILLA, BOGOTA, ME · MEDELLIN | 57 |
| 3598 | 3 | 3598 «Compras de Verdad» · 10929 «» · 88099 «IMPORTADORA A&N» | phone | ···2574 | BOGOTA | 207 |
| 5076 | 3 | 5076 «GRAVIFLY» · 167740 «GRAVIFLY» · 207761 «GRAVIFLY» | phone | ···5388 | LA UNION | 182 |
| 23987 | 3 | 23987 «PERFUMERIA MAYORISTA» · 513124 «Perfumeria Mayorista» · 608117 «Perfumeria Mayorista» | phone+name_city | ···1178 · ···3779 | BOGOTA · BOGOTA, CALI | 180 |
| 289273 | 3 | 289273 «Distribuidora Suple UP» · 350805 «Alma Verde Naturals» · 355798 «Distribuidora Alma Verde N» | phone | ···2263 | VILLAVICENCIO | 171 |
| 54262 | 3 | 54262 «Stockeado Andrey Business» · 64834 «Stockeado + Andrey Busines» · 155501 «Fabricalzado» | phone | ···1381 | BOGOTA, BUCARAMANGA, FLO · BOGOTA, FLORIDABL | 111 |
| 39510 | 3 | 39510 «DTech Tecnologia» · 64425 «Tu Click» · 97015 «DTech Tecnologia» | phone+name_city | ···0451 · ···4138 | BOGOTA | 59 |
| 5381 | 3 | 5381 «BELLEZA PRO» · 121975 «BELLEZA PRO» · 264884 «Asiati» | phone | ···2221 | BARRANQUILLA, BOGOTA, LA · BARRANQUILLA, BOG | 55 |
| 73965 | 3 | 73965 «Tienda Auge» · 106766 «Auge Tienda» · 496158 «Moda Viva» | phone+name_city | ···6515 · ···9171 | CALI | 36 |
| 10777 | 3 | 10777 «Sokany Bogota» · 268586 «SOKANY» · 373538 «Sokany» | name_person+name_city | ···1472 · ···3336 · ···9117 | BOGOTA | 19 |
| 580361 | 3 | 580361 «Drupow Prime» · 614533 «Drupow Prime» · 806227 «Drupow Partners» | phone+name_person | ···1648 | COTA | 15 |
| 303527 | 3 | 303527 «null» · 303542 «null» · 303554 «null» | phone | ···6021 | MEDELLIN | 11 |
| 35040 | 2 | 35040 «DTS IMPORTADORES» · 298547 «DTS IMPORTADORES» | phone | ···9139 | BOGOTA | 465 |
| 42478 | 2 | 42478 «TV MARKET ONLINE» · 72962 «Tu San Victorino» | phone | ···4201 | BOGOTA | 409 |
| 5935 | 2 | 5935 «» · 109032 «GGP» | phone | ···5244 | BOGOTA | 330 |
| 47 | 2 | 47 «ADMA» · 22786 «ADMA» | name_person | ···4771 · ···5231 | BOGOTA, CALI, LOS PATIOS · CALI | 182 |
| 4454 | 2 | 4454 «BCOMPANY» · 301051 «MottaStore» | phone | ···4161 | BOGOTA | 156 |
| 38537 | 2 | 38537 «Bogoclock» · 177132 «BOGOCLOCK» | phone | ···2822 | BOGOTA | 154 |

## 6. Escritura en `supplier_groups`

| filas nuevas | cambiadas | sin cambios | borradas |
|---:|---:|---:|---:|
| 54 | 2 | 4,749 | 0 |

## 7. Efecto sobre el build `cv2.3` (listados activos de hoy)

| n_suppliers guardado | clústeres | candidatos | con cuentas de una misma identidad | … candidatos | pasan de > 2 cuentas a ≤ 2 identidades | quedan en 1 identidad |
|---|---:|---:|---:|---:|---:|---:|
| 1 | 18,828 | 16,524 | 0 | 0 | 0 | 0 |
| 2 | 1,954 | 437 | 74 | 40 | 0 | 74 |
| 3 | 452 | 0 | 22 | 0 | 22 | 2 |
| 4 | 131 | 0 | 4 | 0 | 0 | 0 |
| 5 | 43 | 0 | 2 | 0 | 0 | 0 |
| 6 | 18 | 0 | 0 | 0 | 0 | 0 |
| > 6 | 10 | 0 | 0 | 0 | 0 | 0 |

`n_suppliers` guardado = cuentas del build (anterior a la identidad); las cuentas se recuentan con los listados activos de hoy. En la fila 2, «con cuentas de una misma identidad» = clústeres de 2 proveedores que son **uno**.

| cluster_id | cuentas (una identidad) |
|---|---:|
| 201386 | 47 «ADMA» · 22786 «ADMA» |
| 202454 | 5381 «BELLEZA PRO» · 121975 «BELLEZA PRO» |
| 203611 | 37384 «MC» · 214703 «MC - HOGAR» |
| 203705 | 185960 «Linda Joyas» · 198583 «Lindas Joyas» |
| 203746 | 185960 «Linda Joyas» · 198583 «Lindas Joyas» |
| 205334 | 95718 «DISTRIBUCIONES ROMAN S.A» · 178340 «Distribuciones Román» |
| 207012 | 184231 «ALUCASA» · 220482 «ALUCASA» |
| 208550 | 266924 «AGROSTOCK GROUP SAS» · 589952 «Agrostock Group» |
| 208604 | 94883 «Le tengo» · 531826 «Le tengo» |
| 208858 | 42478 «TV MARKET ONLINE» · 72962 «Tu San Victorino» |
| 209089 | 350805 «Alma Verde Naturals» · 355798 «Distribuidora Alma Verde» |
| 209288 | 205052 «LIFE & NATURA» · 281764 «Nutravida» |
| 209688 | 320651 «Sex Love Potion» · 472000 «Natural One World» |
| 209741 | 205052 «LIFE & NATURA» · 281764 «Nutravida» |
| 209751 | 322336 «Andreina Briceño» · 472000 «Natural One World» |
