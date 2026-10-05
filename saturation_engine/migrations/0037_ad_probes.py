"""Sonda de pauta en Meta ``meta-v0`` (agente-meta-2, 2026-10-05; D-670…D-674, propuestas): tabla ``ad_probes``.

Tabla nueva (CREATE TABLE + un índice): no toca ninguna tabla existente. Numerada después de
``0036_winner_exito``; si otra rama también crea una 0037, hace falta una migración de fusión.
"""

from django.db import migrations, models
import django.utils.timezone


class Migration(migrations.Migration):
    dependencies = [
        ("saturation_engine", "0036_winner_exito"),
    ]

    operations = [
        migrations.CreateModel(
            name="AdProbe",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("query", models.CharField(max_length=200)),
                ("country", models.CharField(default="CO", max_length=2)),
                ("cluster_id", models.IntegerField(blank=True, null=True)),
                ("build_version", models.CharField(blank=True, max_length=32, null=True)),
                ("active_ads", models.IntegerField(blank=True, null=True)),
                ("advertisers", models.IntegerField(blank=True, null=True)),
                ("oldest_ad_date", models.DateField(blank=True, null=True)),
                ("uses_video", models.BooleanField(blank=True, null=True)),
                ("notes", models.TextField(blank=True, default="")),
                ("probed_by", models.CharField(blank=True, default="", max_length=80)),
                ("probed_at", models.DateTimeField(default=django.utils.timezone.now)),
            ],
            options={
                "db_table": "ad_probes",
                "indexes": [models.Index(fields=["query", "-probed_at"], name="ad_probes_query_at_idx")],
            },
        ),
    ]
