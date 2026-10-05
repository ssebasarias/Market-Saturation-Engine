"""Precio competitivo con margen real de un pedido contraentrega en Colombia (``comp-v0``, D-664 propuesta).

Modelo por **pedido despachado** (ya confirmado por WhatsApp o llamada), con tasa de entrega ``e``:

* entregado (``e``): ingresa ``P``; paga el costo del proveedor ``C``, el flete ``F``, la comisión de la plataforma
  ``k_plat·C`` y el recaudo contraentrega ``max(k_rec·P, rec_min)``;
* devuelto (``1 − e``): paga la logística de la devolución ``R``;
* siempre: la pauta por pedido despachado ``A = CPA / tasa_confirmación + confirmación``.

Utilidad esperada por pedido despachado ``π(P) = e·(P − C − F − k_plat·C − rec(P)) − (1 − e)·R − A``; por pedido
entregado ``π/e`` y margen neto ``π/(e·P)``. Precios que salen de ahí:

* **piso de equilibrio** ``P₀``: ``π = 0``;
* **piso con margen** ``P_m``: margen neto = ``m`` (20 %);
* **CPA de equilibrio** a un precio: el CPA máximo que deja ``π = 0`` (research 07 §4.6).

**Precio sugerido competitivo:** con competidores, el precio «psicológico» (…900) más alto que no pasa de su mediana;
si queda por debajo de ``P_m`` se sube a ``P_m`` y se marca ``margen_bajo`` (a la mediana de la competencia aún queda
utilidad, menos que el objetivo) o ``no_rentable`` (a la mediana se pierde plata con estos supuestos). Sin competidores: ``P_m`` redondeado hacia arriba
y la etiqueta ``sin_competidores`` (señal buena: producto nuevo). El precio sugerido del proveedor nunca se usa (D-472 (a)).

Supuestos (``ECON_V0``): cifras de blogs especializados, **no oficiales de Dropi ni medidas por MSE** — research 06
§2.2 (H-424) y research 07 §1.5, más tres fuentes leídas el 2026-10-05 (evidencia §3). Se cambian aquí sin volver a
buscar: la API los aplica al leer.
"""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from statistics import median

ECON_V0: dict = {
    "version": "econ-v0",
    # Flete nacional hasta 1 kg: 10,500–15,000 urbano, 18,000–25,000 zona especial (research 06 §2.2); ejemplo de
    # Andrey Business, 12,000 a Bogotá. 14,000 = mezcla ≈ 80 % urbano.
    "freight_cop": 14000.0,
    # Comisión de la plataforma sobre el costo: 3–7 %, típico 5 % (Andrey Business, tarifas Dropi 2026).
    "platform_rate": 0.05,
    # Recaudo contraentrega de la transportadora: 3–5 % del valor, mínimo ≈ 3,000 (research 06 §2.2).
    "cod_rate": 0.04,
    "cod_min_cop": 3000.0,
    # Pauta: CPA por pedido 15,000–30,000 COP (Meta/TikTok; research 06 §2.2; Andrey: 20,000 en su ejemplo).
    "cpa_cop": 20000.0,
    # Pedidos que pasan la confirmación (el resto se cancela antes de la guía y su pauta la pagan los despachados).
    "confirm_rate": 0.85,
    "confirm_cost_cop": 2000.0,  # 1,000–5,000 por pedido; ≈ 2,000 con herramientas (research 06 §2.2)
    # Entrega efectiva con confirmación previa: 65–80 % (research 07 §1.5); Andrey 78–83 %; Dropi publica 73.2 %.
    "delivery_rate": 0.75,
    # Logística de una devolución: 15,000–35,000 (research 06 §2.2); un blog afirma que desde 2024 Dropi no cobra el
    # flete de devolución contraentrega (no verificado): se usa el flete de ida como valor central.
    "return_cost_cop": 14000.0,
    "target_margin": 0.20,  # margen neto sobre el precio de un pedido entregado
    "price_step": 1000.0,  # los precios terminan en …900 (89,900)
}


def cod_fee(price: float, p: Mapping = ECON_V0) -> float:
    return max(p["cod_rate"] * price, p["cod_min_cop"])


def ad_cost(p: Mapping = ECON_V0) -> float:
    """Pauta + confirmación por pedido despachado."""
    return p["cpa_cop"] / p["confirm_rate"] + p["confirm_cost_cop"]


def expected_profit(price: float, cost: float, p: Mapping = ECON_V0) -> float:
    """Utilidad esperada por pedido despachado (COP)."""
    e = p["delivery_rate"]
    delivered = price - cost - p["freight_cop"] - p["platform_rate"] * cost - cod_fee(price, p)
    return e * delivered - (1 - e) * p["return_cost_cop"] - ad_cost(p)


def net_margin(price: float, cost: float, p: Mapping = ECON_V0) -> float:
    return expected_profit(price, cost, p) / (p["delivery_rate"] * price) if price > 0 else float("-inf")


def price_floor(cost: float, margin: float, p: Mapping = ECON_V0) -> float:
    """Precio mínimo con margen neto ``margin`` (0 = equilibrio). Lineal salvo el mínimo del recaudo: se prueba con la
    tasa y, si el recaudo cae en el mínimo, con el mínimo fijo."""
    e = p["delivery_rate"]
    fixed = cost * (1 + p["platform_rate"]) + p["freight_cop"] + ((1 - e) * p["return_cost_cop"] + ad_cost(p)) / e
    price = fixed / (1 - p["cod_rate"] - margin)
    if p["cod_rate"] * price < p["cod_min_cop"]:
        price = (fixed + p["cod_min_cop"]) / (1 - margin)
    return price


def cpa_breakeven(price: float, cost: float, p: Mapping = ECON_V0) -> float:
    """CPA por pedido (antes de confirmar) que deja la utilidad esperada en 0 a ese precio."""
    e = p["delivery_rate"]
    room = e * (price - cost - p["freight_cop"] - p["platform_rate"] * cost - cod_fee(price, p)) \
        - (1 - e) * p["return_cost_cop"] - p["confirm_cost_cop"]
    return room * p["confirm_rate"]


def charm_down(price: float, step: float = 1000.0) -> float:
    """El precio …900 más alto ≤ ``price`` (89,900 ≤ 90,500)."""
    return math.floor((price + 100) / step) * step - 100


def charm_up(price: float, step: float = 1000.0) -> float:
    """El precio …900 más bajo ≥ ``price``."""
    return math.ceil((price + 100) / step) * step - 100


def suggest(cost: float | None, competitor_prices: Sequence[float], p: Mapping = ECON_V0) -> dict | None:
    """Bloque de precio: piso, sugerido, margen y etiqueta. None sin costo conocido."""
    if cost is None or cost <= 0:
        return None
    floor0 = price_floor(cost, 0.0, p)
    floor_m = price_floor(cost, p["target_margin"], p)
    prices = sorted(x for x in competitor_prices if x)
    step = p["price_step"]
    if prices:
        med = median(prices)
        sug = charm_down(med, step)
        if sug >= floor_m:
            label = "competitivo"
        else:
            sug = charm_up(floor_m, step)
            # «no_rentable»: al precio mediano de la competencia se pierde plata con estos supuestos; si no, el margen
            # existe pero es menor que el objetivo (o exige vender por encima de la mediana)
            label = "margen_bajo" if expected_profit(med, cost, p) > 0 else "no_rentable"
    else:
        med = None
        sug = charm_up(floor_m, step)
        label = "sin_competidores"
    profit = expected_profit(sug, cost, p)
    return {
        "econ_version": p["version"], "cost": round(cost), "label": label,
        "breakeven_price": round(floor0), "floor_price": round(floor_m), "suggested_price": round(sug),
        "competitor_median": round(med) if med is not None else None,
        "profit_per_delivered": round(profit / p["delivery_rate"]),
        "margin_pct": round(net_margin(sug, cost, p), 3),
        "cpa_breakeven": round(cpa_breakeven(sug, cost, p)),
        "markup": round(sug / cost, 2),
        # al precio mediano de la competencia: cuánto deja y cuánta pauta aguanta (para leer un «no_rentable»)
        "at_competitor_median": None if med is None else {
            "price": round(med), "margin_pct": round(net_margin(med, cost, p), 3),
            "profit_per_delivered": round(expected_profit(med, cost, p) / p["delivery_rate"]),
            "cpa_breakeven": round(cpa_breakeven(med, cost, p))},
        "assumptions": {k: p[k] for k in ("freight_cop", "cpa_cop", "delivery_rate", "return_cost_cop",
                                          "target_margin", "confirm_rate")},
    }
