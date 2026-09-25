#!/usr/bin/env python
"""Markdown data-quality report of the products dataset (mse_dev).

    py scripts/dataset_report.py --out docs/evidencia/2026-09-24-dataset-report.md

Every number in the output is computed by this script from the database (and,
for the "before normalization" physical breakdown, by running
services/physical_normalizer.py over the raw columns). Nothing is hand-typed.

Run `py manage.py normalize_products` first: the "after" sections read the
hygiene columns (title_core, listing_kind, weight_kg_norm, volume_cm3_norm…).
"""

from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

import django  # noqa: E402

django.setup()

from django.conf import settings  # noqa: E402
from django.db import connection  # noqa: E402

from saturation_engine.services.physical_normalizer import (  # noqa: E402
    GRAMS_THRESHOLD,
    MAX_DIM_CM,
    MAX_WEIGHT_KG,
    normalize_physical,
)
from saturation_engine.services.saturation_metrics import (  # noqa: E402
    COMPETITION_TIER_CUTPOINTS,
    competition_tier,
)
from saturation_engine.services.text_normalizer import SUPPLIER_PREFIXES  # noqa: E402

HTML_TAG_RE = r"<[a-zA-Z/][^>]*>"
QUANTILES = [0.25, 0.5, 0.75, 0.9, 0.95, 0.99]


# ───────────────────────────── helpers ─────────────────────────────


def q(sql: str, params=None) -> list[tuple]:
    with connection.cursor() as cur:
        cur.execute(sql, params or [])
        return cur.fetchall()


def q1(sql: str, params=None):
    rows = q(sql, params)
    return rows[0][0] if rows else None


def jlen(expr: str) -> str:
    """SQL: array length of a jsonb value, 0 when it is not an array (no short-circuit in PG)."""
    return f"(CASE WHEN jsonb_typeof({expr}) = 'array' THEN jsonb_array_length({expr}) ELSE 0 END)"


def fmt_int(n) -> str:
    return "—" if n is None else f"{int(n):,}"


def fmt_num(x, places: int = 2) -> str:
    if x is None:
        return "—"
    x = float(x)
    if x.is_integer():
        return f"{int(x):,}"
    return f"{x:,.{places}f}"


def pct(n, d, places: int = 1) -> str:
    if not d:
        return "—"
    return f"{100.0 * float(n) / float(d):.{places}f} %"


def md_escape(s) -> str:
    s = "" if s is None else str(s)
    return s.replace("|", "\\|").replace("\n", " ").replace("\r", " ")


def table(headers: list[str], rows: list[list]) -> str:
    out = ["| " + " | ".join(headers) + " |", "|" + "|".join("---" for _ in headers) + "|"]
    for r in rows:
        out.append("| " + " | ".join(md_escape(c) for c in r) + " |")
    return "\n".join(out)


def quantiles(expr: str, from_where: str, params=None, qs=QUANTILES) -> list:
    arr = ", ".join(str(x) for x in qs)
    row = q(
        f"SELECT percentile_cont(ARRAY[{arr}]) WITHIN GROUP (ORDER BY {expr}), "
        f"min({expr}), max({expr}), avg({expr}), count({expr}) {from_where}",
        params,
    )[0]
    return list(row)


def quantile_table(label: str, expr: str, from_where: str, params=None, places: int = 2) -> str:
    qv, mn, mx, avg, n = quantiles(expr, from_where, params)
    headers = ["métrica", "n", "min"] + [f"p{int(x * 100)}" for x in QUANTILES] + ["max", "media"]
    cells = [label, fmt_int(n), fmt_num(mn, places)]
    cells += [fmt_num(v, places) for v in (qv or [None] * len(QUANTILES))]
    cells += [fmt_num(mx, places), fmt_num(avg, places)]
    return table(headers, [cells])


def git_sha() -> str:
    try:
        return subprocess.check_output(
            ["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, text=True, stderr=subprocess.DEVNULL
        ).strip()
    except Exception:
        return "?"


# ───────────────────────────── sections ─────────────────────────────


def section_header() -> str:
    db = settings.DATABASES["default"]
    versions = q("SELECT coalesce(hygiene_version, 'NULL'), count(*) FROM products GROUP BY 1 ORDER BY 1")
    return "\n".join(
        [
            "# Reporte del dataset — calidad de datos e higiene",
            "",
            f"- Generado: {datetime.now().strftime('%Y-%m-%d %H:%M')} (hora local) por "
            "`py scripts/dataset_report.py`",
            f"- Base de datos: `{db['NAME']}` en `{db['HOST']}:{db['PORT']}` · commit `{git_sha()}`",
            "- `hygiene_version` en `products`: "
            + ", ".join(f"`{v}` = {fmt_int(n)}" for v, n in versions),
            "- Todas las cifras de este documento las calcula el script (SQL sobre la BD y "
            "`services/physical_normalizer.py`); ninguna está escrita a mano.",
            "",
        ]
    )


def section_volume(ctx: dict) -> str:
    total = q1("SELECT count(*) FROM products")
    active = q1("SELECT count(*) FROM products WHERE is_active")
    no_sup = q1("SELECT count(*) FROM products WHERE supplier_id IS NULL")
    suppliers = q1("SELECT count(*) FROM suppliers")
    sup_with = q1("SELECT count(DISTINCT supplier_id) FROM products")
    sup_active_prod = q1(
        "SELECT count(DISTINCT supplier_id) FROM products WHERE is_active AND listing_kind = 'PRODUCT'"
    )
    ctx["total"] = total
    rows = [
        ["Productos (listings) en `products`", fmt_int(total), ""],
        ["Activos (`is_active`)", fmt_int(active), pct(active, total)],
        ["Inactivos", fmt_int(total - active), pct(total - active, total)],
        ["Sin `supplier_id`", fmt_int(no_sup), pct(no_sup, total)],
        ["Proveedores en `suppliers`", fmt_int(suppliers), ""],
        ["Proveedores con ≥ 1 listing", fmt_int(sup_with), pct(sup_with, suppliers)],
        ["Proveedores con ≥ 1 listing activo de tipo PRODUCT", fmt_int(sup_active_prod), pct(sup_active_prod, suppliers)],
    ]
    return "## 1. Volumen\n\n" + table(["concepto", "valor", "%"], rows) + "\n"


def section_per_supplier(ctx: dict) -> str:
    total = ctx["total"]
    sub = "FROM (SELECT supplier_id, count(*) AS n FROM products WHERE supplier_id IS NOT NULL GROUP BY 1) s"
    out = ["## 2. Listings por proveedor", ""]
    out.append(quantile_table("listings por proveedor", "n", sub, places=1))
    out.append("")
    buckets = q(
        f"""SELECT CASE WHEN n = 1 THEN '1' WHEN n <= 5 THEN '2–5' WHEN n <= 10 THEN '6–10'
                   WHEN n <= 50 THEN '11–50' WHEN n <= 100 THEN '51–100' WHEN n <= 500 THEN '101–500'
                   ELSE '> 500' END AS b, count(*), sum(n), min(n)
            {sub} GROUP BY 1 ORDER BY min(n)"""
    )
    out.append(
        table(
            ["listings del proveedor", "proveedores", "listings que suman", "% de listings"],
            [[b, fmt_int(c), fmt_int(s), pct(s, total)] for b, c, s, _ in buckets],
        )
    )
    out.append("")
    top = q(
        """SELECT p.supplier_id, s.store_name, count(*) AS n,
                  count(*) FILTER (WHERE p.listing_kind <> 'PRODUCT') AS non_product
           FROM products p LEFT JOIN suppliers s ON s.supplier_id = p.supplier_id
           WHERE p.supplier_id IS NOT NULL
           GROUP BY 1, 2 ORDER BY n DESC, 1 LIMIT 20"""
    )
    top_sum = sum(r[2] for r in top)
    out.append(f"**Top 20 proveedores por número de listings** (suman {fmt_int(top_sum)} = {pct(top_sum, total)} del total):")
    out.append("")
    out.append(
        table(
            ["#", "supplier_id", "store_name", "listings", "% del total", "no-PRODUCT"],
            [[i + 1, sid, name or "", fmt_int(n), pct(n, total), fmt_int(np_)] for i, (sid, name, n, np_) in enumerate(top)],
        )
    )
    out.append("")
    shared = q(
        """SELECT lower(btrim(s.store_name)) AS name, count(DISTINCT s.supplier_id) AS ns,
                  array_agg(DISTINCT s.supplier_id ORDER BY s.supplier_id) AS ids,
                  (SELECT count(*) FROM products p WHERE p.supplier_id = ANY(array_agg(s.supplier_id))) AS nl
           FROM suppliers s
           WHERE s.store_name IS NOT NULL
             AND lower(btrim(s.store_name)) NOT IN ('', 'null', 'none', 'n/a')
           GROUP BY 1 HAVING count(DISTINCT s.supplier_id) >= 2
           ORDER BY ns DESC, nl DESC, name"""
    )
    no_name = q1(
        "SELECT count(*) FROM suppliers WHERE store_name IS NULL "
        "OR lower(btrim(store_name)) IN ('', 'null', 'none', 'n/a')"
    )
    ctx["shared_store_names"] = len(shared)
    ctx["shared_store_suppliers"] = sum(r[1] for r in shared)
    out.append(
        f"**`store_name` compartido por varios `supplier_id`** (posibles cuentas del mismo negocio, que "
        f"inflarían el conteo de proveedores distintos): {fmt_int(len(shared))} nombres, "
        f"{fmt_int(ctx['shared_store_suppliers'])} supplier_id. Proveedores sin `store_name` (NULL, vacío o el texto 'null'): {fmt_int(no_name)}. "
        "Primeros 10:"
    )
    out.append("")
    out.append(
        table(
            ["store_name (normalizado)", "supplier_id distintos", "supplier_id", "listings"],
            [[name, fmt_int(ns), ", ".join(str(i) for i in ids), fmt_int(nl)] for name, ns, ids, nl in shared[:10]],
        )
    )
    return "\n".join(out) + "\n"


def section_images_embeddings(ctx: dict) -> str:
    total = ctx["total"]
    s3 = q1("SELECT count(*) FROM products WHERE url_image_s3 IS NOT NULL AND btrim(url_image_s3) <> ''")
    img_rows = q1("SELECT count(*) FROM product_images")
    with_img = q1("SELECT count(DISTINCT product_id) FROM product_images")
    with_main = q1("SELECT count(DISTINCT product_id) FROM product_images WHERE is_main")
    buckets = q(
        """SELECT CASE WHEN coalesce(n, 0) = 0 THEN '0' WHEN n = 1 THEN '1' WHEN n <= 3 THEN '2–3'
                  WHEN n <= 6 THEN '4–6' WHEN n <= 10 THEN '7–10' ELSE '> 10' END b,
                  count(*), min(coalesce(n, 0))
           FROM products p LEFT JOIN (SELECT product_id, count(*) n FROM product_images GROUP BY 1) i
                ON i.product_id = p.product_id
           GROUP BY 1 ORDER BY 3"""
    )
    vis = q1("SELECT count(*) FROM product_embeddings WHERE embedding_visual IS NOT NULL")
    vis_models = q("SELECT coalesce(model_version, 'NULL'), count(*) FROM product_embeddings GROUP BY 1 ORDER BY 2 DESC")
    img_emb = q1("SELECT count(*) FROM image_embeddings WHERE embedding_visual IS NOT NULL")
    img_emb_prod = q1("SELECT count(DISTINCT product_id) FROM image_embeddings WHERE embedding_visual IS NOT NULL")
    txt = q1("SELECT count(*) FROM product_text_embeddings")
    txt_models = q("SELECT model_version, count(*) FROM product_text_embeddings GROUP BY 1 ORDER BY 2 DESC")
    txt_html = q1(f"SELECT count(*) FROM product_text_embeddings WHERE text_source ~ %s", [HTML_TAG_RE])
    txt_ent = q1(r"SELECT count(*) FROM product_text_embeddings WHERE text_source ~ '&[a-zA-Z]+;|&#[0-9]+;'")
    ctx["txt_html"], ctx["txt"] = txt_html, txt
    rows = [
        ["`url_image_s3` no vacío", fmt_int(s3), pct(s3, total)],
        ["Filas en `product_images`", fmt_int(img_rows), ""],
        ["Productos con ≥ 1 fila en `product_images`", fmt_int(with_img), pct(with_img, total)],
        ["Productos con imagen `is_main`", fmt_int(with_main), pct(with_main, total)],
        ["Embedding visual de producto (`product_embeddings`, no nulo)", fmt_int(vis), pct(vis, total)],
        ["Embeddings visuales por imagen (`image_embeddings`)", fmt_int(img_emb), ""],
        ["Productos con ≥ 1 embedding por imagen", fmt_int(img_emb_prod), pct(img_emb_prod, total)],
        ["Embedding de texto (`product_text_embeddings`)", fmt_int(txt), pct(txt, total)],
        ["… cuyo `text_source` contiene etiquetas HTML", fmt_int(txt_html), pct(txt_html, txt)],
        ["… cuyo `text_source` contiene entidades HTML", fmt_int(txt_ent), pct(txt_ent, txt)],
    ]
    out = ["## 3. Imágenes y embeddings", "", table(["concepto", "valor", "% (sobre productos o filas)"], rows), ""]
    out.append("Imágenes por producto (`product_images`):")
    out.append("")
    out.append(table(["imágenes", "productos", "%"], [[b, fmt_int(c), pct(c, total)] for b, c, _ in buckets]))
    out.append("")
    out.append("Versiones de modelo: visual " + ", ".join(f"`{m}` = {fmt_int(n)}" for m, n in vis_models)
               + " · texto " + ", ".join(f"`{m}` = {fmt_int(n)}" for m, n in txt_models) + ".")
    return "\n".join(out) + "\n"


def section_descriptions(ctx: dict) -> str:
    total = ctx["total"]
    empty = q1("SELECT count(*) FROM products WHERE description IS NULL OR btrim(description) = ''")
    nonempty = total - empty
    html_ = q1("SELECT count(*) FROM products WHERE description ~ %s", [HTML_TAG_RE])
    ent = q1(r"SELECT count(*) FROM products WHERE description ~ '&[a-zA-Z]+;|&#[0-9]+;'")
    scr = q1("SELECT count(*) FROM products WHERE description ~* '<(script|style)'")
    clean_nonnull = q1("SELECT count(*) FROM products WHERE description_clean IS NOT NULL")
    became_empty = q1(
        "SELECT count(*) FROM products WHERE description IS NOT NULL AND btrim(description) <> '' "
        "AND description_clean IS NULL"
    )
    avg_raw, avg_clean = q(
        "SELECT avg(length(description)), avg(length(description_clean)) FROM products "
        "WHERE description_clean IS NOT NULL"
    )[0]
    rows = [
        ["Descripción vacía o NULL", fmt_int(empty), pct(empty, total)],
        ["Descripción con etiquetas HTML", fmt_int(html_), pct(html_, total)],
        ["… % de las descripciones no vacías", fmt_int(html_), pct(html_, nonempty)],
        ["Descripción con entidades HTML (`&nbsp;`, `&#241;`…)", fmt_int(ent), pct(ent, total)],
        ["Descripción con `<script>`/`<style>`", fmt_int(scr), pct(scr, total)],
        ["`description_clean` no nulo (tras `strip_html`)", fmt_int(clean_nonnull), pct(clean_nonnull, total)],
        ["Descripción no vacía que queda vacía tras limpiar (solo marcado)", fmt_int(became_empty), pct(became_empty, nonempty)],
        ["Longitud media cruda → limpia (caracteres)", f"{fmt_num(avg_raw, 0)} → {fmt_num(avg_clean, 0)}", ""],
    ]
    return "## 4. Descripciones (HTML)\n\n" + table(["concepto", "valor", "%"], rows) + "\n"


def section_physical(ctx: dict) -> str:
    total = ctx["total"]
    raw = q("SELECT weight, length, width, height FROM products")
    w_reason: Counter = Counter()
    d_reason: Counter = Counter()
    unit: Counter = Counter()
    w_null = d_null = 0
    for w, l_, wi, h in raw:
        n = normalize_physical(w, l_, wi, h)
        if w is None:
            w_reason["NULL en origen"] += 1
        else:
            w_reason[n.weight_reason or f"válido ({n.weight_unit})"] += 1
        if l_ is None and wi is None and h is None:
            d_reason["NULL en origen"] += 1
        else:
            d_reason[n.dims_reason or "válido"] += 1
        unit[n.weight_unit] += 1
        w_null += n.weight_kg is None
        d_null += n.volume_cm3 is None

    out = ["## 5. Datos físicos: placeholders antes y nulos después", ""]
    out.append("### 5.1 Antes de normalizar (valores crudos)")
    out.append("")
    headline = q(
        """SELECT count(*) FILTER (WHERE weight = 1), count(*) FILTER (WHERE weight IS NULL),
                  count(*) FILTER (WHERE weight <= 0),
                  count(*) FILTER (WHERE weight > %s), count(*) FILTER (WHERE weight > 1 AND weight <= %s),
                  count(*) FILTER (WHERE length = 0 AND width = 0 AND height = 0),
                  count(*) FILTER (WHERE length = 1 AND width = 1 AND height = 1),
                  count(*) FILTER (WHERE length = 10 AND width = 10 AND height = 10),
                  count(*) FILTER (WHERE weight = length AND length = width AND width = height),
                  count(*) FILTER (WHERE length = width AND width = height AND length NOT IN (0, 1, 10)
                                   AND NOT (weight = length))
           FROM products""",
        [GRAMS_THRESHOLD, GRAMS_THRESHOLD],
    )[0]
    w1, wnull, wle0, wg, wamb, d0, d1, d10, four, other_cube = headline
    ctx.update(w1=w1, d0=d0, d1=d1, d10=d10, four=four, wg=wg, wamb=wamb, other_cube=other_cube)
    out.append(
        table(
            ["patrón crudo", "listings", "% del total"],
            [
                ["`weight` = 1.00", fmt_int(w1), pct(w1, total)],
                ["`weight` NULL", fmt_int(wnull), pct(wnull, total)],
                ["`weight` ≤ 0", fmt_int(wle0), pct(wle0, total)],
                [f"`weight` > {GRAMS_THRESHOLD} (interpretado como gramos)", fmt_int(wg), pct(wg, total)],
                [f"`weight` en (1, {GRAMS_THRESHOLD}] (ambiguo, se deja en kg)", fmt_int(wamb), pct(wamb, total)],
                ["dimensiones 0 × 0 × 0", fmt_int(d0), pct(d0, total)],
                ["dimensiones 1 × 1 × 1", fmt_int(d1), pct(d1, total)],
                ["dimensiones 10 × 10 × 10", fmt_int(d10), pct(d10, total)],
                ["mismo número en peso, largo, ancho y alto", fmt_int(four), pct(four, total)],
                ["otros cubos uniformes (15³, 20³, …) — NO se anulan", fmt_int(other_cube), pct(other_cube, total)],
            ],
        )
    )
    out.append("")
    top_w = q("SELECT weight, count(*) FROM products WHERE weight IS NOT NULL GROUP BY 1 ORDER BY 2 DESC, 1 LIMIT 12")
    out.append("Valores de `weight` más frecuentes (interpretación de la regla):")
    out.append("")
    rows = []
    for w, n in top_w:
        norm = normalize_physical(w, 20, 10, 5)
        interp = (
            f"placeholder ({norm.weight_reason})" if norm.weight_is_placeholder
            else "implausible" if norm.weight_is_implausible
            else f"{fmt_num(norm.weight_kg, 3)} kg (unidad {norm.weight_unit})"
        )
        rows.append([fmt_num(w), fmt_int(n), pct(n, total), interp])
    out.append(table(["weight crudo", "listings", "%", "interpretación"], rows))
    out.append("")
    out.append("Clasificación de cada listing por las reglas de `normalize_physical` (peso):")
    out.append("")
    out.append(table(["regla (peso)", "listings", "%"], [[k, fmt_int(v), pct(v, total)] for k, v in w_reason.most_common()]))
    out.append("")
    out.append("Clasificación por las reglas de `normalize_physical` (dimensiones):")
    out.append("")
    out.append(table(["regla (dimensiones)", "listings", "%"], [[k, fmt_int(v), pct(v, total)] for k, v in d_reason.most_common()]))
    out.append("")

    out.append("### 5.2 Después de normalizar (columnas `weight_kg_norm`, `volume_cm3_norm`)")
    out.append("")
    wn_null = q1("SELECT count(*) FROM products WHERE weight_kg_norm IS NULL")
    vn_null = q1("SELECT count(*) FROM products WHERE volume_cm3_norm IS NULL")
    raw_w_null = q1("SELECT count(*) FROM products WHERE weight IS NULL")
    raw_d_null = q1("SELECT count(*) FROM products WHERE length IS NULL AND width IS NULL AND height IS NULL")
    ctx.update(wn_null=wn_null, vn_null=vn_null)
    out.append(
        table(
            ["columna", "NULL crudo", "NULL tras normalizar", "% NULL tras normalizar", "valores útiles", "recalculado por el script"],
            [
                ["peso", fmt_int(raw_w_null), fmt_int(wn_null), pct(wn_null, total), fmt_int(total - wn_null), fmt_int(w_null)],
                ["volumen", fmt_int(raw_d_null), fmt_int(vn_null), pct(vn_null, total), fmt_int(total - vn_null), fmt_int(d_null)],
            ],
        )
    )
    out.append("")
    out.append(quantile_table("weight_kg_norm (kg)", "weight_kg_norm", "FROM products WHERE weight_kg_norm IS NOT NULL", places=3))
    out.append("")
    out.append(quantile_table("volume_cm3_norm (cm³)", "volume_cm3_norm", "FROM products WHERE volume_cm3_norm IS NOT NULL", places=0))
    out.append("")
    out.append(
        f"Umbrales usados: gramos si peso > {GRAMS_THRESHOLD}; implausible si > {MAX_WEIGHT_KG} kg "
        f"o algún lado > {MAX_DIM_CM} cm. Unidad asignada: "
        + ", ".join(f"`{k or 'ninguna'}` = {fmt_int(v)}" for k, v in unit.most_common())
        + "."
    )
    return "\n".join(out) + "\n"


def section_listing_kind(ctx: dict, n_examples: int) -> str:
    total = ctx["total"]
    kinds = q(
        """SELECT listing_kind, count(*), count(DISTINCT supplier_id),
                  count(*) FILTER (WHERE sale_price <= 100)
           FROM products GROUP BY 1 ORDER BY 2 DESC"""
    )
    ctx["kinds"] = {k: (n, s) for k, n, s, _ in kinds}
    out = ["## 6. Tipo de listing (`listing_kind`)", ""]
    out.append(
        table(
            ["listing_kind", "listings", "%", "proveedores distintos", "con sale_price ≤ 100"],
            [[k, fmt_int(n), pct(n, total), fmt_int(s), fmt_int(lp)] for k, n, s, lp in kinds],
        )
    )
    out.append("")
    for k, *_ in kinds:
        if k == "PRODUCT":
            continue
        ex = q(
            """SELECT product_id, supplier_id, title, sale_price, listing_kind_reason
               FROM products WHERE listing_kind = %s ORDER BY md5(product_id::text) LIMIT %s""",
            [k, n_examples],
        )
        out.append(f"**{k}** — {len(ex)} ejemplos:")
        out.append("")
        out.append(
            table(
                ["product_id", "supplier_id", "título", "sale_price", "razón"],
                [[pid, sid, t, fmt_num(p), r] for pid, sid, t, p, r in ex],
            )
        )
        out.append("")
    return "\n".join(out)


def section_duplicates(ctx: dict, top_n: int) -> str:
    base = "FROM products WHERE is_active AND listing_kind = 'PRODUCT' AND title_core IS NOT NULL AND supplier_id IS NOT NULL"
    n_listings = q1(f"SELECT count(*) {base}")
    n_cores = q1(f"SELECT count(DISTINCT title_core) {base}")
    n_pairs = q1(f"SELECT count(*) FROM (SELECT DISTINCT title_core, supplier_id {base}) x")
    groups = q(
        f"""SELECT title_core, count(DISTINCT supplier_id) AS ns, count(*) AS nl
            {base} GROUP BY title_core"""
    )
    multi = [(c, ns, nl) for c, ns, nl in groups if ns >= 2]
    multi_listings = sum(nl for _, _, nl in multi)
    multi_suppliers = q1(
        f"""SELECT count(DISTINCT supplier_id) {base} AND title_core IN (
                SELECT title_core {base} GROUP BY title_core HAVING count(DISTINCT supplier_id) >= 2)"""
    )
    raw_groups = q1(
        f"""SELECT count(*) FROM (SELECT lower(btrim(title)) t {base}
             GROUP BY 1 HAVING count(DISTINCT supplier_id) >= 2) x"""
    )
    raw_multi_listings = q1(
        f"""SELECT coalesce(sum(n), 0) FROM (SELECT lower(btrim(title)) t, count(*) n {base}
             GROUP BY 1 HAVING count(DISTINCT supplier_id) >= 2) x"""
    )
    same_supplier_extra = n_listings - n_pairs
    ctx.update(dup_groups=len(multi), dup_listings=multi_listings, raw_groups=raw_groups, dup_suppliers=multi_suppliers,
               n_listings_active_product=n_listings, same_supplier_extra=same_supplier_extra, n_cores=n_cores)

    out = ["## 7. Duplicados exactos de `title_core` entre proveedores distintos", ""]
    out.append(
        "Universo: listings activos, `listing_kind = PRODUCT`, con proveedor. Identidad = igualdad exacta "
        "de `title_core`. Es una **primera estimación conservadora** (cota inferior) de la duplicación "
        "entre proveedores: no detecta duplicados con títulos distintos (eso requiere imagen/embeddings)."
    )
    out.append("")
    out.append(
        table(
            ["concepto", "valor"],
            [
                ["Listings en el universo", fmt_int(n_listings)],
                ["`title_core` distintos", fmt_int(n_cores)],
                ["Pares distintos (`title_core`, proveedor)", fmt_int(n_pairs)],
                ["Listings extra del mismo proveedor con el mismo `title_core` (variantes/re-publicaciones)", fmt_int(same_supplier_extra)],
                ["Grupos `title_core` con ≥ 2 proveedores distintos", fmt_int(len(multi))],
                ["Listings dentro de esos grupos", f"{fmt_int(multi_listings)} ({pct(multi_listings, n_listings)})"],
                ["Proveedores que aparecen en esos grupos", fmt_int(multi_suppliers)],
                ["Comparación: grupos con título crudo idéntico (`lower(trim(title))`) y ≥ 2 proveedores", fmt_int(raw_groups)],
                ["Comparación: listings en grupos de título crudo idéntico", fmt_int(raw_multi_listings)],
            ],
        )
    )
    out.append("")
    dist = Counter()
    for _, ns, _ in multi:
        dist["2" if ns == 2 else "3" if ns == 3 else "4–5" if ns <= 5 else "6–10" if ns <= 10 else "> 10"] += 1
    order = ["2", "3", "4–5", "6–10", "> 10"]
    out.append("Distribución de proveedores distintos por grupo duplicado:")
    out.append("")
    out.append(table(["proveedores en el grupo", "grupos", "% de grupos"], [[b, fmt_int(dist[b]), pct(dist[b], len(multi))] for b in order]))
    out.append("")
    tiers = Counter(competition_tier(ns) for _, ns, _ in groups)
    tier_order = list(COMPETITION_TIER_CUTPOINTS) + ["SATURATED"]
    out.append(
        "Si cada `title_core` fuese un producto, su tier de competencia (`competition_tier`, cortes "
        + ", ".join(f"{k} ≤ {v}" for k, v in COMPETITION_TIER_CUTPOINTS.items())
        + ", SATURATED > " + str(max(COMPETITION_TIER_CUTPOINTS.values())) + ") sería:"
    )
    out.append("")
    out.append(table(["tier", "title_core", "%"], [[t, fmt_int(tiers[t]), pct(tiers[t], len(groups))] for t in tier_order]))
    out.append("")
    top = sorted(multi, key=lambda r: (-r[1], -r[2], r[0]))[:top_n]
    rows = []
    for core, ns, nl in top:
        titles = q(
            f"""SELECT title, count(*) FROM products WHERE is_active AND listing_kind = 'PRODUCT'
                AND title_core = %s GROUP BY 1 ORDER BY 2 DESC, 1 LIMIT 3""",
            [core],
        )
        rows.append([core, ns, nl, competition_tier(ns), " · ".join(t for t, _ in titles)])
    out.append(f"Top {len(top)} grupos por número de proveedores distintos:")
    out.append("")
    out.append(table(["title_core", "proveedores", "listings", "tier", "títulos crudos (hasta 3)"], rows))
    return "\n".join(out) + "\n"


def section_prices(ctx: dict) -> str:
    total = ctx["total"]
    out = ["## 8. Precios (`sale_price`, COP)", ""]
    out.append(quantile_table("sale_price (todos)", "sale_price", "FROM products WHERE sale_price IS NOT NULL", places=0))
    out.append("")
    out.append(quantile_table("sale_price (PRODUCT)", "sale_price", "FROM products WHERE sale_price IS NOT NULL AND listing_kind = 'PRODUCT'", places=0))
    out.append("")
    out.append(quantile_table("suggested_price (PRODUCT)", "suggested_price", "FROM products WHERE suggested_price IS NOT NULL AND listing_kind = 'PRODUCT'", places=0))
    out.append("")
    buckets = q(
        """SELECT CASE WHEN sale_price IS NULL THEN 'NULL' WHEN sale_price <= 100 THEN '≤ 100'
                  WHEN sale_price <= 10000 THEN '101–10k' WHEN sale_price <= 50000 THEN '10k–50k'
                  WHEN sale_price <= 100000 THEN '50k–100k' WHEN sale_price <= 500000 THEN '100k–500k'
                  ELSE '> 500k' END b, count(*), min(coalesce(sale_price, -1))
           FROM products GROUP BY 1 ORDER BY 3"""
    )
    out.append(table(["rango sale_price", "listings", "%"], [[b, fmt_int(n), pct(n, total)] for b, n, _ in buckets]))
    out.append("")
    margin = q1(
        """SELECT count(*) FROM products WHERE listing_kind = 'PRODUCT' AND sale_price > 0
           AND suggested_price IS NOT NULL AND suggested_price < sale_price"""
    )
    out.append(f"Listings PRODUCT con `suggested_price < sale_price` (margen negativo): {fmt_int(margin)}.")
    return "\n".join(out) + "\n"


def section_variants(ctx: dict) -> str:
    total = ctx["total"]
    types = q("SELECT coalesce(product_type, 'NULL'), count(*) FROM products GROUP BY 1 ORDER BY 2 DESC")
    raw_combo_expr = "raw_data->'combo_combinations'"
    raw_var_expr = "raw_data->'variations'"
    var_nonempty = q1(f"SELECT count(*) FROM products WHERE {jlen('variations')} > 0")
    combo_nonempty = q1(f"SELECT count(*) FROM products WHERE {jlen('combo_combinations')} > 0")
    raw_combo = q1(f"SELECT count(*) FROM products WHERE {jlen(raw_combo_expr)} > 0")
    raw_var = q1(f"SELECT count(*) FROM products WHERE {jlen(raw_var_expr)} > 0")
    raw_var_only = q1(
        f"SELECT count(*) FROM products WHERE {jlen(raw_var_expr)} > 0 AND {jlen('variations')} = 0"
    )
    sig = q(
        """SELECT count(*) FILTER (WHERE (title_signals->>'is_combo')::boolean),
                  count(*) FILTER (WHERE title_signals->>'quantity' IS NOT NULL),
                  count(*) FILTER (WHERE jsonb_array_length(title_signals->'size_tokens') > 0),
                  count(*) FILTER (WHERE jsonb_array_length(title_signals->'color_tokens') > 0),
                  count(*) FILTER (WHERE jsonb_array_length(title_signals->'variant_tokens') > 0)
           FROM products WHERE title_signals IS NOT NULL"""
    )[0]
    ctx.update(sig=sig, var_nonempty=var_nonempty)
    rows = [[f"`product_type` = {t}", fmt_int(n), pct(n, total)] for t, n in types]
    rows += [
        ["`variations` no vacío (columna)", fmt_int(var_nonempty), pct(var_nonempty, total)],
        ["`raw_data.variations` no vacío", fmt_int(raw_var), pct(raw_var, total)],
        ["… pero la columna `variations` vacía (variantes perdidas al cargar)", fmt_int(raw_var_only), pct(raw_var_only, total)],
        ["`combo_combinations` no vacío (columna)", fmt_int(combo_nonempty), pct(combo_nonempty, total)],
        ["`raw_data.combo_combinations` no vacío", fmt_int(raw_combo), pct(raw_combo, total)],
        ["Título indica combo/kit/set/pack o «+» (`is_combo`)", fmt_int(sig[0]), pct(sig[0], total)],
        ["Título con cantidad (`quantity`)", fmt_int(sig[1]), pct(sig[1], total)],
        ["Título con talla/medida (`size_tokens`)", fmt_int(sig[2]), pct(sig[2], total)],
        ["Título con color (`color_tokens`)", fmt_int(sig[3]), pct(sig[3], total)],
        ["Título con alguna variante (`variant_tokens`)", fmt_int(sig[4]), pct(sig[4], total)],
    ]
    out = ["## 9. Variaciones y combos", "", table(["concepto", "listings", "%"], rows), ""]
    colors = q(
        """SELECT c, count(*) FROM products, jsonb_array_elements_text(title_signals->'color_tokens') c
           GROUP BY 1 ORDER BY 2 DESC, 1 LIMIT 15"""
    )
    sizes = q(
        """SELECT s, count(*) FROM products, jsonb_array_elements_text(title_signals->'size_tokens') s
           GROUP BY 1 ORDER BY 2 DESC, 1 LIMIT 15"""
    )
    qty = q(
        """SELECT (title_signals->>'quantity')::int, count(*) FROM products
           WHERE title_signals->>'quantity' IS NOT NULL GROUP BY 1 ORDER BY 2 DESC, 1 LIMIT 10"""
    )
    out.append("Colores más frecuentes: " + ", ".join(f"`{c}` {fmt_int(n)}" for c, n in colors) + ".")
    out.append("")
    out.append("Tallas/medidas más frecuentes: " + ", ".join(f"`{s}` {fmt_int(n)}" for s, n in sizes) + ".")
    out.append("")
    out.append("Cantidades más frecuentes: " + ", ".join(f"x{v} {fmt_int(n)}" for v, n in qty) + ".")
    return "\n".join(out) + "\n"


def section_title_noise(ctx: dict) -> str:
    total = ctx["total"]
    rows = []
    for prefix in SUPPLIER_PREFIXES:
        n, sups = q(
            r"SELECT count(*), array_agg(DISTINCT supplier_id) FROM products WHERE title ~ %s",
            [rf"^\s*{prefix}\s+[A-ZÁÉÍÓÚÑ][a-záéíóúñü]"],
        )[0]
        rows.append([f"`{prefix} `", fmt_int(n), ", ".join(str(s) for s in sorted(x for x in (sups or []) if x is not None))])
    changed = q1(
        "SELECT count(*) FROM products WHERE title_core IS NOT NULL AND title_core <> lower(btrim(title))"
    )
    core_eq_clean = q1("SELECT count(*) FROM products WHERE title_core = title_clean")
    out = ["## 10. Ruido en títulos", ""]
    out.append(table(["prefijo de proveedor eliminado", "títulos", "supplier_id"], rows))
    out.append("")
    out.append(
        f"`title_core` distinto de `lower(trim(title))` en {fmt_int(changed)} listings ({pct(changed, total)}); "
        f"`title_core` igual a `title_clean` (sin variantes que quitar ni acentos) en {fmt_int(core_eq_clean)} ({pct(core_eq_clean, total)})."
    )
    return "\n".join(out) + "\n"


def build_report(n_examples: int = 10, top_n: int = 30) -> str:
    ctx: dict = {}
    parts = [
        section_header(),
        section_volume(ctx),
        section_per_supplier(ctx),
        section_images_embeddings(ctx),
        section_descriptions(ctx),
        section_physical(ctx),
        section_listing_kind(ctx, n_examples),
        section_duplicates(ctx, top_n),
        section_prices(ctx),
        section_variants(ctx),
        section_title_noise(ctx),
    ]
    return "\n".join(parts).rstrip() + "\n"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--out", help="output Markdown path (default: stdout)")
    ap.add_argument("--examples", type=int, default=10, help="examples per non-PRODUCT listing kind")
    ap.add_argument("--top", type=int, default=30, help="duplicate groups to list")
    args = ap.parse_args(argv)
    md = build_report(args.examples, args.top)
    if args.out:
        path = Path(args.out)
        if not path.is_absolute():
            path = ROOT / path
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(md, encoding="utf-8")
        print(f"report written to {path} ({len(md.splitlines())} lines)")
    else:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stdout.write(md)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
