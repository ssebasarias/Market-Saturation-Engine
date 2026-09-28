"""Clustering v2 (plan-v2 phase 3): candidate pairs -> bands -> judge -> PRODUCT/FAMILY clusters.

    py manage.py build_clusters_v2 --build cv2.1 --no-judge
    py manage.py build_clusters_v2 --build cv2.1 --judge-budget-minutes 45 --rebuild
    py manage.py build_clusters_v2 --build cv2.2 --judge-cache-only --rebuild    # + scorer ps1 (D-147)
    py manage.py build_clusters_v2 --build cv2.4-lab --judge-cache-only --bands bands-v2 --scorer-version ps2
        # proposals D-210…D-213: bands-v2 guards + scorer ps2 (psb-v2 thresholds from SCORER_CONFIGS)
    py manage.py build_clusters_v2 --build cv2.5 --bands bands-v2vt --scorer-version ps2 --supplier-identity sg-v1
        # adopted in D-183: bands-v2 guards with VISUAL_TITLE on; n_suppliers counts supplier identities (D-221)
    py manage.py build_clusters_v2 --build cv2.6-lab --bands bands-v3 --scorer-version ps2 --judge-cache-only --dry-run
        # proposal D-330/D-331: bands-v2vt + pack-aware PRICE_GAP + placeholder-photo guard (reads the main photos)
    py manage.py build_clusters_v2 --build cv2.9 --bands bands-v5 --cluster cluster-v2 --scorer-version ps2 ...
        # proposal D-526: + must-links (trusted SAME labels and judge SAME join their two clusters; vetoes and the cap hold)

Supplier identity (D-221): ``--supplier-identity auto`` (default) counts identities of ``supplier_groups`` sg-v1
when the table has rows of it (run ``build_supplier_groups --version sg-v1`` first), else accounts; ``none``
counts accounts (the behaviour before 0023). ``clusters_v2.n_accounts`` keeps the account count and
``supplier_identity_version`` the version used.

See docs/cluster-v2.md. Thresholds: ``services/clustering_v2/config.py``.

Build registry (D-125, D-170): a real run registers the build as ``building`` before the work
and ``ready`` after (``failed`` if it raises); the API never shows a ``building``/``failed``
build. Rebuilding the published build un-publishes it: re-score its winners and run
``publish_build --build <b>`` again. ``--dry-run`` registers nothing.
"""

from __future__ import annotations

import json
import logging
import time
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone
from django.utils.dateparse import parse_datetime

from saturation_engine.services import build_registry
from saturation_engine.services import supplier_identity as si
from saturation_engine.services.clustering_v2 import persist
from saturation_engine.services.clustering_v2.config import (
    ARBITER_V1,
    BANDS_CONFIGS,
    CLUSTER_CONFIGS,
    CLUSTER_V1,
    FAMILY_V1,
    SCORER_CONFIGS,
    SCORER_V1,
    merged,
)
from saturation_engine.services.clustering_v2.pipeline import BuildOptions, run_build


class Command(BaseCommand):
    help = "Build v2 PRODUCT/FAMILY clusters from candidate_pairs (bands + judge + average-linkage)."

    def add_arguments(self, parser):
        parser.add_argument("--build", required=True, help="build_version to write (e.g. cv2.1)")
        parser.add_argument("--no-judge", action="store_true", help="gray pairs stay undecided (pure baseline)")
        parser.add_argument("--judge-cache-only", action="store_true",
                            help="apply cached pair_judgments verdicts but make no new judge calls")
        parser.add_argument("--judge-budget-minutes", type=float, default=ARBITER_V1["budget_minutes"])
        parser.add_argument("--judge-max-pairs", type=int, default=None)
        parser.add_argument("--judge-text-model", default=None, help=f"default {ARBITER_V1['text_model']}")
        parser.add_argument("--judge-vision-model", default=None, help=f"default {ARBITER_V1['vision_model']}")
        parser.add_argument("--vision", action="store_true",
                            help="escalate unsure class-a pairs to the vision judge (off by default, D-015)")
        parser.add_argument("--judge-classes", default=",".join(ARBITER_V1["judge_classes"]),
                            help="priority classes to judge: a (touch <=2-supplier clusters) and/or b")
        parser.add_argument("--scorer-version", default=None,
                            help=f"pair_scores.model_version that decides the pairs still GRAY after rules, "
                                 f"judge and humans (default {SCORER_V1['model_version']}; D-147)")
        parser.add_argument("--no-scorer", action="store_true",
                            help="do not use the calibrated pair scorer (pure rules + judge build)")
        parser.add_argument("--scorer-accept", type=float, default=None,
                            help="p_same >= this -> SCORER_ACCEPT (default: the version's config, e.g. psb-v1 0.90)")
        parser.add_argument("--scorer-reject", type=float, default=None,
                            help="p_same < this -> SCORER_REJECT (default: the version's config, e.g. psb-v1 0.00378)")
        parser.add_argument("--bands", default="bands-v1", choices=sorted(BANDS_CONFIGS),
                            help="pair band rules (default bands-v1; bands-v2vt adopted in D-183; bands-v2, "
                                 "bands-v3 and bands-v4 are proposals, D-210 / D-330-D-331 / D-380)")
        parser.add_argument("--supplier-identity", default="auto",
                            help="count supplier identities of supplier_groups: auto (sg-v1 if it has rows, else "
                                 "accounts), none (accounts), or a version such as sg-v1 (must have rows; D-221)")
        parser.add_argument("--no-labels", action="store_true",
                            help="ignore the trusted labels (HUMAN/CLAUDE): signals only, to measure without "
                                 "circularity (H-221)")
        parser.add_argument("--cluster", default="cluster-v1", choices=sorted(CLUSTER_CONFIGS),
                            help="PRODUCT clustering config (default cluster-v1; cluster-v2 = + must-links of trusted "
                                 "SAME labels and judge SAME, proposal D-526; cluster-lab-* = linkage over observed "
                                 "pairs, measured and not adopted, D-527)")
        parser.add_argument("--cut", type=float, default=None, help=f"product cut (default {CLUSTER_V1['cut']})")
        parser.add_argument("--family-cut", type=float, default=None, help=f"default {FAMILY_V1['cut']}")
        parser.add_argument("--no-families", action="store_true")
        parser.add_argument("--no-variants", action="store_true", help="disable same-supplier variant attach")
        parser.add_argument("--limit-products", type=int, default=None, help="first N sellable listings (smoke)")
        parser.add_argument("--created-before", default=None,
                            help="catalogue snapshot: only listings with products.created_at <= this ISO datetime "
                                 "with offset (2026-09-25T13:05:00-05:00), e.g. the last vectorizer pass; later "
                                 "listings have no embeddings or pairs yet (H-270, D-240)")
        parser.add_argument("--pairs-build", default=None, help="candidate_pairs build_version (default: all)")
        parser.add_argument("--rebuild", action="store_true", help="delete ONLY this build's rows first")
        parser.add_argument("--dry-run", action="store_true", help="compute and summarise, write nothing")
        parser.add_argument("--summary-json", default=None, help="write the summary to this path")
        parser.add_argument("--merge-log", default=None, help="write the product merges (JSON lines)")

    def handle(self, *args, **opts):
        logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
        build = opts["build"].strip()
        if build == "demo":
            raise CommandError("the 'demo' build belongs to seed_v2_demo")
        if not build or len(build) > 32:  # clusters_v2 / build_registry: varchar(32); fail before the judge (H-198)
            raise CommandError(f"--build must have 1..32 characters, got {len(build)}")
        if not opts["dry_run"] and not opts["rebuild"]:
            existing = persist.build_rows_exist(build)
            if any(existing.values()):
                raise CommandError(f"build {build!r} already has rows {existing}; use --rebuild")
        try:  # fail before the registry and the judge (an explicit version without rows is an error)
            si.resolve_version(opts["supplier_identity"])
        except si.IdentityUnavailable as exc:
            raise CommandError(str(exc)) from exc

        created_before = None
        if opts["created_before"]:
            created_before = parse_datetime(opts["created_before"].strip())
            if created_before is None:
                raise CommandError(f"--created-before: not an ISO datetime: {opts['created_before']!r}")
            if timezone.is_naive(created_before):  # TIME_ZONE is UTC here: a naive value would be ambiguous
                raise CommandError("--created-before needs a UTC offset, e.g. 2026-09-25T13:05:00-05:00")

        t0 = time.perf_counter()

        def say(msg: str) -> None:
            self.stdout.write(f"[{time.perf_counter() - t0:7.1f}s] {msg}")
            self.stdout.flush()

        classes = [c.strip() for c in opts["judge_classes"].split(",") if c.strip()]
        options = BuildOptions(
            build_version=build,
            use_judge=not opts["no_judge"],
            judge_budget_minutes=opts["judge_budget_minutes"],
            judge_max_pairs=opts["judge_max_pairs"],
            judge_cache_only=opts["judge_cache_only"],
            vision=opts["vision"],
            cut=opts["cut"],
            limit_products=opts["limit_products"],
            created_before=created_before,
            pairs_build=opts["pairs_build"],
            text_model=opts["judge_text_model"],
            vision_model=opts["judge_vision_model"],
            families=not opts["no_families"],
            use_labels=not opts["no_labels"],
            supplier_identity=opts["supplier_identity"],
            bands_cfg=merged(BANDS_CONFIGS[opts["bands"]]),
            cluster_cfg=merged(CLUSTER_CONFIGS[opts["cluster"]], variant_attach=False if opts["no_variants"] else None),
            family_cfg=merged(FAMILY_V1, cut=opts["family_cut"]),
            arbiter_cfg=merged(ARBITER_V1, judge_classes=classes),
            scorer_cfg=merged(SCORER_CONFIGS.get(opts["scorer_version"] or SCORER_V1["model_version"], SCORER_V1),
                              model_version=opts["scorer_version"], accept=opts["scorer_accept"],
                              reject=opts["scorer_reject"], enabled=False if opts["no_scorer"] else None),
        )
        if options.arbiter_cfg.get("text_model") == "gemma3:4b" and not opts["judge_text_model"]:
            raise CommandError("gemma3:4b cannot be the gray-zone judge (D-015)")
        if opts["dry_run"]:
            self._build(build, options, opts, say, t0)
            return
        # committed before the heavy work: a crash (or kill) leaves the build hidden, never half-shown
        state = build_registry.mark_building(build)
        if state["was_published"]:
            say(f"AVISO: {build} era el build publicado; queda sin publicar hasta que corra "
                f"score_winners_v2 --build {build} y publish_build --build {build}")
        try:
            summary = self._build(build, options, opts, say, t0)
        except BaseException as exc:
            build_registry.mark_failed(build, f"{type(exc).__name__}: {exc}")
            raise
        build_registry.mark_ready(build, {
            "pairs_build": summary.get("pairs_build"), "options": summary.get("options"),
            "written": summary.get("written"), "consistency": summary.get("consistency"),
            "seconds": summary["timings_s"].get("command_total"),
            # the scorer thresholds the build used (H-278: reports read them from here)
            "scorer_config": (summary.get("config") or {}).get("scorer"),
        })
        say(f"build_registry: {build} -> ready (publíquelo con: py manage.py publish_build --build {build})")

    def _build(self, build, options, opts, say, t0) -> dict:
        res = run_build(options, progress=say)
        summary = res.summary

        if opts["merge_log"]:
            path = Path(opts["merge_log"])
            path.parent.mkdir(parents=True, exist_ok=True)
            pids = res.catalog.pids
            with path.open("w", encoding="utf-8") as fh:
                for a, b, link, size in res.partition.merges:
                    fh.write(json.dumps({"a": int(pids[a]), "b": int(pids[b]), "link": round(float(link), 4),
                                         "size": int(size)}) + "\n")
            say(f"merges -> {path} ({len(res.partition.merges)})")

        if not opts["dry_run"]:
            t_w = time.perf_counter()
            written = persist.persist_build(build, res.catalog, res.pairs, res.decisions, res.clusters,
                                            res.families, rebuild=opts["rebuild"], progress=say)
            summary["written"] = written
            summary["timings_s"]["persist"] = round(time.perf_counter() - t_w, 2)
            summary["consistency"] = persist.consistency_check(
                build, (summary.get("supplier_identity") or {}).get("version"))
            say(f"[persistir] {written} ; verificación SQL {summary['consistency']}")
        summary["timings_s"]["command_total"] = round(time.perf_counter() - t0, 2)

        self._print_summary(summary)
        if opts["summary_json"]:
            path = Path(opts["summary_json"])
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(summary, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
            say(f"resumen -> {path}")
        return summary

    def _print_summary(self, s: dict) -> None:
        c = s["clusters"]
        w = self.stdout.write
        w("")
        w(f"=== build_clusters_v2 {s['build_version']} — resumen ===")
        w(f"universo: {s['universe']['n_products']:,} listings; pares: {s['universe']['n_pairs']:,}")
        w(f"bandas: {s['options'].get('bands_version')}; etiquetas de confianza: "
          f"{'sí' if s['options'].get('use_labels', True) else 'no (--no-labels)'}")
        w(f"bandas iniciales (entre proveedores): {s['bands_initial']['cross_supplier_band']}")
        w(f"bandas finales (entre proveedores):   {s['bands_final']['cross_supplier_band']}")
        j = s["judge"]
        if j.get("live"):
            lv = j["live"]
            w(f"juez: {lv['n_text_pairs']} pares texto ({lv['n_batches']} lotes, {lv['n_cached_hits']} en caché), "
              f"{lv['n_vision']} visión; s/par {lv['text_s_per_pair']}; parada {lv['stopped']}; "
              f"cambios {j.get('live_changes')}")
        elif j.get("enabled"):
            w(f"juez: sin llamadas en vivo ({j.get('unavailable') or 'solo caché'}); caché {j.get('cache_applied')}")
        else:
            w("juez: desactivado (--no-judge)")
        sc = s.get("scorer") or {}
        if sc.get("applied"):
            a = sc["applied"]
            w(f"scorer {sc['model_version']} (ACCEPT p >= {sc['accept']}, REJECT p < {sc['reject']}): "
              f"{sc['n_matched']:,} pares con p_same; grises {a['gray_before']:,} -> ACCEPT {a['accept']:,}, "
              f"REJECT {a['reject']:,}, siguen GRAY {a['gray_after']:,}")
        elif sc.get("enabled"):
            w(f"scorer {sc.get('model_version')}: sin filas en pair_scores (no aplicado)")
        else:
            w("scorer: desactivado (--no-scorer)")
        w(f"clústeres PRODUCT: {c['n_clusters']:,} ({c['n_singletons']:,} singletons, "
          f"{c['n_multi_supplier']:,} con >=2 proveedores cubriendo {c['products_in_multi_supplier']:,} productos)")
        w(f"tamaño: máx {c['max_size']}, p99 (multi) {c['p99_size_multi']:.1f}; hist {c['size_hist']}")
        ident = s.get("supplier_identity") or {}
        if ident.get("version"):
            w(f"identidad de proveedor: {ident['version']} ({ident.get('accounts_in_universe', 0):,} cuentas -> "
              f"{ident.get('identities_in_universe', 0):,} identidades); clústeres con menos identidades que cuentas "
              f"{c.get('clusters_fewer_identities_than_accounts', 0):,}, de ellos pasan a <= 2 "
              f"{c.get('clusters_le2_only_by_identity', 0):,}")
        else:
            w("identidad de proveedor: ninguna (n_suppliers = cuentas)")
        w(f"proveedores: máx {c['max_suppliers']}; hist {c['suppliers_hist']}")
        w(f"tiers (clústeres): {c['tier_clusters']}")
        w(f"pureza (multi): {c['purity_multi']}; listados/proveedor {c['listings_per_supplier_multi']}")
        w(f"variantes mismo proveedor: {c['partition']['n_variant_attached']} adjuntadas, "
          f"{c['partition']['n_variant_grouped']} agrupadas; vetos bloqueados {c['partition']['n_veto_blocked']}; "
          f"componente conexa ACCEPT máx {c['partition']['accept_graph_max_component']}")
        ml = c["partition"].get("must_link")
        if ml:  # D-526
            w(f"uniones obligatorias ({ml['mode']}): {ml['pairs']:,} pares, {ml['merged']:,} fusiones, "
              f"{ml['already_together']:,} ya juntos, bloqueadas por veto {ml['veto_blocked']:,} y por tamaño "
              f"{ml['size_blocked']:,}")
        lk = c["partition"].get("linkage") or {}
        if lk.get("denominator", "all") != "all":  # D-527 (laboratorio)
            w(f"enlace: denominador {lk['denominator']} ({lk.get('observed_bands')}, cobertura mín. "
              f"{lk.get('min_coverage')})")
        f = s["families"]
        if not f.get("skipped"):
            w(f"familias: {f['n_families']:,} {f['families_by_source']}; clústeres en familia "
              f"{f['product_clusters_in_family']:,}")
        w(f"tiempos (s): {s['timings_s']}")
