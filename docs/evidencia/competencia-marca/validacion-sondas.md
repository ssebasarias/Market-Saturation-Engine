# Validación de marca-v1 frente a las sondas de Dropi (`cv2.8`, τ = 0.65)

Generado por `scripts/exp/brand_probe_validate.py`; no editado a mano.

## Resumen

```
{
 "build": "cv2.8",
 "tau": 0.65,
 "run": {
  "listings": 233454,
  "keys": 121,
  "vectors": 1264,
  "lexicon": {
   "version": "marca-lexico-es-v1",
   "source": "hunspell es_CO.dic (LibreOffice dict-es, RLA-ES; GPL/LGPL/MPL): 501,790 formas",
   "generated": "2026-09-28T15:26-05:00",
   "catalog_words": 38412,
   "n_spanish": 12301,
   "n_cognates": 365,
   "n_compounds": 1893
  },
  "identity_version": "sg-v2",
  "timing_s": 4.7
 },
 "a_false_unique_brand_ge3": "9/24",
 "a_false_unique_branded_brand_ge3": "8/10",
 "a_false_unique_concept_ge3": "21/24",
 "b_confirmed_brand_le2": "28/28",
 "b_confirmed_concept_le2": "19/28",
 "owner_protect_not_raised": "8/8",
 "owner_raise_ge3": "4/4",
 "owner_raise_raised": "4/4",
 "same_phrase_as_dropi_query": 27,
 "same_phrase_within_30pct": 22
}
```

### Casos del dueño que deben subir (Truly, Rainbow Light, Ultrapods, G-Shock)

| product | título | Dropi «Clásica» (identidades) | k build | nivel | frase marca-v1 | marca (léxico → coherente → con uso) | nivel con marca | concepto (nivel; uso distinto) |
|---:|---|---|---:|---|---|---|---|---|
| 1867478 | TRULY ACEITE Y CREMA PRIV | «truly» 28 | 1 | muy_baja | truly | 64 → 30 → **25** | alta ↑ | 7 (high) |
| 1987829 | G-SHOCK CUADRADO DEPORTIVO | «g-shock» 5 | 1 | muy_baja | g-shock | 7 → 3 → **3** | media ↑ | 3 (low) |
| 2125196 | AUDIFONOD BLUETOOTH ULTRAPODS PRO | «ultrapods» 21 | 1 | muy_baja | ultrapods | 24 → 18 → **18** | alta ↑ | 3 (low) |
| 2146601 | SUPLEMENTO RAINBOW LIGHT 90caps. | «rainbow light» 9 | 1 | muy_baja | rainbow light | 9 → 8 → **8** | alta ↑ | 1 (—) |

### Casos del dueño que nunca pueden subir

| product | título | Dropi «Clásica» (identidades) | k build | nivel | frase marca-v1 | marca (léxico → coherente → con uso) | nivel con marca | concepto (nivel; uso distinto) |
|---:|---|---|---:|---|---|---|---|---|
| 1871450 | VASO SNACK DUO A2406-512 | «vaso snack» 1 | 1 | muy_baja | — | sin nombre | muy_baja | 2 (low) |
| 1891878 | Faja para Piernas hinchadas Vitality | «piernas hinchadas» 1 | 1 | muy_baja | — | sin nombre | muy_baja | 6 (mid; **uso distinto**) |
| 1941117 | Bolsa Agua Térmica Para Colicos Peluche | — | 1 | media | — | sin nombre | media | 28 (saturated; **uso distinto**) |
| 1944096 | Filtro Eléctrico Silencioso para Acuario | «filtro acuario» 1 | 1 | descartable | — | sin nombre | descartable | 1 (—) |
| 1992320 | BOLSA TERMICA PARA COLICOS PELUCHE | — | 1 | descartable | — | sin nombre | descartable | 46 (saturated; **uso distinto**) |
| 2023726 | DermaMag Magnesium Spray | «dermamag» 1 | 1 | muy_baja | dermamag | 1 → 1 → **1** | muy_baja | 5 (mid) |
| 2146201 | BOLSA TERMICA DE COLICOS PELUCHE STITCH | — | 1 | alta | peluche stitch | 36 → 30 → **2** (uso: colicos) | alta | 46 (saturated; **uso distinto**) |
| 2147882 | Peluche Stitch Bolsa Agua Caliente Colic | — | 2 | alta | diseño stitch | 2 → 2 → **2** | alta | 25 (saturated) |

### Falsos únicos (24; con marca o nombre propio: 10)

| product | título | Dropi «Clásica» (identidades) | k build | nivel | frase marca-v1 | marca (léxico → coherente → con uso) | nivel con marca | concepto (nivel; uso distinto) |
|---:|---|---|---:|---|---|---|---|---|
| 313938 | Mata cucarachas 5 Gramos | «mata cucarachas» 14 | 1 | muy_baja | — | sin nombre | muy_baja | 34 (saturated) |
| 448688 | PORTA CUCHILLOS MAGNETICO | «porta cuchillos magnetico» 1 | 1 | muy_baja | — | sin nombre | muy_baja | 10 (high) |
| 604375 | AZUCAR GLOW | «azucar glow» 3 | 1 | muy_baja | — | sin nombre | muy_baja | 3 (low) |
| 1306883 | Proyector de Estrellas Astronauta Led | «proyector astronauta» 42 | 1 | muy_baja | — | sin nombre | muy_baja | 51 (saturated) |
| 1453186 | TAPETE ANTIDESLIZANTE  A2406-736 | «tapete antideslizante» 31 | 1 | muy_baja | — | sin nombre | muy_baja | 75 (saturated) |
| 1478125 | Afeitadora Eléctrica Portátil Mini-shave | «mini shave» 33 | 1 | muy_baja | mini-shave | 4 → 4 → **4** | media ↑ | 9 (high) |
| 1642464 | Feromona Love Bombed 100 ML | «love bombed» 5 | 1 | baja | love bombed | 5 → 4 → **4** | media ↑ | 7 (high) |
| 1790358 | Gomas glicinato de magnesio 90 u | «glicinato de magnesio» 27 | 1 | muy_baja | — | sin nombre | muy_baja | 2 (low) |
| 1862306 | Mini Joyero De Lujo Organizador De Joyas | «mini joyero» 13 | 1 | muy_baja | — | sin nombre | muy_baja | 12 (high) |
| 1867478 | TRULY ACEITE Y CREMA PRIV | «truly» 28 | 1 | muy_baja | truly | 64 → 30 → **25** | alta ↑ | 7 (high) |
| 1919232 | Vacumterapia manual 6 ventosas | «vacumterapia» 21 | 1 | muy_baja | — | sin nombre | muy_baja | 9 (high) |
| 1987829 | G-SHOCK CUADRADO DEPORTIVO | «g-shock» 5 | 1 | muy_baja | g-shock | 7 → 3 → **3** | media ↑ | 3 (low) |
| 2050496 | MEDIAS TERMICAS Dropi cup | «medias termicas» 24 | 2 | alta | — | sin nombre | alta | 48 (saturated) |
| 2053992 | SHAMPOO EN BARRA X2 + 1 ACEITE ROSEMARY | «shampoo en barra» 4 | 1 | muy_baja | — | sin nombre | muy_baja | 5 (mid) |
| 2074881 | KIT. X2 CEELIKE NanoHydroxyapatite 120ml | «ceelike» 6 | 1 | muy_baja | ceelike | 7 → 6 → **5** | alta ↑ | 5 (mid) |
| 2098020 | Bra Reafirmante sin Varilla | — | 1 | muy_baja | — | sin nombre | muy_baja | 5 (mid) |
| 2125196 | AUDIFONOD BLUETOOTH ULTRAPODS PRO | «ultrapods» 21 | 1 | muy_baja | ultrapods | 24 → 18 → **18** | alta ↑ | 3 (low) |
| 2130096 | CHAO CANAS  HOME NATURAL | «chao canas» 7 | 1 | muy_baja | chao | 11 → 4 → **4** (uso: canas) | media ↑ | 7 (high) |
| 2135468 | BOLSO MANO LIBRE MULTIFUNCIONAL | «bolso manos libres» 29 | 1 | muy_baja | — | sin nombre | muy_baja | 65 (saturated) |
| 2146601 | SUPLEMENTO RAINBOW LIGHT 90caps. | «rainbow light» 9 | 1 | muy_baja | rainbow light | 9 → 8 → **8** | alta ↑ | 1 (—) |
| 2188255 | Remolacha Vital Health | «remolacha» 13 | 1 | muy_baja | — | sin nombre | muy_baja | 2 (low) |
| 2196198 | Henna para cejas Perfect Eyebrows-Kit P | «henna para cejas» 5 | 1 | muy_baja | henna | 8 → 4 → **4** (uso: cejas) | media ↑ | 5 (mid) |
| 2205377 | colon clean cap x100 natural medix | «colon clean» 9 | 1 | muy_baja | natural medix | 4 → 1 → **1** | muy_baja | 3 (low) |
| 2240702 | EXTRACTOR DE GOLPES PARA VEHICULO | «extractor de golpes» 4 | 1 | baja | — | sin nombre | baja | 9 (high; **uso distinto**) |

### Únicos confirmados (28)

| product | título | Dropi «Clásica» (identidades) | k build | nivel | frase marca-v1 | marca (léxico → coherente → con uso) | nivel con marca | concepto (nivel; uso distinto) |
|---:|---|---|---:|---|---|---|---|---|
| 256322 | MAMMOTH | «mammoth» 1 | 1 | descartable | mammoth | 1 → 1 → **1** | descartable | 1 (—) |
| 618148 | Espejo Joyero Con Luz LED | «espejo joyero» 1 | 1 | muy_baja | — | sin nombre | muy_baja | 36 (saturated) |
| 932016 | Lector de Código de Barras Bluetooth | «lector de codigo de barras» 1 | 1 | muy_baja | — | sin nombre | muy_baja | 2 (low) |
| 973647 | GORRA  DE MUJER TRAVEL HAIR | «travel hair» 1 | 1 | muy_baja | — | sin nombre | muy_baja | 1 (—) |
| 1084719 | SACHET 7 DIAS CAPSULAS KE-MA | «ke-ma» 1 | 1 | muy_baja | ke-ma | 1 → 1 → **1** | muy_baja | 1 (—) |
| 1085004 | super  magnesio  y ashwagandha IMVIMA | «magnesio y ashwagandha» 1 | 1 | muy_baja | — | sin nombre | muy_baja | 10 (high) |
| 1342992 | Rompecabezas Metal Puzzle 20 Pcs Iq Test | «puzzle metal» 1 | 1 | muy_baja | — | sin nombre | muy_baja | 3 (low) |
| 1562046 | Esqueleto humano armable | «esqueleto humano» 1 | 1 | muy_baja | — | sin nombre | muy_baja | 1 (—) |
| 1671237 | AREPERA 6 PUESTOS | «arepera» 2 | 1 | muy_baja | — | sin nombre | muy_baja | 1 (—) |
| 1723556 | Pato Dispensador de Palillos de Dientes | «dispensador de palillos» 2 | 1 | muy_baja | — | sin nombre | muy_baja | 2 (low) |
| 1744080 | 135099- BASE DE MAQUILLAJE SERUM 10 | «base de maquillaje serum» 1 | 1 | muy_baja | — | sin nombre | muy_baja | 26 (saturated) |
| 1871450 | VASO SNACK DUO A2406-512 | «vaso snack» 1 | 1 | muy_baja | — | sin nombre | muy_baja | 2 (low) |
| 1891878 | Faja para Piernas hinchadas Vitality | «piernas hinchadas» 1 | 1 | muy_baja | — | sin nombre | muy_baja | 6 (mid; **uso distinto**) |
| 1920577 | cortador de ceramica | «cortador de ceramica» 1 | 1 | muy_baja | — | sin nombre | muy_baja | 8 (high) |
| 1929226 | Extensión Multicarg Enrollable | «multicarg» 3 | 1 | muy_baja | multicarg | 1 → 1 → **1** | muy_baja | 1 (—) |
| 1944096 | Filtro Eléctrico Silencioso para Acuario | «filtro acuario» 1 | 1 | descartable | — | sin nombre | descartable | 1 (—) |
| 2004308 | Adhesivo de Masilla de Hierro x2 | «masilla de hierro» 1 | 1 | muy_baja | — | sin nombre | muy_baja | 1 (—) |
| 2023726 | DermaMag Magnesium Spray | «dermamag» 1 | 1 | muy_baja | dermamag | 1 → 1 → **1** | muy_baja | 5 (mid) |
| 2039946 | Spray de Algas | «spray de algas» 1 | 1 | muy_baja | — | sin nombre | muy_baja | 1 (—) |
| 2054923 | TIRADOR DE MANO CON CABLE MULTIFUNCIÓN | — | 1 | descartable | — | sin nombre | descartable | 1 (—) |
| 2098795 | ALPHA BITES GOMAS 60 UNI | «alpha bites» 1 | 1 | muy_baja | alpha | 26 → 1 → **1** | muy_baja | 2 (low) |
| 2103724 | MULTIVITAMINICO COLVID | «colvid» 1 | 1 | muy_baja | colvid | 1 → 1 → **1** | muy_baja | 64 (saturated) |
| 2137858 | umex Bálsamo Reparador | «umex» 5 | 1 | muy_baja | umex | 1 → 1 → **1** | muy_baja | 1 (—) |
| 2151741 | MASCARILLA LABIAL GLIZEN x 1 | «glizen» 1 | 1 | muy_baja | glizen | 2 → 1 → **1** | muy_baja | 2 (low) |
| 2181660 | Colla Smile Collagen Powder 60ml | «colla smile» 1 | 1 | muy_baja | smile | 17 → 1 → **1** | muy_baja | 2 (low) |
| 2208962 | kit x 10 tiras colorantes de ropa | — | 1 | muy_baja | — | sin nombre | muy_baja | 1 (—) |
| 2217542 | GUMMIES SOURSOP | «soursop» 4 | 1 | muy_baja | gummies soursop | 1 → 1 → **1** | muy_baja | 1 (—) |
| 2222301 | Serum Premium NAD+ Peptide | «nad+» 49 | 1 | muy_baja | — | sin nombre | muy_baja | 3 (low) |

### Resto de consultas «Clásica» sin veredicto (59)

| product | título | Dropi «Clásica» (identidades) | k build | nivel | frase marca-v1 | marca (léxico → coherente → con uso) | nivel con marca | concepto (nivel; uso distinto) |
|---:|---|---|---:|---|---|---|---|---|
| 13437 | BASE 2 EN 1 CON ALOE VERA KARITÉ | «base 2 en 1 aloe» 1 | 1 | muy_baja | karite | 13 → 2 → **1** | muy_baja | 2 (low) |
| 76597 | Combo Lluvia de Oro | «lluvia de oro» 3 | 1 | muy_baja | — | sin nombre | muy_baja | 3 (low) |
| 135026 | Cobertor Sleeping Oso Bebé | «sleeping oso» 1 | 1 | muy_baja | — | sin nombre | muy_baja | 2 (low) |
| 341796 | MEMORIA USB MARCA G-MASS DE 4G | «g-mass» 2 | 1 | muy_baja | g-mass | 2 → 2 → **2** | muy_baja | 2 (low) |
| 348734 | Letra Led (H) Cálida decorativo | «letra led» 1 | 1 | muy_baja | — | sin nombre | muy_baja | 3 (low) |
| 360576 | 2 Cuchillas Titanio corta baldosa Caz | «cuchilla corta baldosa» 1 | 1 | muy_baja | — | sin nombre | muy_baja | 2 (low) |
| 361979 | Muelas unicas berbiquí prof Bc-12M | «berbiqui» 2 | 1 | muy_baja | — | sin nombre | muy_baja | 1 (—) |
| 398231 | Amarres Plásticos 35 Cm, Tensión 50lb | «amarres plasticos» 1 | 1 | muy_baja | — | sin nombre | muy_baja | 1 (—) |
| 427749 | TANGA CONTROL ABDOMEN ! | «tanga control abdomen» 1 | 1 | muy_baja | — | sin nombre | muy_baja | 2 (low) |
| 535357 | SET X3 DE CEPILLOS CLEANHOME | «cleanhome» 1 | 1 | muy_baja | cleanhome | 1 → 1 → **1** | muy_baja | 667 (saturated) |
| 648030 | Corta vinipel | «corta vinipel» 2 | 1 | muy_baja | vinipel | 20 → 6 → **6** | alta ↑ | 2 (low) |
| 1118770 | DROPI CUP ELEVADOR DE GLUTEOS HIP LIFT | «hip lift» 1 | 1 | muy_baja | lift | 12 → 1 → **1** | muy_baja | 2 (low) |
| 1129299 | Disfraz De Mario Bross Kit Para Niños | «disfraz mario bros» 1 | 1 | muy_baja | bross | 21 → 5 → **3** | media ↑ | 2 (low) |
| 1551743 | NAILS NATURE REPAIR X2 | «nails nature repair» 1 | 1 | muy_baja | — | sin nombre | muy_baja | 3 (low) |
| 1593369 | sosten espalda descubierta | «sosten espalda descubierta» 1 | 1 | muy_baja | — | sin nombre | muy_baja | 3 (low) |
| 1633791 | CARTUCHERA MOSHILA UNIVERSITARIA ESTAMPA | «cartuchera universitaria» 1 | 1 | muy_baja | moshila | 1 → 1 → **1** | muy_baja | 2 (low) |
| 1644205 | Cabezote Carga Rapida Vex Original 20W | «cabezote vex» 1 | 1 | muy_baja | — | sin nombre | muy_baja | 2 (low) |
| 1669139 | 👖URBAN PRINTS 🖤 PANTALÓN CHALIS IMPORT | «pantalon chalis» 1 | 1 | muy_baja | urban prints | 1 → 1 → **1** | muy_baja | 3 (low) |
| 1708965 | DEXPAR 500ML | «dexpar» 1 | 1 | muy_baja | dexpar | 1 → 1 → **1** | muy_baja | 1 (—) |
| 1738138 | ATTACK ON TITAN #3 | «attack on titan» 2 | 1 | muy_baja | attack | 3 → 2 → **2** | muy_baja | 3 (low) |
| 1775491 | combo recortador vello n+sparring encias | «sparring» 1 | 1 | muy_baja | sparring | 1 → 1 → **1** | muy_baja | 3 (low) |
| 1821411 | combo picador manzana+balanza diigtal pe | «picador de manzana» 3 | 1 | muy_baja | diigtal | 1 → 1 → **1** | muy_baja | 3 (low) |
| 1851527 | CARILLAS DENTALES SNAPON SMILE | «snap on smile» 2 | 1 | muy_baja | snapon smile | 2 → 2 → **2** | muy_baja | 2 (low) |
| 1868979 | CAMIONETA COLECCIONABLE MIC-6954 | «camioneta coleccionable» 1 | 1 | muy_baja | — | sin nombre | muy_baja | 2 (low) |
| 1876203 | CALZADO SUECO TIPO CROCS MODA 0235-001 | «tipo crocs» 2 | 1 | muy_baja | crocs | 7 → 1 → **1** | muy_baja | 3 (low) |
| 1920162 | MATACUCARACHAS LA PATRONA | «matacucarachas» 2 | 1 | muy_baja | — | sin nombre | muy_baja | 1 (—) |
| 1942521 | Inducido Para Rotomartillo Bosch Gbh 2-2 | «inducido rotomartillo» 1 | 1 | muy_baja | — | sin nombre | muy_baja | 3 (low) |
| 1951906 | FORT.PLUS 1000ML | «fort plus» 4 | 1 | muy_baja | fort-plus | 1 → 1 → **1** | muy_baja | 25 (saturated) |
| 1982650 | Libro EL SECRETO RHONDA BYRNE | «el secreto rhonda» 1 | 1 | muy_baja | rhonda byrne | 2 → 2 → **2** | muy_baja | 3 (low) |
| 1982658 | libro LA CIENCIA DE HACERSE RICO WALLACE | «ciencia de hacerse rico» 1 | 1 | muy_baja | wallace | 1 → 1 → **1** | muy_baja | 3 (low) |
| 1982719 | libro HAZ QUE SUCEDA Luis Miguel Trujilo | «haz que suceda» 1 | 1 | muy_baja | trujilo | 1 → 1 → **1** | muy_baja | 2 (low) |
| 1983311 | LIBRO VUELVETE IMPARABLE 1 Lain Garcia C | «vuelvete imparable» 1 | 1 | muy_baja | lain | 2 → 1 → **1** | muy_baja | 2 (low) |
| 2010834 | Libro Los 7 Pilares Del Amor Propio Wal | «pilares del amor propio» 1 | 1 | muy_baja | — | sin nombre | muy_baja | 3 (low) |
| 2014852 | Hostas Exoticas Multicolor | «hostas» 1 | 1 | muy_baja | hostas | 1 → 1 → **1** | muy_baja | 1 (—) |
| 2029593 | Cuaderno Norma Cosido 50 Hojas Rayado | «cuaderno norma» 1 | 1 | muy_baja | — | sin nombre | muy_baja | 2 (low) |
| 2032959 | Ventilador Portátil Abanico FAN-20 FLY | «fan-20» 1 | 1 | muy_baja | — | sin nombre | muy_baja | 11 (high) |
| 2034712 | 04V DESINTOXICANTE Y OXIGENANTE CLOROFIL | «clorofila» 39 | 1 | muy_baja | clorofil | 1 → 1 → **1** | muy_baja | 1 (—) |
| 2050975 | Cuaderno Xpresarte Cosido 50 Hojas | «xpresarte» 1 | 1 | muy_baja | xpresarte | 1 → 1 → **1** | muy_baja | 2 (low) |
| 2089650 | Lonchera Ybh-13 - Compacta Y Práctica | «ybh-13» 1 | 1 | muy_baja | — | sin nombre | muy_baja | 1 (—) |
| 2095923 | RELOJ GT1 | «reloj gt1» 1 | 1 | muy_baja | — | sin nombre | muy_baja | 595 (saturated) |
| 2097260 | ZOO-HEMOSTAT N.F | «hemostat» 1 | 1 | muy_baja | zoo-hemostat | 1 → 1 → **1** | muy_baja | 1 (—) |
| 2106362 | Decenario grande santos de proteccion | «decenario» 1 | 1 | muy_baja | decenario | 1 → 1 → **1** | muy_baja | 2 (low) |
| 2107174 | Cuaderno Cosido 100 Hojas Rayadas Femeni | «cuaderno cosido 100 hojas» 1 | 1 | muy_baja | femeni | 2 → 1 → **1** | muy_baja | 2 (low) |
| 2109226 | fragancia manzana verde | «fragancia manzana verde» 1 | 1 | muy_baja | — | sin nombre | muy_baja | 1 (—) |
| 2126014 | Body tipo polo marcas martinas | «body tipo polo» 1 | 1 | muy_baja | — | sin nombre | muy_baja | 3 (low) |
| 2159788 | MULTIQUAT 200 SL HERBICIDA FATECO | «multiquat» 1 | 1 | muy_baja | multiquat | 1 → 1 → **1** | muy_baja | 1 (—) |
| 2164771 | The ordinary caffeine | «the ordinary caffeine» 2 | 1 | muy_baja | — | sin nombre | muy_baja | 3 (low) |
| 2171532 | INSECTICIDA LIQUIDO KATORI | «katori» 1 | 1 | muy_baja | katori | 1 → 1 → **1** | muy_baja | 1 (—) |
| 2172053 | GRINOT 304 SL HERBICIDA AVGUST | «grinot» 1 | 1 | muy_baja | grinot | 1 → 1 → **1** | muy_baja | 1 (—) |
| 2191126 | BUSO DE HOMBRE POLY LICRA 2105 | «buso poly licra» 1 | 1 | muy_baja | poly | 7 → 1 → **1** | muy_baja | 3 (low) |
| 2192073 | Camiseta Toy Story 5 Buzz y Woody 5 | «camiseta toy story» 1 | 1 | muy_baja | woody | 3 → 2 → **2** | muy_baja | 2 (low) |
| 2194162 | Riñonera Deportiva Canguro NA-BELT05 | «riñonera deportiva» 3 | 1 | muy_baja | — | sin nombre | muy_baja | 15 (saturated) |
| 2205171 | complejo b jarabe 1000 ml. total nutri | «complejo b jarabe» 1 | 1 | muy_baja | — | sin nombre | muy_baja | 2 (low) |
| 2215683 | Duo KORVEN Billetera Gorra CAP01 y TULA | «korven» 1 | 1 | muy_baja | korven | 1 → 1 → **1** | muy_baja | 2 (low) |
| 2218247 | shampo quita sal | «quita sal» 1 | 1 | muy_baja | shampo | 23 → 1 → **1** | muy_baja | 3 (low) |
| 2221893 | Biblia Letra 11 JUDA Compacta | «biblia letra 11» 1 | 1 | muy_baja | juda | 2 → 1 → **1** | muy_baja | 3 (low) |
| 2233057 | ARENA MAGICA ORIGINAL 250g | «arena magica» 1 | 1 | muy_baja | — | sin nombre | muy_baja | 126 (saturated) |
| 2267150 | Edredón Doble Faz Navidad 2026 | «edredon navidad» 1 | 1 | muy_baja | — | sin nombre | muy_baja | 15 (saturated) |
| 2269067 | Pijama Vestido Sexy Lenceria | «pijama vestido sexy» 1 | 1 | muy_baja | — | sin nombre | muy_baja | 2 (low) |
