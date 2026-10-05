from django.db import models
from django.utils import timezone


class MarketScan(models.Model):
    """Una búsqueda de competidores de un producto (``comp-v0``, agente-competencia; D-660…D-669, propuestas).

    Una fila por (producto representativo, versión): caché y punto de reanudación de ``fetch_competitors``. El producto
    es el representativo del clúster (``clusters_v2.representative_product_id``), estable entre builds: un build nuevo
    con el mismo representativo reutiliza la búsqueda. ``cluster_id`` y ``build_version`` dicen de dónde salió.

    ``status``: ``ok`` (búsquedas hechas; puede tener 0 competidores: «sin competidores»), ``bloqueado`` (el buscador
    pidió el reto anti-bots), ``fallido`` (error de red o del buscador). Solo ``ok`` cuenta como medido.
    No cambia el orden ni los filtros de la API: el bloque ``market`` es informativo.
    """

    STATUS_CHOICES = (("ok", "ok"), ("bloqueado", "bloqueado"), ("fallido", "fallido"))

    product_id = models.BigIntegerField()
    version = models.CharField(max_length=16)
    cluster_id = models.BigIntegerField(null=True, blank=True)
    build_version = models.CharField(max_length=32, null=True, blank=True)
    engine = models.CharField(max_length=32)  # ddg / brave / file:<origen>
    status = models.CharField(max_length=16, choices=STATUS_CHOICES)
    error = models.TextField(null=True, blank=True)
    title = models.TextField(null=True, blank=True)  # título canónico del clúster al buscar
    cost = models.FloatField(null=True, blank=True)  # costo del proveedor en Dropi (COP) al buscar
    queries = models.JSONField(default=list, blank=True)
    # Resultados del buscador por consulta: [{query, results: [{url, title, snippet}], error}]
    serp = models.JSONField(default=list, blank=True)
    n_results = models.IntegerField(default=0)  # URLs devueltas (todas las consultas, sin repetir)
    n_candidates = models.IntegerField(default=0)  # tras quitar marketplaces, redes y Dropi
    n_stores_checked = models.IntegerField(default=0)
    n_competitors = models.IntegerField(default=0)  # tiendas distintas con el mismo producto, en COP
    n_shopify = models.IntegerField(default=0)  # … de ellas, Shopify
    # … de ellas, con píxel de Meta (``fbq(``, ``fbevents.js``, ``facebook_pixel`` de Shopify) o de TikTok
    # (``analytics.tiktok.com``, ``ttq.load``, ``pixelCode``) en el HTML público: probablemente pautan.
    n_meta_pixel = models.IntegerField(default=0)
    n_tiktok_pixel = models.IntegerField(default=0)
    # Cada tienda visitada: [{domain, url, platform, status (ok / cerrada / sin_dns / robots / error), error, meta,
    # tiktok, n_products}]. Las tiendas Shopify cerradas (HTTP 402) y los dominios que ya no resuelven también cuentan.
    stores = models.JSONField(default=list, blank=True)
    n_requests = models.IntegerField(default=0)
    fetched_at = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = "market_scans"
        constraints = [
            models.UniqueConstraint(fields=["product_id", "version"], name="market_scans_product_version_uniq"),
        ]

    def __str__(self):
        return f"MarketScan {self.product_id} {self.version}: {self.status} ({self.n_competitors})"


class MarketCompetitor(models.Model):
    """Un producto de una tienda hallada para un ``MarketScan`` (coincida o no: los descartes quedan para auditar).

    ``match``: ``mismo`` (coseno bge-m3 del título ≥ τ_same, o ≥ τ_maybe con la foto igual por pHash), ``parecido``
    (≥ τ_maybe sin foto que lo confirme) o ``distinto``. Precios en la moneda de la tienda (``currency``; COP casi
    siempre); la API solo usa ``mismo`` en COP para el rango de precios.
    """

    MATCH_CHOICES = (("mismo", "mismo"), ("parecido", "parecido"), ("distinto", "distinto"))

    scan = models.ForeignKey(MarketScan, on_delete=models.CASCADE, related_name="competitors")
    product_id = models.BigIntegerField(db_index=True)
    version = models.CharField(max_length=16)
    url = models.TextField()
    domain = models.CharField(max_length=255, db_index=True)
    platform = models.CharField(max_length=32, null=True, blank=True)  # shopify / woocommerce / vtex / … / otro
    is_shopify = models.BooleanField(default=False)
    country = models.CharField(max_length=8, null=True, blank=True)  # /meta.json de Shopify
    currency = models.CharField(max_length=8, null=True, blank=True)
    title = models.TextField(null=True, blank=True)
    price = models.FloatField(null=True, blank=True)
    compare_at = models.FloatField(null=True, blank=True)  # precio «antes» tachado
    available = models.BooleanField(null=True, blank=True)
    image_url = models.TextField(null=True, blank=True)
    title_cos = models.FloatField(null=True, blank=True)
    phash_hamming = models.IntegerField(null=True, blank=True)  # mínima con las fotos del clúster
    match = models.CharField(max_length=12, choices=MATCH_CHOICES)
    via = models.CharField(max_length=24, null=True, blank=True)  # product.js / products.json / jsonld / og
    # Píxeles en el HTML público de la tienda (None = la página no se pudo leer); ids para agrupar tiendas de un dueño.
    has_meta_pixel = models.BooleanField(null=True, blank=True)
    has_tiktok_pixel = models.BooleanField(null=True, blank=True)
    pixel_ids = models.JSONField(null=True, blank=True)  # {"meta": [...], "tiktok": [...]}
    source_query = models.TextField(null=True, blank=True)
    fetched_at = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = "market_competitors"
        constraints = [
            models.UniqueConstraint(fields=["scan", "url"], name="market_competitors_scan_url_uniq"),
        ]

    def __str__(self):
        return f"MarketCompetitor {self.domain} {self.price} ({self.match})"
