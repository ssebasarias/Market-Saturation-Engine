"""DB tests for winners v2: load a synthetic build, score it, persist WinnerV2.

Synthetic build ``wv2-test`` (suppliers 1..9):

* A  – singleton (s1), no external pairs                    -> VERIFIED, candidate
* B  – s2 + s3, one GRAY pair to an unclustered s7 listing   -> PENDING
* C  – s1 + s5, pair judged SAME with s6                     -> REJECTED
* D  – s2 + s3 + s4                                          -> not eligible (3 suppliers)
* E  – only an inactive listing                              -> 0 suppliers
* F  – text-only singleton (s8) whose stored n_suppliers (5) is wrong -> mismatch logged, UNVERIFIED

``pair_decisions`` / ``pair_judgments`` live on other branches: the tests that
need them create the tables with raw DDL inside the test transaction.
"""

from __future__ import annotations

from decimal import Decimal

import pytest
from django.core.management import call_command
from django.db import connection

from saturation_engine.models import CandidatePair, ClusterMembershipV2, ClusterV2, Product, WinnerV2
from saturation_engine.models.warehouse import Supplier
from saturation_engine.services.winners_v2 import config as wconfig
from saturation_engine.services.winners_v2.scoring import (
    SOURCE_DECISIONS,
    SOURCE_FALLBACK,
    estimate_q,
    load_build,
    persist,
    score_build,
)

BUILD = "wv2-test"
pytestmark = pytest.mark.django_db


def _product(pid, sup, active=True, sale=10000, sugg=20000, core=None):
    return Product.objects.create(
        product_id=pid, supplier_id=sup, title=f"producto {pid}", title_core=core or f"core {pid}",
        is_active=active, listing_kind="PRODUCT", sale_price=Decimal(sale), suggested_price=Decimal(sugg),
        raw_data={"warehouse_product": [{"stock": 5}]},
    )


def _cluster(title, pids, stored=None):
    members = [Product.objects.get(pk=p) for p in pids]
    c = ClusterV2.objects.create(
        level=ClusterV2.LEVEL_PRODUCT, canonical_title=title, representative_product=members[0],
        n_listings=len(members),
        n_suppliers=stored if stored is not None else len({m.supplier_id for m in members if m.is_active}),
        build_version=BUILD,
    )
    for m in members:
        ClusterMembershipV2.objects.create(product=m, cluster=c, level=ClusterV2.LEVEL_PRODUCT,
                                           join_method="AUTO_ACCEPT", build_version=BUILD)
    return c


def _pair(a, b, **signals):
    a, b = min(a, b), max(a, b)
    sa, sb = Product.objects.get(pk=a).supplier_id, Product.objects.get(pk=b).supplier_id
    return CandidatePair.objects.create(pid_a=a, pid_b=b, supplier_a=sa, supplier_b=sb,
                                        same_supplier=sa == sb, build_version="rv-test", **signals)


@pytest.fixture
def build():
    for s in range(1, 10):
        Supplier.objects.create(supplier_id=s)
    _product(1, 1, sale=10000, sugg=25000)
    _product(2, 2)
    _product(3, 3)
    _product(5, 1)
    _product(6, 5)
    _product(7, 2)
    _product(8, 3)
    _product(9, 4)
    _product(10, 9, active=False)
    _product(11, 8)
    _product(20, 7)  # unclustered, lookalike of B
    _product(21, 6)  # unclustered, judged duplicate of C
    cl = {
        "A": _cluster("A único", [1]),
        "B": _cluster("B dos", [2, 3]),
        "C": _cluster("C dos", [5, 6]),
        "D": _cluster("D tres", [7, 8, 9]),
        "E": _cluster("E inactivo", [10]),
        "F": _cluster("F mal contado", [11], stored=5),
    }
    from saturation_engine.models import ProductEmbedding

    for pid in (1, 2, 3, 5, 6):  # A, B, C have images; F (11) is text-only
        ProductEmbedding.objects.create(product_id=pid, embedding_visual=[0.0] * 1151 + [1.0])
    _pair(2, 20, visual_cos=0.85, title_cos_minilm=0.5)  # GRAY
    _pair(5, 21, visual_cos=0.88, title_cos_minilm=0.5)  # GRAY, judged SAME below
    _pair(1, 3, visual_cos=0.60, title_cos_minilm=0.3)  # REJECT
    return cl


_FILL = {  # values for NOT NULL columns without a DB default that a test does not care about
    "boolean": False, "integer": 0, "bigint": 0, "double precision": 0.0, "real": 0.0, "numeric": 0,
    "text": "", "character varying": "", "jsonb": "{}", "json": "{}",
}


def _insert(table: str, values: dict) -> None:
    """INSERT that works both with the minimal test DDL below and with the real
    tables once their migrations are merged (extra NOT NULL columns get fillers)."""
    with connection.cursor() as cur:
        cur.execute(
            """SELECT column_name, data_type, is_nullable, column_default FROM information_schema.columns
               WHERE table_schema = current_schema() AND table_name = %s""",
            [table],
        )
        row = dict(values)
        for col, dtype, nullable, default in cur.fetchall():
            if col in row or nullable == "YES" or default is not None or col == "id":
                continue
            if dtype.startswith("timestamp"):
                row[col] = "now()"
            elif dtype in _FILL:
                row[col] = _FILL[dtype]
        cols = list(row)
        marks = ["now()" if row[c] == "now()" else "%s" for c in cols]
        cur.execute(f"INSERT INTO {table} ({', '.join(cols)}) VALUES ({', '.join(marks)})",
                    [row[c] for c in cols if row[c] != "now()"])


def _pair_judgments(rows):
    with connection.cursor() as cur:
        cur.execute("""CREATE TABLE IF NOT EXISTS pair_judgments (
            id bigserial PRIMARY KEY, pid_a bigint, pid_b bigint, mode varchar(16), model varchar(64),
            same_product boolean, confidence double precision, relation varchar(20), created_at timestamptz DEFAULT now())""")
    for a, b, rel, same in rows:
        _insert("pair_judgments", {"pid_a": a, "pid_b": b, "mode": "text", "model": "gemma3:4b",
                                   "same_product": same, "relation": rel, "confidence": 0.8})


def _pair_decisions(rows, build=BUILD):
    with connection.cursor() as cur:
        cur.execute("""CREATE TABLE IF NOT EXISTS pair_decisions (
            id bigserial PRIMARY KEY, pid_a bigint NOT NULL, pid_b bigint NOT NULL, supplier_a bigint, supplier_b bigint,
            same_supplier boolean NOT NULL DEFAULT false, band varchar(16) NOT NULL, band_initial varchar(16) NOT NULL,
            reason varchar(32) NOT NULL, fused double precision, judge_relation varchar(20),
            build_version varchar(32) NOT NULL, created_at timestamptz NOT NULL DEFAULT now())""")
    for a, b, band, bi, reason, rel in rows:
        _insert("pair_decisions", {"pid_a": a, "pid_b": b, "same_supplier": False, "band": band, "band_initial": bi,
                                   "reason": reason, "judge_relation": rel, "build_version": build})


def _by_title(result):
    return {r.canonical_title[0]: r for r in result.rows}


def test_fallback_path_statuses_candidates_and_persist(build):
    _pair_judgments([(5, 21, "SAME", True), (1, 999, "DIFFERENT", False)])
    data = load_build(BUILD, prior_source="title_core")
    assert data.source == SOURCE_FALLBACK
    assert [m["cluster_id"] for m in data.recount_mismatches] == [build["F"].cluster_id]
    res = score_build(data, wconfig.WINNERS_V1)
    r = _by_title(res)
    assert {k: r[k].k for k in "ABCDEF"} == {"A": 1, "B": 2, "C": 2, "D": 3, "E": 0, "F": 1}
    assert r["A"].status == "VERIFIED" and r["A"].evidence.n_external_pairs == 0
    assert r["F"].status == "UNVERIFIED"  # no visual embedding: the duplicate search is nearly blind
    assert r["B"].status == "PENDING" and r["B"].evidence.n_gray_pending == 1
    assert r["C"].status == "REJECTED" and not r["C"].eligible
    assert not r["D"].eligible and r["D"].ineligible_reason.startswith("3 proveedores")
    assert r["E"].p_low is None and not r["E"].eligible
    assert r["A"].margin == pytest.approx(0.6)  # (25000 - 10000) / 25000
    assert r["A"].p_low > r["B"].p_low  # a pending lookalike and a second supplier cost probability
    assert r["A"].p_low_lb <= r["A"].p_low
    assert r["A"].is_candidate and r["A"].rank == 1
    assert r["D"].tier == "MEDIUM" and r["A"].tier == "UNIQUE"

    out = persist(res)
    assert out["created"] == 6
    w = WinnerV2.objects.get(cluster=build["A"])
    assert w.verification_status == "VERIFIED" and w.is_candidate and w.rank == 1
    assert w.breakdown["params"]["evidence_source"] == SOURCE_FALLBACK
    assert w.breakdown["score"]["margin"] == pytest.approx(0.6)
    assert w.breakdown["family"] is None  # no FAMILY parent in the fixture
    assert [e["step"] for e in w.verification_log][0] == "recount"
    assert w.verification_log[-1]["detail"].startswith("candidato (rank 1)")
    assert WinnerV2.objects.get(cluster=build["D"]).verification_log[-1]["detail"].startswith("no elegible: 3 proveedores")
    assert WinnerV2.objects.get(cluster=build["C"]).verification_log[-1]["n_suppliers_verified"] == 3
    assert ClusterV2.objects.get(pk=build["D"].pk).competition_tier == "MEDIUM"
    assert ClusterV2.objects.get(pk=build["F"].pk).competition_tier == "UNIQUE"

    # idempotent: a second run updates in place
    again = persist(score_build(load_build(BUILD, prior_source="title_core"), wconfig.WINNERS_V1))
    assert again["created"] == 0 and again["updated"] == 6
    assert WinnerV2.objects.filter(cluster__build_version=BUILD).count() == 6
    rebuilt = persist(score_build(load_build(BUILD, prior_source="title_core"), wconfig.WINNERS_V1), rebuild=True)
    assert rebuilt["deleted"] == 6 and rebuilt["created"] == 6


def test_winner_score_v22_strict_order_and_components(build):
    """H-153: candidates get strictly decreasing scores by rank; exact ties are split by 1e-9 steps."""
    _product(30, 5)
    _product(31, 6)
    twin_a, twin_b = _cluster("G gemelo", [30]), _cluster("H gemelo", [31])  # same price, stock, no photo
    res = score_build(load_build(BUILD, prior_source="title_core"), wconfig.WINNERS_V1)
    r = {row.cluster_id: row for row in res.rows}
    cands = sorted((row for row in res.rows if row.is_candidate), key=lambda row: row.rank)
    scores = [row.winner_score for row in cands]
    assert len(cands) >= 3 and all(a > b for a, b in zip(scores, scores[1:]))
    g, h = r[twin_a.cluster_id], r[twin_b.cluster_id]
    assert g.is_candidate and h.is_candidate and g.rank < h.rank  # cluster_id decides an exact tie
    assert g.winner_score - h.winner_score == pytest.approx(1e-9, abs=1e-12)
    # F (text-only singleton, same prices and stock) ties with both: F, G -1e-9, H -2e-9
    f = r[build["F"].cluster_id]
    assert f.rank < g.rank and h.breakdown["score"]["tie_break"] == pytest.approx(2e-9, abs=1e-12)
    sa = r[build["A"].cluster_id].breakdown["score"]
    assert sa["version"] == "wv2.2" and sa["has_photo"] is True and sa["has_pairs"] is True  # pair 1-3 (REJECT)
    assert g.breakdown["score"]["has_pairs"] is False and g.breakdown["score"]["terms"]["no_pairs"] == -0.005
    assert g.breakdown["score"]["has_photo"] is False and g.breakdown["score"]["stock"] == 5.0
    assert r[build["A"].cluster_id].rank == 1  # photo, pairs and margin 0.6 on top of the same p_low tier
    assert all(0.0 <= row.winner_score < 1.05 for row in res.rows)
    persist(res)
    w = WinnerV2.objects.get(cluster=twin_b)
    assert w.winner_score == pytest.approx(g.winner_score - 1e-9, abs=1e-12)  # stored with 9 decimals


def test_decisions_path_uses_bands_and_judge(build):
    _pair_decisions([
        (2, 20, "GRAY", "GRAY", "JUDGE_UNSURE", "UNSURE"),  # still pending
        (5, 21, "ACCEPT", "GRAY", "JUDGE_SAME", "SAME"),  # judged duplicate, not merged
        (1, 3, "GRAY", "GRAY", "JUDGE_DIFFERENT", None),  # odd row: reason decides -> DIFFERENT
        (4000, 4001, "REJECT", "GRAY", "JUDGE_DIFFERENT", "DIFFERENT_MODEL"),  # only for q_gray
    ])
    data = load_build(BUILD, prior_source="title_core")
    assert data.source == SOURCE_DECISIONS and data.source_build == BUILD
    assert data.q_gray_counts == (1, 1)
    r = _by_title(score_build(data, wconfig.WINNERS_V1))
    assert r["B"].status == "PENDING"
    assert r["C"].status == "REJECTED"
    assert r["A"].status == "VERIFIED" and r["A"].evidence.n_gray_judged == 1


def test_decisions_without_judged_pairs_estimate_q_from_pair_judgments(build):
    _pair_decisions([(2, 20, "GRAY", "GRAY", "GRAY_VISUAL", None), (5, 21, "GRAY", "GRAY", "GRAY_VISUAL", None)])
    _pair_judgments([(2, 20, "DIFFERENT_MODEL", False), (5, 21, "VARIANT", True), (1, 3, "SAME", True)])
    data = load_build(BUILD, prior_source="title_core")
    assert data.q_gray_counts == (1, 1)  # (1, 3) is not a GRAY pair of the decisions build
    assert data.q_gray_source.startswith("pair_judgments")
    r = _by_title(score_build(data, wconfig.WINNERS_V1))
    assert r["C"].status == "PENDING"  # pair_judgments never overrides the decisions build's verdicts


def test_placeholder_price_is_not_eligible(build):
    _product(30, 9, sale=1, sugg=127000)
    _cluster("G precio 1 COP", [30])
    r = _by_title(score_build(load_build(BUILD, prior_source="title_core"), wconfig.WINNERS_V1))
    assert not r["G"].eligible and r["G"].ineligible_reason.startswith("precio de venta no plausible")
    assert r["G"].margin is None


def test_local_fdr_cap_limits_candidates(build):
    data = load_build(BUILD, prior_source="title_core")
    strict = score_build(data, wconfig.merged(lfdr_max=0.0))
    assert not any(r.is_candidate for r in strict.rows if (r.p_low or 0.0) < 1.0)


def test_rho_mode_and_pi_lower_p_low(build):
    data = load_build(BUILD, prior_source="title_core")
    base_res = score_build(data, wconfig.WINNERS_V1)
    base = _by_title(base_res)
    rho = _by_title(score_build(data, wconfig.merged(error_model="rho")))
    # pure sampling effect: same prior, fewer suppliers seen (R04 §2.2). Refitting the prior at
    # the new pi is also supported (score_build(..., prior=None)) and can absorb the effect.
    low_pi = _by_title(score_build(data, wconfig.merged(pi=0.3), prior=base_res.prior))
    assert rho["B"].rho == pytest.approx(0.88 - 0.17)  # visual base, every gray pair unresolved
    assert rho["B"].evidence.units and not rho["B"].breakdown["pending"]["units"] == []
    assert low_pi["A"].p_low < base["A"].p_low


def test_visual_embedding_sets_visual_recall(build):
    r = _by_title(score_build(load_build(BUILD, prior_source="title_core"), wconfig.WINNERS_V1))
    assert r["A"].has_visual and r["A"].rho == pytest.approx(0.88)
    assert not r["F"].has_visual and r["F"].rho == pytest.approx(0.18)
    assert r["F"].p_low < r["A"].p_low  # same k = 1, lower recall


def test_command_dry_run_and_write(build, capsys):
    call_command("score_winners_v2", "--build", BUILD, "--dry-run", "--prior-source", "title_core")
    assert WinnerV2.objects.filter(cluster__build_version=BUILD).count() == 0
    call_command("score_winners_v2", "--build", BUILD, "--alpha", "0.2", "--prior-source", "title_core")
    assert WinnerV2.objects.filter(cluster__build_version=BUILD).count() == 6
    assert "candidates" in capsys.readouterr().out


def test_command_unknown_build():
    from django.core.management.base import CommandError

    with pytest.raises(CommandError):
        call_command("score_winners_v2", "--build", "no-existe")


def test_estimate_q_tiers_accept_and_pinning():
    judged = [("GRAY", 0.9, "SAME"), ("GRAY", 0.9, "DIFFERENT"), ("GRAY", 0.5, "DIFFERENT"),
              ("GRAY", 0.95, "SAME", False), ("GRAY", 0.95, "DIFFERENT", False), ("ACCEPT", 0.95, "SAME")]
    tiers, qa, counts = estimate_q(judged, wconfig.WINNERS_V1)
    # tiers: [no photo, photo & fused < 0.75, photo & fused >= 0.75]; Beta(2, 18); SAME / 0.5 (judge sensitivity)
    #   no photo:      1 SAME, 1 DIFF -> SAME_eff = min(2, 2) = 2, DIFF_eff = 0 -> (2 + 2) / 22
    #   photo < 0.75:  0 / 1          -> 2 / 21
    #   photo >= 0.75: 1 SAME, 1 DIFF -> 4 / 22
    # accept: Beta(5, 5) + 1 SAME -> 6 / 11
    assert tiers == pytest.approx([4 / 22, 2 / 21, 4 / 22]) and qa == pytest.approx(6 / 11)
    assert counts == {"gray_tiers": [[1, 1], [0, 1], [1, 1]], "accept": [1, 0], "judge_sensitivity": 0.5}
    raw, _, _ = estimate_q(judged, wconfig.merged(judge_sensitivity=1.0))
    assert raw == pytest.approx([3 / 22, 2 / 21, 3 / 22])  # without the correction
    cfg = wconfig.merged(q_gray_tiers_override=[0.1, 0.2, 0.3], q_counts_override={"pinned": True},
                         q_accept_override=0.4)
    assert estimate_q(judged, cfg) == ([0.1, 0.2, 0.3], 0.4, {"pinned": True})


def test_family_supplier_count_in_breakdown(build):
    fam = ClusterV2.objects.create(level=ClusterV2.LEVEL_FAMILY, canonical_title="familia", build_version=BUILD)
    ClusterV2.objects.filter(pk__in=[build["A"].pk, build["B"].pk]).update(parent=fam)
    r = _by_title(score_build(load_build(BUILD, prior_source="title_core"), wconfig.WINNERS_V1))
    assert r["A"].breakdown["family"] == {"cluster_id": fam.pk, "n_suppliers": 3}  # s1 (A) + s2, s3 (B)
    assert r["C"].breakdown["family"] is None


def test_decisions_of_another_build_are_used_only_with_a_warning(build):
    """Review 2 (H-189): a build without pair_decisions of its own was scored with the latest other
    build's decisions without any notice; a crash of build_clusters_v2 between writing the clusters
    and the decisions would then mix two builds silently."""
    _pair_decisions([(2, 20, "GRAY", "GRAY", "GRAY_VISUAL", None)], build="otro-build")
    msgs: list[str] = []
    data = load_build(BUILD, prior_source="title_core", progress=msgs.append)
    assert data.source == SOURCE_DECISIONS and data.source_build == "otro-build"
    assert any("WARNING" in m and "otro-build" in m for m in msgs), msgs
    msgs.clear()
    load_build(BUILD, decisions_build="otro-build", prior_source="title_core", progress=msgs.append)
    assert not any("WARNING" in m and "otro-build" in m for m in msgs)  # asked for explicitly


# --------------------------------------------------------------------------- pair scores (D-148)
def _scores(rows, version="ps1", features="psf-v1", pairs_build="rv-test"):
    from django.utils import timezone

    from saturation_engine.models import PairScore

    now = timezone.now()
    PairScore.objects.bulk_create([PairScore(pid_a=min(a, b), pid_b=max(a, b), p_same=p, model_version=version,
                                             features_version=features, scored_at=now,
                                             pairs_build_version=pairs_build) for a, b, p in rows])


def test_pair_scores_of_another_pairs_build_are_counted_and_warned(build, capsys):
    """D-164 / H-190: winners read p_same whatever candidate_pairs build it came from; now the rows
    of another build (or of unknown origin) are counted in the summary and a WARNING is printed."""
    from saturation_engine.services.winners_v2.pair_scores import attach_pair_scores

    _pair_decisions([(2, 20, "GRAY", "GRAY", "GRAY_VISUAL", None)])
    _scores([(2, 20, 0.003)], pairs_build="rv-old")
    _scores([(5, 21, 0.2)], pairs_build=None)
    data = load_build(BUILD, prior_source="title_core")
    info = attach_pair_scores(data, wconfig.WINNERS_V1)
    assert info["pairs_builds_current"] == ["rv-test"]
    assert (info["n_rows_other_pairs_build"], info["n_rows_unknown_pairs_build"]) == (1, 1)
    assert info["n_with_score"] == 1  # the rv-old score of 2-20 is still used: a warning, not a rejection
    call_command("score_winners_v2", "--build", BUILD, "--dry-run", "--prior-source", "title_core")
    out = capsys.readouterr().out
    assert "WARNING" in out and "rv-old" in out and "score_candidate_pairs" in out


def test_pair_scores_give_q_and_scorer_rejects_resolve(build):
    from saturation_engine.services.winners_v2.pair_scores import attach_pair_scores

    _pair_decisions([
        (2, 20, "GRAY", "GRAY", "GRAY_VISUAL", None),  # B: still pending, p_same = 0.003
        (5, 21, "REJECT", "GRAY", "SCORER_REJECT", None),  # C: resolved by the clusterizer's scorer
    ])
    _scores([(2, 20, 0.003), (5, 21, 0.002)])
    data = load_build(BUILD, prior_source="title_core")
    info = attach_pair_scores(data, wconfig.WINNERS_V1)
    assert (info["n_with_score"], info["n_gray_pending"], info["n_gray_pending_with_score"]) == (2, 1, 1)
    off = _by_title(score_build(data, wconfig.merged(use_pair_scores=False)))
    r = _by_title(score_build(data, wconfig.WINNERS_V1))
    (u,) = r["B"].evidence.units
    assert u.kind == "gray_pending" and u.q == pytest.approx(0.003)
    (u_off,) = off["B"].evidence.units
    assert u_off.q > 0.05  # the tier prior Beta(2, 18) without judged pairs
    assert r["B"].status == "PENDING" and r["B"].p_low > off["B"].p_low
    assert r["B"].breakdown["pending"]["pending_units_scored"] == 1
    assert r["B"].breakdown["params"]["version"] == "wv2.4"
    # a SCORER_REJECT is resolved, not a judge verdict: C is VERIFIED, not judged
    assert off["C"].evidence.n_gray_judged == 0 and r["C"].evidence.n_gray_scored == 1
    assert r["C"].status == "VERIFIED" and r["C"].evidence.units == []
    assert any(e.get("p_same") == pytest.approx(0.003) for e in r["B"].log)  # the UI log shows p_same


def test_pair_scores_of_other_features_are_ignored(build):
    from saturation_engine.services.winners_v2.pair_scores import attach_pair_scores

    _pair_decisions([(2, 20, "GRAY", "GRAY", "GRAY_VISUAL", None)])
    _scores([(2, 20, 0.003)], features="psf-v0")
    data = load_build(BUILD, prior_source="title_core")
    info = attach_pair_scores(data, wconfig.WINNERS_V1)
    assert info["n_rows_other_features"] == 1 and info["n_with_score"] == 0


def test_command_pair_scores_flags(build, tmp_path):
    import json

    _pair_decisions([(2, 20, "GRAY", "GRAY", "GRAY_VISUAL", None)])
    _scores([(2, 20, 0.003)])
    out = tmp_path / "s.json"
    call_command("score_winners_v2", "--build", BUILD, "--dry-run", "--prior-source", "title_core",
                 "--json-out", str(out))
    s = json.loads(out.read_text(encoding="utf-8"))
    assert s["pair_scores"]["enabled"] and s["pair_scores"]["n_gray_pending_with_score"] == 1
    assert s["model_version"] == "wv2.4"
    call_command("score_winners_v2", "--build", BUILD, "--dry-run", "--prior-source", "title_core",
                 "--no-pair-scores", "--json-out", str(out))
    assert json.loads(out.read_text(encoding="utf-8"))["pair_scores"] == {"enabled": False, "model_version": "ps1"}
