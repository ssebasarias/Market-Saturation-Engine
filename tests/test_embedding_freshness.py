"""H-566 / H-570…H-572 / D-550…D-552: embeddings de imagen de una foto que la fila ya no tiene.

* Regla única ``image_urls.image_url_key`` / ``same_image_url`` (base del CDN y codificación no cambian la foto).
* Historial de JSONL archivados → URL de cada fila al vectorizar (``embedding_freshness.classify``), sin red.
* BD de pruebas (D-121): marcado idempotente sin borrar, escaneo de ``source_url``, el loader marca al reescribir la
  galería (SQLAlchemy, como en producción), el vectorizador re-vectoriza las marcadas y limpia la marca, y el comando
  ``mark_stale_embeddings`` (dry-run / apply).
"""

from __future__ import annotations

import asyncio
import gzip
import json
from datetime import datetime, timedelta, timezone
from io import StringIO
from pathlib import Path

import numpy as np
import pytest

from saturation_engine.services import embedding_freshness as ef
from saturation_engine.services.image_urls import image_url_key, same_image_url

T0 = datetime(2026, 9, 25, 12, 38, 5, tzinfo=timezone.utc)
H = timedelta(hours=1)


# ----------------------------------------------------------------------------- regla de «misma foto»
def test_image_url_key_ignores_base_and_encoding():
    k = "colombia/products/1/a b.jpg"
    for url in ("https://cdn.example.com/colombia/products/1/a b.jpg",
                "https://d39ru7awumhhs2.cloudfront.net/colombia/products/1/a%20b.jpg",
                "colombia/products/1/a b.jpg", "/colombia/products/1/a b.jpg", "//img.test/colombia/products/1/a b.jpg",
                "  https://img.test/colombia/products/1/a b.jpg  "):
        assert image_url_key(url) == k, url
    assert same_image_url("https://cdn.example.com/x/1.jpg", "x/1.jpg")
    assert not same_image_url("x/1.jpg", "x/2.jpg")
    assert not same_image_url(None, None) and not same_image_url("", "x") and image_url_key("  ") is None


def test_gallery_keys_match_the_loader_rows():
    from saturation_engine.workers.loader import _gallery_image_rows

    rec = {"id": 7, "gallery": [{"urlS3": "colombia/products/7/a.jpg", "main": True}, "basura", {"url": None},
                                {"url": "uploads/images/products/7/b.jpg"},
                                {"urlS3": "https://d39ru7awumhhs2.cloudfront.net/colombia/products/7/c d.webp"}]}
    rows = _gallery_image_rows(7, rec["gallery"], datetime.now(), cdn_base="https://img.test/")
    assert ef.gallery_keys(rec) == [(r["position"], image_url_key(r["url"])) for r in rows]
    assert [p for p, _ in ef.gallery_keys(rec)] == [0, 3, 4]


# ----------------------------------------------------------------------------- historial
def _write(dirpath: Path, name: str, records: list[dict]) -> Path:
    p = dirpath / name
    with gzip.open(p, "wt", encoding="utf-8") as fh:
        for r in records:
            fh.write(json.dumps(r) + "\n")
    return p


def _rec(pid, *keys, name="x"):
    return {"id": pid, "name": name, "gallery": [{"urlS3": k, "main": i == 0} for i, k in enumerate(keys)]}


def test_archived_at_and_history(tmp_path):
    _write(tmp_path, "raw_products_20260925_123336_20260925_123805.jsonl.gz",
           [_rec(1, "a/1.jpg", "a/2.jpg"), _rec(1, "a/9.jpg"), _rec(2, "b/1.jpg"), {"name": "sin id"},
            {"id": 3}])
    _write(tmp_path, "raw_products_20260925_130156_deep_s000000-000180_20260925_130304.jsonl.gz",
           [_rec(1, "a/2.jpg"), _rec(2, "b/1.jpg")])
    (tmp_path / "notas.txt").write_text("x")
    files = ef.archived_files(tmp_path)
    assert [f[0] for f in files] == [T0, datetime(2026, 9, 25, 13, 3, 4, tzinfo=timezone.utc)]
    hist = ef.build_url_history(files)
    assert hist.start == T0 and hist.files == 2 and hist.records == 4  # 1ª aparición por archivo; sin id / vacío fuera
    t1 = files[1][0]
    assert hist.changes[(1, 0)] == [(T0, "a/1.jpg"), (t1, "a/2.jpg")]
    assert hist.changes[(1, 1)] == [(T0, "a/2.jpg")]  # la posición 1 ya no se escribe (fila huérfana, H-380)
    assert hist.changes[(2, 0)] == [(T0, "b/1.jpg")]  # misma clave: no es un cambio


# ----------------------------------------------------------------------------- clasificación
def _row(url="k/new.jpg", processed=T0 + 2 * H, created=T0 - 100 * H, pos=0, source_url=None):
    return ef.EmbeddingRow(1, 10, pos, url, created, processed, source_url)


@pytest.mark.parametrize("changes,row,expected", [
    # vectorizada con la URL vigente, que no cambió después
    ([(T0, "k/new.jpg")], _row(processed=T0 + H), ef.FRESH_HISTORY),
    # la URL cambió después de vectorizar
    ([(T0, "k/old.jpg"), (T0 + 3 * H, "k/new.jpg")], _row(processed=T0 + H), ef.STALE_HISTORY),
    # cambió justo alrededor de la vectorización (ventana de lectura)
    ([(T0, "k/old.jpg"), (T0 + H + timedelta(seconds=30), "k/new.jpg")], _row(processed=T0 + H), ef.STALE_AMBIGUOUS),
    ([(T0, "k/new.jpg"), (T0 + H - timedelta(seconds=20), "k/new2.jpg"), (T0 + 5 * H, "k/new.jpg")],
     _row(processed=T0 + H), ef.STALE_AMBIGUOUS),
    # vectorizada antes de la primera carga de la fila en el historial
    ([(T0 + 3 * H, "k/new.jpg")], _row(processed=T0 + H), ef.UNKNOWN_BEFORE_HISTORY),
    ([(T0 + 3 * H, "k/old.jpg"), (T0 + 4 * H, "k/new.jpg")], _row(processed=T0 + H), ef.STALE_CHANGED_AFTER),
    # la fila nació con esa carga (archivada después del embedding): no hay URL previa
    ([(T0 + 3 * H, "k/new.jpg")], _row(processed=T0 + 2.9 * H, created=T0 + 2.99 * H), ef.FRESH_HISTORY),
    # una carga en la ventana y una URL previa desconocida
    ([(T0 + H + timedelta(seconds=10), "k/new.jpg")], _row(processed=T0 + H), ef.STALE_AMBIGUOUS),
    # la última URL del historial no es la de hoy
    ([(T0, "k/other.jpg")], _row(), ef.UNKNOWN_MISMATCH),
    # sin historial
    (None, _row(processed=T0 + H), ef.FRESH_NO_WRITES),
    (None, _row(processed=T0 - 2000 * H), ef.UNKNOWN_NO_HISTORY),
    # source_url manda (desde 0029), con la misma regla de clave
    ([(T0, "k/old.jpg"), (T0 + 3 * H, "k/new.jpg")], _row(source_url="https://cdn.example.com/k/new.jpg"),
     ef.FRESH_SOURCE_URL),
    (None, _row(source_url="k/old.jpg"), ef.STALE_SOURCE_URL),
])
def test_classify(changes, row, expected):
    assert ef.classify(row, changes, T0) == expected


def test_stratum_and_default_strata():
    from collections import Counter

    r = _row(url="https://img.test/k/new.jpg")
    assert ef.stratum(ef.UNKNOWN_BEFORE_HISTORY, r, Counter({"k/new.jpg": 2})) == "unknown:before_history|dup"
    assert ef.stratum(ef.UNKNOWN_BEFORE_HISTORY, r, Counter({"k/new.jpg": 1})) == "unknown:before_history|nodup"
    assert ef.stratum(ef.UNKNOWN_NO_HISTORY, _row(pos=2), None) == "unknown:no_history|pos>0"
    assert ef.stratum(ef.STALE_HISTORY, r, None) == ef.STALE_HISTORY
    assert set(ef.DEFAULT_MARK_STRATA) <= set(ef.STRATA)
    assert not any(s.startswith("fresh") for s in ef.DEFAULT_MARK_STRATA)


def test_changed_gallery_image_ids_is_pure():
    existing = [(11, 1, 0, "https://cdn.example.com/a/1.jpg"), (12, 1, 1, "a/2.jpg"), (21, 2, 0, "b/1.jpg")]
    new = [{"product_id": 1, "position": 0, "url": "https://img.test/a/1.jpg"},  # misma foto, otra base
           {"product_id": 1, "position": 1, "url": "https://img.test/a/3.jpg"},  # otra foto
           {"product_id": 1, "position": 5, "url": "a/5.jpg"},  # posición nueva
           {"product_id": 2, "position": 0, "url": "b/9.jpg"}]
    assert ef.changed_gallery_image_ids(existing, new) == [12, 21]


# ----------------------------------------------------------------------------- BD de pruebas
def _vec(seed: int) -> list[float]:
    v = np.random.default_rng(seed).standard_normal(1152).astype(np.float32)
    return list(v / np.linalg.norm(v))


def _seed_db():
    """3 productos: 1 con la posición 0 cambiada de foto (y la 1 igual), 2 sin cambios, 3 con otra base del CDN."""
    from saturation_engine.models import ImageEmbedding, Product, ProductEmbedding, ProductImage

    mv = "fake-v1"
    specs = {1: ["https://img.test/a/new.jpg", "https://img.test/a/2.jpg"], 2: ["https://img.test/b/1.jpg"],
             3: ["https://d39ru7awumhhs2.cloudfront.net/c/1.jpg"]}
    src = {1: ["https://img.test/a/old.jpg", "https://img.test/a/2.jpg"], 2: ["https://img.test/b/1.jpg"],
           3: ["https://cdn.example.com/c/1.jpg"]}
    ids = {}
    for pid, urls in specs.items():
        Product.objects.create(product_id=pid, title=f"p{pid}")
        for pos, url in enumerate(urls):
            img = ProductImage.objects.create(product_id=pid, url=url, position=pos)
            ids[(pid, pos)] = img.id
            ImageEmbedding.objects.create(image=img, product_id=pid, embedding_visual=_vec(pid * 10 + pos),
                                          model_version=mv, processed_at=T0, source_url=src[pid][pos])
        ProductEmbedding.objects.create(product_id=pid, embedding_visual=_vec(pid), model_version=mv,
                                        images_used=len(urls), processed_at=T0)
    return ids, mv


@pytest.mark.django_db(transaction=True)
def test_migration_columns_and_scan_marks_only_real_changes():
    from django.db import connection

    from saturation_engine.models import ImageEmbedding

    ids, _ = _seed_db()
    with connection.cursor() as cur:
        assert ef.has_freshness_columns(cur)
        assert ef.source_url_changes(cur) == [ids[(1, 0)]]  # la 3 solo cambió de base del CDN
    n = ef.scan_source_url_changes(connection.connection)
    assert n == 1
    marked = set(ImageEmbedding.objects.filter(stale_since__isnull=False).values_list("image_id", flat=True))
    assert marked == {ids[(1, 0)]}
    assert ef.scan_source_url_changes(connection.connection) == 0  # idempotente
    with connection.cursor() as cur:
        assert ef.mark_stale(cur, [ids[(1, 0)], ids[(2, 0)]]) == 1  # solo las no marcadas
    assert ImageEmbedding.objects.count() == 4  # nunca borra


def _sa_session():
    from django.db import connection
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker

    s = connection.settings_dict
    url = f"postgresql+psycopg2://{s['USER']}:{s['PASSWORD']}@{s['HOST']}:{s['PORT']}/{s['NAME']}"
    engine = create_engine(url, connect_args={"client_encoding": "utf8"})
    return sessionmaker(bind=engine)(), engine


@pytest.mark.django_db(transaction=True)
def test_loader_marks_embeddings_of_rows_whose_photo_changes():
    """El loader, con su sesión de SQLAlchemy, marca antes del upsert (D-551); otra base del CDN no cuenta."""
    from saturation_engine.models import ImageEmbedding
    from saturation_engine.workers import loader

    ids, _ = _seed_db()
    ImageEmbedding.objects.update(stale_since=None)
    rows = loader._gallery_image_rows(1, [{"urlS3": "a/newer.jpg"}, {"urlS3": "a/2.jpg"}], datetime.now(timezone.utc).replace(tzinfo=None),
                                      cdn_base="https://img.test/")
    rows += loader._gallery_image_rows(3, [{"urlS3": "c/1.jpg"}], datetime.now(timezone.utc).replace(tzinfo=None), cdn_base="https://img.test/")
    session, engine = _sa_session()
    try:
        n = loader._mark_changed_image_embeddings(session, rows, datetime.now(timezone.utc).replace(tzinfo=None))
        session.commit()
    finally:
        session.close()
        engine.dispose()
    assert n == 1
    marked = set(ImageEmbedding.objects.filter(stale_since__isnull=False).values_list("image_id", flat=True))
    assert marked == {ids[(1, 0)]}


@pytest.mark.django_db(transaction=True)
def test_loader_marking_failure_does_not_break_the_load(monkeypatch):
    from saturation_engine.workers import loader

    session, engine = _sa_session()
    try:
        def boom(*a, **k):
            raise RuntimeError("sin columna stale_since")

        monkeypatch.setattr(ef, "mark_gallery_url_changes", boom)
        assert loader._mark_changed_image_embeddings(session, [{"product_id": 1, "position": 0, "url": "x"}],
                                                     None) == 0
        assert session.execute(__import__("sqlalchemy").text("SELECT 1")).scalar() == 1  # la sesión sigue viva
    finally:
        session.close()
        engine.dispose()


@pytest.mark.django_db
def test_fetch_pending_includes_marked_products_with_quota():
    from django.db import connection

    from saturation_engine.models import ImageEmbedding, Product, ProductImage
    from saturation_engine.workers import vectorizer as vec

    ids, mv = _seed_db()
    ImageEmbedding.objects.filter(image_id=ids[(1, 0)]).update(stale_since=T0)
    for pid in (4, 5, 6):  # nuevos, sin centroide
        Product.objects.create(product_id=pid, title=f"p{pid}")
        ProductImage.objects.create(product_id=pid, url=f"https://img.test/n/{pid}.jpg", position=0)
    conn = connection.connection

    def ids_of(limit, quota):
        return [p["product_id"] for p in vec._fetch_pending_products(conn, mv, limit, set(), stale_quota=quota)]

    assert ids_of(3, 0) == [4, 5, 6]  # sin cuota: como siempre
    assert ids_of(3, 1) == [1, 4, 5]  # la cuota va primero
    assert ids_of(10, 1) == [1, 4, 5, 6]
    p1 = vec._fetch_pending_products(conn, mv, 1, set(), stale_quota=1)[0]
    assert [(i["position"], i["stale"]) for i in p1["images"]] == [(0, True), (1, False)]
    assert vec.stale_quota(50, 0.25) == 13 and vec.stale_quota(50, 0) == 0 and vec.stale_quota(1, 0.25) == 1


# ----------------------------------------------------------------------------- vectorizador de punta a punta (sin red)
class _Resp:
    def __init__(self, status, body=b""):
        self.status, self._body = status, body

    async def read(self):
        return self._body

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc):
        return False


def _jpeg(seed):
    import io

    from PIL import Image

    buf = io.BytesIO()
    Image.fromarray(np.random.default_rng(seed).integers(0, 255, (300, 300, 3), dtype=np.uint8)).save(buf, "JPEG")
    return buf.getvalue()


class _Session:
    def __init__(self, dead=()):
        self.dead = set(dead)

    async def close(self):
        return None

    def get(self, url):
        return _Resp(404) if any(str(url).endswith(d) for d in self.dead) else _Resp(200, _jpeg(len(str(url))))


class _Gen:
    def encode_batch(self, images):
        images = list(images)
        v = np.random.default_rng(len(images)).standard_normal((len(images), 1152)).astype(np.float32)
        return v / np.linalg.norm(v, axis=1, keepdims=True)

    def stats(self):
        return {}


def _run_cycle(monkeypatch, products, dead=()):
    from django.db import connection

    from saturation_engine.workers import vectorizer as vec
    from saturation_engine.workers.vectorizer_components import image_downloader as dl
    from saturation_engine.workers.vectorizer_components.embedding_writer import EmbeddingWriter

    async def aenter(self):
        self._session = _Session(dead)
        return self

    monkeypatch.setattr(dl.ImageDownloader, "__aenter__", aenter)
    monkeypatch.setattr(dl, "image_url_candidates", lambda url: [url])
    s = connection.settings_dict
    writer = EmbeddingWriter(dict(dbname=s["NAME"], user=s["USER"], password=s["PASSWORD"], host=s["HOST"],
                                  port=s["PORT"]), model_version="fake-v1", freshness=True)
    runner = vec.CycleRunner()
    try:
        return runner.run(products, _Gen(), writer)
    finally:
        runner.close()
        writer.close()


@pytest.mark.django_db(transaction=True)
def test_vectorizer_refreshes_marked_images_and_the_centroid(monkeypatch):
    from django.db import connection

    from saturation_engine.models import ImageEmbedding, ProductEmbedding
    from saturation_engine.workers import vectorizer as vec

    ids, mv = _seed_db()
    ImageEmbedding.objects.filter(image_id=ids[(1, 0)]).update(stale_since=T0)
    pending = vec._fetch_pending_products(connection.connection, mv, 5, set(), stale_quota=5)
    connection.connection.commit()
    assert [p["product_id"] for p in pending] == [1]
    res = _run_cycle(monkeypatch, pending)
    assert res["succeeded_ids"] == [1] and res["stale_images_refreshed"] == 1
    e0 = ImageEmbedding.objects.get(image_id=ids[(1, 0)])
    assert e0.stale_since is None and e0.source_url == "https://img.test/a/new.jpg" and e0.processed_at > T0
    assert ImageEmbedding.objects.get(image_id=ids[(1, 1)]).source_url == "https://img.test/a/2.jpg"
    pe = ProductEmbedding.objects.get(product_id=1)
    assert pe.processed_at > T0 and pe.images_used == 2
    assert vec._fetch_pending_products(connection.connection, mv, 5, set(), stale_quota=5) == []
    connection.connection.commit()


@pytest.mark.django_db(transaction=True)
def test_vectorizer_keeps_the_mark_when_the_new_photo_cannot_be_downloaded(monkeypatch):
    from django.db import connection

    from saturation_engine.models import ImageEmbedding, ProductImage
    from saturation_engine.workers import vectorizer as vec

    ids, mv = _seed_db()
    ImageEmbedding.objects.filter(image_id=ids[(1, 0)]).update(stale_since=T0)
    pending = vec._fetch_pending_products(connection.connection, mv, 5, set(), stale_quota=5)
    connection.connection.commit()
    res = _run_cycle(monkeypatch, pending, dead=("a/new.jpg",))
    assert res["succeeded_ids"] == [] and res["stale_unrefreshed_products"] == 1  # el guardia de fallos lo cuenta
    assert ImageEmbedding.objects.get(image_id=ids[(1, 0)]).stale_since is not None

    # carrera: el loader cambia la URL entre la lectura del ciclo y la escritura → la marca se queda
    ProductImage.objects.filter(id=ids[(1, 0)]).update(url="https://img.test/a/newest.jpg")
    res = _run_cycle(monkeypatch, pending)
    e0 = ImageEmbedding.objects.get(image_id=ids[(1, 0)])
    assert e0.source_url == "https://img.test/a/new.jpg" and e0.stale_since is not None


def test_download_includes_marked_images_outside_the_selection(monkeypatch):
    """Una imagen marcada que image_selector no elige se re-vectoriza sin entrar al centroide."""
    from saturation_engine.workers import vectorizer as vec
    from saturation_engine.workers.vectorizer_components import image_downloader as dl

    async def aenter(self):
        self._session = _Session()
        return self

    monkeypatch.setattr(dl.ImageDownloader, "__aenter__", aenter)
    monkeypatch.setattr(dl, "image_url_candidates", lambda url: [url])
    imgs = [{"id": 100 + k, "product_id": 1, "position": k, "url": f"http://t/{k}.jpg", "stale": k == 1}
            for k in range(5)]  # selección [0, 2, 4]; la 1 está marcada

    async def run():
        async with dl.ImageDownloader() as d:
            return await vec._download_all_products([{"product_id": 1, "images": imgs}], d)

    grouped = asyncio.run(run())
    (pid, results), = grouped
    assert {r.image_id: r.for_centroid for r in results} == {100: True, 102: True, 104: True, 101: False}
    assert all(r.source_url == f"http://t/{r.image_id - 100}.jpg" for r in results)

    class W:
        rows, centroid_n = [], None

        def upsert_image_embeddings(self, rows):
            W.rows = list(rows)

        def upsert_product_centroid(self, pid, c, n):
            W.centroid_n = n

    stats = vec._vectorize_and_persist(grouped, _Gen(), W(), {1: {101}})
    vec._close_images(results)
    assert len(W.rows) == 4 and W.centroid_n == 3 and stats["succeeded_ids"] == [1]
    assert {r[0]: r[3] for r in W.rows}[101] == "http://t/1.jpg"


# ----------------------------------------------------------------------------- comando
@pytest.mark.django_db
def test_mark_stale_embeddings_command(tmp_path):
    from django.core.management import call_command

    from saturation_engine.models import ImageEmbedding, Product, ProductImage

    # 7: la fila cambió de foto después de vectorizarla (historial); 8: igual; 9: de mayo, reordenada (dup)
    for pid in (7, 8, 9):
        Product.objects.create(product_id=pid, title=f"p{pid}")
    rows = {(7, 0): "https://img.test/g/new.jpg", (8, 0): "https://img.test/h/1.jpg",
            (9, 0): "https://img.test/i/main.jpg", (9, 1): "https://img.test/i/main.jpg"}
    ids = {}
    for (pid, pos), url in rows.items():
        img = ProductImage.objects.create(product_id=pid, url=url, position=pos)
        ProductImage.objects.filter(id=img.id).update(created_at=T0 - 3000 * H)
        ids[(pid, pos)] = img.id
        when = T0 - 2000 * H if pid == 9 else T0 + H
        ImageEmbedding.objects.create(image=img, product_id=pid, embedding_visual=_vec(pid + pos),
                                      model_version="fake-v1", processed_at=when)
    _write(tmp_path, "raw_products_20260925_123336_20260925_123805.jsonl.gz",
           [_rec(7, "g/old.jpg"), _rec(8, "h/1.jpg")])
    _write(tmp_path, "raw_products_20260926_100000_deep_s0-1_20260926_100500.jsonl.gz",
           [_rec(7, "g/new.jpg"), _rec(9, "i/main.jpg")])
    out = tmp_path / "dry.json"
    call_command("mark_stale_embeddings", "--dry-run", "--history-dir", str(tmp_path), "--json-out", str(out),
                 stdout=StringIO())
    dry = json.loads(out.read_text(encoding="utf-8"))
    assert dry["to_mark"]["images"] == 2 and dry["written"] == 0
    assert dry["by_stratum"][ef.STALE_HISTORY]["images"] == 1
    assert dry["by_stratum"]["unknown:before_history|dup"]["images"] == 1
    assert ImageEmbedding.objects.filter(stale_since__isnull=False).count() == 0  # dry-run no escribe

    call_command("mark_stale_embeddings", "--apply", "--history-dir", str(tmp_path), "--json-out", str(out),
                 stdout=StringIO())
    marked = set(ImageEmbedding.objects.filter(stale_since__isnull=False).values_list("image_id", flat=True))
    assert marked == {ids[(7, 0)], ids[(9, 0)]}
    call_command("mark_stale_embeddings", "--apply", "--history-dir", str(tmp_path), "--json-out", str(out),
                 stdout=StringIO())
    again = json.loads(out.read_text(encoding="utf-8"))
    assert again["written"] == 0 and again["already_marked"] == 2  # idempotente
    assert ImageEmbedding.objects.count() == 4  # nada borrado

    ImageEmbedding.objects.update(stale_since=None)
    call_command("mark_stale_embeddings", "--apply", "--history-dir", str(tmp_path), "--limit-products", "1",
                 "--json-out", str(out), stdout=StringIO())
    assert json.loads(out.read_text(encoding="utf-8"))["written"] == 1
