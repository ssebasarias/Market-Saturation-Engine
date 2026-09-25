"""Etiquetas de confianza (CLAUDE) en el entrenamiento del scorer: ``human_weight`` y la exclusión de pares de
prueba de la validación cruzada (agente-calibracion, D-211). Sin BD."""

from __future__ import annotations

import numpy as np
import pandas as pd

from saturation_engine.services.pair_scorer import features as F
from saturation_engine.services.pair_scorer import labels as L
from saturation_engine.services.pair_scorer import train as T
from saturation_engine.services.pair_scorer.config import MODEL_V1, merged


def _pairs():
    rows = []
    for k in range(1, 21):
        a, b = 2 * k - 1, 2 * k
        rows.append({"pid_a": a, "pid_b": b, "supplier_a": 100 + a, "supplier_b": 100 + b,
                     "visual_cos": 0.99 if k <= 5 else (0.5 if k <= 12 else 0.85), "visual_max_img": 0.9,
                     "title_cos_minilm": 0.4 if 5 < k <= 12 else 0.8, "title_cos_bge": 0.6, "token_jaccard": 0.2,
                     "price_ratio": 0.9, "n_lanes_raw": 1, "phash_min_hamming": 0 if k <= 5 else None})
    return F.pair_frame_from_records(rows)


def _products():
    return F.ProductTable.from_records([
        {"product_id": i, "supplier_id": 100 + i, "price": 20000.0, "title_core": f"t{i}", "categories": {"hogar"},
         "weight": None, "volume": None, "has_image": True, "dominio": None} for i in range(1, 41)])


def test_claude_labels_become_pos_human_and_neg_human_with_source_counts():
    pairs = _pairs()
    phash = pd.DataFrame({"pid_a": [1, 3], "pid_b": [2, 4], "hamming": [0, 0]})
    human = {(25, 26): "SAME", (28, 27): "VARIANT", (29, 30): "DIFFERENT", (31, 32): "UNSURE",
             (1, 2): "DIFFERENT"}  # a CLAUDE DIFFERENT overrides the free pHash positive
    src = {k: "CLAUDE" for k in human}
    ls = L.build_labels(pairs, _products(), phash, [], human, human_sources=src)
    fr = ls.frame.set_index(["pid_a", "pid_b"])
    assert fr.loc[(25, 26), "source"] == "pos_human" and fr.loc[(25, 26), "y"] == 1
    assert fr.loc[(27, 28), "source"] == "pos_human"
    assert fr.loc[(29, 30), "source"] == "neg_human" and fr.loc[(29, 30), "y"] == 0
    assert fr.loc[(1, 2), "y"] == 0 and fr.loc[(1, 2), "sources"] == "neg_human"
    assert (31, 32) not in fr.index or fr.loc[(31, 32), "source"] != "pos_human"
    assert ls.stats["human_label_counts"]["by_source"] == {"CLAUDE": {"pos": 2, "neg": 2}}
    assert ls.stats["human_label_counts"]["ignored_unsure"] == 1


def test_drop_pairs_removes_every_row_of_the_test_pairs():
    fr = pd.DataFrame({"pid_a": [1, 3, 5, 7], "pid_b": [2, 4, 6, 8], "y": [1, 0, 1, 0]})
    out, n = L.drop_pairs(fr, {(4, 3), (7, 8)})
    assert n == 2 and out[["pid_a", "pid_b"]].values.tolist() == [[1, 2], [5, 6]]
    out, n = L.drop_pairs(fr, set())
    assert n == 0 and len(out) == 4


def test_human_weight_multiplies_only_trusted_rows():
    lab = pd.DataFrame({"y": [1, 0, 1, 0, 1, 0], "has_visual": [True] * 6,
                        "source": ["pos_human", "neg_human", "pos_phash", "neg_clear", "pos_title", "neg_same_cat"]})
    base = T.training_weights(MODEL_V1, lab)
    assert np.allclose(base, T.stratified_weights(lab["y"].to_numpy(), lab["has_visual"].to_numpy()))
    w5 = T.training_weights(merged(MODEL_V1, human_weight=5.0), lab)
    assert np.allclose(w5[:2], base[:2] * 5) and np.allclose(w5[2:], base[2:])
    assert MODEL_V1["human_weight"] == 1.0  # ps1 behaviour unchanged by default
