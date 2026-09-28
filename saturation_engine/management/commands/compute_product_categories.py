"""Fill `products.category_primary` / `category_version` (migration 0026, D-472 (b), H-515…H-519).

    py manage.py compute_product_categories --dry-run                 # informe, no escribe
    py manage.py compute_product_categories --only-missing             # escribe (incremental)
    py manage.py compute_product_categories                            # escribe (todo el activo)

Para cada producto activo (``is_active=True``) calcula, a partir de columnas ya existentes (nunca
modificadas):

* ``raw_data['categories']``       (categorías que el proveedor marcó en Dropi)
* ``title_clean`` o ``title``      (para la coincidencia de palabras clave)

la categoría principal limpia con ``services.product_categories.primary_category`` (ver el
docstring de ese módulo para las 5 reglas). Dos pasadas, sin dependencia circular:

1. **Propia**: por listado, con la tabla de frecuencias del catálogo (calculada aquí, una sola
   consulta de agregación) y el título; sin vecinos todavía.
2. **Vecino**: los listados que quedaron en ``None`` porque tenían más de
   ``SMALL_N_THRESHOLD`` categorías, ninguna coincide con el título y no hay moda de proveedor
   se dejan ``None`` («sin categoría», más honesto que adivinar sobre una lista de relleno,
   H-517); los que sí tienen proveedores hermanos con categoría propia usan su moda (empate ->
   la primera categoría en orden alfabético, determinista).

Idempotente: la salida depende solo de las columnas fuente y de ``CATEGORY_VERSION``.
``--only-missing`` procesa solo las filas cuya ``category_version`` sea NULL o distinta de
``CATEGORY_VERSION`` (como ``normalize_products``); la moda de proveedor (paso 2) siempre se
calcula con el catálogo activo completo (columna ya escrita + lo nuevo de esta corrida), para que
sea correcta también en una corrida incremental. ``updated_at`` no se toca (bulk_update lo
respeta): son columnas derivadas, no un cambio del listado de origen.
"""

from __future__ import annotations

import time
from collections import Counter, defaultdict

from django.core.management.base import BaseCommand
from django.db import connection, transaction

from saturation_engine.models import Product
from saturation_engine.services.product_categories import (
    CATEGORY_VERSION,
    SMALL_N_THRESHOLD,
    canonical_name,
    distinct_categories,
    fold_category,
    primary_category,
)

_SOURCE_FIELDS = ["product_id", "supplier_id", "title", "title_clean", "raw_data", "category_version"]
_WRITE_FIELDS = ["category_primary", "category_version"]


def category_frequency() -> dict[str, int]:
    """Clave plegada -> nº de listados activos con esa categoría (canonicalizada). Una sola
    consulta de agregación sobre los nombres crudos distintos (≈ 130 filas, no una por listado)."""
    with connection.cursor() as cur:
        cur.execute(
            """
            SELECT elem->>'name' AS raw_name, count(*) AS n
            FROM products, jsonb_array_elements(raw_data->'categories') AS elem
            WHERE is_active = true AND raw_data ? 'categories'
            GROUP BY 1
            """
        )
        rows = cur.fetchall()
    freq: dict[str, int] = defaultdict(int)
    for raw_name, n in rows:
        if not raw_name or not raw_name.strip():
            continue
        key = fold_category(canonical_name(raw_name))
        freq[key] += int(n)
    return dict(freq)


class Command(BaseCommand):
    help = "Compute products.category_primary from raw_data['categories'] (D-472 (b))."

    def add_arguments(self, parser):
        parser.add_argument("--batch", type=int, default=2000, help="rows per bulk_update (default 2000)")
        parser.add_argument(
            "--only-missing",
            action="store_true",
            help=f"only rows whose category_version is NULL or != {CATEGORY_VERSION}",
        )
        parser.add_argument("--dry-run", action="store_true", help="compute and report; do not write")

    def handle(self, *args, **opts):
        batch = max(1, int(opts["batch"]))
        dry_run = bool(opts["dry_run"])

        t0 = time.monotonic()
        freq = category_frequency()
        self.stdout.write(
            f"[compute_product_categories] version={CATEGORY_VERSION} small_n_threshold={SMALL_N_THRESHOLD} "
            f"frequency_keys={len(freq)} ({time.monotonic() - t0:.1f}s)"
        )

        qs = Product.objects.filter(is_active=True)
        target_qs = qs.exclude(category_version=CATEGORY_VERSION) if opts["only_missing"] else qs
        target_ids = list(target_qs.order_by("product_id").values_list("product_id", flat=True))
        total = len(target_ids)
        self.stdout.write(
            f"[compute_product_categories] rows={total} batch={batch} only_missing={bool(opts['only_missing'])} "
            f"dry_run={dry_run}"
        )

        # ── Pass 1: self (per listing, no neighbours yet) ──────────────────────────────────────
        self_primary: dict[int, str | None] = {}
        supplier_of: dict[int, int | None] = {}
        n_cats_of: dict[int, int] = {}
        n_zero_cats = 0
        t1 = time.monotonic()
        done = 0
        for start in range(0, total, batch):
            chunk = target_ids[start : start + batch]
            for p in Product.objects.filter(product_id__in=chunk).only(*_SOURCE_FIELDS).iterator():
                cats = distinct_categories(p.raw_data)
                n_cats_of[p.product_id] = len(cats)
                if not cats:
                    n_zero_cats += 1
                supplier_of[p.product_id] = p.supplier_id
                self_primary[p.product_id] = primary_category(
                    cats, title=(p.title_clean or p.title), frequency=freq
                )
            done += len(chunk)
            if done % (batch * 10) == 0 or done == total:
                self.stdout.write(f"[compute_product_categories] pass1 {done}/{total} ({time.monotonic() - t1:.1f}s)")

        # ── Supplier mode: this run's self-primary + whatever is already stored for the rest of
        # the active catalog (relevant on --only-missing, so the mode reflects the whole supplier). ──
        supplier_votes: dict[int, Counter] = defaultdict(Counter)
        for pid, cat in self_primary.items():
            if cat:
                supplier_votes[supplier_of[pid]][cat] += 1
        if opts["only_missing"]:
            others = (
                Product.objects.filter(is_active=True, category_version=CATEGORY_VERSION)
                .exclude(product_id__in=target_ids)
                .exclude(category_primary=None)
                .values_list("supplier_id", "category_primary")
            )
            for supplier_id, cat in others.iterator():
                supplier_votes[supplier_id][cat] += 1
        supplier_mode: dict[int, str] = {
            sid: sorted(counter.items(), key=lambda kv: (-kv[1], kv[0]))[0][0]
            for sid, counter in supplier_votes.items()
            if counter
        }

        # ── Pass 2: fill the "filler, no title hint" rows with the supplier's mode ──────────────
        final: dict[int, str | None] = {}
        n_from_self = n_from_neighbor = n_still_none = 0
        for pid, cat in self_primary.items():
            if cat is not None:
                final[pid] = cat
                n_from_self += 1
            elif n_cats_of[pid] > SMALL_N_THRESHOLD:
                mode = supplier_mode.get(supplier_of[pid])
                final[pid] = mode
                if mode:
                    n_from_neighbor += 1
                else:
                    n_still_none += 1
            else:
                final[pid] = None
                n_still_none += 1

        covered = n_from_self + n_from_neighbor
        top = Counter(v for v in final.values() if v).most_common(15)
        self.stdout.write(
            f"[compute_product_categories] pass1+2 done in {time.monotonic() - t1:.1f}s | "
            f"cobertura={covered}/{total} ({100.0 * covered / total:.1f}% si total>0) | "
            f"propia={n_from_self} moda_proveedor={n_from_neighbor} sin_categoria={n_still_none} "
            f"(de las cuales sin raw_data.categories={n_zero_cats})"
        )
        self.stdout.write("[compute_product_categories] top 15: " + ", ".join(f"{c!r}={n}" for c, n in top))

        if dry_run:
            self.stdout.write(self.style.WARNING("[compute_product_categories] --dry-run: no se escribió nada"))
            return

        # ── Persist ──────────────────────────────────────────────────────────────────────────
        t2 = time.monotonic()
        written = 0
        for start in range(0, total, batch):
            chunk = target_ids[start : start + batch]
            objs = list(Product.objects.filter(product_id__in=chunk).only("product_id", *_WRITE_FIELDS))
            for p in objs:
                p.category_primary = final.get(p.product_id)
                p.category_version = CATEGORY_VERSION
            with transaction.atomic():
                Product.objects.bulk_update(objs, _WRITE_FIELDS, batch_size=batch)
            written += len(objs)
            self.stdout.write(f"[compute_product_categories] write {written}/{total} ({time.monotonic() - t2:.1f}s)")

        self.stdout.write(
            self.style.SUCCESS(
                f"[compute_product_categories] done: {written} rows written in {time.monotonic() - t0:.1f}s"
            )
        )
