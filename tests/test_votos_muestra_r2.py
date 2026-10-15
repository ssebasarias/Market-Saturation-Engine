"""Ronda 2 del «Tinder de productos» (agente-votos-2, 2026-10-15). Funciones puras, sin BD."""

from __future__ import annotations

import importlib.util
import json
import random
import sys
from collections import Counter
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts" / "analysis"))
spec = importlib.util.spec_from_file_location("votos_muestra_r2", ROOT / "scripts" / "analysis" / "votos_muestra_r2.py")
r2 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(r2)


def test_graded_label_and_binary():
    assert r2.graded_label("S", "S") == 1.0
    assert r2.graded_label("S", "N") == 0.75
    assert r2.graded_label("N", "S") == 0.25
    assert r2.graded_label("S", None) == 1.0
    assert r2.graded_label(None, "S") is None
    assert r2.binary_label(0.75) == 1 and r2.binary_label(1.0) == 1
    assert r2.binary_label(0.25) == 0 and r2.binary_label(0.0) == 0
    assert r2.binary_label(0.375) is None and r2.binary_label(0.625) is None   # duda del dueño: no entrena


def test_winners_and_controls():
    recs = []
    for i, (o, d) in enumerate([("S", "S"), ("S", "N"), ("N", "S"), ("S", "S"), ("D", "N"), ("N", "N")] * 4):
        pid = i + 1
        recs += [{"alias": "Sebas", "producto_id": f"v{pid:03d}", "voto": o},
                 {"alias": "Alexander", "producto_id": f"v{pid:03d}", "voto": d}]
    ids = {f"v{p:03d}": p for p in range(1, 25)}
    votes = r2.votes_by_rater(recs, ids)
    win = r2.winners_both_yes(votes)
    assert win == [1, 4, 7, 10, 13, 16, 19, 22]
    plan = r2.pick_controls(votes, win, random.Random(1))
    assert set(plan["si"][:2]) <= set(win)                       # los 2 primeros sí son ganadores
    assert all(votes["Sebas"][p] == "S" for p in plan["si"])
    assert all(votes["Sebas"][p] == "N" for p in plan["no"])
    assert all(votes["Sebas"][p] == "D" for p in plan["duda"])
    assert len(plan["si"]) == 12 and len(plan["no"]) == 8
    assert plan == r2.pick_controls(votes, win, random.Random(1))   # determinista con la semilla


def test_exito_mixed_order_replicates_mix():
    rows = [{"cluster_id": i, "exito_score": s, "cat": c, "n_suppliers": 1, "gate_passed": True}
            for i, (s, c) in enumerate([(80, "a"), (79, "a"), (78, "a"), (50, "b"), (49, "b"), (10, "c")])]
    out = r2.exito_mixed_order(rows)
    # a1 = 80, a2 = 79/raíz(2) = 55.9, a3 = 78/raíz(3) = 45.0, b1 = 50, b2 = 49/raíz(2) = 34.6, c1 = 10
    assert [r["cluster_id"] for r in out] == [0, 1, 3, 2, 4, 5]
    assert [r["exito_rank_mix"] for r in out] == [1, 2, 3, 4, 5, 6]
    pure = r2.exito_mixed_order(rows, mix_exp=0.0)
    assert [r["cluster_id"] for r in pure] == [0, 1, 2, 3, 4, 5]


def test_exito_order_ties_and_nulls():
    a = {"cluster_id": 1, "exito_score": 50.0, "vigencia": "sin_ver_censo", "n_suppliers": 1}
    b = {"cluster_id": 2, "exito_score": 50.0, "vigencia": "vista", "n_suppliers": 1}
    c = {"cluster_id": 3, "exito_score": None, "n_suppliers": 1}
    assert sorted([a, c, b], key=r2.exito_order_key) == [b, a, c]


def test_strata_vec_fixed_width():
    v = r2.strata_vec({"categoria": "moda", "banda_costo": "baja", "tipo": "hero", "saturacion": "alta",
                       "demanda": "con_demanda", "costo_cop": 10000})
    n = sum(len(x) for x in r2.STRATA_VOCAB.values()) + 1
    assert len(v) == n and abs(v[-1] - np.log(10000)) < 1e-9
    assert sum(v[:-1]) == 5
    assert len(r2.strata_vec({})) == n


def test_balanced_threshold():
    y = np.array([0, 0, 0, 0, 1, 1])
    p = np.array([0.1, 0.2, 0.3, 0.4, 0.35, 0.9])
    t, b = r2.balanced_threshold(y, p)
    assert 0.3 <= t <= 0.9 and b > 0.7


def test_uncertainty_order_and_quota():
    rows = [{"prob_si": p, "cat": c}
            for p, c in [(0.9, "a"), (0.25, "a"), (0.22, "b"), (0.5, "b"), (0.21, "a"), (0.2, "b")]]
    order = r2.uncertainty_order(rows, 0.22, random.Random(0))
    assert order[0]["prob_si"] == 0.22 and order[-1]["prob_si"] == 0.9
    got = r2.fill_by_quota(order, {"a": 1, "b": 2}, "cat", lambda r: True)
    assert len(got) == 3 and sum(r["cat"] == "a" for r in got) == 1
    # segunda pasada: si una categoría no alcanza su cupo, se completa con las demás
    got = r2.fill_by_quota(order, {"a": 5, "b": 1}, "cat", lambda r: r["prob_si"] != 0.9)
    assert len(got) == 5 and all(r["prob_si"] != 0.9 for r in got)


def test_same_product_rules():
    assert r2.same_product(0.5, 0.5, True, False) == "mismo_cluster"
    assert r2.same_product(0.5, 0.5, False, True) == "mismo_title_core"
    assert r2.same_product(0.95, 0.5, False, False).startswith("misma_foto")
    assert r2.same_product(0.5, 0.97, False, False).startswith("mismo_titulo")
    assert r2.same_product(0.8, 0.8, False, False) is None
    assert r2.same_product(None, None, False, False) is None


def test_combine_similarity():
    assert abs(r2.combine_similarity(0.8, 0.6) - 0.7) < 1e-9
    assert r2.combine_similarity(None, 0.6) == 0.6
    assert r2.combine_similarity(None, None) is None


def test_concept_overlap():
    assert r2.concept_overlap("Mascara de labios tratamiento", "Mascarilla De Labios")
    assert not r2.concept_overlap("Serum de acido hialuronico", "Rebanador de queso")
    assert not r2.concept_overlap("Camara de reversa", "Camara de seguridad hogar")   # 1 raíz común


def test_page_ids_shuffled_and_map():
    items = [{"product_id": i, "titulo": f"cosa {i}", "categoria": "jugueteria", "costo_cop": 1000 + i,
              "foto": f"fotos/{i}.jpg", "estrato": {"grupo": "duda"}} for i in range(200)]
    out = r2.page_ids(items, 7)
    assert [it["id"] for it in out] == [f"w{n:03d}" for n in range(1, 201)]
    assert [it["product_id"] for it in out] != list(range(200))
    assert out == r2.page_ids(items, 7)
    m = r2.page_map(out)
    assert m[0]["t"][0].isupper() and m[0]["c"] == "Juguetería" and set(m[0]) == {"id", "t", "c", "k", "f"}


def test_quotas_sum():
    q = r2.quota_by_sqrt({"a": 100, "b": 400, "c": 25}, 70, min_per=3)
    assert sum(q.values()) == 70 and q["b"] > q["a"] > q["c"]
    assert sum(r2.QUOTAS.values()) == 200


def test_adult_extra_filter():
    assert r2.ADULT_EXTRA_RE.search("doble estimulacion max")
    assert not r2.ADULT_EXTRA_RE.search("pendiente con penetrante")


def test_published_sample_consistent():
    """La muestra publicada: reparto exacto, ids w001…w200 únicos, esquema de la ronda 1 más los campos nuevos."""
    d = ROOT / "docs" / "evidencia" / "votos-ronda2"
    f = d / "muestra-200.json"
    if not f.exists():
        return
    items = json.loads(f.read_text(encoding="utf-8"))["productos"]
    assert len(items) == 200 and len({i["product_id"] for i in items}) == 200
    assert sorted(i["id"] for i in items) == [f"w{n:03d}" for n in range(1, 201)]
    assert dict(Counter(i["estrato"]["grupo"] for i in items)) == r2.QUOTAS
    r1 = json.loads((ROOT / "docs" / "evidencia" / "muestra-votos" / "muestra-200.json").read_text(encoding="utf-8"))
    assert set(r1["productos"][0]) <= set(items[0]) and {"exito_version", "exito_score", "prob_si"} <= set(items[0])
    r1_pids = {p["product_id"] for p in r1["productos"]}
    controls = {i["product_id"] for i in items if i["estrato"]["grupo"] == "control"}
    assert controls <= r1_pids and not ({i["product_id"] for i in items} - controls) & r1_pids
    assert all((d / i["foto"]).exists() for i in items)
    ids = json.loads((d / "pagina-ids.json").read_text(encoding="utf-8"))
    assert len(ids) == 200 and {x["id"] for x in ids} == {i["id"] for i in items}
