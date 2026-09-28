# H-566 / H-570 / D-550 (agente-reembed, 2026-09-28): ¿el embedding de una imagen es el de la foto que tiene hoy?
#
# * image_embeddings.source_url: product_images.url leída al vectorizar (NULL = anterior a esta migración).
# * image_embeddings.stale_since: la fila cambió de foto después de vectorizarla; el vectorizador la vuelve a
#   vectorizar y limpia la marca. Índice parcial: la cola son pocas filas entre cientos de miles.
#
# Solo añade columnas NULL y un índice parcial (sin reescribir la tabla). Depende de 0028_photo_content; en mse_dev
# también está aplicada 0028_winner_concept_competition (rama feat/concepto): al fusionar las dos ramas en
# desarrollo hará falta `py manage.py makemigrations --merge` (0030_merge_…), sin operaciones.

from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('saturation_engine', '0028_photo_content'),
    ]

    operations = [
        migrations.AddField(
            model_name='imageembedding',
            name='source_url',
            field=models.TextField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name='imageembedding',
            name='stale_since',
            field=models.DateTimeField(blank=True, null=True),
        ),
        migrations.AddIndex(
            model_name='imageembedding',
            index=models.Index(condition=models.Q(('stale_since__isnull', False)), fields=['product'],
                               name='img_emb_stale_idx'),
        ),
    ]
