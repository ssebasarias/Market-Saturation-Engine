"""Competencia por marca o nombre propio ``marca-v1`` (agente-marca; D-524, D-560…D-564).

winners_v2: el nombre distintivo del título (``brand_phrase``), las identidades de proveedor que venden el producto con
ese nombre en el catálogo activo (``brand_suppliers``) y sus listados (``brand_listings``), ``brand_version`` y
``brand_breakdown``. ADD COLUMN nullable sin default: solo cambia el catálogo de PostgreSQL, no reescribe la tabla;
NULL = no medido. Sin índice: la API lee la columna sobre las filas de un build (índice de ``build_version``).

``lock_timeout`` de sesión (como 0023…0028) para que el ALTER no se quede esperando detrás de una consulta larga.
Depende de ``0030_merge_20260928_1331`` (hoja de desarrollo al empezar), no de ``0031_winner_vigencia``, que otro agente
crea en paralelo: el orquestador añade la migración de unión al fusionar las dos ramas.
"""

from django.db import migrations, models


class Migration(migrations.Migration):
    atomic = False

    dependencies = [
        ("saturation_engine", "0030_merge_20260928_1331"),
    ]

    operations = [
        migrations.RunSQL("SET lock_timeout = '15s'", reverse_sql="RESET lock_timeout"),
        migrations.AddField(model_name="winnerv2", name="brand_phrase",
                            field=models.CharField(blank=True, max_length=64, null=True)),
        migrations.AddField(model_name="winnerv2", name="brand_suppliers",
                            field=models.IntegerField(blank=True, null=True)),
        migrations.AddField(model_name="winnerv2", name="brand_listings",
                            field=models.IntegerField(blank=True, null=True)),
        migrations.AddField(model_name="winnerv2", name="brand_version",
                            field=models.CharField(blank=True, max_length=16, null=True)),
        migrations.AddField(model_name="winnerv2", name="brand_breakdown",
                            field=models.JSONField(blank=True, null=True)),
        migrations.RunSQL("RESET lock_timeout", reverse_sql="SET lock_timeout = '15s'"),
    ]
