"""Identidad de proveedor: cuentas de Dropi que son el mismo negocio (H-212, D-214 → D-220).

Un mismo negocio aparece en Dropi con varias cuentas (``supplier_id`` distintos): «GRAVIFLY» (5076, 167740,
207761), «Alimentos Nutricionales Natural Health SAS» (348116, 302619)... Contar esas cuentas como proveedores
distintos infla ``n_suppliers`` y ensucia el criterio «≤ 2 proveedores» de los ganadores. La versión ``sg-v1`` de
las reglas se materializa en ``supplier_groups`` (``manage.py build_supplier_groups --version sg-v1``) y la usan
``build_clusters_v2`` y ``score_winners_v2`` para contar identidades en vez de cuentas (``docs/supplier-identity.md``).

Piezas puras (``tests/test_supplier_identity.py``):

* ``normalize_name`` — minúsculas, sin tildes ni puntuación, sin palabras vacías de razón social
  («distribuidora», «sas», «store», «tienda», «online», «importadora»…, ``NAME_STOPWORDS``); '' si es un marcador
  (``null``, ``undefined``) o queda muy corto;
* ``distinctive_name`` — un nombre de una sola palabra genérica («novedades», «bodega», «belleza»…,
  ``GENERIC_STORE_WORDS``) no identifica a un negocio: no enlaza por nombre;
* ``normalize_person`` / ``generic_person`` — nombre de la persona de contacto; los nombres de pila comunes
  («juan», «maria»…, ``GENERIC_FIRST_NAMES``) o compartidos por más de ``max_person_share`` cuentas no apoyan un
  enlace por nombre;
* ``normalize_phone`` — solo dígitos, sin el prefijo 57; '' si no parece un teléfono (longitud, un solo dígito
  repetido, secuencias);
* ``normalize_url`` — host (+ la ruta que identifica la cuenta en redes sociales y plataformas, ``PATH_HOSTS``); ''
  si es un marcador o una URL excluida (``URL_EXCLUDED_HOSTS``: enlaces de registro de afiliado de Dropi y
  similares, que apuntan a la propia cuenta y no a una tienda);
* ``group_suppliers`` — enlaces por teléfono, URL y nombre (+ persona o ciudad) y componentes conexas (union-find):
  el ``group_id`` es el menor ``supplier_id`` de la componente;
* ``identity_rows`` — una fila por cuenta para ``supplier_groups`` con su ``reason`` y ``evidence``.

``sg-v2`` (H-450…H-459, D-430…D-439) añade dos enlaces por **catálogo** a las reglas de ``sg-v1`` (que no cambian):

* ``co_upload`` — las dos cuentas publicaron al menos ``link_co_upload`` productos **a la vez** (≤ 10 min, por la hora
  que Dropi pone al nombre del archivo de la galería: ``colombia/products/<id>/<epoch><nombre original>``) con la
  misma foto exacta (pHash) o el mismo archivo original (nombre no genérico). Dos negocios distintos pueden usar la
  misma foto de fábrica, pero no la suben una y otra vez en el mismo minuto: la densidad de pares de fotos
  compartidas a ≤ 10 min es ~1,000 veces la de fondo (H-450);
* ``name_catalog`` — comparten un nombre distintivo entre tienda y persona de contacto («UNMERCO» / persona
  «Unmerco», «King Jackets») y además al menos una foto exacta en común (o una co-subida); si el nombre solo coincide
  entre personas de contacto, un listado idéntico (foto + precio + título) o una co-subida.

Piezas puras de ``sg-v2``: ``parse_upload_name``, ``generic_upload_name``, ``title_similarity``,
``catalog_evidence`` (agrega pares de productos en evidencia por pareja de cuentas) y ``name_keys``. La lectura de
la BD es ``load_catalog_evidence``.

No son señal de identidad (no se usan): las bodegas (``warehouse_product``; la 7582 la comparten 20 cuentas, H-248;
en ``mse_dev`` cada cuenta tiene la suya: 4 de las 157 parejas de ``sg-v1`` comparten una, H-455), la categoría, el
plan ni el logo.

``sg-v3`` (propuesta, H-615…H-619, D-595…D-599) añade a ``sg-v2`` el enlace ``catalog_mirror`` («catálogo espejo»):
dos cuentas publican **muchos** listados casi idénticos (título casi igual y el mismo precio) y además hay un apoyo
que un revendedor no tiene: el mismo **stock** no redondo en varios listados (inventario compartido), una co-subida o
un nombre en común. El catálogo espejo sin apoyo no enlaza (perfumerías con fotos de marca, H-453). Piezas puras:
``ListingRecord``, ``informative_stock``, ``mirror_candidate_pairs``, ``mirror_evidence`` (``MirrorPair``),
``name_tokens`` y ``shared_name``; la lectura de la BD es ``load_mirror_evidence``.
"""

from __future__ import annotations

import re
import statistics
import unicodedata
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Iterable, Mapping

#: palabras de razón social / relleno que no identifican al negocio (se quitan del nombre de tienda)
NAME_STOPWORDS = frozenset("""
distribuidora distribuidoras distribuciones distribucion distribuidor comercializadora comercializadoras
importadora importadoras importaciones importacion importador import imports sas s a sa ltda limitada eu e u cia y
compania company co corp store stores tienda tiendas shop shops oficial official online virtual group grupo
inversiones the el la los las de del da di en con by colombia col bogota medellin cali
""".split())

#: palabras que, solas, no identifican una tienda («Novedades», «La Bodega», «Belleza»): un nombre de tienda
#: normalizado de UNA sola de estas palabras no enlaza por nombre (sí por teléfono o URL)
GENERIC_STORE_WORDS = frozenset("""
novedades variedades bodega bodegas shopping belleza chic moda modas hogar mayorista mayoristas mayor detal ofertas
oferta promociones promocion market mercado outlet express center centro premium pro plus tecnologia tech
accesorios importados general global mundo fashion home beauty style estilo click compras compra venta ventas
negocio negocios super mega megastore total top best one casa drop dropshipping dropi proveedor proveedores
catalogo cosmeticos perfumeria perfumes joyeria calzado ropa jugueteria ferreteria papeleria electronica
relojeria regalos detalles hogar cocina deportes salud natural naturales
""".split())

#: nombres de pila comunes: una persona de contacto cuyo nombre normalizado solo tiene estas palabras no apoya un
#: enlace por nombre de tienda (con 4,616 cuentas «juan» aparece 174 veces; D-220)
GENERIC_FIRST_NAMES = frozenset("""
juan jose luis carlos andres maria john jhon diego daniel cristian david jorge diana santiago laura julian sebastian
miguel sandra camilo ana leidy daniela jesus kevin brayan edgar edwin luz sergio claudia angie oscar mauricio
valentina victor monica fabian william alejandro alejandra felipe paula andrea carolina natalia jhonatan jonathan
johan juliana manuel alexander fernando ricardo javier mario pedro nelson hector alberto camila stiven steven
""".split())

PLACEHOLDER_TEXT = frozenset({"", "null", "none", "undefined", "n a", "na", "sin nombre", "no aplica", "-", "."})

#: hosts donde la ruta identifica la cuenta (redes sociales, enlaces de WhatsApp, agregadores, plataformas): la clave
#: es host + la ruta hasta el primer segmento que no es genérico (``PATH_GENERIC_SEGMENTS``)
PATH_HOSTS = frozenset({
    "facebook.com", "m.facebook.com", "web.facebook.com", "instagram.com", "tiktok.com", "twitter.com", "x.com",
    "youtube.com", "wa.me", "api.whatsapp.com", "linktr.ee", "linkr.bio", "beacons.ai", "bit.ly",
    "admin.shopify.com", "app.rocketfy.co", "drive.google.com",
})
#: segmentos de ruta que no identifican nada por sí solos: ``wa.me/message/<código>``, ``admin.shopify.com/store/<x>``,
#: ``app.rocketfy.co/perfil/<x>``, ``drive.google.com/drive/folders/<id>``, ``youtube.com/channel/<id>``
PATH_GENERIC_SEGMENTS = frozenset({"message", "qr", "store", "perfil", "profile", "drive", "folders", "channel", "c",
                                   "user", "u", "pages", "share", "send"})
#: compatibilidad con la medición de la calibración (``scripts/supplier_duplicates_report.py``)
SOCIAL_HOSTS = PATH_HOSTS

#: URLs que no identifican una tienda: el enlace de registro de afiliado de Dropi (``app.dropi.co/auth/register?afl=N``;
#: 64 de las 67 cuentas con ``app.dropi.co`` ponen su propio id en ``afl``) y el de plataformas marca blanca iguales
URL_EXCLUDED_HOSTS = frozenset({"app.dropi.co", "dropi.co", "app.seventyblock.com", "app.vendeovende.com"})
URL_EXCLUDED_PATH_MARKERS = ("/auth/register",)

_WS = re.compile(r"\s+")
_NON_ALNUM = re.compile(r"[^a-z0-9]+")


def _fold(text: str | None) -> str:
    t = unicodedata.normalize("NFKD", (text or "").lower())
    return "".join(c for c in t if not unicodedata.combining(c))


def _tokens(text: str | None) -> list[str]:
    return _NON_ALNUM.sub(" ", _fold(text)).split()


def normalize_name(name: str | None) -> str:
    """«Distribuidora Alma Verde Naturals S.A.S.» → «alma verde naturals»; '' si no queda nada útil."""
    t = " ".join(_tokens(name))
    if t in PLACEHOLDER_TEXT:
        return ""
    toks = [w for w in t.split() if w not in NAME_STOPWORDS]
    out = " ".join(toks)
    return out if len(out.replace(" ", "")) >= 3 else ""


def distinctive_name(norm: str) -> bool:
    """Un nombre normalizado identifica a un negocio si tiene ≥ 2 palabras o una sola que no es genérica."""
    toks = norm.split()
    if not toks:
        return False
    return len(toks) >= 2 or toks[0] not in GENERIC_STORE_WORDS


def normalize_person(name: str | None) -> str:
    """Persona de contacto: minúsculas, sin tildes ni puntuación ni palabras de razón social; '' si no queda nada."""
    t = " ".join(_tokens(name))
    if t in PLACEHOLDER_TEXT:
        return ""
    out = " ".join(w for w in t.split() if w not in NAME_STOPWORDS)
    return out if len(out.replace(" ", "")) >= 2 else ""


def generic_person(norm: str, freq: Mapping[str, int] | None = None, max_share: int | None = None) -> bool:
    """Nombre de persona que no apoya un enlace: vacío, solo nombres de pila comunes, o compartido por más de
    ``max_share`` cuentas (``freq`` = cuentas por nombre normalizado)."""
    toks = norm.split()
    if not toks or all(t in GENERIC_FIRST_NAMES for t in toks):
        return True
    return bool(max_share) and freq is not None and freq.get(norm, 0) > int(max_share)


def normalize_city(city: str | None) -> str:
    return " ".join(_tokens(city))


def normalize_phone(phone: str | None) -> str:
    """Solo dígitos; quita el 57 de un número de 12 dígitos; '' si no parece un teléfono colombiano."""
    d = re.sub(r"\D", "", phone or "")
    if len(d) == 12 and d.startswith("57"):
        d = d[2:]
    if not 7 <= len(d) <= 10:
        return ""
    if len(set(d)) <= 2 or d in "0123456789012345" or d in "9876543210987654":
        return ""
    return d


def normalize_url(url: str | None) -> str:
    """Host sin esquema ni ``www.``; en redes sociales y plataformas (``PATH_HOSTS``), host + la ruta que identifica
    la cuenta; '' si es un marcador, no tiene dominio o está excluida (``URL_EXCLUDED_HOSTS``, registro de afiliado)."""
    u = (url or "").strip().lower()
    if u in PLACEHOLDER_TEXT:
        return ""
    u = re.sub(r"^[a-z]+://", "", u)
    u = u.split("#")[0]
    host, _, rest = u.partition("/")
    host = host.split("?")[0].split(":")[0]
    for prefix in ("www.", "ww."):
        host = host.removeprefix(prefix)
    if not host or "." not in host:
        return ""
    path = rest.split("?")[0]
    if host in URL_EXCLUDED_HOSTS or any(m in "/" + path for m in URL_EXCLUDED_PATH_MARKERS):
        return ""
    if host in PATH_HOSTS:
        if "profile.php" in rest:  # facebook.com/profile.php?id=N
            m = re.search(r"id=(\d+)", rest)
            return f"{host}/profile/{m.group(1)}" if m else ""
        segs = [s for s in path.strip("/").split("/") if s]
        for i, s in enumerate(segs):
            if s not in PATH_GENERIC_SEGMENTS:
                return f"{host}/{'/'.join(segs[:i + 1])}"
        return ""  # only generic segments (wa.me/message/, admin.shopify.com/store/): identifies nothing
    return host


class UnionFind:
    """Union-find cuya raíz es siempre el menor id de la componente (``group_id`` determinista)."""

    def __init__(self):
        self.parent: dict[int, int] = {}

    def find(self, x: int) -> int:
        self.parent.setdefault(x, x)
        while self.parent[x] != x:
            self.parent[x] = self.parent[self.parent[x]]
            x = self.parent[x]
        return x

    def union(self, a: int, b: int) -> None:
        ra, rb = self.find(a), self.find(b)
        if ra != rb:
            lo, hi = (ra, rb) if ra < rb else (rb, ra)
            self.parent[hi] = lo


@dataclass
class SupplierRecord:
    supplier_id: int
    store_name: str | None = None
    person_name: str | None = None
    phone: str | None = None
    url: str | None = None
    cities: tuple = ()


#: tipos de enlace (``supplier_groups.reason``), del más fuerte al más débil
LINK_PHONE, LINK_URL, LINK_NAME_PERSON, LINK_NAME_CITY, LINK_NAME = "phone", "url", "name_person", "name_city", "name"
#: enlaces por catálogo de ``sg-v2`` (D-430)
LINK_CO_UPLOAD, LINK_NAME_CATALOG = "co_upload", "name_catalog"
#: enlace por catálogo espejo de ``sg-v3`` (propuesta D-595)
LINK_CATALOG_MIRROR = "catalog_mirror"
REASON_SELF = "self"
LINK_PRIORITY = {LINK_PHONE: 0, LINK_URL: 1, LINK_NAME_PERSON: 2, LINK_NAME_CITY: 3, LINK_CO_UPLOAD: 4,
                 LINK_NAME_CATALOG: 5, LINK_CATALOG_MIRROR: 6, LINK_NAME: 7}
LINK_KINDS = (LINK_PHONE, LINK_URL, LINK_NAME_PERSON, LINK_NAME_CITY, LINK_CO_UPLOAD, LINK_NAME_CATALOG,
              LINK_CATALOG_MIRROR, LINK_NAME)


# -----------------------------------------------------------------------------
# Catálogo compartido (sg-v2): co-subidas y listados idénticos entre cuentas
# -----------------------------------------------------------------------------
#: ``colombia/products/<id>/<epoch de 10 dígitos><nombre original>``: Dropi antepone la hora de subida (s)
_UPLOAD_NAME = re.compile(r"^(\d{10})(.+)$")
#: nombres de archivo que cualquiera sube («1.jpg», «image.png», «portada.png»): no identifican un archivo concreto
GENERIC_UPLOAD_STEMS = frozenset({
    "image", "imagen", "images", "img", "foto", "fotos", "photo", "descarga", "download", "portada", "logo", "banner",
    "untitled", "sin titulo", "captura", "screenshot", "whatsapp image", "producto", "product",
})


def parse_upload_name(url_s3: str | None) -> tuple[int | None, str]:
    """(hora de subida en segundos epoch, nombre original en minúsculas) del archivo de una foto de la galería;
    ``(None, '')`` si el nombre no lleva la hora de Dropi (URL de CDN ajeno, uuid...)."""
    name = (url_s3 or "").rsplit("/", 1)[-1]
    m = _UPLOAD_NAME.match(name)
    if not m:
        return None, ""
    return int(m.group(1)), m.group(2).strip().lower()


def generic_upload_name(orig: str | None) -> bool:
    """Un nombre original que no identifica un archivo: vacío, ≤ 3 caracteres útiles, un número corto («1.jpg»,
    «02.png»), o una palabra de relleno (``GENERIC_UPLOAD_STEMS``)."""
    if not orig:
        return True
    stem = re.sub(r"\.[a-z0-9]{2,5}$", "", orig.strip().lower())
    stem = re.sub(r"\s*\(\d+\)\s*$", "", stem).strip()
    compact = re.sub(r"[^a-z0-9]+", "", stem)
    if len(compact) <= 3 or (compact.isdigit() and len(compact) <= 4):
        return True
    return stem in GENERIC_UPLOAD_STEMS


def title_similarity(a: str | None, b: str | None) -> float:
    """Jaccard de las palabras (minúsculas, sin tildes ni puntuación) de dos títulos."""
    ta, tb = set(_tokens(a)), set(_tokens(b))
    return len(ta & tb) / len(ta | tb) if (ta or tb) else 0.0


@dataclass(frozen=True)
class ProductPair:
    """Dos productos de cuentas distintas que comparten una foto exacta o el archivo original de una foto."""
    product_a: int
    product_b: int
    supplier_a: int
    supplier_b: int
    same_photo: bool = False  # un pHash exacto en común (de un pHash que no es un hub)
    file_name: str | None = None  # nombre original común (subidas a ≤ 1 h), si lo hay
    ts_a: int | None = None  # primera subida de la galería de cada producto (epoch s)
    ts_b: int | None = None
    price_a: float | None = None
    price_b: float | None = None
    title_a: str | None = None
    title_b: str | None = None


@dataclass
class CatalogPair:
    """Evidencia de catálogo entre dos cuentas (cada cifra = productos distintos del lado que tiene menos)."""
    n_shared_photo: int = 0  # productos con una foto exacta en común
    n_same_listing: int = 0  # … y además el mismo precio y un título casi igual
    n_co_upload: int = 0  # productos subidos a la vez (≤ ventana) con la misma foto o el mismo archivo original
    median_co_dts: float | None = None  # mediana de la diferencia de hora de subida de las co-subidas (s)

    def as_dict(self) -> dict:
        return {"n_shared_photo": self.n_shared_photo, "n_same_listing": self.n_same_listing,
                "n_co_upload": self.n_co_upload, "median_co_dts": self.median_co_dts}


#: días (hora de Bogotá) en que Dropi reescribió en lote las galerías de los productos antiguos (H-471): la hora del
#: nombre de archivo de esos productos es la de la migración, no la de su subida (D-451, D-434)
MIGRATION_DAYS = frozenset({"2023-12-06", "2023-12-07", "2023-12-11", "2023-12-12", "2023-12-19", "2023-12-20"})
#: el mayor ``product_id`` reescrito: los productos posteriores con horas de esos días se subieron esos días de verdad
MIGRATION_MAX_PRODUCT_ID = 404_010
_BOGOTA = timezone(timedelta(hours=-5))  # Colombia no tiene horario de verano


def migration_time(product_id: int, ts: int | None, days: frozenset | None = MIGRATION_DAYS,
                   max_product_id: int | None = MIGRATION_MAX_PRODUCT_ID) -> bool:
    """¿La hora de galería ``ts`` del producto es la de la migración de diciembre de 2023 (``product_id`` ≤
    ``max_product_id`` y la hora cae, en Bogotá, en uno de ``days``) y no la de su subida? (pura)"""
    if ts is None or not days or max_product_id is None or int(product_id) > int(max_product_id):
        return False
    return datetime.fromtimestamp(int(ts), _BOGOTA).date().isoformat() in days


def catalog_evidence(pairs: Iterable[ProductPair], window_s: int = 600,
                     min_title_similarity: float = 0.7, migration_max_id_gap: int | None = None,
                     migration_days: frozenset | None = MIGRATION_DAYS,
                     migration_max_product_id: int | None = MIGRATION_MAX_PRODUCT_ID
                     ) -> dict[tuple[int, int], CatalogPair]:
    """Agrega pares de productos en evidencia por pareja de cuentas ``(menor, mayor)`` (pura).

    Una **co-subida** es un par de productos con la misma foto exacta, o con el mismo archivo original de nombre no
    genérico, cuyas primeras subidas distan ≤ ``window_s``. Cada cifra cuenta productos distintos del lado con menos
    (un producto de A emparejado con cinco de B cuenta 1).

    Con ``migration_max_id_gap`` (``sg-v2``, D-434): si la hora de alguno de los dos productos es la de la migración
    de galerías de diciembre de 2023 (``migration_time``), esa hora no dice cuándo se subió y el par solo cuenta como
    co-subida si los ``product_id`` distan ≤ ``migration_max_id_gap`` (creación contigua). Fotos comunes y listados
    idénticos no cambian."""
    acc: dict[tuple[int, int], dict[str, list]] = defaultdict(lambda: defaultdict(list))
    for p in pairs:
        if p.supplier_a == p.supplier_b:
            continue
        a, b, pa, pb = p.supplier_a, p.supplier_b, p.product_a, p.product_b
        if a > b:
            a, b, pa, pb = b, a, pb, pa
        by_file = bool(p.file_name) and not generic_upload_name(p.file_name)
        if not (p.same_photo or by_file):
            continue
        d = acc[(a, b)]
        if p.same_photo:
            d["photo"].append((pa, pb))
            if (p.price_a is not None and p.price_a == p.price_b
                    and title_similarity(p.title_a, p.title_b) >= min_title_similarity):
                d["listing"].append((pa, pb))
        if p.ts_a is not None and p.ts_b is not None and abs(p.ts_a - p.ts_b) <= window_s:
            if (migration_max_id_gap is not None and abs(pa - pb) > int(migration_max_id_gap)
                    and (migration_time(p.product_a, p.ts_a, migration_days, migration_max_product_id)
                         or migration_time(p.product_b, p.ts_b, migration_days, migration_max_product_id))):
                d["migration_dropped"].append((pa, pb))
                continue
            d["co"].append((pa, pb))
            d["co_dts"].append(abs(p.ts_a - p.ts_b))

    def n_min(items: list) -> int:
        return min(len({x for x, _ in items}), len({y for _, y in items})) if items else 0

    return {k: CatalogPair(n_shared_photo=n_min(d["photo"]), n_same_listing=n_min(d["listing"]),
                           n_co_upload=n_min(d["co"]),
                           median_co_dts=float(statistics.median(d["co_dts"])) if d["co_dts"] else None)
            for k, d in acc.items()}


def name_keys(rec: "SupplierRecord", person_freq: Mapping[str, int] | None = None,
              max_person_share: int | None = None) -> dict[str, set[str]]:
    """Nombres distintivos de una cuenta para el enlace ``name_catalog``: ``{nombre normalizado: {"store",
    "person"}}``. La persona de contacto entra con la normalización del nombre de tienda si no es genérica."""
    out: dict[str, set[str]] = defaultdict(set)
    store = normalize_name(rec.store_name)
    if store and distinctive_name(store):
        out[store].add("store")
    person = normalize_person(rec.person_name)
    if person and not generic_person(person, person_freq, max_person_share):
        pkey = normalize_name(rec.person_name)
        if pkey and distinctive_name(pkey):
            out[pkey].add("person")
    return dict(out)


# -----------------------------------------------------------------------------
# Catálogo espejo (sg-v3): cuentas gemelas que publican los mismos listados
# -----------------------------------------------------------------------------
@dataclass(frozen=True)
class ListingRecord:
    """Un listado activo para el catálogo espejo: título, precio de proveedor (``sale_price``), stock (suma de las
    bodegas de ``raw_data->'warehouse_product'``; None si no hay) y los pHash de sus fotos (enteros de 64 bits)."""
    product_id: int
    supplier_id: int
    title: str | None = None
    price: float | None = None
    stock: float | None = None
    phashes: tuple = ()


def informative_stock(stock: float | None, min_stock: int = 20, round_to: int = 50) -> bool:
    """¿Un stock igual en dos listados dice algo? No si es un valor de relleno redondo (100, 200, 1000, 4500, 10000:
    múltiplo de ``round_to``; 100 es el stock del 17 % de los listados) ni uno pequeño (< ``min_stock``: 1–19
    unidades, casi agotado, son frecuentes). Sí 265, 364, 980: el mismo inventario visto desde dos cuentas."""
    if stock is None:
        return False
    s = float(stock)
    return s >= min_stock and s == int(s) and int(s) % int(round_to) != 0


def _hamming64(a: int, b: int) -> int:
    return bin((int(a) ^ int(b)) & 0xFFFFFFFFFFFFFFFF).count("1")


def mirror_candidate_pairs(listings: list[ListingRecord], min_jaccard: float = 0.8,
                           max_price_diff: float = 0.03) -> list[tuple[int, int]]:
    """Pares ``(i, j)`` (``i < j``, índices de ``listings``) de cuentas distintas con título casi igual (Jaccard de
    palabras ≥ ``min_jaccard``) y precio casi igual (diferencia relativa ≤ ``max_price_diff``; los dos > 0). Pura y
    exacta: filtro de prefijo (dos conjuntos con Jaccard ≥ t comparten al menos una de las |x| − ⌈t·|x|⌉ + 1 palabras
    más raras de cada uno), y en cada lista de palabra, ventana por precio."""
    import math

    toks = [frozenset(_tokens(x.title)) for x in listings]
    df: Counter = Counter()
    for t in toks:
        df.update(t)
    index: dict[str, list[int]] = defaultdict(list)
    for i, t in enumerate(toks):
        if not t or not listings[i].price or float(listings[i].price) <= 0:
            continue
        s = sorted(t, key=lambda w: (df[w], w))
        # ⌈t·|x|⌉ with a tolerance: 0.8 · 15 is 12.000000000000002 in floating point and must stay 12
        for w in s[:len(s) - math.ceil(min_jaccard * len(s) - 1e-9) + 1]:
            index[w].append(i)
    out: set[tuple[int, int]] = set()
    for ids in index.values():
        ids.sort(key=lambda i: float(listings[i].price))
        for p, i in enumerate(ids):
            pi = float(listings[i].price)
            for j in ids[p + 1:]:
                pj = float(listings[j].price)
                if (pj - pi) / pj > max_price_diff:
                    break
                if listings[i].supplier_id == listings[j].supplier_id:
                    continue
                a, b = (i, j) if i < j else (j, i)
                if (a, b) in out:
                    continue
                if len(toks[a] & toks[b]) / len(toks[a] | toks[b]) >= min_jaccard:
                    out.add((a, b))
    return sorted(out)


@dataclass
class MirrorPair:
    """Catálogo espejo entre dos cuentas (cada cifra = productos distintos del lado con menos)."""
    n_mirror: int = 0  # listados espejo: título casi igual y el mismo precio (sin los comunes)
    n_same_photo: int = 0  # … con una foto casi igual (pHash a Hamming ≤ mirror_photo_max_hamming)
    n_stock_known: int = 0  # … con stock conocido en las dos cuentas
    n_stock_equal: int = 0  # … con el mismo stock (cualquiera)
    n_stock_twin: int = 0  # … con el mismo stock informativo (``informative_stock``): inventario compartido
    n_common: int = 0  # listados espejo descartados por comunes (el título y precio lo tienen > N cuentas)
    catalog_a: int = 0  # listados activos de cada cuenta
    catalog_b: int = 0

    @property
    def frac(self) -> float:
        """Fracción del catálogo de la cuenta menor que es espejo de la otra."""
        return self.n_mirror / max(1, min(self.catalog_a, self.catalog_b))

    def as_dict(self) -> dict:
        return {"n_mirror": self.n_mirror, "n_same_photo": self.n_same_photo, "n_stock_known": self.n_stock_known,
                "n_stock_equal": self.n_stock_equal, "n_stock_twin": self.n_stock_twin, "n_common": self.n_common,
                "catalog_a": self.catalog_a, "catalog_b": self.catalog_b, "frac": round(self.frac, 4)}


def mirror_evidence(listings: Iterable[ListingRecord], cfg: Mapping | None = None) -> dict[tuple[int, int], MirrorPair]:
    """Catálogo espejo por pareja de cuentas ``(menor, mayor)`` (pura, determinista).

    Un **listado espejo** es un par de listados de dos cuentas con título casi igual y el mismo precio
    (``mirror_candidate_pairs``). Si uno de los dos listados tiene espejo en más de ``mirror_max_listing_share``
    cuentas, es un producto común (el mismo título y precio en muchas tiendas: «mini shaver» a 15,000) y no cuenta.
    El catálogo de cada cuenta = sus listados en ``listings``."""
    cfg = cfg or GROUPING_V3
    L = list(listings)
    catalog = Counter(int(x.supplier_id) for x in L)
    pairs = mirror_candidate_pairs(L, float(cfg.get("mirror_min_title_jaccard", 0.8)),
                                   float(cfg.get("mirror_max_price_diff", 0.03)))
    deg: dict[int, set] = defaultdict(set)
    for i, j in pairs:
        deg[i].add(int(L[j].supplier_id))
        deg[j].add(int(L[i].supplier_id))
    cap = cfg.get("mirror_max_listing_share")
    max_ham = int(cfg.get("mirror_photo_max_hamming", 4))
    s_min, s_round = int(cfg.get("mirror_stock_min", 20)), int(cfg.get("mirror_stock_round", 50))
    acc: dict[tuple[int, int], dict[str, list]] = defaultdict(lambda: defaultdict(list))
    for i, j in pairs:
        x, y = L[i], L[j]
        if int(x.supplier_id) > int(y.supplier_id):
            x, y, i, j = y, x, j, i
        d = acc[(int(x.supplier_id), int(y.supplier_id))]
        pp = (int(x.product_id), int(y.product_id))
        if cap and (len(deg[i]) > int(cap) or len(deg[j]) > int(cap)):
            d["common"].append(pp)
            continue
        d["mirror"].append(pp)
        if x.phashes and y.phashes and min(_hamming64(a, b) for a in x.phashes for b in y.phashes) <= max_ham:
            d["photo"].append(pp)
        if x.stock is not None and y.stock is not None:
            d["known"].append(pp)
            if float(x.stock) == float(y.stock):
                d["equal"].append(pp)
                if informative_stock(x.stock, s_min, s_round):
                    d["twin"].append(pp)

    def n_min(items: list) -> int:
        return min(len({a for a, _ in items}), len({b for _, b in items})) if items else 0

    return {k: MirrorPair(n_mirror=n_min(d["mirror"]), n_same_photo=n_min(d["photo"]), n_stock_known=n_min(d["known"]),
                          n_stock_equal=n_min(d["equal"]), n_stock_twin=n_min(d["twin"]), n_common=n_min(d["common"]),
                          catalog_a=catalog[k[0]], catalog_b=catalog[k[1]])
            for k, d in sorted(acc.items())}


def name_tokens(rec: "SupplierRecord", person_freq: Mapping[str, int] | None = None,
                max_person_share: int | None = None) -> set[str]:
    """Palabras distintivas del nombre de una cuenta (tienda y persona de contacto no genérica): ≥ 4 letras, no
    palabras de razón social, genéricas de tienda ni nombres de pila comunes. «Todonovedad» → {todonovedad};
    «MUBARAK PROVEEDOR» → {mubarak}; «Stockeado + Andrey Business» → {stockeado, andrey, business}."""
    names = [rec.store_name]
    person = normalize_person(rec.person_name)
    if person and not generic_person(person, person_freq, max_person_share):
        names.append(rec.person_name)
    out: set[str] = set()
    for n in names:
        for t in normalize_name(n).split():
            if len(t) >= 4 and not t.isdigit() and t not in GENERIC_STORE_WORDS and t not in GENERIC_FIRST_NAMES:
                out.add(t)
    return out


def _compact_names(rec: "SupplierRecord", person_freq, max_person_share) -> set[str]:
    out = set()
    store = normalize_name(rec.store_name)
    if store and distinctive_name(store):
        out.add(store.replace(" ", ""))
    person = normalize_person(rec.person_name)
    if person and not generic_person(person, person_freq, max_person_share):
        pkey = normalize_name(rec.person_name)
        if pkey and distinctive_name(pkey):
            out.add(pkey.replace(" ", ""))
    return out


def shared_name(a: "SupplierRecord", b: "SupplierRecord", token_freq: Mapping[str, int] | None = None,
                person_freq: Mapping[str, int] | None = None, max_person_share: int | None = 10,
                max_token_share: int | None = 4, min_contained: int = 6) -> str:
    """Nombre en común entre dos cuentas, como apoyo del catálogo espejo ('' si no hay; pura):

    1. la misma persona de contacto no genérica («Gustavo» / «GUSTAVO»; no «Juan» ni un nombre de > 10 cuentas);
    2. un nombre compacto (tienda o persona, sin espacios) contenido en el otro, de ≥ ``min_contained`` letras
       («todonovedad» ⊂ «todonovedadcentro», «distridrop» ⊂ «distridroplatam», «naturalhealth» ⊂ «alimentos…»);
    3. una palabra distintiva en común (``name_tokens``) que no usan más de ``max_token_share`` cuentas
       («mubarak», «kamelia», «xapitec»)."""
    pa, pb = normalize_person(a.person_name), normalize_person(b.person_name)
    if pa and pa == pb and not generic_person(pa, person_freq, max_person_share):
        return pa
    ca, cb = _compact_names(a, person_freq, max_person_share), _compact_names(b, person_freq, max_person_share)
    for x in sorted(ca):
        for y in sorted(cb):
            s, l = (x, y) if len(x) <= len(y) else (y, x)
            if len(s) >= min_contained and s in l:
                return s
    common = name_tokens(a, person_freq, max_person_share) & name_tokens(b, person_freq, max_person_share)
    for t in sorted(common):
        if token_freq is None or not max_token_share or token_freq.get(t, 0) <= int(max_token_share):
            return t
    return ""


@dataclass
class Grouping:
    group_of: dict[int, int]  # supplier_id -> group_id (min id of the component)
    links: list = field(default_factory=list)  # (a, b, kind, key), a < b
    hubs: dict = field(default_factory=dict)  # {"phone" | "url" | "name": {key: n}}: keys shared by too many
    counts: dict = field(default_factory=dict)
    excluded: dict = field(default_factory=dict)  # signals dropped by the exclusion lists

    def members(self) -> dict[int, list[int]]:
        out: dict[int, list[int]] = defaultdict(list)
        for s, g in self.group_of.items():
            out[g].append(s)
        return {g: sorted(v) for g, v in out.items()}


#: reglas ``sg-v1`` (propuesta D-214, adoptada en D-183, materializada con las correcciones de D-220)
GROUPING_V1: dict = {
    "version": "sg-v1",
    "link_phone": True,  # mismo teléfono normalizado
    "link_url": True,  # misma URL de tienda normalizada
    # mismo nombre de tienda normalizado: "strong" exige además persona (no genérica) o ciudad en común y un nombre
    # distintivo para el enlace por ciudad; "any" no exige nada (solo para medir); False no enlaza por nombre
    "link_name": "strong",
    # una clave compartida por más cuentas que esto es un «hub» (agencia, teléfono de plantilla, nombre genérico):
    # no enlaza y se lista en el informe
    "max_phone_share": 4,
    "max_url_share": 4,
    "max_name_share": 4,
    # un nombre de persona compartido por más cuentas que esto es genérico (además de GENERIC_FIRST_NAMES)
    "max_person_share": 10,
}

#: reglas ``sg-v2`` (propuesta D-430): las de ``sg-v1`` + enlaces por catálogo compartido (H-450…H-459)
GROUPING_V2: dict = {
    **GROUPING_V1,
    "version": "sg-v2",
    # co_upload: mínimo de productos (del lado con menos) subidos a la vez con la misma foto o el mismo archivo
    # original por las dos cuentas; con 3 (y name_catalog) no se une ninguna de 60 parejas al azar que comparten una
    # foto de fábrica y sí 12 de las 14 parejas de b08 (H-451, H-452); con 2 entran 17 enlaces más, 12 dudosos
    "link_co_upload": 3,
    "co_upload_window_s": 600,  # «a la vez»: primeras subidas a ≤ 10 min (H-450)
    # un pHash compartido por más cuentas que esto es una foto de plantilla / de fábrica muy repetida: no cuenta
    "max_photo_share": 10,
    # título «casi igual» de un listado idéntico (Jaccard de palabras)
    "min_title_similarity": 0.7,
    # name_catalog: nombre distintivo común (tienda o persona, ≤ max_name_share cuentas) + catálogo en común
    "link_name_catalog": True,
    # migración de galerías de diciembre de 2023 (H-471, D-451 → D-434): si la hora de uno de los dos productos es la
    # de la migración (product_id ≤ MIGRATION_MAX_PRODUCT_ID y día en MIGRATION_DAYS), la co-subida solo cuenta con
    # product_id a ≤ 20; quita 3 de los 86 enlaces nuevos (65024/65102, 10156/12067, 24933/32477) sin partir grupos
    "migration_max_id_gap": 20,
}

#: reglas ``sg-v3`` (propuesta D-595): las de ``sg-v2`` + el enlace ``catalog_mirror`` (H-615…H-619)
GROUPING_V3: dict = {
    **GROUPING_V2,
    "version": "sg-v3",
    "link_mirror": True,
    # listado espejo: Jaccard de las palabras del título ≥ 0.8 y precio a ≤ 3 % (los gemelos cambian 1,000 pesos)
    "mirror_min_title_jaccard": 0.8,
    "mirror_max_price_diff": 0.03,
    # un listado con espejo en más de 4 cuentas es un producto común (mismo título y precio en muchas tiendas)
    "mirror_max_listing_share": 4,
    # foto casi igual (solo se informa: las gemelas vuelven a fotografiar, Botania / VitalEcoms, H-615)
    "mirror_photo_max_hamming": 4,
    # enlace: ≥ 3 listados espejo y ≥ 30 % del catálogo de la cuenta menor, con al menos un apoyo:
    "mirror_min_listings": 3,
    "mirror_min_frac": 0.30,
    #   - ≥ 3 listados espejo con el mismo stock informativo (≥ 20 y no múltiplo de 50): inventario compartido
    "mirror_stock_twins": 3,
    "mirror_stock_min": 20,
    "mirror_stock_round": 50,
    #   - ≥ 1 co-subida (sg-v2 exige 3 sin catálogo espejo)
    "mirror_co_upload": 1,
    #   - la misma persona de contacto, aunque sea un nombre de pila común (solo con ≥ 30 % de espejo)
    "mirror_support_person": True,
    #   - un nombre en común (``shared_name``); con nombre basta el 10 % del catálogo menor («Todonovedad» / «Todo
    #     Novedad Centro»: 48 espejos, 13 %)
    "mirror_min_frac_name": 0.10,
}

#: versiones de las reglas (``build_supplier_groups --version``)
GROUPINGS: dict[str, dict] = {"sg-v1": GROUPING_V1, "sg-v2": GROUPING_V2, "sg-v3": GROUPING_V3}
DEFAULT_IDENTITY_VERSION = "sg-v1"


def needs_catalog(cfg: Mapping) -> bool:
    """¿Las reglas usan evidencia de catálogo (``load_catalog_evidence``)?"""
    return bool(cfg.get("link_co_upload") or cfg.get("link_name_catalog"))


def needs_mirror(cfg: Mapping) -> bool:
    """¿Las reglas usan el catálogo espejo (``load_mirror_evidence``)?"""
    return bool(cfg.get("link_mirror"))


def group_suppliers(records: Iterable[SupplierRecord], cfg: Mapping = GROUPING_V1,
                    catalog: Mapping[tuple[int, int], CatalogPair] | None = None,
                    mirror: Mapping[tuple[int, int], MirrorPair] | None = None) -> Grouping:
    """Componentes conexas de las cuentas enlazadas por teléfono / URL / nombre (criterios ``cfg``), en ``sg-v2``
    por catálogo compartido (``catalog`` = ``catalog_evidence``; None = sin evidencia de catálogo) y en ``sg-v3`` por
    catálogo espejo (``mirror`` = ``mirror_evidence``). Pura y determinista: el resultado no depende del orden de
    ``records``."""
    recs = sorted(records, key=lambda r: int(r.supplier_id))
    uf = UnionFind()
    for r in recs:
        uf.find(int(r.supplier_id))
    by: dict[str, dict[str, list[SupplierRecord]]] = {"phone": defaultdict(list), "url": defaultdict(list),
                                                      "name": defaultdict(list)}
    excluded = Counter()
    person_norm = {int(r.supplier_id): normalize_person(r.person_name) for r in recs}
    person_freq = Counter(p for p in person_norm.values() if p)
    for r in recs:
        p, u, n = normalize_phone(r.phone), normalize_url(r.url), normalize_name(r.store_name)
        raw_u = (r.url or "").strip().lower()
        if not u and raw_u not in PLACEHOLDER_TEXT and ("." in raw_u):
            excluded["url_excluded_or_invalid"] += 1
        if p:
            by["phone"][p].append(r)
        if u:
            by["url"][u].append(r)
        if n:
            by["name"][n].append(r)
    links, hubs = [], {"phone": {}, "url": {}, "name": {}}
    name_mode = cfg.get("link_name")
    max_person = cfg.get("max_person_share")
    for kind, enabled, cap in (("phone", cfg.get("link_phone"), cfg.get("max_phone_share")),
                               ("url", cfg.get("link_url"), cfg.get("max_url_share", cfg.get("max_phone_share"))),
                               ("name", name_mode, cfg.get("max_name_share"))):
        if not enabled:
            continue
        for key, rs in by[kind].items():
            if len(rs) < 2:
                continue
            if cap and len(rs) > int(cap):
                hubs[kind][key] = len(rs)
                continue
            for i in range(len(rs)):
                for j in range(i + 1, len(rs)):
                    a, b = int(rs[i].supplier_id), int(rs[j].supplier_id)
                    link_kind = kind
                    if kind == "name":
                        link_kind = _name_link(rs[i], rs[j], key, person_norm, person_freq, max_person,
                                               strong=name_mode == "strong", excluded=excluded)
                        if link_kind is None:
                            continue
                    links.append((min(a, b), max(a, b), link_kind, key))
                    uf.union(a, b)
    if needs_catalog(cfg) or needs_mirror(cfg):
        known = {int(r.supplier_id) for r in recs}
        cat = {k: v for k, v in (catalog or {}).items() if k[0] in known and k[1] in known}
        new_links = _catalog_links(recs, cfg, cat, person_freq, excluded) if needs_catalog(cfg) else []
        if needs_mirror(cfg):
            mir = {k: v for k, v in (mirror or {}).items() if k[0] in known and k[1] in known}
            new_links += _mirror_links(recs, cfg, mir, cat, person_freq, excluded)
        for a, b, kind, key in new_links:
            links.append((a, b, kind, key))
            uf.union(a, b)
    group_of = {int(r.supplier_id): uf.find(int(r.supplier_id)) for r in recs}
    sizes = defaultdict(int)
    for g in group_of.values():
        sizes[g] += 1
    counts = {"suppliers": len(recs), "groups": len(sizes), "multi_groups": sum(1 for v in sizes.values() if v > 1),
              "accounts_in_multi": sum(v for v in sizes.values() if v > 1),
              "redundant_accounts": sum(v - 1 for v in sizes.values() if v > 1),
              "links_by_kind": {k: sum(1 for x in links if x[2] == k) for k in LINK_KINDS}}
    return Grouping(group_of=group_of, links=links, hubs=hubs, counts=counts, excluded=dict(excluded))


def _catalog_links(recs: list[SupplierRecord], cfg: Mapping, catalog: Mapping[tuple[int, int], CatalogPair],
                   person_freq: Mapping[str, int], excluded: Counter) -> list[tuple[int, int, str, str]]:
    """Enlaces ``co_upload`` y ``name_catalog`` de ``sg-v2`` (ordenados, deterministas)."""
    out: list[tuple[int, int, str, str]] = []
    k_co = int(cfg.get("link_co_upload") or 0)
    if k_co:
        for (a, b), ev in sorted(catalog.items()):
            if ev.n_co_upload >= k_co:
                out.append((a, b, LINK_CO_UPLOAD, f"{ev.n_co_upload} co-subidas"))
    if cfg.get("link_name_catalog"):
        cap = cfg.get("max_name_share")
        by_key: dict[str, dict[int, set[str]]] = defaultdict(dict)
        for r in recs:
            for key, fields in name_keys(r, person_freq, cfg.get("max_person_share")).items():
                by_key[key][int(r.supplier_id)] = fields
        for key in sorted(by_key):
            owners = by_key[key]
            if len(owners) < 2:
                continue
            if cap and len(owners) > int(cap):
                excluded["name_catalog_hub_keys"] += 1
                continue
            ids = sorted(owners)
            for i, a in enumerate(ids):
                for b in ids[i + 1:]:
                    ev = catalog.get((a, b))
                    if ev is None:
                        continue
                    person_only = owners[a] == {"person"} and owners[b] == {"person"}
                    if person_only:  # the same contact name only: an identical listing or a co-upload
                        ok = ev.n_same_listing >= 1 or ev.n_co_upload >= 1
                    else:  # a store name on at least one side: one exact photo in common
                        ok = ev.n_shared_photo >= 1 or ev.n_co_upload >= 1
                    if ok:
                        out.append((a, b, LINK_NAME_CATALOG, key))
                    else:
                        excluded["name_catalog_without_catalog"] += 1
    return out


def mirror_support(ev: MirrorPair, co: CatalogPair | None, name: str, cfg: Mapping, person: str = "") -> list[str]:
    """Apoyos del catálogo espejo de una pareja (pura): ``stock`` (≥ ``mirror_stock_twins`` listados con el mismo
    stock informativo), ``co_upload`` (≥ ``mirror_co_upload`` co-subidas de ``sg-v2``), ``name`` (``shared_name``) y
    ``person`` (la misma persona de contacto aunque sea un nombre de pila común: dos cuentas al azar la comparten con
    probabilidad 0.37 %, y 6 de las 36 parejas de espejo alto sin otro apoyo la comparten, H-616)."""
    out = []
    if ev.n_stock_twin >= int(cfg.get("mirror_stock_twins") or 3):
        out.append("stock")
    if co is not None and co.n_co_upload >= int(cfg.get("mirror_co_upload") or 1):
        out.append("co_upload")
    if name:
        out.append("name")
    elif person and cfg.get("mirror_support_person", True):
        out.append("person")
    return out


def pair_mirror_support(a: "SupplierRecord", b: "SupplierRecord", ev: MirrorPair, co: CatalogPair | None,
                        cfg: Mapping, token_freq: Mapping[str, int] | None = None,
                        person_freq: Mapping[str, int] | None = None) -> tuple[list[str], str, str]:
    """(apoyos, nombre en común, persona en común) de una pareja con catálogo espejo (pura)."""
    name = shared_name(a, b, token_freq, person_freq, cfg.get("max_person_share"), cfg.get("max_name_share"))
    pa, pb = normalize_person(a.person_name), normalize_person(b.person_name)
    person = pa if pa and pa == pb else ""
    return mirror_support(ev, co, name, cfg, person), name, person


def mirror_decision(ev: MirrorPair, support: list[str], cfg: Mapping) -> str:
    """Qué hace ``sg-v3`` con una pareja con catálogo espejo (pura): ``link`` (≥ ``mirror_min_listings`` espejos y
    ≥ ``mirror_min_frac`` del catálogo menor con algún apoyo, o ≥ ``mirror_min_frac_name`` con un nombre en común),
    ``no_support`` (espejo alto sin apoyo: no enlaza, H-453) o ``weak`` (poco espejo)."""
    if ev.n_mirror < int(cfg.get("mirror_min_listings") or 3):
        return "weak"
    frac = ev.frac
    if frac >= float(cfg.get("mirror_min_frac") or 0.30):
        return "link" if support else "no_support"
    if "name" in support and frac >= float(cfg.get("mirror_min_frac_name") or 1.0):
        return "link"
    return "weak"


def _mirror_links(recs: list[SupplierRecord], cfg: Mapping, mirror: Mapping[tuple[int, int], MirrorPair],
                  catalog: Mapping[tuple[int, int], CatalogPair], person_freq: Mapping[str, int],
                  excluded: Counter) -> list[tuple[int, int, str, str]]:
    """Enlaces ``catalog_mirror`` de ``sg-v3`` (ordenados, deterministas). La clave dice cuántos listados espejo, qué
    fracción del catálogo menor y qué apoyo («171 espejo (84 %): stock 110»)."""
    by_id = {int(r.supplier_id): r for r in recs}
    max_person = cfg.get("max_person_share")
    token_freq: Counter = Counter()
    for r in recs:
        token_freq.update(name_tokens(r, person_freq, max_person))
    out: list[tuple[int, int, str, str]] = []
    for (a, b), ev in sorted(mirror.items()):
        if ev.n_mirror < int(cfg.get("mirror_min_listings") or 3):
            continue
        co = catalog.get((a, b))
        support, name, person = pair_mirror_support(by_id[a], by_id[b], ev, co, cfg, token_freq, person_freq)
        decision = mirror_decision(ev, support, cfg)
        if decision != "link":
            excluded[f"mirror_{decision}"] += 1
            continue
        parts = []
        if "stock" in support:
            parts.append(f"stock {ev.n_stock_twin}")
        if "co_upload" in support:
            parts.append(f"co-subidas {co.n_co_upload}")
        if "name" in support:
            parts.append(f"nombre «{name}»")
        if "person" in support:
            parts.append(f"persona «{person}»")
        out.append((a, b, LINK_CATALOG_MIRROR, f"{ev.n_mirror} espejo ({100 * ev.frac:.0f} %): " + ", ".join(parts)))
    return out


def _name_link(a: SupplierRecord, b: SupplierRecord, key: str, person_norm: Mapping[int, str],
               person_freq: Mapping[str, int], max_person: int | None, *, strong: bool,
               excluded: Counter) -> str | None:
    """Tipo de enlace entre dos cuentas con el mismo nombre de tienda normalizado ``key`` (None = no enlazan).

    ``name_person``: además la misma persona de contacto, que no es un nombre de pila genérico;
    ``name_city``: además una ciudad en común y un nombre de tienda distintivo (no una sola palabra genérica).
    """
    pa, pb = person_norm.get(int(a.supplier_id), ""), person_norm.get(int(b.supplier_id), "")
    same_person = bool(pa) and pa == pb
    if same_person and not generic_person(pa, person_freq, max_person):
        return LINK_NAME_PERSON
    ca = {normalize_city(c) for c in (a.cities or ()) if c}
    cb = {normalize_city(c) for c in (b.cities or ()) if c}
    ca.discard("")
    cb.discard("")
    distinctive = distinctive_name(key)
    if ca & cb and distinctive:
        return LINK_NAME_CITY
    if not strong:
        return LINK_NAME
    if same_person:
        excluded["name_links_generic_person"] += 1
    elif ca & cb:
        excluded["name_links_generic_store_name"] += 1
    return None


def identity_rows(g: Grouping, max_links: int = 10) -> list[dict]:
    """Una fila por cuenta para ``supplier_groups``: ``group_id``, ``reason`` (el enlace más fuerte de la cuenta:
    phone > url > name_person > name_city; ``self`` si está sola) y ``evidence`` (``key`` normalizada que unió,
    ``with`` = la otra cuenta, ``links`` = hasta ``max_links`` enlaces de la cuenta). Determinista."""
    inc: dict[int, list[tuple]] = defaultdict(list)
    for a, b, kind, key in g.links:
        inc[a].append((LINK_PRIORITY.get(kind, 9), b, kind, key))
        inc[b].append((LINK_PRIORITY.get(kind, 9), a, kind, key))
    rows = []
    for sid in sorted(g.group_of):
        links = sorted(inc.get(sid, []))
        if not links:
            rows.append({"supplier_id": sid, "group_id": g.group_of[sid], "reason": REASON_SELF, "evidence": {}})
            continue
        _prio, other, kind, key = links[0]
        rows.append({
            "supplier_id": sid, "group_id": g.group_of[sid], "reason": kind,
            "evidence": {"key": key, "with": other,
                         "links": [[k, kk, o] for _p, o, k, kk in links[:max_links]],
                         "n_links": len(links)},
        })
    return rows


def mask_phone(phone: str | None) -> str:
    """Solo los 4 últimos dígitos: los teléfonos de las cuentas no se versionan (datos de contacto, H-213)."""
    d = normalize_phone(phone) or "".join(ch for ch in (phone or "") if ch.isdigit())
    return f"···{d[-4:]}" if d else ""


def mask_key(reason: str, key: str | None) -> str:
    """La clave de un enlace para un informe versionado: el teléfono enmascarado, lo demás tal cual."""
    if not key:
        return ""
    return mask_phone(key) if reason == LINK_PHONE else str(key)


# =============================================================================
# Base de datos (``suppliers`` → ``supplier_groups``; lecturas para clustering y ganadores)
# =============================================================================
def _cursor():
    from django.db import connection

    return connection.cursor()


def table_available() -> bool:
    with _cursor() as cur:
        cur.execute("SELECT to_regclass('supplier_groups') IS NOT NULL")
        return bool(cur.fetchone()[0])


def load_supplier_records() -> tuple[list[SupplierRecord], dict[int, dict]]:
    """Todas las cuentas de ``suppliers`` como ``SupplierRecord`` + metadatos para el informe.

    ``store_name`` / ``name`` vacíos se completan con ``raw_data->'user'`` del último producto de la cuenta (solo
    para esas cuentas; en la calibración no añadió ninguno, pero el loader crea cuentas nuevas sin enriquecer).
    """
    import json

    with _cursor() as cur:
        cur.execute("""SELECT s.supplier_id, s.store_name, s.name, s.store_phone, s.store_url, s.cities,
                              s.user_verified, s.is_verified
                       FROM suppliers s ORDER BY s.supplier_id""")
        rows = cur.fetchall()
        missing = [int(r[0]) for r in rows
                   if (r[1] or "").strip().lower() in PLACEHOLDER_TEXT or not (r[2] or "").strip()]
        raw: dict[int, tuple] = {}
        if missing:
            cur.execute("""SELECT DISTINCT ON (supplier_id) supplier_id, raw_data->'user'->>'store_name',
                                  raw_data->'user'->>'name'
                           FROM products WHERE supplier_id = ANY(%s)
                           ORDER BY supplier_id, updated_at DESC""", [missing])
            raw = {int(r[0]): (r[1], r[2]) for r in cur.fetchall()}
    recs, meta = [], {}
    for sid, sname, pname, phone, url, cities, uver, iver in rows:
        sid = int(sid)
        rsn, rpn = raw.get(sid, (None, None))
        if isinstance(cities, str):
            try:
                cities = json.loads(cities)
            except ValueError:
                cities = [cities]
        cities = tuple(c for c in (cities if isinstance(cities, list) else []) if isinstance(c, str))
        store = sname if (sname or "").strip().lower() not in PLACEHOLDER_TEXT else (rsn or sname)
        person = pname if (pname or "").strip() else rpn
        recs.append(SupplierRecord(sid, store, person, phone, url, cities))
        meta[sid] = {"store": store or "", "person": person or "", "phone": phone or "", "url": url or "",
                     "cities": ", ".join(cities), "user_verified": uver, "is_verified": iver}
    return recs, meta


#: pares de productos de cuentas distintas con un pHash exacto común (de un pHash de ≤ %(max_share)s cuentas) o con el
#: mismo archivo original subido a ≤ %(file_window)s s; con la primera hora de subida de cada galería, precio y título
CATALOG_PAIRS_SQL = """
WITH ge AS (
  SELECT p.product_id, p.supplier_id, substring(fn from '^(\\d{10})')::bigint ts,
         lower(substring(fn from '^\\d{10}(.*)$')) orig
  FROM products p,
       jsonb_array_elements(CASE WHEN jsonb_typeof(p.raw_data->'gallery') = 'array'
                                 THEN p.raw_data->'gallery' ELSE '[]'::jsonb END) e,
       LATERAL (SELECT regexp_replace(e->>'urlS3', '^.*/', '') fn) x
  WHERE p.is_active AND p.supplier_id IS NOT NULL AND fn ~ '^\\d{10}.'),
pts AS (SELECT product_id, min(ts) ts FROM ge GROUP BY 1),
gb AS (SELECT DISTINCT product_id, supplier_id, ts, orig, ts / %(file_window)s bk FROM ge WHERE length(orig) >= 3),
fnp AS (SELECT a.product_id pa, b.product_id pb, a.supplier_id sa, b.supplier_id sb, min(a.orig) orig
        FROM gb a JOIN gb b ON a.orig = b.orig AND b.bk BETWEEN a.bk - 1 AND a.bk + 1 AND a.supplier_id < b.supplier_id
        WHERE abs(a.ts - b.ts) <= %(file_window)s GROUP BY 1, 2, 3, 4),
h AS (SELECT DISTINCT ih.phash, p.supplier_id, p.product_id FROM image_hashes ih JOIN products p USING (product_id)
      WHERE ih.phash IS NOT NULL AND p.is_active AND p.supplier_id IS NOT NULL),
ph AS (SELECT phash FROM h GROUP BY 1 HAVING count(DISTINCT supplier_id) BETWEEN 2 AND %(max_share)s),
php AS (SELECT DISTINCT a.product_id pa, b.product_id pb, a.supplier_id sa, b.supplier_id sb
        FROM h a JOIN h b ON a.phash = b.phash AND a.supplier_id < b.supplier_id JOIN ph ON ph.phash = a.phash),
u AS (SELECT coalesce(php.pa, fnp.pa) pa, coalesce(php.pb, fnp.pb) pb, coalesce(php.sa, fnp.sa) sa,
             coalesce(php.sb, fnp.sb) sb, php.pa IS NOT NULL same_photo, fnp.orig
      FROM php FULL JOIN fnp ON php.pa = fnp.pa AND php.pb = fnp.pb)
SELECT u.pa, u.pb, u.sa, u.sb, u.same_photo, u.orig, ta.ts, tb.ts, x.sale_price, y.sale_price, x.title, y.title
FROM u JOIN products x ON x.product_id = u.pa JOIN products y ON y.product_id = u.pb
LEFT JOIN pts ta ON ta.product_id = u.pa LEFT JOIN pts tb ON tb.product_id = u.pb
"""


def load_product_pairs(max_photo_share: int = 10, file_window_s: int = 3600) -> list[ProductPair]:
    """Pares de productos (cuentas distintas) con una foto exacta o un archivo original en común (``products``,
    ``image_hashes``, la galería de ``raw_data``). En ``mse_dev`` (≈ 194,000 productos): ≈ 26,000 pares, ≈ 25 s."""
    with _cursor() as cur:
        cur.execute(CATALOG_PAIRS_SQL, {"max_share": int(max_photo_share), "file_window": int(file_window_s)})
        rows = cur.fetchall()
    f = lambda x: None if x is None else float(x)  # noqa: E731
    return [ProductPair(int(pa), int(pb), int(sa), int(sb), bool(same), orig, ta, tb, f(pra), f(prb), tia, tib)
            for pa, pb, sa, sb, same, orig, ta, tb, pra, prb, tia, tib in rows]


def load_catalog_evidence(cfg: Mapping = GROUPING_V2) -> dict[tuple[int, int], CatalogPair]:
    """Evidencia de catálogo por pareja de cuentas con los parámetros de ``cfg`` (``catalog_evidence``)."""
    window = int(cfg.get("co_upload_window_s") or 600)
    pairs = load_product_pairs(int(cfg.get("max_photo_share") or 10), max(3600, window))
    return catalog_evidence(pairs, window, float(cfg.get("min_title_similarity") or 0.7),
                            migration_max_id_gap=cfg.get("migration_max_id_gap"))


#: listados vendibles activos con el stock total de sus bodegas (``raw_data->'warehouse_product'``; NULL si no hay)
LISTINGS_SQL = r"""
SELECT p.product_id, p.supplier_id, p.title, p.sale_price,
       (SELECT sum((w->>'stock')::numeric)
          FROM jsonb_array_elements(CASE WHEN jsonb_typeof(p.raw_data->'warehouse_product') = 'array'
                                         THEN p.raw_data->'warehouse_product' ELSE '[]'::jsonb END) w
         WHERE (w->>'stock') ~ '^-?[0-9]+(\.[0-9]+)?$')
FROM products p
WHERE p.is_active AND p.listing_kind = ANY(%s) AND p.supplier_id IS NOT NULL
"""


def load_listing_records() -> list[ListingRecord]:
    """Los listados vendibles activos (``products``) con su stock y los pHash de sus fotos (``image_hashes``). En
    ``mse_dev`` (≈ 239,000 listados): ≈ 10 s."""
    from saturation_engine.services.saturation_metrics import ELIGIBLE_LISTING_KINDS

    with _cursor() as cur:
        cur.execute(LISTINGS_SQL, [list(ELIGIBLE_LISTING_KINDS)])
        rows = cur.fetchall()
        cur.execute("""SELECT ih.product_id, array_agg(DISTINCT ih.phash_int) FROM image_hashes ih
                       JOIN products p USING (product_id)
                       WHERE ih.phash_int IS NOT NULL AND p.is_active GROUP BY 1""")
        hashes = {int(pid): tuple(int(h) for h in hs) for pid, hs in cur.fetchall()}
    f = lambda x: None if x is None else float(x)  # noqa: E731
    return [ListingRecord(int(pid), int(sid), title, f(price), f(stock), hashes.get(int(pid), ()))
            for pid, sid, title, price, stock in rows]


def load_mirror_evidence(cfg: Mapping | None = None) -> dict[tuple[int, int], MirrorPair]:
    """Catálogo espejo por pareja de cuentas con los parámetros de ``cfg`` (``mirror_evidence``)."""
    return mirror_evidence(load_listing_records(), cfg or GROUPING_V3)


def rows_count(version: str | None = None) -> int:
    if not table_available():
        return 0
    with _cursor() as cur:
        if version:
            cur.execute("SELECT count(*) FROM supplier_groups WHERE version = %s", [version])
        else:
            cur.execute("SELECT count(*) FROM supplier_groups")
        return int(cur.fetchone()[0])


class IdentityUnavailable(ValueError):
    pass


def resolve_version(requested: str | None) -> str | None:
    """``--supplier-identity``: ``auto`` (o None) = ``DEFAULT_IDENTITY_VERSION`` si ``supplier_groups`` tiene filas de
    esa versión, si no cuentas (None); ``none`` = cuentas; otra versión = esa, y debe tener filas."""
    req = (requested or "auto").strip()
    if req.lower() == "none":
        return None
    if req.lower() == "auto":
        return DEFAULT_IDENTITY_VERSION if rows_count(DEFAULT_IDENTITY_VERSION) else None
    if not rows_count(req):
        raise IdentityUnavailable(
            f"supplier_groups no tiene filas de la versión {req!r}: corra "
            f"`py manage.py build_supplier_groups --version {req}` o use --supplier-identity none")
    return req


def load_group_map(version: str | None) -> dict[int, int]:
    """``{supplier_id: group_id}`` de las cuentas que comparten identidad con otra (las demás son su propio grupo).
    ``version`` None → {} (se cuentan cuentas)."""
    if not version or not table_available():
        return {}
    with _cursor() as cur:
        cur.execute("SELECT supplier_id, group_id FROM supplier_groups WHERE version = %s AND group_id <> supplier_id",
                    [version])
        out = {int(s): int(g) for s, g in cur.fetchall()}
        # the group roots map to themselves; listed so that the map says which accounts are grouped
        for g in set(out.values()):
            out.setdefault(g, g)
    return out


def snapshot_info(version: str | None) -> dict:
    """Procedencia de la identidad usada en un build: versión, filas, cuentas agrupadas y hora de la construcción."""
    if not version or not table_available():
        return {"version": None}
    with _cursor() as cur:
        cur.execute("""SELECT count(*), count(*) FILTER (WHERE reason <> 'self'), count(DISTINCT group_id),
                              max(created_at)
                       FROM supplier_groups WHERE version = %s""", [version])
        n, n_grouped, n_groups, built = cur.fetchone()
    return {"version": version, "rows": int(n), "accounts_grouped": int(n_grouped), "identities": int(n_groups),
            "built_at": built.isoformat(timespec="seconds") if built else None}


def identity_of(group_map: Mapping[int, int], supplier_id: int | None) -> int | None:
    if supplier_id is None:
        return None
    return group_map.get(int(supplier_id), int(supplier_id))
