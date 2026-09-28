"""Saturation explorer ``sat-v1`` (D-420…D-429): P(S ≤ m), nested views per m, value gate on k ≤ 4, demand hint.

Pure tests use hand-made posteriors and ``ExplorerRow`` s; the DB tests reuse the small build ``rk-test`` of
``test_winners_v2_ranking`` (A–E: 1 supplier each; F: 3 suppliers).
"""

from __future__ import annotations

import pytest
from django.core.management import CommandError, call_command

from saturation_engine.models import WinnerV2
from saturation_engine.services.winners_v2 import explorer as ex
from saturation_engine.services.winners_v2 import ranking as rk
from saturation_engine.services.winners_v2 import stats as st
from saturation_engine.services.winners_v2 import tester_export as te

from .test_winners_v2_ranking import BUILD, build  # noqa: F401  (fixture)

EDGES = rk.get_ranking(rk.RANKING_V2M)["order"]["lfdr_edges"]


# ── stats ────────────────────────────────────────────────────────────────────
def test_p_le_reads_the_cdf_and_matches_p_low():
    post = st.Posterior(__import__("numpy").array([0.0, 0.5, 0.3, 0.15, 0.05]))
    ple = st.p_le(post)
    assert ple == pytest.approx({1: 0.5, 2: 0.8, 3: 0.95, 4: 1.0})
    assert ple[2] == pytest.approx(st.p_low_saturation(post))
    # m beyond the support is 1
    assert st.p_le(post, (9,))[9] == pytest.approx(1.0)


def test_p_le_is_monotone_on_a_real_posterior():
    prior = st.Prior(r=0.143, mu=0.46)
    post = st.posterior_s(2, prior, rho=0.88, lam=0.036, pi=0.69, pending_q=[0.3, 0.05], pending_size=[1, 2])
    ple = st.p_le(post)
    assert ple[1] <= ple[2] <= ple[3] <= ple[4] <= 1.0
    assert ple[2] == pytest.approx(st.p_low_saturation(post))


def test_s_credible_interval_equal_tailed():
    import numpy as np

    post = st.Posterior(np.array([0.0, 0.9, 0.07, 0.03]))
    # P(S<=1)=0.90 >= 0.05 -> lo = 1; P(S<=2)=0.97 >= 0.95 -> hi = 2
    assert st.s_credible_interval(post, 0.90) == (1, 2)
    post = st.Posterior(np.array([0.0, 0.02, 0.5, 0.4, 0.08]))
    # P(S<=1)=0.02 < 0.05 -> lo = 2; P(S<=3)=0.92 < 0.95 -> hi = 4
    assert st.s_credible_interval(post, 0.90) == (2, 4)


# ── views ────────────────────────────────────────────────────────────────────
def row(cid, k, p, *, cand=False, js=0, reason=None, value=0.0):
    r = ex.ExplorerRow(cluster_id=cid, k=k, p_le=dict(zip(ex.M_VALUES, p)), n_judged_same=js, base_reason=reason,
                       is_candidate=cand)
    r.value_score = value
    return r


def test_eligibility_per_m():
    r = row(1, 2, (0.1, 0.5, 0.9, 0.99))
    assert ex.eligibility(r, 1) == "2 proveedores (> 1)"
    assert ex.eligibility(r, 2) is None and ex.eligibility(r, 3) is None
    # one confirmed duplicate supplier: 2 + 1 = 3 suppliers -> rejected for m = 2 (v1 REJECTED), fine for m = 3
    r = row(2, 2, (0.1, 0.5, 0.9, 0.99), js=1)
    assert ex.eligibility(r, 2).startswith("duplicados confirmados") and ex.eligibility(r, 3) is None
    assert ex.eligibility(row(3, 1, (0.9,) * 4, reason="precio de venta no plausible"), 4) == \
        "precio de venta no plausible"


def test_select_views_are_nested_and_m2_is_the_v1_list():
    rows = [
        row(1, 1, (0.95, 0.99, 1.0, 1.0), cand=True),   # safe at every m
        row(2, 1, (0.70, 0.85, 0.97, 0.99), cand=True),  # needs m = 2
        row(3, 2, (0.00, 0.60, 0.92, 0.98)),              # enters at m = 3
        row(4, 3, (0.00, 0.10, 0.60, 0.90)),              # enters at m = 4
        row(5, 4, (0.00, 0.00, 0.20, 0.50)),              # never
        row(6, 1, (0.96, 0.99, 1.0, 1.0), cand=False),    # not a v1 candidate: still ≤ 1 (and so in view 2)
    ]
    info = ex.select_views(rows, alpha=0.10, lfdr_max=0.20)
    views = {r.cluster_id: r.view_m for r in rows}
    assert views == {1: 1, 2: 2, 3: 3, 4: 4, 5: None, 6: 1}
    assert info["by_m"][2]["anchored_to"] == "is_candidate" and info["by_m"][2]["n_selected"] == 2
    # view 2 = selected at m=1 ∪ v1 candidates; cluster 6 is added by nesting
    assert info["by_m"][2]["view"] == 3 and info["by_m"][2]["added_by_nesting"] == 1
    for m in ex.M_VALUES[1:]:  # nested
        prev = {r.cluster_id for r in rows if r.view_m is not None and r.view_m <= m - 1}
        cur = {r.cluster_id for r in rows if r.view_m is not None and r.view_m <= m}
        assert prev <= cur
    assert info["by_m"][4]["view_by_k"] == {1: 3, 2: 1, 3: 1}


def test_an_upper_bound_never_selects_but_keeps_the_v1_anchor():
    r = row(1, 1, (0.99, 0.995, 1.0, 1.0), cand=True)
    r.p_source = ex.SRC_UPPER_BOUND
    assert ex.eligibility(r, 1).startswith("P(S ≤ m) solo acotada") and ex.eligibility(r, 1, allow_bound=True) is None
    ex.select_views([r], alpha=0.10, lfdr_max=0.20)
    assert r.selected == [2] and r.view_m == 2


def test_select_views_without_anchor_recomputes_m2():
    rows = [row(1, 1, (0.95, 0.99, 1.0, 1.0), cand=False), row(2, 2, (0.0, 0.5, 0.9, 1.0), cand=True)]
    ex.select_views(rows, alpha=0.10, lfdr_max=0.20, anchor_m2=False)
    assert rows[0].selected == [1, 2, 3, 4] and rows[1].selected == [3, 4]


def test_select_views_fdr_limits_the_set():
    # m = 3, alpha 0.10 and no local cap: lfdr 0.02, 0.05, 0.10, 0.30 -> running means .02 .035 .057 .1175 -> 3
    rows = [row(i, 2, (0.0, 0.0, p, 1.0)) for i, p in enumerate((0.98, 0.95, 0.90, 0.70), 1)]
    info = ex.select_views(rows, alpha=0.10, lfdr_max=1.0)
    assert info["by_m"][3]["n_selected"] == 3 and [r.view_m for r in rows] == [3, 3, 3, 4]


def test_score_m_is_band_plus_value():
    r = row(1, 2, (0.0, 0.5, 0.995, 1.0), value=0.4312)
    assert r.score_m(3, EDGES) == pytest.approx(5.4312)
    assert r.score_m(2, EDGES) == pytest.approx(0.4312)  # lfdr 0.5: no band


# ── posterior rebuilt from a persisted breakdown ─────────────────────────────
def _stored(k=1, units=(), pending_units=None, js=0):
    return {"n_suppliers": k, "rho": 0.88, "lam": 0.036, "n_listings_eligible": 1, "ineligible_reason": None,
            "pending": {"units": [{"q": q, "new_suppliers": n} for q, n in units],
                        "pending_units": len(units) if pending_units is None else pending_units,
                        "judged_same_suppliers": js}}


PARAMS = {"prior": {"form": "1 + NegBin(r, mu)", "r": 0.143096, "mu": 0.45966, "method": "mle"}, "pi": 0.6897,
          "smax": 192, "error_model": "explicit", "min_listings": 1, "price_min_cop": 1000.0}


def test_posterior_from_breakdown_reproduces_the_scoring_posterior():
    model = ex.StoredModel.from_params(PARAMS)
    bd = _stored(k=2, units=[(0.25, 1), (0.1, 3)])
    post, complete = ex.posterior_from_breakdown(bd, model)
    direct = st.posterior_s(2, model.prior, 0.88, 0.036, 0.6897, pending_q=[0.25, 0.1], pending_size=[1, 3],
                            smax=192)
    assert complete and st.p_le(post) == pytest.approx(st.p_le(direct))
    r = ex.row_from_stored(7, bd, is_candidate=False, p_low_stored=round(st.p_low_saturation(direct), 6),
                           model=model, cfg=PARAMS, price_ok=True)
    # with intruders (lam > 0) a 2-supplier cluster can be one real supplier: the interval may start at 1
    assert r.p_source == ex.SRC_BREAKDOWN and r.k == 2 and r.s_ci90[0] >= 1 and r.s_ci90[1] >= 2
    assert r.p_le[2] == pytest.approx(st.p_low_saturation(direct), abs=1e-6)


def test_truncated_units_give_an_upper_bound():
    model = ex.StoredModel.from_params(PARAMS)
    units = [(0.2, 1)] * 10
    full = st.posterior_s(1, model.prior, 0.88, 0.036, 0.6897, pending_q=[0.2] * 12, pending_size=[1] * 12,
                          smax=192)
    bd = _stored(k=1, units=units, pending_units=12)
    post, complete = ex.posterior_from_breakdown(bd, model)
    assert not complete
    for m in ex.M_VALUES:
        assert st.p_le(post)[m] >= st.p_le(full)[m] - 1e-12
    r = ex.row_from_stored(8, bd, is_candidate=False, p_low_stored=st.p_low_saturation(full), model=model,
                           cfg=PARAMS)
    assert r.p_source == ex.SRC_UPPER_BOUND
    assert r.p_le[2] == pytest.approx(st.p_low_saturation(full))  # the stored P(S <= 2) is exact
    assert r.p_le[1] <= r.p_le[2] <= r.p_le[3]


def test_base_reason_from_breakdown():
    assert ex.base_reason_from_breakdown(_stored(k=0), PARAMS) == "sin listados vendibles activos"
    bd = _stored(k=3)
    bd["ineligible_reason"] = "3 proveedores (> 2)"  # hides the price check of v1
    assert ex.base_reason_from_breakdown(bd, PARAMS, price_ok=True) is None
    assert ex.base_reason_from_breakdown(bd, PARAMS, price_ok=False).startswith("precio de venta no plausible")


def test_private_inventory_rotation():
    inv = te.summarize_private_inventory([
        {"user_id": 5, "stock": 10, "last_quantity_separed": 100},  # 90 units left
        {"user_id": 6, "stock": 50, "last_quantity_separed": 20},   # more stock than separated: 0
        {"user_id": 9, "stock": 3, "last_quantity_separed": 3},     # the supplier itself: ignored
    ], supplier_id=9)
    assert inv.n_users == 2 and inv.entries == 2 and inv.stock == 60 and inv.rotation == 90
    assert (inv + inv).rotation == 180


# ── database ─────────────────────────────────────────────────────────────────
def _score(**kw):
    call_command("score_winners_v2", "--build", BUILD, "--prior-source", "title_core", "--alpha", "0.9",
                 "--lfdr-max", "1.0", **kw)


def _rows():
    return {w.cluster_id: w for w in WinnerV2.objects.filter(build_version=BUILD)}


@pytest.mark.django_db
def test_explorer_writes_its_columns_and_m2_is_the_candidate_list(build):  # noqa: F811
    from saturation_engine.models import Product

    p = Product.objects.get(pk=106)
    p.raw_data = {**p.raw_data, "private_product_inventories": [
        {"user_id": 77, "stock": 5, "last_quantity_separed": 25}, {"user_id": 78, "stock": 0}]}
    p.save(update_fields=["raw_data"])
    _score(ranking="ranking-v2m", explorer=True)
    w = _rows()
    a, b, f = (w[build[k].cluster_id] for k in "ABF")
    assert a.explorer_version == ex.EXPLORER_VERSION and a.p_le2 == pytest.approx(a.p_low_saturation)
    assert a.p_le1 <= a.p_le2 <= a.p_le3 <= a.p_le4
    # the m = 2 view is exactly the v1 candidates (plus what m = 1 adds, nothing here)
    assert {c for c, x in w.items() if x.sat_view_m is not None and x.sat_view_m <= 2} == \
        {c for c, x in w.items() if x.is_candidate}
    # candidate A reuses the ranking gate: gate_passed == is_deliverable
    assert a.gate_passed is True and a.is_deliverable is True and a.value_sale_price == 60000
    assert b.gate_passed is False and "precio_bajo" in b.explorer_breakdown["gate"]["failed"]
    # F: 3 suppliers, never a v1 candidate; the gate was evaluated anyway and it can enter the view m = 3
    assert not f.is_candidate and f.gate_passed is True and f.explorer_breakdown["gate"]["source"].startswith(
        "computed")
    assert f.sat_view_m in (3, 4, None) and f.p_le3 is not None
    assert f.explorer_breakdown["not_eligible"]["2"] == "3 proveedores (> 2)"
    # demand hint: 2 users, 20 units out; never the user ids
    assert f.demand_users == 2 and f.demand_units == 20 and "77" not in str(f.explorer_breakdown)
    assert a.explorer_breakdown["s_ci90"][0] >= 1
    assert a.breakdown["p_le"]["2"] == pytest.approx(a.p_low_saturation)
    # a v1 rescore without --explorer clears the columns (they would describe another scoring)
    _score()
    assert not WinnerV2.objects.filter(build_version=BUILD).exclude(explorer_version=None).exists()


@pytest.mark.django_db
def test_explorer_only_touches_only_its_columns(build):  # noqa: F811
    _score(ranking="ranking-v2m")
    frozen = {x["id"]: x for x in WinnerV2.objects.filter(build_version=BUILD).values()}
    _score(explorer_only=True)
    after = {x["id"]: x for x in WinnerV2.objects.filter(build_version=BUILD).values()}
    cols = set(ex.EXPLORER_FIELDS)
    for pk, r in after.items():
        assert {k: v for k, v in r.items() if k not in cols} == {k: v for k, v in frozen[pk].items() if k not in cols}
    w = _rows()
    a, f = w[build["A"].cluster_id], w[build["F"].cluster_id]
    assert a.explorer_version == ex.EXPLORER_VERSION and a.p_le2 == pytest.approx(a.p_low_saturation)
    assert a.explorer_breakdown["p_source"] == ex.SRC_BREAKDOWN
    assert {c for c, x in w.items() if x.sat_view_m is not None and x.sat_view_m <= 2} == \
        {c for c, x in w.items() if x.is_candidate}
    assert f.gate_passed is True and f.p_le3 is not None
    # the rebuilt posterior equals the one of a scoring run with --explorer
    p_only = {c: (x.p_le1, x.p_le3, x.p_le4) for c, x in w.items() if x.p_le1 is not None}
    _score(ranking="ranking-v2m", explorer=True)
    for c, x in _rows().items():
        if c in p_only:
            assert (x.p_le1, x.p_le3, x.p_le4) == pytest.approx(p_only[c], abs=1e-4)


@pytest.mark.django_db
def test_explorer_only_rescores_truncated_clusters_with_the_build_parameters(build):  # noqa: F811
    _score(ranking="ranking-v2m")
    a = WinnerV2.objects.get(cluster_id=build["A"].cluster_id)
    # pretend the stored pending units were truncated (more units than stored): only a bound, so it is re-scored
    bd = dict(a.breakdown)
    bd["pending"] = {**bd["pending"], "pending_units": 12}
    WinnerV2.objects.filter(pk=a.pk).update(breakdown=bd)
    _score(explorer_only=True)
    a = WinnerV2.objects.get(pk=a.pk)
    assert a.explorer_breakdown["p_source"] == ex.SRC_RELOADED
    assert a.explorer_breakdown["p"]["k_reloaded"] == 1
    # the build's P(S <= 2) stays the reference; the re-scored one equals it here (nothing changed since)
    assert a.p_le2 == pytest.approx(a.p_low_saturation)
    assert a.explorer_breakdown["p"]["p_le2_reloaded"] == pytest.approx(a.p_low_saturation, abs=1e-4)
    assert a.p_le1 <= a.p_le2 <= a.p_le3


@pytest.mark.django_db
def test_explorer_only_dry_run_and_errors(build):  # noqa: F811
    with pytest.raises(CommandError):
        _score(explorer_only=True)  # nothing scored yet
    _score()
    _score(explorer_only=True, dry_run=True)
    assert not WinnerV2.objects.filter(build_version=BUILD).exclude(explorer_version=None).exists()
    with pytest.raises(CommandError):
        _score(explorer_only=True, rebuild=True)
