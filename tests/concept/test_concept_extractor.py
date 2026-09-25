"""Unit tests for the concept extractor (LLM calls are always mocked)."""

from __future__ import annotations

import json

import pytest
import requests

from saturation_engine.services import concept_extractor as ce
from saturation_engine.services.concept_taxonomy import DOMINIO_CODES, DOMINIO_FALLBACK


def _answer(**over):
    base = {
        "tipo_objeto": "peluche",
        "funcion_principal": "juguete suave para abrazar",
        "usuario_objetivo": "ninos",
        "dominio_uso": "juguetes_juegos",
        "concepto": "Peluche de juguete",
        "atributos_variante": {"color": "café", "talla": "40 cm", "personaje": "oso", "cantidad": None, "otro": None},
        "marca_modelo": None,
        "es_combo": False,
        "es_producto_vendible": True,
        "motivo_no_vendible": None,
    }
    base.update(over)
    return base


class FakeResponse:
    def __init__(self, payload, status=200):
        self._payload = payload
        self.status_code = status
        self.text = json.dumps(payload)

    def json(self):
        return self._payload


class FakeSession:
    """Records every POST and replays queued responses (or raises queued exceptions)."""

    def __init__(self, replies):
        self.replies = list(replies)
        self.calls = []

    def post(self, url, json=None, timeout=None):  # noqa: A002 - mirrors requests
        self.calls.append({"url": url, "json": json, "timeout": timeout})
        reply = self.replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return reply


def _chat_reply(content, eval_count=100):
    return FakeResponse(
        {
            "message": {"role": "assistant", "content": content},
            "eval_count": eval_count,
            "prompt_eval_count": 1200,
            "total_duration": 3_000_000_000,
            "load_duration": 10_000_000,
            "eval_duration": 2_500_000_000,
        }
    )


PRODUCT = ce.ProductInput(
    product_id=1,
    title="OSO TEDDY DE PELUCHE 40CM CAFE",
    price=35000,
    categories=["Jugueteria"],
    description="Oso de peluche suave",
    variations="",
)


# ---------------------------------------------------------------- prompt & schema
def test_schema_is_flat_short_keys_with_domain_enum():
    schema = ce.concept_json_schema()
    props = schema["properties"]
    assert props["dominio"]["enum"] == DOMINIO_CODES
    assert DOMINIO_FALLBACK not in props["dominio"]["enum"]
    assert set(props) == set(ce.LLM_KEYS)
    # only the rarely-present fields are optional (omitted instead of null)
    assert set(props) - set(schema["required"]) == {"marca", "motivo"}
    assert set(props["variante"]["properties"]) == {"color", "talla", "personaje", "cantidad", "otro"}
    assert "required" not in props["variante"]
    # reasoning-like fields come before the decision fields (research 03 §5)
    order = list(props)
    assert order.index("funcion") < order.index("dominio") < order.index("concepto")
    # every LLM key maps to a ProductConcept field
    from saturation_engine.models import ProductConcept

    model_fields = {f.name for f in ProductConcept._meta.get_fields()}
    assert set(ce.LLM_KEYS.values()) <= model_fields


def test_batch_schema_wraps_items_with_index():
    schema = ce.batch_json_schema(3)
    items = schema["properties"]["items"]
    assert items["minItems"] == 3 and items["maxItems"] == 3
    assert "n" in items["items"]["properties"]
    assert "n" in items["items"]["required"]


def test_system_prompt_has_rules_and_domains():
    prompt = ce.SYSTEM_PROMPT
    for code in DOMINIO_CODES:
        assert code in prompt
    assert "FUNCIÓN" in prompt and "VARIANTES" in prompt


def test_few_shot_covers_required_contrasts():
    shots = ce.FEW_SHOT_EXAMPLES
    assert len(shots) >= 6
    by_title = {s.product.title: s.answer for s in shots}
    thermal = next(a for t, a in by_title.items() if "Térmico" in t)
    assert thermal["dominio"] == "salud_bienestar"
    teddy = next(a for t, a in by_title.items() if "TEDDY" in t.upper())
    giraffe = next(a for t, a in by_title.items() if "Jirafa" in t)
    assert teddy["concepto"] == giraffe["concepto"] == "peluche de juguete"
    assert teddy["variante"]["personaje"] != giraffe["variante"]["personaje"]
    dog = next(a for t, a in by_title.items() if "Perro" in t)
    assert dog["dominio"] == "mascotas"
    combo = next(a for t, a in by_title.items() if "COMBO W26" in t)
    assert combo["combo"] is True
    envio = next(a for t, a in by_title.items() if "ENVIO PRIORITARIO" in t)
    assert envio["dominio"] == "no_producto" and envio["vendible"] is False and envio["motivo"]
    cryptic = next(a for t, a in by_title.items() if t.startswith("REF "))
    assert cryptic["concepto"] == ce.CONCEPTO_SIN_IDENTIFICAR
    shirt = next(a for t, a in by_title.items() if "Camiseta" in t)
    assert shirt["variante"]["color"] and shirt["variante"]["talla"]
    for shot in shots:
        # compact answers: no explicit nulls, optional keys omitted
        assert None not in shot.answer.values() and None not in shot.answer["variante"].values()
        # and every answer validates against the parser rules
        result = ce.result_from_obj(shot.answer, model="x")
        assert result.ok, shot.product.title


def test_parse_short_keys_with_omitted_optionals():
    text = json.dumps({"tipo": "bolsa térmica", "funcion": "aliviar cólicos", "usuario": "mujeres",
                       "dominio": "salud_bienestar", "concepto": "bolsa térmica para cólicos",
                       "variante": {"color": "rosado"}, "combo": False, "vendible": True})
    result = ce.result_from_text(text, model="m")
    assert result.ok and result.dominio_uso == "salud_bienestar"
    assert result.atributos_variante == {"color": "rosado", "talla": None, "personaje": None,
                                         "cantidad": None, "otro": None}
    assert result.marca_modelo is None and result.motivo_no_vendible is None
    assert result.tipo_objeto == "bolsa térmica" and result.usuario_objetivo == "mujeres"


def test_build_messages_static_prefix_then_product():
    msgs = ce.build_messages(PRODUCT)
    assert msgs[0]["role"] == "system"
    assert msgs[-1]["role"] == "user"
    assert "OSO TEDDY DE PELUCHE 40CM CAFE" in msgs[-1]["content"]
    # static prefix identical across products (prefix-cache friendly)
    other = ce.build_messages(ce.ProductInput(2, "X", None, [], "", ""))
    assert msgs[:-1] == other[:-1]


def test_format_product_truncates_description_and_marks_missing():
    long = ce.ProductInput(1, "T", None, [], "a" * 1000, "")
    text = ce.format_product(long)
    assert "a" * ce.DESCRIPTION_CHARS in text and "a" * (ce.DESCRIPTION_CHARS + 1) not in text
    assert "(sin categorías)" in text


def test_build_batch_messages_numbers_products():
    msgs = ce.build_batch_messages([PRODUCT, ce.ProductInput(2, "ENVIO PRIORITARIO", 1, [], "", "")])
    last = msgs[-1]["content"]
    assert "Producto 1" in last and "Producto 2" in last


# ---------------------------------------------------------------- parsing
def test_parse_valid_json_normalises_fields():
    result = ce.result_from_text(json.dumps(_answer()), model="qwen3:8b")
    assert result.ok
    assert result.concepto == "peluche de juguete"
    assert result.dominio_uso == "juguetes_juegos"
    assert result.atributos_variante["personaje"] == "oso"
    assert result.atributos_variante["cantidad"] is None
    assert result.model == "qwen3:8b"
    assert result.prompt_version == ce.PROMPT_VERSION


def test_parse_json_inside_code_fence():
    text = "```json\n" + json.dumps(_answer()) + "\n```"
    assert ce.result_from_text(text, model="m").ok


def test_parse_garbage_is_failure_without_invented_domain():
    result = ce.result_from_text("lo siento, no puedo", model="m")
    assert not result.ok
    assert result.error == "parse"
    assert result.dominio_uso == DOMINIO_FALLBACK
    assert result.concepto == ""


def test_parse_coerces_domain_alias():
    result = ce.result_from_text(json.dumps(_answer(dominio_uso="Juguetes y juegos")), model="m")
    assert result.ok and result.dominio_uso == "juguetes_juegos"


def test_parse_unknown_domain_fails_schema():
    result = ce.result_from_text(json.dumps(_answer(dominio_uso="astronomia")), model="m")
    assert not result.ok
    assert result.error == "schema"
    assert result.dominio_uso == DOMINIO_FALLBACK


def test_parse_missing_concept_fails_schema():
    obj = _answer()
    del obj["concepto"]
    obj["tipo_objeto"] = ""
    result = ce.result_from_text(json.dumps(obj), model="m")
    assert not result.ok and result.error == "schema"


def test_not_sellable_forces_no_producto_and_vice_versa():
    r1 = ce.result_from_obj(_answer(dominio_uso="no_producto", es_producto_vendible=True), model="m")
    assert r1.es_producto_vendible is False and r1.motivo_no_vendible
    r2 = ce.result_from_obj(
        _answer(es_producto_vendible=False, motivo_no_vendible="cobro de envío"), model="m"
    )
    assert r2.dominio_uso == "no_producto"
    r3 = ce.result_from_obj(_answer(motivo_no_vendible="algo"), model="m")
    assert r3.motivo_no_vendible is None


def test_variant_placeholders_become_null():
    obj = _answer(atributos_variante={"color": "N/A", "talla": "ninguno", "personaje": "null", "cantidad": "", "otro": "  "})
    result = ce.result_from_obj(obj, model="m")
    assert all(v is None for v in result.atributos_variante.values())


# ---------------------------------------------------------------- HTTP
def test_extract_sends_expected_ollama_payload():
    session = FakeSession([_chat_reply(json.dumps(_answer()))])
    ex = ce.ConceptExtractor(model="qwen3:8b", base_url="http://ollama:11434", session=session)
    result = ex.extract(PRODUCT)
    assert result.ok and result.concepto == "peluche de juguete"
    call = session.calls[0]
    assert call["url"] == "http://ollama:11434/api/chat"
    assert call["timeout"] == 180
    payload = call["json"]
    assert payload["model"] == "qwen3:8b"
    assert payload["think"] is False
    assert payload["stream"] is False
    assert payload["keep_alive"] == "30m"
    assert payload["format"] == ce.concept_json_schema()
    assert payload["options"]["temperature"] == 0
    assert payload["options"]["num_predict"] <= 250
    assert result.stats["eval_count"] == 100
    assert result.stats["attempts"] == 1


def test_extract_retries_once_on_parse_failure_then_succeeds():
    session = FakeSession([_chat_reply("{roto"), _chat_reply(json.dumps(_answer()))])
    ex = ce.ConceptExtractor(model="m", base_url="http://x", session=session)
    result = ex.extract(PRODUCT)
    assert result.ok
    assert result.stats["attempts"] == 2
    assert result.stats["first_attempt_error"] == "parse"
    assert session.calls[1]["json"]["options"]["temperature"] > 0


def test_extract_gives_up_after_retry_and_never_invents():
    session = FakeSession([_chat_reply("{roto"), _chat_reply("tampoco")])
    ex = ce.ConceptExtractor(model="m", base_url="http://x", session=session)
    result = ex.extract(PRODUCT)
    assert not result.ok and result.error == "parse"
    assert result.dominio_uso == DOMINIO_FALLBACK


def test_extract_timeout_is_reported(monkeypatch):
    monkeypatch.setattr(ce.time, "sleep", lambda s: None)
    session = FakeSession([requests.Timeout("t")] * 3)
    ex = ce.ConceptExtractor(model="m", base_url="http://x", session=session)
    result = ex.extract(PRODUCT)
    assert not result.ok and result.error == "timeout"
    assert len(session.calls) == 3


def test_extract_retries_without_think_when_model_rejects_it():
    rejection = FakeResponse({"error": "\"gemma3:4b\" does not support thinking"}, status=400)
    session = FakeSession([rejection, _chat_reply(json.dumps(_answer()))])
    ex = ce.ConceptExtractor(model="gemma3:4b", base_url="http://x", session=session)
    result = ex.extract(PRODUCT)
    assert result.ok
    assert "think" not in session.calls[1]["json"]
    # remembered for the next call
    session.replies.append(_chat_reply(json.dumps(_answer())))
    ex.extract(PRODUCT)
    assert "think" not in session.calls[2]["json"]


def test_warm_up_is_a_single_attempt_and_raises_when_model_cannot_load():
    session = FakeSession([requests.Timeout("busy")])
    ex = ce.ConceptExtractor(model="qwen3:8b", base_url="http://x", session=session)
    with pytest.raises(ce.ExtractionError) as info:
        ex.warm_up()
    assert info.value.kind == "timeout" and len(session.calls) == 1
    assert "format" not in session.calls[0]["json"]


def test_unload_other_models_sends_keep_alive_zero():
    class PsSession(FakeSession):
        def get(self, url, timeout=None):
            return FakeResponse({"models": [{"name": "gemma3:4b"}, {"name": "qwen3:8b"}]})

    session = PsSession([FakeResponse({"done": True})])
    ex = ce.ConceptExtractor(model="qwen3:8b", base_url="http://x", session=session)
    assert ex.unload_other_models() == ["gemma3:4b"]
    assert session.calls[0]["url"] == "http://x/api/generate"
    assert session.calls[0]["json"] == {"model": "gemma3:4b", "keep_alive": 0}


def test_extract_batch_maps_items_by_index_and_falls_back_to_single():
    p2 = ce.ProductInput(2, "ENVIO PRIORITARIO", 1, [], "", "")
    batch_reply = {
        "items": [
            dict(_answer(), n=1),
            # item 2 is broken (unknown domain) -> single-call fallback
            dict(_answer(dominio_uso="astronomia"), n=2),
        ]
    }
    single_reply = _answer(
        dominio_uso="no_producto", concepto="cobro de envío", es_producto_vendible=False,
        motivo_no_vendible="cobro de envío",
    )
    session = FakeSession([_chat_reply(json.dumps(batch_reply), eval_count=220), _chat_reply(json.dumps(single_reply))])
    ex = ce.ConceptExtractor(model="m", base_url="http://x", session=session)
    results = ex.extract_batch([PRODUCT, p2])
    assert [r.ok for r in results] == [True, True]
    assert results[0].concepto == "peluche de juguete"
    assert results[1].dominio_uso == "no_producto"
    assert results[1].stats["batch_fallback"] is True
    first = session.calls[0]["json"]
    assert first["format"] == ce.batch_json_schema(2)
    assert first["options"]["num_predict"] >= 2 * 150


def test_extract_batch_of_one_uses_single_path():
    session = FakeSession([_chat_reply(json.dumps(_answer()))])
    ex = ce.ConceptExtractor(model="m", base_url="http://x", session=session)
    results = ex.extract_batch([PRODUCT])
    assert len(results) == 1 and results[0].ok
    assert session.calls[0]["json"]["format"] == ce.concept_json_schema()


def test_result_to_row_is_json_serialisable():
    result = ce.result_from_obj(_answer(), model="m")
    row = result.to_model_fields()
    json.dumps(row)
    assert row["dominio_uso"] == "juguetes_juegos"
    assert row["prompt_version"] == ce.PROMPT_VERSION
    assert isinstance(row["raw_json"], dict)


@pytest.mark.parametrize("title", ["", None])
def test_format_product_handles_empty_title(title):
    assert "Título:" in ce.format_product(ce.ProductInput(1, title, None, [], "", ""))


@pytest.mark.parametrize("numbers", [(0, 1, 2), (1, 1, 1), (7, 8, 9), (3, 2, 1)])
def test_extract_batch_never_shifts_answers_between_products(numbers):
    """Review 2 (H-183): with ``n = 0..k-1`` (distinct, so the positional fallback never ran)
    product 1 got product 2's card, product 2 got product 3's, silently (batch_fallback False).
    Same rule as the listwise judge (H-121): ``n`` counts only as a unique 1..k (or 0..k-1)
    numbering; anything else falls back to the position, which the grammar fixes."""
    products = [ce.ProductInput(i, f"producto {i}", 1000, [], "", "") for i in (1, 2, 3)]
    names = {1: "peluche de juguete", 2: "cobija termica", 3: "lampara de noche"}
    order = (3, 2, 1) if numbers == (3, 2, 1) else (1, 2, 3)  # (3,2,1): the model answered in reverse
    items = [dict(_answer(concepto=names[pid]), n=n) for pid, n in zip(order, numbers)]
    session = FakeSession([_chat_reply(json.dumps({"items": items}), eval_count=300)])
    ex = ce.ConceptExtractor(model="m", base_url="http://x", session=session)
    results = ex.extract_batch(products)
    assert [r.concepto for r in results] == [names[1], names[2], names[3]]
    assert all(r.stats["batch_fallback"] is False for r in results)
    assert len(session.calls) == 1
