"""Registro de builds v2 con estado explícito (D-125, D-170).

Una fila por build (``build_version``). ``build_clusters_v2`` la pone en ``building`` al
empezar y en ``ready`` al terminar (``failed`` si lanza una excepción); ``score_winners_v2``
anota en ``summary["winners"]`` que los ganadores del build están puntuados;
``publish_build`` la pasa a ``published``. Solo puede haber **un** build publicado por
``kind`` (índice único parcial). La API v2 muestra por defecto el build publicado y, si no
hay ninguno, el build ``ready`` más reciente con ganadores; nunca uno ``building`` o
``failed`` (``views/v2/common.latest_build``).
"""

from django.db import models
from django.db.models import Q


class BuildRegistry(models.Model):
    KIND_CLUSTERS = "clusters"
    KIND_CHOICES = [(KIND_CLUSTERS, "clústeres v2")]

    STATUS_BUILDING = "building"
    STATUS_READY = "ready"
    STATUS_PUBLISHED = "published"
    STATUS_FAILED = "failed"
    STATUS_CHOICES = [
        (STATUS_BUILDING, "construyéndose"),
        (STATUS_READY, "listo"),
        (STATUS_PUBLISHED, "publicado"),
        (STATUS_FAILED, "fallido"),
    ]
    #: estados que la API nunca elige por defecto
    HIDDEN_STATUSES = (STATUS_BUILDING, STATUS_FAILED)

    build_version = models.CharField(max_length=32, primary_key=True)
    kind = models.CharField(max_length=16, choices=KIND_CHOICES, default=KIND_CLUSTERS)
    status = models.CharField(max_length=16, choices=STATUS_CHOICES, db_index=True)
    started_at = models.DateTimeField(null=True, blank=True)
    finished_at = models.DateTimeField(null=True, blank=True)
    published_at = models.DateTimeField(null=True, blank=True)
    summary = models.JSONField(default=dict, blank=True)
    notes = models.TextField(blank=True, default="")

    class Meta:
        db_table = "build_registry"
        constraints = [
            models.UniqueConstraint(
                fields=["kind"], condition=Q(status="published"), name="build_registry_one_published_per_kind"
            ),
        ]

    def __str__(self) -> str:  # pragma: no cover - trivial
        return f"{self.kind}:{self.build_version} [{self.status}]"
