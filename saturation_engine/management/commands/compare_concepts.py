"""compare_concepts — inter-model agreement on concept cards + review sheet for the owner.

Run A is the DB (``product_concepts``) or a CSV written by
``extract_concepts --csv-out``; run B is another CSV. For every product in both:

* ``dominio_uso`` agreement (+ Cohen's kappa);
* ``concepto`` agreement = bge-m3 cosine >= ``--sim`` (default 0.85), plus exact match;
* a review CSV (product, price, categories, both cards, agree?) with an empty
  ``veredicto_dueno`` column to fill in.
"""

from __future__ import annotations

import csv
import json
from collections import Counter
from pathlib import Path

import numpy as np
from django.core.management.base import BaseCommand, CommandError

from saturation_engine.models import Product, ProductConcept
from saturation_engine.services.concept_embeddings import DEFAULT_EMBED_MODEL, EmbeddingCache, OllamaEmbedder
from saturation_engine.services.concept_text import product_categories

from .extract_concepts import read_ids_file

CARD_FIELDS = ("dominio_uso", "concepto", "tipo_objeto", "funcion_principal", "usuario_objetivo",
               "atributos_variante", "marca_modelo", "es_combo", "es_producto_vendible", "source")


def make_embedder(model: str) -> OllamaEmbedder:
    """Factory (monkeypatched in tests)."""
    return OllamaEmbedder(model=model)


def _load_csv(path: str) -> dict[int, dict]:
    with Path(path).open(encoding="utf-8", newline="") as fh:
        return {int(r["product_id"]): r for r in csv.DictReader(fh)}


def _load_db(ids: set[int] | None) -> dict[int, dict]:
    qs = ProductConcept.objects.all()
    if ids is not None:
        qs = qs.filter(product_id__in=ids)
    out = {}
    for row in qs.values("product_id", *CARD_FIELDS):
        row["atributos_variante"] = json.dumps(row["atributos_variante"], ensure_ascii=False)
        out[row["product_id"]] = row
    return out


def cohen_kappa(a: list[str], b: list[str]) -> float:
    n = len(a)
    if n == 0:
        return 0.0
    po = sum(x == y for x, y in zip(a, b)) / n
    ca, cb = Counter(a), Counter(b)
    pe = sum(ca[k] * cb.get(k, 0) for k in ca) / (n * n)
    return 1.0 if pe == 1 else (po - pe) / (1 - pe)


class Command(BaseCommand):
    help = "Acuerdo entre dos corridas de concepto (dominio, concepto por coseno bge-m3) y hoja de revisión."

    def add_arguments(self, parser):
        parser.add_argument("--a", type=str, default="db", help="'db' o ruta a CSV")
        parser.add_argument("--b", type=str, required=True, help="ruta a CSV")
        parser.add_argument("--label-a", type=str, default="a")
        parser.add_argument("--label-b", type=str, default="b")
        parser.add_argument("--ids-file", type=str, default=None)
        parser.add_argument("--sim", type=float, default=0.85)
        parser.add_argument("--out", type=str, default=None, help="CSV de revisión")
        parser.add_argument("--embed-model", type=str, default=DEFAULT_EMBED_MODEL)
        parser.add_argument("--cache", type=str, default="datasets/cache/concept_bge_m3.npy")

    def handle(self, *args, **opts):
        ids = set(read_ids_file(opts["ids_file"])) if opts["ids_file"] else None
        run_b = _load_csv(opts["b"])
        run_a = _load_db(ids if ids is not None else set(run_b)) if opts["a"] == "db" else _load_csv(opts["a"])
        common = sorted(set(run_a) & set(run_b) & (ids if ids is not None else set(run_a)))
        if not common:
            raise CommandError("No hay productos en común entre las dos corridas.")
        la, lb = opts["label_a"], opts["label_b"]

        embedder = make_embedder(opts["embed_model"])
        cache = EmbeddingCache(opts["cache"], model=opts["embed_model"])
        va = cache.get_matrix([run_a[p]["concepto"] or "(vacío)" for p in common], embedder)
        vb = cache.get_matrix([run_b[p]["concepto"] or "(vacío)" for p in common], embedder)
        cache.save()
        cos = np.einsum("ij,ij->i", va, vb)

        dom_a = [run_a[p]["dominio_uso"] for p in common]
        dom_b = [run_b[p]["dominio_uso"] for p in common]
        agree_dom = [x == y for x, y in zip(dom_a, dom_b)]
        agree_con = [float(c) >= opts["sim"] for c in cos]
        exact = [run_a[p]["concepto"] == run_b[p]["concepto"] for p in common]
        both = [d and c for d, c in zip(agree_dom, agree_con)]
        n = len(common)
        summary = {
            "n": n,
            "dominio_acuerdo": round(sum(agree_dom) / n, 4),
            "dominio_kappa": round(cohen_kappa(dom_a, dom_b), 4),
            f"concepto_acuerdo_cos>={opts['sim']}": round(sum(agree_con) / n, 4),
            "concepto_exacto": round(sum(exact) / n, 4),
            "ambos": round(sum(both) / n, 4),
            "concepto_cos_mediana": round(float(np.median(cos)), 4),
        }
        self.stdout.write("AGREEMENT " + json.dumps(summary, ensure_ascii=False))

        if opts["out"]:
            products = {
                r["product_id"]: r
                for r in Product.objects.filter(product_id__in=common).values(
                    "product_id", "title", "sale_price", "raw_data"
                )
            }
            cols = ["product_id", "title", "price", "categories"]
            for label in (la, lb):
                cols += [f"{label}_{f}" for f in CARD_FIELDS]
            cols += ["concepto_cos", "acuerdo_dominio", "acuerdo_concepto", "acuerdo", "veredicto_dueno"]
            path = Path(opts["out"])
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("w", encoding="utf-8-sig", newline="") as fh:
                writer = csv.DictWriter(fh, fieldnames=cols)
                writer.writeheader()
                for i, pid in enumerate(common):
                    prod = products.get(pid, {})
                    row = {
                        "product_id": pid,
                        "title": prod.get("title", ""),
                        "price": prod.get("sale_price", ""),
                        "categories": ", ".join(product_categories(prod.get("raw_data"))),
                        "concepto_cos": round(float(cos[i]), 4),
                        "acuerdo_dominio": "si" if agree_dom[i] else "no",
                        "acuerdo_concepto": "si" if agree_con[i] else "no",
                        "acuerdo": "si" if both[i] else "no",
                        "veredicto_dueno": "",
                    }
                    for label, run in ((la, run_a), (lb, run_b)):
                        for f in CARD_FIELDS:
                            row[f"{label}_{f}"] = run[pid].get(f, "")
                    writer.writerow(row)
            self.stdout.write(f"Hoja de revisión: {path} ({n} filas)")
