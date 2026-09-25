"""Train the calibrated pairwise scorer (Decider v2) on free labels.

    py manage.py train_pair_scorer --version ps1
    py manage.py train_pair_scorer --version ps1 --variants main,no_mask   # quicker ablations

Reads (never writes) ``candidate_pairs``, ``products``, ``image_hashes``, ``pair_judgments``,
``pair_labels`` and ``product_concepts``. Writes the artefacts to ``models/pair_scorer/<version>/``
(gitignored: ``model.txt``, ``scoring.json``, ``manifest.json``, ``oof.csv``) and the manifest
with every metric to ``docs/evidencia/pair-scorer/manifest-<version>.json`` (committed).
See docs/pair-scorer-v2.md.
"""

from __future__ import annotations

import json
import logging
import time
from collections import Counter
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from saturation_engine.services.pair_scorer import features as F
from saturation_engine.services.pair_scorer import labels as L
from saturation_engine.services.pair_scorer import train as T
from saturation_engine.services.pair_scorer.config import LABELS_V1, MODEL_V1, merged


class Command(BaseCommand):
    help = "Train the calibrated pair scorer (LightGBM + isotonic + prior shift) on free labels."

    def create_parser(self, prog_name, subcommand, **kwargs):
        # the brief's CLI is ``--version <v>``: let it replace Django's own --version flag
        kwargs.setdefault("conflict_handler", "resolve")
        return super().create_parser(prog_name, subcommand, **kwargs)

    def add_arguments(self, parser):
        parser.add_argument("--version", required=True, help="scorer version (e.g. ps1)")
        parser.add_argument("--pairs-build", default="rv2.1", help="candidate_pairs build_version")
        parser.add_argument("--variants", default=None,
                            help=f"comma-separated CV variants (default all: {','.join(T.VARIANTS)}); 'main' is required")
        parser.add_argument("--out-dir", default=None, help="artefact folder (default models/pair_scorer/<version>)")
        parser.add_argument("--evidence-dir", default="docs/evidencia/pair-scorer",
                            help="where the committed manifest goes ('' to skip)")
        parser.add_argument("--force", action="store_true", help="overwrite an existing artefact folder")
        parser.add_argument("--human-weight", type=float, default=None,
                            help="weight multiplier of the trusted HUMAN/CLAUDE labels (default MODEL_V1: 1.0; "
                                 "ps2 uses the CV choice, D-211)")

    def handle(self, *args, **opts):
        logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
        version = opts["version"].strip()
        if not version:
            raise CommandError("--version is required")
        out_dir = Path(opts["out_dir"]) if opts["out_dir"] else T.default_model_dir(version)
        if (out_dir / "model.txt").exists() and not opts["force"]:
            raise CommandError(f"{out_dir} already holds a model; use --force to retrain version {version!r}")
        variants = None
        if opts["variants"]:
            variants = [v.strip() for v in opts["variants"].split(",") if v.strip()]
            unknown = [v for v in variants if v not in T.VARIANTS]
            if unknown or "main" not in variants:
                raise CommandError(f"unknown variants {unknown} or 'main' missing")

        t0 = time.perf_counter()
        say = lambda msg: self.stdout.write(f"[{time.perf_counter() - t0:7.1f}s] {msg}")  # noqa: E731
        pairs = F.load_pair_frame(opts["pairs_build"])
        if not len(pairs):
            raise CommandError(f"candidate_pairs build {opts['pairs_build']!r} is empty")
        products = F.load_product_table()
        say(f"candidate_pairs {opts['pairs_build']}: {len(pairs):,} pares "
            f"({int((~pairs['same_supplier']).sum()):,} entre proveedores); productos {len(products):,}")
        phash = L.load_phash_pairs(LABELS_V1["phash_max_hamming"])
        judgments = L.load_judgments()
        # trusted labels (HUMAN > CLAUDE, D-190/D-191): both feed pos_human / neg_human
        trusted = L.load_trusted_labels()
        human = {k: lab for k, (lab, _src) in trusted.items()}
        human_src = {k: src for k, (_lab, src) in trusted.items()}
        by_src = dict(sorted(Counter(human_src.values()).items()))
        say(f"pares pHash (<= {LABELS_V1['phash_max_hamming']}) {len(phash):,}; veredictos del juez {len(judgments):,}; "
            f"etiquetas de confianza {len(human):,} {by_src}")
        X = F.build_features(pairs, products)
        say(f"features {F.FEATURES_VERSION}: {X.shape}")
        ls = L.build_labels(pairs, products, phash, judgments, human, human_sources=human_src)
        st = ls.stats
        say(f"etiquetas: {st['n_labels']:,} ({st['n_pos']:,} positivas, {st['n_neg']:,} negativas); "
            f"por fuente {st['by_source_any']}; conflictos descartados {st['conflicts_dropped']}")
        cfg = merged(MODEL_V1, human_weight=opts["human_weight"])
        if opts["human_weight"] is not None:
            say(f"peso de las etiquetas de confianza (pos_human/neg_human): x{cfg['human_weight']}")
        manifest = T.train_scorer(version, pairs, X, ls.frame, st, judgments=judgments, variants=variants,
                                  out_dir=out_dir, progress=say, products=products, cfg=cfg)
        b = manifest["bands"]
        cv = manifest["cv"]["main"]["summary"]
        say(f"CV main: ROC-AUC {cv['roc_auc']['mean']:.4f} ± {cv['roc_auc']['sd']:.4f}; "
            f"PR-AUC {cv['pr_auc']['mean']:.4f}; Brier {cv['brier']['mean']:.4f}; ECE {cv['ece']['mean']:.4f}")
        say(f"bandas: ACCEPT p >= {b['accept_at']:.4f} (FPR duros {b['accept_eval']['fpr_hard']:.4f}, "
            f"recall {b['accept_eval']['recall']:.3f}); REJECT p < {b['reject_below']} "
            f"(FNR {b['eval']['fnr_reject']:.3f}) o p < {b['reject_below_fnr']:.5f} (FNR {b['eval_reject_fnr']['fnr_reject']:.3f})")
        if opts["evidence_dir"]:
            ev = Path(opts["evidence_dir"])
            if not ev.is_absolute():
                ev = Path(settings.BASE_DIR) / ev
            ev.mkdir(parents=True, exist_ok=True)
            path = ev / f"manifest-{version}.json"
            path.write_text(json.dumps(T.sanitize(manifest), indent=1, ensure_ascii=False, default=T._json_default),
                            encoding="utf-8")
            say(f"manifiesto -> {path}")
        say(f"artefactos -> {out_dir} ({manifest['seconds']} s de entrenamiento)")
