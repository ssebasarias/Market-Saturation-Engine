"""Google Trends ``tr-v1`` (agente-tendencias, D-620…D-624): métricas, necesidades, consultas, cliente sin red,
``fetch_query`` con un cliente falso y el bloque ``trends`` de la API."""

from __future__ import annotations

import datetime as dt

import pytest

from saturation_engine.services.trends import metrics as tm
from saturation_engine.services.trends import needs as tn
from saturation_engine.services.trends import queries as tq
from saturation_engine.services.trends.client import RateLimited, TrendsClient, TrendsError, parse_json
from saturation_engine.services.trends.config import TRENDS_V1


def weekly(values, start=dt.date(2021, 10, 3), partial_last=False, others=None):
    """timelineData sintético: una semana por valor (domingo a domingo), como la web de Trends."""
    out = []
    for i, v in enumerate(values):
        d = start + dt.timedelta(weeks=i)
        ts = int(dt.datetime(d.year, d.month, d.day, tzinfo=dt.timezone.utc).timestamp())
        vals = [v] + ([others[i]] if others is not None else [])
        p = {"time": str(ts), "value": vals, "hasData": [x > 0 for x in vals]}
        if partial_last and i == len(values) - 1:
            p["isPartial"] = True
        out.append(p)
    return out


# ── métricas ─────────────────────────────────────────────────────────────────
def test_parse_timeline_drops_partial_week_and_reads_index():
    tl = weekly([10, 20, 30], partial_last=True, others=[1, 2, 3])
    assert [v for _, v in tm.parse_timeline(tl)] == [10, 20]
    assert [v for _, v in tm.parse_timeline(tl, 1)] == [1, 2]
    assert tm.parse_timeline(tl)[0][0] == "2021-10-03"


def test_slope_recent_quarter_against_the_year():
    s = [("2025-01-01", 10)] * 39 + [("2025-10-01", 20)] * 13
    assert tm.slope(s) == pytest.approx(20 / (sum([10] * 39 + [20] * 13) / 52) - 1, abs=1e-4)
    assert tm.slope([("d", 0)] * 52) is None  # sin datos
    assert tm.slope([("d", 5)] * 10) is None  # serie corta


def test_yoy_and_recent_yoy():
    s = [("d", 10)] * 52 + [("d", 15)] * 52
    assert tm.yoy(s) == pytest.approx(0.5)
    s = [("d", 10)] * 39 + [("d", 40)] * 13 + [("d", 10)] * 39 + [("d", 20)] * 13
    assert tm.recent_yoy(s) == pytest.approx(-0.5)  # último trimestre 20 frente a 40 un año antes


def test_seasonality_finds_a_repeated_december_peak():
    start = dt.date(2021, 10, 3)
    vals = []
    for i in range(262):
        d = start + dt.timedelta(weeks=i)
        vals.append(60 if d.month == 12 else 20)
    s = tm.parse_timeline(weekly(vals, start))
    season = tm.seasonality(s)
    assert season["peak_month"] == 12 and season["peak_months"] == [12]
    assert season["seasonal"] is True and season["consistency"] == 1.0
    assert season["years"] == [2022, 2023, 2024, 2025]
    flat = tm.seasonality(tm.parse_timeline(weekly([20] * 262, start)))
    assert flat["seasonal"] is False and flat["strength"] == pytest.approx(1.0)


def test_anchor_index_is_the_ratio_of_sums_in_the_same_request():
    tl = weekly([10] * 52, others=[40] * 52)
    idx, res = tm.anchor_index(tl, 0, 1)
    assert idx == pytest.approx(25.0) and res == 10
    tl0 = weekly([10] * 52, others=[0] * 52)
    assert tm.anchor_index(tl0, 0, 1) == (None, 10)


def test_summarize_series_flags_sparse_series():
    s = [("2025-01-05", 0)] * 40 + [("2025-11-02", 5)] * 12
    m = tm.summarize_series(s, None)
    assert m["has_data"] and m["sparse"] and m["nonzero_share"] == pytest.approx(12 / 52, abs=1e-3)
    assert tm.summarize_series([("2025-01-05", 0)] * 52, None)["has_data"] is False


def test_trend_line_text():
    assert tm.trend_line(42.4, 0.35, [12]) == "interés 42 · ↑ 35 % en 3 meses · pico en diciembre"
    assert tm.trend_line(0.3, -0.1, []) == "interés < 1 · ↓ 10 % en 3 meses"


# ── necesidades ──────────────────────────────────────────────────────────────
@pytest.mark.parametrize("query,cls,sub", [
    ("cepillo alisador precio", "precio", None),
    ("cuanto cuesta una faja", "precio", None),
    ("cepillo alisador mercado libre", "compra", None),
    ("donde comprar faja colombiana", "compra", None),
    ("para que sirve el colageno", "necesidad", "pregunta"),
    ("como quitar manchas de la cara", "necesidad", "pregunta"),
    ("crema para manchas", "necesidad", "problema"),
    ("antipulgas pulgas", "necesidad", "problema"),
    ("cojín para espalda", "necesidad", "uso"),
    ("cepillo para perros", "necesidad", "uso"),
    ("cepillo alisador de cabello", "producto_marca", None),  # parte del cuerpo sin «para»: nombre del producto
    ("wavytalk", "producto_marca", None),
    ("cerca eléctrica", "producto_marca", None),
])
def test_needs_classify(query, cls, sub):
    c = tn.classify(query)
    assert (c["class"], c["sub"]) == (cls, sub)


def test_needs_summary_counts_rising_classes():
    rising = tn.classify_all([{"query": "para que sirve x"}, {"query": "x precio"}, {"query": "x pro"}])
    s = tn.needs_summary(rising)
    assert s["rising"] == {"necesidad": 1, "precio": 1, "producto_marca": 1}
    assert s["rising_needs"] == ["para que sirve x"]


# ── consultas ────────────────────────────────────────────────────────────────
def test_query_options_and_fetch_order():
    assert tq.clean_title_query("COMBO x2 Cepillo Alisador 3 en 1 + regalo") == "cepillo alisador"
    opts = tq.query_options(["Pasta dental  hidroxiapatita", "pasta dental hidroxiapatita"], "pasta", "Pasta Colgate")
    assert opts == ["pasta dental hidroxiapatita", "pasta", "pasta colgate"]
    assert tq.fetch_order(["balaclava moto", "balaclava"], "balaclava") == ["balaclava moto"]  # H-642
    assert tq.fetch_order(["balaclava moto"], "balaclava", include_noun=True) == ["balaclava moto", "balaclava"]
    assert tq.fetch_order(["pie arbol"], "pie", include_noun=True) == ["pie arbol"]  # menos de 4 letras
    # la tarjeta: la consulta principal del concepto y el título limpio; nunca el sustantivo suelto
    assert tq.trend_queries(["sosten espalda", "brasier espalda", "sosten"], "Sostén espalda descubierta") == [
        "sosten espalda", "sosten espalda descubierta"]
    assert tq.trend_queries(None, "COMBO Faja colombiana x2") == ["faja colombiana"]
    assert tq.card_queries({"concept_competition": None, "canonical_title": "Faja colombiana"}) == [
        "faja colombiana"]


# ── cliente, sin red ─────────────────────────────────────────────────────────
class FakeResp:
    def __init__(self, status, text):
        self.status_code, self.text = status, text


class FakeSession:
    def __init__(self, responses):
        self.responses = list(responses)
        self.cookies = {"NID": "x"}
        self.headers = {}
        self.calls = []

    def request(self, method, url, params=None, timeout=None):
        self.calls.append((method, url))
        return self.responses.pop(0)

    def get(self, url, timeout=None):
        return FakeResp(200, "")


def test_parse_json_strips_the_anti_json_prefix():
    assert parse_json(")]}',\n{\"a\": 1}") == {"a": 1}
    with pytest.raises(TrendsError):
        parse_json("<html>")


def test_client_retries_429_then_succeeds_and_gives_up():
    waits = []
    ok = FakeResp(200, ")]}'\n{\"widgets\": [{\"id\": \"TIMESERIES\", \"token\": \"t\", \"request\": {}}]}")
    c = TrendsClient(session=FakeSession([FakeResp(429, ""), ok]), sleep=waits.append, pause_s=(0, 0),
                     retry_waits_s=(1, 2))
    assert c.explore(["x"], "today 12-m")[0]["id"] == "TIMESERIES"
    assert c.n_429 == 1 and len(waits) >= 1
    c = TrendsClient(session=FakeSession([FakeResp(429, "")] * 3), sleep=lambda s: None, pause_s=(0, 0),
                     retry_waits_s=(1, 2))
    with pytest.raises(RateLimited):
        c.explore(["x"], "today 12-m")
    c = TrendsClient(session=FakeSession([FakeResp(400, "bad")]), sleep=lambda s: None, pause_s=(0, 0))
    with pytest.raises(TrendsError):
        c.explore(["x"], "today 12-m")


# ── fetch_query con un cliente falso ─────────────────────────────────────────
class FakeClient:
    def __init__(self, s12, s5=None, pair_anchor=None, rising=None):
        self.s12, self.s5, self.pair_anchor = s12, s5, pair_anchor
        self.rising = rising or []
        self.n_requests = 0
        self.asked = []

    def explore(self, kws, timeframe):
        self.n_requests += 1
        self.asked.append((tuple(kws), timeframe))
        return [{"id": "TIMESERIES", "kws": tuple(kws), "tf": timeframe}]

    def timeline(self, widgets):
        self.n_requests += 1
        w = widgets[0]
        if w["tf"] == TRENDS_V1["timeframe_5y"]:
            return weekly(self.s5)
        if len(w["kws"]) == 2:
            return weekly([max(1, v // 2) for v in self.s12], others=self.pair_anchor)
        return weekly(self.s12, dt.date(2025, 10, 5))

    def related_queries(self, widgets, index=0):
        self.n_requests += 1
        return {"top": [{"query": "x precio", "value": 100, "formatted": "100"}],
                "rising": [{"query": q, "value": 250, "formatted": "+250 %"} for q in self.rising]}


def test_fetch_query_without_data_stops_after_two_requests():
    from saturation_engine.services.trends.service import fetch_query

    c = FakeClient([0] * 52)
    row = fetch_query("Volcán Burbujas", c)
    assert row["status"] == "sin_datos" and row["query"] == "volcán burbujas" and c.n_requests == 2


def test_fetch_query_with_data_fills_every_metric():
    from saturation_engine.services.trends.service import fetch_query

    s12 = [20] * 39 + [40] * 13
    c = FakeClient(s12, s5=[20] * 262, pair_anchor=[40] * 52, rising=["para que sirve x", "x marca"])
    row = fetch_query("x", c)
    assert row["status"] == "ok" and c.n_requests == 7
    assert [a[1] for a in c.asked] == ["today 12-m", "today 12-m", "today 5-y"]
    assert c.asked[1][0] == ("x", TRENDS_V1["anchor"])
    assert row["slope_3m"] > 0.5 and row["anchor_index"] is not None and row["season"]["seasonal"] is False
    assert row["needs"]["rising"] == {"necesidad": 1, "producto_marca": 1}
    assert row["related_rising"][0]["need_sub"] == "pregunta"
    assert row["related_top"][0]["need"] == "precio"


def test_fetch_query_sparse_series_skips_related_and_five_years():
    from saturation_engine.services.trends.service import fetch_query

    c = FakeClient([0] * 45 + [3] * 7, s5=[1] * 262, pair_anchor=[40] * 52, rising=["x precio"])
    row = fetch_query("x", c)
    assert row["status"] == "ok" and row["sparse"] and c.n_requests == 4
    assert row.get("related_rising") is None and row.get("series_5y") is None and row["season"] is None
    assert row["anchor_index"] is not None


def test_pick_trend_prefers_the_first_query_with_data():
    from saturation_engine.services.trends.service import option_role, pick_trend, trend_block

    found = {"a b": {"query": "a b", "status": "sin_datos"}, "a": {"query": "a", "status": "ok"}}
    row, i = pick_trend(["a b", "a", "c"], found)
    assert row["query"] == "a" and i == 1 and option_role(i, True) == "titulo"
    assert option_role(0, True) == "concepto" and option_role(0, False) == "titulo" and option_role(None) is None
    row, i = pick_trend(["a b", "z"], found)
    assert row["status"] == "sin_datos" and i == 0
    assert pick_trend(["z"], found) == (None, None)
    b = trend_block({"query": "a", "status": "ok", "season": {"peak_months": [12], "seasonal": True,
                                                              "strength": 2.1},
                     "related_rising": [{"query": "a precio", "formatted": "+90 %", "need": "precio"}]},
                    "concepto")
    assert b["seasonal"] and b["season_peak_months"] == [12] and b["rising"][0]["need"] == "precio"


# ── BD y API ─────────────────────────────────────────────────────────────────
from tests.test_api_v2 import V2Base  # noqa: E402


@pytest.mark.django_db
class TrendsApiTests(V2Base):
    def test_card_and_detail_carry_the_trends_block_without_changing_the_order(self):
        from saturation_engine.models import ConceptTrend, WinnerV2
        from saturation_engine.services.trends.service import persist

        before = [c["cluster_id"] for c in self.client.get("/api/v2/winners/").json()["results"]]
        assert all(c["trends"] is None for c in self.client.get("/api/v2/winners/").json()["results"])

        WinnerV2.objects.filter(pk=self.w_fountain.pk).update(
            concept_queries=["fuente de agua gato", "fuente gato"], concept_version="concepto-v1",
            concept_breakdown={"noun": "fuente", "kind": "noun+hook"})
        cfg = TRENDS_V1
        persist({"query": "fuente de agua gato", "geo": cfg["geo"], "version": cfg["version"],
                 "status": "sin_datos"})
        # el sustantivo suelto medido (p. ej. por una corrida con --max-tries 2) nunca se muestra (H-642)
        persist({"query": "fuente", "geo": cfg["geo"], "version": cfg["version"], "status": "ok",
                 "anchor_index": 999.0})
        persist({"query": "fuente agua", "geo": cfg["geo"], "version": cfg["version"], "status": "ok",
                 "anchor": cfg["anchor"], "anchor_index": 42.0, "anchor_resolution": 60, "level_12m": 55.0,
                 "slope_3m": 0.35, "yoy": 0.1, "recent_yoy": 0.05, "sparse": False, "peak_months_12m": [12],
                 "season": {"peak_months": [12], "seasonal": True, "strength": 1.9},
                 "related_rising": [{"query": "fuente para gatos como limpiar", "formatted": "+120 %",
                                     "need": "necesidad", "need_sub": "pregunta"}],
                 "needs": {"rising": {"necesidad": 1}}})
        assert ConceptTrend.objects.count() == 3
        d = self.client.get("/api/v2/winners/").json()
        assert [c["cluster_id"] for c in d["results"]] == before  # D-623: no cambia el orden
        card = {c["cluster_id"]: c for c in d["results"]}[self.c_fountain.pk]
        t = card["trends"]
        assert t["query"] == "fuente agua" and t["query_role"] == "titulo" and t["interest"] == 42.0
        assert t["slope_3m"] == 0.35 and t["seasonal"] and t["season_peak_months"] == [12]
        assert t["rising"][0]["need"] == "necesidad"
        other = {c["cluster_id"]: c for c in d["results"]}[self.c_brush.pk]
        assert other["trends"] is None
        det = self.client.get(f"/api/v2/clusters/{self.c_fountain.pk}/").json()["winner_detail"]
        assert det["trends"]["query"] == "fuente agua" and det["trends"]["interest"] == 42.0
