"""Fixed Spanish vocabulary for the concept-v2 stage.

``dominio_uso`` answers *for what* a product is bought (its use domain), not
what it looks like: a thermal seed plush for cramps is ``salud_bienestar``, a
teddy bear is ``juguetes_juegos`` and a squeaky plush for dogs is ``mascotas``.
The list is closed: the LLM must pick one of :data:`DOMINIO_CODES` (enforced
through the JSON-schema ``enum``). :data:`DOMINIO_FALLBACK` is a *storage*
value only, written when the answer cannot be parsed or coerced; it is never
offered to the LLM and never guessed.

Coverage follows the real Dropi catalogue (research 03 §5: the first enum missed
parties/costumes, bags, jewellery, adult products and "not a product").
"""

from __future__ import annotations

import re
import unicodedata

# (code, label, what belongs here) — the description is shown to the LLM.
DOMINIOS: list[tuple[str, str, str]] = [
    ("salud_bienestar", "Salud y bienestar",
     "alivio de dolor y cólicos, terapia de calor o frío, masajeadores, ortopedia, "
     "cuidado médico, relajación, ansiedad y sueño (incluye peluches relajantes, antiestrés "
     "o que respiran)"),
    ("belleza_cuidado_personal", "Belleza y cuidado personal",
     "cabello (secadores, planchas, cepillos secadores), maquillaje, cuidado de la piel, "
     "uñas, depilación, afeitado, perfumes, higiene personal"),
    ("hogar_cocina", "Hogar y cocina",
     "utensilios y electrodomésticos de cocina, termos, loncheras, vajilla, textiles del "
     "hogar (cobijas, almohadas, alfombras, cortinas), muebles, baño"),
    ("decoracion", "Decoración",
     "adornos, cuadros, figuras y objetos decorativos, flores artificiales, velas y "
     "decoración para la casa"),
    ("iluminacion", "Iluminación",
     "lámparas, bombillos, cintas y luces LED, luces nocturnas, proyectores de estrellas "
     "o galaxias, linternas"),
    ("limpieza_organizacion", "Limpieza y organización",
     "productos y utensilios de limpieza, lavandería, organizadores, cajas, estantes, "
     "almacenamiento"),
    ("herramientas_ferreteria", "Herramientas y ferretería",
     "herramientas manuales y eléctricas, taladros, pegantes, medición, seguridad "
     "industrial, plomería, electricidad"),
    ("electronica_accesorios", "Electrónica y gadgets",
     "relojes inteligentes, cámaras, drones, baterías y cargadores genéricos, "
     "ventiladores portátiles, gadgets electrónicos (los audífonos van en audio_video)"),
    ("audio_video", "Audio y video",
     "audífonos (también inalámbricos, bluetooth o TWS), parlantes, micrófonos, "
     "televisores, TV box, proyectores de video"),
    ("celulares_accesorios", "Celulares y accesorios",
     "celulares, forros, protectores de pantalla, soportes, cables y cargadores de celular"),
    ("computacion_oficina", "Computación y oficina",
     "teclados, mouse, impresoras y sus rollos, accesorios de computador, sillas y "
     "escritorios de oficina"),
    ("juguetes_juegos", "Juguetes y juegos",
     "juguetes, peluches para jugar o regalar, muñecos, juegos de mesa, figuras "
     "coleccionables, juguetes didácticos"),
    ("bebes_maternidad", "Bebés y maternidad",
     "cuidado del bebé, lactancia, coches, cunas, sonajeros, monitores, embarazo"),
    ("mascotas", "Mascotas",
     "todo producto para perros, gatos u otras mascotas: juguetes para mascota, camas, "
     "comederos, correas, aseo"),
    ("deportes_fitness", "Deportes, fitness y aire libre",
     "ejercicio, gimnasio, bicicletas, camping, pesca, natación, ropa deportiva técnica"),
    ("ropa_calzado", "Ropa y calzado",
     "prendas de vestir, ropa interior, fajas, pijamas, zapatos, tenis, medias"),
    ("bolsos_accesorios_moda", "Bolsos y accesorios de moda",
     "bolsos, mochilas, morrales, maletas, billeteras, monederos, cosmetiqueras, gorras, "
     "sombreros, gafas, cinturones de vestir"),
    ("joyeria_relojes", "Joyería y relojes",
     "joyas, bisutería, collares, aretes, pulseras, relojes de pulsera no inteligentes"),
    ("automotriz_motos", "Automotriz y motos",
     "accesorios, limpieza y repuestos para carros y motos, cascos"),
    ("jardin_exterior", "Jardín y exterior",
     "jardinería, semillas, plantas, macetas, riego, piscinas, patio"),
    ("papeleria_arte", "Papelería y arte",
     "cuadernos, útiles escolares, papelería, arte, manualidades"),
    ("fiestas_eventos", "Fiestas y eventos",
     "piñatería, disfraces, máscaras, globos, decoración de fiestas, Halloween, Navidad"),
    ("bienestar_sexual", "Bienestar sexual",
     "juguetes y accesorios para adultos, lencería erótica, lubricantes"),
    ("alimentos_suplementos", "Alimentos y suplementos",
     "comida, bebidas, café, suplementos, vitaminas, productos naturales para ingerir"),
    ("no_producto", "No es un producto",
     "cobros de envío o flete (envío prioritario), seguros, servicios, pruebas, avisos "
     "sin un producto físico"),
]

DOMINIO_CODES: list[str] = [code for code, _, _ in DOMINIOS]
DOMINIO_FALLBACK = "no_clasificado"
DOMINIO_CHOICES: list[tuple[str, str]] = [(code, label) for code, label, _ in DOMINIOS] + [
    (DOMINIO_FALLBACK, "Sin clasificar (fallo de extracción)"),
]

USUARIOS: list[str] = ["ninos", "bebes", "adultos", "mujeres", "hombres", "mascotas", "general"]
USUARIO_FALLBACK = "general"

_DOMINIO_ALIASES = {
    # research-03 enum names and common free-text answers
    "juguetes_y_juegos": "juguetes_juegos",
    "juguetes": "juguetes_juegos",
    "jugueteria": "juguetes_juegos",
    "salud": "salud_bienestar",
    "bienestar": "salud_bienestar",
    "belleza": "belleza_cuidado_personal",
    "cuidado_personal": "belleza_cuidado_personal",
    "hogar": "hogar_cocina",
    "cocina": "hogar_cocina",
    "herramientas_y_bricolaje": "herramientas_ferreteria",
    "bricolaje": "herramientas_ferreteria",
    "ferreteria": "herramientas_ferreteria",
    "bolsos_y_accesorios": "bolsos_accesorios_moda",
    "bolsos": "bolsos_accesorios_moda",
    "moda": "bolsos_accesorios_moda",
    "joyeria_y_bisuteria": "joyeria_relojes",
    "bisuteria": "joyeria_relojes",
    "joyeria": "joyeria_relojes",
    "electronica_y_accesorios_celular": "electronica_accesorios",
    "electronica": "electronica_accesorios",
    "tecnologia": "electronica_accesorios",
    "audio": "audio_video",
    "celulares": "celulares_accesorios",
    "deporte_y_aire_libre": "deportes_fitness",
    "deportes": "deportes_fitness",
    "oficina_y_papeleria": "papeleria_arte",
    "papeleria": "papeleria_arte",
    "fiestas_disfraces_y_regalos": "fiestas_eventos",
    "fiestas": "fiestas_eventos",
    "pinateria": "fiestas_eventos",
    "adultos": "bienestar_sexual",
    "sex_shop": "bienestar_sexual",
    "alimentos_y_suplementos": "alimentos_suplementos",
    "alimentos": "alimentos_suplementos",
    "no_es_producto": "no_producto",
    "noproducto": "no_producto",
    "ropa": "ropa_calzado",
    "calzado": "ropa_calzado",
    "mascota": "mascotas",
    "bebes": "bebes_maternidad",
    "bebe": "bebes_maternidad",
    "jardin": "jardin_exterior",
    "automotriz": "automotriz_motos",
}
_STOPWORDS = {"y", "e", "de", "del", "para", "la", "el", "los", "las"}

_USUARIO_ALIASES = {
    "nino": "ninos", "ninos": "ninos", "nina": "ninos", "ninas": "ninos", "infantil": "ninos",
    "bebe": "bebes", "bebes": "bebes", "recien_nacido": "bebes",
    "adulto": "adultos", "adultos": "adultos",
    "mujer": "mujeres", "mujeres": "mujeres", "dama": "mujeres", "damas": "mujeres",
    "hombre": "hombres", "hombres": "hombres", "caballero": "hombres", "caballeros": "hombres",
    "mascota": "mascotas", "mascotas": "mascotas", "perro": "mascotas", "perros": "mascotas",
    "gato": "mascotas", "gatos": "mascotas",
    "general": "general", "todos": "general", "unisex": "general", "familia": "general",
}


def _norm(value: object) -> str:
    text = unicodedata.normalize("NFKD", str(value or "")).casefold()
    text = "".join(ch for ch in text if not unicodedata.combining(ch))
    return re.sub(r"[^0-9a-z]+", "_", text).strip("_")


def coerce_dominio(value: object) -> str:
    """Map an LLM answer to a code of :data:`DOMINIO_CODES`, else :data:`DOMINIO_FALLBACK`.

    Only exact codes, known aliases, the stop-word-free form ("salud y bienestar")
    and an *unambiguous* first-word prefix ("juguetes" -> juguetes_juegos) are
    accepted. Anything else is ``no_clasificado``: a domain is never guessed.
    """
    norm = _norm(value)
    if not norm:
        return DOMINIO_FALLBACK
    if norm in DOMINIO_CODES:
        return norm
    if norm in _DOMINIO_ALIASES:
        return _DOMINIO_ALIASES[norm]
    compact = "_".join(tok for tok in norm.split("_") if tok not in _STOPWORDS)
    if compact in DOMINIO_CODES:
        return compact
    if compact in _DOMINIO_ALIASES:
        return _DOMINIO_ALIASES[compact]
    first = compact.split("_")[0] if compact else ""
    if len(first) >= 4 and first != "no":
        matches = [code for code in DOMINIO_CODES if code.split("_")[0].startswith(first)]
        if len(matches) == 1:
            return matches[0]
    return DOMINIO_FALLBACK


def coerce_usuario(value: object) -> str:
    norm = _norm(value)
    if norm in USUARIOS:
        return norm
    return _USUARIO_ALIASES.get(norm, USUARIO_FALLBACK)


def dominio_prompt_lines() -> str:
    """One line per domain (``- code: what belongs here``) for the system prompt."""
    return "\n".join(f"- {code}: {desc}" for code, _, desc in DOMINIOS)
