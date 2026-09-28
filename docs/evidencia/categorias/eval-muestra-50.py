# -*- coding: utf-8 -*-
"""Run the real primary_category() over the 50 hand-pulled sample listings (docs/evidencia
source), using the real corpus frequency table. No DB access -- pure evaluation script for the
manual-review requirement of D-472 (b)."""
import sys
sys.path.insert(0, r"C:\Users\guerr\Documents\mse-wt-categorias")
import django
import os
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
django.setup()

from saturation_engine.services.product_categories import (
    distinct_categories, fold_category, primary_category, canonical_name,
)

# fold-key -> total listing count, from the real GROUP BY query (docs/evidencia source, 98 groups)
FREQ_RAW = {
 'hogar': 56778, 'belleza': 50267, 'moda': 48879, 'otro': 38895, 'tecnologia': 33962, 'salud': 31653,
 'bienestar': 28653, 'cocina': 15017, 'jugueteria': 14249, 'herramientas': 13078, 'ropa deportiva': 12361,
 'deportes': 11794, 'vehiculos': 11342, 'aseo': 11231, 'bisuteria': 11013, 'natural home': 8887,
 'sex shop': 7870, 'bebe': 6225, 'mascotas': 5173, 'camping': 4496, 'pinateria': 2946, 'navidad': 2876,
 'vaporizadores': 2098, 'pesca': 1867, 'ferreteria y cacharro': 1709, 'libros': 1527,
 'defensa personal': 1514, 'halloween': 1455, 'mad': 1449, 'papeleria': 1032, 'novedades': 580,
 'accesorios': 386, 'cyber days': 380, 'ropa': 342, 'juguetes': 315, 'otros': 255, 'electronica': 236,
 'calzado': 232, 'gadgets': 203, 'fitness': 194, 'bolsos': 157, 'importados': 89, 'gorras': 61,
 'textiles': 49, 'tenis': 49, 'salud y bienestar': 37, 'general': 34, 'moda funcional': 33, 'casual': 32,
 'cosmetologia erotica': 28, 'belleza & cuidado personal': 25, 'salud & nutricion': 23, 'sandalias': 22,
 'camisetas': 18, 'lubricantes': 16, 'alimentos & bebidas': 14, 'tg/technologia': 12,
 'cuidado personal y salud': 11, 'automovil': 11, 'botines': 10, 'mocasines': 9, 'bebes': 9, 'capilar': 7,
 'decoracion': 7, 'accesorios para vehiculos (carro, moto, bicicleta)': 7, 'perfumeria': 6,
 'belleza y cuidado personal': 6, 'corporal': 6, 'juguetes / ninos': 6, 'perfumes': 5, 'suplementos': 5,
 'cadenas': 5, 'salud y belleza': 4, 'juegos': 4, 'accesorios moda': 4, 'desarrollo': 4,
 'aceites para masajes': 4, 'zapatos casuales mujer': 4, 'combo': 3, 'higiene & limpieza': 3,
 'infantil': 3, 'bistureria': 3, 'automotriz': 3, 'bolsos, morrales': 2, 'hogar y accesorios': 2,
 'limpieza y aseo': 2, 'electrodomesticos': 2, 'electronicos': 2, 'decoracion para el hogar': 1,
 'deporte': 1, 'tg/importados': 1, 'electrodomestico': 1, 'bienestar sexual': 1, 'bebes y materno': 1,
 'billeteras': 1, 'motos': 1, 'combos': 1, 'cuidado personal': 1,
}
# frequency map keyed the same way primary_category expects: fold_category(canonical_name) -> count
FREQ = {}
for raw_key, n in FREQ_RAW.items():
    canon = canonical_name(raw_key)
    FREQ[fold_category(canon)] = FREQ.get(fold_category(canon), 0) + n

SAMPLES = [
 (1725819, "Combo Teclado Mouse Alambrico Español Po", ["Tecnologia"]),
 (1716553, "Tensiometro Brazo Digital Mas Oximetro", ["Salud"]),
 (1474789, "Corral Plegable Para Gato Y Perro Casa", ["Mascotas"]),
 (182637, "camilla massajeadora", ["Otro"]),
 (442935, "Pista De Puente Carro Camioneta Luces", ["Jugueteria"]),
 (2107279, "Secadora De Ropa Portátil", ["Hogar"]),
 (172963, "Gimnasia Pasiva Digital 8 Electro", ["Tecnologia"]),
 (907880, "CONFIDENT", ["Moda"]),
 (266066, "estante organizador de baño", ["Hogar"]),
 (2190764, "PANTALONETA DE HOMBRE POLY LICRA 2057", ["Ropa Deportiva"]),
 (1761367, "Combo x3 licras deportivas", ["Ropa Deportiva"]),
 (1685575, "CORTINA MAGNÉICA MOSQUITERA DE PUERTA", ["Hogar"]),
 (729444, "ARGOLLAS LINEA DE ORO", ["Otro"]),
 (1969976, "ZIRPA", ["Ropa Deportiva", "Moda"]),
 (1678934, "DIADEMA CON BLUETOOTH P39", ["Tecnologia", "Deportes"]),
 (2280584, "VIVONU LYMPHATIC DRAINAGE", ["Belleza", "Salud", "Bienestar"]),
 (1833804, "Buzo/Buso/Saco Algodón Perchado", ["Ropa Deportiva", "Moda", "Deportes"]),
 (1476576, "Cámara Gps 2k Auto/camioneta Con Panta", ["Tecnologia", "Vehículos"]),
 (2204450, "ESTERILIZADOR DE CEPILLOS AUTOMÁTICO", ["Belleza", "Salud", "Hogar"]),
 (2074247, "PROMO - 959 X 4", ["Moda", "Belleza"]),
 (2242934, "parlante Bluetooth ultraportátil", ["Tecnologia", "Otro"]),
 (1999624, "BODY MAGIC", ["Salud", "Bienestar"]),
 (1951394, "SET HERRAMIENTAS INFANTIL Y811-2", ["Tecnologia", "Bebé", "Jugueteria", "Piñateria"]),
 (2083778, "Conjunto short top tiras Ref: 307", ["Ropa Deportiva", "Moda"]),
 (1865199, "Bloques de construcción de silicona", ["Bebé", "Jugueteria"]),
 (1961443, "LAMPARA DE CRISTAL X8CM", ["Tecnologia", "Hogar", "Jugueteria"]),
 (1683481, "Mini licuadora portátil de 6 aspas", ["Ropa Deportiva", "Cocina", "Salud", "Deportes", "Bienestar", "Otro", "Herramientas"]),
 (1314593, "PERFUMES YARA+KHAMRAHESTUCHE+2PERFUMEROS", ["Moda", "Belleza", "Salud", "Sex Shop", "Aseo", "Bienestar", "Otro"]),
 (2075911, "ASAD+CLUBDENUIT+AFEET", ["Moda", "Belleza", "Salud", "Aseo", "Bienestar", "Otro"]),
 (1068236, "ASAD+1MILLION+BLEU+MANBLACK+PERFUMERO", ["Otro", "Bienestar", "Aseo", "Sex Shop", "Salud", "Belleza", "Moda"]),
 (1884950, "Citrado de Magnesio con Serum+E", ["Belleza", "Salud", "Natural Home", "Deportes", "Sex Shop", "Bienestar"]),
 (2256100, "Magnesio Puro Spray 250 ml", ["Tecnologia", "Cocina", "Belleza", "Hogar", "Natural Home", "Deportes", "Bienestar"]),
 (1481615, "MINI IMPRESORA PORTATIL TERMICA", ["Moda", "Tecnologia", "Hogar", "Otro", "Jugueteria", "Piñateria", "Herramientas", "Navidad"]),
 (1635718, "PERFUMES EROSFLAME+STRONGER+PERFUMERO", ["Moda", "Belleza", "Salud", "Sex Shop", "Aseo", "Bienestar", "Otro"]),
 (1853667, "JEANS SKINNY TELA STRESCH", ["Belleza", "Novedades", "Moda", "Accesorios", "Ropa", "Otro", "Calzado", "Bienestar"]),
 (1976272, "MICROFONO SOLAPÁ K9", ["Tecnologia", "Cocina", "Hogar", "Deportes", "Herramientas", "Libros"]),
 (1400592, "ESTANTE DE BAÑO Y LAVADORA", ["Moda", "Hogar", "Natural Home", "Mad", "Aseo", "Bienestar", "Otro", "Herramientas", "Navidad"]),
 (1964466, "Plancha De Cabello Remington replica", ["Bisutería", "Moda", "Belleza", "Hogar", "Otro", "Navidad"]),
 (2008683, "bad boy +perfumero", ["Moda", "Belleza", "Salud", "Hogar", "Natural Home", "Aseo", "Otro"]),
 (378230, "VATIDOR DE CREMA RECARGABLE", ["Ropa Deportiva", "Vaporizadores", "Mascotas", "Moda", "Tecnologia", "Cocina", "Hogar", "Natural Home", "Sex Shop", "Aseo", "Bienestar", "Camping", "Otro"]),
 (837809, "El Bombillo Luz Mata Zancudos", ["Bisutería", "Ropa Deportiva", "Vaporizadores", "Moda", "Tecnologia", "Cocina", "Belleza", "Salud", "Hogar", "Natural Home", "Aseo", "Otro"]),
 (901501, "Organizador Perchero sombrero 4 niveles", ["Bisutería", "Mascotas", "Moda", "Tecnologia", "Cocina", "Belleza", "Salud", "Hogar", "Natural Home", "Deportes", "Aseo", "Bienestar", "Defensa personal", "Otro", "Jugueteria", "Herramientas", "Navidad", "Halloween"]),
 (1492643, "Z Orientica Velvet Gold Caja", ["Bisutería", "Ropa Deportiva", "Vaporizadores", "Mascotas", "Moda", "Tecnologia", "Cocina", "Belleza", "Salud", "Hogar", "Natural Home", "Deportes", "Mad", "Sex Shop", "Bebé", "Aseo", "Bienestar", "Camping", "Pesca", "Defensa personal", "Otro", "Vehículos", "Jugueteria", "Piñateria", "Herramientas", "Navidad", "Halloween", "Libros", "papelería"]),
 (995867, "mantel mas funda navideño", ["Bisutería", "Ropa Deportiva", "Vaporizadores", "Mascotas", "Moda", "Tecnologia", "Cocina", "Belleza", "Salud", "Hogar", "Natural Home", "Deportes", "Mad", "Sex Shop", "Bebé", "Aseo", "Bienestar", "Camping", "Pesca", "Defensa personal", "Otro", "Vehículos", "Jugueteria", "Piñateria", "Herramientas", "Navidad", "Halloween", "Libros", "papelería", "Cyber days"]),
 (2073648, "eliminador de cucarachas y chiripas", ["Bisutería", "Ropa Deportiva", "Vaporizadores", "Mascotas", "Moda", "Tecnologia", "Cocina", "Belleza", "Salud", "Hogar", "Natural Home", "Deportes", "Mad", "Sex Shop", "Bebé", "Aseo", "Bienestar", "Camping", "Pesca", "Defensa personal", "Otro", "Vehículos", "Jugueteria", "Piñateria", "Herramientas", "Navidad", "Halloween", "Libros", "papelería"]),
 (1414729, "Ejercitador de Entrenamiento Personal", ["Bisutería", "Ropa Deportiva", "Mascotas", "Moda", "Tecnologia", "Belleza", "Salud", "Hogar", "Natural Home", "Deportes", "Aseo", "Bienestar", "Otro"]),
 (2217352, "COMBO #4 SILUETA PERFECTA", ["Belleza", "Novedades", "Gadgets", "Moda", "Accesorios", "Bolsos", "Ropa", "Otro", "Salud", "Calzado", "Bienestar"]),
 (2256569, "Máquina patillera T9 Buda", ["Bisutería", "Moda", "Tecnologia", "Belleza", "Salud", "Hogar", "Aseo", "Bienestar", "Otro", "Herramientas", "Cyber days"]),
 (1477157, "Cortador de Frutas", ["Otro", "Bienestar", "Bebé", "Hogar", "Salud", "Cocina", "Tecnologia", "Moda", "Mascotas", "Vaporizadores", "Ropa Deportiva", "Bisutería"]),
 (2171239, "K4613 SHORT AZUL DESFLECADO PEDRERIA B", ["Vehiculos", "Belleza", "Novedades", "Gadgets", "Moda", "Bebé", "Hogar", "Accesorios", "Bolsos", "Cocina", "Ropa", "Otro", "Electronica", "Tecnologia", "Salud", "Deportes", "Aseo", "Fitness", "Juguetes", "Mascotas", "Calzado", "Bienestar"]),
 (2207061, "Bases Motopro NS200 Manubrio Kit Tornill", ["Camping", "Ropa Deportiva", "Vaporizadores", "Mascotas", "Moda", "Tecnologia", "Salud", "Hogar", "Deportes", "Bebé", "Otro", "Vehículos"]),
 (2120054, "K4601 BOTA CAMPANA AZUL CLASICO", ["Vehiculos", "Belleza", "Novedades", "Gadgets", "Moda", "Bebé", "Hogar", "Accesorios", "Bolsos", "Cocina", "Ropa", "Otro", "Electronica", "Tecnologia", "Salud", "Deportes", "Aseo", "Fitness", "Juguetes", "Mascotas", "Calzado", "Bienestar"]),
]

print(f"{'pid':>9} | {'n':>2} | {'pick':<20} | title")
counts = {"picked": 0, "none": 0}
for pid, title, cats in SAMPLES:
    canon_cats = [canonical_name(c) for c in cats]
    # dedupe like distinct_categories would
    seen = set(); ded = []
    for c in canon_cats:
        k = fold_category(c)
        if k in seen: continue
        seen.add(k); ded.append(c)
    pick = primary_category(ded, title=title, frequency=FREQ)
    counts["picked" if pick else "none"] += 1
    print(f"{pid:>9} | {len(ded):>2} | {str(pick):<20} | {title}")
print(counts)
