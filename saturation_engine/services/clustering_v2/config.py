"""All tunable thresholds of clustering v2 in plain dicts (the orchestrator tunes here).

Sources: D-014 (adopts D-040…D-044), D-041 (bands), D-109 (pHash needs visual),
docs/evidencia/2026-09-24-similarity-study.md (T9–T12), the decisions
D-060…D-069 of this phase and D-145/D-147…D-149 (calibrated scorer on the gray zone).
"""

from __future__ import annotations

import copy

#: Pair bands (D-041 + D-109 + D-040 no-visual path). Cosines are the
#: `candidate_pairs` columns: `visual_cos` (SigLIP centroid) and
#: `title_cos_minilm` (MiniLM over `title_clean`; bge-m3 has a lower scale, H-106).
BANDS_V1: dict = {
    "version": "bands-v1",
    # fused = w_visual * visual_cos + w_title * title_cos_minilm (title only when visual is null)
    "w_visual": 0.6,
    "w_title": 0.4,
    # --- ACCEPT rules (any of) ------------------------------------------------
    "visual_accept": 0.953,  # q99 of same-supplier negatives (T11)
    "phash_accept_max": 4,  # pHash Hamming <= 4 ...
    "phash_visual_min": 0.783,  # ... and the visual does not contradict it (D-109)
    "title_exact_visual_min": 0.70,  # title_core equal and visual >= 0.70
    "gray_visual_min": 0.783,  # lower edge of the visual gray band (q05 of POS_T)
    "title_accept": 0.867,  # in the band: title >= q99 of NEG_CAT ...
    "jaccard_accept": 0.81,  # ... or token Jaccard >= 0.81 (FPR 0 in E2)
    # no-visual path (D-040): title >= 0.95 or Jaccard >= 0.81
    "text_only_title_accept": 0.95,
    "text_only_jaccard_accept": 0.81,
    # --- REJECT rules -----------------------------------------------------------
    "reject_visual_below": 0.783,  # visual < 0.783 ...
    "reject_title_below": 0.95,  # ... and title < 0.95
    "price_ratio_min": 0.25,  # min/max price < 0.25 (x4 gap) unless title_core equal
    "price_floor": 1000.0,  # a pair whose lower price is < 1,000 COP (placeholder) skips the price rule
    # no visual: GRAY (not REJECT) if MiniLM >= 0.867, or token Jaccard >= 0.5, or bge-m3 >= 0.80.
    # MiniLM is weak on short titles ("audifonos f9" vs "audifonos bluetooth f9": 0.69; bge 0.93),
    # and a false REJECT hides a competitor from the winners phase (H-018, H-067)
    "no_visual_gray_title_min": 0.867,
    "no_visual_gray_jaccard_min": 0.5,
    "no_visual_gray_bge_min": 0.80,
    # --- edge weights in the clustering graph --------------------------------
    # accepted edges weigh max(fused, floor): an accepted pair must be able to join
    # two singletons at the product cut (D-062); judge floor 0.90 is the brief's.
    "accept_weight_floor": {
        "AUTO_ACCEPT": 0.88,
        "PHASH": 0.88,
        "TITLE_EXACT": 0.88,
        "JUDGE_TEXT": 0.90,
        "JUDGE_VISION": 0.90,
        "HUMAN": 0.95,
        # D-145 / D-147: a GRAY pair the calibrated scorer accepts (p_same >= SCORER_V1["accept"])
        # weighs like an automatic acceptance
        "SCORER": 0.88,
    },
    "same_supplier_factor": 0.5,  # soft cannot-link: same-supplier edge = fused * 0.5
    # vetoes: a merged cluster may never contain a REJECT pair with these reasons
    "veto_reasons": ["JUDGE_DIFFERENT", "HUMAN_DIFFERENT"],
}

#: Pair bands ``bands-v2`` — **proposal** of the agente-calibracion (D-210), measured on the 600 CLAUDE labels
#: (docs/evidencia/2026-09-25-calibracion-etiquetas.md). Same thresholds as ``BANDS_V1`` plus guards that
#: remove the false ACCEPTs seen in ``cv2.3``; what a guard stops stays GRAY (scorer / judge), never REJECT.
#: ``bands-v1`` stays the default of ``build_clusters_v2`` until the orchestrator adopts this.
BANDS_V2: dict = {
    **copy.deepcopy(BANDS_V1),
    "version": "bands-v2",
    # TITLE_EXACT with visual: 0.70 -> 0.80 (the only false TITLE_EXACT with visual had 0.793; H-240) and
    # VISUAL_JACCARD no longer re-accepts equal title_core pairs (their token Jaccard is 1 by construction)
    "title_exact_visual_min": 0.80,
    "visual_jaccard_excludes_title_core_equal": True,
    # a title_core shared by more than 4 catalog listings is a template title ("reloj naviforce original
    # analogo", 19 listings): TITLE_EXACT then needs visual >= 0.90 and never applies without visual (H-240)
    "title_exact_max_core_freq": 4,
    "title_exact_generic_visual_min": 0.90,
    # disjoint model codes in the raw titles (NF9250 vs NF8070) stop every text-based ACCEPT rule ...
    "model_code_guard": True,
    # ... and, between two listings of one supplier, the soft edge and the variant attach (H-245)
    "same_supplier_model_code_guard": True,
    # TEXT_ONLY only when a product has no image URL at all; if both have one, the visual is just not
    # computed yet and the pair waits in GRAY (2 of 3 decided TEXT_ONLY pairs were DIFFERENT; H-241)
    "text_only_requires_missing_image": True,
    "title_exact_no_visual_requires_missing_image": False,
    # VISUAL_TITLE off: 50 % precision in the gray-queue sample (5/10), the signals do not separate its
    # positives from its negatives (H-242); those pairs stay GRAY for the scorer / judge
    "visual_title_enabled": False,
}

#: Pair bands ``bands-v2vt`` — **adopted** by the orchestrator in D-183 (vigente): the guards of ``bands-v2`` with
#: ``VISUAL_TITLE`` still on (the intermediate option: 88.6 % co-clustering precision on the CLAUDE labels, recall
#: 32.6 % instead of 23.2 %) until ``q`` is recalibrated (D-216). Identical to ``BANDS_V2`` except
#: ``visual_title_enabled`` and ``version`` (tests/test_bands_v2vt.py). Pass ``--bands bands-v2vt``; the default of
#: ``build_clusters_v2`` stays ``bands-v1`` so older commands reproduce their builds (D-222).
BANDS_V2VT: dict = {
    **copy.deepcopy(BANDS_V2),
    "version": "bands-v2vt",
    "visual_title_enabled": True,
}

#: Pair bands ``bands-v3`` — **proposal** of the agente-bandas (D-330…D-332): ``bands-v2vt`` plus two fixes of the
#: audit of ``cv2.5`` (H-317, D-283). What they stop stays GRAY (scorer / judge / labels), never REJECT, and no rule
#: accepts more than in ``bands-v2vt``. Evidence: docs/evidencia/2026-09-26-bands-v3.md.
BANDS_V3: dict = {
    **copy.deepcopy(BANDS_V2VT),
    "version": "bands-v3",
    # (a) PRICE_GAP aware of packs: a x4 price gap between two listings with the same photo (visual >= 0.93 — the
    # band where a visual neighbour is the same product ~79 % of the time, H-311 — or pHash <= 2) is not rejected when
    # a title sells a pack / quantity (``bands.pack_signal``: x5, x 10, docena, pack, set de, caja de, unidades, pares,
    # al por mayor…) or the inverse price ratio is in [8, 12] (one zero more): GRAY_PACK_PRICE. 8 of the 13 decided
    # PRICE_GAP pairs of the visual review were the same product in a pack or with one zero more (H-316, H-317)
    "price_gap_pack_aware": True,
    "pack_visual_min": 0.93,
    "pack_phash_max": 2,
    "pack_price_ratio_band": [8.0, 12.0],
    # ... and the scorer does not accept those pairs (it may reject them): no labelled pair of this zone exists (H-317)
    # and in cv2.5 it would accept 22 of the 589 rescued pairs, some of them other products (a bronze vs a gold mystery
    # box, an original perfume vs a replica; H-362). They stay GRAY: a pending duplicate with q = p_same for the
    # winners and a pair for the judge / the verification queue
    "pack_price_blocks_scorer": True,
    # (b) a main photo that is a placeholder ("PRODUCTO PRIVADO", "imagen no disponible", logos:
    # ``image_duplicates.placeholder_main_images``, the H-150/H-152 detection) makes the image rules meaningless:
    # PHASH and VISUAL_HIGH do not accept (GRAY_PLACEHOLDER_PHOTO) and the scorer, whose first feature is the visual
    # cosine, may not accept either (it may still reject). The judge and the labels still decide those pairs
    "placeholder_photo_guard": ["PHASH", "VISUAL_HIGH"],
    "placeholder_photo_blocks_scorer": True,
}

#: Pair bands ``bands-v4`` — **proposal** of the agente-bandas-3 (D-380…D-382), measured on the CLAUDE labels
#: (docs/evidencia/2026-09-26-bands-v4.md): ``bands-v3`` with two changes. As before, what they stop stays GRAY
#: (scorer / judge / labels) and no rule accepts more than in ``bands-v3``.
BANDS_V4: dict = {
    **copy.deepcopy(BANDS_V3),
    "version": "bands-v4",
    # (a) VISUAL_TITLE (visual in [0.783, 0.953) and MiniLM >= 0.867) is no longer an automatic ACCEPT: 43/99 = 43 % in
    # its random stratum of cv2.7 (H-390). Its pairs stay GRAY (GRAY_VISUAL_TITLE) for the judge, the labels and the
    # scorer (ps2 · psb-v2 may accept them); for the winners they are pending duplicates with q = p_same
    "visual_title_enabled": False,
    # (b) PRICE_GAP with the same photo (visual >= pack_visual_min or pHash <= pack_phash_max, not a placeholder photo)
    # rejects only when a title names a combo / kit / promo ("+" between words too) or original / 1.1 / réplica
    # (``bands.combo_signal`` / ``replica_signal``); otherwise GRAY_SAME_PHOTO_PRICE. The REJECT of that stratum was
    # right 53/83 = 64 % of the time (H-391). The pack rescue of bands-v3 keeps precedence (GRAY_PACK_PRICE)
    "price_gap_same_photo_needs_text": True,
    # ... and, as GRAY_PACK_PRICE, the scorer may reject those pairs but not accept them (few labels in that zone)
    "same_photo_price_blocks_scorer": True,
}

#: Pair bands ``bands-v4pg`` — **proposal** of the agente-bandas-3 (D-381): only part (b) of ``bands-v4`` (the PRICE_GAP
#: with the same photo) on top of ``bands-v3``; ``VISUAL_TITLE`` keeps accepting. The partition and the prior of the
#: winners model barely move (docs/evidencia/2026-09-26-bands-v4.md §F-§G).
BANDS_V4PG: dict = {
    **copy.deepcopy(BANDS_V3),
    "version": "bands-v4pg",
    "price_gap_same_photo_needs_text": True,
    "same_photo_price_blocks_scorer": True,
}

#: Pair bands ``bands-v5`` — **proposal** of the agente-fusion (D-511) against the over-partition of cv2.8
#: (docs/evidencia/2026-09-28-sobreparticion.md): ``bands-v4pg`` (the cv2.8 flags) plus the ``attach_accepted`` step.
#: After the average linkage, a cluster of 1-2 listings joins the cluster its strong ACCEPT edges point to
#: (``agglomerative.attach_accepted_clusters``): in cv2.8 486,248 of the 653,555 ACCEPT pairs joined two different
#: PRODUCT clusters, because a missing edge counts 0 in the average (H-531). VISUAL_TITLE is left out (43 % precision,
#: H-390). In the blind detail of the sample, 17 of the 21 strong ACCEPT pairs that point out of a 1-2 listing cluster
#: into a larger one were SAME/VARIANT (9/10 in the strata not used to choose the rule; H-532). The other two changes
#: measured there (``top_visual_accept``, ``scorer_region_accept``) stay OFF: 13/17 and 26/47 (D-512).
BANDS_V5: dict = {
    **copy.deepcopy(BANDS_V4PG),
    "version": "bands-v5",
    "attach_accepted": {
        "max_source_size": 2,
        "min_member_share": 0.5,
        "reasons": ["VISUAL_HIGH", "PHASH", "TITLE_EXACT", "SCORER_ACCEPT", "JUDGE_SAME", "HUMAN_SAME"],
    },
}

#: Named band configurations (``build_clusters_v2 --bands``).
BANDS_CONFIGS: dict[str, dict] = {"bands-v1": BANDS_V1, "bands-v2": BANDS_V2, "bands-v2vt": BANDS_V2VT,
                                  "bands-v3": BANDS_V3, "bands-v4": BANDS_V4, "bands-v4pg": BANDS_V4PG,
                                  "bands-v5": BANDS_V5}

#: Agglomerative clustering (D-040/D-014 + D-061…D-064).
CLUSTER_V1: dict = {
    "version": "cluster-v1",
    "cut": 0.85,  # average-linkage cut on edge weights (missing edge = 0)
    "max_size": 200,  # clusters above this are re-clustered with a tighter cut
    "tighten_step": 0.01,
    # same-supplier variants (D-063): a singleton whose near-duplicate listing of the
    # SAME supplier is in another cluster joins it (adds no supplier), and leftover
    # same-supplier near-duplicates are average-linked among themselves.
    "variant_attach": True,
    "variant_min_fused": 0.92,
    "component_alarm": 50,  # diagnostic only: connected component of the ACCEPT graph
}

#: Must-links (D-526): a trusted label SAME/VARIANT (``HUMAN_SAME`` for HUMAN and CLAUDE labels; ``HUMAN_VARIANT`` when
#: both listings are of one supplier) or a judge SAME verdict (``JUDGE_SAME``).
MUST_LINK_REASONS = ["HUMAN_SAME", "HUMAN_VARIANT", "JUDGE_SAME"]

#: Clustering PRODUCT ``cluster-v2`` — **proposal** of the agente-enlace (D-526) against the over-partition of cv2.8
#: (docs/evidencia/2026-09-28-enlace-clustering.md): ``CLUSTER_V1`` plus must-links. After the average linkage, the two
#: clusters holding the ends of a must-link pair become one unless a vetoed pair (DIFFERENT label, confident judge
#: DIFFERENT) would end inside or the result would exceed ``max_size`` (``agglomerative.merge_must_links``). In cv2.8
#: 210 of the 211 pairs labelled SAME and 65 of the 87 judged SAME left in two clusters were there because the
#: average link (all |A|·|B| pairs, a GRAY or missing pair counting 0) stayed under the cut (H-545). Measured on the
#: cv2.8 decisions with bands-v5 (H-546, H-548): held-out labels (4 folds) precision 0.896 -> 0.904, recall 0.275 ->
#: 0.324; a random cross-identity pair of each new merge is the same article 30/38 = 79 % (base purity of cv2.8
#: clusters: 24/40 = 60 %). The label edges stay in the linkage: ``exclude_from_linkage`` (the option that keeps a
#: 0.95 label edge from merging first) adds merges that are the same article only 18/30 = 60 % (not adopted).
CLUSTER_V2: dict = {
    **copy.deepcopy(CLUSTER_V1),
    "version": "cluster-v2",
    "must_link": {"mode": "post", "reasons": list(MUST_LINK_REASONS)},
}

#: Lab linkages measured and **not adopted** (D-527): the average over the observed pairs instead of all |A|·|B| pairs.
#: ``cluster-lab-obs`` counts REJECT and GRAY pairs as 0 and leaves out only the pairs the retrieval never produced
#: (the literal «a missing edge is not a 0»); ``cluster-lab-obs-r75`` also treats GRAY as unknown and asks the decided
#: pairs (edges + REJECT) to cover >= 75 % of |A|·|B|. In cv2.8 the dilution comes mostly from GRAY pairs (29 % of
#: |A|·|B| against 14 % never retrieved, H-545): the first barely merges more (held-out labels P 0.911 R 0.275, more
#: suspicious chains); the second merges more but its new merges are the same article 15/30 = 50 % (H-547).
CLUSTER_LAB_OBS: dict = {
    **copy.deepcopy(CLUSTER_V1),
    "version": "cluster-lab-obs",
    "linkage": {"denominator": "observed", "observed_bands": ["REJECT", "GRAY"], "min_coverage": 0.0},
}
CLUSTER_LAB_OBS_R75: dict = {
    **copy.deepcopy(CLUSTER_V1),
    "version": "cluster-lab-obs-r75",
    "linkage": {"denominator": "observed", "observed_bands": ["REJECT"], "min_coverage": 0.75},
}

#: Named PRODUCT clustering configurations (``build_clusters_v2 --cluster``; default ``cluster-v1``).
CLUSTER_CONFIGS: dict[str, dict] = {"cluster-v1": CLUSTER_V1, "cluster-v2": CLUSTER_V2,
                                    "cluster-lab-obs": CLUSTER_LAB_OBS, "cluster-lab-obs-r75": CLUSTER_LAB_OBS_R75}

#: FAMILY level (D-065).
FAMILY_V1: dict = {
    "version": "family-v1",
    "cut": 0.80,  # average-linkage on bge-m3 cosine between PRODUCT representatives
    "knn_k": 30,
    "edge_min": 0.70,  # rep-rep edges kept for the averages
    "max_size": 400,
    "tighten_step": 0.01,
    "min_children_without_concept": 2,  # a FAMILY row needs >= 2 PRODUCT clusters or a concept
}

#: Judge in the gray zone (D-066, D-067; orchestrator rules D-015 after the judge benchmark).
ARBITER_V1: dict = {
    "version": "arbiter-v1",
    # D-015: qwen3:8b text (think=false) is the only gray-zone judge; gemma3:4b never decides
    "text_model": "qwen3:8b",
    "vision_model": "qwen2.5vl:7b",
    # D-017: the prioritised pass over <= 2-supplier clusters uses prompt pj-v2 (doubt -> UNSURE,
    # DIFFERENT needs a concrete conflict, receives visual cosine / pHash as data); pair mode
    "prompt_version": "pj-v2",
    "vision": False,  # D-015 (4): vision escalation off by default (pj-v1 vision did not discriminate)
    "listwise": "auto",  # listwise only when the listwise prompt matches the pair prompt generation
    "max_per_prompt": 8,
    # num_predict of a listwise prompt = base + per_candidate * k (qwen3:8b needs ~180/candidate)
    "listwise_num_predict": [300, 230],
    # verdict -> band (D-015 (2)): SAME/VARIANT -> ACCEPT; DIFFERENT_MODEL with confidence
    # >= 0.8 -> REJECT (veto); any other "different" or UNSURE stays GRAY
    "accept_relations": ["SAME", "VARIANT"],
    "reject_relations": ["DIFFERENT_MODEL"],
    "reject_min_confidence": 0.8,
    "reject_requires_conflict": True,  # pj-v2 verdicts must name a concrete conflict to reject
    # cached verdicts of other runs are reused only from these models (gemma3:4b excluded)
    "trusted_models": ["qwen3:8b"],
    "trusted_prompt_versions": ["pj-v2"],  # cached verdicts of the biased pj-v1 are not reused (D-015)
    # D-015 (3): only pairs that touch a PRODUCT cluster with <= 2 suppliers, by fused desc
    "judge_classes": ["a"],
    "gain_first": False,
    "escalate_conf_below": 0.6,
    "escalate_on_guard": True,
    "budget_minutes": 45.0,
    "max_pairs": None,
    "max_consecutive_failures": 3,
}


#: Calibrated pair scorer (D-145, adopted as D-147): ``pair_scores.p_same`` of one scorer version
#: decides ONLY the pairs that are still GRAY after the rules, the judge and the human labels
#: (those keep precedence). ``p >= accept`` -> ACCEPT (``join_method = SCORER``, weight
#: ``max(fused, accept_weight_floor["SCORER"])``); ``p < reject`` -> REJECT without veto (it is not
#: a cannot-link: GRAY and REJECT are both 0 in the average-linkage); the rest stays GRAY.
#: Bands ``psb-v1`` (D-144): ACCEPT keeps the FPR on hard negatives at 0.05 %, REJECT leaves <= 2 %
#: of the labelled positives below it (docs/evidencia/2026-09-25-pair-scorer-v2.md §5).
SCORER_V1: dict = {
    "model_version": "ps1",
    "accept": 0.90,
    "reject": 0.00378,
    "enabled": True,
    # pair_scores rows of another feature set are not trusted (D-145 (5));
    # must equal services/pair_scorer/features.FEATURES_VERSION
    "features_version": "psf-v1",
    "bands_version": "psb-v1",
}


#: Scorer ``ps2`` with bands ``psb-v2`` — **proposal** of the agente-calibracion (D-211, D-212): ``ps1`` retrained
#: with the CLAUDE labels as ``pos_human`` / ``neg_human`` (human_weight 1). ``p_same`` is under-confident in the
#: hard region (H-243: p in [0.05, 0.2) holds ~30-50 % positives), so ACCEPT moves to 0.50: 17/17 correct out of
#: fold on the CLAUDE labels and FPR 0.17 % on the hard negatives (D-144 asks <= 1 %); REJECT p < 0.005 keeps
#: FNR <= 2 % (1/95 CLAUDE positives; 1.8 % of all out-of-fold positives). Evidence:
#: docs/evidencia/2026-09-25-calibracion-etiquetas.md §3.
SCORER_V2: dict = {
    "model_version": "ps2",
    "accept": 0.50,
    "reject": 0.005,
    "enabled": True,
    "features_version": "psf-v1",
    "bands_version": "psb-v2",
}

#: Scorer configuration per ``pair_scores.model_version`` (``build_clusters_v2 --scorer-version``).
SCORER_CONFIGS: dict[str, dict] = {"ps1": SCORER_V1, "ps2": SCORER_V2}


def merged(base: dict, **overrides) -> dict:
    """Deep copy of a config dict with top-level overrides (None values are ignored)."""
    out = copy.deepcopy(base)
    for k, v in overrides.items():
        if v is not None:
            out[k] = v
    return out
