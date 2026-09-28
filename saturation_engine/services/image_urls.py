"""Una sola regla para leer URLs de imagen: ``product_images.url`` y ``products.url_image_s3`` (H-216, D-184).

Todo lector de esas dos columnas (hashes, vectorizador, API v2, exportaciones, juez, informes) pasa por aquí:

* :func:`image_cdn_base` — base del CDN: env ``IMAGE_CDN_BASE`` → ``settings.IMAGE_CDN_BASE`` → el CloudFront de
  Dropi. Un valor de relleno (``cdn.example.com``) nunca se usa como base (WARNING una vez).
* :func:`resolve_image_url` — la URL guardada **tal cual** con la base arreglada:

  a. el prefijo de relleno ``https://cdn.example.com/`` (o ``http://``, ``//``) se sustituye por la base;
  b. una ruta relativa (``colombia/products/<id>/<archivo>``) se prefija con la base;
  c. una URL absoluta de otro dominio queda intacta;
  d. la codificación no se toca (H-220): ``%20`` ya codificado sigue igual y una clave con espacios también
     (el navegador y ``requests`` los codifican al pedirla).

* :func:`image_url_candidates` — las URLs que prueba un descargador, en orden (H-220): primero la guardada tal
  cual (solo se codifica lo que no puede ir en una URL: espacios, no ASCII…; los ``%XX`` se respetan), después
  la clave S3 codificada entera (``#``, ``?``, ``%``, ``+``… literales de la clave).
* :func:`encode_image_url` — esa segunda forma: cada carácter de la clave S3, salvo ``/``, codificado.
* :func:`image_url_key` / :func:`same_image_url` — ¿dos valores de ``product_images.url`` son la misma foto? Se
  compara la clave (ruta sin esquema ni dominio, decodificada), no el texto: el relleno, una ruta relativa y el
  CloudFront con la misma clave son la misma foto (H-570, D-550). La usan el loader, el vectorizador y
  ``mark_stale_embeddings`` para decidir si el embedding de una imagen es de la foto de hoy.

Motivo (H-216): el loader público guardaba la galería con el dominio de relleno ``https://cdn.example.com/`` en vez
de ``IMAGE_CDN_BASE``; las filas quedan así hasta que el dueño decida corregirlas en la BD, y leerlas por aquí las
hace descargables sin tocarlas.
"""

from __future__ import annotations

import logging
import os
import re
import urllib.parse

logger = logging.getLogger(__name__)

#: Base de relleno del loader público (no resuelve en DNS).
PLACEHOLDER_CDN_BASE = "https://cdn.example.com/"
#: CDN real de las imágenes de Dropi (el mismo valor que ``.env.example``).
DEFAULT_IMAGE_CDN_BASE = "https://d39ru7awumhhs2.cloudfront.net/"

_PLACEHOLDER_RE = re.compile(r"^(?:https?:)?//cdn\.example\.com(?::\d+)?(?=/|$)", re.IGNORECASE)
_SCHEME_RE = re.compile(r"^[a-z][a-z0-9+.\-]*:", re.IGNORECASE)
_LONE_PERCENT_RE = re.compile(r"%(?![0-9A-Fa-f]{2})")
# Lo que puede ir sin codificar en una URL (reservados + '%' de los escapes existentes + '~').
_AS_IS_SAFE = "!#$%&'()*+,/:;=?@[]~"

_warned: set[str] = set()


def is_placeholder_url(url: str | None) -> bool:
    """``True`` si ``url`` apunta al dominio de relleno ``cdn.example.com``."""
    return bool(url) and bool(_PLACEHOLDER_RE.match(str(url).strip()))


def _normalize_base(base: str | None) -> str:
    base = (base or "").strip()
    return base.rstrip("/") + "/" if base else ""


def _settings_base() -> str | None:
    try:
        from django.conf import settings

        if settings.configured:
            return getattr(settings, "IMAGE_CDN_BASE", None)
    except Exception:  # sin Django (scripts sueltos): solo cuenta el entorno
        return None
    return None


def image_cdn_base() -> str:
    """Base del CDN con ``/`` final: env ``IMAGE_CDN_BASE`` → ``settings.IMAGE_CDN_BASE`` → CloudFront de Dropi.

    Se lee en cada llamada (los tests y los procesos largos pueden cambiar el entorno). Un valor de relleno se
    salta con un WARNING (una vez por origen): sustituir el relleno por el relleno no arregla nada.
    """
    for origin, value in (("env IMAGE_CDN_BASE", os.environ.get("IMAGE_CDN_BASE")),
                          ("settings.IMAGE_CDN_BASE", _settings_base())):
        base = _normalize_base(value)
        if not base:
            continue
        if is_placeholder_url(base):
            if origin not in _warned:
                _warned.add(origin)
                logger.warning("%s es el dominio de relleno %s: se ignora (H-216); se usa la base siguiente",
                               origin, base)
            continue
        return base
    return DEFAULT_IMAGE_CDN_BASE


def _base_for(cdn_base: str | None) -> str:
    return image_cdn_base() if cdn_base is None else _normalize_base(cdn_base)


def _rebase(raw: str | None, base: str) -> str | None:
    if not raw or not isinstance(raw, str):
        return None
    url = raw.strip()
    if not url:
        return None
    m = _PLACEHOLDER_RE.match(url)
    if m:
        # Sin base no hay nada mejor que ofrecer: la URL queda como estaba.
        return base + url[m.end():].lstrip("/") if base else url
    if url.startswith("//") or _SCHEME_RE.match(url):
        return url  # absoluta de otro dominio (o data:, etc.): intacta
    return base + url.lstrip("/") if base else None


def resolve_image_url(url: str | None, cdn_base: str | None = None) -> str | None:
    """URL guardada → URL con la base del CDN correcta, sin tocar su codificación (``None`` si está vacía).

    ``cdn_base=None`` usa :func:`image_cdn_base`; ``cdn_base=""`` significa «sin base» (una ruta relativa da
    ``None`` y el relleno queda como está).
    """
    return _rebase(url, _base_for(cdn_base))


def _as_is(url: str) -> str:
    """Lo que pide el navegador para ``url``: codifica solo lo ilegal y respeta los ``%XX`` existentes."""
    quoted = urllib.parse.quote(url, safe=_AS_IS_SAFE)
    return _LONE_PERCENT_RE.sub("%25", quoted)


def _encode(url: str, base: str) -> str:
    if base and url.startswith(base):
        # Todo carácter de una clave S3 salvo '/' es literal ('%', '#', '?', '+' incluidos): sin codificar,
        # '#' se vuelve fragmento y '%xx' un escape, y CloudFront responde 403 por otra clave.
        return base + urllib.parse.quote(url[len(base):], safe="/")
    return _as_is(url)  # otro dominio: se respeta su consulta y sus escapes


def encode_image_url(url: str | None, cdn_base: str | None = None) -> str | None:
    """URL con la clave S3 codificada entera (la segunda forma de :func:`image_url_candidates`)."""
    base = _base_for(cdn_base)
    rebased = _rebase(url, base)
    return None if rebased is None else _encode(rebased, base)


_HOST_RE = re.compile(r"^(?:[a-z][a-z0-9+.\-]*:)?//[^/]*", re.IGNORECASE)


def image_url_key(url: str | None) -> str | None:
    """Clave de la foto de una URL guardada: la ruta sin esquema ni dominio, sin ``/`` inicial y decodificada.

    ``https://cdn.example.com/colombia/products/1/a b.jpg``, ``colombia/products/1/a%20b.jpg`` y
    ``https://d39ru7awumhhs2.cloudfront.net/colombia/products/1/a b.jpg`` dan la misma clave: cambiar la base (D-184)
    o la codificación no cambia la foto. ``None`` si la URL está vacía.
    """
    if not url or not isinstance(url, str):
        return None
    s = url.strip()
    if not s:
        return None
    s = _HOST_RE.sub("", s, count=1)
    return urllib.parse.unquote(s.lstrip("/")) or None


def same_image_url(a: str | None, b: str | None) -> bool:
    """``True`` si las dos URLs guardadas apuntan a la misma foto (misma :func:`image_url_key`, no vacía)."""
    ka = image_url_key(a)
    return ka is not None and ka == image_url_key(b)


def image_url_candidates(url: str | None, cdn_base: str | None = None) -> list[str]:
    """URLs a probar al descargar, en orden y sin repetidos (H-220).

    1. La guardada tal cual (base arreglada; solo se codifica lo que no puede ir en una URL).
    2. La clave S3 codificada entera, si difiere (``#``, ``?``, ``%`` literal, ``+``, paréntesis…).

    Pasa a la siguiente solo quien recibe un 4xx con la anterior. Lista vacía si no hay URL.
    """
    base = _base_for(cdn_base)
    rebased = _rebase(url, base)
    if rebased is None:
        return []
    out = [_as_is(rebased)]
    encoded = _encode(rebased, base)
    if encoded not in out:
        out.append(encoded)
    return out
