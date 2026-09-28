"""bands-v2 (propuesta D-210): guardas contra los falsos ACCEPT de ``cv2.3`` medidos con las etiquetas CLAUDE.

Los casos son los pares reales del informe (docs/evidencia/calibracion/precision-reglas-cv2.3.md §6.1) con sus
señales de ``candidate_pairs``; ``bands-v1`` debe seguir dando exactamente lo mismo que antes.
"""

from __future__ import annotations

import numpy as np
import pytest

from saturation_engine.services.clustering_v2 import bands as bd
from saturation_engine.services.clustering_v2.config import BANDS_CONFIGS, BANDS_V1, BANDS_V2


def rec(pid_a, pid_b, **kw):
    base = {"pid_a": pid_a, "pid_b": pid_b, "supplier_a": 1, "supplier_b": 2, "price_lo": 20000.0, "price_ratio": 0.9}
    base.update(kw)
    return base


# (pares reales, señales de candidate_pairs; freq = listados del catálogo con ese title_core)
NAVIFORCE = rec(1941136, 1941471, title_cos_minilm=1.0, title_cos_bge=1.0, token_jaccard=1.0, title_core_equal=True,
                price_ratio=0.773, title_core_freq=19, both_have_image=1, model_conflict=True)
GFORCE = rec(1824634, 1824808, title_cos_minilm=1.0, title_cos_bge=1.0, token_jaccard=1.0, title_core_equal=True,
             price_ratio=0.833, title_core_freq=5, both_have_image=1, model_conflict=False)
QB_LINAZA = rec(1738817, 1738819, title_cos_minilm=1.0, title_cos_bge=1.0, token_jaccard=1.0, title_core_equal=True,
                title_core_freq=2, both_have_image=1, model_conflict=False)
YERBA = rec(1931826, 2085735, visual_cos=0.793, title_cos_minilm=0.874, title_cos_bge=0.806, token_jaccard=1.0,
            title_core_equal=True, phash_min_hamming=22, price_ratio=0.333, title_core_freq=2, both_have_image=1)
SHORT_DAMA = rec(91352, 1968880, visual_cos=0.946, title_cos_minilm=0.681, title_cos_bge=0.722, token_jaccard=1.0,
                 title_core_equal=True, phash_min_hamming=6, price_ratio=0.92, title_core_freq=15, both_have_image=1)
CORTINA = rec(1892092, 2003991, title_cos_minilm=0.964, title_cos_bge=0.884, token_jaccard=0.60, price_ratio=0.92,
              title_core_freq=1, both_have_image=1)
DOLAR = rec(2095865, 2096244, title_cos_minilm=0.951, title_cos_bge=0.805, token_jaccard=0.50, price_ratio=1.0,
            title_core_freq=1, both_have_image=0)
LAMPARA = rec(342584, 535090, visual_cos=0.848, title_cos_minilm=0.869, title_cos_bge=0.681, token_jaccard=0.33,
              phash_min_hamming=38, price_ratio=0.50, title_core_freq=1, both_have_image=1)
MACA = rec(2162762, 2162909, visual_cos=0.989, title_cos_minilm=0.400, title_cos_bge=0.710, token_jaccard=0.17,
           phash_min_hamming=0, price_ratio=1.0, title_core_freq=1, both_have_image=1)
HIGH = rec(10, 11, visual_cos=0.97, title_cos_minilm=0.30, token_jaccard=0.0, title_core_freq=1, both_have_image=1,
           model_conflict=True)
CASES = [NAVIFORCE, GFORCE, QB_LINAZA, YERBA, SHORT_DAMA, CORTINA, DOLAR, LAMPARA, MACA, HIGH]


def classify(records, cfg):
    d = bd.classify_pairs(bd.PairTable.from_records(records), cfg)
    return list(zip(d.band.tolist(), d.reason.tolist()))


def test_bands_v1_unchanged_with_or_without_context():
    no_ctx = [{k: v for k, v in r.items() if k not in ("title_core_freq", "both_have_image", "model_conflict")}
              for r in CASES]
    assert classify(CASES, BANDS_V1) == classify(no_ctx, BANDS_V1)
    assert classify(CASES, BANDS_V1) == [
        ("ACCEPT", "TITLE_EXACT"), ("ACCEPT", "TITLE_EXACT"), ("ACCEPT", "TITLE_EXACT"), ("ACCEPT", "TITLE_EXACT"),
        ("ACCEPT", "TITLE_EXACT"), ("ACCEPT", "TEXT_ONLY"), ("ACCEPT", "TEXT_ONLY"), ("ACCEPT", "VISUAL_TITLE"),
        ("ACCEPT", "PHASH"), ("ACCEPT", "VISUAL_HIGH"),
    ]


def test_bands_v2_on_the_observed_false_accepts_and_true_ones():
    got = dict(zip(["naviforce", "gforce", "qb", "yerba", "short", "cortina", "dolar", "lampara", "maca", "high"],
                   classify(CASES, BANDS_V2)))
    # false ACCEPTs of cv2.3 -> GRAY with the guard's reason (never REJECT)
    assert got["naviforce"] == ("GRAY", "GRAY_MODEL_CODE")  # NF9250 vs NF8070
    assert got["gforce"] == ("GRAY", "GRAY_GENERIC_TITLE")  # template title, 5 listings, no visual
    assert got["yerba"] == ("GRAY", "GRAY_TITLE_LOW_VISUAL")  # equal core, visual 0.793 < 0.80
    assert got["cortina"] == ("GRAY", "GRAY_TEXT_IMAGE_PENDING")  # both have photos, none embedded
    assert got["lampara"] == ("GRAY", "GRAY_VISUAL_TITLE")  # VISUAL_TITLE off
    # true ACCEPTs kept
    assert got["qb"] == ("ACCEPT", "TITLE_EXACT")  # specific title (2 listings)
    assert got["short"] == ("ACCEPT", "TITLE_EXACT")  # generic title but visual 0.946 >= 0.90
    assert got["dolar"] == ("ACCEPT", "TEXT_ONLY")  # one side has no photo at all
    assert got["maca"] == ("ACCEPT", "PHASH")
    assert got["high"] == ("ACCEPT", "VISUAL_HIGH")  # the model-code guard only stops text rules


def test_guarded_pair_is_gray_not_low_signal():
    # generic equal core with visual 0.75 and a low title cosine: v1 TITLE_EXACT; v2 must not REJECT it
    r = rec(1, 2, visual_cos=0.75, title_cos_minilm=0.6, token_jaccard=1.0, title_core_equal=True,
            title_core_freq=9, both_have_image=1)
    assert classify([r], BANDS_V1) == [("ACCEPT", "TITLE_EXACT")]
    assert classify([r], BANDS_V2)[0][0] == "GRAY"


def test_code_conflict_blocks_visual_title_even_when_enabled():
    cfg = dict(BANDS_V2, visual_title_enabled=True)
    r = dict(LAMPARA, model_conflict=True)
    assert classify([r], cfg) == [("GRAY", "GRAY_MODEL_CODE")]
    assert classify([LAMPARA], cfg) == [("ACCEPT", "VISUAL_TITLE")]


def test_v2_needs_context():
    bare = [{k: v for k, v in r.items() if k not in ("title_core_freq", "both_have_image", "model_conflict")}
            for r in CASES]
    with pytest.raises(ValueError, match="context"):
        classify(bare, BANDS_V2)
    assert bd.needs_context(BANDS_V2) and not bd.needs_context(BANDS_V1)
    # bands-v2vt: D-183 / D-222; bands-v3: proposal D-330, D-331 (tests/test_bands_v3.py); bands-v4: proposal D-380
    # (tests/test_bands_v4.py); bands-v5: proposal D-511, D-512 (tests/test_bands_v5.py)
    assert set(BANDS_CONFIGS) == {"bands-v1", "bands-v2", "bands-v2vt", "bands-v3", "bands-v4", "bands-v4pg",
                                  "bands-v5"}


@pytest.mark.parametrize("title,codes", [
    ("Reloj Naviforce Original Nf9250 Analogo", {"nf9250"}),
    ("RELOJ INTELIGENTE T-500", {"t500"}),
    ("Audífonos Inalámbricos Recargables F9", {"f9"}),
    ("Crema 30ml x3 und", set()),
    ("Proyector 4K 1080p 64GB", set()),
    ("GEEMY 3EN1", set()),
    ("Kit 2x1 Aspiradora 3 en1", set()),
    ("", set()),
    (None, set()),
])
def test_model_codes(title, codes):
    assert bd.model_codes(title) == frozenset(codes)


def test_codes_conflict():
    assert bd.codes_conflict(frozenset({"nf9250"}), frozenset({"nf8070"}))
    assert not bd.codes_conflict(frozenset({"nf9250"}), frozenset({"nf9250", "x1"}))
    assert not bd.codes_conflict(frozenset(), frozenset({"nf8070"}))


def test_attach_context_from_catalog_columns():
    pids = np.array([1, 2, 3, 4, 5], dtype=np.int64)
    titles = np.array(["Reloj NF9250", "Reloj NF8070", "Reloj NF9250 dorado", "Termo", "Termo"], dtype=object)
    cores = np.array(["reloj", "reloj", "reloj", "termo", ""], dtype=object)
    img = np.array([True, True, False, True, True])
    pt = bd.PairTable.from_records([{"pid_a": 1, "pid_b": 2}, {"pid_a": 1, "pid_b": 3}, {"pid_a": 4, "pid_b": 5},
                                    {"pid_a": 4, "pid_b": 99}])
    bd.attach_context(pt, pids, titles, cores, img)
    assert pt.title_core_freq.tolist() == [3, 3, 1, -1]
    assert pt.both_have_image.tolist() == [1, 0, 1, -1]
    assert pt.model_conflict.tolist() == [True, False, False, False]
    # take / concat keep the context columns
    sub = pt.take(np.array([0, 2]))
    assert sub.title_core_freq.tolist() == [3, 1]
    both = sub.concat(bd.PairTable.from_records([{"pid_a": 7, "pid_b": 8}]))
    assert both.both_have_image.tolist() == [1, 1, -1]


def test_same_supplier_model_code_pair_is_not_a_variant_link():
    # two listings of one supplier: identical template title, different model codes (Naviforce NF8070 / NF9250)
    r = rec(1941136, 1941483, supplier_a=44131, supplier_b=44131, same_supplier=True, title_cos_minilm=1.0,
            token_jaccard=1.0, title_core_equal=True, title_core_freq=19, both_have_image=1, model_conflict=True)
    ok = rec(1, 2, supplier_a=7, supplier_b=7, same_supplier=True, title_cos_minilm=1.0, title_core_freq=2,
             both_have_image=1)
    d1 = bd.classify_pairs(bd.PairTable.from_records([r, ok]), BANDS_V1)
    d2 = bd.classify_pairs(bd.PairTable.from_records([r, ok]), BANDS_V2)
    assert d1.reason.tolist() == ["SAME_SUPPLIER", "SAME_SUPPLIER"] and d1.weight.tolist() == [0.5, 0.5]
    assert d2.reason.tolist() == ["SAME_SUPPLIER_MODEL_CODE", "SAME_SUPPLIER"]
    assert d2.band.tolist() == ["SAME_SUPPLIER", "SAME_SUPPLIER"] and d2.weight.tolist() == [0.0, 0.5]
