"""Perceptual image hashing: pHash / dHash / aHash per product image.

A cheap, high-precision signal for "the same photo re-uploaded by another
supplier" (research 01 §5; plan v2, fase 0c). Everything here is independent
of Django so it can be unit-tested and reused by workers:

* :func:`compute_hashes` — bytes → :class:`HashResult` (64-bit hashes as
  16-char hex plus the pHash as a signed int64 for XOR/popcount in SQL).
* :func:`hamming` / :func:`hamming_int` — bit distance between two hashes.
* :func:`resolve_image_url` — builds a fetchable URL from ``product_images.url``
  (relative paths get the CDN prefix; raw S3 keys are fully percent-encoded).
* :class:`ImageFetcher` / :func:`fetch_and_hash` — polite async downloader
  (aiohttp, bounded concurrency, global requests-per-second cap, retries with
  backoff). Downloaded bytes live only in memory: they are hashed and dropped.
"""

from __future__ import annotations

import asyncio
import io
import logging
import os
import random
import time
import urllib.parse
from concurrent.futures import Executor
from dataclasses import dataclass
from typing import Any, Hashable, Iterable, Sequence

import imagehash
from PIL import Image, ImageFile, ImageOps, UnidentifiedImageError

logger = logging.getLogger(__name__)

HASH_SIZE = 8  # 8x8 → 64-bit hashes → 16 hex chars

STATUS_OK = "OK"
STATUS_DOWNLOAD_ERROR = "DOWNLOAD_ERROR"
STATUS_DECODE_ERROR = "DECODE_ERROR"

DEFAULT_CONCURRENCY = 16
DEFAULT_TIMEOUT_S = 20.0
DEFAULT_RETRIES = 2
DEFAULT_MAX_RPS = 25.0
USER_AGENT = "Mozilla/5.0 (compatible; SaturationEngineImageHasher/1.0)"

# Truncated files must fail loudly (DECODE_ERROR), never hash half an image.
ImageFile.LOAD_TRUNCATED_IMAGES = False


class ImageDecodeError(ValueError):
    """The bytes are not a decodable image (HTML error page, truncated, …)."""


@dataclass(frozen=True)
class HashResult:
    phash: str
    dhash: str
    ahash: str
    phash_int: int  # signed int64 view of the pHash bits
    width: int
    height: int
    bytes: int


# ───────────────────────────── hashing ─────────────────────────────


def _to_grayscale(img: Image.Image) -> Image.Image:
    """Grayscale view used by every hash; transparency is flattened on white.

    Suppliers re-upload PNG cut-outs as JPEG on a white background; without the
    flattening, transparent pixels would read as black and break the match.
    """
    has_alpha = img.mode in ("RGBA", "LA", "PA") or (
        img.mode == "P" and "transparency" in img.info
    )
    if has_alpha:
        rgba = img.convert("RGBA")
        canvas = Image.new("RGBA", rgba.size, (255, 255, 255, 255))
        canvas.alpha_composite(rgba)
        return canvas.convert("L")
    if img.mode in ("I;16", "I;16B", "I;16L", "I", "F"):
        img = img.convert("RGB")
    return img.convert("L")


def compute_hashes(image_bytes: bytes, hash_size: int = HASH_SIZE) -> HashResult:
    """Decode ``image_bytes`` and return pHash, dHash and aHash.

    * The EXIF orientation is applied first (hash what a buyer sees).
    * Animated images use their first frame.
    * Raises :class:`ImageDecodeError` for anything that is not a full image.
    """
    if not image_bytes:
        raise ImageDecodeError("empty body")
    try:
        with Image.open(io.BytesIO(image_bytes)) as img:
            img.load()
            img = ImageOps.exif_transpose(img)
            width, height = img.size
            gray = _to_grayscale(img)
    except (UnidentifiedImageError, OSError, SyntaxError, ValueError, Image.DecompressionBombError) as exc:
        raise ImageDecodeError(f"{type(exc).__name__}: {exc}"[:200]) from exc

    phash = str(imagehash.phash(gray, hash_size=hash_size))
    dhash = str(imagehash.dhash(gray, hash_size=hash_size))
    ahash = str(imagehash.average_hash(gray, hash_size=hash_size))
    return HashResult(
        phash=phash,
        dhash=dhash,
        ahash=ahash,
        phash_int=hex_to_int64(phash),
        width=int(width),
        height=int(height),
        bytes=len(image_bytes),
    )


def hex_to_int64(hex_hash: str) -> int:
    """64-bit hex hash → signed int64 (fits PostgreSQL ``bigint``)."""
    value = int(hex_hash, 16)
    if value >= 1 << 63:
        value -= 1 << 64
    return value


def int64_to_hex(value: int) -> str:
    """Inverse of :func:`hex_to_int64`."""
    return f"{value & 0xFFFFFFFFFFFFFFFF:016x}"


def hamming(a_hex: str, b_hex: str) -> int:
    """Number of differing bits between two hex hashes of the same length."""
    if len(a_hex) != len(b_hex):
        raise ValueError(f"hash length mismatch: {len(a_hex)} vs {len(b_hex)}")
    return (int(a_hex, 16) ^ int(b_hex, 16)).bit_count()


def hamming_int(a: int, b: int) -> int:
    """Hamming distance between two signed int64 hashes."""
    return ((a ^ b) & 0xFFFFFFFFFFFFFFFF).bit_count()


# ───────────────────────────── URLs ─────────────────────────────


def default_cdn_base() -> str:
    return os.environ.get("IMAGE_CDN_BASE", "").strip()


def _quote_key(key: str) -> str:
    # Every character of an S3 key except '/' is literal ('%', '#', '?'
    # included). Used raw, '#' becomes a URL fragment and '%xx' an escape, so
    # CloudFront gets another key and answers 403. Percent-encoding the whole
    # key (everything outside the unreserved set) is always correct.
    return urllib.parse.quote(key, safe="/")


def resolve_image_url(raw: str | None, cdn_base: str | None = None) -> str | None:
    """``product_images.url`` → fetchable, percent-encoded URL (or ``None``).

    Mirrors ``workers.loader._resolve_image_url`` (relative path → CDN prefix)
    and additionally encodes raw S3 keys, which contain spaces, 'Ñ',
    parentheses, '%', '#', '?' …
    """
    if cdn_base is None:
        cdn_base = default_cdn_base()
    if not raw or not isinstance(raw, str):
        return None
    raw = raw.strip()
    if not raw:
        return None

    base = cdn_base.rstrip("/") if cdn_base else ""
    if raw.startswith(("http://", "https://")):
        if base and raw.startswith(base + "/"):
            return base + "/" + _quote_key(raw[len(base) + 1 :])
        # Foreign host: keep query/escapes, only encode what is illegal.
        return urllib.parse.quote(raw, safe=":/?#[]@!$&'()*+,;=%~")

    if not base:
        return None
    return base + "/" + _quote_key(raw.lstrip("/"))


# ───────────────────────────── downloader ─────────────────────────────


class RateLimiter:
    """Global requests-per-second cap shared by all download tasks.

    Requests are spaced ``1/max_rps`` seconds apart; :meth:`pause` pushes the
    next slot into the future (used when the CDN answers 429/503).
    """

    def __init__(self, max_rps: float) -> None:
        self._interval = 1.0 / max_rps if max_rps and max_rps > 0 else 0.0
        self._next = 0.0
        self._lock = asyncio.Lock()

    async def acquire(self) -> None:
        async with self._lock:
            now = time.monotonic()
            wait = self._next - now
            if wait > 0:
                await asyncio.sleep(wait)
                now = time.monotonic()
            self._next = max(now, self._next) + self._interval

    def pause(self, seconds: float) -> None:
        self._next = max(self._next, time.monotonic() + seconds)

    def set_rate(self, max_rps: float) -> None:
        self._interval = 1.0 / max_rps if max_rps and max_rps > 0 else 0.0


@dataclass
class FetchResult:
    key: Any
    url: str | None
    content: bytes | None
    status: int | None = None
    error: str | None = None
    attempts: int = 0


_RETRYABLE_STATUS = {408, 425, 429, 500, 502, 503, 504}


class ImageFetcher:
    """Polite async image downloader.

    Usage::

        async with ImageFetcher(concurrency=16, max_rps=25) as f:
            result = await f.fetch(key, url)
    """

    def __init__(
        self,
        concurrency: int = DEFAULT_CONCURRENCY,
        timeout_s: float = DEFAULT_TIMEOUT_S,
        retries: int = DEFAULT_RETRIES,
        max_rps: float = DEFAULT_MAX_RPS,
        backoff_base_s: float = 1.0,
        max_bytes: int = 30 * 1024 * 1024,
    ) -> None:
        self.concurrency = concurrency
        self.max_rps = max_rps
        self.timeout_s = timeout_s
        self.retries = retries
        self.backoff_base_s = backoff_base_s
        self.max_bytes = max_bytes
        self._semaphore = asyncio.Semaphore(concurrency)
        self._limiter = RateLimiter(max_rps)
        self._session = None
        self.throttled = 0  # 429/503 answers seen (CDN pushback)

    async def __aenter__(self) -> "ImageFetcher":
        import aiohttp

        connector = aiohttp.TCPConnector(
            limit=self.concurrency, limit_per_host=self.concurrency, ttl_dns_cache=300
        )
        self._session = aiohttp.ClientSession(
            connector=connector,
            timeout=aiohttp.ClientTimeout(total=self.timeout_s),
            headers={"User-Agent": USER_AGENT, "Accept": "image/*,*/*;q=0.8"},
        )
        return self

    async def __aexit__(self, *exc) -> None:
        if self._session is not None:
            await self._session.close()
            self._session = None

    def slow_down(self, factor: float = 2.0) -> None:
        """Divide the req/s cap by ``factor`` (called when the CDN pushes back)."""
        if self.max_rps and self.max_rps > 0:
            self.max_rps = max(1.0, self.max_rps / factor)
            self._limiter.set_rate(self.max_rps)

    async def fetch(self, key: Any, url: str | None) -> FetchResult:
        if not url:
            return FetchResult(key, url, None, error="no_url")
        import aiohttp
        from yarl import URL

        assert self._session is not None, "use 'async with ImageFetcher()'"
        target = URL(url, encoded=True)
        result = FetchResult(key, url, None)
        async with self._semaphore:
            for attempt in range(self.retries + 1):
                result.attempts = attempt + 1
                await self._limiter.acquire()
                retry = False
                try:
                    async with self._session.get(target) as resp:
                        result.status = resp.status
                        if resp.status == 200:
                            # Read to EOF: StreamReader.read(n) would return
                            # only what is buffered (truncated images).
                            parts, total = [], 0
                            async for part in resp.content.iter_chunked(1 << 16):
                                total += len(part)
                                if total > self.max_bytes:
                                    result.error = "too_large"
                                    return result
                                parts.append(part)
                            result.content = b"".join(parts)
                            result.error = None
                            return result
                        result.error = f"http_{resp.status}"
                        if resp.status in _RETRYABLE_STATUS:
                            retry = True
                            if resp.status in (429, 503):
                                self.throttled += 1
                                self._limiter.pause(self.backoff_base_s * (2**attempt))
                except asyncio.TimeoutError:
                    result.error, retry = "timeout", True
                except aiohttp.ClientError as exc:
                    result.error, retry = f"client_error:{type(exc).__name__}", True
                except Exception as exc:  # malformed URL, unexpected library error
                    result.error = f"error:{type(exc).__name__}"
                    return result
                if not retry or attempt >= self.retries:
                    return result
                await asyncio.sleep(self.backoff_base_s * (2**attempt) * (0.5 + random.random()))
        return result


@dataclass
class HashOutcome:
    key: Any
    url: str | None
    status: str
    hashes: HashResult | None = None
    error: str = ""
    bytes: int | None = None
    attempts: int = 0


async def fetch_and_hash(
    items: Iterable[tuple[Hashable, str | None]],
    *,
    concurrency: int = DEFAULT_CONCURRENCY,
    timeout_s: float = DEFAULT_TIMEOUT_S,
    retries: int = DEFAULT_RETRIES,
    max_rps: float = DEFAULT_MAX_RPS,
    executor: Executor | None = None,
    fetcher: ImageFetcher | None = None,
) -> list[HashOutcome]:
    """Download every ``(key, url)`` and hash it; bytes are never persisted.

    Decoding/hashing runs in ``executor`` (default thread pool) so the event
    loop keeps downloading meanwhile.
    """
    loop = asyncio.get_running_loop()

    async def one(f: ImageFetcher, key, url) -> HashOutcome:
        fetched = await f.fetch(key, url)
        if fetched.content is None:
            return HashOutcome(
                key, url, STATUS_DOWNLOAD_ERROR, error=fetched.error or "unknown",
                attempts=fetched.attempts,
            )
        data, fetched.content = fetched.content, None
        size = len(data)
        try:
            res = await loop.run_in_executor(executor, compute_hashes, data)
        except Exception as exc:  # ImageDecodeError or anything the decoder raises
            msg = str(exc) if isinstance(exc, ImageDecodeError) else f"{type(exc).__name__}: {exc}"
            return HashOutcome(
                key, url, STATUS_DECODE_ERROR, error=msg[:200], bytes=size,
                attempts=fetched.attempts,
            )
        finally:
            del data
        return HashOutcome(key, url, STATUS_OK, hashes=res, bytes=size, attempts=fetched.attempts)

    items = list(items)
    if fetcher is not None:
        return list(await asyncio.gather(*(one(fetcher, k, u) for k, u in items)))
    async with ImageFetcher(
        concurrency=concurrency, timeout_s=timeout_s, retries=retries, max_rps=max_rps
    ) as f:
        return list(await asyncio.gather(*(one(f, k, u) for k, u in items)))


def run_fetch_and_hash(items: Sequence[tuple[Hashable, str | None]], **kwargs) -> list[HashOutcome]:
    """Synchronous wrapper (management commands)."""
    return asyncio.run(fetch_and_hash(items, **kwargs))
