"""Pruebas del cliente Ollama con `requests` simulado (sin red)."""

import json

import pytest
import requests

from saturation_engine.services import ollama_llm as ol


class FakeResp:
    def __init__(self, status=200, payload=None, text=None):
        self.status_code = status
        self._payload = payload
        self.text = text if text is not None else json.dumps(payload or {})

    def json(self):
        if self._payload is None:
            raise ValueError("no json")
        return self._payload


def chat_payload(content, **extra):
    body = {
        "model": "gemma3:4b",
        "message": {"role": "assistant", "content": content},
        "done": True,
        "done_reason": "stop",
        "prompt_eval_count": 50,
        "eval_count": 20,
    }
    body.update(extra)
    return body


@pytest.fixture(autouse=True)
def _clean(monkeypatch):
    ol.reset_base_url_cache()
    monkeypatch.setenv("OLLAMA_BASE_URLS", "http://a:1,http://b:2")
    monkeypatch.setattr(ol.time, "sleep", lambda s: None)
    yield
    ol.reset_base_url_cache()


# --------------------------------------------------------------------------- #
# Resolución de URL base
# --------------------------------------------------------------------------- #
def test_resolve_picks_first_reachable(monkeypatch):
    calls = []

    def fake_get(url, timeout):
        calls.append(url)
        if url.startswith("http://a:1"):
            raise requests.ConnectionError("down")
        return FakeResp(200, {"models": []})

    monkeypatch.setattr(ol.requests, "get", fake_get)
    assert ol.resolve_base_url() == "http://b:2"
    assert calls == ["http://a:1/api/tags", "http://b:2/api/tags"]


def test_failed_resolution_is_never_cached(monkeypatch):
    state = {"up": False}

    def fake_get(url, timeout):
        if not state["up"]:
            raise requests.ConnectionError("down")
        return FakeResp(200, {"models": []})

    monkeypatch.setattr(ol.requests, "get", fake_get)
    with pytest.raises(ol.OllamaUnavailable):
        ol.resolve_base_url()
    state["up"] = True  # el servidor vuelve: la siguiente llamada debe encontrarlo
    assert ol.resolve_base_url() == "http://a:1"


def test_successful_resolution_is_reused(monkeypatch):
    n = {"get": 0}

    def fake_get(url, timeout):
        n["get"] += 1
        return FakeResp(200, {"models": []})

    monkeypatch.setattr(ol.requests, "get", fake_get)
    ol.resolve_base_url()
    ol.resolve_base_url()
    assert n["get"] == 1


# --------------------------------------------------------------------------- #
# /api/tags
# --------------------------------------------------------------------------- #
def test_list_models_and_availability(monkeypatch):
    tags = {"models": [{"name": "gemma3:4b"}, {"name": "llama3.2:latest"}]}
    monkeypatch.setattr(ol.requests, "get", lambda url, timeout: FakeResp(200, tags))
    assert ol.list_models() == ["gemma3:4b", "llama3.2:latest"]
    assert ol.model_available("gemma3:4b")
    assert ol.model_available("llama3.2")  # sin tag = :latest
    assert not ol.model_available("qwen3:8b")


def test_ensure_model_raises_typed_error(monkeypatch):
    tags = {"models": [{"name": "gemma3:4b"}]}
    monkeypatch.setattr(ol.requests, "get", lambda url, timeout: FakeResp(200, tags))
    ol.ensure_model("gemma3:4b")
    with pytest.raises(ol.OllamaModelNotFound):
        ol.ensure_model("qwen3:8b")


# --------------------------------------------------------------------------- #
# generate_json / chat_json
# --------------------------------------------------------------------------- #
@pytest.fixture
def reachable(monkeypatch):
    monkeypatch.setattr(ol.requests, "get", lambda url, timeout: FakeResp(200, {"models": []}))


def test_generate_json_sends_schema_think_keepalive_and_images(monkeypatch, reachable):
    sent = {}

    def fake_post(url, json, timeout):
        sent["url"] = url
        sent["body"] = json
        sent["timeout"] = timeout
        return FakeResp(200, chat_payload('{"ok": true}'))

    monkeypatch.setattr(ol.requests, "post", fake_post)
    schema = {"type": "object", "properties": {"ok": {"type": "boolean"}}, "required": ["ok"]}
    out = ol.generate_json(
        "qwen3:8b", "hola", images=[b"\xff\xd8abc"], schema=schema,
        temperature=0, num_predict=123, timeout=77, think=False,
    )
    assert out == {"ok": True}
    body = sent["body"]
    assert sent["url"] == "http://a:1/api/chat"
    assert body["model"] == "qwen3:8b"
    assert body["format"] == schema
    assert body["think"] is False
    assert body["stream"] is False
    assert body["keep_alive"]
    assert body["options"]["temperature"] == 0
    assert body["options"]["num_predict"] == 123
    user = body["messages"][-1]
    assert user["role"] == "user" and user["content"] == "hola"
    assert user["images"] == ["/9hhYmM="]  # base64 de los bytes
    assert sent["timeout"][1] == 77


def test_system_prompt_goes_first(monkeypatch, reachable):
    sent = {}

    def fake_post(url, json, timeout):
        sent["body"] = json
        return FakeResp(200, chat_payload('{"a": 1}'))

    monkeypatch.setattr(ol.requests, "post", fake_post)
    ol.generate_json("gemma3:4b", "x", system="reglas")
    msgs = sent["body"]["messages"]
    assert msgs[0] == {"role": "system", "content": "reglas"}
    assert msgs[1]["role"] == "user"


def test_format_defaults_to_json_without_schema(monkeypatch, reachable):
    sent = {}

    def fake_post(url, json, timeout):
        sent["body"] = json
        return FakeResp(200, chat_payload('{"a": 1}'))

    monkeypatch.setattr(ol.requests, "post", fake_post)
    ol.generate_json("gemma3:4b", "x")
    assert sent["body"]["format"] == "json"
    assert "images" not in sent["body"]["messages"][-1]


def test_missing_model_404_raises_without_retry(monkeypatch, reachable):
    n = {"post": 0}

    def fake_post(url, json, timeout):
        n["post"] += 1
        return FakeResp(404, {"error": "model 'nope:1b' not found"})

    monkeypatch.setattr(ol.requests, "post", fake_post)
    with pytest.raises(ol.OllamaModelNotFound) as exc:
        ol.generate_json("nope:1b", "x")
    assert "nope:1b" in str(exc.value)
    assert n["post"] == 1


def test_transient_5xx_is_retried(monkeypatch, reachable):
    seq = [FakeResp(503, {"error": "busy"}), FakeResp(200, chat_payload('{"v": 2}'))]
    monkeypatch.setattr(ol.requests, "post", lambda url, json, timeout: seq.pop(0))
    assert ol.generate_json("gemma3:4b", "x", retries=2) == {"v": 2}


def test_connection_error_resets_base_url_and_retries(monkeypatch):
    gets = []

    def fake_get(url, timeout):
        gets.append(url)
        return FakeResp(200, {"models": []})

    posts = []

    def fake_post(url, json, timeout):
        posts.append(url)
        if len(posts) == 1:
            raise requests.ConnectionError("reset")
        return FakeResp(200, chat_payload('{"v": 3}'))

    monkeypatch.setattr(ol.requests, "get", fake_get)
    monkeypatch.setattr(ol.requests, "post", fake_post)
    assert ol.generate_json("gemma3:4b", "x", retries=1) == {"v": 3}
    assert len(gets) == 2  # se re-resolvió tras el fallo de conexión


def test_retries_exhausted_raise_unavailable(monkeypatch, reachable):
    def fake_post(url, json, timeout):
        raise requests.Timeout("slow")

    monkeypatch.setattr(ol.requests, "post", fake_post)
    with pytest.raises(ol.OllamaUnavailable):
        ol.generate_json("gemma3:4b", "x", retries=2)


def test_invalid_json_raises_typed_error_with_raw(monkeypatch, reachable):
    monkeypatch.setattr(
        ol.requests, "post", lambda url, json, timeout: FakeResp(200, chat_payload("no es json"))
    )
    with pytest.raises(ol.OllamaInvalidJSON) as exc:
        ol.generate_json("gemma3:4b", "x")
    assert exc.value.raw == "no es json"


def test_chat_json_returns_metadata_and_tolerates_bad_json(monkeypatch, reachable):
    monkeypatch.setattr(
        ol.requests, "post", lambda url, json, timeout: FakeResp(200, chat_payload("basura"))
    )
    res = ol.chat_json("gemma3:4b", "x")
    assert res.data is None
    assert res.raw == "basura"
    assert res.output_tokens == 20 and res.prompt_tokens == 50
    assert res.done_reason == "stop"
    assert res.latency_s >= 0


def test_chat_json_exposes_ollama_timings(monkeypatch, reachable):
    body = chat_payload('{"a": 1}', load_duration=2_000_000_000, prompt_eval_duration=500_000_000,
                        eval_duration=1_500_000_000)
    monkeypatch.setattr(ol.requests, "post", lambda url, json, timeout: FakeResp(200, body))
    res = ol.chat_json("gemma3:4b", "x")
    assert res.load_s == 2.0 and res.prompt_eval_s == 0.5 and res.eval_s == 1.5
    assert res.compute_s == 2.0


def test_bad_request_400_is_not_retried(monkeypatch, reachable):
    n = {"post": 0}

    def fake_post(url, json, timeout):
        n["post"] += 1
        return FakeResp(400, {"error": "invalid format"})

    monkeypatch.setattr(ol.requests, "post", fake_post)
    with pytest.raises(ol.OllamaRequestError):
        ol.generate_json("gemma3:4b", "x")
    assert n["post"] == 1


def test_explicit_base_url_skips_resolution(monkeypatch):
    def boom(url, timeout):
        raise AssertionError("no debería resolver")

    sent = {}

    def fake_post(url, json, timeout):
        sent["url"] = url
        return FakeResp(200, chat_payload('{"a": 1}'))

    monkeypatch.setattr(ol.requests, "get", boom)
    monkeypatch.setattr(ol.requests, "post", fake_post)
    ol.generate_json("gemma3:4b", "x", base_url="http://z:9/")
    assert sent["url"] == "http://z:9/api/chat"


# --------------------------------------------------------------------------- #
# parse_json_object
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize(
    "text,expected",
    [
        ('{"a": 1}', {"a": 1}),
        ('Claro, aquí está:\n{"a": {"b": "x}"}}\nGracias', {"a": {"b": "x}"}}),
        ('```json\n{"a": 2}\n```', {"a": 2}),
        ('<think>pienso {no}</think>{"a": 3}', {"a": 3}),
        ("[1, 2]", None),
        ("nada", None),
        ('{"a": 1', None),
        ("", None),
        (None, None),
    ],
)
def test_parse_json_object(text, expected):
    assert ol.parse_json_object(text) == expected
