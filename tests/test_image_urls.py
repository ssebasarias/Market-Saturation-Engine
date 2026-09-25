"""H-216 / D-184: una sola regla para leer ``product_images.url`` y ``products.url_image_s3``.

* ``image_urls.resolve_image_url``: relleno ``cdn.example.com`` → base, rutas relativas → base, otros dominios
  intactos, codificación sin tocar (H-220); ``image_url_candidates`` para descargar.
* El loader toma la base de ``IMAGE_CDN_BASE`` y avisa si cae en el relleno (unitario, sin BD).
* El descargador del vectorizador prueba las formas de la URL en orden (sin red).
"""

from __future__ import annotations

import asyncio
import io
import logging
from datetime import datetime

import pytest
from PIL import Image

from saturation_engine.services import image_urls as iu

BASE = "https://img.test/"
PLACEHOLDER = "https://cdn.example.com/"


@pytest.fixture
def cdn_env(monkeypatch):
    monkeypatch.setenv("IMAGE_CDN_BASE", BASE)
    return BASE


# ─────────────────────────── resolve_image_url ───────────────────────────


def test_placeholder_prefix_is_replaced_by_the_configured_base(cdn_env):
    key = "colombia/products/2223787/e2f843b1-4874-401d-83cc-31f1aaa2e0e2.jpeg"
    assert iu.resolve_image_url(PLACEHOLDER + key) == BASE + key
    assert iu.resolve_image_url("http://cdn.example.com/" + key) == BASE + key
    assert iu.resolve_image_url("  HTTPS://CDN.EXAMPLE.COM/" + key + " ") == BASE + key
    assert iu.resolve_image_url("//cdn.example.com/" + key) == BASE + key
    assert iu.is_placeholder_url(PLACEHOLDER + key) and not iu.is_placeholder_url(BASE + key)


def test_relative_paths_get_the_base(cdn_env):
    assert iu.resolve_image_url("colombia/products/1/a.webp") == BASE + "colombia/products/1/a.webp"
    assert iu.resolve_image_url("/colombia/products/1/a.webp") == BASE + "colombia/products/1/a.webp"
    # a base without the trailing slash is normalized
    assert iu.resolve_image_url("p/1.jpg", cdn_base="https://img.test") == BASE + "p/1.jpg"


def test_other_absolute_urls_are_left_intact(cdn_env):
    real = "https://d39ru7awumhhs2.cloudfront.net/colombia/products/1/WhatsApp Image (2).jpeg"
    assert iu.resolve_image_url(real) == real
    foreign = "https://other.example.org/img/a%20b.jpg?w=200#x"
    assert iu.resolve_image_url(foreign) == foreign
    assert iu.resolve_image_url("https://cdn.example.org/x.jpg") == "https://cdn.example.org/x.jpg"
    assert iu.resolve_image_url("https://cdn.example/1.jpg") == "https://cdn.example/1.jpg"


def test_encoding_follows_h220(cdn_env):
    encoded = PLACEHOLDER + "p/949629/WhatsApp%20Image%202024.jpeg"
    literal = PLACEHOLDER + "p/949629/WhatsApp Image 2024.jpeg"
    # resolve never re-encodes: %20 stays %20, a literal space stays a space (browsers/requests encode it)
    assert iu.resolve_image_url(encoded) == BASE + "p/949629/WhatsApp%20Image%202024.jpeg"
    assert iu.resolve_image_url(literal) == BASE + "p/949629/WhatsApp Image 2024.jpeg"
    # downloads try the stored URL first (never %2520 first), then the fully encoded S3 key
    assert iu.image_url_candidates(encoded) == [
        BASE + "p/949629/WhatsApp%20Image%202024.jpeg",
        BASE + "p/949629/WhatsApp%2520Image%25202024.jpeg",
    ]
    assert iu.image_url_candidates(literal) == [BASE + "p/949629/WhatsApp%20Image%202024.jpeg"]
    assert iu.image_url_candidates("p/1/Foto #1 (2).png") == [
        BASE + "p/1/Foto%20#1%20(2).png",
        BASE + "p/1/Foto%20%231%20%282%29.png",
    ]
    assert iu.image_url_candidates("p/1/100% puro.jpg")[0] == BASE + "p/1/100%25%20puro.jpg"
    assert iu.image_url_candidates("p/1/PAÑUELERA.jpg") == [BASE + "p/1/PA%C3%91UELERA.jpg"]


def test_empty_and_unresolvable(cdn_env):
    assert iu.resolve_image_url(None) is None
    assert iu.resolve_image_url("   ") is None
    assert iu.image_url_candidates(None) == []
    # explicit "no base": relative paths cannot be built, the placeholder stays as it is
    assert iu.resolve_image_url("colombia/products/1/a.jpg", cdn_base="") is None
    assert iu.resolve_image_url(PLACEHOLDER + "p/1.jpg", cdn_base="") == PLACEHOLDER + "p/1.jpg"


# ─────────────────────────── image_cdn_base ───────────────────────────


def test_base_comes_from_env_then_settings_then_default(monkeypatch, settings, caplog):
    monkeypatch.setenv("IMAGE_CDN_BASE", "https://env.test")
    settings.IMAGE_CDN_BASE = "https://settings.test/"
    assert iu.image_cdn_base() == "https://env.test/"

    monkeypatch.setenv("IMAGE_CDN_BASE", "")
    assert iu.image_cdn_base() == "https://settings.test/"

    settings.IMAGE_CDN_BASE = ""
    assert iu.image_cdn_base() == iu.DEFAULT_IMAGE_CDN_BASE

    # a placeholder base is never used: substituting the placeholder by itself fixes nothing
    monkeypatch.setattr(iu, "_warned", set())
    monkeypatch.setenv("IMAGE_CDN_BASE", PLACEHOLDER)
    with caplog.at_level(logging.WARNING, logger=iu.__name__):
        assert iu.image_cdn_base() == iu.DEFAULT_IMAGE_CDN_BASE
    assert "relleno" in caplog.text
    assert iu.resolve_image_url(PLACEHOLDER + "p/1.jpg") == iu.DEFAULT_IMAGE_CDN_BASE + "p/1.jpg"


# ─────────────────────────── loader (sin BD) ───────────────────────────


@pytest.fixture(scope="module")
def loader(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("loader")
    with pytest.MonkeyPatch.context() as mp:  # the module creates RAW_DIR/processed and LOG_DIR on import
        mp.setenv("RAW_DIR", str(tmp / "raw"))
        mp.setenv("LOG_DIR", str(tmp / "logs"))
        from saturation_engine.workers import loader as mod
    return mod


def test_loader_base_comes_from_env(loader, monkeypatch):
    monkeypatch.setenv("IMAGE_CDN_BASE", "https://d39ru7awumhhs2.cloudfront.net")
    assert loader.loader_image_cdn_base() == "https://d39ru7awumhhs2.cloudfront.net/"
    monkeypatch.delenv("IMAGE_CDN_BASE")
    assert loader.loader_image_cdn_base() == PLACEHOLDER  # last resort only


def test_loader_builds_gallery_rows_with_the_base(loader):
    now = datetime(2026, 9, 25, 12, 0)
    gallery = [
        {"urlS3": "colombia/products/7/a.webp", "main": True, "id": 11},
        {"url": "https://other.example.org/b.jpg"},
        "junk",
        {"urlS3": "  "},
        {"urlS3": "/colombia/products/7/c d.png"},
    ]
    rows = loader._gallery_image_rows(7, gallery, now, cdn_base=BASE)
    assert [(r["position"], r["url"], r["is_main"]) for r in rows] == [
        (0, BASE + "colombia/products/7/a.webp", True),
        (1, "https://other.example.org/b.jpg", False),
        (4, BASE + "colombia/products/7/c d.png", False),
    ]
    assert rows[0]["external_id"] == 11 and rows[0]["product_id"] == 7 and rows[0]["created_at"] == now
    assert loader._resolve_image_url({"gallery": [{"urlS3": "p/7.jpg"}]}, cdn_base=BASE) == BASE + "p/7.jpg"
    assert loader._resolve_image_url({"image_url": BASE + "x.jpg", "gallery": []}) == BASE + "x.jpg"
    # without an explicit base the module constant (from IMAGE_CDN_BASE at start-up) is used
    assert loader._gallery_image_rows(7, [{"urlS3": "p/7.jpg"}], now)[0]["url"] == loader.IMAGE_CDN + "p/7.jpg"


def test_loader_startup_check_warns_on_the_placeholder(loader, caplog):
    log = logging.getLogger("test-loader-cdn")
    with caplog.at_level(logging.INFO, logger="test-loader-cdn"):
        assert loader.check_image_cdn_base(PLACEHOLDER, log=log) == PLACEHOLDER
        assert loader.check_image_cdn_base(BASE, log=log) == BASE
    levels = [(r.levelname, r.getMessage()) for r in caplog.records]
    assert levels[0][0] == "WARNING" and "H-216" in levels[0][1] and "IMAGE_CDN_BASE" in levels[0][1]
    assert levels[1] == ("INFO", f"🖼️ Base de imágenes (IMAGE_CDN_BASE): {BASE}")


# ─────────────────────── descargador del vectorizador ───────────────────────


def _png(size=240) -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (size, size), (200, 30, 30)).save(buf, "PNG")
    return buf.getvalue()


class _Resp:
    def __init__(self, status, body=b""):
        self.status, self._body = status, body

    async def read(self):
        return self._body

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc):
        return False


class _Session:
    def __init__(self, plan):
        self.plan, self.calls = plan, []

    def get(self, url):
        self.calls.append(str(url))
        return _Resp(*self.plan.get(str(url), (404,)))


def _image_downloader_module():
    # Loaded by path: the vectorizer_components package imports torch/transformers (and, through them,
    # pyarrow, which crashes this Python on Windows); the downloader itself only needs aiohttp.
    import importlib.util
    import sys
    from pathlib import Path

    name = "_mse_image_downloader"
    if name not in sys.modules:
        path = Path(__file__).resolve().parents[1] / "saturation_engine/workers/vectorizer_components/image_downloader.py"
        spec = importlib.util.spec_from_file_location(name, path)
        mod = importlib.util.module_from_spec(spec)
        sys.modules[name] = mod  # dataclasses look the module up while the class is created
        spec.loader.exec_module(mod)
    return sys.modules[name]


def test_vectorizer_downloader_resolves_placeholder_and_tries_the_encoded_key(cdn_env):
    ImageDownloader = _image_downloader_module().ImageDownloader

    as_is, encoded = BASE + "p/1/Foto%20#1.png", BASE + "p/1/Foto%20%231.png"
    dl = ImageDownloader(min_image_px=1)
    dl._session = _Session({encoded: (200, _png())})
    res = asyncio.run(dl._download_one(1, 2, PLACEHOLDER + "p/1/Foto #1.png"))
    assert res.image is not None and res.reason is None
    assert dl._session.calls == [as_is, encoded]  # never the placeholder host

    dl._session = _Session({})
    res = asyncio.run(dl._download_one(3, 4, "p/9/gone.jpg"))
    assert res.image is None and res.reason == "http_404" and dl._session.calls == [BASE + "p/9/gone.jpg"]
