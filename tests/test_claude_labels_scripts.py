"""Lotes para el anotador Claude, importación de sus etiquetas e informe de acuerdo (D-190…D-194).

* Puras: texto, fotos (Pillow, sesión HTTP falsa), registro del lote, CSV, κ de Cohen.
* Con BD: ``import_labels`` y los tres scripts ejecutados en el proceso (``main(argv)``) sobre los
  datos de ``V2Base`` (build ``cv2-test``), sin red (``--no-images``).
"""

from __future__ import annotations

import importlib.util
import io
import json
from pathlib import Path

import pytest
from django.utils import timezone

from saturation_engine.models import CandidatePair, PairDecision, PairJudgment, PairLabel, PairScore
from saturation_engine.services import claude_labels as cl
from saturation_engine.services import labels_common as lc
from tests.test_api_v2 import V2Base, create_candidate_pairs

ROOT = Path(__file__).resolve().parents[1]


def _script(name: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# =============================================================================
# Texto
# =============================================================================
def test_strip_html_and_short_description():
    raw = "<h2>FANTASÍAS &amp; más</h2><style>x{}</style><p>Contenido:&nbsp;30&nbsp;semillas<br>ok</p>"
    assert cl.strip_html(raw) == "FANTASÍAS & más Contenido: 30 semillas ok"
    assert cl.short_description(None, raw) == "FANTASÍAS & más Contenido: 30 semillas ok"
    assert cl.short_description("limpia", raw) == "limpia"
    long = "palabra " * 200
    out = cl.short_description(long)
    assert len(out) <= cl.DESCRIPTION_MAX and out.endswith("…") and "<" not in out
    assert cl.short_description(None, None) == ""


def test_categories_of():
    assert cl.categories_of([{"name": "Mascotas"}, {"name": "Hogar"}, {"name": "Mascotas"}]) == ["Mascotas", "Hogar"]
    assert cl.categories_of('[{"name": "Juguetería"}]') == ["Juguetería"]
    assert cl.categories_of(None) == [] and cl.categories_of("no json") == []


# =============================================================================
# Fotos
# =============================================================================
def _png(w=1000, h=600, mode="RGBA") -> bytes:
    from PIL import Image

    buf = io.BytesIO()
    Image.new(mode, (w, h), (255, 0, 0, 128) if mode == "RGBA" else (255, 0, 0)).save(buf, "PNG")
    return buf.getvalue()


def test_to_jpeg_resizes_and_flattens():
    from PIL import Image

    data = cl.to_jpeg(_png(), max_side=512, quality=80)
    im = Image.open(io.BytesIO(data))
    assert im.format == "JPEG" and im.mode == "RGB" and max(im.size) == 512 and im.size == (512, 307)
    small = Image.open(io.BytesIO(cl.to_jpeg(_png(100, 50, "RGB"), max_side=512)))
    assert small.size == (100, 50)  # nunca se agranda


def test_product_image_urls_dedupe_main_in_gallery():
    br = {"image": "https://cdn/x/Foto%20A.jpg",
          "gallery": ["https://cdn/x/Foto A.jpg", "https://cdn/x/b.jpg", None, "https://cdn/x/c.jpg",
                      "https://cdn/x/d.jpg"]}
    assert cl.product_image_urls(br) == [("main", "https://cdn/x/Foto%20A.jpg"), ("g1", "https://cdn/x/b.jpg"),
                                         ("g2", "https://cdn/x/c.jpg")]
    assert cl.product_image_urls({"image": None, "gallery": []}) == []
    assert cl.image_jobs({7: br})[0] == (7, "main", "https://cdn/x/Foto%20A.jpg")


class _Resp:
    def __init__(self, status, content=b""):
        self.status_code, self.content = status, content


class _Session:
    """Responde según la URL: lista de respuestas por URL (la última se repite)."""

    def __init__(self, plan):
        self.plan, self.calls = plan, []

    def get(self, url, timeout=None):
        self.calls.append(url)
        seq = self.plan.get(url, [_Resp(404)])
        r = seq.pop(0) if len(seq) > 1 else seq[0]
        if isinstance(r, Exception):
            raise r
        return r


def test_fetch_image_tries_the_encoded_variant_and_retries(tmp_path, monkeypatch):
    monkeypatch.setenv("IMAGE_CDN_BASE", "https://cdn.test/")
    raw = "https://cdn.test/p/1/Foto #1.png"
    as_is = "https://cdn.test/p/1/Foto%20#1.png"  # lo que pide el navegador: solo el espacio codificado
    quoted = "https://cdn.test/p/1/Foto%20%231.png"
    assert cl.url_variants(raw) == [as_is, quoted]
    # dominio de relleno del loader (H-216) → la base configurada
    assert cl.url_variants("https://cdn.example.com/p/2/x.jpg") == ["https://cdn.test/p/2/x.jpg"]
    s = _Session({as_is: [_Resp(403)], quoted: [ConnectionError("reset"), _Resp(503), _Resp(200, _png())]})
    ok, err, n = cl.fetch_image(raw, tmp_path / "main.jpg", s, sleep=lambda _: None)
    assert ok and err is None and n == 4  # 403 sin reintento, luego error de red, 503 y 200
    assert (tmp_path / "main.jpg").stat().st_size > 0

    s = _Session({})
    ok, err, n = cl.fetch_image("https://cdn.test/p/2/x.jpg", tmp_path / "x.jpg", s, sleep=lambda _: None)
    assert not ok and err == "HTTP 404" and not (tmp_path / "x.jpg").exists()


def test_download_images_uses_the_cache_and_reloads_when_the_url_changes(tmp_path):
    sessions = []

    def factory():
        s = _Session({"https://cdn.test/a.jpg": [_Resp(200, _png())], "https://cdn.test/b.jpg": [_Resp(200, _png())],
                      "https://cdn.test/gone.jpg": [_Resp(403)]})
        sessions.append(s)
        return s

    jobs = [(1, "main", "https://cdn.test/a.jpg"), (1, "g1", "https://cdn.test/gone.jpg"), (2, "main", "https://cdn.test/b.jpg")]
    res = cl.download_images(jobs, tmp_path, threads=8, session_factory=factory, sleep=lambda _: None)
    assert [(r.pid, r.name, r.ok, r.cached) for r in res] == [(1, "main", True, False), (1, "g1", False, False),
                                                              (2, "main", True, False)]
    assert len(sessions) <= cl.MAX_THREADS
    assert (tmp_path / "1" / "main.jpg.url").read_text(encoding="utf-8") == "https://cdn.test/a.jpg"
    again = cl.download_images(jobs[:1], tmp_path, session_factory=factory, sleep=lambda _: None)
    assert again[0].cached
    moved = cl.download_images([(1, "main", "https://cdn.test/b.jpg")], tmp_path, session_factory=factory,
                               sleep=lambda _: None)
    assert moved[0].ok and not moved[0].cached


# =============================================================================
# Registro del lote
# =============================================================================
def _enriched(ctx_fused=None):
    brief = lambda pid, sup: {"id": pid, "title": f"t{pid}", "title_core": f"c{pid}", "price": 1000.0,  # noqa: E731
                              "supplier_id": sup, "supplier": f"S{sup}", "image": f"https://cdn/{pid}.jpg",
                              "gallery": [f"https://cdn/{pid}-2.jpg"]}
    return {"key": "3-7", "pid_a": 3, "pid_b": 7, "origin": "candidate_pairs:gray", "a": brief(3, 1),
            "b": brief(7, 2), "judgments": [{"relation": "SAME"}], "claude_label": None,
            "signals": {"visual_cos": 0.9, "title_cos_minilm": 0.5, "phash_min_hamming": 6},
            "context": {"cluster_a": 10, "cluster_b": 10, "same_cluster": True, "band": None, "fused": ctx_fused,
                        "relation": "gray_zone"}}


def test_pair_record_fields_and_no_judge_leak():
    rec = cl.pair_record(_enriched(), "gray", {3: {"categories": ["Hogar"], "description": "d"}},
                         {3: ["/x/3/main.jpg"]})
    assert rec["pair_id"] == "3-7" and rec["origin"] == "candidate_pairs:gray" and rec["queue"] == "gray"
    assert rec["a"]["categories"] == ["Hogar"] and rec["a"]["description"] == "d"
    assert rec["a"]["image_paths"] == ["/x/3/main.jpg"] and rec["b"]["image_paths"] == []
    assert rec["a"]["supplier_name"] == "S1" and rec["a"]["image_urls"] == ["https://cdn/3.jpg", "https://cdn/3-2.jpg"]
    assert rec["signals"]["title_cos"] == 0.5 and rec["signals"]["phash_hamming"] == 6
    assert rec["signals"]["fused"] == pytest.approx(0.6 * 0.9 + 0.4 * 0.5)
    assert rec["context"]["share_cluster"] is True
    assert "judgments" not in rec and "p_same" not in json.dumps(rec) and "claude_label" not in rec  # D-193
    assert cl.pair_record(_enriched(0.77), "winners", {}, {})["signals"]["fused"] == 0.77


def test_exported_pair_keys(tmp_path):
    for batch, pairs in (("b01", [(7, 3), (1, 2)]), ("b02", [(4, 5)])):
        (tmp_path / batch).mkdir()
        (tmp_path / batch / "pairs.json").write_text(json.dumps([{"pid_a": a, "pid_b": b} for a, b in pairs]))
    assert cl.exported_pair_keys(tmp_path) == {(3, 7), (1, 2), (4, 5)}
    assert cl.exported_pair_keys(tmp_path, exclude_batch="b02") == {(3, 7), (1, 2)}
    assert cl.batch_origins([tmp_path / "b01"]) == {}


# =============================================================================
# CSV
# =============================================================================
def test_parse_labels_csv():
    text = ("﻿pair_id,pid_a,pid_b,label,confidence,reason,origin\n"
            "1-2,1,2,same,Alta,  misma   foto ,\n"
            "3-4,,,VARIANT,media,otro color,candidate_pairs:random\n"
            "5-6,5,7,SAME,alta,x,\n"
            "8-8,8,8,SAME,alta,x,\n"
            "9-10,9,10,MAYBE,alta,x,\n"
            "11-12,11,12,SAME,segura,x,\n"
            "13-14,13,14,SAME,alta,x,DROP TABLE\n"
            ",,,,,,\n"
            "x-y,,,SAME,alta,x,\n")
    rows, rejects = cl.parse_labels_csv(text)
    assert [(r.pid_a, r.pid_b, r.label, r.confidence, r.reason, r.origin) for r in rows] == [
        (1, 2, "SAME", "alta", "misma foto", None), (3, 4, "VARIANT", "media", "otro color", "candidate_pairs:random")]
    assert rows[0].notes == "[conf=alta] misma foto"
    assert [line for line, _ in rejects] == [4, 5, 6, 7, 8, 10]
    _, bad = cl.parse_labels_csv("a,b\n1,2\n")
    assert bad and "faltan columnas" in bad[0][1]


# =============================================================================
# Acuerdo (puro)
# =============================================================================
def test_binary_confidence_and_kappa():
    assert [cl.binary_of(x) for x in ("SAME", "variant", "DIFFERENT_MODEL", "DIFFERENT", "UNSURE", None)] == [
        1, 1, 0, 0, None, None]
    assert cl.confidence_of("[conf=media] algo") == "media" and cl.confidence_of("otra nota") is None
    assert cl.cohen_kappa([("A", "A"), ("B", "B")]) == pytest.approx(1.0)
    # ejemplo clásico: 20 SS, 5 SN, 10 NS, 15 NN -> po 0.70, pe 0.50, kappa 0.40
    pairs = [("S", "S")] * 20 + [("S", "N")] * 5 + [("N", "S")] * 10 + [("N", "N")] * 15
    assert cl.cohen_kappa(pairs) == pytest.approx(0.4)
    assert cl.cohen_kappa([]) is None and cl.cohen_kappa([("S", "S")] * 3) is None
    ag = cl.binary_agreement([(1, 1), (0, 1), (1, 0), (0, 0), (None, 1)])
    assert (ag.n, ag.agree, ag.tp, ag.tn, ag.fp, ag.fn, ag.rate) == (4, 2, 1, 1, 1, 1, 0.5)


# =============================================================================
# Con BD: importación y scripts
# =============================================================================
@pytest.mark.django_db
class ClaudeLabelScriptsTests(V2Base):
    def _rows(self, text):
        rows, rejects = cl.parse_labels_csv(text)
        assert not rejects, rejects
        return rows

    def test_import_labels_is_idempotent_and_keeps_humans(self):
        PairLabel.objects.create(pid_a=1, pid_b=2, label="DIFFERENT", source="HUMAN", labeled_by="dueño")
        csv_text = ("pair_id,pid_a,pid_b,label,confidence,reason\n"
                    "1-2,2,1,SAME,alta,misma foto\n"
                    "3-7,3,7,VARIANT,media,otra talla\n"
                    "4-424242,4,424242,SAME,alta,no existe\n")
        rows = self._rows(csv_text)
        dry = cl.import_labels(rows, origins={(1, 2): "candidate_pairs:gray"}, dry_run=True)
        assert (dry["creadas"], dry["rechazadas"]) == (2, 1) and PairLabel.objects.filter(source="CLAUDE").count() == 0
        s = cl.import_labels(rows, origins={(1, 2): "candidate_pairs:gray"})
        assert (s["creadas"], s["actualizadas"], s["sin_cambios"], s["rechazadas"], s["sin_origen"]) == (2, 0, 0, 1, 1)
        assert s["por_etiqueta"] == {"SAME": 1, "VARIANT": 1} and s["por_confianza"] == {"alta": 1, "media": 1}
        lab = PairLabel.objects.get(source="CLAUDE", pid_a=1, pid_b=2)
        assert (lab.label, lab.labeled_by, lab.notes, lab.origin) == (
            "SAME", lc.CLAUDE_LABELER, "[conf=alta] misma foto", "candidate_pairs:gray")
        assert PairLabel.objects.get(source="HUMAN").label == "DIFFERENT"  # la humana no se toca
        again = cl.import_labels(rows, origins={(1, 2): "candidate_pairs:gray"})
        assert (again["creadas"], again["actualizadas"], again["sin_cambios"]) == (0, 0, 2)
        # otra etiqueta sin origen: se actualiza y conserva la cola de la primera
        changed = cl.import_labels(self._rows("pid_a,pid_b,label,confidence,reason\n1,2,DIFFERENT,baja,dudoso\n"))
        assert changed["actualizadas"] == 1
        lab.refresh_from_db()
        assert (lab.label, lab.origin, lab.notes) == ("DIFFERENT", "candidate_pairs:gray", "[conf=baja] dudoso")
        assert PairLabel.objects.filter(source="CLAUDE").count() == 2

    def test_export_script_writes_pairs_and_manifest(self):
        create_candidate_pairs([(1, 2, 0.90, 0.9), (3, 7, 0.85, 1.0), (2, 6, 0.81, 0.4), (1, 8, 0.93, 0.8),
                                (4, 7, 0.88, 0.5), (3, 5, 0.86, 0.4)])
        PairLabel.objects.create(pid_a=3, pid_b=7, label="SAME", source="CLAUDE", labeled_by=lc.CLAUDE_LABELER)
        mod = _script("export_review_pairs")
        out = Path(self.enterContext(_tmpdir()))
        (out / "viejo").mkdir()
        (out / "viejo" / "pairs.json").write_text(json.dumps([{"pid_a": 2, "pid_b": 6}]))
        rc = mod.main(["--batch-id", "t1", "--out-dir", str(out), "--queues", "winners,gray,random",
                       "--per-queue", "5", "--no-images", "--seed", "3"])
        assert rc == 0
        recs = json.loads((out / "t1" / "pairs.json").read_text(encoding="utf-8"))
        keys = [r["pair_id"] for r in recs]
        assert len(keys) == len(set(keys))                   # una cola no repite pares de otra
        assert "3-7" not in keys and "2-6" not in keys        # etiqueta CLAUDE y otro lote excluidos
        assert {r["queue"] for r in recs} >= {"winners", "gray"}
        w = next(r for r in recs if r["queue"] == "winners")
        assert w["context"]["winner_rank"] in (1, 2) and w["origin"]
        assert set(w["a"]) >= {"title", "title_core", "price", "supplier_id", "supplier_name", "categories",
                               "description", "image_paths"}
        manifest = (out / "t1" / "manifest.md").read_text(encoding="utf-8")
        assert "| winners | 5 |" in manifest and "HUMAN, CLAUDE" in manifest
        # --exclude-labeled HUMAN vuelve a traer el par de Claude; sin excluir otros lotes, también 2-6
        mod.main(["--batch-id", "t2", "--out-dir", str(out), "--queues", "gray", "--per-queue", "5",
                  "--no-images", "--exclude-labeled", "HUMAN", "--no-skip-exported"])
        keys2 = {r["pair_id"] for r in json.loads((out / "t2" / "pairs.json").read_text(encoding="utf-8"))}
        assert {"3-7", "2-6"} <= keys2
        with pytest.raises(SystemExit):
            mod.parse_args(["--batch-id", "../x"])
        with pytest.raises(SystemExit):
            mod.parse_args(["--batch-id", "ok", "--exclude-labeled", "human;drop"])

    def test_import_script_and_agreement_report(self):
        out = Path(self.enterContext(_tmpdir()))
        (out / "b1").mkdir()
        (out / "b1" / "pairs.json").write_text(json.dumps([
            {"pid_a": 1, "pid_b": 2, "origin": "candidate_pairs:gray"},
            {"pid_a": 3, "pid_b": 7, "origin": "candidate_pairs:random"}]))
        csv_path = out / "labels.csv"
        csv_path.write_text("pair_id,pid_a,pid_b,label,confidence,reason\n1-2,1,2,SAME,alta,misma foto\n"
                            "3-7,3,7,DIFFERENT,media,otro modelo\n4-5,4,5,UNSURE,baja,foto genérica\n",
                            encoding="utf-8")
        imp = _script("import_claude_labels")
        assert imp.main([str(csv_path), "--batch-dir", str(out / "b1"), "--dry-run"]) == 0
        assert not PairLabel.objects.filter(source="CLAUDE").exists()
        assert imp.main([str(csv_path), "--batch-dir", str(out / "b1")]) == 0
        assert PairLabel.objects.filter(source="CLAUDE").count() == 3
        assert PairLabel.objects.get(source="CLAUDE", pid_a=3).origin == "candidate_pairs:random"
        bad = out / "bad.csv"
        bad.write_text("pair_id,pid_a,pid_b,label,confidence,reason\n1-2,1,2,MAYBE,alta,x\n", encoding="utf-8")
        assert imp.main([str(bad), "--strict"]) == 1

        # juez, scorer, decisiones del build y una humana para el informe
        now = timezone.now()
        PairJudgment.objects.create(pid_a=1, pid_b=2, mode="text", model="qwen3:8b", prompt_version="pj-v2",
                                    same_product=True, confidence=0.9, relation="SAME")
        PairJudgment.objects.create(pid_a=3, pid_b=7, mode="text", model="qwen3:8b", prompt_version="pj-v2",
                                    same_product=True, confidence=0.5, relation="SAME")  # < 0.7: no cuenta
        CandidatePair.objects.all().delete()
        create_candidate_pairs([(1, 2, 0.9, 0.9), (3, 7, 0.85, 1.0)])
        PairScore.objects.create(pid_a=1, pid_b=2, p_same=0.95, model_version="ps1", features_version="psf-v1",
                                 scored_at=now, pairs_build_version="test")
        PairScore.objects.create(pid_a=3, pid_b=7, p_same=0.001, model_version="ps1", features_version="psf-v1",
                                 scored_at=now, pairs_build_version="test")
        PairDecision.objects.create(pid_a=1, pid_b=2, band="ACCEPT", band_initial="GRAY", reason="HUMAN_SAME",
                                    band_source="CLAUDE", build_version="cv2-test")
        PairDecision.objects.create(pid_a=3, pid_b=7, band="REJECT", band_initial="GRAY", reason="LOW_SIGNAL",
                                    band_source="RULES", build_version="cv2-test")
        PairLabel.objects.create(pid_a=1, pid_b=2, label="VARIANT", source="HUMAN", labeled_by="tester")
        rep = _script("label_agreement_report")
        md = out / "acuerdo.md"
        assert rep.main(["--out", str(md), "--build", "cv2-test"]) == 0
        text = md.read_text(encoding="utf-8")
        assert "HUMAN 1, CLAUDE 3" in text
        assert "| `candidate_pairs:gray` | 1 | 0 | 0 | 0 | 1 |" in text
        assert "### CLAUDE: 1 de 3 pares tienen veredicto ≥ 0.7" in text and "**1/1 = 100.0 %**" in text
        assert "### CLAUDE: 2 de 3 pares con puntuación" in text and "**2/2 = 100.0 %**" in text
        assert "1 decididos por una etiqueta (apartados)" in text
        assert "### `tester` vs CLAUDE: 1 pares con las dos" in text and "κ no calculado (n = 1 < 20)" in text


def _tmpdir():
    import tempfile
    from contextlib import contextmanager

    @contextmanager
    def cm():
        with tempfile.TemporaryDirectory() as d:
            yield d

    return cm()
