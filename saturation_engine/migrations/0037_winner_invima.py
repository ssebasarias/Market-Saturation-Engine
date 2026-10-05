"""Señal INVIMA ``invima-v0`` (agente-invima, 2026-10-05; H-695…H-699, D-675…D-679, propuestas).

winners_v2: ``invima_declared``, ``invima_verified``, ``invima_number``, ``invima_holder``, ``invima_expires``,
``invima_version`` e ``invima_detail``. ADD COLUMN nullable sin default: solo cambia el catálogo de PostgreSQL, no
reescribe la tabla; NULL = build no medido (``py manage.py mark_invima``). Sin índice: la API solo las lee en la tarjeta.

``lock_timeout`` de sesión (como 0034 y 0036). Numerada después de ``0036_winner_exito``; otra rama puede haber creado
otra ``0037`` (p. ej. ``0037_ad_probes`` en mse-wt-meta): al fusionar, añadir una migración de fusión.
"""

from django.db import migrations, models


class Migration(migrations.Migration):
    atomic = False

    dependencies = [
        ("saturation_engine", "0036_winner_exito"),
    ]

    operations = [
        migrations.RunSQL("SET lock_timeout = '15s'", reverse_sql="RESET lock_timeout"),
        # Un solo ALTER (una sola espera del bloqueo) e idempotente: si el lock_timeout lo cancela se puede repetir.
        migrations.SeparateDatabaseAndState(
            database_operations=[migrations.RunSQL(
                "ALTER TABLE winners_v2 " + """
            ADD COLUMN IF NOT EXISTS invima_declared varchar(12) NULL,
            ADD COLUMN IF NOT EXISTS invima_verified varchar(16) NULL,
            ADD COLUMN IF NOT EXISTS invima_number varchar(64) NULL,
            ADD COLUMN IF NOT EXISTS invima_holder varchar(255) NULL,
            ADD COLUMN IF NOT EXISTS invima_expires date NULL,
            ADD COLUMN IF NOT EXISTS invima_version varchar(16) NULL,
            ADD COLUMN IF NOT EXISTS invima_detail jsonb NULL""",
                reverse_sql="ALTER TABLE winners_v2 " + ", ".join(
                    "DROP COLUMN IF EXISTS " + c for c in (
                        "invima_declared", "invima_verified", "invima_number", "invima_holder", "invima_expires",
                        "invima_version", "invima_detail")))],
            state_operations=[
                migrations.AddField(model_name="winnerv2", name="invima_declared", field=models.CharField(blank=True, max_length=12, null=True)),
                migrations.AddField(model_name="winnerv2", name="invima_verified", field=models.CharField(blank=True, max_length=16, null=True)),
                migrations.AddField(model_name="winnerv2", name="invima_number", field=models.CharField(blank=True, max_length=64, null=True)),
                migrations.AddField(model_name="winnerv2", name="invima_holder", field=models.CharField(blank=True, max_length=255, null=True)),
                migrations.AddField(model_name="winnerv2", name="invima_expires", field=models.DateField(blank=True, null=True)),
                migrations.AddField(model_name="winnerv2", name="invima_version", field=models.CharField(blank=True, max_length=16, null=True)),
                migrations.AddField(model_name="winnerv2", name="invima_detail", field=models.JSONField(blank=True, null=True)),
            ],
        ),
        migrations.RunSQL("RESET lock_timeout", reverse_sql="SET lock_timeout = '15s'"),
    ]
