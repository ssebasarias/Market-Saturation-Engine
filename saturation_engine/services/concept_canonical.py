"""Canonicalise free-text ``concepto`` strings into stable concepts.

The LLM produces near-synonyms ("peluche de juguete" / "peluche juguete").
Every distinct (dominio_uso, concepto) string is embedded with bge-m3 and
clustered with agglomerative *average* linkage at cosine >= threshold **inside
each domain** (research 03 §3), so "peluche térmico" (salud) can never merge
with "peluche de juguete" (juguetes). The canonical name is the most frequent
string (ties: shortest, then alphabetical); the key is ``{dominio}|{slug}``.

Stable across runs (H-196, D-173):

* the input is sorted (domain, string) before clustering, so the result does not
  depend on the order of the rows (no randomness is involved: nothing to seed);
* with ``existing`` concepts (the ``concepts`` table), a new group **keeps the key**
  of the existing concept of its domain whose aliases cover >= ``min_overlap`` (50 %)
  of the group, weighted by cards (``n_products``). Each existing key goes to one group
  only (the one sharing the most cards), and the old canonical name is kept while it is
  still one of the group's strings. Before, two more cards of "peluche juguete" moved
  the key from ``…|peluche-de-juguete`` to ``…|peluche-juguete`` and orphaned the concept.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field

import numpy as np
from django.utils.text import slugify

KEY_MAX = 200
MIN_OVERLAP = 0.5


@dataclass(frozen=True)
class ConceptString:
    dominio_uso: str
    concepto: str
    n_products: int


@dataclass(frozen=True)
class ExistingConcept:
    """A row of ``concepts`` from a previous run: its key survives if its strings still form the group."""

    concept_key: str
    dominio_uso: str
    nombre_canonico: str
    aliases: list[str] | tuple[str, ...] = ()

    @property
    def strings(self) -> frozenset[str]:
        return frozenset([*(self.aliases or ()), self.nombre_canonico])


@dataclass
class CanonicalConcept:
    concept_key: str
    dominio_uso: str
    nombre_canonico: str
    n_products: int
    members: list[ConceptString] = field(default_factory=list)
    embedding: np.ndarray | None = None
    kept_existing_key: bool = False  # the key comes from ``existing`` and differs from the natural slug

    @property
    def aliases(self) -> list[str]:
        return sorted({m.concepto for m in self.members})


def canonical_key(dominio: str, nombre: str) -> str:
    slug = slugify(nombre) or "sin-nombre"
    return f"{dominio}|{slug}"[:KEY_MAX]


def _labels(vectors: np.ndarray, threshold: float) -> np.ndarray:
    n = vectors.shape[0]
    if n == 1:
        return np.zeros(1, dtype=int)
    from sklearn.cluster import AgglomerativeClustering

    model = AgglomerativeClustering(
        n_clusters=None,
        metric="cosine",
        linkage="average",
        distance_threshold=1.0 - threshold,
    )
    return model.fit_predict(vectors)


def _pick_name(members: list[ConceptString]) -> str:
    best = sorted(members, key=lambda m: (-m.n_products, len(m.concepto), m.concepto))[0]
    return best.concepto


def _weight(m: ConceptString) -> int:
    return max(int(m.n_products), 1)


def _assign_existing(groups: list[tuple[str, list[int]]], entries: list[ConceptString],
                     existing: list[ExistingConcept], min_overlap: float) -> dict[int, ExistingConcept]:
    """``{group index: existing concept}``: greedy, one existing key per group and one group per key.

    Candidates share the domain and the existing aliases cover >= ``min_overlap`` of the group's
    cards. Best first: most shared cards, then highest share, then key and group order (deterministic).
    """
    by_domain: dict[str, list[ExistingConcept]] = defaultdict(list)
    for e in sorted(existing, key=lambda e: e.concept_key):
        by_domain[e.dominio_uso].append(e)
    cands = []
    for gi, (dominio, idx) in enumerate(groups):
        total = sum(_weight(entries[i]) for i in idx)
        for e in by_domain.get(dominio, ()):
            shared = sum(_weight(entries[i]) for i in idx if entries[i].concepto in e.strings)
            if shared and shared / total >= min_overlap:
                cands.append((-shared, -shared / total, e.concept_key, gi, e))
    out: dict[int, ExistingConcept] = {}
    used: set[str] = set()
    for _, _, key, gi, e in sorted(cands, key=lambda c: c[:4]):
        if gi in out or key in used:
            continue
        out[gi] = e
        used.add(key)
    return out


def cluster_concepts(
    entries: list[ConceptString],
    vectors: np.ndarray,
    threshold: float = 0.90,
    existing: list[ExistingConcept] | None = None,
    min_overlap: float = MIN_OVERLAP,
) -> list[CanonicalConcept]:
    """Cluster concept strings per domain. ``vectors[i]`` is the embedding of ``entries[i]``."""
    if len(entries) != len(vectors):
        raise ValueError("entries and vectors differ in length")
    # canonical order: the result must not depend on the order the rows came in (H-196)
    order = sorted(range(len(entries)), key=lambda i: (entries[i].dominio_uso, entries[i].concepto,
                                                       entries[i].n_products))
    entries = [entries[i] for i in order]
    vectors = np.asarray(vectors)[order] if len(order) else np.asarray(vectors)
    by_domain: dict[str, list[int]] = defaultdict(list)
    for i, entry in enumerate(entries):
        by_domain[entry.dominio_uso].append(i)

    groups: list[tuple[str, list[int]]] = []
    for dominio in sorted(by_domain):
        idx = by_domain[dominio]
        labels = _labels(np.asarray(vectors[idx], dtype=np.float32), threshold)
        local: dict[int, list[int]] = defaultdict(list)
        for pos, label in enumerate(labels):
            local[int(label)].append(idx[pos])
        groups.extend((dominio, sorted(m)) for m in sorted(local.values(), key=min))

    kept = _assign_existing(groups, entries, list(existing or ()), min_overlap)
    merged: dict[str, dict] = {}
    for gi, (dominio, members_idx) in enumerate(groups):
        members = [entries[i] for i in members_idx]
        natural = canonical_key(dominio, _pick_name(members))
        e = kept.get(gi)
        key = e.concept_key if e is not None else natural
        # two groups whose keys coincide (same slug, or a slug equal to a kept key) become one concept
        slot = merged.setdefault(key, {"dominio": dominio, "idx": [], "existing": None, "natural": natural})
        slot["idx"].extend(members_idx)
        if e is not None:
            slot["existing"] = e

    out: list[CanonicalConcept] = []
    for key, slot in merged.items():
        members_idx = sorted(slot["idx"])
        members = [entries[i] for i in members_idx]
        e: ExistingConcept | None = slot["existing"]
        strings = {m.concepto for m in members}
        name = e.nombre_canonico if e is not None and e.nombre_canonico in strings else _pick_name(members)
        weights = np.array([max(m.n_products, 1) for m in members], dtype=np.float32)
        centroid = (np.asarray(vectors[members_idx], dtype=np.float32) * weights[:, None]).sum(axis=0)
        norm = float(np.linalg.norm(centroid)) or 1.0
        out.append(
            CanonicalConcept(
                concept_key=key,
                dominio_uso=slot["dominio"],
                nombre_canonico=name,
                n_products=sum(m.n_products for m in members),
                members=members,
                embedding=(centroid / norm).astype(np.float32),
                kept_existing_key=e is not None and key != canonical_key(slot["dominio"], _pick_name(members)),
            )
        )
    return sorted(out, key=lambda c: (-c.n_products, c.concept_key))
