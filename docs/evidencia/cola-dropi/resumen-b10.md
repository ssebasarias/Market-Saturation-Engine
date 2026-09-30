# Cola `dropi`: pares a partir de las sondas del buscador de Dropi (generado)

- Comando: `py scripts/exp/dropi_probe_pairs.py --out-csv docs/evidencia/cola-dropi/pares-b10.csv --out-strata docs/evidencia/cola-dropi/estratos-b10.csv --out-summary docs/evidencia/cola-dropi/resumen-b10.md`
- Sondas: `lote*.json` → 209 consultas de 141 candidatos; identidad `sg-v2`; clúster de `cv2.8` solo informativo; semilla del orden `b10`.
- Topes: falsos únicos 10, otros 4, negativos 3 por candidato; ≤ 2 por identidad rival (primero 1).

## Embudo

| paso | filas |
|---|---:|
| filas | 2267 |
| el_propio_candidato | 146 |
| fuera_de_mse_dev | 278 |
| no_vendible | 0 |
| misma_identidad | 296 |
| elegibles_con_repetidos | 1547 |
| elegibles | 1523 |
| con_etiqueta | 2 |
| en_otro_lote | 0 |
| elegidos | 386 |

## Por grupo y modo

| grupo | cls | sem | img | total | % |
|---|---:|---:|---:|---:|---:|
| pos:falso_unico | 172 | 55 | 5 | 232 | 60.1 |
| pos:otro | 24 | 16 | 12 | 52 | 13.5 |
| neg:unico | 4 | 45 | 38 | 87 | 22.5 |
| neg:tipo | 0 | 15 | 0 | 15 | 3.9 |
| **total** | 200 | 131 | 55 | 386 | 100 |

- Pares que ya comparten clúster en `cv2.8`: 1.
- Parecido de título: bge 368, difflib (sin embedding) 18.

## Por candidato

| candidato | grupo | nombre / título | elegibles | cls | sem | img | elegidos |
|---:|---|---|---:|---:|---:|---:|---:|
| 535357 | neg:tipo | Set Cleanhome | 16 | 0 | 3 | 0 | 3 |
| 1920162 | neg:tipo | Matacucarachas La Patrona | 24 | 0 | 3 | 0 | 3 |
| 2032959 | neg:tipo | Ventilador FAN-20 | 24 | 0 | 3 | 0 | 3 |
| 2089650 | neg:tipo | Lonchera YBH-13 | 23 | 0 | 3 | 0 | 3 |
| 2095923 | neg:tipo | Reloj GT1 | 26 | 0 | 3 | 0 | 3 |
| 256322 | neg:unico | Mammoth | 23 | 0 | 3 | 0 | 3 |
| 494596 | neg:unico | Peti Poop (H-577) | 12 | 0 | 3 | 0 | 3 |
| 618148 | neg:unico | Espejo joyero LED | 11 | 0 | 0 | 3 | 3 |
| 932016 | neg:unico | Lector código de barras | 24 | 0 | 3 | 0 | 3 |
| 973647 | neg:unico | Gorra Travel Hair | 13 | 0 | 0 | 3 | 3 |
| 1084719 | neg:unico | KE-MA | 12 | 0 | 0 | 3 | 3 |
| 1342992 | neg:unico | Rompecabezas metal | 14 | 0 | 0 | 3 | 3 |
| 1562046 | neg:unico | Esqueleto humano | 12 | 0 | 0 | 3 | 3 |
| 1671237 | neg:unico | Arepera 6 puestos | 9 | 1 | 0 | 2 | 3 |
| 1723556 | neg:unico | Pato dispensador palillos | 32 | 0 | 3 | 0 | 3 |
| 1744080 | neg:unico | Base Serum 10 | 22 | 0 | 3 | 0 | 3 |
| 1829898 | neg:unico | Chaleco moldeador de brazos (H-577) | 8 | 0 | 3 | 0 | 3 |
| 1871450 | neg:unico | Vaso snack dúo | 13 | 0 | 0 | 3 | 3 |
| 1891878 | neg:unico | Faja Vitality | 16 | 0 | 0 | 3 | 3 |
| 1920577 | neg:unico | Cortador de cerámica | 34 | 0 | 3 | 0 | 3 |
| 1929226 | neg:unico | Extensión multicarga | 27 | 0 | 3 | 0 | 3 |
| 1944096 | neg:unico | Filtro acuario | 25 | 0 | 3 | 0 | 3 |
| 2004308 | neg:unico | Masilla de hierro | 20 | 0 | 3 | 0 | 3 |
| 2023726 | neg:unico | DermaMag | 25 | 0 | 3 | 0 | 3 |
| 2039946 | neg:unico | Spray de algas | 18 | 0 | 0 | 3 | 3 |
| 2054923 | neg:unico | Tirador de mano | 10 | 0 | 3 | 0 | 3 |
| 2098795 | neg:unico | Alpha Bites | 9 | 0 | 0 | 3 | 3 |
| 2103724 | neg:unico | Colvid | 16 | 0 | 0 | 3 | 3 |
| 2137858 | neg:unico | umex Bálsamo | 30 | 0 | 3 | 0 | 3 |
| 2151741 | neg:unico | Glizen | 7 | 0 | 0 | 3 | 3 |
| 2181660 | neg:unico | Colla Smile | 3 | 0 | 0 | 3 | 3 |
| 2208962 | neg:unico | Tiras colorantes x10 | 24 | 0 | 3 | 0 | 3 |
| 2217542 | neg:unico | Gummies Soursop | 27 | 3 | 0 | 0 | 3 |
| 2222301 | neg:unico | Serum NAD+ Peptide | 74 | 0 | 3 | 0 | 3 |
| 313938 | pos:falso_unico | Mata cucarachas | 17 | 10 | 0 | 0 | 10 |
| 448688 | pos:falso_unico | Barra magnética cuchillos (IA) | 25 | 0 | 9 | 1 | 10 |
| 604375 | pos:falso_unico | Azúcar glow (l7) | 3 | 3 | 0 | 0 | 3 |
| 1085004 | pos:falso_unico | Magnesio + ashwagandha (H-577) | 27 | 0 | 6 | 4 | 10 |
| 1306883 | pos:falso_unico | Proyector astronauta | 66 | 10 | 0 | 0 | 10 |
| 1453186 | pos:falso_unico | Tapete antideslizante | 39 | 10 | 0 | 0 | 10 |
| 1478125 | pos:falso_unico | Mini shaver | 50 | 10 | 0 | 0 | 10 |
| 1642464 | pos:falso_unico | Love Bombed | 27 | 4 | 6 | 0 | 10 |
| 1790358 | pos:falso_unico | Glicinato de magnesio (l7) | 58 | 10 | 0 | 0 | 10 |
| 1862306 | pos:falso_unico | Mini joyero | 18 | 10 | 0 | 0 | 10 |
| 1867478 | pos:falso_unico | Truly | 63 | 10 | 0 | 0 | 10 |
| 1919232 | pos:falso_unico | Vacumterapia | 22 | 10 | 0 | 0 | 10 |
| 1987829 | pos:falso_unico | G-Shock (l7) | 6 | 6 | 0 | 0 | 6 |
| 2050496 | pos:falso_unico | Medias térmicas | 24 | 10 | 0 | 0 | 10 |
| 2053992 | pos:falso_unico | Shampoo en barra | 17 | 3 | 7 | 0 | 10 |
| 2074881 | pos:falso_unico | Ceelike | 14 | 6 | 4 | 0 | 10 |
| 2098020 | pos:falso_unico | Brasier reafirmante (IA) | 10 | 0 | 10 | 0 | 10 |
| 2125196 | pos:falso_unico | Ultrapods | 20 | 10 | 0 | 0 | 10 |
| 2130096 | pos:falso_unico | Chao Canas | 33 | 6 | 4 | 0 | 10 |
| 2135468 | pos:falso_unico | Bolso manos libres | 45 | 10 | 0 | 0 | 10 |
| 2146601 | pos:falso_unico | Rainbow Light | 35 | 8 | 2 | 0 | 10 |
| 2188255 | pos:falso_unico | Remolacha (l7) | 27 | 10 | 0 | 0 | 10 |
| 2196198 | pos:falso_unico | Henna para cejas | 11 | 5 | 0 | 0 | 5 |
| 2205377 | pos:falso_unico | Colon clean (l7) | 11 | 8 | 0 | 0 | 8 |
| 2240702 | pos:falso_unico | Extractor de golpes | 18 | 3 | 7 | 0 | 10 |
| 76597 | pos:otro | Combo Lluvia de Oro | 14 | 3 | 0 | 0 | 3 |
| 341796 | pos:otro | MEMORIA USB MARCA G-MASS DE 4G | 1 | 1 | 0 | 0 | 1 |
| 361979 | pos:otro | Muelas unicas berbiquí prof Bc-12M | 1 | 1 | 0 | 0 | 1 |
| 648030 | pos:otro | Corta vinipel | 1 | 1 | 0 | 0 | 1 |
| 727876 | pos:otro | Cojín De Viaje Carro | 9 | 0 | 4 | 0 | 4 |
| 1738138 | pos:otro | ATTACK ON TITAN #3 | 1 | 1 | 0 | 0 | 1 |
| 1756185 | pos:otro | Trampas Ratones Ratas y Roedores + Cebo | 10 | 0 | 4 | 0 | 4 |
| 1821411 | pos:otro | combo picador manzana+balanza diigtal pe | 2 | 2 | 0 | 0 | 2 |
| 1851527 | pos:otro | CARILLAS DENTALES SNAPON SMILE | 1 | 1 | 0 | 0 | 1 |
| 1851530 | pos:otro | KIT MOLDEADOR CHALECO-ACEITE-PAPEL OSMOT | 11 | 0 | 4 | 0 | 4 |
| 1876203 | pos:otro | CALZADO SUECO TIPO CROCS MODA 0235-001 | 1 | 1 | 0 | 0 | 1 |
| 1917098 | pos:otro | G SHOCK PLUS | 2 | 2 | 0 | 0 | 2 |
| 1924860 | pos:otro | Dropi cuporiginal pájaro macuaconamuleto | 10 | 0 | 4 | 0 | 4 |
| 1951906 | pos:otro | FORT.PLUS 1000ML | 2 | 2 | 0 | 0 | 2 |
| 2014852 | pos:otro | Hostas Exoticas Multicolor | 4 | 0 | 0 | 4 | 4 |
| 2029218 | pos:otro | Silbato Pito Fox40 | 3 | 2 | 0 | 0 | 2 |
| 2034712 | pos:otro | 04V DESINTOXICANTE Y OXIGENANTE CLOROFIL | 55 | 4 | 0 | 0 | 4 |
| 2109226 | pos:otro | fragancia manzana verde | 11 | 0 | 0 | 4 | 4 |
| 2164771 | pos:otro | The ordinary caffeine | 1 | 1 | 0 | 0 | 1 |
| 2194162 | pos:otro | Riñonera Deportiva Canguro NA-BELT05 | 2 | 2 | 0 | 0 | 2 |
| 2269067 | pos:otro | Pijama Vestido Sexy Lenceria | 10 | 0 | 0 | 4 | 4 |

Candidatos sin ningún par elegible (61): 13437, 135026, 348734, 357473, 360576, 398231, 427749, 783486, 1118770, 1129299, 1549788, 1551743, 1593369, 1633791, 1644205, 1644591, 1648841, 1669139, 1695018, 1708965, 1737049, 1745275, 1761916, 1775491, 1826376, 1866999, 1868979, 1874220, 1926304, 1942521, 1949381, 1963092, 1964774, 1982650, 1982658, 1982719, 1983311, 2002732, 2010834, 2022863, 2029593, 2050975, 2078501, 2088762, 2097260, 2100277, 2106362, 2107174, 2113545, 2126014, 2159788, 2171532, 2172053, 2191126, 2192073, 2205171, 2215683, 2218247, 2221893, 2233057, 2267150
