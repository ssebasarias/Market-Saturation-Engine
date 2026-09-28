# Identidad de proveedor `sg-v2` — informe de `build_supplier_groups`

- Generado: 2026-09-28 06:06 (hora local) · BD `mse_dev` · 7,947 cuentas en `suppliers` al leer · agrupación en 16.1 s (evidencia de catálogo: 9,002 parejas de cuentas con una foto o un archivo en común, 14.2 s)
- Comando: `py manage.py build_supplier_groups --version sg-v2 --compare-version sg-v1`
- Reglas: `services/supplier_identity.GROUPINGS['sg-v2']` = `{"version": "sg-v2", "link_phone": true, "link_url": true, "link_name": "strong", "max_phone_share": 4, "max_url_share": 4, "max_name_share": 4, "max_person_share": 10, "link_co_upload": 3, "co_upload_window_s": 600, "max_photo_share": 10, "min_title_similarity": 0.7, "link_name_catalog": true, "migration_max_id_gap": 20}`
- Teléfonos enmascarados (4 últimos dígitos). Listados activos = `products` activos de tipo PRODUCT de la cuenta, hoy.

## 1. Cobertura de las señales

| señal | cuentas con dato | % |
|---|---:|---:|
| teléfono válido | 2,715 | 34.2 % |
| URL de tienda útil (sin excluidas) | 249 | 3.1 % |
| nombre de tienda útil | 4,923 | 61.9 % |
| … distintivo (no una sola palabra genérica) | 4,867 | 61.2 % |
| ciudad | 3,020 | 38.0 % |
| persona de contacto | 7,849 | 98.8 % |
| … no genérica (no nombre de pila común ni > 10 cuentas) | 4,049 | 51.0 % |
| **total de cuentas** | 7,947 | 100 % |

## 2. Claves compartidas, hubs y exclusiones

| clave | valores compartidos por ≥ 2 cuentas | cuentas implicadas | máx. cuentas por valor |
|---|---:|---:|---:|
| teléfono | 90 | 192 | 4 |
| URL | 2 | 4 | 2 |
| nombre de tienda | 167 | 359 | 5 |

- Hubs de teléfono (> 4 cuentas, no enlazan): ninguno
- Hubs de URL (> 4 cuentas, no enlazan): ninguno
- Hubs de nombre (> 4 cuentas, no enlazan): `bodega` (5); `nova` (5)
- URLs descartadas antes de enlazar: `app.dropi.co` 67; `(sin dominio / inválida)` 16; `app.seventyblock.com` 1; `app.vendeovende.com` 1 (los enlaces de registro de afiliado apuntan a la propia cuenta, no a una tienda).
- Enlaces por nombre bloqueados: 9 con la misma persona pero de nombre genérico y sin ciudad en común con nombre distintivo; 4 con ciudad en común pero nombre de tienda de una sola palabra genérica.
- No se usan como señal: bodegas compartidas (`warehouse_product`), categoría, plan, logo.

## 3. Grupos resultantes

| cuentas | identidades | grupos con ≥ 2 cuentas | cuentas en esos grupos | cuentas sobrantes | % sobrantes | tamaños (cuentas: grupos) |
|---:|---:|---:|---:|---:|---:|---:|
| 7,947 | 7,737 | 168 | 378 | 210 | 2.6 % | 2: 138, 3: 19, 4: 10, 5: 1 |

Enlaces por tipo (pares de cuentas enlazados): phone 117, url 2, name_person 24, name_city 35, co_upload 94, name_catalog 81

## 4. Distribución por `reason` (una fila por cuenta)

| reason | qué significa | cuentas | % de las cuentas agrupadas |
|---|---|---:|---:|
| `phone` | mismo teléfono | 192 | 50.8 % |
| `url` | misma URL de tienda | 0 | 0.0 % |
| `name_person` | mismo nombre de tienda + persona | 28 | 7.4 % |
| `name_city` | mismo nombre de tienda + ciudad | 27 | 7.1 % |
| `co_upload` | productos subidos a la vez con la misma foto o archivo (sg-v2) | 85 | 22.5 % |
| `name_catalog` | nombre común (tienda o persona) + catálogo en común (sg-v2) | 46 | 12.2 % |
| `self` | cuenta sola | 7,569 | — |

`reason` de una cuenta = su enlace más fuerte con otra del grupo (teléfono > URL > nombre + persona > nombre + ciudad). Grupos con ≥ 2 cuentas según el enlace más débil que contienen: phone 51, url 2, name_person 10, name_city 6, co_upload 36, name_catalog 63.

## 5. Los 20 grupos mayores (por cuentas y listados activos)

| group_id | cuentas | cuentas «tienda» | reasons | teléfonos | ciudades | listados activos |
|---|---:|---:|---:|---:|---:|---:|
| 205052 | 5 | 205052 «LIFE & NATURA» · 281694 «LIFE & NATURA» · 281764 «Nutravida» · 346800 «Distribuidora explora tu v» · 346940 «Distribuidora Explora Tu V» | phone+name_city | ···3796 · ···6362 | BOGOTA | 1,153 |
| 85343 | 4 | 85343 «Geeka Market» · 216010 «Hornet Shop» · 537179 «Igniz Technology» · 553114 «» | co_upload | ···2576 · ···3457 · ···4563 | BOGOTA | 1,437 |
| 3598 | 4 | 3598 «Compras de Verdad» · 10929 «» · 48587 «Importadora Internacional » · 88099 «IMPORTADORA A&N» | phone+co_upload | ···2574 · ···7880 | BOGOTA | 1,412 |
| 75 | 4 | 75 «TIENDAS TOP» · 157733 «MAEVA SHOP» · 174332 «PERLAZA SHOP» · 269883 «Discomercial» | co_upload | ···2615 · ···3674 · ···6978 · ···7051 | CALI | 1,076 |
| 23987 | 4 | 23987 «PERFUMERIA MAYORISTA» · 513124 «Perfumeria Mayorista» · 537023 «Perfumeria Imperio» · 608117 «Perfumeria Mayorista» | phone+name_city+name_catalog | ···1178 · ···3779 · ···6913 | BOGOTA · BOGOTA, CALI | 927 |
| 289273 | 4 | 289273 «Distribuidora Suple UP» · 333058 «Distribuidora Suple UP» · 350805 «Alma Verde Naturals» · 355798 «Distribuidora Alma Verde N» | phone+name_person | ···2263 | VILLAVICENCIO | 764 |
| 33672 | 4 | 33672 «» · 52203 «» · 221445 «Hecho con amor» · 249352 «» | phone+co_upload+name_catalog | ···4462 · ···9319 | BOGOTA | 500 |
| 320651 | 4 | 320651 «Sex Love Potion» · 322336 «Andreina Briceño» · 472000 «Natural One World» · 548225 «Rossy cosmetics» | phone | ···0259 | BOGOTA | 492 |
| 24933 | 4 | 24933 «DEMIN» · 29544 «Eveluc Store» · 32477 «STEVEN STORE» · 280688 «» | co_upload | ···0243 · ···3941 · ···6587 | BOGOTA | 320 |
| 4203 | 4 | 4203 «» · 33977 «» · 434826 «Importadora de Belleza» · 442804 «IMPORTADORA DE BELLEZA» | phone | ···6710 | BARRANQUILLA, BOGOTA, ME · MEDELLIN | 279 |
| 34338 | 4 | 34338 «» · 34424 «Teleproductos Bogotá» · 74030 «BERTHA OCAMPO» · 74094 «Teleproductos Bogotá» | co_upload | ···3638 · ···5861 · ···6528 | BOGOTA | 227 |
| 5935 | 3 | 5935 «» · 109032 «GGP» · 333643 «Boost Drop» | phone+co_upload | ···5244 · ···6295 | BOGOTA | 1,831 |
| 39512 | 3 | 39512 «De Compras» · 78620 «Colombia Hogar» · 125258 «Shop Colombia» | co_upload | ···5775 · ···8574 · ···9192 | BOGOTA | 1,129 |
| 5076 | 3 | 5076 «GRAVIFLY» · 167740 «GRAVIFLY» · 207761 «GRAVIFLY» | phone | ···5388 | LA UNION | 927 |
| 96165 | 3 | 96165 «Unimarket» · 100837 «TELE VARIEDADES  JV» · 520562 «PRO CLICK» | co_upload | ···2854 · ···3633 · ···7009 | BOGOTA | 925 |
| 54262 | 3 | 54262 «Stockeado Andrey Business» · 64834 «Stockeado + Andrey Busines» · 155501 «Fabricalzado» | phone | ···1381 | BOGOTA, BUCARAMANGA, FLO · BOGOTA, FLORIDABL | 556 |
| 121731 | 3 | 121731 «TecnoGar» · 166172 «TecnoGar» · 449814 «Innovatec» | phone+co_upload | ···3951 · ···6868 | BOGOTA, GIRON | 543 |
| 3242 | 3 | 3242 «AMERCAR» · 272469 «FERJOR» · 816936 «AMERCAR LABORATORIO» | phone+co_upload | ···5343 · ···7988 | BOGOTA · BOGOTA, CALI · BOGOTA, CALI, MEDELL | 359 |
| 36055 | 3 | 36055 «» · 51913 «Fayevaonline@gmail.com» · 151319 «» | phone+co_upload | ···0789 · ···7913 | BOGOTA | 329 |
| 5381 | 3 | 5381 «BELLEZA PRO» · 121975 «BELLEZA PRO» · 264884 «Asiati» | phone | ···2221 | BARRANQUILLA, BOGOTA, LA · BARRANQUILLA, BOG | 270 |

## 5b. Evidencia de catálogo (sg-v2)

| parejas de cuentas con foto o archivo en común | … con ≥ 1 foto exacta en común | … con ≥ 1 listado idéntico (foto + precio + título) | … con ≥ 1 co-subida | … con ≥ 2 | … con ≥ 3 (enlace `co_upload`) |
|---:|---:|---:|---:|---:|---:|
| 9,002 | 8,995 | 420 | 162 | 111 | 94 |

Co-subida = mismo pHash exacto (de un pHash de ≤ 10 cuentas) o mismo archivo original de nombre no genérico, con las primeras subidas de las galerías a ≤ 600 s; cada cifra cuenta productos del lado con menos. Enlaces por catálogo: `co_upload` 94, `name_catalog` 81.

| cuenta A | cuenta B | enlace | nombre común | fotos en común | listados idénticos | co-subidas | mediana Δt co-subida (s) |
|---|---|---|---|---:|---:|---:|---:|
| 43728 «impor house» | 144205 «Oh Homie» | `co_upload` |  | 737 | 574 | 496 | 19 |
| 73779 «A Tu Mano Bodega» | 215864 «Multinicho Store» | `co_upload` |  | 703 | 649 | 399 | 28 |
| 37945 «MejorOnline» | 796149 «» | `co_upload` |  | 354 | 316 | 338 | 250 |
| 39512 «De Compras» | 78620 «Colombia Hogar» | `co_upload` |  | 273 | 239 | 187 | 48 |
| 245830 «IPBK MOTORS» | 245925 «IPBK_MOTORS» | `co_upload` |  | 150 | 135 | 145 | 5 |
| 78620 «Colombia Hogar» | 125258 «Shop Colombia» | `co_upload` |  | 241 | 216 | 140 | 54 |
| 39512 «De Compras» | 125258 «Shop Colombia» | `co_upload` |  | 237 | 209 | 127 | 55 |
| 216010 «Hornet Shop» | 553114 «» | `co_upload` |  | 186 | 175 | 111 | 20 |
| 179249 «» | 308761 «CLICKSTORE» | `co_upload` |  | 740 | 635 | 104 | 77 |
| 85343 «Geeka Market» | 537179 «Igniz Technology» | `co_upload` |  | 240 | 236 | 98 | 16 |
| 35040 «DTS IMPORTADORES» | 298547 «DTS IMPORTADORES» | `co_upload` |  | 114 | 65 | 97 | 2 |
| 38537 «Bogoclock» | 177132 «BOGOCLOCK» | `co_upload` |  | 126 | 93 | 81 | 263 |
| 281694 «LIFE & NATURA» | 281764 «Nutravida» | `co_upload` |  | 127 | 23 | 69 | 13 |
| 39300 «1986Hits» | 143599 «» | `co_upload` |  | 97 | 37 | 62 | 286 |
| 205052 «LIFE & NATURA» | 281694 «LIFE & NATURA» | `co_upload` |  | 123 | 34 | 54 | 30 |
| 166172 «TecnoGar» | 449814 «Innovatec» | `co_upload` |  | 69 | 56 | 52 | 110 |
| 205052 «LIFE & NATURA» | 281764 «Nutravida» | `co_upload` |  | 154 | 23 | 49 | 34 |
| 85343 «Geeka Market» | 216010 «Hornet Shop» | `co_upload` |  | 183 | 169 | 43 | 28 |
| 184231 «ALUCASA» | 220482 «ALUCASA» | `co_upload` |  | 75 | 15 | 43 | 134 |
| 95718 «DISTRIBUCIONES ROMAN S» | 178340 «Distribuciones Román» | `co_upload` |  | 73 | 43 | 42 | 118 |
| 85343 «Geeka Market» | 553114 «» | `co_upload` |  | 170 | 156 | 41 | 34 |
| 121731 «TecnoGar» | 166172 «TecnoGar» | `co_upload` |  | 51 | 26 | 40 | 44 |
| 3598 «Compras de Verdad» | 10929 «» | `co_upload` |  | 58 | 36 | 38 | 18 |
| 13704 «TIENDA OSHOP» | 38930 «Tienda Setatronix» | `co_upload` |  | 54 | 18 | 35 | 23 |
| 109032 «GGP» | 333643 «Boost Drop» | `co_upload` |  | 122 | 103 | 34 | 97 |
| 10929 «» | 88099 «IMPORTADORA A&N» | `co_upload` |  | 57 | 10 | 31 | 255 |
| 289273 «Distribuidora Suple UP» | 350805 «Alma Verde Naturals» | `co_upload` |  | 96 | 56 | 30 | 382 |
| 5935 «» | 109032 «GGP» | `co_upload` |  | 118 | 85 | 29 | 223 |
| 3598 «Compras de Verdad» | 48587 «Importadora Internacio» | `co_upload` |  | 45 | 12 | 26 | 221 |
| 3598 «Compras de Verdad» | 88099 «IMPORTADORA A&N» | `co_upload` |  | 42 | 6 | 23 | 240 |
| 48587 «Importadora Internacio» | 88099 «IMPORTADORA A&N» | `co_upload` |  | 37 | 12 | 21 | 8 |
| 121731 «TecnoGar» | 449814 «Innovatec» | `co_upload` |  | 32 | 19 | 21 | 161 |
| 28373 «Ventas Margarita» | 553764 «Ventas JP» | `co_upload` |  | 78 | 25 | 20 | 208 |
| 33580 «On.L1ne» | 112177 «» | `co_upload` |  | 34 | 17 | 18 | 276 |
| 10929 «» | 48587 «Importadora Internacio» | `co_upload` |  | 42 | 4 | 17 | 385 |
| 157733 «MAEVA SHOP» | 174332 «PERLAZA SHOP» | `co_upload` |  | 52 | 32 | 16 | 87 |
| 350805 «Alma Verde Naturals» | 355798 «Distribuidora Alma Ver» | `co_upload` |  | 114 | 21 | 16 | 290 |
| 5935 «» | 333643 «Boost Drop» | `co_upload` |  | 162 | 118 | 15 | 114 |
| 288741 «bodega fitovit App fác» | 639381 «» | `co_upload` |  | 35 | 23 | 15 | 52 |
| 290771 «Cero Tabú Sexshop» | 859966 «DeseOculto» | `co_upload` |  | 214 | 127 | 15 | 263 |
| 537179 «Igniz Technology» | 553114 «» | `co_upload` |  | 163 | 148 | 14 | 5 |
| 12108 «Alanashop» | 44131 «GAMUSHOP» | `co_upload` |  | 0 | 0 | 13 | 155 |
| 33672 «» | 221445 «Hecho con amor» | `co_upload` |  | 23 | 15 | 13 | 503 |
| 34004 «» | 394103 «» | `co_upload` |  | 85 | 11 | 13 | 90 |
| 174332 «PERLAZA SHOP» | 269883 «Discomercial» | `co_upload` |  | 37 | 28 | 13 | 179 |
| 5076 «GRAVIFLY» | 207761 «GRAVIFLY» | `co_upload` |  | 94 | 2 | 12 | 360 |
| 322336 «Andreina Briceño» | 472000 «Natural One World» | `co_upload` |  | 72 | 67 | 11 | 183 |
| 600636 «ariastore» | 804772 «YULSTORE» | `co_upload` |  | 19 | 6 | 11 | 171 |
| 74030 «BERTHA OCAMPO» | 74094 «Teleproductos Bogotá» | `co_upload` |  | 14 | 11 | 10 | 102 |
| 216010 «Hornet Shop» | 537179 «Igniz Technology» | `co_upload` |  | 169 | 159 | 10 | 6 |
| 13615 «Emdel Colombia Mayoris» | 13657 «Tus Machetes Online» | `co_upload` |  | 66 | 21 | 9 | 248 |
| 24933 «DEMIN» | 29544 «Eveluc Store» | `co_upload` |  | 13 | 0 | 8 | 2 |
| 157733 «MAEVA SHOP» | 269883 «Discomercial» | `co_upload` |  | 41 | 28 | 8 | 146 |
| 302619 «Alimentos Nutricionale» | 348116 «Alimentos Nutricionale» | `co_upload` |  | 46 | 37 | 8 | 60 |
| 75 «TIENDAS TOP» | 174332 «PERLAZA SHOP» | `co_upload` |  | 43 | 26 | 7 | 16 |
| 2775 «CARDI COMERCIALIZADORA» | 671538 «CARDI COMERCIALIZADORA» | `co_upload` |  | 13 | 8 | 7 | 123 |
| 29544 «Eveluc Store» | 32477 «STEVEN STORE» | `co_upload` |  | 19 | 1 | 7 | 2 |
| 34338 «» | 74094 «Teleproductos Bogotá» | `co_upload` |  | 11 | 6 | 7 | 224 |
| 320651 «Sex Love Potion» | 472000 «Natural One World» | `co_upload` |  | 78 | 59 | 7 | 204 |
| 346800 «Distribuidora explora » | 346940 «Distribuidora Explora » | `co_upload` |  | 50 | 4 | 7 | 61 |
| 839 «CALISHOP» | 62086 «XPACEFY» | `co_upload` |  | 12 | 4 | 6 | 156 |
| 6606 «Quality Tienda» | 677046 «» | `co_upload` |  | 78 | 45 | 6 | 127 |
| 36055 «» | 151319 «» | `co_upload` |  | 28 | 11 | 6 | 220 |
| 42478 «TV MARKET ONLINE» | 72962 «Tu San Victorino» | `co_upload` |  | 43 | 34 | 6 | 60 |
| 92800 «» | 204867 «SHOPLIC MARKET» | `co_upload` |  | 60 | 29 | 6 | 192 |
| 111667 «» | 667801 «» | `co_upload` |  | 10 | 4 | 6 | 106 |
| 320651 «Sex Love Potion» | 322336 «Andreina Briceño» | `co_upload` |  | 67 | 53 | 6 | 254 |
| 775799 «Nexion tech» | 797942 «NEOTEC TECH» | `co_upload` |  | 16 | 10 | 6 | 4 |
| 75 «TIENDAS TOP» | 157733 «MAEVA SHOP» | `co_upload` |  | 45 | 22 | 5 | 99 |
| 75 «TIENDAS TOP» | 269883 «Discomercial» | `co_upload` |  | 40 | 15 | 5 | 110 |
| 5076 «GRAVIFLY» | 167740 «GRAVIFLY» | `co_upload` |  | 32 | 4 | 5 | 338 |
| 27771 «tienda la herramienta» | 62086 «XPACEFY» | `co_upload` |  | 9 | 4 | 5 | 269 |
| 29544 «Eveluc Store» | 280688 «» | `co_upload` |  | 6 | 1 | 5 | 61 |
| 96165 «Unimarket» | 520562 «PRO CLICK» | `co_upload` |  | 49 | 25 | 5 | 525 |
| 386113 «Naturals Productos SAS» | 538860 «» | `co_upload` |  | 67 | 47 | 5 | 21 |
| 3242 «AMERCAR» | 272469 «FERJOR» | `co_upload` |  | 14 | 4 | 4 | 240 |
| 19953 «» | 30954 «» | `co_upload` |  | 4 | 0 | 4 | 0 |
| 96165 «Unimarket» | 100837 «TELE VARIEDADES  JV» | `co_upload` |  | 44 | 29 | 4 | 466 |
| 167740 «GRAVIFLY» | 207761 «GRAVIFLY» | `co_upload` |  | 28 | 4 | 4 | 264 |
| 302330 «IMPORTACIONES LUJAN» | 303430 «IMPORTACIONES TAMAYO» | `co_upload` |  | 10 | 5 | 4 | 306 |

## 6. Escritura en `supplier_groups`

| filas nuevas | cambiadas | sin cambios | borradas |
|---:|---:|---:|---:|
| 400 | 7,547 | 0 | 0 |

## 6b. Frente a `sg-v1` (mismas cuentas, en memoria)

| versión | identidades | grupos con ≥ 2 cuentas | cuentas en esos grupos | cuentas sobrantes |
|---|---:|---:|---:|---:|
| `sg-v1` | 7,814 | 114 | 247 | 133 |
| `sg-v2` | 7,737 | 168 | 378 | 210 |

`sg-v2` une 77 identidades de `sg-v1` en otras: 151 cuentas cambian de grupo, 107 parejas de cuentas pasan a ser el mismo proveedor y 0 dejan de serlo. Grupos que crecen o aparecen: 63.

| group_id | cuentas | cuentas «tienda» | reasons | listados activos |
|---|---:|---:|---:|---:|
| 75 | 4 | 75 «TIENDAS TOP» · 157733 «MAEVA SHOP» · 174332 «PERLAZA SHOP» · 269883 «Discomercial» | co_upload | 1,076 |
| 3598 | 4 | 3598 «Compras de Verdad» · 10929 «» · 48587 «Importadora Internac» · 88099 «IMPORTADORA A&N» | phone+co_upload | 1,412 |
| 23987 | 4 | 23987 «PERFUMERIA MAYORISTA» · 513124 «Perfumeria Mayorista» · 537023 «Perfumeria Imperio» · 608117 «Perfumeria Mayorista» | phone+name_city+name_catalog | 927 |
| 24933 | 4 | 24933 «DEMIN» · 29544 «Eveluc Store» · 32477 «STEVEN STORE» · 280688 «» | co_upload | 320 |
| 33672 | 4 | 33672 «» · 52203 «» · 221445 «Hecho con amor» · 249352 «» | phone+co_upload+name_catalog | 500 |
| 34338 | 4 | 34338 «» · 34424 «Teleproductos Bogotá» · 74030 «BERTHA OCAMPO» · 74094 «Teleproductos Bogotá» | co_upload | 227 |
| 85343 | 4 | 85343 «Geeka Market» · 216010 «Hornet Shop» · 537179 «Igniz Technology» · 553114 «» | co_upload | 1,437 |
| 839 | 3 | 839 «CALISHOP» · 27771 «tienda la herramient» · 62086 «XPACEFY» | co_upload | 261 |
| 3242 | 3 | 3242 «AMERCAR» · 272469 «FERJOR» · 816936 «AMERCAR LABORATORIO» | phone+co_upload | 359 |
| 5935 | 3 | 5935 «» · 109032 «GGP» · 333643 «Boost Drop» | phone+co_upload | 1,831 |
| 30427 | 3 | 30427 «GHORA MASTER» · 138738 «GHORA MASTER» · 147789 «GHORA MASTER» | name_city+name_catalog | 106 |
| 36055 | 3 | 36055 «» · 51913 «Fayevaonline@gmail.c» · 151319 «» | phone+co_upload | 329 |
| 39512 | 3 | 39512 «De Compras» · 78620 «Colombia Hogar» · 125258 «Shop Colombia» | co_upload | 1,129 |
| 96165 | 3 | 96165 «Unimarket» · 100837 «TELE VARIEDADES  JV» · 520562 «PRO CLICK» | co_upload | 925 |
| 121731 | 3 | 121731 «TecnoGar» · 166172 «TecnoGar» · 449814 «Innovatec» | phone+co_upload | 543 |
| 216262 | 3 | 216262 «SEENCOM FITOVIT» · 288741 «bodega fitovit App f» · 639381 «» | phone+co_upload | 209 |
| 302330 | 3 | 302330 «IMPORTACIONES LUJAN» · 303430 «IMPORTACIONES TAMAYO» · 303448 «IMPORTACIONES LOPEZ» | co_upload | 50 |
| 579070 | 3 | 579070 «Nature Market» · 641228 «» · 891839 «» | name_catalog | 78 |
| 6606 | 2 | 6606 «Quality Tienda» · 677046 «» | co_upload | 780 |
| 7689 | 2 | 7689 «Distri Shop RML» · 73017 «A1Click» | co_upload | 360 |
| 12108 | 2 | 12108 «Alanashop» · 44131 «GAMUSHOP» | co_upload | 6,776 |
| 13615 | 2 | 13615 «Emdel Colombia Mayor» · 13657 «Tus Machetes Online» | co_upload | 1,721 |
| 13704 | 2 | 13704 «TIENDA OSHOP» · 38930 «Tienda Setatronix» | co_upload | 531 |
| 14341 | 2 | 14341 «MODA LANDAZURY» · 480734 «MODA LANDAZURY» | name_catalog | 15 |
| 15048 | 2 | 15048 «DIGYTAL COLOMBIA» · 22728 «Megabodega» | co_upload | 369 |
| 17425 | 2 | 17425 «NITROX DETAILING» · 247450 «» | name_catalog | 13 |
| 19662 | 2 | 19662 «Ecomlab Desarrollos» · 742176 «NutraNova Labs» | co_upload | 141 |
| 19953 | 2 | 19953 «» · 30954 «» | co_upload | 335 |
| 22984 | 2 | 22984 «UNMERCO» · 556521 «» | name_catalog | 93 |
| 28373 | 2 | 28373 «Ventas Margarita» · 553764 «Ventas JP» | co_upload | 709 |
| 33580 | 2 | 33580 «On.L1ne» · 112177 «» | co_upload | 314 |
| 33942 | 2 | 33942 «Praie Vestidos de Ba» · 696385 «PRAIE VESTIDOS DE BA» | name_catalog | 2 |
| 34004 | 2 | 34004 «» · 394103 «» | co_upload | 876 |
| 37945 | 2 | 37945 «MejorOnline» · 796149 «» | co_upload | 761 |
| 39300 | 2 | 39300 «1986Hits» · 143599 «» | co_upload | 932 |
| 43728 | 2 | 43728 «impor house» · 144205 «Oh Homie» | co_upload | 2,731 |
| 45331 | 2 | 45331 «DEROCHA STORE SAS» · 147195 «Wopi Bodega» | name_catalog | 1,962 |
| 65138 | 2 | 65138 «Shine, Babe!» · 65192 «SHINE, BABE!» | name_catalog | 10 |
| 73779 | 2 | 73779 «A Tu Mano Bodega» · 215864 «Multinicho Store» | co_upload | 2,069 |
| 73880 | 2 | 73880 «winLab proveedor» · 359644 «» | name_catalog | 9 |
| 78900 | 2 | 78900 «One tech» · 466513 «» | co_upload | 347 |
| 92800 | 2 | 92800 «» · 204867 «SHOPLIC MARKET» | co_upload | 449 |
| 101559 | 2 | 101559 «TECHNOCAR COLOMBIA» · 434827 «TECHNOCAR» | name_catalog | 10 |
| 111667 | 2 | 111667 «» · 667801 «» | co_upload | 549 |
| 114790 | 2 | 114790 «king Jackets COL» · 268744 «» | name_catalog | 55 |
| 179249 | 2 | 179249 «» · 308761 «CLICKSTORE» | co_upload | 1,913 |
| 195754 | 2 | 195754 «TIENDA NIIX» · 263354 «VYLEX» | name_catalog | 261 |
| 198801 | 2 | 198801 «DoviCenter» · 303552 «Kawaii en línea» | name_catalog | 175 |
| 220021 | 2 | 220021 «innovatech» · 668029 «innovatech colombia» | name_catalog | 279 |
| 233507 | 2 | 233507 «GOLVER IMPORTACIÓNES» · 443066 «golver importaciones» | name_catalog | 31 |
| 260567 | 2 | 260567 «mamamia» · 617193 «dulcemybaby» | co_upload | 305 |
| 290771 | 2 | 290771 «Cero Tabú Sexshop» · 859966 «DeseOculto» | co_upload | 1,010 |
| 316285 | 2 | 316285 «K-PRICHOS N.T.L» · 719806 «Multimarcas Capricho» | name_catalog | 31 |
| 348182 | 2 | 348182 «» · 979968 «Kamelia Shop» | name_catalog | 170 |
| 367888 | 2 | 367888 «RIMA» · 418080 «» | co_upload | 120 |
| 386113 | 2 | 386113 «Naturals Productos S» · 538860 «» | co_upload | 281 |
| 405624 | 2 | 405624 «AGUA DULCE» · 418066 «IRGUS» | name_catalog | 29 |
| 409447 | 2 | 409447 «IMPERIUM» · 502547 «» | name_catalog | 506 |
| 414601 | 2 | 414601 «Joyas Nicols» · 504849 «JOYAS NICOL´S» | name_catalog | 37 |
| 514281 | 2 | 514281 «Laboratorio Distrina» · 918689 «Laboratorio Distrina» | name_catalog | 58 |
