"""Buscadores web de ``comp-v0``: DuckDuckGo HTML (sin clave) y Brave Search API (clave del dueño, pendiente).

* :class:`DuckDuckGoHtml` — ``GET https://html.duckduckgo.com/html/?q=…&kl=co-es`` con un User-Agent honesto. El
  ``robots.txt`` de ``html.duckduckgo.com`` permite todo (``Allow: /``); los términos y la política de uso aceptable de
  DuckDuckGo no prohíben consultas automáticas, sí «interferir con el rendimiento del servicio»: por eso una consulta
  cada 8–12 s y alto tras dos bloqueos seguidos. El bloqueo es una página con el reto «Unfortunately, bots use
  DuckDuckGo too» (HTTP 202): se detecta y se lanza :class:`Blocked`; nunca se intenta resolver ni esquivar.
* :class:`BraveSearch` — ``GET https://api.search.brave.com/res/v1/web/search`` con ``X-Subscription-Token`` de la
  variable ``BRAVE_SEARCH_API_KEY`` (desde feb. 2026: 5 USD de crédito al mes ≈ 1,000 consultas, con tarjeta). Sin la
  variable, :class:`MissingKey`. No la lee ningún agente: la pone el dueño en el ``.env``.

* :class:`SerpFile` — resultados ya buscados por otro medio, leídos de un JSON (sin red).

Todos devuelven ``[{"url", "title", "snippet"}]`` y llevan la cuenta de peticiones y bloqueos.
"""

from __future__ import annotations

import html as html_lib
import os
import random
import re
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from urllib.parse import parse_qs, unquote, urlparse

import requests

from .config import USER_AGENT


class SearchError(RuntimeError):
    """Respuesta inesperada del buscador (HTTP distinto de 200, sin resultados parseables)."""


class Blocked(SearchError):
    """El buscador pidió demostrar que es una persona (reto, captcha) o devolvió 429/403."""


class MissingKey(SearchError):
    """El buscador necesita una clave que no está en el entorno."""


_RESULT_A = re.compile(r'<a[^>]+class="result__a"[^>]+href="([^"]+)"[^>]*>(.*?)</a>', re.S)
_SNIPPET = re.compile(r'<a[^>]+class="result__snippet"[^>]*>(.*?)</a>', re.S)
_TAGS = re.compile(r"<[^>]+>")
BLOCK_MARKERS = ("bots use duckduckgo", "anomaly-modal", "complete the following challenge")


def _text(fragment: str) -> str:
    return re.sub(r"\s+", " ", html_lib.unescape(_TAGS.sub("", fragment))).strip()


def unwrap_ddg(href: str) -> str:
    """``//duckduckgo.com/l/?uddg=https%3A%2F%2F…&rut=…`` → la URL de destino; las demás, tal cual."""
    href = html_lib.unescape(href)
    if href.startswith("//"):
        href = "https:" + href
    p = urlparse(href)
    if p.netloc.endswith("duckduckgo.com") and p.path.startswith("/l/"):
        target = parse_qs(p.query).get("uddg")
        if target:
            return unquote(target[0])
    return href


def is_ddg_block(status: int, text: str) -> bool:
    low = text[:20000].lower()
    return status in (403, 429) or any(m in low for m in BLOCK_MARKERS)


def parse_ddg_html(text: str) -> list[dict]:
    """Resultados web de la página HTML de DuckDuckGo (sin anuncios: los anuncios no llevan ``result__a``)."""
    out, seen = [], set()
    snippets = [_text(s) for s in _SNIPPET.findall(text)]
    for i, (href, title) in enumerate(_RESULT_A.findall(text)):
        url = unwrap_ddg(href)
        if not url.startswith("http") or url in seen or "duckduckgo.com/y.js" in url:
            continue
        seen.add(url)
        out.append({"url": url, "title": _text(title), "snippet": snippets[i] if i < len(snippets) else ""})
    return out


@dataclass
class _Paced:
    pause_s: tuple[float, float] = (8.0, 12.0)
    timeout: tuple[float, float] = (8.0, 20.0)
    sleep: Callable[[float], None] = time.sleep
    session: requests.Session | None = None
    n_requests: int = 0
    n_blocked: int = 0
    _last: float = field(default=0.0, repr=False)

    def __post_init__(self) -> None:
        if self.session is None:
            self.session = requests.Session()
            self.session.headers["User-Agent"] = USER_AGENT
            self.session.headers["Accept-Language"] = "es-CO,es;q=0.9"

    def _pace(self) -> None:
        lo, hi = self.pause_s
        wait = random.uniform(lo, hi) - (time.monotonic() - self._last)
        if self._last and wait > 0:
            self.sleep(wait)


@dataclass
class DuckDuckGoHtml(_Paced):
    name: str = "ddg"
    region: str = "co-es"
    endpoint: str = "https://html.duckduckgo.com/html/"

    def search(self, query: str, max_results: int = 15) -> list[dict]:
        self._pace()
        try:
            r = self.session.get(self.endpoint, params={"q": query, "kl": self.region}, timeout=self.timeout)
            status, text = r.status_code, r.text
        except requests.RequestException as e:
            raise SearchError(f"{type(e).__name__}: {e}") from e
        finally:
            self._last = time.monotonic()
            self.n_requests += 1
        if is_ddg_block(status, text):
            self.n_blocked += 1
            raise Blocked(f"DuckDuckGo HTTP {status}: reto anti-bots")
        if status != 200:
            raise SearchError(f"DuckDuckGo HTTP {status}")
        return parse_ddg_html(text)[:max_results]


@dataclass
class BraveSearch(_Paced):
    name: str = "brave"
    country: str = "CO"
    lang: str = "es"
    endpoint: str = "https://api.search.brave.com/res/v1/web/search"
    env_var: str = "BRAVE_SEARCH_API_KEY"

    def search(self, query: str, max_results: int = 15) -> list[dict]:
        key = os.environ.get(self.env_var)
        if not key:
            raise MissingKey(f"falta {self.env_var} (pendiente del dueño)")
        self._pace()
        try:
            r = self.session.get(self.endpoint, timeout=self.timeout, headers={
                "X-Subscription-Token": key, "Accept": "application/json"},
                params={"q": query, "country": self.country, "search_lang": self.lang,
                        "count": min(max_results, 20)})
        except requests.RequestException as e:
            raise SearchError(f"{type(e).__name__}: {e}") from e
        finally:
            self._last = time.monotonic()
            self.n_requests += 1
        if r.status_code in (403, 429):
            self.n_blocked += 1
            raise Blocked(f"Brave HTTP {r.status_code}")
        if r.status_code != 200:
            raise SearchError(f"Brave HTTP {r.status_code}")
        res = ((r.json().get("web") or {}).get("results")) or []
        return [{"url": x.get("url"), "title": _text(x.get("title") or ""),
                 "snippet": _text(x.get("description") or "")} for x in res if x.get("url")][:max_results]


@dataclass
class SerpFile:
    """Resultados ya buscados por otro medio (la clave de Brave del dueño en otra máquina, la búsqueda web de un
    agente, una exportación manual): ``{"engine": "...", "queries": {"<consulta>": [{"url", "title", "snippet"}]}}``.
    Una consulta que no está en el archivo es un :class:`SearchError` (no un bloqueo). No sale a la red."""

    path: str = ""
    name: str = "file"
    n_requests: int = 0
    n_blocked: int = 0
    data: dict = field(default_factory=dict)

    def __post_init__(self) -> None:
        if self.path and not self.data:
            import json
            from pathlib import Path

            raw = json.loads(Path(self.path).read_text(encoding="utf-8"))
            self.data = {k.strip().lower(): v for k, v in (raw.get("queries") or {}).items()}
            self.name = f"file:{raw.get('engine') or 'desconocido'}"

    def search(self, query: str, max_results: int = 15) -> list[dict]:
        self.n_requests += 1
        res = self.data.get(query.strip().lower())
        if res is None:
            raise SearchError("consulta sin resultados en el archivo")
        return [{"url": r["url"], "title": r.get("title") or "", "snippet": r.get("snippet") or ""}
                for r in res if r.get("url")][:max_results]


def make_client(engine: str, cfg: dict, sleep: Callable[[float], None] = time.sleep, serp_file: str | None = None):
    kw = {"pause_s": tuple(cfg["search_pause_s"]), "timeout": tuple(cfg["timeout"]), "sleep": sleep}
    if engine == "ddg":
        return DuckDuckGoHtml(region=cfg["region"], **kw)
    if engine == "brave":
        return BraveSearch(**kw)
    if engine == "file":
        if not serp_file:
            raise ValueError("--engine file exige --serp-file")
        return SerpFile(path=serp_file)
    raise ValueError(f"buscador desconocido: {engine}")
