"""Unit tests for saturation_engine.services.physical_normalizer (pure, no DB).

Values are the real placeholder patterns measured on mse_dev (see docs/hygiene.md):
weight=1.00 on 11,284 / 25,958 listings, dims 0x0x0 on 3,562, 1x1x1 on 3,324,
10x10x10 on 2,286.
"""

from decimal import Decimal

import pytest

from saturation_engine.services.physical_normalizer import (
    GRAMS_THRESHOLD,
    MAX_DIM_CM,
    MAX_WEIGHT_KG,
    PhysicalNorm,
    normalize_physical,
)


def test_returns_physicalnorm_dataclass():
    out = normalize_physical(2, 40, 15, 20)
    assert isinstance(out, PhysicalNorm)
    assert out.weight_kg == pytest.approx(2.0)
    assert out.volume_cm3 == pytest.approx(12000.0)
    assert out.weight_is_placeholder is False
    assert out.dims_are_placeholder is False


# ── placeholders ──


def test_weight_one_and_ten_cube_are_placeholders():
    out = normalize_physical(Decimal("1.00"), Decimal("10.00"), Decimal("10.00"), Decimal("10.00"))
    assert out.weight_kg is None and out.weight_is_placeholder is True
    assert out.volume_cm3 is None and out.dims_are_placeholder is True


def test_all_zero_is_placeholder():
    out = normalize_physical(0, 0, 0, 0)
    assert out.weight_kg is None and out.weight_is_placeholder is True
    assert out.volume_cm3 is None and out.dims_are_placeholder is True


def test_unit_cube_is_placeholder_but_real_weight_is_kept():
    out = normalize_physical(250, 1, 1, 1)
    assert out.dims_are_placeholder is True and out.volume_cm3 is None
    assert out.weight_is_placeholder is False
    assert out.weight_kg == pytest.approx(0.25)


def test_weight_one_with_real_dims_keeps_volume():
    out = normalize_physical(1, 20, 10, 5)
    assert out.weight_kg is None and out.weight_is_placeholder is True
    assert out.volume_cm3 == pytest.approx(1000.0)
    assert out.dims_are_placeholder is False


@pytest.mark.parametrize("dims", [(260, 0, 0), (10, 0, 5), (-1, 10, 10), (10, 10, None)])
def test_any_missing_or_non_positive_dim_is_placeholder(dims):
    out = normalize_physical(500, *dims)
    assert out.dims_are_placeholder is True
    assert out.volume_cm3 is None
    assert out.weight_kg == pytest.approx(0.5)


def test_negative_weight_is_placeholder():
    out = normalize_physical(-3, 10, 20, 30)
    assert out.weight_kg is None and out.weight_is_placeholder is True


@pytest.mark.parametrize("v", [5, 20, 30])
def test_same_number_typed_in_all_four_fields_is_placeholder(v):
    # e.g. "Set Cubiertos Portables" 20/20/20/20, "Short Dama" 5/5/5/5
    out = normalize_physical(v, v, v, v)
    assert out.weight_is_placeholder is True and out.weight_kg is None
    assert out.dims_are_placeholder is True and out.volume_cm3 is None


def test_non_placeholder_cube_is_kept():
    out = normalize_physical(1000, 15, 15, 15)
    assert out.weight_kg == pytest.approx(1.0)
    assert out.volume_cm3 == pytest.approx(3375.0)
    assert out.dims_are_placeholder is False


# ── unit heuristic ──


def test_threshold_constant_is_50():
    assert GRAMS_THRESHOLD == 50


@pytest.mark.parametrize(
    "raw, kg, unit",
    [
        (250, 0.25, "g"),  # Shilajit 250
        (3000, 3.0, "g"),  # Prensa tipo C 3000
        (51, 0.051, "g"),
        (50, 50.0, "kg"),  # boundary: <= 50 stays kg
        (2, 2.0, "kg"),  # Kit maderoterapia 2
        (Decimal("0.50"), 0.5, "kg"),  # Reloj smart watch 0.50
        (25000, 25.0, "g"),  # Motobomba 25000 -> 25 kg
    ],
)
def test_weight_unit_heuristic(raw, kg, unit):
    out = normalize_physical(raw, 10, 20, 30)
    assert out.weight_kg == pytest.approx(kg)
    assert out.weight_unit == unit


# ── implausible values ──


def test_absurd_weight_is_nulled_as_implausible():
    # "Pijama Magui piel de durazno" weight=10019101 -> 10 t
    out = normalize_physical(10019101, 30, 20, 5)
    assert out.weight_kg is None
    assert out.weight_is_implausible is True
    assert out.weight_is_placeholder is False
    assert MAX_WEIGHT_KG == 100


def test_absurd_dimension_is_nulled_as_implausible():
    # "Juego De Mesa Ajedrez Triangular" 25 x 25 x 1026000
    out = normalize_physical(300, 25, 25, 1026000)
    assert out.volume_cm3 is None
    assert out.dims_are_implausible is True
    assert out.dims_are_placeholder is False
    assert out.weight_kg == pytest.approx(0.3)
    assert MAX_DIM_CM == 300


def test_dimension_at_the_limit_is_kept():
    out = normalize_physical(1000, 300, 60, 3)  # Panel adhesivo 300x60x3
    assert out.volume_cm3 == pytest.approx(54000.0)


# ── missing data ──


def test_all_missing_is_none_but_not_placeholder():
    out = normalize_physical(None, None, None, None)
    assert out.weight_kg is None and out.volume_cm3 is None
    assert out.weight_is_placeholder is False
    assert out.dims_are_placeholder is False
    assert out.weight_unit is None


def test_accepts_strings_and_rounds_volume():
    out = normalize_physical("0.13", "10.5", "15", "15")
    assert out.weight_kg == pytest.approx(0.13)
    assert out.volume_cm3 == pytest.approx(2362.5)


def test_garbage_values_are_treated_as_missing():
    out = normalize_physical("n/a", "x", None, "")
    assert out.weight_kg is None and out.volume_cm3 is None


@pytest.mark.parametrize("bad", [float("nan"), "NaN", float("inf"), "Infinity"])
def test_non_finite_values_are_unknown(bad):
    # H-125: NaN passed every comparison and ended up stored as weight_kg_norm = NaN
    n = normalize_physical(bad, bad, bad, bad)
    assert n.weight_kg is None and n.volume_cm3 is None
    n = normalize_physical(2.5, 10, bad, 20)
    assert n.weight_kg == 2.5 and n.volume_cm3 is None and n.dims_are_placeholder  # partially filled
