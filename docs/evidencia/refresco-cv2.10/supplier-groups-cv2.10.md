# Identidad de proveedor `sg-v3` — informe de `build_supplier_groups`

- Generado: 2026-10-15 11:51 (hora local) · BD `mse_dev` · 8,264 cuentas en `suppliers` al leer · agrupación en 41.5 s (evidencia de catálogo: 10,748 parejas de cuentas con una foto o un archivo en común, 23.1 s) (catálogo espejo: 7,906 parejas de cuentas con un listado casi igual, 7.8 s)
- Comando: `py manage.py build_supplier_groups --version sg-v3`
- Reglas: `services/supplier_identity.GROUPINGS['sg-v3']` = `{"version": "sg-v3", "link_phone": true, "link_url": true, "link_name": "strong", "max_phone_share": 4, "max_url_share": 4, "max_name_share": 4, "max_person_share": 10, "link_co_upload": 3, "co_upload_window_s": 600, "max_photo_share": 10, "min_title_similarity": 0.7, "link_name_catalog": true, "migration_max_id_gap": 20, "link_mirror": true, "mirror_min_title_jaccard": 0.8, "mirror_max_price_diff": 0.03, "mirror_max_listing_share": 4, "mirror_photo_max_hamming": 4, "mirror_min_listings": 3, "mirror_min_frac": 0.3, "mirror_stock_twins": 3, "mirror_stock_min": 20, "mirror_stock_round": 50, "mirror_co_upload": 1, "mirror_support_person": true, "mirror_min_frac_name": 0.1}`
- Teléfonos enmascarados (4 últimos dígitos). Listados activos = `products` activos de tipo PRODUCT de la cuenta, hoy.

## 1. Cobertura de las señales

| señal | cuentas con dato | % |
|---|---:|---:|
| teléfono válido | 2,715 | 32.9 % |
| URL de tienda útil (sin excluidas) | 249 | 3.0 % |
| nombre de tienda útil | 5,078 | 61.4 % |
| … distintivo (no una sola palabra genérica) | 5,021 | 60.8 % |
| ciudad | 3,020 | 36.5 % |
| persona de contacto | 8,165 | 98.8 % |
| … no genérica (no nombre de pila común ni > 10 cuentas) | 4,187 | 50.7 % |
| **total de cuentas** | 8,264 | 100 % |

## 2. Claves compartidas, hubs y exclusiones

| clave | valores compartidos por ≥ 2 cuentas | cuentas implicadas | máx. cuentas por valor |
|---|---:|---:|---:|
| teléfono | 90 | 192 | 4 |
| URL | 2 | 4 | 2 |
| nombre de tienda | 173 | 373 | 5 |

- Hubs de teléfono (> 4 cuentas, no enlazan): ninguno
- Hubs de URL (> 4 cuentas, no enlazan): ninguno
- Hubs de nombre (> 4 cuentas, no enlazan): `bodega` (5); `nova` (5)
- URLs descartadas antes de enlazar: `app.dropi.co` 67; `(sin dominio / inválida)` 16; `app.seventyblock.com` 1; `app.vendeovende.com` 1 (los enlaces de registro de afiliado apuntan a la propia cuenta, no a una tienda).
- Enlaces por nombre bloqueados: 12 con la misma persona pero de nombre genérico y sin ciudad en común con nombre distintivo; 4 con ciudad en común pero nombre de tienda de una sola palabra genérica.
- No se usan como señal: bodegas compartidas (`warehouse_product`), categoría, plan, logo.

## 3. Grupos resultantes

| cuentas | identidades | grupos con ≥ 2 cuentas | cuentas en esos grupos | cuentas sobrantes | % sobrantes | tamaños (cuentas: grupos) |
|---:|---:|---:|---:|---:|---:|---:|
| 8,264 | 8,020 | 194 | 438 | 244 | 3.0 % | 2: 160, 3: 21, 4: 10, 5: 3 |

Enlaces por tipo (pares de cuentas enlazados): phone 117, url 2, name_person 24, name_city 35, co_upload 99, name_catalog 85, catalog_mirror 116

## 4. Distribución por `reason` (una fila por cuenta)

| reason | qué significa | cuentas | % de las cuentas agrupadas |
|---|---|---:|---:|
| `phone` | mismo teléfono | 192 | 43.8 % |
| `url` | misma URL de tienda | 0 | 0.0 % |
| `name_person` | mismo nombre de tienda + persona | 28 | 6.4 % |
| `name_city` | mismo nombre de tienda + ciudad | 27 | 6.2 % |
| `co_upload` | productos subidos a la vez con la misma foto o archivo (sg-v2) | 92 | 21.0 % |
| `name_catalog` | nombre común (tienda o persona) + catálogo en común (sg-v2) | 48 | 11.0 % |
| `catalog_mirror` | catálogo espejo (mismo título y precio) + stock, co-subida o nombre (sg-v3) | 51 | 11.6 % |
| `self` | cuenta sola | 7,826 | — |

`reason` de una cuenta = su enlace más fuerte con otra del grupo (teléfono > URL > nombre + persona > nombre + ciudad). Grupos con ≥ 2 cuentas según el enlace más débil que contienen: phone 46, url 1, name_person 10, name_city 5, co_upload 22, name_catalog 32, catalog_mirror 78.

## 5. Los 20 grupos mayores (por cuentas y listados activos)

| group_id | cuentas | cuentas «tienda» | reasons | teléfonos | ciudades | listados activos |
|---|---:|---:|---:|---:|---:|---:|
| 205052 | 5 | 205052 «LIFE & NATURA» · 281694 «LIFE & NATURA» · 281764 «Nutravida» · 346800 «Distribuidora explora tu v» · 346940 «Distribuidora Explora Tu V» | phone+name_city | ···3796 · ···6362 | BOGOTA | 1,273 |
| 320651 | 5 | 320651 «Sex Love Potion» · 322336 «Andreina Briceño» · 434757 «» · 472000 «Natural One World» · 548225 «Rossy cosmetics» | phone+catalog_mirror | ···0259 | BOGOTA | 589 |
| 300238 | 5 | 300238 «IMPORTACIONES MORALES» · 302330 «IMPORTACIONES LUJAN» · 303392 «IMPORTATACIONES ARISTI» · 303430 «IMPORTACIONES TAMAYO» · 303448 «IMPORTACIONES LOPEZ» | phone+co_upload | ···2685 | MEDELLIN | 90 |
| 85343 | 4 | 85343 «Geeka Market» · 216010 «Hornet Shop» · 537179 «Igniz Technology» · 553114 «» | co_upload | ···2576 · ···3457 · ···4563 | BOGOTA | 1,632 |
| 3598 | 4 | 3598 «Compras de Verdad» · 10929 «» · 48587 «Importadora Internacional » · 88099 «IMPORTADORA A&N» | phone+co_upload | ···2574 · ···7880 | BOGOTA | 1,610 |
| 75 | 4 | 75 «TIENDAS TOP» · 157733 «MAEVA SHOP» · 174332 «PERLAZA SHOP» · 269883 «Discomercial» | co_upload | ···2615 · ···3674 · ···6978 · ···7051 | CALI | 1,252 |
| 23987 | 4 | 23987 «PERFUMERIA MAYORISTA» · 513124 «Perfumeria Mayorista» · 537023 «Perfumeria Imperio» · 608117 «Perfumeria Mayorista» | phone+name_city+name_catalog | ···1178 · ···3779 · ···6913 | BOGOTA · BOGOTA, CALI | 1,028 |
| 289273 | 4 | 289273 «Distribuidora Suple UP» · 333058 «Distribuidora Suple UP» · 350805 «Alma Verde Naturals» · 355798 «Distribuidora Alma Verde N» | phone+name_person | ···2263 | VILLAVICENCIO | 872 |
| 33672 | 4 | 33672 «» · 52203 «» · 221445 «Hecho con amor» · 249352 «» | phone+co_upload+name_catalog | ···4462 · ···9319 | BOGOTA | 573 |
| 36055 | 4 | 36055 «» · 51913 «Fayevaonline@gmail.com» · 151319 «» · 475585 «» | phone+co_upload | ···0789 · ···7913 | BOGOTA | 425 |
| 24933 | 4 | 24933 «DEMIN» · 29544 «Eveluc Store» · 32477 «STEVEN STORE» · 280688 «» | co_upload | ···0243 · ···3941 · ···6587 | BOGOTA | 366 |
| 4203 | 4 | 4203 «» · 33977 «» · 434826 «Importadora de Belleza» · 442804 «IMPORTADORA DE BELLEZA» | phone | ···6710 | BARRANQUILLA, BOGOTA, ME · MEDELLIN | 326 |
| 34338 | 4 | 34338 «» · 34424 «Teleproductos Bogotá» · 74030 «BERTHA OCAMPO» · 74094 «Teleproductos Bogotá» | co_upload | ···3638 · ···5861 · ···6528 | BOGOTA | 260 |
| 5935 | 3 | 5935 «» · 109032 «GGP» · 333643 «Boost Drop» | phone+co_upload | ···5244 · ···6295 | BOGOTA | 2,087 |
| 39512 | 3 | 39512 «De Compras» · 78620 «Colombia Hogar» · 125258 «Shop Colombia» | co_upload | ···5775 · ···8574 · ···9192 | BOGOTA | 1,298 |
| 5076 | 3 | 5076 «GRAVIFLY» · 167740 «GRAVIFLY» · 207761 «GRAVIFLY» | phone | ···5388 | LA UNION | 1,104 |
| 96165 | 3 | 96165 «Unimarket» · 100837 «TELE VARIEDADES  JV» · 520562 «PRO CLICK» | co_upload | ···2854 · ···3633 · ···7009 | BOGOTA | 1,077 |
| 54262 | 3 | 54262 «Stockeado Andrey Business» · 64834 «Stockeado + Andrey Busines» · 155501 «Fabricalzado» | phone | ···1381 | BOGOTA, BUCARAMANGA, FLO · BOGOTA, FLORIDABL | 622 |
| 121731 | 3 | 121731 «TecnoGar» · 166172 «TecnoGar» · 449814 «Innovatec» | phone+co_upload | ···3951 · ···6868 | BOGOTA, GIRON | 622 |
| 302619 | 3 | 302619 «Alimentos Nutricionales Na» · 348116 «Alimentos Nutricionales Na» · 768955 «» | phone+catalog_mirror | ···4374 | BOGOTA | 494 |

## 5b. Evidencia de catálogo (sg-v2)

| parejas de cuentas con foto o archivo en común | … con ≥ 1 foto exacta en común | … con ≥ 1 listado idéntico (foto + precio + título) | … con ≥ 1 co-subida | … con ≥ 2 | … con ≥ 3 (enlace `co_upload`) |
|---:|---:|---:|---:|---:|---:|
| 10,748 | 10,740 | 479 | 186 | 127 | 99 |

Co-subida = mismo pHash exacto (de un pHash de ≤ 10 cuentas) o mismo archivo original de nombre no genérico, con las primeras subidas de las galerías a ≤ 600 s; cada cifra cuenta productos del lado con menos. Enlaces por catálogo: `co_upload` 99, `name_catalog` 85.

| cuenta A | cuenta B | enlace | nombre común | fotos en común | listados idénticos | co-subidas | mediana Δt co-subida (s) |
|---|---|---|---|---:|---:|---:|---:|
| 43728 «impor house» | 144205 «Oh Homie» | `co_upload` |  | 939 | 729 | 637 | 18 |
| 73779 «A Tu Mano Bodega» | 215864 «Multinicho Store» | `co_upload` |  | 901 | 824 | 502 | 28 |
| 37945 «MejorOnline» | 796149 «» | `co_upload` |  | 408 | 388 | 392 | 252 |
| 39512 «De Compras» | 78620 «Colombia Hogar» | `co_upload` |  | 340 | 279 | 229 | 43 |
| 245830 «IPBK MOTORS» | 245925 «IPBK_MOTORS» | `co_upload` |  | 191 | 171 | 177 | 5 |
| 78620 «Colombia Hogar» | 125258 «Shop Colombia» | `co_upload` |  | 294 | 243 | 171 | 52 |
| 39512 «De Compras» | 125258 «Shop Colombia» | `co_upload` |  | 296 | 247 | 160 | 53 |
| 216010 «Hornet Shop» | 553114 «» | `co_upload` |  | 230 | 217 | 133 | 18 |
| 179249 «» | 308761 «CLICKSTORE» | `co_upload` |  | 943 | 814 | 131 | 77 |
| 85343 «Geeka Market» | 537179 «Igniz Technology» | `co_upload` |  | 306 | 295 | 122 | 16 |
| 35040 «DTS IMPORTADORES» | 298547 «DTS IMPORTADORES» | `co_upload` |  | 139 | 79 | 120 | 2 |
| 38537 «Bogoclock» | 177132 «BOGOCLOCK» | `co_upload` |  | 164 | 119 | 105 | 268 |
| 281694 «LIFE & NATURA» | 281764 «Nutravida» | `co_upload` |  | 163 | 30 | 91 | 19 |
| 205052 «LIFE & NATURA» | 281694 «LIFE & NATURA» | `co_upload` |  | 163 | 41 | 75 | 26 |
| 39300 «1986Hits» | 143599 «» | `co_upload` |  | 111 | 41 | 69 | 282 |
| 205052 «LIFE & NATURA» | 281764 «Nutravida» | `co_upload` |  | 187 | 26 | 65 | 36 |
| 166172 «TecnoGar» | 449814 «Innovatec» | `co_upload` |  | 87 | 72 | 63 | 112 |
| 184231 «ALUCASA» | 220482 «ALUCASA» | `co_upload` |  | 101 | 18 | 58 | 126 |
| 95718 «DISTRIBUCIONES ROMAN S» | 178340 «Distribuciones Román» | `co_upload` |  | 97 | 58 | 57 | 180 |
| 85343 «Geeka Market» | 216010 «Hornet Shop» | `co_upload` |  | 228 | 210 | 51 | 28 |
| 3598 «Compras de Verdad» | 10929 «» | `co_upload` |  | 72 | 41 | 50 | 8 |
| 85343 «Geeka Market» | 553114 «» | `co_upload` |  | 213 | 197 | 50 | 33 |
| 121731 «TecnoGar» | 166172 «TecnoGar» | `co_upload` |  | 65 | 34 | 47 | 44 |
| 13704 «TIENDA OSHOP» | 38930 «Tienda Setatronix» | `co_upload` |  | 66 | 22 | 42 | 22 |
| 289273 «Distribuidora Suple UP» | 350805 «Alma Verde Naturals» | `co_upload` |  | 140 | 78 | 40 | 346 |
| 10929 «» | 88099 «IMPORTADORA A&N» | `co_upload` |  | 71 | 11 | 39 | 255 |
| 109032 «GGP» | 333643 «Boost Drop» | `co_upload` |  | 152 | 129 | 38 | 92 |
| 3598 «Compras de Verdad» | 48587 «Importadora Internacio» | `co_upload` |  | 61 | 14 | 34 | 224 |
| 5935 «» | 109032 «GGP» | `co_upload` |  | 145 | 111 | 33 | 223 |
| 3598 «Compras de Verdad» | 88099 «IMPORTADORA A&N» | `co_upload` |  | 51 | 8 | 29 | 239 |
| 28373 «Ventas Margarita» | 553764 «Ventas JP» | `co_upload` |  | 93 | 31 | 25 | 203 |
| 121731 «TecnoGar» | 449814 «Innovatec» | `co_upload` |  | 39 | 24 | 24 | 154 |
| 350805 «Alma Verde Naturals» | 355798 «Distribuidora Alma Ver» | `co_upload` |  | 148 | 27 | 24 | 324 |
| 33580 «On.L1ne» | 112177 «» | `co_upload` |  | 51 | 29 | 23 | 292 |
| 48587 «Importadora Internacio» | 88099 «IMPORTADORA A&N» | `co_upload` |  | 47 | 16 | 23 | 9 |
| 10929 «» | 48587 «Importadora Internacio» | `co_upload` |  | 57 | 4 | 22 | 358 |
| 288741 «bodega fitovit App fác» | 639381 «» | `co_upload` |  | 44 | 31 | 20 | 52 |
| 5935 «» | 333643 «Boost Drop» | `co_upload` |  | 202 | 149 | 18 | 114 |
| 33672 «» | 221445 «Hecho con amor» | `co_upload` |  | 35 | 22 | 18 | 498 |
| 157733 «MAEVA SHOP» | 174332 «PERLAZA SHOP» | `co_upload` |  | 60 | 36 | 18 | 106 |
| 5076 «GRAVIFLY» | 207761 «GRAVIFLY» | `co_upload` |  | 117 | 2 | 17 | 364 |
| 537179 «Igniz Technology» | 553114 «» | `co_upload` |  | 207 | 190 | 17 | 5 |
| 174332 «PERLAZA SHOP» | 269883 «Discomercial» | `co_upload` |  | 48 | 35 | 16 | 232 |
| 290771 «Cero Tabú Sexshop» | 859966 «DeseOculto» | `co_upload` |  | 269 | 140 | 16 | 248 |
| 12108 «Alanashop» | 44131 «GAMUSHOP» | `co_upload` |  | 0 | 0 | 15 | 155 |
| 5076 «GRAVIFLY» | 167740 «GRAVIFLY» | `co_upload` |  | 54 | 5 | 13 | 266 |
| 34004 «» | 394103 «» | `co_upload` |  | 103 | 11 | 13 | 90 |
| 157733 «MAEVA SHOP» | 269883 «Discomercial» | `co_upload` |  | 56 | 39 | 13 | 186 |
| 216010 «Hornet Shop» | 537179 «Igniz Technology» | `co_upload` |  | 219 | 208 | 13 | 7 |
| 600636 «ariastore» | 804772 «YULSTORE» | `co_upload` |  | 25 | 7 | 13 | 169 |
| 13615 «Emdel Colombia Mayoris» | 13657 «Tus Machetes Online» | `co_upload` |  | 88 | 29 | 12 | 248 |
| 322336 «Andreina Briceño» | 472000 «Natural One World» | `co_upload` |  | 93 | 86 | 12 | 190 |
| 24933 «DEMIN» | 29544 «Eveluc Store» | `co_upload` |  | 16 | 0 | 10 | 1 |
| 74030 «BERTHA OCAMPO» | 74094 «Teleproductos Bogotá» | `co_upload` |  | 15 | 11 | 10 | 102 |
| 2775 «CARDI COMERCIALIZADORA» | 671538 «CARDI COMERCIALIZADORA» | `co_upload` |  | 14 | 9 | 9 | 123 |
| 302619 «Alimentos Nutricionale» | 348116 «Alimentos Nutricionale» | `co_upload` |  | 55 | 44 | 9 | 59 |
| 346800 «Distribuidora explora » | 346940 «Distribuidora Explora » | `co_upload` |  | 59 | 6 | 9 | 111 |
| 75 «TIENDAS TOP» | 174332 «PERLAZA SHOP» | `co_upload` |  | 59 | 32 | 8 | 18 |
| 6606 «Quality Tienda» | 677046 «» | `co_upload` |  | 100 | 58 | 8 | 97 |
| 29544 «Eveluc Store» | 32477 «STEVEN STORE» | `co_upload` |  | 22 | 1 | 8 | 1 |
| 34338 «» | 74094 «Teleproductos Bogotá» | `co_upload` |  | 12 | 7 | 8 | 200 |
| 75 «TIENDAS TOP» | 157733 «MAEVA SHOP» | `co_upload` |  | 54 | 25 | 7 | 159 |
| 75 «TIENDAS TOP» | 269883 «Discomercial» | `co_upload` |  | 50 | 22 | 7 | 311 |
| 27771 «tienda la herramienta» | 62086 «XPACEFY» | `co_upload` |  | 14 | 5 | 7 | 250 |
| 36055 «» | 151319 «» | `co_upload` |  | 37 | 15 | 7 | 219 |
| 42478 «TV MARKET ONLINE» | 72962 «Tu San Victorino» | `co_upload` |  | 63 | 46 | 7 | 58 |
| 96165 «Unimarket» | 100837 «TELE VARIEDADES  JV» | `co_upload` |  | 59 | 40 | 7 | 541 |
| 111667 «» | 667801 «» | `co_upload` |  | 11 | 5 | 7 | 103 |
| 320651 «Sex Love Potion» | 472000 «Natural One World» | `co_upload` |  | 92 | 70 | 7 | 204 |
| 775799 «Nexion tech» | 797942 «NEOTEC TECH» | `co_upload` |  | 17 | 8 | 7 | 5 |
| 839 «CALISHOP» | 27771 «tienda la herramienta» | `co_upload` |  | 11 | 4 | 6 | 288 |
| 839 «CALISHOP» | 62086 «XPACEFY» | `co_upload` |  | 13 | 4 | 6 | 156 |
| 3242 «AMERCAR» | 272469 «FERJOR» | `co_upload` |  | 17 | 6 | 6 | 194 |
| 29544 «Eveluc Store» | 280688 «» | `co_upload` |  | 7 | 1 | 6 | 60 |
| 92800 «» | 204867 «SHOPLIC MARKET» | `co_upload` |  | 74 | 31 | 6 | 192 |
| 96165 «Unimarket» | 520562 «PRO CLICK» | `co_upload` |  | 67 | 37 | 6 | 524 |
| 167740 «GRAVIFLY» | 207761 «GRAVIFLY» | `co_upload` |  | 41 | 5 | 6 | 272 |
| 320651 «Sex Love Potion» | 322336 «Andreina Briceño» | `co_upload` |  | 87 | 68 | 6 | 254 |
| 19953 «» | 30954 «» | `co_upload` |  | 5 | 1 | 5 | 1 |
| 302330 «IMPORTACIONES LUJAN» | 303430 «IMPORTACIONES TAMAYO» | `co_upload` |  | 12 | 5 | 5 | 360 |

## 5c. Catálogo espejo (sg-v3)

| parejas con un listado espejo | … con ≥ 3 | … y ≥ 30 % del catálogo menor | enlaces `catalog_mirror` | … nuevos (otra identidad antes) | apoyo stock | apoyo co-subida | apoyo nombre | apoyo persona | espejo alto sin apoyo (no enlaza) |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 6,910 | 610 | 130 | 116 | 116 | 26 | 80 | 53 | 12 | 30 |

Listado espejo = título con Jaccard de palabras ≥ 0.8 y precio a ≤ 3 %, sin los comunes (espejo en > 4 cuentas). Enlaza con ≥ 3 espejos y ≥ 30 % del catálogo menor y un apoyo: ≥ 3 con el mismo stock informativo (≥ 20 y no múltiplo de 50), ≥ 1 co-subida, un nombre distintivo en común o la misma persona de contacto; con nombre distintivo basta ≥ 10 %. «antes» = misma identidad con la versión comparada.

Enlaces `catalog_mirror` (116; primero los nuevos):

| cuenta A | cuenta B | espejos | % catálogo menor | stock gemelo | stock igual / conocido | foto igual | co-subidas | nombre o persona común | antes |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 354615 «null» [Angelica] | 464743 «» [amarantta na] | 44 | 94 % | 0 | 34/44 | 41 | 2 |  | no |
| 37945 «MejorOnline» [Luis] | 796149 «» [Luis] | 397 | 92 % | 271 | 366/397 | 387 | 392 | luis | no |
| 274752 «MUBARAK PROVEEDOR» [MUBARAK PROV] | 277521 «Mubarak Perfum» [Mubarak Perf] | 17 | 89 % | 0 | 12/17 | 11 | 0 | mubarak | no |
| 245830 «IPBK MOTORS» [IPBK] | 245925 «IPBK_MOTORS» [BRAYAN] | 253 | 87 % | 29 | 94/201 | 172 | 177 | ipbkmotors | no |
| 85343 «Geeka Market» [JOSE DE] | 537179 «Igniz Technology» [Valentina] | 352 | 86 % | 4 | 204/341 | 294 | 122 |  | no |
| 645402 «DISTRIDROP LATAM» [OMAR] | 991864 «» [omar] | 54 | 86 % | 1 | 17/54 | 32 | 0 | omar | no |
| 85702 «VIRACER 26» [Dayron] | 86117 «VIRACER 26» [Dayron] | 6 | 86 % | 0 | 0/0 | 1 | 0 | dayron | no |
| 651177 «VitalEcoms Prov» [KARLA] | 844431 «Botania» [paola] | 174 | 84 % | 111 | 114/174 | 0 | 0 |  | no |
| 216010 «Hornet Shop» [Gineth] | 537179 «Igniz Technology» [Valentina] | 263 | 84 % | 2 | 209/255 | 204 | 13 |  | no |
| 85343 «Geeka Market» [JOSE DE] | 216010 «Hornet Shop» [Gineth] | 260 | 83 % | 5 | 142/251 | 206 | 51 |  | no |
| 87251 «Fajas Xapitec» [FAJAS XAPITE] | 237006 «» [Xapitec SAS] | 9 | 82 % | 0 | 0/0 | 3 | 0 | xapitec | no |
| 216010 «Hornet Shop» [Gineth] | 553114 «» [Heidy] | 256 | 82 % | 0 | 211/255 | 217 | 133 |  | no |
| 12108 «Alanashop» [Andres] | 44131 «GAMUSHOP» [OLGA] | 142 | 81 % | 1 | 133/142 | 0 | 15 |  | no |
| 179249 «» [ADYSFAST] | 308761 «CLICKSTORE» [EPIC HUBSTOR] | 850 | 81 % | 7 | 732/848 | 820 | 131 |  | no |
| 513124 «Perfumeria Mayorista» [Duvian] | 608117 «Perfumeria Mayorista» [Duvian] | 112 | 79 % | 0 | 8/112 | 70 | 0 | duvian | no |
| 73779 «A Tu Mano Bodega» [ANA] | 215864 «Multinicho Store» [Fabian] | 929 | 78 % | 12 | 626/925 | 811 | 502 |  | no |
| 39512 «De Compras» [MARIA] | 125258 «Shop Colombia» [Andres] | 299 | 78 % | 5 | 47/257 | 252 | 160 |  | no |
| 78620 «Colombia Hogar» [Ana] | 125258 «Shop Colombia» [Andres] | 296 | 77 % | 4 | 47/261 | 251 | 171 |  | no |
| 39512 «De Compras» [MARIA] | 78620 «Colombia Hogar» [Ana] | 322 | 75 % | 20 | 82/280 | 289 | 229 |  | no |
| 844553 «» [LUIS] | 844628 «» [Luis] | 3 | 75 % | 0 | 3/3 | 2 | 2 | luis | no |
| 386113 «Naturals Productos S» [javier] | 538860 «» [OSCAR] | 58 | 72 % | 0 | 0/46 | 53 | 5 |  | no |
| 434757 «» [David] | 472000 «Natural One World» [David] | 19 | 70 % | 0 | 0/18 | 9 | 2 | david | no |
| 109032 «GGP» [COMERCIALIZA] | 333643 «Boost Drop» [JULIAN] | 231 | 70 % | 5 | 151/221 | 130 | 38 |  | no |
| 322336 «Andreina Briceño» [Jennifer] | 472000 «Natural One World» [David] | 95 | 69 % | 1 | 28/90 | 86 | 12 |  | no |
| 43728 «impor house» [Impor] | 144205 «Oh Homie» [NAYIVER] | 1,057 | 69 % | 38 | 178/965 | 743 | 637 |  | no |
| 348182 «» [Kamelia shop] | 979968 «Kamelia Shop» [AMANDA] | 29 | 66 % | 0 | 0/0 | 21 | 0 | kamelia | no |
| 73965 «Tienda Auge» [Julio] | 496158 «Moda Viva» [JULIO] | 24 | 65 % | 0 | 0/0 | 14 | 0 | julio | no |
| 431965 «PUNTOCALZADO» [Kevin Alejan] | 435473 «PUNTOCALZADO» [PUNTOCALZADO] | 31 | 65 % | 0 | 0/0 | 7 | 1 | puntocalzado | no |
| 288741 «bodega fitovit App f» [EDGAR] | 639381 «» [SEENCOM FITO] | 32 | 63 % | 3 | 15/32 | 30 | 20 | fitovit | no |
| 85343 «Geeka Market» [JOSE DE] | 553114 «» [Heidy] | 267 | 63 % | 2 | 149/258 | 197 | 50 |  | no |
| 537179 «Igniz Technology» [Valentina] | 553114 «» [Heidy] | 257 | 63 % | 0 | 206/249 | 192 | 17 |  | no |
| 6577 «Calzado Axes  (E-Bot» [Juan] | 288572 «Bodega Axes» [JUAN] | 10 | 62 % | 0 | 0/0 | 2 | 0 | axes | no |
| 320651 «Sex Love Potion» [DAVID] | 472000 «Natural One World» [David] | 84 | 61 % | 1 | 20/76 | 70 | 7 | david | no |
| 300238 «IMPORTACIONES MORALE» [NEIDER] | 303448 «IMPORTACIONES LOPEZ» [Stiven] | 11 | 61 % | 0 | 3/11 | 7 | 1 |  | no |
| 5935 «» [GGP] | 109032 «GGP» [COMERCIALIZA] | 202 | 61 % | 3 | 61/186 | 111 | 33 |  | no |
| 49589 «CREACIONES JQ» [JHONATAN] | 418089 «CREACIONES JQ» [CREACIONESJQ] | 37 | 60 % | 0 | 0/0 | 19 | 3 | creacionesjq | no |
| 10962 «PRENDAS CONTROL» [RAMON] | 157343 «Prendas Control» [JUAN] | 13 | 59 % | 0 | 0/1 | 4 | 0 | prendascontrol | no |
| 303430 «IMPORTACIONES TAMAYO» [VIRGELINA] | 303448 «IMPORTACIONES LOPEZ» [Stiven] | 10 | 59 % | 0 | 3/10 | 6 | 3 |  | no |
| 320651 «Sex Love Potion» [DAVID] | 548225 «Rossy cosmetics» [Alba] | 34 | 59 % | 0 | 1/22 | 22 | 1 |  | no |
| 3598 «Compras de Verdad» [COMPRAS DE V] | 10929 «» [IMPORTADORA] | 256 | 59 % | 0 | 79/218 | 47 | 50 |  | no |
| 5935 «» [GGP] | 333643 «Boost Drop» [JULIAN] | 304 | 58 % | 5 | 88/279 | 154 | 18 |  | no |
| 115 «Resiland» [Diana] | 227772 «Resiland» [Diana] | 33 | 58 % | 4 | 4/30 | 25 | 0 | resiland | no |
| 74030 «BERTHA OCAMPO» [BERTHA] | 74094 «Teleproductos Bogotá» [LUZ ESTHELLA] | 15 | 58 % | 0 | 2/10 | 11 | 10 |  | no |
| 195754 «TIENDA NIIX» [Bryan] | 263354 «VYLEX» [TIENDA NIIX] | 35 | 57 % | 0 | 0/26 | 30 | 0 | niix | no |
| 14341 «MODA LANDAZURY» [VICTOR] | 480734 «MODA LANDAZURY» [VICTOR] | 4 | 57 % | 0 | 0/0 | 3 | 2 | modalandazury | no |
| 65292 «» [Juan] | 65298 «Importadora JEGA» [Javier Enriq] | 4 | 57 % | 0 | 0/3 | 1 | 2 |  | no |
| 441247 «CONTAINER IMPORTACIO» [YUDERLY] | 625426 «IMPERIO7» [WILFER] | 103 | 56 % | 3 | 38/99 | 86 | 0 |  | no |
| 320651 «Sex Love Potion» [DAVID] | 322336 «Andreina Briceño» [Jennifer] | 80 | 56 % | 3 | 22/70 | 69 | 6 |  | no |
| 287377 «Twister Shop SAS» [Luis Felipe] | 565107 «Por Docena» [Johanna] | 10 | 56 % | 0 | 0/4 | 8 | 1 |  | no |
| 302619 «Alimentos Nutriciona» [HELMUNT] | 348116 «Alimentos Nutriciona» [HELMUNT] | 81 | 55 % | 0 | 41/81 | 44 | 9 | helmunt | no |
| 100837 «TELE VARIEDADES  JV» [eulicer] | 520562 «PRO CLICK» [laura] | 88 | 54 % | 7 | 11/88 | 42 | 2 |  | no |
| 472000 «Natural One World» [David] | 548225 «Rossy cosmetics» [Alba] | 31 | 53 % | 1 | 5/25 | 24 | 2 |  | no |
| 38537 «Bogoclock» [DANIEL] | 177132 «BOGOCLOCK» [DANIEL] | 148 | 53 % | 8 | 49/141 | 116 | 105 | bogoclock | no |
| 303392 «IMPORTATACIONES ARIS» [HECTOR] | 303430 «IMPORTACIONES TAMAYO» [VIRGELINA] | 9 | 53 % | 0 | 1/9 | 4 | 2 |  | no |
| 303392 «IMPORTATACIONES ARIS» [HECTOR] | 303448 «IMPORTACIONES LOPEZ» [Stiven] | 10 | 53 % | 0 | 4/10 | 4 | 1 |  | no |
| 322336 «Andreina Briceño» [Jennifer] | 548225 «Rossy cosmetics» [Alba] | 30 | 52 % | 1 | 6/21 | 22 | 5 |  | no |
| 527312 «Perfumeria & Tenis T» [jose] | 606227 «TENISET» [JOSE] | 48 | 50 % | 0 | 0/0 | 45 | 0 | jose | no |
| 434826 «Importadora de Belle» [Julian] | 442804 «IMPORTADORA DE BELLE» [Julian] | 12 | 50 % | 0 | 0/12 | 7 | 0 | julian | no |
| 568330 «DUBELLAR / "Fabrican» [LIZETH] | 634398 «LENCERIA MAYORISTA» [LIZETH] | 6 | 50 % | 0 | 0/0 | 2 | 0 | lizeth | no |
| 5407 «LUXENEX BODEGA» [alvaro] | 55820 «FORTUNE SHOP» [ALVARO] | 3 | 50 % | 0 | 0/3 | 2 | 0 | alvaro | no |
| 22984 «UNMERCO» [UNMERCO] | 556521 «» [Unmerco] | 24 | 49 % | 0 | 0/5 | 21 | 0 | unmerco | no |
| 92193 «Orux Colombia» [ORUX] | 231393 «ORUX - Joyeria Oro 1» [EDGAR] | 47 | 49 % | 0 | 0/38 | 9 | 0 | orux | no |
| 166172 «TecnoGar» [TecnoGar] | 449814 «Innovatec» [Carol] | 98 | 49 % | 0 | 36/95 | 73 | 63 |  | no |
| 289273 «Distribuidora Suple » [SUPLE] | 350805 «Alma Verde Naturals» [Sandra] | 120 | 48 % | 1 | 2/120 | 75 | 40 |  | no |
| 367888 «RIMA» [Rima] | 418080 «» [Rima] | 30 | 48 % | 2 | 5/28 | 26 | 5 | rima | no |
| 300238 «IMPORTACIONES MORALE» [NEIDER] | 303430 «IMPORTACIONES TAMAYO» [VIRGELINA] | 8 | 47 % | 0 | 1/8 | 4 | 4 |  | no |
| 96165 «Unimarket» [juan] | 100837 «TELE VARIEDADES  JV» [eulicer] | 75 | 46 % | 9 | 21/75 | 45 | 7 |  | no |
| 29756 «DISTRIBUCIONES MAYOR» [Carlos] | 366908 «LOGÍSTICA CCH» [Millerlay] | 23 | 45 % | 0 | 0/0 | 14 | 1 |  | no |
| 106656 «IMPONOVEDADES» [esteban] | 279610 «tecnocol» [Juan] | 9 | 45 % | 0 | 0/8 | 8 | 2 |  | no |
| 320651 «Sex Love Potion» [DAVID] | 434757 «» [David] | 12 | 44 % | 0 | 0/9 | 5 | 0 | david | no |
| 43033 «Importaciones Traigo» [Importacione] | 88669 «Importaciones Traigo» [Traigo - Sev] | 6 | 43 % | 0 | 0/0 | 4 | 0 | traigo | no |
| 13790 «» [Flex] | 31067 «FLEX» [Flex] | 3 | 43 % | 0 | 1/2 | 3 | 2 | flex | no |
| 38193 «» [Camilo] | 46410 «» [Mario] | 3 | 43 % | 0 | 0/0 | 1 | 2 |  | no |
| 277112 «Bryke kids Ropa infa» [Erika] | 997774 «Disfraces Abrakadabr» [luz] | 3 | 43 % | 0 | 0/0 | 0 | 0 | disfraces | no |
| 39425 «COSMETICOS Y SKINCAR» [Ana] | 157185 «COSMETICOS Y SKINCAR» [Ana] | 17 | 42 % | 0 | 2/16 | 10 | 2 | cosmeticosskincare | no |
| 302330 «IMPORTACIONES LUJAN» [MARIA] | 303448 «IMPORTACIONES LOPEZ» [Stiven] | 7 | 41 % | 0 | 1/7 | 5 | 1 |  | no |
| 95718 «DISTRIBUCIONES ROMAN» [ROMAN S.A.S] | 178340 «Distribuciones Román» [Sergio] | 81 | 41 % | 5 | 23/61 | 52 | 57 | roman | no |
| 579070 «Nature Market» [Daniela] | 641228 «» [NATURE MARKE] | 16 | 41 % | 1 | 6/16 | 15 | 3 | naturemarket | no |
| 348182 «» [Kamelia shop] | 358493 «KAMELIA DENIM PRO» [Sifrinas] | 12 | 40 % | 0 | 0/0 | 7 | 3 | kamelia | no |
| 157733 «MAEVA SHOP» [DELFAY] | 269883 «Discomercial» [Discomercio] | 90 | 40 % | 2 | 37/82 | 41 | 13 |  | no |
| 147804 «SELECTA» [Yuly] | 229638 «CLIENTE HAPPY» [Yuly] | 7 | 39 % | 0 | 0/1 | 0 | 0 | yuly | no |
| 184231 «ALUCASA» [CARLOS] | 220482 «ALUCASA» [carlos david] | 63 | 38 % | 4 | 16/63 | 48 | 58 | alucasa | no |
| 290771 «Cero Tabú Sexshop» [santiago] | 859966 «DeseOculto» [Santiago] | 208 | 38 % | 32 | 46/208 | 150 | 16 | santiago | no |
| 6257 «Inversiones Mackelin» [Jackeline] | 83113 «Jackeline Salazar» [Faddy] | 6 | 38 % | 0 | 1/3 | 2 | 1 | jackeline | no |
| 174332 «PERLAZA SHOP» [MARTHA] | 269883 «Discomercial» [Discomercio] | 85 | 37 % | 3 | 39/78 | 34 | 16 |  | no |
| 48587 «Importadora Internac» [Importadora ] | 88099 «IMPORTADORA A&N» [GABRIEL] | 130 | 37 % | 0 | 50/110 | 20 | 23 |  | no |
| 35040 «DTS IMPORTADORES» [DTS] | 298547 «DTS IMPORTADORES» [DANIEL] | 101 | 37 % | 1 | 24/101 | 92 | 120 | dtsimportadores | no |
| 2775 «CARDI COMERCIALIZADO» [CARLOS] | 671538 «CARDI COMERCIALIZADO» [ELSY] | 14 | 37 % | 0 | 3/10 | 12 | 9 | cardi | no |
| 34338 «» [Fardy] | 74094 «Teleproductos Bogotá» [LUZ ESTHELLA] | 10 | 36 % | 0 | 2/9 | 8 | 8 |  | no |
| 66141 «TULASTORE» [DIEGO] | 285431 «TAHIMA CALZADO» [LEIDY] | 29 | 35 % | 0 | 0/1 | 7 | 2 |  | no |
| 302330 «IMPORTACIONES LUJAN» [MARIA] | 303430 «IMPORTACIONES TAMAYO» [VIRGELINA] | 6 | 35 % | 0 | 2/6 | 5 | 5 |  | no |
| 35271 «AARON Importaciones» [AARON] | 271783 «Mitho Importaciones» [Mitho] | 10 | 34 % | 1 | 1/7 | 1 | 2 |  | no |
| 6276 «Fajas Simone Body We» [Maryeri] | 87570 «fajas simone body we» [Maryeri] | 16 | 34 % | 0 | 0/1 | 8 | 1 | maryeri | no |
| 291496 «cyc jeans» [CYC JEANS] | 447041 «CYCJEANS» [marleny] | 13 | 33 % | 0 | 0/0 | 8 | 0 | cycjeans | no |
| 300238 «IMPORTACIONES MORALE» [NEIDER] | 303392 «IMPORTATACIONES ARIS» [HECTOR] | 6 | 33 % | 1 | 3/6 | 4 | 1 |  | no |
| 33580 «On.L1ne» [On.L1ne - pr] | 112177 «» [Máster Team ] | 40 | 32 % | 1 | 13/38 | 28 | 23 |  | no |
| 205052 «LIFE & NATURA» [LIFE & NATUR] | 281694 «LIFE & NATURA» [HELMUNT] | 69 | 32 % | 1 | 5/69 | 65 | 75 | lifenatura | no |
| 121731 «TecnoGar» [TecnoGar] | 166172 «TecnoGar» [TecnoGar] | 63 | 31 % | 3 | 7/59 | 42 | 47 | tecnogar | no |
| 195005 «AGROMAXCOTAS» [AGROMAXCOTAS] | 245871 «» [Logistica - ] | 4 | 31 % | 0 | 2/4 | 3 | 0 | agromaxcotas | no |
| 73965 «Tienda Auge» [Julio] | 106766 «Auge Tienda» [Maria] | 13 | 30 % | 0 | 1/3 | 5 | 1 | auge | no |
| 281694 «LIFE & NATURA» [HELMUNT] | 281764 «Nutravida» [HELMUNT] | 63 | 29 % | 1 | 17/63 | 57 | 91 | helmunt | no |
| 216262 «SEENCOM FITOVIT» [Seencom] | 639381 «» [SEENCOM FITO] | 14 | 26 % | 0 | 0/14 | 1 | 0 | seencom | no |
| 350805 «Alma Verde Naturals» [Sandra] | 355798 «Distribuidora Alma V» [Sandra] | 50 | 24 % | 0 | 0/50 | 39 | 24 | almaverdenaturals | no |
| 310270 «FEMALE BOUTIQUE PROV» [FEMALE BOUTI] | 517953 «FEMALE BOUTIQUE PROV» [CINDY] | 3 | 23 % | 0 | 0/0 | 1 | 0 | femaleboutiqueprov | no |
| 39510 «DTech Tecnologia» [Diamond] | 97015 «DTech Tecnologia» [DUVER] | 5 | 23 % | 0 | 0/0 | 3 | 0 | dtechtecnologia | no |
| 358493 «KAMELIA DENIM PRO» [Sifrinas] | 979968 «Kamelia Shop» [AMANDA] | 6 | 20 % | 0 | 0/0 | 5 | 0 | kamelia | no |
| 7494 «Directo a casa» [DIRECTO A] | 11471 «Directo a casa2» [Edgar] | 3 | 19 % | 0 | 0/0 | 2 | 1 | directo | no |
| 348116 «Alimentos Nutriciona» [HELMUNT] | 768955 «» [Natural Heal] | 30 | 19 % | 0 | 0/30 | 0 | 0 | naturalhealth | no |
| 216262 «SEENCOM FITOVIT» [Seencom] | 288741 «bodega fitovit App f» [EDGAR] | 9 | 18 % | 0 | 1/9 | 1 | 0 | fitovit | no |
| 114790 «king Jackets COL» [King Jackets] | 268744 «» [King  Jacket] | 3 | 18 % | 0 | 0/0 | 1 | 1 | king jackets | no |
| 30427 «GHORA MASTER» [EDGAR] | 147789 «GHORA MASTER» [Alejandra] | 3 | 17 % | 0 | 0/3 | 3 | 0 | ghoramaster | no |
| 625816 «Quimera skin care» [Yury] | 899060 «IMPORTADORA MATTY» [Yury] | 3 | 17 % | 0 | 0/3 | 0 | 0 | yury | no |
| 197931 «Todonovedad» [GUSTAVO] | 250051 «Todo Novedad Centro» [Gustavo] | 50 | 13 % | 1 | 22/47 | 6 | 0 | todonovedad | no |
| 302619 «Alimentos Nutriciona» [HELMUNT] | 768955 «» [Natural Heal] | 17 | 12 % | 0 | 0/17 | 0 | 0 | naturalhealth | no |
| 167740 «GRAVIFLY» [Andrew] | 207761 «GRAVIFLY» [andrew] | 20 | 11 % | 0 | 9/14 | 5 | 6 | andrew | no |
| 513124 «Perfumeria Mayorista» [Duvian] | 537023 «Perfumeria Imperio» [duvian] | 19 | 10 % | 0 | 5/19 | 14 | 0 | duvian | no |

Espejo alto sin apoyo (no enlazan; 30):

| cuenta A | cuenta B | espejos | % catálogo menor | stock gemelo | stock igual / conocido | foto igual | co-subidas | nombre o persona común | antes |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 68963 «Caliope» [Caliope] | 235134 «» [Hurtado] | 4 | 100 % | 1 | 3/4 | 4 | 0 |  | no |
| 527312 «Perfumeria & Tenis T» [jose] | 645088 «Mundo Lociones» [Michael] | 162 | 96 % | 0 | 52/162 | 141 | 0 |  | no |
| 971456 «Tendencias Globales» [EULER] | 972118 «La bodega mundial» [KEVIN] | 13 | 93 % | 0 | 9/13 | 6 | 0 |  | no |
| 898670 «ALLMARKET COL» [Miguel] | 939978 «JD STORE» [Daniel] | 4 | 80 % | 0 | 2/4 | 2 | 0 |  | no |
| 271415 «variedades simons» [luz myriam] | 308968 «» [Claudia Patr] | 26 | 79 % | 0 | 21/26 | 20 | 0 |  | no |
| 545991 «pppp» [Prueba] | 799540 «CUADRA2.DROP» [MICHAEL] | 10 | 77 % | 0 | 10/10 | 0 | 0 |  | no |
| 769027 «» [NOVA] | 769033 «» [CAPS] | 3 | 75 % | 0 | 0/0 | 0 | 0 |  | no |
| 75361 «IAN T.G.» [Ivónne] | 923772 «bodega m/j» [Mónica] | 27 | 66 % | 1 | 17/27 | 19 | 0 |  | no |
| 31067 «FLEX» [Flex] | 62106 «» [Tecnology] | 15 | 65 % | 0 | 2/15 | 11 | 0 |  | no |
| 187562 «Beauty Hills» [SAMUEL] | 857830 «Diosa Natural» [Wilmer] | 5 | 62 % | 0 | 0/5 | 0 | 0 |  | no |
| 501369 «KOMPRAS PLUS» [JUAN] | 911736 «IMPORT PLUS» [Natali] | 8 | 62 % | 0 | 0/7 | 5 | 0 |  | no |
| 322336 «Andreina Briceño» [Jennifer] | 434757 «» [David] | 16 | 59 % | 0 | 0/16 | 8 | 0 |  | no |
| 72892 «TUIMPORTADOR» [carlos] | 642613 «TuSombrilla.co» [Juan] | 4 | 57 % | 0 | 0/1 | 1 | 0 |  | no |
| 473766 «MARKET LATAM» [Sebastian] | 910723 «NEXUS» [DANIEL] | 10 | 56 % | 0 | 7/10 | 0 | 0 |  | no |
| 23739 «CEREZA» [TIENDA] | 625816 «Quimera skin care» [Yury] | 9 | 50 % | 0 | 0/9 | 0 | 0 |  | no |
| 19698 «» [ER TECHNOLOG] | 160694 «» [EliteDrop] | 18 | 49 % | 2 | 3/18 | 11 | 0 |  | no |
| 213548 «» [María Gabrie] | 451796 «» [deisy] | 3 | 43 % | 0 | 0/0 | 0 | 0 |  | no |
| 10156 «latiendadetodos» [JHON] | 12067 «» [Yudy andrea] | 5 | 42 % | 0 | 4/5 | 4 | 0 |  | no |
| 603344 «Origen Textil SAS» [Diana] | 797211 «Malúa» [jorge] | 7 | 41 % | 0 | 0/0 | 1 | 0 |  | no |
| 205895 «GOLDBOX» [GOLDBOX] | 332703 «» [.] | 4 | 40 % | 0 | 0/4 | 0 | 0 |  | no |
| 65024 «» [Cristian] | 65102 «Ezzen Royal» [juan pablo] | 10 | 36 % | 0 | 0/10 | 9 | 0 |  | no |
| 107843 «SUPLEM» [INGRID] | 611336 «NIBRESMA BODEGA» [CHRISTIAN] | 28 | 35 % | 0 | 1/28 | 1 | 0 |  | no |
| 30427 «GHORA MASTER» [EDGAR] | 742176 «NutraNova Labs» [JOSE] | 12 | 35 % | 0 | 9/12 | 7 | 0 |  | no |
| 229367 «DISTRIBUIDORA FORTIO» [ANDRÉS] | 522561 «STELLA MARIS» [ELIZABETH] | 12 | 34 % | 2 | 2/4 | 8 | 0 |  | no |
| 23739 «CEREZA» [TIENDA] | 899060 «IMPORTADORA MATTY» [Yury] | 16 | 34 % | 0 | 0/16 | 0 | 0 |  | no |
| 75139 «» [cristian] | 162214 «null» [Tecnotank] | 3 | 33 % | 0 | 1/3 | 1 | 0 |  | no |
| 303527 «null» [VICTOR] | 303542 «Multistore colombia» [DIANA] | 6 | 32 % | 0 | 2/6 | 1 | 0 |  | no |
| 205052 «LIFE & NATURA» [LIFE & NATUR] | 346800 «Distribuidora explor» [Distribuidor] | 30 | 31 % | 0 | 8/30 | 0 | 0 |  | no |
| 10349 «Klixmant» [JONATAN] | 250072 «AGNI MODA» [MALLERLYS] | 23 | 31 % | 0 | 0/0 | 1 | 0 |  | no |
| 176816 «Star tool» [CARLOS] | 466553 «herramientas stool» [AIDE] | 3 | 30 % | 0 | 0/3 | 0 | 0 |  | no |

## 6. Escritura en `supplier_groups`

| filas nuevas | cambiadas | sin cambios | borradas |
|---:|---:|---:|---:|
| 83 | 157 | 8,024 | 0 |
