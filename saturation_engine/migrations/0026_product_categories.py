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

Todo el lado de BD usa ``IF NOT EXISTS`` (``RunSQL`` dentro de ``SeparateDatabaseAndState``, el
estado de Django queda igual que un ``AddField``/``AddIndex`` normal): al competir por el lock de
``ALTER TABLE`` con las consultas de ``cv2.8`` en curso, varios intentos de ``migrate`` cortaron a
mitad de camino (``canceling statement due to lock timeout``, no atómica) y uno de ellos alcanzó a
crear ``products.category_primary``/``category_version`` antes de fallar en el siguiente paso, sin
que ``django_migrations`` quedara con la fila (la migración entera no se completó). Un ``AddField``
normal sobre una columna que ya existe falla con «column already exists»; con ``IF NOT EXISTS`` el
mismo `py manage.py migrate` se puede reintentar tantas veces como haga falta sin mirar a mano qué
quedó a medias.

Numerada después de la hoja de desarrollo (0025_winner_saturation_explorer).
"""

from django.db import migrations, models


class Migration(migrations.Migration):
    atomic = False

    dependencies = [
        ('saturation_engine', '0025_winner_saturation_explorer'),
    ]

    operations = [
        migrations.RunSQL("SET lock_timeout = '15s'", reverse_sql="RESET lock_timeout"),
        migrations.SeparateDatabaseAndState(
            state_operations=[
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
            ],
            database_operations=[
                migrations.RunSQL(
                    "ALTER TABLE products ADD COLUMN IF NOT EXISTS category_primary varchar(100) NULL",
                    reverse_sql="ALTER TABLE products DROP COLUMN IF EXISTS category_primary",
                ),
                migrations.RunSQL(
                    "ALTER TABLE products ADD COLUMN IF NOT EXISTS category_version varchar(16) NULL",
                    reverse_sql="ALTER TABLE products DROP COLUMN IF EXISTS category_version",
                ),
            ],
        ),
        migrations.SeparateDatabaseAndState(
            state_operations=[
                migrations.AddField(
                    model_name='clusterv2',
                    name='category_primary',
                    field=models.CharField(blank=True, max_length=100, null=True),
                ),
            ],
            database_operations=[
                migrations.RunSQL(
                    "ALTER TABLE clusters_v2 ADD COLUMN IF NOT EXISTS category_primary varchar(100) NULL",
                    reverse_sql="ALTER TABLE clusters_v2 DROP COLUMN IF EXISTS category_primary",
                ),
            ],
        ),
        migrations.SeparateDatabaseAndState(
            state_operations=[
                migrations.AddIndex(
                    model_name='clusterv2',
                    index=models.Index(fields=['category_primary'], name='clv2_category_primary_idx'),
                ),
            ],
            database_operations=[
                # CREATE INDEX CONCURRENTLY cannot run inside a transaction; safe here because
                # atomic = False (each operation runs in its own autocommit statement, same as
                # AddIndexConcurrently in migration 0025).
                migrations.RunSQL(
                    "CREATE INDEX CONCURRENTLY IF NOT EXISTS clv2_category_primary_idx "
                    "ON clusters_v2 (category_primary)",
                    reverse_sql="DROP INDEX CONCURRENTLY IF EXISTS clv2_category_primary_idx",
                ),
            ],
        ),
        migrations.RunSQL("RESET lock_timeout", reverse_sql="SET lock_timeout = '15s'"),
    ]
