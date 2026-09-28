"""Competencia por concepto ``concepto-v1`` (agente-concepto; D-518 (1), D-535, D-540…D-544, docs/winners-v2.md §17).

winners_v2: identidades de proveedor que venden el concepto del clúster buscándolo como un dropshipper
(``concept_suppliers``), sus listados (``concept_listings``), nivel ``low``/``mid``/``high``/``saturated``
(``concept_level``; NULL = no medido o concepto sin determinar), las búsquedas (``concept_queries``),
``concept_version`` y ``concept_breakdown``. ADD COLUMN nullable sin default: solo cambia el catálogo de PostgreSQL, no
reescribe la tabla; NULL = no medido. Las columnas v1, ranking, sat-v1 y tipo-v1 no se tocan. Sin índice: los filtros
se aplican sobre las filas de una vista (índice de 0025).

``lock_timeout`` de sesión (como 0023…0026) para que el ALTER no se quede esperando detrás de una consulta larga.
Numerada después de la hoja de desarrollo (``0027_merge_20260928_1047``).
"""

from django.db import migrations, models


class Migration(migrations.Migration):
    atomic = False

    dependencies = [
        ("saturation_engine", "0027_merge_20260928_1047"),
    ]

    operations = [
        migrations.RunSQL("SET lock_timeout = '15s'", reverse_sql="RESET lock_timeout"),
        migrations.AddField(model_name="winnerv2", name="concept_suppliers",
                            field=models.IntegerField(blank=True, null=True)),
        migrations.AddField(model_name="winnerv2", name="concept_listings",
                            field=models.IntegerField(blank=True, null=True)),
        migrations.AddField(model_name="winnerv2", name="concept_level",
                            field=models.CharField(blank=True, max_length=12, null=True)),
        migrations.AddField(model_name="winnerv2", name="concept_queries",
                            field=models.JSONField(blank=True, null=True)),
        migrations.AddField(model_name="winnerv2", name="concept_version",
                            field=models.CharField(blank=True, max_length=16, null=True)),
        migrations.AddField(model_name="winnerv2", name="concept_breakdown",
                            field=models.JSONField(blank=True, null=True)),
        migrations.RunSQL("RESET lock_timeout", reverse_sql="SET lock_timeout = '15s'"),
    ]
