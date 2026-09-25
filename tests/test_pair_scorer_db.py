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


def test_write_pair_scores_records_provenance():
    """D-164 / D-172: pairs build, per-row feature hash and model SHA-1 are stored with each score."""
    s = _scores(3, 0.3)
    s["features_hash"] = ["a" * 16, "b" * 16, "c" * 16]
    write_pair_scores(s, "ps-prov", "psf-v1", pairs_build_version="rv2.9", model_sha1="f" * 40)
    rows = list(PairScore.objects.filter(model_version="ps-prov").order_by("pid_a")
                .values_list("pairs_build_version", "features_hash", "model_sha1"))
    assert rows == [("rv2.9", "a" * 16, "f" * 40), ("rv2.9", "b" * 16, "f" * 40), ("rv2.9", "c" * 16, "f" * 40)]
    write_pair_scores(_scores(2, 0.3), "ps-prov2", "psf-v1")  # older callers: provenance stays NULL
    assert set(PairScore.objects.filter(model_version="ps-prov2").values_list("pairs_build_version", "features_hash",
                                                                               "model_sha1")) == {(None, None, None)}


def test_migration_0022_backfills_the_pairs_build_only_where_provable():
    """A score gets the candidate_pairs build only if the pair is there and its build was written first."""
    import importlib
    from datetime import timedelta

    from django.db import connection
    from django.utils import timezone

    from saturation_engine.models import CandidatePair

    mig = importlib.import_module("saturation_engine.migrations.0022_hardening")
    now = timezone.now()
    for a, b in ((1, 1001), (2, 1002), (3, 1003)):
        CandidatePair.objects.create(pid_a=a, pid_b=b, same_supplier=False, build_version="rv2.1")
    CandidatePair.objects.filter(pid_a=3).update(created_at=now + timedelta(hours=2))  # rebuilt after scoring
    scored = now + timedelta(hours=1)
    PairScore.objects.bulk_create([
        PairScore(pid_a=a, pid_b=b, p_same=0.5, model_version="ps1", features_version="psf-v1", scored_at=scored)
        for a, b in ((1, 1001), (2, 1002), (3, 1003), (4, 1004))
    ])
    PairScore.objects.filter(pid_a=2).update(pairs_build_version="rv-x")  # already known: untouched
    with connection.cursor() as cur:
        cur.execute(mig.BACKFILL_PAIRS_BUILD)
    got = dict(PairScore.objects.values_list("pid_a", "pairs_build_version"))
    assert got == {1: "rv2.1", 2: "rv-x", 3: None, 4: None}
