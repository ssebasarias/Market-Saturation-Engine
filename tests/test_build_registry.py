"""Build registry and explicit publication (D-125, D-170; H-135, H-149).

* ``build_clusters_v2`` registers ``building`` -> ``ready`` (``failed`` on an exception);
* ``score_winners_v2`` records the scored winners in ``summary``;
* ``publish_build`` publishes one build per kind and un-publishes the previous one;
* the API default build: published > latest ready (or unregistered) with winners > latest ready
  > demo; never a ``building`` / ``failed`` build.
"""

from __future__ import annotations

import os
import zlib
from datetime import timedelta
from io import StringIO
from unittest import mock

import pytest
from django.core.management import call_command
from django.core.management.base import CommandError
from django.db import IntegrityError, transaction
from django.utils import timezone
from rest_framework.test import APIClient

from saturation_engine.models import BuildRegistry, ClusterV2, Product, WinnerV2
from saturation_engine.models.warehouse import Supplier
from saturation_engine.services import build_registry as reg
from saturation_engine.views.v2 import common
from tests.optional_tables import tables_hidden

pytestmark = pytest.mark.django_db


def _build(name: str, *, winners: bool = True, minutes_ago: int = 0, n: int = 1) -> list[ClusterV2]:
    """``n`` PRODUCT clusters of build ``name`` written ``minutes_ago`` (and their WinnerV2 rows)."""
    sup, _ = Supplier.objects.get_or_create(supplier_id=1)
    out = []
    for i in range(n):
        pid = zlib.crc32(f"{name}/{i}".encode()) % 10_000_000 + 1000
        p, _ = Product.objects.get_or_create(product_id=pid, defaults={"supplier": sup, "title": f"{name} {i}",
                                                                        "listing_kind": "PRODUCT"})
        c = ClusterV2.objects.create(level=ClusterV2.LEVEL_PRODUCT, canonical_title=f"{name} {i}",
                                     representative_product=p, n_listings=1, n_suppliers=1, build_version=name)
        ClusterV2.objects.filter(pk=c.pk).update(created_at=timezone.now() - timedelta(minutes=minutes_ago))
        if winners:
            WinnerV2.objects.create(cluster=c, n_suppliers=1, winner_score=0.5, is_candidate=True,
                                    verification_status="VERIFIED", build_version=name)
        out.append(c)
    return out


def _status(name: str) -> str:
    return BuildRegistry.objects.get(pk=name).status


# --------------------------------------------------------------------------- default build selection
def test_building_and_failed_builds_are_never_the_default():
    _build("old", minutes_ago=30)
    _build("new", minutes_ago=1)
    assert common.latest_build() == "new"  # unregistered builds behave as before (D-111)
    reg.mark_building("new")
    assert common.latest_build() == "old"
    reg.mark_failed("new", "boom")
    assert common.latest_build() == "old"
    reg.mark_ready("new")
    assert common.latest_build() == "new"


def test_published_build_wins_over_a_newer_ready_one():
    _build("cv-a", minutes_ago=30)
    _build("cv-b", minutes_ago=1)
    reg.mark_ready("cv-a")
    reg.mark_ready("cv-b")
    reg.publish("cv-a")
    assert common.latest_build() == "cv-a"
    cat = {b["build_version"]: b for b in common.build_catalog()}
    assert cat["cv-a"]["status"] == "published" and cat["cv-b"]["status"] == "ready"
    assert common.select_default_build(common.build_catalog())[1] == "published"


def test_fallback_prefers_the_latest_ready_build_with_winners():
    _build("scored", minutes_ago=30)
    _build("unscored", winners=False, minutes_ago=1)
    reg.mark_ready("scored")
    reg.mark_ready("unscored")
    assert common.select_default_build(common.build_catalog()) == ("scored", "latest_ready_with_winners")
    WinnerV2.objects.filter(build_version="scored").delete()
    assert common.select_default_build(common.build_catalog()) == ("unscored", "latest_ready")


def test_demo_only_and_empty_database():
    assert common.select_default_build(common.build_catalog()) == (None, "none")
    _build("demo", minutes_ago=1)
    assert common.select_default_build(common.build_catalog()) == ("demo", "demo")
    _build("real", minutes_ago=30)
    assert common.latest_build() == "real"


def test_without_the_registry_table_the_api_keeps_d111_and_helpers_do_nothing():
    _build("x1", minutes_ago=30)
    _build("x2", minutes_ago=1)
    with tables_hidden("build_registry"):
        assert common.latest_build() == "x2"
        assert reg.mark_building("x2") == {"registered": False, "was_published": False}
        assert reg.mark_ready("x2") is False
        assert reg.registry_map() == {}
        with pytest.raises(reg.PublishError):
            reg.publish("x1")


# --------------------------------------------------------------------------- publication
def test_publish_unpublishes_the_previous_build_and_only_one_is_published():
    _build("p1", minutes_ago=30)
    _build("p2", minutes_ago=1)
    reg.mark_ready("p1")
    reg.mark_ready("p2")
    out = reg.publish("p1")
    assert out["published"] == "p1" and out["unpublished"] == []
    out = reg.publish("p2", notes="cv2.3 revisado")
    assert out["unpublished"] == ["p1"]
    assert (_status("p1"), _status("p2")) == ("ready", "published")
    assert "cv2.3 revisado" in BuildRegistry.objects.get(pk="p2").notes
    # the partial unique index forbids a second published build even with a raw update
    with pytest.raises(IntegrityError), transaction.atomic():
        BuildRegistry.objects.filter(pk="p1").update(status="published")


def test_publish_refuses_missing_building_failed_unscored_and_demo_unless_forced():
    with pytest.raises(reg.PublishError, match="no tiene clústeres"):
        reg.publish("nope")
    _build("b1")
    reg.mark_building("b1")
    with pytest.raises(reg.PublishError, match="building"):
        reg.publish("b1")
    reg.mark_failed("b1", "x")
    with pytest.raises(reg.PublishError, match="failed"):
        reg.publish("b1")
    _build("b2", winners=False)
    reg.mark_ready("b2")
    with pytest.raises(reg.PublishError, match="score_winners_v2"):
        reg.publish("b2")
    _build("demo")
    with pytest.raises(reg.PublishError, match="demo"):
        reg.publish("demo")
    assert reg.publish("b2", force=True)["published"] == "b2"


def test_publish_registers_a_build_written_by_older_code():
    _build("legacy", n=2)
    assert not BuildRegistry.objects.filter(pk="legacy").exists()
    reg.publish("legacy")
    row = BuildRegistry.objects.get(pk="legacy")
    assert row.status == "published" and row.published_at is not None
    assert row.summary["clusters"]["PRODUCT"] == 2 and "publish_build" in row.notes


def test_rebuilding_the_published_build_unpublishes_it():
    _build("cvp")
    reg.publish("cvp")
    assert reg.mark_building("cvp") == {"registered": True, "was_published": True}
    assert _status("cvp") == "building" and BuildRegistry.objects.get(pk="cvp").summary == {}


def test_record_winners_keeps_status_and_registers_unknown_builds():
    _build("w1")
    reg.mark_ready("w1")
    assert reg.record_winners("w1", {"candidates": 1}) == {"registered": True, "status": "ready"}
    s = BuildRegistry.objects.get(pk="w1").summary
    assert s["winners"]["candidates"] == 1 and "scored_at" in s["winners"] and "clusters" in s
    _build("w2")
    assert reg.record_winners("w2", {"candidates": 1})["status"] == "ready"
    assert "score_winners_v2" in BuildRegistry.objects.get(pk="w2").notes


# --------------------------------------------------------------------------- commands
def test_publish_build_command_and_list():
    _build("c1", minutes_ago=30)
    _build("c2", minutes_ago=1)
    reg.mark_ready("c1")
    out = StringIO()
    call_command("publish_build", "--build", "c1", stdout=out)
    assert "c1" in out.getvalue() and _status("c1") == "published"
    out = StringIO()
    call_command("publish_build", "--list", stdout=out)
    text = out.getvalue()
    assert "c1" in text and "published" in text and "c2" in text  # c2 is listed as unregistered
    with pytest.raises(CommandError):
        call_command("publish_build", "--build", "nope")
    with pytest.raises(CommandError):
        call_command("publish_build")


def test_score_winners_command_records_the_scored_winners(monkeypatch):
    from saturation_engine.management.commands import score_winners_v2 as cmd

    _build("sw", winners=False)
    reg.mark_ready("sw")

    class FakeResult:
        rows = []

        def summary(self):
            return {"candidates": 0, "naive_winners": 0, "fdr": 0.0}

    monkeypatch.setattr(cmd, "load_build", lambda *a, **k: type("D", (), {"recount_mismatches": [], "clusters": []})())
    monkeypatch.setattr(cmd, "attach_pair_scores", lambda data, cfg: {"enabled": False})
    monkeypatch.setattr(cmd, "score_build", lambda data, cfg: FakeResult())
    monkeypatch.setattr(cmd, "persist", lambda result, rebuild=False: {"updated": 1})
    call_command("score_winners_v2", "--build", "sw", "--dry-run", stdout=StringIO())
    assert "winners" not in BuildRegistry.objects.get(pk="sw").summary  # a dry run records nothing
    call_command("score_winners_v2", "--build", "sw", stdout=StringIO())
    w = BuildRegistry.objects.get(pk="sw").summary["winners"]
    assert w["model_version"] == "wv2.3" and w["candidates"] == 0 and w["written"] == {"updated": 1}


# --------------------------------------------------------------------------- API
@pytest.fixture
def api():
    with mock.patch.dict(os.environ, {"DEMO_OPEN_API": "1"}):
        yield APIClient()


def test_overview_and_builds_endpoint_show_the_published_build(api):
    _build("cv-old", minutes_ago=30)
    _build("cv-new", minutes_ago=1)
    reg.mark_ready("cv-new")
    reg.publish("cv-old")
    d = api.get("/api/v2/overview/").json()
    assert d["build_version"] == "cv-old"
    assert d["build"]["status"] == "published" and d["build"]["selection"] == "published"
    assert d["published_build"] == "cv-old"
    assert {b["build_version"]: b["status"] for b in d["builds"]} == {"cv-old": "published", "cv-new": "ready"}
    d = api.get("/api/v2/overview/?build=cv-new").json()
    assert d["build_version"] == "cv-new" and d["build"]["selection"] == "requested"
    assert d["build"]["status"] == "ready" and d["published_build"] == "cv-old"
    b = api.get("/api/v2/builds/").json()
    assert b["current"]["build_version"] == "cv-old" and b["current"]["status"] == "published"
    assert b["published"] == "cv-old" and [x["build_version"] for x in b["builds"]] == ["cv-new", "cv-old"]


def test_api_never_defaults_to_a_building_build(api):
    _build("ok", minutes_ago=30)
    _build("half", minutes_ago=1)
    reg.mark_building("half")
    assert api.get("/api/v2/overview/").json()["build_version"] == "ok"
    assert api.get("/api/v2/winners/").json()["build_version"] == "ok"
    d = api.get("/api/v2/builds/").json()
    assert d["current"]["selection"] == "latest_ready_with_winners"


def test_migration_0022_registers_existing_builds_and_publishes_what_the_api_showed():
    import importlib

    from django.db import connection
    from django.db.migrations.executor import MigrationExecutor

    _build("cv2.1-nj", minutes_ago=50)
    _build("cv2.1", minutes_ago=40)
    _build("cv2.2", minutes_ago=30)
    _build("cv2.x", winners=False, minutes_ago=5)  # newest, not scored yet
    _build("demo", minutes_ago=1)
    state = MigrationExecutor(connection).loader.project_state(("saturation_engine", "0022_hardening"))
    mig = importlib.import_module("saturation_engine.migrations.0022_hardening")
    mig.register_existing_builds(state.apps, None)
    got = dict(BuildRegistry.objects.values_list("build_version", "status"))
    assert got == {"cv2.1-nj": "ready", "cv2.1": "ready", "cv2.2": "published", "cv2.x": "ready"}
    assert BuildRegistry.objects.get(pk="cv2.2").summary["clusters"]["winners"] == 1
    assert common.latest_build() == "cv2.2"
    mig.register_existing_builds(state.apps, None)  # idempotent
    assert BuildRegistry.objects.filter(status="published").count() == 1
