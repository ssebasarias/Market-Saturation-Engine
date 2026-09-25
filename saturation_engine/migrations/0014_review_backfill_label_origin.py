# Review (H-123): migration 0011 added PairLabel.origin, but the v2 review API kept
# writing the queue only as a "[origen=<queue>] " prefix of notes (D-116). The API now
# fills the column; this copies the queue of labels saved before the fix. Data only:
# no schema change, idempotent (touches rows whose origin is still NULL).

from django.db import migrations

BACKFILL_SQL = r"""
UPDATE pair_labels
SET origin = substring(notes FROM '^\[origen=([a-z0-9_:.-]+)\]')
WHERE origin IS NULL AND notes ~ '^\[origen=[a-z0-9_:.-]+\]'
"""


class Migration(migrations.Migration):

    dependencies = [
        ("saturation_engine", "0013_merge_0005_0012"),
    ]

    operations = [
        migrations.RunSQL(BACKFILL_SQL, reverse_sql=migrations.RunSQL.noop),
    ]
