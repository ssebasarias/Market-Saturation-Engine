"""Calibrated pairwise scorer (Decider v2): P(same product) for every candidate pair.

Modules: ``labels`` (free labels with provenance), ``features`` (pair features),
``train`` (LightGBM + product-grouped cross-validation), ``calibrate`` (isotonic,
prior shift, reliability), ``predict`` (score ``candidate_pairs`` into ``pair_scores``).
See docs/pair-scorer-v2.md.
"""
