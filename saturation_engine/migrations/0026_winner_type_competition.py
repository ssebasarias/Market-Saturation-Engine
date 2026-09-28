"""Competencia del tipo de producto ``tipo-v1`` (agente-competencia-tipo; D-472 (c), D-505…D-509, docs/winners-v2.md §15).

winners_v2: identidades de proveedor que venden productos del mismo tipo (``type_suppliers``), listados del tipo
(``type_listings``), nivel ``low``/``mid``/``high`` (``type_level``), ``type_version``, ``type_breakdown`` y el grupo
de tipo con su clase «de catálogo» / «héroe» (``type_group``, ``type_kind``; D-473). ADD COLUMN
nullable sin default: solo cambia el catálogo de PostgreSQL, no reescribe la tabla; NULL = no medido. Las columnas
v1, ranking-v2 y sat-v1 no se tocan. Sin índice: el filtro se aplica sobre las filas de una vista (índice de 0025).

``lock_timeout`` de sesión (como 0023…0025) para que el ALTER no se quede esperando detrás de una consulta larga.

Numerada después de la hoja de desarrollo (0025_winner_saturation_explorer). Si otra rama del 28 sep (categorías,
ranking-v4) también añade una 0026, al fusionar hace falta renumerar o una migración de unión.
"""

from django.db import migrations, models


class Migration(migrations.Migration):
    atomic = False

    dependencies = [
        ("saturation_engine", "0025_winner_saturation_explorer"),
    ]

    operations = [
        migrations.RunSQL("SET lock_timeout = '15s'", reverse_sql="RESET lock_timeout"),
        migrations.AddField(model_name="winnerv2", name="type_suppliers",
                            field=models.IntegerField(blank=True, null=True)),
        migrations.AddField(model_name="winnerv2", name="type_listings",
                            field=models.IntegerField(blank=True, null=True)),
        migrations.AddField(model_name="winnerv2", name="type_level",
                            field=models.CharField(blank=True, max_length=8, null=True)),
        migrations.AddField(model_name="winnerv2", name="type_version",
                            field=models.CharField(blank=True, max_length=16, null=True)),
        migrations.AddField(model_name="winnerv2", name="type_breakdown",
                            field=models.JSONField(blank=True, null=True)),
        migrations.AddField(model_name="winnerv2", name="type_group",
                            field=models.IntegerField(blank=True, null=True)),
        migrations.AddField(model_name="winnerv2", name="type_kind",
                            field=models.CharField(blank=True, max_length=8, null=True)),
        migrations.RunSQL("RESET lock_timeout", reverse_sql="SET lock_timeout = '15s'"),
    ]
