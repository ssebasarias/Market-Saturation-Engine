# ranking-v2 (agente-ranking; D-230…D-239, docs/winners-v2.md §12).
#
# winners_v2: is_deliverable, winner_score_v2, rank_v2, ranking_version, ranking_breakdown. ADD COLUMN nullable sin
# default: solo cambia el catálogo de PostgreSQL, no reescribe la tabla; NULL = el build no se ordenó con ranking-v2.
# Las columnas v1 (is_candidate, rank, winner_score, verification_status, breakdown) no se tocan.
# Índice parcial (build_version, rank_v2) WHERE is_deliverable: la lista «Entregables» de la API en orden rank_v2.
#
# `mse_dev` es compartida (loader cada 5 min, API, otros agentes): lock_timeout como en 0023.
#
# Numerada después de la hoja de desarrollo (0023_supplier_identity).

from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('saturation_engine', '0023_supplier_identity'),
    ]

    operations = [
        migrations.RunSQL("SET LOCAL lock_timeout = '15s'", reverse_sql=migrations.RunSQL.noop),
        migrations.AddField(
            model_name='winnerv2',
            name='is_deliverable',
            field=models.BooleanField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name='winnerv2',
            name='rank_v2',
            field=models.IntegerField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name='winnerv2',
            name='ranking_breakdown',
            field=models.JSONField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name='winnerv2',
            name='ranking_version',
            field=models.CharField(blank=True, max_length=16, null=True),
        ),
        migrations.AddField(
            model_name='winnerv2',
            name='winner_score_v2',
            field=models.FloatField(blank=True, null=True),
        ),
        migrations.AddIndex(
            model_name='winnerv2',
            index=models.Index(condition=models.Q(('is_deliverable', True)), fields=['build_version', 'rank_v2'], name='winners_v2_deliv_rank_idx'),
        ),
    ]
