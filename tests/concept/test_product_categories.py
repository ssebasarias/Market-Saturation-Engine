"""Pure-function tests for ``services/product_categories.py`` (D-472 (b), H-515…H-519).

No DB access: ``primary_category`` takes ``frequency`` / ``neighbor_mode`` as plain arguments so
the 5 rules (docstring of the module) can be exercised with fixed data, including the real
examples found while studying ``raw_data['categories']`` (docs/evidencia/2026-09-28-categorias.md).
"""

from saturation_engine.services.product_categories import (
    CANONICAL_CATEGORY_MAP,
    SMALL_N_THRESHOLD,
    canonical_display,
    canonical_name,
    distinct_categories,
    fold_category,
    primary_category,
    title_keyword_category,
)

# ── fold_category / canonical_name ─────────────────────────────────────────────────────────────


def test_fold_category_merges_case_and_accent_variants():
    assert fold_category("MODA") == fold_category("moda") == fold_category("Moda")
    assert fold_category("Vehículos") == fold_category("Vehiculos") == fold_category("VEHÍCULOS")


def test_fold_category_collapses_whitespace_and_handles_empty():
    assert fold_category("  Ropa   Deportiva ") == fold_category("Ropa Deportiva")
    assert fold_category("") == ""
    assert fold_category(None) == ""  # type: ignore[arg-type]


def test_canonical_name_uses_curated_table_for_known_categories():
    # All three raw spellings collapse to the one canonical display name.
    assert canonical_name("MODA") == canonical_name("moda") == canonical_name("Moda") == "Moda"
    assert canonical_name("Vehiculos") == "Vehículos"  # accent restored from the curated table


def test_canonical_name_fixes_the_all_caps_filler_categories():
    # These are only ever seen upper-case in the raw data (H-516); shown title-cased in the UI.
    assert canonical_name("FERRETERIA Y CACHARRO") == "Ferretería y Cacharro"
    assert canonical_name("SALUD Y BIENESTAR") == "Salud y Bienestar"
    assert canonical_name("IMPORTADOS") == "Importados"


def test_canonical_name_strips_the_comma_that_would_break_the_multi_select_filter():
    # ``?categoria=a,b`` is comma-separated (views.v2.common.split_param); a category name with a
    # literal comma would silently split into two. "Bolsos, Morrales" (n=2) is the only offender.
    assert "," not in canonical_name("Bolsos, Morrales")


def test_canonical_display_falls_back_gracefully_for_an_unknown_category():
    # A brand-new Dropi category not in CANONICAL_CATEGORY_MAP still gets a sane display name.
    assert fold_category("NUEVA CATEGORIA XYZ") not in CANONICAL_CATEGORY_MAP
    assert canonical_display("NUEVA CATEGORIA XYZ") == "Nueva Categoria Xyz"
    assert canonical_display("Ya Estaba Bien") == "Ya Estaba Bien"


def test_canonical_display_keeps_minor_words_lowercase_except_first():
    assert canonical_display("BELLEZA Y CUIDADO PERSONAL") == "Belleza y Cuidado Personal"


def test_canonical_category_map_has_no_commas_in_any_display_name():
    # Every display value must be safe for the comma-separated ?categoria= filter (split_param).
    for display in CANONICAL_CATEGORY_MAP.values():
        assert "," not in display, display


def test_canonical_name_is_idempotent():
    # Feeding an already-canonical name back through canonical_name() must not change it — important
    # because the rollup command re-reads products.category_primary (already canonical) as input.
    for display in set(CANONICAL_CATEGORY_MAP.values()):
        assert canonical_name(display) == display


# ── distinct_categories ─────────────────────────────────────────────────────────────────────────


def test_distinct_categories_dedupes_by_folded_key_and_keeps_order():
    raw = {"categories": [{"name": "Moda"}, {"name": "moda"}, {"name": "Ropa Deportiva"}]}
    assert distinct_categories(raw) == ["Moda", "Ropa Deportiva"]


def test_distinct_categories_empty_for_missing_or_empty_list():
    assert distinct_categories({}) == []
    assert distinct_categories({"categories": []}) == []
    assert distinct_categories(None) == []  # type: ignore[arg-type]


# ── title_keyword_category ──────────────────────────────────────────────────────────────────────


def test_title_keyword_category_matches_full_multi_word_category():
    cats = ["Ropa Deportiva", "Moda"]
    assert title_keyword_category(cats, "Buzo Ropa Deportiva Hombre") == "Ropa Deportiva"


def test_title_keyword_category_none_when_no_category_name_is_in_the_title():
    cats = ["Tecnologia", "Deportes"]
    assert title_keyword_category(cats, "Diadema con Bluetooth P39") is None


def test_title_keyword_category_none_on_ambiguous_tie():
    # Both single-word categories appear in the title with the same word count: no clear winner.
    cats = ["Hogar", "Cocina"]
    assert title_keyword_category(cats, "Set Hogar y Cocina X10") is None


def test_title_keyword_category_none_without_a_title():
    assert title_keyword_category(["Hogar"], None) is None
    assert title_keyword_category(["Hogar"], "") is None


# ── primary_category: the 5 rules ───────────────────────────────────────────────────────────────


def test_primary_category_no_categories_is_none():
    assert primary_category([]) is None


def test_primary_category_single_category_is_trivial():
    assert primary_category(["Mascotas"]) == "Mascotas"


def test_primary_category_title_match_wins_over_frequency():
    # "Ropa Deportiva" is far more common than "Vaporizadores" in the catalog, but the title names
    # the rarer one explicitly -> the keyword match must win (rule 3 before rule 4).
    freq = {"ropa deportiva": 12361, "vaporizadores": 2094}
    cats = ["Ropa Deportiva", "Vaporizadores"]
    assert primary_category(cats, title="Vaporizador Portátil Recargable", frequency=freq) == "Vaporizadores"


def test_primary_category_small_n_picks_the_rarer_category_by_frequency():
    # Real example (product_id 1476576, "Cámara Gps 2k Auto/camioneta Con Panta"): no keyword hit,
    # 2 categories -> the globally rarer one ("Vehículos") is treated as the more specific pick.
    freq = {"tecnologia": 33962, "vehiculos": 11342}
    cats = ["Tecnologia", "Vehículos"]
    assert primary_category(cats, title="Cámara Gps 2k Auto/camioneta Con Panta", frequency=freq) == "Vehículos"


def test_primary_category_small_n_without_frequency_falls_back_to_first_listed():
    assert primary_category(["Hogar", "Cocina"], title=None, frequency=None) == "Hogar"


def test_primary_category_small_n_tie_break_is_deterministic():
    freq = {"a": 5, "b": 5}
    assert primary_category(["A", "B"], frequency=freq) == "A"  # stable: first of the tied pair


def test_primary_category_filler_without_title_hint_needs_neighbor_mode():
    # Real filler example (product_id 1492643, 29 categories: "select-all" spam, H-516).
    cats = [
        "Bisutería", "Ropa Deportiva", "Vaporizadores", "Mascotas", "Moda", "Tecnologia", "Cocina",
        "Belleza", "Salud", "Hogar", "Natural Home", "Deportes", "Mad", "Sex Shop", "Bebé", "Aseo",
        "Bienestar", "Camping", "Pesca", "Defensa personal", "Otro", "Vehículos", "Jugueteria",
        "Piñateria", "Herramientas", "Navidad", "Halloween", "Libros", "Papelería",
    ]
    freq = {fold_category(c): 10_000 for c in cats}  # frequency must NOT be used for this regime
    assert primary_category(cats, title="Z Orientica Velvet Gold Caja", frequency=freq) is None
    assert (
        primary_category(cats, title="Z Orientica Velvet Gold Caja", frequency=freq, neighbor_mode="Bisutería")
        == "Bisutería"
    )


def test_primary_category_filler_with_title_hint_ignores_the_noisy_frequency_guess():
    cats = [f"Cat{i}" for i in range(SMALL_N_THRESHOLD + 3)] + ["Ropa Deportiva"]
    freq = {fold_category(c): 1 for c in cats}
    freq[fold_category("Ropa Deportiva")] = 999_999  # would "win" on frequency if that were used
    assert primary_category(cats, title="Buzo Ropa Deportiva", frequency=freq) == "Ropa Deportiva"


def test_primary_category_above_threshold_without_title_hint_needs_neighbor_not_frequency():
    # Real example (product_id 1951394, "SET HERRAMIENTAS INFANTIL Y811-2", 4 categories = above
    # SMALL_N_THRESHOLD): no category name is literally in the title, so this is NOT the rarest-of-N
    # regime (rule 4) — it needs the supplier/cluster mode (rule 5), same as a full filler list.
    # Before SMALL_N_THRESHOLD was tuned to 3, this used to pick "Piñateria" (rarest of the 4) for a
    # children's *toy* tool set — the fix documented here (H-517): no rarity guess above the
    # threshold, only a title match or a neighbor vote.
    freq = {"tecnologia": 33962, "bebe": 6225, "jugueteria": 14249, "pinateria": 2946}
    cats = ["Tecnologia", "Bebé", "Jugueteria", "Piñateria"]
    assert primary_category(cats, title="Set Herramientas Infantil Y811-2", frequency=freq) is None
    assert (
        primary_category(cats, title="Set Herramientas Infantil Y811-2", frequency=freq, neighbor_mode="Jugueteria")
        == "Jugueteria"
    )


def test_primary_category_regression_lampara_de_cristal_documents_a_known_small_n_miss():
    # Real example (product_id 1961443, "LAMPARA DE CRISTAL X8CM", 3 categories = at the threshold):
    # no category name is in the title, so rule 4 (rarest-of-3) applies and picks "Jugueteria" (toys)
    # over the intuitively better "Hogar" or "Tecnologia" for a crystal lamp — a real, measured miss
    # of the frequency-as-specificity heuristic at the small-N boundary (H-517, not hidden: the
    # accuracy reported in the evidence counts this kind of case as wrong, it is not silently assumed
    # correct). This test pins the *current* documented behaviour so a change is a conscious decision.
    freq = {"tecnologia": 33962, "hogar": 56778, "jugueteria": 14249}
    cats = ["Tecnologia", "Hogar", "Jugueteria"]
    assert primary_category(cats, title="Lampara De Cristal X8cm", frequency=freq) == "Jugueteria"
