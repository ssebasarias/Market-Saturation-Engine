"""ranking-v4 (D-472 (a), D-500…D-504, H-520…H-524): value by cost and price position, never by the suggested price.

Pure tests build ``ValueFeatures`` by hand; the DB tests reuse the small build ``rk-test`` of
``test_winners_v2_ranking`` (A reloj 60,000; B «Pin uñas» 3,000; C lámpara 40,000 / 42,000; D sin stock; E sin foto;
F 3 proveedores) plus ``candidate_pairs`` rows for the title neighbours.
"""

from __future__ import annotations

import pytest

from saturation_engine.models import CandidatePair, Product, WinnerV2
from saturation_engine.models.warehouse import Supplier
from saturation_engine.services.winners_v2 import explorer as ex
from saturation_engine.services.winners_v2 import ranking as rk

from .test_winners_v2_ranking import BUILD, CFG, _product, _score, build, feats, listing  # noqa: F401

CFG3 = rk.get_ranking(rk.RANKING_V3)
CFG4 = rk.get_ranking(rk.RANKING_V4)


def feats4(*, sale=60000.0, sugg=150000.0, peers=None, rotation=0.0, users=0, cid=1,
           title="reloj cronografo acero hombre", **kw):
    f = rk.ValueFeatures(cluster_id=cid, canonical_title=title, representative_product_id=1,
                         listings=[listing(sale=sale, sugg=sugg, **kw)], representative_kind="PRODUCT").finalize(CFG4)
    f.peers = rk.price_peers(f.sale_price, peers or [])
    f.demand_rotation, f.demand_users = rotation, users
    return f


# ── config ───────────────────────────────────────────────────────────────────
def test_ranking_v4_config_reads_no_suggested_price():
    g, o = CFG4["gate"], CFG4["order"]
    assert CFG4["version"] == rk.RANKING_V4 and rk.get_ranking("ranking-v4") == CFG4
    assert g["sale_price_min_cop"] is None and g["margin_rel_min"] is None and g["margin_abs_min_cop"] is None
    assert g["cost"] == {"min_known_cop": 1000.0, "max_cop": 150000.0, "cod_cost_cop": 30500.0, "max_markup": 3.2,
                         "demand_exempt_rotation": 50.0, "comparable_min_ratio": 0.5, "overpriced_ratio": 2.0,
                         "min_peers": 5, "min_peers_overpriced": 10}
    assert o["comparable_min_ratio"] == 0.5
    assert o["value"] == "price_position" and o["position_edges"] == [0.2, 0.4, 0.6, 0.8]
    assert o["peer_lanes"] == list(rk.PEER_LANES) and o["unknown_position"] == 0.5
    # v2m's rules that read no price are kept
    assert g["exclude_placeholder_photo"] and g["require_stock"] and g["require_photo"]
    assert g["generic_title_max_tokens"] == 1
    # the older versions are untouched (regression)
    assert CFG3["gate"]["margin_rel_min"] == 0.20 and CFG3["gate"]["margin_abs_min_cop"] == 20000.0
    for v in (rk.RANKING_V2, rk.RANKING_V2M, rk.RANKING_V3):
        cfg = rk.get_ranking(v)
        assert "cost" not in cfg["gate"] and "value" not in cfg["order"]
        assert "demand_min_rotation" not in cfg["order"]


# ── gate ─────────────────────────────────────────────────────────────────────
def test_ranking_v4_gate_and_score_ignore_the_suggested_price():
    peers = [30000.0] * 6 + [90000.0] * 6
    honest = feats4(sugg=66000.0, peers=peers)     # suggested 1.1 x cost: v3 excludes it by both margins
    inflated = feats4(sugg=600000.0, peers=peers)  # suggested 10 x cost
    none = feats4(sugg=None, peers=peers)          # no suggested price: v3 says margen_desconocido
    assert rk.value_gate(honest, CFG3) == [rk.REASON_MARGIN, rk.REASON_MARGIN_ABS]
    assert rk.value_gate(none, CFG3) == [rk.REASON_MARGIN_UNKNOWN]
    for f in (honest, inflated, none):
        assert rk.value_gate(f, CFG4) == []
    assert len({rk.order_key(0.999, f, CFG4)[0] for f in (honest, inflated, none)}) == 1


def test_price_peers_position_median_and_ties():
    p = rk.price_peers(20000.0, [10000, 20000, 20000, 30000, 40000])
    assert (p.n, p.n_lower, p.n_equal, p.median, p.p25, p.p75) == (5, 1, 2, 20000.0, 20000.0, 30000.0)
    assert p.position == pytest.approx((1 + 0.5 * 2) / 5) and p.ratio == 1.0
    assert rk.price_peers(5000.0, [10000, 20000]).position == 0.0
    assert rk.price_peers(50000.0, [10000, 20000]).position == 1.0
    assert rk.price_peers(15000.0, [10000, 20000]).median == 15000.0  # percentile_cont interpolation
    empty = rk.price_peers(5000.0, [])
    assert empty.n == 0 and empty.position is None and empty.median is None and empty.ratio is None


@pytest.mark.parametrize("cost, peers, rotation, reasons", [
    (None, [], None, [rk.REASON_COST_UNKNOWN]),
    (500.0, [], None, [rk.REASON_COST_UNKNOWN]),                    # below min_known_cop
    (150000.0, [], None, []),                                      # the ceiling is inclusive
    (150001.0, [], None, [rk.REASON_COST_HIGH]),
    # no comparable peers: the own cost is the reference -> cost + 30,500 <= 3.2 x cost <=> cost >= 13,864
    (13863.0, [], None, [rk.REASON_TRINKET]),
    (13865.0, [], None, []),
    (13863.0, [], 50.0, []),                                       # demonstrated demand waives «baratija»
    (13863.0, [], 49.0, [rk.REASON_TRINKET]),
    # D-393's socks (6,000 COP): under half the median of its title neighbours -> not comparable, own cost decides;
    # with its 1,534 units of rotation it passes
    (6000.0, [16000.0] * 5, None, [rk.REASON_TRINKET]),
    (6000.0, [16000.0] * 5, 1534.0, []),
    (9000.0, [16000.0] * 5, None, []),        # comparable (0.56 x): the type pays for it (39,500 <= 3.2 x 16,000)
    (20000.0, [9000.0] * 5, None, [rk.REASON_TRINKET]),            # the type itself cannot pay for a COD order
    (20000.0, [9000.0] * 4, None, []),        # 4 peers are too few: own cost 20,000 decides
    (100000.0, [50000.0] * 10, None, [rk.REASON_OVERPRICED]),       # exactly 2 x the median of 10 peers
    (99999.0, [50000.0] * 10, None, []),
    (120000.0, [50000.0] * 9, None, []),      # 9 peers: too few to call it overpriced
    (160000.0, [60000.0] * 10, None, [rk.REASON_COST_HIGH, rk.REASON_OVERPRICED]),
])
def test_cost_gate_rules(cost, peers, rotation, reasons):
    assert rk.cost_gate(cost, rk.price_peers(cost, peers), CFG4["gate"]["cost"], rotation) == reasons


def test_cost_gate_without_peers_loaded_uses_the_own_cost():
    assert rk.cost_gate(10000.0, None, CFG4["gate"]["cost"]) == [rk.REASON_TRINKET]
    assert rk.cost_gate(30000.0, None, CFG4["gate"]["cost"]) == []


def test_comparable_peers():
    peers = rk.price_peers(10000.0, [20000.0] * 5)
    assert rk.comparable(10000.0, peers, 5, 0.5) and not rk.comparable(9999.0, peers, 5, 0.5)
    assert not rk.comparable(10000.0, rk.price_peers(10000.0, [20000.0] * 4), 5, 0.5)
    assert not rk.comparable(None, peers, 5, 0.5) and not rk.comparable(10000.0, None, 5, 0.5)


def test_cost_gate_reasons_are_labelled_and_appended():
    for r in (rk.REASON_COST_UNKNOWN, rk.REASON_COST_HIGH, rk.REASON_TRINKET, rk.REASON_OVERPRICED):
        assert r in rk.GATE_REASONS and rk.REASON_LABELS[r]
    assert rk.GATE_REASONS[:8] == (rk.REASON_KIND, rk.REASON_PRICE, rk.REASON_MARGIN, rk.REASON_MARGIN_UNKNOWN,
                                   rk.REASON_STOCK, rk.REASON_GENERIC, rk.REASON_PHOTO, rk.REASON_MARGIN_ABS)


def test_ranking_v4_keeps_the_price_free_rules():
    assert rk.value_gate(feats4(stock=0.0, url=None, peers=[50000.0] * 5), CFG4) == [rk.REASON_STOCK, rk.REASON_PHOTO]
    assert rk.value_gate(feats4(title="chupo", peers=[50000.0] * 5), CFG4) == [rk.REASON_GENERIC]
    assert rk.value_gate(feats4(kind="SERVICE", peers=[50000.0] * 5), CFG4)[0] == rk.REASON_KIND


# ── order ────────────────────────────────────────────────────────────────────
def test_position_bucket_and_order():
    edges = CFG4["order"]["position_edges"]
    assert [rk.position_bucket(p, edges) for p in (0.0, 0.19, 0.2, 0.5, 0.79, 0.8, 1.0)] == [5, 5, 4, 3, 2, 1, 1]
    peers = [float(x) for x in range(20000, 120001, 10000)]  # 11 peers, 20,000 … 120,000
    cheap, mid, dear = (feats4(sale=s, peers=peers) for s in (36000.0, 70000.0, 118000.0))
    s_cheap, p_cheap = rk.order_key(0.9995, cheap, CFG4)
    s_mid, _ = rk.order_key(0.9995, mid, CFG4)
    s_dear, _ = rk.order_key(0.9995, dear, CFG4)
    assert s_cheap > s_mid > s_dear
    assert p_cheap["value"] == "price_position" and p_cheap["position_bucket"] == 5 and p_cheap["position_known"]
    assert p_cheap["value_bucket"] == 5 and p_cheap["n_peers"] == 11 and p_cheap["peer_cost_median"] == 70000.0
    assert p_cheap["formula"].startswith("band + position_bucket/10")
    # saturation stays first: a safer band beats a cheaper position
    assert rk.order_key(0.9995, dear, CFG4)[0] > rk.order_key(0.97, cheap, CFG4)[0]
    # unknown position (< 5 peers) is neutral: bucket 3, fraction 0.5
    _s, pu = rk.order_key(0.9995, feats4(sale=70000.0, peers=[10000.0] * 4), CFG4)
    assert pu["position_known"] is False and pu["price_position"] is None and pu["position_bucket"] == 3
    assert pu["position_fraction"] == 0.5 and pu["position_note"] == "pocos parecidos"
    # far cheaper than its title neighbours (< 0.5 x their median): another product, not the cheapest of the type
    _s, pn = rk.order_key(0.9995, feats4(sale=15000.0, peers=peers), CFG4)
    assert pn["position_known"] is False and pn["position_bucket"] == 3 and pn["n_peers"] == 11
    assert pn["position_note"].startswith("no comparable")


def test_ranking_v4_demand_is_a_fifth_signal():
    a = feats4(peers=[60000.0] * 5, rotation=0.0)
    b = feats4(peers=[60000.0] * 5, rotation=3.0, users=1)
    pa, pb = rk.order_key(0.99, a, CFG4)[1], rk.order_key(0.99, b, CFG4)[1]
    assert pa["signals"]["demand"] is False and pb["signals"]["demand"] is True
    assert pb["established"] == pa["established"] + 1
    # the older rankings keep exactly the four signals of ranking-v2 (regression)
    for cfg in (CFG, CFG3):
        assert set(rk.order_key(0.99, feats(), cfg)[1]["signals"]) == {"variable", "verified_supplier", "photos",
                                                                       "stock"}


def test_gate_values_add_peer_values_only_for_ranking_v4():
    v2 = rk.gate_values(feats())
    assert not {"n_peers", "price_position", "peer_cost_median", "demand_rotation"} & set(v2)
    v = rk.gate_values(feats4(sale=15000.0, peers=[20000.0] * 5, rotation=2.0, users=1))
    assert v["n_peers"] == 5 and v["peer_cost_median"] == 20000.0 and v["price_position"] == 0.0
    assert v["price_ratio"] == 0.75 and v["demand_rotation"] == 2.0 and v["demand_users"] == 1 and v["comparable"]
    # the suggested price and the margins are still reported (secondary, unverified)
    assert v["suggested_price"] == 150000.0 and v["margin_abs"] == 135000.0
    few = rk.gate_values(feats4(sale=15000.0, peers=[20000.0] * 4))
    assert few["n_peers"] == 4 and "price_position" not in few and few["comparable"] is False
    far = rk.gate_values(feats4(sale=5000.0, peers=[20000.0] * 5))
    assert far["n_peers"] == 5 and "price_position" not in far and far["price_ratio"] == 0.25


def test_rank_build_ranking_v4_breaks_ties_by_demand_from_the_features():
    peers = [60000.0] * 5
    fs = {1: feats4(cid=1, peers=peers), 2: feats4(cid=2, peers=peers, rotation=0.5, users=2),
          3: feats4(cid=3, peers=peers, rotation=0.5, users=5)}
    # same score (rotation 0.5 < 1 unit gives no demand signal), so the D-468 tie-break decides
    rows = {r.cluster_id: r for r in rk.rank_build([rk.RankInput(c, True, 0.999) for c in (1, 2, 3)], fs, CFG4)}
    assert len({r.winner_score_v2 for r in rows.values()}) == 1
    assert [rows[c].rank_v2 for c in (3, 2, 1)] == [1, 2, 3]
    assert rows[2].breakdown["order"]["tie_break"]["demand_users"] == 2


def test_explorer_value_score_reads_the_v4_value_term():
    f = feats4(sale=25000.0, peers=[float(x) for x in range(20000, 70001, 10000)])
    _s, parts = rk.order_key(None, f, CFG4)
    assert ex._value_score(parts) == pytest.approx(5 / 10 + parts["established"] / 100 + parts["value_fraction"] / 1e4)
    kept = ex._order_parts(parts)
    assert kept["value"] == "price_position" and kept["position_bucket"] == 5 and kept["n_peers"] == 6
    # a ranking-v2 breakdown keeps exactly its old keys
    _s2, parts2 = rk.order_key(None, feats(), CFG)
    assert set(ex._order_parts(parts2)) == {"margin_bounded", "margin_bucket", "margin_fraction", "established",
                                            "signals"}
    assert set(ex._gate_value_subset(rk.gate_values(feats()))) == set(ex.GATE_VALUE_KEYS)


# ── database ─────────────────────────────────────────────────────────────────
def _pair(a, b, lanes=("title_knn_bge",)):
    return CandidatePair.objects.create(pid_a=min(a, b), pid_b=max(a, b), lanes=list(lanes), build_version="rv-test")


def test_load_price_peers_from_the_database(build):  # noqa: F811
    # peers of A (101, supplier 1) = other title neighbours, sellable, of another identity, outside the cluster
    for s in (20, 21, 22, 23):
        Supplier.objects.create(supplier_id=s, plan_name="SUPPLIER PREMIUM")
    _product(201, 20, "Reloj cronógrafo plata", 30000, 90000)
    _product(202, 21, "Reloj cronógrafo negro", 90000, 90000)
    _product(203, 1, "Reloj del mismo proveedor", 10000, 20000)   # same supplier as A: not a peer
    _product(204, 22, "Reloj visual", 5000, 20000)                # visual lane only: not a peer
    _product(205, 23, "Reloj inactivo", 5000, 20000)
    Product.objects.filter(pk=205).update(is_active=False)        # inactive: not a peer
    for other in (201, 202, 203, 205):
        _pair(101, other)
    _pair(101, 204, lanes=("visual_knn",))
    a_id, b_id = build["A"].cluster_id, build["B"].cluster_id
    peers = rk.load_price_peers(BUILD, [a_id, b_id], identity_version="none")
    a = peers[a_id]
    assert a.n == 2 and a.own_cost == 60000.0 and a.median == 60000.0 and a.position == 0.5
    assert peers[b_id].n == 0 and peers[b_id].own_cost == 3000.0
    # own_cost overrides the cost measured today (the simulation passes the stored one)
    over = rk.load_price_peers(BUILD, [a_id], own_cost={a_id: 20000.0}, identity_version="none")[a_id]
    assert over.position == 0.0 and over.own_cost == 20000.0
    # identities: an account grouped with A's supplier is not a peer either
    grouped = rk.load_price_peers(BUILD, [a_id], group_of={1: 1, 21: 1}, identity_version="none")[a_id]
    assert grouped.n == 1 and grouped.median == 30000.0


def test_command_ranking_v4_uses_cost_and_price_position(build):  # noqa: F811
    # C «Lámpara» 40,000 / 42,000: v3 excluded it by both margins; v4 does not read the suggested price
    for pid, sale in ((301, 50000), (302, 60000), (303, 70000), (304, 80000), (305, 90000)):
        Supplier.objects.create(supplier_id=pid, plan_name="SUPPLIER PREMIUM")
        _product(pid, pid, f"Lámpara escritorio {pid}", sale, sale)
        _pair(103, pid)
    _score(ranking="ranking-v4")
    w = {x.cluster_id: x for x in WinnerV2.objects.filter(build_version=BUILD)}
    a, b, c, d, e, f = (w[build[k].cluster_id] for k in "ABCDEF")
    assert a.ranking_version == "ranking-v4" and a.is_deliverable is True
    # B «Pin uñas» 3,000 without peers: 3,000 + 30,500 > 3.2 x 3,000 -> «baratija» (v3 let it pass on a 10x
    # suggested price)
    assert b.is_deliverable is False and b.ranking_breakdown["gate"]["failed"] == [rk.REASON_TRINKET]
    assert c.is_deliverable is True and c.ranking_breakdown["gate"]["failed"] == []
    vals, order = c.ranking_breakdown["gate"]["values"], c.ranking_breakdown["order"]
    assert vals["n_peers"] == 5 and vals["price_position"] == 0.0 and vals["peer_cost_median"] == 70000.0
    assert order["value"] == "price_position" and order["position_bucket"] == 5 and order["position_known"]
    assert vals["suggested_price"] == 42000.0  # still reported, secondary
    assert d.ranking_breakdown["gate"]["failed"] == [rk.REASON_STOCK]
    assert e.ranking_breakdown["gate"]["failed"] == [rk.REASON_PHOTO]
    assert not f.is_candidate and f.is_deliverable is False
    # A has no peers: neutral position (bucket 3), below C (the cheapest of its type)
    assert a.ranking_breakdown["order"]["position_bucket"] == 3 and a.ranking_breakdown["order"]["n_peers"] == 0


def test_ranking_only_v4_touches_only_the_ranking_columns(build):  # noqa: F811
    _score()
    cols = ("rank", "winner_score", "is_candidate", "verification_status", "p_low_saturation", "breakdown")
    before = {x["cluster_id"]: x for x in WinnerV2.objects.filter(build_version=BUILD).values("cluster_id", *cols)}
    _score(ranking="ranking-v4", ranking_only=True)
    after = {x["cluster_id"]: x for x in WinnerV2.objects.filter(build_version=BUILD).values("cluster_id", *cols)}
    assert before == after
    assert set(WinnerV2.objects.filter(build_version=BUILD, is_candidate=True)
               .values_list("ranking_version", flat=True)) == {"ranking-v4"}


def test_explorer_only_with_the_v4_gate(build):  # noqa: F811
    _score(explorer=True)
    _score(explorer_only=True, explorer_gate="ranking-v4")
    w = {x.cluster_id: x for x in WinnerV2.objects.filter(build_version=BUILD)}
    b = w[build["B"].cluster_id]
    assert b.gate_passed is False and b.explorer_breakdown["gate"]["failed"] == [rk.REASON_TRINKET]
    assert b.explorer_breakdown["gate"]["source"] == "computed:ranking-v4"
    assert b.explorer_breakdown["order"]["value"] == "price_position"
    a = w[build["A"].cluster_id]
    assert a.gate_passed is True and a.value_score == pytest.approx(
        3 / 10 + a.explorer_breakdown["order"]["established"] / 100 + 0.5 / 1e4)


# ── tester export (D-474, D-464 / D-467) ──────────────────────────────────────
def test_tester_price_position_from_the_persisted_breakdown():
    from saturation_engine.services.winners_v2 import tester_export as te

    known = {"order": {"value": "price_position", "price_position": 0.12, "n_peers": 34, "peer_cost_median": 72000.0,
                       "position_note": None}, "gate": {"values": {}}}
    p = te.price_position_of(known)
    assert (p.position, p.n_peers, p.peer_median, p.note) == (0.12, 34, 72000.0, None)
    assert te.price_position_text(p) == "el 12 % de 34 parecidos cuesta menos · mediana 72,000"
    few = te.price_position_of({"order": {"value": "price_position", "price_position": None, "n_peers": 2,
                                          "peer_cost_median": 9000.0, "position_note": "pocos parecidos"}})
    assert few.position is None and te.price_position_text(few) == "sin posición (pocos parecidos; 2 parecidos)"
    # ranking-v3 and older never looked at peers: no position (the export shows «—»)
    assert te.price_position_of({"order": {"value": "margin"}, "gate": {"values": {"suggested_price": 1.0}}}) is None
    assert te.price_position_of(None) is None and te.price_position_text(None) == "—"
    # the gate values of v4 are the fallback when the order is not the v4 one
    fb = te.price_position_of({"order": {}, "gate": {"values": {"n_peers": 7, "peer_cost_median": 50000.0}}})
    assert fb.position is None and fb.n_peers == 7 and fb.note == "no comparable"
    assert te.REVIEW_TEXT["VERIFIED"] == "revisado" and "verific" not in " ".join(te.REVIEW_TEXT.values())


def test_tester_export_with_ranking_v4_shows_cost_position_and_observed_suppliers(build, tmp_path):  # noqa: F811
    import csv
    import importlib.util
    import sys
    from pathlib import Path

    for pid, sale in ((301, 50000), (302, 60000), (303, 70000), (304, 80000), (305, 90000)):
        Supplier.objects.create(supplier_id=pid, plan_name="SUPPLIER PREMIUM")
        _product(pid, pid, f"Lámpara escritorio {pid}", sale, sale)
        _pair(103, pid)
    _score(ranking="ranking-v4")
    spec = importlib.util.spec_from_file_location(
        "export_winners_for_tester", Path(__file__).resolve().parents[1] / "scripts" / "export_winners_for_tester.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules["export_winners_for_tester"] = mod
    spec.loader.exec_module(mod)
    out = tmp_path / "tester"
    assert mod.main(["--build", BUILD, "--top", "10", "--deliverable-only", "--out", str(out)]) == 0
    md = (out / "ganadores.md").read_text(encoding="utf-8")
    header = next(x for x in md.splitlines() if x.startswith("| nº |"))
    assert "costo · posición de precio" in header and "sugerido del proveedor, no verificado" in header
    assert "prov. observados (cuentas)" in header and "revisión de parecidos" in header
    # D-464: the supplier count is never called verified (only the suggested price is «no verificado»)
    import re
    assert "VERIFIED" not in md, [x for x in md.splitlines() if "VERIFIED" in x]
    assert "verificación" not in header and not re.search(r"(?<!no )(?<!no están )verificad[oa]s?\b", md)
    assert "el 0 % de 5 parecidos cuesta menos · mediana 70,000" in md      # C: the cheapest of its type
    rows = {r["cluster_id"]: r for r in csv.DictReader((out / "ganadores.csv").read_text(
        encoding="utf-8-sig").splitlines())}
    c = rows[str(build["C"].cluster_id)]
    assert (c["costo"], c["posicion_precio"], c["parecidos"], c["costo_mediana_parecidos"]) == (
        "40000", "0.000", "5", "70000")
    assert c["sugerido_no_verificado"] == "42000" and c["ranking"] == "ranking-v4"
    assert c["revision_parecidos"] in set(__import__(
        "saturation_engine.services.winners_v2.tester_export", fromlist=["REVIEW_TEXT"]).REVIEW_TEXT.values())
    a = rows[str(build["A"].cluster_id)]
    assert a["posicion_precio"] == "" and a["parecidos"] == "0"             # A has no peers: no position
    sheet = (out / "hoja-de-etiquetado.md").read_text(encoding="utf-8")
    assert "no están verificados" in sheet and "Proveedores observados" in sheet
