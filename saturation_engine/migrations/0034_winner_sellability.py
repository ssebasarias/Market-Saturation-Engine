"""Vendibilidad ``vend-v1`` (agente-senales; H-630…H-634, D-610…D-614, propuestas).

winners_v2: ``sellability_score`` (0–100), una columna por señal confiable (``sellability_stock``,
``sellability_private``, ``sellability_price``, ``sellability_category``, en 0–1), ``sellability_version`` y
``sellability_breakdown``. ADD COLUMN nullable sin default: solo cambia el catálogo de PostgreSQL, no reescribe la
tabla; NULL = build no medido (``py manage.py score_sellability``). No toca otras columnas. Sin índice: la API solo
las expone, no ordena ni filtra por ellas (la integración la decide el orquestador).

``lock_timeout`` de sesión (como 0031) para que el ALTER no se quede esperando detrás de una consulta larga.
Numerada después de la hoja de desarrollo (``0033_merge_20260928_1713``).
"""

from django.db import migrations, models


class Migration(migrations.Migration):
    atomic = False

    dependencies = [
        ("saturation_engine", "0033_merge_20260928_1713"),
    ]

    operations = [
        migrations.RunSQL("SET lock_timeout = '15s'", reverse_sql="RESET lock_timeout"),
        migrations.AddField(model_name="winnerv2", name="sellability_score",
                            field=models.FloatField(blank=True, null=True)),
        migrations.AddField(model_name="winnerv2", name="sellability_stock",
                            field=models.FloatField(blank=True, null=True)),
        migrations.AddField(model_name="winnerv2", name="sellability_private",
                            field=models.FloatField(blank=True, null=True)),
        migrations.AddField(model_name="winnerv2", name="sellability_price",
                            field=models.FloatField(blank=True, null=True)),
        migrations.AddField(model_name="winnerv2", name="sellability_category",
                            field=models.FloatField(blank=True, null=True)),
        migrations.AddField(model_name="winnerv2", name="sellability_version",
                            field=models.CharField(blank=True, max_length=16, null=True)),
        migrations.AddField(model_name="winnerv2", name="sellability_breakdown",
                            field=models.JSONField(blank=True, null=True)),
        migrations.RunSQL("RESET lock_timeout", reverse_sql="SET lock_timeout = '15s'"),
    ]
