"""DB test of ``pair_scores``: COPY writer idempotent per version, other versions untouched."""

from __future__ import annotations

import pandas as pd
import pytest
from django.db import IntegrityError, transaction

from saturation_engine.models import PairScore
from saturation_engine.services.pair_scorer.predict import write_pair_scores

pytestmark = pytest.mark.django_db


def _scores(n, p=0.5):
    return pd.DataFrame({"pid_a": list(range(1, n + 1)), "pid_b": list(range(1001, 1001 + n)), "p_same": [p] * n})


def test_write_pair_scores_is_idempotent_per_version():
    r1 = write_pair_scores(_scores(5, 0.2), "ps-test-a", "psf-v1")
    assert r1 == {"deleted": 0, "written": 5, "seconds": r1["seconds"]}
    write_pair_scores(_scores(3, 0.9), "ps-test-b", "psf-v1")
    r2 = write_pair_scores(_scores(4, 0.4), "ps-test-a", "psf-v1")
    assert r2["deleted"] == 5 and r2["written"] == 4
    assert PairScore.objects.filter(model_version="ps-test-a").count() == 4
    assert set(PairScore.objects.filter(model_version="ps-test-a").values_list("p_same", flat=True)) == {0.4}
    assert PairScore.objects.filter(model_version="ps-test-b").count() == 3  # untouched


def test_write_pair_scores_rejects_bad_rows():
    bad = pd.DataFrame({"pid_a": [5], "pid_b": [2], "p_same": [0.1]})
    with pytest.raises(ValueError):
        write_pair_scores(bad, "ps-test-c", "psf-v1")
    nan = pd.DataFrame({"pid_a": [1], "pid_b": [2], "p_same": [float("nan")]})
    with pytest.raises(ValueError):
        write_pair_scores(nan, "ps-test-c", "psf-v1")
    with pytest.raises(IntegrityError), transaction.atomic():
        PairScore.objects.create(pid_a=9, pid_b=3, p_same=0.5, model_version="x", features_version="f",
                                 scored_at=pd.Timestamp.now(tz="UTC"))
