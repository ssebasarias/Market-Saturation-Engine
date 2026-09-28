"""Build ``candidate_pairs`` (retrieval v2, plan-v2 phase 2).

    py manage.py build_candidate_pairs [--k-visual 50] [--k-title 50] [--k-same 10]
        [--visual-min 0.78] [--title-min 0.70] [--title-min-bge 0.65]
        [--phash-max 6] [--phash-hub-max 50] [--no-same-supplier] [--all-listings]
        [--rebuild] [--limit N] [--chunk 2048] [--stats-json PATH]
        [--build-version rv2.1] [--no-enrich] [--dry-run]

Union of lanes (visual kNN, MiniLM title kNN, bge-m3 title kNN, exact
title_core, pHash) over active sellable listings, with every raw pair signal.
Written with COPY in one transaction; ``--rebuild`` replaces the table.

Since D-246 the build also computes ``visual_max_img`` and the missing
``phash_min_hamming`` in memory before the COPY (the separate
``enrich_candidate_pairs`` spent 68 min UPDATE-ing 7.5 M rows at 145k products,
H-276). ``--no-enrich`` keeps the old behaviour (NULL columns, then run
``enrich_candidate_pairs --visual-max-img --phash``).

``--build-version`` names the build written to ``candidate_pairs.build_version``
(default ``rv2.1`` as before, D-241; use a new name per rebuild, next ``rv2.2``,
and pass the same name to ``score_candidate_pairs --pairs-build``).
``--dry-run`` computes everything (enrichment included) and writes nothing.
"""

from __future__ import annotations

import json
import logging
import time

from django.core.management.base import BaseCommand, CommandError
from django.db import connection

from saturation_engine.services import retrieval as r


class Command(BaseCommand):
    help = "Generate candidate pairs from visual/title kNN, exact title_core and pHash lanes."

    def add_arguments(self, parser):
        parser.add_argument("--k-visual", type=int, default=50)
        parser.add_argument("--k-title", type=int, default=50)
        parser.add_argument("--k-same", type=int, default=10, help="same-supplier neighbours per product")
        parser.add_argument("--visual-min", type=float, default=0.78,
                            help="0.78 keeps the whole visual grey zone [0.783, 0.953) (D-041)")
        parser.add_argument("--title-min", type=float, default=0.70)
        parser.add_argument("--title-min-bge", type=float, default=0.65,
                            help="bge-m3 lane minimum (its cosine scale is lower than MiniLM, D-103)")
        parser.add_argument("--visual-keep-top", type=int, default=0,
                            help="keep the first N cross-supplier visual neighbours of each product whatever their "
                                 "cosine (D-461/D-510; 0 = off, as rv2.3)")
        parser.add_argument("--title-keep-top", type=int, default=0,
                            help="the same for the bge-m3 title lane (D-510; 0 = off)")
        parser.add_argument("--phash-max", type=int, default=6)
        parser.add_argument("--phash-hub-max", type=int, default=50)
        parser.add_argument("--no-same-supplier", action="store_true")
        parser.add_argument("--all-listings", action="store_true", help="include non-sellable listings")
        parser.add_argument("--rebuild", action="store_true", help="TRUNCATE candidate_pairs first")
        parser.add_argument("--limit", type=int, default=None, help="only the first N products (tests)")
        parser.add_argument("--chunk", type=int, default=2048)
        parser.add_argument("--stats-json", default=None, help="write build stats/timings to this file")
        parser.add_argument("--build-version", default=r.BUILD_VERSION,
                            help=f"candidate_pairs.build_version to write (default {r.BUILD_VERSION}, D-241; "
                                 f"next rebuild: {r.NEXT_BUILD_VERSION})")
        parser.add_argument("--no-enrich", action="store_true",
                            help="leave visual_max_img / phash_min_hamming for enrich_candidate_pairs (pre-D-246)")
        parser.add_argument("--dry-run", action="store_true",
                            help="compute (and enrich) without writing: timings and stats only")

    def log(self, msg: str):
        self.stdout.write(msg)
        self.stdout.flush()

    def handle(self, *args, **o):
        try:
            build_version = r.check_build_version(o["build_version"])
        except ValueError as exc:
            raise CommandError(str(exc))
        if not o["rebuild"] and not o["dry_run"]:
            # Fail before the minutes-long compute, not after it (write_candidate_pairs
            # checks again inside its transaction).
            with connection.cursor() as cur:
                cur.execute("SELECT EXISTS (SELECT 1 FROM candidate_pairs)")
                if cur.fetchone()[0]:
                    raise CommandError("candidate_pairs is not empty; use --rebuild to replace it")
        logging.getLogger("saturation_engine.services.retrieval").setLevel(logging.INFO)
        t0 = time.perf_counter()
        res = r.build_candidate_pairs(
            k_visual=o["k_visual"], k_title=o["k_title"], visual_min=o["visual_min"],
            title_min=o["title_min"], include_same_supplier=not o["no_same_supplier"],
            only_sellable=not o["all_listings"], k_same=o["k_same"], title_min_bge=o["title_min_bge"],
            phash_max=o["phash_max"], phash_hub_max=o["phash_hub_max"], limit=o["limit"],
            chunk=o["chunk"], visual_keep_top=o["visual_keep_top"], title_keep_top=o["title_keep_top"],
        )
        for name, secs in res.timings.items():
            self.log(f"  {name}: {secs}s")
        self.log(f"universe={res.stats['universe']} lanes={res.stats['lane_pairs']} pairs={len(res.merged)}")
        if not o["no_enrich"]:
            enrich = r.enrich_build_in_memory(res)
            self.log(f"  enrich (in memory, D-246): {enrich}")
        if o["dry_run"]:
            res.timings["total"] = round(time.perf_counter() - t0, 2)
            self.log(f"dry run: {len(res.merged)} pairs not written; total {res.timings['total']}s")
        else:
            t = time.perf_counter()
            try:
                n = r.write_candidate_pairs(
                    res, rebuild=o["rebuild"], build_version=build_version,
                    progress=lambda k: self.log(f"  copy {k} rows ({time.perf_counter() - t:.1f}s)"),
                )
            except RuntimeError as exc:
                raise CommandError(str(exc))
            res.timings["write"] = round(time.perf_counter() - t, 2)
            res.timings["total"] = round(time.perf_counter() - t0, 2)
            self.log(f"written {n} pairs as {build_version} in {res.timings['write']}s; total {res.timings['total']}s")
            if o["no_enrich"]:
                self.log("  visual_max_img / phash_min_hamming left NULL: run enrich_candidate_pairs --visual-max-img --phash")
        if o["stats_json"]:
            payload = {"stats": res.stats, "timings": res.timings, "build_version": build_version,
                       "enriched_in_build": not o["no_enrich"], "dry_run": bool(o["dry_run"])}
            with open(o["stats_json"], "w", encoding="utf-8") as fh:
                json.dump(payload, fh, indent=2, default=str)
