"""Diagnostic report over ``image_hashes``: coverage, placeholders, duplicates.

    py manage.py image_duplicates_report [--max-hamming 4] [--examples 25]
        [--placeholder-max-products 50] [--json out.json] [--pairs-csv out.csv]

Prints a Markdown summary (used for docs/evidencia) and optionally dumps the
full numbers as JSON and every cross-supplier pair as CSV (free positive labels
for calibration).
"""

from __future__ import annotations

import csv
import json
import random
import time
from collections import Counter, defaultdict

from django.core.management.base import BaseCommand
from django.db import connection

from saturation_engine.services import image_duplicates as dup
from saturation_engine.services.image_hashing import hex_to_int64
from saturation_engine.services.image_urls import resolve_image_url

_tokens = dup.title_tokens


def _components(pairs) -> list[int]:
    """Sizes of the connected components of a product-pair graph (desc)."""
    parent: dict[int, int] = {}

    def find(x):
        parent.setdefault(x, x)
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    for h in pairs:
        ra, rb = find(h.product_a), find(h.product_b)
        if ra != rb:
            parent[ra] = rb
    nodes = {p for h in pairs for p in (h.product_a, h.product_b)}
    return sorted(Counter(find(p) for p in nodes).values(), reverse=True)


def _jaccard(a: set[str], b: set[str]) -> float:
    return len(a & b) / len(a | b) if a or b else 0.0


def _bucket(d: int) -> str:
    if d <= 10:
        return str(d)
    for hi in (15, 20, 25, 30):
        if d <= hi:
            return f"{hi - 4}-{hi}"
    return ">30"


_BUCKET_ORDER = [str(i) for i in range(11)] + ["11-15", "16-20", "21-25", "26-30", ">30"]


class Command(BaseCommand):
    help = "Reporte de cobertura de image_hashes y de fotos duplicadas entre proveedores."

    def add_arguments(self, parser):
        parser.add_argument("--max-hamming", type=int, default=dup.DEFAULT_MAX_HAMMING)
        parser.add_argument(
            "--placeholder-max-products", type=int, default=dup.DEFAULT_PLACEHOLDER_MAX_PRODUCTS
        )
        parser.add_argument("--examples", type=int, default=25)
        parser.add_argument("--seed", type=int, default=20260924)
        parser.add_argument("--json", dest="json_path", default=None)
        parser.add_argument("--pairs-csv", dest="csv_path", default=None)
        parser.add_argument("--skip-nn", action="store_true", help="Omitir la distribución NN (≈1 min).")

    def handle(self, *args, **o):
        t0 = time.monotonic()
        out: dict = {"params": {k: o[k] for k in ("max_hamming", "placeholder_max_products", "seed")}}
        w = self.stdout.write

        # ── coverage ──
        with connection.cursor() as cur:
            cur.execute(
                """
                SELECT count(*), count(*) FILTER (WHERE is_main),
                       count(DISTINCT product_id), count(DISTINCT url)
                FROM product_images
                """
            )
            n_img, n_main, n_prod_with_img, n_urls = cur.fetchone()
            cur.execute("SELECT count(*) FROM products")
            (n_products,) = cur.fetchone()
            cur.execute(
                "SELECT status, count(*), count(*) FILTER (WHERE pi.is_main) "
                "FROM image_hashes ih JOIN product_images pi ON pi.id = ih.image_id GROUP BY status"
            )
            by_status = {s: (n, m) for s, n, m in cur.fetchall()}
            cur.execute(
                "SELECT error, count(*) FROM image_hashes WHERE status <> 'OK' "
                "GROUP BY error ORDER BY 2 DESC LIMIT 15"
            )
            err = cur.fetchall()
            cur.execute(
                "SELECT count(DISTINCT product_id), count(DISTINCT phash) FROM image_hashes WHERE status='OK'"
            )
            n_prod_hashed, n_distinct_phash = cur.fetchone()
            cur.execute(
                """
                SELECT min(computed_at), max(computed_at), avg(bytes)::bigint,
                       percentile_cont(0.5) WITHIN GROUP (ORDER BY width),
                       percentile_cont(0.5) WITHIN GROUP (ORDER BY height)
                FROM image_hashes WHERE status='OK'
                """
            )
            t_min, t_max, avg_bytes, med_w, med_h = cur.fetchone()
            # identical URL reused by products of different suppliers
            cur.execute(
                """
                SELECT count(*) FROM (
                    SELECT pi.url FROM product_images pi JOIN products p USING (product_id)
                    GROUP BY pi.url HAVING count(DISTINCT p.supplier_id) > 1) t
                """
            )
            (n_cross_supplier_urls,) = cur.fetchone()
            # hash group sizes
            cur.execute(
                """
                SELECT n, count(*) FROM (
                    SELECT phash, count(DISTINCT product_id) AS n FROM image_hashes
                    WHERE status='OK' GROUP BY phash) g
                GROUP BY n ORDER BY n
                """
            )
            group_sizes = cur.fetchall()

        ok_n = by_status.get("OK", (0, 0))[0]
        out["coverage"] = {
            "product_images": n_img,
            "main_images": n_main,
            "products": n_products,
            "products_with_images": n_prod_with_img,
            "distinct_urls": n_urls,
            "hashed_rows": sum(v[0] for v in by_status.values()),
            "by_status": {k: {"all": v[0], "main": v[1]} for k, v in by_status.items()},
            "errors": err,
            "products_with_ok_hash": n_prod_hashed,
            "distinct_phash": n_distinct_phash,
            "computed_from": str(t_min),
            "computed_to": str(t_max),
            "avg_bytes": avg_bytes,
            "median_width": med_w,
            "median_height": med_h,
            "urls_shared_across_suppliers": n_cross_supplier_urls,
        }
        size_bins = Counter()
        for n, c in group_sizes:
            label = "1" if n == 1 else "2" if n == 2 else "3-5" if n <= 5 else "6-10" if n <= 10 else "11-50" if n <= 50 else ">50"
            size_bins[label] += c
        out["phash_group_sizes"] = dict(size_bins)

        w("## Cobertura")
        w(f"- product_images: {n_img} ({n_main} principales); productos: {n_products} ({n_prod_with_img} con filas en product_images)")
        for s, (n, m) in sorted(by_status.items()):
            w(f"- {s}: {n} ({100 * n / n_img:.2f} %), principales {m}")
        w(f"- productos con ≥1 hash OK: {n_prod_hashed}; pHash distintos: {n_distinct_phash}")
        w(f"- ventana de cómputo: {t_min} → {t_max}; bytes medios {avg_bytes}; mediana {med_w}×{med_h}")
        w("- errores: " + ", ".join(f"{e}={c}" for e, c in err))
        w(f"- URLs idénticas usadas por productos de proveedores distintos: {n_cross_supplier_urls}")
        w("- tamaño de grupo por pHash (productos distintos): " + ", ".join(f"{k}: {size_bins[k]}" for k in ("1", "2", "3-5", "6-10", "11-50", ">50")))

        # ── placeholders ──
        ph_limit = o["placeholder_max_products"]
        placeholders = dup.find_placeholder_hashes(ph_limit)
        watch = [p for p in dup.find_placeholder_hashes(10) if p.n_products <= ph_limit]
        out["placeholders"] = [p.__dict__ for p in placeholders]
        out["watchlist_11_to_limit"] = [p.__dict__ for p in watch]
        w(f"\n## Placeholders (pHash en > {ph_limit} productos): {len(placeholders)}")
        for p in placeholders:
            w(f"- `{p.phash}` productos={p.n_products} proveedores={p.n_suppliers} imágenes={p.n_images} ej: {p.sample_url}")
        w(f"\n### Lista de vigilancia (11–{ph_limit} productos): {len(watch)}")
        for p in watch[:20]:
            w(f"- `{p.phash}` productos={p.n_products} proveedores={p.n_suppliers} ej: {p.sample_url}")

        # ── pairs ──
        t_pairs = time.monotonic()
        hits = dup.find_cross_supplier_duplicates(
            o["max_hamming"], include_same_supplier=True, placeholder_max_products=ph_limit
        )
        dt_pairs = time.monotonic() - t_pairs
        cross = [h for h in hits if not h.same_supplier]
        same = [h for h in hits if h.same_supplier]
        cross_exact = [h for h in cross if h.hamming == 0]
        prods_cross = {p for h in cross for p in (h.product_a, h.product_b)}
        prods_exact = {p for h in cross_exact for p in (h.product_a, h.product_b)}
        sups_cross = {s for h in cross for s in (h.supplier_a, h.supplier_b)}

        # connected components over cross pairs (warning about chaining)
        comp_sizes = _components(cross)

        # free positive labels: flat-background and generic images excluded
        titles = dup.load_titles()
        rows_all = dup.load_hash_rows()
        generic = dup.find_generic_images(rows_all, titles)
        free = dup.find_cross_supplier_duplicates(
            o["max_hamming"],
            placeholder_max_products=ph_limit,
            exclude_low_information=True,
            exclude_generic=True,
        )
        free_keys = {(h.product_a, h.product_b) for h in free}

        urls: dict[int, str] = {}
        with connection.cursor() as cur:
            img_ids = list({i for h in hits + free for i in (h.image_a, h.image_b)} | set(generic))
            if img_ids:
                cur.execute("SELECT id, url FROM product_images WHERE id = ANY(%s)", [img_ids])
                urls = {i: resolve_image_url(u) or "" for i, u in cur.fetchall()}  # H-216
        tok = {p: _tokens(t) for p, t in titles.items()}

        by_h = defaultdict(list)
        for h in cross:
            by_h[h.hamming].append(h)
        agree = {}
        for d in sorted(by_h):
            js = [_jaccard(tok.get(h.product_a, set()), tok.get(h.product_b, set())) for h in by_h[d]]
            share = sum(1 for j in js if j > 0) / len(js)
            js_sorted = sorted(js)
            agree[d] = {
                "pairs": len(js),
                "title_share_token": round(share, 3),
                "title_jaccard_median": round(js_sorted[len(js) // 2], 3),
                "dhash_le_8": round(sum(1 for h in by_h[d] if h.dhash_hamming is not None and h.dhash_hamming <= 8) / len(js), 3),
                "low_information": round(sum(1 for h in by_h[d] if h.low_information) / len(js), 3),
            }
        same_by_h = Counter(h.hamming for h in same)

        out["pairs"] = {
            "seconds": round(dt_pairs, 1),
            "cross_supplier_pairs_le_max": len(cross),
            "cross_supplier_pairs_exact": len(cross_exact),
            "same_supplier_pairs_le_max": len(same),
            "same_supplier_pairs_exact": same_by_h.get(0, 0),
            "cross_by_hamming": {d: len(v) for d, v in sorted(by_h.items())},
            "same_by_hamming": dict(sorted(same_by_h.items())),
            "products_in_cross_pair": len(prods_cross),
            "products_in_exact_cross_pair": len(prods_exact),
            "suppliers_in_cross_pair": len(sups_cross),
            "components": len(comp_sizes),
            "largest_components": comp_sizes[:10],
            "agreement_by_hamming": agree,
        }
        w(f"\n## Pares de productos (pHash ≤ {o['max_hamming']}, sin placeholders) · {dt_pairs:.1f} s")
        w(f"- entre proveedores distintos: {len(cross)} (idénticos: {len(cross_exact)})")
        w(f"- mismo proveedor: {len(same)} (idénticos: {same_by_h.get(0, 0)})")
        w(f"- productos en ≥1 par entre proveedores: {len(prods_cross)} (con pHash idéntico: {len(prods_exact)}); proveedores: {len(sups_cross)}")
        w(f"- componentes conexas: {len(comp_sizes)}; mayores: {comp_sizes[:10]}")
        w("\n| Hamming | pares entre proveedores | mismo proveedor | comparten ≥1 palabra del título | Jaccard títulos (mediana) | dHash ≤ 8 | fondo plano |")
        w("|---|---|---|---|---|---|---|")
        for d in range(o["max_hamming"] + 1):
            a = agree.get(d)
            if a:
                w(f"| {d} | {a['pairs']} | {same_by_h.get(d, 0)} | {100 * a['title_share_token']:.1f} % | {a['title_jaccard_median']} | {100 * a['dhash_le_8']:.1f} % | {100 * a['low_information']:.1f} % |")
            else:
                w(f"| {d} | 0 | {same_by_h.get(d, 0)} | – | – | – | – |")

        # pHash × dHash grid: does requiring a close dHash clean up pHash hits?
        def dh_bucket(v):
            if v is None:
                return "n/a"
            return "0-4" if v <= 4 else "5-8" if v <= 8 else "9-12" if v <= 12 else ">12"

        grid: dict = defaultdict(lambda: [0, 0])
        for h in cross:
            share = bool(tok.get(h.product_a, set()) & tok.get(h.product_b, set()))
            cell = grid[(h.hamming, dh_bucket(h.dhash_hamming))]
            cell[0] += 1
            cell[1] += share
        dh_cols = ["0-4", "5-8", "9-12", ">12"]
        out["pairs"]["phash_x_dhash"] = {
            f"{d}|{c}": {"pairs": grid[(d, c)][0], "title_share": grid[(d, c)][1]}
            for d in range(o["max_hamming"] + 1)
            for c in dh_cols
            if grid[(d, c)][0]
        }
        w("\nPares entre proveedores por pHash (filas) × dHash (columnas): `n (comparten palabra %)`\n")
        w("| pHash \\ dHash | " + " | ".join(dh_cols) + " |")
        w("|---|" + "---|" * len(dh_cols))
        for d in range(o["max_hamming"] + 1):
            cells = []
            for c in dh_cols:
                n, s = grid[(d, c)]
                cells.append(f"{n} ({100 * s / n:.0f} %)" if n else "0")
            w(f"| {d} | " + " | ".join(cells) + " |")

        # informative vs flat-background pictures
        info_grid: dict = defaultdict(lambda: [0, 0])
        for h in cross:
            share = bool(tok.get(h.product_a, set()) & tok.get(h.product_b, set()))
            cell = info_grid[(h.hamming, h.low_information)]
            cell[0] += 1
            cell[1] += share
        out["pairs"]["phash_x_low_information"] = {
            f"{d}|{'low' if li else 'informative'}": {"pairs": v[0], "title_share": v[1]}
            for (d, li), v in sorted(info_grid.items())
        }
        w(
            "\nPares entre proveedores por pHash × tipo de foto (fondo plano = aHash con "
            f"|unos − 32| ≥ {dup.LOW_INFO_AHASH_IMBALANCE}): `n (comparten palabra %)`\n"
        )
        w("| pHash | foto informativa | fondo plano |")
        w("|---|---|---|")
        for d in range(o["max_hamming"] + 1):
            cells = []
            for li in (False, True):
                n, s = info_grid[(d, li)]
                cells.append(f"{n} ({100 * s / n:.0f} %)" if n else "0")
            w(f"| {d} | " + " | ".join(cells) + " |")

        # ── generic images + free positive labels ──
        fams: dict[tuple, list] = {}
        for g in generic.values():
            fams.setdefault((g.n_products, g.n_suppliers, g.title_coherence), []).append(g.image_id)
        n_flat_imgs = sum(
            1 for r in rows_all if (dup.ahash_imbalance(r.ahash) or 0) >= dup.LOW_INFO_AHASH_IMBALANCE
        )
        out["generic_images"] = {
            "images": len(generic),
            "products": len({r.product_id for r in rows_all if r.image_id in generic}),
            "flat_background_images": n_flat_imgs,
            "top": [
                {"n_products": k[0], "n_suppliers": k[1], "title_coherence": k[2], "n_images": len(v),
                 "sample_url": urls.get(v[0], "")}
                for k, v in sorted(fams.items(), key=lambda kv: -kv[0][0])[:15]
            ],
        }
        w(
            f"\n## Imágenes genéricas (familia ≥ {dup.GENERIC_MIN_PRODUCTS} productos con títulos "
            f"incoherentes, coherencia < {dup.GENERIC_MAX_TITLE_COHERENCE}): {len(generic)} imágenes; "
            f"fondo plano: {n_flat_imgs} imágenes"
        )
        for t in out["generic_images"]["top"]:
            w(f"- productos={t['n_products']} proveedores={t['n_suppliers']} coherencia={t['title_coherence']} "
              f"imágenes={t['n_images']} ej: {t['sample_url']}")

        free_by_h = Counter(h.hamming for h in free)
        prods_free = {p for h in free for p in (h.product_a, h.product_b)}
        prods_free_exact = {p for h in free if h.hamming == 0 for p in (h.product_a, h.product_b)}
        comp_free = _components(free)
        free_share = {
            d: round(
                sum(bool(tok.get(h.product_a, set()) & tok.get(h.product_b, set())) for h in free if h.hamming == d)
                / free_by_h[d], 3)
            for d in free_by_h
        }
        out["free_positive"] = {
            "pairs": len(free),
            "by_hamming": dict(sorted(free_by_h.items())),
            "title_share_by_hamming": dict(sorted(free_share.items())),
            "products": len(prods_free),
            "products_exact": len(prods_free_exact),
            "suppliers": len({s for h in free for s in (h.supplier_a, h.supplier_b)}),
            "components": len(comp_free),
            "largest_components": comp_free[:10],
            "component_size_hist": dict(sorted(Counter(min(c, 6) for c in comp_free).items())),
        }
        fp = out["free_positive"]
        w(f"\n## Etiquetas positivas libres (sin fondo plano ni genéricas, pHash ≤ {o['max_hamming']})")
        w(f"- pares: {fp['pairs']} · por distancia: {fp['by_hamming']} · comparten palabra: {fp['title_share_by_hamming']}")
        w(f"- productos: {fp['products']} (en par idéntico: {fp['products_exact']}); proveedores: {fp['suppliers']}")
        w(f"- componentes: {fp['components']}; mayores: {fp['largest_components']}; "
          f"histograma de tamaños (6 = ≥6): {fp['component_size_hist']}")

        # ── nearest-neighbour distribution ──
        if not o["skip_nn"]:
            t_nn = time.monotonic()
            rows = rows_all
            excl = {hex_to_int64(p.phash) for p in placeholders}
            nn_cross = dup.nearest_cross_supplier_hamming(rows, exclude_phash_ints=excl)
            nn_same = dup.nearest_cross_supplier_hamming(rows, exclude_phash_ints=excl, same_supplier=True)
            dt_nn = time.monotonic() - t_nn
            hc = Counter(_bucket(v) for v in nn_cross.values())
            hs = Counter(_bucket(v) for v in nn_same.values())
            out["nearest_neighbour"] = {
                "seconds": round(dt_nn, 1),
                "products_cross": len(nn_cross),
                "products_same": len(nn_same),
                "cross": {b: hc.get(b, 0) for b in _BUCKET_ORDER},
                "same_supplier": {b: hs.get(b, 0) for b in _BUCKET_ORDER},
            }
            w(f"\n## Distancia pHash al vecino más cercano (por producto) · {dt_nn:.1f} s")
            w(f"Productos: {len(nn_cross)} con vecino de otro proveedor; {len(nn_same)} con otro producto del mismo proveedor.\n")
            w("| Hamming | vecino de OTRO proveedor | % | vecino del MISMO proveedor | % |")
            w("|---|---|---|---|---|")
            for b in _BUCKET_ORDER:
                c1, c2 = hc.get(b, 0), hs.get(b, 0)
                w(f"| {b} | {c1} | {100 * c1 / max(1, len(nn_cross)):.2f} % | {c2} | {100 * c2 / max(1, len(nn_same)):.2f} % |")

        # ── examples ──
        rng = random.Random(o["seed"])
        n_ex = o["examples"]
        exact_pool = [h for h in free if h.hamming == 0]
        near_pool = [h for h in free if h.hamming > 0]
        k_near = min(len(near_pool), n_ex // 3)
        examples = rng.sample(exact_pool, min(len(exact_pool), n_ex - k_near)) + rng.sample(near_pool, k_near)
        if len(examples) < n_ex:
            rest = [h for h in free if h not in examples]
            examples += rng.sample(rest, min(len(rest), n_ex - len(examples)))
        examples.sort(key=lambda h: (h.hamming, h.product_a))
        out["examples"] = []
        w(f"\n## {len(examples)} ejemplos de etiquetas positivas libres (semilla {o['seed']})")
        for i, h in enumerate(examples, 1):
            ex = {
                **h.__dict__,
                "low_information": h.low_information,
                "title_a": titles.get(h.product_a, ""),
                "title_b": titles.get(h.product_b, ""),
                "url_a": urls.get(h.image_a, ""),
                "url_b": urls.get(h.image_b, ""),
            }
            out["examples"].append(ex)
            w(
                f"{i}. d={h.hamming} dHash={h.dhash_hamming}{' · fondo plano' if h.low_information else ''} · **{h.product_a}** (prov {h.supplier_a}) «{ex['title_a'][:70]}» "
                f"↔ **{h.product_b}** (prov {h.supplier_b}) «{ex['title_b'][:70]}»\n"
                f"   - {ex['url_a']}\n   - {ex['url_b']}"
            )

        if o["csv_path"]:
            with open(o["csv_path"], "w", newline="", encoding="utf-8") as fh:
                wr = csv.writer(fh)
                wr.writerow(["product_a", "product_b", "supplier_a", "supplier_b", "image_a", "image_b",
                             "hamming", "dhash_hamming", "n_image_pairs", "same_supplier",
                             "ahash_imbalance", "low_information", "generic_image", "free_positive",
                             "title_a", "title_b"])
                for h in hits:
                    wr.writerow([h.product_a, h.product_b, h.supplier_a, h.supplier_b, h.image_a, h.image_b,
                                 h.hamming, h.dhash_hamming, h.n_image_pairs, h.same_supplier,
                                 h.ahash_imbalance, h.low_information,
                                 h.image_a in generic or h.image_b in generic,
                                 (h.product_a, h.product_b) in free_keys,
                                 titles.get(h.product_a, ""), titles.get(h.product_b, "")])
        out["seconds_total"] = round(time.monotonic() - t0, 1)
        if o["json_path"]:
            with open(o["json_path"], "w", encoding="utf-8") as fh:
                json.dump(out, fh, ensure_ascii=False, indent=1, default=str)
        w(f"\n(reporte en {out['seconds_total']} s)")
