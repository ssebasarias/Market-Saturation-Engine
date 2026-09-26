"""Scorer de un build para los informes (H-278): ``services/build_scorer.resolve`` y los dos scripts que lo usan.

* Puras: resolución a partir de un ``summary`` de ``build_registry`` (ganadores, clústeres, umbrales registrados,
  opciones, defectos).
* Con BD: ``resolve`` lee ``build_registry``; ``label_agreement_report.py`` bandea con los umbrales de ``psb-v2``
  cuando el build usó ``ps2``; ``supplier_identity_report.winners_config`` toma la versión de los ganadores.
"""

from __future__ import annotations

import importlib.util
import tempfile
from pathlib import Path

import pytest
from django.utils import timezone

from saturation_engine.services import build_scorer as bs
from saturation_engine.services.clustering_v2.config import SCORER_V1, SCORER_V2

ROOT = Path(__file__).resolve().parents[1]

CV25 = {  # lo que registró cv2.5 (build_registry.summary, SQL 2026-09-25 22:25)
    "clusters": {"options": {"scorer_version": "ps2", "bands_version": "bands-v2vt"}},
    "winners": {"pair_scores": {"model_version": "ps2", "enabled": True}},
}


def _script(name: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# ----------------------------------------------------------------------------- puras
def test_cv25_uses_ps2_with_psb_v2_thresholds():
    for prefer in (bs.PREFER_CLUSTERS, bs.PREFER_WINNERS):
        s = bs.resolve("cv2.5", prefer=prefer, summary=CV25)
        assert (s.version, s.accept, s.reject, s.bands_version) == ("ps2", 0.50, 0.005, "psb-v2")
        assert "build_registry de `cv2.5`" in s.source and "config del código" in s.thresholds_source
    assert "psb-v2" in s.describe() and "ACCEPT p ≥ 0.5" in s.describe() and "REJECT p < 0.005" in s.describe()


def test_prefer_picks_winners_or_clusters_and_falls_back_to_the_other():
    summary = {"clusters": {"options": {"scorer_version": "ps2"}},
               "winners": {"pair_scores": {"model_version": "ps1"}}}
    assert bs.resolve("b", prefer=bs.PREFER_WINNERS, summary=summary).version == "ps1"
    assert bs.resolve("b", prefer=bs.PREFER_CLUSTERS, summary=summary).version == "ps2"
    only_clusters = {"clusters": {"options": {"scorer_version": "ps2"}}}
    s = bs.resolve("b", prefer=bs.PREFER_WINNERS, summary=only_clusters)
    assert s.version == "ps2" and "clústeres" in s.source


def test_thresholds_recorded_by_the_build_win_over_the_code():
    summary = {"clusters": {"options": {"scorer_version": "ps2"},
                            "scorer_config": {**SCORER_V2, "accept": 0.7, "reject": 0.01}}}
    s = bs.resolve("b", summary=summary)
    assert (s.accept, s.reject) == (0.7, 0.01) and "registrados por el build" in s.thresholds_source
    other = {"clusters": {"options": {"scorer_version": "ps2"}, "scorer_config": dict(SCORER_V1)}}
    s = bs.resolve("b", summary=other)  # config of another version: ignored
    assert (s.version, s.accept) == ("ps2", 0.50)


def test_defaults_and_options():
    s = bs.resolve(None, summary={})
    assert (s.version, s.accept, s.reject, s.bands_version) == ("ps1", 0.90, 0.00378, "psb-v1")
    assert s.source.startswith("defecto")
    assert bs.resolve(None, summary={}, default_version="ps2").version == "ps2"
    s = bs.resolve("b", summary=CV25, version="ps1")
    assert (s.version, s.accept, s.source) == ("ps1", 0.90, "opción")
    s = bs.resolve("b", summary=CV25, accept=0.6)
    assert (s.accept, s.reject, s.bands_version) == (0.6, 0.005, None) and s.thresholds_source.startswith("opción")
    s = bs.resolve("b", summary={}, version="ps9")
    assert (s.accept, s.reject) == (0.90, 0.00378) and "sin config" in s.thresholds_source


# ----------------------------------------------------------------------------- con BD
@pytest.mark.django_db
def test_resolve_reads_build_registry():
    from saturation_engine.models import BuildRegistry

    BuildRegistry.objects.create(build_version="cvx", status="ready", summary=CV25)
    s = bs.resolve("cvx")
    assert (s.version, s.bands_version) == ("ps2", "psb-v2")
    assert bs.resolve("no-existe").source.startswith("defecto")


@pytest.mark.django_db
def test_supplier_identity_report_scores_with_the_winners_scorer_of_the_build():
    from saturation_engine.models import BuildRegistry

    rep = _script("supplier_identity_report")
    BuildRegistry.objects.create(build_version="cvx", status="ready", summary=CV25)
    cfg, scorer = rep.winners_config("cvx")
    assert cfg["pair_scores_version"] == "ps2" and "ganadores" in scorer.source
    cfg, scorer = rep.winners_config("cvx", "ps1")
    assert cfg["pair_scores_version"] == "ps1" and scorer.source == "opción"
    cfg, scorer = rep.winners_config("sin-registro")
    assert cfg["pair_scores_version"] == "ps1" and scorer.source.startswith("defecto")


@pytest.mark.django_db
def test_label_agreement_report_bands_with_the_build_thresholds():
    from saturation_engine.models import BuildRegistry, CandidatePair, PairLabel, PairScore

    now = timezone.now()
    CandidatePair.objects.create(pid_a=1, pid_b=2, build_version="rv2.2")
    CandidatePair.objects.create(pid_a=3, pid_b=4, build_version="rv2.2")
    for a, b, lab in ((1, 2, "SAME"), (3, 4, "DIFFERENT")):
        PairLabel.objects.create(pid_a=a, pid_b=b, label=lab, source="CLAUDE", labeled_by="claude")
    # p = 0.6: ACCEPT with psb-v2 (>= 0.50) but GRAY with psb-v1 (< 0.90); p = 0.004: REJECT only with psb-v2
    PairScore.objects.create(pid_a=1, pid_b=2, p_same=0.6, model_version="ps2", features_version="psf-v1",
                             scored_at=now, pairs_build_version="rv2.2")
    PairScore.objects.create(pid_a=3, pid_b=4, p_same=0.004, model_version="ps2", features_version="psf-v1",
                             scored_at=now, pairs_build_version="rv2.2")
    BuildRegistry.objects.create(build_version="cvx", status="ready", summary=CV25)
    with tempfile.TemporaryDirectory() as d:
        md = Path(d) / "acuerdo.md"
        assert _script("label_agreement_report").main(["--out", str(md), "--build", "cvx"]) == 0
        text = md.read_text(encoding="utf-8")
        assert "scorer `ps2`" in text and "`psb-v2`" in text and "REJECT p < 0.005, ACCEPT p ≥ 0.5" in text
        assert "| SAME | 0 | 0 | 1 | 0 | 1 |" in text and "| DIFFERENT | 1 | 0 | 0 | 0 | 1 |" in text
        assert "**2/2 = 100.0 %**" in text
        # forcing the old thresholds reproduces what the cv2.5 report printed (both pairs GRAY)
        md2 = Path(d) / "acuerdo-v1.md"
        _script("label_agreement_report").main(["--out", str(md2), "--build", "cvx", "--scorer-accept", "0.9",
                                                "--scorer-reject", "0.00378"])
        text2 = md2.read_text(encoding="utf-8")
        assert "| SAME | 0 | 1 | 0 | 0 | 1 |" in text2 and "| DIFFERENT | 0 | 1 | 0 | 0 | 1 |" in text2
