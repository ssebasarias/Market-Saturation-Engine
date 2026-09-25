"""H-131: scripts/similarity_study.py must not reuse a kNN cache built from another snapshot."""

from __future__ import annotations

import importlib.util
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]


def _study():
    spec = importlib.util.spec_from_file_location("similarity_study", ROOT / "scripts" / "similarity_study.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_cached_knn_is_recomputed_when_the_snapshot_changes(tmp_path, monkeypatch):
    study = _study()
    monkeypatch.setattr(study, "CACHE_DIR", tmp_path)
    calls = []

    def fake_knn(X, rows, sup, k, floor):
        calls.append(len(rows))
        return {"nbr": np.zeros((len(rows), 1), np.int64), "sim": np.zeros((len(rows), 1), np.float32),
                "rows": rows}

    monkeypatch.setattr(study, "knn_exact", fake_knn)
    X = np.eye(3, dtype=np.float32)
    rows = np.arange(3)
    D = {"tag": "full", "pid": np.array([10, 20, 30]), "sup": np.array([1, 2, 3])}
    study.cached_knn("vis", D, X, rows, None)
    study.cached_knn("vis", D, X, rows, None)
    assert calls == [3]  # second call served from the cache

    D2 = {**D, "pid": np.array([10, 20, 31])}  # --refresh after the catalogue changed
    study.cached_knn("vis", D2, X, rows, None)
    X2 = X.copy()
    X2[0, 1] = 0.5  # embeddings recomputed, same products
    study.cached_knn("vis", D, X2, rows, None)
    assert calls == [3, 3, 3]
