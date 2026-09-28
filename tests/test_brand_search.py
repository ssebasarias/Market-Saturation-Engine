"""Competencia por marca o nombre propio ``marca-v1`` (D-524, D-560…D-564; agente-marca) y la guarda «uso distinto»
de ``concepto-v1.1``.

Casos fijos del dueño (orquestador, 28 sep): ninguno de estos puede subir de nivel por marca ni quedar enterrado por
concepto — la bolsa o el peluche térmico para cólicos (también con Stitch), la faja para piernas hinchadas Vitality,
DermaMag (spray de magnesio), el vaso snack dúo y el filtro silencioso para acuario —; y Truly, Rainbow Light,
Ultrapods y G-Shock sí deben subir. Las pruebas puras usan un catálogo pequeño con vectores de título sintéticos (un
eje por producto: mismo eje = mismo producto); las de BD montan un build mínimo.
"""

from __future__ import annotations

from decimal import Decimal

import numpy as np
import pytest
from django.core.management import CommandError, call_command

from saturation_engine.services.winners_v2 import brand_search as bs
from saturation_engine.services.winners_v2 import concept_search as cs

SPANISH = """
aceite crema y base cuadrado deportivo reloj suplemento bolsa agua termica de para colicos peluche grande azul faja
piernas hinchadas vitalidad natural magnesio vaso perro mascotas filtro electrico silencioso acuario aireador lampara
inflable juguete kit corporal amortiguador audifonos inalambricos calma inducido roto martillo
""".split()
LEX = bs.Lexicon.of(SPANISH)
CFG = {**bs.BRAND_V1, "noun_min_first": 1}  # the catalogue is tiny: one listing opening a title is a noun

CATALOGUE = [  # pid, identity, title, product axis (same axis = same product for the title vectors)
    (1, 1, "TRULY ACEITE Y CREMA PRIV", 1), (2, 2, "Aceite Truly after shave", 1), (3, 3, "Crema Truly unicorn", 1),
    (4, 4, "TRULY X 2", 1), (5, 5, "Kit Truly", 1), (6, 6, "Truly aceite corporal", 1),
    (7, 7, "Base Truly matte", 1),  # another product type of the brand: the type guard drops it
    (8, 8, "Serum Truly glow", 2),  # not coherent with the candidate
    (10, 10, "SUPLEMENTO RAINBOW LIGHT 90caps.", 3), (11, 11, "RAINBOW LIGHT MEN X 3", 3),
    (12, 12, "Rainbow Light Women 90 caps", 3), (13, 13, "Rainbow Light Mens One", 3), (14, 14, "Slime rainbow", 4),
    (20, 20, "G-SHOCK CUADRADO DEPORTIVO", 5), (21, 21, "RELOJ G-SHOCK GA-2300", 5), (22, 22, "CASIO G SHOCK G01", 5),
    (23, 23, "Reloj GShock R4", 5), (24, 24, "Amortiguador shock dual", 6),
    (30, 30, "AUDIFONOD BLUETOOTH ULTRAPODS PRO", 7), (31, 31, "Audifonos Ultrapods Pro", 7),
    (32, 32, "AUDIFONOS INALAMBRICOS ULTRAPODS", 7), (33, 33, "Ultrapods Max", 7),
    # the owner's fixed cases
    (40, 40, "Bolsa Agua Térmica Para Colicos Peluche", 8),
    (41, 41, "BOLSA TERMICA DE COLICOS PELUCHE STITCH", 9), (42, 42, "Peluche Stitch grande", 9),
    (43, 43, "Peluche Stitch 30cm", 9), (44, 44, "Stitch peluche azul", 9),
    (50, 50, "Faja para Piernas hinchadas Vitality", 10), (51, 51, "Natural Vitality Calm", 11),
    (52, 52, "Max Calm Natural Vitality", 11), (53, 53, "Vitality faja piernas", 10),
    (60, 60, "DermaMag Magnesium Spray", 12), (61, 61, "Magnesium oil spray", 12), (62, 62, "Spray de magnesio", 12),
    (70, 70, "VASO SNACK DUO A2406-512", 13), (71, 71, "SNACK DUO MASCOTAS", 13), (72, 72, "Vaso snack perro", 13),
    (80, 80, "Filtro Eléctrico Silencioso para Acuario", 14), (81, 81, "Aireador para acuario", 14),
    (82, 82, "Lampara acuario", 14),
    # a character name on different products: the watches are coherent by title but another product type
    (90, 90, "Hello Kitty inflable juguete", 15), (91, 91, "Reloj Hello Kitty", 15), (92, 92, "Reloj Hello Kitty dama", 15),
    (93, 93, "Reloj Hello Kitty acero", 15), (94, 94, "Juguete Hello Kitty", 15),
]


def _vec(axis: int, k: int) -> np.ndarray:
    v = np.zeros(64, dtype=np.float32)
    v[axis] = 1.0
    v[32 + k % 32] = 0.3  # a little of the listing's own
    return v / np.linalg.norm(v)


@pytest.fixture(scope="module")
def cat():
    pids = [p for p, *_ in CATALOGUE]
    ids = [i for _, i, *_ in CATALOGUE]
    titles = [t for *_, t, _ in CATALOGUE]
    keys = set()
    for t in titles:
        keys |= {c.key for c in bs.phrase_candidates(t, LEX, CFG)}
    c = bs.BrandCatalog.build(pids, ids, titles, keys, CFG["max_span"])
    c.set_vectors(np.arange(len(pids)), np.stack([_vec(a, k) for k, (*_, a) in enumerate(CATALOGUE)]))
    return c


def _assess(cat, pid):
    row = [p for p, *_ in CATALOGUE].index(pid)
    v = cat.vector(row).astype(np.float32)
    return bs.assess([cat.titles[row]], [row], cat, LEX, v, CFG)


# ── words ────────────────────────────────────────────────────────────────────
def test_keys_are_tolerant_to_hyphens_spaces_and_accents():
    assert "gshock" in bs.title_keys("RELOJ G-SHOCK GA-2300")
    assert "gshock" in bs.title_keys("CASIO G SHOCK G01")
    assert "gshock" in bs.title_keys("Reloj GShock R4")
    assert "lovebombed" in bs.title_keys("Feromona Love Bombed 100 ML")
    assert [u.surface for u in bs.units("Afeitadora Eléctrica Portátil Mini-shave")][-1] == "mini-shave"
    assert [u.key for u in bs.units("SACHET KE-MA")] == ["sachet", "kema"]
    assert bs.tokens("A-b c")[1] == ("b", True) and bs.tokens("A-b c")[2] == ("c", False)


def test_word_classes_keep_names_and_drop_use_function_codes_and_spanish():
    wc = lambda w: bs.word_class(w, LEX, CFG)  # noqa: E731
    assert wc("truly") == wc("ultrapods") == wc("ceelike") == "name"
    assert wc("snack") == wc("spray") == wc("leggins") == wc("biotina") == "generic"  # the owner's «snack»
    assert wc("colicos") == wc("acuario") == "use" or wc("acuario") == "es"
    assert wc("acuario") in ("use", "es") and wc("piernas") == "es" and wc("termica") == "generic"
    assert wc("a2406") == "code" and wc("nad") == "short" and wc("priv") == "noise"
    assert wc("vitality") == "es" and wc("magnesium") == "es" and wc("collagen") == "name"  # cognates need Spanish
    assert bs.Lexicon.of(["colageno"]).is_spanish("collagen")
    assert LEX.is_spanish("armable") and LEX.is_spanish("reafirmante")  # Spanish endings the dictionary lacks
    assert bs.Lexicon.of(["vitaminico", "martillo", "roto"]).is_spanish("multivitaminico")  # prefix + word
    assert bs.Lexicon.of(["martillo", "roto"]).is_spanish("rotomartillo")  # word + word
    assert not bs.Lexicon.of(["ultra", "arte"]).is_spanish("ultrapods")


def test_no_name_in_the_owners_protected_titles():
    for title in ("Bolsa Agua Térmica Para Colicos Peluche", "Faja para Piernas hinchadas Vitality",
                  "VASO SNACK DUO A2406-512", "Filtro Eléctrico Silencioso para Acuario"):
        assert bs.phrase_candidates(title, LEX, CFG) == [], title
    assert [c.display for c in bs.phrase_candidates("DermaMag Magnesium Spray", LEX, CFG)] == ["dermamag",
                                                                                               "dermamag magnesium"]


def test_candidates_of_brand_titles_and_parts():
    disp = lambda t: {c.display for c in bs.phrase_candidates(t, LEX, CFG)}  # noqa: E731
    assert "truly" in disp("TRULY ACEITE Y CREMA PRIV")
    assert {"rainbow", "rainbow light"} <= disp("SUPLEMENTO RAINBOW LIGHT 90caps.")
    assert "g-shock" in disp("G-SHOCK CUADRADO DEPORTIVO")
    assert "love bombed" in disp("Feromona Love Bombed 100 ML")
    # a spare part: the brand after «para» is the brand of the target device
    assert disp("Inducido Para Rotomartillo Bosch Gbh 2-2") == set()


def test_use_words_and_type_nouns(cat):
    assert cs.use_words("Faja para Piernas hinchadas Vitality") == ["piernas", "hinchadas"]
    assert cs.use_words("BOLSA TERMICA DE COLICOS PELUCHE STITCH") == ["colicos", "peluche"]
    assert cs.use_words("Mata cucarachas 5 gramos") == ["cucarachas"]
    assert [u for u in cs.use_words("CHAO CANAS HOME NATURAL") if bs.is_use_word(u, LEX, CFG)] == ["canas"]
    assert not bs.is_use_word("perfect", LEX, CFG) and bs.is_use_word("peluche", LEX, CFG)
    assert cs.use_words("Filtro Eléctrico Silencioso para Acuario") == ["acuario"]
    assert cs.use_words("Blusa para mujer talla m") == []  # who it is for, not what for
    assert cs.use_words("Shampoo anticaspa") == ["anticaspa"]
    assert cat.is_type_noun("reloj", LEX, CFG) and cat.is_type_noun("aceite", LEX, CFG)
    assert not cat.is_type_noun("cuadrado", LEX, CFG) and not cat.is_type_noun("suplemento", LEX, CFG)


# ── counting ─────────────────────────────────────────────────────────────────
@pytest.mark.parametrize("pid,phrase,at_least", [
    (1, "truly", 5), (10, "rainbow light", 3), (20, "g-shock", 3), (30, "ultrapods", 3)])
def test_the_owners_brands_rise(cat, pid, phrase, at_least):
    r = _assess(cat, pid)
    assert r.phrase == phrase and r.suppliers >= at_least
    assert bs.level_floor(r.suppliers, CFG) in ("media", "alta")


def test_truly_counts_coherent_listings_of_its_type_only(cat):
    r = _assess(cat, 1)
    assert r.suppliers == 6  # own + aceite, crema, «x 2», kit, aceite corporal
    assert r.lexical_suppliers == 8 and r.coherent_suppliers == 7  # the serum is not coherent; the base is another type
    assert r.typed_suppliers == 6 and not r.type_blocked
    assert {e["product_id"] for e in r.examples} <= {2, 3, 4, 5, 6}


def test_gshock_takes_the_dominant_type_of_its_matches(cat):
    r = _assess(cat, 20)
    assert r.suppliers == 4 and r.product_types  # watches: reloj (and its synonyms)


@pytest.mark.parametrize("pid", [40, 41, 50, 60, 70, 80])
def test_the_owners_protected_cases_never_rise(cat, pid):
    r = _assess(cat, pid)
    assert r is None or r.suppliers <= 2, (pid, r and r.phrase, r and r.suppliers)
    assert bs.level_floor(r.suppliers if r else None, CFG) is None


def test_stitch_toys_do_not_compete_with_a_stitch_colic_pack(cat):
    r = _assess(cat, 41)
    assert r.phrase == "stitch" and r.use_needed == ["colicos", "peluche"]
    assert r.suppliers == 1 and r.coherent_suppliers == 4 and r.typed_suppliers == 4 and r.use_blocked


def test_a_character_on_another_product_type_does_not_count(cat):
    r = _assess(cat, 90)
    assert r.coherent_suppliers == 5 and r.suppliers == 2 and r.type_blocked  # the watches are another product


def test_level_floor_buckets():
    assert [bs.level_floor(n) for n in (None, 1, 2, 3, 4, 5, 40)] == [None, None, None, "media", "media", "alta",
                                                                       "alta"]


# ── concepto-v1.1: «bolsa» ≠ «bolso», vetoes and the «uso distinto» guard ────
def test_bolsa_is_not_bolso_and_vetoes_drop_synonyms():
    assert cs.stem("bolsa") == cs.stem("bolsas") == "bolsa" != cs.stem("bolso")
    assert cs.stem("medio") != cs.stem("medias") and cs.stem("medias") == cs.stem("media")
    assert len(cs.synonym_group(("bols",))) > 1  # bolso keeps cartera/handbag
    assert cs.synonym_group(("bolsa",)) == (("bolsa",),)
    reloj = cs._alt("reloj")
    assert len(cs.synonym_group(reloj)) > 1 and cs.synonym_group(reloj, {cs.stem("pared")}) == (reloj,)


def test_use_guard_marks_a_crowded_concept_sold_for_another_use():
    # the concept «bolsa agua» counts hot-water bags of 7 identities, but only the hero sells one for colics
    cat_ = [(1, "Bolsa agua termica para colicos peluche")] + [(10 + i, "Bolsa agua termica gel") for i in range(6)]
    cat_ += [(40 + i, f"Taza {i}") for i in range(30)] + [(80 + i, "Bolso cuero dama") for i in range(8)]
    idx = cs.SearchIndex.build(list(range(len(cat_))), [i for i, _ in cat_], [t for _, t in cat_])
    concept = cs.derive_concept([cat_[0][1]], idx)
    cnt = cs.count_concept(concept, idx, [0])
    g = cs.use_guard([cat_[0][1]], concept, cnt, [0], idx)
    assert "bols" not in concept.stems()  # «bolsa», never the cartera/bolso group (the 8 leather handbags)
    assert cnt.suppliers == 7 and g["use_needed"][0] == "colicos"
    assert g["use_mismatch"] and g["use_suppliers"] == 1
    # the same concept for a product without a use phrase: no guard
    g2 = cs.use_guard(["Bolsa agua termica gel"], concept, cnt, [1], idx)
    assert g2["use_needed"] == [] and not g2["use_mismatch"]
    # a member's title lends its use when the canonical and representative titles have none (2147882, «… Colic»)
    g3 = cs.use_guard(["bolsa de agua con diseño", "Bolsa agua termica gel", "Peluche bolsa agua caliente Colic"],
                      concept, cnt, [0], idx)
    assert g3["use_needed"] == ["colic"] and g3["use_mismatch"]


def test_member_titles_lend_their_use_to_the_brand_count(cat):
    row = [p for p, *_ in CATALOGUE].index(44)  # «Stitch peluche azul»: the name without its use …
    v = cat.vector(row).astype(np.float32)
    plain = bs.assess([cat.titles[row]], [row], cat, LEX, v, CFG)
    lent = bs.assess([cat.titles[row], "stitch peluche", "BOLSA TERMICA DE COLICOS PELUCHE STITCH"], [row], cat, LEX, v,
                     CFG)
    assert plain.suppliers >= 3 and plain.use_needed == []
    assert lent.use_needed == ["colicos", "peluche"] and lent.suppliers <= 2  # … a member says it is for colics


# ── DB: the command writes only brand_* ──────────────────────────────────────
BUILD = "marca-test"


def _dbvec(axis: int, k: int) -> list[float]:
    v = np.zeros(1024, dtype=np.float32)
    v[axis] = 1.0
    v[512 + k] = 0.3
    return (v / np.linalg.norm(v)).tolist()


@pytest.fixture
def brand_build(db):
    from saturation_engine.models import ClusterMembershipV2, ClusterV2, Product, ProductTitleEmbedding, WinnerV2
    from saturation_engine.models.warehouse import Supplier

    rows = [  # pid, supplier, title, axis
        (401, 1, "TRULY ACEITE Y CREMA PRIV", 1), (402, 2, "Aceite Truly after shave", 1),
        (403, 3, "Crema Truly unicorn", 1), (404, 4, "TRULY X 2", 1), (405, 5, "Kit Truly", 1),
        (406, 6, "Truly aceite corporal", 1), (407, 7, "Truly aceite", 1),  # 407 inactive: not in today's catalogue
        (410, 8, "BOLSA TERMICA DE COLICOS PELUCHE STITCH", 2), (411, 9, "Peluche Stitch grande", 2),
        (412, 10, "Peluche Stitch 30cm", 2), (413, 11, "Stitch peluche azul", 2),
        (420, 12, "Vaso snack duo", 3),
    ]
    for s in range(1, 13):
        Supplier.objects.create(supplier_id=s)
    clusters = {}
    for k, (pid, sup, title, axis) in enumerate(rows):
        p = Product.objects.create(product_id=pid, supplier_id=sup, title=title, title_core=title.lower(),
                                   is_active=pid != 407, listing_kind="PRODUCT", hygiene_version="h1",
                                   sale_price=Decimal(50000), suggested_price=Decimal(90000), raw_data={})
        ProductTitleEmbedding.objects.create(product=p, emb_minilm=[0.1] * 384, emb_bge=_dbvec(axis, k),
                                             text_used=title)
        c = ClusterV2.objects.create(level=ClusterV2.LEVEL_PRODUCT, canonical_title=title.lower(),
                                     representative_product=p, n_listings=1, n_suppliers=1, build_version=BUILD)
        ClusterMembershipV2.objects.create(product=p, cluster=c, level=ClusterV2.LEVEL_PRODUCT,
                                           join_method="SINGLETON", build_version=BUILD)
        clusters[pid] = c
    for pid in (401, 410, 420):
        WinnerV2.objects.create(cluster=clusters[pid], n_suppliers=1, build_version=BUILD, sat_view_m=1,
                                gate_passed=True, explorer_version="sat-v1")
    WinnerV2.objects.create(cluster=clusters[402], n_suppliers=1, build_version=BUILD, gate_passed=False)
    return clusters


def test_command_writes_only_brand_columns_and_is_idempotent(brand_build, tmp_path):
    from saturation_engine.models import WinnerV2

    out = tmp_path / "r.json"
    call_command("score_brand_competition", "--build", BUILD, "--dry-run", "--identity-version", "none",
                 "--json-out", str(out))
    assert out.exists()
    assert not WinnerV2.objects.filter(build_version=BUILD).exclude(brand_version=None).exists()
    call_command("score_brand_competition", "--build", BUILD, "--identity-version", "none")
    w = {x.cluster.representative_product_id: x for x in WinnerV2.objects.filter(build_version=BUILD)}
    t = w[401]
    assert (t.brand_phrase, t.brand_version) == ("truly", bs.BRAND_VERSION)
    assert t.brand_suppliers == 6  # 407 is inactive
    assert t.brand_breakdown["examples"] and all(e["title"] for e in t.brand_breakdown["examples"])
    s = w[410]
    assert s.brand_suppliers == 1 and s.brand_breakdown["use_blocked"]
    assert s.brand_breakdown["use_needed"] == ["colicos", "peluche"]
    assert w[420].brand_version == bs.BRAND_VERSION and w[420].brand_phrase is None  # no name: measured, no phrase
    assert w[402].brand_version is None  # gate failed: out of the default scope
    assert w[401].sat_view_m == 1 and w[401].explorer_version == "sat-v1"  # untouched
    before = {x.pk: (x.brand_phrase, x.brand_suppliers, x.brand_listings) for x in WinnerV2.objects.all()}
    call_command("score_brand_competition", "--build", BUILD, "--identity-version", "none")
    assert before == {x.pk: (x.brand_phrase, x.brand_suppliers, x.brand_listings) for x in WinnerV2.objects.all()}
    call_command("score_brand_competition", "--build", BUILD, "--clear")
    assert not WinnerV2.objects.filter(build_version=BUILD).exclude(brand_version=None).exists()
    with pytest.raises(CommandError):
        call_command("score_brand_competition", "--build", "no-such-build")
