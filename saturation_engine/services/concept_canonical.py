"""Canonicalise free-text ``concepto`` strings into stable concepts.

The LLM produces near-synonyms ("peluche de juguete" / "peluche juguete").
Every distinct (dominio_uso, concepto) string is embedded with bge-m3 and
clustered with agglomerative *average* linkage at cosine >= threshold **inside
each domain** (research 03 §3), so "peluche térmico" (salud) can never merge
with "peluche de juguete" (juguetes). The canonical name is the most frequent
string (ties: shortest, then alphabetical); the key is ``{dominio}|{slug}``.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field

import numpy as np
from django.utils.text import slugify

KEY_MAX = 200


@dataclass(frozen=True)
class ConceptString:
    dominio_uso: str
    concepto: str
    n_products: int


@dataclass
class CanonicalConcept:
    concept_key: str
    dominio_uso: str
    nombre_canonico: str
    n_products: int
    members: list[ConceptString] = field(default_factory=list)
    embedding: np.ndarray | None = None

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


def cluster_concepts(
    entries: list[ConceptString], vectors: np.ndarray, threshold: float = 0.90
) -> list[CanonicalConcept]:
    """Cluster concept strings per domain. ``vectors[i]`` is the embedding of ``entries[i]``."""
    if len(entries) != len(vectors):
        raise ValueError("entries and vectors differ in length")
    by_domain: dict[str, list[int]] = defaultdict(list)
    for i, entry in enumerate(entries):
        by_domain[entry.dominio_uso].append(i)

    merged: dict[str, tuple[str, list[int]]] = {}
    for dominio in sorted(by_domain):
        idx = by_domain[dominio]
        labels = _labels(np.asarray(vectors[idx], dtype=np.float32), threshold)
        groups: dict[int, list[int]] = defaultdict(list)
        for local, label in enumerate(labels):
            groups[int(label)].append(idx[local])
        for members_idx in groups.values():
            key = canonical_key(dominio, _pick_name([entries[i] for i in members_idx]))
            # two clusters whose names slugify identically become one concept
            merged.setdefault(key, (dominio, []))[1].extend(members_idx)

    out: list[CanonicalConcept] = []
    for key, (dominio, members_idx) in merged.items():
        members = [entries[i] for i in members_idx]
        weights = np.array([max(m.n_products, 1) for m in members], dtype=np.float32)
        centroid = (np.asarray(vectors[members_idx], dtype=np.float32) * weights[:, None]).sum(axis=0)
        norm = float(np.linalg.norm(centroid)) or 1.0
        out.append(
            CanonicalConcept(
                concept_key=key,
                dominio_uso=dominio,
                nombre_canonico=_pick_name(members),
                n_products=sum(m.n_products for m in members),
                members=members,
                embedding=(centroid / norm).astype(np.float32),
            )
        )
    return sorted(out, key=lambda c: (-c.n_products, c.concept_key))
