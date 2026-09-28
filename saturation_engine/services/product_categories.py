"""Categoría de Dropi limpia por listado y por clúster (D-472 (b), docs/ui-v2.md).

Por qué existe: ``products.taxonomy_concept`` nunca se calculó (0 de 221,840 activos, H-515) y
``clusters_v2.dominio_uso`` (concept-v2, LLM) solo cubre el 5 % de los clústeres de ``cv2.8``
(8,602/172,556, H-515) — el filtro «Todas las categorías» del explorador estaba vacío en la práctica.
Dropi sí manda categorías en ``products.raw_data['categories']`` para el 98.5 % de los activos
(218,471/221,840, H-515), pero **no** son una taxonomía limpia:

* Solo traen ``name`` (sin ``id`` ni jerarquía padre/hijo) — confirmado con
  ``SELECT DISTINCT jsonb_object_keys(elem) FROM products, jsonb_array_elements(...)``.
* 130 cadenas distintas activas se pliegan en 98 claves tras quitar mayúsculas/acentos
  (p. ej. ``MODA`` / ``moda`` / ``Moda`` son la misma categoría) — ver ``CANONICAL_CATEGORY_MAP``.
* Un 0.7 % de los listados activos (el catálogo crece con el scraper; medido ≈ 1,558/223,031, H-516)
  traen 11–30 categorías a la vez: un patrón de «marcar todo» para visibilidad, no una elección real.
  Tomarlas todas sin filtrar metería ruido: un producto de tecnología terminaría con «Sex Shop» o
  «Piñateria» como categoría si esa fuera la primera del arreglo.

Este módulo es **puro** (sin acceso a BD): la tabla de frecuencias por categoría y el «voto» del
proveedor/clúster los calcula el llamador (``compute_product_categories`` / ``compute_category_rollup``)
y se pasan como parámetro, para que la lógica de decisión se pueda probar con datos fijos.

Algoritmo de ``primary_category`` (medido en una muestra de 50 listados a mano, H-517):

1. 0 categorías -> ``None`` («sin categoría», sin cambio respecto a hoy).
2. 1 categoría -> esa (trivial).
3. ≥ 2 categorías: si el título contiene, palabra por palabra, el nombre completo de alguna
   categoría (y de una sola, sin empate) -> esa gana siempre («coincide con el título»,
   la señal más fuerte de las tres).
4. Si no hay coincidencia de título y hay ``≤ SMALL_N_THRESHOLD`` categorías -> la más *específica*,
   aproximada por rareza en el catálogo (menor frecuencia global = categoría más angosta, p. ej.
   «Cocina» sobre «Hogar»). Heurística imperfecta cuando ninguna categoría aparece en el título
   (documentado en la evidencia con contraejemplos reales); es la mejor señal disponible sin
   jerarquía real.
5. Si no hay coincidencia de título y hay ``> SMALL_N_THRESHOLD`` categorías (relleno, H-516) ->
   ``None``: la lista es ruido y adivinar por rareza empeora las cosas (medido, H-517). El llamador
   rellena con la moda del proveedor (``neighbor_mode``) antes de guardar; si tampoco hay moda,
   queda «sin categoría» — más honesto que una categoría inventada.
"""

from __future__ import annotations

import re
import unicodedata
from typing import Any, Mapping, Sequence

from saturation_engine.services.concept_text import product_categories

#: Escrito en ``products.category_version`` / usado por ``--only-missing``. Suba esta versión
#: cuando cambie el algoritmo (canónicos, umbral, orden de las reglas) para que se recalculen.
CATEGORY_VERSION = "cat-v1"

#: Por debajo (inclusive) de esta cantidad de categorías en el listado, sin coincidencia de
#: título, se confía en la lista completa (regla 4). Por encima, se trata como relleno (regla 5).
#: Justificación: en la muestra estudiada el 87 % de los listados activos con categorías tiene
#: ≤ 3 (H-516); el propio encargo señala 11–28 a la vez como el patrón de relleno observado en los
#: lotes de etiquetas.
SMALL_N_THRESHOLD = 3

#: Palabras conectoras que no cuentan como señal al comparar categoría vs. título, y que no se
#: capitalizan al limpiar un nombre TODO-MAYÚSCULAS (regla ortográfica del español, aproximada).
_MINOR_WORDS = {"y", "de", "del", "la", "el", "en", "para", "a", "con", "sin", "los", "las", "un", "una"}

#: fold(nombre crudo) -> nombre canónico a mostrar. Construido a mano a partir del conteo real de
#: ``docs/evidencia/2026-09-28-categorias.md`` §2 (130 cadenas activas -> 98 claves): para cada
#: clave se tomó la grafía más frecuente y, si es TODO-MAYÚSCULAS, se pasó por
#: :func:`_titleize_upper`. Un nombre nuevo que no esté aquí (categoría añadida por Dropi después de
#: esta medición) cae en el mismo :func:`_titleize_upper` vía :func:`canonical_name` — degradación
#: razonable, no un error.
CANONICAL_CATEGORY_MAP: dict[str, str] = {
    "hogar": "Hogar",
    "belleza": "Belleza",
    "moda": "Moda",
    "otro": "Otro",
    "tecnologia": "Tecnologia",
    "salud": "Salud",
    "bienestar": "Bienestar",
    "cocina": "Cocina",
    "jugueteria": "Jugueteria",
    "herramientas": "Herramientas",
    "ropa deportiva": "Ropa Deportiva",
    "deportes": "Deportes",
    "vehiculos": "Vehículos",
    "aseo": "Aseo",
    "bisuteria": "Bisutería",
    "natural home": "Natural Home",
    "sex shop": "Sex Shop",
    "bebe": "Bebé",
    "mascotas": "Mascotas",
    "camping": "Camping",
    "pinateria": "Piñateria",
    "navidad": "Navidad",
    "vaporizadores": "Vaporizadores",
    "pesca": "Pesca",
    "ferreteria y cacharro": "Ferretería y Cacharro",
    "libros": "Libros",
    "defensa personal": "Defensa personal",
    "halloween": "Halloween",
    "mad": "Mad",
    "papeleria": "Papelería",
    "novedades": "Novedades",
    "accesorios": "Accesorios",
    "cyber days": "Cyber Days",
    "ropa": "Ropa",
    "juguetes": "Juguetes",
    "otros": "Otros",
    "electronica": "Electronica",
    "calzado": "Calzado",
    "gadgets": "Gadgets",
    "fitness": "Fitness",
    "bolsos": "Bolsos",
    "importados": "Importados",
    "gorras": "Gorras",
    "textiles": "Textiles",
    "tenis": "Tenis",
    "salud y bienestar": "Salud y Bienestar",
    "general": "General",
    "moda funcional": "Moda Funcional",
    "casual": "Casual",
    "cosmetologia erotica": "Cosmetología erótica",
    "belleza & cuidado personal": "Belleza y Cuidado Personal",
    "salud & nutricion": "Salud y Nutrición",
    "sandalias": "Sandalias",
    "camisetas": "Camisetas",
    "lubricantes": "Lubricantes",
    "alimentos & bebidas": "Alimentos y Bebidas",
    "tg/technologia": "Tecnología (TG)",
    "cuidado personal y salud": "Cuidado Personal y Salud",
    "automovil": "Automóvil",
    "botines": "Botines",
    "mocasines": "Mocasines",
    "bebes": "Bebés",
    "capilar": "Capilar",
    "decoracion": "Decoración",
    "accesorios para vehiculos (carro, moto, bicicleta)": "Accesorios para Vehículos",
    "perfumeria": "Perfumería",
    "belleza y cuidado personal": "Belleza y Cuidado Personal",
    "corporal": "Corporal",
    "juguetes / ninos": "Juguetes para Niños",
    "perfumes": "Perfumes",
    "suplementos": "Suplementos",
    "cadenas": "Cadenas",
    "salud y belleza": "Salud y Belleza",
    "juegos": "Juegos",
    "accesorios moda": "Accesorios de Moda",
    "desarrollo": "Desarrollo",
    "aceites para masajes": "Aceites para masajes",
    "zapatos casuales mujer": "Zapatos Casuales Mujer",
    "combo": "Combo",
    "higiene & limpieza": "Higiene y Limpieza",
    "infantil": "Infantil",
    "bistureria": "Bisutería",
    "automotriz": "Automotriz",
    # "Bolsos, Morrales" en Dropi -> sin coma: rompería el separador de ?categoria= (split_param).
    "bolsos, morrales": "Bolsos y Morrales",
    "hogar y accesorios": "Hogar y Accesorios",
    "limpieza y aseo": "Limpieza y Aseo",
    "electrodomesticos": "Electrodomésticos",
    "electronicos": "Electrónicos",
    "decoracion para el hogar": "Decoración para el hogar",
    "deporte": "Deporte",
    "tg/importados": "Importados (TG)",
    "electrodomestico": "Electrodomésticos",
    "bienestar sexual": "Bienestar Sexual",
    "bebes y materno": "Bebés y Materno",
    "billeteras": "Billeteras",
    "motos": "Motos",
    "combos": "Combos",
    "cuidado personal": "Cuidado Personal",
}


def fold_category(name: str) -> str:
    """Clave de agrupación: NFKC, sin acentos, minúsculas, espacios colapsados.

    Misma familia de plegado que ``title_core`` / ``views.v2.common.fold`` (D-472 (b) §1): dos
    grafías de la misma categoría («MODA», «moda», «Moda») deben caer en la misma clave.
    """
    if not name:
        return ""
    text = unicodedata.normalize("NFKC", str(name)).strip()
    text = unicodedata.normalize("NFKD", text)
    text = "".join(ch for ch in text if not unicodedata.combining(ch))
    text = text.casefold()
    return re.sub(r"\s+", " ", text).strip()


def _titleize_upper(name: str) -> str:
    """``"FERRETERIA Y CACHARRO"`` -> ``"Ferreteria Y Cacharro"``-ish: capitaliza cada palabra salvo
    las conectoras (que quedan en minúscula, salvo si son la primera palabra)."""
    parts = re.split(r"(\s+)", name)
    out: list[str] = []
    first = True
    for part in parts:
        if part == "" or part.isspace():
            out.append(part)
            continue
        low = part.lower()
        if not first and low in _MINOR_WORDS:
            out.append(low)
        else:
            out.append(low[:1].upper() + low[1:])
        first = False
    return "".join(out)


def canonical_display(name: str) -> str:
    """Limpieza genérica (sin tabla) para una categoría nueva no vista en ``CANONICAL_CATEGORY_MAP``."""
    cleaned = re.sub(r"\s+", " ", str(name).strip())
    if cleaned and cleaned.isupper() and any(ch.isalpha() for ch in cleaned):
        return _titleize_upper(cleaned)
    return cleaned


def canonical_name(raw_name: str) -> str:
    """Nombre de categoría a mostrar: el de la tabla curada si se conoce, si no la limpieza genérica."""
    key = fold_category(raw_name)
    mapped = CANONICAL_CATEGORY_MAP.get(key)
    if mapped:
        return mapped
    return canonical_display(raw_name)


def distinct_categories(raw_data: Any) -> list[str]:
    """Nombres canónicos, sin duplicados (por clave plegada), en el orden en que aparecen."""
    seen: set[str] = set()
    out: list[str] = []
    for raw in product_categories(raw_data):
        key = fold_category(raw)
        if not key or key in seen:
            continue
        seen.add(key)
        out.append(canonical_name(raw))
    return out


def _title_words(text: str | None) -> set[str]:
    if not text:
        return set()
    folded = fold_category(text)
    words = re.findall(r"[a-z0-9]+", folded)
    return {w for w in words if len(w) >= 3 and w not in _MINOR_WORDS}


def title_keyword_category(categories: Sequence[str], title: str | None) -> str | None:
    """La única categoría cuyas palabras están *todas* en el título; ``None`` si ninguna o si hay
    empate entre dos igual de buenas (ambigüedad real, no se adivina)."""
    title_words = _title_words(title)
    if not title_words:
        return None
    scored: list[tuple[int, str]] = []
    for cat in categories:
        cat_words = _title_words(cat)
        if cat_words and cat_words <= title_words:
            scored.append((len(cat_words), cat))
    if not scored:
        return None
    scored.sort(key=lambda t: -t[0])
    if len(scored) >= 2 and scored[0][0] == scored[1][0]:
        return None
    return scored[0][1]


def primary_category(
    categories: Sequence[str],
    *,
    title: str | None = None,
    frequency: Mapping[str, int] | None = None,
    neighbor_mode: str | None = None,
    small_n_threshold: int = SMALL_N_THRESHOLD,
) -> str | None:
    """La categoría principal «limpia» de un listado. Ver las 5 reglas en el docstring del módulo.

    ``categories``: ya canónicas y sin duplicados (:func:`distinct_categories`). ``frequency``:
    clave plegada -> nº de listados del catálogo con esa categoría (rareza = especificidad, regla
    4); si no se da, la regla 4 usa el primero de la lista. ``neighbor_mode``: categoría más votada
    entre los vecinos del listado (mismo proveedor u otra fuente que decida el llamador; regla 5).
    """
    cats = list(categories)
    if not cats:
        return None
    if len(cats) == 1:
        return cats[0]

    kw = title_keyword_category(cats, title)
    if kw is not None:
        return kw

    if len(cats) <= small_n_threshold:
        if frequency:
            return min(cats, key=lambda c: (frequency.get(fold_category(c), 0), cats.index(c)))
        return cats[0]

    # Relleno (> small_n_threshold, sin coincidencia de título): no se adivina por rareza sobre una
    # lista ruidosa (medido, H-517); solo la moda del vecindario, si el llamador la trae.
    return neighbor_mode
