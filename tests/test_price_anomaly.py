"""precio-v1 (agente-insumos-2, H-672): aviso informativo de «precio anómalo»."""

from __future__ import annotations

import pytest

from saturation_engine.services.winners_v2 import price_anomaly as pa


@pytest.mark.parametrize("title,cost,device", [
    ("xiaomi redmi note 15", 60000, "celular"), ("iphone 15 pro max", 100000, "celular"),
    ("Samsung Galaxy A05 64GB", 120000, "celular"), ("poco x6 pro", 90000, "celular"),
    ("macbook air m2 8gb ssd", 200000, "portatil"), ("tablet samsung galaxy tab a9", 80000, "tablet"),
    ("playstation 5 consola", 150000, "consola"), ("smart tv 55 pulgadas 4k", 120000, "televisor"),
    ("gopro hero 4k", 22499, "camara_accion"),
])
def test_floor_of_a_high_end_device(title, cost, device):
    a = pa.assess(title, cost)
    assert a["rule"] == "piso_gama_alta" and a["device"] == device and a["cost"] == float(cost)
    assert a["reference"] > cost and a["version"] == "precio-v1" and a["label"].startswith("Precio anómalo")


@pytest.mark.parametrize("title,cost", [
    ("xiaomi redmi note 15", 750000), ("Samsung Galaxy A05 64GB", 450000),  # the real price
    ("funda para iphone 15", 20000), ("vidrio templado galaxy a05", 5000), ("audifonos redmi buds 4", 45000),
    ("celular didactico para niños", 65000), ("celular juguete musical", 21000), ("tv box 4 gb 64 ram", 80000),
    ("led decorativas usb 20 metros", 24900), ("ps5 control", 20000), ("base de carga pantalla para ps5", 35000),
    ("airpods pro 2", 55000), ("toalla canon 330g", 40000), ("combo apple big 2.3", 40000),
    (None, 1000), ("iphone 15", None), ("iphone 15", 0),
])
def test_no_warning_for_accessories_toys_real_prices_and_missing_data(title, cost):
    assert pa.assess(title, cost) is None


def test_premium_brand_far_below_its_peers_needs_peers():
    a = pa.assess("parlante jbl charge 5", 40000, n_peers=12, peer_median=300000)
    assert a["rule"] == "marca_premium_barata" and a["device"] == "jbl" and a["ratio"] == pytest.approx(0.1333, abs=1e-4)
    assert pa.assess("parlante jbl charge 5", 40000, n_peers=3, peer_median=300000) is None  # too few peers
    assert pa.assess("parlante jbl charge 5", 200000, n_peers=12, peer_median=300000) is None  # not that cheap
    assert pa.assess("parlante generico", 10000, n_peers=40, peer_median=300000) is None  # no premium brand
    # the plain relative rule is not used: a cheap product against odd peers carries no warning
    assert pa.assess("jabon de centella asia", 29500, n_peers=55, peer_median=320000) is None
