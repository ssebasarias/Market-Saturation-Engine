"""Indexes for the winners review queue (H-150, D-150).

``GET /api/v2/review/pairs/?strategy=winners`` walks the candidate winners of a
build in rank order and looks up their pending pairs (``pair_decisions`` in the
GRAY / ACCEPT bands, across suppliers) by product id. Without these indexes the
ordered scan of ``winners_v2`` and the per-product lookups became a sort over
every candidate and a scan of 171k decision rows (EXPLAIN in
``docs/evidencia/2026-09-25-ui-v2-fixes.md``).

``CREATE INDEX CONCURRENTLY`` (non-atomic migration) so applying it on the
shared ``mse_dev`` does not block writers of ``pair_decisions``.

Numbered 0019 because ``feat/pair-scorer-v2`` reserves 0018; it depends on the
leaf of ``desarrollo`` at the time (``0017_merge_0015_0016``). The orchestrator
adds a merge migration if both land.
"""

from django.contrib.postgres.operations import AddIndexConcurrently
from django.db import migrations, models


class Migration(migrations.Migration):
    atomic = False

    dependencies = [
        ("saturation_engine", "0017_merge_0015_0016"),
    ]

    operations = [
        AddIndexConcurrently(
            model_name="winnerv2",
            index=models.Index(
                condition=models.Q(("is_candidate", True)),
                fields=["build_version", "rank"],
                name="winners_v2_cand_rank_idx",
            ),
        ),
        AddIndexConcurrently(
            model_name="pairdecision",
            index=models.Index(
                condition=models.Q(("band__in", ["GRAY", "ACCEPT"]), ("same_supplier", False)),
                fields=["pid_a", "build_version"],
                name="pair_dec_pend_a_idx",
            ),
        ),
        AddIndexConcurrently(
            model_name="pairdecision",
            index=models.Index(
                condition=models.Q(("band__in", ["GRAY", "ACCEPT"]), ("same_supplier", False)),
                fields=["pid_b", "build_version"],
                name="pair_dec_pend_b_idx",
            ),
        ),
    ]
