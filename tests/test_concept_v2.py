"""Competencia por concepto ``concepto-v2`` (agente-concepto-v2, H-705…, D-685…): búsquedas por función del LLM,
candidatos del índice de ``concepto-v1``, juez y conteo. Sin red: el LLM es una función falsa y el catálogo es pequeño.
"""

from __future__ import annotations

import numpy as np
import pytest

from saturation_engine.services.winners_v2 import concept_search as cs
from saturation_engine.services.winners_v2 import concept_v2 as cv

CATALOG = [
    # pid, identity, title
    (1, 10, "Minoxidil al 5% Kirkland"),
    (2, 11, "MINOXIDIL 5 % SOLUCION CAPILAR"),
    (3, 12, "Shampoo con minoxidil"),
    (4, 13, "Minoxidil barba x2"),
    (5, 14, "Cepillo para el cabello"),
    (6, 15, "Rebanador de queso acero"),
    (7, 16, "Rebanador de aguacate"),
    (8, 17, "Tiroides CLEAN selenio"),
    (9, 18, "Apoyo de tiroides 60 caps"),
    (10, 19, "Soporte tiroides natural"),
    (11, 20, "Profesional hair care minoxidil 5%"),
]


@pytest.fixture()
def idx():
    pids, idents, titles = zip(*CATALOG)
    return cs.SearchIndex.build(list(pids), list(idents), list(titles))


def _rows(idx, pids):
    return [int(np.searchsorted(idx.pids, p)) for p in pids]


def test_parse_halfvec_reads_pgvector_send_format():
    vals = np.array([0.5, -1.0, 2.0], dtype=">f2")
    blob = np.array([3, 0], dtype=">u2").tobytes() + vals.tobytes()
    out = cv.cs.parse_halfvec([blob, blob], dim=3)
    assert out.dtype == np.float32 and out.shape == (2, 3)
    assert out[0].tolist() == [0.5, -1.0, 2.0]
    assert cs.parse_halfvec([], dim=3).shape == (0, 3)


def test_clean_terms_folds_dedupes_and_caps_searches():
    t = cv.clean_terms({"producto": "minoxidil", "funcion": "crecer el cabello",
                        "busquedas": ["Minoxidil", "minoxidil", "Crecimiento Capilar", "", "a", "b", "c", "d"],
                        "marca": "X"}, max_queries=4)
    assert t["busquedas"] == ["minoxidil", "crecimiento capilar", "a", "b"]
    assert cv.clean_terms({"busquedas": []}) is None
    assert cv.clean_terms(None) is None


def test_query_alt_drops_generic_words_only_when_another_word_remains():
    assert cv.query_alt("suplemento tiroides") == (cs.stem("tiroides"),)
    assert cv.query_alt("tiroides natural") == (cs.stem("tiroides"),)
    assert cv.query_alt("suplemento") == (cs.stem("suplemento"),)  # nothing else: kept
    assert cv.query_alt("rebanador de queso") == (cs.stem("rebanador"), cs.stem("queso"))


def test_query_rows_falls_back_to_specific_single_words(idx):
    # «infeccion tiroides» matches nothing as a phrase: each specific word alone is tried
    rows = cv.query_rows("crecimiento tiroides", idx)
    got = {int(idx.pids[r]) for r in rows}
    assert {8, 9, 10} <= got
    # a phrase that already finds enough identities is not widened
    rows = cv.query_rows("rebanador queso", idx, min_identities=1)
    assert {int(idx.pids[r]) for r in rows} == {6}


def test_judged_labels_are_padded_and_validated():
    assert cv.judged({"r": ["mismo", "PARECIDO", "x"]}, 4) == ["mismo", "parecido", "otro", "otro"]
    assert cv.judged(None, 2) == ["otro", "otro"]
    assert cv.judged_bin({"r": ["si", "no", "sí"]}, 3) == ["mismo", "otro", "mismo"]


def test_judge_prompt_numbers_every_candidate():
    p = cv.judge_prompt({"producto": "minoxidil", "funcion": "crecer el cabello"}, "MINOXIDIL", ["a", "b"], "Belleza")
    assert "1. a" in p and "2. b" in p and "(2 etiquetas)" in p and "Belleza" in p


def test_candidates_one_listing_per_identity_without_own(idx):
    own = _rows(idx, [11])
    cand = cv.candidates({"busquedas": ["minoxidil"]}, idx, own, None, {**cv.CONCEPT_V2, "sem_neighbours": 0})
    pids = {int(idx.pids[r]) for r in cand.rows}
    assert pids == {1, 2, 3, 4}
    assert cand.lexical_identities == 4 and not cand.capped
    capped = cv.candidates({"busquedas": ["minoxidil"]}, idx, own, None,
                           {**cv.CONCEPT_V2, "sem_neighbours": 0, "max_candidates": 2})
    assert len(capped.rows) == 2 and capped.capped


def test_candidates_skip_too_broad_searches(idx):
    cand = cv.candidates({"busquedas": ["minoxidil"]}, idx, [], None,
                         {**cv.CONCEPT_V2, "sem_neighbours": 0, "max_query_rows": 2})
    assert cand.skipped == ["minoxidil"] and len(cand.rows) == 0


def test_nearest_ranks_by_cosine_in_chunks():
    mat = np.eye(4, dtype=np.float16)
    vec = cs.TitleVectors(mat=mat, ok=np.array([True, True, False, True]))
    cen = np.array([0.0, 0.8, 0.6, 0.1], dtype=np.float32)
    got = cv.nearest(vec, cen, k=3, chunk=2)
    assert [r for r, _ in got] == [1, 3, 0]  # row 2 has no vector


class FakeLLM:
    def __init__(self, terms, labels):
        self.terms, self.labels, self.calls = terms, labels, []

    def __call__(self, prompt, schema, system, think=False):
        self.calls.append(schema)
        if schema is cv.TERMS_SCHEMA:
            return self.terms, {"latency_s": 0.1}
        n = prompt.count("\n", prompt.index("proveedores:"), prompt.index("Devuelve")) - 2
        return {"r": self.labels[:n]}, {"latency_s": 0.2}


def test_measure_cluster_counts_own_and_accepted_identities(idx):
    own = _rows(idx, [11])
    llm = FakeLLM({"producto": "minoxidil", "funcion": "crecer el cabello", "busquedas": ["minoxidil"], "marca": ""},
                  ["mismo", "parecido", "otro", "mismo"])
    r = cv.measure_cluster(["Profesional hair care minoxidil 5%"], "Belleza", own, idx, None, llm,
                           {**cv.CONCEPT_V2, "sem_neighbours": 0})
    assert r["suppliers"] == 1 + 3  # own + mismo, parecido, mismo
    assert r["level"] == "mid"
    assert r["breakdown"]["same_suppliers"] == 3
    assert r["breakdown"]["kind"] == "function" and r["breakdown"]["use_mismatch"] is False
    assert len(r["breakdown"]["judged"]) == 4
    only_same = cv.measure_cluster(["x minoxidil"], "Belleza", own, idx, None, llm,
                                   {**cv.CONCEPT_V2, "sem_neighbours": 0, "accept": ["mismo"]})
    assert only_same["suppliers"] == 3


def test_measure_cluster_without_terms_is_none(idx):
    llm = FakeLLM({"producto": "", "funcion": "", "busquedas": [], "marca": ""}, [])
    assert cv.measure_cluster(["?"], None, [], idx, None, llm) is None


def test_measure_cluster_judges_in_chunks(idx):
    llm = FakeLLM({"producto": "minoxidil", "funcion": "f", "busquedas": ["minoxidil"], "marca": ""},
                  ["mismo"] * 10)
    r = cv.measure_cluster(["m"], None, _rows(idx, [11]), idx, None, llm,
                           {**cv.CONCEPT_V2, "sem_neighbours": 0, "judge_chunk": 3})
    assert r["suppliers"] == 5
    assert sum(1 for s in llm.calls if s is not cv.TERMS_SCHEMA) == 2  # 4 candidates in chunks of 3
