"""Pure tests for ``saturation_engine.services.winners_v2.stats`` (no database).

Every expected number is derived by hand in the comments (closed forms for the
geometric prior of research 04 §2.2, or explicit sums over a 3-point prior).
"""

from __future__ import annotations

import numpy as np
import pytest

from saturation_engine.services.winners_v2 import stats as st


# ── helpers ───────────────────────────────────────────────────────────────────
def three_point_prior():
    # P(S=1)=0.5, P(S=2)=0.3, P(S=3)=0.2
    return st.Prior.from_pmf([0.0, 0.5, 0.3, 0.2])


def research_prior():
    # research 04 §2.2: S = 1 + Y, Y ~ NB(r=1, mu=2.5) (geometric, p = r/(r+mu) = 1/3.5)
    return st.Prior(r=1.0, mu=2.5)


# ── prior ─────────────────────────────────────────────────────────────────────
def test_prior_pmf_is_shifted_negative_binomial():
    pr = research_prior()
    pmf = pr.pmf(50)
    p = 1 / 3.5
    assert pmf[0] == 0.0
    assert pmf[1] == pytest.approx(p)  # Y = 0
    assert pmf[3] == pytest.approx(p * (1 - p) ** 2)  # Y = 2
    assert pmf.sum() == pytest.approx(1.0, abs=1e-6)


def test_prior_from_pmf_is_normalised_and_padded():
    pr = st.Prior.from_pmf([0, 2, 1, 1])
    pmf = pr.pmf(6)
    assert list(np.round(pmf, 6)) == [0, 0.5, 0.25, 0.25, 0, 0, 0]


# ── research 04 §2.2 table (sampling layer only: rho=1, lam=0) ───────────────
@pytest.mark.parametrize(
    "pi, k, p_low, e_s",
    [
        # x = (1-p)(1-pi); k=1: P(S<=2) = (1-x)^2 (1+2x), E[S] = (1+x)/(1-x)
        (0.5, 1, 0.708455, 2.111111),  # x = 0.357143
        (0.9, 1, 0.985423, 1.153846),  # x = 0.071429
        (0.115, 1, 0.306404, None),  # x = 0.632143 (table: 0.31)
        # k=2: S-2 ~ NB(3, 1-x) -> P(S=2) = (1-x)^3, E[S] = 2 + 3x/(1-x)
        (0.5, 2, 0.265668, 3.666667),
    ],
)
def test_posterior_reproduces_research_table(pi, k, p_low, e_s):
    post = st.posterior_s(k, research_prior(), rho=1.0, lam=0.0, pi=pi)
    assert st.p_low_saturation(post) == pytest.approx(p_low, abs=1e-5)
    if e_s is not None:
        assert post.mean() == pytest.approx(e_s, abs=1e-4)


# ── clustering-error layer (anchored K~ = 1 + Binom(K-1, rho) + Poisson(lam)) ─
def test_posterior_undermerge_singleton():
    # K~=1: L(K) = (1-rho)^(K-1) = 1, 0.25, 0.0625 -> post ∝ 0.5, 0.075, 0.0125
    post = st.posterior_s(1, three_point_prior(), rho=0.75, lam=0.0, pi=1.0)
    assert st.p_low_saturation(post) == pytest.approx(0.575 / 0.5875, abs=1e-9)  # 0.978723
    # P(S=1) = 0.5/0.5875 = 0.851 -> the 85 % bound is 1, the 90 % bound is 2
    assert st.s_upper(post, 0.85) == 1
    assert st.s_upper(post, 0.90) == 2


def test_posterior_undermerge_pair():
    # K~=2: L = 0, rho, 2 rho (1-rho) = 0, 0.75, 0.375 -> post ∝ 0, 0.225, 0.075
    post = st.posterior_s(2, three_point_prior(), rho=0.75, lam=0.0, pi=1.0)
    assert st.p_low_saturation(post) == pytest.approx(0.75, abs=1e-9)
    assert st.s_upper(post, 0.90) == 3
    assert st.s_upper(post, 0.70) == 2


def test_posterior_with_intruders():
    # lam=0.1, K~=2:
    #   L(1) = Pois(1)·1                       = 0.1 e^-0.1           = 0.0904837
    #   L(2) = e^-0.1 (0.75 + 0.1·0.25)        = 0.904837·0.775       = 0.7012489
    #   L(3) = e^-0.1 (0.375 + 0.1·0.0625)     = 0.904837·0.38125     = 0.3449691
    # post ∝ 0.0452419, 0.2103747, 0.0689938 -> P(S<=2) = 0.2556166/0.3246104
    post = st.posterior_s(2, three_point_prior(), rho=0.75, lam=0.1, pi=1.0)
    assert st.p_low_saturation(post) == pytest.approx(0.787457, abs=1e-5)


def test_intruders_give_three_supplier_clusters_a_small_chance():
    post = st.posterior_s(3, three_point_prior(), rho=0.9, lam=0.05, pi=1.0)
    assert 0.0 < st.p_low_saturation(post) < 0.1
    post0 = st.posterior_s(3, three_point_prior(), rho=0.9, lam=0.0, pi=1.0)
    assert st.p_low_saturation(post0) == pytest.approx(0.0, abs=1e-12)


def test_lower_recall_lowers_p_low():
    pr = research_prior()
    hi = st.p_low_saturation(st.posterior_s(2, pr, rho=0.92, lam=0.05, pi=1.0))
    lo = st.p_low_saturation(st.posterior_s(2, pr, rho=0.60, lam=0.05, pi=1.0))
    assert lo < hi


def test_posterior_rejects_invalid_input():
    with pytest.raises(ValueError):
        st.posterior_s(0, research_prior(), rho=0.9, lam=0.0, pi=1.0)
    with pytest.raises(ValueError):
        st.posterior_s(1, research_prior(), rho=0.9, lam=0.0, pi=0.0)


# ── pending candidates: mixture over D ────────────────────────────────────────
def test_extra_suppliers_pmf_weighted_poisson_binomial():
    assert list(np.round(st.extra_suppliers_pmf([0.5, 0.5], [1, 1]), 6)) == [0.25, 0.5, 0.25]
    # one unit of size 2 with q=0.3 -> D in {0, 2}
    assert list(np.round(st.extra_suppliers_pmf([0.3], [2]), 6)) == [0.7, 0.0, 0.3]
    assert list(st.extra_suppliers_pmf([], [])) == [1.0]


def test_pending_candidates_mix_posteriors():
    pr = three_point_prior()
    # rho=1, lam=0 -> K~ = S exactly; k=1
    one = st.posterior_s(1, pr, rho=1.0, lam=0.0, pi=1.0, pending_q=[0.3], pending_size=[1])
    assert st.p_low_saturation(one) == pytest.approx(1.0)  # 1 + D <= 2 always
    two = st.posterior_s(1, pr, rho=1.0, lam=0.0, pi=1.0, pending_q=[0.3, 0.3], pending_size=[1, 1])
    assert st.p_low_saturation(two) == pytest.approx(0.91)  # P(D=2) = 0.09
    big = st.posterior_s(1, pr, rho=1.0, lam=0.0, pi=1.0, pending_q=[0.3], pending_size=[2])
    assert st.p_low_saturation(big) == pytest.approx(0.7)  # fragment of a 2-supplier cluster


def test_p_low_lower_bound_is_conservative():
    pr = research_prior()
    kw = dict(rho=0.92, lam=0.05, pi=1.0, pending_q=[0.1, 0.6], pending_size=[1, 1])
    p = st.p_low_saturation(st.posterior_s(2, pr, **kw))
    lb = st.p_low_lower_bound(2, pr, **kw)
    assert 0.0 <= lb < p


def test_pessimistic_parameters():
    rho_lo, q_hi = st.pessimistic_parameters(0.92, [0.1, 0.6])
    assert rho_lo < 0.92
    assert all(h > q for h, q in zip(q_hi, [0.1, 0.6]))
    assert all(0 < h < 1 for h in q_hi)
    # certain inputs stay certain
    assert st.pessimistic_parameters(1.0, [0.0, 1.0]) == (1.0, [0.0, 1.0])


# ── s_upper ───────────────────────────────────────────────────────────────────
def test_s_upper_quantile_of_discrete_posterior():
    post = st.Posterior(np.array([0.0, 0.5, 0.3, 0.15, 0.05]))
    assert st.s_upper(post, 0.5) == 1
    assert st.s_upper(post, 0.8) == 2
    assert st.s_upper(post, 0.9) == 3
    assert st.s_upper(post, 0.99) == 4


# ── prior fitting ─────────────────────────────────────────────────────────────
def test_fit_prior_moments_without_errors():
    # Y = k-1 = [0,0,0,1,2]: mean 0.6, population var 0.64 -> r = 0.36 / 0.04 = 9
    pr = st.fit_prior([1, 1, 1, 2, 3], method="moments")
    assert pr.mu == pytest.approx(0.6)
    assert pr.r == pytest.approx(9.0)


def test_fit_prior_moments_deconvolves_error_model():
    # m = 0.6, v = 0.64, rho = 0.8, lam = 0.1
    # mu = (m - lam)/rho = 0.625 ; var_Y = (v - lam - rho(1-rho) mu)/rho^2 = 0.44/0.64 = 0.6875
    # r = mu^2 / (var_Y - mu) = 0.390625 / 0.0625 = 6.25
    pr = st.fit_prior([1, 1, 1, 2, 3], rho=0.8, lam=0.1, method="moments")
    assert pr.mu == pytest.approx(0.625)
    assert pr.r == pytest.approx(6.25)


def test_fit_prior_moments_underdispersed_caps_r():
    pr = st.fit_prior([1, 2, 1, 2], method="moments")  # var 0.25 < mean 0.5 -> Poisson limit
    assert pr.r == st.R_MAX


def test_fit_prior_mle_recovers_parameters():
    rng = np.random.default_rng(7)
    r, mu = 0.5, 1.5
    y = rng.negative_binomial(r, r / (r + mu), size=20000)
    pr = st.fit_prior(1 + y, method="mle")
    assert pr.r == pytest.approx(r, rel=0.12)
    assert pr.mu == pytest.approx(mu, rel=0.05)
    assert pr.method == "mle" and pr.n_obs == 20000


def test_fit_prior_mle_deconvolves_undermerging():
    rng = np.random.default_rng(11)
    r, mu, rho, lam = 0.8, 2.0, 0.8, 0.05
    y = rng.negative_binomial(r, r / (r + mu), size=20000)
    k = 1 + rng.binomial(y, rho) + rng.poisson(lam, size=y.size)
    naive = st.fit_prior(k, method="mle")
    pr = st.fit_prior(k, rho=rho, lam=lam, method="mle")
    assert pr.mu == pytest.approx(mu, rel=0.08)
    assert naive.mu < pr.mu  # ignoring under-merging underestimates the supplier count


def test_fit_prior_small_sample_is_finite():
    pr = st.fit_prior([1] * 10 + [2, 2, 5], method="mle")
    assert st.R_MIN <= pr.r <= st.R_MAX and st.MU_MIN <= pr.mu <= st.MU_MAX


def test_fit_prior_needs_observations():
    with pytest.raises(ValueError):
        st.fit_prior([])


# ── Bayesian FDR ──────────────────────────────────────────────────────────────
def test_bayes_fdr_select_hand_example():
    # sorted lfdr 0.01, 0.05, 0.10, 0.20, 0.50 -> running means 0.01, 0.03, 0.053, 0.09, 0.172
    p = [0.8, 0.5, 0.99, 0.9, 0.95]
    sel = st.bayes_fdr_select(p, alpha=0.10)
    assert sel.selected.tolist() == [True, False, True, True, True]
    assert sel.n_selected == 4
    assert sel.fdr == pytest.approx(0.09)
    assert sel.p_cutoff == pytest.approx(0.8)


def test_bayes_fdr_select_local_cap():
    # same example; lfdr_max = 0.15 also drops p = 0.8 (lfdr 0.2): prefix of 3, mean lfdr 0.0533
    sel = st.bayes_fdr_select([0.8, 0.5, 0.99, 0.9, 0.95], alpha=0.10, lfdr_max=0.15)
    assert sel.selected.tolist() == [False, False, True, True, True]
    assert sel.fdr == pytest.approx(0.16 / 3)
    assert sel.p_cutoff == pytest.approx(0.9)


def test_bayes_fdr_select_empty_and_strict():
    assert st.bayes_fdr_select([], 0.1).n_selected == 0
    sel = st.bayes_fdr_select([0.5, 0.6], alpha=0.1)
    assert sel.n_selected == 0 and sel.p_cutoff is None


# ── margin, score, status ─────────────────────────────────────────────────────
def test_margin_est_median_of_clipped_fractions():
    members = [(10000, 20000), (15000, 20000), (None, 20000), (30000, 20000), (5000, None)]
    # 0.5, 0.25, skip, clip(-0.5)=0, skip -> median(0.5, 0.25, 0) = 0.25
    assert st.margin_est(members) == pytest.approx(0.25)
    assert st.margin_est([(None, None)]) is None
    assert st.margin_est([]) is None


def test_margin_est_plausibility_filter():
    # sale 1 COP (placeholder) and sale < 10 % of suggested are dropped; sugg < sale stays as 0
    members = [(1, 127000), (5000, 100000), (20000, 50000), (60000, 50000)]
    assert st.margin_est(members) == pytest.approx((0.95 + 0.6) / 2)  # median(0.99999, 0.95, 0.6, 0)
    assert st.margin_est(members, min_price=1000, max_margin=0.90) == pytest.approx(0.3)  # median(0.6, 0)
    assert st.margin_est([(1, 127000)], min_price=1000) is None


def test_wilson_like_rank_key_is_primarily_the_lower_bound():
    hi_p_low_margin = st.wilson_like_rank_key(0.97, margin=0.0, in_stock=False)
    lo_p_high_margin = st.wilson_like_rank_key(0.94, margin=1.0, in_stock=True)
    assert hi_p_low_margin > lo_p_high_margin
    # 0.965 (risk 3.5 %) never ties with 0.9986 (risk 0.14 %)
    assert st.wilson_like_rank_key(0.9986, 0.0, False) > st.wilson_like_rank_key(0.965, 0.7, True)
    # inside the same bucket [0.99, 0.995) the margin decides, then stock
    assert st.wilson_like_rank_key(0.991, 0.6, False) > st.wilson_like_rank_key(0.994, 0.3, False)
    assert st.wilson_like_rank_key(0.991, 0.3, True) > st.wilson_like_rank_key(0.991, 0.3, False)
    # margins above the 0.70 cap do not beat each other
    assert st.wilson_like_rank_key(0.991, 0.9, False) == st.wilson_like_rank_key(0.991, 0.7, False)
    assert 0.0 <= st.wilson_like_rank_key(1.0, 1.0, True) < 1.0
    assert st.wilson_like_rank_key(0.0, None, None) == 0.0
    # hand value: bucket [0.95, 0.98), tie = 0.8 * 0.35/0.70 + 0.2 = 0.6 -> 0.95 + 0.999*0.03*0.6
    assert st.wilson_like_rank_key(0.96, 0.35, True) == pytest.approx(0.95 + 0.999 * 0.03 * 0.6)


@pytest.mark.parametrize(
    "kw, status",
    [
        (dict(k=1, has_candidate_data=False), "UNVERIFIED"),
        (dict(k=1, has_candidate_data=False, n_pending_gray=2), "PENDING"),
        (dict(k=1, has_candidate_data=True), "VERIFIED"),
        (dict(k=2, has_candidate_data=True, n_pending_gray=3), "PENDING"),
        (dict(k=2, has_candidate_data=True, n_judged_same_suppliers=1), "REJECTED"),
        (dict(k=1, has_candidate_data=True, n_judged_same_suppliers=1), "VERIFIED"),
        (dict(k=1, has_candidate_data=True, n_judged_same_suppliers=2, n_pending_gray=1), "REJECTED"),
        (dict(k=3, has_candidate_data=True, n_judged_same_suppliers=1), "VERIFIED"),
    ],
)
def test_verification_status_rules(kw, status):
    assert st.verification_status(**kw) == status


# ── coverage (Good–Turing / Chao–Jost) ────────────────────────────────────────
def test_good_turing_coverage_and_chao1():
    counts = [1, 1, 1, 2, 2, 3]  # n = 10, f1 = 3, f2 = 2
    assert st.good_turing_coverage(counts) == pytest.approx(1 - 0.3 * 27 / 31)  # 0.738710
    assert st.chao1(counts) == pytest.approx(6 + 0.9 * 9 / 4)  # 8.025
    # f2 = 0 branch: n = 5, f1 = 2 -> f0 = (4/5) * 2 * 1 / 2 = 0.8
    assert st.chao1([1, 1, 3]) == pytest.approx(3 + 0.8)


def test_winner_score_v22_is_p_low_plus_bounded_bonuses():
    """H-153: the v2.1 bucketed key saturated (245 ties at 0.998999); v2.2 adds bounded bonuses to p_low."""
    import math

    base = dict(has_photo=True, n_listings=1, has_pairs=True, stock=100)
    s1, parts = st.winner_score(0.999493, 0.735336, **base)
    s2, _ = st.winner_score(0.999493, 0.777289, **base)
    assert s2 > s1  # margins above 0.70 no longer tie
    expected = (0.999493 + 0.02 * 0.735336 + 0.01 + 0.005 * math.log1p(1)
                + 0.001 * math.log1p(100) / math.log1p(10000))
    assert s1 == pytest.approx(expected)
    assert parts["version"] == "wv2.2" and parts["terms"]["no_pairs"] == 0.0
    assert parts["has_pairs"] is True and parts["n_listings"] == 1

    ref = st.winner_score(0.99, 0.5, **base)[0]
    assert st.winner_score(0.995, 0.5, **base)[0] > ref  # monotone in p_low
    assert st.winner_score(0.99, 0.6, **base)[0] > ref  # ... in the margin
    assert st.winner_score(0.99, 0.5, **dict(base, has_photo=False))[0] == pytest.approx(ref - 0.01)
    assert st.winner_score(0.99, 0.5, **dict(base, n_listings=3))[0] > ref
    assert st.winner_score(0.99, 0.5, **dict(base, stock=1000))[0] > ref
    assert st.winner_score(0.99, 0.5, **dict(base, has_pairs=False))[0] == pytest.approx(ref - 0.005)
    assert st.winner_score(0.99, 0.5, **dict(base, has_pairs=None))[0] == ref  # no pair table: no penalty
    # primarily p_low: 0.05 of probability beats every bonus together
    worst = st.winner_score(0.95, None, has_photo=False, n_listings=1, has_pairs=False)[0]
    best = st.winner_score(0.90, 1.0, has_photo=True, n_listings=10**6, has_pairs=True, stock=1e12)[0]
    assert worst > best
    top = st.winner_score(1.0, 5.0, has_photo=True, n_listings=10**6, has_pairs=True, stock=1e12)[0]
    assert 1.0 < top < st.SCORE_MAX == 1.05
    assert st.winner_score(None, None, has_photo=False, n_listings=0, has_pairs=False)[0] == 0.0
