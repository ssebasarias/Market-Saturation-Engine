"""Clustering, winners and API count supplier identities (``supplier_groups`` sg-v1), not accounts (D-221).

Small fixtures: the clustering one reuses ``world`` of ``test_cluster_v2_db`` (projector cluster {1..5} of accounts
10, 20, 30, 40), the winners one ``build`` of ``test_winners_v2_db`` (cluster D = accounts 2, 3, 4).
"""

from __future__ import annotations

from decimal import Decimal

import numpy as np
import pytest
from django.contrib.auth import get_user_model
from django.core.management.base import CommandError
from rest_framework.test import APITestCase

from saturation_engine.models import ClusterMembershipV2, ClusterV2, Product, SupplierGroup, WinnerV2
from saturation_engine.models.warehouse import Supplier
from saturation_engine.services.clustering_v2 import arbiter as arb
from saturation_engine.services.clustering_v2 import bands as bd
from saturation_engine.services.clustering_v2 import data as cdata
from saturation_engine.services.clustering_v2.config import BANDS_V1
from saturation_engine.services.winners_v2 import config as wconfig
from saturation_engine.services.winners_v2.scoring import load_build, persist, score_build

from .test_cluster_v2_db import _run, world  # noqa: F401  (fixture)
from .test_winners_v2_db import BUILD as WBUILD
from .test_winners_v2_db import build  # noqa: F401  (fixture)


def _group(version="sg-v1", **members):
    """``_group(g10=[10, 20, 30])`` -> supplier_groups rows: every account of the list -> group 10."""
    for key, accounts in members.items():
        gid = int(key[1:])
        for s in accounts:
            Supplier.objects.get_or_create(supplier_id=s)
            SupplierGroup.objects.update_or_create(
                supplier_id=s, defaults={"group_id": gid, "version": version,
                                         "reason": "self" if s == gid else "phone", "evidence": {}})


# ── pure ──────────────────────────────────────────────────────────────────────
def test_map_identities_and_catalog_default():
    s = np.array([10, 20, -1, 30, 40], dtype=np.int64)
    assert cdata.map_identities(s, {20: 10, 10: 10, 40: 30, 30: 30}).tolist() == [10, 10, -1, 30, 30]
    assert cdata.map_identities(s, {}).tolist() == s.tolist()
    cat = cdata.Catalog.from_records([{"product_id": 1, "supplier_id": 7}, {"product_id": 2, "supplier_id": 8,
                                                                            "identity": 7}])
    assert cat.identities.tolist() == [7, 7] and cat.suppliers.tolist() == [7, 8]


def test_judge_priority_counts_identities():
    # clusters {1,2,3} (accounts 10,20,30) and {4,5,6} (40,50,60): 3 accounts each -> the gray pair 3-4 is class b;
    # with 20 ~ 10 and 50 ~ 40 both clusters have 2 identities -> class a (it can decide a winner)
    rows = [{"product_id": i, "supplier_id": s} for i, s in zip(range(1, 7), (10, 20, 30, 40, 50, 60))]
    cat = cdata.Catalog.from_records(rows)
    pt = bd.PairTable.from_records([{"pid_a": 3, "pid_b": 4, "supplier_a": 30, "supplier_b": 40, "visual_cos": 0.85,
                                     "title_cos_minilm": 0.5, "price_ratio": 0.9, "price_lo": 20000.0}])
    d = bd.classify_pairs(pt, BANDS_V1)
    assert d.band.tolist() == ["GRAY"]
    labels = np.array([0, 0, 0, 1, 1, 1])
    q_acc = arb.prioritize_gray(d, pt, cat.node_of, labels, cat.suppliers, cat.sellable)
    assert q_acc.prio[0] == "b"
    cdata.apply_supplier_identity(cat, "sg-v1", {10: 10, 20: 10, 40: 40, 50: 40})
    q_id = arb.prioritize_gray(d, pt, cat.node_of, labels, cat.identities, cat.sellable)
    assert q_id.prio[0] == "a"


# ── clustering (DB) ───────────────────────────────────────────────────────────
@pytest.mark.django_db
def test_build_clusters_counts_identities_by_default_when_supplier_groups_has_rows(world):  # noqa: F811
    from saturation_engine.services.clustering_v2 import persist

    _group(g10=[10, 20, 30])
    text = _run("--build", "t-id", "--no-judge")
    assert "identidad de proveedor: sg-v1" in text
    proj = ClusterV2.objects.get(build_version="t-id", level="PRODUCT", memberships__product_id=1)
    assert (proj.n_suppliers, proj.n_accounts, proj.supplier_identity_version) == (2, 4, "sg-v1")
    assert proj.competition_tier == "LOW"  # 2 identities (4 accounts would be MEDIUM)
    other = ClusterV2.objects.get(build_version="t-id", level="PRODUCT", memberships__product_id=11)
    assert (other.n_suppliers, other.n_accounts, other.supplier_identity_version) == (1, 1, "sg-v1")
    check = persist.consistency_check("t-id", "sg-v1")
    assert check["n_suppliers_mismatches"] == 0 and check["n_accounts_mismatches"] == 0
    assert check["clusters_fewer_identities"] == 1
    # the account-only recount disagrees with the stored identities: the check must use the version
    assert persist.consistency_check("t-id")["n_suppliers_mismatches"] == 1

    _run("--build", "t-acc", "--no-judge", "--supplier-identity", "none")
    proj = ClusterV2.objects.get(build_version="t-acc", level="PRODUCT", memberships__product_id=1)
    assert (proj.n_suppliers, proj.n_accounts, proj.supplier_identity_version) == (4, 4, None)
    assert proj.competition_tier == "MEDIUM"


@pytest.mark.django_db
def test_build_clusters_without_rows_counts_accounts_and_rejects_a_missing_version(world):  # noqa: F811
    _run("--build", "t-auto", "--no-judge")  # auto without supplier_groups rows -> accounts
    proj = ClusterV2.objects.get(build_version="t-auto", level="PRODUCT", memberships__product_id=1)
    assert (proj.n_suppliers, proj.n_accounts, proj.supplier_identity_version) == (4, 4, None)
    with pytest.raises(CommandError, match="supplier_groups no tiene filas"):
        _run("--build", "t-miss", "--no-judge", "--supplier-identity", "sg-v1")
    assert not ClusterV2.objects.filter(build_version="t-miss").exists()


# ── winners (DB) ──────────────────────────────────────────────────────────────
def _by_title(result):
    return {r.canonical_title[0]: r for r in result.rows}


@pytest.mark.django_db
def test_winners_count_identities(build):  # noqa: F811
    # D = accounts 2, 3, 4; 3 ~ 4 -> 2 identities; the lookalike of B (account 7) is account 2's identity
    _group(g3=[3, 4], g2=[2, 7])
    acc = _by_title(score_build(load_build(WBUILD, prior_source="title_core"), wconfig.WINNERS_V1))
    assert acc["D"].k == 3 and not acc["D"].eligible  # default "build": the build recorded no identity
    assert acc["B"].evidence.n_gray_pending == 1

    data = load_build(WBUILD, prior_source="title_core", supplier_identity="sg-v1")
    assert data.supplier_identity_version == "sg-v1" and data.supplier_identity_source == "option"
    assert data.recount_mismatches == [{"cluster_id": build["F"].cluster_id, "stored": 5, "recount": 1}]
    res = score_build(data, wconfig.WINNERS_V1)
    r = _by_title(res)
    assert (r["D"].k, r["D"].n_accounts) == (2, 3) and r["D"].eligible and r["D"].tier == "LOW"
    assert r["D"].p_low is not None and r["D"].p_low > acc["D"].p_low
    # the gray pair of B only reaches B's own identity: it cannot add a supplier any more
    assert r["B"].evidence.n_external_pairs == 0 and r["B"].p_low > acc["B"].p_low
    assert res.summary()["supplier_identity_version"] == "sg-v1"
    assert res.summary()["clusters_fewer_identities"] == 1
    persist(res)
    w = WinnerV2.objects.get(cluster=build["D"])
    assert w.n_suppliers == 2
    assert w.breakdown["n_accounts"] == 3 and w.breakdown["supplier_identity_version"] == "sg-v1"
    assert w.verification_log[0]["n_accounts"] == 3 and "3 cuentas, identidad sg-v1" in w.verification_log[0]["detail"]

    # a build recorded with sg-v1 is scored with it by default; its stored n_suppliers are identities
    ClusterV2.objects.filter(build_version=WBUILD).update(supplier_identity_version="sg-v1")
    ClusterV2.objects.filter(pk=build["D"].pk).update(n_suppliers=2)
    data = load_build(WBUILD, prior_source="title_core")
    assert (data.supplier_identity_version, data.supplier_identity_source) == ("sg-v1", "build")
    assert build["D"].cluster_id not in {m["cluster_id"] for m in data.recount_mismatches}
    none = load_build(WBUILD, prior_source="title_core", supplier_identity="none")
    assert none.supplier_identity_version is None
    assert {c.cluster_id: c.k for c in none.clusters}[build["D"].cluster_id] == 3


@pytest.mark.django_db
def test_winners_recorded_version_without_rows_is_an_error(build):  # noqa: F811
    from saturation_engine.services import supplier_identity as si

    ClusterV2.objects.filter(build_version=WBUILD).update(supplier_identity_version="sg-v1")
    with pytest.raises(si.IdentityUnavailable):
        load_build(WBUILD, prior_source="title_core")


# ── API ───────────────────────────────────────────────────────────────────────
IBUILD = "cv2-ident"


@pytest.mark.django_db
class IdentityApiTests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        s = {i: Supplier.objects.create(supplier_id=i, store_name=f"Tienda {i}") for i in (100, 101, 102, 103)}
        for sid, gid in ((100, 100), (101, 100), (102, 102)):  # 103 was loaded after the grouping: no row
            SupplierGroup.objects.create(supplier_id=sid, group_id=gid, version="sg-v1",
                                         reason="self" if sid == gid else "phone", evidence={})
        P = {pid: Product.objects.create(product_id=pid, supplier=s[sid], title=f"Lámpara {pid}",
                                         title_core="lampara luna", sale_price=Decimal(10000),
                                         suggested_price=Decimal(25000), listing_kind="PRODUCT")
             for pid, sid in ((1, 100), (2, 101), (3, 102), (4, 103))}
        fam = ClusterV2.objects.create(level="FAMILY", canonical_title="Lámparas", n_listings=3, n_suppliers=2,
                                       n_accounts=3, supplier_identity_version="sg-v1", build_version=IBUILD)
        cls.c = ClusterV2.objects.create(level="PRODUCT", parent=fam, canonical_title="Lámpara luna",
                                         representative_product=P[1], n_listings=3, n_suppliers=2, n_accounts=3,
                                         supplier_identity_version="sg-v1", competition_tier="LOW",
                                         build_version=IBUILD)
        cls.old = ClusterV2.objects.create(level="PRODUCT", canonical_title="Lámpara vieja",
                                           representative_product=P[4], n_listings=1, n_suppliers=1,
                                           competition_tier="UNIQUE", build_version=IBUILD)
        for pid in (1, 2, 3):
            for c in (cls.c, fam):
                ClusterMembershipV2.objects.create(product=P[pid], cluster=c, level=c.level,
                                                   join_method="TITLE_EXACT", build_version=IBUILD)
        ClusterMembershipV2.objects.create(product=P[4], cluster=cls.old, level="PRODUCT",
                                           join_method="SINGLETON", build_version=IBUILD)
        WinnerV2.objects.create(cluster=cls.c, n_suppliers=2, p_low_saturation=0.8, winner_score=0.7, rank=1,
                                is_candidate=True, verification_status="VERIFIED", build_version=IBUILD,
                                breakdown={"n_accounts": 3, "supplier_identity_version": "sg-v1"})
        WinnerV2.objects.create(cluster=cls.old, n_suppliers=1, p_low_saturation=0.9, winner_score=0.6, rank=2,
                                is_candidate=True, verification_status="VERIFIED", build_version=IBUILD,
                                breakdown={})
        cls.staff = get_user_model().objects.create_user("owner-id", password="x", is_staff=True)

    def setUp(self):
        self.client.force_authenticate(self.staff)

    def test_winner_cards_expose_accounts(self):
        cards = {c["cluster_id"]: c for c in self.client.get(f"/api/v2/winners/?build={IBUILD}").json()["results"]}
        card = cards[self.c.pk]
        assert (card["n_suppliers"], card["n_accounts"], card["supplier_identity_version"]) == (2, 3, "sg-v1")
        old = cards[self.old.pk]
        assert old["n_accounts"] is None and old["supplier_identity_version"] is None  # build before 0023

    def test_cluster_detail_group_id_per_listing(self):
        d = self.client.get(f"/api/v2/clusters/{self.c.pk}/").json()
        assert (d["n_suppliers"], d["n_accounts"], d["supplier_identity_version"]) == (2, 3, "sg-v1")
        groups = {m["id"]: (m["supplier_id"], m["group_id"]) for m in d["members"]}
        assert groups == {1: (100, 100), 2: (101, 100), 3: (102, 102)}
        assert d["winner_detail"]["n_accounts"] == 3
        old = self.client.get(f"/api/v2/clusters/{self.old.pk}/").json()
        assert [m["group_id"] for m in old["members"]] == [103]  # no supplier_groups row: its own identity

    def test_families_count_identities(self):
        fam = self.client.get(f"/api/v2/families/?build={IBUILD}").json()["results"][0]
        assert (fam["total_suppliers"], fam["total_accounts"]) == (2, 3)
