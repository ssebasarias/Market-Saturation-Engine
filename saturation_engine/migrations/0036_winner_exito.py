"""Orden «éxito» ``exito-v0`` (agente-exito, 2026-10-05; H-665…H-669, D-645…D-649, propuestas).

winners_v2: ``exito_score`` (0–100 = 100·P(sí del dueño) estimada con los votos del «Tinder de productos»),
``exito_version`` y ``exito_breakdown`` (partes y el «por qué» de cada clúster). ADD COLUMN nullable sin default: solo
cambia el catálogo de PostgreSQL, no reescribe la tabla; NULL = build no medido (``py manage.py score_exito``). Sin
índice: la API solo ordena por él con ``?orden=exito`` dentro de la vista filtrada (decenas de miles de filas).

``lock_timeout`` de sesión (como 0034) para que el ALTER no se quede esperando detrás de una consulta larga.
Numerada después de la hoja de desarrollo (``0035_merge_0034_concept_trends_0034_winner_sellability``).
"""

from django.db import migrations, models


class Migration(migrations.Migration):
    atomic = False

    dependencies = [
        ("saturation_engine", "0035_merge_0034_concept_trends_0034_winner_sellability"),
    ]

    operations = [
        migrations.RunSQL("SET lock_timeout = '15s'", reverse_sql="RESET lock_timeout"),
        migrations.AddField(model_name="winnerv2", name="exito_score",
                            field=models.FloatField(blank=True, null=True)),
        migrations.AddField(model_name="winnerv2", name="exito_version",
                            field=models.CharField(blank=True, max_length=16, null=True)),
        migrations.AddField(model_name="winnerv2", name="exito_breakdown",
                            field=models.JSONField(blank=True, null=True)),
        migrations.RunSQL("RESET lock_timeout", reverse_sql="SET lock_timeout = '15s'"),
    ]
