# Identidad de proveedor (agente-proveedores; D-183, D-214 → D-220, D-221).
#
# * supplier_groups: una fila por cuenta de `suppliers` (supplier_id PK/FK) con su identidad (`group_id` = menor
#   supplier_id del grupo), la versión de las reglas (`sg-v1`), el enlace que la unió (`reason`) y la evidencia
#   normalizada. La llena `manage.py build_supplier_groups --version sg-v1`; esta migración no inserta nada.
# * clusters_v2.n_accounts (cuentas distintas) y clusters_v2.supplier_identity_version (con qué versión de
#   supplier_groups se contó n_suppliers; NULL = cuentas, como antes). ADD COLUMN nullable sin default: solo cambia el
#   catálogo de PostgreSQL, no reescribe la tabla.
#
# `mse_dev` es compartida (loader cada 5 min, API, otros agentes): lock_timeout evita que el ALTER TABLE espere detrás
# de una lectura larga de clusters_v2 y bloquee a los demás; si vence, la migración falla y se reintenta.
#
# Numerada después de la hoja de desarrollo (0022_hardening).

import django.db.models.deletion
import django.utils.timezone
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("saturation_engine", "0022_hardening"),
    ]

    operations = [
        migrations.RunSQL("SET LOCAL lock_timeout = '15s'", reverse_sql=migrations.RunSQL.noop),
        migrations.AddField(
            model_name="clusterv2",
            name="n_accounts",
            field=models.IntegerField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name="clusterv2",
            name="supplier_identity_version",
            field=models.CharField(blank=True, max_length=16, null=True),
        ),
        migrations.CreateModel(
            name="SupplierGroup",
            fields=[
                (
                    "supplier",
                    models.OneToOneField(
                        db_column="supplier_id",
                        on_delete=django.db.models.deletion.CASCADE,
                        primary_key=True,
                        related_name="identity_group",
                        serialize=False,
                        to="saturation_engine.supplier",
                    ),
                ),
                ("group_id", models.BigIntegerField(db_index=True)),
                ("version", models.CharField(db_index=True, max_length=16)),
                (
                    "reason",
                    models.CharField(
                        choices=[
                            ("phone", "Mismo teléfono"),
                            ("url", "Misma URL de tienda"),
                            ("name_person", "Mismo nombre de tienda y de persona"),
                            ("name_city", "Mismo nombre de tienda y ciudad"),
                            ("self", "Cuenta sola"),
                        ],
                        max_length=16,
                    ),
                ),
                ("evidence", models.JSONField(blank=True, default=dict)),
                ("created_at", models.DateTimeField(default=django.utils.timezone.now)),
            ],
            options={
                "db_table": "supplier_groups",
                "indexes": [models.Index(fields=["version", "group_id"], name="supgroups_version_group_idx")],
            },
        ),
    ]
