# Identidad de proveedor `sg-v3` — informe de `build_supplier_groups`

- Generado: 2026-09-30 15:26 (hora local) · BD `mse_dev` · 8,181 cuentas en `suppliers` al leer · agrupación en 17.2 s (evidencia de catálogo: 10,361 parejas de cuentas con una foto o un archivo en común, 9.8 s) (catálogo espejo: 7,583 parejas de cuentas con un listado casi igual, 5.5 s)
- Comando: `py manage.py build_supplier_groups --version sg-v3 --compare-version sg-v2`
- Reglas: `services/supplier_identity.GROUPINGS['sg-v3']` = `{"version": "sg-v3", "link_phone": true, "link_url": true, "link_name": "strong", "max_phone_share": 4, "max_url_share": 4, "max_name_share": 4, "max_person_share": 10, "link_co_upload": 3, "co_upload_window_s": 600, "max_photo_share": 10, "min_title_similarity": 0.7, "link_name_catalog": true, "migration_max_id_gap": 20, "link_mirror": true, "mirror_min_title_jaccard": 0.8, "mirror_max_price_diff": 0.03, "mirror_max_listing_share": 4, "mirror_photo_max_hamming": 4, "mirror_min_listings": 3, "mirror_min_frac": 0.3, "mirror_stock_twins": 3, "mirror_stock_min": 20, "mirror_stock_round": 50, "mirror_co_upload": 1, "mirror_support_person": true, "mirror_min_frac_name": 0.1}`
- Teléfonos enmascarados (4 últimos dígitos). Listados activos = `products` activos de tipo PRODUCT de la cuenta, hoy.

## 1. Cobertura de las señales

| señal | cuentas con dato | % |
|---|---:|---:|
| teléfono válido | 2,715 | 33.2 % |
| URL de tienda útil (sin excluidas) | 249 | 3.0 % |
| nombre de tienda útil | 5,019 | 61.3 % |
| … distintivo (no una sola palabra genérica) | 4,962 | 60.7 % |
| ciudad | 3,020 | 36.9 % |
| persona de contacto | 8,082 | 98.8 % |
| … no genérica (no nombre de pila común ni > 10 cuentas) | 4,154 | 50.8 % |
| **total de cuentas** | 8,181 | 100 % |

## 2. Claves compartidas, hubs y exclusiones

| clave | valores compartidos por ≥ 2 cuentas | cuentas implicadas | máx. cuentas por valor |
|---|---:|---:|---:|
| teléfono | 90 | 192 | 4 |
| URL | 2 | 4 | 2 |
| nombre de tienda | 170 | 367 | 5 |

- Hubs de teléfono (> 4 cuentas, no enlazan): ninguno
- Hubs de URL (> 4 cuentas, no enlazan): ninguno
- Hubs de nombre (> 4 cuentas, no enlazan): `bodega` (5); `nova` (5)
- URLs descartadas antes de enlazar: `app.dropi.co` 67; `(sin dominio / inválida)` 16; `app.seventyblock.com` 1; `app.vendeovende.com` 1 (los enlaces de registro de afiliado apuntan a la propia cuenta, no a una tienda).
- Enlaces por nombre bloqueados: 12 con la misma persona pero de nombre genérico y sin ciudad en común con nombre distintivo; 4 con ciudad en común pero nombre de tienda de una sola palabra genérica.
- No se usan como señal: bodegas compartidas (`warehouse_product`), categoría, plan, logo.

## 3. Grupos resultantes

| cuentas | identidades | grupos con ≥ 2 cuentas | cuentas en esos grupos | cuentas sobrantes | % sobrantes | tamaños (cuentas: grupos) |
|---:|---:|---:|---:|---:|---:|---:|
| 8,181 | 7,941 | 190 | 430 | 240 | 2.9 % | 2: 156, 3: 21, 4: 10, 5: 3 |

Enlaces por tipo (pares de cuentas enlazados): phone 117, url 2, name_person 24, name_city 35, co_upload 97, name_catalog 84, catalog_mirror 110

## 4. Distribución por `reason` (una fila por cuenta)

| reason | qué significa | cuentas | % de las cuentas agrupadas |
|---|---|---:|---:|
| `phone` | mismo teléfono | 192 | 44.7 % |
| `url` | misma URL de tienda | 0 | 0.0 % |
| `name_person` | mismo nombre de tienda + persona | 28 | 6.5 % |
| `name_city` | mismo nombre de tienda + ciudad | 27 | 6.3 % |
| `co_upload` | productos subidos a la vez con la misma foto o archivo (sg-v2) | 88 | 20.5 % |
| `name_catalog` | nombre común (tienda o persona) + catálogo en común (sg-v2) | 49 | 11.4 % |
| `catalog_mirror` | catálogo espejo (mismo título y precio) + stock, co-subida o nombre (sg-v3) | 46 | 10.7 % |
| `self` | cuenta sola | 7,751 | — |

`reason` de una cuenta = su enlace más fuerte con otra del grupo (teléfono > URL > nombre + persona > nombre + ciudad). Grupos con ≥ 2 cuentas según el enlace más débil que contienen: phone 46, url 1, name_person 10, name_city 5, co_upload 21, name_catalog 33, catalog_mirror 74.

## 5. Los 20 grupos mayores (por cuentas y listados activos)

| group_id | cuentas | cuentas «tienda» | reasons | teléfonos | ciudades | listados activos |
|---|---:|---:|---:|---:|---:|---:|
| 205052 | 5 | 205052 «LIFE & NATURA» · 281694 «LIFE & NATURA» · 281764 «Nutravida» · 346800 «Distribuidora explora tu v» · 346940 «Distribuidora Explora Tu V» | phone+name_city | ···3796 · ···6362 | BOGOTA | 1,255 |
| 320651 | 5 | 320651 «Sex Love Potion» · 322336 «Andreina Briceño» · 434757 «» · 472000 «Natural One World» · 548225 «Rossy cosmetics» | phone+catalog_mirror | ···0259 | BOGOTA | 579 |
| 300238 | 5 | 300238 «IMPORTACIONES MORALES» · 302330 «IMPORTACIONES LUJAN» · 303392 «IMPORTATACIONES ARISTI» · 303430 «IMPORTACIONES TAMAYO» · 303448 «IMPORTACIONES LOPEZ» | phone+co_upload | ···2685 | MEDELLIN | 89 |
| 85343 | 4 | 85343 «Geeka Market» · 216010 «Hornet Shop» · 537179 «Igniz Technology» · 553114 «» | co_upload | ···2576 · ···3457 · ···4563 | BOGOTA | 1,577 |
| 3598 | 4 | 3598 «Compras de Verdad» · 10929 «» · 48587 «Importadora Internacional » · 88099 «IMPORTADORA A&N» | phone+co_upload | ···2574 · ···7880 | BOGOTA | 1,562 |
| 75 | 4 | 75 «TIENDAS TOP» · 157733 «MAEVA SHOP» · 174332 «PERLAZA SHOP» · 269883 «Discomercial» | co_upload | ···2615 · ···3674 · ···6978 · ···7051 | CALI | 1,209 |
| 23987 | 4 | 23987 «PERFUMERIA MAYORISTA» · 513124 «Perfumeria Mayorista» · 537023 «Perfumeria Imperio» · 608117 «Perfumeria Mayorista» | phone+name_city+name_catalog | ···1178 · ···3779 · ···6913 | BOGOTA · BOGOTA, CALI | 1,011 |
| 289273 | 4 | 289273 «Distribuidora Suple UP» · 333058 «Distribuidora Suple UP» · 350805 «Alma Verde Naturals» · 355798 «Distribuidora Alma Verde N» | phone+name_person | ···2263 | VILLAVICENCIO | 852 |
| 33672 | 4 | 33672 «» · 52203 «» · 221445 «Hecho con amor» · 249352 «» | phone+co_upload+name_catalog | ···4462 · ···9319 | BOGOTA | 554 |
| 36055 | 4 | 36055 «» · 51913 «Fayevaonline@gmail.com» · 151319 «» · 475585 «» | phone+co_upload | ···0789 · ···7913 | BOGOTA | 417 |
| 24933 | 4 | 24933 «DEMIN» · 29544 «Eveluc Store» · 32477 «STEVEN STORE» · 280688 «» | co_upload | ···0243 · ···3941 · ···6587 | BOGOTA | 359 |
| 4203 | 4 | 4203 «» · 33977 «» · 434826 «Importadora de Belleza» · 442804 «IMPORTADORA DE BELLEZA» | phone | ···6710 | BARRANQUILLA, BOGOTA, ME · MEDELLIN | 314 |
| 34338 | 4 | 34338 «» · 34424 «Teleproductos Bogotá» · 74030 «BERTHA OCAMPO» · 74094 «Teleproductos Bogotá» | co_upload | ···3638 · ···5861 · ···6528 | BOGOTA | 258 |
| 5935 | 3 | 5935 «» · 109032 «GGP» · 333643 «Boost Drop» | phone+co_upload | ···5244 · ···6295 | BOGOTA | 2,028 |
| 39512 | 3 | 39512 «De Compras» · 78620 «Colombia Hogar» · 125258 «Shop Colombia» | co_upload | ···5775 · ···8574 · ···9192 | BOGOTA | 1,252 |
| 5076 | 3 | 5076 «GRAVIFLY» · 167740 «GRAVIFLY» · 207761 «GRAVIFLY» | phone | ···5388 | LA UNION | 1,058 |
| 96165 | 3 | 96165 «Unimarket» · 100837 «TELE VARIEDADES  JV» · 520562 «PRO CLICK» | co_upload | ···2854 · ···3633 · ···7009 | BOGOTA | 1,021 |
| 54262 | 3 | 54262 «Stockeado Andrey Business» · 64834 «Stockeado + Andrey Busines» · 155501 «Fabricalzado» | phone | ···1381 | BOGOTA, BUCARAMANGA, FLO · BOGOTA, FLORIDABL | 614 |
| 121731 | 3 | 121731 «TecnoGar» · 166172 «TecnoGar» · 449814 «Innovatec» | phone+co_upload | ···3951 · ···6868 | BOGOTA, GIRON | 608 |
| 302619 | 3 | 302619 «Alimentos Nutricionales Na» · 348116 «Alimentos Nutricionales Na» · 768955 «» | phone+catalog_mirror | ···4374 | BOGOTA | 488 |

## 5b. Evidencia de catálogo (sg-v2)

| parejas de cuentas con foto o archivo en común | … con ≥ 1 foto exacta en común | … con ≥ 1 listado idéntico (foto + precio + título) | … con ≥ 1 co-subida | … con ≥ 2 | … con ≥ 3 (enlace `co_upload`) |
|---:|---:|---:|---:|---:|---:|
| 10,361 | 10,353 | 463 | 179 | 123 | 97 |

Co-subida = mismo pHash exacto (de un pHash de ≤ 10 cuentas) o mismo archivo original de nombre no genérico, con las primeras subidas de las galerías a ≤ 600 s; cada cifra cuenta productos del lado con menos. Enlaces por catálogo: `co_upload` 97, `name_catalog` 84.

| cuenta A | cuenta B | enlace | nombre común | fotos en común | listados idénticos | co-subidas | mediana Δt co-subida (s) |
|---|---|---|---|---:|---:|---:|---:|
| 43728 «impor house» | 144205 «Oh Homie» | `co_upload` |  | 904 | 703 | 616 | 18 |
| 73779 «A Tu Mano Bodega» | 215864 «Multinicho Store» | `co_upload` |  | 861 | 802 | 482 | 27 |
| 37945 «MejorOnline» | 796149 «» | `co_upload` |  | 400 | 377 | 380 | 251 |
| 39512 «De Compras» | 78620 «Colombia Hogar» | `co_upload` |  | 328 | 290 | 220 | 39 |
| 245830 «IPBK MOTORS» | 245925 «IPBK_MOTORS» | `co_upload` |  | 184 | 165 | 173 | 5 |
| 78620 «Colombia Hogar» | 125258 «Shop Colombia» | `co_upload` |  | 289 | 258 | 168 | 54 |
| 39512 «De Compras» | 125258 «Shop Colombia» | `co_upload` |  | 287 | 255 | 157 | 53 |
| 216010 «Hornet Shop» | 553114 «» | `co_upload` |  | 221 | 207 | 131 | 18 |
| 179249 «» | 308761 «CLICKSTORE» | `co_upload` |  | 905 | 777 | 129 | 77 |
| 35040 «DTS IMPORTADORES» | 298547 «DTS IMPORTADORES» | `co_upload` |  | 138 | 78 | 119 | 2 |
| 85343 «Geeka Market» | 537179 «Igniz Technology» | `co_upload` |  | 294 | 285 | 118 | 16 |
| 38537 «Bogoclock» | 177132 «BOGOCLOCK» | `co_upload` |  | 158 | 114 | 101 | 268 |
| 281694 «LIFE & NATURA» | 281764 «Nutravida» | `co_upload` |  | 158 | 30 | 89 | 19 |
| 205052 «LIFE & NATURA» | 281694 «LIFE & NATURA» | `co_upload` |  | 158 | 40 | 74 | 25 |
| 39300 «1986Hits» | 143599 «» | `co_upload` |  | 109 | 41 | 67 | 282 |
| 205052 «LIFE & NATURA» | 281764 «Nutravida» | `co_upload` |  | 184 | 26 | 64 | 35 |
| 166172 «TecnoGar» | 449814 «Innovatec» | `co_upload` |  | 84 | 70 | 61 | 112 |
| 184231 «ALUCASA» | 220482 «ALUCASA» | `co_upload` |  | 99 | 18 | 57 | 120 |
| 95718 «DISTRIBUCIONES ROMAN S» | 178340 «Distribuciones Román» | `co_upload` |  | 90 | 57 | 54 | 180 |
| 85343 «Geeka Market» | 216010 «Hornet Shop» | `co_upload` |  | 220 | 202 | 51 | 28 |
| 3598 «Compras de Verdad» | 10929 «» | `co_upload` |  | 71 | 41 | 49 | 8 |
| 85343 «Geeka Market» | 553114 «» | `co_upload` |  | 204 | 188 | 48 | 34 |
| 121731 «TecnoGar» | 166172 «TecnoGar» | `co_upload` |  | 63 | 33 | 46 | 44 |
| 13704 «TIENDA OSHOP» | 38930 «Tienda Setatronix» | `co_upload` |  | 63 | 22 | 40 | 22 |
| 109032 «GGP» | 333643 «Boost Drop» | `co_upload` |  | 149 | 126 | 38 | 92 |
| 289273 «Distribuidora Suple UP» | 350805 «Alma Verde Naturals» | `co_upload` |  | 132 | 75 | 38 | 369 |
| 10929 «» | 88099 «IMPORTADORA A&N» | `co_upload` |  | 66 | 11 | 36 | 253 |
| 5935 «» | 109032 «GGP» | `co_upload` |  | 142 | 109 | 33 | 223 |
| 3598 «Compras de Verdad» | 48587 «Importadora Internacio» | `co_upload` |  | 56 | 13 | 30 | 230 |
| 3598 «Compras de Verdad» | 88099 «IMPORTADORA A&N» | `co_upload` |  | 48 | 8 | 27 | 239 |
| 28373 «Ventas Margarita» | 553764 «Ventas JP» | `co_upload` |  | 93 | 31 | 25 | 203 |
| 350805 «Alma Verde Naturals» | 355798 «Distribuidora Alma Ver» | `co_upload` |  | 141 | 27 | 24 | 324 |
| 48587 «Importadora Internacio» | 88099 «IMPORTADORA A&N» | `co_upload` |  | 43 | 15 | 23 | 9 |
| 121731 «TecnoGar» | 449814 «Innovatec» | `co_upload` |  | 38 | 23 | 23 | 161 |
| 33580 «On.L1ne» | 112177 «» | `co_upload` |  | 48 | 26 | 22 | 276 |
| 10929 «» | 48587 «Importadora Internacio» | `co_upload` |  | 52 | 4 | 19 | 331 |
| 288741 «bodega fitovit App fác» | 639381 «» | `co_upload` |  | 43 | 30 | 19 | 51 |
| 5935 «» | 333643 «Boost Drop» | `co_upload` |  | 194 | 145 | 18 | 114 |
| 157733 «MAEVA SHOP» | 174332 «PERLAZA SHOP» | `co_upload` |  | 56 | 35 | 18 | 106 |
| 5076 «GRAVIFLY» | 207761 «GRAVIFLY» | `co_upload` |  | 114 | 2 | 17 | 364 |
| 537179 «Igniz Technology» | 553114 «» | `co_upload` |  | 197 | 181 | 17 | 5 |
| 33672 «» | 221445 «Hecho con amor» | `co_upload` |  | 32 | 20 | 16 | 488 |
| 174332 «PERLAZA SHOP» | 269883 «Discomercial» | `co_upload` |  | 47 | 35 | 16 | 232 |
| 290771 «Cero Tabú Sexshop» | 859966 «DeseOculto» | `co_upload` |  | 256 | 146 | 16 | 248 |
| 12108 «Alanashop» | 44131 «GAMUSHOP» | `co_upload` |  | 0 | 0 | 15 | 155 |
| 5076 «GRAVIFLY» | 167740 «GRAVIFLY» | `co_upload` |  | 52 | 5 | 13 | 266 |
| 34004 «» | 394103 «» | `co_upload` |  | 100 | 11 | 13 | 90 |
| 157733 «MAEVA SHOP» | 269883 «Discomercial» | `co_upload` |  | 53 | 37 | 13 | 186 |
| 216010 «Hornet Shop» | 537179 «Igniz Technology» | `co_upload` |  | 206 | 194 | 13 | 7 |
| 600636 «ariastore» | 804772 «YULSTORE» | `co_upload` |  | 24 | 7 | 13 | 169 |
| 13615 «Emdel Colombia Mayoris» | 13657 «Tus Machetes Online» | `co_upload` |  | 81 | 25 | 12 | 248 |
| 322336 «Andreina Briceño» | 472000 «Natural One World» | `co_upload` |  | 89 | 82 | 11 | 183 |
| 24933 «DEMIN» | 29544 «Eveluc Store» | `co_upload` |  | 16 | 0 | 10 | 1 |
| 74030 «BERTHA OCAMPO» | 74094 «Teleproductos Bogotá» | `co_upload` |  | 15 | 11 | 10 | 102 |
| 2775 «CARDI COMERCIALIZADORA» | 671538 «CARDI COMERCIALIZADORA» | `co_upload` |  | 14 | 9 | 9 | 123 |
| 302619 «Alimentos Nutricionale» | 348116 «Alimentos Nutricionale» | `co_upload` |  | 55 | 44 | 9 | 59 |
| 346800 «Distribuidora explora » | 346940 «Distribuidora Explora » | `co_upload` |  | 59 | 6 | 9 | 111 |
| 75 «TIENDAS TOP» | 174332 «PERLAZA SHOP» | `co_upload` |  | 57 | 32 | 8 | 18 |
| 6606 «Quality Tienda» | 677046 «» | `co_upload` |  | 97 | 56 | 8 | 97 |
| 29544 «Eveluc Store» | 32477 «STEVEN STORE» | `co_upload` |  | 21 | 1 | 8 | 1 |
| 34338 «» | 74094 «Teleproductos Bogotá» | `co_upload` |  | 12 | 7 | 8 | 200 |
| 75 «TIENDAS TOP» | 157733 «MAEVA SHOP» | `co_upload` |  | 51 | 24 | 7 | 159 |
| 75 «TIENDAS TOP» | 269883 «Discomercial» | `co_upload` |  | 49 | 21 | 7 | 311 |
| 27771 «tienda la herramienta» | 62086 «XPACEFY» | `co_upload` |  | 14 | 5 | 7 | 250 |
| 36055 «» | 151319 «» | `co_upload` |  | 36 | 14 | 7 | 219 |
| 42478 «TV MARKET ONLINE» | 72962 «Tu San Victorino» | `co_upload` |  | 57 | 43 | 7 | 58 |
| 111667 «» | 667801 «» | `co_upload` |  | 11 | 5 | 7 | 103 |
| 320651 «Sex Love Potion» | 472000 «Natural One World» | `co_upload` |  | 89 | 68 | 7 | 204 |
| 839 «CALISHOP» | 27771 «tienda la herramienta» | `co_upload` |  | 11 | 4 | 6 | 288 |
| 839 «CALISHOP» | 62086 «XPACEFY» | `co_upload` |  | 13 | 4 | 6 | 156 |
| 92800 «» | 204867 «SHOPLIC MARKET» | `co_upload` |  | 73 | 33 | 6 | 192 |
| 96165 «Unimarket» | 100837 «TELE VARIEDADES  JV» | `co_upload` |  | 55 | 37 | 6 | 543 |
| 96165 «Unimarket» | 520562 «PRO CLICK» | `co_upload` |  | 63 | 35 | 6 | 524 |
| 320651 «Sex Love Potion» | 322336 «Andreina Briceño» | `co_upload` |  | 82 | 63 | 6 | 254 |
| 775799 «Nexion tech» | 797942 «NEOTEC TECH» | `co_upload` |  | 16 | 10 | 6 | 4 |
| 3242 «AMERCAR» | 272469 «FERJOR» | `co_upload` |  | 15 | 5 | 5 | 220 |
| 19953 «» | 30954 «» | `co_upload` |  | 5 | 1 | 5 | 1 |
| 29544 «Eveluc Store» | 280688 «» | `co_upload` |  | 6 | 1 | 5 | 61 |
| 167740 «GRAVIFLY» | 207761 «GRAVIFLY» | `co_upload` |  | 38 | 4 | 5 | 285 |
| 302330 «IMPORTACIONES LUJAN» | 303430 «IMPORTACIONES TAMAYO» | `co_upload` |  | 12 | 5 | 5 | 360 |

## 5c. Catálogo espejo (sg-v3)

| parejas con un listado espejo | … con ≥ 3 | … y ≥ 30 % del catálogo menor | enlaces `catalog_mirror` | … nuevos (otra identidad antes) | apoyo stock | apoyo co-subida | apoyo nombre | apoyo persona | espejo alto sin apoyo (no enlaza) |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 6,623 | 584 | 127 | 110 | 28 | 23 | 77 | 50 | 13 | 32 |

Listado espejo = título con Jaccard de palabras ≥ 0.8 y precio a ≤ 3 %, sin los comunes (espejo en > 4 cuentas). Enlaza con ≥ 3 espejos y ≥ 30 % del catálogo menor y un apoyo: ≥ 3 con el mismo stock informativo (≥ 20 y no múltiplo de 50), ≥ 1 co-subida, un nombre distintivo en común o la misma persona de contacto; con nombre distintivo basta ≥ 10 %. «antes» = misma identidad con la versión comparada.

Enlaces `catalog_mirror` (110; primero los nuevos):

| cuenta A | cuenta B | espejos | % catálogo menor | stock gemelo | stock igual / conocido | foto igual | co-subidas | nombre o persona común | antes |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 274752 «MUBARAK PROVEEDOR» [MUBARAK PROV] | 277521 «Mubarak Perfum» [Mubarak Perf] | 17 | 94 % | 0 | 12/17 | 11 | 0 | mubarak | no |
| 354615 «null» [Angelica] | 464743 «» [amarantta na] | 44 | 94 % | 0 | 34/44 | 41 | 2 |  | no |
| 645402 «DISTRIDROP LATAM» [OMAR] | 991864 «» [omar] | 53 | 87 % | 1 | 18/53 | 31 | 0 | omar | no |
| 651177 «VitalEcoms Prov» [KARLA] | 844431 «Botania» [paola] | 173 | 84 % | 110 | 113/173 | 0 | 0 |  | no |
| 87251 «Fajas Xapitec» [FAJAS XAPITE] | 237006 «» [Xapitec SAS] | 9 | 82 % | 0 | 0/0 | 3 | 0 | xapitec | no |
| 844553 «» [LUIS] | 844628 «» [Luis] | 3 | 75 % | 0 | 3/3 | 2 | 2 | luis | no |
| 434757 «» [David] | 472000 «Natural One World» [David] | 19 | 70 % | 0 | 0/18 | 9 | 2 | david | no |
| 6577 «Calzado Axes  (E-Bot» [Juan] | 288572 «Bodega Axes» [JUAN] | 10 | 62 % | 0 | 0/0 | 2 | 0 | axes | no |
| 106656 «IMPONOVEDADES» [esteban] | 279610 «tecnocol» [Juan] | 9 | 50 % | 0 | 0/8 | 8 | 2 |  | no |
| 568330 «DUBELLAR / "Fabrican» [LIZETH] | 634398 «LENCERIA MAYORISTA» [LIZETH] | 6 | 50 % | 0 | 0/0 | 2 | 0 | lizeth | no |
| 5407 «LUXENEX BODEGA» [alvaro] | 55820 «FORTUNE SHOP» [ALVARO] | 3 | 50 % | 0 | 0/3 | 2 | 0 | alvaro | no |
| 527312 «Perfumeria & Tenis T» [jose] | 606227 «TENISET» [JOSE] | 46 | 48 % | 0 | 0/0 | 43 | 0 | jose | no |
| 29756 «DISTRIBUCIONES MAYOR» [Carlos] | 366908 «LOGÍSTICA CCH» [Millerlay] | 23 | 45 % | 0 | 0/0 | 14 | 1 |  | no |
| 320651 «Sex Love Potion» [DAVID] | 434757 «» [David] | 12 | 44 % | 0 | 0/9 | 5 | 0 | david | no |
| 65831 «» [Héctor] | 85659 «DERMOHELP» [Héctor] | 4 | 44 % | 0 | 0/4 | 3 | 0 | hector | no |
| 43033 «Importaciones Traigo» [Importacione] | 88669 «Importaciones Traigo» [Traigo - Sev] | 6 | 43 % | 0 | 0/0 | 4 | 0 | traigo | no |
| 38193 «» [Camilo] | 46410 «» [Mario] | 3 | 43 % | 0 | 0/0 | 1 | 2 |  | no |
| 348182 «» [Kamelia shop] | 358493 «KAMELIA DENIM PRO» [Sifrinas] | 12 | 40 % | 0 | 0/0 | 7 | 2 | kamelia | no |
| 6257 «Inversiones Mackelin» [Jackeline] | 83113 «Jackeline Salazar» [Faddy] | 6 | 38 % | 0 | 1/3 | 2 | 1 | jackeline | no |
| 66141 «TULASTORE» [DIEGO] | 285431 «TAHIMA CALZADO» [LEIDY] | 28 | 36 % | 0 | 0/1 | 7 | 2 |  | no |
| 147804 «SELECTA» [Yuly] | 229638 «CLIENTE HAPPY» [Yuly] | 6 | 33 % | 0 | 0/1 | 0 | 0 | yuly | no |
| 35271 «AARON Importaciones» [AARON] | 271783 «Mitho Importaciones» [Mitho] | 9 | 31 % | 1 | 1/6 | 1 | 2 |  | no |
| 195005 «AGROMAXCOTAS» [AGROMAXCOTAS] | 245871 «» [Logistica - ] | 3 | 25 % | 0 | 2/3 | 2 | 0 | agromaxcotas | no |
| 310270 «FEMALE BOUTIQUE PROV» [FEMALE BOUTI] | 517953 «FEMALE BOUTIQUE PROV» [CINDY] | 3 | 23 % | 0 | 0/0 | 1 | 0 | femaleboutiqueprov | no |
| 358493 «KAMELIA DENIM PRO» [Sifrinas] | 979968 «Kamelia Shop» [AMANDA] | 6 | 20 % | 0 | 0/0 | 5 | 0 | kamelia | no |
| 348116 «Alimentos Nutriciona» [HELMUNT] | 768955 «» [Natural Heal] | 29 | 18 % | 0 | 0/29 | 0 | 0 | naturalhealth | no |
| 197931 «Todonovedad» [GUSTAVO] | 250051 «Todo Novedad Centro» [Gustavo] | 48 | 13 % | 1 | 22/45 | 6 | 0 | todonovedad | no |
| 302619 «Alimentos Nutriciona» [HELMUNT] | 768955 «» [Natural Heal] | 17 | 12 % | 0 | 0/17 | 0 | 0 | naturalhealth | no |
| 37945 «MejorOnline» [Luis] | 796149 «» [Luis] | 384 | 90 % | 266 | 356/384 | 374 | 380 | luis | sí |
| 85343 «Geeka Market» [JOSE DE] | 537179 «Igniz Technology» [Valentina] | 337 | 86 % | 3 | 200/329 | 284 | 118 |  | sí |
| 85702 «VIRACER 26» [Dayron] | 86117 «VIRACER 26» [Dayron] | 6 | 86 % | 0 | 0/0 | 1 | 0 | dayron | sí |
| 245830 «IPBK MOTORS» [IPBK] | 245925 «IPBK_MOTORS» [BRAYAN] | 243 | 85 % | 30 | 92/191 | 166 | 173 | ipbkmotors | sí |
| 85343 «Geeka Market» [JOSE DE] | 216010 «Hornet Shop» [Gineth] | 250 | 83 % | 4 | 140/243 | 198 | 51 |  | sí |
| 216010 «Hornet Shop» [Gineth] | 537179 «Igniz Technology» [Valentina] | 247 | 82 % | 1 | 199/242 | 191 | 13 |  | sí |
| 78620 «Colombia Hogar» [Ana] | 125258 «Shop Colombia» [Andres] | 306 | 82 % | 5 | 47/267 | 261 | 168 |  | sí |
| 39512 «De Compras» [MARIA] | 125258 «Shop Colombia» [Andres] | 304 | 82 % | 5 | 49/260 | 256 | 157 |  | sí |
| 39512 «De Compras» [MARIA] | 78620 «Colombia Hogar» [Ana] | 333 | 81 % | 21 | 83/291 | 295 | 220 |  | sí |
| 216010 «Hornet Shop» [Gineth] | 553114 «» [Heidy] | 243 | 81 % | 0 | 203/243 | 207 | 131 |  | sí |
| 73779 «A Tu Mano Bodega» [ANA] | 215864 «Multinicho Store» [Fabian] | 908 | 81 % | 12 | 612/904 | 791 | 482 |  | sí |
| 12108 «Alanashop» [Andres] | 44131 «GAMUSHOP» [OLGA] | 141 | 80 % | 1 | 132/141 | 0 | 15 |  | sí |
| 179249 «» [ADYSFAST] | 308761 «CLICKSTORE» [EPIC HUBSTOR] | 815 | 79 % | 7 | 704/813 | 785 | 129 |  | sí |
| 513124 «Perfumeria Mayorista» [Duvian] | 608117 «Perfumeria Mayorista» [Duvian] | 108 | 77 % | 0 | 8/108 | 68 | 0 | duvian | sí |
| 303430 «IMPORTACIONES TAMAYO» [VIRGELINA] | 303448 «IMPORTACIONES LOPEZ» [Stiven] | 13 | 76 % | 0 | 3/13 | 8 | 3 |  | sí |
| 386113 «Naturals Productos S» [javier] | 538860 «» [OSCAR] | 57 | 71 % | 0 | 0/44 | 52 | 5 |  | sí |
| 322336 «Andreina Briceño» [Jennifer] | 472000 «Natural One World» [David] | 92 | 69 % | 1 | 26/88 | 82 | 11 |  | sí |
| 109032 «GGP» [COMERCIALIZA] | 333643 «Boost Drop» [JULIAN] | 225 | 69 % | 5 | 150/216 | 127 | 38 |  | sí |
| 43728 «impor house» [Impor] | 144205 «Oh Homie» [NAYIVER] | 1,020 | 68 % | 37 | 176/930 | 716 | 616 |  | sí |
| 300238 «IMPORTACIONES MORALE» [NEIDER] | 303448 «IMPORTACIONES LOPEZ» [Stiven] | 12 | 67 % | 0 | 4/12 | 9 | 1 |  | sí |
| 537179 «Igniz Technology» [Valentina] | 553114 «» [Heidy] | 245 | 62 % | 0 | 202/240 | 182 | 17 |  | sí |
| 288741 «bodega fitovit App f» [EDGAR] | 639381 «» [SEENCOM FITO] | 31 | 62 % | 2 | 15/31 | 29 | 19 | fitovit | sí |
| 10962 «PRENDAS CONTROL» [RAMON] | 157343 «Prendas Control» [JUAN] | 13 | 62 % | 0 | 0/1 | 4 | 0 | prendascontrol | sí |
| 85343 «Geeka Market» [JOSE DE] | 553114 «» [Heidy] | 258 | 62 % | 2 | 148/251 | 188 | 48 |  | sí |
| 320651 «Sex Love Potion» [DAVID] | 472000 «Natural One World» [David] | 82 | 62 % | 1 | 19/75 | 68 | 7 | david | sí |
| 73965 «Tienda Auge» [Julio] | 496158 «Moda Viva» [JULIO] | 22 | 61 % | 0 | 0/0 | 13 | 0 | julio | sí |
| 431965 «PUNTOCALZADO» [Kevin Alejan] | 435473 «PUNTOCALZADO» [PUNTOCALZADO] | 29 | 60 % | 0 | 0/0 | 7 | 1 | puntocalzado | sí |
| 49589 «CREACIONES JQ» [JHONATAN] | 418089 «CREACIONES JQ» [CREACIONESJQ] | 36 | 60 % | 0 | 0/0 | 18 | 3 | creacionesjq | sí |
| 5935 «» [GGP] | 109032 «GGP» [COMERCIALIZA] | 196 | 60 % | 3 | 57/180 | 109 | 33 |  | sí |
| 348182 «» [Kamelia shop] | 979968 «Kamelia Shop» [AMANDA] | 25 | 60 % | 0 | 0/0 | 17 | 0 | kamelia | sí |
| 300238 «IMPORTACIONES MORALE» [NEIDER] | 303430 «IMPORTACIONES TAMAYO» [VIRGELINA] | 10 | 59 % | 0 | 1/10 | 6 | 4 |  | sí |
| 303392 «IMPORTATACIONES ARIS» [HECTOR] | 303430 «IMPORTACIONES TAMAYO» [VIRGELINA] | 10 | 59 % | 0 | 1/10 | 4 | 1 |  | sí |
| 74030 «BERTHA OCAMPO» [BERTHA] | 74094 «Teleproductos Bogotá» [LUZ ESTHELLA] | 15 | 58 % | 0 | 2/10 | 11 | 10 |  | sí |
| 3598 «Compras de Verdad» [COMPRAS DE V] | 10929 «» [IMPORTADORA] | 245 | 58 % | 0 | 72/208 | 46 | 49 |  | sí |
| 14341 «MODA LANDAZURY» [VICTOR] | 480734 «MODA LANDAZURY» [VICTOR] | 4 | 57 % | 0 | 0/0 | 3 | 2 | modalandazury | sí |
| 65292 «» [Juan] | 65298 «Importadora JEGA» [Javier Enriq] | 4 | 57 % | 0 | 0/3 | 1 | 2 |  | sí |
| 320651 «Sex Love Potion» [DAVID] | 548225 «Rossy cosmetics» [Alba] | 33 | 57 % | 0 | 1/22 | 21 | 1 |  | sí |
| 5935 «» [GGP] | 333643 «Boost Drop» [JULIAN] | 290 | 57 % | 5 | 83/266 | 150 | 18 |  | sí |
| 195754 «TIENDA NIIX» [Bryan] | 263354 «VYLEX» [TIENDA NIIX] | 34 | 57 % | 0 | 0/25 | 29 | 0 | niix | sí |
| 115 «Resiland» [Diana] | 227772 «Resiland» [Diana] | 32 | 56 % | 4 | 4/29 | 23 | 0 | resiland | sí |
| 100837 «TELE VARIEDADES  JV» [eulicer] | 520562 «PRO CLICK» [laura] | 84 | 56 % | 7 | 10/84 | 41 | 2 |  | sí |
| 302619 «Alimentos Nutriciona» [HELMUNT] | 348116 «Alimentos Nutriciona» [HELMUNT] | 80 | 56 % | 0 | 43/80 | 44 | 9 | helmunt | sí |
| 303392 «IMPORTATACIONES ARIS» [HECTOR] | 303448 «IMPORTACIONES LOPEZ» [Stiven] | 10 | 56 % | 0 | 3/10 | 5 | 1 |  | sí |
| 22984 «UNMERCO» [UNMERCO] | 556521 «» [Unmerco] | 26 | 55 % | 0 | 0/5 | 23 | 0 | unmerco | sí |
| 320651 «Sex Love Potion» [DAVID] | 322336 «Andreina Briceño» [Jennifer] | 77 | 55 % | 2 | 19/67 | 64 | 6 |  | sí |
| 38537 «Bogoclock» [DANIEL] | 177132 «BOGOCLOCK» [DANIEL] | 144 | 53 % | 9 | 48/138 | 112 | 101 | bogoclock | sí |
| 322336 «Andreina Briceño» [Jennifer] | 548225 «Rossy cosmetics» [Alba] | 30 | 52 % | 1 | 6/21 | 22 | 5 |  | sí |
| 92193 «Orux Colombia» [ORUX] | 231393 «ORUX - Joyeria Oro 1» [EDGAR] | 46 | 50 % | 0 | 0/37 | 9 | 0 | orux | sí |
| 472000 «Natural One World» [David] | 548225 «Rossy cosmetics» [Alba] | 29 | 50 % | 1 | 5/24 | 22 | 1 |  | sí |
| 166172 «TecnoGar» [TecnoGar] | 449814 «Innovatec» [Carol] | 94 | 48 % | 0 | 35/91 | 71 | 61 |  | sí |
| 289273 «Distribuidora Suple » [SUPLE] | 350805 «Alma Verde Naturals» [Sandra] | 115 | 46 % | 0 | 1/115 | 72 | 38 |  | sí |
| 434826 «Importadora de Belle» [Julian] | 442804 «IMPORTADORA DE BELLE» [Julian] | 11 | 46 % | 0 | 0/11 | 6 | 0 | julian | sí |
| 96165 «Unimarket» [juan] | 100837 «TELE VARIEDADES  JV» [eulicer] | 68 | 45 % | 8 | 16/68 | 42 | 6 |  | sí |
| 367888 «RIMA» [Rima] | 418080 «» [Rima] | 28 | 44 % | 2 | 5/26 | 24 | 5 | rima | sí |
| 39425 «COSMETICOS Y SKINCAR» [Ana] | 157185 «COSMETICOS Y SKINCAR» [Ana] | 17 | 44 % | 0 | 2/16 | 9 | 2 | cosmeticosskincare | sí |
| 13790 «» [Flex] | 31067 «FLEX» [Flex] | 3 | 43 % | 0 | 1/2 | 3 | 2 | flex | sí |
| 95718 «DISTRIBUCIONES ROMAN» [ROMAN S.A.S] | 178340 «Distribuciones Román» [Sergio] | 79 | 42 % | 5 | 24/61 | 51 | 54 | roman | sí |
| 290771 «Cero Tabú Sexshop» [santiago] | 859966 «DeseOculto» [Santiago] | 207 | 39 % | 32 | 46/207 | 154 | 16 | santiago | sí |
| 184231 «ALUCASA» [CARLOS] | 220482 «ALUCASA» [carlos david] | 61 | 38 % | 4 | 16/61 | 48 | 57 | alucasa | sí |
| 35040 «DTS IMPORTADORES» [DTS] | 298547 «DTS IMPORTADORES» [DANIEL] | 103 | 38 % | 1 | 24/103 | 93 | 119 | dtsimportadores | sí |
| 157733 «MAEVA SHOP» [DELFAY] | 269883 «Discomercial» [Discomercio] | 85 | 38 % | 2 | 35/77 | 39 | 13 |  | sí |
| 174332 «PERLAZA SHOP» [MARTHA] | 269883 «Discomercial» [Discomercio] | 84 | 37 % | 3 | 39/77 | 34 | 16 |  | sí |
| 2775 «CARDI COMERCIALIZADO» [CARLOS] | 671538 «CARDI COMERCIALIZADO» [ELSY] | 14 | 37 % | 0 | 3/10 | 12 | 9 | cardi | sí |
| 579070 «Nature Market» [Daniela] | 641228 «» [NATURE MARKE] | 14 | 37 % | 1 | 5/14 | 13 | 3 | naturemarket | sí |
| 48587 «Importadora Internac» [Importadora ] | 88099 «IMPORTADORA A&N» [GABRIEL] | 124 | 37 % | 0 | 48/105 | 19 | 23 |  | sí |
| 34338 «» [Fardy] | 74094 «Teleproductos Bogotá» [LUZ ESTHELLA] | 10 | 36 % | 0 | 2/9 | 8 | 8 |  | sí |
| 302330 «IMPORTACIONES LUJAN» [MARIA] | 303430 «IMPORTACIONES TAMAYO» [VIRGELINA] | 6 | 35 % | 0 | 3/6 | 5 | 5 |  | sí |
| 291496 «cyc jeans» [CYC JEANS] | 447041 «CYCJEANS» [marleny] | 13 | 35 % | 0 | 0/0 | 8 | 0 | cycjeans | sí |
| 6276 «Fajas Simone Body We» [Maryeri] | 87570 «fajas simone body we» [Maryeri] | 15 | 33 % | 0 | 0/1 | 7 | 1 | maryeri | sí |
| 205052 «LIFE & NATURA» [LIFE & NATUR] | 281694 «LIFE & NATURA» [HELMUNT] | 67 | 32 % | 1 | 5/67 | 63 | 74 | lifenatura | sí |
| 73965 «Tienda Auge» [Julio] | 106766 «Auge Tienda» [Maria] | 13 | 32 % | 0 | 1/3 | 5 | 1 | auge | sí |
| 33580 «On.L1ne» [On.L1ne - pr] | 112177 «» [Máster Team ] | 37 | 31 % | 1 | 13/36 | 26 | 22 |  | sí |
| 121731 «TecnoGar» [TecnoGar] | 166172 «TecnoGar» [TecnoGar] | 61 | 31 % | 3 | 7/57 | 41 | 46 | tecnogar | sí |
| 281694 «LIFE & NATURA» [HELMUNT] | 281764 «Nutravida» [HELMUNT] | 62 | 29 % | 1 | 17/62 | 56 | 89 | helmunt | sí |
| 216262 «SEENCOM FITOVIT» [Seencom] | 639381 «» [SEENCOM FITO] | 13 | 25 % | 0 | 0/13 | 1 | 0 | seencom | sí |
| 350805 «Alma Verde Naturals» [Sandra] | 355798 «Distribuidora Alma V» [Sandra] | 48 | 24 % | 0 | 0/48 | 37 | 24 | almaverdenaturals | sí |
| 39510 «DTech Tecnologia» [Diamond] | 97015 «DTech Tecnologia» [DUVER] | 5 | 23 % | 0 | 0/0 | 3 | 0 | dtechtecnologia | sí |
| 7494 «Directo a casa» [DIRECTO A] | 11471 «Directo a casa2» [Edgar] | 3 | 21 % | 0 | 0/0 | 2 | 1 | directo | sí |
| 114790 «king Jackets COL» [King Jackets] | 268744 «» [King  Jacket] | 3 | 19 % | 0 | 0/0 | 1 | 1 | king jackets | sí |
| 216262 «SEENCOM FITOVIT» [Seencom] | 288741 «bodega fitovit App f» [EDGAR] | 8 | 16 % | 0 | 1/8 | 1 | 0 | fitovit | sí |
| 513124 «Perfumeria Mayorista» [Duvian] | 537023 «Perfumeria Imperio» [duvian] | 19 | 10 % | 0 | 5/19 | 14 | 0 | duvian | sí |
| 167740 «GRAVIFLY» [Andrew] | 207761 «GRAVIFLY» [andrew] | 17 | 10 % | 0 | 6/11 | 4 | 5 | andrew | sí |

Espejo alto sin apoyo (no enlazan; 32):

| cuenta A | cuenta B | espejos | % catálogo menor | stock gemelo | stock igual / conocido | foto igual | co-subidas | nombre o persona común | antes |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 68963 «Caliope» [Caliope] | 235134 «» [Hurtado] | 4 | 100 % | 1 | 3/4 | 4 | 0 |  | no |
| 527312 «Perfumeria & Tenis T» [jose] | 645088 «Mundo Lociones» [Michael] | 156 | 94 % | 0 | 47/156 | 135 | 0 |  | no |
| 971456 «Tendencias Globales» [EULER] | 972118 «La bodega mundial» [KEVIN] | 13 | 93 % | 0 | 9/13 | 6 | 0 |  | no |
| 898670 «ALLMARKET COL» [Miguel] | 939978 «JD STORE» [Daniel] | 4 | 80 % | 0 | 2/4 | 2 | 0 |  | no |
| 271415 «variedades simons» [luz myriam] | 308968 «» [Claudia Patr] | 26 | 79 % | 0 | 21/26 | 20 | 0 |  | no |
| 545991 «pppp» [Prueba] | 799540 «CUADRA2.DROP» [MICHAEL] | 10 | 77 % | 0 | 10/10 | 0 | 0 |  | no |
| 769027 «» [NOVA] | 769033 «» [CAPS] | 3 | 75 % | 0 | 0/0 | 0 | 0 |  | no |
| 31067 «FLEX» [Flex] | 62106 «» [Tecnology] | 14 | 70 % | 0 | 2/14 | 10 | 0 |  | no |
| 187562 «Beauty Hills» [SAMUEL] | 857830 «Diosa Natural» [Wilmer] | 5 | 62 % | 0 | 0/5 | 0 | 0 |  | no |
| 501369 «KOMPRAS PLUS» [JUAN] | 911736 «IMPORT PLUS» [Natali] | 8 | 62 % | 0 | 0/7 | 5 | 0 |  | no |
| 75361 «IAN T.G.» [Ivónne] | 923772 «bodega m/j» [Mónica] | 22 | 61 % | 1 | 15/22 | 15 | 0 |  | no |
| 322336 «Andreina Briceño» [Jennifer] | 434757 «» [David] | 16 | 59 % | 0 | 0/16 | 8 | 0 |  | no |
| 441247 «CONTAINER IMPORTACIO» [YUDERLY] | 625426 «IMPERIO7» [WILFER] | 86 | 55 % | 2 | 27/82 | 73 | 0 |  | no |
| 23739 «CEREZA» [TIENDA] | 625816 «Quimera skin care» [Yury] | 9 | 50 % | 0 | 0/9 | 0 | 0 |  | no |
| 19698 «» [ER TECHNOLOG] | 160694 «» [EliteDrop] | 17 | 49 % | 2 | 3/17 | 10 | 0 |  | no |
| 287377 «Twister Shop SAS» [Luis Felipe] | 565107 «Por Docena» [Johanna] | 8 | 47 % | 0 | 0/3 | 7 | 0 |  | no |
| 473766 «MARKET LATAM» [Sebastian] | 910723 «NEXUS» [DANIEL] | 8 | 47 % | 0 | 6/8 | 0 | 0 |  | no |
| 72892 «TUIMPORTADOR» [carlos] | 642613 «TuSombrilla.co» [Juan] | 3 | 43 % | 0 | 0/1 | 1 | 0 |  | no |
| 213548 «» [María Gabrie] | 451796 «» [deisy] | 3 | 43 % | 0 | 0/0 | 0 | 0 |  | no |
| 603344 «Origen Textil SAS» [Diana] | 797211 «Malúa» [jorge] | 7 | 41 % | 0 | 0/0 | 1 | 0 |  | no |
| 205895 «GOLDBOX» [GOLDBOX] | 332703 «» [.] | 4 | 40 % | 0 | 0/4 | 0 | 0 |  | no |
| 10156 «latiendadetodos» [JHON] | 12067 «» [Yudy andrea] | 4 | 36 % | 0 | 3/4 | 3 | 0 |  | no |
| 10349 «Klixmant» [JONATAN] | 250072 «AGNI MODA» [MALLERLYS] | 25 | 35 % | 0 | 0/0 | 2 | 0 |  | no |
| 107843 «SUPLEM» [INGRID] | 611336 «NIBRESMA BODEGA» [CHRISTIAN] | 25 | 34 % | 0 | 1/25 | 1 | 0 |  | no |
| 23739 «CEREZA» [TIENDA] | 899060 «IMPORTADORA MATTY» [Yury] | 15 | 33 % | 0 | 0/15 | 0 | 0 |  | no |
| 30427 «GHORA MASTER» [EDGAR] | 742176 «NutraNova Labs» [JOSE] | 11 | 33 % | 0 | 9/11 | 6 | 0 |  | no |
| 65024 «» [Cristian] | 65102 «Ezzen Royal» [juan pablo] | 9 | 33 % | 0 | 0/9 | 8 | 0 |  | no |
| 75139 «» [cristian] | 162214 «null» [Tecnotank] | 3 | 33 % | 0 | 1/3 | 1 | 0 |  | no |
| 300238 «IMPORTACIONES MORALE» [NEIDER] | 303392 «IMPORTATACIONES ARIS» [HECTOR] | 8 | 44 % | 1 | 5/8 | 5 | 0 |  | sí |
| 205052 «LIFE & NATURA» [LIFE & NATUR] | 346800 «Distribuidora explor» [Distribuidor] | 31 | 33 % | 0 | 8/31 | 0 | 0 |  | sí |
| 229367 «DISTRIBUIDORA FORTIO» [ANDRÉS] | 522561 «STELLA MARIS» [ELIZABETH] | 11 | 32 % | 2 | 2/4 | 7 | 0 |  | sí |
| 303527 «null» [VICTOR] | 303542 «Multistore colombia» [DIANA] | 6 | 32 % | 0 | 2/6 | 1 | 0 |  | sí |

## 6. Escritura en `supplier_groups`

| filas nuevas | cambiadas | sin cambios | borradas |
|---:|---:|---:|---:|
| 234 | 7,947 | 0 | 0 |

## 6b. Frente a `sg-v2` (mismas cuentas, en memoria)

| versión | identidades | grupos con ≥ 2 cuentas | cuentas en esos grupos | cuentas sobrantes |
|---|---:|---:|---:|---:|
| `sg-v2` | 7,966 | 169 | 384 | 215 |
| `sg-v3` | 7,941 | 190 | 430 | 240 |

`sg-v3` une 25 identidades de `sg-v2` en otras: 56 cuentas cambian de grupo, 31 parejas de cuentas pasan a ser el mismo proveedor y 0 dejan de serlo. Grupos que crecen o aparecen: 25.

| group_id | cuentas | cuentas «tienda» | reasons | listados activos |
|---|---:|---:|---:|---:|
| 320651 | 5 | 320651 «Sex Love Potion» · 322336 «Andreina Briceño» · 434757 «» · 472000 «Natural One World» · 548225 «Rossy cosmetics» | phone+catalog_mirror | 579 |
| 43033 | 3 | 43033 «Importaciones Traigo» · 45099 «TRAIGO A COLOMBIA SA» · 88669 «Importaciones Traigo» | name_city+catalog_mirror | 33 |
| 302619 | 3 | 302619 «Alimentos Nutriciona» · 348116 «Alimentos Nutriciona» · 768955 «» | phone+catalog_mirror | 488 |
| 348182 | 3 | 348182 «» · 358493 «KAMELIA DENIM PRO» · 979968 «Kamelia Shop» | name_catalog+catalog_mirror | 220 |
| 5407 | 2 | 5407 «LUXENEX BODEGA» · 55820 «FORTUNE SHOP» | catalog_mirror | 19 |
| 6257 | 2 | 6257 «Inversiones Mackelin» · 83113 «Jackeline Salazar» | catalog_mirror | 38 |
| 6577 | 2 | 6577 «Calzado Axes  (E-Bot» · 288572 «Bodega Axes» | catalog_mirror | 46 |
| 29756 | 2 | 29756 «DISTRIBUCIONES MAYOR» · 366908 «LOGÍSTICA CCH» | catalog_mirror | 121 |
| 35271 | 2 | 35271 «AARON Importaciones» · 271783 «Mitho Importaciones» | catalog_mirror | 103 |
| 38193 | 2 | 38193 «» · 46410 «» | catalog_mirror | 17 |
| 65831 | 2 | 65831 «» · 85659 «DERMOHELP» | catalog_mirror | 23 |
| 66141 | 2 | 66141 «TULASTORE» · 285431 «TAHIMA CALZADO» | catalog_mirror | 265 |
| 87251 | 2 | 87251 «Fajas Xapitec» · 237006 «» | catalog_mirror | 64 |
| 106656 | 2 | 106656 «IMPONOVEDADES» · 279610 «tecnocol» | catalog_mirror | 1,248 |
| 147804 | 2 | 147804 «SELECTA» · 229638 «CLIENTE HAPPY» | catalog_mirror | 86 |
| 195005 | 2 | 195005 «AGROMAXCOTAS» · 245871 «» | catalog_mirror | 31 |
| 197931 | 2 | 197931 «Todonovedad» · 250051 «Todo Novedad Centro» | catalog_mirror | 877 |
| 274752 | 2 | 274752 «MUBARAK PROVEEDOR» · 277521 «Mubarak Perfum» | catalog_mirror | 37 |
| 310270 | 2 | 310270 «FEMALE BOUTIQUE PROV» · 517953 «FEMALE BOUTIQUE PROV» | catalog_mirror | 34 |
| 354615 | 2 | 354615 «null» · 464743 «» | catalog_mirror | 96 |
| 527312 | 2 | 527312 «Perfumeria & Tenis T» · 606227 «TENISET» | catalog_mirror | 349 |
| 568330 | 2 | 568330 «DUBELLAR / "Fabrican» · 634398 «LENCERIA MAYORISTA» | catalog_mirror | 29 |
| 645402 | 2 | 645402 «DISTRIDROP LATAM» · 991864 «» | catalog_mirror | 132 |
| 651177 | 2 | 651177 «VitalEcoms Prov» · 844431 «Botania» | catalog_mirror | 643 |
| 844553 | 2 | 844553 «» · 844628 «» | catalog_mirror | 11 |
