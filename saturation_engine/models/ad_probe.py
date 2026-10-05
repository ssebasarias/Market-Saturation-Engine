from django.db import models
from django.utils import timezone


class AdProbe(models.Model):
    """Sonda de pauta en la Biblioteca de anuncios de Meta, anotada **a mano** por una persona (``meta-v0``,
    agente-meta-2; D-670…D-674, propuestas; research 08 §2.2 y D-626).

    MSE nunca consulta a Meta (los términos lo prohíben, H-646): la tarjeta de ``/v2/ganadores`` arma la URL de la
    búsqueda (país CO, anuncios activos, frase exacta de la consulta) y la persona escribe lo que ve. Una fila por
    consulta hecha; se conservan todas (la pauta cambia: dos filas de la misma consulta muestran la tendencia) y la
    tarjeta muestra la más reciente. La consulta es la misma que usa Google Trends (``services/trends/queries``), así
    que la sonda sirve a todos los builds con ese concepto; ``cluster_id`` y ``build_version`` solo dicen desde qué
    tarjeta se anotó. Solo informativa: no cambia el orden ni los filtros.

    Los números son lo que la persona ve, no una medición: ``active_ads`` es la cabecera «~N resultados» (cuenta
    creativos, no anunciantes; research 08 §1.3) y ``advertisers`` son las páginas distintas entre las tarjetas
    relevantes. NULL = no se anotó.
    """

    query = models.CharField(max_length=200)  # ``queries.query_key``: minúsculas, espacios simples
    country = models.CharField(max_length=2, default="CO")
    cluster_id = models.IntegerField(null=True, blank=True)
    build_version = models.CharField(max_length=32, null=True, blank=True)
    active_ads = models.IntegerField(null=True, blank=True)  # cabecera «~N resultados» (aprox.)
    advertisers = models.IntegerField(null=True, blank=True)  # páginas anunciantes distintas
    oldest_ad_date = models.DateField(null=True, blank=True)  # fecha de inicio del anuncio más antiguo visto
    uses_video = models.BooleanField(null=True, blank=True)
    notes = models.TextField(blank=True, default="")
    probed_by = models.CharField(max_length=80, blank=True, default="")
    probed_at = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = "ad_probes"
        indexes = [models.Index(fields=["query", "-probed_at"], name="ad_probes_query_at_idx")]

    def __str__(self):
        return f"AdProbe «{self.query}» {self.country} {self.probed_at:%Y-%m-%d}"


class AdProbeQueue(models.Model):
    """Cola diaria de la sonda de pauta (``meta-v0``, D-671; propuesta): los primeros del orden «éxito» con concepto no
    saturado que todavía no tienen ninguna sonda. La arma y mantiene ``manage.py meta_queue`` (nunca llama a Meta); una
    persona la recorre con «abrir siguiente». Una fila por consulta: ``pendiente`` hasta que se anota una sonda
    (``hecha``) o se salta (``saltada``).
    """

    STATUS = (("pendiente", "pendiente"), ("hecha", "hecha"), ("saltada", "saltada"))

    query = models.CharField(max_length=200, unique=True)
    status = models.CharField(max_length=10, choices=STATUS, default="pendiente")
    position = models.IntegerField(null=True, blank=True)  # puesto en el orden «éxito» al armarla
    winner_id = models.IntegerField(null=True, blank=True)
    cluster_id = models.IntegerField(null=True, blank=True)
    build_version = models.CharField(max_length=32, null=True, blank=True)
    title = models.CharField(max_length=300, blank=True, default="")
    category = models.CharField(max_length=100, null=True, blank=True)
    concept_level = models.CharField(max_length=16, null=True, blank=True)
    exito_score = models.FloatField(null=True, blank=True)
    url = models.TextField(blank=True, default="")
    queued_on = models.DateField(default=timezone.localdate)
    updated_at = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = "ad_probe_queue"
        indexes = [models.Index(fields=["status", "position"], name="ad_probe_queue_st_pos_idx")]
