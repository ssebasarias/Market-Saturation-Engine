"""Foto válida sin descarga (H-537, D-545…D-547 propuestas): detector SigLIP texto-imagen sobre los embeddings
guardados (``services/photo_content.py``), la tabla ``photo_content`` (``mark_photo_content``), el ajuste
(``fit_photo_detector``) y la regla ``exclude_non_product_photo`` de ``ranking-v4f``.

Los vectores de las pruebas son sintéticos (ejes de R^1152): no hace falta el modelo ni la red.
"""

from __future__ import annotations

import csv
import dataclasses
import json
import math
from datetime import timedelta

import numpy as np
import pytest
from django.core.management import CommandError, call_command
from django.utils import timezone

from saturation_engine.models import ImageEmbedding, PhotoContent, Product, ProductImage
from saturation_engine.services import photo_content as pc
from saturation_engine.services.winners_v2 import ranking as rk

from .test_winners_v2_ranking import BUILD, build, listing  # noqa: F401  (fixture)

DIM = pc.EMBED_DIM
MV = "siglip-so400m-patch14-384-fp16-v1"


def axis(i: int, sign: float = 1.0) -> list[float]:
    v = [0.0] * DIM
    v[i] = sign
    return v


def toy_detector(threshold: float = 0.0, version: str = "toy-v1") -> pc.PhotoDetector:
    # score = 10 * x[0] - 5: axis 0 -> 5 (not a product photo), axis 1 -> -5 (product photo)
    return pc.PhotoDetector(version=version, embedding_model_version=MV, direction=tuple(axis(0, 10.0)),
                            intercept=-5.0, threshold=threshold)


# =============================================================================
# pure
# =============================================================================
def test_detector_score_and_decision():
    det = toy_detector()
    assert det.score(axis(0)) == pytest.approx(5.0) and not det.is_product_photo(det.score(axis(0)))
    assert det.score(axis(1)) == pytest.approx(-5.0) and det.is_product_photo(det.score(axis(1)))
    assert det.is_product_photo(-0.001) and not det.is_product_photo(0.0)  # score >= threshold = not a product photo
    with pytest.raises(ValueError):
        det.score([1.0] * 3)


def test_detector_validation_and_round_trip():
    with pytest.raises(ValueError):
        pc.PhotoDetector(version="x", embedding_model_version=MV, direction=(1.0, 2.0), intercept=0.0, threshold=0)
    with pytest.raises(ValueError):
        pc.PhotoDetector(version="x", embedding_model_version=MV, direction=tuple([math.nan] * DIM), intercept=0.0,
                         threshold=0)
    det = dataclasses.replace(toy_detector(), prompts=(("logo", "a company logo", 0.5),), meta={"C": 0.1})
    back = pc.PhotoDetector.from_dict(json.loads(json.dumps(det.to_dict())))
    assert back == det and back.meta == {"C": 0.1} and back.prompts == (("logo", "a company logo", 0.5),)


def test_vector_literal():
    assert pc.vector_literal([1.0, -0.5, 1e-12]) == "[1,-0.5,1e-12]"
    assert pc.vector_literal([0.123456789123]) == "[0.123456789]"


def test_shipped_detector():
    det = pc.load_detector()
    assert det.version == pc.DEFAULT_DETECTOR == "foto-siglip-lr-v1" and pc.DEFAULT_DETECTOR in pc.available_detectors()
    assert det.embedding_model_version == MV and len(det.direction) == DIM and det.threshold == 4.0
    classes = {c for c, _t, _w in det.prompts}
    assert {"product", "logo", "screenshot", "private", "text", "blank", "unavailable"} <= classes
    # the prompts of the detector are the versioned prompt set, in order
    prompts = json.loads((pc.DETECTOR_DIR / "prompts" / "prompts-v1.json").read_text(encoding="utf-8"))
    assert [[c, t] for c, t, _w in det.prompts] == prompts
    assert det.meta["cv"]["auc"] > 0.95 and det.meta["labels"]["n"] >= 500
    with pytest.raises(ValueError):
        pc.load_detector("no-existe")


# =============================================================================
# database: photo_content
# =============================================================================
def _image(pid: int, pos: int, vec: list[float], *, processed=None) -> ProductImage:
    img = ProductImage.objects.create(product_id=pid, url=f"colombia/products/{pid}/{pos}.jpg", position=pos,
                                      is_main=pos == 0)
    ImageEmbedding.objects.create(image=img, product_id=pid, embedding_visual=vec, model_version=MV,
                                  processed_at=processed or timezone.now())
    return img


@pytest.fixture
def photos(build):  # noqa: F811
    # 101 (A): a logo and a real photo -> has a real photo; 103 (C): only a logo -> no real photo;
    # 104 (D): only a real photo; 102 (B): no classified image at all
    ProductImage.objects.filter(product_id=101).delete()
    imgs = {"a_logo": _image(101, 0, axis(0)), "a_real": _image(101, 1, axis(1)),
            "c_logo": _image(103, 0, axis(0)), "d_real": _image(104, 0, axis(1))}
    # an embedding of another model is never classified
    other = ProductImage.objects.create(product_id=106, url="colombia/products/106/0.jpg", position=0, is_main=True)
    ImageEmbedding.objects.create(image=other, product_id=106, embedding_visual=axis(0), model_version="otro-modelo")
    return imgs


def test_mark_images_is_idempotent_and_follows_the_embedding(photos):
    det = toy_detector()
    first = pc.mark_images(det, chunk=1000)
    assert first["pending"] == 4 and first["written"] == 4
    rows = {r.image_id: r for r in PhotoContent.objects.filter(detector_version="toy-v1")}
    assert set(rows) == {i.pk for i in photos.values()}
    assert not rows[photos["a_logo"].pk].is_product_photo and rows[photos["a_logo"].pk].score == pytest.approx(5.0)
    assert rows[photos["a_real"].pk].is_product_photo and rows[photos["a_real"].pk].product_id == 101
    assert rows[photos["a_real"].pk].embedding_model_version == MV
    # second run: nothing to do
    assert pc.mark_images(det)["written"] == 0
    # the vectorizer re-embeds an image: only that one is classified again
    e = ImageEmbedding.objects.get(image=photos["d_real"])
    e.embedding_visual, e.processed_at = axis(0), timezone.now() + timedelta(seconds=5)
    e.save()
    again = pc.mark_images(det)
    assert again["pending"] == 1 and again["written"] == 1
    assert not PhotoContent.objects.get(image=photos["d_real"], detector_version="toy-v1").is_product_photo
    # dry run counts, writes nothing; rescore rewrites every row
    assert pc.mark_images(det, rescore=True, dry_run=True)["written"] == 0
    assert pc.mark_images(dataclasses.replace(det, threshold=10.0), rescore=True)["written"] == 4
    assert PhotoContent.objects.filter(detector_version="toy-v1", is_product_photo=True).count() == 4
    # an embedding that disappears leaves no stale row
    ImageEmbedding.objects.filter(image=photos["c_logo"]).delete()
    assert pc.mark_images(det)["orphans_deleted"] == 1
    assert not PhotoContent.objects.filter(image=photos["c_logo"]).exists()


def test_versions_do_not_mix(photos):
    pc.mark_images(toy_detector())
    pc.mark_images(toy_detector(threshold=10.0, version="toy-v2"))
    assert PhotoContent.objects.filter(detector_version="toy-v1").count() == 4
    assert pc.products_without_real_photo([101, 103, 104], "toy-v1") == {103}
    assert pc.products_without_real_photo([101, 103, 104], "toy-v2") == set()


def test_products_without_real_photo_and_summary(photos):
    pc.mark_images(toy_detector())
    # 101 has a logo and a real photo; 102 has nothing classified: neither is judged "without a real photo"
    assert pc.products_without_real_photo([101, 102, 103, 104], "toy-v1") == {103}
    assert pc.products_without_real_photo([101, 103], "toy-v1", chunk=1) == {103}
    assert pc.products_without_real_photo([], "toy-v1") == set()
    s = pc.summary("toy-v1")
    assert s == {"detector": "toy-v1", "images": 4, "images_not_product": 2, "products": 3,
                 "products_without_real_photo": 1}


def test_mark_photo_content_command_with_the_shipped_detector(photos, tmp_path):
    det = pc.load_detector()
    v = np.array(det.direction)
    ImageEmbedding.objects.filter(image=photos["c_logo"]).update(embedding_visual=list(v / np.linalg.norm(v)))
    ImageEmbedding.objects.filter(image=photos["d_real"]).update(embedding_visual=list(-v / np.linalg.norm(v)))
    call_command("mark_photo_content", "--dry-run")
    assert not PhotoContent.objects.exists()
    out = tmp_path / "mark.json"
    call_command("mark_photo_content", "--json-out", str(out))
    rows = {r.image_id: r for r in PhotoContent.objects.filter(detector_version=det.version)}
    assert len(rows) == 4
    assert not rows[photos["c_logo"].pk].is_product_photo and rows[photos["d_real"].pk].is_product_photo
    assert rows[photos["c_logo"].pk].score == pytest.approx(float(np.linalg.norm(v)) + det.intercept, rel=1e-5)
    data = json.loads(out.read_text(encoding="utf-8"))
    assert data["mark"]["written"] == 4 and data["summary"]["images"] == 4
    call_command("mark_photo_content", "--summary")
    with pytest.raises(CommandError):
        call_command("mark_photo_content", "--detector", "no-existe")


def test_fit_photo_detector_command(photos, tmp_path):
    # three prompts on the axes; images: logos on axis 0, real photos on axis 1 (+ a little of axis 2)
    for k in range(6):
        _image(105, 10 + k, axis(0))
        _image(106, 20 + k, list(np.array(axis(1)) * 0.8 + np.array(axis(2)) * 0.6))
    ids = list(ImageEmbedding.objects.filter(model_version=MV).values_list("image_id", "embedding_visual"))
    prompts = tmp_path / "prompts.json"
    prompts.write_text(json.dumps([["logo", "a company logo"], ["product", "a photo of a product"],
                                   ["product", "a photo of an object"]]), encoding="utf-8")
    npz = tmp_path / "text.npz"
    np.savez(npz, emb=np.array([axis(0), axis(1), axis(2)], dtype=np.float32),
             texts=np.array(["a company logo", "a photo of a product", "a photo of an object"]), dtype="float32",
             scale=100.0, bias=-10.0)
    labels = tmp_path / "labels.csv"
    with open(labels, "w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["image_id", "label", "source"])
        for iid, vec in ids:
            w.writerow([iid, "N" if vec[0] > 0.5 else "P", "t"])
        w.writerow([999999, "N", "t"])  # no embedding: ignored
        w.writerow([ids[0][0], "A", "t"])  # ambiguous: ignored (the first row of the id wins as N/P)
    out = tmp_path / "det.json"
    call_command("fit_photo_detector", "--detector", "toy-fit", "--prompts", str(prompts), "--labels", str(labels),
                 "--text-embeddings", str(npz), "--threshold", "0", "--folds", "2", "--out", str(out))
    det = pc.PhotoDetector.from_dict(json.loads(out.read_text(encoding="utf-8")))
    assert det.version == "toy-fit" and det.threshold == 0.0 and det.meta["logit_scale"] == 100.0
    assert [c for c, _t, _w in det.prompts] == ["logo", "product", "product"]
    assert det.meta["labels"]["n"] == len(ids) and det.meta["labels"]["n_not_product"] == 8
    # the collapsed vector separates the two kinds and weighs the logo prompt up
    assert det.prompts[0][2] > 0 > det.prompts[1][2]
    assert not det.is_product_photo(det.score(axis(0)))
    assert det.is_product_photo(det.score(list(np.array(axis(1)) * 0.8 + np.array(axis(2)) * 0.6)))
    with pytest.raises(CommandError):  # prompts that do not match the .npz
        prompts.write_text(json.dumps([["logo", "otra"], ["product", "b"], ["product", "c"]]), encoding="utf-8")
        call_command("fit_photo_detector", "--detector", "x", "--prompts", str(prompts), "--labels", str(labels),
                     "--text-embeddings", str(npz), "--out", str(tmp_path / "x.json"))


# =============================================================================
# ranking-v4f: exclude_non_product_photo
# =============================================================================
V4 = rk.get_ranking(rk.RANKING_V4)
V4F = rk.get_ranking(rk.RANKING_V4F)


def test_ranking_v4f_config_is_v4_plus_the_photo_rule():
    cfg = rk.get_ranking("ranking-v4f")
    assert cfg["version"] == "ranking-v4f" and cfg == V4F
    g = cfg["gate"]
    assert g.pop("exclude_non_product_photo") is True and g.pop("photo_detector") == pc.DEFAULT_DETECTOR
    assert g == V4["gate"] and cfg["order"] == V4["order"]
    # the existing versions do not carry the key at all (their configs are unchanged)
    for v in (rk.RANKING_V2, rk.RANKING_V2M, rk.RANKING_V3, rk.RANKING_V4):
        assert "exclude_non_product_photo" not in rk.get_ranking(v)["gate"]


def _feats(listings, cfg):
    return rk.ValueFeatures(cluster_id=1, canonical_title="tenis puma deportivos hombre", representative_product_id=1,
                            listings=listings, representative_kind="PRODUCT").finalize(cfg)


def test_a_listing_without_a_real_photo_fails_sin_foto_only_with_the_flag():
    logo = listing(1, url="https://x/1/logo.png")
    logo = dataclasses.replace(logo, photo_not_product=True)
    f4, f4f = _feats([logo], V4), _feats([logo], V4F)
    assert f4.photo_status == rk.PHOTO_OK and f4.n_photo_not_product is None
    assert rk.REASON_PHOTO not in rk.value_gate(f4, V4)
    assert f4f.photo_status == rk.PHOTO_NOT_PRODUCT and f4f.n_photo_not_product == 1
    assert rk.REASON_PHOTO in rk.value_gate(f4f, V4F) and f4f.image_url is None
    # gate values: the new key only for ranking-v4f
    assert "photo_not_product" not in rk.gate_values(f4) and rk.gate_values(f4f)["photo_not_product"] == 1


def test_one_listing_with_a_real_photo_keeps_the_cluster_and_is_the_one_shown():
    logo = dataclasses.replace(listing(1, url="https://x/1/logo.png"), photo_not_product=True)
    real = listing(2, url="https://x/2/real.jpg", supplier=2)
    f = _feats([logo, real], V4F)
    assert f.photo_status == rk.PHOTO_OK and f.image_url == "https://x/2/real.jpg" and f.n_photo_not_product == 1
    assert rk.REASON_PHOTO not in rk.value_gate(f, V4F)


def test_placeholder_and_not_product_together():
    ph = dataclasses.replace(listing(1, url="https://x/1/privado.png"), photo_placeholder=True)
    logo = dataclasses.replace(listing(2, url="https://x/2/logo.png", supplier=2), photo_not_product=True)
    assert _feats([ph], V4F).photo_status == rk.PHOTO_PLACEHOLDER  # only placeholders: the D-332 status
    assert _feats([ph, logo], V4F).photo_status == rk.PHOTO_NOT_PRODUCT
    assert _feats([ph, logo], V4).photo_status == rk.PHOTO_OK  # ranking-v4 sees the logo as a photo


def test_rank_build_v4f_keeps_the_demand_tie_break():
    a = _feats([listing(1)], V4F)
    b = dataclasses.replace(_feats([listing(2)], V4F), cluster_id=2)
    a.demand_rotation, a.demand_users, b.demand_rotation, b.demand_users = 0.0, 0, 30.0, 2
    rows = rk.rank_build([rk.RankInput(1, True, 0.99), rk.RankInput(2, True, 0.99)], {1: a, 2: b}, V4F)
    by = {r.cluster_id: r for r in rows}
    assert by[2].rank_v2 == 1 and by[1].rank_v2 == 2 and by[1].breakdown["version"] == "ranking-v4f"


def test_load_value_features_reads_photo_content(photos):
    det = toy_detector(version=pc.DEFAULT_DETECTOR)  # the version ranking-v4f reads
    pc.mark_images(det)
    fs = rk.load_value_features(BUILD, cfg=V4F)
    by_pid = {f.representative_product_id: f for f in fs.values()}
    a, c, d = by_pid[101], by_pid[103], by_pid[104]
    assert c.photo_status == rk.PHOTO_NOT_PRODUCT and rk.REASON_PHOTO in rk.value_gate(c, V4F)
    assert a.photo_status != rk.PHOTO_NOT_PRODUCT and a.n_photo_not_product == 0
    assert d.n_photo_not_product == 0
    # ranking-v4 does not read photo_content
    fs4 = rk.load_value_features(BUILD, cfg=V4)
    assert {f.representative_product_id: f for f in fs4.values()}[103].photo_status != rk.PHOTO_NOT_PRODUCT


def test_score_winners_v2_ranking_v4f(photos):
    from saturation_engine.models import WinnerV2

    from .test_winners_v2_ranking import _score

    pc.mark_images(toy_detector(version=pc.DEFAULT_DETECTOR))
    _score(ranking="ranking-v4f")
    w = {x.cluster.representative_product_id: x for x in WinnerV2.objects.filter(build_version=BUILD)
         .select_related("cluster")}
    c = w[103]
    assert c.ranking_version == "ranking-v4f" and c.is_candidate
    assert rk.REASON_PHOTO in c.ranking_breakdown["gate"]["failed"]
    assert c.ranking_breakdown["gate"]["values"]["photo_status"] == rk.PHOTO_NOT_PRODUCT
    assert c.ranking_breakdown["gate"]["values"]["photo_not_product"] == 1
    assert Product.objects.filter(pk=103).exists()
