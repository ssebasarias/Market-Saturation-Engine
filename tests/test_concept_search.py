"""Competencia por concepto ``concepto-v1`` (D-518 (1), D-535, D-540…D-544): normalización de palabras, índice de
búsqueda con variantes, reglas de sustantivo + gancho, conteo de identidades, términos del LLM y escritura de las
columnas ``concept_*``.

Las pruebas puras usan un catálogo pequeño hecho a mano; la de BD monta un build mínimo.
"""

from __future__ import annotations

from decimal import Decimal

import numpy as np
import pytest
from django.core.management import CommandError, call_command

from saturation_engine.services.winners_v2 import concept_search as cs


# ── words ────────────────────────────────────────────────────────────────────
def test_stem_merges_spelling_gender_and_plural_variants():
    s = lambda w: cs.stem(cs.fold(w))  # noqa: E731
    assert s("hydroxyapatite") == s("hidroxiapatita") == s("Hidroxyapatite")
    assert s("térmicas") == s("térmico") == s("TERMICA")
    assert s("brassier") == s("brasier")
    assert s("reafirmantes") == s("reafirmante")
    assert s("hair") != s("air")  # the h is kept (English words)
    assert s("coxis") == s("coxis")
    assert cs.fold("Cojín ÑANDÚ") == "cojin ñandu"


def test_main_segment_drops_combo_words_gifts_and_second_products():
    assert cs.main_segment("Irrigador Oral Kit Boquillas Gratis") == "irrigador oral"
    assert cs.main_segment("SHAMPOO EN BARRA X2 + 1 ACEITE ROSEMARY") == "shampoo en barra x2"
    assert cs.main_segment("combo 3 lady g force + estuche original") == "lady g force"
    assert cs.main_segment("maleta 114 mas tenis force one") == "maleta 114"
    assert cs.main_segment("COMBO KE-MA (CAPSULAS + DRENADOR)") == "capsulas"  # «ke-ma» has no content word
    assert cs.main_segment("x2 + 3") == "+ 3"  # nothing to keep: the folded title without the leading «x2»


def test_content_words_skip_noise_codes_and_colours():
    assert cs.content_words("MEDIAS TERMICAS Dropi cup 220GR negro x2") == ["medias", "termicas"]
    assert cs.content_words("Brasier reafirmante sin varillas") == ["brasier", "reafirmante", "varillas"]


def test_fuzzy_limit_and_prefix_split():
    assert (cs.fuzzy_limit(7), cs.fuzzy_limit(11), cs.fuzzy_limit(15)) == (1, 2, 3)
    assert cs.split_prefix("nanohidroxiapatit") == "hidroxiapatit"
    assert cs.split_prefix("nanohidroxiapatit", {"otra": 1}) is None
    assert cs.split_prefix("nanos") is None
    assert cs.edit_distance("hidroxapatit", "hidroxiapatit") == 1
    assert cs.edit_distance("abcdef", "uvwxyz", limit=2) == 3


def test_levels_follow_hero_v1_buckets():
    assert [cs.level_of(n) for n in (1, 3, 4, 6, 7, 12, 13, 143)] == [
        "low", "low", "mid", "mid", "high", "high", "saturated", "saturated"]
    assert cs.level_of(None) is None
    assert cs.LEVEL_WEIGHT == {"low": 1.0, "mid": 0.6, "high": 0.3, "saturated": 0.0}


# ── a small catalogue ────────────────────────────────────────────────────────
CATALOGUE = [  # identity, title
    (1, "Brasier reafirmante sin varillas"), (2, "Bra Reafirmante sin Varilla"), (3, "Brassier reafirmante"),
    (4, "Brasier sin varilla encaje"), (5, "Brasier push up"), (6, "Brasier deportivo"), (7, "Brasier encaje"),
    (8, "Crema reafirmante corporal"), (9, "Gel reafirmante abdomen"),
    (10, "Irrigador oral recargable"), (11, "Irrigador bucal portatil"), (12, "IRRIGADOR DENTAL"),
    (13, "Irrigador oral viajero"), (14, "Boquillas para irrigador x4"), (10, "Irrigador oral + cepillo"),
    (15, "Crema dental nano hidroxiapatita"), (16, "CEELIKE Nano-Hydroxyapatite 120ml"),
    (17, "Crema dental Hidroxyapatite"), (18, "HIDROXIAPATITA AZUL 7.5%"), (19, "crema dental nanohydroaptatite"),
    (20, "Crema dental blanqueadora"), (21, "Crema dental carbon"), (22, "Crema dental menta"),
    (23, "Crema hidratante facial"), (24, "Crema corporal karite"), (25, "Crema de manos"),
    (26, "Chao canas shampoo"), (27, "CHAO CANAS 5 EN 1"), (28, "Chao canas romero"), (29, "Adidas Guo Chao"),
    (30, "Entrenador de cintura"), (31, "Entrenador de pelota"), (32, "Entrenador canino"),
    (33, "Vitarox Entrenador 5-en-1"),
    (34, "Mammoth"),
    (35, "Cojin coxis ortopedico"), (36, "Almohada de coxis"), (37, "Cojin decorativo"), (38, "Cojin para silla"),
    (39, "Funda para cojin coxis"), (40, "Ceelike NanoHydroxyapatite"), (41, "Nanohidroxiapatita pasta"),
    (42, "Maquina depiladora doble"),
]
# fillers: each noun needs identities of its own so that the shares look like the real catalogue
CATALOGUE += [(100 + i, "Brasier basico") for i in range(12)]
CATALOGUE += [(120 + i, "Irrigador oral" if i < 5 else "Irrigador dental") for i in range(10)]
CATALOGUE += [(140 + i, "Crema dental") for i in range(8)]
CATALOGUE += [(160 + i, "Cojin sala") for i in range(10)]
CATALOGUE += [(180 + i, "Crema reafirmante") for i in range(10)]  # «reafirmante» alone is mostly creams
CATALOGUE += [(300 + i, "Taza ceramica") for i in range(150)]  # the rest of the catalogue (for the lift of a word)


@pytest.fixture(scope="module")
def idx():
    return cs.SearchIndex.build(list(range(1000, 1000 + len(CATALOGUE))), [i for i, _ in CATALOGUE],
                                [t for _, t in CATALOGUE])


def _titles(idx, rows):
    return {idx.titles[r] for r in rows}


def test_index_matches_synonyms_and_spelling_variants(idx):
    rows = idx.rows_query([cs.synonym_group(("brasier",)), [("reafirmant",)]])
    assert _titles(idx, rows) == {"Brasier reafirmante sin varillas", "Bra Reafirmante sin Varilla",
                                  "Brassier reafirmante"}
    hy = idx.rows_stem("hidroxiapatit")  # compounds, English spelling, «hidroxyapatite»
    assert {"CEELIKE Nano-Hydroxyapatite 120ml", "Crema dental Hidroxyapatite", "HIDROXIAPATITA AZUL 7.5%",
            "Crema dental nano hidroxiapatita", "Ceelike NanoHydroxyapatite"} <= _titles(idx, hy)
    assert "crema dental nanohydroaptatite" not in _titles(idx, hy)  # 3 edits away: only through the cluster
    assert idx.n_identities(idx.rows_group(cs.synonym_group(("cojin",)))) == 15  # cojín + almohada


def test_index_corrects_long_typos_and_completes_truncations(idx):
    assert idx.correct(cs.stem("nanohydroaptatite")) == cs.stem("nanohidroxiapatita")
    assert idx.correct("bitarox") == "bitarox"  # short words are left alone (a brand, not a typo)
    assert idx.complete("irrigad") == cs.stem("irrigador")  # truncated word
    assert idx.complete("irrigador") is None  # a common word is not completed


def test_first_content_word_skips_generic_heads(idx):
    first = idx.first_content()
    inv = idx._inverse()
    by_title = {idx.titles[r]: (inv[h] if h >= 0 else None) for r, h in enumerate(first)}
    assert by_title["Boquillas para irrigador x4"] == cs.stem("boquillas")
    assert by_title["Maquina depiladora doble"] == cs.stem("depiladora")
    assert by_title["HIDROXIAPATITA AZUL 7.5%"] == cs.stem("hidroxiapatita")


def _concept(idx, title):
    return cs.derive_concept([title], idx)


def test_noun_and_hook(idx):
    c = _concept(idx, "Brasier Reafirmante sin Varilla")
    assert c.kind == "noun+hook" and c.noun == "brasier" and c.hook == "reafirmante"
    assert c.queries[:2] == ["brasier reafirmante", "bra reafirmante"]
    assert cs.count_concept(c, idx).suppliers == 3  # creams «reafirmante» and plain bras do not count


def test_implied_attribute_keeps_the_noun_alone(idx):
    c = _concept(idx, "Irrigador Oral Kit Boquillas Gratis")
    # «oral»: 7 of the 15 irrigator identities write it (47 %): implied, not a hook; not a name either (< 50 %)
    assert c.kind == "noun" and c.noun == "irrigador" and "collocation" not in c.notes
    n = cs.count_concept(c, idx)
    assert n.suppliers == 14 and n.dropped_head == 1  # «boquillas para irrigador» is an accessory
    assert n.suppliers_lexical == 15


def test_rare_hook_is_also_searched_alone(idx):
    own = [r for r, t in enumerate(idx.titles) if t == "crema dental nanohydroaptatite"]
    c = cs.derive_concept(["crema dental nanohydroaptatite"], idx)
    # the typo is corrected to the compound and the compound split: the hook is «hidroxiapatita»
    assert c.kind == "noun+hook" and c.notes["hook_alone"] and c.hook == "hidroxiapatita"
    n = cs.count_concept(c, idx, own)
    # 15, 17 (noun + hook), 16, 18, 40, 41 (hook alone: brand first or no noun), 19 (own, typo)
    assert n.suppliers == 7


def test_collocation_named_and_name_kinds(idx):
    c = _concept(idx, "CHAO CANAS HOME NATURAL")
    assert c.noun == "chao canas" and "collocation" in c.notes
    assert cs.count_concept(c, idx).suppliers == 3  # «Adidas Guo Chao» is out
    v = _concept(idx, "Vitarox Entrenador 5-en-1")
    assert v.kind == "noun"  # «entrenador» (4 identities) is not a broad noun: the noun alone
    v2 = cs.derive_concept(["Vitarox Entrenador 5-en-1"], idx, {**cs.CONCEPT_V1, "broad_noun": 3})
    assert v2.kind == "named" and v2.hook == "vitarox" and cs.count_concept(v2, idx).suppliers == 1
    m = _concept(idx, "MAMMOTH")
    assert m.kind == "name" and cs.concept_level_for(1, m) is None
    assert cs.concept_level_for(8, m) == "high"  # a narrow search that still finds 8 is a lower bound
    assert cs.concept_level_for(2, c) == "low" and cs.concept_level_for(20, c) == "saturated"


def test_count_includes_the_clusters_own_listings(idx):
    c = _concept(idx, "Cojin espuma full coxis")
    assert c.hook == "coxis" and c.notes["hook_alone"]
    own = [r for r, t in enumerate(idx.titles) if t == "Mammoth"]  # any own row counts, even without the words
    n = cs.count_concept(c, idx, own)
    assert n.own_suppliers == 1 and n.suppliers == 3  # 35, 36 (almohada) + own; the «funda» is an accessory


def test_unique_combination_is_undetermined_and_generic_words_are_not_hooks(idx):
    extra = [(50, "Tapete corcho yoga"), (51, "Corcho para vino"), (52, "Corcho natural lamina"),
             (53, "Zapatillas comodas dama"), (54, "Zapatillas comodas"), (55, "Zapatillas running"),
             (56, "Zapatillas urbanas"), (57, "Zapatillas blancas"), (58, "Zapatillas deportivas"),
             (59, "Zapatillas lona"), (60, "Zapatillas plataforma"), (61, "Alcoholimetro digital"),
             (62, "Digital reloj"), (63, "Digital balanza"), (64, "Digital termometro")]
    cat = CATALOGUE + extra
    big = cs.SearchIndex.build(list(range(5000, 5000 + len(cat))), [i for i, _ in cat], [t for _, t in cat])
    c = cs.derive_concept(["Cojin corcho"], big)
    # «corcho» is a real word (3 identities) that nobody else sells with «cojín»: unique, or a design detail
    assert c.kind == "noun+unique" and c.hook == "corcho" and cs.concept_level_for(1, c) is None
    z = cs.derive_concept(["Nuevas zapatillas dama comodas 2026"], big)
    assert z.kind == "noun" and z.hook is None  # «cómodas» is a generic word: the concept is the noun
    a = cs.derive_concept(["Alcoholimetro digital sin contacto"], big)
    assert a.noun != "digital"  # a generic word never makes the noun
    # «sport» is written with every kind of product: with «zapatillas» it is rarer than anywhere (lift < 0.5)
    sport = [(400 + i, f"{n} sport") for i, n in enumerate(["Gorra", "Botella", "Maleta", "Toalla", "Reloj", "Gafas",
                                                             "Medias", "Camiseta", "Short", "Guantes"] * 6)]
    sport += [(600 + i, "Zapatillas urbanas") for i in range(20)]
    big2 = cs.SearchIndex.build(list(range(9000, 9000 + len(cat) + len(sport) + 2)),
                                [i for i, _ in cat + sport] + [70, 71],
                                [t for _, t in cat + sport] + ["Zapatillas sport", "Zapatillas sport dama"])
    zs = cs.derive_concept(["Zapatillas sport"], big2)
    lift = {x["use"]: x["lift"] for x in zs.notes["attrs"]}
    assert lift["sport"] < cs.CONCEPT_V1["hook_min_lift"] and zs.kind == "noun"


def test_semantic_recall_adds_near_identical_titles_without_the_hook(idx):
    n = len(idx.pids)
    mat = np.zeros((n, 1024), dtype=np.float16)
    ok = np.zeros(n, dtype=bool)
    rows = {t: r for r, t in enumerate(idx.titles)}
    own = rows["Brasier reafirmante sin varillas"]
    near = rows["Brasier sin varilla encaje"]  # no «reafirmante», but the same product for bge
    far = rows["Brasier deportivo"]
    for r, v in ((own, (1.0, 0.0)), (near, (0.95, 0.312)), (far, (0.5, 0.866))):
        mat[r, 0], mat[r, 1] = v
        ok[r] = True
    vec = cs.TitleVectors(mat=mat, ok=ok)
    c = cs.derive_concept(["Brasier reafirmante sin varillas"], idx)
    base = cs.count_concept(c, idx, [own])
    sem = cs.count_concept(c, idx, [own], vectors=vec, tau_sem=0.85)
    assert sem.semantic_added == 1 and sem.suppliers == base.suppliers + 1
    assert cs.count_concept(c, idx, [own], vectors=vec, tau_sem=0.99).semantic_added == 0
    m = cs.derive_concept(["Irrigador oral"], idx)
    assert cs.count_concept(m, idx, vectors=vec, tau_sem=0.5).semantic_added == 0  # noun-only: nothing to add


def test_concept_from_llm_terms(idx):
    terms = {"producto": "pasta dental con hidroxiapatita", "sustantivo": "pasta dental",
             "sinonimos": ["crema dental"], "gancho": "hidroxiapatita", "variantes_gancho": ["hydroxyapatite"],
             "marca": "Ceelike", "nombre_conocido": False}
    c = cs.concept_from_terms(terms, idx, ["crema dental nanohydroaptatite"])
    assert c.method == "llm" and c.kind == "noun+hook" and c.queries[0] == "pasta dental hidroxiapatita"
    assert cs.count_concept(c, idx).suppliers == 6  # 15, 17 + hook alone 16, 18, 40, 41 (19: 3 edits away)
    empty = cs.concept_from_terms({"sustantivo": ""}, idx, ["Brasier Reafirmante sin Varilla"])
    assert empty.method == "rules" and empty.notes.get("llm_fallback")
    assert "pasta dental" in cs.llm_prompt(["x"]) and cs.LLM_SCHEMA["required"][1] == "sustantivo"


# ── DB: the command writes only concept_* ────────────────────────────────────
BUILD = "concepto-test"


@pytest.fixture
def concept_build(db):
    from saturation_engine.models import ClusterMembershipV2, ClusterV2, Product, WinnerV2
    from saturation_engine.models.warehouse import Supplier

    for s in range(1, 25):
        Supplier.objects.create(supplier_id=s)
    rows = [  # pid, supplier, title
        (301, 1, "Cojin coxis ortopedico"), (302, 2, "Almohada de coxis viscoelastica"), (303, 3, "Cojin coxis"),
        (304, 4, "Cojin decorativo sala"), (305, 5, "Cojin para silla oficina"), (306, 6, "Funda para cojin coxis"),
        (307, 7, "Cojin coxis gel"),  # inactive: not in today's catalogue
        (308, 8, "Mammoth crema"), (309, 9, "Cojin lumbar"), (310, 10, "Cojin cuello"), (311, 11, "Cojin viaje"),
        (312, 12, "Almohada cervical"), (313, 13, "Cojin gamer"), (314, 14, "Cojin mascota"),
    ] + [(315 + i, 15 + i, "Cojin sala") for i in range(10)]
    clusters = {}
    for pid, sup, title in rows:
        p = Product.objects.create(product_id=pid, supplier_id=sup, title=title, title_core=title.lower(),
                                   is_active=pid != 307, listing_kind="PRODUCT", hygiene_version="h1",
                                   sale_price=Decimal(50000), suggested_price=Decimal(90000), raw_data={})
        c = ClusterV2.objects.create(level=ClusterV2.LEVEL_PRODUCT, canonical_title=title.lower(),
                                     representative_product=p, n_listings=1, n_suppliers=1, build_version=BUILD)
        ClusterMembershipV2.objects.create(product=p, cluster=c, level=ClusterV2.LEVEL_PRODUCT,
                                           join_method="SINGLETON", build_version=BUILD)
        clusters[pid] = c
    for pid in (301, 304, 308):
        WinnerV2.objects.create(cluster=clusters[pid], n_suppliers=1, build_version=BUILD, sat_view_m=1,
                                gate_passed=True, explorer_version="sat-v1")
    WinnerV2.objects.create(cluster=clusters[305], n_suppliers=1, build_version=BUILD)  # in no view
    return clusters


def test_command_writes_only_concept_columns(concept_build, tmp_path):
    from saturation_engine.models import WinnerV2

    out = tmp_path / "r.json"
    call_command("score_concept_competition", "--build", BUILD, "--dry-run", "--identity-version", "none",
                 "--json-out", str(out))
    assert out.exists()
    assert not WinnerV2.objects.filter(build_version=BUILD).exclude(concept_version=None).exists()
    call_command("score_concept_competition", "--build", BUILD, "--identity-version", "none")
    w = {x.cluster.representative_product_id: x for x in WinnerV2.objects.filter(build_version=BUILD)}
    k = w[301]
    # cojín coxis: own (1) + 302 (almohada, 2) + 303 (3); the «funda» is an accessory, 307 is inactive
    assert (k.concept_suppliers, k.concept_level, k.concept_version) == (3, "low", cs.CONCEPT_VERSION)
    assert k.concept_queries[0] == "cojin coxis"
    bd = k.concept_breakdown
    assert bd["kind"] == "noun+hook" and bd["hook"] == "coxis" and bd["dropped_accessories"] == 1
    assert bd["clusters"] == 3 and {e["product_id"] for e in bd["examples"]} == {302, 303}
    assert all(e["title"] for e in bd["examples"])
    assert w[308].concept_level is None and w[308].concept_suppliers == 1  # a name: undetermined
    assert w[305].concept_version is None  # not in a view
    assert w[301].sat_view_m == 1 and w[301].explorer_version == "sat-v1"  # untouched
    call_command("score_concept_competition", "--build", BUILD, "--clear")
    assert not WinnerV2.objects.filter(build_version=BUILD).exclude(concept_version=None).exists()


def test_command_uses_llm_terms_and_errors(concept_build, tmp_path):
    import json

    from saturation_engine.models import WinnerV2

    terms = tmp_path / "t.json"
    terms.write_text(json.dumps({str(concept_build[308].cluster_id): {
        "producto": "crema de agrandamiento", "sustantivo": "crema", "sinonimos": [], "gancho": "",
        "variantes_gancho": [], "marca": "Mammoth", "nombre_conocido": True}}), encoding="utf-8")
    call_command("score_concept_competition", "--build", BUILD, "--identity-version", "none", "--llm-terms", str(terms))
    w = WinnerV2.objects.get(cluster=concept_build[308])
    assert w.concept_breakdown["method"] == "llm" and w.concept_level == "low" and w.concept_queries[0] == "crema"
    with pytest.raises(CommandError):
        call_command("score_concept_competition", "--build", "no-such-build")
