"""DB tests for clustering v2: build_clusters_v2 end to end on a tiny synthetic catalog."""

from __future__ import annotations

from decimal import Decimal
from io import StringIO

import numpy as np
import pytest
from django.core.management import call_command
from django.core.management.base import CommandError

from saturation_engine.services.clustering_v2 import bands as bd
from saturation_engine.services.clustering_v2.pipeline import BuildOptions, run_build


def _unit(v):
    v = np.asarray(v, dtype=np.float32)
    return v / np.linalg.norm(v)


# products: pid -> (supplier, title_clean, price, kind, active)
SPEC = {
    # "proyector astronauta": 4 suppliers, all pairs auto-accepted -> one PRODUCT cluster of 4
    1: (10, "proyector astronauta", 40000, "PRODUCT", True),
    2: (20, "proyector astronauta galaxia", 42000, "PRODUCT", True),
    3: (30, "astronauta proyector", 39000, "PRODUCT", True),
    4: (40, "proyector astronauta nebula", 45000, "PRODUCT", True),
    # supplier 10 re-lists the projector (variant, same photo): must join cluster {1..4}
    5: (10, "proyector astronauta azul", 40000, "PRODUCT", True),
    # a chain 6-7-8 (only consecutive pairs accepted) must not collapse into one cluster
    6: (50, "lampara luna", 30000, "PRODUCT", True),
    7: (60, "lampara luna 3d", 31000, "PRODUCT", True),
    8: (70, "lampara 3d planeta", 33000, "PRODUCT", True),
    # gray pair 9-10 (the judge decides); 11 alone
    9: (80, "audifonos f9", 25000, "PRODUCT", True),
    10: (90, "audifonos inalambricos f9 pro", 26000, "PRODUCT", True),
    11: (95, "camara espia a9", 50000, "PRODUCT", True),
    # inactive listing: never counted
    12: (99, "proyector astronauta", 40000, "PRODUCT", False),
}

PAIRS = [
    # (a, b, visual, title, jaccard, title_core_equal)
    (1, 2, 0.97, 0.90, 0.6, False),
    (1, 3, 0.96, 0.95, 1.0, False),
    (1, 4, 0.97, 0.88, 0.6, False),
    (2, 3, 0.96, 0.85, 0.6, False),
    (2, 4, 0.98, 0.90, 0.6, False),
    (3, 4, 0.96, 0.85, 0.6, False),
    (1, 5, 0.99, 0.93, 0.6, False),  # same supplier 10: near-duplicate of 1 only
    (6, 7, 0.97, 0.90, 0.6, False),
    (7, 8, 0.97, 0.80, 0.5, False),
    (6, 8, 0.60, 0.50, 0.2, False),  # reject
    (9, 10, 0.90, 0.70, 0.4, False),  # gray
    (9, 11, 0.50, 0.30, 0.0, False),  # reject
]


@pytest.fixture
def world(db):
    from saturation_engine.models import CandidatePair, Product, ProductTitleEmbedding
    from saturation_engine.models.warehouse import Supplier

    for pid, (sup, title, price, kind, active) in SPEC.items():
        s, _ = Supplier.objects.get_or_create(supplier_id=sup)
        Product.objects.create(
            product_id=pid, supplier=s, title=title.title(), title_clean=title, title_core=title,
            sale_price=Decimal(price), listing_kind=kind, is_active=active, url_image_s3=f"img/{pid}.jpg",
        )
    rng = np.random.default_rng(3)
    base = {"proy": rng.normal(size=1024), "lamp": rng.normal(size=1024), "aud": rng.normal(size=1024),
            "cam": rng.normal(size=1024)}
    fam = {1: "proy", 2: "proy", 3: "proy", 4: "proy", 5: "proy", 6: "lamp", 7: "lamp", 8: "lamp", 9: "aud",
           10: "aud", 11: "cam", 12: "proy"}
    for pid, key in fam.items():
        v = _unit(base[key] + 0.05 * rng.normal(size=1024))
        ProductTitleEmbedding.objects.create(product_id=pid, emb_minilm=_unit(rng.normal(size=384)), emb_bge=v,
                                             text_used=SPEC[pid][1], text_used_bge=SPEC[pid][1])
    for a, b, vis, ttl, jac, tce in PAIRS:
        sa, sb = SPEC[a][0], SPEC[b][0]
        pa, pb = SPEC[a][2], SPEC[b][2]
        CandidatePair.objects.create(
            pid_a=a, pid_b=b, supplier_a=sa, supplier_b=sb, same_supplier=sa == sb, visual_cos=vis,
            title_cos_minilm=ttl, title_cos_bge=ttl - 0.1, title_core_equal=tce, token_jaccard=jac,
            price_ratio=min(pa, pb) / max(pa, pb), lanes=["visual_knn"], build_version="rv2.1",
        )
    return True


def _run(*args):
    out = StringIO()
    call_command("build_clusters_v2", *args, stdout=out)
    return out.getvalue()


def _judgment(pid_a, pid_b, mode, model, prompt_version, *, stale=False, no_hash=False, **fields):
    """A cached ``pair_judgments`` row whose ``input_hash`` matches the current products (H-193).

    ``stale`` stores the hash of other listing text (the product changed after the verdict);
    ``no_hash`` stores NULL (a row written before migration 0022 that could not be verified).
    """
    from saturation_engine.models import PairJudgment
    from saturation_engine.services import pair_judge as pj

    views = pj.listing_views([pid_a, pid_b])
    va, vb = views[pid_a], views[pid_b]
    if stale:
        from dataclasses import replace

        vb = replace(vb, title=vb.title + " (versión anterior)")
    h = None if no_hash else pj.judge_input_hash(va, vb, prompt_version, mode, model)
    return PairJudgment.objects.create(pid_a=pid_a, pid_b=pid_b, mode=mode, model=model,
                                       prompt_version=prompt_version, input_hash=h, **fields)


def _clusters(build):
    from saturation_engine.models import ClusterMembershipV2

    out: dict[int, set] = {}
    for m in ClusterMembershipV2.objects.filter(build_version=build, level="PRODUCT"):
        out.setdefault(m.cluster_id, set()).add(m.product_id)
    return sorted(sorted(v) for v in out.values())


@pytest.mark.django_db
def test_build_no_judge_end_to_end(world):
    from saturation_engine.models import ClusterMembershipV2, ClusterV2, PairDecision
    from saturation_engine.services.saturation_metrics import distinct_active_suppliers

    text = _run("--build", "t1", "--no-judge")
    assert "resumen" in text
    groups = _clusters("t1")
    # inactive 12 is outside the universe; {1..5} one product (5 = same-supplier variant)
    assert [1, 2, 3, 4, 5] in groups
    assert [11] in groups
    assert not any(set(g) >= {6, 7, 8} for g in groups)  # no chaining
    assert [9] in groups and [10] in groups  # gray stays undecided without the judge
    assert all(12 not in g for g in groups)

    proj = ClusterV2.objects.get(build_version="t1", level="PRODUCT", memberships__product_id=1)
    assert proj.n_listings == 5
    assert proj.n_suppliers == 4 == distinct_active_suppliers([1, 2, 3, 4, 5])
    assert proj.competition_tier == "MEDIUM"
    assert proj.n_suppliers_verified is None  # no judge in this build
    assert proj.coherence_mean is not None and proj.coherence_min <= proj.coherence_mean
    assert proj.price_min == Decimal("39000.00") and proj.price_max == Decimal("45000.00")
    assert proj.representative_product_id in {1, 2, 3, 4, 5}
    m5 = ClusterMembershipV2.objects.get(build_version="t1", level="PRODUCT", product_id=5)
    assert m5.join_method == "SAME_SUPPLIER"
    m11 = ClusterMembershipV2.objects.get(build_version="t1", level="PRODUCT", product_id=11)
    assert m11.join_method == "SINGLETON" and m11.join_confidence is None

    pd = {(p.pid_a, p.pid_b): p for p in PairDecision.objects.filter(build_version="t1")}
    assert len(pd) == len(PAIRS)
    assert pd[(1, 5)].band == "SAME_SUPPLIER"
    assert pd[(9, 10)].band == "GRAY" and pd[(9, 10)].judge_priority == "a"
    assert pd[(6, 8)].band == "REJECT"
    assert pd[(1, 2)].band == "ACCEPT" and pd[(1, 2)].edge_weight >= 0.88

    # FAMILY level: projector family exists and PRODUCT clusters point to it
    assert ClusterV2.objects.filter(build_version="t1", level="FAMILY").exists()
    assert ClusterMembershipV2.objects.filter(build_version="t1", level="FAMILY", join_method="PROPAGATED").exists()


@pytest.mark.django_db
def test_rebuild_is_idempotent_and_scoped_to_build(world):
    from saturation_engine.models import ClusterV2, PairDecision

    ClusterV2.objects.create(level="PRODUCT", build_version="demo", canonical_title="demo row")
    _run("--build", "t2", "--no-judge")
    n1 = ClusterV2.objects.filter(build_version="t2").count()
    with pytest.raises(CommandError):
        _run("--build", "t2", "--no-judge")
    _run("--build", "t2", "--no-judge", "--rebuild")
    assert ClusterV2.objects.filter(build_version="t2").count() == n1
    assert PairDecision.objects.filter(build_version="t2").count() == len(PAIRS)
    assert ClusterV2.objects.filter(build_version="demo").count() == 1
    with pytest.raises(CommandError):
        _run("--build", "demo", "--no-judge", "--rebuild")


@pytest.mark.django_db
def test_dry_run_writes_nothing(world):
    from saturation_engine.models import ClusterV2

    _run("--build", "t3", "--no-judge", "--dry-run")
    assert not ClusterV2.objects.filter(build_version="t3").exists()


class FakeBackend:
    text_model = "qwen3:8b"
    vision_model = "qwen2.5vl:7b"
    prompt_version = "pj-v1"
    listwise_prompt_version = "pjl-v1"
    supports_listwise = True

    def __init__(self):
        self.calls = []

    def listwise(self, target, candidates):
        self.calls.append(("listwise", target, tuple(candidates)))
        return [self.pair(target, c, "text") for c in candidates]

    def pair(self, a, b, mode, signals=None):
        self.calls.append((mode, a, b))
        self.signals = signals
        return bd.JudgeOutcome("SAME", 0.9, self.text_model, "text", prompt_version="pj-v2", conflict="")


@pytest.mark.django_db
def test_judge_accept_merges_gray_pair_and_persists_verdict(world):
    from saturation_engine.models import PairDecision
    from saturation_engine.services.clustering_v2 import persist

    backend = FakeBackend()
    res = run_build(BuildOptions(build_version="t4", use_judge=True, judge_budget_minutes=1.0),
                    progress=lambda m: None, backend=backend)
    assert ("text", 9, 10) in backend.calls or ("text", 10, 9) in backend.calls
    labels = res.clusters.labels
    n9, n10 = res.catalog.node_of([9, 10])
    assert labels[n9] == labels[n10]
    assert res.summary["judge"]["live_changes"]["accept"] == 1
    persist.persist_build("t4", res.catalog, res.pairs, res.decisions, res.clusters, res.families)
    p = PairDecision.objects.get(build_version="t4", pid_a=9, pid_b=10)
    assert (p.band, p.band_initial, p.reason, p.join_method) == ("ACCEPT", "GRAY", "JUDGE_SAME", "JUDGE_TEXT")
    assert p.judge_model == "qwen3:8b" and p.judge_prompt_version == "pj-v2"
    # pj-v2 receives the candidate_pairs signals
    assert backend.signals == {"visual_cos": 0.9, "phash_min": None}
    from saturation_engine.models import ClusterV2

    # D-067: verified only where the judge looked and nothing is pending
    c910 = ClusterV2.objects.get(build_version="t4", level="PRODUCT", memberships__product_id=9)
    c11 = ClusterV2.objects.get(build_version="t4", level="PRODUCT", memberships__product_id=11)
    assert c910.n_suppliers_verified == 2
    assert c11.n_suppliers_verified is None
    check = persist.consistency_check("t4")
    assert check["n_suppliers_mismatches"] == 0
    assert check["product_memberships"] == check["distinct_products"] == 11


@pytest.mark.django_db
def test_cached_judgment_used_and_human_label_veto(world):
    from saturation_engine.models import PairJudgment, PairLabel

    # a trusted cached verdict (qwen3:8b) accepts 9-10; a gemma verdict is ignored
    _judgment(9, 10, "text", "qwen3:8b", "pj-v2", same_product=True, confidence=0.9, relation="SAME")
    # a pj-v1 verdict (biased prompt) is not reused even from qwen3:8b
    _judgment(6, 8, "text", "qwen3:8b", "pj-v1", same_product=True, confidence=0.9, relation="SAME")
    _judgment(9, 10, "listwise", "gemma3:4b", "pjl-v1", same_product=False, confidence=0.9,
              relation="DIFFERENT_MODEL")
    # a human says 1-2 are different -> veto: 1 and 2 never share a cluster
    PairLabel.objects.create(pid_a=1, pid_b=2, label="DIFFERENT", source="HUMAN", labeled_by="owner")
    res = run_build(BuildOptions(build_version="t5", use_judge=True, judge_cache_only=True),
                    progress=lambda m: None)
    lab = res.clusters.labels
    n1, n2, n9, n10 = res.catalog.node_of([1, 2, 9, 10])
    assert lab[n9] == lab[n10]
    assert lab[n1] != lab[n2]
    assert res.summary["judge"]["cache_applied"] == {"accept": 1}
    k = res.pairs.index()[(1, 2)]
    assert res.decisions.reason[k] == "HUMAN_DIFFERENT" and res.decisions.veto[k]


@pytest.mark.django_db
def test_cached_verdict_of_a_changed_listing_is_not_applied(world):
    """H-193: the clusterizer applied cached verdicts without checking ``input_hash``. A verdict
    given on other listing text (or with no hash) must not decide the pair; the next valid row
    of the same pair still can."""
    from saturation_engine.models import Product

    _judgment(9, 10, "text", "qwen3:8b", "pj-v2", stale=True, same_product=True, confidence=0.95, relation="SAME")
    res = run_build(BuildOptions(build_version="h1", use_judge=True, judge_cache_only=True), progress=lambda m: None)
    n9, n10 = res.catalog.node_of([9, 10])
    assert res.clusters.labels[n9] != res.clusters.labels[n10]
    assert res.summary["judge"]["cache_applied"] == {}
    h = res.summary["judge"]["cache_input_hash"]
    assert (h["n_checked"], h["n_fresh"], h["n_stale"], h["n_no_hash"]) == (1, 0, 1, 0)

    # a verdict without hash (pre-0022, unverifiable) is not applied either
    from saturation_engine.models import PairJudgment

    PairJudgment.objects.all().delete()
    _judgment(9, 10, "text", "qwen3:8b", "pj-v2", no_hash=True, same_product=True, confidence=0.95, relation="SAME")
    res = run_build(BuildOptions(build_version="h2", use_judge=True, judge_cache_only=True), progress=lambda m: None)
    assert res.summary["judge"]["cache_input_hash"]["n_no_hash"] == 1
    assert res.summary["judge"]["cache_applied"] == {}

    # a verdict that was fresh when stored goes stale when the listing changes afterwards
    PairJudgment.objects.all().delete()
    _judgment(9, 10, "text", "qwen3:8b", "pj-v2", same_product=True, confidence=0.95, relation="SAME")
    Product.objects.filter(pk=10).update(title="Audifonos Inalambricos F9 Pro MAX")  # changed after the verdict
    res = run_build(BuildOptions(build_version="h3", use_judge=True, judge_cache_only=True), progress=lambda m: None)
    assert res.summary["judge"]["cache_input_hash"]["n_stale"] == 1
    n9, n10 = res.catalog.node_of([9, 10])
    assert res.clusters.labels[n9] != res.clusters.labels[n10]


@pytest.mark.django_db
def test_no_judge_when_pair_judge_import_fails(world, monkeypatch):
    from saturation_engine.services.clustering_v2 import arbiter

    def boom(cfg=None):
        raise arbiter.JudgeUnavailable("no pair_judge")

    monkeypatch.setattr(arbiter, "make_backend", boom)
    res = run_build(BuildOptions(build_version="t6", use_judge=True), progress=lambda m: None)
    assert "unavailable" in res.summary["judge"]
    n9, n10 = res.catalog.node_of([9, 10])
    assert res.clusters.labels[n9] != res.clusters.labels[n10]


# --------------------------------------------------------------------------- calibrated scorer (D-147)
def _scores(rows, version="ps1", features="psf-v1", pairs_build="rv2.1"):
    from django.utils import timezone

    from saturation_engine.models import PairScore

    now = timezone.now()
    PairScore.objects.bulk_create([
        PairScore(pid_a=a, pid_b=b_, p_same=p, model_version=version, features_version=features, scored_at=now,
                  pairs_build_version=pairs_build)
        for a, b_, p in rows
    ])


@pytest.mark.django_db
def test_scorer_warns_when_scores_come_from_another_pairs_build(world):
    """D-164 / H-190: pair_scores computed on another candidate_pairs build are still applied (the
    policy does not change), but the build counts and prints them so the owner re-scores."""
    _scores([(9, 10, 0.95)], pairs_build="rv2.0")
    _scores([(6, 8, 0.5)], pairs_build=None)  # written before migration 0022: origin unknown
    text = _run("--build", "pv1", "--no-judge")
    res = run_build(BuildOptions(build_version="pv2", use_judge=False), progress=lambda m: None)
    sc = res.summary["scorer"]
    assert sc["pairs_builds_current"] == ["rv2.1"]
    assert (sc["n_rows_other_pairs_build"], sc["n_rows_unknown_pairs_build"]) == (1, 1)
    assert sc["pairs_builds_of_scores"] == {"rv2.0": 1, "NULL": 1}
    assert sc["applied"]["accept"] == 1  # still applied: a warning, not a silent rejection
    assert "AVISO" in text and "rv2.0" in text
    from saturation_engine.models import PairScore

    PairScore.objects.update(pairs_build_version="rv2.1")
    res = run_build(BuildOptions(build_version="pv3", use_judge=False), progress=lambda m: None)
    assert (res.summary["scorer"]["n_rows_other_pairs_build"], res.summary["scorer"]["n_rows_unknown_pairs_build"]) == (0, 0)


@pytest.mark.django_db
def test_scorer_accepts_gray_pair_and_records_p_same(world):
    from saturation_engine.models import ClusterMembershipV2, PairDecision

    # 9-10 is GRAY by the rules; 6-8 is a rule REJECT that ps1 would accept (rules keep precedence);
    # 1-2 is a rule ACCEPT with a low p (stays ACCEPT); another version must be ignored
    _scores([(9, 10, 0.95), (6, 8, 0.99), (1, 2, 0.001)])
    _scores([(9, 10, 0.0001)], version="ps0")
    text = _run("--build", "s1", "--no-judge")
    assert "scorer ps1" in text
    groups = _clusters("s1")
    assert [9, 10] in groups and not any(set(g) >= {6, 7, 8} for g in groups)
    pd = {(p.pid_a, p.pid_b): p for p in PairDecision.objects.filter(build_version="s1")}
    g = pd[(9, 10)]
    assert (g.band, g.band_initial, g.reason, g.join_method, g.band_source) == (
        "ACCEPT", "GRAY", "SCORER_ACCEPT", "SCORER", "SCORER")
    assert g.p_same == pytest.approx(0.95) and g.scorer_version == "ps1" and not g.veto
    assert g.edge_weight == pytest.approx(max(0.6 * 0.90 + 0.4 * 0.70, 0.88))
    assert (pd[(6, 8)].band, pd[(6, 8)].band_source, pd[(6, 8)].p_same) == ("REJECT", "RULES", pytest.approx(0.99))
    assert (pd[(1, 2)].band, pd[(1, 2)].reason) == ("ACCEPT", "VISUAL_HIGH")
    assert pd[(1, 5)].p_same is None and pd[(1, 5)].band_source == "RULES"  # same supplier: no score
    m = {x.product_id: x.join_method for x in ClusterMembershipV2.objects.filter(build_version="s1", level="PRODUCT")}
    assert m[9] == m[10] == "SCORER"


@pytest.mark.django_db
def test_scorer_reject_is_not_a_veto_and_no_scorer_flag(world):
    from saturation_engine.models import PairDecision

    _scores([(9, 10, 0.001)])
    _run("--build", "s2", "--no-judge")
    p = PairDecision.objects.get(build_version="s2", pid_a=9, pid_b=10)
    assert (p.band, p.reason, p.band_source, p.veto, p.edge_weight) == ("REJECT", "SCORER_REJECT", "SCORER", False, None)
    _run("--build", "s3", "--no-judge", "--no-scorer")
    p = PairDecision.objects.get(build_version="s3", pid_a=9, pid_b=10)
    assert (p.band, p.band_source, p.p_same, p.scorer_version) == ("GRAY", None, None, None)


@pytest.mark.django_db
def test_scorer_ignores_rows_of_other_features_and_judge_keeps_precedence(world):
    from saturation_engine.models import PairJudgment

    _scores([(9, 10, 0.99)], features="psf-v0")
    res = run_build(BuildOptions(build_version="s4", use_judge=False), progress=lambda m: None)
    assert res.summary["scorer"]["n_rows_other_features"] == 1 and res.summary["scorer"]["applied"] is None
    n9, n10 = res.catalog.node_of([9, 10])
    assert res.clusters.labels[n9] != res.clusters.labels[n10]

    # a confident judge DIFFERENT_MODEL (veto) wins over a scorer p = 0.99
    from saturation_engine.models import PairScore

    PairScore.objects.all().delete()
    _scores([(9, 10, 0.99)])
    _judgment(9, 10, "text", "qwen3:8b", "pj-v2", same_product=False, confidence=0.9, relation="DIFFERENT_MODEL",
              evidence={"conflicto": "modelo F9 vs F9 Pro"})
    res = run_build(BuildOptions(build_version="s5", use_judge=True, judge_cache_only=True), progress=lambda m: None)
    k = res.pairs.index()[(9, 10)]
    d = res.decisions
    assert (d.band[k], d.reason[k], d.band_source[k], bool(d.veto[k])) == ("REJECT", "JUDGE_DIFFERENT", "JUDGE", True)
    assert d.p_same[k] == pytest.approx(0.99)
    assert res.summary["scorer"]["applied"]["gray_before"] == 0


@pytest.mark.django_db
def test_placeholder_concepts_never_group_families():
    """Review 2 (H-182): canonicalize leaves 'sin identificar' (and the fallback domain) without a
    concept_key, but load_concepts rebuilt a key 'dominio:sin identificar' for them, so every
    unidentified product of a domain was forced into ONE family (cv2.2: 12 such families, the
    largest with 23 unrelated listings: ankle braces, 'Deportivo Amparo', 'PUMA'...)."""
    import numpy as np

    from saturation_engine.models import Concept, Product, ProductConcept
    from saturation_engine.services.clustering_v2.data import load_concepts
    from saturation_engine.services.concept_extractor import CONCEPTO_SIN_IDENTIFICAR
    from saturation_engine.services.concept_taxonomy import DOMINIO_FALLBACK

    for pid in (9001, 9002, 9003, 9004, 9005):
        Product.objects.create(product_id=pid, title=f"p{pid}")
    Concept.objects.create(concept_key="ropa_calzado|tobillera", dominio_uso="ropa_calzado",
                           nombre_canonico="tobillera")
    rows = [(9001, "ropa_calzado", CONCEPTO_SIN_IDENTIFICAR, None), (9002, "ropa_calzado", "Sin identificar", None),
            (9003, DOMINIO_FALLBACK, "algo", None), (9004, "ropa_calzado", "tobillera", "ropa_calzado|tobillera"),
            (9005, "ropa_calzado", "zapato deportivo", None)]
    for pid, dom, conc, key in rows:
        ProductConcept.objects.create(product_id=pid, dominio_uso=dom, concepto=conc, source="LLM", concept_key_id=key)
    got = load_concepts(np.array([9001, 9002, 9003, 9004, 9005]))
    assert set(got) == {9004, 9005}
    assert got[9004].key == "ropa_calzado|tobillera"
    assert got[9005].key == "ropa_calzado:zapato deportivo"  # a real, not yet canonicalised concept still groups


@pytest.mark.django_db
def test_rebuild_reports_the_winners_it_cascades(world):
    """Review 2 (H-194): WinnerV2.cluster cascades, so --rebuild silently deleted the build's
    winners_v2 rows and counted them as 'clusters'; the pre-check did not mention them."""
    from saturation_engine.models import ClusterV2, WinnerV2
    from saturation_engine.services.clustering_v2 import persist

    _run("--build", "t3", "--no-judge")
    product = ClusterV2.objects.filter(build_version="t3", level="PRODUCT")
    n_clusters = ClusterV2.objects.filter(build_version="t3").count()
    for c in product[:2]:
        WinnerV2.objects.create(cluster=c, n_suppliers=1, winner_score=0.5, verification_status="VERIFIED",
                                build_version="t3")
    assert persist.build_rows_exist("t3")["winners_v2"] == 2
    with pytest.raises(CommandError, match="winners_v2"):
        _run("--build", "t3", "--no-judge")
    text = _run("--build", "t3", "--no-judge", "--rebuild")
    assert "score_winners_v2" in text and "'winners_v2': 2" in text, text[-800:]
    assert f"'clusters': {n_clusters}" in text  # no longer inflated by the cascade
    assert not WinnerV2.objects.filter(build_version="t3").exists()


# --------------------------------------------------------------------------- build registry (D-125 / D-170)
@pytest.mark.django_db
def test_build_is_registered_building_then_ready_and_dry_run_registers_nothing(world, monkeypatch):
    from saturation_engine.models import BuildRegistry
    from saturation_engine.services import build_registry

    seen = []
    real = build_registry.mark_ready

    def spy(build_version, summary=None):
        seen.append(BuildRegistry.objects.get(pk=build_version).status)  # status while the build ran
        return real(build_version, summary)

    monkeypatch.setattr(build_registry, "mark_ready", spy)
    _run("--build", "reg1", "--no-judge", "--dry-run")
    assert not BuildRegistry.objects.filter(pk="reg1").exists()
    _run("--build", "reg1", "--no-judge")
    row = BuildRegistry.objects.get(pk="reg1")
    assert seen == ["building"] and row.status == "ready" and row.kind == "clusters"
    assert row.started_at <= row.finished_at
    c = row.summary["clusters"]
    assert c["PRODUCT"] == c["written"]["products"] and c["FAMILY"] == c["written"]["families"]
    assert c["winners"] == 0 and c["pairs_build"] == "all" and c["consistency"]["n_suppliers_mismatches"] == 0
    # H-278: the scorer thresholds the build used are recorded for the reports
    assert c["scorer_config"]["model_version"] == "ps1" and c["scorer_config"]["accept"] == 0.90
    assert c["scorer_config"]["bands_version"] == "psb-v1"


@pytest.mark.django_db
def test_a_failed_build_is_registered_failed_and_hidden(world, monkeypatch):
    from saturation_engine.models import BuildRegistry
    from saturation_engine.services.clustering_v2 import persist

    def boom(*a, **k):
        raise RuntimeError("disco lleno")

    monkeypatch.setattr(persist, "persist_build", boom)
    with pytest.raises(RuntimeError):
        _run("--build", "reg2", "--no-judge")
    row = BuildRegistry.objects.get(pk="reg2")
    assert row.status == "failed" and "disco lleno" in row.notes and row.finished_at is not None


@pytest.mark.django_db
def test_rebuilding_the_published_build_warns_and_leaves_it_ready(world):
    from saturation_engine.models import BuildRegistry, ClusterV2, WinnerV2
    from saturation_engine.services import build_registry

    _run("--build", "reg3", "--no-judge")
    c = ClusterV2.objects.filter(build_version="reg3", level="PRODUCT").first()
    WinnerV2.objects.create(cluster=c, n_suppliers=1, winner_score=0.5, verification_status="VERIFIED",
                            build_version="reg3")
    build_registry.publish("reg3")
    text = _run("--build", "reg3", "--no-judge", "--rebuild")
    assert "AVISO" in text and "publish_build" in text
    assert BuildRegistry.objects.get(pk="reg3").status == "ready"


@pytest.mark.django_db
def test_build_runs_without_the_registry_table(world):
    from tests.optional_tables import tables_hidden

    with tables_hidden("build_registry"):
        text = _run("--build", "reg4", "--no-judge")
    assert "resumen" in text
