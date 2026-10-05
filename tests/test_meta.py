"""Sonda de pauta en Meta ``meta-v0`` (agente-meta-2; D-670…D-674, propuestas): URL de la Biblioteca, validación, API
``/api/v2/meta/probes/``, bloque ``meta`` de la tarjeta y lista de trabajo. Sin red. Lo central: anotar sondas **no
cambia** ni el orden ni los filtros de ``/api/v2/winners/`` (por defecto, ``?orden=exito`` y con filtros)."""

from __future__ import annotations

import datetime as dt
import os
from unittest import mock
from urllib.parse import parse_qs, urlparse

import pytest

from saturation_engine.management.commands.meta_worklist import pending_cards
from saturation_engine.services.meta import probe as mp
from tests.test_api_v2 import V2Base


# ── puras ────────────────────────────────────────────────────────────────────
def test_library_url_is_exact_phrase_active_colombia():
    u = urlparse(mp.library_url("  Cojín   Coxis "))
    assert (u.scheme, u.netloc, u.path) == ("https", "www.facebook.com", "/ads/library/")
    q = parse_qs(u.query)
    assert q == {"active_status": ["active"], "ad_type": ["all"], "country": ["CO"], "q": ["cojín coxis"],
                 "search_type": ["keyword_exact_phrase"], "media_type": ["all"]}
    assert "q=coj%C3%ADn+coxis" in mp.library_url("cojín coxis")  # tilde y espacio codificados
    assert mp.library_url("   ") is None and mp.library_url(None) is None
    assert len(parse_qs(urlparse(mp.library_url("a" * 300)).query)["q"][0]) == mp.MAX_QUERY_CHARS


def test_query_is_the_trends_one_concept_first_then_clean_title():
    assert mp.winner_query(["fuente de agua gato", "fuente"], "Fuente X") == ("fuente de agua gato", "concepto")
    q, role = mp.winner_query(None, "Fuente de agua para gatos 2L color azul")
    assert role == "titulo" and q and "azul" not in q
    assert mp.winner_query(None, None) == (None, None)


def test_pauta_levels_by_distinct_advertisers():
    assert [mp.pauta_level(n) for n in (None, 0, 1, 2, 3, 5, 6, 40)] == [
        None, "ninguna", "baja", "baja", "media", "media", "alta", "alta"]


def test_clean_probe_validates_and_rejects_empty():
    today = dt.date(2026, 10, 5)
    ok, err = mp.clean_probe({"query": " Cojín  Coxis", "active_ads": "~1.200", "advertisers": "7",
                              "oldest_ad_date": "2026-08-01", "uses_video": "sí", "notes": " ok "}, today=today)
    assert not err and ok["query"] == "cojín coxis" and ok["active_ads"] == 1200 and ok["advertisers"] == 7
    assert ok["oldest_ad_date"] == dt.date(2026, 8, 1) and ok["uses_video"] is True and ok["notes"] == "ok"
    _, err = mp.clean_probe({"query": "x"}, today=today)
    assert "query" in err
    _, err = mp.clean_probe({"query": "cojín coxis", "active_ads": "abc", "oldest_ad_date": "2027-01-01",
                             "advertisers": -2, "uses_video": "tal vez"}, today=today)
    assert set(err) == {"active_ads", "oldest_ad_date", "advertisers", "uses_video"}
    _, err = mp.clean_probe({"query": "cojín coxis"}, today=today)
    assert "detail" in err
    ok, err = mp.clean_probe({"query": "cojín coxis", "active_ads": 0, "advertisers": 0}, today=today)
    assert not err and ok["active_ads"] == 0  # «0 anuncios» es una respuesta válida


# ── API ──────────────────────────────────────────────────────────────────────
VIEWS = ("/api/v2/winners/", "/api/v2/winners/?orden=exito", "/api/v2/winners/?orden=exito_puro",
         "/api/v2/winners/?scope=todos&exclude_catalog=1&deliverable=1", "/api/v2/winners/?ordering=suppliers",
         "/api/v2/winners/?max_suppliers=2", "/api/v2/winners/?q=fuente")


@pytest.mark.django_db
class MetaApiTests(V2Base):
    def snapshot(self):
        out = {}
        for u in VIEWS:
            r = self.client.get(u)
            assert r.status_code == 200, (u, r.content)
            j = r.json()
            out[u] = ([c["cluster_id"] for c in j["results"]], j.get("count"))
        return out

    def test_card_has_the_url_and_the_probe_without_changing_order_or_filters(self):
        from saturation_engine.models import WinnerV2

        WinnerV2.objects.filter(pk=self.w_fountain.pk).update(
            concept_queries=["fuente de agua gato", "fuente gato"], concept_version="concepto-v1")
        before = self.snapshot()
        cards = {c["cluster_id"]: c for c in self.client.get("/api/v2/winners/").json()["results"]}
        m = cards[self.c_fountain.pk]["meta"]
        assert m["query"] == "fuente de agua gato" and m["query_role"] == "concepto" and not m["consulted"]
        assert m["probe"] is None and m["n_probes"] == 0
        q = parse_qs(urlparse(m["url"]).query)
        assert q["q"] == ["fuente de agua gato"] and q["country"] == ["CO"] and q["active_status"] == ["active"]
        assert cards[self.c_brush.pk]["meta"]["query_role"] == "titulo"  # sin concepto: título limpio

        r = self.client.post("/api/v2/meta/probes/", {
            "query": "Fuente de agua gato", "cluster_id": self.c_fountain.pk, "build_version": "cv2-test",
            "active_ads": 340, "advertisers": 8, "oldest_ad_date": "2026-07-01", "uses_video": True,
            "notes": "casi todos con WhatsApp", "probed_by": "ayudante"}, format="json")
        assert r.status_code == 201, r.content
        assert r.json()["pauta"] == "alta" and r.json()["query"] == "fuente de agua gato"
        self.client.post("/api/v2/meta/probes/", {"query": "fuente de agua gato", "active_ads": 0, "advertisers": 0,
                                                  "notes": "nada hoy"}, format="json")

        after = self.snapshot()
        assert after == before  # D-672: ni el orden ni el conteo de ninguna vista cambian
        cards = {c["cluster_id"]: c for c in self.client.get("/api/v2/winners/").json()["results"]}
        m = cards[self.c_fountain.pk]["meta"]
        assert m["consulted"] and m["n_probes"] == 2
        assert m["probe"]["advertisers"] == 0 and m["probe"]["notes"] == "nada hoy"  # la más reciente
        assert cards[self.c_brush.pk]["meta"]["probe"] is None
        det = self.client.get(f"/api/v2/clusters/{self.c_fountain.pk}/").json()["winner_detail"]
        assert det["meta"]["query"] == "fuente de agua gato" and det["meta"]["consulted"]

    def test_post_validates_and_get_filters(self):
        bad = self.client.post("/api/v2/meta/probes/", {"query": "cojín coxis", "active_ads": "x"}, format="json")
        assert bad.status_code == 400 and "active_ads" in bad.json()["errors"]
        assert self.client.post("/api/v2/meta/probes/", {"query": "cojín coxis"}, format="json").status_code == 400
        for q, n in (("cojín coxis", 10), ("irrigador oral", 3)):
            assert self.client.post("/api/v2/meta/probes/", {"query": q, "advertisers": n},
                                    format="json").status_code == 201
        got = self.client.get("/api/v2/meta/probes/", {"query": "Cojín  Coxis"}).json()
        assert got["count"] == 1 and got["results"][0]["query"] == "cojín coxis"
        assert got["results"][0]["probed_by"]  # sin «quién»: el usuario de la sesión
        assert self.client.get("/api/v2/meta/probes/").json()["count"] == 2

    def test_requires_staff(self):
        self.client.force_authenticate(None)
        with mock.patch.dict(os.environ, {"DEMO_OPEN_API": "0"}):
            assert self.client.get("/api/v2/meta/probes/").status_code == 403
            assert self.client.post("/api/v2/meta/probes/", {"query": "cojín coxis", "advertisers": 1},
                                    format="json").status_code == 403


# ── lista de trabajo ─────────────────────────────────────────────────────────
class FakeResp:
    def __init__(self, results):
        self._r = results

    def raise_for_status(self):
        pass

    def json(self):
        return {"results": self._r}


class FakeSession:
    """Dos páginas de 3 tarjetas, ``meta`` como lo da la API; registra las peticiones."""

    def __init__(self):
        self.calls = []
        cards = [{"cluster_id": i, "winner_id": 100 + i, "canonical_title": f"P{i}", "category_primary": "Hogar",
                  "build_version": "cv2.9",
                  "meta": {"query": f"consulta {i % 5}" if i != 3 else None, "consulted": i == 2,
                           "url": f"https://x/{i}"}} for i in range(1, 7)]
        self.pages = [cards[:3], cards[3:], []]

    def get(self, url, params=None, timeout=None):
        self.calls.append((url, dict(params)))
        return FakeResp(self.pages[min(params["page"] - 1, 2)])


def test_worklist_takes_unconsulted_in_exito_order_without_repeats():
    s = FakeSession()
    rows = pending_cards("http://api/", n=20, session=s)
    # 1 → «consulta 1»; 2 consultada; 3 sin consulta; 4 → «consulta 4»; 5 → «consulta 0»; 6 → «consulta 1» (repetida)
    assert [r["cluster_id"] for r in rows] == [1, 4, 5]
    assert [r["puesto"] for r in rows] == [1, 4, 5]
    assert s.calls[0][1]["orden"] == "exito" and s.calls[0][0] == "http://api/api/v2/winners/"
    assert [r["cluster_id"] for r in pending_cards("http://api", n=2, skip=1, session=FakeSession())] == [4, 5]
    assert len(pending_cards("http://api", n=1, session=FakeSession())) == 1


# ── cola diaria (D-675) ──────────────────────────────────────────────────────
def _card(i, q, consulted=False):
    return {"cluster_id": i, "winner_id": 100 + i, "canonical_title": f"P{i}", "category_primary": "Hogar",
            "build_version": "cv2.9", "concept_competition": {"level": "low"}, "exito": {"score": 90 - i},
            "meta": {"query": q, "consulted": consulted, "url": mp.library_url(q)}}


def _pages(cards):
    def gen(params):
        assert params["orden"] == "exito" and "saturated" not in params["concept_level"]
        yield cards[:3]
        yield cards[3:]
    return gen


@pytest.mark.django_db
def test_queue_fills_n_skips_consulted_and_keeps_state_between_runs():
    from saturation_engine.models import AdProbe, AdProbeQueue
    from saturation_engine.services.meta import queue as mq

    cards = [_card(i, f"producto {i}", consulted=(i == 2)) for i in range(1, 8)]
    r = mq.refresh_queue(3, pages=_pages(cards))
    assert r["pending"] == 3 and r["added"] == 3
    assert [x["query"] for x in mq.pending_items()] == ["producto 1", "producto 3", "producto 4"]
    assert mq.refresh_queue(3, pages=_pages(cards))["added"] == 0  # idempotente
    AdProbe.objects.create(query="producto 1", advertisers=2)  # anotada por otra vía
    mq.mark("producto 3", "saltada")
    r = mq.refresh_queue(3, pages=_pages(cards))
    assert r["done"] == 1 and r["pending"] == 3
    assert [x["query"] for x in mq.pending_items()] == ["producto 4", "producto 5", "producto 6"]  # lo saltado no vuelve
    assert AdProbeQueue.objects.get(query="producto 1").status == "hecha"
    assert mq.pending_items()[0]["url"].startswith("https://www.facebook.com/ads/library/?")


@pytest.mark.django_db
class MetaQueueApiTests(V2Base):
    def test_inprocess_queue_excludes_saturated_follows_exito_and_posting_a_probe_closes_the_item(self):
        from saturation_engine.models import WinnerV2
        from saturation_engine.services.meta import queue as mq

        for w, view in ((self.w_fountain, 1), (self.w_brush, 2)):
            WinnerV2.objects.filter(pk=w.pk).update(gate_passed=True, sat_view_m=view, explorer_version="sat-v1",
                                                    value_score=0.2, type_kind="hero", concept_level="low",
                                                    concept_version="concepto-v1", concept_suppliers=2)
        before = self.client.get("/api/v2/winners/?orden=exito").json()
        assert before["results"], before
        r = mq.refresh_queue(20)
        assert r["pending"] >= 1
        items = self.client.get("/api/v2/meta/queue/").json()
        assert items["pending"] == r["pending"]
        first = items["results"][0]
        assert first["url"].startswith("https://www.facebook.com/ads/library/?") and first["status"] == "pendiente"
        ids = [c["cluster_id"] for c in before["results"]]
        queued = [x["cluster_id"] for x in items["results"]]
        assert queued == [c for c in ids if c in queued]  # mismo orden «éxito»
        assert self.client.post("/api/v2/meta/probes/", {"query": first["query"], "advertisers": 1},
                                format="json").status_code == 201
        assert self.client.get("/api/v2/meta/queue/").json()["pending"] == r["pending"] - 1
        second = self.client.get("/api/v2/meta/queue/").json()["results"][0]
        assert self.client.post("/api/v2/meta/queue/", {"query": second["query"], "action": "saltar"},
                                format="json").json()["updated"] == 1
        assert self.client.post("/api/v2/meta/queue/", {"query": "x"}, format="json").status_code == 400
        assert WinnerV2.objects.count() > 0
