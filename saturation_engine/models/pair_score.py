"""Calibrated P(same product) of every cross-supplier candidate pair (`feat/pair-scorer-v2`).

One row per candidate pair (``pid_a < pid_b``) and per scorer version. ``p_same`` is the
probability after isotonic calibration and the prior shift to the population of
cross-supplier candidate pairs (``services/pair_scorer/calibrate.py``); the bands and the
priors of each version are in ``models/pair_scorer/<version>/scoring.json`` and in the
committed manifest ``docs/evidencia/pair-scorer/manifest-<version>.json``.

Written only by ``manage.py score_candidate_pairs --version <v>`` (bulk COPY, idempotent per
version: the rows of that version are replaced in one transaction).
"""

from django.db import models
from django.db.models import F, Q


class PairScore(models.Model):
    id = models.BigAutoField(primary_key=True)
    pid_a = models.BigIntegerField(db_index=True)
    pid_b = models.BigIntegerField(db_index=True)
    p_same = models.FloatField()
    model_version = models.CharField(max_length=32, db_index=True)
    features_version = models.CharField(max_length=32)
    scored_at = models.DateTimeField()

    class Meta:
        db_table = "pair_scores"
        constraints = [
            models.UniqueConstraint(fields=["pid_a", "pid_b", "model_version"], name="pair_scores_pair_version_uniq"),
            models.CheckConstraint(condition=Q(pid_a__lt=F("pid_b")), name="pair_scores_pid_a_lt_pid_b"),
        ]

    def __str__(self) -> str:  # pragma: no cover - trivial
        return f"PairScore({self.pid_a}, {self.pid_b}) p={self.p_same:.4f} [{self.model_version}]"
