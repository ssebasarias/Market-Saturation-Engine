"""Score the PRODUCT clusters of a v2 build and upsert ``WinnerV2`` (plan-v2 phase 4).

    py manage.py score_winners_v2 --build cv2.1
    py manage.py score_winners_v2 --build cv2.1 --alpha 0.10 --pi 1.0 --min-listings 1 --rebuild
    py manage.py score_winners_v2 --build demo --dry-run --json-out summary.json
    py manage.py score_winners_v2 --build cv2.2 --no-pair-scores --dry-run   # q per tier only
    py manage.py score_winners_v2 --build cv2.3 --supplier-identity sg-v1 --dry-run   # identities on an old build
    py manage.py score_winners_v2 --build cv2.5 --ranking ranking-v2       # score + value gate and rank_v2
    py manage.py score_winners_v2 --build cv2.3 --ranking ranking-v2 --ranking-only   # only the ranking-v2 columns
    py manage.py score_winners_v2 --build cv2.8 --ranking ranking-v3 --ranking-only   # D-393: absolute-margin gate
    py manage.py score_winners_v2 --build cv2.8 --ranking ranking-v4 --ranking-only   # D-472 (a): cost, no suggested
    py manage.py score_winners_v2 --build cv2.8 --explorer-only --explorer-gate ranking-v4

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

``--explorer`` / ``--explorer-only`` (saturation explorer ``sat-v1``, D-420…D-429, ``docs/winners-v2.md`` §14): P(S ≤ m)
for m = 1…4, one nested view per m (the v1 FDR with P(S ≤ m); m = 2 = the v1 candidates) and the value gate on every
cluster with k ≤ 4. ``--explorer`` computes it from the scoring run; ``--explorer-only`` does not rescore: it rebuilds
each posterior from the persisted ``breakdown`` (re-scoring with today's evidence only the clusters whose stored
pending units were truncated and that could still enter a view) and writes **only** the explorer columns. A real v1
rescore without ``--explorer`` clears them (they would describe another scoring).

``--ranking`` (D-230, ``docs/winners-v2.md`` §12): ``ranking-v1`` (default) is the behaviour of every build so far and
leaves the ranking-v2 columns NULL (a rescore invalidates them); ``ranking-v2`` also writes ``is_deliverable``,
``winner_score_v2``, ``rank_v2``, ``ranking_version`` and ``ranking_breakdown`` (value gate + value-aware order over the
candidates). ``--ranking-only`` does not rescore: it reads the persisted ``WinnerV2`` rows of the build
(``is_candidate``, ``p_low_saturation``) and writes **only** those five columns: the way to rank a published build
without changing its v1 ``rank``, ``winner_score``, ``is_candidate`` or ``verification_status``. ``ranking-v3`` only
(D-468): inside the same ``winner_score_v2``, ties break first by the cluster's private-inventory demand (rotation,
then distinct dropshippers holding it) before ``p_low``; one extra read-only query per build (not per cluster).
``ranking-v4`` (D-472 (a), ``docs/winners-v2.md`` §12.10) never reads the supplier's suggested price: cost gate and
price position among same-type products (title neighbours of ``candidate_pairs``), demand as a fifth signal and the
v3 tie-break; its features load the peers and the demand in chunks (read-only). ``ranking-v4f`` (D-545, proposal) is
``ranking-v4`` whose ``sin_foto`` rule also excludes clusters whose listings have no real photo of the product (logo,
«PRIVADO», screenshot; ``photo_content``, filled by ``mark_photo_content``).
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
from saturation_engine.services.winners_v2 import explorer as ex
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
                                 "D-332), ranking-v3 (ranking-v2m without a supplier-price floor, with an "
                                 "absolute-margin floor of 20,000 COP instead; D-393) or ranking-v4 (value by cost "
                                 "and price position among same-type products, never the suggested price; D-472) or "
                                 "ranking-v4f (ranking-v4 whose sin_foto rule also excludes listings without a real "
                                 "photo of the product: logo, PRIVADO, screenshot; photo_content, D-545)")
        parser.add_argument("--ranking-only", action="store_true",
                            help="with --ranking ranking-v2: do not rescore; rank the persisted WinnerV2 rows of the "
                                 "build and write only the ranking-v2 columns")
        parser.add_argument("--explorer", action="store_true",
                            help="also compute the saturation explorer sat-v1 (P(S <= m) for m = 1..4, nested views, "
                                 "value gate on every cluster with k <= 4) and write its columns (D-420)")
        parser.add_argument("--explorer-only", action="store_true",
                            help="do not rescore: compute the explorer from the persisted WinnerV2 rows of the build "
                                 "and write only its columns")
        parser.add_argument("--explorer-gate", choices=sorted(k for k, v in rk.RANKINGS.items() if v), default=None,
                            help="ranking whose value gate the explorer applies (default: --ranking if it has a gate, "
                                 f"else the build's stored ranking_version, else {ex.DEFAULT_GATE})")
        parser.add_argument("--explorer-no-reload", action="store_true",
                            help="--explorer-only: keep the upper bound of the clusters whose stored pending units were "
                                 "truncated (they enter no view) instead of re-scoring them")
        parser.add_argument("--explorer-top", type=int, default=10,
                            help="top clusters per view listed in the summary (default 10)")
        parser.add_argument("--rebuild", action="store_true", help="delete the build's WinnerV2 rows first")
        parser.add_argument("--dry-run", action="store_true", help="score and print, do not write")
        parser.add_argument("--json-out", default=None, help="write the run summary as JSON here")

    def handle(self, *args, **opts):
        build = opts["build"]
        if not ClusterV2.objects.filter(build_version=build, level=ClusterV2.LEVEL_PRODUCT).exists():
            raise CommandError(f"no PRODUCT clusters with build_version={build!r}")
        ranking_cfg = rk.get_ranking(opts["ranking"])
        if opts["explorer_only"]:
            if opts["ranking_only"] or opts["rebuild"] or opts["explorer"]:
                raise CommandError("--explorer-only does not rescore: use it without --ranking-only, --rebuild, "
                                   "--explorer")
            return self._explorer_only(build, opts)
        if opts["explorer"] and opts["ranking_only"]:
            raise CommandError("--ranking-only does not rescore: use --explorer-only for the explorer")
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
        feats_cache: dict = {}
        if ranking_cfg is not None:
            t3 = time.monotonic()
            rows = self._rank([rk.RankInput(r.cluster_id, r.is_candidate, r.p_low) for r in result.rows],
                              build, ranking_cfg, cache=feats_cache if opts["explorer"] else None)
            summary["ranking"] = self._ranking_summary(rows, ranking_cfg)
            summary["timing_s"]["ranking"] = round(time.monotonic() - t3, 2)
        else:
            rows = None
            summary["ranking"] = {"version": rk.RANKING_V1}
        xrows = None
        if opts["explorer"]:
            t4 = time.monotonic()
            gate_name = opts["explorer_gate"] or (ranking_cfg["version"] if ranking_cfg else ex.DEFAULT_GATE)
            gate_cfg = rk.get_ranking(gate_name)
            xrows = ex.rows_from_scores(result.rows)
            views = ex.select_views(xrows, alpha=float(cfg["alpha"]), lfdr_max=float(result.lfdr_max), anchor_m2=True)
            same_gate = rows is not None and gate_cfg["version"] == ranking_cfg["version"]
            gate_info = ex.attach_value(
                xrows, gate_cfg, stored={r.cluster_id: r.breakdown for r in rows} if same_gate else None,
                features_loader=self._features_loader(build, gate_cfg, feats_cache if same_gate else None),
                progress=lambda m: self.stdout.write(f"  {m}"))
            demand_info = ex.attach_demand(xrows, build)
            summary["explorer"] = {**ex.summarize(xrows, views, gate_cfg["order"]["lfdr_edges"],
                                                  top=opts["explorer_top"]), "gate": gate_info, "demand": demand_info}
            summary["timing_s"]["explorer"] = round(time.monotonic() - t4, 2)
        if opts["dry_run"]:
            summary["written"] = None
        else:
            summary["written"] = persist(result, rebuild=opts["rebuild"])
            if rows is not None:
                summary["ranking"]["written"] = rk.persist_ranking(build, rows, ranking_cfg["version"])
            else:  # a v1 rescore invalidates the ranking-v2 columns of the build
                summary["ranking"]["cleared"] = rk.clear_ranking(build)
            if xrows is not None:
                summary["explorer"]["written"] = ex.persist_explorer(build, xrows)
            else:  # ... and the explorer columns (D-420)
                summary["explorer_cleared"] = ex.clear_explorer(build)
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
                "explorer": None if xrows is None else ex.registry_summary(summary["explorer"]),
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
    def _rank(self, inputs: list, build: str, cfg: dict, cache: dict | None = None) -> list:
        cand_ids = [i.cluster_id for i in inputs if i.is_candidate]
        feats = rk.load_value_features(build, cand_ids, cfg)
        if cache is not None:
            cache.update(feats)
        unclassified = sum(1 for f in feats.values() for x in f.eligible_listings if x.hygiene_version is None)
        if unclassified:
            self.stdout.write(self.style.WARNING(
                f"  WARNING {unclassified:,} sellable listings of the candidates have no hygiene_version: their "
                f"listing_kind was never classified (run normalize_products --only-missing)"))
        # ranking-v3 only (D-468): demand tie_break, one extra query for the whole build (not per cluster); every
        # other ranking ignores it (rk.rank_build only reads demand when cfg["version"] == RANKING_V3).
        demand = rk.load_demand_features(build, cand_ids) if cfg["version"] == rk.RANKING_V3 else None
        return rk.rank_build(inputs, feats, cfg, demand=demand)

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
                       "margin_bounded": r.breakdown["order"].get("margin_bounded"),
                       # ranking-v4 (D-472 (a)): price position among same-type products
                       **({"price_position": r.breakdown["order"].get("price_position"),
                           "n_peers": r.breakdown["order"].get("n_peers")}
                          if r.breakdown["order"].get("value") == "price_position" else {}),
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

    # ── saturation explorer (sat-v1, D-420) ─────────────────────────────────
    @staticmethod
    def _features_loader(build: str, gate_cfg: dict, cache: dict | None = None):
        def load(ids: list[int]) -> dict:
            have = {i: cache[i] for i in ids if cache and i in cache}
            rest = [i for i in ids if i not in have]
            if rest:
                have.update(rk.load_value_features(build, rest, gate_cfg))
            return have
        return load

    def _explorer_only(self, build: str, opts: dict) -> None:
        def say(m):
            self.stdout.write(f"  {m}")

        t0 = time.monotonic()
        try:
            stored = ex.load_stored(build, progress=say)
        except ValueError as exc:
            raise CommandError(str(exc)) from exc
        params = stored["params"]
        if stored["params_distinct"] != 1:
            raise CommandError(f"build {build!r}: {stored['params_distinct']} distinct breakdown.params (a partial "
                               "rescore?): rescore the whole build with --explorer instead")
        model = ex.StoredModel.from_params(params)
        cfg = {"min_listings": int(params.get("min_listings", 1)),
               "price_min_cop": float(params.get("price_min_cop", 1000.0))}
        alpha = float(opts["alpha"] if opts["alpha"] is not None else params["alpha"])
        lfdr_max = float(opts["lfdr_max"] if opts["lfdr_max"] is not None else params["lfdr_max"])
        xrows, candidate_rb = [], {}
        for cid, bd, ic, p_low, rb, title, price_ok in stored.pop("rows"):
            r = ex.row_from_stored(cid, bd, is_candidate=ic, p_low_stored=p_low, model=model, cfg=cfg,
                                   price_ok=price_ok)
            r.title = title
            xrows.append(r)
            if ic and rb:
                candidate_rb[cid] = rb
        t1 = time.monotonic()
        say(f"posteriors rebuilt from breakdown in {t1 - t0:.1f} s: {dict(Counter(r.p_source for r in xrows))}")
        reload_info = {"enabled": not opts["explorer_no_reload"]}
        need = [r for r in xrows if r.p_source == ex.SRC_UPPER_BOUND and any(
            m != 2 and ex.eligibility(r, m, allow_bound=True) is None
            and (r.p_le.get(m) or 0.0) >= 1.0 - lfdr_max - 1e-12
            for m in ex.M_VALUES)]
        reload_info["truncated"] = sum(1 for r in xrows if r.p_source == ex.SRC_UPPER_BOUND)
        reload_info["could_enter_a_view"] = len(need)
        if need and not opts["explorer_no_reload"]:
            reload_info.update(self._reload(build, need, params, model, opts, say))
        reload_info["timing_s"] = round(time.monotonic() - t1, 2)
        views = ex.select_views(xrows, alpha=alpha, lfdr_max=lfdr_max, anchor_m2=True)
        stored_version = ex.stored_ranking_version(build)
        gate_name = opts["explorer_gate"] or stored_version or ex.DEFAULT_GATE
        gate_cfg = rk.get_ranking(gate_name)
        stored_rb = candidate_rb if gate_name == stored_version else None
        t2 = time.monotonic()
        gate_info = ex.attach_value(xrows, gate_cfg, stored=stored_rb,
                                    features_loader=self._features_loader(build, gate_cfg), progress=say)
        gate_info["timing_s"] = round(time.monotonic() - t2, 2)
        demand_info = ex.attach_demand(xrows, build)
        exact = [r for r in xrows if r.p_source == ex.SRC_BREAKDOWN and r.extra.get("p_low_stored") is not None]
        dmax = max((abs(r.extra["p_le2_rebuilt"] - r.extra["p_low_stored"]) for r in exact), default=None)
        summary = {
            "build": build, "mode": "explorer-only",
            "params_used": {"alpha": alpha, "lfdr_max": lfdr_max, **cfg, "pi": model.pi, "smax": model.smax,
                            "gate": gate_name},
            "rebuild_check": {"clusters_exact": len(exact), "max_abs_diff_p_le2_vs_stored": dmax},
            "reload": reload_info,
            "explorer": {**ex.summarize(xrows, views, gate_cfg["order"]["lfdr_edges"], top=opts["explorer_top"]),
                         "gate": gate_info, "demand": demand_info},
            "timing_s": {"total": round(time.monotonic() - t0, 2)},
        }
        if opts["dry_run"]:
            summary["written"] = None
        else:
            t3 = time.monotonic()
            summary["written"] = ex.persist_explorer(build, xrows)
            summary["timing_s"]["persist"] = round(time.monotonic() - t3, 2)
            build_registry.record_explorer(build, ex.registry_summary(summary["explorer"]))
        self.stdout.write(json.dumps(summary, ensure_ascii=False, indent=2, default=str))
        if opts["json_out"]:
            with open(opts["json_out"], "w", encoding="utf-8") as fh:
                json.dump(summary, fh, ensure_ascii=False, indent=2, default=str)
        by_m = summary["explorer"]["by_m"]
        self.stdout.write(self.style.SUCCESS(
            f"build {build}: explorer {ex.EXPLORER_VERSION} " + " · ".join(
                f"<={m}: {by_m[m]['view']} en vista, {by_m[m]['deliverable']} entregables" for m in ex.M_VALUES)
            + (" (dry-run)" if opts["dry_run"] else "")))

    def _reload(self, build: str, rows: list, params: dict, model, opts: dict, say) -> dict:
        """Re-score the truncated clusters with today's evidence and the build's pinned parameters."""
        reg = build_registry.get(build)
        reg_summary = (getattr(reg, "summary", None) or {}) if reg is not None else {}
        ps_version = opts["pair_scores_version"] or (((reg_summary.get("winners") or {}).get("pair_scores") or {})
                                                     .get("model_version"))
        cfg = wconfig.merged(
            pi=model.pi, alpha=params["alpha"], lfdr_max=params["lfdr_max"], lam=params["lam"],
            error_model=params["error_model"], rho_visual=params["rho_visual"], rho_text_only=params["rho_text_only"],
            min_listings=params["min_listings"], price_min_cop=params["price_min_cop"],
            q_gray_logit_shift=params.get("q_gray_logit_shift"), pair_scores_version=ps_version,
            label_overlay=params.get("label_overlay"), q_gray_tiers_override=params["q_gray_tiers"],
            q_accept_override=params["q_accept_unmerged"], q_judged_same=params.get("q_judged_same"),
            compute_p_low_lb=False, smax_k_cap=60)
        t0 = time.monotonic()
        data = load_build(build, decisions_build=params.get("evidence_build"), cfg=cfg,
                          supplier_identity=params.get("supplier_identity_version") or "none",
                          cluster_ids=[r.cluster_id for r in rows], progress=say)
        # only the rows of the sample's pairs (all of ps2 is 11.2 M rows: MemoryError on cv2.7 with the vectorizer
        # running, 22:52)
        attach_pair_scores(data, cfg, only_evidence_pairs=True)
        res = score_build(data, cfg, prior=model.prior)
        by_id = {r.cluster_id: r for r in rows}
        diffs, k_changed = [], 0
        for cs in res.rows:
            r = by_id.get(cs.cluster_id)
            if r is None or cs.p_le is None:
                continue
            stored_p2 = r.extra.get("p_low_stored")
            r.extra.update({"p_le2_reloaded": round(cs.p_le[2], 6), "k_reloaded": cs.k})
            k_changed += int(cs.k != r.k)
            r.p_le = dict(cs.p_le)
            if stored_p2 is not None:
                diffs.append(abs(cs.p_le[2] - float(stored_p2)))
                r.p_le[2] = float(stored_p2)  # the build's own P(S <= 2) stays the reference for m = 2
            r.s_ci90 = cs.s_ci90
            r.p_source = ex.SRC_RELOADED
            ex.monotone(r)
        diffs.sort()
        return {"reloaded": sum(1 for r in rows if r.p_source == ex.SRC_RELOADED), "pair_scores_version": ps_version,
                "k_changed_since_build": k_changed,
                "p_le2_abs_diff_vs_stored": None if not diffs else {
                    "median": round(diffs[len(diffs) // 2], 6), "p90": round(diffs[int(0.9 * (len(diffs) - 1))], 6),
                    "max": round(diffs[-1], 6)},
                "seconds": round(time.monotonic() - t0, 2)}
