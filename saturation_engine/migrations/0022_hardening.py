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
# * D-125 / D-170: build_registry (status building / ready / published / failed; one published build
#   per kind). Every existing non-demo clusters_v2 build is registered 'ready' and the build the API
#   shows today (the most recent non-demo build with winners, D-111) is published, so migrating does
#   not change what the UI shows. Builds written later by older code have no row: publish_build and
#   score_winners_v2 register them.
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


def register_existing_builds(apps, schema_editor):
    ClusterV2 = apps.get_model("saturation_engine", "ClusterV2")
    WinnerV2 = apps.get_model("saturation_engine", "WinnerV2")
    BuildRegistry = apps.get_model("saturation_engine", "BuildRegistry")
    from django.db.models import Count, Max, Q
    from django.utils import timezone

    builds = (ClusterV2.objects.exclude(build_version="demo").values("build_version")
              .annotate(last=Max("created_at"), n_product=Count("cluster_id", filter=Q(level="PRODUCT")),
                        n_family=Count("cluster_id", filter=Q(level="FAMILY")))
              .order_by("-last"))
    publish = None
    for b in builds:
        name = b["build_version"]
        if BuildRegistry.objects.filter(pk=name).exists() or not b["n_product"]:
            continue
        winners = WinnerV2.objects.filter(build_version=name)
        n_w = winners.count()
        BuildRegistry.objects.create(
            build_version=name, kind="clusters", status="ready", finished_at=b["last"],
            summary={"clusters": {"PRODUCT": b["n_product"], "FAMILY": b["n_family"], "winners": n_w,
                                  "candidates": winners.filter(is_candidate=True).count()}},
            notes="registrado por la migración 0022 (build anterior al registro)",
        )
        if publish is None and n_w:
            publish = name
    if publish and not BuildRegistry.objects.filter(kind="clusters", status="published").exists():
        BuildRegistry.objects.filter(pk=publish).update(
            status="published", published_at=timezone.now(),
            notes="registrado y publicado por la migración 0022: era el build que mostraba la API (D-111)")
    print(f"\n    build_registry: {builds.count()} builds registrados; publicado: {publish}")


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
        migrations.CreateModel(
            name='BuildRegistry',
            fields=[
                ('build_version', models.CharField(max_length=32, primary_key=True, serialize=False)),
                ('kind', models.CharField(choices=[('clusters', 'clústeres v2')], default='clusters', max_length=16)),
                ('status', models.CharField(choices=[('building', 'construyéndose'), ('ready', 'listo'), ('published', 'publicado'), ('failed', 'fallido')], db_index=True, max_length=16)),
                ('started_at', models.DateTimeField(blank=True, null=True)),
                ('finished_at', models.DateTimeField(blank=True, null=True)),
                ('published_at', models.DateTimeField(blank=True, null=True)),
                ('summary', models.JSONField(blank=True, default=dict)),
                ('notes', models.TextField(blank=True, default='')),
            ],
            options={
                'db_table': 'build_registry',
                'constraints': [models.UniqueConstraint(condition=models.Q(('status', 'published')), fields=('kind',), name='build_registry_one_published_per_kind')],
            },
        ),
        migrations.RunPython(register_existing_builds, migrations.RunPython.noop),
    ]
