"""Explorador por saturación ``sat-v1`` (agente-ui-filtros; D-420…D-429, docs/winners-v2.md §14).

winners_v2: P(S ≤ m) para m = 1…4 (``p_le1``…``p_le4``), la vista mínima que contiene al clúster (``sat_view_m``), la
compuerta de valor evaluada en todo clúster con k ≤ 4 (``gate_passed``) con los valores para filtrar
(``value_sale_price``, ``value_margin_abs``, ``value_margin_rel``), la parte de valor del orden (``value_score``), el
indicio de demanda de los inventarios privados (``demand_users``, ``demand_units``; D-425), ``explorer_version`` y
``explorer_breakdown``. ADD COLUMN nullable sin default: solo cambia el catálogo de PostgreSQL, no
reescribe la tabla; NULL = el build no se puntuó con el explorador. Las columnas v1 y ranking-v2 no se tocan.

Índice parcial (build_version, sat_view_m) WHERE sat_view_m IS NOT NULL con ``CREATE INDEX CONCURRENTLY`` (migración
no atómica, como 0019): aplicarla en la ``mse_dev`` compartida no bloquea a quien escriba ``winners_v2``.
``lock_timeout`` de sesión (como 0023/0024) para que un ALTER no se quede esperando detrás de una consulta larga.

Numerada después de la hoja de desarrollo (0024_winner_ranking_v2).
"""

from django.contrib.postgres.operations import AddIndexConcurrently
from django.db import migrations, models


class Migration(migrations.Migration):
    atomic = False

    dependencies = [
        ("saturation_engine", "0024_winner_ranking_v2"),
    ]

    operations = [
        migrations.RunSQL("SET lock_timeout = '15s'", reverse_sql="RESET lock_timeout"),
        migrations.AddField(model_name="winnerv2", name="p_le1", field=models.FloatField(blank=True, null=True)),
        migrations.AddField(model_name="winnerv2", name="p_le2", field=models.FloatField(blank=True, null=True)),
        migrations.AddField(model_name="winnerv2", name="p_le3", field=models.FloatField(blank=True, null=True)),
        migrations.AddField(model_name="winnerv2", name="p_le4", field=models.FloatField(blank=True, null=True)),
        migrations.AddField(model_name="winnerv2", name="sat_view_m",
                            field=models.SmallIntegerField(blank=True, null=True)),
        migrations.AddField(model_name="winnerv2", name="gate_passed",
                            field=models.BooleanField(blank=True, null=True)),
        migrations.AddField(model_name="winnerv2", name="value_sale_price",
                            field=models.FloatField(blank=True, null=True)),
        migrations.AddField(model_name="winnerv2", name="value_margin_abs",
                            field=models.FloatField(blank=True, null=True)),
        migrations.AddField(model_name="winnerv2", name="value_margin_rel",
                            field=models.FloatField(blank=True, null=True)),
        migrations.AddField(model_name="winnerv2", name="value_score", field=models.FloatField(blank=True, null=True)),
        migrations.AddField(model_name="winnerv2", name="demand_users",
                            field=models.IntegerField(blank=True, null=True)),
        migrations.AddField(model_name="winnerv2", name="demand_units",
                            field=models.FloatField(blank=True, null=True)),
        migrations.AddField(model_name="winnerv2", name="explorer_version",
                            field=models.CharField(blank=True, max_length=16, null=True)),
        migrations.AddField(model_name="winnerv2", name="explorer_breakdown",
                            field=models.JSONField(blank=True, null=True)),
        AddIndexConcurrently(
            model_name="winnerv2",
            index=models.Index(
                condition=models.Q(("sat_view_m__isnull", False)),
                fields=["build_version", "sat_view_m"],
                name="winners_v2_sat_view_idx",
            ),
        ),
        migrations.RunSQL("RESET lock_timeout", reverse_sql="SET lock_timeout = '15s'"),
    ]
