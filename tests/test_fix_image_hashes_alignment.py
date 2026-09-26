"""``scripts/fix_image_hashes_alignment.py`` (H-365 / H-380): hashes que quedaron de otra foto tras un upsert del loader.

Fixture (como el lienzo 846397 de ``mse_dev``): la galería pasó de 3 fotos [tabla de medidas, caja, paisaje] a 1
[paisaje]; el loader reescribió la URL de la posición 0 (conserva el hash de la tabla) y dejó huérfanas las
posiciones 1 y 2 (la 2 con la misma URL del paisaje y su hash correcto). Un segundo producto con la galería acortada
sin URL repetida solo entra con ``--scope gallery``; un tercero, sano, nunca. La descarga es falsa: pHash por URL.
"""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

from saturation_engine.models import ImageHash, Product, ProductImage
from saturation_engine.services import image_hashing as ih

ROOT = Path(__file__).resolve().parents[1]
CDN = "https://d39ru7awumhhs2.cloudfront.net/"
TRUE_HASH = {"paisaje.png": "f73b98c4a066cc93", "tabla.png": "f523cad68a68996a", "caja.png": "beddc6709c461331",
             "nueva.png": "0f0f0f0f0f0f0f0f", "vieja.png": "abababababababab", "sana.png": "1234123412341234",
             "rota.png": None}


@pytest.fixture(scope="module")
def fix():
    name = "fix_image_hashes_alignment"
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def fake_fetch(items, **kwargs):
    out = []
    for key, urls in items:
        name = key.rsplit("/", 1)[-1]
        ph = TRUE_HASH.get(name)
        if ph is None:
            out.append(ih.HashOutcome(key, key, ih.STATUS_DOWNLOAD_ERROR, error="http_404"))
        else:
            out.append(ih.HashOutcome(key, key, ih.STATUS_OK, bytes=100, hashes=ih.HashResult(
                phash=ph, dhash=ph, ahash=ph, phash_int=int(ph, 16) - (1 << 64 if int(ph, 16) >> 63 else 0),
                width=10, height=10, bytes=100)))
    return out


def _product(pid, gallery):
    return Product.objects.create(product_id=pid, supplier_id=None, title=f"p{pid}", is_active=True,
                                  raw_data={"gallery": [{"urlS3": f"colombia/products/{pid}/{g}"} for g in gallery]})


def _img(pid, pos, name, phash, main=False):
    img = ProductImage.objects.create(product_id=pid, position=pos, is_main=main or pos == 0,
                                      url=f"{CDN}colombia/products/{pid}/{name}")
    if phash:
        ImageHash.objects.create(image=img, product_id=pid, phash=phash, status="OK")
    return img


@pytest.fixture
def world(db, settings):
    settings.IMAGE_CDN_BASE = CDN
    _product(1, ["paisaje.png"])  # gallery shrank 3 -> 1
    _img(1, 0, "paisaje.png", TRUE_HASH["tabla.png"])  # stale: the size chart's hash under the new URL
    _img(1, 1, "caja.png", TRUE_HASH["caja.png"])  # orphan
    _img(1, 2, "paisaje.png", TRUE_HASH["paisaje.png"], main=True)  # orphan, right hash
    _product(2, ["nueva.png"])  # gallery replaced and shrank, no repeated URL
    _img(2, 0, "nueva.png", TRUE_HASH["vieja.png"])  # stale, only visible with --scope gallery
    _img(2, 1, "vieja.png", TRUE_HASH["vieja.png"])  # orphan
    _product(3, ["sana.png"])
    _img(3, 0, "sana.png", TRUE_HASH["sana.png"])
    _product(4, ["rota.png"])  # a repeated URL whose download fails: nothing is overwritten
    _img(4, 0, "rota.png", "1111111111111111")
    _img(4, 1, "rota.png", "2222222222222222")


def _hash(pid, pos):
    return ImageHash.objects.get(image__product_id=pid, image__position=pos).phash


def test_select_affected_by_scope(fix, world):
    dup = fix.select_affected("dup")
    assert [(r.product_id, r.position, r.why) for r in dup] == [(1, 0, "dup"), (1, 2, "dup"), (4, 0, "dup"),
                                                                 (4, 1, "dup")]
    gal = fix.select_affected("gallery")
    assert [(r.product_id, r.position, r.why) for r in gal] == [(1, 0, "dup"), (1, 2, "dup"), (2, 0, "gallery"),
                                                                 (4, 0, "dup"), (4, 1, "dup")]


def test_take_products_never_splits_a_product(fix):
    R = fix.Row
    rows = [R(1, 10, 0, "a", None, "dup"), R(2, 10, 1, "a", None, "dup"), R(3, 11, 0, "b", None, "dup"),
            R(4, 12, 0, "c", None, "dup"), R(5, 12, 1, "c", None, "dup")]
    assert [r.image_id for r in fix.take_products(rows, 3)] == [1, 2, 3]
    assert [r.image_id for r in fix.take_products(rows, 1)] == [1, 2]  # the first product even if it is larger
    assert len(fix.take_products(rows, None)) == 5


def test_dry_run_writes_nothing(fix, world):
    before = list(ImageHash.objects.order_by("image_id").values_list("phash", flat=True))
    assert fix.main(["--dry-run"], fetch=fake_fetch) == 0
    assert fix.main(["--dry-run", "--limit", "10"], fetch=fake_fetch) == 0
    assert list(ImageHash.objects.order_by("image_id").values_list("phash", flat=True)) == before


def test_apply_corrects_the_stale_rows_only(fix, world, tmp_path):
    out = tmp_path / "fix.json"
    assert fix.main(["--apply", "--json-out", str(out)], fetch=fake_fetch) == 0
    assert _hash(1, 0) == TRUE_HASH["paisaje.png"] and _hash(1, 2) == TRUE_HASH["paisaje.png"]
    assert _hash(1, 1) == TRUE_HASH["caja.png"]  # orphan rows are not touched (not affected)
    assert _hash(2, 0) == TRUE_HASH["vieja.png"]  # scope dup: product 2 is out
    assert (_hash(4, 0), _hash(4, 1)) == ("1111111111111111", "2222222222222222")  # failed download: kept
    import json

    s = json.loads(out.read_text(encoding="utf-8"))
    assert s["processed"]["corregidas"] == 1 and s["processed"]["sin_cambio"] == 1
    assert s["processed"]["error_descarga"] == 2 and s["processed"]["written"] == 1
    assert s["processed"]["corrected_main_position"] == 1
    # idempotent: product 1 is aligned now
    assert [r.product_id for r in fix.select_affected("dup")] == [4, 4]
    # --scope gallery also fixes product 2
    fix.main(["--apply", "--scope", "gallery"], fetch=fake_fetch)
    assert _hash(2, 0) == TRUE_HASH["nueva.png"] and _hash(2, 1) == TRUE_HASH["vieja.png"]
    assert _hash(3, 0) == TRUE_HASH["sana.png"]


def test_apply_with_limit_takes_whole_products(fix, world):
    fix.main(["--apply", "--limit", "1"], fetch=fake_fetch)  # product 1 (2 rows) enters whole, product 4 does not
    assert _hash(1, 0) == TRUE_HASH["paisaje.png"]
