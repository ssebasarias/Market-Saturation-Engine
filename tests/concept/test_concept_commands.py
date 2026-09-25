"""Management commands of concept-v2 against a real (test) PostgreSQL; LLM/embeddings mocked."""

from __future__ import annotations

import csv
import hashlib
import io
import json
import re

import numpy as np
import pytest
from django.core.management import call_command

from saturation_engine.models import Concept, Product, ProductConcept
from saturation_engine.services import concept_extractor as ce
from saturation_engine.services.concept_text import dedup_key

pytestmark = pytest.mark.django_db


# ------------------------------------------------------------------ fakes
def _card(title: str) -> dict:
    t = dedup_key(title)
    if "envio" in t:
        return dict(dominio_uso="no_producto", concepto="cobro de envío", tipo_objeto="cobro de envío",
                    es_producto_vendible=False, motivo_no_vendible="cobro")
    if "perro" in t:
        return dict(dominio_uso="mascotas", concepto="juguete de peluche para perro", tipo_objeto="juguete")
    if "termico" in t:
        return dict(dominio_uso="salud_bienestar", concepto="peluche térmico para cólicos", tipo_objeto="peluche")
    return dict(dominio_uso="juguetes_juegos", concepto="peluche de juguete", tipo_objeto="peluche")


class FakeExtractor:
    def __init__(self, model="fake:1b", fail_titles=()):
        self.model = model
        self.seen: list[str] = []
        self.fail_titles = set(fail_titles)

    def warm_up(self):
        return 0.0

    def extract(self, product):
        self.seen.append(product.title)
        if product.title in self.fail_titles:
            r = ce.failed_result("parse", self.model, "basura")
            r.stats = {"attempts": 2, "first_attempt_error": "parse", "eval_count": 10}
            return r
        base = {"funcion_principal": "f", "usuario_objetivo": "general", "marca_modelo": None,
                "es_combo": False, "es_producto_vendible": True, "motivo_no_vendible": None,
                "atributos_variante": {"color": None, "talla": None, "personaje": None, "cantidad": None,
                                       "otro": None}}
        base.update(_card(product.title))
        r = ce.result_from_obj(base, model=self.model)
        r.stats = {"attempts": 1, "first_attempt_error": None, "eval_count": 100, "total_duration_s": 1.0,
                   "batch_size": 1, "batch_fallback": False}
        return r

    def extract_batch(self, products):
        return [self.extract(p) for p in products]


def _vec_for(text: str, dim: int = 1024) -> np.ndarray:
    """Bag of hashed words: shared words -> high cosine (deterministic)."""
    v = np.zeros(dim, dtype=np.float32)
    for w in re.findall(r"\w+", text.lower()):
        v[int(hashlib.md5(w.encode()).hexdigest(), 16) % dim] += 1.0
    n = np.linalg.norm(v)
    return v / n if n else v


class FakeEmbedder:
    def __init__(self, *a, **k):
        self.calls = 0
        self.seconds = 0.0
        self.texts: list[str] = []

    def embed(self, texts):
        self.calls += 1
        self.texts.extend(texts)
        return np.stack([_vec_for(t) for t in texts])


@pytest.fixture
def fake_llm(monkeypatch):
    from saturation_engine.management.commands import extract_concepts as cmd

    holder = {}

    def factory(model):
        holder["ex"] = FakeExtractor(model=model, fail_titles=holder.get("fail", ()))
        return holder["ex"]

    monkeypatch.setattr(cmd, "make_extractor", factory)
    return holder


@pytest.fixture
def fake_embed(monkeypatch):
    from saturation_engine.management.commands import canonicalize_concepts, compare_concepts, propagate_concepts

    for mod in (canonicalize_concepts, propagate_concepts, compare_concepts):
        monkeypatch.setattr(mod, "make_embedder", lambda *a, **k: FakeEmbedder())


def _mk(pid, title, desc="", price=10000):
    return Product.objects.create(product_id=pid, title=title, description=desc, sale_price=price,
                                  raw_data={"categories": [{"name": "Jugueteria"}]})


def _run(name, *args):
    out = io.StringIO()
    call_command(name, *args, stdout=out)
    return out.getvalue()


# ------------------------------------------------------------------ extract_concepts
def test_extract_groups_titles_and_propagates(fake_llm):
    _mk(1, "Peluche Oso Suave", desc="corta")
    _mk(2, "peluche  oso suave!", desc="<p>descripción mucho más larga</p>")
    _mk(3, "ENVIO PRIORITARIO")
    out = _run("extract_concepts", "--model", "fake:1b")
    ex = fake_llm["ex"]
    assert len(ex.seen) == 2  # one call per title group
    assert "peluche  oso suave!" in ex.seen  # representative = longest description
    c1, c2, c3 = (ProductConcept.objects.get(product_id=i) for i in (1, 2, 3))
    assert c2.source == "LLM" and c1.source == "PROPAGATED_TITLE"
    assert c1.concepto == c2.concepto == "peluche de juguete"
    assert c1.raw_json["propagated_from"] == 2
    assert c3.dominio_uso == "no_producto" and c3.es_producto_vendible is False
    assert c3.model == "fake:1b" and c3.prompt_version == ce.PROMPT_VERSION
    metrics = json.loads(out.split("METRICS ", 1)[1])
    assert metrics["groups_llm"] == 2 and metrics["products_written"] == 3
    assert metrics["propagated_title"] == 1
    assert metrics["json_fail_first_attempt_rate"] == 0


def test_extract_limit_order_and_only_missing_resume(fake_llm):
    _mk(1, "Peluche Oso")
    _mk(2, "Peluche Oso")
    _mk(3, "Juguete peluche para perro")
    _run("extract_concepts", "--limit", "1")  # largest group first
    assert set(ProductConcept.objects.values_list("product_id", flat=True)) == {1, 2}
    _run("extract_concepts", "--only-missing")
    assert fake_llm["ex"].seen == ["Juguete peluche para perro"]
    # a new listing with an already-labelled title is completed without the LLM
    _mk(4, "PELUCHE OSO")
    out = _run("extract_concepts", "--only-missing")
    assert fake_llm["ex"].seen == []
    assert "[resume] 1" in out
    c4 = ProductConcept.objects.get(product_id=4)
    assert c4.source == "PROPAGATED_TITLE" and c4.concepto == "peluche de juguete"


def test_extract_only_missing_upgrades_knn_cards(fake_llm):
    _mk(1, "Peluche Oso")
    ProductConcept.objects.create(product_id=1, dominio_uso="juguetes_juegos", concepto="x",
                                  source="PROPAGATED_KNN")
    _run("extract_concepts", "--only-missing")
    assert fake_llm["ex"].seen == ["Peluche Oso"]
    card = ProductConcept.objects.get(product_id=1)
    assert card.source == "LLM" and card.concepto == "peluche de juguete"


def test_extract_failures_are_stored_and_retryable(fake_llm):
    _mk(1, "Cosa rara")
    fake_llm["fail"] = {"Cosa rara"}
    out = _run("extract_concepts")
    card = ProductConcept.objects.get(product_id=1)
    assert card.dominio_uso == "no_clasificado" and card.concepto == ""
    assert card.raw_json["_meta"]["error"] == "parse"
    metrics = json.loads(out.split("METRICS ", 1)[1])
    assert metrics["failed"] == 1 and metrics["json_fail_first_attempt_rate"] == 1.0
    _run("extract_concepts", "--only-missing")
    assert fake_llm["ex"].seen == []  # failures do not block/loop
    fake_llm["fail"] = set()
    _run("extract_concepts", "--retry-failed")
    assert fake_llm["ex"].seen == ["Cosa rara"]
    assert ProductConcept.objects.get(product_id=1).dominio_uso == "juguetes_juegos"


def test_extract_transport_failures_not_stored_and_abort(fake_llm, monkeypatch):
    for pid in range(1, 6):
        _mk(pid, f"Producto distinto {pid}")
    original = FakeExtractor.extract

    def timeout_extract(self, product):
        self.seen.append(product.title)
        r = ce.failed_result("timeout", self.model, "t")
        r.stats = {"attempts": 0, "first_attempt_error": "timeout"}
        return r

    monkeypatch.setattr(FakeExtractor, "extract", timeout_extract)
    out = _run("extract_concepts")
    assert ProductConcept.objects.count() == 0  # nothing stored for transport errors
    assert len(fake_llm["ex"].seen) == 3  # aborted after 3 in a row
    metrics = json.loads(out.split("METRICS ", 1)[1])
    assert metrics["stop"] == "ollama-no-disponible" and metrics["transport_fail_not_stored"] == 3
    monkeypatch.setattr(FakeExtractor, "extract", original)
    _run("extract_concepts", "--only-missing")
    assert ProductConcept.objects.count() == 5


def test_extract_warmup_failure_aborts_cleanly(fake_llm, monkeypatch):
    from django.core.management.base import CommandError

    _mk(1, "Peluche Oso")

    def bad_warm(self):
        raise ce.ExtractionError("timeout", "busy")

    monkeypatch.setattr(FakeExtractor, "warm_up", bad_warm)
    with pytest.raises(CommandError):
        _run("extract_concepts")
    assert ProductConcept.objects.count() == 0


def test_extract_ids_file_csv_out_and_batch(fake_llm, tmp_path):
    for pid, title in [(1, "Peluche Oso"), (2, "Peluche térmico cólicos"), (3, "Juguete para perro")]:
        _mk(pid, title)
    ids = tmp_path / "ids.txt"
    ids.write_text("1\n2  # comentario\n", encoding="utf-8")
    out_csv = tmp_path / "run.csv"
    _run("extract_concepts", "--ids-file", str(ids), "--csv-out", str(out_csv), "--batch-size", "2")
    assert ProductConcept.objects.count() == 0  # CSV mode never touches the table
    rows = list(csv.DictReader(out_csv.open(encoding="utf-8")))
    assert {int(r["product_id"]) for r in rows} == {1, 2}
    assert {r["dominio_uso"] for r in rows} == {"juguetes_juegos", "salud_bienestar"}
    # resume on CSV: nothing left to do
    _run("extract_concepts", "--ids-file", str(ids), "--csv-out", str(out_csv), "--only-missing")
    assert fake_llm["ex"].seen == []


def test_extract_max_minutes_zero_does_nothing(fake_llm):
    _mk(1, "Peluche Oso")
    out = _run("extract_concepts", "--max-minutes", "0")
    assert ProductConcept.objects.count() == 0
    assert '"stop": "max-minutes"' in out


def test_extract_plan_does_not_call_llm(fake_llm):
    _mk(1, "Peluche Oso")
    out = _run("extract_concepts", "--plan")
    assert "grupos_llm=1" in out and "ex" not in fake_llm


# ------------------------------------------------------------------ canonicalize / propagate / compare
def _seed_cards():
    specs = [
        (10, "Peluche oso de juguete", "juguetes_juegos", "peluche de juguete"),
        (11, "Peluche jirafa de juguete", "juguetes_juegos", "peluche de juguete"),
        (12, "Peluche conejo juguete", "juguetes_juegos", "peluche juguete"),
        (13, "Peluche para perro", "mascotas", "peluche de juguete"),
        (14, "Carro control remoto", "juguetes_juegos", "carro de control remoto"),
        (15, "Algo roto", "no_clasificado", ""),
        (16, "A053", "ropa_calzado", "sin identificar"),
    ]
    for pid, title, dom, conc in specs:
        _mk(pid, title)
        ProductConcept.objects.create(product_id=pid, dominio_uso=dom, concepto=conc, source="LLM",
                                      tipo_objeto="peluche", model="m", prompt_version="v")


def test_canonicalize_links_cards_and_is_idempotent(fake_embed, tmp_path):
    _seed_cards()
    cache = str(tmp_path / "c.npy")
    out = _run("canonicalize_concepts", "--cache", cache, "--threshold", "0.60")
    toy = Concept.objects.get(concept_key="juguetes_juegos|peluche-de-juguete")
    assert toy.n_products == 3
    assert set(toy.aliases) == {"peluche de juguete", "peluche juguete"}
    assert toy.embedding is not None and len(toy.embedding) == 1024
    assert Concept.objects.filter(concept_key="mascotas|peluche-de-juguete").exists()
    assert ProductConcept.objects.get(product_id=12).concept_key_id == "juguetes_juegos|peluche-de-juguete"
    assert ProductConcept.objects.get(product_id=15).concept_key_id is None
    assert ProductConcept.objects.get(product_id=16).concept_key_id is None  # sentinel never canonicalised
    assert not Concept.objects.filter(nombre_canonico="sin identificar").exists()
    assert "sin_identificar=1" in out
    assert "Top 40" in out
    before = sorted(Concept.objects.values_list("concept_key", "n_products"))
    _run("canonicalize_concepts", "--cache", cache, "--threshold", "0.60")
    assert sorted(Concept.objects.values_list("concept_key", "n_products")) == before


def test_propagate_assigns_only_confident_neighbours(fake_embed, tmp_path):
    _seed_cards()
    _run("canonicalize_concepts", "--cache", str(tmp_path / "c.npy"), "--threshold", "0.60")
    _mk(20, "Peluche oso de juguete grande")  # near-duplicate of seeds 10/11
    _mk(21, "Taladro percutor inalámbrico")  # nothing similar
    cache = str(tmp_path / "t.npy")
    dry = _run("propagate_concepts", "--cache", cache, "--min-sim", "0.80", "--floor", "0.5", "--dry-run")
    assert "DRY-RUN" in dry and not ProductConcept.objects.filter(product_id=20).exists()
    out = _run("propagate_concepts", "--cache", cache, "--min-sim", "0.80", "--floor", "0.5")
    card = ProductConcept.objects.get(product_id=20)
    assert card.source == "PROPAGATED_KNN"
    assert card.concept_key_id == "juguetes_juegos|peluche-de-juguete"
    assert card.concepto == "peluche de juguete"
    assert card.raw_json["best_sim"] >= 0.80
    assert not ProductConcept.objects.filter(product_id=21).exists()
    assert "asignados=1" in out
    assert Concept.objects.get(concept_key="juguetes_juegos|peluche-de-juguete").n_products == 4
    ev = _run("propagate_concepts", "--cache", cache, "--evaluate", "--min-sim", "0.5", "--floor", "0.3")
    assert "[evaluate]" in ev


def test_propagate_title_text_is_case_insensitive():
    from saturation_engine.management.commands.propagate_concepts import _title_text

    assert _title_text("ENVIO  PRIORITARIO") == _title_text("envio prioritario") == "envio prioritario"
    assert _title_text(None) == "(sin título)"


def test_propagate_replace_knn_revotes_and_drops_stale(fake_embed, tmp_path):
    _seed_cards()
    _run("canonicalize_concepts", "--cache", str(tmp_path / "c.npy"), "--threshold", "0.60")
    _mk(30, "Taladro percutor")
    ProductConcept.objects.create(product_id=30, dominio_uso="juguetes_juegos", concepto="peluche de juguete",
                                  source="PROPAGATED_KNN", concept_key_id="juguetes_juegos|peluche-de-juguete")
    cache = str(tmp_path / "t.npy")
    _run("propagate_concepts", "--cache", cache, "--min-sim", "0.80", "--floor", "0.5")
    assert ProductConcept.objects.filter(product_id=30).exists()  # untouched without the flag
    out = _run("propagate_concepts", "--cache", cache, "--min-sim", "0.80", "--floor", "0.5", "--replace-knn")
    assert not ProductConcept.objects.filter(product_id=30).exists()
    assert "[replace-knn] 1" in out


def test_compare_concepts_agreement_and_review_sheet(fake_embed, tmp_path):
    _seed_cards()
    other = tmp_path / "gemma.csv"
    with other.open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=["product_id", "dominio_uso", "concepto", "source"])
        w.writeheader()
        w.writerow({"product_id": 10, "dominio_uso": "juguetes_juegos", "concepto": "peluche de juguete", "source": "LLM"})
        w.writerow({"product_id": 13, "dominio_uso": "juguetes_juegos", "concepto": "peluche de juguete", "source": "LLM"})
    out_csv = tmp_path / "review.csv"
    out = _run("compare_concepts", "--b", str(other), "--label-a", "qwen3", "--label-b", "gemma3",
               "--out", str(out_csv), "--cache", str(tmp_path / "c.npy"))
    summary = json.loads(out.split("AGREEMENT ", 1)[1].splitlines()[0])
    assert summary["n"] == 2 and summary["dominio_acuerdo"] == 0.5
    rows = list(csv.DictReader(out_csv.open(encoding="utf-8-sig")))
    assert rows[0]["qwen3_dominio_uso"] == "juguetes_juegos" and "gemma3_concepto" in rows[0]
    assert {r["acuerdo_dominio"] for r in rows} == {"si", "no"}


def test_propagate_never_overwrites_a_card_written_while_it_ran(fake_embed, tmp_path, monkeypatch):
    """Review 2 (H-184): targets are chosen, then embedded for minutes; an LLM card stored for a
    target by a concurrent ``extract_concepts`` was replaced by a PROPAGATED_KNN copy."""
    from saturation_engine.management.commands import propagate_concepts

    _seed_cards()
    _run("canonicalize_concepts", "--cache", str(tmp_path / "c.npy"), "--threshold", "0.60")
    _mk(20, "Peluche oso de juguete grande")  # a propagate target (near-duplicate of seeds 10/11)

    class RacingEmbedder(FakeEmbedder):
        def embed(self, texts):
            if any("grande" in t for t in texts):  # the target batch: extraction lands meanwhile
                ProductConcept.objects.create(product_id=20, dominio_uso="mascotas", concepto="cama para perro",
                                              source="LLM", model="qwen3:8b", prompt_version="concept-v2.4")
            return super().embed(texts)

    monkeypatch.setattr(propagate_concepts, "make_embedder", lambda *a, **k: RacingEmbedder())
    out = _run("propagate_concepts", "--cache", str(tmp_path / "t.npy"), "--min-sim", "0.80", "--floor", "0.5")
    card = ProductConcept.objects.get(product_id=20)
    assert card.source == "LLM" and card.concepto == "cama para perro", out


def test_canonicalize_keeps_existing_keys_when_frequencies_change(fake_embed, tmp_path):
    """H-196: two more 'peluche juguete' cards used to move the key to ...|peluche-juguete and orphan
    ...|peluche-de-juguete (clusters_v2.concept_key is a text copy). The key now stays; --fresh-keys
    restores the old behaviour."""
    _seed_cards()
    cache = str(tmp_path / "c.npy")
    _run("canonicalize_concepts", "--cache", cache, "--threshold", "0.60")
    for pid in (40, 41, 42):
        _mk(pid, f"Peluche juguete {pid}")
        ProductConcept.objects.create(product_id=pid, dominio_uso="juguetes_juegos", concepto="peluche juguete",
                                      source="LLM", tipo_objeto="peluche", model="m", prompt_version="v")
    out = _run("canonicalize_concepts", "--cache", cache, "--threshold", "0.60")
    toy = Concept.objects.get(concept_key="juguetes_juegos|peluche-de-juguete")
    assert toy.n_products == 6 and toy.nombre_canonico == "peluche de juguete"
    assert not Concept.objects.filter(concept_key="juguetes_juegos|peluche-juguete").exists()
    assert ProductConcept.objects.get(product_id=42).concept_key_id == "juguetes_juegos|peluche-de-juguete"
    assert "claves_conservadas=1" in out
    _run("canonicalize_concepts", "--cache", cache, "--threshold", "0.60", "--fresh-keys")
    assert ProductConcept.objects.get(product_id=42).concept_key_id == "juguetes_juegos|peluche-juguete"


def test_extract_groups_are_built_in_product_id_order():
    """H-197: --order random --seed shuffled groups built from an unordered query."""
    from saturation_engine.management.commands.extract_concepts import Command

    for pid, title in ((30, "Zeta termo"), (10, "Alfa lampara"), (20, "Beta cojin")):
        _mk(pid, title)
    groups = Command()._load_groups(None)
    assert [members[0] for members in groups.values()] == [10, 20, 30]
