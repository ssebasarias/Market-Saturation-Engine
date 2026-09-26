"""bands-v3 (propuesta D-330, D-331): ``PRICE_GAP`` consciente de paquetes y guarda de fotos marcador.

Los pares son los de la revisión visual de la auditoría 2 (docs/evidencia/auditoria-pipeline-2/
revision-visual-ejemplos.csv) con sus señales de ``candidate_pairs`` en ``cv2.5`` (visual, pHash, cociente de precios,
MiniLM), sus títulos crudos y el precio actual del lado barato; las fotos marcador son las que la revisión vio a ojo
(«PRODUCTO PRIVADO · Mercado Corato», logo de Shopify, «IMAGEN NO DISPONIBLE»).
"""

from __future__ import annotations

import numpy as np
import pytest

from saturation_engine.services.clustering_v2 import bands as bd
from saturation_engine.services.clustering_v2.config import BANDS_CONFIGS, BANDS_V2VT, BANDS_V3, SCORER_V2

from .test_bands_v2 import CASES


def rec(pid_a, pid_b, v, ph, pr, t, price_lo, **kw):
    base = {"pid_a": pid_a, "pid_b": pid_b, "supplier_a": 1, "supplier_b": 2, "visual_cos": v,
            "phash_min_hamming": ph, "price_ratio": pr, "title_cos_minilm": t, "title_cos_bge": t,
            "token_jaccard": 0.1, "price_lo": price_lo}
    base.update(kw)
    return base


TITLES = {
    2010343: "Aspiradora Quita Piojos y Liendras", 2014051: "ASPIRADORA MATA PIOJOS",
    1335084: "HUMIFICADOR FLORAL A2406-448", 1710049: "HUMIFICADOR FLORES",
    2250355: "CAMISETA PLAYER BARCELONA LOCAL 26/27", 2250472: "Barca local 1.1 por docena",
    260977: "Sirena Alarma Estroboscópica", 1862698: "xMayor x5u Sirena Alarma Estroboscopica",
    318916: "Copitos De Bambú x200und PAQX10cajas", 1170261: "Hisopos de algodon y bambu x 200unds",
    1642792: "Creatina Protein Sachet", 2088224: "X1 SACHET VEGAN PROTEIN",
    1642798: "Vegan Protein Sachet", 2088231: "X1 SACHET VEGAN PROTEIN",
    349150: "BOLSA TORNASOL DORADO 38CM", 2105764: "Bolsa Regalo Hologramada Talla M 12 Unid",
    1763284: "combo primer dia mosquetero gimnasio", 2100194: "Tapete De Agua Para Bebés",
    2172627: "CABLE DE IMPRESORA", 2237771: "Cable USB para Impresora 30 m",
    1361200: "Corona Diadema Con Aureola De Ángel", 1630818: "combo/angel alas- corona",
    1676264: "MASCARILLA BOMBA RITUAL BOTANICO SOSx400", 2008280: "Kit Crecimiento Acelerado y Ultra Repara",
    1322879: "Unidad mancuerna 5kg hexagonal hierro", 1890642: "Mancuerna Hexagonal 20 Kg Encauchetada",
    1763028: "Gafas Corato", 1914424: "RESTAURADOR MARMOL y GRANITO X2 (CORATO)",
    1875112: "1 CORATO (imper) + Brocha 1-1/2", 2147293: "X2 CORATO 250ML (CON APLICADOR)",
    567825: "Estante espacio Verde", 2086759: "Cinturones de cuero.",
    1876572: "Jo Milano Game Royale X 100 ML ORIGINAL", 2217080: "GAME OF SPADES ROYALE",
    1310076: "Giorgio Armani Gio Profondo x 75 ml", 2187253: "ACQUA DI GIO PROFONDO 100 ML",
    594601: "Acqua di Gio", 1310046: "Giorgio Armani Acqua Di Gio  x 200 ml",
    1817367: "Deportivo  SL -R117", 2093755: "DriveSafe Pro™",
}
#: main photos that are placeholders (seen by eye in the review; H-317)
PLACEHOLDERS = {1763028, 1914424, 1875112, 2147293, 567825, 2086759, 1817367, 2093755}

# --- the 8 PRICE_GAP pairs of the review that are the same product (pack or one zero more) --------------------
PACKS = {
    "aspiradora (x10 en el precio del build)": rec(2010343, 2014051, 0.980, 10, 0.0962, 0.925, 25000.0),
    "humidificador (un cero de más)": rec(1335084, 1710049, 0.992, 0, 0.1000, 0.933, 24000.0),
    "camiseta Barça (docena)": rec(2250355, 2250472, 0.939, 34, 0.1190, 0.195, 80000.0),
    "sirena (x5 al por mayor)": rec(260977, 1862698, 0.965, 16, 0.1796, 0.859, 52900.0),
    "copitos (10 cajas)": rec(318916, 1170261, 0.931, 26, 0.0929, 0.774, 6500.0),
    "creatina (caja frente a 1 sachet)": rec(1642792, 2088224, 0.960, 10, 0.1667, 0.506, 5000.0),
    "proteína vegana (caja frente a 1 sachet)": rec(1642798, 2088231, 0.957, 8, 0.1667, 0.906, 5000.0),
    "bolsa holográfica (12 unidades)": rec(349150, 2105764, 0.944, 28, 0.0692, 0.599, 2000.0),
}
# --- the 5 PRICE_GAP pairs of the review that are different products ------------------------------------------
DIFFERENT = {
    "combo frente a tapete": rec(1763284, 2100194, 0.970, 28, 0.0178, 0.118, 9500.0),
    "cable 30 m frente a cable": rec(2172627, 2237771, 0.967, 10, 0.0570, 0.875, 3700.0),
    "combo alas + corona frente a corona": rec(1361200, 1630818, 0.965, 22, 0.1455, 0.861, 4000.0),
    "kit frente a mascarilla": rec(1676264, 2008280, 0.944, 14, 0.2429, 0.119, 27300.0),
    "mancuerna 20 kg frente a 5 kg": rec(1322879, 1890642, 0.953, 26, 0.1340, 0.647, 65000.0),
}
# --- UNSURE of the review: placeholder photos and original frente a réplica ----------------------------------------
MARKER_PAIRS = {
    "Corato X2 (PRODUCTO PRIVADO)": rec(1763028, 1914424, 0.969, 12, 0.0607, 0.200, 2500.0),
    "Corato brocha (PRODUCTO PRIVADO)": rec(1763028, 1875112, 0.969, 12, 0.1064, 0.164, 2500.0),
    "Corato 250ML X2 (PRODUCTO PRIVADO)": rec(1763028, 2147293, 0.969, 12, 0.1253, 0.191, 2500.0),
    "logo de Shopify": rec(567825, 2086759, 0.939, 26, 0.0786, 0.268, 5500.0),
}
JO_MILANO = rec(1876572, 2217080, 0.987, 16, 0.1875, 0.532, 60000.0)
PROFONDO = rec(1310076, 2187253, 0.958, 30, 0.1238, 0.647, 52000.0)
ACQUA = rec(594601, 1310046, 0.981, 28, 0.0803, 0.658, 40161.0)
#: ACCEPT PHASH in cv2.5 between two "IMAGEN NO DISPONIBLE" photos (rank_v2 16,009 of the review)
NO_DISPONIBLE = rec(1817367, 2093755, 1.000, 0, 0.4067, 0.188, 61000.0)


def table(records, placeholders=PLACEHOLDERS, with_placeholders=True):
    """PairTable with the catalog context of bands-v3 attached from the raw titles (as the pipeline does)."""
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
def test_bands_v3_is_bands_v2vt_plus_the_two_fixes():
    assert BANDS_CONFIGS["bands-v3"] is BANDS_V3 and BANDS_V3["version"] == "bands-v3"
    diff = {k for k in set(BANDS_V2VT) | set(BANDS_V3) if BANDS_V2VT.get(k) != BANDS_V3.get(k)}
    assert diff == {"version", "price_gap_pack_aware", "pack_visual_min", "pack_phash_max", "pack_price_ratio_band",
                    "pack_price_blocks_scorer", "placeholder_photo_guard", "placeholder_photo_blocks_scorer"}
    assert BANDS_V3["pack_visual_min"] == 0.93 and BANDS_V3["pack_phash_max"] == 2
    assert BANDS_V3["pack_price_ratio_band"] == [8.0, 12.0]
    assert BANDS_V3["placeholder_photo_guard"] == ["PHASH", "VISUAL_HIGH"]
    assert BANDS_V3["accept_weight_floor"] is not BANDS_V2VT["accept_weight_floor"]  # deep copy
    assert bd.needs_context(BANDS_V3) and bd.needs_placeholders(BANDS_V3)
    assert not bd.needs_placeholders(BANDS_V2VT)


# =============================================================================
# pack / quantity detection
# =============================================================================
@pytest.mark.parametrize("title", [
    "xMayor x5u Sirena Alarma Estroboscopica", "Copitos De Bambú x200und PAQX10cajas", "X1 SACHET VEGAN PROTEIN",
    "Hisopos de algodon y bambu x 200unds", "Bolsa Regalo Hologramada Talla M 12 Unid", "Barca local 1.1 por docena",
    "Media docena de huevos de chocolate", "Pack x3 medias", "Medias 3 pares", "Paquete de pañitos",
    "Set de brochas maquillaje", "Caja de 12 unidades jabón", "Caja x 24 chocolatinas", "Caja de sachets Ekolavie",
    "Camiseta x 10, color negro", "Al por mayor camisetas", "Termo mayoreo", "Lote de 5 relojes", "Velas 10u",
    "Colágeno x 60 cápsulas",  # a content count, not a pack: only sends same-photo x4 pairs to GRAY
])
def test_pack_signal_positive(title):
    assert bd.pack_signal(title), title


@pytest.mark.parametrize("title", [
    "Sirena Alarma Estroboscópica", "HUMIFICADOR FLORES", "Lienzo 30 x 40 cm", "Cuadro 30x40",
    "Tapete x 1.5 m", "Jo Milano Game Royale X 100 ML ORIGINAL", "Giorgio Armani Acqua Di Gio  x 200 ml",
    "Reloj Naviforce Original NF9250 Analogo", "Audifonos F9", "Taladro 20v", "Cable USB para Impresora 30 m",
    "combo primer dia mosquetero gimnasio", "Kit Crecimiento Acelerado y Ultra Repara", "Caja de herramientas",
    "Caja de música bailarina", "MASCARILLA BOMBA RITUAL BOTANICO SOSx400", "Mancuerna Hexagonal 20 Kg Encauchetada",
    "Unidad mancuerna 5kg hexagonal hierro", "Mochila backpack antirrobo", "Máximo 3 personas", "", None,
    "01 Caja Sorpresa Bronce", "03 Caja Misterio Oro",  # reference numbers, not counts (H-362)
])
def test_pack_signal_negative(title):
    assert not bd.pack_signal(title), title


def test_pack_price_ratio_band_is_one_zero_more():
    r = np.array([0.1000, 0.0962, 0.1190, 0.1238, 1 / 12, 0.125, 0.1253, 0.0803, 0.1796, np.nan])
    assert bd.pack_price_ratio(r, [8, 12]).tolist() == [True, True, True, True, True, True, False, False, False,
                                                         False]


# =============================================================================
# (a) PRICE_GAP aware of packs — the 8 pack pairs of the audit
# =============================================================================
def test_bands_v2vt_rejects_every_price_gap_pair_of_the_review():
    records = [*PACKS.values(), *DIFFERENT.values(), *MARKER_PAIRS.values(), JO_MILANO, PROFONDO, ACQUA]
    assert set(classify(records, BANDS_V2VT)) == {("REJECT", "PRICE_GAP")}


@pytest.mark.parametrize("name", list(PACKS))
def test_bands_v3_sends_the_pack_pairs_to_gray(name):
    assert classify([PACKS[name]], BANDS_V3) == [("GRAY", bd.R_GRAY_PACK_PRICE)]


def test_bands_v3_rescues_at_least_30_percent_of_the_pack_pairs_and_no_different_pair():
    rescued = [b == ("GRAY", bd.R_GRAY_PACK_PRICE) for b in classify(PACKS.values(), BANDS_V3)]
    assert sum(rescued) / len(rescued) >= 0.30 and all(rescued)  # 8/8
    # the 5 different products (combo, kit, other size) keep PRICE_GAP: no pack word, no x8-x12 ratio
    assert set(classify(DIFFERENT.values(), BANDS_V3)) == {("REJECT", "PRICE_GAP")}


def test_bands_v3_pack_rule_needs_the_same_photo():
    copitos = PACKS["copitos (10 cajas)"]
    assert classify([dict(copitos, visual_cos=0.929)], BANDS_V3) == [("REJECT", "PRICE_GAP")]
    assert classify([dict(copitos, visual_cos=0.929, phash_min_hamming=2)], BANDS_V3) == [
        ("GRAY", bd.R_GRAY_PACK_PRICE)]
    assert classify([dict(copitos, visual_cos=None, phash_min_hamming=None)], BANDS_V3) == [
        ("REJECT", "PRICE_GAP")]


def test_bands_v3_zero_rule_and_measures():
    # 420,000 vs 52,000 (x8.1): GRAY, the judge / scorer / labels decide (original frente a réplica, UNSURE)
    assert classify([PROFONDO], BANDS_V3) == [("GRAY", bd.R_GRAY_PACK_PRICE)]
    # x5.3 and x12.5 with "X 100 ML" / "x 200 ml" (a size, not a pack): still PRICE_GAP
    assert classify([JO_MILANO, ACQUA], BANDS_V3) == [("REJECT", "PRICE_GAP")] * 2


def test_bands_v3_never_rescues_through_a_placeholder_photo():
    assert set(classify(MARKER_PAIRS.values(), BANDS_V3)) == {("REJECT", "PRICE_GAP")}
    # without the placeholder flags two of them would be rescued: "X2" in the title, x9.4 price ratio
    no_ph = classify(MARKER_PAIRS.values(), BANDS_V3, placeholders=set())
    assert no_ph.count(("GRAY", bd.R_GRAY_PACK_PRICE)) == 3 and no_ph[3] == ("REJECT", "PRICE_GAP")


def test_bands_v3_pack_rule_does_not_touch_equal_title_core_or_placeholder_prices():
    pack = PACKS["sirena (x5 al por mayor)"]
    assert classify([dict(pack, title_core_equal=True)], BANDS_V3)[0][1] != "PRICE_GAP"
    assert classify([dict(pack, price_lo=500.0)], BANDS_V3) == classify([dict(pack, price_lo=500.0)], BANDS_V2VT)


# =============================================================================
# (b) placeholder photos: PHASH / VISUAL_HIGH and the scorer
# =============================================================================
def test_placeholder_photo_stops_phash_and_visual_high():
    assert classify([NO_DISPONIBLE], BANDS_V2VT) == [("ACCEPT", "PHASH")]
    assert classify([NO_DISPONIBLE], BANDS_V3) == [("GRAY", bd.R_GRAY_PLACEHOLDER)]
    vh = dict(NO_DISPONIBLE, phash_min_hamming=30, price_ratio=0.9)
    assert classify([vh], BANDS_V2VT) == [("ACCEPT", "VISUAL_HIGH")]
    assert classify([vh], BANDS_V3) == [("GRAY", bd.R_GRAY_PLACEHOLDER)]
    # the same photos without a placeholder flag: accepted as before
    assert classify([NO_DISPONIBLE], BANDS_V3, placeholders=set()) == [("ACCEPT", "PHASH")]
    # text evidence still counts: VISUAL_TITLE is not in placeholder_photo_guard
    vt = dict(vh, visual_cos=0.90, title_cos_minilm=0.90)
    assert classify([vt], BANDS_V3) == [("ACCEPT", "VISUAL_TITLE")]
    assert classify([vt], dict(BANDS_V3, placeholder_photo_guard=["PHASH", "VISUAL_HIGH", "VISUAL_TITLE"])) == [
        ("GRAY", bd.R_GRAY_PLACEHOLDER)]


def test_scorer_does_not_accept_through_a_placeholder_photo_nor_a_pack_price():
    pt = table([NO_DISPONIBLE, PACKS["humidificador (un cero de más)"], rec(260977, 2014051, 0.90, 30, 0.4, 0.3, 2e4)])
    d = bd.classify_pairs(pt, BANDS_V3)
    assert d.band.tolist() == ["GRAY", "GRAY", "GRAY"] and d.scorer_no_accept.tolist() == [True, True, False]
    ch = bd.apply_scorer(d, np.array([0.90, 0.908, 0.9]), SCORER_V2)
    # the placeholder pair and the pack pair stay GRAY (pending duplicates for the winners, pairs for the judge)
    assert d.band.tolist() == ["GRAY", "GRAY", "ACCEPT"] and d.reason[1] == bd.R_GRAY_PACK_PRICE
    assert ch["accept"] == 1 and ch["accept_blocked"] == 2
    # with pack_price_blocks_scorer off the scorer accepts the pack pair (p 0.908: the humidifier, SAME)
    d = bd.classify_pairs(table([PACKS["humidificador (un cero de más)"]]), dict(BANDS_V3, pack_price_blocks_scorer=False))
    bd.apply_scorer(d, np.array([0.908]), SCORER_V2)
    assert (d.band[0], d.reason[0]) == ("ACCEPT", bd.R_SCORER_ACCEPT)
    # it may still reject
    d = bd.classify_pairs(table([NO_DISPONIBLE]), BANDS_V3)
    bd.apply_scorer(d, np.array([0.001]), SCORER_V2)
    assert (d.band[0], d.reason[0]) == ("REJECT", bd.R_SCORER_REJECT)
    # bands-v2vt: no block, no extra counter
    d = bd.classify_pairs(table([dict(NO_DISPONIBLE, phash_min_hamming=30, visual_cos=0.9)]), BANDS_V2VT)
    ch = bd.apply_scorer(d, np.array([0.9]), SCORER_V2)
    assert d.band[0] == "ACCEPT" and "accept_blocked" not in ch


def test_bands_v3_needs_the_placeholder_flags():
    with pytest.raises(ValueError, match="placeholder"):
        bd.classify_pairs(table([NO_DISPONIBLE], with_placeholders=False), BANDS_V3)
    # bands-v2vt does not need them
    assert classify([NO_DISPONIBLE], BANDS_V2VT, with_placeholders=False) == [("ACCEPT", "PHASH")]


def test_bands_v3_equals_bands_v2vt_without_price_gap_or_placeholders():
    recs = [dict(r, placeholder_photo=0) for r in CASES]
    a = bd.classify_pairs(bd.PairTable.from_records(recs), BANDS_V2VT)
    b = bd.classify_pairs(bd.PairTable.from_records(recs), BANDS_V3)
    assert a.band.tolist() == b.band.tolist() and a.reason.tolist() == b.reason.tolist()
    assert np.allclose(a.weight, b.weight)


def test_attach_context_fills_pack_signal_and_placeholder_photo():
    pt = table([PACKS["sirena (x5 al por mayor)"], NO_DISPONIBLE, DIFFERENT["combo frente a tapete"],
                {"pid_a": 1, "pid_b": 2}])  # the last pair is not in the catalog
    assert pt.pack_signal.tolist() == [True, False, False, False]
    assert pt.placeholder_photo.tolist() == [0, 1, 0, -1]
    pt = table([NO_DISPONIBLE], with_placeholders=False)
    assert pt.placeholder_photo.tolist() == [-1]  # unknown without the catalog flag
