"""bands-v2vt (adoptada en D-183): las guardas de bands-v2 con VISUAL_TITLE activa (D-222)."""

from __future__ import annotations

from saturation_engine.services.clustering_v2 import bands as bd
from saturation_engine.services.clustering_v2.config import BANDS_CONFIGS, BANDS_V1, BANDS_V2, BANDS_V2VT

from .test_bands_v2 import CASES, LAMPARA, classify


def test_bands_v2vt_differs_from_bands_v2_only_in_visual_title():
    assert BANDS_CONFIGS["bands-v2vt"] is BANDS_V2VT
    diff = {k for k in set(BANDS_V2) | set(BANDS_V2VT) if BANDS_V2.get(k) != BANDS_V2VT.get(k)}
    assert diff == {"version", "visual_title_enabled"}
    assert BANDS_V2VT["version"] == "bands-v2vt"
    assert BANDS_V2["visual_title_enabled"] is False and BANDS_V2VT["visual_title_enabled"] is True
    # deep copies: tuning one config never leaks into the other (nor into bands-v1)
    assert BANDS_V2VT["accept_weight_floor"] is not BANDS_V2["accept_weight_floor"]
    assert BANDS_V2VT["accept_weight_floor"] == BANDS_V2["accept_weight_floor"] == BANDS_V1["accept_weight_floor"]
    assert bd.needs_context(BANDS_V2VT)


def test_bands_v2vt_accepts_visual_title_and_keeps_the_other_guards():
    v2 = classify(CASES, BANDS_V2)
    vt = classify(CASES, BANDS_V2VT)
    i = CASES.index(LAMPARA)
    assert v2[i] == ("GRAY", "GRAY_VISUAL_TITLE")
    assert vt[i] == ("ACCEPT", "VISUAL_TITLE")
    # the only differences are VISUAL_TITLE acceptances: visual in the gray band, MiniLM title >= title_accept and
    # no model-code conflict. YERBA MAGIC (visual 0.793, title 0.874) is one: the TITLE_EXACT guard (visual >= 0.80)
    # keeps it GRAY in bands-v2, VISUAL_TITLE accepts it in bands-v2vt — the cost D-183 accepted (H-240, D-216)
    for rec, a, b in zip(CASES, v2, vt):
        if a != b:
            assert b == ("ACCEPT", "VISUAL_TITLE") and a[0] == "GRAY"
            assert rec["visual_cos"] >= BANDS_V2VT["gray_visual_min"]
            assert rec["title_cos_minilm"] >= BANDS_V2VT["title_accept"] and not rec.get("model_conflict")
    assert sum(a != b for a, b in zip(v2, vt)) == 2  # LAMPARA and YERBA


def test_bands_v2vt_visual_title_respects_the_model_code_guard():
    rec = dict(LAMPARA, model_conflict=True)
    assert classify([rec], BANDS_V2VT) == [("GRAY", "GRAY_MODEL_CODE")]
