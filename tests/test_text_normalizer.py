"""Unit tests for saturation_engine.services.text_normalizer (pure, no DB).

Titles are real (or real-looking) Dropi titles taken from mse_dev; see
docs/hygiene.md for the rules they pin down.
"""

import pytest

from saturation_engine.services.text_normalizer import (
    extract_title_signals,
    normalize_title,
    strip_html,
    title_core,
)


# ─────────────────────────────── strip_html ────────────────────────────────


def test_strip_html_removes_tags_entities_and_collapses_whitespace():
    html = "<p>Hola&nbsp;mundo</p><p>Segunda    línea</p>"
    assert strip_html(html) == "Hola mundo Segunda línea"


def test_strip_html_drops_script_style_and_comments_entirely():
    html = (
        "<style>p{color:red}</style><!-- oculto --><p>Texto visible</p>"
        "<script type='text/javascript'>alert('x')</script>"
    )
    assert strip_html(html) == "Texto visible"


def test_strip_html_decodes_named_and_numeric_entities():
    assert strip_html("Pila &amp; cargador &lt;3 &#241;and&uacute;") == "Pila & cargador <3 ñandú"


def test_strip_html_block_tags_do_not_glue_words():
    assert strip_html("<ul><li>Uno</li><li>Dos</li></ul>Tres<br>Cuatro") == "Uno Dos Tres Cuatro"


def test_strip_html_keeps_inline_styles_text_only():
    html = (
        '<p><span style="color: rgba(0, 0, 0, 0.55);"><span style="background-color: '
        'rgb(255, 255, 255);">Descubre la Mini Plancha</span></span></p>'
    )
    assert strip_html(html) == "Descubre la Mini Plancha"


@pytest.mark.parametrize("value", [None, "", "   ", "<p></p>", "<p>&nbsp;</p>"])
def test_strip_html_empty_inputs_return_empty_string(value):
    assert strip_html(value) == ""


def test_strip_html_plain_text_is_only_whitespace_normalized():
    assert strip_html("  sin   html \n\t aquí ") == "sin html aquí"


def test_strip_html_handles_escaped_markup():
    assert strip_html("&lt;p&gt;Doble escapado&lt;/p&gt;") == "Doble escapado"


# ────────────────────────────── normalize_title ────────────────────────────


@pytest.mark.parametrize(
    "raw, expected",
    [
        ("Muñeco Baby Yoda Peluche Star Wars 30cm", "muñeco baby yoda peluche star wars 30cm"),
        ("JOGGER HOMBRE NEGRO S", "jogger hombre negro s"),
        ("PIZA PUERTA SET X8PCS", "piza puerta set x8pcs"),
        ("COMBO W26 PRO MAX SPECIAL  + AIRPODS", "combo w26 pro max special + airpods"),
        ("Peluche térmico de semillas para cólicos", "peluche térmico de semillas para cólicos"),
    ],
)
def test_normalize_title_basic_lowercase_and_spacing(raw, expected):
    assert normalize_title(raw) == expected


@pytest.mark.parametrize(
    "raw, expected",
    [
        ("DI Bolso Peluche Stitch Monedero", "bolso peluche stitch monedero"),
        ("VX Organizador de cocina WL2605", "organizador de cocina"),
        ("TE Combo Mini Teclado Y Mouse", "combo mini teclado y mouse"),
        ("Z Vida es Bella 75ml", "vida es bella 75ml"),
    ],
)
def test_normalize_title_removes_supplier_prefixes(raw, expected):
    assert normalize_title(raw) == expected


@pytest.mark.parametrize(
    "raw, expected",
    [
        # Uppercase word after the short token => it is a real word, not a prefix.
        ("TE VERDE GREEN TEA X 30 TISANAS", "te verde green tea x 30 tisanas"),
        ("LA POCION MASCARILLA BITE ME", "la pocion mascarilla bite me"),
        ("NAD + RESVERATROL COMBO", "nad + resveratrol combo"),
    ],
)
def test_normalize_title_keeps_short_leading_words_that_are_not_prefixes(raw, expected):
    assert normalize_title(raw) == expected


@pytest.mark.parametrize(
    "raw, expected",
    [
        ("Humidificador DY-BW840 Llama", "humidificador llama"),
        ("NOWR-8864M RELOJ WWOOR CRONOGRAFO METAL", "reloj wwoor cronografo metal"),
        ("Bermuda Stretch Ref: BC2454BA", "bermuda stretch"),
        ("REF 25177 FAJA PANTY AJUSTABLE", "faja panty ajustable"),
        ("ETN27L RELOJ CHAXIGO METALICO DAMA", "reloj chaxigo metalico dama"),
        ("BARRA LED BICOLOR (TB092-TB099)", "barra led bicolor"),
        ("POLICHADORA 1400W INDUST TOTAL UTP114180", "polichadora 1400w indust total"),
    ],
)
def test_normalize_title_removes_sku_like_codes(raw, expected):
    assert normalize_title(raw) == expected


@pytest.mark.parametrize(
    "raw, expected",
    [
        ("Reloj Smart Watch T500 Contesta Llamadas", "reloj smart watch t500 contesta llamadas"),
        ("AUDIFONOS BLUETOOTH M10", "audifonos bluetooth m10"),
        ("Smartwatch Movisun QN-30", "smartwatch movisun qn-30"),
        ("Intercomunicador Moto Q58 MAX", "intercomunicador moto q58 max"),
        ("Proyector 4K 1080p Wifi", "proyector 4k 1080p wifi"),
    ],
)
def test_normalize_title_keeps_short_model_names_and_specs(raw, expected):
    assert normalize_title(raw) == expected


def test_normalize_title_removes_the_listing_sku_when_it_is_code_like():
    assert normalize_title("A021 Hidro TurboAqua Duo 48V", sku="A021") == "hidro turboaqua duo 48v"
    assert normalize_title("Aspiradora Shed Pad ZK88Q1", sku="ZK88Q1") == "aspiradora shed pad"


def test_normalize_title_never_removes_a_word_like_sku():
    assert normalize_title("Shake con Colágeno Hidrolizado", sku="Shake") == "shake con colágeno hidrolizado"
    assert normalize_title("depilador laser 881 lpl", sku="881") == "depilador laser 881 lpl"


def test_normalize_title_strips_emojis_symbols_and_excess_punctuation():
    assert normalize_title("✨Construye magia WinniePooh y sus amigos") == "construye magia winniepooh y sus amigos"
    assert normalize_title("🔥🔥 ¡¡Oferta!! Audífonos F9... ") == "oferta audífonos f9"
    assert normalize_title("Bolsa de Cosméticos GlamBag®") == "bolsa de cosméticos glambag"
    assert normalize_title("Envío gratis incluido – Audífonos F9") == "envío gratis incluido audífonos f9"


def test_normalize_title_applies_nfkc():
    assert normalize_title("Ｒｅｌｏｊ Ｄｉｇｉｔａｌ") == "reloj digital"


def test_normalize_title_keeps_decimals_and_plus():
    assert normalize_title("Mango extensible hasta 2.6M") == "mango extensible hasta 2.6m"
    assert normalize_title("LE MALE + LE BEAU + ULTRAMALE PERFUMES") == "le male + le beau + ultramale perfumes"


@pytest.mark.parametrize("value", [None, "", "   ", "🔥🔥"])
def test_normalize_title_empty(value):
    assert normalize_title(value) == ""


# ─────────────────────────── extract_title_signals ─────────────────────────


def test_signals_set_with_pieces_quantity():
    s = extract_title_signals("PIZA PUERTA SET X8PCS")
    assert s["quantity"] == 8
    assert s["is_combo"] is True
    assert s["size_tokens"] == []
    assert s["color_tokens"] == []


def test_signals_combo_with_plus_between_products():
    s = extract_title_signals("COMBO W26 PRO MAX SPECIAL  + AIRPODS")
    assert s["is_combo"] is True
    assert s["quantity"] is None


def test_signals_plus_alone_marks_combo():
    assert extract_title_signals("Le Male + Le Beau Perfumes")["is_combo"] is True


def test_signals_clothing_size_and_colour():
    s = extract_title_signals("JOGGER HOMBRE NEGRO S")
    assert s["size_tokens"] == ["s"]
    assert s["color_tokens"] == ["negro"]
    assert s["variant_tokens"] == ["s", "negro"]
    assert s["quantity"] is None
    assert s["is_combo"] is False


def test_signals_size_with_talla_keyword_and_feminine_colour():
    s = extract_title_signals("Camiseta Oversize Talla XL Blanca")
    assert s["size_tokens"] == ["xl"]
    assert s["color_tokens"] == ["blanca"]


def test_signals_lowercase_single_letter_is_not_a_size():
    assert extract_title_signals("jogger hombre negro s")["size_tokens"] == []


def test_signals_measure_tokens():
    assert extract_title_signals("Muñeco Baby Yoda Peluche Star Wars 30cm")["size_tokens"] == ["30cm"]
    assert extract_title_signals("Termo 1 litro azul")["size_tokens"] == ["1 litro"]
    assert extract_title_signals("Crema hidratante 500ml")["size_tokens"] == ["500ml"]
    assert extract_title_signals("Cable USB tipo C 1m")["size_tokens"] == ["1m"]
    assert extract_title_signals("Organizador 30x45cm")["size_tokens"] == ["30x45cm"]


@pytest.mark.parametrize(
    "title, qty",
    [
        ("Medias deportivas x2", 2),
        ("Parches Kinoki x 30", 30),
        ("Pack de 4 toallas", 4),
        ("Medias deportivas 2 unidades", 2),
        ("Kit Maderoterapia 5 Piezas", 5),
        ("12 Rollos Papel Higienico", 12),
        ("Promo 2x1 Gorras", 2),
        ("Duo Labiales Mate", 2),
        ("X4 Almohadas Cervicales Altas", 4),
        ("Copitos De Bambú x200und", 200),
    ],
)
def test_signals_quantity(title, qty):
    assert extract_title_signals(title)["quantity"] == qty


@pytest.mark.parametrize(
    "title",
    [
        "Rasuradora 3 en 1 recargable",
        "Zapatero 4 niveles",
        "Rollo químico 76mm x30 mt",
        "Organizador 30x45cm",
        "Peluche térmico de semillas para cólicos",
    ],
)
def test_signals_no_false_quantity(title):
    assert extract_title_signals(title)["quantity"] is None


def test_signals_combo_keywords():
    assert extract_title_signals("Pack de 4 toallas")["is_combo"] is True
    assert extract_title_signals("Kit Maderoterapia 5 Piezas")["is_combo"] is True
    assert extract_title_signals("Juego de mesa ajedrez")["is_combo"] is False
    assert extract_title_signals("Medias deportivas 2 unidades")["is_combo"] is False


def test_signals_ambiguous_colour_words_need_context():
    assert extract_title_signals("Set Destapador para Vino")["color_tokens"] == []
    assert extract_title_signals("Crema hidratante 500ml")["color_tokens"] == []
    assert extract_title_signals("Aceite Esencial Lavanda 30ml")["color_tokens"] == []
    assert extract_title_signals("PIN TERMINAL USB ANDROID COLOR NARANJA")["color_tokens"] == ["naranja"]


def test_signals_multiword_and_inflected_colours():
    assert extract_title_signals("Chaqueta Azul Marino Hombre")["color_tokens"] == ["azul marino"]
    assert extract_title_signals("Reloj Dorado Hombre")["color_tokens"] == ["dorado"]
    assert extract_title_signals("Tenis Blancos Y Negros")["color_tokens"] == ["blancos", "negros"]


def test_signals_plain_product_has_no_variants():
    s = extract_title_signals("Peluche térmico de semillas para cólicos")
    assert s == {
        "quantity": None,
        "is_combo": False,
        "size_tokens": [],
        "color_tokens": [],
        "variant_tokens": [],
    }


# ──────────────────────────────── title_core ───────────────────────────────


@pytest.mark.parametrize(
    "raw, expected",
    [
        ("Muñeco Baby Yoda Peluche Star Wars 30cm", "muneco baby yoda peluche star wars"),
        ("JOGGER HOMBRE NEGRO S", "jogger hombre"),
        ("DI Bolso Peluche Stitch Monedero", "bolso peluche stitch monedero"),
        ("PIZA PUERTA SET X8PCS", "piza puerta set"),
        ("COMBO W26 PRO MAX SPECIAL  + AIRPODS", "combo w26 pro max special + airpods"),
        ("Peluche térmico de semillas para cólicos", "peluche termico de semillas para colicos"),
        ("Termo de 1 litro azul", "termo"),
        ("Camiseta Oversize Talla XL Blanca", "camiseta oversize"),
        ("Pack de 4 toallas", "pack toallas"),
        ("12 Rollos Papel Higienico", "rollos papel higienico"),
    ],
)
def test_title_core(raw, expected):
    assert title_core(raw) == expected


def test_title_core_collapses_variants_of_the_same_product():
    assert title_core("Jogger Hombre Negro S") == title_core("JOGGER HOMBRE GRIS XL") == "jogger hombre"


def test_title_core_folds_accents_so_spelling_variants_match():
    assert title_core("Audífonos F9") == title_core("AUDIFONOS F9 ") == "audifonos f9"
    assert title_core("Envío prioritario") == title_core("ENVIO PRIORITARIO")


def test_title_core_uses_sku_hint():
    assert title_core("A021 Hidro TurboAqua Duo 48V", sku="A021") == "hidro turboaqua duo 48v"


def test_title_core_empty():
    assert title_core(None) == ""


def test_measure_with_x_prefix_is_not_a_code():
    # regression: "x125ml" was dropped as an SKU-like token
    s = extract_title_signals("BODY SPLASH X125ML X14UND")
    assert s["quantity"] == 14
    assert normalize_title("BODY SPLASH X125ML X14UND") == "body splash x125ml x14und"


def test_title_core_keeps_colour_words_used_as_nouns():
    # regression: the bare word "colores" was deleted even with no colour after it
    assert title_core("Libro para colorear con colores") == "libro para colorear con colores"


@pytest.mark.parametrize(
    "raw, expected",
    [
        ("COMBOX2 Crema Facial", "combo x2 crema facial"),
        ("SETx4 Ollas Antiadherentes", "set x4 ollas antiadherentes"),
        ("1PERFUME + 1 CREMA", "1 perfume + 1 crema"),
        ("4life Transfer factor Plus", "4 life transfer factor plus"),
        ("CoQ10 Ubiquinol 100mg", "coq10 ubiquinol 100mg"),
        ("Vigor360 Gotas", "vigor360 gotas"),
    ],
)
def test_normalize_title_splits_glued_quantities_and_keeps_glued_words(raw, expected):
    assert normalize_title(raw) == expected


def test_signals_quantity_from_glued_bundle_token():
    assert extract_title_signals("COMBOX2 Crema Facial")["quantity"] == 2
    assert extract_title_signals("SETx4 Ollas Antiadherentes")["quantity"] == 4


@pytest.mark.parametrize(
    "raw, expected",
    [
        ("T500 Reloj Inteligente", "t500 reloj inteligente"),
        ("A003 Advantage Dama Extra Suave", "advantage dama extra suave"),
        ("K4544 SKINNY AZULOSO CLASICO", "skinny azuloso clasico"),
    ],
)
def test_normalize_title_leading_codes(raw, expected):
    assert normalize_title(raw) == expected


@pytest.mark.parametrize(
    "raw, expected",
    [("REF 3050", "ref 3050"), ("Ref. 999", "ref 999"), ("REFERENCIA J3050NEGRO", "referencia j3050negro")],
)
def test_normalize_title_reference_only_title_is_kept(raw, expected):
    # a title made only of a reference must not become empty
    assert normalize_title(raw) == expected


@pytest.mark.parametrize(
    "raw, expected",
    [("combo 18", "combo 18"), ("COMBO 3", "combo 3"), ("Kit x2", "kit x2"), ("SET X 12", "set x 12")],
)
def test_title_core_never_reduces_to_a_bare_bundle_word(raw, expected):
    # "combo 2" and "combo 18" are different listings, not one product "combo"
    assert title_core(raw) == expected
