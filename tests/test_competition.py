"""Competidores reales ``comp-v0`` (agente-competencia): parsers, coincidencia, economía, servicio sin red, API."""

from __future__ import annotations

import io
import json

import numpy as np
import pytest

from saturation_engine.services.competition import economics as econ
from saturation_engine.services.competition import service as cs
from saturation_engine.services.competition.config import COMP_V0
from saturation_engine.services.competition.matching import CachedEmbedder, classify
from saturation_engine.services.competition.search import (
    Blocked, DuckDuckGoHtml, is_ddg_block, parse_ddg_html, unwrap_ddg,
)
from saturation_engine.services.competition.stores import (
    StoreFetcher, detect_platform, is_excluded, lexical_score, parse_generic_product, parse_shopify_js,
    parse_shopify_products_json, registrable_domain, shopify_handle,
)

DDG_HTML = """
<div class="result results_links"><h2 class="result__title">
<a rel="nofollow" class="result__a" href="//duckduckgo.com/l/?uddg=https%3A%2F%2Ftienda.co%2Fproducts%2Fcorrector%2Dpostura&amp;rut=abc">Corrector de <b>postura</b> | Tienda</a></h2>
<a class="result__snippet" href="x">Envío gratis y <b>pago contra entrega</b></a></div>
<div class="result"><h2><a rel="nofollow" class="result__a" href="https://listado.mercadolibre.com.co/corrector">Corrector - MercadoLibre</a></h2>
<a class="result__snippet" href="y">ML</a></div>
"""


# ── buscador ────────────────────────────────────────────────────────────────────
def test_parse_ddg_html_unwraps_redirects_and_keeps_snippets():
    res = parse_ddg_html(DDG_HTML)
    assert [r["url"] for r in res] == ["https://tienda.co/products/corrector-postura",
                                       "https://listado.mercadolibre.com.co/corrector"]
    assert res[0]["title"] == "Corrector de postura | Tienda" and "contra entrega" in res[0]["snippet"]
    assert unwrap_ddg("https://x.com/a") == "https://x.com/a"


def test_ddg_block_detection():
    assert is_ddg_block(202, "<p>Unfortunately, bots use DuckDuckGo too.</p>")
    assert is_ddg_block(429, "")
    assert not is_ddg_block(200, DDG_HTML)


class _Raw:
    def __init__(self, data: bytes):
        self._b = io.BytesIO(data)

    def read(self, n=-1, decode_content=True):
        return self._b.read(n)


class _Resp:
    def __init__(self, status=200, text="", headers=None, content=None):
        self.status_code, self.text, self.headers = status, text, headers or {}
        self.encoding = "utf-8"
        self.raw = _Raw(content if content is not None else text.encode())

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


class _Session:
    def __init__(self, routes):
        self.routes, self.calls, self.headers = routes, [], {}

    def get(self, url, params=None, **kw):
        self.calls.append((url, params))
        for key, resp in self.routes.items():
            if key in url:
                return resp() if callable(resp) else resp
        return _Resp(404, "")


def test_ddg_client_raises_blocked_on_challenge_and_counts_it():
    s = _Session({"duckduckgo": _Resp(202, "Unfortunately, bots use DuckDuckGo too")})
    c = DuckDuckGoHtml(session=s, sleep=lambda x: None)
    with pytest.raises(Blocked):
        c.search("x")
    assert c.n_blocked == 1 and c.n_requests == 1
    assert s.calls[0][1] == {"q": "x", "kl": "co-es"}  # GET con región Colombia


# ── tiendas ─────────────────────────────────────────────────────────────────────
def test_domains_and_exclusions():
    assert registrable_domain("www.tienda.com.co") == "tienda.com.co"
    assert registrable_domain("shop.mitienda.co") == "mitienda.co"
    assert is_excluded("https://listado.mercadolibre.com.co/x") and is_excluded("https://www.facebook.com/x")
    assert not is_excluded("https://mitienda.co/products/a")
    assert shopify_handle("https://a.co/collections/x/products/corrector-postura?variant=1") == "corrector-postura"
    assert shopify_handle("https://a.co/pages/x") is None


def test_parse_shopify_payloads():
    js = parse_shopify_js({"handle": "h", "title": "Corrector", "price": 8990000, "compare_at_price": 12990000,
                           "images": ["//cdn.shopify.com/a.jpg"], "available": True}, "https://a.co")
    assert js["price"] == 89900 and js["compare_at"] == 129900 and js["image"] == "https://cdn.shopify.com/a.jpg"
    assert js["url"] == "https://a.co/products/h"
    pj = parse_shopify_products_json({"products": [{"title": "T", "handle": "t", "variants": [
        {"price": "59900.00", "available": False}, {"price": "49900.00", "available": True}],
        "images": [{"src": "https://cdn/x.jpg"}]}]}, "https://a.co")
    assert pj[0]["price"] == 49900 and pj[0]["available"] is True and pj[0]["image"] == "https://cdn/x.jpg"
    assert parse_shopify_js({"title": "sin precio"}, "https://a.co") is None


def test_parse_generic_product_jsonld_and_og():
    html = ('<script type="application/ld+json">{"@graph":[{"@type":"Product","name":"Corrector",'
            '"offers":{"@type":"Offer","price":"79900","priceCurrency":"COP"}}]}</script>')
    g = parse_generic_product(html)
    assert g["price"] == 79900 and g["currency"] == "COP" and g["source"] == "jsonld"
    og = parse_generic_product('<meta property="og:title" content="Faja"><meta property="og:price:amount" '
                               'content="99900"><meta property="og:price:currency" content="COP">')
    assert og["price"] == 99900 and og["title"] == "Faja" and og["source"] == "og"
    assert parse_generic_product("<html></html>") is None


def test_detect_platform():
    assert detect_platform('<link href="https://cdn.shopify.com/s/x.css">', {}) == "shopify"
    assert detect_platform("", {"X-ShopId": "1"}) == "shopify"
    assert detect_platform("wp-content/plugins/woocommerce", {}) == "woocommerce"
    assert detect_platform("<html>", {}) == "otro"


def test_lexical_score():
    assert lexical_score(["corrector", "postura"], "Corrector de Postura Ajustable") == 1.0
    assert lexical_score(["corrector", "postura"], "Faja reductora") == 0.0


def test_store_fetcher_reads_product_js_and_meta_respecting_robots():
    product = {"handle": "corrector", "title": "Corrector de postura", "price": 6990000, "images": []}
    s = _Session({
        "robots.txt": _Resp(200, "User-agent: *\nDisallow: /checkout\n"),
        "/products/corrector.js": _Resp(200, json.dumps(product)),
        "/meta.json": _Resp(200, json.dumps({"country": "CO", "currency": "COP", "name": "Tienda"})),
        "/products/corrector": _Resp(200, "<html>producto</html>"),
    })
    f = StoreFetcher(session=s, sleep=lambda x: None)
    out = f.inspect("https://tienda.co/products/corrector", ["corrector", "postura"])
    assert out["platform"] == "shopify" and out["via"] == "product.js"
    assert out["pixels"] == {"meta": False, "tiktok": False, "meta_ids": [], "tiktok_ids": []}
    assert out["products"][0]["price"] == 69900 and out["country"] == "CO" and out["currency"] == "COP"
    # robots.txt que lo prohíbe: no se pide la página
    s2 = _Session({"robots.txt": _Resp(200, "User-agent: *\nDisallow: /\n")})
    f2 = StoreFetcher(session=s2, sleep=lambda x: None)
    out2 = f2.inspect("https://otra.co/x", ["a"])
    assert out2["error"] == "robots" and f2.n_robots_denied >= 1
    assert all("otra.co/x" not in u or u.endswith("robots.txt") for u, _ in s2.calls)


# ── consultas y coincidencia ────────────────────────────────────────────────────
def test_short_title_and_queries():
    assert cs.short_title("limpiador higado y vesicula 90 caps") == "limpiador higado y vesicula"
    assert cs.short_title("mascarilla labial glizen x 1") == "mascarilla labial glizen"
    assert cs.short_title("semillas de jazmin agua luz y mil aromas") == "semillas de jazmin agua luz y mil aromas"
    assert cs.short_title("semillas de jazmin agua luz y", 5) == "semillas de jazmin agua luz"
    assert cs.short_title("kit accesorios repuestos guadaña 3 en 1") == "kit accesorios repuestos guadaña"
    qs = cs.build_queries("torox vigorizante 125ml", "vigorizante")
    assert qs == ["torox vigorizante contra entrega colombia", "vigorizante envio gratis colombia"]
    assert cs.build_queries("rebanador de queso", None)[1] == "rebanador de queso envio gratis colombia"


def test_classify():
    cfg = COMP_V0
    assert classify(0.9, None, cfg) == "mismo"
    assert classify(0.72, 5, cfg) == "mismo"
    assert classify(0.72, 30, cfg) == "parecido" and classify(0.72, None, cfg) == "parecido"
    assert classify(0.60, 4, cfg) == "mismo" and classify(0.60, None, cfg) == "distinto"  # la foto igual decide
    assert classify(0.45, 0, cfg) == "distinto" and classify(None, 0, cfg) == "distinto"


def test_cached_embedder_reuses_vectors():
    calls = []

    def emb(texts):
        calls.append(list(texts))
        return np.array([[1.0, 0.0] if "a" in t else [0.0, 1.0] for t in texts])

    e = CachedEmbedder(emb)
    assert e.cos("a1", "a2") == pytest.approx(1.0)
    assert e.cos("a1", "b") == pytest.approx(0.0)
    assert calls == [["a1", "a2"], ["b"]]


# ── economía ────────────────────────────────────────────────────────────────────
def test_price_floor_hits_the_target_margin_and_breakeven():
    p = econ.ECON_V0
    for cost in (8000, 16000, 45000, 120000):
        f0 = econ.price_floor(cost, 0.0, p)
        fm = econ.price_floor(cost, p["target_margin"], p)
        assert econ.expected_profit(f0, cost, p) == pytest.approx(0, abs=1)
        assert econ.net_margin(fm, cost, p) == pytest.approx(p["target_margin"], abs=1e-6)
        assert econ.cpa_breakeven(f0, cost, p) == pytest.approx(p["cpa_cop"], rel=1e-6)


def test_charm_prices():
    assert econ.charm_down(90500) == 89900 and econ.charm_down(89900) == 89900
    assert econ.charm_up(88000) == 88900 and econ.charm_up(89900) == 89900


def test_suggest_labels():
    cost = 20000
    fm = econ.price_floor(cost, econ.ECON_V0["target_margin"])
    s = econ.suggest(cost, [fm * 1.3, fm * 1.5, fm * 1.6])
    assert s["label"] == "competitivo" and s["suggested_price"] <= fm * 1.5 and s["margin_pct"] >= 0.2
    f0 = econ.price_floor(cost, 0.0)
    s = econ.suggest(cost, [f0 * 1.05, f0 * 1.1, fm * 1.2])
    assert s["label"] == "margen_bajo" and s["suggested_price"] >= fm
    s = econ.suggest(cost, [f0 * 0.8, f0 * 0.9])
    assert s["label"] == "no_rentable"
    assert s["at_competitor_median"]["cpa_breakeven"] < econ.ECON_V0["cpa_cop"]
    s = econ.suggest(cost, [])
    assert s["label"] == "sin_competidores" and s["competitor_median"] is None and s["margin_pct"] >= 0.2
    assert econ.suggest(None, [1]) is None


# ── servicio sin red ────────────────────────────────────────────────────────────
class _FakeSearch:
    name = "fake"

    def __init__(self, results):
        self.results, self.n_requests = results, 0

    def search(self, q, n):
        self.n_requests += 1
        return self.results


class _FakeFetcher:
    n_requests = 0

    def inspect(self, url, words):
        if "shop1" in url:
            return {"url": url, "domain": "shop1.co", "platform": "shopify", "country": "CO", "currency": "COP",
                    "via": "product.js", "error": None, "status": "ok",
                    "pixels": {"meta": True, "tiktok": False, "meta_ids": ["1"], "tiktok_ids": []},
                    "products": [{"title": "Corrector de postura", "price": 79900, "url": url, "image": None}]}
        if "shop2" in url:
            return {"url": url, "domain": "shop2.com", "platform": "woocommerce", "country": None, "currency": "COP",
                    "via": "jsonld", "error": None,
                    "products": [{"title": "Faja reductora", "price": 59900, "url": url, "image": None}]}
        return {"url": url, "domain": "shop3.co", "platform": None, "products": [], "error": "HTTP 402",
                "status": "cerrada"}

    def get_image(self, url):
        return None


def _fake_embedder():
    def emb(texts):
        return np.array([[1.0, 0.0] if "postura" in t.lower() else [0.0, 1.0] for t in texts])
    return CachedEmbedder(emb)


def test_scan_product_counts_matching_cop_stores_only():
    search = _FakeSearch([{"url": "https://shop1.co/products/corrector", "title": "", "snippet": ""},
                          {"url": "https://shop2.com/faja", "title": "", "snippet": ""},
                          {"url": "https://www.mercadolibre.com.co/x", "title": "", "snippet": ""},
                          {"url": "https://shop3.co/x", "title": "", "snippet": ""}])
    cand = {"product_id": 1, "cluster_id": 2, "build_version": "b", "title": "corrector de postura x 1",
            "concept": "corrector postura", "cost": 20000, "cluster_hashes": []}
    scan, comps = cs.scan_product(cand, search, _FakeFetcher(), _fake_embedder())
    assert scan["status"] == "ok" and scan["n_candidates"] == 3  # sin MercadoLibre
    assert scan["n_competitors"] == 1 and scan["n_shopify"] == 1 and search.n_requests == 2
    assert {c["domain"]: c["match"] for c in comps} == {"shop1.co": "mismo", "shop2.com": "distinto"}
    block = cs.market_block(scan, comps, cost=20000)
    assert block["n_competitors"] == 1 and block["price_min"] == block["price_max"] == 79900
    assert block["competitors"][0]["domain"] == "shop1.co" and block["pricing"]["cost"] == 20000
    assert cs.market_block({**scan, "status": "bloqueado"}, comps, 20000) is None
    assert "1 tiendas (1 Shopify)" in cs.market_line(block)
    assert scan["n_meta_pixel"] == 1 and block["n_meta_pixel"] == 1 and block["competitors"][0]["has_meta_pixel"]
    assert block["n_closed_stores"] == 1 and "píxel Meta 1" in cs.market_line(block)


def test_best_per_domain_ignores_other_currencies_and_odd_prices():
    comps = [{"domain": "a.co", "match": "mismo", "price": 79900, "currency": "COP", "title_cos": 0.9},
             {"domain": "a.co", "match": "mismo", "price": 99900, "currency": "COP", "title_cos": 0.95},
             {"domain": "b.com", "match": "mismo", "price": 25.0, "currency": "USD", "title_cos": 0.9},
             {"domain": "c.co", "match": "mismo", "price": 300, "currency": None, "title_cos": 0.9},
             {"domain": "d.co", "match": "parecido", "price": 50000, "currency": "COP", "title_cos": 0.7}]
    s = cs.summarize(comps)
    assert s["n_competitors"] == 1 and s["price_min"] == 99900 and s["n_similar"] == 1


# ── BD y API ────────────────────────────────────────────────────────────────────
from tests.test_api_v2 import V2Base  # noqa: E402


@pytest.mark.django_db
class CompetitionApiTests(V2Base):
    def test_card_and_detail_carry_the_market_block_without_changing_the_order(self):
        from saturation_engine.models import MarketScan, WinnerV2

        before = [c["cluster_id"] for c in self.client.get("/api/v2/winners/").json()["results"]]
        assert all(c["market"] is None for c in self.client.get("/api/v2/winners/").json()["results"])
        WinnerV2.objects.filter(pk=self.w_fountain.pk).update(value_sale_price=30000.0)
        rep = self.c_fountain.representative_product_id
        scan = {"product_id": rep, "version": COMP_V0["version"], "cluster_id": self.c_fountain.pk,
                "build_version": "cv2-test", "engine": "ddg", "status": "ok", "error": None, "title": "Fuente",
                "cost": 28000.0, "queries": ["fuente de agua contra entrega"], "serp": [], "n_results": 3,
                "n_candidates": 2, "n_stores_checked": 2, "n_competitors": 2, "n_shopify": 1, "n_requests": 9}
        comps = [
            {"url": "https://a.co/products/f", "domain": "a.co", "platform": "shopify", "is_shopify": True,
             "country": "CO", "currency": "COP", "title": "Fuente de agua gatos", "price": 129900.0,
             "compare_at": 159900.0, "available": True, "image_url": None, "title_cos": 0.88,
             "phash_hamming": None, "match": "mismo", "via": "product.js", "source_query": "q",
             "has_meta_pixel": True, "has_tiktok_pixel": True, "pixel_ids": {"meta": ["9"], "tiktok": []}},
            {"url": "https://b.com.co/f", "domain": "b.com.co", "platform": "woocommerce", "is_shopify": False,
             "country": None, "currency": "COP", "title": "Fuente para mascotas", "price": 109900.0,
             "compare_at": None, "available": True, "image_url": None, "title_cos": 0.83,
             "phash_hamming": None, "match": "mismo", "via": "jsonld", "source_query": "q"},
            {"url": "https://c.co/x", "domain": "c.co", "platform": "shopify", "is_shopify": True,
             "country": "CO", "currency": "COP", "title": "Bebedero", "price": 59900.0, "compare_at": None,
             "available": True, "image_url": None, "title_cos": 0.70, "phash_hamming": 30, "match": "parecido",
             "via": "products.json", "source_query": "q"},
        ]
        cs.persist(scan, comps)
        cs.persist(scan, comps)  # idempotente: la segunda corrida reemplaza
        assert MarketScan.objects.count() == 1
        d = self.client.get("/api/v2/winners/").json()
        assert [c["cluster_id"] for c in d["results"]] == before  # no cambia el orden
        card = {c["cluster_id"]: c for c in d["results"]}[self.c_fountain.pk]
        m = card["market"]
        assert m["n_competitors"] == 2 and m["n_shopify"] == 1 and m["n_similar"] == 1
        assert m["n_meta_pixel"] == 1 and m["n_tiktok_pixel"] == 1
        assert m["price_min"] == 109900 and m["price_max"] == 129900 and m["price_median"] == 119900
        assert m["pricing"]["cost"] == 30000  # costo actual del ganador, no el de la búsqueda
        assert m["pricing"]["label"] in ("competitivo", "margen_bajo", "no_rentable")
        assert [x["domain"] for x in m["competitors"]] == ["b.com.co", "a.co"]
        other = {c["cluster_id"]: c for c in d["results"]}[self.c_brush.pk]
        assert other["market"] is None
        det = self.client.get(f"/api/v2/clusters/{self.c_fountain.pk}/").json()["winner_detail"]
        assert det["market"]["n_competitors"] == 2

    def test_failed_scan_is_not_measured_and_does_not_overwrite_ok(self):
        rep = self.c_brush.representative_product_id
        cand = {"product_id": rep, "cluster_id": self.c_brush.pk, "title": "Cepillo", "cost": 7500}
        cs.persist_failure(cand, "bloqueado", "reto", "ddg")
        card = {c["cluster_id"]: c for c in self.client.get("/api/v2/winners/").json()["results"]}[self.c_brush.pk]
        assert card["market"] is None
        cs.persist({"product_id": rep, "version": COMP_V0["version"], "engine": "ddg", "status": "ok",
                    "title": "Cepillo", "cost": 7500.0, "queries": [], "serp": [], "n_competitors": 0}, [])
        cs.persist_failure(cand, "fallido", "x", "ddg")
        card = {c["cluster_id"]: c for c in self.client.get("/api/v2/winners/").json()["results"]}[self.c_brush.pk]
        assert card["market"]["no_competitors"] is True
        assert card["market"]["pricing"]["label"] == "sin_competidores"
        assert rep in cs.fresh_product_ids([rep])


def test_command_dry_run_reads_a_candidates_file(tmp_path, capsys):
    from django.core.management import call_command

    f = tmp_path / "c.json"
    f.write_text(json.dumps({"candidates": [{"rank": 1, "product_id": 9, "cluster_id": 1, "title": "rebanador de queso",
                                             "concept": "rebanador queso", "cost": 12000}]}), encoding="utf-8")
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(cs, "fresh_product_ids", lambda *a, **k: set())
        call_command("fetch_competitors", "--candidates-file", str(f), "--dry-run")
    out = capsys.readouterr().out
    assert "rebanador de queso contra entrega colombia" in out and "1 candidatos" in out


def test_serp_file_engine(tmp_path):
    from saturation_engine.services.competition.search import SearchError, make_client

    f = tmp_path / "serp.json"
    f.write_text(json.dumps({"engine": "websearch", "queries": {"Corrector Postura contra entrega colombia": [
        {"url": "https://a.co/products/x", "title": "Corrector"}, {"title": "sin url"}]}}), encoding="utf-8")
    c = make_client("file", COMP_V0, serp_file=str(f))
    assert c.name == "file:websearch"
    assert c.search("corrector postura contra entrega colombia") == [
        {"url": "https://a.co/products/x", "title": "Corrector", "snippet": ""}]
    with pytest.raises(SearchError):
        c.search("otra")


def test_detect_pixels_classic_and_shopify_apps():
    from saturation_engine.services.competition.stores import detect_pixels

    classic = "<script>!function(f){}(window,'https://connect.facebook.net/en_US/fbevents.js');fbq('init', '123456789012');</script>"
    p = detect_pixels(classic)
    assert p["meta"] and p["meta_ids"] == ["123456789012"] and not p["tiktok"]
    shopify = ('webPixelsConfigList":[{"id":"1","configuration":"{\\"pixel_id\\":\\"2866280913750252\\",'
               '\\"pixel_type\\":\\"facebook_pixel\\"}"},{"id":"2","configuration":"{\\"pixelCode\\":'
               '\\"CSRRAPBC77UAMB3VSGJG\\"}"}]')
    p = detect_pixels(shopify)
    assert p["meta"] and p["meta_ids"] == ["2866280913750252"]
    assert p["tiktok"] and p["tiktok_ids"] == ["CSRRAPBC77UAMB3VSGJG"]
    assert detect_pixels("<html>sin pixel</html>") == {"meta": False, "tiktok": False, "meta_ids": [],
                                                        "tiktok_ids": []}
    p = detect_pixels('<script src="https://analytics.tiktok.com/i18n/pixel/events.js"></script>')
    assert p["tiktok"] and not p["meta"]


def test_store_status_and_closed_store():
    from saturation_engine.services.competition.stores import store_status

    assert store_status(402) == "cerrada" and store_status(429) == "bloqueada"
    assert store_status(None, "ConnectionError: NameResolutionError(...)") == "sin_dns"
    s = _Session({"robots.txt": _Resp(402, "")})
    f = StoreFetcher(session=s, sleep=lambda x: None)
    out = f.inspect("https://cerrada.co/products/x", ["x"])
    assert out["status"] == "cerrada" and out["products"] == []


def test_scan_product_without_any_answer_is_not_measured():
    from saturation_engine.services.competition.search import SearchError

    class _Dead:
        name, n_requests = "fake", 0

        def search(self, q, n):
            raise SearchError("consulta sin resultados en el archivo")

    cand = {"product_id": 1, "title": "x y z", "concept": None, "cost": 1000, "cluster_hashes": []}
    with pytest.raises(SearchError):
        cs.scan_product(cand, _Dead(), _FakeFetcher(), _fake_embedder())


def test_brand_hit_confirms_with_a_low_cosine():
    from saturation_engine.services.competition.matching import brand_hit

    assert brand_hit("well fresh", "WellFresh - Tratamiento Natural")
    assert brand_hit("well fresh", "Well Fresh - Tratamiento para el mal aliento")
    assert not brand_hit("alma", "Alma box")  # nombres de < 5 letras no bastan
    assert not brand_hit("shampo", "Shampoo Sólido de Café")  # palabra completa
    assert brand_hit("kittysupps", "KittySupps - Taurine Supplement")
    assert not brand_hit(None, "x")
    assert classify(0.67, None, COMP_V0, brand=True) == "mismo"
    assert classify(0.50, None, COMP_V0, brand=True) == "distinto"
