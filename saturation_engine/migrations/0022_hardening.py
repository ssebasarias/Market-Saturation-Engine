# Hardening 1 (agente-hardening; D-170 ... D-174). One migration for the open recommendations of the
# code reviews 1 and 2:
#
# * H-193 / D-171: pair_judgments.input_hash becomes nullable and is rewritten with the "ih2"
#   definition (both ListingViews + prompt_version + mode + model) wherever the old hash is
#   reproduced with the current products; otherwise it is NULL and the pair is judged again.
# * D-164 / D-172: provenance of pair_scores (pairs_build_version, features_hash, model_sha1; nullable,
#   ADD COLUMN without default = catalog-only change). Existing rows get pairs_build_version only
#   where it is provable: the pair is in candidate_pairs and its build was written before the score
#   (build_candidate_pairs --rebuild truncates the table, so that build was the only one there).
#
# Numbered after the leaf of desarrollo (0021_pair_decisions_scorer).

from django.db import migrations, models


def backfill_judge_hashes(apps, schema_editor):
    PairJudgment = apps.get_model("saturation_engine", "PairJudgment")
    if not PairJudgment.objects.exists():  # fresh database: nothing to verify
        return
    Product = apps.get_model("saturation_engine", "Product")
    from saturation_engine.services.pair_judge import backfill_input_hashes

    stats = backfill_input_hashes(PairJudgment, Product)
    print(f"\n    pair_judgments.input_hash (ih2): {stats}")


BACKFILL_PAIRS_BUILD = """
UPDATE pair_scores s
SET pairs_build_version = c.build_version
FROM candidate_pairs c
WHERE c.pid_a = s.pid_a AND c.pid_b = s.pid_b
  AND s.pairs_build_version IS NULL
  AND c.created_at <= s.scored_at
"""


class Migration(migrations.Migration):

    dependencies = [
        ('saturation_engine', '0021_pair_decisions_scorer'),
    ]

    operations = [
        migrations.AlterField(
            model_name='pairjudgment',
            name='input_hash',
            field=models.CharField(blank=True, default=None, max_length=40, null=True),
        ),
        migrations.RunPython(backfill_judge_hashes, migrations.RunPython.noop),
        migrations.AddField(
            model_name='pairscore',
            name='features_hash',
            field=models.CharField(blank=True, max_length=16, null=True),
        ),
        migrations.AddField(
            model_name='pairscore',
            name='model_sha1',
            field=models.CharField(blank=True, max_length=40, null=True),
        ),
        migrations.AddField(
            model_name='pairscore',
            name='pairs_build_version',
            field=models.CharField(blank=True, max_length=32, null=True),
        ),
        migrations.RunSQL(BACKFILL_PAIRS_BUILD, migrations.RunSQL.noop),
    ]
