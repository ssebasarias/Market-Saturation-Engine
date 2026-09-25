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

No son señal de identidad (no se usan): las bodegas (``warehouse_product``; la 7582 la comparten 20 cuentas, H-248),
la categoría, el plan ni el logo.
"""

from __future__ import annotations

import re
import unicodedata
from collections import Counter, defaultdict
from dataclasses import dataclass, field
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
REASON_SELF = "self"
LINK_PRIORITY = {LINK_PHONE: 0, LINK_URL: 1, LINK_NAME_PERSON: 2, LINK_NAME_CITY: 3, LINK_NAME: 4}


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

#: versiones de las reglas (``build_supplier_groups --version``)
GROUPINGS: dict[str, dict] = {"sg-v1": GROUPING_V1}
DEFAULT_IDENTITY_VERSION = "sg-v1"


def group_suppliers(records: Iterable[SupplierRecord], cfg: Mapping = GROUPING_V1) -> Grouping:
    """Componentes conexas de las cuentas enlazadas por teléfono / URL / nombre (criterios ``cfg``). Pura y
    determinista: el resultado no depende del orden de ``records``."""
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
    group_of = {int(r.supplier_id): uf.find(int(r.supplier_id)) for r in recs}
    sizes = defaultdict(int)
    for g in group_of.values():
        sizes[g] += 1
    counts = {"suppliers": len(recs), "groups": len(sizes), "multi_groups": sum(1 for v in sizes.values() if v > 1),
              "accounts_in_multi": sum(v for v in sizes.values() if v > 1),
              "redundant_accounts": sum(v - 1 for v in sizes.values() if v > 1),
              "links_by_kind": {k: sum(1 for x in links if x[2] == k)
                                for k in (LINK_PHONE, LINK_URL, LINK_NAME_PERSON, LINK_NAME_CITY, LINK_NAME)}}
    return Grouping(group_of=group_of, links=links, hubs=hubs, counts=counts, excluded=dict(excluded))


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
