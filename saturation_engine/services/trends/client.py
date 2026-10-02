"""Cliente mínimo de Google Trends (los mismos endpoints de la web que usa ``pytrends``), sin credenciales.

Por qué no ``pytrends`` directamente: el repositorio está archivado desde abril de 2025 (última versión 4.9.2, 2023) y
fija la forma de pandas; los tres endpoints que hacen falta caben en unas líneas y así los reintentos y el ritmo son
nuestros. La sonda del 2026-09-30 (evidencia §1) comprobó que ``pytrends`` 4.9.2 y estas peticiones responden 200.

Flujo (el de la web):

1. ``GET /trends/explore/?geo=CO`` → cookie ``NID`` (la respuesta puede ser 404; la cookie llega igual).
2. ``POST /trends/api/explore`` con ``req`` = palabras, geo y ventana → ``widgets`` con ``token`` y ``request``.
3. ``GET /trends/api/widgetdata/multiline`` (serie) y ``/relatedsearches`` (consultas relacionadas «top» y «rising»)
   con el ``token`` del widget.

Las respuestas empiezan con un prefijo anti-JSON (``)]}'``): se recorta hasta la primera llave.

Ritmo: una pausa aleatoria antes de cada petición (``pause_s``) y, ante 429 o 5xx, esperas crecientes
(``retry_waits_s``) con una cookie nueva; agotadas, :class:`RateLimited`. El que llama decide si sigue con el
siguiente concepto (``fetch_trends`` lo guarda como fallido y sigue).
"""

from __future__ import annotations

import json
import random
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field

import requests

BASE = "https://trends.google.com/trends"
USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/129.0 Safari/537.36"
)


class TrendsError(RuntimeError):
    """Respuesta inesperada de Google Trends (no JSON, sin widgets, 4xx distinto de 429)."""


class RateLimited(TrendsError):
    """429 (o 5xx) tras agotar las esperas."""


def parse_json(text: str) -> dict:
    """Quita el prefijo anti-JSON (``)]}'`` / ``)]}',``) y decodifica."""
    i = text.find("{")
    if i < 0:
        raise TrendsError(f"respuesta sin JSON: {text[:80]!r}")
    try:
        return json.loads(text[i:])
    except json.JSONDecodeError as e:
        raise TrendsError(f"JSON inválido: {e}") from e


@dataclass
class TrendsClient:
    hl: str = "es-CO"
    tz: int = 300
    geo: str = "CO"
    pause_s: tuple[float, float] = (4.0, 7.0)
    retry_waits_s: Sequence[float] = (60, 180, 420)
    timeout: tuple[float, float] = (10, 30)
    sleep: Callable[[float], None] = time.sleep
    log: Callable[[str], None] = lambda msg: None
    session: requests.Session | None = None
    n_requests: int = 0
    n_429: int = 0
    _last: float = field(default=0.0, repr=False)

    def __post_init__(self) -> None:
        if self.session is None:
            self.session = requests.Session()
            self.session.headers["User-Agent"] = USER_AGENT
            self.session.headers["Accept-Language"] = "es-CO,es;q=0.9"

    # ── transporte ────────────────────────────────────────────────────────────
    def refresh_cookie(self) -> None:
        self.session.cookies.clear()
        try:
            self.session.get(f"{BASE}/explore/?geo={self.geo}", timeout=self.timeout)
        except requests.RequestException as e:  # la cookie es una ayuda, no un requisito
            self.log(f"cookie: {type(e).__name__}")
        self.n_requests += 1

    def _pace(self) -> None:
        lo, hi = self.pause_s
        wait = random.uniform(lo, hi) - (time.monotonic() - self._last)
        if self._last and wait > 0:
            self.sleep(wait)

    def _request(self, method: str, url: str, params: dict) -> dict:
        if not self.session.cookies:
            self.refresh_cookie()
        attempt = 0
        while True:
            self._pace()
            try:
                resp = self.session.request(method, url, params=params, timeout=self.timeout)
                status, text = resp.status_code, resp.text
            except requests.RequestException as e:
                status, text = None, f"{type(e).__name__}: {e}"
            self._last = time.monotonic()
            self.n_requests += 1
            if status == 200:
                return parse_json(text)
            retryable = status is None or status == 429 or status >= 500
            if status == 429:
                self.n_429 += 1
            if not retryable:
                raise TrendsError(f"HTTP {status}: {text[:120]!r}")
            if attempt >= len(self.retry_waits_s):
                raise RateLimited(f"HTTP {status} tras {attempt} reintentos")
            wait = float(self.retry_waits_s[attempt]) * random.uniform(0.9, 1.2)
            self.log(f"HTTP {status}: espera {wait:.0f} s (reintento {attempt + 1}/{len(self.retry_waits_s)})")
            self.sleep(wait)
            self.refresh_cookie()
            attempt += 1

    def _widget(self, path: str, widget: dict) -> dict:
        return self._request("GET", f"{BASE}/api/widgetdata/{path}", {
            "hl": self.hl, "tz": self.tz, "req": json.dumps(widget["request"], ensure_ascii=False),
            "token": widget["token"],
        })

    # ── API ───────────────────────────────────────────────────────────────────
    def explore(self, keywords: Sequence[str], timeframe: str) -> list[dict]:
        """Widgets de una comparación (hasta 5 palabras)."""
        if not 1 <= len(keywords) <= 5:
            raise ValueError("Trends compara entre 1 y 5 palabras por petición")
        req = {"comparisonItem": [{"keyword": k, "geo": self.geo, "time": timeframe} for k in keywords],
               "category": 0, "property": ""}
        data = self._request("POST", f"{BASE}/api/explore", {
            "hl": self.hl, "tz": self.tz, "req": json.dumps(req, ensure_ascii=False)})
        widgets = data.get("widgets")
        if not isinstance(widgets, list):
            raise TrendsError("explore sin widgets")
        return widgets

    def timeline(self, widgets: list[dict]) -> list[dict]:
        """``timelineData`` del widget TIMESERIES: ``[{time, value: [...], hasData: [...], isPartial?}, ...]``."""
        w = next((w for w in widgets if w.get("id") == "TIMESERIES"), None)
        if w is None:
            raise TrendsError("sin widget TIMESERIES")
        return (self._widget("multiline", w).get("default") or {}).get("timelineData") or []

    def related_queries(self, widgets: list[dict], index: int = 0) -> dict:
        """Consultas relacionadas de la palabra ``index``: ``{"top": [...], "rising": [...]}`` con
        ``{query, value, formattedValue}``. Vacías cuando Trends no tiene volumen suficiente."""
        w = next((w for w in widgets if w.get("id") == f"RELATED_QUERIES_{index}"), None)
        if w is None and index == 0:
            w = next((w for w in widgets if w.get("id") == "RELATED_QUERIES"), None)
        if w is None:
            return {"top": [], "rising": []}
        lists = (self._widget("relatedsearches", w).get("default") or {}).get("rankedList") or []
        out = {"top": [], "rising": []}
        for key, lst in zip(("top", "rising"), lists):
            out[key] = [
                {"query": k.get("query"), "value": k.get("value"), "formatted": k.get("formattedValue")}
                for k in (lst.get("rankedKeyword") or []) if k.get("query")
            ]
        return out
