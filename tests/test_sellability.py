"""Vendibilidad ``vend-v1`` (agente-senales; H-630…H-634, D-610…D-614): señales puras, historia de stock desde los
JSONL archivados, el comando ``score_sellability`` (idempotente, solo columnas ``sellability_*``) y su exposición en
la API sin cambiar el orden.

Los tests de BD reutilizan el build pequeño ``rk-test`` de ``test_winners_v2_ranking`` (A 101; B 102; C 103; D 104;
E 105; F 106/107/108).
"""

from __future__ import annotations

import gzip
import json
import math
from datetime import datetime, timedelta, timezone

import pytest
from django.core.management import CommandError, call_command

from saturation_engine.models import ClusterV2, Product, WinnerV2
from saturation_engine.services.winners_v2 import sellability as sl

from .test_api_v2 import V2Base
from .test_winners_v2_ranking import BUILD, _score, build  # noqa: F401  (fixture)

T0 = datetime(2026, 9, 25, 15, 0, tzinfo=timezone.utc)
PARAMS = sl.load_params()


# ── pure ─────────────────────────────────────────────────────────────────────
def test_item_stock_prefers_warehouses_then_variations_and_reads_raw_json():
    assert sl.item_stock({"warehouse_product": [{"stock": 5}, {"stock": 7}], "variations": [{"stock": 99}]}) == 12
    assert sl.item_stock({"warehouse_product": [], "variations": [{"stock": 3}, {"stock": None}, {"stock": "4"}]}) == 7
    assert sl.item_stock({"stock": None, "raw_json": {"warehouse_product": [{"stock": 1000}]}}) == 1000
    assert sl.item_stock({"warehouse_product": [], "variations": []}) is None
    assert sl.item_stock({}) is None


def test_fillers():
    assert sl.is_filler(1000) and sl.is_filler(999) and sl.is_filler(10000) and sl.is_filler(99999)
    assert not sl.is_filler(100) and not sl.is_filler(1001) and not sl.is_filler(None)


def test_rotation_counts_drops_restocks_and_skips_short_gaps_fillers_and_drops_to_zero():
    h = lambda n: T0 + timedelta(hours=n)  # noqa: E731
    r = sl.rotation_from_observations([(h(30), 80), (h(0), 100), (h(2), 90)])  # any order
    # (0→2 h) too close; (2 h→30 h) 90→80 = 10 down
    assert (r.pairs, r.units_down, r.n_down, r.units_up) == (1, 10, 1, 0) and r.listings == 1
    r = sl.rotation_from_observations([(h(0), 1000), (h(24), 10000), (h(48), 999)])
    assert r.pairs == 0 and r.listings == 0  # every pair touches a filler
    r = sl.rotation_from_observations([(h(0), 30), (h(24), 0)])
    assert (r.pairs, r.units_down) == (1, 0)  # 30 → 0: withdrawal or pause, not a sale
    r = sl.rotation_from_observations([(h(0), 10), (h(24), 0), (h(48), 40)])
    assert (r.units_down, r.units_up, r.n_up) == (10, 40, 1)  # 10 → 0 is a sale (≤ 20); then a restock
    assert sl.rotation_from_observations([(h(0), None), (h(24), 5)]).pairs == 0


def test_component_scores():
    assert sl.stock_score(None) is None and sl.stock_score(sl.StockRotation()) is None
    assert sl.stock_score(sl.StockRotation(pairs=1)) == 0.0
    assert sl.stock_score(sl.StockRotation(pairs=1, units_down=99)) == pytest.approx(1.0)
    assert sl.stock_score(sl.StockRotation(pairs=1, units_down=500)) == 1.0
    assert sl.private_score(0, 0) == 0.0
    assert sl.private_score(1, 0) == sl.PRIVATE_USER_FLOOR  # someone separated units: some interest
    assert sl.private_score(3, 999) == pytest.approx(1.0)
    assert sl.price_score(15_000) == sl.price_score(60_000) == 1.0
    assert sl.price_score(12_000) == sl.price_score(80_000) == 0.6
    assert sl.price_score(6_000) == sl.price_score(140_000) == 0.3
    assert sl.price_score(3_000) == sl.price_score(400_000) == sl.PRICE_OUTSIDE
    assert sl.price_score(None) == sl.PRICE_UNKNOWN


def test_category_affinity_comes_from_the_measured_table_and_insumo_lowers_it():
    aff, f, known = sl.category_affinity("Bienestar", "hero", PARAMS)
    assert known and f == 1.0 and aff == PARAMS["afinidad_categoria"]["Bienestar"] > 1.0
    aff_i, f_i, _ = sl.category_affinity("Bienestar", "insumo", PARAMS)
    assert f_i == PARAMS["factor_publico"]["insumo"] < 1.0
    assert sl.category_score(aff_i, f_i, PARAMS) < sl.category_score(aff, f, PARAMS)
    aff_u, f_u, known_u = sl.category_affinity("Categoría inventada", None, PARAMS)
    assert not known_u and aff_u == sl.CATEGORY_UNKNOWN_AFFINITY
    assert sl.category_score(aff_u, f_u, PARAMS) == pytest.approx(0.5)
    ferr = sl.category_score(*sl.category_affinity("Ferretería y Cacharro", None, PARAMS)[:2], PARAMS)
    assert ferr < sl.category_score(*sl.category_affinity("Belleza", None, PARAMS)[:2], PARAMS)


def test_combine_is_a_noisy_or_of_demand_plus_weighted_category_and_price():
    demand, score = sl.combine(None, 0.0, 0.5, 1.0)
    assert demand == 0.0 and score == pytest.approx(100 * (0.30 * 0.5 + 0.25 * 1.0))
    demand, score = sl.combine(0.5, 0.5, 1.0, 1.0)
    assert demand == pytest.approx(0.75) and score == pytest.approx(100 * (0.45 * 0.75 + 0.55), abs=0.05)
    assert sl.combine(1.0, 1.0, 1.0, 1.0)[1] == 100.0


def _write_history(tmp_path, observations):
    """``observations``: [(product_id, hours after T0, stock or None)] → two gz files like the loader's archive."""
    d = tmp_path / "processed"
    d.mkdir()
    half = len(observations) // 2
    for i, chunk in enumerate((observations[:half], observations[half:])):
        with gzip.open(d / f"raw_products_2026092{5 + i}_120000_deep_s0-1_2026092{5 + i}_130000.jsonl.gz", "wt",
                       encoding="utf-8") as fh:
            for pid, hours, stock in chunk:
                raw = {"id": pid, "warehouse_product": [] if stock is None else [{"stock": stock}], "variations": []}
                fh.write(json.dumps({"id": pid, "capture_timestamp": (T0 + timedelta(hours=hours)).isoformat(),
                                     "stock": None, "raw_json": raw}) + "\n")
            fh.write("not json\n")
    return d


def test_load_stock_history_streams_the_archive_and_keeps_only_requested_products(tmp_path):
    d = _write_history(tmp_path, [(1, 0, 50), (2, 0, 10), (1, 30, 45), (2, 30, 10), (3, 30, 7)])
    rot = sl.load_stock_history(d, [1, 2])
    assert set(rot) == {1, 2}
    assert rot[1].units_down == 5 and rot[2].pairs == 1 and rot[2].units_down == 0


def test_cluster_rotation_sums_members_and_keeps_unmeasured_clusters():
    by = {1: sl.StockRotation(1, 5, 0, 1, 0, 24, 1), 2: sl.StockRotation(1, 3, 2, 1, 1, 48, 1)}
    out = sl.cluster_rotation({10: [1, 2], 11: [9]}, by)
    assert (out[10].units_down, out[10].units_up, out[10].listings, out[10].hours) == (8, 2, 2, 48)
    assert out[11].pairs == 0 and sl.stock_score(out[11]) is None


# ── DB: score_sellability ────────────────────────────────────────────────────
def _setup(build):  # noqa: F811
    _score()
    cats = {"A": "Herramientas", "B": "Ferretería y Cacharro", "C": "Categoría inventada", "D": "Salud"}
    for k, cat in cats.items():
        ClusterV2.objects.filter(pk=build[k].cluster_id).update(category_primary=cat)
    WinnerV2.objects.filter(cluster_id=build["D"].cluster_id).update(type_kind="insumo")
    p = Product.objects.get(pk=101)
    p.raw_data = {**p.raw_data, "private_product_inventories": [
        {"user_id": 50, "stock": 5, "last_quantity_separed": 55}, {"user_id": 51, "stock": 0, "last_quantity_separed": 10}]}
    p.title = "Taladro Dropi Cup"
    p.save(update_fields=["raw_data", "title"])


def _history(tmp_path):
    return _write_history(tmp_path, [
        (101, 0, 300), (102, 0, 1000), (103, 0, 50), (104, 0, 30), (106, 0, 100), (107, 0, 100),
        (101, 24, 280), (102, 24, 900), (103, 2, 40), (103, 30, 40), (104, 24, 0), (106, 24, 90), (107, 24, 95)])


def _run(tmp_path=None, **kw):
    args = ["score_sellability", "--build", BUILD]
    if tmp_path is not None:
        args += ["--history-dir", str(tmp_path)]
    return call_command(*args, **kw)


@pytest.mark.django_db
def test_score_sellability_writes_every_signal(build, tmp_path):  # noqa: F811
    _setup(build)
    _run(_history(tmp_path))
    w = {k: WinnerV2.objects.get(cluster_id=build[k].cluster_id) for k in "ABCDEF"}
    a = w["A"]
    assert a.sellability_version == sl.SELLABILITY_VERSION
    assert a.sellability_stock == pytest.approx(math.log10(21) / 2, abs=1e-4)  # 300 → 280
    assert a.sellability_private == pytest.approx(math.log10(61) / 3, abs=1e-4)  # rotation 50 + 10
    assert a.sellability_price == 1.0 and a.sellability_category == 1.0  # 60,000 COP; Herramientas
    demand = 1 - (1 - a.sellability_stock) * (1 - a.sellability_private)
    assert a.sellability_score == pytest.approx(100 * (0.45 * demand + 0.30 + 0.25), abs=0.06)
    bd = a.sellability_breakdown
    assert bd["stock"]["units_down"] == 20 and bd["private"] == {"users": 2, "rotation": 60.0}
    assert bd["price"]["source"] == "median_sale_price" and bd["info"]["dropi_cup"] is True
    assert w["B"].sellability_stock is None  # only filler pairs: not measurable
    assert w["B"].sellability_price == sl.PRICE_OUTSIDE and w["B"].sellability_category == 0.0
    assert w["C"].sellability_stock == 0.0  # measured (40 → 40), no drop
    assert w["C"].sellability_category == pytest.approx(0.5) and not w["C"].sellability_breakdown["category"]["known"]
    assert w["D"].sellability_stock == 0.0  # 30 → 0 is not a sale
    salud = sl.category_score(PARAMS["afinidad_categoria"]["Salud"], 1.0, PARAMS)
    assert w["D"].sellability_category < salud  # insumo: B2B public
    assert w["E"].sellability_stock is None  # never observed
    assert w["F"].sellability_breakdown["stock"]["units_down"] == 15 and w["F"].sellability_breakdown["stock"]["listings"] == 2
    assert w["A"].sellability_score > w["B"].sellability_score


@pytest.mark.django_db
def test_score_sellability_is_idempotent_and_touches_only_its_columns(build, tmp_path):  # noqa: F811
    _setup(build)
    hist = _history(tmp_path)
    before = {w.cluster_id: (w.rank_v2, w.winner_score, w.is_candidate) for w in WinnerV2.objects.filter(build_version=BUILD)}
    _run(hist)
    first = {w.cluster_id: (w.sellability_score, w.sellability_stock, w.sellability_breakdown)
             for w in WinnerV2.objects.filter(build_version=BUILD)}
    _run(hist, batch_size=2)
    second = {w.cluster_id: (w.sellability_score, w.sellability_stock, w.sellability_breakdown)
              for w in WinnerV2.objects.filter(build_version=BUILD)}
    assert first == second
    after = {w.cluster_id: (w.rank_v2, w.winner_score, w.is_candidate) for w in WinnerV2.objects.filter(build_version=BUILD)}
    assert before == after


@pytest.mark.django_db
def test_score_sellability_dry_run_no_stock_and_clear(build, tmp_path):  # noqa: F811
    _setup(build)
    _run(_history(tmp_path), dry_run=True)
    assert not WinnerV2.objects.filter(build_version=BUILD).exclude(sellability_version=None).exists()
    call_command("score_sellability", "--build", BUILD, "--no-stock")
    ws = WinnerV2.objects.filter(build_version=BUILD)
    assert all(w.sellability_version and w.sellability_stock is None for w in ws)
    assert all(w.sellability_breakdown["stock"] is None for w in ws)
    call_command("score_sellability", "--build", BUILD, "--clear")
    assert not WinnerV2.objects.filter(build_version=BUILD).exclude(sellability_version=None).exists()


@pytest.mark.django_db
def test_score_sellability_rejects_unknown_build_and_version(build):  # noqa: F811
    with pytest.raises(CommandError):
        call_command("score_sellability", "--build", "no-such-build")
    _score()
    with pytest.raises(CommandError):
        call_command("score_sellability", "--build", BUILD, "--version", "vend-v999", "--no-stock")


# ── API: exposed, order untouched ────────────────────────────────────────────
@pytest.mark.django_db
class SellabilityApiTests(V2Base):
    def ids(self, url):
        r = self.client.get(url)
        assert r.status_code == 200, r.content
        return [c["cluster_id"] for c in r.json()["results"]]

    def test_card_and_detail_expose_sellability_without_changing_the_order(self):
        before = self.ids("/api/v2/winners/")
        card = {c["cluster_id"]: c for c in self.client.get("/api/v2/winners/").json()["results"]}
        assert all(c["sellability"] is None for c in card.values())  # build never measured
        # the last card of the list gets the highest sellability: the order must not move
        assert len(before) >= 2
        last = before[-1]
        WinnerV2.objects.filter(cluster_id=last).update(
            sellability_score=99.0, sellability_stock=1.0, sellability_private=1.0, sellability_price=1.0,
            sellability_category=1.0, sellability_version=sl.SELLABILITY_VERSION,
            sellability_breakdown={"version": sl.SELLABILITY_VERSION, "demand": 1.0})
        assert self.ids("/api/v2/winners/") == before
        card = {c["cluster_id"]: c for c in self.client.get("/api/v2/winners/").json()["results"]}
        assert card[last]["sellability"]["score"] == 99.0 and card[last]["sellability"]["version"] == "vend-v1"
        assert all(c["sellability"] is None for cid, c in card.items() if cid != last)
        det = self.client.get(f"/api/v2/clusters/{last}/").json()["winner_detail"]
        assert det["sellability"]["score"] == 99.0 and det["sellability"]["breakdown"]["demand"] == 1.0
        other = before[0]
        det_b = self.client.get(f"/api/v2/clusters/{other}/").json()["winner_detail"]
        assert det_b["sellability"] is None
