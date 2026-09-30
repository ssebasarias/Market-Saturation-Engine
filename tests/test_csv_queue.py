"""Cola ``dropi`` de pares leídos de un CSV (``--queues dropi --pairs-csv``; D-585, agente-cola-dropi).

* Puras: lectura del CSV (columnas, inválidas, repetidas, ``origin``) y la selección de
  ``scripts/exp/dropi_probe_pairs.py`` (orden por modo según el grupo, una por identidad rival primero, topes).
* Con BD, sobre el build ``vq-test`` de ``tests/test_verif_queue.py`` (proveedores 1..9; (1, 10) con etiqueta
  CLAUDE): el filtro de la cola y el script de exportación sin red.
"""

from __future__ import annotations

import importlib.util
import json
import tempfile
from decimal import Decimal
from pathlib import Path

import pytest

from saturation_engine.models import Product
from saturation_engine.views.v2 import csv_queue as cq
from tests.test_verif_queue import BUILD, _script, vq_build  # noqa: F401 (fixture)

ROOT = Path(__file__).resolve().parents[1]
LABELS = ("HUMAN", "CLAUDE")


def _builder():
    spec = importlib.util.spec_from_file_location("dropi_probe_pairs", ROOT / "scripts/exp/dropi_probe_pairs.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# ── puras ────────────────────────────────────────────────────────────────────
def test_parse_pairs_csv_canonical_invalid_duplicates_and_origin():
    text = ("﻿pid_a,pid_b,origin,extra\n"
            "7,3,dropi:cls,x\n"      # canónico (3, 7)
            "3,7,dropi:sem,x\n"      # repetido: gana la primera
            "5,5,dropi:cls,x\n"      # mismo id
            "abc,2,dropi:cls,x\n"    # no entero
            "0,2,,x\n"               # fuera de rango
            "4,2,,x\n"               # sin origin: el nombre de la cola
            "1,9,Dropi:IMG,x\n"      # se pasa a minúsculas
            "1,8,mal origen,x\n")    # no cumple el patrón de pair_labels.origin
    rows, st = cq.parse_pairs_csv(text, "dropi")
    assert [(r["pid_a"], r["pid_b"], r["origin"]) for r in rows] == [
        (3, 7, "dropi:cls"), (2, 4, "dropi"), (1, 9, "dropi:img")]
    assert (st["rows"], st["valid"], st["invalid"], st["duplicates"]) == (8, 3, 4, 1)
    assert [line for line, _ in st["invalid_examples"]] == [4, 5, 6, 9]
    rows, _ = cq.parse_pairs_csv("pid_a,pid_b\n1,2\n", "dropi")  # sin columna origin
    assert rows[0]["origin"] == "dropi"
    with pytest.raises(ValueError):
        cq.parse_pairs_csv("a,b,origin\n1,2,x\n", "dropi")
    assert cq.is_csv_queue("DROPI") and not cq.is_csv_queue("verif")


def _opt(cand, other, mode, sim, rival, group="pos:falso_unico", rank=1):
    return {"cand": cand, "other": other, "mode": mode, "sim": sim, "rival": rival, "group": group, "rank": rank}


def test_builder_select_orders_by_mode_identity_and_caps():
    mod = _builder()
    pos = [_opt(1, 10, "sem", 0.99, "r1"), _opt(1, 11, "cls", 0.50, "r2"), _opt(1, 12, "cls", 0.90, "r2"),
           _opt(1, 13, "img", 0.95, "r3"), _opt(1, 14, "cls", 0.70, "r4")]
    neg = [_opt(2, 20, "cls", 0.90, "r5", "neg:unico"), _opt(2, 21, "sem", 0.60, "r6", "neg:unico"),
           _opt(2, 22, "img", 0.99, "r7", "neg:unico"), _opt(2, 10, "sem", 0.80, "r1", "neg:unico")]
    caps = {"pos:falso_unico": 4, "pos:otro": 1, "neg:unico": 2, "neg:tipo": 2}
    out = mod.select({1: pos, 2: neg}, caps, 2)
    got = [(o["cand"], o["other"]) for o in out]
    # positivos: Clásica primero por parecido y una por identidad (12 antes que 11, ambos r2); luego IA y foto
    assert got[:4] == [(1, 12), (1, 14), (1, 10), (1, 13)]
    # negativos: IA primero (lo más parecido dicho con otras palabras), luego Clásica; tope 2
    assert got[4:] == [(2, 10), (2, 21)]
    # segundo listado de una identidad solo si sobran huecos
    out = mod.select({1: pos}, {**caps, "pos:falso_unico": 5}, 2)
    assert [o["other"] for o in out] == [12, 14, 10, 13, 11]
    out = mod.select({1: pos}, {**caps, "pos:falso_unico": 5}, 1)
    assert [o["other"] for o in out] == [12, 14, 10, 13]
    # un par ya elegido para otro candidato no se repite
    out = mod.select({1: [_opt(1, 2, "cls", 0.9, "rx")], 2: [_opt(2, 1, "sem", 0.9, "ry", "neg:unico")]}, caps, 2)
    assert [(o["cand"], o["other"]) for o in out] == [(1, 2)]


def test_builder_groups_follow_the_hallazgos():
    g = _builder().groups_of()
    assert g[1867478][0] == "pos:falso_unico"          # Truly (H-540)
    assert g[1085004][0] == "pos:falso_unico"          # magnesio + ashwagandha: corregido a saturado (H-577)
    assert g[2023726][0] == "neg:unico" and g[494596][0] == "neg:unico"   # DermaMag (H-541), Peti Poop (H-577)
    assert g[2032959][0] == "neg:tipo"                  # FAN-20: único el modelo, tipo saturado (H-541)
    assert sum(1 for v in g.values() if v[0] == "neg:unico") == 29


# ── con BD ───────────────────────────────────────────────────────────────────
@pytest.fixture
def csv_build(vq_build):  # noqa: F811
    def prod(pid, sid, **kw):
        Product.objects.create(product_id=pid, supplier_id=sid, title=f"Producto {pid}", title_core=f"producto {pid}",
                               is_active=kw.get("active", True), listing_kind=kw.get("kind", "PRODUCT"),
                               sale_price=Decimal(20000), suggested_price=Decimal(40000),
                               url_image_s3=f"https://cdn.example/{pid}.jpg", raw_data={})
    prod(11, 1)                      # misma cuenta que 1
    prod(12, 2, active=False)        # inactivo
    prod(13, 3, kind="SHIPPING_FEE")  # no es un producto
    return vq_build


def _write(tmp: Path, text: str) -> Path:
    p = tmp / "pares.csv"
    p.write_text(text, encoding="utf-8")
    return p


@pytest.mark.django_db
def test_csv_pairs_filters_and_keeps_the_csv_order(csv_build):
    with tempfile.TemporaryDirectory() as d:
        path = _write(Path(d), "pid_a,pid_b,origin\n6,1,dropi:sem\n2,3,dropi:cls\n1,10,dropi:cls\n1,11,dropi:cls\n"
                               "1,12,dropi:cls\n1,13,dropi:img\n1,999,dropi:cls\n4,7,dropi:img\n2,4,dropi:cls\n")
        raw, source, info = cq.csv_pairs(path, "dropi", 0, [(2, 4)], label_sources=LABELS)
        assert source == "csv"
        assert [(p["pid_a"], p["pid_b"], p["origin"]) for p in raw] == [
            (1, 6, "dropi:sem"), (2, 3, "dropi:cls"), (4, 7, "dropi:img")]
        assert (info["excluded_labeled"], info["excluded_other_batch"], info["missing_product"],
                info["not_sellable"], info["same_supplier"], info["n"]) == (1, 1, 1, 2, 1, 3)
        assert info["by_origin"] == {"dropi:cls": 1, "dropi:img": 1, "dropi:sem": 1}
        # la API excluye solo HUMAN: la etiqueta CLAUDE de (1, 10) no saca el par; y el tope
        raw, _, info = cq.csv_pairs(path, "dropi", 2, [], label_sources=("HUMAN",))
        assert [(p["pid_a"], p["pid_b"]) for p in raw] == [(1, 6), (2, 3)] and info["excluded_labeled"] == 0


@pytest.mark.django_db
def test_export_script_dropi_queue(csv_build):
    mod = _script("export_review_pairs")
    with tempfile.TemporaryDirectory() as d:
        out = Path(d)
        path = _write(out, "pid_a,pid_b,origin\n6,1,dropi:sem\n2,3,dropi:cls\n1,10,dropi:cls\n4,7,dropi:img\n")
        rc = mod.main(["--batch-id", "d1", "--out-dir", str(out), "--build", BUILD, "--queues", "dropi",
                       "--pairs-csv", str(path), "--no-images", "--per-queue", "1"])
        assert rc == 0
        recs = json.loads((out / "d1" / "pairs.json").read_text(encoding="utf-8"))
        # --per-queue no se aplica: todas las filas válidas, en el orden del CSV
        assert [(r["pair_id"], r["origin"], r["queue"]) for r in recs] == [
            ("1-6", "dropi:sem", "dropi"), ("2-3", "dropi:cls", "dropi"), ("4-7", "dropi:img", "dropi")]
        assert recs[0]["context"]["relation"] == "dropi" and recs[0]["a"]["title"] == "Producto 1"
        assert "p_same" not in json.dumps(recs)  # D-193
        manifest = (out / "d1" / "manifest.md").read_text(encoding="utf-8")
        assert "| dropi | 3 | 3 | csv | no |" in manifest and "## Cola `dropi` (pares de un CSV)" in manifest
        assert "| con etiqueta | 1 |" in manifest and "| **en el lote** | **3** |" in manifest
        # un segundo lote con el mismo CSV salta los pares del primero
        assert mod.main(["--batch-id", "d2", "--out-dir", str(out), "--build", BUILD, "--queues", "dropi",
                         "--pairs-csv", str(path), "--no-images"]) == 0
        assert json.loads((out / "d2" / "pairs.json").read_text(encoding="utf-8")) == []
        assert "| en otro lote | 3 |" in (out / "d2" / "manifest.md").read_text(encoding="utf-8")
        for bad in (["--queues", "dropi"],                                   # falta el CSV
                    ["--queues", "gray", "--pairs-csv", str(path)],         # CSV sin cola dropi
                    ["--queues", "dropi", "--pairs-csv", str(out / "no.csv")]):  # no existe
            with pytest.raises(SystemExit):
                mod.parse_args(["--batch-id", "x", *bad])
