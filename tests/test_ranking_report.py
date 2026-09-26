"""``scripts/ranking_report.py --ranking`` (H-375): the report computes the gate the build registered.

Uses the ``rk-test`` build of ``tests/test_winners_v2_ranking.py`` plus a listing G whose only photo is a
placeholder («PRODUCTO-PRIVADO.png»): it passes the ranking-v2 gate and fails ranking-v2m (D-332), so the two
rankings give different deliverable counts and the report must use the persisted one by default.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

from saturation_engine.models import WinnerV2
from saturation_engine.models.warehouse import Supplier
from saturation_engine.services.winners_v2 import ranking as rk
from tests.test_winners_v2_ranking import BUILD, _cluster, _product, _score, build  # noqa: F401 (fixture)

ROOT = Path(__file__).resolve().parents[1]


def _script(name: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod  # dataclasses resolve string annotations through the module
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture
def rep():
    return _script("ranking_report")


@pytest.fixture
def build_with_placeholder(build):  # noqa: F811
    Supplier.objects.create(supplier_id=9, plan_name="SUPPLIER PREMIUM")
    g = _product(109, 9, "Cafetera espresso portátil recargable", 80000, 160000)
    g.url_image_s3 = "colombia/products/109/PRODUCTO-PRIVADO.png"
    g.save(update_fields=["url_image_s3"])
    build["G"] = _cluster("Cafetera espresso portátil recargable", [109])
    return build


def test_resolve_ranking(rep, build):  # noqa: F811
    c = rep.resolve_ranking(BUILD)
    assert (c.requested, c.gate, c.source, c.registered) == (rk.RANKING_V1, rk.RANKING_V2, "sin ranking registrado", {})
    assert "como referencia" in c.label
    _score(ranking="ranking-v2m")
    c = rep.resolve_ranking(BUILD)
    assert (c.requested, c.gate, c.source) == (rk.RANKING_V2M, rk.RANKING_V2M, "winners_v2.ranking_version")
    assert c.registered == {rk.RANKING_V2M: WinnerV2.objects.filter(build_version=BUILD).count()}
    c = rep.resolve_ranking(BUILD, rk.RANKING_V2)
    assert (c.gate, c.source) == (rk.RANKING_V2, "--ranking")
    c = rep.resolve_ranking(BUILD, rk.RANKING_V1)
    assert (c.requested, c.gate) == (rk.RANKING_V1, rk.RANKING_V2)
    with pytest.raises(ValueError):
        rep.resolve_ranking(BUILD, "ranking-v9")


def test_report_uses_the_registered_ranking_and_matches_the_persisted_deliverables(rep, build_with_placeholder,
                                                                                   tmp_path, capsys):
    _score(ranking="ranking-v2m")
    persisted = WinnerV2.objects.filter(build_version=BUILD, is_deliverable=True).count()
    g = WinnerV2.objects.get(cluster=build_with_placeholder["G"])
    assert g.is_candidate and g.is_deliverable is False and "sin_foto" in g.ranking_breakdown["gate"]["failed"]

    out = tmp_path / "informe.md"
    assert rep.main(["--build", BUILD, "--top", "5", "--samples", "2", "--out", str(out)]) == 0
    text = out.read_text(encoding="utf-8")
    assert text.startswith(f"# ranking-v2m sobre `{BUILD}`")
    assert "**Ranking usado: `ranking-v2m` (winners_v2.ranking_version).**" in text
    assert f"**Entregables: {persisted:,} de " in text
    assert f"entregables persistidos: **{persisted:,}**; recalculados aquí con `ranking-v2m`: **{persisted:,}**" in text
    assert "`is_deliverable` difiere en 0 candidatos" in text
    assert "ranking: `ranking-v2m`" in capsys.readouterr().out

    # --ranking ranking-v2 overrides it: G (placeholder photo) becomes deliverable and the report warns
    out2 = tmp_path / "informe-v2.md"
    rep.main(["--build", BUILD, "--ranking", "ranking-v2", "--top", "5", "--samples", "2", "--out", str(out2)])
    text2 = out2.read_text(encoding="utf-8")
    assert text2.startswith(f"# ranking-v2 sobre `{BUILD}`") and "--ranking ranking-v2 --top 5" in text2
    assert f"**Entregables: {persisted + 1:,} de " in text2
    assert "el build no registra `ranking-v2`" in text2


def test_report_on_a_build_without_ranking_falls_back_to_ranking_v2(rep, build, tmp_path):  # noqa: F811
    _score()  # ranking-v1: the ranking columns stay NULL
    out = tmp_path / "informe.md"
    rep.main(["--build", BUILD, "--top", "5", "--samples", "2", "--all-builds", "--out", str(out)])
    text = out.read_text(encoding="utf-8")
    assert "`ranking-v2` como referencia: `ranking-v1` no tiene compuerta (sin ranking registrado)" in text
    assert "El build no tiene columnas de ranking escritas" in text
    assert f"| {BUILD} | ranking-v2 |" in text
