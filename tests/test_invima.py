"""Señal INVIMA ``invima-v0`` y orden «éxito» ``exito-v0.1`` (agente-invima, 2026-10-05; H-695…H-699, D-675…D-679,
propuestas).

- extracción de números y menciones del INVIMA en textos de Dropi (sin «sanitario» de baño);
- verificación contra datos abiertos (red simulada) y coincidencia por marca;
- ``mark_invima``: idempotente, solo ``invima_*`` del build, bloque ``invima`` en la tarjeta de la API;
- factor de ``exito-v0.1`` solo en Belleza, Salud y Bienestar, y **el orden por defecto no cambia** con las columnas
  escritas ni con ``score_exito --version exito-v0.1``.
"""

from __future__ import annotations

import json
from io import StringIO
from unittest import mock

import pytest
from django.core.management import call_command

from saturation_engine.models import ClusterV2, Product, WinnerV2
from saturation_engine.services.winners_v2 import exito as ex
from saturation_engine.services.winners_v2 import invima as iv
from tests.test_api_v2 import BUILD, V2Base
from tests.test_exito import RULES

REG_OK = {"numero": "NSOC12345-20CO", "producto": "SERUM FACIAL", "titular": "LAB BELLEZA SAS", "estado": "vigente",
          "vence": "2030-01-01", "grupo": "COSMETICOS", "dataset": iv.DS_RS_NSO}
REG_OLD = {**REG_OK, "numero": "NSOC99999-10CO", "estado": "vencido", "vence": "2020-01-01"}
V01 = {**RULES, "invima_factor": {"verificado": 2.0, "probable": 1.5, "declarado": 1.2, "vencido": 0.5},
       "invima_cats": ["belleza", "salud", "bienestar"]}


# ── funciones puras ──────────────────────────────────────────────────────────
def test_extract_codes_and_mentions():
    d = iv.extract_declared(["Serum", "Registro INVIMA NSOC 12345-20CO Contenido 30 ml"])
    assert d.kind == "codigo" and d.codes == ["NSOC12345-20CO"]
    assert iv.extract_declared(["x NSOCO6285-21CO"]).codes == ["NSOC06285-21CO"]   # la «O» por el cero
    assert iv.extract_declared(["Registro sanitario: RSA-0017034-2022"]).codes == ["RSA-0017034-2022"]
    assert iv.extract_declared(["SD2019-0004387 vitamina"]).codes == ["SD2019-0004387"]
    assert iv.extract_declared(["INVIMA: 2021DM-0023208"]).codes == ["INVIMA2021DM-0023208"]
    assert iv.extract_declared(["Resveratrol con INVIMA x3"]).kind == "mencion"
    assert iv.extract_declared(["Notificación sanitaria obligatoria"]).kind == "mencion"
    # «sanitario» de baño, «Personalizado» y teléfonos no son registros
    assert iv.extract_declared(["Acople sanitario metálico", "Kit personalizado", "N2020-1234567"]).kind is None
    assert iv.extract_declared([None, ""]).kind is None


def test_code_variants_and_level():
    assert iv.code_variants("invima 2017DM-0017015")[0] == "INVIMA2017DM-0017015"
    assert "INVIMA 2017DM-0017015" in iv.code_variants("INVIMA2017DM-0017015")
    assert iv.level_of("codigo", "vigente") == "verificado" and iv.level_of("codigo", "vencido") == "vencido"
    assert iv.level_of(None, "marca") == "probable" and iv.level_of("mencion", "marca") == "probable"
    assert iv.level_of("mencion", None) == "declarado" and iv.level_of("codigo", "no_encontrado") == "declarado"
    assert iv.level_of(None, None) is None


def test_brand_index_needs_a_distinctive_brand_and_a_shared_product_word():
    rows = [{"numero": "SD2024-1", "producto": "SUPLEMENTO DIETARIO DE TRANSFER FACTOR", "marca": "4LIFE",
             "titular": "4 LIFE COLOMBIA", "vence": "2099-01-01", "dataset": iv.DS_SUPLEMENTOS},
            {"numero": "SD2024-2", "producto": "VITAMINA C", "marca": "NATURAL", "titular": "X", "vence": "2099-01-01",
             "dataset": iv.DS_SUPLEMENTOS},
            {"numero": "SD2010-3", "producto": "TRANSFER FACTOR", "marca": "VIEJA", "titular": "X",
             "vence": "2001-01-01", "dataset": iv.DS_SUPLEMENTOS}]
    idx = iv.BrandIndex.build(rows)
    assert idx.match("4Life Transfer Factor Renuvo")["numero"] == "SD2024-1"
    assert idx.match("4Life zapatos") is None             # la marca sola no basta
    assert idx.match("Vitamina C natural") is None         # marca genérica
    assert idx.match("Vieja transfer factor") is None      # registro vencido: no cuenta como marca vigente


def test_classify_levels():
    prods = [{"product_id": 1, "title": "Serum", "texts": ["Registro INVIMA NSOC12345-20CO"]},
             {"product_id": 2, "title": "Serum otro proveedor", "texts": []}]
    r = iv.classify(10, prods, {"NSOC12345-20CO": REG_OK}, None)
    assert (r.declared, r.verified, r.level, r.number, r.holder) == ("codigo", "vigente", "verificado",
                                                                      "NSOC12345-20CO", "LAB BELLEZA SAS")
    assert r.detail["listados_que_declaran"] == 1 and r.detail["listados"] == 2 and "vigente" in iv.explain(r)
    old = iv.classify(11, [{"product_id": 1, "title": "x", "texts": ["NSOC99999-10CO"]}], {"NSOC99999-10CO": REG_OLD}, None)
    assert old.level == "vencido" and old.expires == "2020-01-01"
    miss = iv.classify(12, [{"product_id": 1, "title": "x", "texts": ["NSOC11111-11CO"]}], {"NSOC11111-11CO": None}, None)
    assert miss.verified == "no_encontrado" and miss.level == "declarado"
    men = iv.classify(13, [{"product_id": 1, "title": "Colágeno con INVIMA", "texts": []}], {}, None)
    assert men.declared == "mencion" and men.verified is None and "no verificable" in iv.explain(men)
    none = iv.classify(14, [{"product_id": 1, "title": "Taza", "texts": []}], {}, None)
    assert none.level is None and iv.explain(none) == ""


def test_exito_v01_factor_only_in_health_beauty_categories():
    base = {"cluster_id": 1, "sellability_score": 40, "type_kind": "hero"}
    for cat, expect_up in (("Bienestar", True), ("Belleza", True), ("Salud", True), ("Hogar", False), ("Moda", False)):
        row = {**base, "category_primary": cat, "invima_declared": "codigo", "invima_verified": "vigente"}
        with_inv = ex.score_row(row, V01)
        without = ex.score_row({**row, "invima_declared": None, "invima_verified": None}, V01)
        v0 = ex.score_row(row, RULES)                      # exito-v0 ignora las columnas invima_*
        assert v0.score == without.score
        assert (with_inv.score > without.score) is expect_up
        assert (with_inv.breakdown["invima"] == "verificado") is expect_up
    row = {**base, "category_primary": "Bienestar"}
    levels = {lv: ex.score_row({**row, "invima_declared": d, "invima_verified": v}, V01).score
              for lv, d, v in (("verificado", "codigo", "vigente"), ("probable", None, "marca"),
                               ("declarado", "mencion", None), ("vencido", "codigo", "vencido"),
                               ("nada", None, None))}
    assert levels["verificado"] > levels["probable"] > levels["declarado"] > levels["nada"] > levels["vencido"]
    assert "INVIMA verificado" in ex.score_row(
        {**row, "invima_declared": "codigo", "invima_verified": "vigente"}, V01).breakdown["por_que"]
    # los parámetros reales: la versión y los factores están en el archivo
    real = ex.load_params(ex.EXITO_VERSION_INVIMA)
    assert real["kind"] == "rules" and real["invima_cats"] == ["belleza", "salud", "bienestar"]
    assert real["invima_factor"]["verificado"] > real["invima_factor"]["probable"] > 1 > real["invima_factor"]["vencido"]
    assert ex.EXITO_VERSION == "exito-v0" and "invima_factor" not in ex.load_params(ex.EXITO_VERSION)


# ── comando y API ────────────────────────────────────────────────────────────
@pytest.mark.django_db
class InvimaApiTests(V2Base):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        # Cepillo (2 proveedores) → Belleza con registro vigente; Fuente → Bienestar con «con INVIMA»; F9 → Tecnología
        # sin nada. Los tres pasan la compuerta con 1–4 proveedores.
        Product.objects.filter(pk=cls.P[1].pk).update(description="Registro INVIMA NSOC12345-20CO. 30 ml")
        Product.objects.filter(pk=cls.P[3].pk).update(title="Fuente de agua para mascotas con INVIMA")
        for w, view, cat, sell in ((cls.w_fountain, 1, "Bienestar", 50), (cls.w_brush, 2, "Belleza", 50),
                                   (cls.w_f9, 3, "Tecnología", 40)):
            WinnerV2.objects.filter(pk=w.pk).update(gate_passed=True, sat_view_m=view, explorer_version="sat-v1",
                                                    value_score=0.2, type_kind="hero", sellability_score=sell)
            ClusterV2.objects.filter(pk=w.cluster_id).update(category_primary=cat)

    def _mark(self, *args):
        out = StringIO()
        with mock.patch.object(iv, "lookup_codes", return_value={"NSOC12345-20CO": REG_OK}), \
                mock.patch.object(iv, "fetch_brand_registry", return_value=[]):
            call_command("mark_invima", "--build", BUILD, *args, stdout=out)
        return out.getvalue()

    def _score(self, params, *args):
        with mock.patch.object(ex, "load_params", return_value=params):
            call_command("score_exito", "--build", BUILD, *args, stdout=StringIO())

    def ids(self, url):
        r = self.client.get(url)
        assert r.status_code == 200, r.content
        return [c["cluster_id"] for c in r.json()["results"]]

    def test_command_marks_levels_is_idempotent_and_clears(self):
        self._mark()
        rows = {w.cluster_id: w for w in WinnerV2.objects.filter(build_version=BUILD)}
        b, f = rows[self.c_brush.pk], rows[self.c_fountain.pk]
        assert (b.invima_declared, b.invima_verified, b.invima_number, b.invima_holder) == (
            "codigo", "vigente", "NSOC12345-20CO", "LAB BELLEZA SAS")
        assert str(b.invima_expires) == "2030-01-01" and b.invima_version == iv.INVIMA_VERSION
        assert b.invima_detail["nivel"] == "verificado" and "vigente" in b.invima_detail["por_que"]
        assert (f.invima_declared, f.invima_verified) == ("mencion", None) and f.invima_detail["nivel"] == "declarado"
        f9 = rows[self.c_f9.pk]
        assert f9.invima_version is None                      # Tecnología sin declaración: ni siquiera se mide
        assert WinnerV2.objects.filter(build_version="demo", invima_version__isnull=False).count() == 0
        snap = list(WinnerV2.objects.filter(build_version=BUILD).order_by("pk").values_list(
            "invima_declared", "invima_verified", "invima_number", "invima_version"))
        self._mark()
        assert snap == list(WinnerV2.objects.filter(build_version=BUILD).order_by("pk").values_list(
            "invima_declared", "invima_verified", "invima_number", "invima_version"))
        self._mark("--clear")
        assert WinnerV2.objects.filter(build_version=BUILD, invima_version__isnull=False).count() == 0

    def test_dry_run_writes_nothing(self):
        self._mark("--dry-run")
        assert WinnerV2.objects.filter(invima_version__isnull=False).count() == 0

    def test_card_has_the_invima_block_and_unmeasured_is_none(self):
        d = self.client.get("/api/v2/winners/?scope=todos&page_size=50").json()
        assert all(c["invima"] is None for c in d["results"])
        self._mark()
        by = {c["cluster_id"]: c for c in self.client.get("/api/v2/winners/?scope=todos&page_size=50").json()["results"]}
        iv_b = by[self.c_brush.pk]["invima"]
        assert iv_b["nivel"] == "verificado" and iv_b["numero"] == "NSOC12345-20CO" and iv_b["verificado"] == "vigente"
        assert iv_b["titular"] == "LAB BELLEZA SAS" and iv_b["vence"] == "2030-01-01" and iv_b["version"] == "invima-v0"
        assert by[self.c_fountain.pk]["invima"]["nivel"] == "declarado"
        assert by[self.c_f9.pk]["invima"] is None

    def test_default_order_does_not_change_and_orden_exito_v01_moves_only_within_the_filtered_list(self):
        urls = ["/api/v2/winners/?page_size=50", "/api/v2/winners/?scope=todos&page_size=50",
                "/api/v2/winners/?scope=todos&exclude_catalog=1&page_size=50",
                "/api/v2/winners/?max_suppliers=4&ordering=score_concept&page_size=50"]
        before = [self.ids(u) for u in urls]
        self._mark()
        self._score(V01, "--version", ex.EXITO_VERSION_INVIMA)
        assert [self.ids(u) for u in urls] == before
        assert self.client.get(urls[1]).json()["ordering"] == "nivel"
        d = self.client.get("/api/v2/winners/?scope=todos&orden=exito_puro&page_size=50").json()
        assert d["exito_version"] == ex.EXITO_VERSION_INVIMA
        by = {c["cluster_id"]: c["exito"] for c in d["results"]}
        assert by[self.c_brush.pk]["breakdown"]["invima"] == "verificado"
        assert set(by) == {self.c_brush.pk, self.c_fountain.pk, self.c_f9.pk}

    def test_exito_v01_lifts_a_registered_cluster_over_an_equal_one(self):
        # Mismo puntaje base: Belleza (tasa 0.5) vendibilidad 50 con y sin registro
        self._score(RULES)
        base = dict(WinnerV2.objects.filter(build_version=BUILD).values_list("cluster_id", "exito_score"))
        self._mark()
        self._score(V01, "--version", ex.EXITO_VERSION_INVIMA)
        new = dict(WinnerV2.objects.filter(build_version=BUILD).values_list("cluster_id", "exito_score"))
        assert new[self.c_brush.pk] > base[self.c_brush.pk]        # Belleza verificado sube
        assert new[self.c_fountain.pk] > base[self.c_fountain.pk]  # Bienestar «con INVIMA» sube un poco
        assert new[self.c_f9.pk] == base[self.c_f9.pk]             # Tecnología no cambia
        json.dumps(new)
