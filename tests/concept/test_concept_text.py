from saturation_engine.services.concept_text import (
    dedup_key,
    format_variations,
    product_categories,
    strip_html,
)


def test_dedup_key_folds_case_accents_punctuation_and_spaces():
    assert dedup_key("ENVIO PRIORITARIO") == dedup_key("envío  prioritario.")
    assert dedup_key("  Cepillo   Secador ONE-STEP!! ") == "cepillo secador one step"


def test_dedup_key_nfkc_and_keeps_digits():
    # NFKC turns full-width / compatibility chars into plain ones.
    assert dedup_key("ＰＥＬＵＣＨＥ ３０cm") == "peluche 30cm"
    assert dedup_key("Peluche 30cm") != dedup_key("Peluche 40cm")


def test_dedup_key_distinguishes_variant_words():
    # Colour/size stay in the key: grouping is conservative on purpose.
    assert dedup_key("JOGGER HOMBRE NEGRO S") != dedup_key("JOGGER HOMBRE NEGRO L")


def test_dedup_key_handles_empty():
    assert dedup_key(None) == ""
    assert dedup_key("   ") == ""


def test_strip_html_removes_tags_entities_and_collapses_space():
    html = "<p>Hola&nbsp;<b>mundo</b></p><br/>  <ul><li>uno</li><li>dos &amp; tres</li></ul>"
    assert strip_html(html) == "Hola mundo uno dos & tres"


def test_strip_html_drops_script_and_style():
    html = "<style>p{color:red}</style><script>alert(1)</script>texto"
    assert strip_html(html) == "texto"


def test_strip_html_none():
    assert strip_html(None) == ""


def test_product_categories_from_raw_data():
    raw = {"categories": [{"name": "Jugueteria"}, {"name": "Bebé"}, {"name": "Jugueteria"}, {}]}
    assert product_categories(raw) == ["Jugueteria", "Bebé"]
    assert product_categories(None) == []
    assert product_categories({"categories": "x"}) == []


def test_format_variations_summarises_attribute_axes():
    variations = [
        {"attribute_values": [{"attribute_name": "Color", "value": "Negro"}, {"attribute_name": "Talla", "value": "S"}]},
        {"attribute_values": [{"attribute_name": "Color", "value": "Azul"}, {"attribute_name": "Talla", "value": "S"}]},
        {"attribute_values": [{"attribute_name": "COLOR", "value": "negro"}]},
    ]
    assert format_variations(variations) == "Color: Negro, Azul; Talla: S"
    assert format_variations(None) == ""
    assert format_variations([]) == ""
