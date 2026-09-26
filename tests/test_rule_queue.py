"""Colas ``rule:<MOTIVO>`` (D-314, D-283): muestra con semilla de los pares que decidió una regla de bandas.

Sobre el build ``vq-test`` de ``tests/test_verif_queue.py`` se añaden decisiones por regla:

* ``VISUAL_HIGH`` (ACCEPT): (3, 4) visual 0.97 y (3, 6) visual 0.95.
* ``LOW_SIGNAL`` (REJECT): (2, 4) visual 0.50 / título 0.30 (ya estaba) y (4, 6) visual 0.70 / título 0.90.
* ``PRICE_GAP`` (REJECT): (1, 4) visual 0.96 (ya estaba), (6, 7) visual 0.50 con pHash a 1 bit y (3, 7) visual 0.50
  sin pHash: solo los dos primeros son «la misma foto».
"""

from __future__ import annotations

import json
import tempfile
from pathlib import Path

import pytest

from saturation_engine.models import CandidatePair, PairLabel, Product
from saturation_engine.services import labels_common as lc
from saturation_engine.views.v2 import rule_queue as rq
from saturation_engine.views.v2.common import OptionalTables
from saturation_engine.views.v2.review import queue_pairs
from tests.test_verif_queue import BUILD, _cp, _decision, _script, vq_build  # noqa: F401 (fixture)

LABELS = ("HUMAN", "CLAUDE")


# ── puras ────────────────────────────────────────────────────────────────────
def test_names_origin_and_filters():
    assert rq.normalize("rule:visual_high") == "rule:VISUAL_HIGH" and rq.is_rule_queue("RULE:x")
    assert rq.origin_of("rule:VISUAL_TITLE") == "rule:visual_title"  # pair_labels.origin is lowercase
    for bad in ("rule:", "rule:1abc", "verif", "rule:A B"):
        with pytest.raises(ValueError):
            rq.normalize(bad)
    cols = {"visual_cos", "title_cos_minilm", "phash_min_hamming"}
    w, p, d = rq.rule_filters("LOW_SIGNAL", rq.RuleOptions(low_signal_visual_min=0.68, low_signal_title_min=0.85), cols)
    assert w == ["cp.visual_cos >= %s", "cp.title_cos_minilm >= %s"] and p == [0.68, 0.85]
    assert d == {"visual_cos_min": 0.68, "title_cos_minilm_min": 0.85}
    w, p, _ = rq.rule_filters("PRICE_GAP", rq.RuleOptions(), cols)
    assert w == ["(cp.visual_cos >= %s OR cp.phash_min_hamming <= %s)"] and p == [0.93, 2]
    assert rq.rule_filters("VISUAL_HIGH", rq.RuleOptions(low_signal_visual_min=0.9), cols) == ([], [], {})
    with pytest.raises(ValueError):
        rq.RuleOptions(price_gap_phash_max=99).validate()


# ── con BD ───────────────────────────────────────────────────────────────────
@pytest.fixture
def rule_build(vq_build):  # noqa: F811
    _decision(3, 4, "ACCEPT", "VISUAL_HIGH")
    _decision(3, 6, "ACCEPT", "VISUAL_HIGH")
    _decision(4, 6, "REJECT", "LOW_SIGNAL")
    _decision(6, 7, "REJECT", "PRICE_GAP")
    _decision(3, 7, "REJECT", "PRICE_GAP")
    _cp(3, 4, 0.97, 0.6)
    _cp(3, 6, 0.95, 0.5)
    _cp(4, 6, 0.70, 0.90)
    _cp(3, 7, 0.50, 0.2)
    sa, sb = Product.objects.get(pk=6).supplier_id, Product.objects.get(pk=7).supplier_id
    CandidatePair.objects.create(pid_a=6, pid_b=7, supplier_a=sa, supplier_b=sb, same_supplier=False,
                                 visual_cos=0.50, title_cos_minilm=0.3, phash_min_hamming=1, build_version="rv-test")
    return vq_build


def _keys(raw):
    return [(p["pid_a"], p["pid_b"]) for p in raw]


@pytest.mark.django_db
def test_rule_pairs_strata_filters_seed_and_exclusions(rule_build):
    ot = OptionalTables()
    raw, source, info = rq.rule_pairs(ot, BUILD, "rule:VISUAL_HIGH", 10, [], label_sources=LABELS)
    assert source == "pair_decisions" and sorted(_keys(raw)) == [(3, 4), (3, 6)]
    assert (info["n_rule"], info["n_open"], info["n"]) == (2, 2, 2) and info["origin"] == "rule:visual_high"
    assert {p["origin"] for p in raw} == {"rule:visual_high"} and {p["band"] for p in raw} == {"ACCEPT"}
    again, _, _ = rq.rule_pairs(ot, BUILD, "rule:visual_high", 10, [], label_sources=LABELS)
    assert _keys(again) == _keys(raw)  # same seed, same data -> same order
    seeds = {tuple(_keys(rq.rule_pairs(ot, BUILD, "rule:VISUAL_HIGH", 10, [], rq.RuleOptions(seed=str(s)),
                                       label_sources=LABELS)[0])) for s in range(12)}
    assert seeds == {((3, 4), (3, 6)), ((3, 6), (3, 4))}  # the seed changes the order
    # LOW_SIGNAL: with the filters only (4, 6) (visual 0.70, title 0.90); without them also (2, 4)
    raw, _, info = rq.rule_pairs(ot, BUILD, "rule:LOW_SIGNAL", 10, [],
                                 rq.RuleOptions(low_signal_visual_min=0.68, low_signal_title_min=0.85),
                                 label_sources=LABELS)
    assert _keys(raw) == [(4, 6)] and info["n_rule"] == 1 and info["filters"]["visual_cos_min"] == 0.68
    raw, _, _ = rq.rule_pairs(ot, BUILD, "rule:LOW_SIGNAL", 10, [], label_sources=LABELS)
    assert sorted(_keys(raw)) == [(2, 4), (4, 6)]
    # PRICE_GAP: the same photo (visual >= 0.93 or pHash <= 2); (3, 7) is another photo
    raw, _, info = rq.rule_pairs(ot, BUILD, "rule:PRICE_GAP", 10, [], label_sources=LABELS)
    assert sorted(_keys(raw)) == [(1, 4), (6, 7)] and info["n_rule"] == 2
    # a labelled pair and a pair of another batch are out, but counted in the stratum
    PairLabel.objects.create(pid_a=3, pid_b=4, label="SAME", source="CLAUDE", labeled_by=lc.CLAUDE_LABELER)
    raw, _, info = rq.rule_pairs(ot, BUILD, "rule:VISUAL_HIGH", 10, [], label_sources=LABELS)
    assert _keys(raw) == [(3, 6)] and (info["n_rule"], info["n_open"]) == (2, 1)
    raw, _, info = rq.rule_pairs(ot, BUILD, "rule:VISUAL_HIGH", 10, [(3, 6)], label_sources=LABELS)
    assert raw == [] and (info["n_rule"], info["n_open"]) == (2, 0)
    # an unknown build or reason: empty, with a note
    raw, _, info = rq.rule_pairs(ot, BUILD, "rule:NO_EXISTE", 10, [], label_sources=LABELS)
    assert raw == [] and "ningún par" in info["note"]
    # queue_pairs dispatches rule:<REASON> (the API strategies stay the same)
    res = queue_pairs(ot, "rule:PRICE_GAP", BUILD, 1, [], label_sources=LABELS)
    assert len(res["raw"]) == 1 and res["rule"]["n_rule"] == 2 and res["source"] == "pair_decisions"


@pytest.mark.django_db
def test_export_script_rule_queues(rule_build):
    mod = _script("export_review_pairs")
    with tempfile.TemporaryDirectory() as d:
        out = Path(d)
        rc = mod.main(["--batch-id", "r1", "--out-dir", str(out), "--build", BUILD, "--per-queue", "3", "--no-images",
                       "--queues", "rule:VISUAL_HIGH,rule:low_signal,rule:PRICE_GAP",
                       "--rule-visual-min", "0.68", "--rule-title-min", "0.85"])
        assert rc == 0
        recs = json.loads((out / "r1" / "pairs.json").read_text(encoding="utf-8"))
        by_q = {}
        for r in recs:
            by_q.setdefault(r["queue"], []).append((r["pair_id"], r["origin"]))
        assert sorted(by_q["rule:VISUAL_HIGH"]) == [("3-4", "rule:visual_high"), ("3-6", "rule:visual_high")]
        assert by_q["rule:LOW_SIGNAL"] == [("4-6", "rule:low_signal")]
        assert sorted(by_q["rule:PRICE_GAP"]) == [("1-4", "rule:price_gap"), ("6-7", "rule:price_gap")]
        assert "p_same" not in json.dumps(recs)  # D-193
        manifest = (out / "r1" / "manifest.md").read_text(encoding="utf-8")
        assert "## Colas por regla" in manifest and "semilla `d314`" in manifest
        assert "| rule:VISUAL_HIGH | `rule:visual_high` | 2 | 2 | 2 | 1.0 | — |" in manifest
        assert "| rule:LOW_SIGNAL | `rule:low_signal` | 1 | 1 | 1 | 1.0 |" in manifest
        # a second batch skips the pairs of the first one
        assert mod.main(["--batch-id", "r2", "--out-dir", str(out), "--build", BUILD, "--per-queue", "3",
                         "--no-images", "--queues", "rule:VISUAL_HIGH"]) == 0
        assert json.loads((out / "r2" / "pairs.json").read_text(encoding="utf-8")) == []
        with pytest.raises(SystemExit):
            mod.parse_args(["--batch-id", "x", "--queues", "rule:1bad"])
