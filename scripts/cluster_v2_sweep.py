"""Sensitivity of clustering v2 to its cuts (dry: reads mse_dev, writes nothing to the DB).

    py scripts/cluster_v2_sweep.py --product-cuts 0.80 0.85 0.88 --family-cuts 0.70 0.75 0.80

Without the judge (pure bands). Prints a Markdown table per level.
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from saturation_engine.console import utf8_stdio  # noqa: E402

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

import django  # noqa: E402

django.setup()

import numpy as np  # noqa: E402

from saturation_engine.services.clustering_v2 import data  # noqa: E402
from saturation_engine.services.clustering_v2.config import CLUSTER_V1, FAMILY_V1, merged  # noqa: E402
from saturation_engine.services.clustering_v2.families import build_families  # noqa: E402
from saturation_engine.services.clustering_v2.pipeline import BuildOptions, run_build  # noqa: E402
from saturation_engine.services.clustering_v2.products import (  # noqa: E402
    Graph, cluster_products, cluster_summary, describe_clusters,
)


def main() -> None:
    utf8_stdio()  # prints '≥' table headers: cp1252 when redirected (H-181)
    ap = argparse.ArgumentParser()
    ap.add_argument("--product-cuts", type=float, nargs="*", default=[0.80, 0.85, 0.88])
    ap.add_argument("--family-cuts", type=float, nargs="*", default=[0.70, 0.75, 0.80])
    args = ap.parse_args()
    res = run_build(BuildOptions(build_version="sweep", use_judge=False, families=False), progress=lambda m: None)
    cat, pt, d = res.catalog, res.pairs, res.decisions
    g = Graph.build(cat, pt)
    print("| corte PRODUCT | clústeres | singletons | ≥2 prov. | listings en ≥2 prov. | ≥3 prov. | máx tamaño | "
          "máx prov. | UNIQUE | pureza |")
    print("|---|---|---|---|---|---|---|---|---|---|")
    for cut in args.product_cuts:
        part = cluster_products(cat, pt, d, g, merged(CLUSTER_V1, cut=cut))
        pc = describe_clusters(cat, pt, d, part, g)
        s = cluster_summary(pc, cat, part)
        n3 = int((pc.n_suppliers >= 3).sum())
        print(f"| {cut:.2f} | {s['n_clusters']:,} | {s['n_singletons']:,} | {s['n_multi_supplier']:,} | "
              f"{s['products_in_multi_supplier']:,} | {n3:,} | {s['max_size']} | {s['max_suppliers']} | "
              f"{s['tier_clusters'].get('UNIQUE', 0):,} | {s['purity_multi']:.3f} |")
    # families at the default product cut
    pc = res.clusters
    rep_pids = cat.pids[pc.rep_node]
    concept_of = data.load_concepts(cat.pids)
    rep_ids, rep_mat = data.load_bge(rep_pids)
    members = [cat.pids[m].tolist() for m in pc.members]
    print()
    print("| corte FAMILY | familias | clústeres PRODUCT con familia | clústeres por familia (máx) | "
          "proveedores por familia (máx) |")
    print("|---|---|---|---|---|")
    for cut in args.family_cuts:
        fam = build_families(members, rep_pids.tolist(), concept_of, rep_ids, rep_mat, merged(FAMILY_V1, cut=cut))
        sizes = [len(f["clusters"]) for f in fam.families]
        sups = []
        for f in fam.families:
            nodes = np.concatenate([pc.members[c] for c in f["clusters"]])
            sups.append(len(np.unique(cat.suppliers[nodes])))
        print(f"| {cut:.2f} | {len(fam.families):,} | {int((fam.family_of_cluster >= 0).sum()):,} | "
              f"{max(sizes) if sizes else 0} | {max(sups) if sups else 0} |")


if __name__ == "__main__":
    main()
