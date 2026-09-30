"""Muestra y análisis de votos del «Tinder de productos» (agente-muestra-votos, 2026-09-30). Funciones puras, sin BD."""

from __future__ import annotations

import importlib.util
import json
import math
import re
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]


def _script(name: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / "analysis" / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


va = _script("votos_analisis")
vm = _script("votos_muestra")


# ── acuerdo ───────────────────────────────────────────────────────────────────────────────────────────────────────
def test_fleiss_kappa_wikipedia_example():
    # Ejemplo de Fleiss (1971) tal como lo trae la Wikipedia: 10 sujetos, 14 evaluadores, 5 categorías → κ = 0.210.
    m = np.array([[0, 0, 0, 0, 14], [0, 2, 6, 4, 2], [0, 0, 3, 5, 6], [0, 3, 9, 2, 0], [2, 2, 8, 1, 1],
                  [7, 7, 0, 0, 0], [3, 2, 6, 3, 0], [2, 5, 3, 2, 2], [6, 5, 2, 1, 0], [0, 2, 2, 3, 7]])
    assert va.fleiss_kappa(m) == pytest.approx(0.20993, abs=1e-4)


def test_krippendorff_alpha_nominal_reference_example():
    # Krippendorff (2011), «Computing Krippendorff's alpha-reliability», datos nominales con huecos: α = 0.743.
    units = [[1, 1, 1], [2, 2, 3, 2], [3, 3, 3, 3], [3, 3, 3, 3], [2, 2, 2, 2], [1, 2, 3, 4], [4, 4, 4, 4],
             [1, 1, 2, 1], [2, 2, 2, 2], [5, 5, 5], [1, 1], [3]]
    m = np.array([[u.count(c) for c in range(1, 6)] for u in units])
    assert va.krippendorff_alpha_nominal(m) == pytest.approx(0.743, abs=1e-3)


def test_cohen_kappa_matches_sklearn():
    from sklearn.metrics import cohen_kappa_score

    rng = np.random.default_rng(3)
    a = list(rng.choice(va.CATS, 120))
    b = [x if rng.random() < 0.6 else rng.choice(va.CATS) for x in a]
    assert va.cohen_kappa(a, b) == pytest.approx(cohen_kappa_score(a, b), abs=1e-9)


def test_perfect_and_constant_agreement():
    assert va.fleiss_kappa(np.array([[3, 0, 0], [0, 3, 0], [0, 0, 3]])) == pytest.approx(1.0)
    assert math.isnan(va.fleiss_kappa(np.array([[3, 0, 0], [3, 0, 0]])))   # todos la misma categoría: p_e = 1


def test_holm():
    adj = va.holm({"a": 0.01, "b": 0.04, "c": 0.03, "d": float("nan")})
    assert adj == pytest.approx({"a": 0.03, "c": 0.06, "b": 0.06})


# ── lectura de votos ──────────────────────────────────────────────────────────────────────────────────────────────
def test_load_votes_formats_and_last_vote_wins():
    sample_ids = {"v001": 11, "v002": 22}
    raw = {"votos": [
        {"rater": "ana", "product_id": 11, "vote": "Sí", "ts": "2026-10-01T10:00:00Z"},
        {"votante": "Ana", "id": "v001", "voto": "no", "ts": "2026-10-01T10:05:00Z"},       # la cambia: gana
        {"data": {"user": {"name": "beto"}, "product id": "22", "value": "maybe", "ts": 1790000000000}},
        {"rater": "beto", "product_id": 99, "vote": "si"},                                   # fuera de la muestra
        {"rater": "beto", "product_id": 11, "vote": "tal vez no sé"},                        # voto inválido
        {"product_id": 11, "vote": "si"},                                                    # sin votante
    ]}
    votes, stats = va.load_votes(raw, sample_ids, {11, 22})
    got = {(v["rater"], v["product_id"]): v["vote"] for v in votes}
    assert got == {("ana", 11): "no", ("beto", 22): "duda"}
    assert stats["sobrescritos"] == 1 and stats["producto_fuera_de_muestra"] == 1
    assert stats["voto_invalido"] == 1 and stats["sin_votante"] == 1


PAGE = [{"id": "v001", "t": "Balde «x»", "c": "Hogar", "k": 1000, "f": "fotos/11.jpg"},
        {"id": "v002", "t": "Cable, USB", "c": "Tecnología", "k": None, "f": "fotos/22.jpg"}]


def test_page_formats_a_b_c_d(tmp_path):
    (tmp_path / "ids.json").write_text(json.dumps(PAGE), encoding="utf-8")
    ids = va.load_id_map(tmp_path / "ids.json")
    assert ids == {"v001": 11, "v002": 22}
    # (a) CSV individual y (b) consolidado, como los escribe la página (todo entre comillas).
    (tmp_path / "a.csv").write_text(
        '"producto_id","producto","categoria","costo_cop","voto","ya_lo_vio_anunciado","votante","rol","experiencia"\n'
        '"v001","Balde «x»","Hogar","1000","si","si","Caro, Cali","dropshipper","2"\n'
        '"v002","Cable, USB","Tecnología","","duda","no","Caro, Cali","dropshipper","2"', encoding="utf-8")
    (tmp_path / "b.csv").write_text(
        "﻿votante,rol,experiencia,producto_id,producto,categoria,costo_cop,voto,ya_lo_vio_anunciado\n"
        'Sebas,dueno,3,v001,"Balde «x»",Hogar,1000,no,no\n', encoding="utf-8")
    # (c) códigos (uno dentro de un mensaje) y (d) documentos de la colección envueltos.
    (tmp_path / "c.txt").write_text("Mis votos de «¿Lo venderías?»:\nLV1|Caro  Cali|dropshipper|2|v001S*,v002D\n"
                                    "LV1|Pipe|proveedor|1|v001N,v002S*,v999S", encoding="utf-8")
    (tmp_path / "d.json").write_text(json.dumps({"documents": [
        {"id": "u1", "data": {"alias": "Sebas", "rol": "dueno", "exp": "3", "votos": {"v001": "N", "v002": "S"},
                              "visto": {"v002": True}, "total": 2, "actualizado": "2026-10-01T12:00:00Z", "v": 1}}]}),
        encoding="utf-8")
    recs = [r for f in ("a.csv", "b.csv", "c.txt", "d.json") for r in va.read_input(tmp_path / f)]
    votes, stats = va.load_votes(recs, ids, {11, 22})
    got = {(v["rater"], v["product_id"]): (v["vote"], v["visto"]) for v in votes}
    assert got == {("Caro, Cali", 11): ("si", True), ("Caro, Cali", 22): ("duda", False),
                   ("Sebas", 11): ("no", False), ("Sebas", 22): ("si", True),
                   ("Pipe", 11): ("no", False), ("Pipe", 22): ("si", True)}
    assert stats["sobrescritos"] == 3          # Caro por CSV y por código; Sebas por CSV y por la colección
    meta = va.rater_meta(votes)
    assert meta["Caro, Cali"] == {"rol": "dropshipper", "exp": 2} and meta["Sebas"] == {"rol": "dueno", "exp": 3}


def test_simulated_formats_give_identical_analysis(tmp_path):
    items = _fake_items(30)
    page = [{"id": it["id"], "t": it["titulo"], "c": it["estrato"]["categoria"], "k": it["costo_cop"],
             "f": f"fotos/{p}.jpg"} for p, it in items.items()]
    docs = va.simulate(items, {p: it["id"] for p, it in items.items()}, n_raters=4, signal=1.0, seed=5)
    paths = va.write_sim_formats(docs, page, tmp_path)
    ids = {it["id"]: p for p, it in items.items()}
    results = []
    for k in "abcd":
        votes, _ = va.load_votes(va.read_input(paths[k]), ids, set(items))
        results.append(sorted((re.sub(r"[, ]+", " ", v["rater"]), v["product_id"], v["vote"], v["visto"])
                              for v in votes))
    assert results[0] and all(r == results[0] for r in results)


def test_normalize_vote_and_ts():
    assert [va.normalize_vote(x) for x in ("SI", "sí", True, "No", False, "dudoso", "?", "x")] == \
        ["si", "si", "si", "no", "no", "duda", "duda", None]
    assert va.parse_ts(1790000000000) == pytest.approx(1790000000.0)
    assert va.parse_ts("2026-10-01T00:00:00Z") == va.parse_ts("2026-09-30T19:00:00-05:00")


def test_consensus_and_majority():
    assert va.consensus_class(3, 0, 0) == "todos_si"
    assert va.consensus_class(0, 4, 0) == "todos_no"
    assert va.consensus_class(4, 1, 1) == "mayoria_si"
    assert va.consensus_class(2, 2, 1) == "dividido"
    assert va.consensus_class(1, 0, 0) == "pocos_votos"
    assert va.majority(["si", "no", "duda"]) is None and va.majority(["si", "si", "no"]) == "si"


# ── simulación y modelo ───────────────────────────────────────────────────────────────────────────────────────────
def _fake_items(n=60):
    items = {}
    for i in range(n):
        items[1000 + i] = {"id": f"v{i + 1:03d}", "product_id": 1000 + i, "titulo": f"p{i}", "costo_cop": 10000 + 997 * i,
                           "estrato": {"grupo": ("dueno_bueno", "variedades", "estratificado")[i % 3],
                                       "categoria": ("hogar", "moda")[i % 2], "banda_costo": ("baja", "alta")[i % 2],
                                       "tipo": ("hero", "catalog", "insumo")[i % 3],
                                       "saturacion": ("muy_baja", "descartable")[i % 2],
                                       "demanda": ("con_demanda", "sin_demanda")[i % 2]}}
    return items


def test_simulation_votes_are_valid_and_agree_with_signal():
    items = _fake_items()
    docs = va.simulate(items, {p: it["id"] for p, it in items.items()}, n_raters=5, signal=1.5, seed=1)
    assert {x for d in docs for x in d["votos"].values()} <= {"S", "N", "D"}
    parsed, stats = va.load_votes(docs, {it["id"]: p for p, it in items.items()}, set(items))
    assert stats["votos_validos"] == sum(d["total"] for d in docs)
    by_item = {}
    for v in parsed:
        by_item.setdefault(v["product_id"], {})[v["rater"]] = v["vote"]
    # Los votantes con señal coinciden más que el azar; el votante al azar no.
    honest = {p: {r: x for r, x in by.items() if r != "Azar"} for p, by in by_item.items()}
    assert va.fleiss_kappa(va.count_matrix(honest, va.BIN)) > 0.3
    prof = {p["votante"]: p for p in va.rater_profiles(parsed, by_item, sorted({v["rater"] for v in parsed}), items)}
    assert prof["Azar"]["kappa_mayoria_demas"] < prof["Sebas"]["kappa_mayoria_demas"]
    assert math.isnan(prof["Sebas"]["seg_mediana_entre_votos"])     # misma hora en todo el documento


def test_evaluate_separable_and_block_weights():
    rng = np.random.default_rng(0)
    y = np.array([0, 1] * 40)
    X = np.hstack([y[:, None] + rng.normal(0, 0.5, (80, 1)), rng.normal(size=(80, 30))])
    res = va.evaluate(X, y, repeats=2, seed=0, blocks=[1, 30])
    assert res["auc"] > 0.85 and res["n"] == 80 and len(res["oof"]) == 80


# ── muestra ───────────────────────────────────────────────────────────────────────────────────────────────────────
def test_muestra_strata_helpers():
    assert vm.category_group("Vehículos") == "vehiculos"
    assert vm.category_group("Sex Shop") is None
    assert vm.category_group("Cualquier cosa") == "otros"
    assert [vm.cost_band(x) for x in (1000, 24999, 25000, 59999, 60000)] == ["baja", "baja", "media", "media", "alta"]
    assert vm.saturation_level(True, 1, None) == "muy_baja"
    assert vm.saturation_level(True, 1, 5) == "alta"          # piso de marca (D-561)
    assert vm.saturation_level(True, 3, 3) == "media"
    assert vm.saturation_level(True, None, None) == "alta"
    assert vm.saturation_level(False, 1, None) == "descartable"


def test_muestra_quotas_sum_and_clean_title():
    t = vm.category_targets({"a": 10000, "b": 100, "c": 2500}, 50)
    assert sum(t.values()) == 50 and t["a"] > t["c"] > t["b"] >= 6
    q = vm.term_quotas({"balde": 25, "cable": 393, "control remoto": 27, "repuesto": 98, "cuaderno": 24,
                        "planeador": 2}, 20)
    assert sum(q.values()) == 20 and q["planeador"] == 2
    assert vm.clean_title("CHALECO MOLDEADOR DE BRAZOS 3 EN 1 ⚡") == "Chaleco moldeador de brazos 3 en 1"
    assert vm.clean_title("135099- base de maquillaje serum 10") == "base de maquillaje serum 10"
    assert vm.clean_title("Camiseta OVERSIZE - 1673792") == "Camiseta OVERSIZE"
