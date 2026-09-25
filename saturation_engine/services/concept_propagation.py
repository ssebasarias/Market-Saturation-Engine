"""Conservative kNN label propagation over title embeddings (research 03 §2, rec. 10).

For every target (a product without a concept) we look at its top-k seed
neighbours (products whose concept came from the LLM or from an identical
title). A label is copied only when all of these hold:

1. at least one neighbour has cosine >= ``floor`` (otherwise ``sin_vecinos``);
2. the best neighbour has cosine >= ``min_sim`` (``similitud_baja``);
3. the majority label covers >= ``min_agreement`` of the neighbours above the
   floor (``desacuerdo``); the share is rounded to 2 decimals, so 2 of 3 = 0.67;
4. the single most similar neighbour carries the majority label
   (``top1_discrepa``) — a lone look-alike with a different function vetoes.

v1 copied a label from ONE visual neighbour with sim > 0.88; here the text
neighbourhood must agree and be near-duplicate.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
from typing import Hashable, Sequence

import numpy as np


@dataclass
class Vote:
    label: Hashable | None
    reason: str
    best_sim: float
    agreement: float
    n_neighbors: int
    best_index: int | None
    neighbors: list[tuple[int, float]] = field(default_factory=list)


def _top_k(row: np.ndarray, k: int) -> np.ndarray:
    """Indices of the ``k`` largest values, by value then by index (deterministic ties), in O(n).

    ``argpartition`` + ``argsort`` left the order of equal similarities, and which of them are kept
    at the k-th place, to the partition algorithm (H-197).
    """
    kth = row[np.argpartition(-row, k - 1)[:k]].min()
    above = np.flatnonzero(row > kth)
    ties = np.flatnonzero(row == kth)[: k - len(above)]
    top = np.concatenate([above, ties])
    return top[np.lexsort((top, -row[top]))]


def knn_vote(
    targets: np.ndarray,
    seeds: np.ndarray,
    seed_labels: Sequence[Hashable],
    *,
    k: int = 10,
    min_sim: float = 0.92,
    min_agreement: float = 0.67,
    floor: float = 0.80,
    exclude: Sequence[set[int]] | None = None,
    chunk: int = 2048,
) -> list[Vote]:
    """One :class:`Vote` per target row. Vectors must be L2-normalised."""
    if len(seed_labels) != seeds.shape[0]:
        raise ValueError("seed_labels and seeds differ in length")
    votes: list[Vote] = []
    if targets.shape[0] == 0:
        return votes
    if seeds.shape[0] == 0:
        return [Vote(None, "sin_semillas", 0.0, 0.0, 0, None) for _ in range(targets.shape[0])]
    k_eff = min(k, seeds.shape[0])
    for start in range(0, targets.shape[0], chunk):
        sims = targets[start : start + chunk] @ seeds.T
        for row_i, row in enumerate(sims):
            t_index = start + row_i
            banned = exclude[t_index] if exclude is not None else None
            if banned:
                row = row.copy()
                row[list(banned)] = -np.inf
            top = _top_k(row, k_eff)
            neigh = [(int(j), float(row[j])) for j in top if np.isfinite(row[j]) and row[j] >= floor]
            if not neigh:
                best = float(row[top[0]]) if np.isfinite(row[top[0]]) else 0.0
                votes.append(Vote(None, "sin_vecinos", best, 0.0, 0, None))
                continue
            best_j, best_sim = neigh[0]
            counts: dict[Hashable, int] = defaultdict(int)
            sums: dict[Hashable, float] = defaultdict(float)
            for j, s in neigh:
                counts[seed_labels[j]] += 1
                sums[seed_labels[j]] += s
            majority = max(counts, key=lambda lab: (counts[lab], sums[lab]))
            agreement = counts[majority] / len(neigh)
            if best_sim < min_sim:
                reason, label = "similitud_baja", None
            elif round(agreement, 2) < min_agreement:
                reason, label = "desacuerdo", None
            elif seed_labels[best_j] != majority:
                reason, label = "top1_discrepa", None
            else:
                reason, label = "asignado", majority
            votes.append(Vote(label, reason, best_sim, agreement, len(neigh), best_j, neigh))
    return votes
