"""API v2 (`/api/v2/`): status codes, filters, label validation and graceful degradation.

The views read `candidate_pairs`, `pair_judgments`, `product_concepts` and
`concepts` defensively (D-112):

* `candidate_pairs` comes from migration 0008: rows are created through the
  `CandidatePair` model; "table missing" is simulated with `tables_hidden`
  (rename inside the test transaction) and "migrated but empty" is the default.
* `pair_judgments` (feat/pair-judge) and `product_concepts` / `concepts`
  (feat/concept-v2) are not migrated on this branch yet: `ad_hoc_table` creates
  them with raw DDL only if no migration did, and drops them afterwards. Their
  DDL and INSERTs list the NOT NULL columns of the models on those branches, so
  the same rows fit the real tables once they are merged.
"""

from __future__ import annotations

import os
from contextlib import contextmanager
from datetime import timedelta
from decimal import Decimal
from unittest import mock

import pytest
from django.contrib.auth import get_user_model
from django.db import connection
from django.utils import timezone
from rest_framework.test import APITestCase

from saturation_engine.models import (
    CandidatePair, ClusterMembershipV2, ClusterV2, ImageHash, PairDecision, PairLabel, Product, ProductImage,
    WinnerV2,
)
from saturation_engine.models.warehouse import Supplier
from saturation_engine.services.winners_v2 import vigencia as vg
from saturation_engine.views.v2.builders import LEVEL_LABEL, LEVEL_ORDER, saturation_level
from tests.optional_tables import ad_hoc_table, tables_hidden

BUILD = "cv2-test"
OPTIONAL_TABLES = ("candidate_pairs", "pair_judgments", "product_concepts", "concepts")


# ── fixtures helpers ──────────────────────────────────────────────────────────
def mk_product(pid, supplier, title, core, price=10000, suggested=20000, image=True, kind="PRODUCT"):
    return Product.objects.create(
        product_id=pid,
        supplier=supplier,
        title=title,
        title_core=core,
        sale_price=Decimal(price),
        suggested_price=Decimal(suggested),
        url_image_s3=f"https://cdn.example/{pid}.jpg" if image else None,
        raw_data={"gallery": [{"urlS3": f"colombia/products/{pid}/main.jpg"}]},
        listing_kind=kind,
    )


def mk_cluster(level, title, members, *, parent=None, build=BUILD, dominio="mascotas", tier="auto",
               concept_key="mascotas/aseo"):
    n_sup = len({p.supplier_id for p in members})
    c = ClusterV2.objects.create(
        level=level,
        parent=parent,
        canonical_title=title,
        dominio_uso=dominio,
        concept_key=concept_key,
        representative_product=members[0] if members else None,
        n_listings=len(members),
        n_suppliers=n_sup,
        price_min=Decimal("10000"),
        price_median=Decimal("15000"),
        price_max=Decimal("20000"),
        competition_tier=({1: "UNIQUE", 2: "LOW"}.get(n_sup, "MEDIUM") if tier == "auto" else tier)
        if level == ClusterV2.LEVEL_PRODUCT else None,
        build_version=build,
    )
    for i, p in enumerate(members):
        ClusterMembershipV2.objects.create(
            product=p, cluster=c, level=level,
            join_method="TITLE_EXACT" if level == ClusterV2.LEVEL_PRODUCT else "PROPAGATED",
            join_confidence=1.0 - i * 0.05 if level == ClusterV2.LEVEL_PRODUCT else None,
            build_version=build,
        )
    return c


def mk_winner(cluster, status, p, score, rank, candidate=True):
    return WinnerV2.objects.create(
        cluster=cluster, n_suppliers=cluster.n_suppliers, p_low_saturation=p, s_upper90=cluster.n_suppliers + 1.5,
        margin_est=0.5, winner_score=score, rank=rank, is_candidate=candidate, verification_status=status,
        verification_log=[{"step": "judge", "verdict": "DIFFERENT"}], breakdown={"p": p}, build_version=BUILD,
    )


# Mirrors PairJudgment (feat/pair-judge): every NOT NULL column is filled by the INSERT below.
PJ_DDL = """
CREATE TABLE IF NOT EXISTS pair_judgments (
    id bigserial PRIMARY KEY, pid_a bigint NOT NULL, pid_b bigint NOT NULL,
    mode varchar(16) NOT NULL, model varchar(64) NOT NULL, prompt_version varchar(32) NOT NULL,
    same_product boolean NOT NULL, confidence double precision NOT NULL, relation varchar(20) NOT NULL,
    reasoning text NOT NULL, attributes_a jsonb NOT NULL, attributes_b jsonb NOT NULL, evidence jsonb NOT NULL,
    latency_s double precision, output_tokens integer, input_hash varchar(40) NOT NULL,
    created_at timestamptz NOT NULL
)"""

# Mirror Concept / ProductConcept (feat/concept-v2).
CONCEPTS_DDL = """
CREATE TABLE IF NOT EXISTS concepts (
    concept_key varchar(200) PRIMARY KEY, dominio_uso varchar(64) NOT NULL,
    nombre_canonico varchar(255) NOT NULL, n_products integer NOT NULL, aliases jsonb NOT NULL,
    created_at timestamptz NOT NULL, updated_at timestamptz NOT NULL
)"""

PC_DDL = """
CREATE TABLE IF NOT EXISTS product_concepts (
    product_id bigint PRIMARY KEY, dominio_uso varchar(64) NOT NULL, tipo_objeto varchar(255) NOT NULL,
    funcion_principal varchar(255) NOT NULL, usuario_objetivo varchar(64) NOT NULL,
    concepto varchar(255) NOT NULL, atributos_variante jsonb NOT NULL, marca_modelo varchar(255),
    es_combo boolean NOT NULL, es_producto_vendible boolean NOT NULL, motivo_no_vendible varchar(255),
    source varchar(32) NOT NULL, model varchar(64) NOT NULL, prompt_version varchar(32) NOT NULL,
    raw_json jsonb NOT NULL, concept_key varchar(200),
    created_at timestamptz NOT NULL, updated_at timestamptz NOT NULL
)"""


def create_candidate_pairs(rows):
    """``(a, b, visual_cos, title_cos_minilm)`` rows into the migrated table (``pid_a < pid_b``)."""
    supplier = dict(Product.objects.values_list("product_id", "supplier_id"))
    pairs = []
    for a, b, vis, title in rows:
        a, b = min(a, b), max(a, b)
        pairs.append(CandidatePair(
            pid_a=a, pid_b=b, supplier_a=supplier.get(a), supplier_b=supplier.get(b),
            same_supplier=supplier.get(a) == supplier.get(b), visual_cos=vis, title_cos_minilm=title,
            lanes=[CandidatePair.LANE_VISUAL], build_version="test",
        ))
    CandidatePair.objects.bulk_create(pairs)


@contextmanager
def pair_judgments(rows):
    """``pair_judgments`` holding ``(a, b, same_product, confidence, relation)`` rows."""
    with ad_hoc_table("pair_judgments", PJ_DDL), connection.cursor() as cur:
        for a, b, same, conf, rel in rows:
            cur.execute(
                "INSERT INTO pair_judgments (pid_a, pid_b, mode, model, prompt_version, same_product, confidence, "
                "relation, reasoning, attributes_a, attributes_b, evidence, input_hash, created_at) "
                "VALUES (%s, %s, 'text', 'gemma3:4b', 'test', %s, %s, %s, 'prueba', '{}', '{}', '{}', '', now())",
                [min(a, b), max(a, b), same, conf, rel],
            )
        yield


@contextmanager
def concept_tables(concepts, cards):
    """``concepts`` rows ``(concept_key, nombre_canonico)`` and ``product_concepts`` rows
    ``(product_id, concept_key | None, es_producto_vendible)``."""
    with ad_hoc_table("concepts", CONCEPTS_DDL), ad_hoc_table("product_concepts", PC_DDL):
        with connection.cursor() as cur:
            for key, name in concepts:
                cur.execute(
                    "INSERT INTO concepts (concept_key, dominio_uso, nombre_canonico, n_products, aliases, "
                    "created_at, updated_at) VALUES (%s, 'mascotas', %s, 0, '[]', now(), now())",
                    [key, name],
                )
            for pid, key, sellable in cards:
                cur.execute(
                    "INSERT INTO product_concepts (product_id, dominio_uso, tipo_objeto, funcion_principal, "
                    "usuario_objetivo, concepto, atributos_variante, es_combo, es_producto_vendible, source, model, "
                    "prompt_version, raw_json, concept_key, created_at, updated_at) "
                    "VALUES (%s, 'mascotas', '', '', '', '', '{}', false, %s, 'LLM', '', '', '{}', %s, now(), now())",
                    [pid, sellable, key],
                )
        yield


class V2Base(APITestCase):
    """Two families' worth of data in build ``cv2-test`` plus an older-looking demo build."""

    @classmethod
    def setUpTestData(cls):
        s = [Supplier.objects.create(supplier_id=100 + i, store_name=f"Tienda {i}") for i in range(6)]
        cls.s = s
        P = {}
        P[1] = mk_product(1, s[0], "Cepillo vapor mascotas", "cepillo vapor mascotas", 7500, 15000)
        P[2] = mk_product(2, s[1], "CEPILLO VAPOR MASCOTAS gris", "cepillo vapor mascotas", 5000, 12000)
        P[3] = mk_product(3, s[2], "Fuente de agua para mascotas", "fuente de agua para mascotas", 30000, 45000)
        P[4] = mk_product(4, s[3], "Audífonos F9", "audifonos f9", 20000, 35000)
        P[5] = mk_product(5, s[4], "AUDIFONOS F9 negro", "audifonos f9", 21000, 36000)
        P[6] = mk_product(6, s[5], "Audifonos F9 pro", "audifonos f9", 22000, 30000)
        # Not clustered: same title_core as #3 from another supplier (fallback pairs) and a neighbour.
        P[7] = mk_product(7, s[4], "Fuente agua mascotas", "fuente de agua para mascotas", 31000, 44000)
        P[8] = mk_product(8, s[3], "Cepillo a vapor para gatos", "cepillo a vapor para gatos", 8000, 16000)
        cls.P = P

        cls.fam_pets = mk_cluster(ClusterV2.LEVEL_FAMILY, "Accesorios para mascotas", [P[1], P[2], P[3]])
        cls.c_brush = mk_cluster(ClusterV2.LEVEL_PRODUCT, "Cepillo vapor mascotas", [P[1], P[2]], parent=cls.fam_pets)
        cls.c_fountain = mk_cluster(ClusterV2.LEVEL_PRODUCT, "Fuente de agua", [P[3]], parent=cls.fam_pets)
        cls.fam_audio = mk_cluster(ClusterV2.LEVEL_FAMILY, "Audífonos", [P[4], P[5], P[6]],
                                   dominio="audio_video", concept_key="audio_video/audifonos")
        cls.c_f9 = mk_cluster(ClusterV2.LEVEL_PRODUCT, "Audífonos F9", [P[4], P[5], P[6]], parent=cls.fam_audio,
                              dominio="audio_video", concept_key="audio_video/audifonos", tier=None)

        cls.w_brush = mk_winner(cls.c_brush, "VERIFIED", 0.73, 0.70, 1)
        cls.w_fountain = mk_winner(cls.c_fountain, "PENDING", 0.90, 0.60, 2)
        cls.w_f9 = mk_winner(cls.c_f9, "REJECTED", 0.10, 0.20, None, candidate=False)

        # Demo build created *after* the real one: the API must still default to the real build.
        cls.demo = mk_cluster(ClusterV2.LEVEL_PRODUCT, "Demo", [P[8]], build="demo")
        WinnerV2.objects.create(cluster=cls.demo, n_suppliers=1, winner_score=0.99, verification_status="VERIFIED",
                                build_version="demo")

        cls.staff = get_user_model().objects.create_user("owner", password="x", is_staff=True)

    def setUp(self):
        self.client.force_authenticate(self.staff)


# ── overview ──────────────────────────────────────────────────────────────────
@pytest.mark.django_db
class OverviewV2Tests(V2Base):
    def test_counts_and_default_build_prefers_non_demo(self):
        r = self.client.get("/api/v2/overview/")
        assert r.status_code == 200
        d = r.json()
        assert d["build_version"] == BUILD and d["is_demo"] is False
        assert {b["build_version"] for b in d["builds"]} == {BUILD, "demo"}
        assert d["clusters"] == {"PRODUCT": 3, "FAMILY": 2, "product_without_family": 0}
        # c_f9 has competition_tier NULL → derived from n_suppliers=3 → MEDIUM
        assert d["tiers"]["LOW"] == 1 and d["tiers"]["UNIQUE"] == 1 and d["tiers"]["MEDIUM"] == 1
        assert d["winners"]["by_status"] == {"UNVERIFIED": 0, "PENDING": 1, "VERIFIED": 1, "REJECTED": 1}
        assert d["winners"]["candidates"] == 2
        # H-151: a winner is a candidate; the F9 row (REJECTED) is a scored cluster, not a winner
        assert d["winners"]["candidates_by_status"] == {"UNVERIFIED": 0, "PENDING": 1, "VERIFIED": 1, "REJECTED": 0}
        assert {x["dominio_uso"]: x["n_winners"] for x in d["dominios"]} == {"mascotas": 2, "audio_video": 0}
        assert d["products"]["total"] == 8 and d["products"]["sellable"] == 8
        assert d["suppliers"]["with_sellable"] == 6

    def test_optional_tables_missing_degrade(self):
        with tables_hidden(*OPTIONAL_TABLES):
            d = self.client.get("/api/v2/overview/").json()
        assert d["candidate_pairs"] == {"available": False, "count": None}
        assert d["pair_judgments"] == {"available": False, "count": None}
        assert d["concepts"]["available"] is False and d["concepts"]["coverage_pct"] is None

    def test_candidate_pairs_migrated_but_empty(self):
        d = self.client.get("/api/v2/overview/").json()
        assert d["candidate_pairs"] == {"available": True, "count": 0}

    def test_optional_tables_present(self):
        create_candidate_pairs([(1, 2, 0.9, 0.8), (3, 7, 0.85, 0.9)])
        self.enterContext(concept_tables([("mascotas/aseo", "Aseo de mascotas")],
                                         [(1, "mascotas/aseo", True), (2, None, True)]))
        d = self.client.get("/api/v2/overview/").json()
        assert d["candidate_pairs"] == {"available": True, "count": 2}
        assert d["concepts"]["products_with_card"] == 2
        assert d["concepts"]["products_with_concept"] == 1
        assert d["concepts"]["coverage_pct"] == 12.5
        assert d["concepts"]["sellable_by_llm"] == 2 and d["concepts"]["n_concepts"] == 1
        # concept names flow into cards
        card = self.client.get("/api/v2/winners/?q=cepillo").json()["results"][0]
        assert card["concept_name"] == "Aseo de mascotas"

    def test_build_param(self):
        d = self.client.get("/api/v2/overview/?build=demo").json()
        assert d["build_version"] == "demo" and d["is_demo"] is True
        assert d["clusters"]["PRODUCT"] == 1

    def test_requires_admin_when_demo_api_closed(self):
        self.client.force_authenticate(None)
        with mock.patch.dict(os.environ, {"DEMO_OPEN_API": "0"}):
            assert self.client.get("/api/v2/overview/").status_code == 403
            assert self.client.post("/api/v2/review/pairs/", {}, format="json").status_code == 403


@pytest.mark.django_db
class OverviewEmptyTests(APITestCase):
    def test_empty_database(self):
        with mock.patch.dict(os.environ, {"DEMO_OPEN_API": "1"}):
            d = self.client.get("/api/v2/overview/").json()
            assert d["build_version"] is None
            assert d["clusters"]["PRODUCT"] == 0 and d["winners"]["total"] == 0
            r = self.client.get("/api/v2/winners/")
            assert r.status_code == 200 and r.json()["count"] == 0
            assert self.client.get("/api/v2/families/").json()["count"] == 0


# ── winners ───────────────────────────────────────────────────────────────────
@pytest.mark.django_db
class WinnersV2Tests(V2Base):
    def ids(self, url):
        r = self.client.get(url)
        assert r.status_code == 200, r.content
        return [c["cluster_id"] for c in r.json()["results"]]

    def test_card_fields_and_default_order(self):
        r = self.client.get("/api/v2/winners/")
        d = r.json()
        assert d["count"] == 3 and d["page_size"] == 24 and d["build_version"] == BUILD
        assert [c["cluster_id"] for c in d["results"]] == [self.c_brush.pk, self.c_fountain.pk, self.c_f9.pk]
        card = d["results"][0]
        assert card["canonical_title"] == "Cepillo vapor mascotas"
        assert card["image"] == "https://cdn.example/1.jpg"
        assert card["n_suppliers"] == 2 and card["competition_tier"] == "LOW"
        assert card["verification_status"] == "VERIFIED" and card["p_low_saturation"] == 0.73
        assert card["price_min"] == 10000.0 and card["price_max"] == 20000.0
        assert card["supplier_names"] == ["Tienda 0", "Tienda 1"]
        assert card["family_id"] == self.fam_pets.pk and card["family_title"] == "Accesorios para mascotas"
        assert card["n_listings"] == 2 and card["dominio_uso"] == "mascotas"
        assert card["concept_name"] is None  # no concepts table

    def test_filters(self):
        assert self.ids("/api/v2/winners/?status=VERIFIED") == [self.c_brush.pk]
        assert self.ids("/api/v2/winners/?status=pending,verified") == [self.c_brush.pk, self.c_fountain.pk]
        assert self.ids("/api/v2/winners/?tier=UNIQUE") == [self.c_fountain.pk]
        assert self.ids("/api/v2/winners/?tier=MEDIUM") == [self.c_f9.pk]  # derived tier (NULL column)
        assert self.ids("/api/v2/winners/?dominio=audio_video") == [self.c_f9.pk]
        assert self.ids("/api/v2/winners/?q=Audífonos") == [self.c_f9.pk]
        assert self.ids("/api/v2/winners/?q=AUDIFONOS") == [self.c_f9.pk]  # accent-folded title_core
        assert self.ids("/api/v2/winners/?min_p=0.8") == [self.c_fountain.pk]
        assert self.ids("/api/v2/winners/?candidate=1") == [self.c_brush.pk, self.c_fountain.pk]
        assert self.ids("/api/v2/winners/?build=demo") == [self.demo.pk]

    def test_search_is_word_order_insensitive(self):
        # H-154: every word must match, in any order (it used to be one icontains on the phrase)
        assert self.ids("/api/v2/winners/?q=vapor%20cepillo") == [self.c_brush.pk]
        assert self.ids("/api/v2/winners/?q=cepillo%20vapor") == [self.c_brush.pk]
        assert self.ids("/api/v2/winners/?q=mascotas%20vapor%20cepillo") == [self.c_brush.pk]
        assert self.ids("/api/v2/winners/?q=f9%20AUDIFONOS") == [self.c_f9.pk]  # folded title_core per word
        assert self.ids("/api/v2/winners/?q=cepillo%20audifonos") == []

    def test_verified_suppliers_fall_back_to_the_verification_log(self):
        # H-154: ClusterV2.n_suppliers_verified is NULL in almost every cluster of cv2.1
        WinnerV2.objects.filter(pk=self.w_brush.pk).update(verification_log=[
            {"step": "recount", "n_suppliers": 2},
            {"step": "result", "status": "VERIFIED", "n_suppliers_verified": 2},
        ])
        WinnerV2.objects.filter(pk=self.w_fountain.pk).update(verification_log=[{"step": "result", "status": "PENDING"}])
        cards = {c["cluster_id"]: c for c in self.client.get("/api/v2/winners/").json()["results"]}
        assert cards[self.c_brush.pk]["n_suppliers_verified"] == 2
        assert cards[self.c_fountain.pk]["n_suppliers_verified"] is None
        d = self.client.get(f"/api/v2/clusters/{self.c_brush.pk}/").json()
        assert d["n_suppliers_verified"] == 2 and d["winner_detail"]["verification_status"] == "VERIFIED"
        ClusterV2.objects.filter(pk=self.c_brush.pk).update(n_suppliers_verified=3)  # the clusterizer's value wins
        assert self.client.get(f"/api/v2/clusters/{self.c_brush.pk}/").json()["n_suppliers_verified"] == 3

    def test_ordering(self):
        assert self.ids("/api/v2/winners/?ordering=p_low") == [self.c_fountain.pk, self.c_brush.pk, self.c_f9.pk]
        assert self.ids("/api/v2/winners/?ordering=rank") == [self.c_brush.pk, self.c_fountain.pk, self.c_f9.pk]
        assert self.ids("/api/v2/winners/?ordering=-score") == [self.c_f9.pk, self.c_fountain.pk, self.c_brush.pk]
        assert self.ids("/api/v2/winners/?ordering=suppliers")[0] == self.c_fountain.pk

    def test_ranking_v2_fields_filter_and_ordering(self):
        # D-230: before ranking-v2 the columns are NULL and ?deliverable=1 returns nothing
        d = self.client.get("/api/v2/winners/").json()
        assert d["ranking_version"] is None
        card = d["results"][0]
        assert card["is_deliverable"] is None and card["rank_v2"] is None and card["gate_failed"] == []
        assert self.ids("/api/v2/winners/?deliverable=1") == []
        gate = {"passed": False, "failed": ["precio_bajo", "titulo_generico"], "values": {"sale_price": 5000}}
        WinnerV2.objects.filter(pk=self.w_brush.pk).update(
            is_deliverable=False, winner_score_v2=5.3, rank_v2=None, ranking_version="ranking-v2",
            ranking_breakdown={"version": "ranking-v2", "candidate": True, "gate": gate})
        WinnerV2.objects.filter(pk=self.w_fountain.pk).update(
            is_deliverable=True, winner_score_v2=4.51, rank_v2=1, ranking_version="ranking-v2",
            ranking_breakdown={"version": "ranking-v2", "candidate": True, "gate": {"passed": True, "failed": []}})
        WinnerV2.objects.filter(pk=self.w_f9.pk).update(
            is_deliverable=False, ranking_version="ranking-v2", ranking_breakdown={"candidate": False})
        d = self.client.get("/api/v2/winners/?deliverable=1").json()
        assert [c["cluster_id"] for c in d["results"]] == [self.c_fountain.pk] and d["ranking_version"] == "ranking-v2"
        assert self.ids("/api/v2/winners/?deliverable=0") == [self.c_brush.pk, self.c_f9.pk]
        # rank_v2 first (NULLs last), then winner_score_v2
        assert self.ids("/api/v2/winners/?ordering=rank_v2") == [self.c_fountain.pk, self.c_brush.pk, self.c_f9.pk]
        assert self.ids("/api/v2/winners/?ordering=score_v2") == [self.c_brush.pk, self.c_fountain.pk, self.c_f9.pk]
        cards = {c["cluster_id"]: c for c in self.client.get("/api/v2/winners/").json()["results"]}
        assert cards[self.c_brush.pk]["gate_failed"] == ["precio_bajo", "titulo_generico"]
        assert cards[self.c_fountain.pk]["rank_v2"] == 1 and cards[self.c_fountain.pk]["winner_score_v2"] == 4.51
        assert cards[self.c_fountain.pk]["is_deliverable"] is True
        assert cards[self.c_fountain.pk]["rank"] == self.w_fountain.rank  # v1 rank untouched
        det = self.client.get(f"/api/v2/clusters/{self.c_brush.pk}/").json()["winner_detail"]
        assert det["ranking"]["version"] == "ranking-v2" and det["ranking"]["breakdown"]["gate"]["failed"][0] == "precio_bajo"
        assert det["is_deliverable"] is False
        assert self.client.get("/api/v2/winners/?deliverable=maybe").status_code == 400

    def _explorer_rows(self):
        def set_(w, p, view, gate, sale, margin, rel, value, demand=0, failed=(), ci=(1, 2), sugg=None):
            WinnerV2.objects.filter(pk=w.pk).update(
                p_le1=p[0], p_le2=p[1], p_le3=p[2], p_le4=p[3], sat_view_m=view, gate_passed=gate,
                value_sale_price=sale, value_margin_abs=margin, value_margin_rel=rel, value_score=value,
                demand_users=demand, demand_units=demand * 10.0, explorer_version="sat-v1",
                explorer_breakdown={"version": "sat-v1", "k": w.n_suppliers, "s_ci90": list(ci), "p_source": "posterior",
                                    "view_m": view, "not_eligible": {"1": "2 proveedores (> 1)"} if w.n_suppliers > 1
                                    else {}, "gate": {"source": "computed:ranking-v2m", "failed": list(failed),
                                                      "values": {"suggested_price": sugg, "stock_total": 50}},
                                    "order": {"margin_bucket": 2, "established": 1, "signals": {"stock": True}}})
        set_(self.w_fountain, (0.80, 0.90, 0.99, 1.0), 1, True, 30000, 15000, 0.33, 0.31, demand=3, sugg=45000)
        set_(self.w_brush, (0.10, 0.73, 0.95, 0.99), 2, False, 6250, 7000, 0.50, 0.10, failed=["precio_bajo"],
             ci=(2, 3))
        set_(self.w_f9, (0.0, 0.10, 0.85, 0.97), 3, True, 21000, 14000, 0.40, 0.20, demand=8, ci=(3, 4))

    def test_saturation_explorer_filters_and_order(self):
        # D-420: before the explorer the default view is unchanged and the block is null
        before = self.ids("/api/v2/winners/")
        d = self.client.get("/api/v2/winners/").json()
        assert d["explorer_version"] is None and d["results"][0]["explorer"] is None
        assert self.ids("/api/v2/winners/?max_suppliers=2") == []
        self._explorer_rows()
        assert self.ids("/api/v2/winners/") == before  # default view unchanged
        f, b, f9 = self.c_fountain.pk, self.c_brush.pk, self.c_f9.pk
        assert self.ids("/api/v2/winners/?max_suppliers=1") == [f]
        # score_m = band(P(S <= m)) + value_score: m=2: fountain lfdr .10 -> band 2; brush lfdr .27 -> 0
        assert self.ids("/api/v2/winners/?max_suppliers=2") == [f, b]
        # m=3: fountain band 5, brush lfdr .05 -> band 3, f9 lfdr .15 -> band 1 (nested views)
        d = self.client.get("/api/v2/winners/?max_suppliers=3").json()
        assert [c["cluster_id"] for c in d["results"]] == [f, b, f9] and d["max_suppliers"] == 3
        assert d["ordering"] == "score_m" and d["explorer_version"] == "sat-v1"
        assert d["explorer_counts"] == {"1": {"view": 1, "deliverable": 1}, "2": {"view": 2, "deliverable": 1},
                                        "3": {"view": 3, "deliverable": 2}, "4": {"view": 3, "deliverable": 2}}
        # the chips count with the value filters of the request (margin ≥ 10,000 drops the brush)
        d10 = self.client.get("/api/v2/winners/?max_suppliers=1&min_margin=10000").json()
        assert d10["explorer_counts"]["3"] == {"view": 2, "deliverable": 2}
        card = {c["cluster_id"]: c for c in d["results"]}[f9]
        x = card["explorer"]
        assert x["p_le"]["3"] == 0.85 and x["s_ci90"] == [3, 4] and x["view_m"] == 3 and x["gate_passed"] is True
        assert x["score_m"] == pytest.approx(1.2) and x["demand_users"] == 8 and x["margin_abs"] == 14000
        assert card["n_suppliers"] == 3 and card["is_candidate"] is False
        # "deliverable" with max_suppliers = the explorer gate (on non-candidates too)
        assert self.ids("/api/v2/winners/?max_suppliers=3&deliverable=1") == [f, f9]
        assert self.ids("/api/v2/winners/?max_suppliers=3&min_margin=10000") == [f, f9]
        assert self.ids("/api/v2/winners/?max_suppliers=3&min_margin_pct=0.45") == [b]
        assert self.ids("/api/v2/winners/?max_suppliers=4&min_price=20000&max_price=25000") == [f9]
        assert self.ids("/api/v2/winners/?max_suppliers=4&suppliers=3") == [f9]
        assert self.ids("/api/v2/winners/?max_suppliers=3&min_p=0.9") == [f, b]  # P(S <= 3)
        assert self.ids("/api/v2/winners/?max_suppliers=4&min_demand=5") == [f9]
        assert self.ids("/api/v2/winners/?max_suppliers=4&ordering=demand") == [f9, f, b]
        assert self.ids("/api/v2/winners/?max_suppliers=3&ordering=p_m") == [f, b, f9]
        assert self.ids("/api/v2/winners/?max_suppliers=3&ordering=-score_m") == [f9, b, f]
        assert self.ids("/api/v2/winners/?max_suppliers=2&scope=all") == [f, b]
        # the value filters also work without max_suppliers (on the columns; NULL rows drop out)
        assert self.ids("/api/v2/winners/?min_margin=10000&ordering=margin_abs") == [f, f9]
        for qs in ("max_suppliers=5", "max_suppliers=x", "ordering=p_m", "ordering=score_m", "min_margin_pct=2",
                   "min_price=-1", "scope=bogus", "suppliers=a"):
            r = self.client.get(f"/api/v2/winners/?{qs}")
            assert r.status_code == 400, qs
        det = self.client.get(f"/api/v2/clusters/{f}/").json()["winner_detail"]
        assert det["explorer"]["p_le"]["1"] == 0.8 and det["explorer"]["suggested_price"] == 45000
        # D-395: suggested > 5 × supplier price -> a flag on the card (not an exclusion)
        w = WinnerV2.objects.get(pk=self.w_f9.pk)
        xb = dict(w.explorer_breakdown)
        xb["gate"] = {**xb["gate"], "values": {**xb["gate"]["values"], "markup": 6.2}}
        WinnerV2.objects.filter(pk=w.pk).update(explorer_breakdown=xb)
        cards = {c["cluster_id"]: c for c in self.client.get("/api/v2/winners/?max_suppliers=4").json()["results"]}
        assert cards[f9]["markup_warning"] is True and cards[f9]["explorer"]["markup_warning"] is True
        assert cards[f]["markup_warning"] is None  # no markup value stored for it

    def test_ranking_v4_price_position_ordering_filter_and_card(self):
        # D-472 (a): with the ranking-v4 gate the explorer stores the price position among same-type products in
        # explorer_breakdown.gate.values (no key when there are too few peers); the API orders and filters on it
        self._explorer_rows()
        f, b, f9 = self.c_fountain.pk, self.c_brush.pk, self.c_f9.pk
        for w, pos, med, n in ((self.w_fountain, 0.1, 45000.0, 12), (self.w_f9, 0.7, 18000.0, 30), (self.w_brush, None, None, 3)):
            xb = dict(WinnerV2.objects.get(pk=w.pk).explorer_breakdown)
            vals = {**xb["gate"]["values"], "n_peers": n, "peer_cost_median": med}
            if pos is not None:
                vals["price_position"] = pos
            xb["gate"] = {**xb["gate"], "source": "computed:ranking-v4", "values": vals}
            xb["order"] = {"value": "price_position", "value_bucket": 5, "established": 1, "signals": {"stock": True}}
            WinnerV2.objects.filter(pk=w.pk).update(explorer_breakdown=xb)
        assert self.ids("/api/v2/winners/?max_suppliers=4&ordering=position") == [f, f9, b]  # unknown last
        assert self.ids("/api/v2/winners/?max_suppliers=4&ordering=-position") == [f9, f, b]
        assert self.ids("/api/v2/winners/?max_suppliers=4&ordering=cost") == [b, f9, f]  # value_sale_price asc
        assert self.ids("/api/v2/winners/?max_suppliers=4&max_position=0.5") == [f]
        assert self.ids("/api/v2/winners/?max_suppliers=4&max_position=0.7") == [f, f9]
        d = self.client.get("/api/v2/winners/?max_suppliers=4&max_position=0.5").json()
        assert d["explorer_counts"]["4"] == {"view": 1, "deliverable": 1}  # the chips count with the filter
        x = {c["cluster_id"]: c for c in d["results"]}[f]["explorer"]
        assert x["value_basis"] == "price_position" and x["price_position"] == 0.1 and x["n_peers"] == 12
        assert x["peer_cost_median"] == 45000.0 and x["sale_price"] == 30000
        assert x["suggested_price"] == 45000  # still there, secondary
        xb_b = {c["cluster_id"]: c for c in self.client.get("/api/v2/winners/?max_suppliers=4").json()["results"]}[b]
        assert xb_b["explorer"]["price_position"] is None and xb_b["explorer"]["n_peers"] == 3
        for qs in ("max_position=2", "max_position=-0.1", "max_position=x"):
            assert self.client.get(f"/api/v2/winners/?max_suppliers=4&{qs}").status_code == 400, qs

    def test_price_anomaly_is_a_card_warning_and_never_changes_order_or_filters(self):
        # precio-v1 (agente-insumos-2, H-672): «xiaomi redmi note 15» at 30,000 COP gets an informational block on its
        # card; the order, the filters and the counts are exactly those of the same data without the warning
        self._explorer_rows()
        f, b, f9 = self.c_fountain.pk, self.c_brush.pk, self.c_f9.pk
        ClusterV2.objects.filter(pk=f).update(canonical_title="xiaomi redmi note 15")
        queries = ["max_suppliers=4", "max_suppliers=4&ordering=score_m", "max_suppliers=4&ordering=-score_m",
                   "max_suppliers=4&ordering=p_m", "max_suppliers=4&ordering=cost", "max_suppliers=4&ordering=demand",
                   "max_suppliers=4&deliverable=1", "max_suppliers=3&min_p=0.9", "max_suppliers=4&min_price=20000",
                   "max_suppliers=4&min_margin=10000", "scope=todos&exclude_catalog=1", "scope=todos&deliverable=1",
                   "ordering=score"]

        def snapshot():
            out = {}
            for qs in queries:
                d = self.client.get(f"/api/v2/winners/?{qs}").json()
                out[qs] = (d.get("count"), [c["cluster_id"] for c in d["results"]], d.get("explorer_counts"),
                           d.get("nivel_resumen"), d.get("type_counts"))
            return out

        with mock.patch("saturation_engine.views.v2.builders.pa.assess", return_value=None):
            without = snapshot()
            plain = {c["cluster_id"]: c for c in self.client.get("/api/v2/winners/?max_suppliers=4").json()["results"]}
        assert all(c["price_anomaly"] is None for c in plain.values())
        with_warning = snapshot()
        assert with_warning == without  # same order, same filters, same counts
        cards = {c["cluster_id"]: c for c in self.client.get("/api/v2/winners/?max_suppliers=4").json()["results"]}
        a = cards[f]["price_anomaly"]
        assert a["rule"] == "piso_gama_alta" and a["device"] == "celular" and a["cost"] == 30000.0             and a["reference"] == 150000.0 and "Precio anómalo" in a["label"]
        assert cards[b]["price_anomaly"] is None and cards[f9]["price_anomaly"] is None
        # there is no filter or ordering on the warning
        assert self.client.get("/api/v2/winners/?max_suppliers=4&price_anomaly=1").json()["count"] ==             self.client.get("/api/v2/winners/?max_suppliers=4").json()["count"]

    def test_type_competition_filter_order_and_card(self):
        # D-505…D-506 (tipo-v1): filter by type level, order by type competition inside the safety band, card block
        self._explorer_rows()
        f, b, f9 = self.c_fountain.pk, self.c_brush.pk, self.c_f9.pk
        d = self.client.get("/api/v2/winners/?max_suppliers=3").json()
        assert d["type_version"] is None and "type_counts" not in d
        assert d["results"][0]["type_competition"] is None

        self._set_type(self.w_fountain, 120, "high", group=5, kind="catalog")
        self._set_type(self.w_f9, 4, "low", group=6, kind="hero")  # brush: not measured
        d = self.client.get("/api/v2/winners/?max_suppliers=3").json()
        assert d["type_version"] == "tipo-v1"
        assert d["type_counts"] == {"low": 1, "mid": 0, "high": 1, "none": 1, "kind_catalog": 1, "kind_hero": 1,
                                    "kind_insumo": 0, "kind_none": 1, "catalog_groups": 1}
        assert [c["cluster_id"] for c in d["results"]] == [f, b, f9]  # default order unchanged
        card = {c["cluster_id"]: c for c in d["results"]}[f]
        tcomp = card["type_competition"]
        assert tcomp["suppliers"] == 120 and tcomp["level"] == "high" and tcomp["noun"] == "fuente"
        assert tcomp["noun_suppliers"] == 360 and tcomp["examples"][0]["title"] == "Fuente de agua"
        assert self.ids("/api/v2/winners/?max_suppliers=3&type_level=low") == [f9]
        assert self.ids("/api/v2/winners/?max_suppliers=3&type_level=low,mid") == [f9]
        assert self.ids("/api/v2/winners/?max_suppliers=3&max_type_suppliers=10") == [f9]
        # type_counts ignore ?type_level (they are the chips) but keep the other filters
        d = self.client.get("/api/v2/winners/?max_suppliers=3&type_level=low").json()
        assert {k: d["type_counts"][k] for k in ("low", "mid", "high", "none")} == {"low": 1, "mid": 0, "high": 1,
                                                                                     "none": 1}
        # the explorer chips count with the type filter
        assert d["explorer_counts"]["3"] == {"view": 1, "deliverable": 1}
        # score_type: band first (fountain 5, brush 3, f9 1 at m = 3), then less type competition
        assert self.ids("/api/v2/winners/?max_suppliers=3&ordering=score_type") == [f, b, f9]
        WinnerV2.objects.filter(pk=self.w_f9.pk).update(p_le3=0.99)  # same band as the fountain now
        assert self.ids("/api/v2/winners/?max_suppliers=3&ordering=score_type") == [f9, f, b]
        assert self.ids("/api/v2/winners/?max_suppliers=3&ordering=score_m")[:2] == [f, f9]
        assert self.ids("/api/v2/winners/?max_suppliers=4&ordering=type") == [f9, f, b]  # unmeasured last
        det = self.client.get(f"/api/v2/clusters/{f9}/").json()["winner_detail"]
        assert det["type_competition"]["suppliers"] == 4 and det["type_competition"]["level"] == "low"
        for qs in ("max_suppliers=3&type_level=tiny", "max_suppliers=3&max_type_suppliers=0",
                   "ordering=score_type"):
            assert self.client.get(f"/api/v2/winners/?{qs}").status_code == 400, qs

    def test_concept_competition_filter_order_and_card(self):
        # D-535, D-541 (concepto-v1): identities selling the concept, level filter, score_concept order, card block
        self._explorer_rows()
        f, b, f9 = self.c_fountain.pk, self.c_brush.pk, self.c_f9.pk
        d = self.client.get("/api/v2/winners/?max_suppliers=3").json()
        assert d["concept_version"] is None and "concept_counts" not in d
        assert d["results"][0]["concept_competition"] is None

        self._set_concept(self.w_fountain, 15, "saturated")
        self._set_concept(self.w_f9, 2, "low")
        self._set_concept(self.w_brush, 1, None, kind="name")  # a name: measured, undetermined
        d = self.client.get("/api/v2/winners/?max_suppliers=3").json()
        assert d["concept_version"] == "concepto-v1"
        assert d["concept_counts"] == {"low": 1, "mid": 0, "high": 0, "saturated": 1, "unknown": 1, "none": 0}
        assert [c["cluster_id"] for c in d["results"]] == [f, b, f9]  # default order unchanged
        card = {c["cluster_id"]: c for c in d["results"]}[f]
        cc = card["concept_competition"]
        assert cc["suppliers"] == 15 and cc["level"] == "saturated" and cc["queries"][0] == "fuente de agua gato"
        assert cc["clusters"] == 9 and cc["kind"] == "noun+hook" and cc["examples"][0]["title"] == "Fuente para gato"
        assert self.ids("/api/v2/winners/?max_suppliers=3&concept_level=low") == [f9]
        assert self.ids("/api/v2/winners/?max_suppliers=3&concept_level=low,unknown") == [b, f9]
        assert self.ids("/api/v2/winners/?max_suppliers=3&max_concept_suppliers=6") == [f9]  # undetermined out
        d = self.client.get("/api/v2/winners/?max_suppliers=3&concept_level=low").json()
        assert d["concept_counts"]["saturated"] == 1  # the chips ignore ?concept_level
        assert d["explorer_counts"]["3"] == {"view": 1, "deliverable": 1}
        # score_concept: band first (fountain 5, brush 3, f9 1 at m = 3), then fewer concept suppliers
        assert self.ids("/api/v2/winners/?max_suppliers=3&ordering=score_concept") == [f, b, f9]
        WinnerV2.objects.filter(pk=self.w_f9.pk).update(p_le3=0.99)  # same band as the fountain now
        assert self.ids("/api/v2/winners/?max_suppliers=3&ordering=score_concept") == [f9, f, b]
        assert self.ids("/api/v2/winners/?max_suppliers=4&ordering=concept") == [f9, f, b]  # undetermined last
        det = self.client.get(f"/api/v2/clusters/{f9}/").json()["winner_detail"]
        assert det["concept_competition"]["suppliers"] == 2 and det["concept_competition"]["level"] == "low"
        for qs in ("max_suppliers=3&concept_level=tiny", "max_suppliers=3&max_concept_suppliers=0",
                   "ordering=score_concept"):
            assert self.client.get(f"/api/v2/winners/?{qs}").status_code == 400, qs

    def _set_concept(self, w, n, level, *, kind="noun+hook"):
        WinnerV2.objects.filter(pk=w.pk).update(
            concept_suppliers=n, concept_listings=n + 3, concept_level=level, concept_version="concepto-v1",
            concept_queries=["fuente de agua gato", "fuente gato"],
            concept_breakdown={"kind": kind, "method": "rules", "noun": "fuente", "hook": "gato", "clusters": 9,
                               "own_suppliers": 1, "examples": [{"product_id": 7, "identity": 3, "cluster_id": 11,
                                                                 "title": "Fuente para gato"}]})

    def _set_type(self, w, n, level, *, group=None, kind=None):
        WinnerV2.objects.filter(pk=w.pk).update(
            type_suppliers=n, type_listings=n + 2, type_level=level, type_version="tipo-v1", type_group=group,
            type_kind=kind,
            type_breakdown={"noun": "fuente", "noun_suppliers": n * 3, "own_identities": 1, "nearest_other_sim": 0.91,
                            "examples": [{"product_id": 7, "title": "Fuente de agua", "sim": 0.91}],
                            "group": None if group is None else {
                                "id": group, "noun": "fuente", "label": "fuente de agua", "medoid_cluster_id": 1,
                                "models": 40, "identities": 12, "mpi": 2.5, "share3": 0.3, "kind": kind}})

    def test_vigencia_card_meta_filter_and_order(self):
        # H-544 (agente-vigencia, propuesta): vigencia / last_seen_max on the card, ?vigentes=1 and the order
        # degrade inside the safety band (sin_ver_censo after vista, without disturbing the order among vista).
        self._explorer_rows()
        f, b, f9 = self.c_fountain.pk, self.c_brush.pk, self.c_f9.pk
        d = self.client.get("/api/v2/winners/?max_suppliers=3").json()
        assert d["vigencia_version"] is None and d["vigentes"] is False
        card = {c["cluster_id"]: c for c in d["results"]}[f]
        assert card["vigencia"] is None and card["last_seen_max"] is None  # build never measured

        # put f9 in the fountain's band (5, p_le3 >= 0.99) with a much higher value_score than the fountain's
        # (0.31): without the vigencia degrade it would sort first.
        WinnerV2.objects.filter(pk=self.w_f9.pk).update(p_le3=0.99, value_score=0.99)
        assert self.ids("/api/v2/winners/?max_suppliers=3&ordering=score_m") == [f9, f, b]

        seen = timezone.now()
        old = seen - timedelta(days=200)
        WinnerV2.objects.filter(pk=self.w_fountain.pk).update(
            vigencia=vg.VISTA, last_seen_max=seen, vigencia_version=vg.VIGENCIA_VERSION)
        WinnerV2.objects.filter(pk=self.w_f9.pk).update(
            vigencia=vg.SIN_VER, last_seen_max=old, vigencia_version=vg.VIGENCIA_VERSION)
        # brush stays unmeasured (vigencia NULL): never degraded, counts like "vista"
        d = self.client.get("/api/v2/winners/?max_suppliers=3").json()
        assert d["vigencia_version"] == vg.VIGENCIA_VERSION
        cards = {c["cluster_id"]: c for c in d["results"]}
        assert cards[f]["vigencia"] == "vista" and cards[f]["last_seen_max"] is not None
        assert cards[f9]["vigencia"] == "sin_ver_censo" and cards[b]["vigencia"] is None
        # same band (5): f9 now goes after the fountain despite its higher value_score; brush (band 3) unaffected
        assert self.ids("/api/v2/winners/?max_suppliers=3&ordering=score_m") == [f, f9, b]
        # ?vigentes=1 hides sin_ver_censo (keeps vista + unmeasured)
        assert self.ids("/api/v2/winners/?max_suppliers=3&vigentes=1") == [f, b]
        d = self.client.get("/api/v2/winners/?max_suppliers=3&vigentes=1").json()
        assert d["vigentes"] is True
        assert self.client.get("/api/v2/winners/?vigentes=bogus").status_code == 400
        det = self.client.get(f"/api/v2/clusters/{f}/").json()["winner_detail"]
        assert det["vigencia"] == "vista" and det["last_seen_max"] is not None

    def test_catalog_groups_collapse_filter_and_card(self):
        # D-473: type groups «de catálogo» collapse into one card (the group's best row in the list order)
        self._explorer_rows()
        f, b, f9 = self.c_fountain.pk, self.c_brush.pk, self.c_f9.pk
        self._set_type(self.w_fountain, 120, "high", group=5, kind="catalog")
        self._set_type(self.w_brush, 90, "high", group=5, kind="catalog")
        self._set_type(self.w_f9, 4, "low", group=6, kind="hero")
        assert self.ids("/api/v2/winners/?max_suppliers=3") == [f, b, f9]
        d = self.client.get("/api/v2/winners/?max_suppliers=3&group_catalog=1").json()
        assert [c["cluster_id"] for c in d["results"]] == [f, f9] and d["count"] == 2 and d["group_catalog"] is True
        g = d["results"][0]["type_competition"]["group"]
        assert g["kind"] == "catalog" and g["in_list"] == 2 and g["models"] == 40 and g["label"] == "fuente de agua"
        assert d["results"][1]["type_competition"]["group"]["in_list"] == 1  # hero rows are never collapsed
        # the representative follows the list order: with ordering=-score_m the brush comes first
        assert self.ids("/api/v2/winners/?max_suppliers=3&group_catalog=1&ordering=-score_m") == [f9, b]
        # the models of one group (the collapse is off inside a group)
        d = self.client.get("/api/v2/winners/?max_suppliers=3&type_group=5&group_catalog=1").json()
        assert [c["cluster_id"] for c in d["results"]] == [f, b] and d["group_catalog"] is False and d["type_group"] == 5
        assert self.ids("/api/v2/winners/?max_suppliers=3&type_kind=hero") == [f9]
        assert self.ids("/api/v2/winners/?max_suppliers=3&type_kind=catalog") == [f, b]
        assert self.client.get("/api/v2/winners/?max_suppliers=3&type_kind=catalog").json()["explorer_counts"]["3"] == \
            {"view": 2, "deliverable": 1}
        for qs in ("max_suppliers=3&type_kind=unique", "max_suppliers=3&type_group=x"):
            assert self.client.get(f"/api/v2/winners/?{qs}").status_code == 400, qs
        # D-515: the winners page drops the catalogue types (rows without a type group stay)
        WinnerV2.objects.filter(pk=self.w_f9.pk).update(type_kind=None, type_group=None)
        d = self.client.get("/api/v2/winners/?max_suppliers=3&exclude_catalog=1").json()
        assert [c["cluster_id"] for c in d["results"]] == [f9] and d["exclude_catalog"] is True
        assert d["explorer_counts"]["3"] == {"view": 1, "deliverable": 1}
        # ... and the catalogue page lists the catalogue types with their models in the views
        d = self.client.get("/api/v2/catalog/?max_suppliers=3").json()
        assert d["count"] == 1 and d["type_version"] == "tipo-v1"
        t = d["results"][0]
        assert t["type_group"] == 5 and t["noun"] == "fuente" and t["models_in_list"] == 2 and t["deliverable"] == 1
        assert t["identities"] == 12 and t["price_min"] == 6250 and t["price_max"] == 30000
        assert t["example_cluster_id"] == f  # best value_score of the group
        assert self.client.get("/api/v2/catalog/?max_suppliers=3&deliverable=1").json()["results"][0][
            "models_in_list"] == 1
        assert self.client.get("/api/v2/catalog/?q=fuente").json()["count"] == 1
        assert self.client.get("/api/v2/catalog/?q=reloj").json()["count"] == 0
        for qs in ("max_suppliers=9", "ordering=bogus", "min_margin=x"):
            assert self.client.get(f"/api/v2/catalog/?{qs}").status_code == 400, qs

    def test_insumo_kind_out_of_the_default_list_and_filter(self):
        # tipo-v2 (agente-catalogo-2): type_kind «insumo» (spare parts, agrochemicals…) leaves the default list with
        # exclude_catalog=1, comes back with include_insumo=1 and is listed alone with type_kind=insumo
        self._explorer_rows()
        f, b, f9 = self.c_fountain.pk, self.c_brush.pk, self.c_f9.pk
        self._set_type(self.w_fountain, 120, "high", group=5, kind="catalog")
        self._set_type(self.w_brush, 3, "low", group=1_100_001, kind="insumo")
        self._set_type(self.w_f9, 4, "low", group=6, kind="hero")
        d = self.client.get("/api/v2/winners/?max_suppliers=3&exclude_catalog=1").json()
        assert [c["cluster_id"] for c in d["results"]] == [f9]
        assert d["excluded_kinds"] == ["catalog", "insumo"] and d["type_counts"]["kind_insumo"] == 1
        assert d["explorer_counts"]["3"] == {"view": 1, "deliverable": 1}
        assert self.ids("/api/v2/winners/?max_suppliers=3&exclude_catalog=1&include_insumo=1") == [b, f9]
        assert self.ids("/api/v2/winners/?max_suppliers=3&exclude_insumo=1") == [f, f9]
        assert self.ids("/api/v2/winners/?max_suppliers=3&type_kind=insumo") == [b]
        assert self.ids("/api/v2/winners/?max_suppliers=3") == [f, b, f9]  # without exclusions: every row
        # scope=todos: the default view (exclude_catalog=1) drops it; the filter lists it
        assert b not in self.ids("/api/v2/winners/?scope=todos&exclude_catalog=1")
        assert self.ids("/api/v2/winners/?scope=todos&type_kind=insumo") == [b]
        # the insumo groups on the catalogue page
        d = self.client.get("/api/v2/catalog/?kind=insumo").json()
        assert d["count"] == 1 and d["kind"] == "insumo" and d["results"][0]["type_group"] == 1_100_001
        assert self.client.get("/api/v2/catalog/").json()["count"] == 1  # the catalogue groups (fountain)
        assert self.client.get("/api/v2/catalog/?kind=hero").status_code == 400

    def test_invalid_params_are_400(self):
        for qs in ("status=FOO", "tier=HUGE", "min_p=abc", "min_p=1.5", "ordering=bogus"):
            r = self.client.get(f"/api/v2/winners/?{qs}")
            assert r.status_code == 400, qs
            assert qs.split("=")[0] in r.json()

    def test_pagination(self):
        d = self.client.get("/api/v2/winners/?page_size=2").json()
        assert d["num_pages"] == 2 and len(d["results"]) == 2 and d["next"]
        d2 = self.client.get("/api/v2/winners/?page_size=2&page=2").json()
        assert len(d2["results"]) == 1 and d2["previous"]
        assert self.client.get("/api/v2/winners/?page=9").status_code == 404


# ── vista "todos, de menos a más saturados" (scope=todos, D-530…D-534 propuesta) ───────────────────────────
@pytest.mark.django_db
class TodosLevelTests(V2Base):
    """Pedido del dueño (28 sep, 10:20): sin límite, mejores primero, bajando por saturación hasta lo
    descartable — ``/api/v2/winners/?scope=todos`` (agente-lista, H-550…H-554)."""

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        # "alta": pasa la compuerta de valor pero ni P(S≤4) alcanzó la selección de la FDR (sat_view_m nulo).
        cls.p9 = mk_product(9, cls.s[0], "Cargador solar portatil", "cargador solar portatil", 25000, 40000)
        cls.c_alta = mk_cluster(ClusterV2.LEVEL_PRODUCT, "Cargador solar", [cls.p9],
                                dominio="electronica_accesorios", concept_key="electronica/cargador")
        cls.w_alta = mk_winner(cls.c_alta, "UNVERIFIED", 0.05, 0.15, None, candidate=False)

        # "descartable" con vista nominal (gate_passed False manda sobre sat_view_m = 2).
        cls.p10 = mk_product(10, cls.s[1], "Cepillo barato", "cepillo barato", 4000, 6000)
        cls.c_gate_false = mk_cluster(ClusterV2.LEVEL_PRODUCT, "Cepillo barato", [cls.p10], dominio="mascotas",
                                      concept_key="mascotas/aseo")
        cls.w_gate_false = mk_winner(cls.c_gate_false, "UNVERIFIED", 0.6, 0.10, None, candidate=False)

        # "descartable" porque el explorador nunca lo evaluó (≥ 5 proveedores observados): sat-v1 solo puntúa
        # 1 ≤ k ≤ 4, así que sus columnas del explorador quedan NULL — nunca se llama a _score() sobre él.
        cls.p11 = mk_product(11, cls.s[2], "Funda celular generica", "funda celular generica", 8000, 12000)
        cls.c_desc_ne = mk_cluster(ClusterV2.LEVEL_PRODUCT, "Funda genérica saturada", [cls.p11],
                                   dominio="celulares_accesorios", concept_key="celulares/funda")
        cls.w_desc_ne = mk_winner(cls.c_desc_ne, "UNVERIFIED", 0.0, 0.05, None, candidate=False)
        WinnerV2.objects.filter(pk=cls.w_desc_ne.pk).update(n_suppliers=6)

    def _score(self, w, *, p, view, gate, value_score, failed=()):
        WinnerV2.objects.filter(pk=w.pk).update(
            p_le1=p[0], p_le2=p[1], p_le3=p[2], p_le4=p[3], sat_view_m=view, gate_passed=gate,
            value_score=value_score, explorer_version="sat-v1",
            explorer_breakdown={"version": "sat-v1", "gate": {"failed": list(failed), "values": {}}, "order": {}})

    def _score_all(self):
        # una fila por nivel (menos "descartable", con 2: gate_false y sin evaluar) — ver setUpTestData.
        self._score(self.w_fountain, p=(0.80, 0.90, 0.99, 1.00), view=1, gate=True, value_score=0.31)  # muy_baja
        self._score(self.w_brush, p=(0.05, 0.85, 0.97, 0.99), view=2, gate=True, value_score=0.10)  # baja
        self._score(self.w_f9, p=(0.0, 0.10, 0.85, 0.97), view=3, gate=True, value_score=0.20)  # media
        self._score(self.w_alta, p=(0.0, 0.0, 0.10, 0.30), view=None, gate=True, value_score=0.05)  # alta
        self._score(self.w_gate_false, p=(0.10, 0.73, 0.95, 0.99), view=2, gate=False, value_score=0.10,
                    failed=["precio_bajo"])  # descartable pese a sat_view_m = 2
        # w_desc_ne: no se llama _score -> explorer_version sigue NULL ("descartable", nunca evaluado)

    def ids(self, url):
        r = self.client.get(url)
        assert r.status_code == 200, r.content
        return [c["cluster_id"] for c in r.json()["results"]]

    def test_scope_todos_requires_an_explorer_scored_build(self):
        # antes de _score_all() ningún winner tiene explorer_version: la vista queda vacía, no "todo descartable"
        d = self.client.get("/api/v2/winners/?scope=todos").json()
        assert d["results"] == [] and d["count"] == 0 and d["explorer_version"] is None
        assert "nivel_resumen" not in d

    def test_levels_gate_overrides_view_and_missing_explorer_is_descartable(self):
        self._score_all()
        f, b, f9, a, gf, d = (self.c_fountain.pk, self.c_brush.pk, self.c_f9.pk, self.c_alta.pk,
                              self.c_gate_false.pk, self.c_desc_ne.pk)
        cards = {c["cluster_id"]: c for c in self.client.get("/api/v2/winners/?scope=todos&page_size=50")
                .json()["results"]}
        assert cards[f]["nivel"] == "muy_baja" and cards[f]["nivel_label"] == LEVEL_LABEL["muy_baja"]
        assert cards[b]["nivel"] == "baja"
        assert cards[f9]["nivel"] == "media"
        assert cards[a]["nivel"] == "alta"
        assert cards[gf]["nivel"] == "descartable"  # gate_passed False manda sobre sat_view_m = 2
        assert cards[d]["nivel"] == "descartable"  # explorer_version nulo (nunca evaluado)
        assert set(cards) == {f, b, f9, a, gf, d}  # scope=todos no filtra por candidate/deliverable por defecto

    def test_order_is_least_to_most_saturated_then_score_within_level(self):
        self._score_all()
        f, b, f9, a, gf, d = (self.c_fountain.pk, self.c_brush.pk, self.c_f9.pk, self.c_alta.pk,
                              self.c_gate_false.pk, self.c_desc_ne.pk)
        ids = self.ids("/api/v2/winners/?scope=todos&page_size=50")
        assert ids.index(f) < ids.index(b) < ids.index(f9) < ids.index(a) < ids.index(gf) < ids.index(d)
        levels = [c["nivel"] for c in self.client.get("/api/v2/winners/?scope=todos&page_size=50").json()["results"]]
        rank = {k: i for i, k in enumerate(LEVEL_ORDER)}
        assert levels == sorted(levels, key=lambda k: rank[k])  # nunca "sube" de nivel

    def test_vigencia_degrades_within_the_same_level_without_reordering_vista_rows(self):
        # H-544 (agente-vigencia, propuesta): two extra "alta" winners with a clear value_score gap establish a
        # deterministic baseline order; marking the best one sin_ver_censo must push it after the other two
        # without changing their relative order (both stay "vista"-like: one measured, one never measured).
        p_hi = mk_product(12, self.s[3], "Lampara solar jardin", "lampara solar jardin", 15000, 25000)
        c_hi = mk_cluster(ClusterV2.LEVEL_PRODUCT, "Lampara solar jardin alta", [p_hi], dominio="hogar",
                          concept_key="hogar/lampara")
        w_hi = mk_winner(c_hi, "UNVERIFIED", 0.0, 0.40, None, candidate=False)
        p_lo = mk_product(13, self.s[4], "Lampara solar patio", "lampara solar patio", 16000, 26000)
        c_lo = mk_cluster(ClusterV2.LEVEL_PRODUCT, "Lampara solar patio alta", [p_lo], dominio="hogar",
                          concept_key="hogar/lampara")
        w_lo = mk_winner(c_lo, "UNVERIFIED", 0.0, 0.20, None, candidate=False)
        self._score_all()
        self._score(w_hi, p=(0.0, 0.0, 0.20, 0.40), view=None, gate=True, value_score=0.40)  # best
        self._score(w_lo, p=(0.0, 0.0, 0.10, 0.30), view=None, gate=True, value_score=0.10)  # middle
        # self.w_alta (value_score 0.05, "alta") is the worst of the three; never touched -> unmeasured vigencia
        a = self.c_alta.pk
        results = self.client.get("/api/v2/winners/?scope=todos&page_size=50").json()["results"]
        alta_before = [c["cluster_id"] for c in results if c["cluster_id"] in (c_hi.pk, c_lo.pk, a)]
        assert alta_before == [c_hi.pk, c_lo.pk, a]  # baseline: by value_score, best first
        WinnerV2.objects.filter(pk=w_hi.pk).update(vigencia=vg.SIN_VER, vigencia_version=vg.VIGENCIA_VERSION)
        WinnerV2.objects.filter(pk=w_lo.pk).update(vigencia=vg.VISTA, vigencia_version=vg.VIGENCIA_VERSION)
        results = self.client.get("/api/v2/winners/?scope=todos&page_size=50").json()["results"]
        alta_after = [c["cluster_id"] for c in results if c["cluster_id"] in (c_hi.pk, c_lo.pk, a)]
        # lo (vista) and w_alta (unmeasured) keep their baseline order; hi (sin_ver_censo) moves to the end
        assert alta_after == [c_lo.pk, a, c_hi.pk]
        cards = {c["cluster_id"]: c for c in results}
        assert cards[c_hi.pk]["nivel"] == cards[c_lo.pk]["nivel"] == cards[a]["nivel"] == "alta"

    def test_nivel_resumen_counts_and_jump_pages(self):
        self._score_all()
        d = self.client.get("/api/v2/winners/?scope=todos&page_size=1").json()
        by_level = {x["nivel"]: x for x in d["nivel_resumen"]}
        assert by_level["muy_baja"]["n"] == 1 and by_level["muy_baja"]["pagina_inicio"] == 1
        assert by_level["baja"]["n"] == 1 and by_level["baja"]["pagina_inicio"] == 2
        assert by_level["media"]["n"] == 1 and by_level["media"]["pagina_inicio"] == 3
        assert by_level["alta"]["n"] == 1 and by_level["alta"]["pagina_inicio"] == 4
        assert by_level["descartable"]["n"] == 2 and by_level["descartable"]["pagina_inicio"] == 5
        assert [x["nivel"] for x in d["nivel_resumen"]] == list(LEVEL_ORDER)
        assert d["count"] == 6 and d["num_pages"] == 6
        # saltar directo a la página de un nivel trae esa fila
        page4 = self.client.get("/api/v2/winners/?scope=todos&page_size=1&page=4").json()
        assert page4["results"][0]["cluster_id"] == self.c_alta.pk and page4["results"][0]["nivel"] == "alta"

    def test_nivel_resumen_reports_zero_for_an_empty_level(self):
        # solo "muy_baja" puntuada: los demás winners del build (nunca puntuados individualmente, gate_passed
        # NULL) caen en "descartable" por defecto; "baja"/"media"/"alta" quedan en 0, sin página.
        self._score(self.w_fountain, p=(0.80, 0.90, 0.99, 1.00), view=1, gate=True, value_score=0.31)
        d = self.client.get("/api/v2/winners/?scope=todos").json()
        by_level = {x["nivel"]: x for x in d["nivel_resumen"]}
        assert by_level["muy_baja"] == {"nivel": "muy_baja", "etiqueta": LEVEL_LABEL["muy_baja"], "n": 1,
                                        "pagina_inicio": 1}
        for k in ("baja", "media", "alta"):
            assert by_level[k]["n"] == 0 and by_level[k]["pagina_inicio"] is None
        assert by_level["descartable"]["n"] == 5  # brush, f9, alta, gate_false, desc_ne: sin evaluar = descartable
        assert sum(x["n"] for x in d["nivel_resumen"]) == d["count"] == 6

    def test_pagination_is_stable_across_pages(self):
        self._score_all()
        seen = []
        for page in (1, 2, 3, 4, 5, 6):
            d = self.client.get(f"/api/v2/winners/?scope=todos&page_size=1&page={page}").json()
            assert len(d["results"]) == 1
            seen.append(d["results"][0]["cluster_id"])
        assert len(seen) == len(set(seen)) == 6  # sin huecos ni repetidos

    def test_filters_combine_with_scope_todos(self):
        self._score_all()
        ClusterV2.objects.filter(pk=self.c_fountain.pk).update(category_primary="Hogar")
        ClusterV2.objects.filter(pk=self.c_brush.pk).update(category_primary="Mascotas")
        assert self.ids("/api/v2/winners/?scope=todos&categoria=Hogar") == [self.c_fountain.pk]
        # número de proveedores observados (k), independiente del nivel (c_brush tiene 2 miembros -> k=2, c_f9
        # tiene 3 -> k=3; ambos quedan fuera de "suppliers=1" aunque su nivel no dependa de esto)
        assert set(self.ids("/api/v2/winners/?scope=todos&suppliers=1")) == \
            {self.c_fountain.pk, self.c_alta.pk, self.c_gate_false.pk}
        # costo (value_sale_price) y compuerta de valor aprobada (oculta "descartable")
        WinnerV2.objects.filter(pk=self.w_fountain.pk).update(value_sale_price=30000)
        WinnerV2.objects.filter(pk=self.w_brush.pk).update(value_sale_price=6250)
        assert self.ids("/api/v2/winners/?scope=todos&min_price=20000") == [self.c_fountain.pk]
        assert set(self.ids("/api/v2/winners/?scope=todos&deliverable=1")) == \
            {self.c_fountain.pk, self.c_brush.pk, self.c_f9.pk, self.c_alta.pk}

    def test_ordering_nivel_requires_scope_todos_and_rejects_reverse(self):
        assert self.client.get("/api/v2/winners/?ordering=nivel").status_code == 400
        self._score_all()
        assert self.client.get("/api/v2/winners/?scope=todos&ordering=-nivel").status_code == 400
        assert self.client.get("/api/v2/winners/?scope=bogus").status_code == 400

    def test_saturation_level_python_matches_sql_for_every_branch(self):
        # combinaciones que agotan las ramas de builders.saturation_level / winners._level_expr
        cases = [
            (True, 1, "muy_baja"), (True, 2, "baja"), (True, 3, "media"), (True, 4, "media"),
            (True, None, "alta"), (False, 1, "descartable"), (False, None, "descartable"),
            (None, None, "descartable"), (None, 2, "descartable"),
        ]
        for gate, view, expected in cases:
            w = WinnerV2(gate_passed=gate, sat_view_m=view)
            assert saturation_level(w) == expected, (gate, view, expected)
        # y la API (SQL) coincide fila por fila con lo que acabamos de exigir en Python
        self._score_all()
        for w, expected in ((self.w_fountain, "muy_baja"), (self.w_brush, "baja"), (self.w_f9, "media"),
                            (self.w_alta, "alta"), (self.w_gate_false, "descartable"),
                            (self.w_desc_ne, "descartable")):
            w.refresh_from_db()
            assert saturation_level(w) == expected


    # ── D-561 (agente-marca): piso de nivel por marca o nombre propio (marca-v1) ────────────────────────────
    def _set_brand(self, w, n, phrase="truly", **bd):
        WinnerV2.objects.filter(pk=w.pk).update(
            brand_phrase=phrase, brand_suppliers=n, brand_listings=(n or 0) + 2, brand_version="marca-v1",
            brand_breakdown={"name": phrase is not None, "lexical_suppliers": (n or 0) + 10, "use_needed": [],
                             "use_blocked": False, "type_blocked": False, "clusters": 4,
                             "examples": [{"product_id": 2, "identity": 7, "cos": 0.8, "title": "Truly aceite"}],
                             **bd})

    def test_brand_floor_raises_the_level_and_python_matches_sql(self):
        self._score_all()
        f, b, f9, gf = self.c_fountain.pk, self.c_brush.pk, self.c_f9.pk, self.c_gate_false.pk
        self._set_brand(self.w_fountain, 3)  # muy_baja -> media
        self._set_brand(self.w_brush, 5)  # baja -> alta
        self._set_brand(self.w_f9, 2)  # media: 2 identities are no floor
        self._set_brand(self.w_gate_false, 9)  # descartable stays descartable (the gate failed)
        d = self.client.get("/api/v2/winners/?scope=todos&page_size=50").json()
        cards = {c["cluster_id"]: c for c in d["results"]}
        assert d["brand_version"] == "marca-v1"
        assert cards[f]["nivel"] == "media" and cards[b]["nivel"] == "alta" and cards[f9]["nivel"] == "media"
        assert cards[gf]["nivel"] == "descartable"
        bc = cards[f]["brand_competition"]
        assert bc["phrase"] == "truly" and bc["suppliers"] == 3 and bc["raises_level"]
        assert bc["level_without"] == "muy_baja" and bc["examples"][0]["title"] == "Truly aceite"
        assert not cards[f9]["brand_competition"]["raises_level"] and cards[self.c_alta.pk]["brand_competition"] is None
        # the order and the jump counts follow the raised level
        by_level = {x["nivel"]: x["n"] for x in d["nivel_resumen"]}
        assert by_level == {"muy_baja": 0, "baja": 0, "media": 2, "alta": 2, "descartable": 2}
        ids = [c["cluster_id"] for c in d["results"]]
        assert ids.index(f9) < ids.index(b) and ids.index(f) < ids.index(b)
        for w in (self.w_fountain, self.w_brush, self.w_f9, self.w_gate_false, self.w_alta, self.w_desc_ne):
            w.refresh_from_db()
            assert saturation_level(w) == cards[w.cluster_id]["nivel"]
        for gate, view, n, expected in ((True, 1, 3, "media"), (True, 1, 5, "alta"), (True, 2, 4, "media"),
                                        (True, 3, 7, "alta"), (True, None, 3, "alta"), (True, 1, None, "muy_baja"),
                                        (False, 1, 9, "descartable"), (None, None, 9, "descartable")):
            assert saturation_level(WinnerV2(gate_passed=gate, sat_view_m=view, brand_suppliers=n)) == expected
        det = self.client.get(f"/api/v2/clusters/{f}/").json()["winner_detail"]
        assert det["brand_competition"]["phrase"] == "truly"

    def test_concept_sold_for_another_use_is_neutral_in_the_order(self):
        # the owner's colic heat pack: a crowded concept whose listings do not carry the product's use is not buried
        self._score_all()
        f, b = self.c_fountain.pk, self.c_brush.pk
        WinnerV2.objects.filter(pk=self.w_brush.pk).update(sat_view_m=1)  # both muy_baja
        WinnerV2.objects.filter(pk=self.w_fountain.pk).update(
            concept_suppliers=31, concept_level="saturated", concept_version="concepto-v1.1", concept_queries=["bolsa agua"],
            concept_breakdown={"kind": "noun", "use_needed": ["colicos"], "use_suppliers": 1, "use_mismatch": True})
        WinnerV2.objects.filter(pk=self.w_brush.pk).update(
            concept_suppliers=9, concept_level="high", concept_version="concepto-v1.1", concept_queries=["cepillo gato"],
            concept_breakdown={"kind": "noun+hook", "use_mismatch": False})
        ids = self.ids("/api/v2/winners/?scope=todos&page_size=50")
        assert ids.index(f) < ids.index(b)  # «uso distinto» counts as 4–6, ahead of the 7–12 concept
        card = {c["cluster_id"]: c for c in self.client.get("/api/v2/winners/?scope=todos&page_size=50")
                .json()["results"]}[f]
        cc = card["concept_competition"]
        assert cc["use_mismatch"] and cc["use_words"] == ["colicos"] and cc["use_suppliers"] == 1
        assert card["nivel"] == "muy_baja"  # the concept never moves the level
        # ordering=concept uses the identities that sell it for the product's use
        assert self.ids("/api/v2/winners/?max_suppliers=4&ordering=concept")[0] == f

# ── cluster detail & families ─────────────────────────────────────────────────
@pytest.mark.django_db
class ClusterDetailTests(V2Base):
    def test_product_cluster_detail_without_optional_tables(self):
        with tables_hidden(*OPTIONAL_TABLES):
            r = self.client.get(f"/api/v2/clusters/{self.c_brush.pk}/")
        assert r.status_code == 200
        d = r.json()
        assert d["level"] == "PRODUCT" and d["n_members"] == 2
        assert {m["id"] for m in d["members"]} == {1, 2}
        m1 = next(m for m in d["members"] if m["id"] == 1)
        assert m1["join_method"] == "TITLE_EXACT" and m1["supplier"] == "Tienda 0" and m1["price"] == 7500.0
        assert d["parent"]["cluster_id"] == self.fam_pets.pk and d["children"] == []
        assert d["winner_detail"]["verification_status"] == "VERIFIED"
        assert d["winner_detail"]["verification_log"] == [{"step": "judge", "verdict": "DIFFERENT"}]
        ev = d["evidence"]
        assert ev["available"] == {"candidate_pairs": False, "pair_judgments": False}
        assert ev["pair_signals"] == [] and ev["judgments"] == [] and ev["outside_candidates"] == []

    def test_family_detail_lists_children(self):
        d = self.client.get(f"/api/v2/clusters/{self.fam_pets.pk}/").json()
        assert d["level"] == "FAMILY" and d["parent"] is None and d["n_children"] == 2
        assert {c["cluster_id"] for c in d["children"]} == {self.c_brush.pk, self.c_fountain.pk}
        assert all(m["join_method"] == "PROPAGATED" for m in d["members"])

    def test_404(self):
        assert self.client.get("/api/v2/clusters/999999/").status_code == 404

    def test_literal_null_store_name_falls_back_to_name(self):
        Supplier.objects.filter(supplier_id=105).update(store_name="null", name="Edgar")
        d = self.client.get(f"/api/v2/clusters/{self.c_f9.pk}/").json()
        assert next(m for m in d["members"] if m["id"] == 6)["supplier"] == "Edgar"
        assert "Edgar" in d["supplier_names"] and "null" not in d["supplier_names"]

    def test_evidence_from_optional_tables(self):
        create_candidate_pairs([(1, 2, 0.97, 0.9), (2, 8, 0.93, 0.7), (1, 8, 0.88, 0.6), (3, 7, 0.86, 1.0)])
        self.enterContext(pair_judgments([(1, 2, True, 0.9, "SAME")]))
        PairLabel.objects.create(pid_a=1, pid_b=2, label="SAME", labeled_by="dueño")
        d = self.client.get(f"/api/v2/clusters/{self.c_brush.pk}/").json()
        ev = d["evidence"]
        assert ev["available"] == {"candidate_pairs": True, "pair_judgments": True}
        assert [(s["pid_a"], s["pid_b"], s["visual_cos"]) for s in ev["pair_signals"]] == [(1, 2, 0.97)]
        assert ev["pair_signals"][0]["lanes"] == ["visual_knn"]
        assert ev["judgments"][0]["relation"] == "SAME" and ev["judgments"][0]["same_product"] is True
        assert ev["labels"][0]["label"] == "SAME"
        # product 8 is reached from both members → listed once, strongest link first
        assert [o["product"]["id"] for o in ev["outside_candidates"]] == [8]
        assert ev["outside_candidates"][0]["member_id"] == 2
        assert ev["outside_candidates"][0]["strength"] == pytest.approx(0.93)

    def test_outside_candidate_says_which_resemblance_and_the_build_decision(self):
        # D-472 (d) / D-513: the percentage is a cosine (photo or title), not a probability; the calibrated
        # p_same of the build's scorer is shown apart, with the band and reason the build gave the pair
        create_candidate_pairs([(2, 8, 0.54, 0.93), (1, 7, 0.68, 0.40)])
        PairDecision.objects.create(pid_a=2, pid_b=8, band="REJECT", band_initial="REJECT", reason="LOW_SIGNAL",
                                    p_same=0.012, scorer_version="ps2", band_source="RULES", build_version=BUILD)
        PairDecision.objects.create(pid_a=2, pid_b=8, band="GRAY", band_initial="GRAY", reason="GRAY_VISUAL",
                                    build_version="otro-build")
        ev = self.client.get(f"/api/v2/clusters/{self.c_brush.pk}/").json()["evidence"]
        by = {o["product"]["id"]: o for o in ev["outside_candidates"]}
        t = by[8]
        assert t["strength"] == pytest.approx(0.93) and t["strength_kind"] == "title"
        assert t["title_sim"] == pytest.approx(0.93) and t["visual_sim"] == pytest.approx(0.54)
        assert t["decision"] == {"band": "REJECT", "reason": "LOW_SIGNAL", "p_same": 0.012, "scorer_version": "ps2",
                                 "band_source": "RULES"}
        v = by[7]
        assert v["strength_kind"] == "visual" and v["visual_sim"] == pytest.approx(0.68)
        assert v["decision"] is None  # no pair_decisions row of this build

    def test_outside_candidates_ignore_inactive_and_non_product_listings(self):
        # H-127: an inactive listing or a shipping fee is not a missed competitor
        create_candidate_pairs([(2, 8, 0.93, 0.7), (1, 3, 0.91, 0.5), (1, 7, 0.90, 0.5)])
        Product.objects.filter(product_id=8).update(is_active=False)
        Product.objects.filter(product_id=3).update(listing_kind="SHIPPING_FEE")
        ev = self.client.get(f"/api/v2/clusters/{self.c_brush.pk}/").json()["evidence"]
        assert [o["product"]["id"] for o in ev["outside_candidates"]] == [7]

    def test_evidence_with_partial_candidate_pairs_columns(self):
        # A foreign/older schema: a 3-column stand-in replaces the migrated table.
        with tables_hidden("candidate_pairs"):
            with connection.cursor() as cur:
                cur.execute("CREATE TABLE candidate_pairs (pid_a bigint, pid_b bigint, visual_cos double precision)")
                cur.execute("INSERT INTO candidate_pairs VALUES (1, 2, 0.91)")
            d = self.client.get(f"/api/v2/clusters/{self.c_brush.pk}/").json()
        sig = d["evidence"]["pair_signals"][0]
        assert sig["visual_cos"] == 0.91 and sig["title_cos_minilm"] is None and sig["lanes"] is None

    def test_evidence_with_empty_candidate_pairs(self):
        ev = self.client.get(f"/api/v2/clusters/{self.c_brush.pk}/").json()["evidence"]
        assert ev["available"]["candidate_pairs"] is True
        assert ev["pair_signals"] == [] and ev["outside_candidates"] == []


@pytest.mark.django_db
class FamiliesV2Tests(V2Base):
    def test_families_with_children_summary(self):
        d = self.client.get("/api/v2/families/").json()
        assert d["count"] == 2 and d["build_version"] == BUILD
        pets = next(f for f in d["results"] if f["cluster_id"] == self.fam_pets.pk)
        assert pets["n_products"] == 2 and pets["total_suppliers"] == 3 and pets["n_listings"] == 3
        assert pets["winners_inside"] == 2 and pets["candidates_inside"] == 2
        assert [c["cluster_id"] for c in pets["children"]] == [self.c_brush.pk, self.c_fountain.pk]
        assert pets["children"][0]["winner"]["verification_status"] == "VERIFIED"
        assert pets["children_truncated"] is False

    def test_filters_and_ordering(self):
        d = self.client.get("/api/v2/families/?q=fuente").json()
        assert [f["cluster_id"] for f in d["results"]] == [self.fam_pets.pk]
        d = self.client.get("/api/v2/families/?dominio=audio_video").json()
        assert [f["cluster_id"] for f in d["results"]] == [self.fam_audio.pk]
        d = self.client.get("/api/v2/families/?ordering=title").json()
        assert [f["canonical_title"] for f in d["results"]] == ["Accesorios para mascotas", "Audífonos"]
        assert self.client.get("/api/v2/families/?ordering=nope").status_code == 400

    def test_search_words_in_any_order(self):
        ids = lambda q: [f["cluster_id"] for f in self.client.get(f"/api/v2/families/?q={q}").json()["results"]]
        assert ids("agua%20fuente") == ids("fuente%20agua") == [self.fam_pets.pk]
        assert ids("f9%20audifonos") == [self.fam_audio.pk]
        assert ids("fuente%20audifonos") == []

    def test_candidates_first_and_winners_ordering_counts_candidates(self):
        # H-151: a family whose only scored child is not a candidate has 0 winners
        extra = mk_product(30, self.s[0], "Fuente grande", "fuente grande")
        fam = mk_cluster(ClusterV2.LEVEL_FAMILY, "Fuentes", [extra])
        c = mk_cluster(ClusterV2.LEVEL_PRODUCT, "Fuente grande", [extra], parent=fam)
        mk_winner(c, "PENDING", 0.2, 0.9, None, candidate=False)
        d = self.client.get("/api/v2/families/?ordering=winners").json()
        assert [f["cluster_id"] for f in d["results"]][0] == self.fam_pets.pk
        by_id = {f["cluster_id"]: f for f in d["results"]}
        assert by_id[fam.pk]["winners_inside"] == 1 and by_id[fam.pk]["candidates_inside"] == 0
        # inside a family, candidates come first by rank even when a non-candidate scores higher
        WinnerV2.objects.filter(pk=self.w_brush.pk).update(rank=2, winner_score=0.1)
        WinnerV2.objects.filter(pk=self.w_fountain.pk).update(rank=1)
        pets = next(f for f in self.client.get("/api/v2/families/").json()["results"] if f["cluster_id"] == self.fam_pets.pk)
        assert [k["cluster_id"] for k in pets["children"]] == [self.c_fountain.pk, self.c_brush.pk]


# ── review ────────────────────────────────────────────────────────────────────
@pytest.mark.django_db
class PlaceholderCdnTests(V2Base):
    """H-216 / D-184: the public loader stored product_images.url with the placeholder domain
    ``cdn.example.com``; every image the API returns is resolved against IMAGE_CDN_BASE."""

    BASE = "https://img.test/"

    def setUp(self):
        super().setUp()
        Product.objects.filter(product_id=1).update(
            url_image_s3="https://cdn.example.com/colombia/products/1/main.jpg")
        mk = ProductImage.objects.create
        mk(product=self.P[1], url="https://cdn.example.com/colombia/products/1/main.jpg", position=0, is_main=True)
        mk(product=self.P[1], url="https://cdn.example.com/colombia/products/1/Foto%201.jpg", position=1)
        mk(product=self.P[1], url="colombia/products/1/g2.jpg", position=2)
        self.enterContext(mock.patch.dict(os.environ, {"IMAGE_CDN_BASE": self.BASE}))

    def test_cards_detail_and_review_queue_return_resolved_urls(self):
        base = self.BASE
        gallery = [base + "colombia/products/1/Foto%201.jpg", base + "colombia/products/1/g2.jpg"]
        card = next(c for c in self.client.get("/api/v2/winners/").json()["results"]
                    if c["cluster_id"] == self.c_brush.pk)
        assert card["image"] == base + "colombia/products/1/main.jpg"

        detail = self.client.get(f"/api/v2/clusters/{self.c_brush.pk}/")
        m1 = next(m for m in detail.json()["members"] if m["id"] == 1)
        # the main photo is not repeated in the gallery once both spellings resolve to the same URL
        assert m1["image"] == base + "colombia/products/1/main.jpg" and m1["gallery"] == gallery

        with tables_hidden(*OPTIONAL_TABLES):
            review = self.client.get("/api/v2/review/pairs/?strategy=gray")
        pair = next(p for p in review.json()["pairs"] if p["key"] == "1-2")
        assert pair["a"]["image"] == base + "colombia/products/1/main.jpg" and pair["a"]["gallery"] == gallery
        # other hosts are left intact
        assert pair["b"]["image"] == "https://cdn.example/2.jpg"
        for r in (detail, review):
            assert "cdn.example.com" not in r.content.decode()


@pytest.mark.django_db
class ReviewPairsTests(V2Base):
    def get(self, qs=""):
        r = self.client.get(f"/api/v2/review/pairs/?{qs}")
        assert r.status_code == 200, r.content
        return r.json()

    @staticmethod
    def outside(d):
        return [p for p in d["pairs"] if p["context"]["relation"] == "outside_neighbor"]

    def test_fallback_title_core_when_candidate_pairs_missing(self):
        with tables_hidden(*OPTIONAL_TABLES):
            d = self.get("strategy=gray")
        assert d["source"] == "title_core" and d["fallback"] is True and d["note"]
        keys = {p["key"] for p in d["pairs"]}
        # cross-supplier exact title_core pairs only
        assert keys == {"1-2", "3-7", "4-5", "4-6", "5-6"}
        p = next(p for p in d["pairs"] if p["key"] == "1-2")
        assert p["a"]["supplier"] == "Tienda 0" and p["b"]["supplier"] == "Tienda 1"
        # gallery falls back to raw_data.gallery[].urlS3 on the CDN when product_images is empty
        assert len(p["a"]["gallery"]) == 1 and p["a"]["gallery"][0].endswith("/colombia/products/1/main.jpg")
        assert p["signals"] is None and p["judgments"] == []
        assert p["context"]["same_cluster"] is True and p["context"]["cluster_a"] == self.c_brush.pk

    def test_empty_candidate_pairs_falls_back_to_title_core(self):
        # Migration 0008 creates the table; until build_candidate_pairs runs it is empty.
        for strategy in ("gray", "random", "winners"):
            d = self.get(f"strategy={strategy}&limit=10")
            assert d["source"] == "title_core" and d["fallback"] is True, strategy
            assert d["available"]["candidate_pairs"] is False, strategy
            assert {"1-2", "3-7"} <= {p["key"] for p in d["pairs"]}, strategy

    def test_gray_band_excludes_labeled_same_supplier_and_skipped(self):
        create_candidate_pairs([
            (1, 2, 0.90, 0.9),   # in band
            (3, 7, 0.85, 1.0),   # in band
            (1, 8, 0.96, 0.6),   # above band
            (4, 5, 0.70, 0.9),   # below band
            (5, 7, 0.88, 0.5),   # same supplier (Tienda 4) → excluded
            (2, 6, 0.81, 0.4),   # in band
        ])
        d = self.get("strategy=gray&limit=10")
        assert d["source"] == "candidate_pairs" and d["fallback"] is False and d["band"] == [0.8, 0.95]
        assert {p["key"] for p in d["pairs"]} == {"1-2", "3-7", "2-6"}
        assert next(p for p in d["pairs"] if p["key"] == "1-2")["signals"]["visual_cos"] == 0.90
        PairLabel.objects.create(pid_a=1, pid_b=2, label="SAME", labeled_by="dueño")
        d = self.get("strategy=gray&limit=10&skip=6-2")
        assert {p["key"] for p in d["pairs"]} == {"3-7"}
        d = self.get("strategy=gray&vmin=0.95&vmax=1")
        assert {p["key"] for p in d["pairs"]} == {"1-8"}

    def test_gray_order_is_stable(self):
        create_candidate_pairs([(1, 2, 0.90, 0.9), (3, 7, 0.85, 1.0), (2, 6, 0.81, 0.4)])
        assert [p["key"] for p in self.get("limit=3")["pairs"]] == [p["key"] for p in self.get("limit=3")["pairs"]]

    def test_random_strategy(self):
        create_candidate_pairs([(1, 2, 0.90, 0.9), (3, 7, 0.50, 1.0)])
        d = self.get("strategy=random&limit=5")
        assert d["source"] == "candidate_pairs" and {p["key"] for p in d["pairs"]} == {"1-2", "3-7"}

    def test_winners_strategy_with_candidate_pairs(self):
        # H-150/H-151: only candidate winners (brush rank 1, fountain rank 2); the F9 cluster
        # (REJECTED, not a candidate) no longer feeds the queue.
        create_candidate_pairs([(1, 8, 0.93, 0.8), (3, 7, 0.99, 1.0), (1, 2, 0.97, 0.9), (4, 8, 0.95, 0.9),
                                (3, 5, 0.50, 0.3)])
        self.enterContext(pair_judgments([(3, 7, True, 0.8, "SAME")]))
        d = self.get("strategy=winners&limit=10")
        assert d["source"] == "candidate_pairs" and d["fallback"] is False
        assert d["winners"] == {"include_judged": False, "excluded_generic_products": 0}
        keys = [p["key"] for p in d["pairs"]]
        # 3-7 has a confident judge verdict (H-152), 3-5 is below the D-041 edges, 4-8 only
        # touches a non-candidate cluster.
        assert keys == ["1-8", "1-2"]
        out = d["pairs"][0]["context"]
        assert out["relation"] == "outside_neighbor" and out["winner_cluster_id"] == self.c_brush.pk
        assert out["winner_rank"] == 1 and out["winner_is_candidate"] is True
        assert d["pairs"][1]["context"]["relation"] == "intra_cluster"

        d = self.get("strategy=winners&limit=10&include_judged=1")
        by_key = {p["key"]: p for p in d["pairs"]}
        assert d["winners"]["include_judged"] is True
        assert [k for k in by_key if by_key[k]["context"]["relation"] == "outside_neighbor"] == ["1-8", "3-7"]
        assert by_key["3-7"]["context"]["winner_cluster_id"] == self.c_fountain.pk
        assert by_key["3-7"]["context"]["winner_rank"] == 2
        assert by_key["3-7"]["judgments"][0]["relation"] == "SAME"

    def test_winners_queue_unsure_or_weak_verdicts_stay(self):
        create_candidate_pairs([(3, 7, 0.99, 1.0)])
        self.enterContext(pair_judgments([(3, 7, True, 0.95, "UNSURE")]))
        assert [p["key"] for p in self.outside(self.get("strategy=winners"))] == ["3-7"]

    def test_winners_queue_orders_by_candidate_rank_then_judge_priority(self):
        """With ``pair_decisions`` for the build: pending bands only, rank first, then priority and fused."""
        create_candidate_pairs([(1, 8, 0.90, 0.8), (2, 8, 0.85, 0.8), (3, 7, 0.99, 1.0), (1, 4, 0.99, 0.9),
                                (3, 4, 0.88, 0.7)])
        rows = [  # (a, b, band, band_initial, judge_priority, fused)
            (1, 8, "GRAY", "GRAY", "b", 0.95),
            (2, 8, "GRAY", "GRAY", "a", 0.70),
            (3, 7, "ACCEPT", "ACCEPT", None, 0.99),   # accepted but not merged
            (1, 4, "REJECT", "REJECT", None, 0.99),   # rejected by the bands: not pending
            (3, 4, "GRAY", "GRAY", "a", 0.80),
        ]
        PairDecision.objects.bulk_create([
            PairDecision(pid_a=a, pid_b=b, band=band, band_initial=bi, reason="GRAY_VISUAL", judge_priority=jp,
                         fused=fz, build_version=BUILD)
            for a, b, band, bi, jp, fz in rows
        ])
        d = self.get("strategy=winners&limit=10")
        assert d["source"] == "pair_decisions" and d["fallback"] is False
        outside = [p for p in d["pairs"] if p["context"]["relation"] == "outside_neighbor"]
        # rank 1 (brush: 2-8 priority a before 1-8 priority b), then rank 2 (fountain: a/0.80 before ACCEPT)
        assert [p["key"] for p in outside] == ["2-8", "1-8", "3-4", "3-7"]
        assert outside[0]["context"]["judge_priority"] == "a" and outside[0]["context"]["band"] == "GRAY"
        assert outside[3]["context"]["band"] == "ACCEPT" and outside[3]["origin"] == "pair_decisions:winner_neighbor"
        assert "1-4" not in {p["key"] for p in d["pairs"]}

    def test_winners_queue_skips_placeholder_main_images(self):
        """H-152: Dropi's PRIVADO.png banner, a tiny file and a pHash shared by unrelated products."""
        create_candidate_pairs([(1, 8, 0.93, 0.8), (3, 7, 0.99, 1.0), (2, 6, 0.96, 0.9)])
        Product.objects.filter(product_id=8).update(url_image_s3="https://cdn.example/8/1749822803PRIVADO.png")
        d = self.get("strategy=winners")
        assert "1-8" not in {p["key"] for p in d["pairs"]} and "3-7" in {p["key"] for p in d["pairs"]}
        assert d["winners"]["excluded_generic_products"] == 1

        # a banner re-uploaded by 6 products with unrelated titles (the main photo of #7)
        titles = ["Diversi Store RN", "Nb clic y compra", "AW UPC", "Priv Naturvital", "Cielo x 3", "Matelus"]
        extra = [mk_product(700 + i, self.s[i % 6], t, t.lower()) for i, t in enumerate(titles)]
        for prod in [self.P[7], *extra]:
            img = ProductImage.objects.create(product=prod, url=f"https://cdn.example/{prod.pk}/banner.png",
                                              position=0, is_main=True)
            ImageHash.objects.create(image=img, product=prod, phash="d3700a4c2d9d96fa", bytes=89559)
        # the tiny file: main photo of #2 is 900 bytes
        img = ProductImage.objects.create(product=self.P[2], url="https://cdn.example/2/x.png", position=0,
                                          is_main=True)
        ImageHash.objects.create(image=img, product=self.P[2], phash="0123456789abcdef", bytes=900)
        d = self.get("strategy=winners")
        assert d["pairs"] == [] and d["winners"]["excluded_generic_products"] == 3

    def test_winners_queue_keeps_coherent_shared_photo(self):
        """A viral item sold by many suppliers with the same photo is not a placeholder."""
        create_candidate_pairs([(3, 7, 0.99, 1.0)])
        for i in range(6):
            prod = self.P[7] if i == 0 else mk_product(720 + i, self.s[i], f"Fuente de agua mascotas {i}",
                                                       "fuente de agua para mascotas")
            img = ProductImage.objects.create(product=prod, url=f"https://cdn.example/{prod.pk}/f.jpg", position=0,
                                              is_main=True)
            ImageHash.objects.create(image=img, product=prod, phash="ffff0000ffff0000", bytes=50000)
        assert [p["key"] for p in self.outside(self.get("strategy=winners"))] == ["3-7"]

    def test_winners_strategy_without_candidate_pairs(self):
        with tables_hidden(*OPTIONAL_TABLES):
            d = self.get("strategy=winners")
        assert d["source"] == "title_core" and d["fallback"] is True
        keys = {p["key"] for p in d["pairs"]}
        assert "3-7" in keys and "1-2" in keys

    def test_winners_strategy_without_winners(self):
        d = self.get("strategy=winners&build=nonexistent")
        assert d["pairs"] == [] and d["note"]

    def test_invalid_params(self):
        for qs in ("strategy=nope", "limit=0", "limit=101", "limit=x", "vmin=0.9&vmax=0.5"):
            assert self.client.get(f"/api/v2/review/pairs/?{qs}").status_code == 400, qs

    def test_skip_with_out_of_range_ids_is_ignored_not_a_500(self):
        # H-128: ids beyond bigint used to reach `%s::bigint[]` and raise DataError (500)
        create_candidate_pairs([(1, 2, 0.90, 0.9)])
        d = self.get("strategy=gray&skip=99999999999999999999-1,1-2")
        assert d["pairs"] == []  # the valid token (1-2) still applies

    def test_winners_intra_pairs_skip_inactive_members(self):
        # H-126: P[6] was deactivated after clustering; its intra-cluster pairs must not be queued
        WinnerV2.objects.filter(pk=self.w_f9.pk).update(is_candidate=True, rank=3)
        Product.objects.filter(product_id=6).update(is_active=False)
        d = self.get("strategy=winners&limit=20")
        keys = {p["key"] for p in d["pairs"] if p["context"]["relation"] == "intra_cluster"}
        assert "4-5" in keys and not any("6" in k.split("-") for k in keys)

    def test_review_indexes_from_migration_0019(self):
        with connection.cursor() as cur:
            cur.execute(
                "SELECT indexname FROM pg_indexes WHERE indexname IN "
                "('winners_v2_cand_rank_idx', 'pair_dec_pend_a_idx', 'pair_dec_pend_b_idx')"
            )
            assert {r[0] for r in cur.fetchall()} == {
                "winners_v2_cand_rank_idx", "pair_dec_pend_a_idx", "pair_dec_pend_b_idx"}

    def test_fetch_dicts_without_jit(self):
        from saturation_engine.views.v2.common import fetch_dicts

        assert fetch_dicts("SELECT current_setting('jit') AS jit", jit=False) == [{"jit": "off"}]

    def test_winners_queue_ignores_non_candidates(self):
        # H-151: a WinnerV2 row that is not a candidate is a scored cluster, not a winner
        WinnerV2.objects.filter(is_candidate=True).update(is_candidate=False, rank=None)
        d = self.get("strategy=winners")
        assert d["pairs"] == [] and d["note"] == "No hay ganadores candidatos en el build seleccionado."


@pytest.mark.django_db
class PairLabelPostTests(V2Base):
    url = "/api/v2/review/pairs/"

    def test_create_normalizes_order_and_defaults_labeler(self):
        r = self.client.post(self.url, {"pid_a": 7, "pid_b": 3, "label": "SAME", "notes": " misma foto "}, format="json")
        assert r.status_code == 201, r.content
        d = r.json()
        assert (d["pid_a"], d["pid_b"]) == (3, 7) and d["created"] is True
        assert d["source"] == "HUMAN" and d["labeled_by"] == "dueño" and d["notes"] == "misma foto"
        lab = PairLabel.objects.get()
        assert (lab.pid_a, lab.pid_b, lab.label) == (3, 7, "SAME")

    def test_origin_is_recorded_in_notes_and_stats(self):
        r = self.client.post(self.url, {"pid_a": 1, "pid_b": 2, "label": "SAME", "origin": "candidate_pairs:gray",
                                        "notes": "misma foto"}, format="json")
        assert r.status_code == 201 and r.json()["notes"] == "[origen=candidate_pairs:gray] misma foto"
        self.client.post(self.url, {"pid_a": 4, "pid_b": 5, "label": "VARIANT", "origin": "clusters_v2:intra"},
                         format="json")
        self.client.post(self.url, {"pid_a": 3, "pid_b": 7, "label": "DIFFERENT"}, format="json")
        s = self.client.get("/api/v2/review/stats/").json()
        assert s["by_origin"] == {"candidate_pairs:gray": 1, "clusters_v2:intra": 1, "desconocido": 1}
        bad = self.client.post(self.url, {"pid_a": 1, "pid_b": 2, "label": "SAME", "origin": "DROP TABLE;"},
                               format="json")
        assert bad.status_code == 400

    def test_origin_is_stored_in_its_column(self):
        # H-123: migration 0011 added PairLabel.origin; the API left it NULL
        r = self.client.post(self.url, {"pid_a": 1, "pid_b": 2, "label": "SAME", "origin": "candidate_pairs:gray"},
                             format="json")
        assert r.status_code == 201 and r.json()["origin"] == "candidate_pairs:gray"
        assert PairLabel.objects.get().origin == "candidate_pairs:gray"
        # a relabel without origin keeps the queue the pair came from
        self.client.post(self.url, {"pid_a": 1, "pid_b": 2, "label": "VARIANT"}, format="json")
        lab = PairLabel.objects.get()
        assert lab.label == "VARIANT" and lab.origin == "candidate_pairs:gray"
        # stats read the column (labels written by scripts have no notes prefix)
        PairLabel.objects.create(pid_a=3, pid_b=7, label="DIFFERENT", labeled_by="script", origin="random")
        s = self.client.get("/api/v2/review/stats/").json()
        assert s["by_origin"] == {"candidate_pairs:gray": 1, "random": 1}

    def test_form_encoded_post_is_rejected(self):
        # H-122: with DEMO_OPEN_API there is no CSRF check; only JSON (CORS preflight) is accepted
        for fmt in ("multipart", None):
            kwargs = {"format": fmt} if fmt else {"content_type": "application/x-www-form-urlencoded"}
            body = {"pid_a": 1, "pid_b": 2, "label": "SAME"} if fmt else "pid_a=1&pid_b=2&label=SAME"
            r = self.client.post(self.url, body, **kwargs)
            assert r.status_code == 415, (fmt, r.status_code)
        assert PairLabel.objects.count() == 0

    def test_relabel_updates(self):
        self.client.post(self.url, {"pid_a": 3, "pid_b": 7, "label": "SAME"}, format="json")
        r = self.client.post(self.url, {"pid_a": 7, "pid_b": 3, "label": "VARIANT"}, format="json")
        assert r.status_code == 200 and r.json()["created"] is False
        assert PairLabel.objects.count() == 1 and PairLabel.objects.get().label == "VARIANT"
        r = self.client.post(self.url, {"pid_a": 3, "pid_b": 7, "label": "DIFFERENT", "labeled_by": "ana"},
                             format="json")
        assert r.status_code == 201 and PairLabel.objects.count() == 2

    def test_validation(self):
        bad = [
            {},
            {"pid_a": 1, "pid_b": 2},
            {"pid_a": 1, "pid_b": 2, "label": "MAYBE"},
            {"pid_a": 1, "pid_b": 1, "label": "SAME"},
            {"pid_a": 1, "pid_b": 424242, "label": "SAME"},
            {"pid_a": "x", "pid_b": 2, "label": "SAME"},
            {"pid_a": 1, "pid_b": 2, "label": "SAME", "labeled_by": "x" * 200},
        ]
        for body in bad:
            r = self.client.post(self.url, body, format="json")
            assert r.status_code == 400, body
        assert PairLabel.objects.count() == 0

    def test_labeled_pair_leaves_the_queue_and_stats(self):
        before = {p["key"] for p in self.client.get(f"{self.url}?strategy=gray").json()["pairs"]}
        assert "1-2" in before
        for pid_b, label in ((2, "SAME"),):
            self.client.post(self.url, {"pid_a": 1, "pid_b": pid_b, "label": label}, format="json")
        self.client.post(self.url, {"pid_a": 4, "pid_b": 5, "label": "VARIANT"}, format="json")
        self.client.post(self.url, {"pid_a": 3, "pid_b": 7, "label": "DIFFERENT"}, format="json")
        self.client.post(self.url, {"pid_a": 5, "pid_b": 6, "label": "UNSURE"}, format="json")
        after = {p["key"] for p in self.client.get(f"{self.url}?strategy=gray").json()["pairs"]}
        assert after == before - {"1-2", "4-5", "3-7", "5-6"}
        s = self.client.get("/api/v2/review/stats/").json()
        assert s["human"] == 4 and s["by_label"] == {"SAME": 1, "VARIANT": 1, "DIFFERENT": 1, "UNSURE": 1}
        assert s["eval_ready"] == 3 and s["positives"] == 2 and s["negatives"] == 1
        assert s["by_labeled_by"][0]["labeled_by"] == "dueño" and s["last_labeled_at"]


# ── seed command ──────────────────────────────────────────────────────────────
@pytest.mark.django_db
class SeedDemoCommandTests(V2Base):
    def test_seed_and_clear_only_touch_demo(self):
        from io import StringIO

        from django.core.management import call_command

        out = StringIO()
        call_command("seed_v2_demo", stdout=out)
        demo = ClusterV2.objects.filter(build_version="demo")
        assert demo.filter(level="PRODUCT").exists() and demo.filter(level="FAMILY").exists()
        # every seeded PRODUCT cluster is an exact title_core group of real products
        for c in demo.filter(level="PRODUCT"):
            cores = set(ClusterMembershipV2.objects.filter(cluster=c).values_list("product__title_core", flat=True))
            assert len(cores) == 1
            assert c.n_suppliers == len(set(
                ClusterMembershipV2.objects.filter(cluster=c).values_list("product__supplier_id", flat=True)))
        statuses = set(WinnerV2.objects.filter(build_version="demo").values_list("verification_status", flat=True))
        assert len(statuses) >= 2
        assert ClusterV2.objects.filter(build_version=BUILD).count() == 5  # untouched

        call_command("seed_v2_demo", "--clear", stdout=out)
        assert not ClusterV2.objects.filter(build_version="demo").exists()
        assert not ClusterMembershipV2.objects.filter(build_version="demo").exists()
        assert ClusterV2.objects.filter(build_version=BUILD).count() == 5
        assert WinnerV2.objects.filter(cluster__build_version=BUILD).count() == 3


@pytest.mark.django_db
def test_migration_0014_backfills_origin_from_notes_prefix():
    """H-123: labels saved before the API filled PairLabel.origin get it from their notes prefix."""
    import importlib

    mig = importlib.import_module("saturation_engine.migrations.0016_review_backfill_label_origin")
    old = PairLabel.objects.create(pid_a=1, pid_b=2, label="SAME", labeled_by="a",
                                   notes="[origen=candidate_pairs:gray] misma foto")
    kept = PairLabel.objects.create(pid_a=1, pid_b=3, label="SAME", labeled_by="a",
                                    notes="[origen=clusters_v2:intra]", origin="random")
    plain = PairLabel.objects.create(pid_a=1, pid_b=4, label="SAME", labeled_by="a", notes="sin prefijo")
    with connection.cursor() as cur:
        cur.execute(mig.BACKFILL_SQL)
        cur.execute(mig.BACKFILL_SQL)  # idempotent
    for lab in (old, kept, plain):
        lab.refresh_from_db()
    assert (old.origin, kept.origin, plain.origin) == ("candidate_pairs:gray", "random", None)


@pytest.mark.django_db
class QueryCountTests(V2Base):
    """Review: list endpoints must not issue queries per row (no N+1)."""

    def _count(self, url):
        from django.test.utils import CaptureQueriesContext

        with CaptureQueriesContext(connection) as ctx:
            r = self.client.get(url)
        assert r.status_code == 200, r.content
        return len(ctx.captured_queries)

    def test_list_endpoints_query_count_does_not_grow_with_rows(self):
        urls = ["/api/v2/winners/", "/api/v2/families/", "/api/v2/overview/",
                "/api/v2/review/pairs/?strategy=winners&limit=50"]
        before = {u: self._count(u) for u in urls}
        extra = [Supplier.objects.create(supplier_id=200 + i, store_name=f"Extra {i}") for i in range(4)]
        for i in range(4):
            a = mk_product(900 + 2 * i, extra[i], f"Extra {i}", f"extra {i}")
            b = mk_product(901 + 2 * i, extra[(i + 1) % 4], f"Extra {i} b", f"extra {i}")
            fam = mk_cluster(ClusterV2.LEVEL_FAMILY, f"Familia extra {i}", [a, b])
            c = mk_cluster(ClusterV2.LEVEL_PRODUCT, f"Extra {i}", [a, b], parent=fam)
            mk_winner(c, "UNVERIFIED", 0.5, 0.4, 10 + i)
        after = {u: self._count(u) for u in urls}
        assert after == before


@pytest.mark.django_db
class CsrfSessionTests(V2Base):
    """H-134: a logged-in session (e.g. /admin) makes DRF enforce CSRF on the label POST."""

    def test_session_post_from_the_ui_origin_needs_and_accepts_the_csrf_token(self):
        from rest_framework.test import APIClient

        client = APIClient(enforce_csrf_checks=True)
        client.force_login(self.staff)
        url = "/api/v2/review/pairs/"
        body = {"pid_a": 1, "pid_b": 2, "label": "SAME"}
        ui = {"HTTP_ORIGIN": "http://localhost:5174"}  # Vite proxy with changeOrigin
        with mock.patch.dict(os.environ, {"DEMO_OPEN_API": "1"}):
            assert client.post(url, body, format="json", **ui).status_code == 403  # no token
            secret = "a" * 32
            client.cookies["csrftoken"] = secret
            r = client.post(url, body, format="json", HTTP_X_CSRFTOKEN=secret, **ui)
        assert r.status_code == 201, r.content
        assert PairLabel.objects.count() == 1


# ── review 2: robustness of the v2 API (H-186) ────────────────────────────────
@pytest.mark.django_db
class Review2ApiRobustnessTests(V2Base):
    def test_overview_tolerates_a_status_outside_the_choices(self):
        # a status written by another branch / an older scorer must not turn the overview into a 500
        WinnerV2.objects.filter(pk=self.w_f9.pk).update(verification_status="LEGACY")
        r = self.client.get("/api/v2/overview/")
        assert r.status_code == 200, r.content[:300]
        assert r.json()["winners"]["by_status"]["LEGACY"] == 1

    def test_concept_search_treats_like_wildcards_literally(self):
        from saturation_engine.views.v2.common import OptionalTables, concept_keys_matching

        self.enterContext(concept_tables([("mascotas/aseo", "Aseo de mascotas"), ("hogar/100pct", "Algodón 100%")],
                                         []))
        ot = OptionalTables()
        assert concept_keys_matching(ot, "_") == []  # '_' matched every name
        assert concept_keys_matching(ot, "%") == ["hogar/100pct"]  # only the name holding a literal '%'
        assert concept_keys_matching(ot, "aseo") == ["mascotas/aseo"]

    def test_verification_log_drops_entries_that_are_not_objects(self):
        # the drawer's LogEntry reads e.verdict: a null entry blanked the whole UI (no ErrorBoundary)
        WinnerV2.objects.filter(pk=self.w_brush.pk).update(
            verification_log=[None, "texto", {"step": "result", "status": "VERIFIED"}])
        d = self.client.get(f"/api/v2/clusters/{self.c_brush.pk}/").json()
        assert d["winner_detail"]["verification_log"] == [{"step": "result", "status": "VERIFIED"}]
        WinnerV2.objects.filter(pk=self.w_brush.pk).update(verification_log={"step": "result"})
        d = self.client.get(f"/api/v2/clusters/{self.c_brush.pk}/").json()
        assert d["winner_detail"]["verification_log"] == [{"step": "result"}]

    def test_family_detail_keeps_candidates_when_children_are_truncated(self):
        from saturation_engine.views.v2 import clusters as clusters_view

        fam = mk_cluster(ClusterV2.LEVEL_FAMILY, "Familia grande", [self.P[7], self.P[8]])
        plain = mk_cluster(ClusterV2.LEVEL_PRODUCT, "Sin puntuar", [self.P[7]], parent=fam)  # lower id
        cand = mk_cluster(ClusterV2.LEVEL_PRODUCT, "Candidato", [self.P[8]], parent=fam)
        mk_winner(cand, "VERIFIED", 0.95, 0.9, 7)
        with mock.patch.object(clusters_view, "MAX_CHILDREN_DETAIL", 1):
            d = self.client.get(f"/api/v2/clusters/{fam.pk}/").json()
        assert d["n_children"] == 2
        assert [c["cluster_id"] for c in d["children"]] == [cand.pk], f"sliced before ordering; plain={plain.pk}"


# ── D-149 (1): verified by the judge or by the scorer ─────────────────────────
@pytest.mark.django_db
class VerificationBasisTests(V2Base):
    def setUp(self):
        super().setUp()
        pend = {"gray_pairs": 3, "gray_judged": 0, "gray_scored": 3, "gray_pending": 0}
        WinnerV2.objects.filter(pk=self.w_brush.pk).update(  # VERIFIED only because ps1 rejected its gray pairs
            breakdown={"pending": pend})
        WinnerV2.objects.filter(pk=self.w_fountain.pk).update(
            breakdown={"pending": {**pend, "gray_judged": 1, "gray_scored": 2}})
        WinnerV2.objects.filter(pk=self.w_f9.pk).update(breakdown={"pending": {"gray_judged": 2}})  # pre-wv2.3

    def basis(self, url):
        r = self.client.get(url)
        assert r.status_code == 200, r.content[:300]
        return {c["cluster_id"]: c["verification_basis"] for c in r.json()["results"]}

    def test_cards_carry_the_basis(self):
        assert self.basis("/api/v2/winners/") == {
            self.c_brush.pk: "scorer", self.c_fountain.pk: "mixed", self.c_f9.pk: "judge"}
        assert self.client.get("/api/v2/winners/?build=demo").json()["results"][0]["verification_basis"] == "none"

    def test_basis_filter(self):
        assert set(self.basis("/api/v2/winners/?basis=scorer")) == {self.c_brush.pk}
        assert set(self.basis("/api/v2/winners/?basis=SCORER,mixed")) == {self.c_brush.pk, self.c_fountain.pk}
        assert set(self.basis("/api/v2/winners/?basis=judge")) == {self.c_f9.pk}  # no gray_scored key = 0
        assert set(self.basis("/api/v2/winners/?basis=none")) == set()
        assert set(self.basis("/api/v2/winners/?basis=scorer&status=VERIFIED")) == {self.c_brush.pk}
        r = self.client.get("/api/v2/winners/?basis=llm")
        assert r.status_code == 400 and "basis" in r.json()

    def test_stored_basis_claude_wins_over_the_counts(self):
        # wv2.4 (D-321): breakdown.verification_basis and n_pairs_claude, written by score_winners_v2
        WinnerV2.objects.filter(pk=self.w_fountain.pk).update(breakdown={
            "verification_basis": "claude", "n_pairs_claude": 4,
            "pending": {"gray_judged": 1, "gray_claude": 1, "pairs_claude": 4, "gray_scored": 0}})
        r = self.client.get("/api/v2/winners/").json()["results"]
        card = next(c for c in r if c["cluster_id"] == self.c_fountain.pk)
        assert card["verification_basis"] == "claude" and card["n_pairs_claude"] == 4
        assert next(c for c in r if c["cluster_id"] == self.c_brush.pk)["n_pairs_claude"] is None  # before wv2.4
        assert set(self.basis("/api/v2/winners/?basis=claude")) == {self.c_fountain.pk}
        assert set(self.basis("/api/v2/winners/?basis=mixed")) == set()  # the stored basis, not the legacy counts
        assert set(self.basis("/api/v2/winners/?basis=scorer")) == {self.c_brush.pk}  # legacy row unchanged
        d = self.client.get(f"/api/v2/clusters/{self.c_fountain.pk}/").json()
        assert d["winner_detail"]["verification_basis"] == "claude" and d["winner_detail"]["n_pairs_claude"] == 4

    def test_cluster_detail_and_children_carry_the_basis(self):
        d = self.client.get(f"/api/v2/clusters/{self.c_brush.pk}/").json()
        assert d["winner_detail"]["verification_basis"] == "scorer"
        assert d["winner_detail"]["verification_status"] == "VERIFIED"  # the status enum is unchanged
        fam = self.client.get(f"/api/v2/clusters/{self.fam_pets.pk}/").json()
        assert {c["cluster_id"]: c["winner"]["verification_basis"] for c in fam["children"]} == {
            self.c_brush.pk: "scorer", self.c_fountain.pk: "mixed"}


@pytest.mark.django_db
class CategoryPrimaryTests(V2Base):
    """D-472 (b): clusters_v2.category_primary — the Dropi category filter, independent of
    dominio_uso (concept-v2's LLM taxonomy, exercised elsewhere in this file)."""

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        ClusterV2.objects.filter(pk=cls.c_brush.pk).update(category_primary="Mascotas")
        ClusterV2.objects.filter(pk=cls.c_fountain.pk).update(category_primary="Hogar")
        # c_f9 stays without one (category_primary NULL): exercises "sin categoría" in the response.

    def ids(self, url):
        r = self.client.get(url)
        assert r.status_code == 200, r.content
        return [c["cluster_id"] for c in r.json()["results"]]

    def test_card_carries_category_primary_independent_of_dominio_uso(self):
        card = self.client.get("/api/v2/winners/").json()["results"][0]
        assert card["cluster_id"] == self.c_brush.pk
        assert card["category_primary"] == "Mascotas"
        assert card["dominio_uso"] == "mascotas"  # both fields coexist (D-472 (b))

        f9_card = next(c for c in self.client.get("/api/v2/winners/?candidate=0").json()["results"]
                        if c["cluster_id"] == self.c_f9.pk)
        assert f9_card["category_primary"] is None

    def test_categoria_filter_single_and_multi_value(self):
        assert self.ids("/api/v2/winners/?categoria=Mascotas") == [self.c_brush.pk]
        assert set(self.ids("/api/v2/winners/?categoria=Mascotas,Hogar")) == {self.c_brush.pk, self.c_fountain.pk}
        assert self.ids("/api/v2/winners/?categoria=No Existe") == []

    def test_overview_categorias_list_mirrors_dominios_shape(self):
        d = self.client.get("/api/v2/overview/").json()
        by_cat = {x["category_primary"]: x["n_winners"] for x in d["categorias"]}
        assert by_cat == {"Mascotas": 1, "Hogar": 1}  # c_f9 excluded: category_primary is NULL
