"""Orden «éxito» ``exito-v0`` (agente-exito, 2026-10-05; D-645…D-649, propuestas).

- funciones puras de ``services/winners_v2/exito`` (rasgos, reglas, modelo logístico, comentario);
- ``score_exito``: escribe solo ``exito_*`` del build y es idempotente; ``--clear`` las borra;
- ``/api/v2/winners/?orden=exito``: reordena solo lo que pasa los filtros (1–4 proveedores, compuerta de valor, sin
  catálogo ni insumos por defecto) y el orden por defecto **no cambia** con las columnas escritas.
"""

from __future__ import annotations

from io import StringIO
from unittest import mock

import pytest
from django.core.management import call_command

from saturation_engine.models import ClusterV2, WinnerV2
from saturation_engine.services.winners_v2 import exito as ex
from tests.test_api_v2 import BUILD, V2Base, mk_cluster, mk_product, mk_winner

RULES = {
    "kind": "rules", "global_rate": 0.25,
    "cat_rate": {"bienestar": 0.7, "belleza": 0.5, "hogar": 0.2, "mascotas": 0.3, "tecnologia": 0.1, "otros": 0.25},
    "sell_edges": [30.0, 45.0], "sell_factor": [0.5, 1.0, 2.0],
    "kind_factor": {"hero": 1.2, "catalog": 0.3, "insumo": 0.3, "none": 1.0},
}


# ── funciones puras ──────────────────────────────────────────────────────────
def test_category_group_and_cost_band():
    assert ex.category_group("Salud y Bienestar") == "bienestar"
    assert ex.category_group("Vehículos") == "vehiculos"
    assert ex.category_group(None) == "otros" and ex.category_group("Algo raro") == "otros"
    assert ex.cost_band(10_000) == "baja" and ex.cost_band(25_000) == "media" and ex.cost_band(90_000) == "alta"
    assert ex.cost_band(None) is None and ex.cost_band(0) is None


def test_adult_categories_take_the_global_rate():
    assert ex.category_group("Sex Shop") == "adulto" and ex.category_group("Bienestar sexual") == "adulto"
    params = {**RULES, "counts": {"cat": {"adulto": [0, 0], "bienestar": [7, 10]}}, "cat_rate": {
        **RULES["cat_rate"], "adulto": 0.25}}
    p, parts = ex.score_rules({"category_primary": "Sex Shop", "sellability_score": 40, "type_kind": "none"}, params)
    assert parts["cat_votada"] is False and parts["cat_rate"] == 0.25
    assert "sin votos" in ex.score_row({"cluster_id": 1, "category_primary": "Sex Shop"}, params).breakdown["por_que"]


def test_concept_factor_lowers_crowded_concepts_and_use_mismatch_counts_as_mid():
    params = {**RULES, "concept_factor": {"low": 1.0, "mid": 1.0, "high": 0.7, "saturated": 0.5, "unknown": 1.0}}
    row = {"category_primary": "Bienestar", "sellability_score": 50, "type_kind": "hero"}
    p_low, _ = ex.score_rules({**row, "concept_level": "low"}, params)
    p_sat, parts = ex.score_rules({**row, "concept_level": "saturated"}, params)
    p_mis, parts_mis = ex.score_rules({**row, "concept_level": "saturated", "concept_use_mismatch": True}, params)
    assert p_sat < p_low and parts["concept_factor"] == 0.5 and p_mis == p_low and parts_mis["concept_level"] == "mid"
    why = ex.score_row({"cluster_id": 1, **row, "concept_level": "saturated"}, params).breakdown["por_que"]
    assert "concepto lleno" in why and "×0.50" in why
    assert ex.score_rules({**row, "concept_level": "saturated"}, RULES)[0] == p_low   # sin factor: v0 no cambia


def test_features_are_one_hot_and_complete():
    f = ex.features({"category_primary": "Belleza", "cost": 30_000, "sellability_score": 50, "type_kind": "hero",
                     "concept_level": "low", "gate_passed": True, "sat_view_m": 1, "brand_suppliers": 3,
                     "vigencia": "vista"})
    assert tuple(f) == ex.FEATURE_NAMES
    assert sum(f[f"cat_{c}"] for c in ex.CATEGORIES) == 1 and f["cat_belleza"] == 1
    assert f["cost_media"] == 1 and f["sell_score"] == 0.5 and f["kind_hero"] == 1 and f["concept_low"] == 1
    assert f["level_media"] == 1  # piso de marca: 3 identidades con el nombre → al menos «media»
    assert f["vista"] == 1
    empty = ex.features({})
    assert empty["cat_otros"] == 1 and empty["kind_none"] == 1 and empty["concept_unknown"] == 1
    assert empty["level_descartable"] == 1 and empty["sell_score"] == 0


def test_rules_score_orders_category_then_sellability_and_explains():
    hi, _ = ex.score_rules({"category_primary": "Bienestar", "sellability_score": 50, "type_kind": "hero"}, RULES)
    lo_sell, _ = ex.score_rules({"category_primary": "Bienestar", "sellability_score": 10, "type_kind": "hero"}, RULES)
    hogar, parts = ex.score_rules({"category_primary": "Hogar", "sellability_score": 50, "type_kind": "hero"}, RULES)
    assert hi > lo_sell and hi > hogar
    r = ex.score_row({"cluster_id": 7, "category_primary": "Bienestar", "sellability_score": 50,
                      "type_kind": "hero"}, RULES)
    assert r.cluster_id == 7 and 0 < r.score <= 100 and r.breakdown["kind"] == "rules"
    assert "Bienestar" in r.breakdown["por_que"] and "vendibilidad alta" in r.breakdown["por_que"]


def test_logit_score_matches_manual_formula():
    names = ["cat_bienestar", "sell_score"]
    params = {"kind": "logit", "features": names, "mean": [0.1, 0.4], "scale": [0.3, 0.2], "coef": [1.0, 0.5],
              "intercept": -1.0}
    row = {"cluster_id": 1, "category_primary": "Bienestar", "sellability_score": 60}
    p, contrib = ex.score_logit(ex.features(row), params)
    import math
    z = -1.0 + 1.0 * (1 - 0.1) / 0.3 + 0.5 * (0.6 - 0.4) / 0.2
    assert p == pytest.approx(1 / (1 + math.exp(-z)))
    assert contrib[0][0] == "cat_bienestar"
    assert "categoría Bienestar" in ex.score_row(row, params).breakdown["por_que"]


# ── comando y API ────────────────────────────────────────────────────────────
@pytest.mark.django_db
class ExitoApiTests(V2Base):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        P = cls.P
        # w_fountain (1 proveedor), w_brush (2), w_f9 (3): pasan la compuerta. Más: un catálogo, un insumo, un
        # gate fallido y uno con 6 proveedores (fuera de 1–4) — ninguno de esos puede salir con ?orden=exito.
        cls.extra = {}
        for pid, name, kind, gate, n_sup in ((21, "Reloj catálogo", "catalog", True, 1),
                                              (22, "Repuesto insumo", "insumo", True, 1),
                                              (23, "Barato sin valor", "hero", False, 1),
                                              (24, "Saturado seis", "hero", True, 6)):
            p = mk_product(pid, cls.s[pid % 6], name, name.lower())
            c = mk_cluster(ClusterV2.LEVEL_PRODUCT, name, [p])
            w = mk_winner(c, "UNVERIFIED", 0.5, 0.01, None, candidate=False)
            WinnerV2.objects.filter(pk=w.pk).update(type_kind=kind, gate_passed=gate, n_suppliers=n_sup,
                                                    sat_view_m=1 if gate and n_sup <= 4 else None,
                                                    explorer_version="sat-v1", value_score=0.1)
            cls.extra[kind if kind != "hero" else name] = c.pk
        for w, view, cat, sell in ((cls.w_fountain, 1, "Hogar", 20), (cls.w_brush, 2, "Bienestar", 50),
                                   (cls.w_f9, 3, "Tecnología", 40)):
            WinnerV2.objects.filter(pk=w.pk).update(gate_passed=True, sat_view_m=view, explorer_version="sat-v1",
                                                    value_score=0.2, type_kind="hero", sellability_score=sell)
            ClusterV2.objects.filter(pk=w.cluster_id).update(category_primary=cat)
        WinnerV2.objects.filter(pk=cls.w_f9.pk).update(n_suppliers=3)

    def _run(self, *args):
        out = StringIO()
        with mock.patch.object(ex, "load_params", return_value=RULES):
            call_command("score_exito", "--build", BUILD, *args, stdout=out)
        return out.getvalue()

    def ids(self, url):
        r = self.client.get(url)
        assert r.status_code == 200, r.content
        return [c["cluster_id"] for c in r.json()["results"]]

    def test_command_is_idempotent_and_only_touches_its_build(self):
        self._run()
        first = dict(WinnerV2.objects.filter(build_version=BUILD).values_list("cluster_id", "exito_score"))
        self._run()
        second = dict(WinnerV2.objects.filter(build_version=BUILD).values_list("cluster_id", "exito_score"))
        assert first == second and all(v is not None for v in first.values())
        assert WinnerV2.objects.filter(build_version="demo", exito_score__isnull=False).count() == 0
        assert WinnerV2.objects.get(pk=self.w_brush.pk).exito_version == ex.EXITO_DEFAULT
        self._run("--clear")
        assert WinnerV2.objects.filter(build_version=BUILD, exito_version__isnull=False).count() == 0

    def test_dry_run_writes_nothing(self):
        self._run("--dry-run")
        assert WinnerV2.objects.filter(exito_score__isnull=False).count() == 0

    def test_default_order_does_not_change(self):
        urls = ["/api/v2/winners/?page_size=50", "/api/v2/winners/?scope=todos&page_size=50",
                "/api/v2/winners/?scope=todos&exclude_catalog=1&page_size=50",
                "/api/v2/winners/?max_suppliers=4&ordering=score_concept&page_size=50"]
        before = [self.ids(u) for u in urls]
        self._run()
        after = [self.ids(u) for u in urls]
        assert before == after
        assert self.client.get(urls[1]).json()["ordering"] == "nivel"

    def test_orden_exito_reorders_only_inside_the_filters(self):
        self._run()
        d = self.client.get("/api/v2/winners/?scope=todos&orden=exito&page_size=50").json()
        ids = [c["cluster_id"] for c in d["results"]]
        # Bienestar (0.7, vendibilidad alta) > Hogar (0.2, vend. baja ×0.5) ~ Tecnología (0.1, vend. media)
        assert ids[0] == self.c_brush.pk
        assert set(ids) == {self.c_brush.pk, self.c_fountain.pk, self.c_f9.pk}
        scores = [c["exito"]["score"] for c in d["results"]]
        assert scores == sorted(scores, reverse=True)
        assert d["ordering"] == "exito" and d["orden"] == "exito" and d["exito_version"] == ex.EXITO_DEFAULT
        assert d["exito_filtros"] == {"gate_passed": True, "min_suppliers": 1, "max_suppliers": 4}
        assert d["results"][0]["exito"]["por_que"].startswith("Bienestar")

    def test_orden_exito_mixes_categories_and_exito_puro_does_not(self):
        # Bienestar ×2 (0.85 y 0.74) y Belleza (0.71): la mezcla pone Belleza antes del 2.º de Bienestar (0.74/√2)
        WinnerV2.objects.filter(pk=self.w_f9.pk).update(sellability_score=40)
        ClusterV2.objects.filter(pk=self.c_f9.pk).update(category_primary="Bienestar")
        ClusterV2.objects.filter(pk=self.c_fountain.pk).update(category_primary="Belleza")
        WinnerV2.objects.filter(pk=self.w_fountain.pk).update(sellability_score=50)
        self._run()
        b, f9, f = self.c_brush.pk, self.c_f9.pk, self.c_fountain.pk
        mix = self.client.get("/api/v2/winners/?scope=todos&orden=exito&page_size=50").json()
        assert [c["cluster_id"] for c in mix["results"]] == [b, f, f9]
        assert mix["orden"] == "exito" and mix["exito_mezcla"]["exp"] == ex.MIX_EXP
        pure = self.client.get("/api/v2/winners/?scope=todos&orden=exito_puro&page_size=50").json()
        assert [c["cluster_id"] for c in pure["results"]] == [b, f9, f]
        assert pure["orden"] == "exito_puro" and pure["exito_mezcla"] is None
        assert self.ids("/api/v2/winners/?scope=todos&ordering=exito&page_size=50") == [b, f9, f]

    def test_orden_exito_works_on_every_view_and_keeps_the_hard_filter(self):
        self._run()
        for url in ("/api/v2/winners/?orden=exito&page_size=50",
                    "/api/v2/winners/?ordering=exito&page_size=50",
                    "/api/v2/winners/?max_suppliers=4&scope=all&orden=exito&ordering=score_concept&page_size=50"):
            ids = self.ids(url)
            assert self.extra["Barato sin valor"] not in ids and self.extra["Saturado seis"] not in ids
            assert self.extra["catalog"] not in ids and self.extra["insumo"] not in ids
            assert ids and ids[0] == self.c_brush.pk

    def test_orden_exito_can_include_catalog_when_asked(self):
        self._run()
        ids = self.ids("/api/v2/winners/?scope=todos&orden=exito&exclude_catalog=0&page_size=50")
        assert self.extra["catalog"] in ids and self.extra["insumo"] in ids
        ids = self.ids("/api/v2/winners/?scope=todos&orden=exito&exclude_catalog=1&include_insumo=1&page_size=50")
        assert self.extra["insumo"] in ids and self.extra["catalog"] not in ids

    def test_unmeasured_build_still_answers_and_bad_values_are_400(self):
        d = self.client.get("/api/v2/winners/?scope=todos&orden=exito&page_size=50").json()
        assert d["exito_version"] is None and {c["cluster_id"] for c in d["results"]} == {
            self.c_brush.pk, self.c_fountain.pk, self.c_f9.pk}
        assert self.client.get("/api/v2/winners/?orden=precio").status_code == 400
        assert self.client.get("/api/v2/winners/?ordering=-exito").status_code == 400
