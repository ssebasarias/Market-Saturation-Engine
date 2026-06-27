from django.db import migrations
from pgvector.django import VectorExtension


class Migration(migrations.Migration):
    """Enable the pgvector `vector` extension before any VectorField table is created."""

    initial = True
    dependencies = []
    operations = [VectorExtension()]
