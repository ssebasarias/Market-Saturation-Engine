"""Base de verificación ``claude`` y etiquetas superpuestas al build en winners v2 (wv2.4, D-321).

Usa el build sintético ``wv2-test`` de ``test_winners_v2_db`` (fixture ``build``):

* B = s2 + s3, un par GRAY (2, 20) con un listado suelto de s7;
* C = s1 + s5, el par (5, 21) con un listado suelto de s6 (un SAME lo lleva a 3 proveedores);
* F = [11] (s8), solo texto (sin embedding visual): UNVERIFIED sin evidencia.
"""

from __future__ import annotations

import pytest

from saturation_engine.models import PairLabel, WinnerV2
from saturation_engine.services import labels_common as lc
from saturation_engine.services.winners_v2 import config as wconfig
from saturation_engine.services.winners_v2 import evidence as ev
from saturation_engine.services.winners_v2 import stats as st
from saturation_engine.services.winners_v2 import tester_export as te
from saturation_engine.services.winners_v2.scoring import load_build, persist, score_build
from tests.test_winners_v2_db import BUILD, _by_title, _insert, build  # noqa: F401  (fixture)

pytestmark = pytest.mark.django_db


def _decision(a, b, band, bi, reason, band_source=None, rel=None):
    _insert("pair_decisions", {"pid_a": min(a, b), "pid_b": max(a, b), "same_supplier": False, "band": band,
                               "band_initial": bi, "reason": reason, "band_source": band_source,
                               "judge_relation": rel, "build_version": BUILD})


def _label(a, b, label, source="CLAUDE", by=lc.CLAUDE_LABELER):
    PairLabel.objects.create(pid_a=min(a, b), pid_b=max(a, b), label=label, source=source, labeled_by=by,
                             origin="verif:top")


def _score(cfg=None):
    data = load_build(BUILD, prior_source="title_core", cfg=cfg or wconfig.WINNERS_V1)
    return data, score_build(data, cfg or wconfig.WINNERS_V1)


# ── puras ─────────────────────────────────────────────────────────────────────
def test_verification_basis_from_counts():
    assert ev.verification_basis(None) == "none"
    assert ev.verification_basis({"gray_judged": 2}) == "judge"  # before wv2.3
    assert ev.verification_basis({"gray_judged": 0, "gray_scored": 3}) == "scorer"
    assert ev.verification_basis({"gray_judged": 1, "gray_claude": 1, "pairs_claude": 3}) == "claude"
    assert ev.verification_basis({"gray_judged": 2, "gray_claude": 1, "pairs_claude": 1}) == "mixed"
    assert ev.verification_basis({"gray_scored": 1, "pairs_claude": 1}) == "mixed"
    assert ev.verification_basis({"gray_judged": "x"}) == "none"
    assert ev.VERIFICATION_BASES == ("judge", "scorer", "claude", "mixed", "none")


def test_status_text_only_examined_by_a_label():
    assert st.verification_status(1, False) == "UNVERIFIED"
    assert st.verification_status(1, False, n_label_examined=2) == "VERIFIED"
    assert st.verification_status(1, False, n_pending_gray=1, n_label_examined=2) == "PENDING"
    assert st.verification_status(2, True, n_judged_same_suppliers=1, n_label_examined=1) == "REJECTED"


def test_summarize_counts_claude_pairs_by_source():
    unit = lambda pid, sup: (("supplier", sup), frozenset({sup}))  # noqa: E731
    pairs = [
        ev.PairEvidence(1, 10, 7, ev.REJECT, True, ev.DIFFERENT, 0.9, 0.5, "HUMAN_DIFFERENT", 0.7,
                        verdict_source=ev.SRC_CLAUDE),
        ev.PairEvidence(1, 11, 8, ev.REJECT, False, ev.DIFFERENT, 0.97, 0.2, "HUMAN_DIFFERENT", 0.7,
                        verdict_source=ev.SRC_CLAUDE),  # a rule REJECT the verif queue brought
        ev.PairEvidence(1, 12, 9, ev.REJECT, True, ev.DIFFERENT, 0.88, 0.5, "JUDGE_DIFFERENT", 0.7,
                        verdict_source=ev.SRC_JUDGE),
    ]
    e = ev.summarize_cluster({1}, pairs, unit, 0.1)
    c = e.counts()
    assert (c["pairs_claude"], c["gray_claude"], c["pairs_labeled"], c["gray_judged"]) == (2, 1, 2, 2)
    assert ev.verification_basis(c) == "mixed" and e.n_gray_pending == 0
    assert e.examples[0].as_log()["verdict_source"] in ("CLAUDE", "JUDGE")


# ── con BD ────────────────────────────────────────────────────────────────────
def test_claude_decided_pair_in_the_build_gives_basis_claude(build):
    _decision(2, 20, "REJECT", "GRAY", "HUMAN_DIFFERENT", band_source="CLAUDE")
    _decision(5, 21, "GRAY", "GRAY", "GRAY_VISUAL")
    _, res = _score(wconfig.merged(label_overlay=False))
    r = _by_title(res)
    assert r["B"].status == "VERIFIED"
    assert r["B"].breakdown["verification_basis"] == "claude" and r["B"].breakdown["n_pairs_claude"] == 1
    assert r["B"].breakdown["pending"]["gray_claude"] == 1
    assert r["C"].status == "PENDING" and r["C"].breakdown["verification_basis"] == "none"
    assert r["A"].breakdown["verification_basis"] == "none" and r["A"].breakdown["n_pairs_claude"] == 0
    # a HUMAN_* reason without band_source (builds before the column) is a human label: basis judge
    assert any(e.get("verdict_source") == "CLAUDE" for e in r["B"].log)
    assert "decididos por etiquetas CLAUDE" in next(e["detail"] for e in r["B"].log if e["step"] == "candidates")


def test_label_overlay_decides_pending_pairs_after_the_build(build):
    _decision(2, 20, "GRAY", "GRAY", "GRAY_VISUAL")
    _decision(5, 21, "GRAY", "GRAY", "GRAY_VISUAL")
    _label(2, 20, "DIFFERENT")  # imported after the build (a verif batch)
    data, res = _score()
    r = _by_title(res)
    assert data.label_overlay == {"enabled": True, "labels": 1, "overridden": 1, "added": 0,
                                  "by_source": {"CLAUDE": 1}}
    assert r["B"].status == "VERIFIED" and r["B"].breakdown["verification_basis"] == "claude"
    assert res.summary()["candidates_by_basis"].get("VERIFIED:claude") == 1
    assert r["B"].breakdown["params"]["label_overlay"] is True
    # without the overlay: the build's verdicts only (as wv2.3)
    _, off = _score(wconfig.merged(label_overlay=False))
    assert _by_title(off)["B"].status == "PENDING"


def test_overlay_adds_labelled_pairs_outside_the_decisions(build):
    _decision(2, 20, "GRAY", "GRAY", "GRAY_VISUAL")
    _label(5, 21, "SAME")  # not in pair_decisions: C (s1 + s5) + s6 = 3 identities
    _label(3, 21, "DIFFERENT")  # B: another pair the verif queue brought (no decision row)
    _decision(1, 3, "REJECT", "GRAY", "JUDGE_DIFFERENT", rel="DIFFERENT")  # A: the judge decided (1, 3)
    data, res = _score()
    r = _by_title(res)
    assert data.label_overlay["added"] == 2
    assert r["C"].status == "REJECTED" and r["C"].breakdown["verification_basis"] == "claude"
    assert r["C"].breakdown["pending"]["judged_same_suppliers"] == 1
    assert r["B"].status == "PENDING" and r["B"].breakdown["n_pairs_claude"] == 1
    _label(1, 3, "DIFFERENT")  # A: judge + CLAUDE on the same pair -> the label overrides the judge
    _label(2, 20, "DIFFERENT", source="HUMAN", by="dueño")  # B: a human label, basis "judge" (+ claude = mixed)
    _, res = _score()
    r = _by_title(res)
    assert r["A"].breakdown["verification_basis"] == "claude"
    assert r["B"].status == "VERIFIED" and r["B"].breakdown["verification_basis"] == "mixed"
    # HUMAN > CLAUDE on the same pair
    _label(5, 21, "DIFFERENT", source="HUMAN", by="dueño")
    _, res = _score()
    r = _by_title(res)
    assert r["C"].status == "VERIFIED" and r["C"].breakdown["verification_basis"] == "judge"


def test_text_only_candidate_examined_by_claude_is_verified(build):
    _decision(2, 20, "GRAY", "GRAY", "GRAY_VISUAL")
    _, res = _score()
    assert _by_title(res)["F"].status == "UNVERIFIED"
    _label(11, 20, "DIFFERENT")  # verif:text neighbour of the text-only F
    _, res = _score()
    f = _by_title(res)["F"]
    assert f.status == "VERIFIED" and f.breakdown["verification_basis"] == "claude"


def test_fallback_path_keeps_the_label_source(build):
    _label(2, 20, "DIFFERENT")
    _, res = _score()
    r = _by_title(res)
    assert r["B"].status == "VERIFIED" and r["B"].breakdown["verification_basis"] == "claude"


def test_persist_api_and_tester_show_the_basis(build):
    from saturation_engine.views.v2.builders import verification_basis, winner_claude_pairs

    _decision(2, 20, "GRAY", "GRAY", "GRAY_VISUAL")
    _label(2, 20, "DIFFERENT")
    _, res = _score()
    persist(res)
    w = WinnerV2.objects.get(cluster_id=_by_title(res)["B"].cluster_id)
    assert verification_basis(w) == "claude" and winner_claude_pairs(w) == 1
    assert te.basis_of(w.breakdown) == ("claude", 1)
    assert te.basis_of({"pending": {"gray_scored": 2}}) == ("scorer", None)
    row = te.TesterRow(1, 1, "t", None, None, None, None, None, None, 1, 1, 0.99, "VERIFIED", "SIMPLE", 0, 1, 1,
                       True, [], 1, 1, 1, None, verification_basis="claude", n_pairs_claude=3)
    assert row.verification_text == "VERIFIED (claude)"
    assert row.as_csv()["base_revision"] == "claude" and row.as_csv()["pares_claude"] == 3
    # D-464: the tester reads «revisado (claude)», never «verificado»
    assert row.review_text == "revisado (claude)" and row.as_csv()["revision_parecidos"] == "revisado"
    assert te.CSV_COLUMNS.index("base_revision") == te.CSV_COLUMNS.index("revision_parecidos") + 1
