"""Score every cross-supplier candidate pair with a trained scorer version -> ``pair_scores``.

    py manage.py score_candidate_pairs --version ps1
    py manage.py score_candidate_pairs --version ps1 --dry-run --summary-json out.json

Idempotent per version: the ``pair_scores`` rows of ``--version`` are replaced (one
transaction, COPY). ``candidate_pairs`` is only read. Every row records its provenance
(D-164, D-172): ``pairs_build_version`` (``--pairs-build``), ``features_hash`` and
``model_sha1``. See docs/pair-scorer-v2.md.
"""

from __future__ import annotations

import json
import logging
import time
from pathlib import Path

import numpy as np
from django.core.management.base import BaseCommand, CommandError

from saturation_engine.services.pair_scorer import features as F
from saturation_engine.services.pair_scorer import predict as P
from saturation_engine.services.pair_scorer import train as T


def score_in_chunks(pairs, products, scorer, chunk: int, say=lambda msg: None):
    """``P.score_pairs`` over the cross-supplier pairs, ``chunk`` rows at a time, same order and values.

    ``build_features`` of a frame with only cross-supplier pairs is per row (the pseudo-ranks only
    rewrite same-supplier rows) and ``Scorer.p_same`` is per row, so the chunks give the scores of a
    single call with a fraction of its peak memory (features, float32 copy and hashes of every pair).
    """
    import pandas as pd

    cross = np.flatnonzero(~pairs["same_supplier"].to_numpy(dtype=bool))
    if not chunk or chunk <= 0 or len(cross) <= chunk:
        return P.score_pairs(pairs, products, scorer)
    parts = []
    for start in range(0, len(cross), chunk):
        parts.append(P.score_pairs(pairs.iloc[cross[start:start + chunk]], products, scorer))
        say(f"puntuados {min(start + chunk, len(cross)):,} de {len(cross):,} pares entre proveedores")
    return pd.concat(parts, ignore_index=True)


class Command(BaseCommand):
    help = "Write P(same product) of every cross-supplier candidate pair to pair_scores."

    def create_parser(self, prog_name, subcommand, **kwargs):
        # the brief's CLI is ``--version <v>``: let it replace Django's own --version flag
        kwargs.setdefault("conflict_handler", "resolve")
        return super().create_parser(prog_name, subcommand, **kwargs)

    def add_arguments(self, parser):
        parser.add_argument("--version", required=True, help="scorer version trained by train_pair_scorer")
        parser.add_argument("--pairs-build", default="rv2.1",
                            help="candidate_pairs build_version (the --build-version of build_candidate_pairs)")
        parser.add_argument("--model-dir", default=None, help="default models/pair_scorer/<version>")
        parser.add_argument("--dry-run", action="store_true", help="score and summarise, write nothing")
        parser.add_argument("--summary-json", default=None, help="write the summary to this path")
        parser.add_argument("--chunk", type=int, default=1_000_000,
                            help="cross-supplier pairs scored per chunk (0 = all at once); the features are "
                                 "per pair, so the scores do not depend on it (H-621)")

    def handle(self, *args, **opts):
        logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
        version = opts["version"].strip()
        model_dir = Path(opts["model_dir"]) if opts["model_dir"] else T.default_model_dir(version)
        if not (model_dir / "model.txt").exists():
            raise CommandError(f"no model in {model_dir}: run train_pair_scorer --version {version} first")
        t0 = time.perf_counter()
        say = lambda msg: self.stdout.write(f"[{time.perf_counter() - t0:6.1f}s] {msg}")  # noqa: E731
        scorer = P.Scorer.load(model_dir)
        pairs = F.load_pair_frame(opts["pairs_build"])
        if not len(pairs):
            from saturation_engine.services.pair_scorer.provenance import current_pairs_builds

            raise CommandError(f"candidate_pairs build {opts['pairs_build']!r} is empty; builds in the table: "
                               f"{current_pairs_builds() or 'none'} (pass it with --pairs-build)")
        products = F.load_product_table()
        say(f"{len(pairs):,} pares en {opts['pairs_build']}; puntuando los entre proveedores con {version}")
        scores = score_in_chunks(pairs, products, scorer, opts["chunk"], say)
        del pairs
        p = scores["p_same"].to_numpy()
        hv = scores["has_visual"].to_numpy()
        b = scorer.bands
        summary = {
            "version": version, "features_version": scorer.features_version, "pairs_build": opts["pairs_build"],
            "model_sha1": scorer.model_sha1,
            "n_scored": int(len(scores)), "n_visual": int(hv.sum()), "n_no_visual": int((~hv).sum()),
            "pi_target": scorer.pi_target, "bands": b,
            "p_quantiles": {f"q{int(q * 1000):03d}": float(np.quantile(p, q)) for q in
                            (0.1, 0.25, 0.5, 0.75, 0.9, 0.99, 0.999)} if len(p) else {},
            "sum_p": float(p.sum()),
            "sum_p_visual": float(p[hv].sum()), "sum_p_no_visual": float(p[~hv].sum()),
        }
        for name, t_rej in (("nominal", b["reject_below"]), ("fnr", b.get("reject_below_fnr", b["reject_below"]))):
            band = P.band_of(p, b["accept_at"], t_rej)
            summary[f"bands_{name}"] = {k: int((band == k).sum()) for k in (P.ACCEPT, P.GRAY, P.REJECT)}
        say(f"p_same: mediana {summary['p_quantiles'].get('q500', float('nan')):.5f}; suma {summary['sum_p']:.1f}; "
            f"bandas nominales {summary['bands_nominal']}; con rechazo por FNR {summary['bands_fnr']}")
        if not opts["dry_run"]:
            w = P.write_pair_scores(scores, version, scorer.features_version, progress=say,
                                    pairs_build_version=opts["pairs_build"], model_sha1=scorer.model_sha1)
            summary["write"] = w
            say(f"pair_scores: {w['written']:,} filas escritas ({w['deleted']:,} reemplazadas) en {w['seconds']} s")
        summary["seconds"] = round(time.perf_counter() - t0, 1)
        if opts["summary_json"]:
            Path(opts["summary_json"]).write_text(json.dumps(T.sanitize(summary), indent=1, ensure_ascii=False),
                                                  encoding="utf-8")
            say(f"resumen -> {opts['summary_json']}")
