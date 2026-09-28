"""Vigencia del censo ``vig-v1`` (agente-vigencia; H-544, D-565…D-569, docs/winners-v2.md §18).

winners_v2: ``last_seen_max`` (máximo ``products.last_seen_at`` de los productos activos del clúster, vía
``cluster_membership_v2`` del mismo build), ``vigencia`` (``vista`` / ``sin_ver_censo``) y ``vigencia_version``
(``vig-v1``). ADD COLUMN nullable sin default: solo cambia el catálogo de PostgreSQL, no reescribe la tabla; NULL =
build no medido (``py manage.py mark_vigencia``). Las columnas v1, ranking, sat-v1, tipo-v1 y concepto-v1 no se
tocan. Sin índice: el filtro ``?vigentes=1`` se aplica sobre las filas de una vista ya acotada por build (índice de
0025), como ``type_level`` / ``concept_level``.

``lock_timeout`` de sesión (como 0023…0026, 0028) para que el ALTER no se quede esperando detrás de una consulta
larga. Numerada después de la hoja de desarrollo (``0030_merge_20260928_1331``).
"""

from django.db import migrations, models


class Migration(migrations.Migration):
    atomic = False

    dependencies = [
        ("saturation_engine", "0030_merge_20260928_1331"),
    ]

    operations = [
        migrations.RunSQL("SET lock_timeout = '15s'", reverse_sql="RESET lock_timeout"),
        migrations.AddField(model_name="winnerv2", name="last_seen_max",
                            field=models.DateTimeField(blank=True, null=True)),
        migrations.AddField(model_name="winnerv2", name="vigencia",
                            field=models.CharField(blank=True, choices=[("vista", "Vista en el censo"),
                                                                        ("sin_ver_censo", "Sin ver en el censo")],
                                                   max_length=16, null=True)),
        migrations.AddField(model_name="winnerv2", name="vigencia_version",
                            field=models.CharField(blank=True, max_length=16, null=True)),
        migrations.RunSQL("RESET lock_timeout", reverse_sql="SET lock_timeout = '15s'"),
    ]
