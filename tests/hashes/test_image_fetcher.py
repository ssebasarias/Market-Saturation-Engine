"""Async downloader tests against a local aiohttp server (no internet)."""

from __future__ import annotations

import asyncio
import random
from contextlib import asynccontextmanager

from aiohttp import web
from PIL import Image

from saturation_engine.services import image_hashing as ih


@asynccontextmanager
async def serve(routes: dict):
    """Start a throwaway HTTP server; yields (base_url, hit_counter)."""
    hits: dict[str, int] = {}

    async def handler(request: web.Request):
        path = request.path
        hits[path] = hits.get(path, 0) + 1
        return await routes[path](request, hits[path])

    app = web.Application()
    app.router.add_route("GET", "/{tail:.*}", handler)
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, "127.0.0.1", 0)
    await site.start()
    port = site._server.sockets[0].getsockname()[1]
    try:
        yield f"http://127.0.0.1:{port}", hits
    finally:
        await runner.cleanup()


def test_fetch_ok_404_retry_and_timeout(make_image, to_bytes):
    png = to_bytes(make_image(1, size=64))

    async def ok(request, n):
        return web.Response(body=png, content_type="image/png")

    async def missing(request, n):
        return web.Response(status=403, text="AccessDenied")

    async def flaky(request, n):  # 503 on the first hit, then OK
        if n == 1:
            return web.Response(status=503)
        return web.Response(body=png, content_type="image/png")

    async def slow(request, n):
        await asyncio.sleep(2)
        return web.Response(body=png)

    routes = {"/ok.png": ok, "/missing.png": missing, "/flaky.png": flaky, "/slow.png": slow}

    async def run():
        async with serve(routes) as (base, hits):
            async with ih.ImageFetcher(
                concurrency=4, timeout_s=0.5, retries=2, max_rps=200, backoff_base_s=0.05
            ) as fetcher:
                results = await asyncio.gather(
                    fetcher.fetch(1, base + "/ok.png"),
                    fetcher.fetch(2, base + "/missing.png"),
                    fetcher.fetch(3, base + "/flaky.png"),
                    fetcher.fetch(4, base + "/slow.png"),
                )
            return {r.key: r for r in results}, dict(hits)

    res, hits = asyncio.run(run())
    assert res[1].content == png and res[1].error is None and res[1].attempts == 1
    assert res[2].content is None and res[2].error == "http_403"
    assert hits["/missing.png"] == 1  # 4xx is permanent: no retry
    assert res[3].content == png and res[3].attempts == 2
    assert res[4].content is None and res[4].error == "timeout" and res[4].attempts == 3


def test_fetch_and_hash_outcomes(make_image, to_bytes):
    jpg = to_bytes(make_image(4, size=200), "JPEG", quality=90)

    async def ok(request, n):
        return web.Response(body=jpg, content_type="image/jpeg")

    async def junk(request, n):
        return web.Response(body=b"<html>not an image</html>", content_type="text/html")

    async def missing(request, n):
        return web.Response(status=404)

    routes = {"/a.jpg": ok, "/junk.jpg": junk, "/gone.jpg": missing}

    async def run():
        async with serve(routes) as (base, _):
            return await ih.fetch_and_hash(
                [(10, base + "/a.jpg"), (11, base + "/junk.jpg"), (12, base + "/gone.jpg"), (13, None)],
                concurrency=4,
                timeout_s=2,
                retries=0,
                max_rps=200,
            )

    out = {o.key: o for o in asyncio.run(run())}
    assert out[10].status == ih.STATUS_OK
    assert out[10].hashes is not None and out[10].hashes.width == 200
    assert out[10].hashes.phash == ih.compute_hashes(jpg).phash
    assert out[11].status == ih.STATUS_DECODE_ERROR and out[11].bytes > 0
    assert out[12].status == ih.STATUS_DOWNLOAD_ERROR and out[12].error == "http_404"
    assert out[13].status == ih.STATUS_DOWNLOAD_ERROR and out[13].error == "no_url"


def test_fetch_reads_the_whole_streamed_body(make_image, to_bytes):
    """Regression: StreamReader.read(n) returns only what is buffered."""
    noise = random.Random(8).randbytes(600 * 600 * 3)
    big = to_bytes(Image.frombytes("RGB", (600, 600), noise), "PNG")  # incompressible
    assert len(big) > 500_000

    async def streamed(request, n):
        resp = web.StreamResponse(headers={"Content-Type": "image/png"})
        await resp.prepare(request)
        for i in range(0, len(big), 65_536):
            await resp.write(big[i : i + 65_536])
            await asyncio.sleep(0.005)
        await resp.write_eof()
        return resp

    async def run():
        async with serve({"/big.png": streamed}) as (base, _):
            async with ih.ImageFetcher(concurrency=2, timeout_s=10, retries=0, max_rps=0) as f:
                ok = await f.fetch(1, base + "/big.png")
            async with ih.ImageFetcher(
                concurrency=2, timeout_s=10, retries=0, max_rps=0, max_bytes=100_000
            ) as f:
                too_big = await f.fetch(2, base + "/big.png")
            return ok, too_big

    ok, too_big = asyncio.run(run())
    assert ok.content == big
    assert too_big.content is None and too_big.error == "too_large"


def test_unexpected_errors_never_crash_the_batch(monkeypatch, make_image, to_bytes):
    """A malformed URL or a decoder bug must become an error row, not a crash."""
    jpg = to_bytes(make_image(4, size=64), "JPEG")

    async def ok(request, n):
        return web.Response(body=jpg, content_type="image/jpeg")

    def boom(data):
        raise RuntimeError("decoder exploded")

    async def run():
        async with serve({"/a.jpg": ok}) as (base, _):
            async with ih.ImageFetcher(concurrency=2, timeout_s=2, retries=0, max_rps=0) as f:
                bad_url = await f.fetch(1, "http://exa mple.invalid:notaport/x.jpg")
                monkeypatch.setattr(ih, "compute_hashes", boom)
                outcomes = await ih.fetch_and_hash([(2, base + "/a.jpg")], fetcher=f)
            return bad_url, outcomes[0]

    bad_url, decoded = asyncio.run(run())
    assert bad_url.content is None and bad_url.error.startswith(("error:", "client_error:"))
    assert decoded.status == ih.STATUS_DECODE_ERROR and "RuntimeError" in decoded.error
