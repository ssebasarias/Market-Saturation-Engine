"""Categoría de Dropi limpia por listado y por clúster (D-472 (b), H-515, docs/ui-v2.md).

* ``products.category_primary`` / ``category_version``: ADD COLUMN nullable sin default (como
  0003_hygiene_fields para ``hygiene_version``) — no reescribe la tabla, se llena aparte con
  ``manage.py compute_product_categories`` (idempotente, ``--only-missing``).
* ``clusters_v2.category_primary``: moda del clúster; se llena aparte con
  ``manage.py compute_category_rollup --build <version>``. Su índice usa
  ``CREATE INDEX CONCURRENTLY`` (como 0025 para ``winners_v2.sat_view_m``) porque ``clusters_v2``
  tiene escrituras concurrentes del refresco en curso (``cv2.8``, agente-refresco-cv28): un índice
  normal tomaría un lock que bloquearía esas escrituras. Migración no atómica; ``lock_timeout`` de
  sesión para que un ALTER no se quede esperando detrás de una consulta larga.

Numerada después de la hoja de desarrollo (0025_winner_saturation_explorer).
"""

from django.contrib.postgres.operations import AddIndexConcurrently
from django.db import migrations, models


class Migration(migrations.Migration):
    atomic = False

    dependencies = [
        ('saturation_engine', '0025_winner_saturation_explorer'),
    ]

    operations = [
        migrations.RunSQL("SET lock_timeout = '15s'", reverse_sql="RESET lock_timeout"),
        migrations.AddField(
            model_name='product',
            name='category_primary',
            field=models.CharField(blank=True, max_length=100, null=True),
        ),
        migrations.AddField(
            model_name='product',
            name='category_version',
            field=models.CharField(blank=True, max_length=16, null=True),
        ),
        migrations.AddField(
            model_name='clusterv2',
            name='category_primary',
            field=models.CharField(blank=True, max_length=100, null=True),
        ),
        AddIndexConcurrently(
            model_name='clusterv2',
            index=models.Index(fields=['category_primary'], name='clv2_category_primary_idx'),
        ),
        migrations.RunSQL("RESET lock_timeout", reverse_sql="SET lock_timeout = '15s'"),
    ]
