"""Unit tests for saturation_engine.services.image_hashing (no DB, no network)."""

from __future__ import annotations

import asyncio
import time

import pytest
from PIL import Image

from saturation_engine.services import image_hashing as ih


# ─────────────────────────── compute_hashes ────────────────────────────


def test_compute_hashes_returns_hex_ints_and_size(make_image, to_bytes):
    data = to_bytes(make_image(1, size=300))
    res = ih.compute_hashes(data)
    for h in (res.phash, res.dhash, res.ahash):
        assert len(h) == 16
        int(h, 16)  # valid hex
    assert res.phash_int == ih.hex_to_int64(res.phash)
    assert -(2**63) <= res.phash_int < 2**63
    assert (res.width, res.height) == (300, 300)
    assert res.bytes == len(data)


def test_identical_image_has_hamming_zero(make_image, to_bytes):
    a = ih.compute_hashes(to_bytes(make_image(7)))
    b = ih.compute_hashes(to_bytes(make_image(7)))
    assert ih.hamming(a.phash, b.phash) == 0
    assert ih.hamming(a.dhash, b.dhash) == 0


def test_resized_and_recompressed_copy_is_near(make_image, to_bytes):
    img = make_image(11, size=800)
    original = ih.compute_hashes(to_bytes(img))
    copy = img.resize((560, 560), Image.LANCZOS)
    reupload = ih.compute_hashes(to_bytes(copy, "JPEG", quality=70))
    assert ih.hamming(original.phash, reupload.phash) <= 4
    assert ih.hamming(original.dhash, reupload.dhash) <= 4
    assert (reupload.width, reupload.height) == (560, 560)


def test_png_vs_webp_encoding_is_near(make_image, to_bytes):
    img = make_image(3)
    a = ih.compute_hashes(to_bytes(img, "PNG"))
    b = ih.compute_hashes(to_bytes(img, "WEBP", quality=80))
    assert ih.hamming(a.phash, b.phash) <= 4


def test_different_images_are_far(make_image, to_bytes):
    a = ih.compute_hashes(to_bytes(make_image(21)))
    b = ih.compute_hashes(to_bytes(make_image(22)))
    assert ih.hamming(a.phash, b.phash) >= 16


def test_transparent_background_is_flattened_on_white(make_image, to_bytes):
    rgb = make_image(5, size=300)
    mask = Image.new("L", rgb.size, 0)
    mask.paste(255, (50, 50, 250, 250))
    rgba = rgb.convert("RGBA")
    rgba.putalpha(mask)
    white = Image.new("RGB", rgb.size, (255, 255, 255))
    white.paste(rgb, (0, 0), mask)
    a = ih.compute_hashes(to_bytes(rgba, "PNG"))
    b = ih.compute_hashes(to_bytes(white, "PNG"))
    assert ih.hamming(a.phash, b.phash) <= 2


def test_exif_orientation_is_applied(make_image, to_bytes):
    img = make_image(9, size=320).resize((320, 200))
    upright = ih.compute_hashes(to_bytes(img, "JPEG", quality=95))
    rotated = img.transpose(Image.Transpose.ROTATE_270)  # stored sideways
    exif = Image.Exif()
    exif[0x0112] = 8  # "rotate 90 CCW to display" → undoes ROTATE_270 (90 CW)
    tagged = ih.compute_hashes(to_bytes(rotated, "JPEG", quality=95, exif=exif))
    assert (tagged.width, tagged.height) == (320, 200)
    assert ih.hamming(upright.phash, tagged.phash) <= 4


def test_corrupt_bytes_raise_decode_error():
    with pytest.raises(ih.ImageDecodeError):
        ih.compute_hashes(b"<?xml version='1.0'?><Error>AccessDenied</Error>")
    with pytest.raises(ih.ImageDecodeError):
        ih.compute_hashes(b"")


def test_truncated_jpeg_raises_decode_error(make_image, to_bytes):
    data = to_bytes(make_image(2), "JPEG", quality=90)
    with pytest.raises(ih.ImageDecodeError):
        ih.compute_hashes(data[: len(data) // 3])


# ─────────────────────────── hamming / ints ────────────────────────────


def test_hamming_basics():
    assert ih.hamming("0000000000000000", "0000000000000000") == 0
    assert ih.hamming("0000000000000000", "ffffffffffffffff") == 64
    assert ih.hamming("0000000000000001", "0000000000000003") == 1
    assert ih.hamming("8f00000000000000", "0f00000000000000") == 1
    assert ih.hamming("abcdef0123456789", "0123456789abcdef") == ih.hamming(
        "0123456789abcdef", "abcdef0123456789"
    )


def test_hamming_rejects_mismatched_lengths():
    with pytest.raises(ValueError):
        ih.hamming("00", "0000")


def test_int64_roundtrip():
    assert ih.hex_to_int64("ffffffffffffffff") == -1
    assert ih.hex_to_int64("7fffffffffffffff") == 2**63 - 1
    assert ih.hex_to_int64("8000000000000000") == -(2**63)
    for h in ("0000000000000000", "8000000000000001", "c3d2e1f0a5b69788"):
        assert ih.int64_to_hex(ih.hex_to_int64(h)) == h
    # XOR popcount on the signed ints agrees with the hex hamming
    a, b = "c3d2e1f0a5b69788", "03d2e1f0a5b6978f"
    assert ih.hamming_int(ih.hex_to_int64(a), ih.hex_to_int64(b)) == ih.hamming(a, b)


# ─────────────────────────── URL resolution ────────────────────────────

CDN = "https://d39ru7awumhhs2.cloudfront.net/"


def test_resolve_relative_path_prefixes_cdn():
    assert (
        ih.resolve_image_url("colombia/products/1/a.jpg", cdn_base=CDN)
        == CDN + "colombia/products/1/a.jpg"
    )
    assert (
        ih.resolve_image_url("/colombia/products/1/a.jpg", cdn_base=CDN)
        == CDN + "colombia/products/1/a.jpg"
    )


def test_encode_quotes_raw_s3_keys():
    # The fully encoded S3 key is the fallback spelling of image_url_candidates (H-220).
    raw = CDN + "colombia/products/852384/1715359013PAÑUELERA (2).jpg"
    assert (
        ih.encode_image_url(raw, cdn_base=CDN)
        == CDN + "colombia/products/852384/1715359013PA%C3%91UELERA%20%282%29.jpg"
    )
    # '%', '#', '?' and brackets are literal characters of the S3 key
    raw = CDN + "p/1/100% original #cbd?.jpg"
    assert ih.encode_image_url(raw, cdn_base=CDN) == CDN + "p/1/100%25%20original%20%23cbd%3F.jpg"
    raw = CDN + "p/1/x-F[1].jpg"
    assert ih.encode_image_url(raw, cdn_base=CDN) == CDN + "p/1/x-F%5B1%5D.jpg"
    # the stored spelling is tried first, the encoded key after a 4xx
    assert ih.image_url_candidates(raw, cdn_base=CDN) == [raw, CDN + "p/1/x-F%5B1%5D.jpg"]


def test_resolve_foreign_absolute_url_keeps_query_and_escapes():
    url = "https://other.example.com/img/a%20b.jpg?w=200"
    assert ih.resolve_image_url(url, cdn_base=CDN) == url
    assert ih.image_url_candidates(url, cdn_base=CDN) == [url]
    assert (
        ih.image_url_candidates("https://other.example.com/img/a b.jpg", cdn_base=CDN)
        == ["https://other.example.com/img/a%20b.jpg"]
    )


def test_resolve_empty_or_unresolvable_returns_none():
    assert ih.resolve_image_url(None, cdn_base=CDN) is None
    assert ih.resolve_image_url("   ", cdn_base=CDN) is None
    assert ih.resolve_image_url("colombia/products/1/a.jpg", cdn_base="") is None


# ─────────────────────────── rate limiter ────────────────────────────


def test_rate_limiter_spaces_requests():
    async def run():
        limiter = ih.RateLimiter(max_rps=20)
        t0 = time.perf_counter()
        for _ in range(11):
            await limiter.acquire()
        return time.perf_counter() - t0

    elapsed = asyncio.run(run())
    assert elapsed >= 0.45  # 10 intervals of 50 ms


def test_rate_limiter_pause_delays_next_acquire():
    async def run():
        limiter = ih.RateLimiter(max_rps=1000)
        await limiter.acquire()
        limiter.pause(0.3)
        t0 = time.perf_counter()
        await limiter.acquire()
        return time.perf_counter() - t0

    assert asyncio.run(run()) >= 0.25


def test_fetcher_slow_down_halves_rate():
    f = ih.ImageFetcher(max_rps=20)
    f.slow_down(2)
    assert f.max_rps == 10
    f.slow_down(100)
    assert f.max_rps == 1.0
