"""Build the stratified 60-product validation sample for concept-v2.

Fixed strata cover the cases from H-004/H-005 (plush toys vs bags vs pets vs
relaxing plush vs thermal/cramps, star projector, one-step brush dryer,
priority-shipping fee, W26 combo, jogger with colour/size) plus a few
same-title pairs (to exercise PROPAGATED_TITLE). The rest is one random product
per frequent marketplace category (seeded).

Usage:  py scripts/concept_v2_sample.py [--out docs/evidencia/concept-v2/sample_ids.txt]
"""

from __future__ import annotations

import argparse
import os
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

import django  # noqa: E402

django.setup()

from saturation_engine.models import Product  # noqa: E402
from saturation_engine.services.concept_text import product_categories  # noqa: E402

FIXED = [
    # --- peluche: juguetes (incl. a same-title pair and dog-shaped TOYS)
    ("peluche-juguete", [526175, 2002727, 2103563, 1550417, 2014981, 2017246, 682106, 681602, 680846, 1996697]),
    # --- peluche: bolsos / accesorios
    ("peluche-bolso", [1996820, 113203, 1943082, 957544]),
    # --- peluche: mascotas
    ("peluche-mascota", [1108626, 2026410]),
    # --- peluche: antiestrés / relajante / que respira
    ("peluche-relajante", [1591555, 1541788, 1983400, 1610963]),
    # --- peluche: termo, alfombra, máscara, adultos, ramo, sonajero, combo
    ("peluche-otros", [1330812, 662814, 435697, 850729, 1912387, 476459, 1991879]),
    # --- calor / cólicos (contraste de función)
    ("termico-colicos", [1757262, 1953873, 2096875]),
    # --- casos H-005
    ("proyector-astronauta", [1677853, 1945619, 723701, 2099895]),
    ("cepillo-one-step", [1897117, 862828, 1756689]),
    ("envio-prioritario", [1101423, 89346]),
    ("combo-w26", [384674]),
    ("jogger", [90619, 90662]),
    ("audifonos-tws", [453917]),
]
RANDOM_CATEGORIES = [
    "Hogar", "Belleza", "Moda", "Tecnologia", "Salud", "Cocina", "Herramientas", "Deportes", "Aseo",
    "Vehículos", "Bisutería", "Natural Home", "Sex Shop", "Bebé", "Mascotas", "Camping", "papelería",
]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", default=str(ROOT / "docs/evidencia/concept-v2/sample_ids.txt"))
    parser.add_argument("--seed", type=int, default=7)
    args = parser.parse_args()

    chosen: list[tuple[int, str]] = []
    for stratum, ids in FIXED:
        found = set(Product.objects.filter(product_id__in=ids).values_list("product_id", flat=True))
        missing = set(ids) - found
        if missing:
            raise SystemExit(f"faltan productos en la BD: {sorted(missing)}")
        chosen += [(pid, stratum) for pid in ids]
    taken = {pid for pid, _ in chosen}

    rng = random.Random(args.seed)
    rows = list(Product.objects.values_list("product_id", "title", "raw_data").order_by("product_id"))
    by_cat: dict[str, list[int]] = {}
    for pid, title, raw in rows:
        cats = product_categories(raw)
        if cats and "peluche" not in (title or "").lower():
            by_cat.setdefault(cats[0], []).append(pid)
    for cat in RANDOM_CATEGORIES:
        pool = [pid for pid in by_cat.get(cat, []) if pid not in taken]
        pid = rng.choice(pool)
        taken.add(pid)
        chosen.append((pid, f"aleatorio:{cat}"))

    titles = dict(Product.objects.filter(product_id__in=taken).values_list("product_id", "title"))
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    lines = [f"{pid}  # {stratum} | {titles[pid]}" for pid, stratum in chosen]
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"{len(chosen)} productos -> {out}")


if __name__ == "__main__":
    main()
