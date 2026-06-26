#!/usr/bin/env python3
"""
Generate a synthetic marketplace catalog for the saturation engine.

The catalog is built from a set of *concepts* (the true underlying products).
Each concept is offered by a number of *suppliers* as near-duplicate listings:
slightly different titles, prices that drift around a base, occasionally missing
physical dimensions. That is exactly the structure the pipeline is designed to
untangle:

  - the **clusterizer + Decider** must group the near-duplicate listings of one
    concept back together across suppliers (entity resolution);
  - the **saturation detector** must then read "how many suppliers sell this
    concept" as the core saturation signal.

Some concepts are deliberately *saturated* (many suppliers) and some are
*low-saturation* (1-2 suppliers) so the winner scoring has contrast to find.

Deterministic given a seed, so the catalog is reproducible.

Usage:
    python sample_data/generate_sample_catalog.py --products 600 --out sample_data/catalog.jsonl
"""

from __future__ import annotations

import argparse
import json
import random
from pathlib import Path

# (concept_name, category, base_price, base_weight_kg, dims_cm (l,w,h), saturation)
CONCEPTS = [
    ("Bluetooth sleep mask",        "wellness",    39900, 0.18, (22, 14, 3),   "high"),
    ("Posture corrector belt",      "wellness",    34900, 0.25, (28, 18, 4),   "high"),
    ("LED galaxy projector",        "home",        59900, 0.55, (14, 14, 16),  "high"),
    ("Mini portable blender",       "kitchen",     49900, 0.60, (9,  9,  24),  "high"),
    ("Magnetic phone mount",        "auto",        19900, 0.08, (8,  6,  5),   "high"),
    ("Heated eyelash curler",       "beauty",      29900, 0.10, (16, 4,  3),   "mid"),
    ("Pet hair remover roller",     "pets",        24900, 0.20, (20, 8,  5),   "mid"),
    ("Adjustable laptop stand",     "office",      54900, 0.75, (26, 22, 4),   "mid"),
    ("Silicone stretch lids set",   "kitchen",     22900, 0.15, (18, 18, 3),   "mid"),
    ("Foldable solar lantern",      "outdoor",     45900, 0.40, (12, 12, 5),   "low"),
    ("Bamboo cable organizer box",  "office",      38900, 0.50, (24, 12, 10),  "low"),
    ("Ceramic self-watering pot",   "home",        41900, 0.65, (15, 15, 14),  "low"),
    ("Reusable produce mesh bags",  "kitchen",     17900, 0.12, (30, 20, 2),   "low"),
    ("Anti-slip yoga gloves",       "fitness",     27900, 0.09, (20, 12, 2),   "low"),
]

SATURATION_SUPPLIERS = {"high": (8, 16), "mid": (3, 6), "low": (1, 2)}

TITLE_PREFIXES = ["", "New ", "2024 ", "Premium ", "Original ", "Pro "]
TITLE_SUFFIXES = ["", " - Fast Shipping", " (Wholesale)", " HD", " Plus", " Kit"]
COLORS = ["black", "white", "blue", "pink", "gray", "green"]
CITIES = ["Northport", "Westville", "Lakeside", "Riverton", "Hillcrest", "Bayfield"]


def _supplier(sid: int, rng: random.Random) -> dict:
    return {
        "id": sid,
        "name": f"Supplier {sid:03d}",
        "store_name": f"{rng.choice(['Mega', 'Prime', 'Global', 'Direct', 'Top'])} Store {sid:03d}",
        "products_count": rng.choice([45, 120, 350, 900, 2500, 5200]),  # some mass suppliers
        "is_verified": rng.random() < 0.6,
        "cities": rng.sample(CITIES, k=rng.randint(1, 3)),
    }


def _listing(pid: int, concept, supplier: dict, rng: random.Random) -> dict:
    name, category, base_price, base_weight, dims, _sat = concept
    title = f"{rng.choice(TITLE_PREFIXES)}{name}{rng.choice(TITLE_SUFFIXES)}".strip()
    if rng.random() < 0.4:
        title = f"{title} - {rng.choice(COLORS)}"
    price = int(base_price * rng.uniform(0.82, 1.28) // 100 * 100)
    l, w, h = dims
    jitter = lambda v: round(v * rng.uniform(0.9, 1.1), 1)
    has_dims = rng.random() < 0.8  # 20% of listings hide their dimensions
    cdn = "https://cdn.example.com/p"
    return {
        "id": pid,
        "title": title,
        "price": price,
        "stock": rng.randint(0, 500),
        "category": category,
        "supplier": supplier,
        "gallery": [{"urlS3": f"{cdn}/{pid}_{i}.jpg"} for i in range(1, rng.randint(2, 5))],
        "weight": jitter(base_weight) if has_dims else None,
        "length": jitter(l) if has_dims else None,
        "width": jitter(w) if has_dims else None,
        "height": jitter(h) if has_dims else None,
        "description": f"{name}. {rng.choice(['Best seller.', 'Trending now.', 'Limited stock.', ''])}".strip(),
    }


def generate(n_products: int, seed: int) -> list[dict]:
    rng = random.Random(seed)
    records: list[dict] = []
    pid = 1000
    sid_pool = list(range(10, 90))
    rng.shuffle(sid_pool)
    suppliers = {sid: _supplier(sid, rng) for sid in sid_pool}

    # Round-robin over concepts until we hit the target product count.
    while len(records) < n_products:
        for concept in CONCEPTS:
            if len(records) >= n_products:
                break
            sat = concept[5]
            lo, hi = SATURATION_SUPPLIERS[sat]
            n_suppliers = rng.randint(lo, hi)
            for sid in rng.sample(sid_pool, k=min(n_suppliers, len(sid_pool))):
                if len(records) >= n_products:
                    break
                pid += 1
                records.append(_listing(pid, concept, suppliers[sid], rng))
    rng.shuffle(records)
    return records


def main() -> None:
    ap = argparse.ArgumentParser(description="Generate a synthetic marketplace catalog (JSONL).")
    ap.add_argument("--products", type=int, default=600, help="approx. number of listings")
    ap.add_argument("--seed", type=int, default=7, help="RNG seed (reproducible output)")
    ap.add_argument("--out", type=str, default="sample_data/catalog.jsonl", help="output path")
    args = ap.parse_args()

    records = generate(args.products, args.seed)
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", encoding="utf-8") as fh:
        for rec in records:
            fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
    print(f"Wrote {len(records)} listings across {len(CONCEPTS)} concepts -> {out}")


if __name__ == "__main__":
    main()
