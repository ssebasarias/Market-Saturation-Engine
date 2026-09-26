"""Fotos marcador (D-331, D-332): detección de la foto principal marcador (la de H-150/H-152 más nombres de archivo y
pHash conocidos), su uso en bands-v3 (``Catalog.placeholder_image``) y en la compuerta ``sin_foto`` de ranking-v2m."""

from __future__ import annotations

import dataclasses

import numpy as np
import pytest

from saturation_engine.models import ImageHash, ProductImage, WinnerV2
from saturation_engine.services import image_duplicates as dup
from saturation_engine.services.clustering_v2 import data
from saturation_engine.services.winners_v2 import ranking as rk

from .test_winners_v2_ranking import BUILD, _product, _score, build, listing  # noqa: F401  (fixture)

CDN = "https://d39ru7awumhhs2.cloudfront.net/colombia/products"


# =============================================================================
# file names
# =============================================================================
def test_placeholder_filename_words():
    assert dup.placeholder_filename(f"{CDN}/1914424/1756841433Dise%C3%B1o%20sin%20t%C3%ADtulo%20(18).png") == (
        "diseno sin titulo 18 png")
    assert dup.placeholder_filename("https://cdn.example.com/x/1759852000Imagen-no-disponible.png?v=3") == (
        "imagen no disponible png")
    assert dup.placeholder_filename(None) == "" and dup.placeholder_filename("") == ""


@pytest.mark.parametrize("url", [
    f"{CDN}/8/1749822803PRIVADO.png", f"{CDN}/1817367/1759852000Imagen-no-disponible.png",
    f"{CDN}/2093755/1772027632no disponible.png", f"{CDN}/567825/1702941612Shopify-Logo.png",
    f"{CDN}/2086759/1771357477Shopify.png", f"{CDN}/1/1700000000img privado (2).jpeg",
    f"{CDN}/1/1700000000producto privado.webp", f"{CDN}/1/1700000000privado%20%281%29.png",
    f"{CDN}/1/1700000000objetos_bim_-_bimetica_-_senal_privado_en_formato_revit_y_ifc.jpg",
    f"{CDN}/1/1700000000LOGO (2).png", f"{CDN}/1/1700000000logolg2025.png", f"{CDN}/1/1700000000logo copia copia.jpg",
    f"{CDN}/1/1700000000sin_imagen.png", "colombia/products/9/placeholder.jpg",
])
def test_is_placeholder_filename_positive(url):
    assert dup.is_placeholder_filename(url), url


@pytest.mark.parametrize("url", [
    f"{CDN}/260977/17018990521701899052sirena.jpg", f"{CDN}/1/1700000000catálogo veluros.jpg",
    f"{CDN}/1/1700000000varios colores disponibles (3).jpg", f"{CDN}/1/1700000000mayoristas de men catalogo (20).jpg",
    f"{CDN}/375737/1714431136ORGANIZADOR DC-16253 CON LOGO CON BROCHAS.jpg", f"{CDN}/1/1700000000gorra sin logo.jpg",
    f"{CDN}/1/1700000000profanalogo1.jpg", f"{CDN}/1/1700000000odontologo juego 6.jpg",
    # weak names with other words: a placeholder only if the picture is reused (classify_main_images)
    f"{CDN}/1/1700000000logo bodega de belleza.jpg", f"{CDN}/2090677/1771625483product_2048_shopify.png",
    f"{CDN}/2106530/1773413587Copia de Copia de Copia de Black & Blue Minimalist Modern Initial Font Logo (3).png",
    "https://privado.example.com/logo/foto-producto.jpg",  # only the file name counts, not the host or the folders
    None, "",
])
def test_is_placeholder_filename_negative(url):
    assert not dup.is_placeholder_filename(url), url


def test_filename_kind():
    assert dup.filename_kind(f"{CDN}/1/1749822803PRIVADO.png") == dup.NAME_STRONG
    assert dup.filename_kind(f"{CDN}/1/1700000000img privado (2).jpeg") == dup.NAME_STRONG
    assert dup.filename_kind(f"{CDN}/1/1702941612Shopify-Logo.png") == dup.NAME_WEAK_ONLY
    assert dup.filename_kind(f"{CDN}/1/1700000000logo alma verde.jpg") == dup.NAME_WEAK
    assert dup.filename_kind(f"{CDN}/1/1700000000sirena.jpg") is None and dup.filename_kind(None) is None


# =============================================================================
# classify_main_images (pure)
# =============================================================================
def test_classify_main_images_reasons():
    banner = "d3700a4c2d9d96fa"
    mains = [
        (1, f"{CDN}/1/1PRIVADO.png", None, None, None),
        (2, None, "x/a.png", "0123456789abcdef", 900),
        (3, None, "x/b.png", "bb06c1ec1c1b4df1", 71811),  # PRODUCTO PRIVADO · Mercado Corato
        (4, None, "x/c.png", banner, 89559),
        (10, None, "x/d.jpg", "ffff0000ffff0000", 50000),
        (11, None, "x/e.jpg", None, None),
        (12, None, "x/f.jpg", "1111222233334444", 40000),
    ]
    shared = {
        banner: {4: "Diversi Store RN", 5: "Nb clic y compra", 6: "AW UPC", 7: "Priv Naturvital", 8: "Cielo x 3",
                 9: "Matelus"},
        "ffff0000ffff0000": {10 + i: f"Fuente de agua mascotas {i}" for i in range(6)},  # a viral item: coherent
        "1111222233334444": {12: "Reloj", 13: "Gorra", 14: "Bolso"},  # too few products
    }
    assert dup.classify_main_images(mains, shared) == {
        1: dup.PH_URL, 2: dup.PH_SMALL, 3: dup.PH_KNOWN_HASH, 4: dup.PH_SHARED}
    # bands-v3 / ranking-v2m: no small-file rule (a thumbnail under 3 KB is usually a real photo, H-361)
    assert dup.classify_main_images(mains, shared, small_files=False) == {
        1: dup.PH_URL, 3: dup.PH_KNOWN_HASH, 4: dup.PH_SHARED}
    # a flat picture (blank frame) is a placeholder whatever its size
    flat = [(20, None, "x/g.png", "8000000000000000", 50000), (21, None, "x/h.png", "fffffffffffffeff", 700),
            (22, None, "x/i.png", "8080808080800000", 165)]
    assert dup.classify_main_images(flat, {}, small_files=False) == {20: dup.PH_FLAT, 21: dup.PH_FLAT, 22: dup.PH_FLAT}


def test_is_flat_phash():
    assert dup.is_flat_phash("8000000000000000") and dup.is_flat_phash("0000000000000000")
    assert dup.is_flat_phash("ffffffffffffffff") and not dup.is_flat_phash("0123456789abcdef")
    assert not dup.is_flat_phash(None) and not dup.is_flat_phash("zz")


def test_weak_file_name_needs_a_reused_picture():
    mains = [(1, None, f"{CDN}/1/1700000000logo alma verde.jpg", "1234567890abcdef", 90000),
             (2, None, f"{CDN}/2/1700000001logo alma verde.jpg", "fedcba0987654321", 90000),
             (3, None, f"{CDN}/3/1700000002Copia de Black Blue Minimalist Font Logo.png", "0f0f0f0f0f0f0f0f", 90000)]
    counts = {"1234567890abcdef": 3, "fedcba0987654321": 1, "0f0f0f0f0f0f0f0f": 1}
    # the shop logo is the main photo of 3 listings; the others are one product photo each
    assert dup.classify_main_images(mains, {}, hash_products=counts) == {1: dup.PH_LOGO_SHARED}
    assert dup.classify_main_images(mains, {}) == {}


def test_classify_main_images_samples_a_huge_family():
    hub = "aaaaaaaaaaaaaaaa"
    shared = {hub: {i: f"producto{i} unico{i}" for i in range(5000)}}  # 12.5 M title pairs if not sampled
    assert dup.classify_main_images([(1, None, "x.jpg", hub, 50000)], shared) == {1: dup.PH_SHARED}


def test_attach_placeholder_images_to_the_catalog():
    cat = data.Catalog.from_records([{"product_id": p, "supplier_id": 1, "title": "t"} for p in (5, 7, 9)])
    assert cat.placeholder_image is None
    info = data.attach_placeholder_images(cat, {7: dup.PH_URL, 9: dup.PH_SHARED, 123: dup.PH_URL})
    assert cat.placeholder_image.tolist() == [False, True, True]
    assert info == {"placeholder_images": 2, "by_reason": {dup.PH_SHARED: 1, dup.PH_URL: 2}}
    cat2 = data.Catalog.from_records([{"product_id": 1, "placeholder_image": True}, {"product_id": 2}])
    assert cat2.placeholder_image.tolist() == [True, False]


# =============================================================================
# database: placeholder_main_images
# =============================================================================
@pytest.mark.django_db
def test_placeholder_main_images_from_the_database(build):  # noqa: F811
    _product(201, 2, "Gafas Corato", 20000, 40000)
    _product(202, 3, "Estante espacio Verde", 70000, 90000)
    _product(203, 4, "Aspiradora piojos", 26000, 60000)
    img = ProductImage.objects.create(product_id=201, url="colombia/products/201/x.jpeg", position=0, is_main=True)
    ImageHash.objects.create(image=img, product_id=201, phash="bac7c1cc3c1acf30", bytes=45317)
    img = ProductImage.objects.create(product_id=202, url="colombia/products/202/1702941612Shopify-Logo.png",
                                      position=0, is_main=True)
    ImageHash.objects.create(image=img, product_id=202, phash="ef93946473928e61", bytes=33140)
    img = ProductImage.objects.create(product_id=203, url="colombia/products/203/aspiradora.webp", position=0,
                                      is_main=True)
    ImageHash.objects.create(image=img, product_id=203, phash="8f95c8e0b50ef0f2", bytes=72054)
    # a shop logo with an informative file name, main photo of two listings (reused) and of one (not)
    for pid, ph in ((204, "1234567890abcdef"), (205, "1234567890abcdef"), (206, "0f0f0f0f0f0f0f0f")):
        _product(pid, 5, f"Producto {pid}", 30000, 60000)
        img = ProductImage.objects.create(product_id=pid, url=f"colombia/products/{pid}/1700000000logo alma verde.jpg",
                                          position=0, is_main=True)
        ImageHash.objects.create(image=img, product_id=pid, phash=ph, bytes=90000)
    found = dup.placeholder_main_images([201, 202, 203, 101, 999, 204, 205, 206])
    assert found == {201: dup.PH_KNOWN_HASH, 202: dup.PH_URL, 204: dup.PH_LOGO_SHARED, 205: dup.PH_LOGO_SHARED}
    assert dup.generic_main_image_products([201, 202, 203]) == {201, 202}
    # H-365: the main URL of 201 appears again in its gallery with another pHash -> its hash is stale, not trusted
    img = ProductImage.objects.create(product_id=201, url="colombia/products/201/x.jpeg", position=1, is_main=False)
    ImageHash.objects.create(image=img, product_id=201, phash="0123456789abcdef", bytes=45000)
    assert 201 not in dup.placeholder_main_images([201])
    assert dup.placeholder_main_images([]) == {}


# =============================================================================
# ranking-v2m: sin_foto sees placeholder main photos
# =============================================================================
V2 = rk.get_ranking(rk.RANKING_V2)
V2M = rk.get_ranking(rk.RANKING_V2M)


def _feats(listings, cfg):
    f = rk.ValueFeatures(cluster_id=1, canonical_title="reloj cronografo acero hombre",
                         representative_product_id=listings[0].product_id, listings=listings,
                         representative_kind="PRODUCT")
    return f.finalize(cfg)


def test_ranking_v2m_config():
    assert V2M["version"] == "ranking-v2m" and V2M["gate"]["exclude_placeholder_photo"] is True
    assert V2["gate"]["exclude_placeholder_photo"] is False
    diff = {k for k in V2["gate"] if V2["gate"][k] != V2M["gate"][k]}
    assert diff == {"exclude_placeholder_photo"} and V2["order"] == V2M["order"]
    assert len(rk.RANKING_V2M) <= 16  # winners_v2.ranking_version is varchar(16)


def test_gate_placeholder_photo_only_in_ranking_v2m():
    marker = dataclasses.replace(listing(1), photo_placeholder=True)
    f2, f2m = _feats([marker], V2), _feats([marker], V2M)
    assert f2.photo_status == rk.PHOTO_OK and rk.value_gate(f2, V2) == []
    assert f2m.photo_status == rk.PHOTO_PLACEHOLDER and rk.value_gate(f2m, V2M) == [rk.REASON_PHOTO]
    assert rk.gate_values(f2m)["photo_placeholders"] == 1 and rk.gate_values(f2)["photo_placeholders"] == 1


def test_gate_placeholder_listing_with_a_good_sibling_passes():
    marker = dataclasses.replace(listing(1, url="https://x/1PRIVADO.png"), photo_placeholder=True)
    good = listing(2, url="https://x/2/reloj.jpg", supplier=2)
    f = _feats([marker, good], V2M)
    assert f.photo_status == rk.PHOTO_OK and f.image_url == "https://x/2/reloj.jpg"
    assert rk.value_gate(f, V2M) == [] and f.n_photo_placeholders == 1


@pytest.mark.django_db
def test_command_ranking_v2m_excludes_a_placeholder_main_photo(build):  # noqa: F811
    from saturation_engine.models import Product

    Product.objects.filter(product_id=101).update(url_image_s3="colombia/products/101/1749822803PRIVADO.png")
    a = build["A"].cluster_id
    fs2 = rk.load_value_features(BUILD, [a], V2)
    fs2m = rk.load_value_features(BUILD, [a], V2M)
    assert fs2[a].photo_status == rk.PHOTO_UNCHECKED and fs2[a].n_photo_placeholders == 0
    assert fs2m[a].photo_status == rk.PHOTO_PLACEHOLDER and fs2m[a].n_photo_placeholders == 1
    _score(ranking="ranking-v2m")
    w = WinnerV2.objects.get(build_version=BUILD, cluster_id=a)
    assert w.ranking_version == "ranking-v2m" and w.is_deliverable is False
    assert w.ranking_breakdown["gate"]["failed"] == [rk.REASON_PHOTO]
    assert w.ranking_breakdown["gate"]["values"]["photo_placeholders"] == 1
    _score(ranking="ranking-v2")
    w = WinnerV2.objects.get(build_version=BUILD, cluster_id=a)
    assert w.ranking_version == "ranking-v2" and w.is_deliverable is True
    assert np.isfinite(w.winner_score_v2)
