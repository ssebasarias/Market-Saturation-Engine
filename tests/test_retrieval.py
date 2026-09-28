"""Pure (no-DB) tests for saturation_engine/services/retrieval.py."""

from __future__ import annotations

import math

import numpy as np
import pytest

from saturation_engine.services import retrieval as r


def _unit(rows):
    m = np.asarray(rows, dtype=np.float32)
    return m / np.linalg.norm(m, axis=1, keepdims=True)


def _brute_knn(m, k, groups=None, cross_only=False, same_only=False):
    s = m @ m.T
    n = len(m)
    out = []
    for i in range(n):
        cand = []
        for j in range(n):
            if i == j:
                continue
            if cross_only and groups[i] == groups[j]:
                continue
            if same_only and groups[i] != groups[j]:
                continue
            cand.append((-s[i, j], j))
        cand.sort()
        out.append([j for _, j in cand[:k]])
    return out


# ---------------------------------------------------------------- l2 / knn
def test_l2_normalize_rows_and_zero_rows():
    m = r.l2_normalize(np.array([[3.0, 4.0], [0.0, 0.0]]))
    assert m.dtype == np.float32
    np.testing.assert_allclose(m[0], [0.6, 0.8], rtol=1e-6)
    np.testing.assert_allclose(m[1], [0.0, 0.0])


@pytest.mark.parametrize("chunk", [1, 3, 64])
def test_knn_cosine_matches_brute_force(chunk):
    rng = np.random.default_rng(0)
    m = r.l2_normalize(rng.normal(size=(40, 8)))
    idx, sims = r.knn_cosine(m, k=5, chunk=chunk)
    assert idx.shape == (40, 5) and sims.shape == (40, 5)
    brute = _brute_knn(m, 5)
    for i in range(40):
        assert list(idx[i]) == brute[i]
        assert i not in idx[i]  # self excluded
        np.testing.assert_allclose(sims[i], (m[i] @ m[idx[i]].T), rtol=1e-5)
        assert np.all(np.diff(sims[i]) <= 1e-7)  # sorted desc


def test_knn_cosine_pads_when_k_exceeds_population():
    m = _unit([[1, 0], [0.9, 0.1], [0, 1]])
    idx, sims = r.knn_cosine(m, k=5)
    assert idx.shape == (3, 5)
    assert list(idx[0][:2]) == [1, 2]
    assert list(idx[0][2:]) == [-1, -1, -1]
    assert np.all(np.isneginf(sims[0][2:]))


def test_knn_cosine_excludes_same_group():
    rng = np.random.default_rng(1)
    m = r.l2_normalize(rng.normal(size=(30, 6)))
    groups = np.array([i % 4 for i in range(30)])
    idx, _ = r.knn_cosine(m, k=4, chunk=7, groups=groups, exclude_same_group=True)
    brute = _brute_knn(m, 4, groups, cross_only=True)
    for i in range(30):
        assert list(idx[i]) == brute[i]
        assert all(groups[j] != groups[i] for j in idx[i])


def test_knn_within_groups_only_same_group():
    rng = np.random.default_rng(2)
    m = r.l2_normalize(rng.normal(size=(25, 6)))
    groups = np.array([i % 3 for i in range(25)])
    groups[24] = 99  # singleton group -> no neighbours
    idx, sims = r.knn_within_groups(m, groups, k=3)
    brute = _brute_knn(m, 3, groups, same_only=True)
    for i in range(24):
        assert list(idx[i]) == brute[i]
    assert list(idx[24]) == [-1, -1, -1]
    assert np.all(np.isneginf(sims[24]))


# ---------------------------------------------------------------- edges / ranks / mutual
def test_knn_edges_filters_threshold_and_padding_with_1_based_ranks():
    idx = np.array([[2, 1, -1], [0, 2, -1], [0, 1, -1]])
    sims = np.array(
        [[0.95, 0.70, -np.inf], [0.90, 0.85, -np.inf], [0.95, 0.85, -np.inf]], dtype=np.float32
    )
    src, dst, rank, sim = r.knn_edges(idx, sims, min_sim=0.80)
    got = sorted(zip(src.tolist(), dst.tolist(), rank.tolist()))
    assert got == [(0, 2, 1), (1, 0, 1), (1, 2, 2), (2, 0, 1), (2, 1, 2)]
    assert sim.dtype == np.float32


def test_knn_edges_keep_top_keeps_first_neighbours_below_the_floor_but_never_padding():
    # D-461 / D-510: the first neighbours stay whatever their cosine; the floor still filters the rest
    idx = np.array([[2, 1, -1], [0, 2, -1], [-1, -1, -1]])
    sims = np.array(
        [[0.60, 0.95, -np.inf], [0.50, 0.40, -np.inf], [-np.inf, -np.inf, -np.inf]], dtype=np.float32
    )
    src, dst, rank, _ = r.knn_edges(idx, sims, min_sim=0.80, keep_top=1)
    assert sorted(zip(src.tolist(), dst.tolist(), rank.tolist())) == [(0, 1, 2), (0, 2, 1), (1, 0, 1)]
    src, dst, rank, _ = r.knn_edges(idx, sims, min_sim=0.80, keep_top=5)  # larger than k: all real neighbours
    assert sorted(zip(src.tolist(), dst.tolist(), rank.tolist())) == [(0, 1, 2), (0, 2, 1), (1, 0, 1), (1, 2, 2)]
    src, _, _, _ = r.knn_edges(idx, sims, min_sim=0.80)  # default: rv2.3 behaviour
    assert src.tolist() == [0]


def test_undirected_lane_ranks_and_mutual():
    # directed edges: 5->9 rank1, 9->5 rank3 (mutual); 5->7 rank2 (one way);
    # 12->3 rank1 (one way, reversed order).
    src = np.array([5, 9, 5, 12])
    dst = np.array([9, 5, 7, 3])
    rank = np.array([1, 3, 2, 1])
    lane = r.undirected_lane(src, dst, rank)
    rows = {
        (int(a), int(b)): (int(x), int(y))
        for a, b, x, y in zip(lane.lo, lane.hi, lane.rank_ab, lane.rank_ba)
    }
    assert rows == {(5, 9): (1, 3), (5, 7): (2, 0), (3, 12): (0, 1)}
    mutual = {(int(a), int(b)): bool(m) for a, b, m in zip(lane.lo, lane.hi, lane.mutual)}
    assert mutual == {(5, 9): True, (5, 7): False, (3, 12): False}
    assert all(lane.lo < lane.hi)


def test_min_rank_ignores_absent_zero():
    a = np.array([0, 3, 2, 0], dtype=np.int32)
    b = np.array([0, 1, 0, 5], dtype=np.int32)
    np.testing.assert_array_equal(r.min_rank(a, b), [0, 1, 2, 5])


def test_pair_keys_roundtrip_and_canonical_order():
    lo, hi = r.canonical(np.array([7, 2, 5]), np.array([3, 9, 6]))
    np.testing.assert_array_equal(lo, [3, 2, 5])
    np.testing.assert_array_equal(hi, [7, 9, 6])
    keys = r.pair_key(lo, hi)
    lo2, hi2 = r.split_key(keys)
    np.testing.assert_array_equal(lo2, lo)
    np.testing.assert_array_equal(hi2, hi)


# ---------------------------------------------------------------- lanes merge / dedup
def test_merge_lanes_dedups_pairs_regardless_of_direction():
    lanes = {
        "visual_knn": r.undirected_lane(np.array([1, 2]), np.array([2, 1]), np.array([1, 4])),
        "title_knn_minilm": r.undirected_lane(np.array([2, 3]), np.array([1, 1]), np.array([2, 1])),
        "title_core_exact": r.plain_lane(np.array([3]), np.array([1])),
    }
    merged = r.merge_lanes(lanes)
    pairs = list(zip(merged.lo.tolist(), merged.hi.tolist()))
    assert pairs == [(1, 2), (1, 3)]
    assert merged.lane_names(0) == ["title_knn_minilm", "visual_knn"]
    assert merged.lane_names(1) == ["title_core_exact", "title_knn_minilm"]
    assert merged.ranks["visual_knn"][0].tolist() == [1, 4]  # (rank_ab, rank_ba) of pair 0
    assert merged.ranks["title_knn_minilm"][0].tolist() == [0, 2]
    assert merged.ranks["title_knn_minilm"][1].tolist() == [0, 1]


# ---------------------------------------------------------------- exact title_core lane
def test_group_pairs_all_pairs_within_identical_keys_with_cap():
    keys = np.array(["a", "b", "a", "c", "a", "b", "d", "d", "d", "d"], dtype=object)
    lo, hi = r.group_pairs(keys, max_group=3)
    got = sorted(zip(lo.tolist(), hi.tolist()))
    # "a" -> (0,2),(0,4),(2,4); "b" -> (1,5); "d" has 4 members > cap -> skipped
    assert got == [(0, 2), (0, 4), (1, 5), (2, 4)]


# ---------------------------------------------------------------- hashes
def test_hamming_matrix_popcount():
    a = np.array([0b1011, 0], dtype=np.uint64)
    b = np.array([0b0001, 0xFFFFFFFFFFFFFFFF], dtype=np.uint64)
    np.testing.assert_array_equal(r.hamming_matrix(a, b), [[2, 61], [1, 64]])


def test_signed_bigint_hashes_are_reinterpreted_as_uint64():
    signed = np.array([-1, 5], dtype=np.int64)
    u = r.as_uint64(signed)
    assert u.dtype == np.uint64
    assert int(u[0]) == 0xFFFFFFFFFFFFFFFF and int(u[1]) == 5


def test_hash_pairs_min_hamming_between_different_owners_and_hub_filter():
    owners = np.array([10, 10, 20, 30, 40, 50, 60, 70])
    h = np.array(
        [0b0000, 0b1111_0000, 0b0001, 0b1111_0001, 0xFF00FF00, 0xFF00FF01, 0xFF00FF03, 0xFF00FF07],
        dtype=np.uint64,
    )
    lo, hi, dist = r.hash_pairs(h, owners, max_hamming=2, hub_max_products=10, chunk=3)
    got = {(int(a), int(b)): int(d) for a, b, d in zip(lo, hi, dist)}
    # 10~20 via img0/img2 (1); 10~30 via img1/img3 (1); img2 vs img3 = 4 -> no 20~30
    assert got[(10, 20)] == 1 and got[(10, 30)] == 1
    assert (20, 30) not in got
    assert got[(40, 50)] == 1 and got[(40, 60)] == 2 and got[(50, 60)] == 1 and got[(60, 70)] == 1
    # hub filter: an image matching more than hub_max_products other products is ignored
    lo, hi, dist = r.hash_pairs(h, owners, max_hamming=2, hub_max_products=2, chunk=3)
    got = {(int(a), int(b)) for a, b in zip(lo, hi)}
    assert (40, 60) not in got and (50, 60) not in got  # images 5 and 6 match 3 products
    assert (10, 20) in got


# ---------------------------------------------------------------- scalar signals
def test_token_jaccard():
    assert r.token_jaccard("organizador de huevos", "organizador huevos") == pytest.approx(2 / 3)
    assert r.token_jaccard("a b", "a b") == 1.0
    assert r.token_jaccard("", "a") is None
    assert r.token_jaccard(None, "a") is None


def test_token_jaccard_many_matches_scalar():
    a = ["reloj naviforce", "x y z", ""]
    b = ["reloj casio", "x y z", "q"]
    out = r.token_jaccard_many(a, b)
    assert out[0] == pytest.approx(1 / 3)
    assert out[1] == 1.0
    assert math.isnan(out[2])


def test_price_ratio():
    pa = np.array([10000.0, 20000.0, np.nan, 0.0, 5.0])
    pb = np.array([20000.0, 10000.0, 100.0, 10.0, 5.0])
    out = r.price_ratio(pa, pb)
    np.testing.assert_allclose(out[:2], [0.5, 0.5])
    assert math.isnan(out[2]) and math.isnan(out[3])
    assert out[4] == 1.0


def test_row_cosines_with_missing_rows():
    m = _unit([[1, 0], [0, 1], [1, 1]])
    row_of = np.array([0, -1, 1, 2])  # item 1 has no vector
    out = r.row_cosines(m, row_of, np.array([0, 0, 2, 1]), np.array([2, 3, 3, 3]), chunk=2)
    np.testing.assert_allclose(out[0], 0.0, atol=1e-6)
    np.testing.assert_allclose(out[1], math.sqrt(0.5), rtol=1e-5)
    np.testing.assert_allclose(out[2], math.sqrt(0.5), rtol=1e-5)
    assert math.isnan(out[3])


def test_row_cosines_item_minus_one_is_nan_not_the_last_item():
    # rows_for() returns -1 for products outside the universe (retrieval_report probe):
    # numpy indexing would wrap -1 to the last item and report its cosine.
    m = _unit([[1, 0], [0, 1], [1, 0]])
    row_of = np.array([0, 1, 2])
    out = r.row_cosines(m, row_of, np.array([-1, 0]), np.array([0, -1]))
    assert math.isnan(out[0]) and math.isnan(out[1])


def test_group_reduce_pairs_unknown_entity_is_nan():
    items = _unit([[1, 0], [1, 0]])
    out = r.group_reduce_pairs(np.array([-1, 0]), np.array([0, 1]), np.array([0, 1]), np.array([1, 1]),
                               items, r.cosine_block, reduce="max")
    assert math.isnan(out[0]) and out[1] == pytest.approx(1.0)


# ---------------------------------------------------------------- per-item reductions (galleries)
def test_group_reduce_pairs_max_cosine_over_image_pairs():
    # product 0 has image rows 0,1; product 1 row 2; product 2 rows 3,4; product 3 none
    items = _unit([[1, 0], [0, 1], [0.6, 0.8], [1, 0.01], [-1, 0]])
    start = np.array([0, 2, 3, 5])
    count = np.array([2, 1, 2, 0])
    a = np.array([0, 0, 1, 0])
    b = np.array([1, 2, 2, 3])
    out = r.group_reduce_pairs(a, b, start, count, items, r.cosine_block, reduce="max")
    np.testing.assert_allclose(out[0], 0.8, rtol=1e-5)  # img1 . img2
    np.testing.assert_allclose(out[1], items[0] @ items[3], rtol=1e-5)
    np.testing.assert_allclose(out[2], items[2] @ items[3], rtol=1e-5)
    assert math.isnan(out[3])


def test_group_reduce_pairs_min_hamming():
    hashes = np.array([0b0000, 0b1111, 0b0111, 0b0001], dtype=np.uint64)
    start = np.array([0, 2, 4])
    count = np.array([2, 2, 0])
    out = r.group_reduce_pairs(
        np.array([0, 0]), np.array([1, 2]), start, count, hashes, r.hamming_matrix, reduce="min"
    )
    assert out[0] == 1  # 0b0000 vs 0b0001
    assert math.isnan(out[1])


def test_generic_hash_mask_degenerate_tiny_and_hub_images():
    x = 0x0F0F_0F0F_0F0F_0F0B
    h = r.as_uint64(np.array([
        -(2**63),             # 0x8000000000000000: flat image -> degenerate
        0,                    # degenerate
        -1,                   # all ones -> degenerate
        x, x, x,              # shared by products 1, 2, 3 -> hub when hub_max=2
        0x1234_5678_9ABC_DEF0, 0x1234_5678_9ABC_DEF0,  # same product twice -> 1 product
        0x0FF0_0FF0_1234_4321,  # tiny file
        0x0FF0_0FF0_1234_4321,  # unknown size -> kept
    ], dtype=np.int64))
    owners = np.array([9, 9, 9, 1, 2, 3, 4, 4, 5, 6])
    nbytes = np.array([50_000] * 8 + [900, -1])
    mask = r.generic_hash_mask(h, owners, nbytes, min_bytes=3000, hub_max_products=2)
    assert mask.tolist() == [True, True, True, True, True, True, False, False, True, False]
    mask = r.generic_hash_mask(h, owners, nbytes, min_bytes=3000, hub_max_products=3)
    assert mask[3:6].tolist() == [False, False, False]


# ----------------------------------------------------------------------------- threaded row blocks
@pytest.mark.parametrize("chunk", [7, 64, 300])
def test_knn_cosine_threads_do_not_change_the_result(monkeypatch, chunk):
    rng = np.random.default_rng(11)
    base = rng.normal(size=(40, 16))
    m = r.l2_normalize(np.repeat(base, 5, axis=0) + 0.01 * rng.normal(size=(200, 16)))
    m[10] = m[11] = m[12]  # exact ties
    groups = rng.integers(0, 9, size=200)
    monkeypatch.setattr(r, "TOPK_BLOCK_ROWS", 5)
    monkeypatch.setenv("MSE_RETRIEVAL_THREADS", "1")
    seq = r.knn_cosine(m, 12, chunk, groups=groups, exclude_same_group=True)
    monkeypatch.setenv("MSE_RETRIEVAL_THREADS", "4")
    par = r.knn_cosine(m, 12, chunk, groups=groups, exclude_same_group=True)
    assert np.array_equal(seq[0], par[0]) and np.array_equal(seq[1], par[1])
    # and both equal the single-block reference (the pre-D-29x implementation)
    sims = m @ m.T
    np.fill_diagonal(sims, -np.inf)
    sims[groups[:, None] == groups[None, :]] = -np.inf
    ref_idx, ref_val = r._topk_rows(sims, 12)
    np.testing.assert_allclose(par[1], ref_val, rtol=1e-5)  # BLAS may round a chunk differently
    assert (par[0] == ref_idx).mean() > 0.95  # ... which can swap near-ties


def test_hash_pairs_threads_do_not_change_the_result(monkeypatch):
    rng = np.random.default_rng(5)
    base = rng.integers(0, 2**63, size=30, dtype=np.int64).view(np.uint64)
    flips = np.uint64(1) << rng.integers(0, 64, size=300).astype(np.uint64)
    hashes = np.repeat(base, 10) ^ flips
    owners = rng.integers(0, 120, size=300)
    monkeypatch.setenv("MSE_RETRIEVAL_THREADS", "1")
    seq = r.hash_pairs(hashes, owners, max_hamming=3, hub_max_products=50, chunk=16)
    monkeypatch.setenv("MSE_RETRIEVAL_THREADS", "6")
    par = r.hash_pairs(hashes, owners, max_hamming=3, hub_max_products=50, chunk=16)
    assert len(seq[0]) > 0
    for a, b in zip(seq, par):
        assert np.array_equal(a, b)


def test_retrieval_threads_env(monkeypatch):
    monkeypatch.setenv("MSE_RETRIEVAL_THREADS", "3")
    assert r.retrieval_threads() == 3
    monkeypatch.setenv("MSE_RETRIEVAL_THREADS", "0")
    assert r.retrieval_threads() == 1
    monkeypatch.delenv("MSE_RETRIEVAL_THREADS")
    assert 1 <= r.retrieval_threads() <= 8
