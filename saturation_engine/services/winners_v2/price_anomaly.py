"""Aviso informativo de «precio anómalo» (precio-v1, agente-insumos-2, 5 oct 2026, H-672, D-652 propuesta).

Why. The owner saw «xiaomi redmi note 15» at a cost of 60,000 COP: the same phone costs 750,000 in Dropi. The listing
is a mislabelled or fake product, a trap for a dropshipper that sees «cost 60,000, sells at 750,000». Dropi has few
phones, so the ranking cannot learn it: the neighbours of the title (``price_peers``) are accessories and cases (median
179,900 for that cluster), so «cost / median of the peers» does not catch it either.

Two rules, both from the stored cost and title (no new measure, nothing is written):

* ``piso_gama_alta`` — the title names a high-end device (smartphone of a known line, laptop, tablet, console, smart
  TV) and no accessory or toy word, and the cost is under the floor of its class (a real one never costs that little).
* ``marca_premium_barata`` — the title names a premium brand (Apple, Samsung, Sony, JBL, Dyson …) without accessory
  words, with ≥ ``MIN_PEERS`` similar listings and a cost under ``BRAND_RATIO`` × their median.

The plain relative rule «cost < 0.2 × the median of the peers» was measured and rejected (docs/evidencia/
2026-10-05-insumos-2.md): 152 deliverables of cv2.9, of which none of 40 reviewed was an anomalous price (the peers
were other products: perfumes against gift sets, a radio against a TV).

It is only information: it never filters or orders (a test checks it).
"""

from __future__ import annotations

import re

from .variety import _set, tokens

VERSION = "precio-v1"
MIN_PEERS = 5
BRAND_RATIO = 0.4

#: Words of an accessory, spare part, toy or content that carry a device name: «funda iphone», «vidrio para galaxy A05».
ACCESSORY_WORDS = _set("""
funda fundas case cases carcasa carcasas protector protectores vidrio mica cargador cargadores cable cables soporte
holder base audifono audifonos auricular auriculares buds airdots parlante correa manilla repuesto repuestos pantalla
joystick control mando tripode lente lentes estuche estuches bateria baterias kit skin vinilo adhesivo sticker popsocket antena juego
juegos disco camara reloj band banda smartwatch watch pulsera forro bolso maleta mochila cuaderno cubierta teclado
mouse stick box hub dock lampara luz ventilador rack mueble pedestal pared decorativa decorativas decorativo
didactico didactica infantil infantiles juguete juguetes nino nina ninos ninas bebe musical retro replica
""")
#: A premium-brand speaker, headset or watch IS the product: only the cases, cables, parts and toys are not.
_BRAND_PRODUCTS = _set("parlante audifono audifonos auricular auriculares buds airdots camara reloj band banda smartwatch "
                       "watch pulsera teclado mouse")
BRAND_ACCESSORY_WORDS = ACCESSORY_WORDS - _BRAND_PRODUCTS
_NUM = r"\d{1,3}[a-z]{0,3}"
#: (class, label, floor in COP, regex over the folded title). The device name must start the title (a brand may come
#: first): «xiaomi redmi note 15», «iphone 15 pro max», «samsung galaxy a05» — never «para iphone».
DEVICES: tuple[tuple[str, str, int, re.Pattern], ...] = (
    ("celular", "celular", 150_000, re.compile(
        r"^(?:(?:apple|xiaomi|samsung|motorola|honor|realme|oppo|infinix|tecno|zte|huawei) )*"
        rf"(?:iphone(?: {_NUM})?|redmi(?: note)? {_NUM}|poco [xfmc]{_NUM}|galaxy (?:[sazm]{_NUM}|note|z (?:flip|fold))"
        rf"|galaxy ?[sazm]{_NUM}|moto (?:[ge]{_NUM}|edge)|note {_NUM}|smartphone)\b")),
    ("portatil", "portátil", 400_000, re.compile(
        r"^(?:(?:apple|lenovo|hp|dell|asus|acer|samsung|huawei|msi) )*(?:macbook|laptop|portatil)\b.*"
        r"\b(?:intel|core|ryzen|i[3579]|celeron|pentium|m[123]|ssd|ram)\b|^macbook\b")),
    ("tablet", "tablet", 200_000, re.compile(
        r"^(?:(?:apple|samsung|lenovo|xiaomi|huawei) )*(?:ipad|galaxy tab|tablet)\b(?=.*\b(?:ipad|galaxy|tab|lenovo|"
        r"samsung|xiaomi|huawei|apple|pro|air)\b)")),
    ("consola", "consola", 400_000, re.compile(
        r"^(?:(?:sony|microsoft|nintendo) )*(?:playstation ?[45]|ps[45]|xbox (?:series|one)|nintendo switch|switch oled)"
        r"\b")),
    ("camara_accion", "dron o cámara de acción", 400_000, re.compile(
        r"^(?:gopro hero ?\d{1,2}|dji (?:mini|mavic|air|osmo|pocket|neo|avata)|gopro max)")),
    ("televisor", "televisor", 200_000, re.compile(
        r"^(?:(?:samsung|lg|sony|hisense|tcl|kalley|philips|xiaomi) )*(?:smart tv|televisor|tv|led)\b(?=.*\b(?:[2-9]\d|1\d\d)"
        r"(?: ?pulgadas|\b))")),
)
PREMIUM_BRANDS = _set("""
iphone ipad macbook airpods samsung sony lg dyson jbl bose garmin gopro dji nikon lenovo dell asus acer huawei
philips nintendo playstation xbox marshall
""")


def assess(title: str | None, cost: float | None, *, n_peers: int | float | None = None,
           peer_median: float | None = None) -> dict | None:
    """The «precio anómalo» block of a card or None. Pure. ``cost`` is the supplier price (the value basis of the
    ranking, never the suggested price); ``n_peers`` / ``peer_median`` are the stored values of the explorer gate."""
    if not title or not cost or cost <= 0:
        return None
    ws = tokens(title)
    if not ws or "para" in ws[:3]:
        return None
    wset = set(ws)
    device_ok = not (wset & ACCESSORY_WORDS)
    folded = " ".join(ws)
    for key, label, floor, rx in DEVICES if device_ok else ():
        if rx.search(folded):
            if cost < floor:
                return {"version": VERSION, "rule": "piso_gama_alta", "device": key, "cost": float(cost),
                        "reference": float(floor), "ratio": None, "n_peers": None,
                        "label": f"Precio anómalo: un {label} de esta línea no cuesta menos de "
                                 f"{floor:,.0f} COP y el costo es {cost:,.0f}. Verifique el producto en Dropi."}
            return None
    if (n_peers or 0) >= MIN_PEERS and peer_median and peer_median > 0 and cost < BRAND_RATIO * peer_median:
        brands = sorted(set(ws[:4]) & PREMIUM_BRANDS)
        if brands and not (wset & BRAND_ACCESSORY_WORDS):
            ratio = cost / peer_median
            return {"version": VERSION, "rule": "marca_premium_barata", "device": brands[0], "cost": float(cost),
                    "reference": float(peer_median), "ratio": round(ratio, 4), "n_peers": int(n_peers),
                    "label": f"Precio anómalo: marca {brands[0]} con costo {cost:,.0f}, el {100 * ratio:.0f} % de la "
                             f"mediana de {int(n_peers)} parecidos ({peer_median:,.0f}). Verifique que no sea una "
                             "imitación."}
    return None
