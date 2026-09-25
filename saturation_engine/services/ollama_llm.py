"""
Cliente mínimo y robusto para Ollama con salida JSON estructurada.

Por qué existe (auditoría §3.4, H-010): el árbitro anterior cacheaba para
siempre una resolución fallida de Ollama, trataba "modelo ausente" igual que
"no hay match" y no validaba el JSON. Este cliente:

- resuelve la URL base probando candidatos (`OLLAMA_BASE_URLS` o
  `OLLAMA_BASE_URL` + fallbacks locales) y **solo cachea resoluciones exitosas**;
  ante un error de conexión invalida la caché y vuelve a resolver;
- usa `/api/chat` con `format` = esquema JSON (salida estructurada de Ollama) o
  `"json"` si no hay esquema, `keep_alive`, `think` y opciones deterministas;
- reintenta errores transitorios (conexión, timeout, 408/429/5xx) con backoff;
- falla fuerte y tipado cuando el modelo no existe (HTTP 404 →
  `OllamaModelNotFound`) o la petición es inválida (4xx → `OllamaRequestError`);
- tolera texto extra alrededor del JSON (`parse_json_object`).

Uso típico:

    from saturation_engine.services.ollama_llm import generate_json
    data = generate_json("gemma3:4b", "…", schema={...})

`chat_json` devuelve además latencia, tokens y el texto crudo (útil para
benchmarks y para que el llamador decida qué hacer con un JSON inválido).
"""

from __future__ import annotations

import base64
import json
import logging
import os
import re
import time
from dataclasses import dataclass
from typing import Any

import requests

log = logging.getLogger(__name__)

DEFAULT_CANDIDATES = (
    "http://localhost:11434",
    "http://127.0.0.1:11434",
    "http://host.docker.internal:11434",
    "http://ollama:11434",
)
DEFAULT_KEEP_ALIVE = os.getenv("OLLAMA_KEEP_ALIVE", "10m")
TRANSIENT_STATUS = {408, 429, 500, 502, 503, 504}
CONNECT_TIMEOUT_S = 5.0


# --------------------------------------------------------------------------- #
# Errores tipados
# --------------------------------------------------------------------------- #
class OllamaError(RuntimeError):
    """Base de los errores del cliente."""


class OllamaUnavailable(OllamaError):
    """No se pudo contactar ningún servidor Ollama (o se agotaron los reintentos)."""


class OllamaModelNotFound(OllamaError):
    """El modelo pedido no está instalado en el servidor (HTTP 404)."""

    def __init__(self, model: str, base_url: str | None = None, detail: str = ""):
        self.model = model
        self.base_url = base_url
        msg = f"Modelo Ollama no encontrado: {model!r}"
        if base_url:
            msg += f" en {base_url}"
        if detail:
            msg += f" ({detail})"
        msg += f". Instálalo con `ollama pull {model}`."
        super().__init__(msg)


class OllamaRequestError(OllamaError):
    """Petición rechazada por Ollama (4xx no recuperable)."""


class OllamaInvalidJSON(OllamaError):
    """El modelo respondió, pero no con un objeto JSON parseable."""

    def __init__(self, raw: str, model: str = ""):
        self.raw = raw
        self.model = model
        preview = (raw or "")[:200].replace("\n", " ")
        super().__init__(f"Respuesta no JSON de {model or 'Ollama'}: {preview!r}")


# --------------------------------------------------------------------------- #
# Resolución de la URL base (nunca se cachea un fallo)
# --------------------------------------------------------------------------- #
_base_url_cache: str | None = None


def reset_base_url_cache() -> None:
    global _base_url_cache
    _base_url_cache = None


def candidate_base_urls() -> list[str]:
    configured = os.getenv("OLLAMA_BASE_URLS", "").strip()
    if configured:
        urls = [u.strip() for u in configured.split(",") if u.strip()]
    else:
        urls = []
        env = os.getenv("OLLAMA_BASE_URL", "").strip()
        if env:
            urls.append(env)
        urls.extend(DEFAULT_CANDIDATES)
    seen: list[str] = []
    for u in urls:
        u = u.rstrip("/")
        if u not in seen:
            seen.append(u)
    return seen


def resolve_base_url(force_refresh: bool = False, probe_timeout: float = 3.0) -> str:
    """Primera URL que responde 200 en `/api/tags`. Lanza `OllamaUnavailable` si ninguna."""
    global _base_url_cache
    if _base_url_cache and not force_refresh:
        return _base_url_cache
    errors = []
    for url in candidate_base_urls():
        try:
            resp = requests.get(f"{url}/api/tags", timeout=probe_timeout)
            if resp.status_code == 200:
                _base_url_cache = url
                return url
            errors.append(f"{url}: HTTP {resp.status_code}")
        except requests.RequestException as exc:
            errors.append(f"{url}: {type(exc).__name__}")
    _base_url_cache = None  # explícito: un fallo jamás queda en caché
    raise OllamaUnavailable("Ningún servidor Ollama responde: " + "; ".join(errors))


# --------------------------------------------------------------------------- #
# /api/tags
# --------------------------------------------------------------------------- #
def _normalize_model_name(name: str) -> str:
    return name if ":" in name else f"{name}:latest"


def list_models(base_url: str | None = None, timeout: float = 5.0) -> list[str]:
    url = (base_url or resolve_base_url()).rstrip("/")
    try:
        resp = requests.get(f"{url}/api/tags", timeout=timeout)
    except requests.RequestException as exc:
        if base_url is None:
            reset_base_url_cache()
        raise OllamaUnavailable(f"/api/tags falló en {url}: {exc}") from exc
    if resp.status_code != 200:
        raise OllamaUnavailable(f"/api/tags devolvió HTTP {resp.status_code} en {url}")
    return [m.get("name") or m.get("model") for m in (resp.json() or {}).get("models", [])]


def model_available(model: str, base_url: str | None = None) -> bool:
    want = _normalize_model_name(model)
    return any(_normalize_model_name(m) == want for m in list_models(base_url) if m)


def ensure_model(model: str, base_url: str | None = None) -> None:
    """Falla fuerte (`OllamaModelNotFound`) si el modelo no está instalado."""
    if not model_available(model, base_url):
        raise OllamaModelNotFound(model, base_url or _base_url_cache)


# --------------------------------------------------------------------------- #
# Parseo robusto de JSON
# --------------------------------------------------------------------------- #
_THINK_RE = re.compile(r"<think>.*?</think>", re.DOTALL | re.IGNORECASE)
_FENCE_RE = re.compile(r"```(?:json)?\s*(.*?)```", re.DOTALL | re.IGNORECASE)


def _first_balanced_object(text: str) -> str | None:
    """Primer `{...}` balanceado, respetando cadenas JSON (llaves dentro de strings)."""
    start = text.find("{")
    while start != -1:
        depth = 0
        in_str = False
        esc = False
        for i in range(start, len(text)):
            ch = text[i]
            if in_str:
                if esc:
                    esc = False
                elif ch == "\\":
                    esc = True
                elif ch == '"':
                    in_str = False
                continue
            if ch == '"':
                in_str = True
            elif ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0:
                    return text[start : i + 1]
        start = text.find("{", start + 1)
    return None


def parse_json_object(text: str | None) -> dict | None:
    """Extrae el primer objeto JSON de `text`; None si no hay uno válido.

    Tolera: texto antes/después, bloques ```json```, etiquetas <think>.
    Solo devuelve dicts (un array top-level no es una respuesta válida aquí).
    """
    if not text or not isinstance(text, str):
        return None
    cleaned = _THINK_RE.sub("", text).strip()
    candidates = [cleaned]
    candidates.extend(m.strip() for m in _FENCE_RE.findall(cleaned))
    for cand in candidates:
        try:
            obj = json.loads(cand)
            if isinstance(obj, dict):
                return obj
        except (ValueError, TypeError):
            pass
        block = _first_balanced_object(cand)
        if block:
            try:
                obj = json.loads(block)
                if isinstance(obj, dict):
                    return obj
            except (ValueError, TypeError):
                pass
    return None


# --------------------------------------------------------------------------- #
# Llamada principal
# --------------------------------------------------------------------------- #
@dataclass
class LLMResult:
    data: dict | None
    raw: str
    model: str
    latency_s: float
    prompt_tokens: int | None = None
    output_tokens: int | None = None
    done_reason: str | None = None
    base_url: str | None = None
    thinking: str | None = None
    load_s: float | None = None  # tiempo de carga del modelo (≫0 ⇒ hubo recarga)
    prompt_eval_s: float | None = None  # cómputo del prompt (incluye imágenes)
    eval_s: float | None = None  # cómputo de la generación

    @property
    def compute_s(self) -> float | None:
        """Cómputo puro del modelo (sin carga ni cola): prompt_eval + eval."""
        if self.prompt_eval_s is None and self.eval_s is None:
            return None
        return (self.prompt_eval_s or 0.0) + (self.eval_s or 0.0)


def _ns_to_s(value: Any) -> float | None:
    try:
        return float(value) / 1e9 if value is not None else None
    except (TypeError, ValueError):
        return None


def encode_image(img: bytes) -> str:
    return base64.b64encode(img).decode("ascii")


def _error_text(resp) -> str:
    try:
        body = resp.json()
        if isinstance(body, dict) and body.get("error"):
            return str(body["error"])
    except ValueError:
        pass
    return (getattr(resp, "text", "") or "")[:300]


def chat_json(
    model: str,
    prompt: str,
    images: list[bytes] | None = None,
    schema: dict | None = None,
    *,
    system: str | None = None,
    temperature: float = 0,
    num_predict: int = 400,
    timeout: float = 120,
    think: bool | None = False,
    keep_alive: str | int | None = DEFAULT_KEEP_ALIVE,
    retries: int = 2,
    backoff_s: float = 1.5,
    base_url: str | None = None,
    num_ctx: int | None = None,
    seed: int | None = 0,
) -> LLMResult:
    """Llama `/api/chat` y devuelve `LLMResult` (data=None si el JSON es inválido).

    Lanza `OllamaModelNotFound`, `OllamaRequestError` u `OllamaUnavailable`;
    nunca lanza por JSON inválido (eso lo decide el llamador).
    """
    messages: list[dict[str, Any]] = []
    if system:
        messages.append({"role": "system", "content": system})
    user: dict[str, Any] = {"role": "user", "content": prompt}
    if images:
        user["images"] = [encode_image(b) for b in images]
    messages.append(user)

    options: dict[str, Any] = {"temperature": temperature, "num_predict": num_predict}
    if seed is not None:
        options["seed"] = seed
    if num_ctx:
        options["num_ctx"] = num_ctx
    payload: dict[str, Any] = {
        "model": model,
        "messages": messages,
        "format": schema if schema else "json",
        "stream": False,
        "options": options,
    }
    if think is not None:
        payload["think"] = bool(think)
    if keep_alive is not None:
        payload["keep_alive"] = keep_alive

    attempts = max(1, int(retries) + 1)
    last_err: str = ""
    for attempt in range(attempts):
        if attempt:
            time.sleep(backoff_s * attempt)
        try:
            url = (base_url or resolve_base_url()).rstrip("/")
        except OllamaUnavailable as exc:
            last_err = str(exc)
            continue
        t0 = time.perf_counter()
        try:
            resp = requests.post(f"{url}/api/chat", json=payload, timeout=(CONNECT_TIMEOUT_S, timeout))
        except requests.ConnectionError as exc:
            last_err = f"conexión: {exc}"
            if base_url is None:
                reset_base_url_cache()
            log.warning("Ollama %s: error de conexión (intento %d/%d)", model, attempt + 1, attempts)
            continue
        except requests.Timeout as exc:
            last_err = f"timeout {timeout}s: {exc}"
            log.warning("Ollama %s: timeout (intento %d/%d)", model, attempt + 1, attempts)
            continue
        except requests.RequestException as exc:
            last_err = f"{type(exc).__name__}: {exc}"
            continue
        latency = time.perf_counter() - t0

        status = resp.status_code
        if status == 404:
            detail = _error_text(resp)
            if "model" in detail.lower() or "not found" in detail.lower():
                raise OllamaModelNotFound(model, url, detail)
            raise OllamaRequestError(f"HTTP 404 en {url}/api/chat: {detail}")
        if status in TRANSIENT_STATUS:
            last_err = f"HTTP {status}: {_error_text(resp)}"
            log.warning("Ollama %s: %s (intento %d/%d)", model, last_err, attempt + 1, attempts)
            continue
        if status >= 400:
            raise OllamaRequestError(f"HTTP {status} de Ollama ({model}): {_error_text(resp)}")
        try:
            body = resp.json()
        except ValueError:
            last_err = "cuerpo HTTP no JSON"
            continue
        message = body.get("message") or {}
        raw = message.get("content")
        if raw is None:
            raw = body.get("response", "")
        return LLMResult(
            data=parse_json_object(raw),
            raw=raw or "",
            model=model,
            latency_s=latency,
            prompt_tokens=body.get("prompt_eval_count"),
            output_tokens=body.get("eval_count"),
            done_reason=body.get("done_reason"),
            base_url=url,
            thinking=message.get("thinking"),
            load_s=_ns_to_s(body.get("load_duration")),
            prompt_eval_s=_ns_to_s(body.get("prompt_eval_duration")),
            eval_s=_ns_to_s(body.get("eval_duration")),
        )
    raise OllamaUnavailable(f"Ollama no respondió para {model} tras {attempts} intentos: {last_err}")


def generate_json(
    model: str,
    prompt: str,
    images: list[bytes] | None = None,
    schema: dict | None = None,
    temperature: float = 0,
    num_predict: int = 400,
    timeout: float = 120,
    think: bool | None = False,
    **kwargs: Any,
) -> dict:
    """Como `chat_json` pero devuelve directamente el dict; `OllamaInvalidJSON` si no parsea."""
    res = chat_json(
        model, prompt, images=images, schema=schema, temperature=temperature,
        num_predict=num_predict, timeout=timeout, think=think, **kwargs,
    )
    if res.data is None:
        raise OllamaInvalidJSON(res.raw, model)
    return res.data
