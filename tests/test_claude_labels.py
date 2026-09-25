"""Fuente de etiquetas CLAUDE (D-190…D-192): precedencia HUMAN > CLAUDE en cada consumidor,
UNSURE ignorado, la cola humana no excluye pares de Claude y los conteos por fuente.

* Puras: ``labels_common`` (precedencia), bandas del clusterizador, etiquetas del scorer.
* Con BD: ``clustering_v2.data.load_human_labels``, ``winners_v2.scoring._human_verdicts`` y la API
  de revisión / resumen (reutiliza ``V2Base`` de ``test_api_v2``).
"""

from __future__ import annotations

import pytest

from saturation_engine.models import PairLabel
from saturation_engine.services import labels_common as lc
from saturation_engine.services.clustering_v2 import bands as b
from saturation_engine.services.pair_scorer import features as F
from saturation_engine.services.pair_scorer import labels as L
from saturation_engine.views.v2.common import OptionalTables
from saturation_engine.views.v2.review import queue_pairs, random_pairs
from tests.test_api_v2 import V2Base, create_candidate_pairs


# =============================================================================
# labels_common (puro)
# =============================================================================
def test_model_constants_match_the_shared_module():
    assert PairLabel.SOURCE_HUMAN == lc.SOURCE_HUMAN
    assert PairLabel.SOURCE_CLAUDE == lc.SOURCE_CLAUDE == "CLAUDE"
    assert lc.TRUSTED_LABEL_SOURCES == ("HUMAN", "CLAUDE")  # el orden es la precedencia
    assert PairLabel.SOURCE_LLM not in lc.TRUSTED_LABEL_SOURCES


def test_human_wins_over_claude_regardless_of_recency():
    # las filas ya vienen «una por par y fuente»; el orden de llegada no importa
    rows = [(1, 2, "CLAUDE", "SAME"), (1, 2, "HUMAN", "DIFFERENT"),
            (3, 4, "CLAUDE", "VARIANT"),
            (6, 5, "HUMAN", "SAME")]
    out = lc.resolve_trusted(rows)
    assert out[(1, 2)] == ("DIFFERENT", "HUMAN")
    assert out[(3, 4)] == ("VARIANT", "CLAUDE")
    assert out[(5, 6)] == ("SAME", "HUMAN")  # clave canónica


def test_unsure_is_ignored_and_does_not_hide_the_next_source():
    rows = [(1, 2, "HUMAN", "UNSURE"), (1, 2, "CLAUDE", "SAME"),
            (3, 4, "HUMAN", "SAME"), (3, 4, "CLAUDE", "UNSURE"),
            (5, 6, "CLAUDE", "UNSURE"),
            (7, 8, "HUMAN", "unsure"), (7, 8, "CLAUDE", "UNSURE")]
    out = lc.resolve_trusted(rows)
    assert out[(1, 2)] == ("SAME", "CLAUDE")
    assert out[(3, 4)] == ("SAME", "HUMAN")
    # sin ninguna decisiva se conserva UNSURE (las bandas y el scorer ya lo ignoran), de la fuente más confiable
    assert out[(5, 6)] == ("UNSURE", "CLAUDE")
    assert out[(7, 8)] == ("UNSURE", "HUMAN")


def test_untrusted_sources_and_self_pairs_are_dropped():
    out = lc.resolve_trusted([(1, 2, "LLM", "SAME"), (3, 3, "HUMAN", "SAME"), (4, 5, "CLAUDE", "DIFFERENT")])
    assert out == {(4, 5): ("DIFFERENT", "CLAUDE")}
    assert lc.count_by_source({(1, 2): ("SAME", "HUMAN"), (3, 4): ("SAME", "CLAUDE"),
                               (5, 6): ("DIFFERENT", "CLAUDE")}) == {"CLAUDE": 2, "HUMAN": 1}


def test_pick_by_precedence_with_custom_values():
    decisive = lambda v: v in ("S", "D")  # noqa: E731
    assert lc.pick_by_precedence({"CLAUDE": "S", "HUMAN": "D"}, decisive=decisive) == ("D", "HUMAN")
    assert lc.pick_by_precedence({"CLAUDE": "S", "HUMAN": None}, decisive=decisive) == ("S", "CLAUDE")
    assert lc.pick_by_precedence({}, decisive=decisive) is None


def test_source_codes_are_whitelisted_for_sql():
    assert lc.sql_source_list(("HUMAN", "CLAUDE")) == "'HUMAN', 'CLAUDE'"
    for bad in (["HUMAN'); DROP TABLE x;--"], ["human"], [""], [None]):
        with pytest.raises(ValueError):
            lc.sql_source_list(bad)


# =============================================================================
# Bandas del clusterizador (puro): una etiqueta CLAUDE actúa como humana, con su procedencia
# =============================================================================
def _pt(*rows):
    return b.PairTable.from_records(list(rows))


def _row(pa, pb, sa=10, sb=20, **sig):
    return {"pid_a": pa, "pid_b": pb, "supplier_a": sa, "supplier_b": sb, **sig}


def test_bands_claude_label_decides_like_a_human_and_records_its_source():
    pt = _pt(_row(1, 2, visual_cos=0.99, title_cos_minilm=0.99),   # reglas: ACCEPT
             _row(3, 4, visual_cos=0.50, title_cos_minilm=0.10),   # reglas: REJECT
             _row(5, 6, visual_cos=0.85, title_cos_minilm=0.50),   # reglas: GRAY
             _row(7, 8, visual_cos=0.85, title_cos_minilm=0.50))   # GRAY, etiqueta UNSURE
    labels = {(1, 2): "DIFFERENT", (3, 4): "SAME", (5, 6): "SAME", (7, 8): "UNSURE"}
    sources = {(1, 2): "CLAUDE", (3, 4): "HUMAN", (6, 5): "CLAUDE", (7, 8): "CLAUDE"}
    d = b.classify_pairs(pt, human_labels=labels, label_sources=sources)
    assert (d.band[0], d.reason[0], bool(d.veto[0]), d.band_source[0]) == ("REJECT", "HUMAN_DIFFERENT", True, "CLAUDE")
    assert (d.band[1], d.join_method[1], d.band_source[1]) == ("ACCEPT", "HUMAN", "HUMAN")
    assert (d.band[2], d.reason[2], d.band_source[2]) == ("ACCEPT", "HUMAN_SAME", "CLAUDE")
    assert d.weight[2] == pytest.approx(0.95)  # mismo piso que una humana (D-062)
    assert d.band[3] == "GRAY" and d.band_source[3] is None  # UNSURE no decide
    # sin fuentes (llamadores anteriores) todo sigue siendo HUMAN
    d0 = b.classify_pairs(pt, human_labels=labels)
    assert d0.band_source[0] == "HUMAN" and d0.band_source[2] == "HUMAN"


# =============================================================================
# Etiquetas del scorer (puro)
# =============================================================================
def _pair(a, bb, **kw):
    base = {"pid_a": a, "pid_b": bb, "supplier_a": 100 + a, "supplier_b": 100 + bb, "visual_cos": 0.7,
            "visual_max_img": 0.7, "title_cos_minilm": 0.6, "title_cos_bge": 0.6, "token_jaccard": 0.1,
            "price_ratio": 0.9, "n_lanes_raw": 1}
    base.update(kw)
    return base


def test_scorer_uses_claude_labels_as_trusted_and_counts_them_by_source():
    pairs = F.pair_frame_from_records([
        _pair(1, 2, visual_cos=0.9, title_core_equal=True, title_cos_minilm=1.0),  # pos_title + neg_judge -> conflicto
        _pair(3, 4, visual_cos=0.9),
        _pair(5, 6, visual_cos=0.9),
        _pair(7, 8, visual_cos=0.9),
    ])
    prods = F.ProductTable.from_records([
        {"product_id": i, "supplier_id": 100 + i, "price": 20000.0, "title_core": f"t{i}", "categories": {"hogar"},
         "weight": None, "volume": None, "has_image": True, "dominio": None} for i in range(1, 9)])
    judg = [{"pid_a": 1, "pid_b": 2, "model": "qwen3:8b", "prompt_version": "pj-v2", "relation": "DIFFERENT_MODEL",
             "confidence": 0.9, "conflict": "60W vs 200W", "created_ts": 1.0}]
    human = {(1, 2): "SAME", (3, 4): "DIFFERENT", (5, 6): "VARIANT", (7, 8): "UNSURE"}
    sources = {(1, 2): "CLAUDE", (3, 4): "CLAUDE", (5, 6): "HUMAN", (7, 8): "CLAUDE"}
    ls = L.build_labels(pairs, prods, None, judg, human, human_sources=sources)
    fr = ls.frame.set_index(["pid_a", "pid_b"])
    # una etiqueta de confianza (aquí de Claude) decide el conflicto, como una humana
    assert fr.loc[(1, 2), "y"] == 1 and fr.loc[(1, 2), "sources"] == L.POS_HUMAN
    assert fr.loc[(3, 4), "y"] == 0 and fr.loc[(5, 6), "y"] == 1
    assert (7, 8) not in fr.index
    hc = ls.stats["human_label_counts"]
    assert hc["pos"] == 2 and hc["neg"] == 1 and hc["ignored_unsure"] == 1
    assert hc["by_source"] == {"CLAUDE": {"pos": 1, "neg": 1}, "HUMAN": {"pos": 1, "neg": 0}}


# =============================================================================
# Con BD: cargadores de clustering y ganadores
# =============================================================================
def _label(a, bb, label, source, by="x", **kw):
    return PairLabel.objects.create(pid_a=a, pid_b=bb, label=label, source=source, labeled_by=by, **kw)


@pytest.mark.django_db
def test_clustering_loader_precedence_and_latest_within_source():
    from saturation_engine.services.clustering_v2 import data

    _label(1, 2, "SAME", "HUMAN")
    _label(1, 2, "DIFFERENT", "CLAUDE", by=lc.CLAUDE_LABELER)       # más reciente, pero pierde
    _label(3, 4, "VARIANT", "CLAUDE", by=lc.CLAUDE_LABELER)          # solo Claude
    _label(5, 6, "UNSURE", "HUMAN")
    _label(5, 6, "DIFFERENT", "CLAUDE", by=lc.CLAUDE_LABELER)       # el «no sé» humano no la tapa
    _label(7, 8, "SAME", "HUMAN", by="ana")
    _label(7, 8, "DIFFERENT", "HUMAN", by="dueño")                  # dentro de HUMAN, la más reciente
    _label(9, 10, "SAME", "LLM")                                     # no es de confianza
    trusted = data.load_trusted_labels()
    assert trusted[(1, 2)] == ("SAME", "HUMAN")
    assert trusted[(3, 4)] == ("VARIANT", "CLAUDE")
    assert trusted[(5, 6)] == ("DIFFERENT", "CLAUDE")
    assert trusted[(7, 8)] == ("DIFFERENT", "HUMAN")
    assert (9, 10) not in trusted
    assert data.load_human_labels() == {k: v[0] for k, v in trusted.items()}
    # el scorer usa el mismo cargador
    assert L.load_human_labels() == data.load_human_labels()
    assert L.load_trusted_labels() == trusted


@pytest.mark.django_db
def test_winners_verdicts_precedence():
    from saturation_engine.services.winners_v2.scoring import DIFFERENT, SAME, _human_verdicts

    _label(1, 2, "DIFFERENT", "HUMAN")
    _label(1, 2, "SAME", "CLAUDE", by=lc.CLAUDE_LABELER)
    _label(3, 4, "VARIANT", "CLAUDE", by=lc.CLAUDE_LABELER)
    _label(5, 6, "UNSURE", "HUMAN")
    _label(5, 6, "DIFFERENT", "CLAUDE", by=lc.CLAUDE_LABELER)
    _label(7, 8, "UNSURE", "CLAUDE", by=lc.CLAUDE_LABELER)
    _label(9, 10, "SAME", "LLM")
    # mayoría dentro de HUMAN (empate -> SAME, como antes)
    _label(11, 12, "SAME", "HUMAN", by="ana")
    _label(11, 12, "DIFFERENT", "HUMAN", by="dueño")
    _label(11, 12, "DIFFERENT", "CLAUDE", by=lc.CLAUDE_LABELER)
    v = _human_verdicts(None)
    assert v[(1, 2)] == DIFFERENT
    assert v[(3, 4)] == SAME
    assert v[(5, 6)] == DIFFERENT
    assert v[(7, 8)] is None
    assert (9, 10) not in v
    assert v[(11, 12)] == SAME
    assert set(_human_verdicts([3])) == {(3, 4)}


# =============================================================================
# API: la cola no excluye pares de Claude, `claude_label`, conteos por fuente
# =============================================================================
@pytest.mark.django_db
class ClaudeLabelsApiTests(V2Base):
    url = "/api/v2/review/pairs/"

    def _gray_keys(self, qs=""):
        r = self.client.get(f"{self.url}?strategy=gray&limit=10{qs}")
        assert r.status_code == 200, r.content
        return r.json()["pairs"]

    def test_queue_keeps_claude_pairs_and_shows_their_label(self):
        create_candidate_pairs([(1, 2, 0.90, 0.9), (3, 7, 0.85, 1.0), (2, 6, 0.81, 0.4)])
        _label(1, 2, "VARIANT", "CLAUDE", by=lc.CLAUDE_LABELER, notes="[conf=alta] mismo cepillo, otro color",
               origin="candidate_pairs:gray")
        _label(3, 7, "SAME", "HUMAN", by="dueño")
        pairs = {p["key"]: p for p in self._gray_keys()}
        assert set(pairs) == {"1-2", "2-6"}  # solo la etiqueta HUMAN saca el par de la cola (D-192)
        cl = pairs["1-2"]["claude_label"]
        assert cl["label"] == "VARIANT" and cl["labeled_by"] == lc.CLAUDE_LABELER
        assert cl["notes"].startswith("[conf=alta]") and cl["created_at"]
        assert pairs["2-6"]["claude_label"] is None
        # una etiqueta humana posterior del mismo par sí lo saca
        r = self.client.post(self.url, {"pid_a": 1, "pid_b": 2, "label": "SAME"}, format="json")
        assert r.status_code == 201 and r.json()["source"] == "HUMAN"
        assert PairLabel.objects.filter(pid_a=1, pid_b=2).count() == 2  # la de Claude se conserva
        assert {p["key"] for p in self._gray_keys()} == {"2-6"}

    def test_queue_pairs_without_request_and_label_sources(self):
        create_candidate_pairs([(1, 2, 0.90, 0.9), (3, 7, 0.85, 1.0), (2, 6, 0.81, 0.4)])
        _label(1, 2, "SAME", "CLAUDE", by=lc.CLAUDE_LABELER)
        _label(3, 7, "SAME", "HUMAN")
        ot = OptionalTables()

        def keys(**kw):
            q = queue_pairs(ot, "gray", "cv2-test", 10, [], **kw)
            assert q["source"] == "candidate_pairs" and q["fallback"] is False
            return {(r["pid_a"], r["pid_b"]) for r in q["raw"]}

        assert keys() == {(1, 2), (2, 6)}
        assert keys(label_sources=lc.TRUSTED_LABEL_SOURCES) == {(2, 6)}   # exportación para el anotador
        assert keys(label_sources=()) == {(1, 2), (3, 7), (2, 6)}
        with pytest.raises(ValueError):
            queue_pairs(ot, "otra", "cv2-test", 10, [])
        # winners: el filtro por fuente llega a las consultas de vecinos e internos
        w = queue_pairs(ot, "winners", "cv2-test", 10, [], label_sources=lc.TRUSTED_LABEL_SOURCES)
        assert (1, 2) not in {(r["pid_a"], r["pid_b"]) for r in w["raw"]}
        w = queue_pairs(ot, "winners", "cv2-test", 10, [])
        assert (1, 2) in {(r["pid_a"], r["pid_b"]) for r in w["raw"]}

    def test_random_seed_is_repeatable(self):
        create_candidate_pairs([(1, 2, 0.9, 0.9), (3, 7, 0.5, 1.0), (2, 6, 0.8, 0.4), (1, 8, 0.7, 0.7),
                                (4, 8, 0.6, 0.6), (2, 3, 0.6, 0.6)])
        one = [(r["pid_a"], r["pid_b"]) for r in random_pairs(4, [], seed=7)]
        two = [(r["pid_a"], r["pid_b"]) for r in random_pairs(4, [], seed=7)]
        assert one == two and len(one) == 4

    def test_stats_and_overview_count_both_sources(self):
        _label(1, 2, "SAME", "HUMAN", by="dueño", origin="candidate_pairs:gray")
        _label(1, 2, "VARIANT", "CLAUDE", by=lc.CLAUDE_LABELER, origin="candidate_pairs:gray")
        _label(3, 7, "DIFFERENT", "HUMAN", by="dueño")
        _label(3, 7, "SAME", "CLAUDE", by=lc.CLAUDE_LABELER, origin="candidate_pairs:random")
        _label(4, 5, "UNSURE", "HUMAN", by="dueño")
        _label(4, 5, "SAME", "CLAUDE", by=lc.CLAUDE_LABELER, origin="clusters_v2:intra")
        _label(5, 6, "DIFFERENT", "CLAUDE", by=lc.CLAUDE_LABELER, origin="candidate_pairs:random")
        _label(2, 6, "SAME", "LLM", by="gemma")
        s = self.client.get("/api/v2/review/stats/").json()
        # contrato anterior intacto: las claves de arriba describen las etiquetas HUMAN
        assert s["total"] == 8 and s["human"] == 3
        assert s["by_label"] == {"SAME": 1, "VARIANT": 0, "DIFFERENT": 1, "UNSURE": 1}
        assert s["eval_ready"] == 2 and s["positives"] == 1 and s["negatives"] == 1
        assert s["by_source"] == {"HUMAN": 3, "CLAUDE": 4, "LLM": 1}
        # nuevo: Claude
        assert s["claude"] == 4
        c = s["by_source_detail"]["CLAUDE"]
        assert c["by_label"] == {"SAME": 2, "VARIANT": 1, "DIFFERENT": 1, "UNSURE": 0}
        assert c["by_origin"] == {"candidate_pairs:gray": 1, "candidate_pairs:random": 2, "clusters_v2:intra": 1}
        assert c["eval_ready"] == 4 and c["positives"] == 3 and c["negatives"] == 1
        assert c["by_labeled_by"][0]["labeled_by"] == lc.CLAUDE_LABELER and c["last_labeled_at"]
        assert s["by_source_detail"]["HUMAN"]["total"] == 3
        # 1-2 acuerdo binario (SAME vs VARIANT), 3-7 desacuerdo, 4-5 humano UNSURE: no decisivo
        assert s["human_vs_claude"] == {"pairs_both": 3, "decisive_both": 2, "agree_binary": 1, "agree_exact": 0}

        o = self.client.get("/api/v2/overview/").json()
        assert o["labels"] == {"total": 8, "human": 3, "claude": 4}

    def test_stats_without_labels(self):
        s = self.client.get("/api/v2/review/stats/").json()
        assert s["human"] == 0 and s["claude"] == 0 and s["total"] == 0
        assert s["human_vs_claude"] == {"pairs_both": 0, "decisive_both": 0, "agree_binary": 0, "agree_exact": 0}
        assert s["by_source_detail"]["CLAUDE"]["last_labeled_at"] is None
