"""Informe de identidades por muestra (H-373): ``scripts/supplier_identity_report.py --sample N --top N``.

* Puras: asignación por estrato, muestra reproducible, FDR bayesiana ponderada (con pesos 1 = ``bayes_fdr_select``),
  estratos y cabeza de la lista.
* Con BD (build ``wv2-test`` de ``tests/test_winners_v2_db.py``, cuentas 2 y 3 = una identidad):
  ``load_build(cluster_ids=...)`` da a los clústeres de la muestra la misma P(S ≤ 2) que el build entero;
  ``attach_pair_scores(only_evidence_pairs=True)`` lee solo los pares de la muestra; el informe dice que es muestra.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import numpy as np
import pytest
from django.core.management import call_command

from saturation_engine.models import SupplierGroup
from saturation_engine.models.warehouse import Supplier
from saturation_engine.services.winners_v2 import config as wconfig
from saturation_engine.services.winners_v2 import stats as st
from saturation_engine.services.winners_v2.pair_scores import attach_pair_scores
from saturation_engine.services.winners_v2.scoring import load_build, score_build
from tests.test_winners_v2_db import BUILD, _pair_decisions, _scores, build  # noqa: F401 (fixture)

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def rep():
    name = "supplier_identity_report"
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


# ── puras ────────────────────────────────────────────────────────────────────
def test_allocate_census_proportional_minimum_and_cap(rep):
    sizes = {"top": 100, "cuentas>identidades": 900, "candidato": 40000, "k≤2 no candidato": 55000,
             "k 3–5": 4000, "k≥6": 50}
    a = rep.allocate(sizes, 5000, census=["top", "cuentas>identidades"], min_per=100)
    assert a["top"] == 100 and a["cuentas>identidades"] == 900  # census
    budget = 5000 - 1000
    assert a["candidato"] == round(budget * 40000 / 99050) and a["k≤2 no candidato"] == round(budget * 55000 / 99050)
    assert a["k 3–5"] == 162 and a["k≥6"] == 50  # proportional; the minimum is capped at the stratum size
    assert rep.allocate({"a": 10, "b": 0}, 3, min_per=100) == {"a": 10, "b": 0}


def test_stratified_sample_is_reproducible_and_inside_each_stratum(rep):
    strata = {"x": list(range(1000)), "y": list(range(1000, 1010)), "z": []}
    alloc = {"x": 50, "y": 20, "z": 5}
    s1 = rep.stratified_sample(strata, alloc, seed=7)
    assert s1 == rep.stratified_sample(strata, alloc, seed=7)
    assert s1 != rep.stratified_sample(strata, alloc, seed=8)
    assert len(s1["x"]) == 50 and len(set(s1["x"])) == 50 and set(s1["x"]) <= set(strata["x"])
    assert s1["y"] == strata["y"] and s1["z"] == []  # a stratum smaller than its allocation is a census
    assert s1["x"] == sorted(s1["x"])


def test_weighted_fdr_equals_bayes_fdr_with_unit_weights_and_uses_weights(rep):
    rng = np.random.default_rng(3)
    p = rng.uniform(0.5, 1.0, 400)
    mask, fdr, cut = rep.weighted_fdr_select(p, np.ones_like(p), 0.10, 0.2)
    ref = st.bayes_fdr_select(p, alpha=0.10, lfdr_max=0.2)
    assert (mask == ref.selected).all() and fdr == pytest.approx(ref.fdr) and cut == pytest.approx(ref.p_cutoff)
    # two confident clusters and a doubtful one: alone they pass (mean lfdr 0.05); if the doubtful one stands for
    # 10 clusters of the build (weight 10), the weighted mean is 0.10 + and it is cut
    p3 = [0.99, 0.99, 0.85]
    assert rep.weighted_fdr_select(p3, [1, 1, 1], 0.10)[0].tolist() == [True, True, True]
    assert rep.weighted_fdr_select(p3, [1, 1, 10], 0.10)[0].tolist() == [True, True, False]
    assert rep.weighted_fdr_select([], [], 0.1)[2] is None


def test_strata_and_head_of_list(rep):
    frame = {1: (1, 1), 2: (2, 1), 3: (2, 2), 4: (0, 0), 5: (4, 4), 6: (7, 7), 7: (1, 1), 8: (4, 2), 9: (5, 3)}
    winners = {1: (True, 1, 3), 3: (False, None, None), 7: (True, None, 1), 2: (True, 2, 2)}
    assert rep.head_of_list(winners, 1) == [1]
    assert rep.head_of_list({c: (v[0], None, v[2]) for c, v in winners.items()}, 2) == [7, 2]  # no ranking: rank
    s = rep.assign_strata(frame, winners, top_ids=[1])
    assert s["top"] == [1] and s["cuentas>identidades"] == [2, 8] and s["candidato"] == [7]
    assert s["k≤2 no candidato"] == [3] and s["sin vendibles"] == [4]
    assert s[rep.NOT_SCORED] == [5, 6, 9]  # >= 3 identities: not eligible counting accounts or identities


# ── con BD ───────────────────────────────────────────────────────────────────
def _group(**members):
    for key, accounts in members.items():
        gid = int(key[1:])
        for s in accounts:
            Supplier.objects.get_or_create(supplier_id=s)
            SupplierGroup.objects.update_or_create(
                supplier_id=s, defaults={"group_id": gid, "version": "sg-v1",
                                         "reason": "self" if s == gid else "phone", "evidence": {}})


def _decisions():
    _pair_decisions([
        (2, 20, "GRAY", "GRAY", "GRAY_VISUAL", None),  # B: pending
        (5, 21, "GRAY", "GRAY", "GRAY_VISUAL", None),  # C: pending
        (1, 3, "REJECT", "GRAY", "JUDGE_DIFFERENT", "DIFFERENT"),
    ])
    _scores([(2, 20, 0.003), (5, 21, 0.2)])


@pytest.mark.django_db
def test_load_build_on_a_sample_gives_the_whole_build_p_low(build):  # noqa: F811
    _decisions()
    cfg = wconfig.WINNERS_V1
    full = load_build(BUILD, prior_source="build")
    ids = [build["B"].cluster_id, build["C"].cluster_id]
    part = load_build(BUILD, prior_source="build", cluster_ids=ids)
    assert sorted(c.cluster_id for c in part.clusters) == sorted(ids) and full.population is None
    assert part.cluster_of == full.cluster_of and part.prior_counts == full.prior_counts
    assert len(part.population) == len(full.clusters)
    info_full = attach_pair_scores(full, cfg)
    info_part = attach_pair_scores(part, cfg, only_evidence_pairs=True)
    assert info_part["restricted_to_pairs"] == 3 and info_part["n_rows"] == 2  # B-20, C-21 and A-B (no score)
    assert info_part["n_with_score"] == 2 and info_full["n_with_score"] == 2
    sf, sp = score_build(full, cfg), score_build(part, cfg)
    assert sp.prior.as_dict() == sf.prior.as_dict()  # rho of every cluster, not only the sample's
    rf = {r.cluster_id: r for r in sf.rows}
    for r in sp.rows:
        assert r.p_low == pytest.approx(rf[r.cluster_id].p_low, abs=1e-12) and r.status == rf[r.cluster_id].status
        assert r.evidence.counts() == rf[r.cluster_id].evidence.counts()
    # an empty sample reads no pairs at all
    empty = load_build(BUILD, prior_source="build", cluster_ids=[])
    assert empty.clusters == [] and empty.paired_pids == frozenset()


@pytest.mark.django_db
def test_report_on_a_sample_says_it_is_a_sample(rep, build, tmp_path):  # noqa: F811
    _group(g2=[2, 3])  # B (2 + 3) is one identity; D (2 + 3 + 4) two
    _decisions()
    call_command("score_winners_v2", "--build", BUILD, "--prior-source", "title_core", "--supplier-identity",
                 "sg-v1", "--pi", "0.8")
    out = tmp_path / "identidad.md"
    assert rep.main(["--build", BUILD, "--sample", "4", "--top", "1", "--min-per-stratum", "1",
                     "--out", str(out)]) == 0
    text = out.read_text(encoding="utf-8")
    assert "(muestra estratificada)" in text and "**Es una muestra, no el build entero (H-373):**" in text
    assert "π = 0.8 y `q_gray_logit_shift` = 0.0 (winners_v2.breakdown.params del build)" in text
    assert "--sample 4 --top 1" in text and "### Estratos" in text and "| top | 1 | 1 | 1.00 |" in text
    assert "Comprobación con la lista persistida" in text and "**Cabeza (censo de los 1 primeros" in text
    assert "| 2 | 1 |" in text  # B: 2 accounts -> 1 identity (census stratum or the head)
    assert "cuentas ≈ build" in text and "(exacto)" in text and "Transiciones exactas en el build entero" in text
    assert "2 → 1: 1" in text and "3 → 2: 1" in text  # B and D, from today's listings

    # the whole build (the old path) still works and does not claim to be a sample
    out2 = tmp_path / "identidad-entero.md"
    rep.main(["--build", BUILD, "--out", str(out2)])
    text2 = out2.read_text(encoding="utf-8")
    assert "(build entero)" in text2 and "Es una muestra" not in text2 and "| 2 | 1 |" in text2


def test_smax_cap_does_not_move_p_low_of_small_clusters():
    """``smax_k_cap`` (H-381): a support sized for 60 suppliers gives the same P(S ≤ 2) as one sized for 500 to
    clusters with few pending suppliers, and ~0 to one with hundreds."""
    prior = st.Prior(r=0.35, mu=1.8)
    pi = 0.6897
    small, big = st.support_size(60, prior, pi), st.support_size(500, prior, pi)
    assert small < big
    for k, q in ((1, []), (1, [0.2, 0.05]), (2, [0.5]), (2, [0.1] * 6)):
        a = st.p_low_saturation(st.posterior_s(k, prior, 0.85, 0.02, pi, pending_q=q, smax=small))
        b = st.p_low_saturation(st.posterior_s(k, prior, 0.85, 0.02, pi, pending_q=q, smax=big))
        assert a == pytest.approx(b, abs=1e-9)
    heavy = st.p_low_saturation(st.posterior_s(2, prior, 0.85, 0.02, pi, pending_q=[0.9] * 300, smax=small))
    assert heavy < 1e-6
