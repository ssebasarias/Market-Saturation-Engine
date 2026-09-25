"""Pruebas del juez de pares con el LLM simulado (JSON determinista)."""

import io
import json
from decimal import Decimal

import pytest
from PIL import Image

from saturation_engine.models import PairJudgment, Product
from saturation_engine.services import ollama_llm
from saturation_engine.services import pair_judge as pj
from saturation_engine.services.ollama_llm import LLMResult


# --------------------------------------------------------------------------- #
# Utilidades
# --------------------------------------------------------------------------- #
def attrs(tipo="termo", modelo="", variantes=""):
    return {
        "tipo": tipo, "marca_modelo": modelo, "funcion": "hidratación", "usuario": "",
        "capacidad": "1 L", "material": "plástico", "cantidad": "1", "variantes": variantes,
        "es_combo": False,
    }


def comparacion(**over):
    base = {"mismo_tipo": "si", "misma_funcion": "si", "mismo_modelo": "si", "misma_capacidad": "si",
            "combo_vs_suelto": "no", "solo_variantes": "si"}
    base.update(over)
    return base


def pair_answer(relacion="VARIANT", confianza=0.8, **over):
    body = {
        "atributos_a": attrs(variantes="rojo"),
        "atributos_b": attrs(variantes="azul"),
        "comparacion": comparacion(),
        "coincidencias": ["tipo", "capacidad 1 L"],
        "conflictos": ["color"],
        "razonamiento": "Mismo termo de 1 L; solo cambia el color.",
        "relacion": relacion,
        "confianza": confianza,
    }
    body.update(over)
    return body


class FakeLLM:
    """Imita `ollama_llm.chat_json`: registra llamadas y devuelve respuestas en cola."""

    def __init__(self, *answers):
        self.answers = list(answers)
        self.calls = []

    def __call__(self, model, prompt, images=None, schema=None, **kw):
        self.calls.append({"model": model, "prompt": prompt, "images": images, "schema": schema, **kw})
        ans = self.answers.pop(0) if len(self.answers) > 1 else self.answers[0]
        if isinstance(ans, Exception):
            raise ans
        raw = ans if isinstance(ans, str) else json.dumps(ans, ensure_ascii=False)
        data = None if isinstance(ans, str) else ans
        return LLMResult(data=data, raw=raw, model=model, latency_s=0.25, output_tokens=42)


def lv(pid, title="Termo motivacional 1 litro", price=30000, image="https://x/img.jpg", **kw):
    return pj.ListingView(product_id=pid, title=title, sale_price=price, image_url=image, **kw)


# --------------------------------------------------------------------------- #
# Limpieza de texto y ListingView
# --------------------------------------------------------------------------- #
def test_strip_html_removes_tags_entities_and_emojis():
    html = "<h3><strong>Piel&nbsp;Radiante</strong></h3><p>Incluye ✅ 1 frasco<br>de 100 cápsulas 💯</p><script>x()</script>"
    assert pj.strip_html(html) == "Piel Radiante. Incluye 1 frasco. de 100 cápsulas"


def test_clean_description_truncates_to_400_chars():
    text = "<p>" + ("palabra " * 200) + "</p>"
    out = pj.clean_description(text)
    assert len(out) <= 400
    assert out.endswith("…")


def _product(**kw):
    base = dict(
        product_id=150795,
        title="TERMO MOTIVACIONAL 1 LITRO",
        description="<p>Termo &amp; botella <b>motivacional</b></p>",
        sale_price=Decimal("34500.00"),
        suggested_price=Decimal("55000.00"),
        weight=Decimal("1.00"),
        length=Decimal("10.00"), width=Decimal("10.00"), height=Decimal("10.00"),
        url_image_s3="colombia/products/150795/img.jpg",
        raw_data={"categories": [{"name": "Salud"}, {"name": "Deportes"}]},
        variations=[
            {"attribute_values": [{"attribute_name": "Color", "value": "Rojo"}, {"attribute_name": "Talla", "value": "42"}]},
            {"attribute_values": [{"attribute_name": "Color", "value": "Azul"}]},
            {"attribute_values": [{"attribute_name": "Color", "value": "Rojo"}]},
        ],
    )
    base.update(kw)
    p = Product(**{k: v for k, v in base.items()})
    p.supplier_id = 31063
    return p


def test_listing_view_from_product_basic_fields():
    v = pj.ListingView.from_product(_product())
    assert v.product_id == 150795
    assert v.title == "TERMO MOTIVACIONAL 1 LITRO"
    assert v.description == "Termo & botella motivacional"
    assert v.categories == ["Salud", "Deportes"]
    assert v.sale_price == 34500.0 and v.suggested_price == 55000.0
    assert v.supplier_id == 31063
    assert v.variations == ["Color: Rojo, Azul", "Talla: 42"]
    assert v.image_url == "https://d39ru7awumhhs2.cloudfront.net/colombia/products/150795/img.jpg"


def test_listing_view_omits_placeholder_weight_and_dims():
    v = pj.ListingView.from_product(_product())
    assert v.weight is None  # 1.00 = placeholder
    assert v.dims is None  # cubo 10x10x10 = placeholder
    for cube in (Decimal("0"), Decimal("1.00")):
        v = pj.ListingView.from_product(_product(length=cube, width=cube, height=cube))
        assert v.dims is None


def test_listing_view_keeps_real_weight_and_dims():
    v = pj.ListingView.from_product(
        _product(weight=Decimal("500"), length=Decimal("20"), width=Decimal("10"), height=Decimal("5"))
    )
    assert v.weight == 500.0
    assert v.dims == (20.0, 10.0, 5.0)


def test_listing_view_image_fallbacks():
    v = pj.ListingView.from_product(_product(url_image_s3="https://cdn/x.jpg"))
    assert v.image_url == "https://cdn/x.jpg"
    raw = {"gallery": [{"urlS3": "a/b.jpg", "main": False}, {"urlS3": "c/main.jpg", "main": True}]}
    v = pj.ListingView.from_product(_product(url_image_s3=None, raw_data=raw))
    assert v.image_url.endswith("/c/main.jpg")


def test_listing_view_variations_fallback_to_raw_data():
    raw = {"variations": [{"attribute_values": [{"attribute_name": "Sabor", "value": "Fresa"}]}]}
    v = pj.ListingView.from_product(_product(variations=[], raw_data=raw))
    assert v.variations == ["Sabor: Fresa"]


# --------------------------------------------------------------------------- #
# Prompt
# --------------------------------------------------------------------------- #
def test_pair_prompt_contains_rules_listings_and_price_flag():
    system, prompt = pj.build_pair_prompt(lv(1, "Reloj T500", 20000), lv(2, "Reloj T500 + audífonos", 90000))
    assert "SAME" in system and "VARIANT" in system and "DIFFERENT_MODEL" in system
    assert "combo" in system.lower()
    assert "3 veces" in system
    assert "Reloj T500 + audífonos" in prompt
    assert "4.5" in prompt and "sospechoso" in prompt


def test_vision_prompt_mentions_images():
    system, _ = pj.build_pair_prompt(lv(1), lv(2), vision=True)
    assert "primera" in system.lower() and "imágenes" in system.lower()


def test_pair_schema_orders_attributes_before_decision():
    keys = list(pj.PAIR_SCHEMA["properties"])
    assert keys.index("atributos_a") < keys.index("comparacion") < keys.index("razonamiento") < keys.index("relacion")
    assert keys[-1] == "confianza"
    assert pj.PAIR_SCHEMA["properties"]["relacion"]["enum"] == list(pj.RELATIONS)


# --------------------------------------------------------------------------- #
# judge_pair (sin caché)
# --------------------------------------------------------------------------- #
def test_judge_pair_parses_verdict():
    llm = FakeLLM(pair_answer("VARIANT", 0.8))
    v = pj.judge_pair(lv(1), lv(2), model="gemma3:4b", llm=llm, use_cache=False)
    assert v.relation == "VARIANT" and v.same_product is True
    assert v.confidence == pytest.approx(0.8)
    assert v.model == "gemma3:4b" and v.mode == "text"
    assert v.json_ok and v.error is None
    assert v.attributes_a["variantes"] == "rojo"
    assert v.conflicts == ["color"]
    assert v.latency_s >= 0
    assert llm.calls[0]["think"] is False
    assert llm.calls[0]["schema"] == pj.PAIR_SCHEMA
    assert llm.calls[0]["temperature"] == 0


@pytest.mark.parametrize(
    "relation,same",
    [("SAME", True), ("VARIANT", True), ("DIFFERENT_MODEL", False), ("DIFFERENT", False), ("UNSURE", False)],
)
def test_same_product_derived_from_relation(relation, same):
    v = pj.judge_pair(lv(1), lv(2), llm=FakeLLM(pair_answer(relation, 0.9)), use_cache=False)
    assert v.same_product is same


def test_judge_pair_canonical_order_and_reorientation():
    llm = FakeLLM(pair_answer("SAME", 0.9))
    a, b = lv(20, "Termo B"), lv(10, "Termo A")
    v = pj.judge_pair(a, b, llm=llm, use_cache=False)
    prompt = llm.calls[0]["prompt"]
    assert prompt.index("Termo A") < prompt.index("Termo B")  # el pid menor va primero
    # el modelo vio (10, 20): su atributos_a (rojo) corresponde a b del llamador
    assert v.attributes_b["variantes"] == "rojo"
    assert v.attributes_a["variantes"] == "azul"
    assert (v.pid_a, v.pid_b) == (20, 10)


def test_extra_text_around_json_is_parsed():
    raw = "Claro, aquí va el análisis:\n" + json.dumps(pair_answer("SAME", 0.7)) + "\nEspero que sirva."
    v = pj.judge_pair(lv(1), lv(2), llm=FakeLLM(raw), use_cache=False)
    assert v.relation == "SAME" and v.json_ok


def test_garbage_output_is_unsure():
    v = pj.judge_pair(lv(1), lv(2), llm=FakeLLM("no sé"), use_cache=False)
    assert v.relation == "UNSURE" and v.same_product is False
    assert v.confidence == 0.0
    assert not v.json_ok and v.error


def test_missing_relation_is_unsure():
    ans = pair_answer()
    del ans["relacion"]
    v = pj.judge_pair(lv(1), lv(2), llm=FakeLLM(ans), use_cache=False)
    assert v.relation == "UNSURE" and not v.json_ok


def test_unknown_relation_value_is_unsure():
    v = pj.judge_pair(lv(1), lv(2), llm=FakeLLM(pair_answer("QUIZAS", 0.9)), use_cache=False)
    assert v.relation == "UNSURE" and not v.json_ok


@pytest.mark.parametrize(
    "value,expected",
    [("VARIANTE", "VARIANT"), ("mismo", "SAME"), ("Otro modelo", "DIFFERENT_MODEL"),
     ("diferente", "DIFFERENT"), ("incierto", "UNSURE"), ("different-model", "DIFFERENT_MODEL")],
)
def test_relation_synonyms(value, expected):
    assert pj.normalize_relation(value) == expected


@pytest.mark.parametrize(
    "value,expected",
    [(0.8, 0.8), ("0.65", 0.65), ("85%", 0.85), (85, 0.85), (-1, 0.0), (None, None), ("alta", None)],
)
def test_confidence_parsing(value, expected):
    got = pj.parse_confidence(value)
    assert (got is None and expected is None) or got == pytest.approx(expected)


def test_missing_confidence_defaults_to_half_and_unsure_is_capped():
    ans = pair_answer("SAME")
    del ans["confianza"]
    v = pj.judge_pair(lv(1), lv(2), llm=FakeLLM(ans), use_cache=False)
    assert v.confidence == 0.5 and v.relation == "SAME"
    v = pj.judge_pair(lv(1), lv(2), llm=FakeLLM(pair_answer("UNSURE", 0.95)), use_cache=False)
    assert v.confidence == 0.5


def test_missing_attributes_are_tolerated():
    ans = {"relacion": "DIFFERENT", "confianza": 0.9}
    v = pj.judge_pair(lv(1), lv(2), llm=FakeLLM(ans), use_cache=False)
    assert v.relation == "DIFFERENT" and v.attributes_a == {} and v.json_ok


# --------------------------------------------------------------------------- #
# Regla de coherencia
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize(
    "comp,expected,why",
    [
        (comparacion(mismo_modelo="no"), "DIFFERENT_MODEL", "mismo_modelo"),
        (comparacion(misma_capacidad="no"), "DIFFERENT_MODEL", "misma_capacidad"),
        (comparacion(combo_vs_suelto="si"), "DIFFERENT_MODEL", "combo_vs_suelto"),
        (comparacion(mismo_tipo="no"), "DIFFERENT", "tipo"),
        (comparacion(misma_funcion="no"), "DIFFERENT", "función"),
    ],
)
def test_guard_downgrades_self_contradicting_same(comp, expected, why):
    ans = pair_answer("SAME", 0.95, comparacion=comp)
    v = pj.judge_pair(lv(1), lv(2), llm=FakeLLM(ans), use_cache=False)
    assert v.relation == expected and v.same_product is False
    assert v.relation_raw == "SAME"
    assert why in v.guard
    assert v.confidence == pytest.approx(pj.GUARD_MAX_CONFIDENCE)
    assert v.json_ok


def test_guard_keeps_consistent_and_never_upgrades():
    v = pj.judge_pair(lv(1), lv(2), llm=FakeLLM(pair_answer("VARIANT", 0.9)), use_cache=False)
    assert v.relation == "VARIANT" and v.guard is None and v.relation_raw == "VARIANT"
    v = pj.judge_pair(lv(1), lv(2), llm=FakeLLM(pair_answer("DIFFERENT", 0.9)), use_cache=False)
    assert v.relation == "DIFFERENT" and v.guard is None
    v = pj.judge_pair(lv(1), lv(2), llm=FakeLLM(pair_answer("SAME", 0.9, comparacion=comparacion(mismo_modelo="desconocido"))), use_cache=False)
    assert v.relation == "SAME"  # desconocido no es evidencia en contra


def test_guard_can_be_disabled(monkeypatch):
    monkeypatch.setattr(pj, "GUARD_ENABLED", False)
    ans = pair_answer("SAME", 0.95, comparacion=comparacion(mismo_modelo="no"))
    v = pj.judge_pair(lv(1), lv(2), llm=FakeLLM(ans), use_cache=False)
    assert v.relation == "SAME" and v.guard is None


def test_model_not_found_propagates():
    llm = FakeLLM(ollama_llm.OllamaModelNotFound("nope:1b"))
    with pytest.raises(ollama_llm.OllamaModelNotFound):
        pj.judge_pair(lv(1), lv(2), model="nope:1b", llm=llm, use_cache=False)


def test_invalid_mode_rejected():
    with pytest.raises(ValueError):
        pj.judge_pair(lv(1), lv(2), mode="audio", llm=FakeLLM(pair_answer()), use_cache=False)


# --------------------------------------------------------------------------- #
# Modo visión
# --------------------------------------------------------------------------- #
def test_vision_sends_both_images_in_canonical_order():
    llm = FakeLLM(pair_answer("SAME", 0.9))
    loaded = []

    def loader(url):
        loaded.append(url)
        return url.encode()

    v = pj.judge_pair(lv(9, image="https://x/9.jpg"), lv(3, image="https://x/3.jpg"),
                      mode="vision", model="qwen2.5vl:7b", llm=llm, image_loader=loader, use_cache=False)
    assert llm.calls[0]["images"] == [b"https://x/3.jpg", b"https://x/9.jpg"]
    assert v.mode == "vision" and v.relation == "SAME"


def test_vision_missing_image_is_unsure_without_llm_call():
    llm = FakeLLM(pair_answer("SAME", 0.9))

    def loader(url):
        raise pj.ImageUnavailable("404")

    v = pj.judge_pair(lv(1), lv(2), mode="vision", llm=llm, image_loader=loader, use_cache=False)
    assert v.relation == "UNSURE" and not v.json_ok and "imagen" in v.error
    assert llm.calls == []


def test_prepare_image_resizes_to_jpeg():
    img = Image.new("RGBA", (1000, 800), (255, 0, 0, 128))
    buf = io.BytesIO()
    img.save(buf, "PNG")
    out = pj.prepare_image(buf.getvalue(), max_side=512)
    im = Image.open(io.BytesIO(out))
    assert im.format == "JPEG" and max(im.size) == 512 and im.mode == "RGB"


def test_prepare_image_rejects_garbage():
    with pytest.raises(pj.ImageUnavailable):
        pj.prepare_image(b"not an image")


# --------------------------------------------------------------------------- #
# Caché (BD)
# --------------------------------------------------------------------------- #
@pytest.mark.django_db
def test_cache_roundtrip_and_ordering():
    llm = FakeLLM(pair_answer("VARIANT", 0.8))
    v1 = pj.judge_pair(lv(20), lv(10), model="gemma3:4b", llm=llm)
    assert not v1.cached
    row = PairJudgment.objects.get()
    assert (row.pid_a, row.pid_b) == (10, 20)
    assert row.relation == "VARIANT" and row.same_product and row.prompt_version == pj.PROMPT_VERSION
    assert row.mode == "text" and row.model == "gemma3:4b"
    assert row.evidence["conflictos"] == ["color"]

    v2 = pj.judge_pair(lv(10), lv(20), model="gemma3:4b", llm=llm)
    assert v2.cached and len(llm.calls) == 1
    assert v2.relation == "VARIANT" and v2.confidence == pytest.approx(0.8)
    assert v2.attributes_a["variantes"] == "rojo"  # orientación del llamador (10, 20)


@pytest.mark.django_db
def test_cache_preserves_guard_and_raw_relation():
    ans = pair_answer("SAME", 0.95, comparacion=comparacion(mismo_modelo="no"))
    llm = FakeLLM(ans)
    pj.judge_pair(lv(1), lv(2), llm=llm)
    v = pj.judge_pair(lv(1), lv(2), llm=llm)
    assert v.cached and len(llm.calls) == 1
    assert v.relation == "DIFFERENT_MODEL" and v.relation_raw == "SAME" and "mismo_modelo" in v.guard
    assert v.comparison["mismo_modelo"] == "no"


@pytest.mark.django_db
def test_cache_is_scoped_by_model_mode_and_version(monkeypatch):
    llm = FakeLLM(pair_answer("SAME", 0.9))
    pj.judge_pair(lv(1), lv(2), model="gemma3:4b", llm=llm)
    pj.judge_pair(lv(1), lv(2), model="qwen3:8b", llm=llm)
    pj.judge_pair(lv(1), lv(2), model="gemma3:4b", mode="vision", llm=llm, image_loader=lambda u: b"x")
    monkeypatch.setattr(pj, "PROMPT_VERSION", "pj-test")
    pj.judge_pair(lv(1), lv(2), model="gemma3:4b", llm=llm)
    assert len(llm.calls) == 4
    assert PairJudgment.objects.count() == 4


@pytest.mark.django_db
def test_failures_are_never_cached():
    pj.judge_pair(lv(1), lv(2), llm=FakeLLM("basura"))
    pj.judge_pair(lv(1), lv(2), mode="vision", llm=FakeLLM(pair_answer()),
                  image_loader=lambda u: (_ for _ in ()).throw(pj.ImageUnavailable("x")))
    assert PairJudgment.objects.count() == 0


@pytest.mark.django_db
def test_stale_cache_is_rejudged_when_listing_changes():
    llm = FakeLLM(pair_answer("SAME", 0.9), pair_answer("DIFFERENT_MODEL", 0.7))
    pj.judge_pair(lv(1), lv(2, "Termo 1 litro"), llm=llm)
    v = pj.judge_pair(lv(1), lv(2, "Termo 5 litros"), llm=llm)
    assert not v.cached and v.relation == "DIFFERENT_MODEL"
    assert PairJudgment.objects.count() == 1
    assert PairJudgment.objects.get().relation == "DIFFERENT_MODEL"


# --------------------------------------------------------------------------- #
# judge_listwise
# --------------------------------------------------------------------------- #
def list_answer(rel_by_n):
    return {
        "atributos_objetivo": attrs(),
        "candidatas": [
            {"n": n, "tipo": "termo", "marca_modelo": "", "capacidad": "1 L", "variantes": "",
             "es_combo": False, "coincidencias": "tipo", "diferencias": "", "relacion": rel, "confianza": 0.8}
            for n, rel in rel_by_n.items()
        ],
    }


def test_listwise_returns_verdicts_in_candidate_order():
    llm = FakeLLM(list_answer({1: "SAME", 2: "DIFFERENT", 3: "VARIANT"}))
    target = lv(100, "Termo objetivo")
    cands = [lv(5, "Cand uno"), lv(6, "Cand dos"), lv(7, "Cand tres")]
    out = pj.judge_listwise(target, cands, model="gemma3:4b", llm=llm, use_cache=False)
    assert [v.relation for v in out] == ["SAME", "DIFFERENT", "VARIANT"]
    assert [v.same_product for v in out] == [True, False, True]
    assert all(v.mode == "listwise" for v in out)
    assert [v.pid_b for v in out] == [5, 6, 7] and all(v.pid_a == 100 for v in out)
    prompt = llm.calls[0]["prompt"]
    assert prompt.index("Cand uno") < prompt.index("Cand dos") < prompt.index("Cand tres")
    assert len(llm.calls) == 1


def test_listwise_applies_guard():
    ans = list_answer({1: "SAME", 2: "SAME"})
    ans["candidatas"][1].update({"mismo_modelo": "no", "mismo_tipo": "si", "misma_capacidad": "si",
                                 "combo_vs_suelto": "no"})
    out = pj.judge_listwise(lv(100), [lv(5), lv(6)], llm=FakeLLM(ans), use_cache=False)
    assert out[0].relation == "SAME" and out[0].guard is None
    assert out[1].relation == "DIFFERENT_MODEL" and out[1].relation_raw == "SAME"


def test_listwise_missing_candidate_is_unsure():
    llm = FakeLLM(list_answer({1: "SAME"}))
    out = pj.judge_listwise(lv(100), [lv(5), lv(6)], llm=llm, use_cache=False)
    assert out[0].relation == "SAME"
    assert out[1].relation == "UNSURE" and not out[1].json_ok


def test_listwise_zero_based_numbering_is_not_shifted_onto_the_next_candidate():
    """H-121: n = 0..k-1 used to give candidate 1 the verdict of candidate 2 and so on."""
    llm = FakeLLM(list_answer({0: "SAME", 1: "DIFFERENT", 2: "VARIANT"}))
    out = pj.judge_listwise(lv(100), [lv(5), lv(6), lv(7)], llm=llm, use_cache=False)
    assert [v.relation for v in out] == ["SAME", "DIFFERENT", "VARIANT"]
    assert all(v.json_ok for v in out)


def test_listwise_duplicated_numbering_falls_back_to_position():
    ans = list_answer({1: "SAME", 2: "DIFFERENT", 3: "VARIANT"})
    for e in ans["candidatas"]:
        e["n"] = 1
    out = pj.judge_listwise(lv(100), [lv(5), lv(6), lv(7)], llm=FakeLLM(ans), use_cache=False)
    assert [v.relation for v in out] == ["SAME", "DIFFERENT", "VARIANT"]


def test_listwise_explicit_numbering_with_a_gap_keeps_the_gap():
    out = pj.judge_listwise(lv(100), [lv(5), lv(6), lv(7)], llm=FakeLLM(list_answer({1: "SAME", 3: "VARIANT"})),
                            use_cache=False)
    assert [v.relation for v in out] == ["SAME", "UNSURE", "VARIANT"]
    assert out[1].error == "falta_candidata"


def test_listwise_chunks_more_than_eight():
    llm = FakeLLM(list_answer({n: "DIFFERENT" for n in range(1, 9)}), list_answer({1: "SAME", 2: "SAME"}))
    cands = [lv(i) for i in range(1, 11)]
    out = pj.judge_listwise(lv(100), cands, llm=llm, use_cache=False)
    assert len(out) == 10 and len(llm.calls) == 2
    assert [v.relation for v in out[-2:]] == ["SAME", "SAME"]


def test_listwise_skips_target_and_duplicates():
    llm = FakeLLM(list_answer({1: "SAME"}))
    out = pj.judge_listwise(lv(100), [lv(100), lv(5), lv(5)], llm=llm, use_cache=False)
    assert len(out) == 1 and out[0].pid_b == 5


@pytest.mark.django_db
def test_listwise_uses_cache_per_pair():
    llm = FakeLLM(list_answer({1: "SAME", 2: "DIFFERENT"}), list_answer({1: "VARIANT"}))
    pj.judge_listwise(lv(100), [lv(5), lv(6)], llm=llm)
    out = pj.judge_listwise(lv(100), [lv(5), lv(6), lv(7)], llm=llm)
    assert len(llm.calls) == 2
    second = llm.calls[1]["prompt"]
    assert "CANDIDATA 1" in second and "CANDIDATA 2" not in second  # solo el no cacheado
    assert [v.cached for v in out] == [True, True, False]
    assert [v.relation for v in out] == ["SAME", "DIFFERENT", "VARIANT"]
    assert PairJudgment.objects.filter(mode="listwise").count() == 3


# --------------------------------------------------------------------------- #
# pj-v2: duda → UNSURE, conflicto concreto obligatorio, señales, regla ligera
# --------------------------------------------------------------------------- #
SIG = {"visual_cos": 0.97, "phash_min": 4, "title_jaccard": 0.5}


def v2_answer(relacion, conflicto="", confianza=0.8, **comp):
    ans = pair_answer(relacion, confianza, comparacion=comparacion(**comp))
    ans["comparacion"].pop("solo_variantes", None)
    ans["conflicto"] = conflicto
    return ans


def test_v2_prompt_has_signals_and_conflict_field():
    system, prompt = pj.build_pair_prompt_v2(lv(1), lv(2), SIG)
    assert "UNSURE" in system and "conflicto" in system
    assert "0.970" in prompt and "pHash" in prompt and "Jaccard" in prompt
    keys = list(pj.PAIR_SCHEMA_V2["properties"])
    assert keys.index("razonamiento") < keys.index("conflicto") < keys.index("relacion")
    assert "solo_variantes" not in pj.PAIR_SCHEMA_V2["properties"]["comparacion"]["properties"]


def test_v2_different_without_concrete_conflict_becomes_unsure():
    llm = FakeLLM(v2_answer("DIFFERENT_MODEL", "ninguno", 0.9))
    v = pj.judge_pair(lv(1), lv(2), llm=llm, use_cache=False, prompt_version="pj-v2", signals=SIG)
    assert v.relation == "UNSURE" and v.relation_raw == "DIFFERENT_MODEL"
    assert v.confidence <= 0.5 and "conflicto" in v.guard
    assert llm.calls[0]["schema"] == pj.PAIR_SCHEMA_V2


def test_v2_different_with_concrete_conflict_is_kept():
    v = pj.judge_pair(lv(1), lv(2), llm=FakeLLM(v2_answer("DIFFERENT_MODEL", "NF9246 vs NF5045")),
                      use_cache=False, prompt_version="pj-v2", signals=SIG)
    assert v.relation == "DIFFERENT_MODEL" and v.conflict == "NF9246 vs NF5045" and v.guard is None


def test_v2_light_guard_ignores_model_but_not_type():
    v = pj.judge_pair(lv(1), lv(2), llm=FakeLLM(v2_answer("SAME", mismo_modelo="no")),
                      use_cache=False, prompt_version="pj-v2", signals=SIG)
    assert v.relation == "SAME"
    v = pj.judge_pair(lv(1), lv(2), llm=FakeLLM(v2_answer("SAME", mismo_tipo="no")),
                      use_cache=False, prompt_version="pj-v2", signals=SIG)
    assert v.relation == "DIFFERENT"


def test_v2_computes_signals_when_missing(monkeypatch):
    calls = []
    monkeypatch.setattr(pj, "pair_signals", lambda a, b: calls.append((a.product_id, b.product_id)) or SIG)
    llm = FakeLLM(v2_answer("SAME"))
    v = pj.judge_pair(lv(9), lv(3), llm=llm, use_cache=False, prompt_version="pj-v2")
    assert calls == [(3, 9)] and v.signals == SIG and "0.970" in llm.calls[0]["prompt"]


def test_v1_remains_default_and_ignores_signals():
    llm = FakeLLM(pair_answer("SAME"))
    v = pj.judge_pair(lv(1), lv(2), llm=llm, use_cache=False)
    assert v.prompt_version == pj.PROMPT_VERSION and llm.calls[0]["schema"] == pj.PAIR_SCHEMA
    assert "SigLIP" not in llm.calls[0]["prompt"]


@pytest.mark.django_db
def test_v2_cache_is_separate_and_keeps_conflict_and_signals():
    llm = FakeLLM(pair_answer("SAME"), v2_answer("DIFFERENT_MODEL", "1 L vs 5 L"))
    pj.judge_pair(lv(1), lv(2), llm=llm, prompt_version="pj-v1")
    pj.judge_pair(lv(1), lv(2), llm=llm, prompt_version="pj-v2", signals=SIG)
    v = pj.judge_pair(lv(1), lv(2), llm=llm, prompt_version="pj-v2", signals=SIG)
    assert len(llm.calls) == 2 and v.cached
    assert v.relation == "DIFFERENT_MODEL" and v.conflict == "1 L vs 5 L" and v.signals["phash_min"] == 4
    assert PairJudgment.objects.filter(pid_a=1, pid_b=2).count() == 2


@pytest.mark.parametrize("value,ok", [("", False), ("ninguno", False), ("N/A", False), ("-", False),
                                      ("1 L vs 5 L", True), ("combo con reloj", True)])
def test_has_concrete_conflict(value, ok):
    assert pj.has_concrete_conflict(value) is ok


# --------------------------------------------------------------------------- #
# input_hash (H-193, D-171): dos ListingView + prompt_version + modo + modelo
# --------------------------------------------------------------------------- #
def test_judge_input_hash_is_order_free_and_covers_listings_version_mode_and_model():
    a, b = lv(1), lv(2, "Termo 1 litro")
    h = pj.judge_input_hash(a, b, "pj-v2", "text", "qwen3:8b")
    assert len(h) == 40 and h == pj.judge_input_hash(b, a, "pj-v2", "text", "qwen3:8b")
    assert h != pj.judge_input_hash(a, lv(2, "Termo 5 litros"), "pj-v2", "text", "qwen3:8b")
    assert h != pj.judge_input_hash(a, lv(2, "Termo 1 litro", price=31000), "pj-v2", "text", "qwen3:8b")
    assert h != pj.judge_input_hash(a, lv(2, "Termo 1 litro", image="https://x/otra.jpg"), "pj-v2", "text",
                                    "qwen3:8b")
    assert h != pj.judge_input_hash(a, b, "pj-v1", "text", "qwen3:8b")
    assert h != pj.judge_input_hash(a, b, "pj-v2", "vision", "qwen3:8b")
    assert h != pj.judge_input_hash(a, b, "pj-v2", "text", "gemma3:4b")


@pytest.mark.django_db
def test_cache_stores_the_input_hash_and_a_row_without_hash_is_rejudged_and_overwritten():
    llm = FakeLLM(pair_answer("SAME", 0.9), pair_answer("DIFFERENT_MODEL", 0.7))
    pj.judge_pair(lv(1), lv(2), model="qwen3:8b", llm=llm)
    row = PairJudgment.objects.get()
    assert row.input_hash == pj.judge_input_hash(lv(1), lv(2), pj.PROMPT_VERSION, "text", "qwen3:8b")
    first_created = row.created_at
    PairJudgment.objects.update(input_hash=None)  # procedencia desconocida (fila anterior a 0022)
    v = pj.judge_pair(lv(1), lv(2), model="qwen3:8b", llm=llm)
    assert not v.cached and v.relation == "DIFFERENT_MODEL" and len(llm.calls) == 2
    row = PairJudgment.objects.get()
    assert row.relation == "DIFFERENT_MODEL" and row.input_hash is not None
    assert row.created_at >= first_created  # un re-juicio es un juicio nuevo (H-139)


@pytest.mark.django_db
def test_listwise_cache_rejudges_a_candidate_whose_listing_changed():
    llm = FakeLLM(list_answer({1: "SAME", 2: "DIFFERENT"}), list_answer({1: "VARIANT"}))
    pj.judge_listwise(lv(100), [lv(5), lv(6)], llm=llm)
    out = pj.judge_listwise(lv(100), [lv(5), lv(6, "Termo de acero 2 litros")], llm=llm)
    assert [v.cached for v in out] == [True, False] and out[1].relation == "VARIANT"
    row = PairJudgment.objects.get(pid_a=6, pid_b=100)
    assert row.relation == "VARIANT"
    assert row.input_hash == pj.judge_input_hash(lv(100), lv(6, "Termo de acero 2 litros"), "pjl-v1", "listwise",
                                                 pj.DEFAULT_TEXT_MODEL)


def _mk_product(pid, title, supplier=None):
    from saturation_engine.models.warehouse import Supplier

    s, _ = Supplier.objects.get_or_create(supplier_id=supplier or pid)
    return Product.objects.create(product_id=pid, supplier=s, title=title, sale_price=Decimal(30000),
                                  url_image_s3=f"img/{pid}.jpg", listing_kind="PRODUCT")


def _legacy_row(a, b, *, mode="text", model="qwen3:8b", version="pj-v1", signals=None, relation="SAME"):
    """A pair_judgments row as written before 0022 (legacy hash of system + prompt + urls)."""
    va, vb = pj.listing_views([a, b])[a], pj.listing_views([a, b])[b]
    if mode == "listwise":
        h = pj._input_hash(pj.LISTWISE_SYSTEM, va.to_prompt(), vb.to_prompt())
    elif pj.is_v2(version):
        system, prompt = pj.build_pair_prompt_v2(va, vb, signals, vision=mode == "vision")
        h = pj._input_hash(system, prompt, va.image_url if mode == "vision" else "",
                           vb.image_url if mode == "vision" else "")
    else:
        system, prompt = pj.build_pair_prompt(va, vb, vision=mode == "vision")
        h = pj._input_hash(system, prompt, va.image_url if mode == "vision" else "",
                           vb.image_url if mode == "vision" else "")
    return PairJudgment.objects.create(
        pid_a=a, pid_b=b, mode=mode, model=model, prompt_version=version, same_product=True, confidence=0.9,
        relation=relation, evidence={"senales": signals or {}}, input_hash=h)


@pytest.mark.django_db
def test_backfill_rewrites_verified_legacy_hashes_and_nulls_changed_products():
    for pid, title in ((1, "Termo 1 litro"), (2, "Termo motivacional 1 litro"), (3, "Termo 2 litros"),
                       (4, "Lámpara luna"), (5, "Lámpara luna 3D")):
        _mk_product(pid, title)
    sig = {"visual_cos": 0.91, "phash_min": 6, "title_jaccard": 0.5}
    r_text = _legacy_row(1, 2)
    r_v2 = _legacy_row(1, 3, version="pj-v2", signals=sig)
    r_list = _legacy_row(4, 5, mode="listwise", model="qwen3:8b", version="pjl-v1")
    r_changed = _legacy_row(2, 3)
    r_unknown = PairJudgment.objects.create(pid_a=3, pid_b=4, mode="text", model="qwen3:8b", prompt_version="pj-v1",
                                            same_product=False, confidence=0.9, relation="DIFFERENT", input_hash="")
    Product.objects.filter(pk=3).update(title="Termo 3 litros")  # 3 cambió después de sus juicios

    dry = pj.backfill_input_hashes(dry_run=True)
    assert PairJudgment.objects.get(pk=r_text.pk).input_hash == r_text.input_hash  # dry run: nada escrito
    stats = pj.backfill_input_hashes()
    assert dry == stats
    assert stats["verified"] == 2 and stats["unverified"] == 3 and stats["updated"] == 5

    views = pj.listing_views([1, 2, 3, 4, 5])
    assert PairJudgment.objects.get(pk=r_text.pk).input_hash == pj.judge_input_hash(
        views[1], views[2], "pj-v1", "text", "qwen3:8b")
    assert PairJudgment.objects.get(pk=r_list.pk).input_hash == pj.judge_input_hash(
        views[4], views[5], "pjl-v1", "listwise", "qwen3:8b")
    # el producto 3 cambió: su veredicto queda sin hash y se volverá a juzgar
    assert PairJudgment.objects.get(pk=r_v2.pk).input_hash is None
    assert PairJudgment.objects.get(pk=r_changed.pk).input_hash is None
    assert PairJudgment.objects.get(pk=r_unknown.pk).input_hash is None
    again = pj.backfill_input_hashes()  # idempotente
    assert again["already_current"] == 2 and again["updated"] == 0


@pytest.mark.django_db
def test_backfill_verifies_pj_v2_with_the_stored_signals():
    _mk_product(1, "Termo 1 litro")
    _mk_product(3, "Termo 2 litros")
    r = _legacy_row(1, 3, version="pj-v2", signals={"visual_cos": 0.91, "phash_min": 6, "title_jaccard": 0.5})
    assert pj.backfill_input_hashes()["verified"] == 1
    assert PairJudgment.objects.get(pk=r.pk).input_hash is not None


@pytest.mark.django_db
def test_migration_0022_backfill_runs_with_the_historical_models():
    """The RunPython of 0022 passes the historical PairJudgment/Product models to the backfill."""
    import importlib

    from django.db import connection
    from django.db.migrations.executor import MigrationExecutor

    _mk_product(1, "Termo 1 litro")
    _mk_product(2, "Termo motivacional 1 litro")
    r = _legacy_row(1, 2)
    state = MigrationExecutor(connection).loader.project_state(("saturation_engine", "0022_hardening"))
    mig = importlib.import_module("saturation_engine.migrations.0022_hardening")
    mig.backfill_judge_hashes(state.apps, None)
    views = pj.listing_views([1, 2])
    assert PairJudgment.objects.get(pk=r.pk).input_hash == pj.judge_input_hash(
        views[1], views[2], "pj-v1", "text", "qwen3:8b")
