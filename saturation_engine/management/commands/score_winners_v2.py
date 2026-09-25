"""Score the PRODUCT clusters of a v2 build and upsert ``WinnerV2`` (plan-v2 phase 4).

    py manage.py score_winners_v2 --build cv2.1
    py manage.py score_winners_v2 --build cv2.1 --alpha 0.10 --pi 1.0 --min-listings 1 --rebuild
    py manage.py score_winners_v2 --build demo --dry-run --json-out summary.json
    py manage.py score_winners_v2 --build cv2.2 --no-pair-scores --dry-run   # q per tier only
    py manage.py score_winners_v2 --build cv2.3 --supplier-identity sg-v1 --dry-run   # identities on an old build

For every PRODUCT cluster: recount distinct active sellable suppliers
(the rule of ``saturation_metrics.distinct_active_suppliers``; supplier identities of
``supplier_groups`` when the build counted them, ``--supplier-identity``, D-221), margin, posterior of the
true supplier count, ``p_low_saturation`` = P(S <= 2), ``s_upper90``,
conservative bound, ``winner_score``, verification status, Bayesian-FDR
``is_candidate`` (at ``--alpha``, only clusters with <= 2 suppliers, sellable,
not REJECTED), ``rank`` among candidates and ``ClusterV2.competition_tier``.
Idempotent: one ``WinnerV2`` per cluster, updated in place (``--rebuild``
deletes the build's rows first). The ``q`` of a pending gray pair is its calibrated
``p_same`` of ``pair_scores`` when it has one (D-148; ``--no-pair-scores`` turns it off).
A real run records the scored winners in ``build_registry.summary["winners"]`` (D-170);
publishing the build is a separate step (``publish_build``). See ``docs/winners-v2.md``.
"""

from __future__ import annotations

import json
import time

from django.core.management.base import BaseCommand, CommandError

from saturation_engine.models import ClusterV2
from saturation_engine.services import build_registry
from saturation_engine.services import supplier_identity as si
from saturation_engine.services.winners_v2 import config as wconfig
from saturation_engine.services.winners_v2.pair_scores import attach_pair_scores
from saturation_engine.services.winners_v2.scoring import load_build, persist, score_build


class Command(BaseCommand):
    help = "Bayesian winner scoring v2 for the PRODUCT clusters of a build (writes WinnerV2)."

    def add_arguments(self, parser):
        parser.add_argument("--build", required=True, help="clusters_v2.build_version to score")
        parser.add_argument("--alpha", type=float, default=None, help="Bayesian FDR level (default 0.10)")
        parser.add_argument("--pi", type=float, default=None,
                            help="sampling fraction of the Dropi catalogue (default 1.0 = inside the snapshot)")
        parser.add_argument("--min-listings", type=int, default=None, help="minimum sellable listings (default 1)")
        parser.add_argument("--lam", type=float, default=None,
                            help="force a constant expected number of intruder suppliers per cluster "
                                 "(default: intruder_rate * mean(k - 1))")
        parser.add_argument("--lfdr-max", type=float, default=None,
                            help="cap on each candidate's local fdr 1 - p_low (default 2*alpha; 1.0 = pure FDR)")
        parser.add_argument("--error-model", choices=["explicit", "rho"], default=None,
                            help="explicit pending units (default) or the rho-only shortcut")
        parser.add_argument("--decisions-build", default=None,
                            help="pair_decisions.build_version to read (default: same build, else the latest)")
        parser.add_argument("--prior-source", choices=["auto", "build", "title_core"], default="auto",
                            help="counts used to fit the prior (auto: the build if it has >= 200 clusters)")
        parser.add_argument("--pair-scores-version", default=None,
                            help="pair_scores.model_version whose p_same is the q of a pending gray pair "
                                 f"(default {wconfig.WINNERS_V1['pair_scores_version']}; D-148)")
        parser.add_argument("--no-pair-scores", action="store_true",
                            help="q of every pending gray pair from its tier (wv2.2 behaviour)")
        parser.add_argument("--supplier-identity", default="build",
                            help="count supplier identities: build (default: the version the clusterizer recorded "
                                 "in the build; accounts for builds before 0023), auto, none, or a version (sg-v1)")
        parser.add_argument("--rebuild", action="store_true", help="delete the build's WinnerV2 rows first")
        parser.add_argument("--dry-run", action="store_true", help="score and print, do not write")
        parser.add_argument("--json-out", default=None, help="write the run summary as JSON here")

    def handle(self, *args, **opts):
        build = opts["build"]
        if not ClusterV2.objects.filter(build_version=build, level=ClusterV2.LEVEL_PRODUCT).exists():
            raise CommandError(f"no PRODUCT clusters with build_version={build!r}")
        cfg = wconfig.merged(alpha=opts["alpha"], pi=opts["pi"], min_listings=opts["min_listings"],
                             error_model=opts["error_model"], lam=opts["lam"],
                             lfdr_max=opts["lfdr_max"], pair_scores_version=opts["pair_scores_version"],
                             use_pair_scores=False if opts["no_pair_scores"] else None)
        if not 0.0 < cfg["pi"] <= 1.0:
            raise CommandError("--pi must be in (0, 1]")
        if not 0.0 < cfg["alpha"] < 1.0:
            raise CommandError("--alpha must be in (0, 1)")

        t0 = time.monotonic()
        try:
            data = load_build(build, decisions_build=opts["decisions_build"], cfg=cfg,
                              prior_source=opts["prior_source"], progress=lambda m: self.stdout.write(f"  {m}"),
                              supplier_identity=opts["supplier_identity"])
        except si.IdentityUnavailable as exc:
            raise CommandError(str(exc)) from exc
        ps_info = attach_pair_scores(data, cfg)
        if ps_info.get("enabled"):
            self.stdout.write(
                f"  pair_scores {ps_info['model_version']}: {ps_info.get('n_with_score', 0):,} of "
                f"{ps_info.get('n_evidence_pairs', 0):,} evidence pairs scored; pending gray pairs "
                f"{ps_info.get('n_gray_pending_with_score', 0):,}/{ps_info.get('n_gray_pending', 0):,} with p_same"
                + (f"; {ps_info['n_rows_other_features']:,} rows of another features_version ignored"
                   if ps_info.get("n_rows_other_features") else ""))
            if ps_info.get("provenance_warning"):
                self.stdout.write(self.style.WARNING(f"  WARNING {ps_info['provenance_warning']}"))
        t1 = time.monotonic()
        result = score_build(data, cfg)
        t2 = time.monotonic()
        summary = result.summary()
        summary["timing_s"] = {"load": round(t1 - t0, 2), "score": round(t2 - t1, 2)}
        summary["pair_scores"] = ps_info
        summary["model_version"] = cfg["version"]
        for m in data.recount_mismatches[:20]:
            self.stdout.write(self.style.WARNING(
                f"  recount cluster {m['cluster_id']}: stored {m['stored']} -> {m['recount']}"))
        if opts["dry_run"]:
            summary["written"] = None
        else:
            summary["written"] = persist(result, rebuild=opts["rebuild"])
            summary["timing_s"]["persist"] = round(time.monotonic() - t2, 2)
            ps = summary.get("pair_scores") or {}
            reg = build_registry.record_winners(build, {
                "model_version": cfg["version"], "alpha": cfg["alpha"], "candidates": summary.get("candidates"),
                "supplier_identity_version": summary.get("supplier_identity_version"),
                "naive_winners": summary.get("naive_winners"), "fdr": summary.get("fdr"),
                "written": summary["written"],
                "pair_scores": {k: ps.get(k) for k in (
                    "enabled", "model_version", "n_with_score", "n_gray_pending_with_score",
                    "n_rows_other_pairs_build", "n_rows_unknown_pairs_build", "pairs_builds_current") if k in ps},
            })
            if reg.get("status") in ("building", "failed"):
                self.stdout.write(self.style.WARNING(
                    f"  WARNING build {build} está '{reg['status']}' en build_registry: la API no lo mostrará"))
        top = sorted((r for r in result.rows if r.is_candidate), key=lambda r: r.rank)[:10]
        summary["top10"] = [
            {"rank": r.rank, "cluster_id": r.cluster_id, "title": r.canonical_title, "n_suppliers": r.k,
             "n_accounts": r.n_accounts,
             "p_low": round(r.p_low, 4), "p_low_lb": round(r.p_low_lb, 4), "status": r.status,
             "margin": None if r.margin is None else round(r.margin, 3), "score": round(r.winner_score, 4)}
            for r in top
        ]
        self.stdout.write(json.dumps(summary, ensure_ascii=False, indent=2, default=str))
        if opts["json_out"]:
            with open(opts["json_out"], "w", encoding="utf-8") as fh:
                json.dump(summary, fh, ensure_ascii=False, indent=2, default=str)
        self.stdout.write(self.style.SUCCESS(
            f"build {build}: {summary['candidates']} candidates of {summary['naive_winners']} clusters with "
            f"<= 2 suppliers (alpha {cfg['alpha']}, pi {cfg['pi']}, set FDR {summary['fdr']})"))
