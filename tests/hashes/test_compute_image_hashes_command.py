"""compute_image_hashes management command (network mocked, test DB)."""

from __future__ import annotations

import io

import pytest
from django.core.management import call_command

from saturation_engine.services import image_hashing as ih
from saturation_engine.services.image_hashing import FetchResult

CDN = "https://cdn.test/"


@pytest.fixture
def fake_cdn(monkeypatch, make_image, to_bytes):
    """Replace the network: URL → bytes / HTTP status; records every fetch."""
    bodies = {
        CDN + "p/1/a.jpg": to_bytes(make_image(1), "JPEG", quality=90),
        CDN + "p/1/b%20%282%29.png": to_bytes(make_image(2), "PNG"),  # key with space + parens
        CDN + "p/2/a.jpg": to_bytes(make_image(1), "JPEG", quality=90),  # same photo as p/1/a
        CDN + "p/3/html.jpg": b"<html>AccessDenied</html>",
    }
    calls: list[str] = []

    async def fake_fetch(self, key, url):
        calls.append(url)
        if url in bodies:
            return FetchResult(key, url, bodies[url], status=200, attempts=1)
        return FetchResult(key, url, None, status=403, error="http_403", attempts=1)

    monkeypatch.setattr(ih.ImageFetcher, "fetch", fake_fetch)
    monkeypatch.setenv("IMAGE_CDN_BASE", CDN)
    return calls


@pytest.fixture
def images(db):
    from saturation_engine.models import Product, ProductImage
    from saturation_engine.models.warehouse import Supplier

    Supplier.objects.create(supplier_id=1)
    Supplier.objects.create(supplier_id=2)
    Supplier.objects.create(supplier_id=3)
    Product.objects.create(product_id=1, supplier_id=1, title="uno")
    Product.objects.create(product_id=2, supplier_id=2, title="dos")
    Product.objects.create(product_id=3, supplier_id=3, title="tres")
    mk = ProductImage.objects.create
    return {
        "1a": mk(product_id=1, url=CDN + "p/1/a.jpg", position=0, is_main=True).id,
        "1b": mk(product_id=1, url="p/1/b (2).png", position=1, is_main=False).id,  # relative
        "2a": mk(product_id=2, url=CDN + "p/2/a.jpg", position=0, is_main=True).id,
        "2dup": mk(product_id=2, url=CDN + "p/1/a.jpg", position=1, is_main=False).id,  # reused URL
        "3html": mk(product_id=3, url=CDN + "p/3/html.jpg", position=0, is_main=True).id,
        "3gone": mk(product_id=3, url=CDN + "p/3/gone.jpg", position=1, is_main=False).id,
        "3empty": mk(product_id=3, url="  ", position=2, is_main=False).id,
    }


def run(*args) -> str:
    out = io.StringIO()
    call_command("compute_image_hashes", *args, "--max-rps", "0", stdout=out)
    return out.getvalue()


@pytest.mark.django_db
def test_hashes_every_image_and_records_errors(fake_cdn, images):
    from saturation_engine.models import ImageHash

    out = run("--concurrency", "2")
    rows = {h.image_id: h for h in ImageHash.objects.all()}
    assert set(rows) == set(images.values())

    ok = rows[images["1a"]]
    assert ok.status == "OK" and len(ok.phash) == 16 and ok.product_id == 1
    assert ok.phash_int == ih.hex_to_int64(ok.phash)
    assert ok.width == 400 and ok.bytes > 0
    assert rows[images["1b"]].status == "OK"  # relative + encoded key resolved
    # same photo re-uploaded under another product → identical pHash
    assert rows[images["2a"]].phash == ok.phash
    assert rows[images["2dup"]].phash == ok.phash
    assert rows[images["3html"]].status == "DECODE_ERROR"
    assert rows[images["3gone"]].status == "DOWNLOAD_ERROR"
    assert rows[images["3gone"]].error == "http_403"
    assert rows[images["3empty"]].status == "DOWNLOAD_ERROR"
    assert rows[images["3empty"]].error == "no_url"
    # a URL shared by two rows is downloaded once
    assert fake_cdn.count(CDN + "p/1/a.jpg") == 1
    assert "ok=4" in out


@pytest.mark.django_db
def test_only_missing_is_idempotent_and_retry_errors_refetches(fake_cdn, images):
    from saturation_engine.models import ImageHash

    run()
    first = fake_cdn.copy()
    fake_cdn.clear()
    run("--only-missing")
    assert fake_cdn == []  # nothing left to do
    run("--retry-errors")
    assert sorted(fake_cdn) == sorted([CDN + "p/3/html.jpg", CDN + "p/3/gone.jpg"])
    fake_cdn.clear()
    run()  # full re-run updates in place
    assert ImageHash.objects.count() == len(images)
    assert len(fake_cdn) == len(first)


@pytest.mark.django_db
def test_main_only_and_limit(fake_cdn, images):
    from saturation_engine.models import ImageHash

    run("--main-only")
    assert set(ImageHash.objects.values_list("image_id", flat=True)) == {
        images["1a"], images["2a"], images["3html"]
    }
    ImageHash.objects.all().delete()
    run("--limit", "2")
    assert ImageHash.objects.count() == 2


@pytest.mark.django_db
def test_placeholder_cdn_rows_are_fetched_from_image_cdn_base(fake_cdn, images):
    """H-216: rows stored with the loader's placeholder domain download from IMAGE_CDN_BASE."""
    from saturation_engine.models import ImageHash, Product, ProductImage
    from saturation_engine.models.warehouse import Supplier

    Supplier.objects.create(supplier_id=4)
    Product.objects.create(product_id=4, supplier_id=4, title="cuatro")
    ph = ProductImage.objects.create(
        product_id=4, url="https://cdn.example.com/p/1/a.jpg", position=0, is_main=True
    ).id
    out = run()
    assert ImageHash.objects.get(image_id=ph).status == "OK"
    assert ImageHash.objects.get(image_id=ph).phash == ImageHash.objects.get(image_id=images["1a"]).phash
    assert not any("cdn.example.com" in u for u in fake_cdn)
    # same file as 1a once the base is fixed → still one download
    assert fake_cdn.count(CDN + "p/1/a.jpg") == 1
    assert "1 con el dominio de relleno" in out
