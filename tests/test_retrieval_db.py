"""DB tests for retrieval v2: embed_titles, build_candidate_pairs, enrich_candidate_pairs.

``image_hashes`` is created by migration 0004 (``ImageHash``); the "no hash
table" path is simulated with ``tables_hidden`` (rename inside the test
transaction) and hashes are inserted through the ORM.
"""

from __future__ import annotations

import urllib.error
import zlib
from decimal import Decimal
from io import StringIO

import numpy as np
import pytest
from django.core.management import call_command
from django.core.management.base import CommandError

from saturation_engine.services import retrieval as r
from saturation_engine.services import title_embeddings as te
from tests.optional_tables import tables_hidden


# ----------------------------------------------------------------------------- fakes
class FakeMiniLM:
    """Deterministic 384-d vectors: same text -> same vector; 'twin' texts share a base."""

    calls = 0

    def encode(self, texts, batch_size=256):
        FakeMiniLM.calls += 1
        return np.stack([_text_vec(t, 384) for t in texts])

    def info(self):
        return {"model": "fake-minilm", "device": "cpu"}


class FakeBge:
    def __init__(self, fail=False):
        self.fail = fail
        self.retries_used = 0

    def embed(self, texts):
        if self.fail:
            raise te.OllamaUnavailable("down")
        return np.stack([_text_vec(t, 1024) for t in texts])

    def info(self):
        return {"model": "fake-bge", "input": "title_clean", "digest": None}


def _seed(text: str) -> int:
    # zlib.crc32, not hash(): str hashes change per process (PYTHONHASHSEED), so the
    # fixture vectors -- and any tie between neighbours -- changed from run to run.
    return zlib.crc32(text.encode("utf-8"))


def _text_vec(text: str, dim: int) -> np.ndarray:
    # texts sharing their first word are close (cos ~0.9), others ~random
    base = np.random.default_rng(_seed(text.split()[0])).normal(size=dim)
    noise = np.random.default_rng(_seed(text)).normal(size=dim)
    v = base + 0.3 * noise
    return (v / np.linalg.norm(v)).astype(np.float32)


def _unit(v):
    v = np.asarray(v, dtype=np.float32)
    return v / np.linalg.norm(v)


# ----------------------------------------------------------------------------- fixtures
@pytest.fixture
def catalog(db):
    """6 listings: 101/102 same product (suppliers 1 and 2), 103 a variant of 101
    (supplier 1), 104 unrelated (supplier 3), 105 a shipping fee identical to 101,
    106 has no visual embedding but the same title_core as 104."""
    from saturation_engine.models import Product, ProductEmbedding, ProductImage, ImageEmbedding
    from saturation_engine.models.warehouse import Supplier

    sups = {i: Supplier.objects.create(supplier_id=i) for i in (1, 2, 3)}
    spec = [
        (101, 1, "Organizador de huevos x2", "organizador de huevos x2", "organizador de huevos", 20000, "PRODUCT"),
        (102, 2, "ORGANIZADOR DE HUEVOS", "organizador de huevos", "organizador de huevos", 25000, "PRODUCT"),
        (103, 1, "Organizador de huevos negro", "organizador de huevos negro", "organizador de huevos", 20000, "PRODUCT"),
        (104, 3, "Lampara luna", "lampara luna", "lampara luna", 50000, "PRODUCT"),
        (105, 3, "ENVIO PRIORITARIO", "envio prioritario", "envio prioritario", 1, "SHIPPING_FEE"),
        (106, 2, "Lampara Luna 3D", "lampara luna 3d", "lampara luna", None, "PRODUCT"),
    ]
    for pid, sup, title, clean, core, price, kind in spec:
        Product.objects.create(
            product_id=pid, supplier=sups[sup], title=title, title_clean=clean, title_core=core,
            sale_price=None if price is None else Decimal(price), listing_kind=kind,
        )
    rng = np.random.default_rng(7)
    egg = rng.normal(size=1152)
    lamp = rng.normal(size=1152)
    vis = {
        101: _unit(egg + 0.05 * rng.normal(size=1152)),
        102: _unit(egg + 0.05 * rng.normal(size=1152)),
        103: _unit(egg + 0.30 * rng.normal(size=1152)),
        104: _unit(lamp),
        105: _unit(egg + 0.01 * rng.normal(size=1152)),
    }
    for pid, v in vis.items():
        ProductEmbedding.objects.create(product_id=pid, embedding_visual=v, images_used=1)
    # galleries: 101 has 2 images (one identical to 102's), 102 has 1
    same_photo = _unit(rng.normal(size=1152))
    gallery = {101: [same_photo, _unit(rng.normal(size=1152))], 102: [same_photo], 104: [_unit(lamp)]}
    img_ids = {}
    for pid, vecs in gallery.items():
        for pos, v in enumerate(vecs):
            img = ProductImage.objects.create(product_id=pid, url=f"u{pid}-{pos}", position=pos, is_main=pos == 0)
            ImageEmbedding.objects.create(image=img, product_id=pid, embedding_visual=v)
            img_ids[(pid, pos)] = img.id
    return img_ids


def _embed(monkeypatch, fail_bge=False, *extra):
    from saturation_engine.management.commands import embed_titles as cmd

    monkeypatch.setattr(cmd, "get_minilm_encoder", lambda: FakeMiniLM())
    monkeypatch.setattr(cmd, "get_bge_embedder", lambda *a, **k: FakeBge(fail=fail_bge))
    out = StringIO()
    call_command("embed_titles", *extra, stdout=out, stderr=StringIO())
    return out.getvalue()


def _pairs():
    from saturation_engine.models import CandidatePair

    return {(p.pid_a, p.pid_b): p for p in CandidatePair.objects.all()}


# ----------------------------------------------------------------------------- embed_titles
@pytest.mark.django_db
def test_embed_titles_minilm_and_bge(catalog, monkeypatch):
    from saturation_engine.models import ProductTitleEmbedding

    _embed(monkeypatch)
    rows = {e.product_id: e for e in ProductTitleEmbedding.objects.all()}
    assert set(rows) == {101, 102, 103, 104, 105, 106}
    e = rows[101]
    assert e.text_used == "organizador de huevos x2"  # title_clean (keeps codes/quantities)
    assert e.text_used_bge == "organizador de huevos x2"
    assert len(e.emb_minilm) == 384 and len(e.emb_bge) == 1024
    assert abs(np.linalg.norm(e.emb_minilm) - 1) < 1e-5
    assert e.model_versions["minilm"]["model"] == "fake-minilm"
    assert e.model_versions["bge"]["model"] == "fake-bge"
    assert e.model_versions["minilm"]["input"] == "title_clean"
    # identical title_clean -> identical MiniLM vector; title_core is not embedded
    np.testing.assert_allclose(rows[104].emb_minilm, _text_vec("lampara luna", 384), rtol=1e-5)
    assert not np.allclose(rows[101].emb_minilm, rows[102].emb_minilm)


@pytest.mark.django_db
def test_embed_titles_only_missing_skips_done_rows_and_bge_failure_is_tolerated(catalog, monkeypatch):
    from saturation_engine.models import Product, ProductTitleEmbedding

    with pytest.raises(CommandError, match="Ollama no responde"):
        _embed(monkeypatch, True)  # bge down: MiniLM stays stored, the command fails (rc != 0)
    assert ProductTitleEmbedding.objects.count() == 6
    assert ProductTitleEmbedding.objects.filter(emb_bge__isnull=True).count() == 6

    FakeMiniLM.calls = 0
    Product.objects.filter(product_id=104).update(title_clean="lampara lunar")
    out = _embed(monkeypatch, False, "--only-missing")
    assert "'minilm_todo': 1" in out  # only the row whose title_clean changed
    assert "'bge_todo': 6" in out
    assert ProductTitleEmbedding.objects.filter(emb_bge__isnull=True).count() == 0
    assert ProductTitleEmbedding.objects.get(product_id=104).text_used == "lampara lunar"
    assert ProductTitleEmbedding.objects.get(product_id=104).text_used_bge == "lampara lunar"
    # model_versions keeps both keys after partial updates
    assert set(ProductTitleEmbedding.objects.get(product_id=101).model_versions) == {"minilm", "bge"}


@pytest.mark.django_db
def test_embed_titles_fails_when_ollama_unreachable_without_network(catalog, monkeypatch):
    """Real OllamaEmbedder with a faked transport: connection refused -> CommandError, nothing written for bge."""
    from saturation_engine.management.commands import embed_titles as cmd
    from saturation_engine.models import ProductTitleEmbedding

    def refuse(self, path, payload):
        raise urllib.error.URLError("[WinError 10061] connection refused")

    monkeypatch.setattr(te.OllamaEmbedder, "_post", refuse)
    monkeypatch.setattr(cmd, "get_minilm_encoder", lambda: FakeMiniLM())
    monkeypatch.setattr(cmd, "get_bge_embedder",
                        lambda keep_alive, timeout=1.0, retries=2: te.OllamaEmbedder(
                            keep_alive=keep_alive, max_retries=1, sleep=lambda s: None))
    monkeypatch.setattr(te.OllamaEmbedder, "info", lambda self: {"model": "bge-m3"})
    with pytest.raises(CommandError, match="Ollama no responde"):
        call_command("embed_titles", stdout=StringIO(), stderr=StringIO())
    assert ProductTitleEmbedding.objects.filter(emb_bge__isnull=False).count() == 0


@pytest.mark.django_db
def test_embed_titles_fails_when_nothing_written_with_pending(catalog, monkeypatch):
    from saturation_engine.management.commands import embed_titles as cmd

    monkeypatch.setattr(cmd.te, "update_bge", lambda *a, **k: 0)
    with pytest.raises(CommandError, match="ninguno"):
        _embed(monkeypatch)


def test_ollama_embedder_retries_with_backoff_then_succeeds():
    sleeps = []
    emb = te.OllamaEmbedder(base_url="http://x", max_retries=3, backoff=1.0, sleep=sleeps.append)
    calls = {"n": 0}

    def fake_post(path, payload):
        calls["n"] += 1
        if calls["n"] < 3:
            raise urllib.error.URLError("busy")
        return {"embeddings": [[3.0, 4.0]] * len(payload["input"])}

    emb._post = fake_post
    out = emb.embed(["a", "b"])
    assert sleeps == [1.0, 2.0]
    np.testing.assert_allclose(out, [[0.6, 0.8], [0.6, 0.8]], rtol=1e-6)


def test_ollama_embedder_gives_up():
    emb = te.OllamaEmbedder(base_url="http://x", max_retries=2, backoff=0.0, sleep=lambda s: None)

    def boom(path, payload):
        raise TimeoutError("slow")

    emb._post = boom
    with pytest.raises(te.OllamaUnavailable):
        emb.embed(["a"])


# ----------------------------------------------------------------------------- build
@pytest.mark.django_db
def test_build_candidate_pairs_end_to_end(catalog, monkeypatch):
    _embed(monkeypatch)
    out = StringIO()
    call_command(
        "build_candidate_pairs", "--k-visual", "5", "--k-title", "5", "--visual-min", "0.5",
        "--title-min", "0.5", stdout=out,
    )
    pairs = _pairs()
    assert all(a < b for a, b in pairs)
    assert not any(105 in k for k in pairs)  # shipping fee excluded (only sellable)

    p = pairs[(101, 102)]
    assert not p.same_supplier and p.supplier_a == 1 and p.supplier_b == 2
    assert "visual_knn" in p.lanes and "title_core_exact" in p.lanes
    assert "title_knn_minilm" in p.lanes and "title_knn_bge" in p.lanes
    assert p.lanes == sorted(p.lanes)
    assert p.visual_cos > 0.95
    assert p.title_core_equal and p.token_jaccard == 1.0
    assert 0.8 < p.title_cos_minilm < 0.999  # title_clean differs ("x2")
    assert p.price_ratio == pytest.approx(0.8)
    assert p.mutual_visual and p.rank_visual == 1
    assert p.mutual_title and p.rank_title == 1
    assert p.lane_ranks["visual_knn"] == [1, 1]
    # D-246: the build fills visual_max_img itself (shared photo); no image hashes yet -> NULL
    assert p.visual_max_img == pytest.approx(1.0, abs=1e-5) and p.phash_min_hamming is None
    assert p.build_version == r.BUILD_VERSION

    v = pairs[(101, 103)]  # same-supplier variant: kept and flagged
    assert v.same_supplier and "visual_knn" in v.lanes

    q = pairs[(104, 106)]  # exact title_core, 106 has no visual embedding and no price
    assert "title_core_exact" in q.lanes
    assert q.visual_cos is None and q.price_ratio is None and q.rank_visual is None

    # a second build without --rebuild refuses; with --rebuild replaces
    with pytest.raises(CommandError):
        call_command("build_candidate_pairs", stdout=StringIO())
    call_command("build_candidate_pairs", "--rebuild", "--no-same-supplier", "--visual-min", "0.5",
                 "--title-min", "0.5", stdout=StringIO())
    pairs = _pairs()
    assert (101, 102) in pairs and not any(p.same_supplier for p in pairs.values())


@pytest.mark.django_db
def test_build_python_api_signature_and_no_hash_table(catalog, monkeypatch):
    _embed(monkeypatch)
    with tables_hidden("image_hashes"):
        assert not r.image_hashes_available()
        res = r.build_candidate_pairs(k_visual=3, k_title=3, visual_min=0.5, title_min=0.5)
        assert r.enrich_phash() == {"skipped": "image_hashes table not found"}
    assert "phash" not in res.stats["lane_pairs"]
    assert res.stats["universe"] == 5
    assert len(res.merged) == len(res.signals["visual_cos"])


@pytest.mark.django_db
def test_build_keep_top_adds_first_neighbours_below_the_visual_floor(catalog, monkeypatch):
    # D-461 / D-510: with a floor no cosine reaches, only --visual-keep-top produces visual pairs
    _embed(monkeypatch)
    off = r.build_candidate_pairs(k_visual=3, k_title=3, visual_min=1.01, title_min=1.01, title_min_bge=1.01,
                                  include_same_supplier=False)
    assert off.stats["lane_pairs"].get("visual_knn", 0) == 0
    on = r.build_candidate_pairs(k_visual=3, k_title=3, visual_min=1.01, title_min=1.01, title_min_bge=1.01,
                                 include_same_supplier=False, visual_keep_top=1)
    n_vis = on.stats["lane_pairs"]["visual_knn"]
    assert n_vis > 0 and on.stats["visual_directed_cross_keep_top"] == on.stats["visual_directed_cross"]
    assert on.stats["lane_pairs"].get("title_knn_bge", 0) == 0  # the title lane keeps its floor
    ranks = on.signals["rank_visual"][on.merged.has_lane("visual_knn")]
    assert set(ranks.tolist()) == {1}  # every kept edge is somebody's neighbour no. 1
    both = r.build_candidate_pairs(k_visual=3, k_title=3, visual_min=1.01, title_min=1.01, title_min_bge=1.01,
                                   include_same_supplier=False, visual_keep_top=1, title_keep_top=1)
    assert both.stats["lane_pairs"]["title_knn_bge"] > 0


@pytest.mark.django_db
def test_build_with_empty_hash_table_skips_phash_lane(catalog, monkeypatch):
    _embed(monkeypatch)
    assert r.image_hashes_available()  # migration 0004, no rows yet
    res = r.build_candidate_pairs(k_visual=3, k_title=3, visual_min=0.5, title_min=0.5)
    assert "phash" not in res.stats["lane_pairs"] and res.stats["image_hashes"] == 0


# ----------------------------------------------------------------------------- enrich
@pytest.mark.django_db
def test_enrich_visual_max_img_and_phash(catalog, monkeypatch):
    _embed(monkeypatch)
    from saturation_engine.models import ImageHash, ProductImage

    call_command("build_candidate_pairs", "--visual-min", "0.5", "--title-min", "0.5", stdout=StringIO())

    def extra_image(pid, pos):
        return ProductImage.objects.create(product_id=pid, url=f"g{pid}-{pos}", position=pos).id

    hashes = [  # (product_id, image_id, phash_int, bytes)
        (101, catalog[(101, 0)], 0x0F0F0F0F0F0F0F0B, 50000),
        (101, catalog[(101, 1)], 0x123456789ABCDEF0, 50000),
        (102, catalog[(102, 0)], 0x0F0F0F0F0F0F0F03, 50000),
        # 104 and 106 share only generic images: a blank one (degenerate hash) and a tiny placeholder
        (104, extra_image(104, 1), -(2**63), 50000),
        (104, extra_image(104, 2), 0x00FF00FF00FF1234, 800),
        (106, extra_image(106, 0), -(2**63), 50000),
        (106, extra_image(106, 1), 0x00FF00FF00FF1234, 800),
    ]
    ImageHash.objects.bulk_create([
        ImageHash(image_id=img, product_id=pid, phash_int=h, phash=f"{h & (2**64 - 1):016x}", bytes=n)
        for pid, img, h, n in hashes
    ])
    out = StringIO()
    call_command("enrich_candidate_pairs", "--visual-max-img", "--phash", stdout=out)
    pairs = _pairs()
    p = pairs[(101, 102)]
    assert p.visual_max_img == pytest.approx(1.0, abs=1e-5)  # shared photo
    assert p.phash_min_hamming == 1
    assert pairs[(101, 103)].visual_max_img is None  # 103 has no gallery embeddings
    assert pairs[(104, 106)].phash_min_hamming is None  # only generic images in common
    # the phash lane now finds the pair on a rebuild
    call_command("build_candidate_pairs", "--rebuild", "--phash-max", "2", "--visual-min", "0.99",
                 "--title-min", "0.99", stdout=StringIO())
    p = _pairs()[(101, 102)]
    assert "phash" in p.lanes and p.phash_min_hamming == 1


@pytest.mark.django_db
def test_update_pair_column_skips_ids_reissued_by_a_rebuild(catalog, monkeypatch):
    """H-120: enrich loads (id, pid_a, pid_b), computes for minutes, then UPDATEs by id.
    A rebuild committed in between (TRUNCATE ... RESTART IDENTITY) hands the same ids
    to other pairs; the values must not land on those pairs."""
    from django.db import connection

    from saturation_engine.models import CandidatePair

    _embed(monkeypatch)
    with connection.cursor() as cur:  # sequences survive the rollback of earlier tests
        cur.execute("TRUNCATE candidate_pairs RESTART IDENTITY")
    call_command("build_candidate_pairs", "--visual-min", "0.5", "--title-min", "0.5", stdout=StringIO())
    ids, pa, pb = r.load_pairs()
    stale = {int(i): (int(a), int(b)) for i, a, b in zip(ids, pa, pb)}
    # concurrent rebuild with another pair set: ids restart at 1
    call_command("build_candidate_pairs", "--rebuild", "--no-same-supplier", "--visual-min", "0.5",
                 "--title-min", "0.5", stdout=StringIO())
    now = {p.id: (p.pid_a, p.pid_b) for p in CandidatePair.objects.all()}
    moved = [i for i in stale if i in now and now[i] != stale[i]]
    kept = [i for i in stale if now.get(i) == stale[i]]
    assert moved, "precondition: the rebuild re-issued some ids to other pairs"

    n = r.update_pair_column("visual_max_img", ids, np.full(len(ids), 0.25), "real", pa, pb)

    assert n == len(kept)
    for p in CandidatePair.objects.all():
        if p.visual_max_img is not None:
            assert stale.get(p.id) == (p.pid_a, p.pid_b)
    assert not CandidatePair.objects.filter(id__in=moved, visual_max_img__isnull=False).exists()


# ----------------------------------------------------------------------------- D-246: enrichment in the build
def _insert_hashes(catalog):
    """Hashes for the catalog: 101/102 share a near-identical photo (Hamming 1), 104/106 only
    generic images (blank hash, tiny placeholder); 103 has a hash but no image embedding."""
    from saturation_engine.models import ImageHash, ProductImage

    def extra_image(pid, pos):
        return ProductImage.objects.create(product_id=pid, url=f"g{pid}-{pos}", position=pos).id

    hashes = [  # (product_id, image_id, phash_int, bytes)
        (101, catalog[(101, 0)], 0x0F0F0F0F0F0F0F0B, 50000),
        (101, catalog[(101, 1)], 0x123456789ABCDEF0, 50000),
        (102, catalog[(102, 0)], 0x0F0F0F0F0F0F0F03, 50000),
        (103, extra_image(103, 0), 0x0F0F0F0F0F0F0F3B, 50000),
        (104, extra_image(104, 1), -(2**63), 50000),
        (104, extra_image(104, 2), 0x00FF00FF00FF1234, 800),
        (106, extra_image(106, 0), -(2**63), 50000),
        (106, extra_image(106, 1), 0x00FF00FF00FF1234, 800),
    ]
    ImageHash.objects.bulk_create([
        ImageHash(image_id=img, product_id=pid, phash_int=h, phash=f"{h & (2**64 - 1):016x}", bytes=n)
        for pid, img, h, n in hashes
    ])


def _signals():
    from saturation_engine.models import CandidatePair

    return {(p.pid_a, p.pid_b): (p.visual_max_img, p.phash_min_hamming, p.build_version)
            for p in CandidatePair.objects.all()}


@pytest.mark.django_db
@pytest.mark.parametrize("phash_max", ["0", "2"])  # 2: the pHash lane finds (101, 102) and keeps its distance
def test_enriched_build_equals_build_plus_enrich_command(catalog, monkeypatch, phash_max):
    _embed(monkeypatch)
    _insert_hashes(catalog)
    args = ("--visual-min", "0.5", "--title-min", "0.5", "--phash-max", phash_max)
    call_command("build_candidate_pairs", "--rebuild", "--no-enrich", *args, stdout=StringIO())
    assert all(v is None for v, _, _ in _signals().values())  # pre-D-246 behaviour
    call_command("enrich_candidate_pairs", "--visual-max-img", "--phash", stdout=StringIO())
    old = _signals()
    out = StringIO()
    call_command("build_candidate_pairs", "--rebuild", *args, stdout=out)
    new = _signals()
    assert "enrich (in memory, D-246)" in out.getvalue()
    assert new == old  # same pairs, same values (visual_max_img through float32 in both paths)
    assert new[(101, 102)][0] == pytest.approx(1.0, abs=1e-5) and new[(101, 102)][1] == 1
    assert new[(101, 103)][0] is None  # 103 has no gallery embeddings
    assert new[(101, 103)][1] is not None  # ... but it has a hash
    assert new[(104, 106)][1] is None  # only generic images in common
    # nothing left for the alternative path to fill but the pairs that have no data
    ids, _, _ = r.load_pairs("WHERE visual_max_img IS NULL")
    assert r.enrich_visual_max_img()["updated"] == 0 and len(ids) == sum(v is None for v, _, _ in new.values())


@pytest.mark.django_db
def test_enrich_build_in_memory_keeps_lane_distance_and_reports(catalog, monkeypatch):
    _embed(monkeypatch)
    _insert_hashes(catalog)
    res = r.build_candidate_pairs(k_visual=5, k_title=5, visual_min=0.5, title_min=0.5, phash_max=2)
    lane = res.signals["phash_min_hamming"].copy()
    info = r.enrich_build_in_memory(res)
    ph = res.signals["phash_min_hamming"]
    had = np.isfinite(lane)
    assert had.any() and np.array_equal(ph[had], lane[had])  # lane values untouched
    assert info["phash_min_hamming"]["from_lane"] == int(had.sum())
    assert info["phash_min_hamming"]["missing"] == int((~had).sum())
    assert info["visual_max_img"]["images"] == 4 and res.signals["visual_max_img"].dtype == np.float32
    assert {"enrich_visual_max_img", "enrich_phash", "enrich_total"} <= set(res.timings)
    assert res.stats["enrich"] is info


@pytest.mark.django_db
def test_build_version_option_and_stats(catalog, monkeypatch, tmp_path):
    import json

    _embed(monkeypatch)
    stats = tmp_path / "stats.json"
    call_command("build_candidate_pairs", "--visual-min", "0.5", "--title-min", "0.5", "--build-version", "rv2.2",
                 "--stats-json", str(stats), stdout=StringIO())
    versions = {v for _, _, v in _signals().values()}
    assert versions == {"rv2.2"}
    payload = json.loads(stats.read_text(encoding="utf-8"))
    assert payload["build_version"] == "rv2.2" and payload["enriched_in_build"] is True
    assert "enrich_total" in payload["timings"] and payload["stats"]["enrich"]["pairs"] == len(_signals())
    with pytest.raises(CommandError, match="build_version"):
        call_command("build_candidate_pairs", "--rebuild", "--build-version", "rv 2", stdout=StringIO())
    with pytest.raises(CommandError, match="build_version"):
        call_command("build_candidate_pairs", "--rebuild", "--build-version", "x" * 33, stdout=StringIO())


@pytest.mark.django_db
def test_dry_run_writes_nothing_and_needs_no_rebuild(catalog, monkeypatch):
    from saturation_engine.models import CandidatePair

    _embed(monkeypatch)
    CandidatePair.objects.create(pid_a=101, pid_b=102, build_version="old")
    out = StringIO()
    call_command("build_candidate_pairs", "--dry-run", "--visual-min", "0.5", "--title-min", "0.5", stdout=out)
    assert "dry run" in out.getvalue() and "enrich (in memory" in out.getvalue()
    assert list(CandidatePair.objects.values_list("build_version", flat=True)) == ["old"]


@pytest.mark.django_db
def test_iter_rows_blocks_are_transparent(catalog, monkeypatch):
    _embed(monkeypatch)
    res = r.build_candidate_pairs(k_visual=5, k_title=5, visual_min=0.5, title_min=0.5)
    r.enrich_build_in_memory(res)
    whole = list(r.iter_rows(res, "t", "rv9", block=10**6))
    assert len(whole) == len(res.merged) > 3
    assert list(r.iter_rows(res, "t", "rv9", block=2)) == whole
    assert list(r.iter_rows(res, "t", "rv9", block=1)) == whole
    assert all(row[-1] == "rv9" for row in whole)


def test_table_and_build_version_validation():
    assert r.check_build_version(" rv2.2 ") == "rv2.2"
    for bad in ("", "  ", "a b", "x" * 33):
        with pytest.raises(ValueError):
            r.check_build_version(bad)
    assert r._table("candidate_pairs") == "candidate_pairs"
    for bad in ("candidate_pairs; DROP TABLE x", "a.b", "", "1abc"):
        with pytest.raises(ValueError):
            r._table(bad)


@pytest.mark.django_db
def test_build_refuses_non_empty_table_before_computing(catalog, monkeypatch):
    from saturation_engine.models import CandidatePair

    CandidatePair.objects.create(pid_a=101, pid_b=102, build_version="old")

    def boom(*a, **k):
        raise AssertionError("the build must not be computed when it cannot be written")

    monkeypatch.setattr(r, "build_candidate_pairs", boom)
    with pytest.raises(CommandError, match="--rebuild"):
        call_command("build_candidate_pairs", stdout=StringIO())
    assert CandidatePair.objects.count() == 1


@pytest.mark.django_db
def test_score_candidate_pairs_names_the_builds_present(monkeypatch, tmp_path):
    """A rebuild named rv2.2 (D-241 follow-up) scored with the old default --pairs-build rv2.1 fails
    with a hint instead of scoring nothing."""
    import pandas as pd

    from saturation_engine.models import CandidatePair
    from saturation_engine.services.pair_scorer import features as F
    from saturation_engine.services.pair_scorer import predict as P

    CandidatePair.objects.create(pid_a=1, pid_b=2, build_version="rv2.2")
    (tmp_path / "model.txt").write_text("x")
    monkeypatch.setattr(P.Scorer, "load", classmethod(lambda cls, d: object()))
    monkeypatch.setattr(F, "load_pair_frame", lambda build: pd.DataFrame())
    with pytest.raises(CommandError, match=r"'rv2.1' is empty; builds in the table: \['rv2.2'\]"):
        call_command("score_candidate_pairs", "--version", "psx", "--model-dir", str(tmp_path), stdout=StringIO())
