"""Per-pair decisions of the v2 clusterizer (plan-v2 phase 3, `feat/cluster-v2`).

One row per candidate pair (``candidate_pairs``, plus pairs that only carry a
human label) and per clustering build: the acceptance band the pair fell in,
why, the fused score, the edge weight used by the agglomerative clustering and,
when the LLM/VLM judge looked at it, the judge's verdict.

Bands (``services/clustering_v2/bands.py``, config ``BANDS_V1``):

* ``ACCEPT``        – same physical product (auto rule, judge or human label).
* ``REJECT``        – different product (low signals, price gap, judge or human).
* ``GRAY``          – undecided: the judge did not see it (budget) or said UNSURE, and the
  calibrated pair scorer was not sure either (``p_same`` between its bands).
* ``SAME_SUPPLIER`` – both listings belong to the same supplier: a variant /
  calibration pair that may be co-clustered but never counts as competition.

``band_initial`` is the band before the judge (and the scorer), so a build can be audited
("what did the judge change?") without re-running it. ``band_source`` says what decided the
final band (``RULES`` / ``HUMAN`` / ``JUDGE`` / ``SCORER``; NULL = still GRAY) and ``p_same`` is
the calibrated probability of ``pair_scores`` (version ``scorer_version``) when the pair has
one (D-145/D-147, migration ``0019_pair_decisions_scorer``). Downstream (winners v2)
uses the GRAY pairs that touch a cluster to bound its real number of suppliers.
"""

from django.db import models
from django.db.models import F, Q


class PairDecision(models.Model):
    BAND_ACCEPT = "ACCEPT"
    BAND_REJECT = "REJECT"
    BAND_GRAY = "GRAY"
    BAND_SAME_SUPPLIER = "SAME_SUPPLIER"
    BAND_CHOICES = [
        (BAND_ACCEPT, "aceptado"),
        (BAND_REJECT, "rechazado"),
        (BAND_GRAY, "zona gris"),
        (BAND_SAME_SUPPLIER, "mismo proveedor"),
    ]

    id = models.BigAutoField(primary_key=True)
    pid_a = models.BigIntegerField(db_index=True)
    pid_b = models.BigIntegerField(db_index=True)
    supplier_a = models.BigIntegerField(null=True, blank=True)
    supplier_b = models.BigIntegerField(null=True, blank=True)
    same_supplier = models.BooleanField(default=False)

    band = models.CharField(max_length=16, choices=BAND_CHOICES)
    band_initial = models.CharField(max_length=16, choices=BAND_CHOICES)
    # VISUAL_HIGH, PHASH, TITLE_EXACT, VISUAL_TITLE, VISUAL_JACCARD, TEXT_ONLY, PRICE_GAP,
    # LOW_SIGNAL, NO_VISUAL_LOW_TITLE, GRAY_VISUAL, GRAY_NO_VISUAL, HUMAN_SAME, HUMAN_DIFFERENT,
    # JUDGE_SAME, JUDGE_DIFFERENT, JUDGE_UNSURE, SAME_SUPPLIER ...
    reason = models.CharField(max_length=32)
    fused = models.FloatField(null=True, blank=True)  # 0.6*visual + 0.4*title (title only if no visual)
    no_visual = models.BooleanField(default=False)
    edge_weight = models.FloatField(null=True, blank=True)  # weight in the clustering graph (null = no edge)
    # Membership join method this edge supports (AUTO_ACCEPT, PHASH, TITLE_EXACT, JUDGE_TEXT, ...)
    join_method = models.CharField(max_length=32, null=True, blank=True)
    # Veto: a merged cluster may never contain this pair (judge / human REJECT).
    veto = models.BooleanField(default=False)

    # Arbiter bookkeeping: "a" = touches a cluster with <= 2 suppliers after the
    # ACCEPT-only pass (decides winner status), "b" = the rest of the gray zone.
    judge_priority = models.CharField(max_length=1, null=True, blank=True)
    judge_relation = models.CharField(max_length=20, null=True, blank=True)
    judge_relation_raw = models.CharField(max_length=20, null=True, blank=True)
    judge_confidence = models.FloatField(null=True, blank=True)
    judge_model = models.CharField(max_length=64, null=True, blank=True)
    judge_mode = models.CharField(max_length=16, null=True, blank=True)  # text | listwise | vision
    judge_prompt_version = models.CharField(max_length=32, null=True, blank=True)  # pj-v1 / pjl-v1 / pj-v2 ...
    judge_cached = models.BooleanField(null=True, blank=True)

    # Calibrated pair scorer (D-145/D-147). RULES | HUMAN | JUDGE | SCORER; NULL = still GRAY.
    band_source = models.CharField(max_length=16, null=True, blank=True)
    p_same = models.FloatField(null=True, blank=True)  # pair_scores.p_same (NULL = no score)
    scorer_version = models.CharField(max_length=32, null=True, blank=True)  # pair_scores.model_version

    build_version = models.CharField(max_length=32, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "pair_decisions"
        constraints = [
            models.UniqueConstraint(
                fields=["pid_a", "pid_b", "build_version"], name="pair_decisions_pair_build_uniq"
            ),
            models.CheckConstraint(condition=Q(pid_a__lt=F("pid_b")), name="pair_decisions_pid_a_lt_pid_b"),
        ]
        indexes = [
            models.Index(fields=["build_version", "band"], name="pair_dec_build_band_idx"),
            # Pending pairs (GRAY / ACCEPT across suppliers) of one product: the winners review
            # queue walks the candidates in rank order and looks them up by pid (H-150, D-150).
            models.Index(
                fields=["pid_a", "build_version"], name="pair_dec_pend_a_idx",
                condition=Q(band__in=["GRAY", "ACCEPT"], same_supplier=False),
            ),
            models.Index(
                fields=["pid_b", "build_version"], name="pair_dec_pend_b_idx",
                condition=Q(band__in=["GRAY", "ACCEPT"], same_supplier=False),
            ),
        ]

    def __str__(self) -> str:  # pragma: no cover - trivial
        return f"PairDecision({self.pid_a}, {self.pid_b}) {self.band}/{self.reason} [{self.build_version}]"
