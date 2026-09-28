"""DB tests for ``build_supplier_groups`` (``supplier_groups``, sg-v1; D-220) and the identity lookups."""

from __future__ import annotations

from io import StringIO

import pytest
from django.core.management import call_command

from saturation_engine.models import SupplierGroup
from saturation_engine.models.warehouse import Supplier
from saturation_engine.services import supplier_identity as si

pytestmark = pytest.mark.django_db

SUPPLIERS = [
    # (id, store_name, person, phone, url, cities)
    (5076, "GRAVIFLY", "ANDREW", "3243085388", None, ["LA UNION"]),
    (167740, "GRAVIFLY", "Andrew", "+57 324 308 5388", None, ["LA UNION"]),
    (350805, "Alma Verde Naturals", "Sandra", None, None, ["VILLAVICENCIO"]),
    (355798, "Distribuidora Alma Verde Naturals", "Sandra", "3222512263", None, ["VILLAVICENCIO"]),
    (20, "Tienda X", "x", None, "https://www.tienda-x.com/", []),
    (21, "Otra", "y", None, "tienda-x.com", []),
    (30, "Novedades", "Juan", None, None, ["CALI"]),
    (31, "NOVEDADES", "JUAN", None, None, ["CALI"]),  # generic name + generic person: stays apart
    (40, "Solo", "Helmunt", "3001112299", "https://app.dropi.co/auth/register?afl=40", ["BOGOTA"]),
    (41, "Otro", "Maria", None, "https://app.dropi.co/auth/register?afl=41", ["BOGOTA"]),
]


@pytest.fixture
def suppliers():
    for sid, store, person, phone, url, cities in SUPPLIERS:
        Supplier.objects.create(supplier_id=sid, store_name=store, name=person, store_phone=phone, store_url=url,
                                cities=cities)
    return {s[0] for s in SUPPLIERS}


def _run(*args) -> str:
    out = StringIO()
    call_command("build_supplier_groups", *args, stdout=out)
    return out.getvalue()


def test_dry_run_writes_nothing_and_reports(suppliers):
    text = _run("--version", "sg-v1", "--dry-run")
    assert SupplierGroup.objects.count() == 0
    assert "dry-run" in text and "## 4. Distribución por `reason`" in text
    assert "3243085388" not in text and "···5388" in text  # phones masked in the report
    assert "`app.dropi.co` 2" in text


def test_build_writes_one_row_per_account_and_is_idempotent(suppliers, tmp_path):
    report = tmp_path / "r.md"
    _run("--version", "sg-v1", "--report-out", str(report))
    rows = {r.supplier_id: r for r in SupplierGroup.objects.all()}
    assert set(rows) == suppliers
    assert {s: rows[s].group_id for s in (5076, 167740)} == {5076: 5076, 167740: 5076}
    assert rows[167740].reason == "phone" and rows[167740].evidence["key"] == "3243085388"
    assert rows[355798].group_id == 350805 and rows[355798].reason == "name_city"
    assert rows[21].group_id == 20 and rows[21].reason == "url"
    assert rows[31].group_id == 31 and rows[31].reason == "self"
    assert rows[41].group_id == 41  # the affiliate register link identifies no store
    assert {r.version for r in rows.values()} == {"sg-v1"}
    assert "| 10 | 0 | 0 | 0 |" in report.read_text(encoding="utf-8")  # first run: 10 new rows

    stamp = {s: r.created_at for s, r in rows.items()}
    text = _run("--version", "sg-v1")
    assert "| 0 | 0 | 10 | 0 |" in text  # second run: new, changed, unchanged, removed
    again = {r.supplier_id: r for r in SupplierGroup.objects.all()}
    assert {s: (r.group_id, r.reason, r.evidence, r.created_at) for s, r in again.items()} == {
        s: (rows[s].group_id, rows[s].reason, rows[s].evidence, stamp[s]) for s in rows}

    # a new account that shares a phone joins its group; only its row and the changed ones are touched
    Supplier.objects.create(supplier_id=12, store_name="Gravi", name="Andrew", store_phone="3243085388")
    text = _run("--version", "sg-v1")
    rows3 = {r.supplier_id: r for r in SupplierGroup.objects.all()}
    assert rows3[5076].group_id == rows3[167740].group_id == rows3[12].group_id == 12
    assert "| 1 | 2 | 8 | 0 |" in text


def test_resolve_version_and_group_map(suppliers):
    assert si.resolve_version("auto") is None  # no rows yet: count accounts
    assert si.resolve_version("none") is None
    with pytest.raises(si.IdentityUnavailable):
        si.resolve_version("sg-v1")
    _run("--version", "sg-v1")
    assert si.resolve_version("auto") == "sg-v1" == si.resolve_version(None) == si.resolve_version("sg-v1")
    assert si.resolve_version("none") is None
    gm = si.load_group_map("sg-v1")
    assert gm == {5076: 5076, 167740: 5076, 350805: 350805, 355798: 350805, 20: 20, 21: 20}
    assert si.load_group_map(None) == {}
    assert si.identity_of(gm, 31) == 31 and si.identity_of(gm, 167740) == 5076 and si.identity_of(gm, None) is None
    info = si.snapshot_info("sg-v1")
    assert info["rows"] == 10 and info["accounts_grouped"] == 6 and info["identities"] == 7


# --------------------------------------------------------------------------- sg-v2 (D-430…D-433)
def _product(pid, sid, title, price, ts, fname, phash):
    from saturation_engine.models import ImageHash, Product, ProductImage

    Product.objects.create(product_id=pid, supplier_id=sid, title=title, sale_price=price, is_active=True,
                           listing_kind="PRODUCT",
                           raw_data={"gallery": [{"urlS3": f"colombia/products/{pid}/{ts}{fname}", "main": True}]})
    img = ProductImage.objects.create(product_id=pid, url=f"colombia/products/{pid}/{ts}{fname}", position=0,
                                      is_main=True)
    ImageHash.objects.create(image=img, product_id=pid, phash=phash, phash_int=0)


@pytest.fixture
def catalog(suppliers):
    # accounts 30 and 31 ("Novedades", generic: apart in sg-v1) upload three products at once with the same photos
    for i, (title, price) in enumerate((("Reloj X8", 49900), ("Candado moto", 27900), ("Adaptador HDMI", 14490))):
        ts = 1718472231 + 600 * i
        _product(100 + i, 30, title, price, ts, f"foto{i} a.jpg", f"{i:016x}")
        _product(200 + i, 31, title, price, ts + 20, f"foto{i} a.jpg", f"{i:016x}")
    # accounts 40 and 41 share one factory photo uploaded months apart: not the same business
    _product(300, 40, "Zapatero 10 niveles", 30000, 1700000000, "zapatero.jpg", "ffff000000000000")
    _product(301, 41, "Zapatero 30 pares", 22500, 1718000000, "zapatero.jpg", "ffff000000000000")


def test_load_catalog_evidence(catalog):
    ev = si.load_catalog_evidence(si.GROUPINGS["sg-v2"])
    assert ev[(30, 31)].n_co_upload == 3 and ev[(30, 31)].n_same_listing == 3
    assert ev[(30, 31)].median_co_dts == 20
    assert ev[(40, 41)].n_shared_photo == 1 and ev[(40, 41)].n_co_upload == 0


def test_sg_v2_does_not_replace_another_version_by_accident(catalog):
    from django.core.management.base import CommandError

    _run("--version", "sg-v1")
    assert set(SupplierGroup.objects.values_list("version", flat=True)) == {"sg-v1"}
    with pytest.raises(CommandError, match="replace-version"):
        _run("--version", "sg-v2")
    text = _run("--version", "sg-v2", "--dry-run", "--compare-version", "sg-v1")
    assert set(SupplierGroup.objects.values_list("version", flat=True)) == {"sg-v1"}  # dry-run: untouched
    assert "## 5b. Evidencia de catálogo (sg-v2)" in text and "## 6b. Frente a `sg-v1`" in text
    assert "`co_upload`" in text and "1 parejas de cuentas pasan a ser el mismo proveedor" in text
    _run("--version", "sg-v2", "--replace-version")
    rows = {r.supplier_id: r for r in SupplierGroup.objects.all()}
    assert {r.version for r in rows.values()} == {"sg-v2"}
    assert rows[31].group_id == 30 and rows[31].reason == "co_upload"
    assert rows[41].group_id == 41  # one factory photo is not enough
    assert rows[167740].group_id == 5076  # the sg-v1 rules still apply
    assert si.resolve_version("sg-v2") == "sg-v2" and si.load_group_map("sg-v2")[31] == 30
