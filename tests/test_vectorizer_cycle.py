"""Ciclo del vectorizador sin GPU, sin modelo y sin red (H-218, H-275).

* Memoria: N ciclos con una sesión HTTP falsa que sirve JPEG sintéticos (y 404, miniaturas y bytes corruptos), un
  generador y un escritor falsos. Tras cada ciclo + ``release_cycle_memory`` no queda ninguna imagen PIL viva
  ni más de un event loop (antes: un loop cerrado por ciclo, H-218).
* ``--max-cycles``: el bucle sale solo, con o sin trabajo, y ``unified_product_winner`` reenvía la opción.
* ``--prefer-created-before``: selección de pendientes en la BD de pruebas.

El módulo del vectorizador se importa sin torch ni transformers (``vectorizer_components`` los carga lazy).
"""

from __future__ import annotations

import asyncio
import gc
import io
import sys
import types
from datetime import datetime, timedelta, timezone

import numpy as np
import pytest
from PIL import Image

from saturation_engine.workers import vectorizer as vec
from saturation_engine.workers.vectorizer_components import image_downloader as dl


# ----------------------------------------------------------------------------- fakes
def _jpeg(w: int, h: int, seed: int) -> bytes:
    rng = np.random.default_rng(seed)
    buf = io.BytesIO()
    Image.fromarray(rng.integers(0, 255, size=(h, w, 3), dtype=np.uint8)).save(buf, "JPEG", quality=80)
    return buf.getvalue()


BODIES = {"ok": [_jpeg(420 + 20 * i, 380 + 10 * i, i) for i in range(6)], "small": [_jpeg(90, 90, 99)]}


class _Resp:
    def __init__(self, status: int, body: bytes = b""):
        self.status, self._body = status, body

    async def read(self):
        return self._body

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc):
        return False


class _Session:
    """``ClientSession`` falsa: /ok/N → JPEG, /small/N → miniatura, /bad/N → bytes corruptos, resto → 404."""

    async def close(self):
        return None

    def get(self, url):
        kind, n = str(url).rsplit("/", 2)[-2:]
        n = int(n.split(".")[0])
        if kind == "ok":
            return _Resp(200, BODIES["ok"][n % len(BODIES["ok"])])
        if kind == "small":
            return _Resp(200, BODIES["small"][0])
        if kind == "bad":
            return _Resp(200, b"\xff\xd8 no es un jpeg")
        return _Resp(404)


@pytest.fixture
def fake_net(monkeypatch):
    async def aenter(self):
        self._session = _Session()
        return self

    monkeypatch.setattr(dl.ImageDownloader, "__aenter__", aenter)
    monkeypatch.setattr(dl, "image_url_candidates", lambda url: [url])


class FakeGenerator:
    def __init__(self):
        self.rng = np.random.default_rng(0)
        self.calls = 0

    def encode_batch(self, images):
        images = list(images)
        assert all(im.mode == "RGB" for im in images)
        self.calls += 1
        v = self.rng.standard_normal((len(images), 1152)).astype(np.float32)
        return v / np.linalg.norm(v, axis=1, keepdims=True)

    def stats(self):
        return {"calls": self.calls}


class FakeWriter:
    def __init__(self):
        self.images = self.centroids = 0

    def upsert_image_embeddings(self, rows):
        self.images += len(list(rows))

    def upsert_product_centroid(self, product_id, centroid, n):
        assert centroid.shape == (1152,) and abs(float(np.linalg.norm(centroid)) - 1) < 1e-4
        self.centroids += 1

    def stats(self):
        return {"images": self.images, "centroids": self.centroids}

    def close(self):
        pass


def _products(cycle: int, n: int = 12) -> list[dict]:
    kinds = ["ok", "ok", "ok", "small", "bad", "missing"]
    out = []
    for j in range(n):
        pid = cycle * 100 + j
        imgs = [{"id": pid * 10 + k, "product_id": pid, "position": k,
                 "url": f"http://cdn.test/{kinds[(j + k) % len(kinds)]}/{j + k}.jpg"} for k in range(1 + j % 4)]
        out.append({"product_id": pid, "images": imgs})
    return out


class _Tracker:
    """Weak references to every image the downloader opens or converts and every event loop created.

    (``gc.get_objects()`` would also work, but it builds a list of every object of the test process:
    MemoryError in a full run on this machine.)"""

    def __init__(self, monkeypatch):
        import weakref

        self.images: list = []
        self.loops: list = []
        real_open, real_convert = Image.open, Image.Image.convert
        real_new_loop = asyncio.events.new_event_loop

        def open_(*a, **k):
            im = real_open(*a, **k)
            self.images.append(weakref.ref(im))
            return im

        def convert(im, *a, **k):
            out = real_convert(im, *a, **k)
            self.images.append(weakref.ref(out))
            return out

        def new_loop():
            loop = real_new_loop()
            self.loops.append(weakref.ref(loop))
            return loop

        monkeypatch.setattr(dl.Image, "open", open_)
        monkeypatch.setattr(Image.Image, "convert", convert)
        monkeypatch.setattr(asyncio.events, "new_event_loop", new_loop)

    def alive_images(self) -> int:
        gc.collect()
        return sum(1 for r in self.images if r() is not None)


# ----------------------------------------------------------------------------- memoria (H-218)
def test_module_imports_without_torch_or_transformers():
    import subprocess

    code = ("import os, sys; os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings'); import django; "
            "django.setup(); import saturation_engine.workers.vectorizer as v; "
            "print(int('torch' in sys.modules), int('transformers' in sys.modules), int(hasattr(v, 'CycleRunner')))")
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=120,
                         cwd=str(__import__("pathlib").Path(__file__).resolve().parents[1]))
    assert out.stdout.split()[-3:] == ["0", "0", "1"], out.stderr[-2000:]


def test_cycles_release_images_and_event_loops(fake_net, monkeypatch):
    gen, writer = FakeGenerator(), FakeWriter()
    track = _Tracker(monkeypatch)
    runner = vec.CycleRunner()
    try:
        processed = 0
        for c in range(1, 31):
            res = runner.run(_products(c), gen, writer)
            vec.release_cycle_memory()
            processed += res["products_processed"]
            assert res["downloader_stats"]["downloads_total"] > 0
            if c % 10 == 0:
                assert len(track.images) > 0 and track.alive_images() == 0  # no pixels retained across cycles
        assert processed > 0 and writer.centroids == processed
        assert len(track.loops) == 1  # one event loop for the whole process (was one per cycle, H-218)
    finally:
        runner.close()


def test_download_closes_sources_and_thumbnails(fake_net, monkeypatch):
    track = _Tracker(monkeypatch)

    async def run():
        async with dl.ImageDownloader(min_image_px=200) as d:
            return await d.download_batch([(1, 1, "http://cdn.test/ok/0.jpg"), (2, 1, "http://cdn.test/small/0.jpg"),
                                           (3, 1, "http://cdn.test/bad/0.jpg"), (4, 1, "http://cdn.test/x/0.jpg")])

    res = asyncio.run(run())
    assert [r.reason for r in res] == [None, "too_small_90x90", "parse_error", "http_404"]
    assert track.alive_images() == 1  # only the RGB copy that is returned (sources and thumbnail freed)
    vec._close_images(res)
    del res
    assert track.alive_images() == 0


def test_release_cycle_memory_without_cuda():
    info = vec.release_cycle_memory()
    assert info["cuda_empty_cache"] is False and info["gc_collected"] >= 0 and info["seconds"] >= 0


# ----------------------------------------------------------------------------- --max-cycles
class _FakeConn:
    closed = False

    def commit(self):
        pass

    def close(self):
        self.closed = True


def _loop(monkeypatch, pending_fn, **kw):
    monkeypatch.setattr(vec.psycopg2, "connect", lambda **k: _FakeConn())
    monkeypatch.setattr(vec, "_fetch_pending_products", pending_fn)
    return vec.Command()._visual_loop({}, "fake-v1", FakeGenerator(), FakeWriter(), idle_sleep=0, **kw)


def test_max_cycles_stops_the_loop_with_work(monkeypatch, fake_net):
    calls = []

    def pending(conn, model_version, limit, skip_ids, prefer_before=None):
        calls.append(prefer_before)
        return _products(len(calls), n=4)

    cut = datetime(2026, 9, 25, 20, 0, tzinfo=timezone.utc)
    out = _loop(monkeypatch, pending, max_cycles=3, prefer_before=cut)
    assert out["cycles"] == 3 and out["stop_reason"] == "max_cycles=3" and out["products"] > 0
    assert calls == [cut, cut, cut]


def test_max_cycles_counts_idle_cycles(monkeypatch):
    out = _loop(monkeypatch, lambda *a, **k: [], max_cycles=4)
    assert (out["cycles"], out["stop_reason"]) == (4, "max_cycles=4")


def test_unified_command_forwards_the_new_options(monkeypatch):
    from io import StringIO

    from django.core.management import call_command

    seen = {}

    def fake_handle(self, *args, **options):
        seen.update(options)

    monkeypatch.setattr(vec.Command, "handle", fake_handle)
    call_command("unified_product_winner", "--stage", "vectorizer", "--max-cycles", "5",
                 "--prefer-created-before", "2026-09-25T15:00:00-05:00", stdout=StringIO())
    assert seen["max_cycles"] == 5 and seen["prefer_created_before"] == "2026-09-25T15:00:00-05:00"


def test_handle_exits_after_max_cycles_without_a_real_model(monkeypatch):
    """``handle`` with fake model modules: returns normally (exit code 0) at --max-cycles."""
    loaded = types.SimpleNamespace(model_version="fake-v1")
    ml = types.ModuleType("saturation_engine.workers.vectorizer_components.model_loader")
    ml.load_siglip_model = lambda: loaded
    eg = types.ModuleType("saturation_engine.workers.vectorizer_components.embedding_generator")
    eg.EmbeddingGenerator = lambda l: FakeGenerator()
    monkeypatch.setitem(sys.modules, ml.__name__, ml)
    monkeypatch.setitem(sys.modules, eg.__name__, eg)
    monkeypatch.setattr(vec, "EmbeddingWriter", lambda params, model_version, **kw: FakeWriter())
    monkeypatch.setattr(vec.psycopg2, "connect", lambda **k: _FakeConn())
    monkeypatch.setattr(vec, "_fetch_pending_products", lambda *a, **k: [])
    monkeypatch.setattr(vec, "IDLE_SLEEP", 0)
    monkeypatch.setattr(vec, "TEXT_PER_CYCLE", 0)  # the v1 text pass would import sentence_transformers
    assert vec.Command().handle(max_cycles=2) is None
    with pytest.raises(Exception, match="zona horaria"):
        vec.Command().handle(max_cycles=1, prefer_created_before="2026-09-25T15:00:00")


def test_parse_prefer_before():
    assert vec.parse_prefer_before(None) is None and vec.parse_prefer_before(" ") is None
    dt = vec.parse_prefer_before("2026-09-25T15:00:00-05:00")
    assert dt.utcoffset() == timedelta(hours=-5)
    with pytest.raises(ValueError, match="zona"):
        vec.parse_prefer_before("2026-09-25T15:00:00")
    with pytest.raises(ValueError, match="ISO"):
        vec.parse_prefer_before("ayer")


# ----------------------------------------------------------------------------- --prefer-created-before (H-275)
@pytest.mark.django_db
def test_fetch_pending_prefers_products_created_before_the_cutoff():
    from django.db import connection

    from saturation_engine.models import Product, ProductEmbedding, ProductImage

    cut = datetime(2026, 9, 25, 20, 0, tzinfo=timezone.utc)
    # product_id order interleaves old and new listings, as with Dropi ids (H-275)
    spec = {1: "new", 2: "old", 3: "new", 4: "old", 5: "new", 6: "old", 7: "old-done", 8: "old-noimg"}
    for pid, kind in spec.items():
        Product.objects.create(product_id=pid, title=f"p{pid}")
        when = cut + timedelta(hours=1) if kind == "new" else cut - timedelta(hours=1)
        Product.objects.filter(product_id=pid).update(created_at=when)
        if kind != "old-noimg":
            ProductImage.objects.create(product_id=pid, url=f"u{pid}", position=0)
    ProductEmbedding.objects.create(product_id=7, model_version="mv", images_used=1)
    connection.ensure_connection()
    conn = connection.connection

    def ids(limit, prefer=None, skip=()):
        return [p["product_id"] for p in vec._fetch_pending_products(conn, "mv", limit, set(skip), prefer_before=prefer)]

    assert ids(3) == [1, 2, 3]  # default: product_id order
    assert ids(2, cut) == [2, 4]  # before the cutoff first
    assert ids(5, cut) == [2, 4, 6, 1, 3]  # then the rest, by product_id
    assert ids(5, cut, skip={4}) == [2, 6, 1, 3, 5]
    assert all(len(p["images"]) == 1 for p in vec._fetch_pending_products(conn, "mv", 5, set(), prefer_before=cut))
