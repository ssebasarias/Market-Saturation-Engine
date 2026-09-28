"""ranking-v2 (D-230…D-239): value gate, value-aware order, command and persistence.

Pure tests build ``ValueFeatures`` by hand; the DB tests use a small build ``rk-test``:

* A – «Reloj cronógrafo acero hombre» 60,000 → 150,000, VARIABLE (3 variations), verified supplier, 4 photos, stock 300
* B – «Pin uñas» 3,000 → 30,000 (cheap, generic title)
* C – «Lámpara escritorio led recargable» 40,000 → 42,000 (margin 5 %)
* D – «Organizador cocina bambú» 30,000 → 60,000, SIMPLE, stock 0
* E – «Mochila antirrobo usb impermeable» 50,000 → 100,000, 1 photo, no image URL at all
* F – «Audífonos inalámbricos deportivos» 45,000 → 90,000, 3 suppliers (not a candidate)
"""

from __future__ import annotations

import re
from decimal import Decimal

import pytest
from django.core.management import CommandError, call_command
from django.db import connection

from saturation_engine.models import ClusterMembershipV2, ClusterV2, Product, ProductImage, WinnerV2
from saturation_engine.models.warehouse import Supplier
from saturation_engine.services.winners_v2 import ranking as rk
from saturation_engine.services.winners_v2 import tester_export as te

CFG = rk.get_ranking(rk.RANKING_V2)


# ── helpers ──────────────────────────────────────────────────────────────────
def listing(pid=1, *, sale=60000.0, sugg=150000.0, ptype="SIMPLE", nvar=0, stock=300.0, photos=4, url="u",
            ok=True, failed=False, verified=False, kind="PRODUCT", active=True, supplier=1, title="t"):
    return rk.Listing(product_id=pid, supplier_id=supplier, is_active=active, listing_kind=kind, sale_price=sale,
                      suggested_price=sugg, product_type=ptype, n_variations=nvar, stock=stock, n_photos=photos,
                      image_url=url, photo_ok=ok, photo_failed=failed, supplier_verified=verified,
                      supplier_plan="SUPPLIER PREMIUM", title=title)


def feats(title="reloj cronografo acero hombre", listings=None, rep=None, cid=1, core=None):
    ls = listings or [listing()]
    f = rk.ValueFeatures(cluster_id=cid, canonical_title=title, representative_product_id=rep or ls[0].product_id,
                         listings=ls, representative_kind=ls[0].listing_kind, representative_title_core=core)
    return f.finalize(CFG)


# ── titles ───────────────────────────────────────────────────────────────────
def test_informative_tokens():
    assert rk.informative_tokens("Pin de Uñas") == ["pin", "uñas"]
    assert rk.informative_tokens("SUPER removedor de uñas x 12 und") == ["removedor", "uñas"]
    assert rk.informative_tokens("Control remoto Smart TV curvo") == ["control", "remoto", "smart", "curvo"]
    assert rk.informative_tokens("ref 3003") == []  # «ref» is uninformative, digits never count
    assert rk.informative_tokens("navidad 405 navidad") == ["navidad"]  # distinct words
    assert rk.informative_tokens("Cámara 3D v8 hw6max") == ["camara", "hw6max"]  # 2 chars dropped, codes kept
    assert rk.fold("Ángel Macramé ÑANDÚ") == "angel macrame ñandu"


# ── gate ─────────────────────────────────────────────────────────────────────
def test_gate_passes_a_valuable_product():
    f = feats()
    assert rk.value_gate(f, CFG) == []
    assert f.sale_price == 60000 and f.margin_rel == pytest.approx(0.6) and f.photo_status == rk.PHOTO_OK


@pytest.mark.parametrize("kwargs, title, reason", [
    ({"sale": 3000.0, "sugg": 30000.0}, "pin uñas decorado brillante", rk.REASON_PRICE),
    ({"sale": 40000.0, "sugg": 42000.0}, "lampara escritorio led", rk.REASON_MARGIN),
    ({"sale": 40000.0, "sugg": None}, "lampara escritorio led", rk.REASON_MARGIN_UNKNOWN),
    ({"stock": 0.0}, "organizador cocina bambu", rk.REASON_STOCK),
    ({}, "chupo 405", rk.REASON_GENERIC),
    ({"url": None, "ok": False}, "mochila antirrobo usb", rk.REASON_PHOTO),
    ({"ok": False, "failed": True}, "mochila antirrobo usb", rk.REASON_PHOTO),
])
def test_each_gate_rule(kwargs, title, reason):
    assert rk.value_gate(feats(title, [listing(**kwargs)]), CFG) == [reason]


def test_gate_records_every_failed_rule_and_thresholds_are_inclusive():
    f = feats("chupo", [listing(sale=3000.0, sugg=3100.0, stock=0.0, url=None, ok=False)])
    assert rk.value_gate(f, CFG) == [rk.REASON_PRICE, rk.REASON_MARGIN, rk.REASON_STOCK, rk.REASON_GENERIC,
                                     rk.REASON_PHOTO]
    # exactly at the thresholds: 17,000 COP and margin 0.20 pass
    assert rk.value_gate(feats(listings=[listing(sale=17000.0, sugg=21250.0)]), CFG) == []
    # a listing never downloaded (resolvable URL, no hash, no embedding) is not proof of a broken photo
    assert rk.value_gate(feats(listings=[listing(ok=False)]), CFG) == []
    # a non-PRODUCT representative (hygiene) is excluded even if another listing is sellable
    f = feats(listings=[listing(1, kind="SHIPPING_FEE"), listing(2)])
    assert rk.REASON_KIND in rk.value_gate(f, CFG)


def test_generic_title_threshold_is_configurable():
    cfg2 = rk.get_ranking(rk.RANKING_V2)
    cfg2["gate"]["generic_title_max_tokens"] = 2
    f = feats("cable auxiliar 3.5 mm")
    assert rk.value_gate(f, CFG) == [] and rk.value_gate(f, cfg2) == [rk.REASON_GENERIC]


def test_features_aggregate_over_sellable_listings():
    f = feats(listings=[
        listing(1, sale=60000.0, sugg=150000.0, stock=10.0, photos=1, ptype="SIMPLE"),
        listing(2, sale=70000.0, sugg=700000.0, stock=5.0, photos=5, ptype="VARIABLE", nvar=4, verified=True,
                supplier=2),
        listing(3, sale=1.0, sugg=1.0, stock=1000.0, active=False),  # inactive: ignored
    ])
    assert f.n_listings == 2 and f.stock_total == 15.0 and f.max_photos == 5 and f.max_variations == 4
    assert f.sale_price == 65000.0 and f.any_verified and f.product_types == ("SIMPLE", "VARIABLE")
    # the 10x suggested price is trusted only up to markup_cap (3.2) x the supplier price
    assert f.margin_abs == pytest.approx((90000 + 630000) / 2)
    assert f.margin_bounded == pytest.approx((90000 + (3.2 * 70000 - 70000)) / 2)
    assert f.n_accounts == 2 and f.n_identities == 2 and f.representative.product_id == 1


# ── order ────────────────────────────────────────────────────────────────────
def test_lfdr_band_and_margin_bucket():
    edges = CFG["order"]["lfdr_edges"]
    assert [rk.lfdr_band(p, edges) for p in (0.9995, 0.99, 0.985, 0.96, 0.92, 0.85, 0.7, None)] == [5, 5, 4, 3, 2, 1,
                                                                                                        0, 0]
    m = CFG["order"]["margin_edges_cop"]
    assert [rk.margin_bucket(x, m) for x in (None, 4999, 5000, 19999, 20000, 79999, 80000, 500000)] == [
        0, 0, 1, 2, 3, 4, 5, 5]


def test_order_is_lexicographic():
    rich = feats(listings=[listing(sale=100000.0, sugg=200000.0, ptype="VARIABLE", nvar=3, verified=True)])
    poor = feats(listings=[listing(sale=20000.0, sugg=30000.0, photos=1, stock=10.0)])
    # (i) saturation band first: the poor product in a safer band beats the rich one
    assert rk.order_key(0.999, poor, CFG)[0] > rk.order_key(0.97, rich, CFG)[0]
    # (ii) inside a band the margin bucket beats the established signals
    s_rich, parts = rk.order_key(0.999, rich, CFG)
    s_poor, _ = rk.order_key(0.999, poor, CFG)
    assert s_rich > s_poor and parts["margin_bucket"] == 5 and parts["established"] == 4
    same_bucket_more_signals = feats(listings=[listing(sale=100000.0, sugg=180000.0, ptype="VARIABLE", nvar=3)])
    fewer = feats(listings=[listing(sale=100000.0, sugg=300000.0, photos=1, stock=10.0)])
    # (iii) same band and bucket: 3 signals beat 1 even with a larger margin inside the cap
    assert rk.order_key(0.999, same_bucket_more_signals, CFG)[0] > rk.order_key(0.999, fewer, CFG)[0]
    # (iv) same everything: the larger bounded margin wins through the fraction
    a = feats(listings=[listing(sale=40000.0, sugg=70000.0)])
    b = feats(listings=[listing(sale=40000.0, sugg=75000.0)])
    assert rk.order_key(0.999, b, CFG)[0] > rk.order_key(0.999, a, CFG)[0]
    assert s_rich == pytest.approx(5 + 0.5 + 0.04 + 0.999999e-4)


def test_rank_build_ranks_only_deliverable_candidates_with_tie_breaks():
    good = lambda cid, pid: feats(cid=cid, listings=[listing(pid)])  # noqa: E731
    fs = {1: good(1, 30), 2: good(2, 10), 3: good(3, 20), 4: feats("pin uñas", [listing(40, sale=3000.0, sugg=6000.0)], cid=4),
          5: good(5, 50)}
    rows = {r.cluster_id: r for r in rk.rank_build(
        [rk.RankInput(1, True, 0.9995), rk.RankInput(2, True, 0.9995), rk.RankInput(3, True, 0.9999),
         rk.RankInput(4, True, 0.9999), rk.RankInput(5, False, 0.9999), rk.RankInput(6, True, 0.99)], fs, CFG)}
    # same score: higher p_low first (3), then the oldest product_id (2 before 1)
    assert [rows[c].rank_v2 for c in (3, 2, 1)] == [1, 2, 3]
    assert rows[2].breakdown["order"]["tie_break"]["by"] == "p_low desc, product_id asc"
    assert rows[4].is_deliverable is False and rows[4].rank_v2 is None and rows[4].winner_score_v2 is not None
    assert rows[4].breakdown["gate"]["failed"] == [rk.REASON_PRICE]  # «pin uñas» has 2 informative words
    assert rows[5].is_deliverable is False and rows[5].winner_score_v2 is None  # not a candidate
    assert rows[6].is_deliverable is False and rows[6].breakdown["gate"]["failed"] == [rk.REASON_KIND]  # no members


# ── ranking-v3 demand tie_break (D-468, H-500…H-504) ────────────────────────
def test_rank_build_ranking_v3_ties_break_by_demand_then_p_low_then_product_id():
    good = lambda cid, pid: feats(cid=cid, listings=[listing(pid)])  # noqa: E731
    fs = {1: good(1, 30), 2: good(2, 10), 3: good(3, 20), 5: good(5, 50)}
    inputs = [rk.RankInput(1, True, 0.9995), rk.RankInput(2, True, 0.9995), rk.RankInput(3, True, 0.9995),
             rk.RankInput(5, True, 0.9995)]  # same p_low: the whole chain falls to demand, then product_id
    demand = {
        1: te.PrivateInventory(entries=2, users=frozenset({100, 101}), stock=10.0, rotation=50.0),
        2: te.PrivateInventory(entries=1, users=frozenset({100, 101, 102}), stock=5.0, rotation=50.0),
        3: te.PrivateInventory(entries=0, users=frozenset(), stock=0.0, rotation=0.0),
        # 5 has no entry at all: an absent cluster counts as zero demand, same as 3's explicit zero
    }
    rows = {r.cluster_id: r for r in rk.rank_build(inputs, fs, CFG_V3, demand=demand)}
    # 1 and 2 tie on rotation (50): 2 wins on more distinct users (3 > 2); 3 and 5 (rotation 0) fall to the oldest
    # product_id (3's listing is 20, older than 5's 50)
    assert [rows[c].rank_v2 for c in (2, 1, 3, 5)] == [1, 2, 3, 4]
    tb1 = rows[1].breakdown["order"]["tie_break"]
    assert tb1 == {"by": "demand_rotation desc, demand_users desc, p_low desc, product_id asc",
                  "demand_rotation": 50.0, "demand_users": 2, "p_low": 0.9995, "product_id": 30}
    tb3 = rows[3].breakdown["order"]["tie_break"]
    assert (tb3["demand_rotation"], tb3["demand_users"], tb3["product_id"]) == (0.0, 0, 20)
    tb5 = rows[5].breakdown["order"]["tie_break"]
    assert (tb5["demand_rotation"], tb5["demand_users"], tb5["product_id"]) == (0.0, 0, 50)
    assert "order" not in rows[2].breakdown or "tie_break" not in rows[2].breakdown["order"]  # first: no previous tie


def test_rank_build_ranking_v2_and_v2m_ignore_demand_even_if_given():
    # regression (D-468): every ranking except ranking-v3 must order exactly as before, whether or not a demand
    # mapping is passed in — the same fixture as test_rank_build_ranks_only_deliverable_candidates_with_tie_breaks,
    # this time with a demand dict that would reverse the order if it were used.
    good = lambda cid, pid: feats(cid=cid, listings=[listing(pid)])  # noqa: E731
    fs = {1: good(1, 30), 2: good(2, 10), 3: good(3, 20)}
    inputs = [rk.RankInput(1, True, 0.9995), rk.RankInput(2, True, 0.9995), rk.RankInput(3, True, 0.9999)]
    demand = {1: te.PrivateInventory(entries=1, users=frozenset({1}), stock=1.0, rotation=999.0)}  # would favour 1
    for cfg in (CFG, rk.get_ranking(rk.RANKING_V2M)):
        rows = {r.cluster_id: r for r in rk.rank_build(inputs, fs, cfg, demand=demand)}
        assert [rows[c].rank_v2 for c in (3, 2, 1)] == [1, 2, 3]
        assert rows[2].breakdown["order"]["tie_break"] == {"by": "p_low desc, product_id asc", "p_low": 0.9995,
                                                            "product_id": 10}


def test_get_ranking():
    assert rk.get_ranking("ranking-v1") is None and rk.get_ranking(None) is None
    cfg = rk.get_ranking("ranking-v2")
    cfg["gate"]["sale_price_min_cop"] = 1.0
    assert rk.RANKINGS["ranking-v2"]["gate"]["sale_price_min_cop"] == 17000.0  # deep copy
    with pytest.raises(ValueError):
        rk.get_ranking("ranking-v9")


# ── ranking-v3 (D-393, adopts D-404/D-405; research 06, H-414, H-415, H-420…H-429) ──────────────────────────────
CFG_V3 = rk.get_ranking(rk.RANKING_V3)


def test_ranking_v3_config_is_v2m_with_no_price_floor_and_an_absolute_margin_floor():
    assert CFG_V3["version"] == "ranking-v3"
    assert len(rk.RANKING_V3) <= 16  # winners_v2.ranking_version is varchar(16)
    assert CFG_V3["gate"]["sale_price_min_cop"] is None
    assert CFG_V3["gate"]["margin_abs_min_cop"] == 20000.0
    assert CFG_V3["gate"]["margin_rel_min"] == 0.20  # unchanged from ranking-v2m
    assert CFG_V3["gate"]["exclude_placeholder_photo"] is True  # inherited from ranking-v2m (D-332)
    # everything else (order, and the rest of the gate) is byte-for-byte the same as ranking-v2m
    v2m = rk.get_ranking(rk.RANKING_V2M)
    assert CFG_V3["order"] == v2m["order"]
    gate_v3 = {k: v for k, v in CFG_V3["gate"].items() if k not in ("sale_price_min_cop", "margin_abs_min_cop")}
    gate_v2m = {k: v for k, v in v2m["gate"].items() if k != "sale_price_min_cop"}
    assert gate_v3 == gate_v2m


def test_ranking_v3_never_fires_precio_bajo():
    # H-415 / H-422: producto 136588 «medias terapia magnética», 6,000 / 49,900, margen absoluto 43,900 COP —
    # antes excluido solo por precio_bajo; en v3 pasa entero
    barato_buen_margen = feats("medias terapia magnetica", [listing(sale=6000.0, sugg=49900.0)])
    assert rk.value_gate(barato_buen_margen, CFG_V3) == []
    # precio desconocido: sigue sin disparar precio_bajo (lo cubre margen_desconocido)
    sin_precio = feats("dato precio desconocido", [listing(sale=None, sugg=None)])
    failed = rk.value_gate(sin_precio, CFG_V3)
    assert failed == [rk.REASON_MARGIN_UNKNOWN]


def test_ranking_v3_margen_absoluto_bajo():
    # H-422: producto 2011689 «elimina células muertas», 13,200 / 18,899, margen absoluto 5,699 (< 20,000) y
    # relativo 0.30 (>= 0.20): antes excluido solo por precio_bajo, en v3 lo excluye margen_absoluto_bajo
    bajo_margen_abs = feats("elimina celulas muertas", [listing(sale=13200.0, sugg=18899.0)])
    failed = rk.value_gate(bajo_margen_abs, CFG_V3)
    assert failed == [rk.REASON_MARGIN_ABS]
    # justo en el umbral (20,000 exacto): pasa (inclusivo)
    justo = feats("candado bicicleta reforzado", [listing(sale=17000.0, sugg=37000.0)])
    assert rk.value_gate(justo, CFG_V3) == []
    # margen desconocido: sigue siendo margen_desconocido, no margen_absoluto_bajo
    sin_sugerido = feats("producto sin sugerido definido", [listing(sale=17000.0, sugg=None)])
    failed2 = rk.value_gate(sin_sugerido, CFG_V3)
    assert failed2 == [rk.REASON_MARGIN_UNKNOWN]


def test_ranking_v3_still_excludes_low_relative_margin():
    # margen relativo bajo (< 0.20) sigue excluyendo aunque el margen absoluto sea sano (margin_rel_min sin cambios)
    f = feats("candado industrial resistente", [listing(sale=150000.0, sugg=175000.0)])
    failed = rk.value_gate(f, CFG_V3)
    assert failed == [rk.REASON_MARGIN]


# ── tester export helpers ────────────────────────────────────────────────────
def test_slug_link_and_masking():
    assert te.slugify_title("Ángel Macramé  hecho a mano (Navidad)!") == "angel-macrame-hecho-a-mano-navidad"
    assert te.slugify_title("Pañalera 3 en 1") == "panalera-3-en-1"
    assert te.dropi_url(570127, "Ángel macramé") == (
        "https://app.dropi.co/dashboard/product-details/570127/angel-macrame")
    assert te.dropi_url(5, "llamar 3001234567 ya") == "https://app.dropi.co/dashboard/product-details/5/llamar-ya"
    assert te.dropi_url(5, "¡¡!!") == "https://app.dropi.co/dashboard/product-details/5/producto"
    assert te.mask_personal("Bolso ref 12 tel 3001234567 x@y.co") == "Bolso ref 12 tel [número] [correo]"
    assert te.link_url("https://cdn.example.com/colombia/products/1/a b.jpg").endswith("/colombia/products/1/a%20b.jpg")
    assert te.link_url(None) is None
    assert te.md_url("https://x/a (1).jpg") == "https://x/a %281%29.jpg" and te.md_url(None) is None
    assert te.CSV_COLUMNS[-2:] == [te.VERDICT_COLUMN, te.COMMENT_COLUMN]


def test_private_inventory_summary():
    entries = [
        {"user": {"id": 7, "name": "X"}, "stock": 20, "user_id": 7, "variation_id": 1},
        {"user": {"id": 7, "name": "X"}, "stock": 20, "user_id": 7, "variation_id": 2},
        {"user": {"id": 8}, "stock": -2},            # user only inside "user"; negative stock counts 0
        {"user_id": 3, "stock": 500},                 # the listing's own supplier: left out
        {"user_id": 9, "stock": None}, "garbage",
    ]
    inv = te.summarize_private_inventory(entries, supplier_id=3)
    assert (inv.entries, inv.n_users, inv.stock) == (4, 3, 40.0)
    assert te.summarize_private_inventory(None) == te.EMPTY_PRIVATE
    assert te.summarize_private_inventory({"a": 1}).entries == 0
    total = te.cluster_private_inventory([1, 2, 3], {1: inv, 2: te.PrivateInventory(1, frozenset({7}), 5.0)})
    assert (total.entries, total.n_users, total.stock) == (5, 3, 45.0)
    assert te.private_inventory_text(te.EMPTY_PRIVATE, te.EMPTY_PRIVATE) == "—"
    assert te.private_inventory_text(total, inv) == "5 (3 us.) · 45 u [rep. 4]"
    assert te.private_inventory_text(inv, inv) == "4 (3 us.) · 40 u"
    assert set(te.PRIVATE_COLUMNS) <= set(te.CSV_COLUMNS)


def test_order_winners_for_the_tester():
    ws = [te.WinnerInfo(1, 0.99, "VERIFIED", 1, None, False), te.WinnerInfo(2, 0.99, "VERIFIED", 2, 2, True),
          te.WinnerInfo(3, 0.99, "PENDING", 3, 1, True), te.WinnerInfo(4, 0.99, "PENDING", None, None, False)]
    assert [w.cluster_id for w in te.order_winners(ws, deliverable_only=True)] == [3, 2]
    assert [w.cluster_id for w in te.order_winners(ws, deliverable_only=False)] == [3, 2, 1]


# ── database ─────────────────────────────────────────────────────────────────
BUILD = "rk-test"


def _product(pid, sup, title, sale, sugg, *, stock=100, ptype="SIMPLE", variations=None, image=True):
    raw = {"warehouse_product": [{"stock": stock}] if variations is None else [],
           "variations": variations or [], "gallery": []}
    return Product.objects.create(
        product_id=pid, supplier_id=sup, title=title, title_core=title.lower(), is_active=True,
        listing_kind="PRODUCT", hygiene_version="h1", sale_price=Decimal(sale), suggested_price=Decimal(sugg),
        product_type=ptype, raw_data=raw, url_image_s3=f"colombia/products/{pid}/main.jpg" if image else None)


def _cluster(title, pids):
    members = [Product.objects.get(pk=p) for p in pids]
    c = ClusterV2.objects.create(level=ClusterV2.LEVEL_PRODUCT, canonical_title=title,
                                 representative_product=members[0], n_listings=len(members),
                                 n_suppliers=len({m.supplier_id for m in members}), build_version=BUILD)
    for m in members:
        ClusterMembershipV2.objects.create(product=m, cluster=c, level=ClusterV2.LEVEL_PRODUCT,
                                           join_method="AUTO_ACCEPT", build_version=BUILD)
    return c


@pytest.fixture
def build(db):
    for s in range(1, 9):
        Supplier.objects.create(supplier_id=s, user_verified=(s == 1), plan_name="SUPPLIER PREMIUM")
    var = [{"stock": 100, "sale_price": 60000}, {"stock": 100}, {"stock": 100}]
    _product(101, 1, "Reloj cronógrafo acero hombre", 60000, 150000, ptype="VARIABLE", variations=var)
    for pos in range(4):
        ProductImage.objects.create(product_id=101, url=f"colombia/products/101/{pos}.jpg", position=pos,
                                    is_main=pos == 0)
    _product(102, 2, "Pin uñas", 3000, 30000)
    _product(103, 3, "Lámpara escritorio led recargable", 40000, 42000)
    _product(104, 4, "Organizador cocina bambú", 30000, 60000, stock=0)
    _product(105, 5, "Mochila antirrobo usb impermeable", 50000, 100000, image=False)
    _product(106, 6, "Audífonos inalámbricos deportivos", 45000, 90000)
    _product(107, 7, "Audífonos inalámbricos deportivos", 45000, 90000)
    _product(108, 8, "Audífonos inalámbricos deportivos", 45000, 90000)
    cs = {k: _cluster(t, p) for k, t, p in (
        ("A", "Reloj cronógrafo acero hombre", [101]), ("B", "Pin uñas", [102]),
        ("C", "Lámpara escritorio led recargable", [103]), ("D", "Organizador cocina bambú", [104]),
        ("E", "Mochila antirrobo usb impermeable", [105]),
        ("F", "Audífonos inalámbricos deportivos", [106, 107, 108]))}
    return cs


def _score(**kw):
    # alpha 0.9 and no local cap: every eligible cluster (1-2 suppliers, sellable) is a candidate, so the tests do
    # not depend on the prior of a 6-cluster build
    call_command("score_winners_v2", "--build", BUILD, "--prior-source", "title_core", "--alpha", "0.9",
                 "--lfdr-max", "1.0", **kw)


def test_load_value_features_from_the_database(build):
    fs = rk.load_value_features(BUILD, cfg=CFG)
    a = fs[build["A"].cluster_id]
    assert a.stock_total == 300 and a.max_variations == 3 and a.max_photos == 4 and a.any_verified
    assert a.product_types == ("VARIABLE",) and a.photo_status == rk.PHOTO_UNCHECKED
    # relative path resolved against IMAGE_CDN_BASE (H-216 / D-184)
    assert a.image_url.startswith("https://") and a.image_url.endswith("/colombia/products/101/main.jpg")
    assert fs[build["E"].cluster_id].photo_status == rk.PHOTO_NONE
    assert fs[build["F"].cluster_id].n_accounts == 3


def test_load_demand_features_from_the_database(build):
    # D-468/H-414: rotation = sum(max(last_quantity_separed - stock, 0)); the listing's own supplier is left out
    # (user_id 1 = A's own supplier_id) and only counts leave the database (reuses tester_export, not duplicated)
    p = Product.objects.get(pk=101)
    p.raw_data = {**p.raw_data, "private_product_inventories": [
        {"user_id": 50, "stock": 5, "last_quantity_separed": 55},
        {"user_id": 51, "stock": 0, "last_quantity_separed": 10},
        {"user_id": 1, "stock": 999, "last_quantity_separed": 999},  # A's own supplier: excluded
    ]}
    p.save(update_fields=["raw_data"])
    demand = rk.load_demand_features(BUILD)
    a = demand[build["A"].cluster_id]
    assert (a.entries, a.n_users, a.rotation) == (2, 2, 60.0)  # max(55-5,0) + max(10-0,0)
    assert build["B"].cluster_id not in demand  # no private_product_inventories at all: not in the result
    narrow = rk.load_demand_features(BUILD, [build["A"].cluster_id])
    assert set(narrow) == {build["A"].cluster_id} and narrow[build["A"].cluster_id].rotation == 60.0


def test_photo_evidence_of_today_beats_an_old_embedding(build):
    from saturation_engine.models import ImageHash, ProductEmbedding

    # A: the main photo fails today but a gallery image downloads -> ok, and that image is the one shown
    imgs = list(ProductImage.objects.filter(product_id=101).order_by("position"))
    ImageHash.objects.create(image=imgs[0], product_id=101, status="DOWNLOAD_ERROR", error="http_403")
    ImageHash.objects.create(image=imgs[2], product_id=101, status="OK", phash="0123456789abcdef", bytes=10)
    # D: an old visual embedding, but every image fails today -> broken (H-266)
    ProductEmbedding.objects.create(product_id=104, embedding_visual=[0.0] * 1151 + [1.0])
    img = ProductImage.objects.create(product_id=104, url="colombia/products/104/x (3).png", position=0, is_main=True)
    ImageHash.objects.create(image=img, product_id=104, status="DOWNLOAD_ERROR", error="http_403")
    # C: an embedding and no failed download -> ok
    ProductEmbedding.objects.create(product_id=103, embedding_visual=[0.0] * 1151 + [1.0])
    fs = rk.load_value_features(BUILD, cfg=CFG)
    a, c, d = (fs[build[k].cluster_id] for k in "ACD")
    assert a.photo_status == rk.PHOTO_OK and a.image_url.endswith("/colombia/products/101/2.jpg")
    assert d.photo_status == rk.PHOTO_BROKEN and rk.REASON_PHOTO in rk.value_gate(d, CFG)
    assert c.photo_status == rk.PHOTO_OK


def test_command_ranking_v2_writes_the_new_columns(build):
    _score(ranking="ranking-v2")
    w = {x.cluster_id: x for x in WinnerV2.objects.filter(build_version=BUILD)}
    a, b, c, d, e, f = (w[build[k].cluster_id] for k in "ABCDEF")
    assert a.is_candidate and a.is_deliverable is True and a.rank_v2 == 1 and a.ranking_version == "ranking-v2"
    assert a.ranking_breakdown["order"]["established"] == 4
    assert b.is_candidate and b.is_deliverable is False and b.rank_v2 is None
    assert b.ranking_breakdown["gate"]["failed"] == [rk.REASON_PRICE]
    assert c.ranking_breakdown["gate"]["failed"] == [rk.REASON_MARGIN]
    assert d.ranking_breakdown["gate"]["failed"] == [rk.REASON_STOCK]
    assert e.ranking_breakdown["gate"]["failed"] == [rk.REASON_PHOTO]
    assert not f.is_candidate and f.is_deliverable is False and f.winner_score_v2 is None
    # ranking-v1 (default) rescoring leaves the columns NULL again: they would be stale
    _score()
    assert not WinnerV2.objects.filter(build_version=BUILD).exclude(ranking_version=None).exists()
    assert WinnerV2.objects.get(pk=a.pk).rank == a.rank


def test_command_ranking_v3_drops_price_floor_and_adds_absolute_margin_floor(build):
    _score(ranking="ranking-v3")
    w = {x.cluster_id: x for x in WinnerV2.objects.filter(build_version=BUILD)}
    a, b, c, d, e, f = (w[build[k].cluster_id] for k in "ABCDEF")
    assert a.is_deliverable is True and a.ranking_version == "ranking-v3"
    # B «Pin uñas» 3,000 / 30,000 (margen absoluto 27,000, relativo 0.90): ranking-v2/v2m lo excluían solo por
    # precio_bajo (H-415/H-422 style); ranking-v3 lo deja pasar (no baratija: buen margen absoluto y relativo)
    assert b.is_deliverable is True and b.ranking_breakdown["gate"]["failed"] == []
    # C «Lámpara» 40,000 / 42,000 (margen absoluto 2,000 < 20,000, relativo 0.048 < 0.20): las dos reglas de margen
    # lo excluyen a la vez (antes solo margen_bajo, porque precio ya era >= 17,000)
    assert c.is_deliverable is False
    assert c.ranking_breakdown["gate"]["failed"] == [rk.REASON_MARGIN, rk.REASON_MARGIN_ABS]
    # D (sin stock) y E (sin foto) siguen excluidos igual que en ranking-v2/v2m: la compuerta de precio/margen no
    # los toca
    assert d.ranking_breakdown["gate"]["failed"] == [rk.REASON_STOCK]
    assert e.ranking_breakdown["gate"]["failed"] == [rk.REASON_PHOTO]
    assert not f.is_candidate and f.is_deliverable is False
    # ranking-v1 (default) rescoring leaves the columns NULL again
    _score()
    assert not WinnerV2.objects.filter(build_version=BUILD).exclude(ranking_version=None).exists()


def test_command_ranking_v3_demand_tie_break(build):
    # D-468/H-500…H-504: two extra, otherwise-identical candidates (same price/margin/established signals as each
    # other, so a genuine winner_score_v2 tie) that only differ by private-inventory demand; ranking-v3 must rank
    # the one with more rotation first and record the demand values used in ranking_breakdown.order.tie_break.
    var = [{"stock": 100, "sale_price": 60000}, {"stock": 100}, {"stock": 100}]
    for s in (10, 11):
        Supplier.objects.create(supplier_id=s, plan_name="SUPPLIER PREMIUM")  # not verified: ties with each other,
    hi = _product(9101, 10, "Producto empatado alta demanda", 60000, 150000, ptype="VARIABLE",  # not with A
                  variations=var)
    lo = _product(9102, 11, "Producto empatado baja demanda", 60000, 150000, ptype="VARIABLE", variations=var)
    for pid in (9101, 9102):
        for pos in range(4):
            ProductImage.objects.create(product_id=pid, url=f"colombia/products/{pid}/{pos}.jpg", position=pos,
                                        is_main=pos == 0)
    hi.raw_data = {**hi.raw_data, "private_product_inventories": [{"user_id": 900, "stock": 0,
                                                                   "last_quantity_separed": 500}]}
    hi.save(update_fields=["raw_data"])
    c_hi = _cluster("Producto empatado alta demanda", [9101])
    c_lo = _cluster("Producto empatado baja demanda", [9102])
    _score(ranking="ranking-v3")
    w = {x.cluster_id: x for x in WinnerV2.objects.filter(build_version=BUILD)}
    w_hi, w_lo = w[c_hi.cluster_id], w[c_lo.cluster_id]
    assert w_hi.is_deliverable is True and w_lo.is_deliverable is True
    assert w_hi.winner_score_v2 == w_lo.winner_score_v2  # genuine tie: identical value features otherwise
    assert w_hi.rank_v2 < w_lo.rank_v2
    tb = w_lo.ranking_breakdown["order"]["tie_break"]
    assert tb["by"] == "demand_rotation desc, demand_users desc, p_low desc, product_id asc"
    assert (tb["demand_rotation"], tb["demand_users"]) == (0.0, 0)  # lo has no private inventory at all


def test_ranking_only_touches_only_the_new_columns(build):
    _score()
    before = {x["id"]: x for x in WinnerV2.objects.filter(build_version=BUILD).values()}
    # fake v1 values that a rescore would change: --ranking-only must not rewrite them
    WinnerV2.objects.filter(build_version=BUILD).update(rank=99, winner_score=0.123, verification_status="PENDING")
    frozen = {x["id"]: x for x in WinnerV2.objects.filter(build_version=BUILD).values()}
    _score(ranking="ranking-v2", ranking_only=True)
    after = {x["id"]: x for x in WinnerV2.objects.filter(build_version=BUILD).values()}
    new_cols = set(rk.RANKING_FIELDS)
    for pk, row in after.items():
        assert {k: v for k, v in row.items() if k not in new_cols} == \
            {k: v for k, v in frozen[pk].items() if k not in new_cols}
        assert row["ranking_version"] == "ranking-v2"
    assert sum(1 for r in after.values() if r["is_deliverable"]) == 1
    assert {r["is_candidate"] for r in after.values()} == {r["is_candidate"] for r in before.values()}


def test_ranking_only_needs_ranking_v2_and_scored_rows(build):
    with pytest.raises(CommandError):
        _score(ranking_only=True)
    with pytest.raises(CommandError):
        _score(ranking="ranking-v2", ranking_only=True)  # no WinnerV2 rows yet


def test_ranking_only_dry_run_writes_nothing(build):
    _score()
    _score(ranking="ranking-v2", ranking_only=True, dry_run=True)
    assert not WinnerV2.objects.filter(build_version=BUILD).exclude(ranking_version=None).exists()


def test_export_for_tester(build, tmp_path):
    import importlib.util
    import sys
    from pathlib import Path

    _score(ranking="ranking-v2")
    # E7: two private inventories of other users on A's listing (names must not reach the export)
    p = Product.objects.get(pk=101)
    p.raw_data = {**p.raw_data, "private_product_inventories": [
        {"user": {"id": 50, "name": "NOMBREPRIVADO"}, "user_id": 50, "stock": 15},
        {"user": {"id": 51, "name": "NOMBREPRIVADO"}, "user_id": 51, "stock": 5}]}
    p.save(update_fields=["raw_data"])
    spec = importlib.util.spec_from_file_location(
        "export_winners_for_tester", Path(__file__).resolve().parents[1] / "scripts" / "export_winners_for_tester.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules["export_winners_for_tester"] = mod
    spec.loader.exec_module(mod)
    out = tmp_path / "tester"
    assert mod.main(["--build", BUILD, "--top", "10", "--deliverable-only", "--out", str(out)]) == 0
    csv_text = (out / "ganadores.csv").read_text(encoding="utf-8-sig")
    lines = csv_text.strip().splitlines()
    assert lines[0].endswith("veredicto del tester,comentario") and len(lines) == 2
    assert "product-details/101/reloj-cronografo-acero-hombre" in lines[1]
    import csv as _csv

    row = next(_csv.DictReader(csv_text.splitlines()))
    assert (row["inventario_privado"], row["inventario_privado_stock"], row["inventario_privado_usuarios"],
            row["inventario_privado_rep"], row["inventario_privado_rep_stock"]) == ("2", "20", "2", "2", "20")
    assert "NOMBREPRIVADO" not in csv_text
    md = (out / "ganadores.md").read_text(encoding="utf-8")
    assert "| veredicto del tester | comentario |" in md and "Reloj cronógrafo acero hombre" in md
    assert "2 (2 us.) · 20 u" in md and "NOMBREPRIVADO" not in md
    sheet = (out / "hoja-de-etiquetado.md").read_text(encoding="utf-8")
    assert sum(1 for x in sheet.splitlines() if re.match(r"^\d+\. ", x)) == 10
    # without --deliverable-only the excluded candidates come too, marked
    assert mod.main(["--build", BUILD, "--top", "10", "--out", str(out)]) == 0
    md = (out / "ganadores.md").read_text(encoding="utf-8")
    assert "excluido: precio_bajo" in md
    with connection.cursor() as cur:  # read-only: nothing changed
        cur.execute("SELECT count(*) FROM winners_v2 WHERE build_version = %s AND ranking_version IS NULL", [BUILD])
        assert cur.fetchone()[0] == 0
