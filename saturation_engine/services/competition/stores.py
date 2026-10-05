"""Visitar una tienda candidata y leer sus productos y precios (``comp-v0``).

Por URL de resultado (en este orden, cada petición pasa por ``robots.txt`` del dominio y una pausa de 2–4 s):

1. **Producto Shopify** (``/products/<handle>`` en la ruta): ``GET /products/<handle>.js`` → título, precio en
   centavos (``price``, el mínimo de las variantes), ``compare_at_price``, fotos, disponibilidad. Un JSON con ``handle``
   y ``price`` confirma Shopify sin descargar la página.
2. Si no, la **página** (máx. 2 MB). Es Shopify si lleva ``cdn.shopify.com`` / ``Shopify.shop`` o la cabecera
   ``x-shopid``; entonces ``GET /products.json?limit=250`` (catálogo público de la tienda; precios en unidades) y se
   quedan los productos con más palabras en común con la consulta (``lexical_top``).
   Si no es Shopify, precio del JSON-LD ``Product`` / ``offers`` o de las metas ``og:price:amount`` /
   ``product:price:amount``; la plataforma se reconoce por sus huellas (WooCommerce, VTEX, Tiendanube, Wix, …).
3. **País y moneda** de una tienda Shopify: ``GET /meta.json`` (``country``, ``currency``), una vez por dominio.

No se envían formularios, no se usa ``/search`` ni el carrito, y nada esquiva un bloqueo: un 403/429 deja la tienda sin
leer (``error``).
"""

from __future__ import annotations

import json
import random
import re
import time
import unicodedata
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from urllib import robotparser
from urllib.parse import urljoin, urlparse

import requests

from .config import EXCLUDED_DOMAINS, USER_AGENT

MAX_BYTES = 2_000_000
_SECOND_LEVEL = {"com", "net", "org", "gov", "edu", "co", "mil", "nom"}
STOPWORDS = frozenset("""
de del la las el los y o en con para por sin un una unos unas al a x su sus que es tu mas the and for with
contra entrega envio gratis colombia original nuevo nueva oferta pack set kit combo unidad unidades und
""".split())

SHOPIFY_MARKERS = ("cdn.shopify.com", "shopify.shop", "shopify.theme", "myshopify.com", "shopify-section")
PLATFORM_MARKERS = (
    ("woocommerce", ("woocommerce", "wp-content/plugins/woocommerce")),
    ("vtex", ("vtex.com", "vteximg", "vtexassets")),
    ("tiendanube", ("tiendanube", "nuvemshop", "mitiendanube")),
    ("wix", ("wixstatic.com", "wix.com")),
    ("jumpseller", ("jumpseller",)),
    ("prestashop", ("prestashop",)),
    ("magento", ("mage/cookies", "magento")),
    ("wordpress", ("wp-content",)),
)


def fold(text: str) -> str:
    t = unicodedata.normalize("NFKD", text or "").encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", " ", t).strip()


def content_words(text: str) -> list[str]:
    return [w for w in fold(text).split() if len(w) >= 3 and w not in STOPWORDS and not w.isdigit()]


def registrable_domain(host: str) -> str:
    host = (host or "").lower().split(":")[0]
    if host.startswith("www."):
        host = host[4:]
    parts = host.split(".")
    if len(parts) >= 3 and len(parts[-1]) == 2 and parts[-2] in _SECOND_LEVEL:
        return ".".join(parts[-3:])
    return ".".join(parts[-2:]) if len(parts) >= 2 else host


def is_excluded(url: str, extra: Iterable[str] = ()) -> bool:
    host = (urlparse(url).hostname or "").lower()
    if not host:
        return True
    excluded = EXCLUDED_DOMAINS | set(extra)
    return host in excluded or registrable_domain(host) in excluded or any(
        host.endswith("." + d) for d in excluded)


def shopify_handle(url: str) -> str | None:
    m = re.search(r"/products/([^/?#]+)", urlparse(url).path)
    if not m:
        return None
    h = m.group(1)
    return h[:-3] if h.endswith(".js") else (h[:-5] if h.endswith(".json") else h)


def _to_float(v) -> float | None:
    try:
        f = float(str(v).replace(",", "")) if v not in (None, "") else None
    except ValueError:
        return None
    return f


def _img(src) -> str | None:
    if isinstance(src, dict):
        src = src.get("src")
    if not src:
        return None
    return "https:" + src if src.startswith("//") else src


def parse_shopify_js(data: dict, base: str) -> dict | None:
    """Producto de ``/products/<handle>.js`` (precios en centavos)."""
    if not isinstance(data, dict) or "handle" not in data or "price" not in data:
        return None
    price = _to_float(data.get("price"))
    cmp = _to_float(data.get("compare_at_price"))
    imgs = [_img(i) for i in (data.get("images") or [])]
    return {"title": data.get("title") or "", "handle": data["handle"],
            "url": urljoin(base, f"/products/{data['handle']}"),
            "price": price / 100 if price is not None else None,
            "compare_at": cmp / 100 if cmp else None,
            "image": _img(data.get("featured_image")) or next((i for i in imgs if i), None),
            "available": bool(data.get("available", True)), "vendor": data.get("vendor")}


def parse_shopify_products_json(data: dict, base: str) -> list[dict]:
    """Productos de ``/products.json`` (precios en unidades, como texto)."""
    out = []
    for p in (data or {}).get("products") or []:
        variants = p.get("variants") or []
        prices = [x for x in (_to_float(v.get("price")) for v in variants) if x is not None]
        cmps = [x for x in (_to_float(v.get("compare_at_price")) for v in variants) if x]
        imgs = [_img(i) for i in (p.get("images") or [])]
        out.append({"title": p.get("title") or "", "handle": p.get("handle"),
                    "url": urljoin(base, f"/products/{p.get('handle')}"),
                    "price": min(prices) if prices else None, "compare_at": min(cmps) if cmps else None,
                    "image": next((i for i in imgs if i), None),
                    "available": any(v.get("available", True) for v in variants) if variants else True,
                    "vendor": p.get("vendor")})
    return out


_JSONLD = re.compile(r'<script[^>]+type="application/ld\+json"[^>]*>(.*?)</script>', re.S | re.I)
_META = re.compile(r'<meta[^>]+(?:property|name)="([^"]+)"[^>]+content="([^"]*)"', re.I)
_META_REV = re.compile(r'<meta[^>]+content="([^"]*)"[^>]+(?:property|name)="([^"]+)"', re.I)
_TITLE = re.compile(r"<title[^>]*>(.*?)</title>", re.S | re.I)


def _walk_ld(node) -> Iterable[dict]:
    if isinstance(node, list):
        for x in node:
            yield from _walk_ld(x)
    elif isinstance(node, dict):
        yield node
        for k in ("@graph", "mainEntity", "itemListElement"):
            if k in node:
                yield from _walk_ld(node[k])


def parse_generic_product(html: str) -> dict | None:
    """Título, precio y moneda de una página de producto que no es Shopify (JSON-LD o metas Open Graph)."""
    for raw in _JSONLD.findall(html):
        try:
            data = json.loads(raw.strip())
        except ValueError:
            continue
        for n in _walk_ld(data):
            t = n.get("@type")
            if t == "Product" or (isinstance(t, list) and "Product" in t):
                offers = n.get("offers")
                offers = offers[0] if isinstance(offers, list) and offers else offers
                if isinstance(offers, dict):
                    price = _to_float(offers.get("price") or offers.get("lowPrice"))
                    if price:
                        img = n.get("image")
                        img = img[0] if isinstance(img, list) and img else img
                        return {"title": n.get("name") or "", "price": price,
                                "currency": offers.get("priceCurrency"), "image": _img(img), "source": "jsonld"}
    metas = {k.lower(): v for k, v in _META.findall(html)}
    metas.update({k.lower(): v for v, k in _META_REV.findall(html)})
    price = _to_float(metas.get("og:price:amount") or metas.get("product:price:amount"))
    if price:
        m = _TITLE.search(html)
        return {"title": metas.get("og:title") or (m.group(1).strip() if m else ""), "price": price,
                "currency": metas.get("og:price:currency") or metas.get("product:price:currency"),
                "image": metas.get("og:image"), "source": "og"}
    return None


def detect_platform(html: str, headers: dict) -> str:
    low = html[:400000].lower()
    hk = {k.lower() for k in headers}
    if any(m in low for m in SHOPIFY_MARKERS) or "x-shopid" in hk or "x-shopify-stage" in hk:
        return "shopify"
    for name, marks in PLATFORM_MARKERS:
        if any(m in low for m in marks):
            return name
    return "otro"


def lexical_score(query_words: list[str], title: str) -> float:
    if not query_words:
        return 0.0
    tw = set(content_words(title))
    return sum(1 for w in set(query_words) if w in tw or any(t.startswith(w[:5]) for t in tw if len(w) >= 6)) \
        / len(set(query_words))


@dataclass
class StoreFetcher:
    pause_s: tuple[float, float] = (2.0, 4.0)
    timeout: tuple[float, float] = (8.0, 20.0)
    lexical_top: int = 4
    sleep: Callable[[float], None] = time.sleep
    session: requests.Session | None = None
    n_requests: int = 0
    n_robots_denied: int = 0
    _last: float = field(default=0.0, repr=False)
    _robots: dict = field(default_factory=dict, repr=False)
    _meta: dict = field(default_factory=dict, repr=False)
    _down: dict = field(default_factory=dict, repr=False)

    def __post_init__(self) -> None:
        if self.session is None:
            self.session = requests.Session()
            self.session.headers["User-Agent"] = USER_AGENT
            self.session.headers["Accept-Language"] = "es-CO,es;q=0.9"

    # ── transporte ──────────────────────────────────────────────────────────────
    def _pace(self) -> None:
        lo, hi = self.pause_s
        wait = random.uniform(lo, hi) - (time.monotonic() - self._last)
        if self._last and wait > 0:
            self.sleep(wait)

    def _get(self, url: str, *, accept_json: bool = False) -> tuple[int | None, str, dict]:
        self._pace()
        try:
            with self.session.get(url, timeout=self.timeout, stream=True, allow_redirects=True,
                                  headers={"Accept": "application/json" if accept_json else "text/html"}) as r:
                body = r.raw.read(MAX_BYTES, decode_content=True) or b""
                # requests supone ISO-8859-1 cuando la cabecera no trae charset: casi todas las tiendas son UTF-8
                ctype = (r.headers.get("Content-Type") or "").lower()
                enc = r.encoding if r.encoding and "charset" in ctype else "utf-8"
                return r.status_code, body.decode(enc, errors="replace"), dict(r.headers)
        except requests.RequestException as e:
            return None, f"{type(e).__name__}: {e}", {}
        finally:
            self._last = time.monotonic()
            self.n_requests += 1

    def get_image(self, url: str, max_bytes: int = 4_000_000) -> bytes | None:
        """Bytes de una foto (en memoria; no se guardan). None si falla."""
        if not url:
            return None
        self._pace()
        try:
            with self.session.get(url, timeout=self.timeout, stream=True, headers={"Accept": "image/*"}) as r:
                return r.raw.read(max_bytes, decode_content=True) if r.status_code == 200 else None
        except requests.RequestException:
            return None
        finally:
            self._last = time.monotonic()
            self.n_requests += 1

    def allowed(self, url: str) -> bool:
        p = urlparse(url)
        origin = f"{p.scheme}://{p.netloc}"
        rp = self._robots.get(origin)
        if rp is None:
            rp = robotparser.RobotFileParser()
            status, text, _ = self._get(origin + "/robots.txt")
            if status is None or status == 402:  # sin DNS / sin conexión, o tienda Shopify cerrada
                self._down[origin] = store_status(status, text)
            if status is None or status >= 500 or status in (401, 402, 403):
                rp.disallow_all = True
            elif status >= 400:
                rp.allow_all = True
            else:
                rp.parse(text.splitlines())
            self._robots[origin] = rp
        ok = rp.can_fetch(USER_AGENT, url)
        if not ok:
            self.n_robots_denied += 1
        return ok

    def _json(self, url: str) -> tuple[dict | None, str | None]:
        if not self.allowed(url):
            return None, "robots"
        status, text, _ = self._get(url, accept_json=True)
        if status != 200:
            return None, f"HTTP {status}"
        try:
            return json.loads(text), None
        except ValueError:
            return None, "no-json"

    def shop_meta(self, origin: str) -> dict:
        if origin not in self._meta:
            data, err = self._json(origin + "/meta.json")
            self._meta[origin] = {"country": (data or {}).get("country"), "currency": (data or {}).get("currency"),
                                  "name": (data or {}).get("name"), "myshopify_domain":
                                  (data or {}).get("myshopify_domain"), "error": err}
        return self._meta[origin]

    # ── una URL de resultado ────────────────────────────────────────────────────
    def inspect(self, url: str, query_words: list[str]) -> dict:
        """Productos, plataforma, país/moneda, píxeles y estado de la tienda de una URL de resultado."""
        p = urlparse(url)
        origin = f"{p.scheme}://{p.netloc}"
        out = {"url": url, "domain": registrable_domain(p.hostname or ""), "platform": None, "products": [],
               "country": None, "currency": None, "error": None, "via": None, "status": "ok", "pixels": None}
        handle = shopify_handle(url)
        prod = None
        if handle:
            data, err = self._json(f"{origin}/products/{handle}.js")
            prod = parse_shopify_js(data, origin) if data else None
            if prod:
                out.update(platform="shopify", products=[prod], via="product.js")
        if not self.allowed(url):
            down = self._down.get(origin)
            out["error"] = out["error"] or down or "robots"
            out["status"] = "ok" if prod else (down or "robots")
            if prod:
                self._add_meta(out, origin)
            return out
        status, text, headers = self._get(url)
        if status != 200:
            out["status"] = store_status(status, text)
            if not prod:
                out["error"] = f"HTTP {status}" if status else text[:120]
                return out
            self._add_meta(out, origin)
            return out
        out["pixels"] = detect_pixels(text)
        if prod:
            self._add_meta(out, origin)
            return out
        out["platform"] = detect_platform(text, headers)
        if out["platform"] == "shopify":
            data, err = self._json(f"{origin}/products.json?limit=250")
            prods = parse_shopify_products_json(data, origin) if data else []
            ranked = sorted(prods, key=lambda x: lexical_score(query_words, x["title"]), reverse=True)
            out["products"] = [x for x in ranked[: self.lexical_top] if lexical_score(query_words, x["title"]) > 0]
            out["via"] = "products.json" if data else None
            out["error"] = None if data else err
            if not prods:
                g = parse_generic_product(text)
                if g:
                    out["products"], out["via"] = [{**g, "url": url}], g["source"]
            self._add_meta(out, origin)
            return out
        g = parse_generic_product(text)
        if g:
            out["products"] = [{**g, "url": url}]
            out["currency"] = g.get("currency")
            out["via"] = g["source"]
        return out

    def _add_meta(self, out: dict, origin: str) -> None:
        m = self.shop_meta(origin)
        out["country"], out["currency"] = m.get("country"), m.get("currency")
        out["shop_name"] = m.get("name")


def store_status(status: int | None, text: str = "") -> str:
    """``cerrada``: Shopify responde 402 cuando la tienda dejó de pagar o se pausó; ``sin_dns``: el dominio ya no
    resuelve (tiendas de dropshipping que cierran); ``bloqueada``: 401/403/429; ``error``: lo demás."""
    if status == 402:
        return "cerrada"
    if status is None and ("NameResolution" in text or "getaddrinfo" in text or "Failed to resolve" in text):
        return "sin_dns"
    if status in (401, 403, 429):
        return "bloqueada"
    return "error" if status != 200 else "ok"


# ── píxeles de anuncios (HTML público) ──────────────────────────────────────────
_META_PIXEL = (re.compile(r"fbq\(\s*['\"]init['\"]\s*,\s*['\"](\d{6,20})"),
               re.compile(r'pixel_id\\?"\s*:\s*\\?"(\d{6,20})\\?"\s*,\s*\\?"pixel_type\\?"\s*:\s*\\?"facebook_pixel'))
_META_MARKS = ("fbq(", "fbevents.js", "facebook_pixel")
_TIKTOK_PIXEL = (re.compile(r"ttq\.load\(\s*['\"]([A-Z0-9]{8,30})"),
                 re.compile(r'pixelCode\\?"\s*:\s*\\?"([A-Z0-9]{8,30})'))
_TIKTOK_MARKS = ("analytics.tiktok.com", "ttq.load(", "pixelcode")


def detect_pixels(html: str) -> dict:
    """Píxel de Meta y de TikTok en el HTML público de una página (D-667, propuesta).

    Meta: el código clásico (``fbq(``, ``connect.facebook.net/…/fbevents.js``) o la configuración de la app «Facebook &
    Instagram» de Shopify (``"pixel_type":"facebook_pixel"`` en ``webPixelsConfigList``, sin ``fbq`` en la página).
    TikTok: ``analytics.tiktok.com`` / ``ttq.load(`` o la app de Shopify (``"pixelCode"``). Solo se lee la página que
    ya se pidió; nada de la Biblioteca de anuncios de Meta (sus términos prohíben automatizarla)."""
    low = html.lower()
    meta_ids = sorted({m for rx in _META_PIXEL for m in rx.findall(html)})
    tt_ids = sorted({m for rx in _TIKTOK_PIXEL for m in rx.findall(html)})
    return {"meta": bool(meta_ids) or any(k in low for k in _META_MARKS),
            "tiktok": bool(tt_ids) or any(k in low for k in _TIKTOK_MARKS),
            "meta_ids": meta_ids[:5], "tiktok_ids": tt_ids[:5]}
