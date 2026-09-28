"""Vigencia del censo ``vig-v1`` (agente-vigencia; H-544, D-565…D-569): ``last_seen_max`` / ``vigencia`` de un
clúster, el comando ``mark_vigencia`` (idempotente, un UPDATE por lote) y la exclusión en la lista del tester.

Pure tests cover ``classify`` / ``parse_cutoff``; the DB tests reuse the small build ``rk-test`` of
``test_winners_v2_ranking`` (A 101; B 102; C 103; D 104; E 105; F 106/107/108, 3 suppliers).
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone as dt_timezone

import pytest
from django.core.management import CommandError, call_command

from saturation_engine.models import Product, WinnerV2
from saturation_engine.services.winners_v2 import vigencia as vg

from .test_winners_v2_ranking import BUILD, _score, build  # noqa: F401  (fixture)

CUTOFF = vg.DEFAULT_CUTOFF


# ── pure ─────────────────────────────────────────────────────────────────────
def test_classify_uses_the_cutoff_inclusive_and_none_is_sin_ver():
    assert vg.classify(None, CUTOFF) == vg.SIN_VER
    assert vg.classify(CUTOFF - timedelta(seconds=1), CUTOFF) == vg.SIN_VER
    assert vg.classify(CUTOFF, CUTOFF) == vg.VISTA  # inclusive
    assert vg.classify(CUTOFF + timedelta(days=1), CUTOFF) == vg.VISTA


def test_default_cutoff_is_2026_09_25_bogota():
    assert CUTOFF == datetime(2026, 9, 25, 0, 0, tzinfo=dt_timezone(timedelta(hours=-5)))
    assert CUTOFF.astimezone(dt_timezone.utc).hour == 5  # -05:00 -> UTC


def test_parse_cutoff_requires_a_timezone():
    dt = vg.parse_cutoff("2026-09-25T00:00:00-05:00")
    assert dt == CUTOFF
    with pytest.raises(ValueError):
        vg.parse_cutoff("2026-09-25T00:00:00")  # naive: ambiguous (TIME_ZONE is UTC)
    with pytest.raises(ValueError):
        vg.parse_cutoff("not a date")


def test_keep_q_expression_shape():
    # a Q object with the two branches (NULL kept, sin_ver_censo dropped) — exercised for real against the DB below
    q = vg.keep_q()
    assert "vigencia__isnull" in str(q) and vg.SIN_VER not in str(q).split("sin_ver_censo")[0]


# ── DB: computing last_seen_max/vigencia from the catalogue ─────────────────
@pytest.mark.django_db
def test_compute_reads_only_active_members_and_takes_the_max(build):  # noqa: F811
    _score()
    Product.objects.filter(pk=101).update(last_seen_at=CUTOFF + timedelta(days=1))          # A: vista
    Product.objects.filter(pk=102).update(last_seen_at=CUTOFF - timedelta(days=200))          # B: sin_ver_censo
    # C (103): last_seen_at left NULL -> sin_ver_censo, no evidence
    Product.objects.filter(pk=104).update(last_seen_at=CUTOFF)                                # D: vista (>=)
    # E (105): seen recently but INACTIVE -> excluded, no active member -> sin_ver_censo, last_seen_max None
    Product.objects.filter(pk=105).update(last_seen_at=CUTOFF + timedelta(days=1), is_active=False)
    # F (106/107/108): the max of the three active members wins (107, most recent) -> vista
    Product.objects.filter(pk=106).update(last_seen_at=CUTOFF - timedelta(days=300))
    Product.objects.filter(pk=107).update(last_seen_at=CUTOFF + timedelta(days=2))
    Product.objects.filter(pk=108).update(last_seen_at=None)

    rows = {r.cluster_id: r for r in vg.compute(BUILD, CUTOFF)}
    a, b, c, d, e, f = (build[k].cluster_id for k in "ABCDEF")
    assert rows[a].vigencia == vg.VISTA and rows[a].last_seen_max == CUTOFF + timedelta(days=1)
    assert rows[b].vigencia == vg.SIN_VER
    assert rows[c].vigencia == vg.SIN_VER and rows[c].last_seen_max is None
    assert rows[d].vigencia == vg.VISTA and rows[d].last_seen_max == CUTOFF
    assert rows[e].vigencia == vg.SIN_VER and rows[e].last_seen_max is None  # inactive: not evidence
    assert rows[f].vigencia == vg.VISTA and rows[f].last_seen_max == CUTOFF + timedelta(days=2)


# ── DB: mark_vigencia command ────────────────────────────────────────────────
def _mark(**kw):
    return call_command("mark_vigencia", "--build", BUILD, **kw)


@pytest.mark.django_db
def test_mark_vigencia_persists_last_seen_max_and_vigencia(build, capsys):  # noqa: F811
    _score()
    Product.objects.filter(pk=101).update(last_seen_at=CUTOFF + timedelta(days=1))   # A: vista
    Product.objects.filter(pk=102).update(last_seen_at=CUTOFF - timedelta(days=200))  # B: sin_ver_censo
    _mark()
    a, b = build["A"].cluster_id, build["B"].cluster_id
    wa, wb = WinnerV2.objects.get(cluster_id=a), WinnerV2.objects.get(cluster_id=b)
    assert wa.vigencia == vg.VISTA and wa.vigencia_version == vg.VIGENCIA_VERSION
    assert wa.last_seen_max == CUTOFF + timedelta(days=1)
    assert wb.vigencia == vg.SIN_VER and wb.vigencia_version == vg.VIGENCIA_VERSION
    out = capsys.readouterr().out
    assert '"vista": 4' in out.replace(" ", "") or "vista" in out  # summary printed


@pytest.mark.django_db
def test_mark_vigencia_is_idempotent_and_batch_size_does_not_change_the_result(build):  # noqa: F811
    _score()
    Product.objects.filter(pk=101).update(last_seen_at=CUTOFF + timedelta(days=1))
    Product.objects.filter(pk=102).update(last_seen_at=CUTOFF - timedelta(days=200))
    Product.objects.filter(pk=106).update(last_seen_at=CUTOFF - timedelta(days=1))
    Product.objects.filter(pk=107).update(last_seen_at=CUTOFF + timedelta(days=1))

    _mark(batch_size=2)  # 6 clusters, 3 tiny batches
    first = {w.cluster_id: (w.vigencia, w.last_seen_max) for w in WinnerV2.objects.filter(build_version=BUILD)}
    _mark(batch_size=5000)  # a single batch: must recompute to the same values
    second = {w.cluster_id: (w.vigencia, w.last_seen_max) for w in WinnerV2.objects.filter(build_version=BUILD)}
    assert first == second
    assert {v for v, _ in first.values()} == {vg.VISTA, vg.SIN_VER}  # both values actually occurred


@pytest.mark.django_db
def test_mark_vigencia_dry_run_does_not_write(build):  # noqa: F811
    _score()
    Product.objects.filter(pk=101).update(last_seen_at=CUTOFF - timedelta(days=1))
    _mark(dry_run=True)
    assert not WinnerV2.objects.filter(build_version=BUILD).exclude(vigencia_version=None).exists()


@pytest.mark.django_db
def test_mark_vigencia_clear_removes_the_columns(build):  # noqa: F811
    _score()
    Product.objects.filter(pk=101).update(last_seen_at=CUTOFF + timedelta(days=1))
    _mark()
    assert WinnerV2.objects.filter(build_version=BUILD).exclude(vigencia_version=None).exists()
    _mark(clear=True)
    assert not WinnerV2.objects.filter(build_version=BUILD).exclude(vigencia_version=None).exists()
    w = WinnerV2.objects.get(cluster_id=build["A"].cluster_id)
    assert w.last_seen_max is None and w.vigencia is None


@pytest.mark.django_db
def test_mark_vigencia_rejects_an_unknown_build(build):  # noqa: F811
    with pytest.raises(CommandError):
        call_command("mark_vigencia", "--build", "no-such-build")


@pytest.mark.django_db
def test_mark_vigencia_rejects_a_naive_cutoff(build):  # noqa: F811
    _score()
    with pytest.raises(CommandError):
        _mark(cutoff="2026-09-25T00:00:00")


@pytest.mark.django_db
def test_counts_report_total_entregables_and_top_1000(build):  # noqa: F811
    _score(ranking="ranking-v2")
    Product.objects.filter(pk=101).update(last_seen_at=CUTOFF + timedelta(days=1))   # A: vista
    Product.objects.filter(pk=102).update(last_seen_at=CUTOFF - timedelta(days=200))  # B: sin_ver_censo
    WinnerV2.objects.filter(cluster_id=build["A"].cluster_id).update(is_deliverable=True, rank_v2=1)
    WinnerV2.objects.filter(cluster_id=build["B"].cluster_id).update(is_deliverable=True, rank_v2=2)
    summary = vg.persist(BUILD, CUTOFF)
    assert summary["total"]["total"] == 6 and summary["total"]["vista"] + summary["total"]["sin_ver_censo"] == 6
    assert summary["entregables"]["total"] == 2
    assert summary["entregables"]["vista"] == 1 and summary["entregables"]["sin_ver_censo"] == 1
    assert summary["top_1000"] == summary["entregables"]  # both deliverables are also inside rank_v2 <= 1000
    # dry_run_counts (unwritten) matches what persist just wrote
    dry = vg.dry_run_counts(BUILD, CUTOFF)
    assert dry == {k: summary[k] for k in ("total", "entregables", "top_1000")}


@pytest.mark.django_db
def test_keep_q_keeps_unmeasured_and_vista_drops_sin_ver_censo(build):  # noqa: F811
    _score()
    a, b, c = (build[k].cluster_id for k in "ABC")
    WinnerV2.objects.filter(cluster_id=a).update(vigencia=vg.VISTA, vigencia_version=vg.VIGENCIA_VERSION)
    WinnerV2.objects.filter(cluster_id=b).update(vigencia=vg.SIN_VER, vigencia_version=vg.VIGENCIA_VERSION)
    # c: left NULL (never measured)
    kept = set(WinnerV2.objects.filter(build_version=BUILD).filter(vg.keep_q()).values_list("cluster_id", flat=True))
    assert a in kept and c in kept and b not in kept


# ── tester export excludes sin_ver_censo (H-544) ─────────────────────────────
@pytest.mark.django_db
def test_tester_export_excludes_sin_ver_censo(build, tmp_path):  # noqa: F811
    import importlib.util
    import sys
    from pathlib import Path

    _score()
    a, b = build["A"].cluster_id, build["B"].cluster_id
    WinnerV2.objects.filter(cluster_id=a).update(vigencia=vg.VISTA, vigencia_version=vg.VIGENCIA_VERSION)
    WinnerV2.objects.filter(cluster_id=b).update(vigencia=vg.SIN_VER, vigencia_version=vg.VIGENCIA_VERSION)
    # every other candidate cluster (C, D, E) stays unmeasured (vigencia NULL): kept, like "vista"

    spec = importlib.util.spec_from_file_location(
        "export_winners_for_tester", Path(__file__).resolve().parents[1] / "scripts" / "export_winners_for_tester.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules["export_winners_for_tester"] = mod
    spec.loader.exec_module(mod)
    out = tmp_path / "tester"
    assert mod.main(["--build", BUILD, "--top", "50", "--out", str(out)]) == 0
    import csv

    rows = list(csv.DictReader((out / "ganadores.csv").read_text(encoding="utf-8-sig").splitlines()))
    cluster_ids = {int(r["cluster_id"]) for r in rows}
    assert a in cluster_ids and b not in cluster_ids
    md = (out / "ganadores.md").read_text(encoding="utf-8")
    assert "vig-v1" in md or "censo" in md  # the exclusion note is in the header
