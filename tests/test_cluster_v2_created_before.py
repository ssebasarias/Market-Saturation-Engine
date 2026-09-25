"""``build_clusters_v2 --created-before``: a build over a growing catalogue is a consistent snapshot (H-270, D-240).

Listings loaded after the cut-off have no visual embedding, title embedding or candidate pairs yet; without the
cut-off they would enter the build as unpaired singletons (and as UNVERIFIED k = 1 winner candidates).
"""

from __future__ import annotations

import datetime as dt
import json

import pytest
from django.core.management.base import CommandError

from tests.test_cluster_v2_db import _clusters, _run, world  # noqa: F401  (fixture)

CUT = dt.datetime(2026, 9, 25, 13, 0, tzinfo=dt.timezone(dt.timedelta(hours=-5)))


def _age(pids, when):
    from saturation_engine.models import Product

    Product.objects.filter(product_id__in=pids).update(created_at=when)


@pytest.mark.django_db
def test_created_before_drops_later_listings_and_their_pairs(world, tmp_path):  # noqa: F811
    _age(list(range(1, 13)), CUT - dt.timedelta(hours=2))
    _age([10, 11], CUT + dt.timedelta(minutes=1))  # loaded after the snapshot
    summary = tmp_path / "s.json"
    text = _run("--build", "tc1", "--no-judge", "--created-before", CUT.isoformat(), "--summary-json", str(summary))
    assert "cargados hasta 2026-09-25T13:00:00-05:00" in text
    groups = _clusters("tc1")
    members = {p for g in groups for p in g}
    assert 10 not in members and 11 not in members
    assert [1, 2, 3, 4, 5] in groups and [9] in groups
    s = json.loads(summary.read_text(encoding="utf-8"))
    assert s["options"]["created_before"] == "2026-09-25T13:00:00-05:00"
    assert s["universe"]["n_products"] == 9  # 1..9 (12 is inactive)
    # the pairs touching 10 or 11 are outside the universe
    from saturation_engine.models import PairDecision

    assert not PairDecision.objects.filter(build_version="tc1", pid_b__in=[10, 11]).exists()


@pytest.mark.django_db
def test_without_created_before_the_universe_is_unchanged(world):  # noqa: F811
    _age([10, 11], CUT + dt.timedelta(minutes=1))
    _run("--build", "tc2", "--no-judge")
    members = {p for g in _clusters("tc2") for p in g}
    assert {10, 11} <= members


@pytest.mark.django_db
def test_created_before_needs_an_offset_and_a_datetime(world):  # noqa: F811
    with pytest.raises(CommandError, match="UTC offset"):
        _run("--build", "tc3", "--no-judge", "--created-before", "2026-09-25T13:00:00")
    with pytest.raises(CommandError, match="not an ISO datetime"):
        _run("--build", "tc3", "--no-judge", "--created-before", "ayer")
