"""bands-v4 (propuesta D-380): ``VISUAL_TITLE`` deja de aceptar y ``PRICE_GAP`` con la misma foto solo rechaza con
señal de combo o de original/réplica.

Los pares son etiquetas CLAUDE reales de los estratos al azar de ``cv2.7`` (lote b06: ``rule:price_gap`` y
``rule:visual_title``) con sus señales de ``candidate_pairs``, sus títulos crudos y el precio del lado barato
(docs/evidencia/bands-v4/etiquetas-senales.csv). Evidencia: docs/evidencia/2026-09-26-bands-v4.md.
"""

from __future__ import annotations

import numpy as np
import pytest

from saturation_engine.services.clustering_v2 import bands as bd
from saturation_engine.services.clustering_v2.config import BANDS_CONFIGS, BANDS_V3, BANDS_V4, BANDS_V4PG, SCORER_V2

from .test_bands_v2 import CASES


def rec(pid_a, pid_b, v, ph, pr, t, bge, jac, price_lo, **kw):
    base = {"pid_a": pid_a, "pid_b": pid_b, "supplier_a": 1, "supplier_b": 2, "visual_cos": v,
            "phash_min_hamming": ph, "price_ratio": pr, "title_cos_minilm": t, "title_cos_bge": bge,
            "token_jaccard": jac, "price_lo": price_lo}
    base.update(kw)
    return base


TITLES = {
    545705: "Tobillera Deportiva Compresion Soporte", 2125488: "COMBO 2 RODILLERAS y 2 TOBILLERAS",
    289768: "Cera Depilatoria Perlas 100 Grs.", 1973496: "Olla Depiladora + Bolsa De Cera 100g",
    917004: "Perfume 212 Nyc 1.1 100ml", 1876593: "Carolina Herrera 212 HM x 100 ML ORIGINAL",
    1674205: "ZAPATERO 6 NIVELES", 1685016: "ORGANIZADOR DE ZAPATOS 6 NIVELES",
    572709: "Plancha Keratina", 1255524: "Plancha Remington Keratina original",
    1748310: "Termo Digital 500 Ml", 1776014: "Termo Led Digital De Acero Inoxidable",
    911585: "CASCO PARA BEBE ANTIGOLPES", 1867343: "Casco de Seguridad Antigolpes Bebe Niños",
    979746: "Olla Filtradora", 1742067: "GAFAS PARA REPARACIONES CON LUPA Y LED",
    260977: "Sirena Alarma Estroboscópica", 1862698: "xMayor x5u Sirena Alarma Estroboscopica",
    91945: "Bomba Inflador De Globos Electrico", 912042: "Inflador Eléctrico De Globos X2 Boquilla",
    90695: "PANTALONETA HOMBRE AZUL REY L", 1843129: "BOTA RECTA DAMA AZUL REY M",
    374135: "Bombillo parlante bluetooth multicolor", 2003824: "Bombillo Multicolor Bluetooth Parlante",
}
#: main photo is a placeholder (b06: "PRODUCTO PRIVADO" banner on both sides)
PLACEHOLDERS = {979746, 1742067}

# --- PRICE_GAP with the same photo (stratum rule:price_gap of b06) --------------------------------------------------
COMBO = rec(545705, 2125488, 0.9477, 28, 0.2464, 0.322, 0.576, 0.0, 6900.0)  # DIFFERENT: combo frente a suelto
PLUS = rec(289768, 1973496, 0.9513, 30, 0.1581, 0.653, 0.698, 0.125, 4900.0)  # DIFFERENT: olla + bolsa frente a cera
REPLICA = rec(917004, 1876593, 0.9355, 30, 0.1898, 0.541, 0.645, 0.111, 56000.0)  # DIFFERENT: 1.1 frente a ORIGINAL
ZAPATERO = rec(1674205, 1685016, 0.9716, 26, 0.1827, 0.558, 0.798, 0.333, 38000.0)  # SAME, price x5.5
TERMO = rec(1748310, 1776014, 0.9617, 30, 0.2381, 0.388, 0.684, 0.333, 5000.0)  # SAME, price x4.2
PLANCHA = rec(572709, 1255524, 0.9324, 28, 0.2273, 0.866, 0.790, 0.5, 50000.0)  # SAME, but "original": still REJECT
CASCO = rec(911585, 1867343, 0.9347, 28, 0.2364, 0.523, 0.912, 0.429, 13000.0)  # DIFFERENT without any word: GRAY
MARKER = rec(979746, 1742067, 0.9660, None, 0.2273, 0.253, 0.437, 0.0, 5000.0)  # DIFFERENT, placeholder photos
PACK = rec(260977, 1862698, 0.965, 16, 0.1796, 0.859, 0.859, 0.2, 52900.0)  # bands-v3 pack rescue (H-317)
# --- VISUAL_TITLE (stratum rule:visual_title of b06) -----------------------------------------------------------------
VT_SAME = rec(91945, 912042, 0.9257, 32, 0.5579, 0.8688, 0.784, 0.667, 33000.0)
VT_DIFFERENT = rec(90695, 1843129, 0.8360, 24, 0.7879, 0.8732, 0.681, 0.0, 13000.0)
#: token Jaccard 1: with VISUAL_TITLE off, VISUAL_JACCARD (bands-v2 path) still accepts it (SAME)
VT_JACCARD = rec(374135, 2003824, 0.8623, 26, 0.7083, 0.9855, 0.993, 1.0, 17000.0)


def table(records, placeholders=PLACEHOLDERS, with_placeholders=True):
    pt = bd.PairTable.from_records(list(records))
    pids = np.array(sorted(TITLES), dtype=np.int64)
    titles = np.array([TITLES[p] for p in pids.tolist()], dtype=object)
    cores = np.array([t.lower() for t in titles], dtype=object)
    ph = np.array([p in placeholders for p in pids.tolist()], dtype=bool) if with_placeholders else None
    return bd.attach_context(pt, pids, titles, cores, np.ones(len(pids), dtype=bool), ph)


def classify(records, cfg, **kw):
    d = bd.classify_pairs(table(records, **kw), cfg)
    return list(zip(d.band.tolist(), d.reason.tolist()))


# =============================================================================
# config
# =============================================================================
def test_bands_v4_is_bands_v3_plus_the_two_changes():
    assert BANDS_CONFIGS["bands-v4"] is BANDS_V4 and BANDS_V4["version"] == "bands-v4"
    diff = {k for k in set(BANDS_V3) | set(BANDS_V4) if BANDS_V3.get(k) != BANDS_V4.get(k)}
    assert diff == {"version", "visual_title_enabled", "price_gap_same_photo_needs_text",
                    "same_photo_price_blocks_scorer"}
    assert BANDS_V4["visual_title_enabled"] is False and BANDS_V3["visual_title_enabled"] is True
    assert BANDS_V4["accept_weight_floor"] is not BANDS_V3["accept_weight_floor"]  # deep copy
    assert bd.needs_context(BANDS_V4) and bd.needs_placeholders(BANDS_V4)


# =============================================================================
# combo / replica words
# =============================================================================
@pytest.mark.parametrize("title", [
    "COMBO 2 RODILLERAS y 2 TOBILLERAS", "Combos de Gimnasia Pasiva", "Kit Peluqueria Profesional Para Mascotas",
    "EL GRAN COMBO Y CON UNA OFERTA ESPECIAL", "Promo 2 relojes", "Promoción día de la madre",
    "Olla Depiladora + Bolsa De Cera 100g", "cuchillos+ afilador +cepillo limpieza", "BOLSO BANDOLERO+RELOJX8",
    "Trípode Yunteng Ty-9928n + Control Remoto",
])
def test_combo_signal_positive(title):
    assert bd.combo_signal(title), title


@pytest.mark.parametrize("title", [
    "Tobillera Deportiva Compresion Soporte", "ZAPATERO 6 NIVELES", "Pack x3 medias", "Set de brochas maquillaje",
    "Media docena de huevos", "Camiseta x 10, color negro", "Mini Aspiradora Portátil 3 en 1", "Kitchen Aid batidora",
    "Cable C+", "Crema +50 FPS", "", None,
])
def test_combo_signal_negative(title):
    assert not bd.combo_signal(title), title


def test_combo_signal_plus_is_optional():
    assert bd.combo_signal("Olla Depiladora + Bolsa De Cera") and not bd.combo_signal("Olla Depiladora + Bolsa De Cera",
                                                                                       plus=False)
    assert bd.combo_signal("COMBO GIMNASIO PARA BB + TAPETE", plus=False)


@pytest.mark.parametrize("title", [
    "Hugo Boss Unlimited ORIGINAL X 200 ML", "Perfume 212 Nyc 1.1 100ml", "Réplica AAA reloj", "Perfumes Originales",
    "perfume 1,1 dama",
])
def test_replica_signal_positive(title):
    assert bd.replica_signal(title), title


@pytest.mark.parametrize("title", [
    "Perfume 212 VIP EDT", "Tapete 1.1 m", "Olla 1.1 L", "Mesa 1,1 kg", "Lámpara 11 W", "Cable 1.10 m", "Originalidad",
    "", None,
])
def test_replica_signal_negative(title):
    assert not bd.replica_signal(title), title


def test_attach_context_fills_combo_and_replica():
    pt = table([COMBO, REPLICA, ZAPATERO, PLANCHA, {"pid_a": 1, "pid_b": 2}])  # the last pair is not in the catalog
    assert pt.combo_signal.tolist() == [True, False, False, False, False]
    assert pt.replica_signal.tolist() == [False, True, False, True, False]


# =============================================================================
# (a) VISUAL_TITLE is no longer an automatic ACCEPT
# =============================================================================
def test_visual_title_goes_gray():
    assert classify([VT_SAME, VT_DIFFERENT], BANDS_V3) == [("ACCEPT", "VISUAL_TITLE")] * 2
    assert classify([VT_SAME, VT_DIFFERENT], BANDS_V4) == [("GRAY", bd.R_GRAY_VISUAL_TITLE)] * 2


def test_visual_title_pairs_can_still_be_accepted_by_other_rules_or_the_scorer():
    # VISUAL_JACCARD (visual >= 0.783 and token Jaccard >= 0.81) comes after VISUAL_TITLE: it takes the pair
    assert classify([VT_JACCARD], BANDS_V3) == [("ACCEPT", "VISUAL_TITLE")]
    assert classify([VT_JACCARD], BANDS_V4) == [("ACCEPT", "VISUAL_JACCARD")]
    d = bd.classify_pairs(table([VT_SAME, VT_DIFFERENT]), BANDS_V4)
    assert not d.scorer_no_accept.any()  # the scorer may accept a GRAY_VISUAL_TITLE pair
    ch = bd.apply_scorer(d, np.array([0.62, 0.004]), SCORER_V2)
    assert list(zip(d.band.tolist(), d.reason.tolist())) == [("ACCEPT", bd.R_SCORER_ACCEPT),
                                                              ("REJECT", bd.R_SCORER_REJECT)]
    assert ch["accept"] == 1 and ch["reject"] == 1


def test_bands_v4_never_accepts_more_than_bands_v3():
    recs = [dict(r, placeholder_photo=0) for r in CASES] + [COMBO, PLUS, REPLICA, ZAPATERO, TERMO, PLANCHA, CASCO,
                                                             MARKER, PACK, VT_SAME, VT_DIFFERENT, VT_JACCARD]
    pt = table(recs)
    a, b = bd.classify_pairs(pt, BANDS_V3), bd.classify_pairs(pt, BANDS_V4)
    acc3, acc4 = a.band == bd.ACCEPT, b.band == bd.ACCEPT
    assert not (acc4 & ~acc3).any()
    # and it rejects less: only PRICE_GAP pairs change REJECT -> GRAY
    rej3, rej4 = a.band == bd.REJECT, b.band == bd.REJECT
    assert not (rej4 & ~rej3).any()
    assert set(b.reason[rej3 & ~rej4].tolist()) == {bd.R_GRAY_SAME_PHOTO_PRICE}


# =============================================================================
# (b) PRICE_GAP with the same photo needs a combo / replica word
# =============================================================================
def test_price_gap_same_photo_rejects_combo_and_replica():
    assert classify([COMBO, PLUS, REPLICA], BANDS_V3) == [("REJECT", "PRICE_GAP")] * 3
    assert classify([COMBO, PLUS, REPLICA], BANDS_V4) == [("REJECT", "PRICE_GAP")] * 3


def test_price_gap_same_photo_without_words_goes_gray():
    assert classify([ZAPATERO, TERMO, CASCO], BANDS_V3) == [("REJECT", "PRICE_GAP")] * 3
    # ZAPATERO and TERMO are the same product; CASCO is another one (the cost of the rule: 21 of 52 GRAY in b06)
    assert classify([ZAPATERO, TERMO, CASCO], BANDS_V4) == [("GRAY", bd.R_GRAY_SAME_PHOTO_PRICE)] * 3


def test_price_gap_known_error_original_in_a_title():
    # "Plancha Remington Keratina original": SAME in the labels, still rejected by the replica word (1 of 31 in b06)
    assert classify([PLANCHA], BANDS_V4) == [("REJECT", "PRICE_GAP")]


def test_price_gap_placeholder_photo_keeps_the_reject():
    assert classify([MARKER], BANDS_V4) == [("REJECT", "PRICE_GAP")]
    # without the placeholder flag the photo would count as the same photo: GRAY
    assert classify([MARKER], BANDS_V4, placeholders=set()) == [("GRAY", bd.R_GRAY_SAME_PHOTO_PRICE)]


def test_price_gap_needs_the_same_photo():
    assert classify([dict(ZAPATERO, visual_cos=0.929)], BANDS_V4) == [("REJECT", "PRICE_GAP")]
    assert classify([dict(ZAPATERO, visual_cos=0.929, phash_min_hamming=2)], BANDS_V4) == [
        ("GRAY", bd.R_GRAY_SAME_PHOTO_PRICE)]
    assert classify([dict(ZAPATERO, visual_cos=None, phash_min_hamming=None)], BANDS_V4) == [("REJECT", "PRICE_GAP")]


def test_pack_rescue_of_bands_v3_keeps_precedence():
    assert classify([PACK], BANDS_V3) == [("GRAY", bd.R_GRAY_PACK_PRICE)]
    assert classify([PACK], BANDS_V4) == [("GRAY", bd.R_GRAY_PACK_PRICE)]


def test_scorer_may_reject_but_not_accept_a_same_photo_price_pair():
    d = bd.classify_pairs(table([ZAPATERO, TERMO, CASCO]), BANDS_V4)
    assert d.scorer_no_accept.tolist() == [True, True, True]
    ch = bd.apply_scorer(d, np.array([0.90, 0.30, 0.001]), SCORER_V2)
    assert d.band.tolist() == ["GRAY", "GRAY", "REJECT"] and d.reason[2] == bd.R_SCORER_REJECT
    assert ch["accept_blocked"] == 1
    d = bd.classify_pairs(table([ZAPATERO]), dict(BANDS_V4, same_photo_price_blocks_scorer=False))
    bd.apply_scorer(d, np.array([0.90]), SCORER_V2)
    assert (d.band[0], d.reason[0]) == ("ACCEPT", bd.R_SCORER_ACCEPT)


def test_bands_v4_equals_bands_v3_on_the_other_rules():
    recs = [dict(r, placeholder_photo=0) for r in CASES]
    a = bd.classify_pairs(bd.PairTable.from_records(recs), BANDS_V3)
    b = bd.classify_pairs(bd.PairTable.from_records(recs), BANDS_V4)
    same = a.reason != "VISUAL_TITLE"
    assert a.band[same].tolist() == b.band[same].tolist() and a.reason[same].tolist() == b.reason[same].tolist()
    assert (b.band[~same] != bd.ACCEPT).all() or set(b.reason[~same & (b.band == bd.ACCEPT)]) <= {"VISUAL_JACCARD"}


# =============================================================================
# bands-v4pg: only the PRICE_GAP part (D-381)
# =============================================================================
def test_bands_v4pg_is_bands_v3_plus_the_price_gap_part():
    assert BANDS_CONFIGS["bands-v4pg"] is BANDS_V4PG and BANDS_V4PG["version"] == "bands-v4pg"
    diff = {k for k in set(BANDS_V3) | set(BANDS_V4PG) if BANDS_V3.get(k) != BANDS_V4PG.get(k)}
    assert diff == {"version", "price_gap_same_photo_needs_text", "same_photo_price_blocks_scorer"}
    assert BANDS_V4PG["visual_title_enabled"] is True


def test_bands_v4pg_keeps_visual_title_and_rescues_same_photo_prices():
    assert classify([VT_SAME, VT_DIFFERENT], BANDS_V4PG) == [("ACCEPT", "VISUAL_TITLE")] * 2
    assert classify([ZAPATERO, TERMO], BANDS_V4PG) == [("GRAY", bd.R_GRAY_SAME_PHOTO_PRICE)] * 2
    assert classify([COMBO, REPLICA, MARKER], BANDS_V4PG) == [("REJECT", "PRICE_GAP")] * 3
    assert classify([PACK], BANDS_V4PG) == [("GRAY", bd.R_GRAY_PACK_PRICE)]
