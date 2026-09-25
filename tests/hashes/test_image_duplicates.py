"""Tests for saturation_engine.services.image_duplicates.

The pure pass (multi-index Hamming search) is tested without a database; the
SQL helpers are tested against the pytest-django test DB.
"""

from __future__ import annotations

import itertools
import random

import pytest

from saturation_engine.services import image_duplicates as dup
from saturation_engine.services.image_hashing import hamming_int, hex_to_int64, int64_to_hex


def flip(value: int, *bits: int) -> int:
    """Flip the given bit positions (0 = least significant) of a signed int64."""
    u = value & 0xFFFFFFFFFFFFFFFF
    for b in bits:
        u ^= 1 << b
    return hex_to_int64(f"{u:016x}")


BASE = hex_to_int64("c3d2e1f0a5b69788")
OTHER = hex_to_int64("1f2e3d4c5b6a7988")  # far from BASE


def row(image_id, product_id, supplier_id, phash_int, dhash=None):
    return dup.HashRow(image_id, product_id, supplier_id, phash_int, dhash)


# ───────────────────────────── pure pass ─────────────────────────────


def test_identical_phash_across_suppliers_is_a_pair():
    rows = [row(1, 100, 1, BASE), row(2, 200, 2, BASE), row(3, 300, 3, OTHER)]
    hits = dup.near_duplicate_pairs(rows, max_hamming=4)
    assert [(h.product_a, h.product_b, h.hamming) for h in hits] == [(100, 200, 0)]
    hit = hits[0]
    assert (hit.supplier_a, hit.supplier_b, hit.image_a, hit.image_b) == (1, 2, 1, 2)
    assert hit.same_supplier is False


def test_threshold_is_inclusive_and_respected():
    rows = [
        row(1, 100, 1, BASE),
        row(2, 200, 2, flip(BASE, 3, 9, 30)),  # hamming 3
        row(3, 300, 3, flip(BASE, 1, 2, 3, 4, 5)),  # hamming 5
    ]
    got = {(h.product_a, h.product_b): h.hamming for h in dup.near_duplicate_pairs(rows, max_hamming=4)}
    # 100↔300 = 5 and 200↔300 = 6 (bits 1,2,4,5,9,30): both above the cap
    assert got == {(100, 200): 3}
    assert dup.near_duplicate_pairs(rows, max_hamming=2) == []


def test_pairs_differing_in_every_segment_are_found():
    # Bits spread across the 64-bit word: a "first 16 bits" blocking would
    # miss this pair, the pigeonhole multi-index must not.
    rows = [row(1, 100, 1, BASE), row(2, 200, 2, flip(BASE, 0, 16, 32, 48))]
    hits = dup.near_duplicate_pairs(rows, max_hamming=4)
    assert [(h.product_a, h.product_b, h.hamming) for h in hits] == [(100, 200, 4)]


def test_images_of_the_same_product_are_never_paired():
    rows = [row(1, 100, 1, BASE), row(2, 100, 1, BASE)]
    assert dup.near_duplicate_pairs(rows, max_hamming=4, include_same_supplier=True) == []


def test_same_supplier_pairs_are_opt_in_and_flagged():
    rows = [row(1, 100, 1, BASE), row(2, 200, 1, BASE), row(3, 300, 2, flip(BASE, 7))]
    cross = dup.near_duplicate_pairs(rows, max_hamming=4)
    assert {(h.product_a, h.product_b) for h in cross} == {(100, 300), (200, 300)}
    assert all(not h.same_supplier for h in cross)
    both = dup.near_duplicate_pairs(rows, max_hamming=4, include_same_supplier=True)
    flagged = {(h.product_a, h.product_b): h.same_supplier for h in both}
    assert flagged == {(100, 200): True, (100, 300): False, (200, 300): False}


def test_unknown_supplier_is_neither_cross_nor_same():
    rows = [row(1, 100, None, BASE), row(2, 200, 2, BASE)]
    assert dup.near_duplicate_pairs(rows, max_hamming=4, include_same_supplier=True) == []


def test_minimal_hamming_over_all_image_pairs():
    rows = [
        row(1, 100, 1, BASE),
        row(2, 100, 1, OTHER),
        row(3, 200, 2, flip(BASE, 1, 2, 3)),  # 3 from image 1
        row(4, 200, 2, flip(OTHER, 5)),  # 1 from image 2
    ]
    (hit,) = dup.near_duplicate_pairs(rows, max_hamming=4)
    assert (hit.hamming, hit.image_a, hit.image_b, hit.n_image_pairs) == (1, 2, 4, 2)


def test_product_order_is_normalised():
    rows = [row(9, 500, 5, BASE), row(8, 400, 4, flip(BASE, 60))]
    (hit,) = dup.near_duplicate_pairs(rows, max_hamming=4)
    assert (hit.product_a, hit.product_b, hit.image_a, hit.image_b) == (400, 500, 8, 9)
    assert (hit.supplier_a, hit.supplier_b) == (4, 5)


def test_dhash_distance_is_reported_for_the_best_pair():
    rows = [row(1, 100, 1, BASE, "ffff000000000000"), row(2, 200, 2, BASE, "ffff000000000003")]
    (hit,) = dup.near_duplicate_pairs(rows, max_hamming=4)
    assert hit.dhash_hamming == 2


def test_excluded_placeholder_hashes_are_ignored():
    rows = [row(1, 100, 1, BASE), row(2, 200, 2, BASE), row(3, 300, 3, OTHER), row(4, 400, 4, OTHER)]
    hits = dup.near_duplicate_pairs(rows, max_hamming=4, exclude_phash_ints={BASE})
    assert {(h.product_a, h.product_b) for h in hits} == {(300, 400)}


def test_matches_brute_force_on_random_data():
    rng = random.Random(42)
    rows = []
    image_id = 0
    for p in range(300):
        seed = rng.getrandbits(64)
        for _ in range(rng.randint(1, 3)):
            image_id += 1
            rows.append(row(image_id, 1000 + p, rng.randint(1, 60), hex_to_int64(f"{seed:016x}")))
            seed = rng.getrandbits(64)
    # plant near duplicates
    for k in range(120):
        src = rng.choice(rows)
        bits = rng.sample(range(64), rng.randint(0, 6))
        image_id += 1
        rows.append(row(image_id, 5000 + k, rng.randint(1, 60), flip(src.phash_int, *bits)))

    for max_h in (0, 2, 4):
        got = {
            (h.product_a, h.product_b): h.hamming
            for h in dup.near_duplicate_pairs(rows, max_hamming=max_h, include_same_supplier=True)
        }
        expected: dict[tuple[int, int], int] = {}
        for a, b in itertools.combinations(rows, 2):
            if a.product_id == b.product_id:
                continue
            d = hamming_int(a.phash_int, b.phash_int)
            if d > max_h:
                continue
            key = tuple(sorted((a.product_id, b.product_id)))
            expected[key] = min(d, expected.get(key, 99))
        assert got == expected, max_h


def test_nearest_cross_supplier_hamming():
    rows = [
        row(1, 100, 1, BASE),
        row(2, 200, 1, BASE),  # same supplier as 100: ignored for 100's NN
        row(3, 300, 2, flip(BASE, 1, 2)),
        row(4, 400, 3, OTHER),
        row(5, 400, 3, flip(BASE, 1, 2, 3, 4, 5, 6)),
    ]
    nn = dup.nearest_cross_supplier_hamming(rows, block=2)
    assert nn[100] == 2 and nn[200] == 2
    assert nn[300] == 2
    assert nn[400] == 4  # image 5 vs image 3 (bits 3,4,5,6)


def test_segments_cover_64_bits():
    for m in range(0, 8):
        segs = dup._segments(m)
        assert len(segs) == m + 1
        assert sum(width for _, width in segs) == 64
        covered = set()
        for shift, width in segs:
            covered |= set(range(shift, shift + width))
        assert covered == set(range(64))


# ───────────────────────────── SQL helpers ─────────────────────────────


@pytest.fixture
def catalog(db):
    """Five suppliers, products with hashed images (and one placeholder)."""
    from saturation_engine.models import ImageHash, Product, ProductImage
    from saturation_engine.models.warehouse import Supplier

    for sid in (1, 2, 3, 4, 5):
        Supplier.objects.create(supplier_id=sid, name=f"s{sid}")

    def add(pid, sid, phash_hexes, status="OK"):
        Product.objects.create(product_id=pid, supplier_id=sid, title=f"producto {pid}")
        for pos, ph in enumerate(phash_hexes):
            img = ProductImage.objects.create(
                product_id=pid, url=f"https://cdn.test/p/{pid}/{pos}.jpg", position=pos, is_main=pos == 0
            )
            ImageHash.objects.create(
                image=img,
                product_id=pid,
                phash=ph if status == "OK" else None,
                dhash=ph if status == "OK" else None,
                ahash=ph if status == "OK" else None,
                phash_int=hex_to_int64(ph) if status == "OK" else None,
                status=status,
            )

    base = int64_to_hex(BASE)
    add(100, 1, [base, "0000ffff0000ffff"])
    add(200, 2, [base])  # exact cross-supplier twin of 100
    add(300, 1, [base])  # same supplier as 100
    add(400, 3, [int64_to_hex(flip(BASE, 0, 16, 32))])  # hamming 3
    add(500, 4, [int64_to_hex(OTHER)])
    add(600, 5, ["aaaaaaaaaaaaaaaa"], status="DOWNLOAD_ERROR")
    # placeholder: same picture in 4 products (threshold in tests = 3)
    for i, sid in enumerate((1, 2, 3, 4)):
        add(900 + i, sid, ["8000000000000000"])
    return base


@pytest.mark.django_db
def test_load_hash_rows_only_ok(catalog):
    rows = dup.load_hash_rows()
    assert len(rows) == 10  # 11 images, one DOWNLOAD_ERROR
    assert {r.product_id for r in rows} >= {100, 200, 300, 400, 500}
    assert 600 not in {r.product_id for r in rows}


@pytest.mark.django_db
def test_find_placeholder_hashes(catalog):
    ph = dup.find_placeholder_hashes(max_products=3)
    assert [(p.phash, p.n_products, p.n_suppliers) for p in ph] == [("8000000000000000", 4, 4)]
    assert dup.find_placeholder_hashes(max_products=4) == []


@pytest.mark.django_db
def test_exact_phash_pairs_sql(catalog):
    hits = dup.exact_phash_pairs(max_products_per_hash=3)
    assert {(h.product_a, h.product_b) for h in hits} == {(100, 200), (200, 300)}
    assert all(h.hamming == 0 and not h.same_supplier for h in hits)
    both = dup.exact_phash_pairs(max_products_per_hash=3, include_same_supplier=True)
    assert {(h.product_a, h.product_b): h.same_supplier for h in both} == {
        (100, 200): False,
        (100, 300): True,
        (200, 300): False,
    }


@pytest.mark.django_db
def test_exact_sql_agrees_with_python_pass(catalog):
    placeholders = {hex_to_int64(p.phash) for p in dup.find_placeholder_hashes(max_products=3)}
    py_hits = dup.near_duplicate_pairs(
        dup.load_hash_rows(), max_hamming=0, exclude_phash_ints=placeholders, include_same_supplier=True
    )
    sql_hits = dup.exact_phash_pairs(max_products_per_hash=3, include_same_supplier=True)
    assert {(h.product_a, h.product_b, h.image_a, h.image_b) for h in py_hits} == {
        (h.product_a, h.product_b, h.image_a, h.image_b) for h in sql_hits
    }


@pytest.mark.django_db
def test_find_cross_supplier_duplicates(catalog):
    hits = dup.find_cross_supplier_duplicates(max_hamming=4, placeholder_max_products=3)
    got = {(h.product_a, h.product_b): h.hamming for h in hits}
    assert got == {(100, 200): 0, (200, 300): 0, (100, 400): 3, (200, 400): 3, (300, 400): 3}
    assert hits[0].hamming == 0  # sorted by distance
    exact_only = dup.find_cross_supplier_duplicates(max_hamming=0, placeholder_max_products=3)
    assert {(h.product_a, h.product_b) for h in exact_only} == {(100, 200), (200, 300)}
    with_same = dup.find_cross_supplier_duplicates(
        max_hamming=4, placeholder_max_products=3, include_same_supplier=True
    )
    assert any(h.same_supplier and (h.product_a, h.product_b) == (100, 300) for h in with_same)
    # without placeholder filtering the generic picture floods the output
    flooded = dup.find_cross_supplier_duplicates(max_hamming=0, placeholder_max_products=None)
    assert len(flooded) == 2 + 6


@pytest.mark.django_db
def test_image_duplicates_report_command(catalog, tmp_path):
    import json

    from django.core.management import call_command

    js, csv_path = tmp_path / "r.json", tmp_path / "pairs.csv"
    call_command(
        "image_duplicates_report",
        "--placeholder-max-products", "3",
        "--examples", "3",
        "--json", str(js),
        "--pairs-csv", str(csv_path),
        stdout=__import__("io").StringIO(),
    )
    rep = json.loads(js.read_text(encoding="utf-8"))
    assert rep["pairs"]["cross_supplier_pairs_le_max"] == 5
    assert rep["pairs"]["cross_supplier_pairs_exact"] == 2
    assert rep["pairs"]["same_supplier_pairs_exact"] == 1
    assert rep["pairs"]["products_in_cross_pair"] == 4
    assert [p["phash"] for p in rep["placeholders"]] == ["8000000000000000"]
    assert len(rep["examples"]) == 3
    assert rep["free_positive"]["pairs"] >= 2 and "generic_images" in rep
    assert rep["nearest_neighbour"]["cross"]["0"] >= 3
    assert len(csv_path.read_text(encoding="utf-8").strip().splitlines()) == 1 + 6


def test_ahash_imbalance_flags_flat_background_pairs():
    assert dup.ahash_imbalance("ffffffff00000000") == 0
    assert dup.ahash_imbalance("ffffffffffffff00") == 24
    assert dup.ahash_imbalance(None) is None
    rows = [
        dup.HashRow(1, 100, 1, BASE, None, "fffffffffffff000"),  # 52 ones → flat
        dup.HashRow(2, 200, 2, BASE, None, "ffffffff00000000"),
        dup.HashRow(3, 300, 3, OTHER, None, "ffffffff0000000f"),
        dup.HashRow(4, 400, 4, OTHER, None, "fffffff00000000f"),
    ]
    hits = {(h.product_a, h.product_b): h for h in dup.near_duplicate_pairs(rows, max_hamming=0)}
    assert hits[(100, 200)].ahash_imbalance == 20 and hits[(100, 200)].low_information
    assert hits[(300, 400)].ahash_imbalance == 4 and not hits[(300, 400)].low_information


# ───────────────────────────── generic images ─────────────────────────────


def test_title_tokens_and_coherence():
    assert dup.title_tokens("Almohada Ortopédica de Aloe") == {"almohada", "ortopedica", "aloe"}
    assert dup.title_coherence(["Audifonos F9", "AUDÍFONOS f9 bluetooth", "audifonos inalambricos"]) == 1.0
    assert dup.title_coherence(["Diversi Store RN", "Edusaludshop", "CamSo X4"]) == 0.0
    assert dup.title_coherence(["solo uno"]) == 1.0


def test_generic_images_need_many_products_and_incoherent_titles():
    banner = hex_to_int64("d3700a4c2d9d96fa")
    viral = hex_to_int64("c3d2e1f0a5b69788")
    rows, titles = [], {}
    # a "PRODUCTO PRIVADO" banner on 7 unrelated products (2 suppliers)
    for k, name in enumerate(["Diversi Store", "Edusalud", "CamSo X4", "Shopi go", "Matelus", "SBK", "Alma"]):
        rows.append(dup.HashRow(100 + k, 1000 + k, 1 + k % 2, flip(banner, k % 2), None, None))
        titles[1000 + k] = name
    # a viral item: same photo, 7 suppliers, coherent titles → kept
    for k in range(7):
        rows.append(dup.HashRow(200 + k, 2000 + k, 10 + k, viral, None, None))
        titles[2000 + k] = f"Audifonos F9 bluetooth v{k}"
    # small unrelated family (2 products) → kept regardless of titles
    rows += [dup.HashRow(300, 3000, 20, OTHER), dup.HashRow(301, 3001, 21, OTHER)]
    titles.update({3000: "Lampara", 3001: "Zapato"})

    generic = dup.find_generic_images(rows, titles, max_hamming=4, min_products=6)
    assert set(generic) == set(range(100, 107))
    g = generic[100]
    assert (g.n_products, g.n_suppliers, g.title_coherence) == (7, 2, 0.0)


@pytest.mark.django_db
def test_exclusions_and_free_positive_pairs(catalog):
    from saturation_engine.models import ImageHash

    # make product 400's photo a flat-background picture
    ImageHash.objects.filter(product_id=400).update(ahash="fffffffffffff000")
    kept = dup.find_cross_supplier_duplicates(max_hamming=4, placeholder_max_products=3)
    assert (100, 400) in {(h.product_a, h.product_b) for h in kept}
    flat_out = dup.find_cross_supplier_duplicates(
        max_hamming=4, placeholder_max_products=3, exclude_low_information=True
    )
    assert {(h.product_a, h.product_b) for h in flat_out} == {(100, 200), (200, 300)}
    free = dup.free_positive_pairs(max_hamming=4, placeholder_max_products=3)
    assert {(h.product_a, h.product_b) for h in free} == {(100, 200), (200, 300)}
