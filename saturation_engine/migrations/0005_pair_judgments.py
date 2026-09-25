# Escrita a mano (equivalente a makemigrations) para depender SOLO de 0002:
# 0003_hygiene_fields y 0004_image_hashes viven en otras ramas; el orquestador
# añade la migración de merge.

import django.db.models.expressions
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("saturation_engine", "0002_initial"),
    ]

    operations = [
        migrations.CreateModel(
            name="PairJudgment",
            fields=[
                ("id", models.BigAutoField(primary_key=True, serialize=False)),
                ("pid_a", models.BigIntegerField(db_index=True)),
                ("pid_b", models.BigIntegerField(db_index=True)),
                (
                    "mode",
                    models.CharField(
                        choices=[
                            ("text", "texto"),
                            ("vision", "texto + imágenes"),
                            ("listwise", "lista (objetivo + candidatos)"),
                        ],
                        max_length=16,
                    ),
                ),
                ("model", models.CharField(max_length=64)),
                ("prompt_version", models.CharField(max_length=32)),
                ("same_product", models.BooleanField()),
                ("confidence", models.FloatField()),
                (
                    "relation",
                    models.CharField(
                        choices=[
                            ("SAME", "mismo producto"),
                            ("VARIANT", "variante (color/talla/personaje/cantidad)"),
                            ("DIFFERENT_MODEL", "mismo tipo, otro modelo"),
                            ("DIFFERENT", "producto distinto"),
                            ("UNSURE", "incierto"),
                        ],
                        max_length=20,
                    ),
                ),
                ("reasoning", models.TextField(blank=True, default="")),
                ("attributes_a", models.JSONField(blank=True, default=dict)),
                ("attributes_b", models.JSONField(blank=True, default=dict)),
                ("evidence", models.JSONField(blank=True, default=dict)),
                ("latency_s", models.FloatField(blank=True, null=True)),
                ("output_tokens", models.IntegerField(blank=True, null=True)),
                ("input_hash", models.CharField(blank=True, default="", max_length=40)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
            ],
            options={
                "db_table": "pair_judgments",
                "constraints": [
                    models.UniqueConstraint(
                        fields=("pid_a", "pid_b", "mode", "model", "prompt_version"),
                        name="uniq_pair_judgment",
                    ),
                    models.CheckConstraint(
                        condition=models.Q(("pid_a__lt", django.db.models.expressions.F("pid_b"))),
                        name="pair_judgment_ordered",
                    ),
                ],
            },
        ),
    ]
