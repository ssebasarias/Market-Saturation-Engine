"""Score the PRODUCT clusters of a v2 build and upsert ``WinnerV2`` (plan-v2 phase 4).

    py manage.py score_winners_v2 --build cv2.1
    py manage.py score_winners_v2 --build cv2.1 --alpha 0.10 --pi 1.0 --min-listings 1 --rebuild
    py manage.py score_winners_v2 --build demo --dry-run --json-out summary.json
    py manage.py score_winners_v2 --build cv2.2 --no-pair-scores --dry-run   # q per tier only
    py manage.py score_winners_v2 --build cv2.3 --supplier-identity sg-v1 --dry-run   # identities on an old build
    py manage.py score_winners_v2 --build cv2.5 --ranking ranking-v2       # score + value gate and rank_v2
    py manage.py score_winners_v2 --build cv2.3 --ranking ranking-v2 --ranking-only   # only the ranking-v2 columns
    py manage.py score_winners_v2 --build cv2.8 --ranking ranking-v3 --ranking-only   # D-393: absolute-margin gate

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

``--ranking`` (D-230, ``docs/winners-v2.md`` §12): ``ranking-v1`` (default) is the behaviour of every build so far and
leaves the ranking-v2 columns NULL (a rescore invalidates them); ``ranking-v2`` also writes ``is_deliverable``,
``winner_score_v2``, ``rank_v2``, ``ranking_version`` and ``ranking_breakdown`` (value gate + value-aware order over the
candidates). ``--ranking-only`` does not rescore: it reads the persisted ``WinnerV2`` rows of the build
(``is_candidate``, ``p_low_saturation``) and writes **only** those five columns: the way to rank a published build
without changing its v1 ``rank``, ``winner_score``, ``is_candidate`` or ``verification_status``.
"""

from __future__ import annotations

import json
import time
from collections import Counter

from django.core.management.base import BaseCommand, CommandError

from saturation_engine.models import ClusterV2, WinnerV2
from saturation_engine.services import build_registry
from saturation_engine.services import supplier_identity as si
from saturation_engine.services.winners_v2 import config as wconfig
from saturation_engine.services.winners_v2 import ranking as rk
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
        parser.add_argument("--q-logit-shift", type=float, default=None,
                            help="recalibrate the p_same of pending gray pairs as q: sigmoid(logit(p) + shift) "
                                 "(default 0 = stored p_same; +1.73 = ps2 recalibrated on the probability sample of "
                                 "CLAUDE labels, D-190 (3) / E1)")
        parser.add_argument("--no-pair-scores", action="store_true",
                            help="q of every pending gray pair from its tier (wv2.2 behaviour)")
        parser.add_argument("--no-label-overlay", action="store_true",
                            help="do not lay the HUMAN/CLAUDE labels of pair_labels over the decisions build "
                                 "(only the verdicts the build recorded, as wv2.3; D-321)")
        parser.add_argument("--supplier-identity", default="build",
                            help="count supplier identities: build (default: the version the clusterizer recorded "
                                 "in the build; accounts for builds before 0023), auto, none, or a version (sg-v1)")
        parser.add_argument("--ranking", choices=sorted(rk.RANKINGS), default=rk.RANKING_V1,
                            help="ranking-v1 (default: v1 rank only; the ranking-v2 columns are left NULL), "
                                 "ranking-v2 (also the value gate is_deliverable, winner_score_v2 and rank_v2), "
                                 "ranking-v2m (ranking-v2 whose sin_foto rule also excludes placeholder main photos, "
                                 "D-332) or ranking-v3 (ranking-v2m without a supplier-price floor, with an "
                                 "absolute-margin floor of 20,000 COP instead; D-393)")
        parser.add_argument("--ranking-only", action="store_true",
                            help="with --ranking ranking-v2: do not rescore; rank the persisted WinnerV2 rows of the "
                                 "build and write only the ranking-v2 columns")
        parser.add_argument("--rebuild", action="store_true", help="delete the build's WinnerV2 rows first")
        parser.add_argument("--dry-run", action="store_true", help="score and print, do not write")
        parser.add_argument("--json-out", default=None, help="write the run summary as JSON here")

    def handle(self, *args, **opts):
        build = opts["build"]
        if not ClusterV2.objects.filter(build_version=build, level=ClusterV2.LEVEL_PRODUCT).exists():
            raise CommandError(f"no PRODUCT clusters with build_version={build!r}")
        ranking_cfg = rk.get_ranking(opts["ranking"])
        if opts["ranking_only"]:
            if ranking_cfg is None:
                raise CommandError("--ranking-only needs --ranking ranking-v2")
            if opts["rebuild"]:
                raise CommandError("--ranking-only does not rescore: --rebuild makes no sense with it")
            return self._ranking_only(build, ranking_cfg, opts)
        cfg = wconfig.merged(alpha=opts["alpha"], pi=opts["pi"], min_listings=opts["min_listings"],
                             error_model=opts["error_model"], lam=opts["lam"],
                             lfdr_max=opts["lfdr_max"], pair_scores_version=opts["pair_scores_version"],
                             use_pair_scores=False if opts["no_pair_scores"] else None,
                             q_gray_logit_shift=opts["q_logit_shift"],
                             label_overlay=False if opts["no_label_overlay"] else None)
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
        if ranking_cfg is not None:
            t3 = time.monotonic()
            rows = self._rank([rk.RankInput(r.cluster_id, r.is_candidate, r.p_low) for r in result.rows],
                              build, ranking_cfg)
            summary["ranking"] = self._ranking_summary(rows, ranking_cfg)
            summary["timing_s"]["ranking"] = round(time.monotonic() - t3, 2)
        else:
            rows = None
            summary["ranking"] = {"version": rk.RANKING_V1}
        if opts["dry_run"]:
            summary["written"] = None
        else:
            summary["written"] = persist(result, rebuild=opts["rebuild"])
            if rows is not None:
                summary["ranking"]["written"] = rk.persist_ranking(build, rows, ranking_cfg["version"])
            else:  # a v1 rescore invalidates the ranking-v2 columns of the build
                summary["ranking"]["cleared"] = rk.clear_ranking(build)
            summary["timing_s"]["persist"] = round(time.monotonic() - t2, 2)
            ps = summary.get("pair_scores") or {}
            reg = build_registry.record_winners(build, {
                "model_version": cfg["version"], "alpha": cfg["alpha"], "candidates": summary.get("candidates"),
                "supplier_identity_version": summary.get("supplier_identity_version"),
                "naive_winners": summary.get("naive_winners"), "fdr": summary.get("fdr"),
                "written": summary["written"], "label_overlay": summary.get("label_overlay"),
                "candidates_by_basis": summary.get("candidates_by_basis"),
                "ranking": {k: summary["ranking"].get(k) for k in ("version", "deliverable", "excluded_by", "written")
                            if k in summary["ranking"]},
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

    # ── ranking-v2 ─────────────────────────────────────────────────────────
    def _rank(self, inputs: list, build: str, cfg: dict) -> list:
        cand_ids = [i.cluster_id for i in inputs if i.is_candidate]
        feats = rk.load_value_features(build, cand_ids, cfg)
        unclassified = sum(1 for f in feats.values() for x in f.eligible_listings if x.hygiene_version is None)
        if unclassified:
            self.stdout.write(self.style.WARNING(
                f"  WARNING {unclassified:,} sellable listings of the candidates have no hygiene_version: their "
                f"listing_kind was never classified (run normalize_products --only-missing)"))
        return rk.rank_build(inputs, feats, cfg)

    @staticmethod
    def _ranking_summary(rows: list, cfg: dict) -> dict:
        cands = [r for r in rows if r.breakdown.get("candidate")]
        excluded = Counter(x for r in cands for x in r.breakdown.get("gate", {}).get("failed", []))
        only = Counter(r.breakdown["gate"]["failed"][0] for r in cands
                       if len(r.breakdown.get("gate", {}).get("failed", [])) == 1)
        top = sorted((r for r in rows if r.is_deliverable), key=lambda r: r.rank_v2)[:10]
        values = [r.breakdown.get("gate", {}).get("values") or {} for r in cands]
        return {
            "version": cfg["version"], "candidates": len(cands),
            "deliverable": sum(1 for r in cands if r.is_deliverable),
            "excluded_by": dict(sorted(excluded.items())), "excluded_only_by": dict(sorted(only.items())),
            # D-332: candidates with a placeholder main photo in some listing / in every listing with a URL
            "photo_placeholder": {
                "candidates_with_placeholder_listing": sum(1 for v in values if v.get("photo_placeholders")),
                "candidates_all_placeholder": sum(1 for v in values if v.get("photo_status") == rk.PHOTO_PLACEHOLDER),
                "counted_by_gate": bool(cfg["gate"].get("exclude_placeholder_photo")),
            },
            "gate": cfg["gate"], "order": cfg["order"],
            "top10": [{"rank_v2": r.rank_v2, "cluster_id": r.cluster_id, "winner_score_v2": r.winner_score_v2,
                       "sale_price": r.breakdown["gate"]["values"]["sale_price"],
                       "margin_bounded": r.breakdown["order"]["margin_bounded"],
                       "established": r.breakdown["order"]["established"]} for r in top],
        }

    def _ranking_only(self, build: str, cfg: dict, opts: dict) -> None:
        t0 = time.monotonic()
        winners = list(WinnerV2.objects.filter(cluster__build_version=build, cluster__level=ClusterV2.LEVEL_PRODUCT)
                       .values_list("cluster_id", "is_candidate", "p_low_saturation"))
        if not winners:
            raise CommandError(f"build {build!r} has no WinnerV2 rows: run score_winners_v2 first")
        rows = self._rank([rk.RankInput(c, bool(ic), p) for c, ic, p in winners], build, cfg)
        summary = {"build": build, "mode": "ranking-only", "ranking": self._ranking_summary(rows, cfg),
                   "timing_s": {"rank": round(time.monotonic() - t0, 2)}}
        if opts["dry_run"]:
            summary["written"] = None
        else:
            t1 = time.monotonic()
            summary["written"] = {"ranking": rk.persist_ranking(build, rows, cfg["version"])}
            summary["timing_s"]["persist"] = round(time.monotonic() - t1, 2)
        self.stdout.write(json.dumps(summary, ensure_ascii=False, indent=2, default=str))
        if opts["json_out"]:
            with open(opts["json_out"], "w", encoding="utf-8") as fh:
                json.dump(summary, fh, ensure_ascii=False, indent=2, default=str)
        r = summary["ranking"]
        self.stdout.write(self.style.SUCCESS(
            f"build {build}: {r['deliverable']} deliverable of {r['candidates']} candidates ({cfg['version']}; "
            f"only the ranking columns {'computed' if opts['dry_run'] else 'written'})"))
