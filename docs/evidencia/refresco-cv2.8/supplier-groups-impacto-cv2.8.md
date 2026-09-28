# Identidad de proveedor `sg-v2` — informe de `build_supplier_groups`

- Generado: 2026-09-28 10:45 (hora local) · BD `mse_dev` · 8,040 cuentas en `suppliers` al leer · agrupación en 107.1 s (evidencia de catálogo: 9,005 parejas de cuentas con una foto o un archivo en común, 74.1 s)
- Comando: `py manage.py build_supplier_groups --version sg-v2 --dry-run --compare-version sg-v1 --impact-build cv2.8` (**dry-run**: no escribe)
- Reglas: `services/supplier_identity.GROUPINGS['sg-v2']` = `{"version": "sg-v2", "link_phone": true, "link_url": true, "link_name": "strong", "max_phone_share": 4, "max_url_share": 4, "max_name_share": 4, "max_person_share": 10, "link_co_upload": 3, "co_upload_window_s": 600, "max_photo_share": 10, "min_title_similarity": 0.7, "link_name_catalog": true, "migration_max_id_gap": 20}`
- Teléfonos enmascarados (4 últimos dígitos). Listados activos = `products` activos de tipo PRODUCT de la cuenta, hoy.

## 1. Cobertura de las señales

| señal | cuentas con dato | % |
|---|---:|---:|
| teléfono válido | 2,715 | 33.8 % |
| URL de tienda útil (sin excluidas) | 249 | 3.1 % |
| nombre de tienda útil | 4,964 | 61.7 % |
| … distintivo (no una sola palabra genérica) | 4,908 | 61.0 % |
| ciudad | 3,020 | 37.6 % |
| persona de contacto | 7,942 | 98.8 % |
| … no genérica (no nombre de pila común ni > 10 cuentas) | 4,096 | 50.9 % |
| **total de cuentas** | 8,040 | 100 % |

## 2. Claves compartidas, hubs y exclusiones

| clave | valores compartidos por ≥ 2 cuentas | cuentas implicadas | máx. cuentas por valor |
|---|---:|---:|---:|
| teléfono | 90 | 192 | 4 |
| URL | 2 | 4 | 2 |
| nombre de tienda | 169 | 363 | 5 |

- Hubs de teléfono (> 4 cuentas, no enlazan): ninguno
- Hubs de URL (> 4 cuentas, no enlazan): ninguno
- Hubs de nombre (> 4 cuentas, no enlazan): `bodega` (5); `nova` (5)
- URLs descartadas antes de enlazar: `app.dropi.co` 67; `(sin dominio / inválida)` 16; `app.seventyblock.com` 1; `app.vendeovende.com` 1 (los enlaces de registro de afiliado apuntan a la propia cuenta, no a una tienda).
- Enlaces por nombre bloqueados: 9 con la misma persona pero de nombre genérico y sin ciudad en común con nombre distintivo; 4 con ciudad en común pero nombre de tienda de una sola palabra genérica.
- No se usan como señal: bodegas compartidas (`warehouse_product`), categoría, plan, logo.

## 3. Grupos resultantes

| cuentas | identidades | grupos con ≥ 2 cuentas | cuentas en esos grupos | cuentas sobrantes | % sobrantes | tamaños (cuentas: grupos) |
|---:|---:|---:|---:|---:|---:|---:|
| 8,040 | 7,829 | 169 | 380 | 211 | 2.6 % | 2: 139, 3: 19, 4: 10, 5: 1 |

Enlaces por tipo (pares de cuentas enlazados): phone 117, url 2, name_person 25, name_city 35, co_upload 94, name_catalog 81

## 4. Distribución por `reason` (una fila por cuenta)

| reason | qué significa | cuentas | % de las cuentas agrupadas |
|---|---|---:|---:|
| `phone` | mismo teléfono | 192 | 50.5 % |
| `url` | misma URL de tienda | 0 | 0.0 % |
| `name_person` | mismo nombre de tienda + persona | 30 | 7.9 % |
| `name_city` | mismo nombre de tienda + ciudad | 27 | 7.1 % |
| `co_upload` | productos subidos a la vez con la misma foto o archivo (sg-v2) | 85 | 22.4 % |
| `name_catalog` | nombre común (tienda o persona) + catálogo en común (sg-v2) | 46 | 12.1 % |
| `self` | cuenta sola | 7,660 | — |

`reason` de una cuenta = su enlace más fuerte con otra del grupo (teléfono > URL > nombre + persona > nombre + ciudad). Grupos con ≥ 2 cuentas según el enlace más débil que contienen: phone 51, url 2, name_person 11, name_city 6, co_upload 36, name_catalog 63.

## 5. Los 20 grupos mayores (por cuentas y listados activos)

| group_id | cuentas | cuentas «tienda» | reasons | teléfonos | ciudades | listados activos |
|---|---:|---:|---:|---:|---:|---:|
| 205052 | 5 | 205052 «LIFE & NATURA» · 281694 «LIFE & NATURA» · 281764 «Nutravida» · 346800 «Distribuidora explora tu v» · 346940 «Distribuidora Explora Tu V» | phone+name_city | ···3796 · ···6362 | BOGOTA | 1,193 |
| 85343 | 4 | 85343 «Geeka Market» · 216010 «Hornet Shop» · 537179 «Igniz Technology» · 553114 «» | co_upload | ···2576 · ···3457 · ···4563 | BOGOTA | 1,483 |
| 3598 | 4 | 3598 «Compras de Verdad» · 10929 «» · 48587 «Importadora Internacional » · 88099 «IMPORTADORA A&N» | phone+co_upload | ···2574 · ···7880 | BOGOTA | 1,464 |
| 75 | 4 | 75 «TIENDAS TOP» · 157733 «MAEVA SHOP» · 174332 «PERLAZA SHOP» · 269883 «Discomercial» | co_upload | ···2615 · ···3674 · ···6978 · ···7051 | CALI | 1,124 |
| 23987 | 4 | 23987 «PERFUMERIA MAYORISTA» · 513124 «Perfumeria Mayorista» · 537023 «Perfumeria Imperio» · 608117 «Perfumeria Mayorista» | phone+name_city+name_catalog | ···1178 · ···3779 · ···6913 | BOGOTA · BOGOTA, CALI | 960 |
| 289273 | 4 | 289273 «Distribuidora Suple UP» · 333058 «Distribuidora Suple UP» · 350805 «Alma Verde Naturals» · 355798 «Distribuidora Alma Verde N» | phone+name_person | ···2263 | VILLAVICENCIO | 803 |
| 33672 | 4 | 33672 «» · 52203 «» · 221445 «Hecho con amor» · 249352 «» | phone+co_upload+name_catalog | ···4462 · ···9319 | BOGOTA | 526 |
| 320651 | 4 | 320651 «Sex Love Potion» · 322336 «Andreina Briceño» · 472000 «Natural One World» · 548225 «Rossy cosmetics» | phone | ···0259 | BOGOTA | 520 |
| 24933 | 4 | 24933 «DEMIN» · 29544 «Eveluc Store» · 32477 «STEVEN STORE» · 280688 «» | co_upload | ···0243 · ···3941 · ···6587 | BOGOTA | 334 |
| 4203 | 4 | 4203 «» · 33977 «» · 434826 «Importadora de Belleza» · 442804 «IMPORTADORA DE BELLEZA» | phone | ···6710 | BARRANQUILLA, BOGOTA, ME · MEDELLIN | 289 |
| 34338 | 4 | 34338 «» · 34424 «Teleproductos Bogotá» · 74030 «BERTHA OCAMPO» · 74094 «Teleproductos Bogotá» | co_upload | ···3638 · ···5861 · ···6528 | BOGOTA | 237 |
| 5935 | 3 | 5935 «» · 109032 «GGP» · 333643 «Boost Drop» | phone+co_upload | ···5244 · ···6295 | BOGOTA | 1,910 |
| 39512 | 3 | 39512 «De Compras» · 78620 «Colombia Hogar» · 125258 «Shop Colombia» | co_upload | ···5775 · ···8574 · ···9192 | BOGOTA | 1,169 |
| 5076 | 3 | 5076 «GRAVIFLY» · 167740 «GRAVIFLY» · 207761 «GRAVIFLY» | phone | ···5388 | LA UNION | 971 |
| 96165 | 3 | 96165 «Unimarket» · 100837 «TELE VARIEDADES  JV» · 520562 «PRO CLICK» | co_upload | ···2854 · ···3633 · ···7009 | BOGOTA | 963 |
| 54262 | 3 | 54262 «Stockeado Andrey Business» · 64834 «Stockeado + Andrey Busines» · 155501 «Fabricalzado» | phone | ···1381 | BOGOTA, BUCARAMANGA, FLO · BOGOTA, FLORIDABL | 576 |
| 121731 | 3 | 121731 «TecnoGar» · 166172 «TecnoGar» · 449814 «Innovatec» | phone+co_upload | ···3951 · ···6868 | BOGOTA, GIRON | 563 |
| 3242 | 3 | 3242 «AMERCAR» · 272469 «FERJOR» · 816936 «AMERCAR LABORATORIO» | phone+co_upload | ···5343 · ···7988 | BOGOTA · BOGOTA, CALI · BOGOTA, CALI, MEDELL | 367 |
| 36055 | 3 | 36055 «» · 51913 «Fayevaonline@gmail.com» · 151319 «» | phone+co_upload | ···0789 · ···7913 | BOGOTA | 349 |
| 5381 | 3 | 5381 «BELLEZA PRO» · 121975 «BELLEZA PRO» · 264884 «Asiati» | phone | ···2221 | BARRANQUILLA, BOGOTA, LA · BARRANQUILLA, BOG | 279 |

## 5b. Evidencia de catálogo (sg-v2)

| parejas de cuentas con foto o archivo en común | … con ≥ 1 foto exacta en común | … con ≥ 1 listado idéntico (foto + precio + título) | … con ≥ 1 co-subida | … con ≥ 2 | … con ≥ 3 (enlace `co_upload`) |
|---:|---:|---:|---:|---:|---:|
| 9,005 | 8,995 | 421 | 169 | 112 | 94 |

Co-subida = mismo pHash exacto (de un pHash de ≤ 10 cuentas) o mismo archivo original de nombre no genérico, con las primeras subidas de las galerías a ≤ 600 s; cada cifra cuenta productos del lado con menos. Enlaces por catálogo: `co_upload` 94, `name_catalog` 81.

| cuenta A | cuenta B | enlace | nombre común | fotos en común | listados idénticos | co-subidas | mediana Δt co-subida (s) |
|---|---|---|---|---:|---:|---:|---:|
| 43728 «impor house» | 144205 «Oh Homie» | `co_upload` |  | 737 | 574 | 523 | 20 |
| 73779 «A Tu Mano Bodega» | 215864 «Multinicho Store» | `co_upload` |  | 703 | 651 | 411 | 30 |
| 37945 «MejorOnline» | 796149 «» | `co_upload` |  | 354 | 316 | 351 | 250 |
| 39512 «De Compras» | 78620 «Colombia Hogar» | `co_upload` |  | 273 | 239 | 196 | 40 |
| 245830 «IPBK MOTORS» | 245925 «IPBK_MOTORS» | `co_upload` |  | 150 | 135 | 149 | 5 |
| 78620 «Colombia Hogar» | 125258 «Shop Colombia» | `co_upload` |  | 241 | 216 | 148 | 54 |
| 39512 «De Compras» | 125258 «Shop Colombia» | `co_upload` |  | 237 | 209 | 136 | 54 |
| 216010 «Hornet Shop» | 553114 «» | `co_upload` |  | 186 | 175 | 115 | 19 |
| 179249 «» | 308761 «CLICKSTORE» | `co_upload` |  | 740 | 635 | 108 | 77 |
| 35040 «DTS IMPORTADORES» | 298547 «DTS IMPORTADORES» | `co_upload` |  | 114 | 65 | 107 | 2 |
| 85343 «Geeka Market» | 537179 «Igniz Technology» | `co_upload` |  | 240 | 236 | 104 | 16 |
| 38537 «Bogoclock» | 177132 «BOGOCLOCK» | `co_upload` |  | 126 | 93 | 85 | 263 |
| 281694 «LIFE & NATURA» | 281764 «Nutravida» | `co_upload` |  | 127 | 23 | 76 | 19 |
| 39300 «1986Hits» | 143599 «» | `co_upload` |  | 97 | 37 | 62 | 286 |
| 205052 «LIFE & NATURA» | 281694 «LIFE & NATURA» | `co_upload` |  | 123 | 34 | 58 | 26 |
| 166172 «TecnoGar» | 449814 «Innovatec» | `co_upload` |  | 69 | 56 | 54 | 110 |
| 205052 «LIFE & NATURA» | 281764 «Nutravida» | `co_upload` |  | 154 | 23 | 54 | 36 |
| 184231 «ALUCASA» | 220482 «ALUCASA» | `co_upload` |  | 75 | 15 | 51 | 126 |
| 85343 «Geeka Market» | 216010 «Hornet Shop» | `co_upload` |  | 183 | 169 | 46 | 28 |
| 95718 «DISTRIBUCIONES ROMAN S» | 178340 «Distribuciones Román» | `co_upload` |  | 73 | 45 | 46 | 137 |
| 85343 «Geeka Market» | 553114 «» | `co_upload` |  | 170 | 156 | 44 | 33 |
| 121731 «TecnoGar» | 166172 «TecnoGar» | `co_upload` |  | 51 | 26 | 42 | 44 |
| 3598 «Compras de Verdad» | 10929 «» | `co_upload` |  | 58 | 36 | 41 | 16 |
| 13704 «TIENDA OSHOP» | 38930 «Tienda Setatronix» | `co_upload` |  | 54 | 18 | 36 | 22 |
| 109032 «GGP» | 333643 «Boost Drop» | `co_upload` |  | 122 | 103 | 35 | 102 |
| 10929 «» | 88099 «IMPORTADORA A&N» | `co_upload` |  | 57 | 10 | 32 | 253 |
| 289273 «Distribuidora Suple UP» | 350805 «Alma Verde Naturals» | `co_upload` |  | 96 | 56 | 32 | 390 |
| 5935 «» | 109032 «GGP» | `co_upload` |  | 118 | 85 | 30 | 226 |
| 3598 «Compras de Verdad» | 48587 «Importadora Internacio» | `co_upload` |  | 45 | 12 | 28 | 230 |
| 3598 «Compras de Verdad» | 88099 «IMPORTADORA A&N» | `co_upload` |  | 42 | 6 | 25 | 240 |
| 28373 «Ventas Margarita» | 553764 «Ventas JP» | `co_upload` |  | 78 | 25 | 22 | 191 |
| 48587 «Importadora Internacio» | 88099 «IMPORTADORA A&N» | `co_upload` |  | 37 | 12 | 22 | 8 |
| 121731 «TecnoGar» | 449814 «Innovatec» | `co_upload` |  | 32 | 19 | 21 | 161 |
| 33580 «On.L1ne» | 112177 «» | `co_upload` |  | 34 | 17 | 20 | 276 |
| 350805 «Alma Verde Naturals» | 355798 «Distribuidora Alma Ver» | `co_upload` |  | 114 | 21 | 20 | 324 |
| 10929 «» | 48587 «Importadora Internacio» | `co_upload` |  | 42 | 4 | 19 | 331 |
| 288741 «bodega fitovit App fác» | 639381 «» | `co_upload` |  | 35 | 23 | 17 | 51 |
| 157733 «MAEVA SHOP» | 174332 «PERLAZA SHOP» | `co_upload` |  | 52 | 32 | 16 | 87 |
| 5935 «» | 333643 «Boost Drop» | `co_upload` |  | 162 | 118 | 15 | 114 |
| 290771 «Cero Tabú Sexshop» | 859966 «DeseOculto» | `co_upload` |  | 214 | 127 | 15 | 263 |
| 537179 «Igniz Technology» | 553114 «» | `co_upload` |  | 163 | 148 | 15 | 5 |
| 12108 «Alanashop» | 44131 «GAMUSHOP» | `co_upload` |  | 0 | 0 | 14 | 172 |
| 33672 «» | 221445 «Hecho con amor» | `co_upload` |  | 23 | 15 | 14 | 502 |
| 174332 «PERLAZA SHOP» | 269883 «Discomercial» | `co_upload` |  | 37 | 28 | 14 | 232 |
| 34004 «» | 394103 «» | `co_upload` |  | 85 | 11 | 13 | 90 |
| 600636 «ariastore» | 804772 «YULSTORE» | `co_upload` |  | 19 | 6 | 13 | 169 |
| 5076 «GRAVIFLY» | 207761 «GRAVIFLY» | `co_upload` |  | 94 | 1 | 12 | 360 |
| 216010 «Hornet Shop» | 537179 «Igniz Technology» | `co_upload` |  | 169 | 159 | 11 | 7 |
| 322336 «Andreina Briceño» | 472000 «Natural One World» | `co_upload` |  | 72 | 67 | 11 | 183 |
| 74030 «BERTHA OCAMPO» | 74094 «Teleproductos Bogotá» | `co_upload` |  | 14 | 11 | 10 | 102 |
| 13615 «Emdel Colombia Mayoris» | 13657 «Tus Machetes Online» | `co_upload` |  | 66 | 21 | 9 | 248 |
| 157733 «MAEVA SHOP» | 269883 «Discomercial» | `co_upload` |  | 41 | 28 | 9 | 163 |
| 302619 «Alimentos Nutricionale» | 348116 «Alimentos Nutricionale» | `co_upload` |  | 46 | 37 | 9 | 59 |
| 346800 «Distribuidora explora » | 346940 «Distribuidora Explora » | `co_upload` |  | 50 | 4 | 9 | 111 |
| 75 «TIENDAS TOP» | 174332 «PERLAZA SHOP» | `co_upload` |  | 43 | 26 | 8 | 18 |
| 2775 «CARDI COMERCIALIZADORA» | 671538 «CARDI COMERCIALIZADORA» | `co_upload` |  | 13 | 8 | 8 | 123 |
| 5076 «GRAVIFLY» | 167740 «GRAVIFLY» | `co_upload` |  | 32 | 3 | 8 | 312 |
| 24933 «DEMIN» | 29544 «Eveluc Store» | `co_upload` |  | 13 | 0 | 8 | 2 |
| 29544 «Eveluc Store» | 32477 «STEVEN STORE» | `co_upload` |  | 19 | 1 | 7 | 2 |
| 34338 «» | 74094 «Teleproductos Bogotá» | `co_upload` |  | 11 | 6 | 7 | 224 |
| 111667 «» | 667801 «» | `co_upload` |  | 10 | 4 | 7 | 103 |
| 320651 «Sex Love Potion» | 472000 «Natural One World» | `co_upload` |  | 78 | 59 | 7 | 204 |
| 75 «TIENDAS TOP» | 157733 «MAEVA SHOP» | `co_upload` |  | 45 | 22 | 6 | 129 |
| 75 «TIENDAS TOP» | 269883 «Discomercial» | `co_upload` |  | 40 | 15 | 6 | 210 |
| 839 «CALISHOP» | 62086 «XPACEFY» | `co_upload` |  | 12 | 4 | 6 | 156 |
| 6606 «Quality Tienda» | 677046 «» | `co_upload` |  | 78 | 45 | 6 | 127 |
| 36055 «» | 151319 «» | `co_upload` |  | 28 | 11 | 6 | 220 |
| 42478 «TV MARKET ONLINE» | 72962 «Tu San Victorino» | `co_upload` |  | 43 | 34 | 6 | 60 |
| 92800 «» | 204867 «SHOPLIC MARKET» | `co_upload` |  | 60 | 29 | 6 | 192 |
| 320651 «Sex Love Potion» | 322336 «Andreina Briceño» | `co_upload` |  | 67 | 53 | 6 | 254 |
| 775799 «Nexion tech» | 797942 «NEOTEC TECH» | `co_upload` |  | 16 | 10 | 6 | 4 |
| 3242 «AMERCAR» | 272469 «FERJOR» | `co_upload` |  | 14 | 4 | 5 | 220 |
| 19953 «» | 30954 «» | `co_upload` |  | 4 | 0 | 5 | 1 |
| 27771 «tienda la herramienta» | 62086 «XPACEFY» | `co_upload` |  | 9 | 4 | 5 | 269 |
| 29544 «Eveluc Store» | 280688 «» | `co_upload` |  | 6 | 1 | 5 | 61 |
| 96165 «Unimarket» | 520562 «PRO CLICK» | `co_upload` |  | 49 | 25 | 5 | 525 |
| 167740 «GRAVIFLY» | 207761 «GRAVIFLY» | `co_upload` |  | 28 | 4 | 5 | 285 |
| 322336 «Andreina Briceño» | 548225 «Rossy cosmetics» | `co_upload` |  | 21 | 14 | 5 | 325 |
| 386113 «Naturals Productos SAS» | 538860 «» | `co_upload` |  | 67 | 47 | 5 | 21 |
| 96165 «Unimarket» | 100837 «TELE VARIEDADES  JV» | `co_upload` |  | 44 | 29 | 4 | 466 |

## 6b. Frente a `sg-v1` (mismas cuentas, en memoria)

| versión | identidades | grupos con ≥ 2 cuentas | cuentas en esos grupos | cuentas sobrantes |
|---|---:|---:|---:|---:|
| `sg-v1` | 7,906 | 115 | 249 | 134 |
| `sg-v2` | 7,829 | 169 | 380 | 211 |

`sg-v2` une 77 identidades de `sg-v1` en otras: 151 cuentas cambian de grupo, 107 parejas de cuentas pasan a ser el mismo proveedor y 0 dejan de serlo. Grupos que crecen o aparecen: 63.

| group_id | cuentas | cuentas «tienda» | reasons | listados activos |
|---|---:|---:|---:|---:|
| 75 | 4 | 75 «TIENDAS TOP» · 157733 «MAEVA SHOP» · 174332 «PERLAZA SHOP» · 269883 «Discomercial» | co_upload | 1,124 |
| 3598 | 4 | 3598 «Compras de Verdad» · 10929 «» · 48587 «Importadora Internac» · 88099 «IMPORTADORA A&N» | phone+co_upload | 1,464 |
| 23987 | 4 | 23987 «PERFUMERIA MAYORISTA» · 513124 «Perfumeria Mayorista» · 537023 «Perfumeria Imperio» · 608117 «Perfumeria Mayorista» | phone+name_city+name_catalog | 960 |
| 24933 | 4 | 24933 «DEMIN» · 29544 «Eveluc Store» · 32477 «STEVEN STORE» · 280688 «» | co_upload | 334 |
| 33672 | 4 | 33672 «» · 52203 «» · 221445 «Hecho con amor» · 249352 «» | phone+co_upload+name_catalog | 526 |
| 34338 | 4 | 34338 «» · 34424 «Teleproductos Bogotá» · 74030 «BERTHA OCAMPO» · 74094 «Teleproductos Bogotá» | co_upload | 237 |
| 85343 | 4 | 85343 «Geeka Market» · 216010 «Hornet Shop» · 537179 «Igniz Technology» · 553114 «» | co_upload | 1,483 |
| 839 | 3 | 839 «CALISHOP» · 27771 «tienda la herramient» · 62086 «XPACEFY» | co_upload | 272 |
| 3242 | 3 | 3242 «AMERCAR» · 272469 «FERJOR» · 816936 «AMERCAR LABORATORIO» | phone+co_upload | 367 |
| 5935 | 3 | 5935 «» · 109032 «GGP» · 333643 «Boost Drop» | phone+co_upload | 1,910 |
| 30427 | 3 | 30427 «GHORA MASTER» · 138738 «GHORA MASTER» · 147789 «GHORA MASTER» | name_city+name_catalog | 112 |
| 36055 | 3 | 36055 «» · 51913 «Fayevaonline@gmail.c» · 151319 «» | phone+co_upload | 349 |
| 39512 | 3 | 39512 «De Compras» · 78620 «Colombia Hogar» · 125258 «Shop Colombia» | co_upload | 1,169 |
| 96165 | 3 | 96165 «Unimarket» · 100837 «TELE VARIEDADES  JV» · 520562 «PRO CLICK» | co_upload | 963 |
| 121731 | 3 | 121731 «TecnoGar» · 166172 «TecnoGar» · 449814 «Innovatec» | phone+co_upload | 563 |
| 216262 | 3 | 216262 «SEENCOM FITOVIT» · 288741 «bodega fitovit App f» · 639381 «» | phone+co_upload | 215 |
| 302330 | 3 | 302330 «IMPORTACIONES LUJAN» · 303430 «IMPORTACIONES TAMAYO» · 303448 «IMPORTACIONES LOPEZ» | co_upload | 51 |
| 579070 | 3 | 579070 «Nature Market» · 641228 «» · 891839 «» | name_catalog | 79 |
| 6606 | 2 | 6606 «Quality Tienda» · 677046 «» | co_upload | 805 |
| 7689 | 2 | 7689 «Distri Shop RML» · 73017 «A1Click» | co_upload | 373 |
| 12108 | 2 | 12108 «Alanashop» · 44131 «GAMUSHOP» | co_upload | 7,021 |
| 13615 | 2 | 13615 «Emdel Colombia Mayor» · 13657 «Tus Machetes Online» | co_upload | 1,802 |
| 13704 | 2 | 13704 «TIENDA OSHOP» · 38930 «Tienda Setatronix» | co_upload | 553 |
| 14341 | 2 | 14341 «MODA LANDAZURY» · 480734 «MODA LANDAZURY» | name_catalog | 15 |
| 15048 | 2 | 15048 «DIGYTAL COLOMBIA» · 22728 «Megabodega» | co_upload | 392 |
| 17425 | 2 | 17425 «NITROX DETAILING» · 247450 «» | name_catalog | 13 |
| 19662 | 2 | 19662 «Ecomlab Desarrollos» · 742176 «NutraNova Labs» | co_upload | 148 |
| 19953 | 2 | 19953 «» · 30954 «» | co_upload | 346 |
| 22984 | 2 | 22984 «UNMERCO» · 556521 «» | name_catalog | 96 |
| 28373 | 2 | 28373 «Ventas Margarita» · 553764 «Ventas JP» | co_upload | 745 |
| 33580 | 2 | 33580 «On.L1ne» · 112177 «» | co_upload | 338 |
| 33942 | 2 | 33942 «Praie Vestidos de Ba» · 696385 «PRAIE VESTIDOS DE BA» | name_catalog | 2 |
| 34004 | 2 | 34004 «» · 394103 «» | co_upload | 912 |
| 37945 | 2 | 37945 «MejorOnline» · 796149 «» | co_upload | 798 |
| 39300 | 2 | 39300 «1986Hits» · 143599 «» | co_upload | 971 |
| 43728 | 2 | 43728 «impor house» · 144205 «Oh Homie» | co_upload | 2,844 |
| 45331 | 2 | 45331 «DEROCHA STORE SAS» · 147195 «Wopi Bodega» | name_catalog | 2,034 |
| 65138 | 2 | 65138 «Shine, Babe!» · 65192 «SHINE, BABE!» | name_catalog | 10 |
| 73779 | 2 | 73779 «A Tu Mano Bodega» · 215864 «Multinicho Store» | co_upload | 2,150 |
| 73880 | 2 | 73880 «winLab proveedor» · 359644 «» | name_catalog | 9 |
| 78900 | 2 | 78900 «One tech» · 466513 «» | co_upload | 358 |
| 92800 | 2 | 92800 «» · 204867 «SHOPLIC MARKET» | co_upload | 467 |
| 101559 | 2 | 101559 «TECHNOCAR COLOMBIA» · 434827 «TECHNOCAR» | name_catalog | 11 |
| 111667 | 2 | 111667 «» · 667801 «» | co_upload | 578 |
| 114790 | 2 | 114790 «king Jackets COL» · 268744 «» | name_catalog | 58 |
| 179249 | 2 | 179249 «» · 308761 «CLICKSTORE» | co_upload | 1,992 |
| 195754 | 2 | 195754 «TIENDA NIIX» · 263354 «VYLEX» | name_catalog | 266 |
| 198801 | 2 | 198801 «DoviCenter» · 303552 «Kawaii en línea» | name_catalog | 178 |
| 220021 | 2 | 220021 «innovatech» · 668029 «innovatech colombia» | name_catalog | 291 |
| 233507 | 2 | 233507 «GOLVER IMPORTACIÓNES» · 443066 «golver importaciones» | name_catalog | 33 |
| 260567 | 2 | 260567 «mamamia» · 617193 «dulcemybaby» | co_upload | 319 |
| 290771 | 2 | 290771 «Cero Tabú Sexshop» · 859966 «DeseOculto» | co_upload | 1,041 |
| 316285 | 2 | 316285 «K-PRICHOS N.T.L» · 719806 «Multimarcas Capricho» | name_catalog | 32 |
| 348182 | 2 | 348182 «» · 979968 «Kamelia Shop» | name_catalog | 177 |
| 367888 | 2 | 367888 «RIMA» · 418080 «» | co_upload | 122 |
| 386113 | 2 | 386113 «Naturals Productos S» · 538860 «» | co_upload | 289 |
| 405624 | 2 | 405624 «AGUA DULCE» · 418066 «IRGUS» | name_catalog | 29 |
| 409447 | 2 | 409447 «IMPERIUM» · 502547 «» | name_catalog | 527 |
| 414601 | 2 | 414601 «Joyas Nicols» · 504849 «JOYAS NICOL´S» | name_catalog | 40 |
| 514281 | 2 | 514281 «Laboratorio Distrina» · 918689 «Laboratorio Distrina» | name_catalog | 60 |

## 7. Efecto sobre el build `cv2.8` (listados activos de hoy)

| n_suppliers guardado | clústeres | candidatos | con cuentas de una misma identidad | … candidatos | pasan de > 2 cuentas a ≤ 2 identidades | quedan en 1 identidad |
|---|---:|---:|---:|---:|---:|---:|
| 1 | 117,386 | 64,669 | 4,649 | 1,532 | 632 | 4,649 |
| 2 | 16,122 | 761 | 1,770 | 45 | 1,770 | 0 |
| 3 | 4,604 | 0 | 819 | 0 | 0 | 0 |
| 4 | 1,807 | 0 | 465 | 0 | 0 | 0 |
| 5 | 987 | 0 | 335 | 0 | 0 | 0 |
| 6 | 516 | 0 | 206 | 0 | 0 | 0 |
| > 6 | 1,043 | 0 | 579 | 0 | 0 | 0 |

`n_suppliers` guardado = cuentas del build (anterior a la identidad); las cuentas se recuentan con los listados activos de hoy. En la fila 2, «con cuentas de una misma identidad» = clústeres de 2 proveedores que son **uno**.

| cluster_id | cuentas (una identidad) |
|---|---:|
| 610116 | 115 «Resiland» · 227772 «Resiland» |
| 610117 | 115 «Resiland» · 227772 «Resiland» |
| 610268 | 115 «Resiland» · 227772 «Resiland» |
| 610333 | 115 «Resiland» · 227772 «Resiland» |
| 610349 | 115 «Resiland» · 227772 «Resiland» |
| 610489 | 115 «Resiland» · 227772 «Resiland» |
| 610613 | 115 «Resiland» · 227772 «Resiland» |
| 611069 | 115 «Resiland» · 227772 «Resiland» |
| 611934 | 115 «Resiland» · 227772 «Resiland» |
| 611945 | 9566 «Hepa Tecnología» · 9878 «Hepa Tecnología» |
| 612092 | 115 «Resiland» · 227772 «Resiland» |
| 612248 | 3242 «AMERCAR» · 272469 «FERJOR» |
| 612535 | 8897 «Goa Tienda ONline» · 124150 «Importaciones Goa» |
| 612675 | 115 «Resiland» · 227772 «Resiland» |
| 612929 | 839 «CALISHOP» · 27771 «tienda la herramienta» |

## 9. `cv2.8`: k con `sg-v1` → k con `sg-v2` (listados vendibles activos de hoy)

| k antes \ k después | 1 | 2 | 3 | 4 | 5 | 6 | > 6 | clústeres | candidatos | bajan de k | … candidatos | llegan a k = 1 | … no candidatos hoy | de > 2 a ≤ 2 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | 114,377 | 0 | 0 | 0 | 0 | 0 | 0 | 114,377 | 63,707 | 0 | 0 | 0 | 0 | 0 |
| 2 | 2,705 | 14,879 | 0 | 0 | 0 | 0 | 0 | 17,584 | 1,658 | 2,705 | 917 | 2,705 | 1,788 | 0 |
| 3 | 206 | 1,061 | 3,972 | 0 | 0 | 0 | 0 | 5,239 | 52 | 1,267 | 52 | 206 | 173 | 1,267 |
| 4 | 98 | 130 | 520 | 1,422 | 0 | 0 | 0 | 2,170 | 13 | 748 | 13 | 98 | 86 | 228 |
| 5 | 0 | 52 | 96 | 296 | 703 | 0 | 0 | 1,147 | 0 | 444 | 0 | 0 | 0 | 52 |
| 6 | 0 | 0 | 15 | 74 | 220 | 351 | 0 | 660 | 0 | 309 | 0 | 0 | 0 | 0 |
| > 6 | 0 | 0 | 1 | 15 | 64 | 165 | 1,043 | 1,288 | 0 | 752 | 0 | 0 | 0 | 0 |
| **total** |  |  |  |  |  |  |  | 142,465 | 65,430 | 6,225 | 982 | 3,009 | 2,047 | 1,547 |

k = identidades distintas entre las cuentas con listados vendibles activos hoy del clúster (las dos agrupaciones sobre las mismas cuentas y los mismos listados). «candidatos» = `winners_v2.is_candidate` guardado del build; no se vuelve a puntuar: si un clúster que llega a k = 1 pasaría la FDR **no se mide** aquí.

| cluster_id | k antes | k después | candidato hoy | cuentas |
|---|---:|---:|---:|---:|
| 610710 | 2 | 1 | no | 839 «CALISHOP» · 27771 «tienda la herramie» |
| 611429 | 2 | 1 | no | 5935 «» · 333643 «Boost Drop» |
| 611430 | 2 | 1 | no | 5935 «» · 333643 «Boost Drop» |
| 611728 | 2 | 1 | no | 3598 «Compras de Verdad» · 10929 «» · 48587 «Importadora Intern» |
| 611734 | 2 | 1 | no | 3598 «Compras de Verdad» · 10929 «» · 48587 «Importadora Intern» |
| 611736 | 2 | 1 | sí | 3598 «Compras de Verdad» · 48587 «Importadora Intern» · 88099 «IMPORTADORA A&N» |
| 612248 | 2 | 1 | sí | 3242 «AMERCAR» · 272469 «FERJOR» |
| 612929 | 2 | 1 | sí | 839 «CALISHOP» · 27771 «tienda la herramie» |
| 613629 | 2 | 1 | no | 5935 «» · 333643 «Boost Drop» |
| 613776 | 2 | 1 | no | 15048 «DIGYTAL COLOMBIA» · 22728 «Megabodega» |
| 613818 | 2 | 1 | no | 6606 «Quality Tienda» · 677046 «» |
| 614030 | 2 | 1 | no | 5935 «» · 333643 «Boost Drop» |
| 614094 | 2 | 1 | no | 13615 «Emdel Colombia May» · 13657 «Tus Machetes Onlin» |
| 614175 | 2 | 1 | no | 10929 «» · 48587 «Importadora Intern» |
| 614243 | 2 | 1 | no | 5935 «» · 333643 «Boost Drop» |
| 614364 | 2 | 1 | sí | 22984 «UNMERCO» · 556521 «» |
| 614394 | 2 | 1 | no | 5935 «» · 333643 «Boost Drop» |
| 614398 | 2 | 1 | sí | 5935 «» · 333643 «Boost Drop» |
| 615004 | 2 | 1 | no | 24933 «DEMIN» · 29544 «Eveluc Store» |
| 615083 | 2 | 1 | sí | 17425 «NITROX DETAILING» · 247450 «» |
