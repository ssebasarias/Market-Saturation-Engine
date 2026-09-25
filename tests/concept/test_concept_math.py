"""Embedding cache, canonicalisation and kNN propagation (pure functions, no LLM, no DB)."""

from __future__ import annotations

import json

import numpy as np
import pytest

from saturation_engine.services import concept_embeddings as emb
from saturation_engine.services.concept_canonical import (
    ConceptString,
    canonical_key,
    cluster_concepts,
)
from saturation_engine.services.concept_propagation import knn_vote


def _unit(*vals):
    v = np.array(vals, dtype=np.float32)
    return v / np.linalg.norm(v)


# ------------------------------------------------------------------ embedder / cache
class FakeResp:
    def __init__(self, payload, status=200):
        self._p, self.status_code, self.text = payload, status, json.dumps(payload)

    def json(self):
        return self._p


class FakeSession:
    def __init__(self):
        self.calls = []

    def post(self, url, json=None, timeout=None):  # noqa: A002
        self.calls.append(json)
        return FakeResp({"embeddings": [[float(len(t)), 1.0, 0.0] for t in json["input"]]})


def test_ollama_embedder_batches_and_normalises():
    session = FakeSession()
    embedder = emb.OllamaEmbedder(model="bge-m3", base_url="http://x", batch_size=2, session=session)
    out = embedder.embed(["a", "bb", "ccc"])
    assert out.shape == (3, 3)
    assert len(session.calls) == 2
    assert session.calls[0]["model"] == "bge-m3" and session.calls[0]["input"] == ["a", "bb"]
    assert np.allclose(np.linalg.norm(out, axis=1), 1.0)


def test_embedding_cache_roundtrip_and_only_embeds_missing(tmp_path):
    session = FakeSession()
    embedder = emb.OllamaEmbedder(model="bge-m3", base_url="http://x", batch_size=64, session=session)
    cache = emb.EmbeddingCache(tmp_path / "t.npy")
    m1 = cache.get_matrix(["uno", "dos"], embedder)
    assert m1.shape == (2, 3) and len(session.calls) == 1
    cache.save()
    cache2 = emb.EmbeddingCache(tmp_path / "t.npy")
    m2 = cache2.get_matrix(["dos", "tres", "uno"], embedder)
    assert len(session.calls) == 2 and session.calls[1]["input"] == ["tres"]
    assert np.allclose(m2[0], m1[1]) and np.allclose(m2[2], m1[0])


class WordEmbedder:
    """Deterministic distinct vectors per text (the fake session above maps equal lengths alike)."""

    def embed(self, texts):
        out = np.zeros((len(texts), 8), dtype=np.float32)
        for i, t in enumerate(texts):
            out[i, sum(map(ord, t)) % 8] = 1.0
            out[i, len(t) % 8] += 0.5
        return out / np.linalg.norm(out, axis=1, keepdims=True)


def test_embedding_cache_never_pairs_keys_with_another_writers_matrix(tmp_path):
    """Review 2 (H-185): two runs saving the same cache interleave their two files (npy of one,
    keys of the other, same length): the reload served one text's vector for another text."""
    path = tmp_path / "c.npy"
    a, b = emb.EmbeddingCache(path), emb.EmbeddingCache(path)
    a.get_matrix(["peluche de juguete", "taladro"], WordEmbedder())
    b.get_matrix(["lampara", "cobija"], WordEmbedder())
    a.save()
    keys_of_a = path.with_suffix(".keys.json").read_bytes()
    b.save()
    path.with_suffix(".keys.json").write_bytes(keys_of_a)  # interleaving: B's matrix, A's keys
    c = emb.EmbeddingCache(path)
    got = c.get_matrix(["peluche de juguete", "taladro"], WordEmbedder())
    assert np.allclose(got, WordEmbedder().embed(["peluche de juguete", "taladro"]))


def test_embedding_cache_is_per_model(tmp_path):
    path = tmp_path / "c.npy"
    first = emb.EmbeddingCache(path, model="bge-m3")
    first.get_matrix(["peluche"], WordEmbedder())
    first.save()
    assert len(emb.EmbeddingCache(path, model="bge-m3")) == 1
    assert len(emb.EmbeddingCache(path, model="otro-modelo")) == 0  # never reuse another model's vectors


def test_embedding_cache_reads_the_legacy_key_list(tmp_path):
    path = tmp_path / "c.npy"
    np.save(path, WordEmbedder().embed(["uno", "dos"]))
    path.with_suffix(".keys.json").write_text(json.dumps([emb.text_key("uno"), emb.text_key("dos")]), encoding="utf-8")
    assert len(emb.EmbeddingCache(path, model="bge-m3")) == 2


# ------------------------------------------------------------------ canonicalisation
def test_canonical_key_is_domain_plus_slug():
    assert canonical_key("salud_bienestar", "Peluche térmico de semillas para cólicos") == (
        "salud_bienestar|peluche-termico-de-semillas-para-colicos"
    )


def test_cluster_concepts_merges_synonyms_only_inside_domain():
    entries = [
        ConceptString("juguetes_juegos", "peluche de juguete", 10),
        ConceptString("juguetes_juegos", "peluche juguete", 3),
        ConceptString("juguetes_juegos", "carro de control remoto", 4),
        ConceptString("mascotas", "peluche de juguete", 2),  # same text, other domain
    ]
    vecs = np.stack([
        _unit(1, 0.02, 0), _unit(1, 0.05, 0), _unit(0, 1, 0), _unit(1, 0.02, 0),
    ])
    concepts = cluster_concepts(entries, vecs, threshold=0.90)
    keys = {c.concept_key: c for c in concepts}
    assert set(keys) == {
        "juguetes_juegos|peluche-de-juguete",
        "juguetes_juegos|carro-de-control-remoto",
        "mascotas|peluche-de-juguete",
    }
    toy = keys["juguetes_juegos|peluche-de-juguete"]
    assert toy.n_products == 13
    assert set(toy.aliases) == {"peluche de juguete", "peluche juguete"}
    assert toy.nombre_canonico == "peluche de juguete"  # most frequent string wins
    assert toy.embedding.shape == (3,)
    assert np.isclose(np.linalg.norm(toy.embedding), 1.0)
    mapping = {(a.dominio_uso, a.concepto): c.concept_key for c in concepts for a in c.members}
    assert mapping[("juguetes_juegos", "peluche juguete")] == "juguetes_juegos|peluche-de-juguete"
    assert mapping[("mascotas", "peluche de juguete")] == "mascotas|peluche-de-juguete"


def test_cluster_concepts_threshold_keeps_distant_strings_apart():
    entries = [ConceptString("salud_bienestar", "a", 1), ConceptString("salud_bienestar", "b", 1)]
    vecs = np.stack([_unit(1, 0, 0), _unit(0.8, 0.6, 0)])  # cos = 0.8
    assert len(cluster_concepts(entries, vecs, threshold=0.90)) == 2
    assert len(cluster_concepts(entries, vecs, threshold=0.75)) == 1


def test_cluster_concepts_tie_breaks_are_deterministic():
    entries = [ConceptString("hogar_cocina", "termo", 2), ConceptString("hogar_cocina", "termo x", 2)]
    vecs = np.stack([_unit(1, 0, 0), _unit(1, 0.01, 0)])
    (only,) = cluster_concepts(entries, vecs, threshold=0.90)
    assert only.nombre_canonico == "termo"  # tie on count -> shortest


# ------------------------------------------------------------------ kNN propagation
def test_knn_vote_assigns_majority_when_similar_and_agreeing():
    seeds = np.stack([_unit(1, 0, 0), _unit(1, 0.05, 0), _unit(1, 0.1, 0), _unit(0, 1, 0)])
    labels = ["A", "A", "B", "C"]
    targets = np.stack([_unit(1, 0.03, 0)])
    (vote,) = knn_vote(targets, seeds, labels, k=10, min_sim=0.92, min_agreement=0.6, floor=0.80)
    assert vote.label == "A"
    assert vote.reason == "asignado"
    assert vote.agreement == pytest.approx(2 / 3)
    assert vote.best_sim > 0.99
    assert vote.best_index in (0, 1)


def test_knn_vote_rejects_low_similarity_and_disagreement():
    seeds = np.stack([_unit(1, 0, 0), _unit(1, 0.02, 0)])
    labels = ["A", "B"]
    far = np.stack([_unit(0, 0, 1)])
    (v1,) = knn_vote(far, seeds, labels, k=10, min_sim=0.92, min_agreement=0.67, floor=0.80)
    assert v1.label is None and v1.reason == "sin_vecinos"
    mid = np.stack([_unit(1, 0.5, 0)])  # cos ~0.89-0.90 with both
    (v2,) = knn_vote(mid, seeds, labels, k=10, min_sim=0.92, min_agreement=0.67, floor=0.80)
    assert v2.label is None and v2.reason == "similitud_baja"
    close = np.stack([_unit(1, 0.01, 0)])
    (v3,) = knn_vote(close, seeds, labels, k=10, min_sim=0.92, min_agreement=0.67, floor=0.80)
    assert v3.label is None and v3.reason == "desacuerdo"


def test_knn_vote_requires_top1_in_majority():
    # majority is B (2 of 3) but the single closest seed says A -> refuse
    seeds = np.stack([_unit(1, 0, 0), _unit(1, 0.2, 0), _unit(1, 0.21, 0)])
    labels = ["A", "B", "B"]
    target = np.stack([_unit(1, 0.0, 0)])
    (vote,) = knn_vote(target, seeds, labels, k=10, min_sim=0.92, min_agreement=0.6, floor=0.80)
    assert vote.label is None and vote.reason == "top1_discrepa"


def test_knn_vote_two_of_three_meets_067():
    seeds = np.stack([_unit(1, 0, 0), _unit(1, 0.01, 0), _unit(1, 0.3, 0)])
    labels = ["A", "A", "B"]
    (vote,) = knn_vote(np.stack([_unit(1, 0, 0)]), seeds, labels, k=10, min_sim=0.92,
                       min_agreement=0.67, floor=0.80)
    assert vote.label == "A" and vote.agreement == pytest.approx(2 / 3)


def test_knn_vote_excludes_masked_neighbours():
    seeds = np.stack([_unit(1, 0, 0), _unit(1, 0.02, 0)])
    labels = ["A", "B"]
    target = np.stack([_unit(1, 0, 0)])
    exclude = [{0}]
    (vote,) = knn_vote(target, seeds, labels, k=10, min_sim=0.92, min_agreement=0.67, floor=0.80,
                       exclude=exclude)
    assert vote.label == "B"


# ------------------------------------------------------------------ stable keys across runs (H-196, D-173)
def _peluche_world(n_juguete=10, n_de_juguete=3):
    entries = [
        ConceptString("juguetes_juegos", "peluche de juguete", n_de_juguete),
        ConceptString("juguetes_juegos", "peluche juguete", n_juguete),
        ConceptString("juguetes_juegos", "carro de control remoto", 4),
    ]
    vecs = np.stack([_unit(1, 0.02, 0), _unit(1, 0.05, 0), _unit(0, 1, 0)])
    return entries, vecs


def test_frequencies_changing_keep_the_existing_key_and_name():
    """H-196: with two more 'peluche juguete' cards the most frequent string changes and the key used
    to jump from ...|peluche-de-juguete to ...|peluche-juguete, orphaning the concept."""
    from saturation_engine.services.concept_canonical import ExistingConcept

    first = {c.concept_key: c for c in cluster_concepts(*_peluche_world(n_juguete=2, n_de_juguete=3))}
    assert "juguetes_juegos|peluche-de-juguete" in first
    existing = [ExistingConcept(c.concept_key, c.dominio_uso, c.nombre_canonico, c.aliases) for c in first.values()]
    entries, vecs = _peluche_world(n_juguete=10, n_de_juguete=3)
    fresh = {c.concept_key for c in cluster_concepts(entries, vecs)}
    assert "juguetes_juegos|peluche-juguete" in fresh  # without the registry: the key moves (old behaviour)
    stable = {c.concept_key: c for c in cluster_concepts(entries, vecs, existing=existing)}
    assert set(stable) == set(first)
    toy = stable["juguetes_juegos|peluche-de-juguete"]
    assert toy.nombre_canonico == "peluche de juguete" and toy.n_products == 13
    assert toy.kept_existing_key


def test_existing_key_needs_half_of_the_group_and_goes_to_one_group_only():
    from saturation_engine.services.concept_canonical import ExistingConcept

    entries = [
        ConceptString("hogar_cocina", "termo", 2),
        ConceptString("hogar_cocina", "termo metalico", 1),
        ConceptString("hogar_cocina", "botella termica", 30),  # joins the group, not an alias of the old concept
    ]
    vecs = np.stack([_unit(1, 0, 0), _unit(1, 0.01, 0), _unit(1, 0.02, 0)])
    old = [ExistingConcept("hogar_cocina|termo", "hogar_cocina", "termo", ["termo", "termo metalico"])]
    (only,) = cluster_concepts(entries, vecs, existing=old)
    # 3 of 33 cards were aliases of hogar_cocina|termo (< 50 %): the group is a new concept
    assert only.concept_key == "hogar_cocina|botella-termica" and not only.kept_existing_key
    # other domain: never inherits a key
    other = [ExistingConcept("salud_bienestar|termo", "salud_bienestar", "termo", ["termo"])]
    assert cluster_concepts(entries[:2], vecs[:2], existing=other)[0].concept_key == "hogar_cocina|termo"
    # two groups overlapping the same old concept: the one with more shared cards keeps its key
    entries = [ConceptString("hogar_cocina", "termo", 5), ConceptString("hogar_cocina", "vaso termico", 2)]
    vecs = np.stack([_unit(1, 0, 0), _unit(0, 1, 0)])
    old = [ExistingConcept("hogar_cocina|termo-vaso", "hogar_cocina", "termo vaso", ["termo", "vaso termico"])]
    got = {c.concept_key: c.aliases for c in cluster_concepts(entries, vecs, existing=old)}
    assert got == {"hogar_cocina|termo-vaso": ["termo"], "hogar_cocina|vaso-termico": ["vaso termico"]}


def test_cluster_concepts_is_independent_of_input_order():
    entries, vecs = _peluche_world()
    a = cluster_concepts(entries, vecs)
    order = [2, 0, 1]
    b = cluster_concepts([entries[i] for i in order], vecs[order])
    assert [(c.concept_key, c.nombre_canonico, c.aliases, c.n_products) for c in a] == [
        (c.concept_key, c.nombre_canonico, c.aliases, c.n_products) for c in b]
    assert all(np.allclose(x.embedding, y.embedding) for x, y in zip(a, b))


def test_knn_vote_ties_break_by_seed_order_not_by_argpartition():
    """H-197: argpartition + argsort leave the order of equal similarities to the partition algorithm;
    the best neighbour (and the neighbours kept at the k boundary) must depend on the seed order only."""
    sims = [0.5, 0.5, 0.25, 0.25, 0.25, 0.5, 0.25, 0.0, 0.0, 0.0, 0.0, 0.25, 0.25, 0.0, 0.25, 0.5, 0.25, 0.75,
            0.5, 0.0, 0.75, 0.75, 0.75, 0.0, 0.75, 0.5, 0.75, 0.5, 0.5, 0.25, 0.75, 0.75, 0.5, 0.25]
    seeds = np.array([[a, np.sqrt(1 - a * a), 0.0] for a in sims], dtype=np.float32)
    target = np.array([[1.0, 0.0, 0.0]], dtype=np.float32)
    (v,) = knn_vote(target, seeds, [f"s{i}" for i in range(len(sims))], k=8, min_sim=0.5, min_agreement=0.1,
                    floor=0.1)
    assert v.best_index == 17  # the first seed at the top similarity (0.75)
    assert [j for j, _ in v.neighbors] == [17, 20, 21, 22, 24, 26, 30, 31]
