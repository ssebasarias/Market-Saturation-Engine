"""DB tests for ``sg-v3`` (catálogo espejo, propuesta D-595): ``load_mirror_evidence`` and ``build_supplier_groups
--version sg-v3`` (dry-run: the table keeps one version at a time, D-431)."""

from __future__ import annotations

from io import StringIO

import pytest
from django.core.management import call_command

from saturation_engine.models import SupplierGroup
from saturation_engine.models.warehouse import Supplier
from saturation_engine.services import supplier_identity as si

pytestmark = pytest.mark.django_db

TWINS = [("NUTRICOST COLOSTRUM", 26000, 354), ("GAIN LIFE DIGESTIVE SUPPORT", 24000, 394),
         ("TOPLUX LIPOSOMAL VITAMIN C", 25000, 314), ("NATUREBELL L TRYPTOPHAN", 26000, 372)]
PERFUMES = [("Perfume 212 VIP EDT", 65000), ("Perfume Ajwad Lattafa EDP", 65000), ("Perfume Asad Lattafa EDP", 60000),
            ("Perfume Yara Lattafa EDP", 60000)]


def _product(pid, sid, title, price, stock=None, phash=None):
    from saturation_engine.models import ImageHash, Product, ProductImage

    raw = {"gallery": [{"urlS3": f"colombia/products/{pid}/1718472231foto{pid}.jpg", "main": True}]}
    if stock is not None:
        raw["warehouse_product"] = [{"id": pid, "stock": stock, "warehouse_id": sid}]
    Product.objects.create(product_id=pid, supplier_id=sid, title=title, sale_price=price, is_active=True,
                           listing_kind="PRODUCT", raw_data=raw)
    if phash is not None:
        img = ProductImage.objects.create(product_id=pid, url=f"colombia/products/{pid}/x.jpg", position=0,
                                          is_main=True)
        ImageHash.objects.create(image=img, product_id=pid, phash=f"{phash:016x}", phash_int=phash)


@pytest.fixture
def mirror_world():
    for sid, store, person in ((70, "VitalEcoms Prov", "KARLA"), (71, "Botania", "paola"),
                               (80, "Perfumeria Trebol", "Mateo"), (81, "Mundo Lociones", "Michael")):
        Supplier.objects.create(supplier_id=sid, store_name=store, name=person, store_phone=None, store_url=None,
                                cities=[])
    for i, (title, price, stock) in enumerate(TWINS):
        _product(700 + i, 70, title, price, stock, phash=i + 1)
        _product(710 + i, 71, title.title(), price, stock, phash=(0xFFFFF << 20) + i + 1)  # re-shot photos: no match
    _product(799, 71, "Otro suplemento", 30000, 120)
    for i, (title, price) in enumerate(PERFUMES):
        _product(800 + i, 80, title, price, 200)
        _product(810 + i, 81, title, price, 200)


def test_load_mirror_evidence(mirror_world):
    recs = si.load_listing_records()
    by_pid = {r.product_id: r for r in recs}
    assert by_pid[700].stock == 354 and by_pid[700].phashes == (1,) and by_pid[799].phashes == ()
    ev = si.load_mirror_evidence(si.GROUPINGS["sg-v3"])
    e = ev[(70, 71)]
    assert (e.n_mirror, e.n_stock_twin, e.n_same_photo, e.catalog_a, e.catalog_b) == (4, 4, 0, 4, 5)
    p = ev[(80, 81)]
    assert (p.n_mirror, p.n_stock_equal, p.n_stock_twin) == (4, 4, 0)  # stock 200 is a round default


def test_sg_v3_dry_run_reports_the_mirror_and_writes_nothing(mirror_world):
    out = StringIO()
    call_command("build_supplier_groups", "--version", "sg-v3", "--dry-run", "--compare-version", "sg-v2",
                 stdout=out)
    text = out.getvalue()
    assert SupplierGroup.objects.count() == 0
    assert "## 5c. Catálogo espejo (sg-v3)" in text and "Espejo alto sin apoyo" in text
    assert "`catalog_mirror`" in text and "1 parejas de cuentas pasan a ser el mismo proveedor" in text
    call_command("build_supplier_groups", "--version", "sg-v3", stdout=StringIO())
    rows = {r.supplier_id: r for r in SupplierGroup.objects.all()}
    assert rows[71].group_id == 70 and rows[71].reason == si.LINK_CATALOG_MIRROR
    assert rows[71].evidence["key"] == "4 espejo (100 %): stock 4"
    assert rows[81].group_id == 81  # perfumerías: catálogo idéntico sin apoyo (H-453)
