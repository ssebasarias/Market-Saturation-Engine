# Identidad de proveedor `sg-v2` — informe de `build_supplier_groups`

- Generado: 2026-09-27 23:16 (hora local) · BD `mse_dev` · 7,736 cuentas en `suppliers` al leer · agrupación en 21.1 s (evidencia de catálogo: 7,141 parejas de cuentas con una foto o un archivo en común, 14.2 s)
- Comando: `py manage.py build_supplier_groups --version sg-v2 --dry-run --compare-version sg-v1 --impact-build cv2.7` (**dry-run**: no escribe)
- Reglas: `services/supplier_identity.GROUPINGS['sg-v2']` = `{"version": "sg-v2", "link_phone": true, "link_url": true, "link_name": "strong", "max_phone_share": 4, "max_url_share": 4, "max_name_share": 4, "max_person_share": 10, "link_co_upload": 3, "co_upload_window_s": 600, "max_photo_share": 10, "min_title_similarity": 0.7, "link_name_catalog": true}`
- Teléfonos enmascarados (4 últimos dígitos). Listados activos = `products` activos de tipo PRODUCT de la cuenta, hoy.

## 1. Cobertura de las señales

| señal | cuentas con dato | % |
|---|---:|---:|
| teléfono válido | 2,715 | 35.1 % |
| URL de tienda útil (sin excluidas) | 249 | 3.2 % |
| nombre de tienda útil | 4,825 | 62.4 % |
| … distintivo (no una sola palabra genérica) | 4,770 | 61.7 % |
| ciudad | 3,020 | 39.0 % |
| persona de contacto | 7,640 | 98.8 % |
| … no genérica (no nombre de pila común ni > 10 cuentas) | 3,944 | 51.0 % |
| **total de cuentas** | 7,736 | 100 % |

## 2. Claves compartidas, hubs y exclusiones

| clave | valores compartidos por ≥ 2 cuentas | cuentas implicadas | máx. cuentas por valor |
|---|---:|---:|---:|
| teléfono | 90 | 192 | 4 |
| URL | 2 | 4 | 2 |
| nombre de tienda | 163 | 350 | 5 |

- Hubs de teléfono (> 4 cuentas, no enlazan): ninguno
- Hubs de URL (> 4 cuentas, no enlazan): ninguno
- Hubs de nombre (> 4 cuentas, no enlazan): `nova` (5)
- URLs descartadas antes de enlazar: `app.dropi.co` 67; `(sin dominio / inválida)` 16; `app.seventyblock.com` 1; `app.vendeovende.com` 1 (los enlaces de registro de afiliado apuntan a la propia cuenta, no a una tienda).
- Enlaces por nombre bloqueados: 8 con la misma persona pero de nombre genérico y sin ciudad en común con nombre distintivo; 5 con ciudad en común pero nombre de tienda de una sola palabra genérica.
- No se usan como señal: bodegas compartidas (`warehouse_product`), categoría, plan, logo.

## 3. Grupos resultantes

| cuentas | identidades | grupos con ≥ 2 cuentas | cuentas en esos grupos | cuentas sobrantes | % sobrantes | tamaños (cuentas: grupos) |
|---:|---:|---:|---:|---:|---:|---:|
| 7,736 | 7,532 | 165 | 369 | 204 | 2.6 % | 2: 138, 3: 16, 4: 10, 5: 1 |

Enlaces por tipo (pares de cuentas enlazados): phone 117, url 2, name_person 24, name_city 35, co_upload 89, name_catalog 78

## 4. Distribución por `reason` (una fila por cuenta)

| reason | qué significa | cuentas | % de las cuentas agrupadas |
|---|---|---:|---:|
| `phone` | mismo teléfono | 192 | 52.0 % |
| `url` | misma URL de tienda | 0 | 0.0 % |
| `name_person` | mismo nombre de tienda + persona | 28 | 7.6 % |
| `name_city` | mismo nombre de tienda + ciudad | 27 | 7.3 % |
| `co_upload` | productos subidos a la vez con la misma foto o archivo (sg-v2) | 80 | 21.7 % |
| `name_catalog` | nombre común (tienda o persona) + catálogo en común (sg-v2) | 42 | 11.4 % |
| `self` | cuenta sola | 7,367 | — |

`reason` de una cuenta = su enlace más fuerte con otra del grupo (teléfono > URL > nombre + persona > nombre + ciudad). Grupos con ≥ 2 cuentas según el enlace más débil que contienen: phone 52, url 2, name_person 10, name_city 7, co_upload 34, name_catalog 60.

## 5. Los 25 grupos mayores (por cuentas y listados activos)

| group_id | cuentas | cuentas «tienda» | reasons | teléfonos | ciudades | listados activos |
|---|---:|---:|---:|---:|---:|---:|
| 205052 | 5 | 205052 «LIFE & NATURA» · 281694 «LIFE & NATURA» · 281764 «Nutravida» · 346800 «Distribuidora explora tu v» · 346940 «Distribuidora Explora Tu V» | phone+name_city | ···3796 · ···6362 | BOGOTA | 1,057 |
| 85343 | 4 | 85343 «Geeka Market» · 216010 «Hornet Shop» · 537179 «Igniz Technology» · 553114 «» | co_upload | ···2576 · ···3457 · ···4563 | BOGOTA | 1,308 |
| 3598 | 4 | 3598 «Compras de Verdad» · 10929 «» · 48587 «Importadora Internacional » · 88099 «IMPORTADORA A&N» | phone+co_upload | ···2574 · ···7880 | BOGOTA | 1,268 |
| 75 | 4 | 75 «TIENDAS TOP» · 157733 «MAEVA SHOP» · 174332 «PERLAZA SHOP» · 269883 «Discomercial» | co_upload | ···2615 · ···3674 · ···6978 · ···7051 | CALI | 976 |
| 23987 | 4 | 23987 «PERFUMERIA MAYORISTA» · 513124 «Perfumeria Mayorista» · 537023 «Perfumeria Imperio» · 608117 «Perfumeria Mayorista» | phone+name_city+name_catalog | ···1178 · ···3779 · ···6913 | BOGOTA · BOGOTA, CALI | 846 |
| 289273 | 4 | 289273 «Distribuidora Suple UP» · 333058 «Distribuidora Suple UP» · 350805 «Alma Verde Naturals» · 355798 «Distribuidora Alma Verde N» | phone+name_person | ···2263 | VILLAVICENCIO | 699 |
| 33672 | 4 | 33672 «» · 52203 «» · 221445 «Hecho con amor» · 249352 «» | phone+co_upload+name_catalog | ···4462 · ···9319 | BOGOTA | 450 |
| 320651 | 4 | 320651 «Sex Love Potion» · 322336 «Andreina Briceño» · 472000 «Natural One World» · 548225 «Rossy cosmetics» | phone | ···0259 | BOGOTA | 441 |
| 24933 | 4 | 24933 «DEMIN» · 29544 «Eveluc Store» · 32477 «STEVEN STORE» · 280688 «» | co_upload | ···0243 · ···3941 · ···6587 | BOGOTA | 293 |
| 4203 | 4 | 4203 «» · 33977 «» · 434826 «Importadora de Belleza» · 442804 «IMPORTADORA DE BELLEZA» | phone | ···6710 | BARRANQUILLA, BOGOTA, ME · MEDELLIN | 253 |
| 34338 | 4 | 34338 «» · 34424 «Teleproductos Bogotá» · 74030 «BERTHA OCAMPO» · 74094 «Teleproductos Bogotá» | co_upload | ···3638 · ···5861 · ···6528 | BOGOTA | 212 |
| 5935 | 3 | 5935 «» · 109032 «GGP» · 333643 «Boost Drop» | phone+co_upload | ···5244 · ···6295 | BOGOTA | 1,665 |
| 39512 | 3 | 39512 «De Compras» · 78620 «Colombia Hogar» · 125258 «Shop Colombia» | co_upload | ···5775 · ···8574 · ···9192 | BOGOTA | 1,027 |
| 5076 | 3 | 5076 «GRAVIFLY» · 167740 «GRAVIFLY» · 207761 «GRAVIFLY» | phone | ···5388 | LA UNION | 839 |
| 54262 | 3 | 54262 «Stockeado Andrey Business» · 64834 «Stockeado + Andrey Busines» · 155501 «Fabricalzado» | phone | ···1381 | BOGOTA, BUCARAMANGA, FLO · BOGOTA, FLORIDABL | 510 |
| 121731 | 3 | 121731 «TecnoGar» · 166172 «TecnoGar» · 449814 «Innovatec» | phone+co_upload | ···3951 · ···6868 | BOGOTA, GIRON | 489 |
| 36055 | 3 | 36055 «» · 51913 «Fayevaonline@gmail.com» · 151319 «» | phone+co_upload | ···0789 · ···7913 | BOGOTA | 299 |
| 5381 | 3 | 5381 «BELLEZA PRO» · 121975 «BELLEZA PRO» · 264884 «Asiati» | phone | ···2221 | BARRANQUILLA, BOGOTA, LA · BARRANQUILLA, BOG | 251 |
| 839 | 3 | 839 «CALISHOP» · 27771 «tienda la herramienta» · 62086 «XPACEFY» | co_upload | ···0056 · ···1296 · ···3773 | CALI | 238 |
| 39510 | 3 | 39510 «DTech Tecnologia» · 64425 «Tu Click» · 97015 «DTech Tecnologia» | phone+name_city | ···0451 · ···4138 | BOGOTA | 220 |
| 216262 | 3 | 216262 «SEENCOM FITOVIT» · 288741 «bodega fitovit App fácil» · 639381 «» | phone+co_upload | ···5281 | ARMENIA (Q) | 191 |
| 73965 | 3 | 73965 «Tienda Auge» · 106766 «Auge Tienda» · 496158 «Moda Viva» | phone+name_city | ···6515 · ···9171 | CALI | 118 |
| 30427 | 3 | 30427 «GHORA MASTER» · 138738 «GHORA MASTER» · 147789 «GHORA MASTER» | name_city+name_catalog | ···2098 · ···6938 | BOGOTA, MEDELLIN | 95 |
| 10777 | 3 | 10777 «Sokany Bogota» · 268586 «SOKANY» · 373538 «Sokany» | name_person+name_city | ···1472 · ···3336 · ···9117 | BOGOTA | 73 |
| 579070 | 3 | 579070 «Nature Market» · 641228 «» · 891839 «» | name_catalog | ···1410 | ARMENIA (Q) | 72 |

## 5b. Evidencia de catálogo (sg-v2)

| parejas de cuentas con foto o archivo en común | … con ≥ 1 foto exacta en común | … con ≥ 1 listado idéntico (foto + precio + título) | … con ≥ 1 co-subida | … con ≥ 2 | … con ≥ 3 (enlace `co_upload`) |
|---:|---:|---:|---:|---:|---:|
| 7,141 | 7,134 | 359 | 166 | 110 | 89 |

Co-subida = mismo pHash exacto (de un pHash de ≤ 10 cuentas) o mismo archivo original de nombre no genérico, con las primeras subidas de las galerías a ≤ 600 s; cada cifra cuenta productos del lado con menos. Enlaces por catálogo: `co_upload` 89, `name_catalog` 78.

| cuenta A | cuenta B | enlace | nombre común | fotos en común | listados idénticos | co-subidas | mediana Δt co-subida (s) |
|---|---|---|---|---:|---:|---:|---:|
| 43728 «impor house» | 144205 «Oh Homie» | `co_upload` |  | 521 | 396 | 373 | 27 |
| 37945 «MejorOnline» | 796149 «» | `co_upload` |  | 285 | 218 | 304 | 250 |
| 73779 «A Tu Mano Bodega» | 215864 «Multinicho Store» | `co_upload` |  | 492 | 444 | 296 | 30 |
| 39512 «De Compras» | 78620 «Colombia Hogar» | `co_upload` |  | 190 | 168 | 148 | 50 |
| 78620 «Colombia Hogar» | 125258 «Shop Colombia» | `co_upload` |  | 174 | 153 | 120 | 57 |
| 39512 «De Compras» | 125258 «Shop Colombia» | `co_upload` |  | 177 | 153 | 104 | 56 |
| 245830 «IPBK MOTORS» | 245925 «IPBK_MOTORS» | `co_upload` |  | 105 | 91 | 104 | 5 |
| 216010 «Hornet Shop» | 553114 «» | `co_upload` |  | 126 | 119 | 92 | 20 |
| 35040 «DTS IMPORTADORES» | 298547 «DTS IMPORTADORES» | `co_upload` |  | 94 | 52 | 85 | 2 |
| 85343 «Geeka Market» | 537179 «Igniz Technology» | `co_upload` |  | 168 | 164 | 81 | 17 |
| 179249 «» | 308761 «CLICKSTORE» | `co_upload` |  | 491 | 422 | 72 | 77 |
| 38537 «Bogoclock» | 177132 «BOGOCLOCK» | `co_upload` |  | 92 | 68 | 61 | 260 |
| 281694 «LIFE & NATURA» | 281764 «Nutravida» | `co_upload` |  | 96 | 18 | 55 | 9 |
| 39300 «1986Hits» | 143599 «» | `co_upload` |  | 66 | 29 | 50 | 286 |
| 166172 «TecnoGar» | 449814 «Innovatec» | `co_upload` |  | 49 | 41 | 43 | 117 |
| 205052 «LIFE & NATURA» | 281694 «LIFE & NATURA» | `co_upload` |  | 90 | 26 | 43 | 31 |
| 205052 «LIFE & NATURA» | 281764 «Nutravida» | `co_upload` |  | 107 | 19 | 36 | 22 |
| 184231 «ALUCASA» | 220482 «ALUCASA» | `co_upload` |  | 51 | 13 | 34 | 136 |
| 85343 «Geeka Market» | 216010 «Hornet Shop» | `co_upload` |  | 117 | 108 | 32 | 24 |
| 85343 «Geeka Market» | 553114 «» | `co_upload` |  | 116 | 105 | 32 | 33 |
| 121731 «TecnoGar» | 166172 «TecnoGar» | `co_upload` |  | 33 | 16 | 32 | 43 |
| 95718 «DISTRIBUCIONES ROMAN S» | 178340 «Distribuciones Román» | `co_upload` |  | 49 | 25 | 30 | 137 |
| 3598 «Compras de Verdad» | 10929 «» | `co_upload` |  | 42 | 22 | 29 | 33 |
| 13704 «TIENDA OSHOP» | 38930 «Tienda Setatronix» | `co_upload` |  | 43 | 13 | 29 | 23 |
| 10929 «» | 88099 «IMPORTADORA A&N» | `co_upload` |  | 46 | 8 | 27 | 255 |
| 5935 «» | 109032 «GGP» | `co_upload` |  | 92 | 66 | 26 | 216 |
| 109032 «GGP» | 333643 «Boost Drop» | `co_upload` |  | 87 | 71 | 26 | 94 |
| 3598 «Compras de Verdad» | 48587 «Importadora Internacio» | `co_upload` |  | 34 | 9 | 25 | 222 |
| 289273 «Distribuidora Suple UP» | 350805 «Alma Verde Naturals» | `co_upload` |  | 66 | 39 | 24 | 315 |
| 48587 «Importadora Internacio» | 88099 «IMPORTADORA A&N» | `co_upload` |  | 27 | 11 | 19 | 9 |
| 121731 «TecnoGar» | 449814 «Innovatec» | `co_upload` |  | 23 | 15 | 19 | 178 |
| 3598 «Compras de Verdad» | 88099 «IMPORTADORA A&N» | `co_upload` |  | 27 | 5 | 15 | 239 |
| 33580 «On.L1ne» | 112177 «» | `co_upload` |  | 27 | 13 | 15 | 292 |
| 157733 «MAEVA SHOP» | 174332 «PERLAZA SHOP» | `co_upload` |  | 39 | 28 | 14 | 68 |
| 537179 «Igniz Technology» | 553114 «» | `co_upload` |  | 118 | 109 | 14 | 5 |
| 10929 «» | 48587 «Importadora Internacio» | `co_upload` |  | 31 | 3 | 13 | 390 |
| 28373 «Ventas Margarita» | 553764 «Ventas JP» | `co_upload` |  | 56 | 18 | 13 | 267 |
| 34004 «» | 394103 «» | `co_upload` |  | 57 | 6 | 13 | 84 |
| 288741 «bodega fitovit App fác» | 639381 «» | `co_upload` |  | 24 | 16 | 13 | 52 |
| 350805 «Alma Verde Naturals» | 355798 «Distribuidora Alma Ver» | `co_upload` |  | 90 | 12 | 13 | 250 |
| 5935 «» | 333643 «Boost Drop» | `co_upload` |  | 108 | 77 | 12 | 111 |
| 33672 «» | 221445 «Hecho con amor» | `co_upload` |  | 22 | 15 | 12 | 502 |
| 174332 «PERLAZA SHOP» | 269883 «Discomercial» | `co_upload` |  | 31 | 23 | 12 | 132 |
| 5076 «GRAVIFLY» | 207761 «GRAVIFLY» | `co_upload` |  | 63 | 1 | 11 | 315 |
| 12108 «Alanashop» | 44131 «GAMUSHOP» | `co_upload` |  | 0 | 0 | 11 | 141 |
| 74030 «BERTHA OCAMPO» | 74094 «Teleproductos Bogotá» | `co_upload` |  | 9 | 6 | 9 | 115 |
| 216010 «Hornet Shop» | 537179 «Igniz Technology» | `co_upload` |  | 124 | 116 | 9 | 6 |
| 322336 «Andreina Briceño» | 472000 «Natural One World» | `co_upload` |  | 48 | 43 | 9 | 143 |
| 600636 «ariastore» | 804772 «YULSTORE» | `co_upload` |  | 12 | 5 | 9 | 169 |
| 29544 «Eveluc Store» | 32477 «STEVEN STORE» | `co_upload` |  | 15 | 1 | 8 | 3 |
| 290771 «Cero Tabú Sexshop» | 859966 «DeseOculto» | `co_upload` |  | 149 | 93 | 8 | 248 |
| 13615 «Emdel Colombia Mayoris» | 13657 «Tus Machetes Online» | `co_upload` |  | 49 | 14 | 7 | 187 |
| 34338 «» | 74094 «Teleproductos Bogotá» | `co_upload` |  | 7 | 4 | 7 | 224 |
| 157733 «MAEVA SHOP» | 269883 «Discomercial» | `co_upload` |  | 33 | 24 | 7 | 129 |
| 320651 «Sex Love Potion» | 472000 «Natural One World» | `co_upload` |  | 56 | 45 | 7 | 204 |
| 346800 «Distribuidora explora » | 346940 «Distribuidora Explora » | `co_upload` |  | 36 | 2 | 7 | 61 |
| 92800 «» | 204867 «SHOPLIC MARKET» | `co_upload` |  | 37 | 20 | 6 | 192 |
| 302619 «Alimentos Nutricionale» | 348116 «Alimentos Nutricionale» | `co_upload` |  | 23 | 18 | 6 | 58 |
| 775799 «Nexion tech» | 797942 «NEOTEC TECH» | `co_upload` |  | 12 | 8 | 6 | 4 |
| 75 «TIENDAS TOP» | 157733 «MAEVA SHOP» | `co_upload` |  | 34 | 16 | 5 | 99 |
| 75 «TIENDAS TOP» | 174332 «PERLAZA SHOP» | `co_upload` |  | 33 | 21 | 5 | 16 |
| 839 «CALISHOP» | 62086 «XPACEFY» | `co_upload` |  | 7 | 3 | 5 | 180 |
| 5076 «GRAVIFLY» | 167740 «GRAVIFLY» | `co_upload` |  | 26 | 4 | 5 | 338 |
| 6606 «Quality Tienda» | 677046 «» | `co_upload` |  | 55 | 26 | 5 | 171 |
| 24933 «DEMIN» | 29544 «Eveluc Store» | `co_upload` |  | 7 | 0 | 5 | 1 |
| 27771 «tienda la herramienta» | 62086 «XPACEFY» | `co_upload` |  | 6 | 3 | 5 | 269 |
| 36055 «» | 151319 «» | `co_upload` |  | 24 | 8 | 5 | 237 |
| 111667 «» | 667801 «» | `co_upload` |  | 9 | 4 | 5 | 108 |
| 320651 «Sex Love Potion» | 322336 «Andreina Briceño» | `co_upload` |  | 49 | 36 | 5 | 251 |
| 75 «TIENDAS TOP» | 269883 «Discomercial» | `co_upload` |  | 29 | 13 | 4 | 92 |
| 2775 «CARDI COMERCIALIZADORA» | 671538 «CARDI COMERCIALIZADORA» | `co_upload` |  | 10 | 6 | 4 | 123 |
| 10156 «latiendadetodos» | 12067 «» | `co_upload` |  | 4 | 3 | 4 | 248 |
| 42478 «TV MARKET ONLINE» | 72962 «Tu San Victorino» | `co_upload` |  | 23 | 16 | 4 | 60 |
| 96165 «Unimarket» | 100837 «TELE VARIEDADES  JV» | `co_upload` |  | 36 | 23 | 4 | 466 |
| 167740 «GRAVIFLY» | 207761 «GRAVIFLY» | `co_upload` |  | 23 | 4 | 4 | 285 |
| 367888 «RIMA» | 418080 «» | `co_upload` |  | 29 | 17 | 4 | 62 |
| 386113 «Naturals Productos SAS» | 538860 «» | `co_upload` |  | 54 | 34 | 4 | 17 |
| 839 «CALISHOP» | 27771 «tienda la herramienta» | `co_upload` |  | 4 | 1 | 3 | 541 |
| 15048 «DIGYTAL COLOMBIA» | 22728 «Megabodega» | `co_upload` |  | 10 | 3 | 3 | 0 |
| 19953 «» | 30954 «» | `co_upload` |  | 3 | 0 | 3 | 1 |

## 6b. Frente a `sg-v1` (mismas cuentas, en memoria)

| versión | identidades | grupos con ≥ 2 cuentas | cuentas en esos grupos | cuentas sobrantes |
|---|---:|---:|---:|---:|
| `sg-v1` | 7,603 | 114 | 247 | 133 |
| `sg-v2` | 7,532 | 165 | 369 | 204 |

`sg-v2` une 71 identidades de `sg-v1` en otras: 140 cuentas cambian de grupo, 98 parejas de cuentas pasan a ser el mismo proveedor y 0 dejan de serlo. Grupos que crecen o aparecen: 59.

| group_id | cuentas | cuentas «tienda» | reasons | listados activos |
|---|---:|---:|---:|---:|
| 75 | 4 | 75 «TIENDAS TOP» · 157733 «MAEVA SHOP» · 174332 «PERLAZA SHOP» · 269883 «Discomercial» | co_upload | 976 |
| 3598 | 4 | 3598 «Compras de Verdad» · 10929 «» · 48587 «Importadora Internac» · 88099 «IMPORTADORA A&N» | phone+co_upload | 1,268 |
| 23987 | 4 | 23987 «PERFUMERIA MAYORISTA» · 513124 «Perfumeria Mayorista» · 537023 «Perfumeria Imperio» · 608117 «Perfumeria Mayorista» | phone+name_city+name_catalog | 846 |
| 24933 | 4 | 24933 «DEMIN» · 29544 «Eveluc Store» · 32477 «STEVEN STORE» · 280688 «» | co_upload | 293 |
| 33672 | 4 | 33672 «» · 52203 «» · 221445 «Hecho con amor» · 249352 «» | phone+co_upload+name_catalog | 450 |
| 34338 | 4 | 34338 «» · 34424 «Teleproductos Bogotá» · 74030 «BERTHA OCAMPO» · 74094 «Teleproductos Bogotá» | co_upload | 212 |
| 85343 | 4 | 85343 «Geeka Market» · 216010 «Hornet Shop» · 537179 «Igniz Technology» · 553114 «» | co_upload | 1,308 |
| 839 | 3 | 839 «CALISHOP» · 27771 «tienda la herramient» · 62086 «XPACEFY» | co_upload | 238 |
| 5935 | 3 | 5935 «» · 109032 «GGP» · 333643 «Boost Drop» | phone+co_upload | 1,665 |
| 30427 | 3 | 30427 «GHORA MASTER» · 138738 «GHORA MASTER» · 147789 «GHORA MASTER» | name_city+name_catalog | 95 |
| 36055 | 3 | 36055 «» · 51913 «Fayevaonline@gmail.c» · 151319 «» | phone+co_upload | 299 |
| 39512 | 3 | 39512 «De Compras» · 78620 «Colombia Hogar» · 125258 «Shop Colombia» | co_upload | 1,027 |
| 121731 | 3 | 121731 «TecnoGar» · 166172 «TecnoGar» · 449814 «Innovatec» | phone+co_upload | 489 |
| 216262 | 3 | 216262 «SEENCOM FITOVIT» · 288741 «bodega fitovit App f» · 639381 «» | phone+co_upload | 191 |
| 579070 | 3 | 579070 «Nature Market» · 641228 «» · 891839 «» | name_catalog | 72 |
| 6606 | 2 | 6606 «Quality Tienda» · 677046 «» | co_upload | 701 |
| 10156 | 2 | 10156 «latiendadetodos» · 12067 «» | co_upload | 20 |
| 12108 | 2 | 12108 «Alanashop» · 44131 «GAMUSHOP» | co_upload | 6,168 |
| 13615 | 2 | 13615 «Emdel Colombia Mayor» · 13657 «Tus Machetes Online» | co_upload | 1,568 |
| 13704 | 2 | 13704 «TIENDA OSHOP» · 38930 «Tienda Setatronix» | co_upload | 481 |
| 14341 | 2 | 14341 «MODA LANDAZURY» · 480734 «MODA LANDAZURY» | name_catalog | 12 |
| 15048 | 2 | 15048 «DIGYTAL COLOMBIA» · 22728 «Megabodega» | co_upload | 321 |
| 17425 | 2 | 17425 «NITROX DETAILING» · 247450 «» | name_catalog | 11 |
| 19953 | 2 | 19953 «» · 30954 «» | co_upload | 301 |
| 22984 | 2 | 22984 «UNMERCO» · 556521 «» | name_catalog | 82 |
| 28373 | 2 | 28373 «Ventas Margarita» · 553764 «Ventas JP» | co_upload | 634 |
| 33580 | 2 | 33580 «On.L1ne» · 112177 «» | co_upload | 283 |
| 33942 | 2 | 33942 «Praie Vestidos de Ba» · 696385 «PRAIE VESTIDOS DE BA» | name_catalog | 2 |
| 34004 | 2 | 34004 «» · 394103 «» | co_upload | 786 |
| 37945 | 2 | 37945 «MejorOnline» · 796149 «» | co_upload | 689 |
| 39300 | 2 | 39300 «1986Hits» · 143599 «» | co_upload | 856 |
| 43728 | 2 | 43728 «impor house» · 144205 «Oh Homie» | co_upload | 2,477 |
| 45331 | 2 | 45331 «DEROCHA STORE SAS» · 147195 «Wopi Bodega» | name_catalog | 1,796 |
| 65024 | 2 | 65024 «» · 65102 «Ezzen Royal» | co_upload | 110 |
| 65138 | 2 | 65138 «Shine, Babe!» · 65192 «SHINE, BABE!» | name_catalog | 9 |
| 73779 | 2 | 73779 «A Tu Mano Bodega» · 215864 «Multinicho Store» | co_upload | 1,863 |
| 92800 | 2 | 92800 «» · 204867 «SHOPLIC MARKET» | co_upload | 407 |
| 96165 | 2 | 96165 «Unimarket» · 100837 «TELE VARIEDADES  JV» | co_upload | 442 |
| 111667 | 2 | 111667 «» · 667801 «» | co_upload | 495 |
| 114790 | 2 | 114790 «king Jackets COL» · 268744 «» | name_catalog | 48 |
| 179249 | 2 | 179249 «» · 308761 «CLICKSTORE» | co_upload | 1,705 |
| 195754 | 2 | 195754 «TIENDA NIIX» · 263354 «VYLEX» | name_catalog | 243 |
| 198801 | 2 | 198801 «DoviCenter» · 303552 «Kawaii en línea» | name_catalog | 160 |
| 220021 | 2 | 220021 «innovatech» · 668029 «innovatech colombia» | name_catalog | 257 |
| 233507 | 2 | 233507 «GOLVER IMPORTACIÓNES» · 443066 «golver importaciones» | name_catalog | 27 |
| 260567 | 2 | 260567 «mamamia» · 617193 «dulcemybaby» | co_upload | 277 |
| 290771 | 2 | 290771 «Cero Tabú Sexshop» · 859966 «DeseOculto» | co_upload | 905 |
| 302330 | 2 | 302330 «IMPORTACIONES LUJAN» · 303430 «IMPORTACIONES TAMAYO» | co_upload | 29 |
| 316285 | 2 | 316285 «K-PRICHOS N.T.L» · 719806 «Multimarcas Capricho» | name_catalog | 29 |
| 348182 | 2 | 348182 «» · 979968 «Kamelia Shop» | name_catalog | 149 |
| 367888 | 2 | 367888 «RIMA» · 418080 «» | co_upload | 115 |
| 386113 | 2 | 386113 «Naturals Productos S» · 538860 «» | co_upload | 247 |
| 405624 | 2 | 405624 «AGUA DULCE» · 418066 «IRGUS» | name_catalog | 26 |
| 409447 | 2 | 409447 «IMPERIUM» · 502547 «» | name_catalog | 456 |
| 414601 | 2 | 414601 «Joyas Nicols» · 504849 «JOYAS NICOL´S» | name_catalog | 35 |
| 514281 | 2 | 514281 «Laboratorio Distrina» · 918689 «Laboratorio Distrina» | name_catalog | 57 |
| 578400 | 2 | 578400 «RODES SANTANDER» · 582653 «DropLab» | name_catalog | 32 |
| 600636 | 2 | 600636 «ariastore» · 804772 «YULSTORE» | co_upload | 175 |
| 775799 | 2 | 775799 «Nexion tech» · 797942 «NEOTEC TECH» | co_upload | 240 |

## 7. Efecto sobre el build `cv2.7` (listados activos de hoy)

| n_suppliers guardado | clústeres | candidatos | con cuentas de una misma identidad | … candidatos | pasan de > 2 cuentas a ≤ 2 identidades | quedan en 1 identidad |
|---|---:|---:|---:|---:|---:|---:|
| 1 | 95,281 | 49,802 | 1,202 | 375 | 119 | 1,202 |
| 2 | 13,632 | 0 | 2,291 | 0 | 424 | 1,952 |
| 3 | 3,838 | 0 | 935 | 0 | 803 | 134 |
| 4 | 1,551 | 0 | 534 | 0 | 126 | 43 |
| 5 | 750 | 0 | 299 | 0 | 15 | 0 |
| 6 | 453 | 0 | 198 | 0 | 0 | 0 |
| > 6 | 805 | 0 | 425 | 0 | 0 | 0 |

`n_suppliers` guardado = cuentas del build (anterior a la identidad); las cuentas se recuentan con los listados activos de hoy. En la fila 2, «con cuentas de una misma identidad» = clústeres de 2 proveedores que son **uno**.

| cluster_id | cuentas (una identidad) |
|---|---:|
| 463712 | 115 «Resiland» · 227772 «Resiland» |
| 463833 | 115 «Resiland» · 227772 «Resiland» |
| 463885 | 115 «Resiland» · 227772 «Resiland» |
| 463898 | 115 «Resiland» · 227772 «Resiland» |
| 464009 | 115 «Resiland» · 227772 «Resiland» |
| 464521 | 5381 «BELLEZA PRO» · 121975 «BELLEZA PRO» |
| 465004 | 3598 «Compras de Verdad» · 88099 «IMPORTADORA A&N» |
| 465166 | 115 «Resiland» · 227772 «Resiland» |
| 465174 | 9566 «Hepa Tecnología» · 9878 «Hepa Tecnología» |
| 465635 | 8897 «Goa Tienda ONline» · 124150 «Importaciones Goa» |
| 465745 | 115 «Resiland» · 227772 «Resiland» |
| 466755 | 115 «Resiland» · 227772 «Resiland» |
| 467173 | 115 «Resiland» · 227772 «Resiland» |
| 468246 | 115 «Resiland» · 227772 «Resiland» |
| 470515 | 6276 «Fajas Simone Body Wear» · 87570 «fajas simone body wear» |

## 9. `cv2.7`: k con `sg-v1` → k con `sg-v2` (listados vendibles activos de hoy)

| k antes \ k después | 1 | 2 | 3 | 4 | 5 | 6 | > 6 | clústeres | candidatos | bajan de k | … candidatos | llegan a k = 1 | … no candidatos hoy | de > 2 a ≤ 2 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | 95,281 | 0 | 0 | 0 | 0 | 0 | 0 | 95,281 | 49,802 | 0 | 0 | 0 | 0 | 0 |
| 2 | 1,952 | 11,680 | 0 | 0 | 0 | 0 | 0 | 13,632 | 0 | 1,952 | 0 | 1,952 | 1,952 | 0 |
| 3 | 134 | 669 | 3,035 | 0 | 0 | 0 | 0 | 3,838 | 0 | 803 | 0 | 134 | 134 | 803 |
| 4 | 43 | 83 | 348 | 1,077 | 0 | 0 | 0 | 1,551 | 0 | 474 | 0 | 43 | 43 | 126 |
| 5 | 0 | 15 | 48 | 215 | 472 | 0 | 0 | 750 | 0 | 278 | 0 | 0 | 0 | 15 |
| 6 | 0 | 0 | 6 | 28 | 142 | 277 | 0 | 453 | 0 | 176 | 0 | 0 | 0 | 0 |
| > 6 | 0 | 0 | 1 | 5 | 18 | 86 | 695 | 805 | 0 | 379 | 0 | 0 | 0 | 0 |
| **total** |  |  |  |  |  |  |  | 116,310 | 49,802 | 4,062 | 0 | 2,129 | 2,129 | 944 |

k = identidades distintas entre las cuentas con listados vendibles activos hoy del clúster (las dos agrupaciones sobre las mismas cuentas y los mismos listados). «candidatos» = `winners_v2.is_candidate` guardado del build; no se vuelve a puntuar: si un clúster que llega a k = 1 pasaría la FDR **no se mide** aquí.

| cluster_id | k antes | k después | candidato hoy | cuentas |
|---|---:|---:|---:|---:|
| 464190 | 2 | 1 | no | 839 «CALISHOP» · 27771 «tienda la herramie» |
| 464755 | 2 | 1 | no | 5935 «» · 333643 «Boost Drop» |
| 464997 | 2 | 1 | no | 3598 «Compras de Verdad» · 10929 «» · 48587 «Importadora Intern» |
| 465325 | 2 | 1 | no | 10156 «latiendadetodos» · 12067 «» |
| 465328 | 2 | 1 | no | 10156 «latiendadetodos» · 12067 «» |
| 465329 | 2 | 1 | no | 10156 «latiendadetodos» · 12067 «» |
| 465330 | 2 | 1 | no | 10156 «latiendadetodos» · 12067 «» |
| 466529 | 2 | 1 | no | 5935 «» · 333643 «Boost Drop» |
| 466643 | 2 | 1 | no | 15048 «DIGYTAL COLOMBIA» · 22728 «Megabodega» |
| 466672 | 2 | 1 | no | 6606 «Quality Tienda» · 677046 «» |
| 466837 | 2 | 1 | no | 5935 «» · 333643 «Boost Drop» |
| 466923 | 2 | 1 | no | 3598 «Compras de Verdad» · 48587 «Importadora Intern» · 88099 «IMPORTADORA A&N» |
| 466951 | 2 | 1 | no | 10929 «» · 48587 «Importadora Intern» |
| 467135 | 2 | 1 | no | 5935 «» · 333643 «Boost Drop» |
| 467138 | 2 | 1 | no | 5935 «» · 333643 «Boost Drop» |
| 467783 | 2 | 1 | no | 3598 «Compras de Verdad» · 48587 «Importadora Intern» |
| 467920 | 2 | 1 | no | 24933 «DEMIN» · 32477 «STEVEN STORE» |
| 467929 | 2 | 1 | no | 24933 «DEMIN» · 32477 «STEVEN STORE» |
| 468028 | 2 | 1 | no | 33942 «Praie Vestidos de » · 696385 «PRAIE VESTIDOS DE » |
| 468088 | 2 | 1 | no | 13615 «Emdel Colombia May» · 13657 «Tus Machetes Onlin» |
