"""Fotos marcador por frecuencia (``services/placeholder_frequency.py``, análisis del agente-bandas-2; no forma parte
de ``bands-v4``, D-382): las piezas puras con fotos sintéticas."""

from __future__ import annotations

from saturation_engine.services import placeholder_frequency as pf

BANNER = "ffff0000ffff0000"  # the same banner uploaded for unrelated products
BANNER_1BIT = "ffff0000ffff0001"  # re-encoded: 1 bit away
PHOTO = "0123456789abcdef"


def rows():
    # (product_id, supplier_id, title, title_core, main_url, phash_hex, n_hash)
    return [
        (1, 10, "Olla Filtradora", "olla filtradora", "u1", BANNER, 1),
        (2, 10, "Gafas con lupa y led", "gafas con lupa y led", "u2", BANNER, 1),
        (3, 10, "Crema facial", "crema facial", "u3", BANNER_1BIT, 1),
        (4, 10, "Parlante bluetooth", "parlante bluetooth", "u4", BANNER, 1),
        (5, 20, "Mini aspiradora 3 en 1", "mini aspiradora 3 en 1", "u5", PHOTO, 1),
        (6, 30, "Aspiradora portatil 3 en 1", "aspiradora portatil 3 en 1", "u6", PHOTO, 1),
        (7, 10, "Reloj", "", "u7", None, 1),
        (8, 10, "Termo", "termo", "u8", BANNER, 2),  # the URL has another pHash in the gallery: hash not trusted
    ]


def test_main_images_frame_drops_stale_hashes_and_fills_core():
    df = pf.main_images_frame(rows())
    assert df["phash_int"].isna().tolist() == [False] * 6 + [True, True]
    assert df.loc[6, "core"] == "reloj"  # empty title_core -> the title
    assert pf.main_images_frame([]).empty


def test_families_are_per_supplier_and_within_hamming():
    df = pf.main_images_frame(rows())
    fam = pf.families(df, max_hamming=2, per_supplier=True)
    # the banner family of supplier 10 has products 1, 2, 4 (exact) and 3 (1 bit away)
    assert sorted(df["product_id"].to_numpy()[fam[1]].tolist()) == [1, 2, 3, 4]
    # the same catalogue photo of two suppliers is not one family per supplier
    assert df["product_id"].to_numpy()[fam[5]].tolist() == [5]
    exact = pf.families(df, max_hamming=0, per_supplier=True)
    assert sorted(df["product_id"].to_numpy()[exact[1]].tolist()) == [1, 2, 4]


def test_frequency_markers_need_distinct_cores_and_incoherent_titles():
    df = pf.main_images_frame(rows())
    assert pf.frequency_markers(df, min_cores=4, max_coherence=None) == {1, 2, 3, 4}
    assert pf.frequency_markers(df, min_cores=5, max_coherence=None) == set()
    # across suppliers the viral product shares its title words: coherent, not a marker
    assert pf.frequency_markers(df, min_cores=2, per_supplier=False) >= {1, 2, 3, 4}
    assert not pf.frequency_markers(df, min_cores=2, per_supplier=False) & {5, 6}
