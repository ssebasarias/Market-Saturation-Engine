"""Physical data hygiene: placeholder detection and unit normalization.

Audit root cause #5 (docs/evidencia/2026-09-24-auditoria-pipeline.md): the
Decider and the blocking engine treated weight / dimensions as a strong signal,
but most values are defaults typed by suppliers. Measured on mse_dev
(25,958 listings, 2026-09-24):

* weight = 1.00 on 11,284 listings (43 %), NULL on 7,264, 0 on 16;
* dims 0x0x0 on 3,562, 1x1x1 on 3,324, 10x10x10 on 2,286;
* the same number typed in all four fields (weight = L = W = H) on 3,830.

Two placeholder listings with weight 1.00 and dims 10x10x10 would otherwise look
like a perfect physical match. ``normalize_physical`` turns those placeholders
into ``None`` (unknown), converts weights to kilograms and discards physically
impossible values, so downstream code can treat ``None`` as "no evidence".

Rules (documented and justified in docs/hygiene.md, decisions D-030 … D-032):

Weight
  * ``<= 0`` or exactly ``1`` → placeholder (``None``).
  * same value in weight, length, width and height → placeholder.
  * ``> GRAMS_THRESHOLD`` (50) → the supplier typed grams: divide by 1000.
    Evidence: the most frequent values above 50 are 1000, 100, 500, 200, 3000,
    300, 2000, 400, 250 (round gram amounts) and titles confirm grams
    ("Shilajit 250", "Prensa tipo C 3000", "Motobomba 25000"). Values in
    (1, 50] are ambiguous (1,879 listings) and are kept as kilograms.
  * after conversion ``> MAX_WEIGHT_KG`` (100 kg) → implausible (``None``);
    e.g. "Pijama piel de durazno" weight 10,019,101.

Dimensions (assumed centimetres)
  * any missing (partially filled) or ``<= 0`` → placeholder.
  * all equal to 1 or all equal to 10 → placeholder.
  * same value in the four fields → placeholder.
  * any side ``> MAX_DIM_CM`` (300 cm) → implausible (``None``);
    e.g. "Ajedrez triangular" 25 x 25 x 1,026,000.
  * otherwise ``volume_cm3 = L * W * H`` (rounded to 2 decimals).
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation

__all__ = [
    "GRAMS_THRESHOLD",
    "MAX_DIM_CM",
    "MAX_WEIGHT_KG",
    "PLACEHOLDER_CUBE_SIDES",
    "PhysicalNorm",
    "normalize_physical",
]

#: Weights strictly greater than this are interpreted as grams.
GRAMS_THRESHOLD = 50
#: Heavier than this (after conversion) is not a dropshipping parcel.
MAX_WEIGHT_KG = 100
#: Any side longer than this (cm) is treated as a typo / wrong unit.
MAX_DIM_CM = 300
#: Uniform cubes that are known supplier defaults.
PLACEHOLDER_CUBE_SIDES = (1.0, 10.0)


@dataclass(frozen=True)
class PhysicalNorm:
    weight_kg: float | None
    volume_cm3: float | None
    weight_is_placeholder: bool
    dims_are_placeholder: bool
    weight_is_implausible: bool = False
    dims_are_implausible: bool = False
    weight_unit: str | None = None  # "kg" | "g" | None (unknown / discarded)
    weight_reason: str | None = None
    dims_reason: str | None = None


def _to_float(value) -> float | None:
    """Finite float or ``None``: NaN / Infinity are unknown, never a measurement.

    A NaN weight used to pass every comparison (``nan <= 0`` is False) and was
    written as ``weight_kg_norm = NaN`` (review H-125).
    """
    if value is None:
        return None
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        x = float(value)
    else:
        try:
            x = float(Decimal(str(value).strip()))
        except (InvalidOperation, ValueError):
            return None
    return x if math.isfinite(x) else None


def _weight(w: float | None, four_equal: bool):
    """Return (weight_kg, is_placeholder, is_implausible, unit, reason)."""
    if w is None:
        return None, False, False, None, None
    if w <= 0:
        return None, True, False, None, "zero_or_negative"
    if w == 1.0:
        return None, True, False, None, "one"
    if four_equal:
        return None, True, False, None, "same_value_all_fields"
    if w > GRAMS_THRESHOLD:
        kg, unit = w / 1000.0, "g"
    else:
        kg, unit = w, "kg"
    if kg > MAX_WEIGHT_KG:
        return None, False, True, None, "implausible"
    return round(kg, 3), False, False, unit, None


def _dims(dims: list[float | None], four_equal: bool):
    """Return (volume_cm3, is_placeholder, is_implausible, reason)."""
    if all(d is None for d in dims):
        return None, False, False, None
    if any(d is None for d in dims):
        return None, True, False, "incomplete"
    if any(d <= 0 for d in dims):
        return None, True, False, "zero_or_negative"
    if dims[0] == dims[1] == dims[2] and dims[0] in PLACEHOLDER_CUBE_SIDES:
        return None, True, False, "unit_cube" if dims[0] == 1.0 else "ten_cube"
    if four_equal:
        return None, True, False, "same_value_all_fields"
    if any(d > MAX_DIM_CM for d in dims):
        return None, False, True, "implausible"
    length, width, height = dims
    return round(length * width * height, 2), False, False, None


def normalize_physical(weight, length, width, height) -> PhysicalNorm:
    """Normalize raw Dropi weight / dimensions (see module docstring for rules)."""
    w = _to_float(weight)
    dims = [_to_float(length), _to_float(width), _to_float(height)]
    four_equal = w is not None and all(d is not None and d == w for d in dims)

    weight_kg, w_ph, w_imp, unit, w_reason = _weight(w, four_equal)
    volume, d_ph, d_imp, d_reason = _dims(dims, four_equal)
    return PhysicalNorm(
        weight_kg=weight_kg,
        volume_cm3=volume,
        weight_is_placeholder=w_ph,
        dims_are_placeholder=d_ph,
        weight_is_implausible=w_imp,
        dims_are_implausible=d_imp,
        weight_unit=unit,
        weight_reason=w_reason,
        dims_reason=d_reason,
    )
