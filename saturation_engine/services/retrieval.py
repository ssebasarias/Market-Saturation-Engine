"""Retrieval v2 — candidate-pair generation (plan-v2 phase 2).

For every active sellable listing, retrieve the listings that MIGHT be the same
physical product sold by another supplier, from several independent lanes, and
persist every candidate pair with all its raw similarity signals
(``candidate_pairs``) so that scoring / judging / clustering never recompute them.

Lanes (docs/research/01 §3-§5, docs/research/02 §4):

* ``visual_knn``        exact top-k cosine over SigLIP product centroids.
* ``title_knn_minilm``  exact top-k cosine over MiniLM(title_clean).
* ``title_knn_bge``     exact top-k cosine over bge-m3(title_clean).
* ``title_core_exact``  all pairs inside identical ``title_core`` groups.
* ``phash``             pairs with an image pair at pHash Hamming <= max (hub images removed).

The kNN lanes build two lists per product: the top-k among OTHER suppliers
(``k``) and the top-``k_same`` inside its own supplier. Cross-supplier recall is
what protects winners (H-018): a big catalogue of near-identical variants must
not crowd real competitors out of the list. Same-supplier pairs are kept and
flagged (variants / calibration negatives) but never count as cross-supplier
matches downstream.

The first half of this module is pure numpy (unit-tested with synthetic
matrices); the second half loads data from PostgreSQL and writes with COPY.
"""

from __future__ import annotations

import json
import logging
import math
import os
import re
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from typing import Callable, Iterable, Sequence

import numpy as np

log = logging.getLogger(__name__)

#: Default of candidate_pairs.build_version (``build_candidate_pairs --build-version``). Every
#: rebuild used to be called ``rv2.1`` (D-241, H-272), so the provenance of ``pair_scores`` could
#: not tell one rebuild from the next; pass a new name (next: ``rv2.2``) to make it visible.
BUILD_VERSION = "rv2.1"
#: The name suggested for the next rebuild (docs/retrieval-v2.md).
NEXT_BUILD_VERSION = "rv2.2"

_TABLE_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_]{0,62}")


def check_build_version(value: str) -> str:
    """``candidate_pairs.build_version`` is ``varchar(32)``: a non-empty name without spaces."""
    v = (value or "").strip()
    if not v or len(v) > 32 or any(c.isspace() for c in v):
        raise ValueError(f"invalid build_version {value!r} (1-32 characters, no spaces)")
    return v


def _table(name: str) -> str:
    """A bare SQL identifier (the enrich helpers and the benchmark can target a scratch copy)."""
    if not _TABLE_RE.fullmatch(name or ""):
        raise ValueError(f"invalid table name {name!r}")
    return name

LANE_VISUAL = "visual_knn"
LANE_TITLE_MINILM = "title_knn_minilm"
LANE_TITLE_BGE = "title_knn_bge"
LANE_TITLE_CORE = "title_core_exact"
LANE_PHASH = "phash"
LANES = (LANE_VISUAL, LANE_TITLE_MINILM, LANE_TITLE_BGE, LANE_TITLE_CORE, LANE_PHASH)
KNN_LANES = (LANE_VISUAL, LANE_TITLE_MINILM, LANE_TITLE_BGE)
_LANE_BIT = {name: 1 << i for i, name in enumerate(LANES)}

_KEY_MULT = np.int64(1 << 32)


# =============================================================================
# Pure numpy helpers
# =============================================================================
def l2_normalize(m) -> np.ndarray:
    """Row-wise L2 normalisation to float32 (zero rows stay zero)."""
    m = np.asarray(m, dtype=np.float32)
    norms = np.linalg.norm(m, axis=1, keepdims=True)
    norms[norms == 0] = 1.0
    return (m / norms).astype(np.float32, copy=False)


def _torch_gpu_ok(min_free_bytes: int = 2 * 1024**3) -> bool:
    """True when a CUDA torch build is present and the GPU has enough free memory."""
    try:
        import torch

        if not torch.cuda.is_available():
            return False
        free, _total = torch.cuda.mem_get_info()
        return free >= min_free_bytes
    except Exception:  # pragma: no cover - depends on the machine
        return False


#: Rows per top-k job in ``knn_cosine``. ``argpartition`` over a whole 1024 x 145k chunk built a
#: 1.2 GB index array and ran on one core (2/3 of the kNN lane time at 145k products); per
#: 64-row block the temporaries are ~100 MB and the blocks run in threads.
TOPK_BLOCK_ROWS = 64


def retrieval_threads() -> int:
    """Worker threads for the row blocks of the kNN and pHash lanes (``MSE_RETRIEVAL_THREADS``;
    default min(8, CPUs); 1 = sequential). numpy releases the GIL in ``argpartition`` and in
    ufunc loops, and every row is independent, so the result does not depend on the count."""
    raw = os.environ.get("MSE_RETRIEVAL_THREADS", "").strip()
    if raw:
        return max(1, int(raw))
    return max(1, min(8, os.cpu_count() or 1))


class _Blocks:
    """Ordered map over row blocks, in a thread pool when ``threads > 1``."""

    def __init__(self, threads: int | None = None):
        self.threads = retrieval_threads() if threads is None else max(1, int(threads))
        self._ex = ThreadPoolExecutor(self.threads) if self.threads > 1 else None

    def map(self, fn, items) -> list:
        items = list(items)
        if self._ex is None or len(items) <= 1:
            return [fn(x) for x in items]
        return list(self._ex.map(fn, items))

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        if self._ex is not None:
            self._ex.shutdown(wait=True)


def _topk_rows(sims: np.ndarray, k: int) -> tuple[np.ndarray, np.ndarray]:
    """Top-k (sorted desc) of each row; -1 / -inf padding when a row has fewer valid entries."""
    n_rows, n_cols = sims.shape
    kk = min(k, n_cols)
    idx = np.full((n_rows, k), -1, dtype=np.int64)
    val = np.full((n_rows, k), -np.inf, dtype=np.float32)
    if kk == 0:
        return idx, val
    if kk < n_cols:
        part = np.argpartition(-sims, kk - 1, axis=1)[:, :kk]
    else:
        part = np.broadcast_to(np.arange(n_cols), (n_rows, n_cols)).copy()
    part_vals = np.take_along_axis(sims, part, axis=1)
    order = np.argsort(-part_vals, axis=1, kind="stable")
    top = np.take_along_axis(part, order, axis=1)
    top_vals = np.take_along_axis(part_vals, order, axis=1)
    valid = np.isfinite(top_vals)
    idx[:, :kk] = np.where(valid, top, -1)
    val[:, :kk] = np.where(valid, top_vals, -np.inf)
    return idx, val


def knn_cosine(
    matrix,
    k: int,
    chunk: int = 2048,
    *,
    groups=None,
    exclude_same_group: bool = False,
    device: str = "auto",
) -> tuple[np.ndarray, np.ndarray]:
    """Exact top-k cosine neighbours of every row (rows must be L2-normalised).

    Self is always excluded; with ``exclude_same_group`` every row whose
    ``groups`` value equals the query's (e.g. same supplier) is excluded too.
    Returns ``(idx, sims)`` of shape ``(n, k)``: indices sorted by descending
    similarity, ``-1`` / ``-inf`` padding when fewer than k candidates exist.
    Computed in row chunks (memory ~ chunk x n float32) with numpy BLAS; a CUDA
    torch build is used only when ``device`` allows it and >= 2 GB are free.
    """
    m = np.ascontiguousarray(matrix, dtype=np.float32)
    n = len(m)
    grp = None if groups is None else np.asarray(groups)
    use_gpu = device == "cuda" or (device == "auto" and n * m.shape[1] > 5_000_000 and _torch_gpu_ok())
    idx_out = np.full((n, k), -1, dtype=np.int64)
    val_out = np.full((n, k), -np.inf, dtype=np.float32)
    if n == 0 or k == 0:
        return idx_out, val_out
    tm = None
    if use_gpu:  # pragma: no cover - no CUDA build on the dev machine
        import torch

        tm = torch.from_numpy(m).to("cuda", dtype=torch.float16)
    mask_groups = exclude_same_group and grp is not None
    with _Blocks() as blocks:
        for start in range(0, n, chunk):
            stop = min(start + chunk, n)
            if tm is not None:  # pragma: no cover
                sims = (tm[start:stop] @ tm.T).float().cpu().numpy()
            else:
                sims = m[start:stop] @ m.T
            rows = np.arange(stop - start)
            sims[rows, rows + start] = -np.inf

            def topk_block(a: int, sims=sims, start=start, stop=stop) -> None:
                b = min(a + TOPK_BLOCK_ROWS, stop - start)
                blk = sims[a:b]
                if mask_groups:
                    blk[grp[start + a:start + b, None] == grp[None, :]] = -np.inf
                idx_out[start + a:start + b], val_out[start + a:start + b] = _topk_rows(blk, k)

            blocks.map(topk_block, range(0, stop - start, TOPK_BLOCK_ROWS))
            del sims
    return idx_out, val_out


def knn_within_groups(matrix, groups, k: int) -> tuple[np.ndarray, np.ndarray]:
    """Top-k cosine neighbours restricted to the query's own group (e.g. same supplier)."""
    m = np.ascontiguousarray(matrix, dtype=np.float32)
    grp = np.asarray(groups)
    n = len(m)
    idx_out = np.full((n, k), -1, dtype=np.int64)
    val_out = np.full((n, k), -np.inf, dtype=np.float32)
    if n == 0 or k == 0:
        return idx_out, val_out
    order = np.argsort(grp, kind="stable")
    sorted_g = grp[order]
    bounds = np.flatnonzero(np.r_[True, sorted_g[1:] != sorted_g[:-1], True])
    for b0, b1 in zip(bounds[:-1], bounds[1:]):
        members = order[b0:b1]
        if len(members) < 2:
            continue
        sub = m[members]
        sims = sub @ sub.T
        np.fill_diagonal(sims, -np.inf)
        local_idx, local_val = _topk_rows(sims, k)
        idx_out[members] = np.where(local_idx >= 0, members[np.maximum(local_idx, 0)], -1)
        val_out[members] = local_val
    return idx_out, val_out


def knn_edges(idx: np.ndarray, sims: np.ndarray, min_sim: float, keep_top: int = 0):
    """Directed edges ``(src, dst, rank, sim)`` of a kNN list with ``sim >= min_sim``.

    ``rank`` is the 1-based position of ``dst`` in ``src``'s list. ``keep_top`` > 0 also keeps the first
    ``keep_top`` neighbours of every row whatever their similarity (D-461, D-510: a copy of a product with another
    photo is often its visual neighbour no. 1 at a cosine below the floor, H-481).
    """
    ok = (idx >= 0) & (sims >= min_sim)
    if keep_top and keep_top > 0:
        ok[:, : min(int(keep_top), idx.shape[1])] |= idx[:, : min(int(keep_top), idx.shape[1])] >= 0
    src, col = np.nonzero(ok)
    return (
        src.astype(np.int64),
        idx[src, col].astype(np.int64),
        (col + 1).astype(np.int32),
        sims[src, col].astype(np.float32),
    )


def canonical(a, b) -> tuple[np.ndarray, np.ndarray]:
    a = np.asarray(a, dtype=np.int64)
    b = np.asarray(b, dtype=np.int64)
    return np.minimum(a, b), np.maximum(a, b)


def pair_key(lo, hi) -> np.ndarray:
    """Encode an ordered pair of non-negative ids (< 2**31) into one int64."""
    return np.asarray(lo, dtype=np.int64) * _KEY_MULT + np.asarray(hi, dtype=np.int64)


def split_key(keys) -> tuple[np.ndarray, np.ndarray]:
    keys = np.asarray(keys, dtype=np.int64)
    return keys // _KEY_MULT, keys % _KEY_MULT


def min_rank(*ranks) -> np.ndarray:
    """Element-wise min over rank arrays where 0 means "absent" (result 0 if all absent)."""
    big = np.iinfo(np.int32).max
    stacked = np.stack([np.where(np.asarray(r) > 0, r, big) for r in ranks])
    out = stacked.min(axis=0)
    return np.where(out == big, 0, out).astype(np.int32)


@dataclass
class Lane:
    """Undirected pairs of one lane (ids ``lo < hi``), ranks 0 = absent."""

    lo: np.ndarray
    hi: np.ndarray
    rank_ab: np.ndarray  # rank of hi in lo's list
    rank_ba: np.ndarray  # rank of lo in hi's list
    extra: dict = field(default_factory=dict)  # optional per-pair values (e.g. phash distance)

    @property
    def mutual(self) -> np.ndarray:
        return (self.rank_ab > 0) & (self.rank_ba > 0)

    def __len__(self) -> int:
        return len(self.lo)


def undirected_lane(src, dst, rank) -> Lane:
    """Collapse directed kNN edges into undirected pairs with both-direction ranks."""
    src = np.asarray(src, dtype=np.int64)
    dst = np.asarray(dst, dtype=np.int64)
    rank = np.asarray(rank, dtype=np.int32)
    lo, hi = canonical(src, dst)
    keys = pair_key(lo, hi)
    uniq, inv = np.unique(keys, return_inverse=True)
    big = np.iinfo(np.int32).max
    r_ab = np.full(len(uniq), big, dtype=np.int32)
    r_ba = np.full(len(uniq), big, dtype=np.int32)
    fwd = src < dst
    np.minimum.at(r_ab, inv[fwd], rank[fwd])
    np.minimum.at(r_ba, inv[~fwd], rank[~fwd])
    r_ab[r_ab == big] = 0
    r_ba[r_ba == big] = 0
    ulo, uhi = split_key(uniq)
    return Lane(ulo, uhi, r_ab, r_ba)


def plain_lane(a, b, **extra) -> Lane:
    """Lane without ranks (exact title / hash lanes); deduplicates and orders pairs."""
    lo, hi = canonical(a, b)
    keys = pair_key(lo, hi)
    uniq, first = np.unique(keys, return_index=True)
    ulo, uhi = split_key(uniq)
    zeros = np.zeros(len(uniq), dtype=np.int32)
    return Lane(ulo, uhi, zeros, zeros.copy(), {k: np.asarray(v)[first] for k, v in extra.items()})


@dataclass
class MergedPairs:
    lo: np.ndarray
    hi: np.ndarray
    lane_bits: np.ndarray  # int16 bitmask over LANES
    ranks: dict  # lane -> (n, 2) int32 [rank_ab, rank_ba], 0 = absent
    extra: dict  # lane -> {name: float array with NaN}

    def __len__(self) -> int:
        return len(self.lo)

    def lane_names(self, i: int) -> list[str]:
        bits = int(self.lane_bits[i])
        return sorted(name for name in LANES if bits & _LANE_BIT[name])

    def has_lane(self, name: str) -> np.ndarray:
        return (self.lane_bits & _LANE_BIT[name]) != 0


def merge_lanes(lanes: dict[str, Lane]) -> MergedPairs:
    """Union of lanes, one row per unordered pair (sorted by (lo, hi))."""
    all_keys = [pair_key(l.lo, l.hi) for l in lanes.values() if len(l)]
    keys = np.unique(np.concatenate(all_keys)) if all_keys else np.zeros(0, dtype=np.int64)
    lo, hi = split_key(keys)
    bits = np.zeros(len(keys), dtype=np.int16)
    ranks: dict[str, np.ndarray] = {}
    extra: dict[str, dict] = {}
    for name, lane in lanes.items():
        pos = np.searchsorted(keys, pair_key(lane.lo, lane.hi))
        bits[pos] |= _LANE_BIT[name]
        if name in KNN_LANES:
            rk = np.zeros((len(keys), 2), dtype=np.int32)
            rk[pos, 0] = lane.rank_ab
            rk[pos, 1] = lane.rank_ba
            ranks[name] = rk
        for ename, vals in lane.extra.items():
            arr = np.full(len(keys), np.nan)
            arr[pos] = vals
            extra.setdefault(name, {})[ename] = arr
    return MergedPairs(lo, hi, bits, ranks, extra)


def group_pairs(keys: Sequence, max_group: int = 200) -> tuple[np.ndarray, np.ndarray]:
    """All index pairs (i < j) whose ``keys`` are identical; groups larger than
    ``max_group`` are skipped (generic keys would explode quadratically)."""
    buckets: dict = {}
    for i, key in enumerate(keys):
        if key:
            buckets.setdefault(key, []).append(i)
    lo_parts, hi_parts = [], []
    for members in buckets.values():
        n = len(members)
        if n < 2 or n > max_group:
            continue
        arr = np.asarray(members, dtype=np.int64)
        iu, ju = np.triu_indices(n, k=1)
        lo_parts.append(arr[iu])
        hi_parts.append(arr[ju])
    if not lo_parts:
        empty = np.zeros(0, dtype=np.int64)
        return empty, empty.copy()
    return np.concatenate(lo_parts), np.concatenate(hi_parts)


def as_uint64(values) -> np.ndarray:
    """Reinterpret signed BIGINT hashes (PostgreSQL has no uint64) as uint64 bits."""
    return np.asarray(values, dtype=np.int64).view(np.uint64)


def hamming_matrix(a, b) -> np.ndarray:
    """Pairwise Hamming distance between two uint64 hash vectors -> (len(a), len(b)) uint8."""
    a = np.asarray(a, dtype=np.uint64)
    b = np.asarray(b, dtype=np.uint64)
    return np.bitwise_count(a[:, None] ^ b[None, :])


def cosine_block(a, b) -> np.ndarray:
    return np.asarray(a, dtype=np.float32) @ np.asarray(b, dtype=np.float32).T


def hash_pairs(
    hashes,
    owners,
    max_hamming: int = 6,
    hub_max_products: int = 50,
    chunk: int = 256,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Owner (product) pairs having an image pair with Hamming distance <= max_hamming.

    An image that matches more than ``hub_max_products`` distinct other products
    is a hub (banner, size chart, blank/low-information photo) and is ignored.
    Returns ``(lo_owner, hi_owner, min_distance)`` with one row per owner pair.
    """
    h = np.asarray(hashes, dtype=np.uint64)
    own = np.asarray(owners, dtype=np.int64)
    n = len(h)

    def block(start: int):
        stop = min(start + chunk, n)
        d = hamming_matrix(h[start:stop], h)
        i_loc, j = np.nonzero(d <= max_hamming)
        keep = own[i_loc + start] != own[j]  # owner test on the few hits, not on the whole block
        i_loc, j = i_loc[keep], j[keep]
        return i_loc + start, j, d[i_loc, j]

    with _Blocks() as blocks:  # blocks come back in order: same result as the sequential loop
        parts = blocks.map(block, range(0, n, chunk))
    ii_parts = [x[0] for x in parts]
    jj_parts = [x[1] for x in parts]
    dd_parts = [x[2] for x in parts]
    del parts
    if not ii_parts:
        empty = np.zeros(0, dtype=np.int64)
        return empty, empty.copy(), empty.copy()
    ii = np.concatenate(ii_parts).astype(np.int64)
    jj = np.concatenate(jj_parts).astype(np.int64)
    dd = np.concatenate(dd_parts).astype(np.int64)
    if len(ii) == 0:
        return ii, jj, dd
    # hub filter: distinct other products matched by each image
    img_prod = np.unique(pair_key(ii, own[jj]))
    img_of, _ = split_key(img_prod)
    fanout = np.bincount(img_of, minlength=n)
    keep = (fanout[ii] <= hub_max_products) & (fanout[jj] <= hub_max_products)
    ii, jj, dd = ii[keep], jj[keep], dd[keep]
    lo, hi = canonical(own[ii], own[jj])
    keys = pair_key(lo, hi)
    order = np.lexsort((dd, keys))
    keys, dd = keys[order], dd[order]
    first = np.r_[True, keys[1:] != keys[:-1]]
    ulo, uhi = split_key(keys[first])
    return ulo, uhi, dd[first]


#: Images smaller than this (bytes) are placeholders / icons, not product photos.
GENERIC_MIN_BYTES = 3000


def generic_hash_mask(hashes, owners, nbytes=None, min_bytes: int = GENERIC_MIN_BYTES,
                      hub_max_products: int = 50) -> np.ndarray:
    """True for image hashes that carry no product identity.

    * degenerate hashes (<= 2 or >= 62 bits set: flat / blank images, e.g. 0x8000000000000000);
    * tiny files (< ``min_bytes``; ``nbytes < 0`` = unknown, kept);
    * exact hashes shared by more than ``hub_max_products`` distinct products
      (banners, frames, size charts, supplier templates).
    """
    h = np.asarray(hashes, dtype=np.uint64)
    own = np.asarray(owners, dtype=np.int64)
    bits = np.bitwise_count(h)
    mask = (bits <= 2) | (bits >= 62)
    if nbytes is not None:
        nb = np.asarray(nbytes, dtype=np.int64)
        mask |= (nb >= 0) & (nb < min_bytes)
    if len(h):
        uniq_pairs = np.unique(np.stack([h.view(np.int64), own], axis=1), axis=0)
        vals, counts = np.unique(uniq_pairs[:, 0], return_counts=True)
        hub_vals = vals[counts > hub_max_products]
        mask |= np.isin(h.view(np.int64), hub_vals)
    return mask


def token_jaccard(a: str | None, b: str | None) -> float | None:
    """Jaccard similarity of whitespace tokens (None if either side is empty)."""
    ta = set((a or "").split())
    tb = set((b or "").split())
    if not ta or not tb:
        return None
    return len(ta & tb) / len(ta | tb)


def token_jaccard_many(a: Sequence, b: Sequence) -> np.ndarray:
    out = np.empty(len(a), dtype=np.float32)
    cache: dict = {}

    def toks(s):
        t = cache.get(s)
        if t is None:
            t = cache[s] = frozenset((s or "").split())
        return t

    for i, (x, y) in enumerate(zip(a, b)):
        ta, tb = toks(x), toks(y)
        if not ta or not tb:
            out[i] = np.nan
        else:
            out[i] = len(ta & tb) / len(ta | tb)
    return out


def price_ratio(pa, pb) -> np.ndarray:
    """min/max of two positive prices; NaN if either is missing or <= 0."""
    pa = np.asarray(pa, dtype=np.float64)
    pb = np.asarray(pb, dtype=np.float64)
    with np.errstate(invalid="ignore", divide="ignore"):
        out = np.minimum(pa, pb) / np.maximum(pa, pb)
    bad = ~(np.isfinite(pa) & np.isfinite(pb) & (pa > 0) & (pb > 0))
    out[bad] = np.nan
    return out


def row_cosines(matrix, row_of, ia, ib, chunk: int = 50_000) -> np.ndarray:
    """Cosine between items ``ia[i]`` and ``ib[i]`` through ``row_of`` (-1 = no vector -> NaN).

    An item index of -1 (``Universe.rows_for`` of a product outside the
    universe) is also NaN; numpy would otherwise wrap it to the *last* item.
    """
    ia = np.asarray(ia, dtype=np.int64)
    ib = np.asarray(ib, dtype=np.int64)
    row_of = np.asarray(row_of)
    ra = np.where(ia >= 0, row_of[ia], -1) if len(row_of) else np.full(len(ia), -1)
    rb = np.where(ib >= 0, row_of[ib], -1) if len(row_of) else np.full(len(ib), -1)
    out = np.full(len(ia), np.nan, dtype=np.float32)
    ok = np.flatnonzero((ra >= 0) & (rb >= 0))
    for s in range(0, len(ok), chunk):
        sel = ok[s : s + chunk]
        out[sel] = np.einsum("ij,ij->i", matrix[ra[sel]], matrix[rb[sel]])
    return out


def group_reduce_pairs(
    pairs_a,
    pairs_b,
    item_start,
    item_count,
    items,
    score_fn: Callable[[np.ndarray, np.ndarray], np.ndarray],
    reduce: str = "max",
) -> np.ndarray:
    """For each pair (a, b) reduce ``score_fn`` over all item pairs (a's items x b's items).

    Items of entity e are ``items[item_start[e] : item_start[e] + item_count[e]]``
    (e.g. image embeddings or image hashes of a product). Pairs where either side
    has no items get NaN. Pairs are processed grouped by ``a`` with one block
    product per ``a`` and a segmented reduction over the concatenated b items.
    """
    pa = np.asarray(pairs_a, dtype=np.int64)
    pb = np.asarray(pairs_b, dtype=np.int64)
    start = np.asarray(item_start, dtype=np.int64)
    count = np.asarray(item_count, dtype=np.int64)
    out = np.full(len(pa), np.nan, dtype=np.float64)
    valid = (pa >= 0) & (pb >= 0)  # -1 = entity unknown (would wrap to the last one)
    ok = np.flatnonzero(valid & (count[np.where(valid, pa, 0)] > 0) & (count[np.where(valid, pb, 0)] > 0))
    if len(ok) == 0:
        return out
    order = ok[np.argsort(pa[ok], kind="stable")]
    a_sorted = pa[order]
    bounds = np.flatnonzero(np.r_[True, a_sorted[1:] != a_sorted[:-1], True])
    use_max = reduce == "max"
    for b0, b1 in zip(bounds[:-1], bounds[1:]):
        sel = order[b0:b1]
        a = a_sorted[b0]
        a_items = items[start[a] : start[a] + count[a]]
        bs = pb[sel]
        lens = count[bs]
        offsets = np.r_[0, np.cumsum(lens)[:-1]]
        flat = np.repeat(start[bs] - offsets, lens) + np.arange(lens.sum())
        block = score_fn(a_items, items[flat])
        col = block.max(axis=0) if use_max else block.min(axis=0)
        red = np.maximum.reduceat(col, offsets) if use_max else np.minimum.reduceat(col, offsets)
        out[sel] = red
    return out


def describe(values) -> dict:
    """min / p50 / p90 / max / mean of a numeric array (NaN ignored)."""
    v = np.asarray(values, dtype=np.float64)
    v = v[np.isfinite(v)]
    if len(v) == 0:
        return {"n": 0}
    return {
        "n": int(len(v)),
        "min": float(v.min()),
        "p10": float(np.percentile(v, 10)),
        "p50": float(np.percentile(v, 50)),
        "p90": float(np.percentile(v, 90)),
        "p99": float(np.percentile(v, 99)),
        "max": float(v.max()),
        "mean": float(v.mean()),
    }


# =============================================================================
# Data loading (PostgreSQL)
# =============================================================================
def _raw_connection():
    """The psycopg 3 connection behind Django's default connection (same transaction)."""
    from django.db import connection

    connection.ensure_connection()
    return connection.connection


def fetch_vectors(sql: str, params: Sequence | None, dim: int) -> tuple[np.ndarray, np.ndarray]:
    """Run ``SELECT id, vector_column ...`` in binary mode -> (ids int64, float32 (n, dim)).

    pgvector's binary format is ``uint16 dim, uint16 unused, dim x float4 BE``;
    parsing the concatenated bytes with numpy is ~50x faster than text parsing.
    Rows whose vector is NULL are skipped.

    Read through a server-side cursor: a client cursor made libpq buffer the whole result
    (the bge-m3 table is ~0.7 GB at 160k rows) on top of the numpy copies.
    """
    import psycopg
    from django.db import transaction

    width = 4 + 4 * dim
    id_parts: list[np.ndarray] = []
    mat_parts: list[np.ndarray] = []
    # Django uses client-side-binding cursors, which cannot return binary rows; a named
    # (server-side) cursor needs a transaction block.
    with transaction.atomic(), psycopg.ServerCursor(_raw_connection(), "mse_fetch_vectors") as cur:
        cur.execute(sql, params, binary=True)
        while True:
            batch = cur.fetchmany(4096)
            if not batch:
                break
            rows = [r for r in batch if r[1] is not None]
            if not rows:
                continue
            buf = b"".join(bytes(r[1]) for r in rows)
            if len(buf) != width * len(rows):
                raise ValueError(f"unexpected vector payload size (dim != {dim}?)")
            arr = np.frombuffer(buf, dtype=np.uint8).reshape(len(rows), width)[:, 4:]
            mat_parts.append(np.ascontiguousarray(arr).view(">f4").astype(np.float32))
            id_parts.append(np.fromiter((r[0] for r in rows), dtype=np.int64, count=len(rows)))
    if not id_parts:
        return np.zeros(0, dtype=np.int64), np.zeros((0, dim), dtype=np.float32)
    return np.concatenate(id_parts), np.concatenate(mat_parts)


@dataclass
class Universe:
    """The products retrieval runs over, sorted by product_id (row index = item id)."""

    pids: np.ndarray
    suppliers: np.ndarray  # int64, -1 when NULL
    title_core: np.ndarray  # object
    title_clean: np.ndarray  # object
    price: np.ndarray  # float64 with NaN

    def __len__(self) -> int:
        return len(self.pids)

    def rows_for(self, ids) -> np.ndarray:
        """Row index of each product id (-1 if the id is not in the universe)."""
        ids = np.asarray(ids, dtype=np.int64)
        pos = np.searchsorted(self.pids, ids)
        pos = np.clip(pos, 0, max(len(self.pids) - 1, 0))
        ok = len(self.pids) > 0
        found = ok & (self.pids[pos] == ids) if ok else np.zeros(len(ids), dtype=bool)
        return np.where(found, pos, -1)


def load_universe(only_sellable: bool = True, limit: int | None = None) -> Universe:
    from django.db import connection

    where = "WHERE is_active AND listing_kind = 'PRODUCT'" if only_sellable else ""
    lim = f"LIMIT {int(limit)}" if limit else ""
    with connection.cursor() as cur:
        cur.execute(
            f"SELECT product_id, supplier_id, COALESCE(title_core, ''), "
            f"COALESCE(title_clean, title, ''), sale_price::float8 "
            f"FROM products {where} ORDER BY product_id {lim}"
        )
        rows = cur.fetchall()
    return Universe(
        pids=np.array([r[0] for r in rows], dtype=np.int64),
        suppliers=np.array([-1 if r[1] is None else r[1] for r in rows], dtype=np.int64),
        title_core=np.array([r[2] for r in rows], dtype=object),
        title_clean=np.array([r[3] for r in rows], dtype=object),
        price=np.array([np.nan if r[4] is None else r[4] for r in rows], dtype=np.float64),
    )


@dataclass
class VectorSpace:
    """Vectors of a subset of the universe: ``row_of[item] = row in matrix`` or -1."""

    name: str
    matrix: np.ndarray
    items: np.ndarray  # universe item index of each matrix row
    row_of: np.ndarray


def vector_space(name: str, uni: Universe, ids: np.ndarray, mat: np.ndarray) -> VectorSpace:
    items = uni.rows_for(ids)
    keep = items >= 0
    items, mat = items[keep], l2_normalize(mat[keep])
    row_of = np.full(len(uni), -1, dtype=np.int64)
    row_of[items] = np.arange(len(items))
    return VectorSpace(name, mat, items, row_of)


def load_visual(uni: Universe) -> VectorSpace:
    ids, mat = fetch_vectors(
        "SELECT product_id, embedding_visual FROM product_embeddings "
        "WHERE embedding_visual IS NOT NULL ORDER BY product_id",
        None,
        1152,
    )
    return vector_space("visual", uni, ids, mat)


def load_title(uni: Universe, column: str) -> VectorSpace:
    dim = {"emb_minilm": 384, "emb_bge": 1024}[column]
    ids, mat = fetch_vectors(
        f"SELECT product_id, {column} FROM product_title_embeddings "
        f"WHERE {column} IS NOT NULL ORDER BY product_id",
        None,
        dim,
    )
    return vector_space(column, uni, ids, mat)


def image_hashes_available() -> bool:
    from django.db import connection

    with connection.cursor() as cur:
        cur.execute("SELECT to_regclass('image_hashes') IS NOT NULL")
        return bool(cur.fetchone()[0])


def load_image_hashes(
    uni: Universe, min_bytes: int = GENERIC_MIN_BYTES, hub_max_products: int = 50
) -> tuple[np.ndarray, np.ndarray, int]:
    """(item index, uint64 phash, n_generic_dropped) of the OK, non-generic image
    hashes of universe products. Generic images (see :func:`generic_hash_mask`) are
    computed over the whole table, then dropped."""
    from django.db import connection

    empty = (np.zeros(0, dtype=np.int64), np.zeros(0, dtype=np.uint64), 0)
    if not image_hashes_available():
        return empty
    with connection.cursor() as cur:
        cur.execute(
            "SELECT product_id, phash_int, bytes FROM image_hashes "
            "WHERE status = 'OK' AND phash_int IS NOT NULL ORDER BY product_id, image_id"
        )
        rows = cur.fetchall()
    if not rows:
        return empty
    pids = np.array([r[0] for r in rows], dtype=np.int64)
    hashes = as_uint64(np.array([r[1] for r in rows], dtype=np.int64))
    nbytes = np.array([-1 if r[2] is None else r[2] for r in rows], dtype=np.int64)
    generic = generic_hash_mask(hashes, pids, nbytes, min_bytes, hub_max_products)
    items = uni.rows_for(pids)
    keep = (items >= 0) & ~generic
    return items[keep], hashes[keep], int(((items >= 0) & generic).sum())


#: Below this many products the image-embedding load filters by product id in SQL (samples,
#: tests, ``--limit``); a full universe reads the whole table, which is cheaper than ANY(ids).
IMAGE_FILTER_MAX_PRODUCTS = 50_000


def load_image_embeddings(uni: Universe) -> tuple[np.ndarray, np.ndarray]:
    """(item index, L2-normalised float32 matrix) of every per-image SigLIP embedding."""
    where, params = "", None
    if 0 < len(uni) <= IMAGE_FILTER_MAX_PRODUCTS:
        where, params = "AND product_id = ANY(%s) ", [uni.pids.tolist()]
    ids, mat = fetch_vectors(
        "SELECT product_id, embedding_visual FROM image_embeddings "
        f"WHERE embedding_visual IS NOT NULL {where}ORDER BY product_id, image_id",
        params,
        1152,
    )
    items = uni.rows_for(ids)
    keep = items >= 0
    return items[keep], l2_normalize(mat[keep])


def items_index(owner_items: np.ndarray, n_entities: int) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Sort items by owner -> (order, start per entity, count per entity)."""
    order = np.argsort(owner_items, kind="stable")
    count = np.bincount(owner_items, minlength=n_entities).astype(np.int64)
    start = np.r_[0, np.cumsum(count)[:-1]].astype(np.int64)
    return order, start, count


# =============================================================================
# Build
# =============================================================================
@dataclass
class BuildParams:
    k_visual: int = 50
    k_title: int = 50
    k_same: int = 10
    visual_min: float = 0.78
    title_min: float = 0.70
    title_min_bge: float | None = 0.65  # bge-m3 cosines sit lower than MiniLM (D-103); None -> title_min
    phash_max: int = 6
    phash_hub_max: int = 50
    title_core_max_group: int = 200
    # D-461 / D-510: keep the first N cross-supplier neighbours of each product in the visual / bge lanes whatever
    # their cosine (0 = off, the rv2.3 behaviour)
    visual_keep_top: int = 0
    title_keep_top: int = 0
    include_same_supplier: bool = True
    only_sellable: bool = True
    limit: int | None = None
    chunk: int = 2048


@dataclass
class BuildResult:
    uni: Universe
    merged: MergedPairs
    signals: dict
    stats: dict
    timings: dict
    #: data loaded by the build that the in-memory enrichment reuses (image hashes)
    aux: dict = field(default_factory=dict)


def _knn_lane(space: VectorSpace, uni: Universe, k: int, k_same: int, min_sim: float,
              include_same: bool, chunk: int, stats: dict, keep_top: int = 0) -> Lane:
    groups = uni.suppliers[space.items]
    idx_x, sim_x = knn_cosine(space.matrix, k, chunk, groups=groups, exclude_same_group=True)
    src, dst, rank, sim = knn_edges(idx_x, sim_x, min_sim, keep_top=keep_top)
    stats[f"{space.name}_directed_cross"] = int(len(src))
    if keep_top:  # D-510: cross-supplier edges kept only by their rank (below the cosine floor)
        stats[f"{space.name}_directed_cross_keep_top"] = int((sim < min_sim).sum())
    parts_src, parts_dst, parts_rank = [space.items[src]], [space.items[dst]], [rank]
    if include_same and k_same > 0:
        idx_s, sim_s = knn_within_groups(space.matrix, groups, k_same)
        s2, d2, r2, _ = knn_edges(idx_s, sim_s, min_sim)
        stats[f"{space.name}_directed_same"] = int(len(s2))
        parts_src.append(space.items[s2])
        parts_dst.append(space.items[d2])
        parts_rank.append(r2)
    return undirected_lane(np.concatenate(parts_src), np.concatenate(parts_dst), np.concatenate(parts_rank))


def build_candidate_pairs(
    k_visual: int = 50,
    k_title: int = 50,
    visual_min: float = 0.78,
    title_min: float = 0.70,
    include_same_supplier: bool = True,
    only_sellable: bool = True,
    **kwargs,
) -> BuildResult:
    """Compute every lane and every pair signal in memory (no DB writes).

    ``write_candidate_pairs`` persists the result. Extra keyword arguments map
    to :class:`BuildParams` (``k_same``, ``title_min_bge``, ``phash_max``,
    ``phash_hub_max``, ``title_core_max_group``, ``limit``, ``chunk``).
    """
    p = BuildParams(
        k_visual=k_visual, k_title=k_title, visual_min=visual_min, title_min=title_min,
        include_same_supplier=include_same_supplier, only_sellable=only_sellable, **kwargs,
    )
    timings: dict[str, float] = {}
    stats: dict[str, object] = {"params": {**p.__dict__}}
    t0 = time.perf_counter()

    def tick(name: str, since: float) -> float:
        now = time.perf_counter()
        timings[name] = round(now - since, 2)
        log.info("retrieval: %s %.1fs", name, now - since)
        return now

    uni = load_universe(p.only_sellable, p.limit)
    t = tick("load_universe", t0)
    visual = load_visual(uni)
    minilm = load_title(uni, "emb_minilm")
    bge = load_title(uni, "emb_bge")
    img_items, img_hashes, n_generic = load_image_hashes(uni, hub_max_products=p.phash_hub_max)
    t = tick("load_vectors", t)
    stats.update(
        universe=len(uni), with_visual=len(visual.items), with_minilm=len(minilm.items),
        with_bge=len(bge.items), image_hashes=len(img_hashes), generic_image_hashes_dropped=n_generic,
        products_with_hash=int(len(np.unique(img_items))) if len(img_items) else 0,
    )

    lanes: dict[str, Lane] = {}
    if len(visual.items):
        lanes[LANE_VISUAL] = _knn_lane(visual, uni, p.k_visual, p.k_same, p.visual_min,
                                       p.include_same_supplier, p.chunk, stats, keep_top=p.visual_keep_top)
        t = tick("lane_visual_knn", t)
    if len(minilm.items):
        lanes[LANE_TITLE_MINILM] = _knn_lane(minilm, uni, p.k_title, p.k_same, p.title_min,
                                             p.include_same_supplier, p.chunk, stats)
        t = tick("lane_title_knn_minilm", t)
    if len(bge.items):
        bge_min = p.title_min if p.title_min_bge is None else p.title_min_bge
        lanes[LANE_TITLE_BGE] = _knn_lane(bge, uni, p.k_title, p.k_same, bge_min,
                                          p.include_same_supplier, p.chunk, stats, keep_top=p.title_keep_top)
        t = tick("lane_title_knn_bge", t)
    lo, hi = group_pairs(uni.title_core, max_group=p.title_core_max_group)
    if not p.include_same_supplier:
        keep = uni.suppliers[lo] != uni.suppliers[hi]
        lo, hi = lo[keep], hi[keep]
    lanes[LANE_TITLE_CORE] = plain_lane(lo, hi)
    t = tick("lane_title_core_exact", t)
    if len(img_hashes):
        hlo, hhi, hd = hash_pairs(img_hashes, img_items, p.phash_max, p.phash_hub_max)
        if not p.include_same_supplier:
            keep = uni.suppliers[hlo] != uni.suppliers[hhi]
            hlo, hhi, hd = hlo[keep], hhi[keep], hd[keep]
        lanes[LANE_PHASH] = plain_lane(hlo, hhi, phash_min_hamming=hd)
        t = tick("lane_phash", t)
    stats["lane_pairs"] = {name: len(l) for name, l in lanes.items()}

    merged = merge_lanes(lanes)
    t = tick("merge", t)
    signals = compute_pair_signals(uni, merged, visual, minilm, bge)
    tick("signals", t)
    stats["pairs"] = len(merged)
    timings["total_compute"] = round(time.perf_counter() - t0, 2)
    aux = {"image_hashes": (img_items, img_hashes, n_generic), "phash_hub_max": p.phash_hub_max}
    return BuildResult(uni, merged, signals, stats, timings, aux)


def enrich_build_in_memory(res: BuildResult, visual_max_img: bool = True, phash: bool = True) -> dict:
    """Fill ``visual_max_img`` and the missing ``phash_min_hamming`` of a build before it is written (D-246).

    Same values as running ``enrich_candidate_pairs --visual-max-img --phash`` right after
    writing the build, without the multi-million-row ``UPDATE`` that made that step take 68 min
    at 8.1 M pairs (H-276):

    * ``visual_max_img``: max SigLIP cosine over every image pair of the two galleries
      (``image_embeddings``); NaN (-> NULL) when either side has no image embedding.
    * ``phash_min_hamming``: pairs found by the pHash lane keep the lane's distance (the
      enrich command only fills NULL rows); every other pair gets the min Hamming distance
      over its non-generic image hashes, NaN when either side has none.

    ``visual_max_img`` is rounded to float32 like the ``real`` staging column of
    ``update_pair_column``, so both paths write the same numbers. Adds ``res.stats["enrich"]``
    and timings.
    """
    m, uni = res.merged, res.uni
    out: dict = {"pairs": int(len(m))}
    t0 = time.perf_counter()
    if visual_max_img:
        t = time.perf_counter()
        img_items, img_mat = load_image_embeddings(uni)
        t_load = time.perf_counter() - t
        order, start, count = items_index(img_items, len(uni))
        img_mat = img_mat[order]
        n_images = int(len(img_items))
        del img_items, order
        vals = group_reduce_pairs(m.lo, m.hi, start, count, img_mat, cosine_block, "max")
        del img_mat
        res.signals["visual_max_img"] = vals.astype(np.float32)
        res.timings["enrich_visual_max_img"] = round(time.perf_counter() - t, 2)
        out["visual_max_img"] = {
            "images": n_images, "filled": int(np.isfinite(vals).sum()),
            "seconds_load": round(t_load, 2), "seconds_total": res.timings["enrich_visual_max_img"],
        }
    if phash:
        t = time.perf_counter()
        cached = res.aux.get("image_hashes")
        if cached is not None and res.aux.get("phash_hub_max") == 50:
            items, hashes, n_generic = cached  # same generic mask as enrich_phash (hub 50)
        elif image_hashes_available():
            items, hashes, n_generic = load_image_hashes(uni)
        else:
            items = hashes = None
            n_generic = 0
        current = res.signals.get("phash_min_hamming")
        if current is None:
            current = np.full(len(m), np.nan)
        current = np.asarray(current, dtype=np.float64)
        missing = np.flatnonzero(~np.isfinite(current))
        filled = 0
        if items is not None and len(items) and len(missing):
            order, start, count = items_index(items, len(uni))
            vals = group_reduce_pairs(m.lo[missing], m.hi[missing], start, count, hashes[order],
                                      hamming_matrix, "min")
            current = current.copy()
            current[missing] = vals
            filled = int(np.isfinite(vals).sum())
        res.signals["phash_min_hamming"] = current
        res.timings["enrich_phash"] = round(time.perf_counter() - t, 2)
        out["phash_min_hamming"] = {
            "hashes": 0 if hashes is None else int(len(hashes)), "generic_dropped": int(n_generic),
            "from_lane": int(len(m) - len(missing)), "missing": int(len(missing)), "filled": filled,
            "seconds_total": res.timings["enrich_phash"],
        }
    res.timings["enrich_total"] = round(time.perf_counter() - t0, 2)
    res.stats["enrich"] = out
    return out


def compute_pair_signals(uni: Universe, merged: MergedPairs, visual: VectorSpace,
                         minilm: VectorSpace, bge: VectorSpace) -> dict:
    a, b = merged.lo, merged.hi
    sup_a, sup_b = uni.suppliers[a], uni.suppliers[b]
    zeros = np.zeros((len(a), 2), dtype=np.int32)
    rv = merged.ranks.get(LANE_VISUAL, zeros)
    rm = merged.ranks.get(LANE_TITLE_MINILM, zeros)
    rb = merged.ranks.get(LANE_TITLE_BGE, zeros)
    phash = merged.extra.get(LANE_PHASH, {}).get("phash_min_hamming")
    return {
        "supplier_a": sup_a,
        "supplier_b": sup_b,
        "same_supplier": (sup_a == sup_b) & (sup_a >= 0),
        "visual_cos": row_cosines(visual.matrix, visual.row_of, a, b),
        "title_cos_minilm": row_cosines(minilm.matrix, minilm.row_of, a, b),
        "title_cos_bge": row_cosines(bge.matrix, bge.row_of, a, b),
        "title_core_equal": (uni.title_core[a] == uni.title_core[b]) & (uni.title_core[a] != ""),
        "token_jaccard": token_jaccard_many(uni.title_core[a], uni.title_core[b]),
        "price_ratio": price_ratio(uni.price[a], uni.price[b]),
        "phash_min_hamming": phash if phash is not None else np.full(len(a), np.nan),
        "mutual_visual": (rv[:, 0] > 0) & (rv[:, 1] > 0),
        "mutual_title": ((rm[:, 0] > 0) & (rm[:, 1] > 0)) | ((rb[:, 0] > 0) & (rb[:, 1] > 0)),
        "rank_visual": min_rank(rv[:, 0], rv[:, 1]),
        "rank_title": min_rank(rm[:, 0], rm[:, 1], rb[:, 0], rb[:, 1]),
    }


# =============================================================================
# Persistence
# =============================================================================
_COPY_COLUMNS = (
    "pid_a", "pid_b", "supplier_a", "supplier_b", "same_supplier", "visual_cos",
    "visual_max_img", "title_cos_minilm", "title_cos_bge", "title_core_equal",
    "token_jaccard", "price_ratio", "phash_min_hamming", "lanes", "mutual_visual",
    "mutual_title", "rank_visual", "rank_title", "lane_ranks", "created_at", "build_version",
)


def _f(x) -> float | None:
    return None if x is None or (isinstance(x, float) and math.isnan(x)) else float(x)


def _i(x) -> int | None:
    if x is None or (isinstance(x, float) and math.isnan(x)):
        return None
    return int(x)


#: Rows converted to Python objects at a time by ``iter_rows``. Converting every column of an
#: 8 M-pair build at once added ~2.2 GB to the peak of build_candidate_pairs (19:48 in
#: raw_data/logs/refresco-mem-pairs.log, H-276); per block the extra memory is a few MB.
ROW_BLOCK = 200_000


def iter_rows(res: BuildResult, created_at, build_version: str = BUILD_VERSION,
              block: int = ROW_BLOCK) -> Iterable[tuple]:
    """COPY rows of a build, in ``_COPY_COLUMNS`` order, converting ``block`` pairs at a time.

    ``visual_max_img`` is written when the build was enriched in memory
    (:func:`enrich_build_in_memory`), otherwise NULL (``enrich_candidate_pairs`` fills it).
    """
    m, s, uni = res.merged, res.signals, res.uni
    lane_json_cache: dict[int, str] = {}
    n = len(m)
    block = max(1, int(block))
    for b0 in range(0, n, block):
        b1 = min(b0 + block, n)
        pa = uni.pids[m.lo[b0:b1]].tolist()
        pb = uni.pids[m.hi[b0:b1]].tolist()
        cols = {k: (v[b0:b1].tolist() if isinstance(v, np.ndarray) else v) for k, v in s.items()}
        vmi = cols.get("visual_max_img")
        ranks = {name: rk[b0:b1].tolist() for name, rk in m.ranks.items()}
        bits = m.lane_bits[b0:b1].tolist()
        for j in range(b1 - b0):
            bit = bits[j]
            lanes_json = lane_json_cache.get(bit)
            if lanes_json is None:
                lanes_json = lane_json_cache[bit] = json.dumps(m.lane_names(b0 + j))
            lr = {}
            for name, rk in ranks.items():
                r_ab, r_ba = rk[j]
                if r_ab or r_ba:
                    lr[name] = [r_ab or None, r_ba or None]
            sup_a, sup_b = cols["supplier_a"][j], cols["supplier_b"][j]
            yield (
                pa[j], pb[j],
                None if sup_a < 0 else sup_a, None if sup_b < 0 else sup_b,
                bool(cols["same_supplier"][j]),
                _f(cols["visual_cos"][j]), None if vmi is None else _f(vmi[j]),
                _f(cols["title_cos_minilm"][j]), _f(cols["title_cos_bge"][j]),
                bool(cols["title_core_equal"][j]), _f(cols["token_jaccard"][j]),
                _f(cols["price_ratio"][j]), _i(cols["phash_min_hamming"][j]),
                lanes_json, bool(cols["mutual_visual"][j]), bool(cols["mutual_title"][j]),
                cols["rank_visual"][j] or None, cols["rank_title"][j] or None,
                json.dumps(lr), created_at, build_version,
            )


def write_candidate_pairs(res: BuildResult, rebuild: bool = False, progress=None,
                          build_version: str = BUILD_VERSION, table: str = "candidate_pairs") -> int:
    """Persist a build with COPY (one transaction). Refuses to append to a
    non-empty table unless ``rebuild`` (which TRUNCATEs first).

    ``build_version`` names the build (D-241: ``rv2.1`` by default; a new name per rebuild lets
    the provenance of ``pair_scores`` tell rebuilds apart). ``table`` is only for benchmarks and
    tests writing to a scratch copy with the same columns."""
    from django.db import connection, transaction
    from django.utils import timezone

    build_version = check_build_version(build_version)
    table = _table(table)
    now = timezone.now()
    with transaction.atomic():
        with connection.cursor() as cur:
            cur.execute(f"SELECT EXISTS (SELECT 1 FROM {table})")
            if cur.fetchone()[0]:
                if not rebuild:
                    raise RuntimeError(f"{table} is not empty; use --rebuild to replace it")
                cur.execute(f"TRUNCATE {table} RESTART IDENTITY")
        raw = _raw_connection()
        n = 0
        with raw.cursor() as cur:
            with cur.copy(f"COPY {table} ({', '.join(_COPY_COLUMNS)}) FROM STDIN") as cp:
                for row in iter_rows(res, now, build_version):
                    cp.write_row(row)
                    n += 1
                    if progress and n % 100_000 == 0:
                        progress(n)
    return n


def update_pair_column(
    column: str,
    ids: np.ndarray,
    values: np.ndarray,
    sql_type: str,
    pid_a: np.ndarray | None = None,
    pid_b: np.ndarray | None = None,
    table: str = "candidate_pairs",
) -> int:
    """Bulk UPDATE candidate_pairs.<column> by id via a temp table + COPY.

    With ``pid_a``/``pid_b`` (what the enrich functions pass) a row is updated
    only if its id still names the same pair. ``write_candidate_pairs`` uses
    ``TRUNCATE ... RESTART IDENTITY``: a rebuild that commits while an enrich is
    computing re-issues ids 1..N to *other* pairs, and an id-only UPDATE would
    silently write the values onto the wrong pairs (review H-120).
    """
    from django.db import connection, transaction

    assert column in {"visual_max_img", "phash_min_hamming"}
    table = _table(table)
    with_pids = pid_a is not None and pid_b is not None
    if with_pids:
        rows = zip(ids.tolist(), np.asarray(pid_a).tolist(), np.asarray(pid_b).tolist(), values.tolist())
    else:
        rows = ((i, None, None, v) for i, v in zip(ids.tolist(), values.tolist()))
    with transaction.atomic():
        raw = _raw_connection()
        with raw.cursor() as cur:
            cur.execute("DROP TABLE IF EXISTS _cp_upd")
            cur.execute(
                f"CREATE TEMP TABLE _cp_upd (id bigint PRIMARY KEY, pid_a bigint, pid_b bigint, v {sql_type}) "
                "ON COMMIT DROP"
            )
            with cur.copy("COPY _cp_upd (id, pid_a, pid_b, v) FROM STDIN") as cp:
                for i, a, b, v in rows:
                    if v is None or (isinstance(v, float) and math.isnan(v)):
                        continue
                    cp.write_row((i, a, b, int(v) if sql_type == "integer" else float(v)))
            same_pair = " AND c.pid_a = u.pid_a AND c.pid_b = u.pid_b" if with_pids else ""
            cur.execute(f"UPDATE {table} c SET {column} = u.v FROM _cp_upd u WHERE c.id = u.id{same_pair}")
            n = cur.rowcount
            cur.execute("DROP TABLE IF EXISTS _cp_upd")
    return n


def load_pairs(where: str = "", table: str = "candidate_pairs") -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """(id, pid_a, pid_b) of candidate pairs (optionally filtered)."""
    from django.db import connection

    with connection.cursor() as cur:
        cur.execute(f"SELECT id, pid_a, pid_b FROM {_table(table)} {where} ORDER BY id")
        rows = cur.fetchall()
    if not rows:
        z = np.zeros(0, dtype=np.int64)
        return z, z.copy(), z.copy()
    arr = np.array(rows, dtype=np.int64)
    return arr[:, 0], arr[:, 1], arr[:, 2]


def enrich_visual_max_img(only_missing: bool = True, table: str = "candidate_pairs") -> dict:
    """Fill ``visual_max_img`` = max cosine over the image pairs of each pair (UPDATE of the
    existing rows; ``build_candidate_pairs`` computes it before its COPY since D-246)."""
    t0 = time.perf_counter()
    ids, pa, pb = load_pairs("WHERE visual_max_img IS NULL" if only_missing else "", table)
    uni = Universe(np.unique(np.r_[pa, pb]), np.zeros(0), np.zeros(0), np.zeros(0), np.zeros(0))
    img_items, img_mat = load_image_embeddings(uni)
    t_load = time.perf_counter() - t0
    order, start, count = items_index(img_items, len(uni))
    img_mat = img_mat[order]
    a, b = uni.rows_for(pa), uni.rows_for(pb)
    vals = group_reduce_pairs(a, b, start, count, img_mat, cosine_block, "max")
    t_comp = time.perf_counter() - t0 - t_load
    n = update_pair_column("visual_max_img", ids, vals, "real", pa, pb, table)
    return {
        "pairs_considered": int(len(ids)), "images": int(len(img_items)),
        "filled": int(np.isfinite(vals).sum()), "updated": int(n),
        "seconds_load": round(t_load, 1), "seconds_compute": round(t_comp, 1),
        "seconds_total": round(time.perf_counter() - t0, 1),
    }


def enrich_phash(only_missing: bool = True, table: str = "candidate_pairs") -> dict:
    """Fill ``phash_min_hamming`` = min pHash Hamming over the image pairs of each pair."""
    t0 = time.perf_counter()
    if not image_hashes_available():
        return {"skipped": "image_hashes table not found"}
    ids, pa, pb = load_pairs("WHERE phash_min_hamming IS NULL" if only_missing else "", table)
    uni = Universe(np.unique(np.r_[pa, pb]), np.zeros(0), np.zeros(0), np.zeros(0), np.zeros(0))
    items, hashes, n_generic = load_image_hashes(uni)
    order, start, count = items_index(items, len(uni))
    hashes = hashes[order]
    a, b = uni.rows_for(pa), uni.rows_for(pb)
    vals = group_reduce_pairs(a, b, start, count, hashes, hamming_matrix, "min")
    n = update_pair_column("phash_min_hamming", ids, vals, "integer", pa, pb, table)
    return {
        "pairs_considered": int(len(ids)), "hashes": int(len(hashes)), "generic_dropped": n_generic,
        "filled": int(np.isfinite(vals).sum()), "updated": int(n),
        "seconds_total": round(time.perf_counter() - t0, 1),
    }
