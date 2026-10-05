"""Señal INVIMA ``invima-v0`` (agente-invima, 2026-10-05; H-695…H-699, D-675…D-679, propuestas).

Para cada clúster de un build dice si sus listados **declaran** un registro sanitario o una notificación del INVIMA
(y cuál número) y si el registro se **verifica** en los datos abiertos del INVIMA (datos.gov.co, Socrata). Es
informativo: escribe columnas ``invima_*`` de ``winners_v2`` (migración 0037) y la tarjeta de la API las expone; solo
el orden «éxito» ``exito-v0.1`` las usa (factor opcional para Belleza, Salud y Bienestar). El orden por defecto no cambia.

Declaración (texto de Dropi: ``title``, ``description``/``description_clean``, ``raw_data.sku``/``name``):
  ``codigo``  hay un número con formato del INVIMA (NSOC…, RSiA/RSAA…, RSA-…, SD2019-…, INVIMA 2017DM-…, PFM…);
  ``mencion`` dice «INVIMA», «registro sanitario» o «notificación sanitaria» pero sin número.

Verificación (``invima_verified``), de más a menos firme:
  ``vigente`` / ``vencido``  el número está en el conjunto «RS y NSO vigentes y vencidas» (``ui32-p9f2``);
  ``marca``       sin número verificable, pero una marca con registro VIGENTE de suplemento dietario (``uqkt-7tia``) o de
                  fitoterapéutico (``k3he-53cu``) aparece en el título y comparte una palabra del producto (probable);
  ``no_encontrado``  declaró un número y no está en los datos abiertos.

Consultas suaves: ≥ 1 s entre peticiones, caché en disco (``raw_data/invima_cache``, ``MSE_INVIMA_CACHE``). Sin GPU,
sin Ollama, sin credenciales: los conjuntos abiertos no piden clave.
"""

from __future__ import annotations

import json
import os
import re
import time
import unicodedata
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Iterable, Mapping, Sequence

INVIMA_VERSION = "invima-v0"
SOCRATA = "https://www.datos.gov.co/resource/{ds}.json"
DS_RS_NSO = "ui32-p9f2"      # RS y NSO vigentes y vencidas (todos los grupos: cosméticos, alimentos, SD, medicamentos…)
DS_SUPLEMENTOS = "uqkt-7tia"  # registros sanitarios de suplementos dietarios (con marca)
DS_FITO = "k3he-53cu"         # registros sanitarios de productos fitoterapéuticos (con marca)
MIN_INTERVAL_S = 1.2
USER_AGENT = "mse-invima/0 (consulta suave; datos abiertos)"
#: Grupos de categoría (``exito.CAT_GROUPS``) a los que aplica el factor del orden «éxito» y la medición.
INVIMA_CATS = ("belleza", "salud", "bienestar")

LEVELS = ("verificado", "vencido", "probable", "declarado")  # nivel único para la tarjeta/chip


def fold(s: str | None) -> str:
    s = unicodedata.normalize("NFKD", (s or "").lower())
    return "".join(ch for ch in s if not unicodedata.combining(ch))


# ── declaración ──────────────────────────────────────────────────────────────────────────────────────────────────
_CODE_RX = re.compile(
    r"(?<![A-Za-z0-9])("
    r"NSO[A-Z]?\s?[O0-9]{3,6}\s?-\s?\d{2}\s?[A-Z]{2}"         # NSOC75934-16CO (cosméticos, aseo…)
    r"|RS[A-Za-z]{1,2}\s?\d{2}[A-Za-z]\d{5}"                  # RSAA16I42408, RSiA02I68714 (formato antiguo)
    r"|RSA\s?-\s?\d{6,7}\s?-\s?\d{4}"                          # RSA-0017034-2022
    r"|SD\s?\d{4}\s?-\s?\d{6,7}"                               # SD2019-0004387 (suplementos dietarios)
    r"|INVIMA\s?[:#.]?\s?\d{4}[A-Z]{1,3}\s?-\s?\d{4,8}"       # INVIMA 2017DM-0017015
    r"|PFM\s?\d{4}\s?-\s?\d{3,6}"                              # PFM2021-000173 (fitoterapéuticos)
    r"|N\d{4}\s?-\s?\d{7}"                                     # N2005-0000372 (fitoterapéutico antiguo)
    r")(?![A-Za-z0-9])", re.I)
_MENTION_RX = re.compile(r"invima|registro\s+sanitario|reg\.?\s*san\b|notificaci[oó]n\s+sanitaria|\bnsoc?\b", re.I)


def normalize_code(code: str) -> str:
    """Forma canónica para comparar con ``rsynso``: mayúsculas, sin espacios, «NSOCO6285» → «NSOC06285»."""
    c = re.sub(r"\s+", "", code.upper())
    c = re.sub(r"^(NSO[A-Z])O(?=\d)", r"\g<1>0", c)
    c = re.sub(r"^INVIMA[:#.]+", "INVIMA", c)
    return c


def code_variants(code: str) -> list[str]:
    """Cómo puede estar escrito en ``rsynso``: con y sin el prefijo «INVIMA »."""
    c = normalize_code(code)
    out = [c]
    if c.startswith("INVIMA"):
        out += ["INVIMA " + c[6:], c[6:]]
    return list(dict.fromkeys(out))


@dataclass
class Declared:
    kind: str | None = None            # codigo | mencion | None
    codes: list[str] = field(default_factory=list)
    snippet: str | None = None
    product_id: int | None = None


def extract_declared(texts: Iterable[str | None]) -> Declared:
    """Busca códigos y menciones del INVIMA en los textos de un listado."""
    joined = " \n ".join(t for t in texts if t)
    codes: list[str] = []
    for m in _CODE_RX.finditer(joined):
        c = normalize_code(m.group(1))
        # «N2005-0000372» solo vale con ceros al inicio de la secuencia: evita fechas/teléfonos («N2020-1234567»)
        if re.fullmatch(r"N\d{4}-\d{7}", c) and not c.split("-")[1].startswith("0"):
            continue
        if c not in codes:
            codes.append(c)
    if codes:
        m = _CODE_RX.search(joined)
        return Declared("codigo", codes, joined[max(0, m.start() - 40):m.end() + 40].replace("\n", " ").strip())
    m = _MENTION_RX.search(joined)
    if m:
        return Declared("mencion", [], joined[max(0, m.start() - 50):m.end() + 60].replace("\n", " ").strip())
    return Declared()


# ── datos abiertos (Socrata) con caché ───────────────────────────────────────────────────────────────────────────
def cache_dir() -> Path:
    d = Path(os.environ.get("MSE_INVIMA_CACHE") or Path(__file__).resolve().parents[3] / "raw_data" / "invima_cache")
    d.mkdir(parents=True, exist_ok=True)
    return d


_last_request = [0.0]


def socrata_get(ds: str, params: Mapping[str, str], *, timeout: int = 60, retries: int = 3) -> list[dict]:
    """GET suave a Socrata: ≥ ``MIN_INTERVAL_S`` s entre peticiones; reintenta con espera creciente ante 429/5xx."""
    url = SOCRATA.format(ds=ds) + "?" + urllib.parse.urlencode(params)
    for attempt in range(retries):
        wait = _last_request[0] + MIN_INTERVAL_S - time.monotonic()
        if wait > 0:
            time.sleep(wait)
        _last_request[0] = time.monotonic()
        try:
            req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/json"})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return json.loads(r.read().decode("utf-8"))
        except Exception as exc:  # noqa: BLE001 - HTTPError 429/5xx, timeouts
            code = getattr(exc, "code", None)
            if attempt == retries - 1 or (code is not None and code not in (429, 500, 502, 503, 504)):
                raise
            time.sleep(10 * (attempt + 1))
    return []


def _sql_str(s: str) -> str:
    return "'" + s.replace("'", "''") + "'"


def lookup_codes(codes: Sequence[str], *, use_cache: bool = True, batch: int = 25) -> dict[str, dict | None]:
    """Número → registro en ``ui32-p9f2`` (el vigente si hay varios; luego el de vencimiento más tardío) o None si
    no existe. Caché en ``registro_<ds>.json``: solo se consultan los números nuevos."""
    path = cache_dir() / f"lookup_{DS_RS_NSO}.json"
    cache: dict[str, dict | None] = {}
    if use_cache and path.exists():
        cache = json.loads(path.read_text(encoding="utf-8"))
    todo = [c for c in dict.fromkeys(normalize_code(c) for c in codes) if c not in cache]
    for i in range(0, len(todo), batch):
        part = todo[i:i + batch]
        variants = {v: c for c in part for v in code_variants(c)}
        where = "upper(rsynso) in (" + ",".join(_sql_str(v) for v in variants) + ")"
        rows = socrata_get(DS_RS_NSO, {"$where": where, "$limit": "5000",
                                       "$select": "rsynso,producto,titular,estadoregistro,fechavencimiento,"
                                                  "fechaexpedicion,grupo,expediente"})
        found: dict[str, list[dict]] = {}
        for r in rows:
            key = variants.get(str(r.get("rsynso", "")).upper().strip())
            if key:
                found.setdefault(key, []).append(r)
        for c in part:
            hits = found.get(c)
            if not hits:
                cache[c] = None
                continue
            hits.sort(key=lambda r: (str(r.get("estadoregistro", "")).lower() == "vigente",
                                     str(r.get("fechavencimiento") or "")), reverse=True)
            h = hits[0]
            cache[c] = {"numero": h.get("rsynso"), "producto": h.get("producto"), "titular": h.get("titular"),
                        "estado": str(h.get("estadoregistro", "")).lower(), "vence": (h.get("fechavencimiento") or "")[:10] or None,
                        "grupo": h.get("grupo"), "dataset": DS_RS_NSO}
        path.write_text(json.dumps(cache, ensure_ascii=False), encoding="utf-8")
    return {normalize_code(c): cache.get(normalize_code(c)) for c in codes}


def fetch_brand_registry(*, refresh: bool = False) -> list[dict]:
    """Registros VIGENTES de suplementos dietarios y fitoterapéuticos (con ``marca``), en caché. ≈ 10 peticiones."""
    path = cache_dir() / "marcas_vigentes.json"
    if path.exists() and not refresh:
        return json.loads(path.read_text(encoding="utf-8"))
    out: list[dict] = []
    for ds in (DS_SUPLEMENTOS, DS_FITO):
        off = 0
        while True:
            rows = socrata_get(ds, {"$select": "registro_sanitario,producto,marca,titular,fecha_vencimiento,estado_registro"
                                    if ds == DS_SUPLEMENTOS else "registro_sanitario,producto,marca,titular,fecha_vencimiento",
                                    "$where": "upper(estado_registro)='VIGENTE'" if ds == DS_SUPLEMENTOS else "1=1",
                                    "$order": "registro_sanitario", "$limit": "10000", "$offset": str(off)})
            for r in rows:
                if ds == DS_FITO and not _vigente(r.get("fecha_vencimiento")):
                    continue
                out.append({"numero": r.get("registro_sanitario"), "producto": r.get("producto"),
                            "marca": r.get("marca"), "titular": r.get("titular"),
                            "vence": (r.get("fecha_vencimiento") or "")[:10] or None, "dataset": ds})
            if len(rows) < 10000:
                break
            off += 10000
    path.write_text(json.dumps(out, ensure_ascii=False), encoding="utf-8")
    return out


def _vigente(vence: str | None) -> bool:
    return bool(vence) and str(vence)[:10] >= date.today().isoformat()


# ── marca ────────────────────────────────────────────────────────────────────────────────────────────────────────
_TOK = re.compile(r"[a-z0-9ñ]+")
#: Palabras comunes que no identifican una marca (la tabla de marcas de suplementos trae «natural», «vitamina»…).
GENERIC = frozenset("""natural naturales natura vida vital health salud life care farma pharma laboratorios laboratorio
 productos producto organico organica plus total super mega ultra premium gold silver original classic forte max
 vitamina vitaminas colageno omega magnesio calcio zinc hierro proteina creatina cafe te aceite crema gel capsulas
 tabletas sin marca generico generica dietary supplement nutrition nutricion fit fitness bio eco pure dia noche
 men women kids ninos mujer hombre labs lab group sas ltda colombia import imports turmeric curcuma extracto
 extractos gotas oral jarabe solucion suplemento dietario tabletas polvo liquido forma presentacion mezcla bebida
 alimento base contiene frasco""".split())


def tokens(s: str | None) -> list[str]:
    return _TOK.findall(fold(s))


@dataclass
class BrandIndex:
    #: marca normalizada (una o varias palabras) → lista de registros; ``first`` indexa por la primera palabra.
    by_first: dict[str, list[tuple[tuple[str, ...], dict]]]

    @classmethod
    def build(cls, rows: Iterable[Mapping]) -> "BrandIndex":
        by_first: dict[str, list] = {}
        for r in rows:
            if not _vigente(r.get("vence")):
                continue
            toks = tuple(tokens(r.get("marca")))
            if not toks or len("".join(toks)) < 4 or all(t in GENERIC or len(t) < 3 for t in toks):
                continue
            by_first.setdefault(toks[0], []).append((toks, dict(r)))
        return cls(by_first)

    def match(self, title: str | None) -> dict | None:
        """Registro vigente cuya marca aparece como frase completa en el título y que comparte una palabra de contenido
        (≥ 4 letras, que no sea la marca ni genérica) entre el título y el producto del registro; el más específico
        (marca más larga) gana."""
        tt = tokens(title)
        if not tt:
            return None
        tset = set(tt)
        best = None
        for i, t in enumerate(tt):
            for toks, r in self.by_first.get(t, ()):
                if tuple(tt[i:i + len(toks)]) != toks:
                    continue
                brand = set(toks)
                prod = {w for w in tokens(r.get("producto")) if len(w) >= 4 and w not in GENERIC and w not in brand}
                shared = (tset - brand) & prod
                if not shared:
                    continue
                key = (len("".join(toks)), len(shared))
                if best is None or key > best[0]:
                    best = (key, {**r, "marca_norm": " ".join(toks), "palabras": sorted(shared)[:4]})
        return best[1] if best else None


# ── clasificación de un clúster ──────────────────────────────────────────────────────────────────────────────────
@dataclass
class InvimaRow:
    cluster_id: int
    declared: str | None = None         # codigo | mencion | None
    verified: str | None = None         # vigente | vencido | marca | no_encontrado | None
    number: str | None = None
    holder: str | None = None
    expires: str | None = None          # ISO date
    detail: dict = field(default_factory=dict)

    @property
    def level(self) -> str | None:
        return level_of(self.declared, self.verified)


def level_of(declared: str | None, verified: str | None) -> str | None:
    """Nivel único para la tarjeta y el factor de «éxito»: verificado (número vigente) > vencido > probable (marca con
    registro vigente) > declarado (menciona o da un número que no se halló)."""
    if verified == "vigente":
        return "verificado"
    if verified == "vencido":
        return "vencido"
    if verified == "marca":
        return "probable"
    if declared:
        return "declarado"
    return None


def classify(cluster_id: int, products: Sequence[Mapping], reg: Mapping[str, dict | None],
             brands: BrandIndex | None) -> InvimaRow:
    """``products``: dicts con ``product_id``, ``title``, ``texts`` (lista de textos de Dropi). ``reg``: ``lookup_codes``."""
    row = InvimaRow(cluster_id)
    decl_best: tuple[int, Declared] | None = None
    for p in products:
        d = extract_declared([p.get("title"), *p.get("texts", [])])
        d.product_id = p.get("product_id")
        rank = {"codigo": 2, "mencion": 1}.get(d.kind or "", 0)
        if rank and (decl_best is None or rank > decl_best[0]):
            decl_best = (rank, d)
    declared_n = sum(1 for p in products if extract_declared([p.get("title"), *p.get("texts", [])]).kind)
    if decl_best:
        d = decl_best[1]
        row.declared = d.kind
        row.detail.update({"codigos": d.codes, "texto": d.snippet, "product_id": d.product_id,
                           "listados_que_declaran": declared_n, "listados": len(products)})
    # verificación por número (el mejor de todos los códigos de todos los listados)
    codes = [c for p in products for c in extract_declared([p.get("title"), *p.get("texts", [])]).codes]
    hits = [(c, reg.get(c)) for c in dict.fromkeys(codes)]
    found = [(c, h) for c, h in hits if h]
    if found:
        found.sort(key=lambda t: (t[1]["estado"] == "vigente", t[1].get("vence") or ""), reverse=True)
        c, h = found[0]
        row.verified = "vigente" if h["estado"] == "vigente" else "vencido"
        row.number, row.holder, row.expires = h["numero"], h["titular"], h.get("vence")
        row.detail.update({"fuente": h["dataset"], "grupo": h.get("grupo"), "producto_registro": h.get("producto")})
    elif codes:
        row.verified = "no_encontrado"
        row.number = codes[0]
    if row.verified in (None, "no_encontrado") and brands is not None:
        for p in products:
            m = brands.match(p.get("title"))
            if m:
                row.verified = "marca"
                row.number, row.holder, row.expires = m["numero"], m["titular"], m.get("vence")
                row.detail.update({"fuente": m["dataset"], "marca": m["marca_norm"], "palabras": m["palabras"],
                                   "producto_registro": m["producto"], "product_id": p.get("product_id")})
                break
    return row


def explain(row: InvimaRow) -> str:
    lv = row.level
    if lv == "verificado":
        return f"Registro {row.number} vigente hasta {row.expires} (titular {row.holder}), verificado en datos.gov.co"
    if lv == "vencido":
        return f"Registro {row.number} vencido ({row.expires}); titular {row.holder}"
    if row.verified == "marca":
        return (f"La marca «{row.detail.get('marca')}» tiene el registro {row.number} vigente"
                f"{' y el listado declara INVIMA' if row.declared else ''}; no se verificó el número del listado")
    if lv == "declarado":
        if row.declared == "codigo":
            return f"El listado declara {row.number}, que no está en los datos abiertos"
        return "El listado dice «con INVIMA» pero no da número: no verificable"
    return ""
