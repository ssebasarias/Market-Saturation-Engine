# Hardening 1 (agente-hardening; D-170 ... D-174). One migration for the open recommendations of the
# code reviews 1 and 2:
#
# * H-193 / D-171: pair_judgments.input_hash becomes nullable and is rewritten with the "ih2"
#   definition (both ListingViews + prompt_version + mode + model) wherever the old hash is
#   reproduced with the current products; otherwise it is NULL and the pair is judged again.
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
    ]
