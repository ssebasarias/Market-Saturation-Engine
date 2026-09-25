"""Cuentas duplicadas de un mismo proveedor (H-212): normalización y agrupación **propuesta** (D-214).

Un mismo negocio aparece en Dropi con varias cuentas (``supplier_id`` distintos): «GRAVIFLY» (5076, 167740,
207761), «Alimentos Nutricionales Natural Health SAS» (348116, 302619)... Contar esas cuentas como proveedores
distintos infla ``n_suppliers`` y ensucia el criterio «≤ 2 proveedores» de los ganadores.

Piezas puras (``tests/test_supplier_identity.py``):

* ``normalize_name`` — minúsculas, sin tildes ni puntuación, sin palabras vacías de razón social
  («distribuidora», «sas», «store», «importadora»…); '' si es un marcador (``null``, ``undefined``);
* ``normalize_phone`` — solo dígitos, sin el prefijo 57; '' si no parece un teléfono (longitud, un solo dígito
  repetido, secuencias);
* ``normalize_url`` — host (+ ruta en redes sociales, donde la ruta es la cuenta); '' si es un marcador;
* ``group_suppliers`` — enlaces por teléfono, URL y nombre y componentes conexas (union-find): el
  ``supplier_group_id`` propuesto es el menor ``supplier_id`` de la componente.

Nada de esto cambia el conteo de proveedores todavía: es la medición de H-212 y la propuesta D-214.
"""

from __future__ import annotations

import re
import unicodedata
from collections import defaultdict
from dataclasses import dataclass, field
from typing import Iterable, Mapping

#: palabras de razón social / relleno que no identifican al negocio
NAME_STOPWORDS = frozenset("""
distribuidora distribuidoras distribuciones distribucion distribuidor comercializadora comercializadora
importadora importaciones importador import imports sas s a sa ltda limitada eu e u cia y compania company co
store stores tienda tiendas shop shops oficial official online virtual group grupo inversiones the el la los las de
del da di en con by colombia col bogota medellin cali
""".split())
PLACEHOLDER_TEXT = frozenset({"", "null", "none", "undefined", "n a", "na", "sin nombre", "no aplica", "-", "."})
SOCIAL_HOSTS = frozenset({"facebook.com", "m.facebook.com", "instagram.com", "wa.me", "api.whatsapp.com",
                          "linktr.ee", "tiktok.com", "twitter.com", "x.com", "youtube.com"})
_WS = re.compile(r"\s+")
_NON_ALNUM = re.compile(r"[^a-z0-9]+")


def _fold(text: str | None) -> str:
    t = unicodedata.normalize("NFKD", (text or "").lower())
    return "".join(c for c in t if not unicodedata.combining(c))


def normalize_name(name: str | None) -> str:
    """«Distribuidora Alma Verde Naturals S.A.S.» → «alma verde naturals»; '' si no queda nada útil."""
    t = _NON_ALNUM.sub(" ", _fold(name)).strip()
    if t in PLACEHOLDER_TEXT:
        return ""
    toks = [w for w in t.split() if w not in NAME_STOPWORDS]
    out = " ".join(toks)
    return out if len(out.replace(" ", "")) >= 3 else ""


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
    """Host sin esquema ni ``www.``; en redes sociales, host + ruta (la ruta es la cuenta); '' si es un marcador."""
    u = (url or "").strip().lower()
    if u in PLACEHOLDER_TEXT:
        return ""
    u = re.sub(r"^[a-z]+://", "", u)
    u = u.split("#")[0]
    host, _, rest = u.partition("/")
    host = host.removeprefix("www.")
    if not host or "." not in host:
        return ""
    if host in SOCIAL_HOSTS:
        path = rest.split("?")[0].strip("/")
        if "profile.php" in rest:  # facebook.com/profile.php?id=N
            m = re.search(r"id=(\d+)", rest)
            path = f"profile/{m.group(1)}" if m else ""
        return f"{host}/{path}" if path else ""
    return host


class UnionFind:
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


@dataclass
class Grouping:
    group_of: dict[int, int]  # supplier_id -> supplier_group_id (min id of the component)
    links: list = field(default_factory=list)  # (a, b, kind, key)
    hubs: dict = field(default_factory=dict)  # {"phone": {key: n}, "name": {key: n}}: keys shared by too many
    counts: dict = field(default_factory=dict)

    def members(self) -> dict[int, list[int]]:
        out: dict[int, list[int]] = defaultdict(list)
        for s, g in self.group_of.items():
            out[g].append(s)
        return {g: sorted(v) for g, v in out.items()}


#: criterios (propuesta D-214)
GROUPING_V1: dict = {
    "version": "sg-v1",
    "link_phone": True,  # mismo teléfono normalizado
    "link_url": True,  # misma URL de tienda normalizada
    # mismo nombre normalizado: "strong" exige además ciudad o nombre de persona en común; "any" no exige nada
    "link_name": "strong",
    # una clave compartida por más cuentas que esto es un «hub» (agencia, bodega, teléfono de plantilla,
    # nombre genérico): no enlaza y se lista para revisión
    "max_phone_share": 4,
    "max_name_share": 4,
}


def group_suppliers(records: Iterable[SupplierRecord], cfg: Mapping = GROUPING_V1) -> Grouping:
    """Componentes conexas de las cuentas enlazadas por teléfono / URL / nombre (criterios ``cfg``). Pure."""
    recs = list(records)
    uf = UnionFind()
    for r in recs:
        uf.find(int(r.supplier_id))
    by: dict[str, dict[str, list[SupplierRecord]]] = {"phone": defaultdict(list), "url": defaultdict(list),
                                                      "name": defaultdict(list)}
    for r in recs:
        p, u, n = normalize_phone(r.phone), normalize_url(r.url), normalize_name(r.store_name)
        if p:
            by["phone"][p].append(r)
        if u:
            by["url"][u].append(r)
        if n:
            by["name"][n].append(r)
    links, hubs = [], {"phone": {}, "name": {}, "url": {}}
    for kind, enabled, cap in (("phone", cfg.get("link_phone"), cfg.get("max_phone_share")),
                               ("url", cfg.get("link_url"), cfg.get("max_phone_share")),
                               ("name", cfg.get("link_name"), cfg.get("max_name_share"))):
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
                    a, b = rs[i], rs[j]
                    if kind == "name" and enabled == "strong" and not _name_support(a, b):
                        continue
                    links.append((int(a.supplier_id), int(b.supplier_id), kind, key))
                    uf.union(int(a.supplier_id), int(b.supplier_id))
    group_of = {int(r.supplier_id): uf.find(int(r.supplier_id)) for r in recs}
    sizes = defaultdict(int)
    for g in group_of.values():
        sizes[g] += 1
    counts = {"suppliers": len(recs), "groups": len(sizes), "multi_groups": sum(1 for v in sizes.values() if v > 1),
              "accounts_in_multi": sum(v for v in sizes.values() if v > 1),
              "redundant_accounts": sum(v - 1 for v in sizes.values() if v > 1),
              "links_by_kind": {k: sum(1 for x in links if x[2] == k) for k in ("phone", "url", "name")}}
    return Grouping(group_of=group_of, links=links, hubs=hubs, counts=counts)


def _name_support(a: SupplierRecord, b: SupplierRecord) -> bool:
    """Un nombre de tienda igual cuenta como la misma cuenta si además comparten ciudad o nombre de persona."""
    ca = {_fold(c).strip() for c in (a.cities or ()) if c}
    cb = {_fold(c).strip() for c in (b.cities or ()) if c}
    if ca & cb:
        return True
    pa, pb = _fold(a.person_name).strip(), _fold(b.person_name).strip()
    return bool(pa) and pa == pb
