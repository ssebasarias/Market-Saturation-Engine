from django.db import models
from django.utils import timezone


class ConceptTrend(models.Model):
    """Tendencia de Google Trends de una consulta de concepto (``tr-v1``, agente-tendencias; D-620…D-624).

    Una fila por (consulta, país, versión): caché de ``fetch_trends``. La consulta es la búsqueda de concepto de un
    ganador (``concept_queries``) o su título limpio (``services/trends/queries.py``); la API la busca por texto, así
    que la misma tendencia sirve a todos los builds con ese concepto. No depende de ningún build ni cambia el orden.

    ``status``: ``ok`` (serie con datos), ``sin_datos`` (Trends no tiene volumen: todas las semanas en 0 o sin serie;
    «demasiado nicho») o ``fallido`` (429 o error tras los reintentos; ``error`` dice cuál). Las métricas están en
    ``services/trends/metrics.py``; las series se guardan para recalcularlas sin volver a pedirlas.
    """

    STATUS_CHOICES = (("ok", "ok"), ("sin_datos", "sin datos"), ("fallido", "fallido"))

    query = models.CharField(max_length=200)
    geo = models.CharField(max_length=8, default="CO")
    version = models.CharField(max_length=16)
    status = models.CharField(max_length=16, choices=STATUS_CHOICES)
    error = models.TextField(null=True, blank=True)
    # Índice frente al término ancla en la misma petición: 100 × Σ consulta / Σ ancla (12 meses); comparable entre
    # consultas. ``anchor_resolution`` = máximo semanal de la consulta en esa petición (< 5: índice grueso).
    anchor = models.CharField(max_length=100, null=True, blank=True)
    anchor_index = models.FloatField(null=True, blank=True)
    anchor_resolution = models.IntegerField(null=True, blank=True)
    level_12m = models.FloatField(null=True, blank=True)  # media en su propia escala 0–100 (forma, no volumen)
    slope_3m = models.FloatField(null=True, blank=True)  # media 13 semanas / media 52 − 1
    yoy = models.FloatField(null=True, blank=True)  # últimas 52 semanas / 52 anteriores − 1 (serie de 5 años)
    # últimas 13 semanas / las mismas 13 semanas un año antes − 1 (serie de 5 años): la pendiente sin la temporada
    recent_yoy = models.FloatField(null=True, blank=True)
    nonzero_share = models.FloatField(null=True, blank=True)
    sparse = models.BooleanField(null=True, blank=True)
    peak_months_12m = models.JSONField(null=True, blank=True)
    season = models.JSONField(null=True, blank=True)  # perfil mensual de 5 años (metrics.seasonality)
    series_12m = models.JSONField(null=True, blank=True)  # [[fecha, valor], ...] de la consulta sola
    series_5y = models.JSONField(null=True, blank=True)
    series_anchor = models.JSONField(null=True, blank=True)  # [[fecha, consulta, ancla], ...] en la misma petición
    related_top = models.JSONField(null=True, blank=True)  # [{query, value, formatted, need, need_sub, need_hits}]
    related_rising = models.JSONField(null=True, blank=True)
    needs = models.JSONField(null=True, blank=True)  # needs.needs_summary
    context = models.JSONField(null=True, blank=True)  # quién la pidió: ganadores, categoría, papel de la consulta
    n_requests = models.IntegerField(null=True, blank=True)
    fetched_at = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = "concept_trends"
        constraints = [
            models.UniqueConstraint(fields=["query", "geo", "version"], name="concept_trends_query_geo_version_uniq"),
        ]

    def __str__(self):
        return f"ConceptTrend «{self.query}» {self.geo} {self.version}: {self.status}"
