"""
Modelos del pipeline v2 ("Recuperar → Emparejar → Escalar → Verificar").

Dos niveles de agrupación:
  * FAMILY  — concepto/línea de producto (p. ej. "peluche de juguete"): agrupa
              clústeres PRODUCT que comparten función y tipo de objeto.
  * PRODUCT — mismo artículo físico vendido por distintos proveedores; las
              variantes (color, talla, personaje, cantidad) pertenecen al mismo
              clúster PRODUCT.

La saturación se mide en el nivel PRODUCT como número de proveedores distintos
activos con listados vendibles (`listing_kind = PRODUCT`). Ver
`docs/bitacora/plan-v2.md` y la decisión D-013.
"""

from django.db import models

from .product import Product


class ClusterV2(models.Model):
    LEVEL_PRODUCT = "PRODUCT"
    LEVEL_FAMILY = "FAMILY"
    LEVEL_CHOICES = [(LEVEL_PRODUCT, "Producto"), (LEVEL_FAMILY, "Familia")]

    cluster_id = models.BigAutoField(primary_key=True)
    level = models.CharField(max_length=16, choices=LEVEL_CHOICES, db_index=True)
    # Clúster PRODUCT → su FAMILY. Nulo para FAMILY o mientras no se asigne.
    parent = models.ForeignKey(
        "self", null=True, blank=True, on_delete=models.SET_NULL, related_name="children"
    )
    # Clave de concepto (Concept.concept_key). Cadena, no FK: el modelo Concept vive en
    # otra rama y se fusiona después; la integridad la valida el clusterizador.
    concept_key = models.CharField(max_length=255, null=True, blank=True, db_index=True)
    dominio_uso = models.CharField(max_length=64, null=True, blank=True, db_index=True)
    # Categoría de Dropi limpia (D-472 (b)): moda de `products.category_primary` entre los listados
    # vendibles del clúster (`manage.py compute_category_rollup --build <version>`). Distinta de
    # `dominio_uso` (taxonomía LLM de concept-v2, cobertura ≈ 5 % en cv2.8, H-515): esta viene de las
    # categorías que el propio proveedor marcó en Dropi, cobertura ≈ 98.5 % de los listados activos.
    category_primary = models.CharField(max_length=100, null=True, blank=True)
    canonical_title = models.TextField(null=True, blank=True)
    representative_product = models.ForeignKey(
        Product, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )

    n_listings = models.IntegerField(default=0)
    # Proveedores distintos con listados activos de tipo PRODUCT: identidades de proveedor
    # (``supplier_groups``) si el build se hizo con ``supplier_identity_version``; si no, cuentas (D-221).
    n_suppliers = models.IntegerField(default=0, db_index=True)
    # Proveedores distintos tras verificar con el juez los pares dudosos (nulo = sin verificar); mismas unidades
    # que ``n_suppliers``.
    n_suppliers_verified = models.IntegerField(null=True, blank=True)
    # Cuentas (``supplier_id``) distintas con listados activos de tipo PRODUCT (nulo = build anterior a 0023).
    n_accounts = models.IntegerField(null=True, blank=True)
    # Versión de ``supplier_groups`` con la que se contaron las identidades (``sg-v1``); nulo = se contaron cuentas.
    supplier_identity_version = models.CharField(max_length=16, null=True, blank=True)
    price_min = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    price_median = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    price_max = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    # Coherencia interna: similitud fusionada media / mínima entre miembros (0-1).
    coherence_mean = models.FloatField(null=True, blank=True)
    coherence_min = models.FloatField(null=True, blank=True)
    competition_tier = models.CharField(max_length=16, null=True, blank=True, db_index=True)

    build_version = models.CharField(max_length=32, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "clusters_v2"
        indexes = [
            models.Index(fields=["level", "n_suppliers"], name="clv2_level_nsup_idx"),
            models.Index(fields=["level", "build_version"], name="clv2_level_build_idx"),
            # D-472 (b): added via AddIndexConcurrently (migration 0026), not a plain db_index=True —
            # clusters_v2 has concurrent writes from the running refresco.
            models.Index(fields=["category_primary"], name="clv2_category_primary_idx"),
        ]

    def __str__(self) -> str:  # pragma: no cover - trivial
        return f"ClusterV2#{self.cluster_id}[{self.level}] {self.canonical_title or ''}"


class ClusterMembershipV2(models.Model):
    JOIN_AUTO_ACCEPT = "AUTO_ACCEPT"      # score fusionado por encima de la banda de aceptación
    JOIN_JUDGE_TEXT = "JUDGE_TEXT"        # aceptado por el juez LLM (texto)
    JOIN_JUDGE_VISION = "JUDGE_VISION"    # aceptado por el juez VLM (imágenes)
    JOIN_TITLE_EXACT = "TITLE_EXACT"      # title_core idéntico entre proveedores
    JOIN_PHASH = "PHASH"                  # misma foto (hash perceptual)
    JOIN_HUMAN = "HUMAN"                  # etiqueta humana
    JOIN_SINGLETON = "SINGLETON"          # sin pares aceptados
    JOIN_PROPAGATED = "PROPAGATED"        # asignado por pertenencia de su clúster PRODUCT a una FAMILY
    JOIN_SAME_SUPPLIER = "SAME_SUPPLIER"  # variante del mismo proveedor (no cuenta como competidor)
    JOIN_SCORER = "SCORER"                # par gris aceptado por el scorer calibrado (p_same >= 0.90, D-147)

    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="memberships_v2")
    cluster = models.ForeignKey(ClusterV2, on_delete=models.CASCADE, related_name="memberships")
    level = models.CharField(max_length=16, db_index=True)
    join_method = models.CharField(max_length=32)
    join_confidence = models.FloatField(null=True, blank=True)
    build_version = models.CharField(max_length=32, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "cluster_membership_v2"
        constraints = [
            models.UniqueConstraint(
                fields=["product", "level", "build_version"], name="cmv2_product_level_build_uniq"
            ),
        ]
        indexes = [models.Index(fields=["cluster", "level"], name="cmv2_cluster_level_idx")]


class WinnerV2(models.Model):
    STATUS_UNVERIFIED = "UNVERIFIED"   # conteo sin verificar por el juez
    STATUS_PENDING = "PENDING"         # pares dudosos encolados al juez / revisión humana
    STATUS_VERIFIED = "VERIFIED"       # duplicados candidatos revisados; conteo confirmado
    STATUS_REJECTED = "REJECTED"       # la verificación encontró más proveedores: ya no es ganador
    STATUS_CHOICES = [
        (STATUS_UNVERIFIED, "Sin verificar"),
        (STATUS_PENDING, "Pendiente"),
        (STATUS_VERIFIED, "Verificado"),
        (STATUS_REJECTED, "Rechazado"),
    ]

    cluster = models.OneToOneField(ClusterV2, on_delete=models.CASCADE, related_name="winner")
    n_suppliers = models.IntegerField()
    # Probabilidad posterior de que el número real de proveedores sea ≤ 2 (research 04 §2).
    p_low_saturation = models.FloatField(null=True, blank=True)
    # Cota superior al 90 % del número de proveedores.
    s_upper90 = models.FloatField(null=True, blank=True)
    margin_est = models.FloatField(null=True, blank=True)
    winner_score = models.FloatField(default=0.0, db_index=True)
    breakdown = models.JSONField(default=dict, blank=True)
    is_candidate = models.BooleanField(default=False, db_index=True)
    rank = models.IntegerField(null=True, blank=True)
    verification_status = models.CharField(
        max_length=16, choices=STATUS_CHOICES, default=STATUS_UNVERIFIED, db_index=True
    )
    # Bitácora de la verificación: pares juzgados, veredictos, nuevos proveedores hallados.
    verification_log = models.JSONField(default=list, blank=True)
    build_version = models.CharField(max_length=32, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    # ── ranking-v2 (compuerta de valor y orden, D-230…D-239; docs/winners-v2.md §12) ──────────────────────────
    # Nulos = el build no se ordenó con ranking-v2 (``score_winners_v2 --ranking ranking-v2``). No cambian la
    # saturación: ``is_candidate``, ``rank`` y ``winner_score`` siguen siendo los de v1.
    # Candidato que pasa la compuerta de valor (False para los no candidatos y los excluidos).
    is_deliverable = models.BooleanField(null=True, blank=True)
    # Clave lexicográfica: banda de riesgo + cubeta de margen/10 + señales de producto establecido/100 + margen/10^4.
    winner_score_v2 = models.FloatField(null=True, blank=True)
    # 1…M entre los entregables por winner_score_v2 (desempate: p_low, product_id más antiguo, cluster_id).
    rank_v2 = models.IntegerField(null=True, blank=True)
    # Configuración que escribió las tres columnas anteriores (``ranking-v2``).
    ranking_version = models.CharField(max_length=16, null=True, blank=True)
    # Qué reglas de la compuerta fallaron, los valores que miró y los términos del orden.
    ranking_breakdown = models.JSONField(null=True, blank=True)

    # ── explorador por saturación ``sat-v1`` (D-420…D-429; docs/winners-v2.md §14) ─────────────────────────────
    # Nulos = el build no se puntuó con el explorador, o el clúster no tiene 1 ≤ k ≤ 4. No cambian v1 ni ranking-v2.
    # P(S ≤ m | datos) del mismo posterior de v1 (p_le2 = p_low_saturation).
    p_le1 = models.FloatField(null=True, blank=True)
    p_le2 = models.FloatField(null=True, blank=True)
    p_le3 = models.FloatField(null=True, blank=True)
    p_le4 = models.FloatField(null=True, blank=True)
    # Menor m ∈ {1…4} cuya vista contiene el clúster (seleccionado por la FDR bayesiana con P(S ≤ j), j ≤ m); la
    # vista «≤ m proveedores» es ``sat_view_m <= m``. Nulo = en ninguna vista.
    sat_view_m = models.SmallIntegerField(null=True, blank=True)
    # Compuerta de valor (versión de ranking del build) evaluada en todo clúster con 1 ≤ k ≤ 4, candidato o no.
    gate_passed = models.BooleanField(null=True, blank=True)
    # Valores de la compuerta para filtrar y ordenar: precio del proveedor (mediana de los listados vendibles, COP),
    # margen absoluto (mediana de sugerido − venta, COP) y relativo ((sugerido − venta)/sugerido, fracción).
    value_sale_price = models.FloatField(null=True, blank=True)
    value_margin_abs = models.FloatField(null=True, blank=True)
    value_margin_rel = models.FloatField(null=True, blank=True)
    # Parte del orden independiente de m: cubeta de margen/10 + señales/100 + fracción de margen/10^4 (§12.3).
    value_score = models.FloatField(null=True, blank=True)
    # Indicio de demanda (D-425): dropshippers distintos con el producto en un inventario privado de Dropi y unidades
    # que salieron de esos inventarios (suma de max(last_quantity_separed - stock, 0)); semántica inferida (H-414).
    demand_users = models.IntegerField(null=True, blank=True)
    demand_units = models.FloatField(null=True, blank=True)
    explorer_version = models.CharField(max_length=16, null=True, blank=True)
    # k, intervalo creíble 90 % de S, origen de P, motivos por m, compuerta (fallos y valores) y términos del orden.
    explorer_breakdown = models.JSONField(null=True, blank=True)

    # ── competencia del tipo de producto ``tipo-v1`` (D-472 (c), D-505…D-509; docs/winners-v2.md §15) ─────────────
    # Nulos = no medido (``score_type_competition``). No cambian v1, ranking ni el explorador sat-v1.
    # Identidades de proveedor distintas con algún listado vendible del build cuyo título (bge-m3) tiene coseno ≥ τ con
    # el centroide de títulos del clúster, más las del propio clúster; y cuántos listados hay en ese vecindario.
    type_suppliers = models.IntegerField(null=True, blank=True)
    type_listings = models.IntegerField(null=True, blank=True)
    # low / mid / high por ``type_suppliers`` (umbrales de ``TYPE_V1``).
    type_level = models.CharField(max_length=8, null=True, blank=True)
    type_version = models.CharField(max_length=16, null=True, blank=True)
    # τ, identidades y listados por τ de la rejilla, identidades propias, similitud del otro proveedor más parecido y
    # ejemplos (listados de otros proveedores) para mostrar qué es «el tipo».
    type_breakdown = models.JSONField(null=True, blank=True)
    # Grupo de tipo del clúster (D-473): mismo sustantivo principal y enlace promedio de los centroides de título; id
    # propio de la medición del build (no comparable entre builds) y si el grupo es «de catálogo» o «héroe».
    type_group = models.IntegerField(null=True, blank=True)
    type_kind = models.CharField(max_length=8, null=True, blank=True)

    # ── competencia por concepto ``concepto-v1`` (D-518 (1), D-535, D-540…D-544; docs/winners-v2.md §17) ─────────
    # Nulos = no medido (``score_concept_competition``). No cambian v1, ranking, sat-v1 ni tipo-v1.
    # Identidades de proveedor que venden el concepto buscándolo como un dropshipper (sustantivo + gancho, con
    # sinónimos y variantes de escritura) en todo el catálogo activo, más las del propio clúster; y sus listados.
    concept_suppliers = models.IntegerField(null=True, blank=True)
    concept_listings = models.IntegerField(null=True, blank=True)
    # low (≤ 3) / mid (4–6) / high (7–12) / saturated (> 12); NULL también cuando el concepto no se pudo determinar
    # (título que es solo un nombre o una marca): el conteo existe pero no es evidencia de poca competencia.
    concept_level = models.CharField(max_length=12, null=True, blank=True)
    # Las búsquedas tal como las escribiría el dropshipper («pasta dental hidroxiapatita», «hidroxiapatita»).
    concept_queries = models.JSONField(null=True, blank=True)
    concept_version = models.CharField(max_length=16, null=True, blank=True)
    # Cómo se eligió el concepto (reglas o LLM, sustantivo, gancho, estadísticas), clústeres del build que lo venden,
    # ejemplos de otros proveedores y el conteo léxico antes del filtro de accesorios.
    concept_breakdown = models.JSONField(null=True, blank=True)

    # ── vigencia del censo ``vig-v1`` (agente-vigencia; H-544, D-565…D-569; docs/winners-v2.md §18) ────────────
    # Nulos = build no medido (``mark_vigencia``). No cambian v1, ranking, sat-v1, tipo-v1 ni concepto-v1.
    # El scraper ``deep`` de Dropi (DropTools) empezó sus pasadas el 2026-09-25; antes había una importación vieja,
    # de mayo y junio (H-544). Una muestra por ID en Dropi de entregables sin ver desde antes de esa fecha mostró
    # que ≈ 40 % sigue publicado y ≈ 60 % ya no existe: no se pueden excluir a ciegas ni mostrar como buenos.
    VIGENCIA_VISTA = "vista"
    VIGENCIA_SIN_VER = "sin_ver_censo"
    VIGENCIA_CHOICES = [(VIGENCIA_VISTA, "Vista en el censo"), (VIGENCIA_SIN_VER, "Sin ver en el censo")]
    # Máximo ``products.last_seen_at`` de los productos **activos** del clúster (``cluster_membership_v2`` del mismo
    # build); NULL si el clúster no tiene ningún miembro activo, o si ninguno tiene ``last_seen_at``.
    last_seen_max = models.DateTimeField(null=True, blank=True)
    # ``vista`` si ``last_seen_max`` está en el corte del censo ``deep`` (2026-09-25 00:00 -05:00 por defecto) o
    # después; ``sin_ver_censo`` si es anterior o ``last_seen_max`` es NULL (sin evidencia de vigencia).
    vigencia = models.CharField(max_length=16, null=True, blank=True, choices=VIGENCIA_CHOICES)
    vigencia_version = models.CharField(max_length=16, null=True, blank=True)

    # ── competencia por marca o nombre propio ``marca-v1`` (D-524, D-560…D-564; agente-marca) ─────────────────────
    # Nulos = no medido (``score_brand_competition``); ``brand_version`` con ``brand_phrase`` nulo = medido, sin nombre
    # distintivo. No cambian v1, ranking, sat-v1, tipo-v1 ni concepto-v1: la API solo sube el nivel de la vista «todos».
    # El nombre propio o de modelo del título («truly», «rainbow light», «g-shock»).
    brand_phrase = models.CharField(max_length=64, null=True, blank=True)
    # Identidades de proveedor (la propia incluida) con listados activos que llevan el nombre, son coherentes con el
    # clúster (coseno bge-m3 del título ≥ τ) y llevan el uso del producto; y esos listados.
    brand_suppliers = models.IntegerField(null=True, blank=True)
    brand_listings = models.IntegerField(null=True, blank=True)
    brand_version = models.CharField(max_length=16, null=True, blank=True)
    # Conteo léxico y coherente, palabras de uso, candidatos evaluados y ejemplos de otros proveedores.
    brand_breakdown = models.JSONField(null=True, blank=True)

    # ── vendibilidad ``vend-v1`` (agente-senales; H-630…H-634, D-610…D-614, propuestas) ───────────────────────
    # Nulos = build no medido (``score_sellability``). No cambian el orden ni los filtros de la API: solo se exponen
    # en el JSON del ganador. Cada señal en 0–1; la puntuación combinada en 0–100 (services/winners_v2/sellability).
    # Puntuación combinada: 100·(0.45·demanda + 0.30·categoría + 0.25·precio), demanda = 1 − (1 − stock)(1 − privado).
    sellability_score = models.FloatField(null=True, blank=True)
    # Rotación de stock entre pasadas del scraper (bajas de stock de sus listados); NULL = ningún listado medible.
    sellability_stock = models.FloatField(null=True, blank=True)
    # Inventario privado de dropshippers (rotación Σ max(last_quantity_separed − stock, 0), usuarios distintos).
    sellability_private = models.FloatField(null=True, blank=True)
    # Banda de costo que paga la pauta contraentrega (15,000–60,000 COP → 1).
    sellability_price = models.FloatField(null=True, blank=True)
    # Afinidad medida de la categoría de Dropi con el dropshipping × factor de público B2B (insumos de tipo-v2).
    sellability_category = models.FloatField(null=True, blank=True)
    sellability_version = models.CharField(max_length=16, null=True, blank=True)
    # Valores crudos de cada señal (unidades, días, usuarios, costo, categoría, afinidad), pesos e insignias.
    sellability_breakdown = models.JSONField(null=True, blank=True)

    # ── orden «éxito» ``exito-v0`` (agente-exito; H-665…H-669, D-645…D-649, propuestas) ───────────────────────
    # Nulos = build no medido (``score_exito``). No cambian el orden por defecto ni los filtros: la API ordena por
    # ``exito_score`` solo con ``?orden=exito``, dentro de lo que ya pasa los filtros (services/winners_v2/exito).
    # 100·P(sí del dueño) estimada con los votos del «Tinder de productos» (reglas o modelo, según exito_params).
    exito_score = models.FloatField(null=True, blank=True)
    exito_version = models.CharField(max_length=16, null=True, blank=True)
    # Partes (tasa de la categoría, factores o contribuciones del modelo) y «por_que», el comentario de la tarjeta.
    exito_breakdown = models.JSONField(null=True, blank=True)

    # ── señal INVIMA ``invima-v0`` (agente-invima; H-695…H-699, D-675…D-679, propuestas) ────────────────────────
    # Nulos = build no medido (``mark_invima``). No cambian el orden ni los filtros de la API: se exponen en la tarjeta
    # y solo el orden «éxito» ``exito-v0.1`` las usa (services/winners_v2/invima).
    # Declaración de los listados de Dropi: ``codigo`` (número con formato INVIMA) | ``mencion`` («con INVIMA» sin número).
    invima_declared = models.CharField(max_length=12, null=True, blank=True)
    # Verificación en datos.gov.co: ``vigente`` | ``vencido`` | ``marca`` (probable) | ``no_encontrado``; NULL = nada que verificar.
    invima_verified = models.CharField(max_length=16, null=True, blank=True)
    invima_number = models.CharField(max_length=64, null=True, blank=True)
    invima_holder = models.CharField(max_length=255, null=True, blank=True)
    invima_expires = models.DateField(null=True, blank=True)
    invima_version = models.CharField(max_length=16, null=True, blank=True)
    # Códigos hallados, texto de la declaración, fuente (conjunto de datos), marca y producto del registro.
    invima_detail = models.JSONField(null=True, blank=True)

    class Meta:
        db_table = "winners_v2"
        indexes = [
            # Candidates of a build in rank order (winners review queue, H-150 / D-150).
            models.Index(
                fields=["build_version", "rank"], name="winners_v2_cand_rank_idx",
                condition=models.Q(is_candidate=True),
            ),
            # Deliverable candidates of a build in rank_v2 order (``?deliverable=1&ordering=rank_v2``).
            models.Index(
                fields=["build_version", "rank_v2"], name="winners_v2_deliv_rank_idx",
                condition=models.Q(is_deliverable=True),
            ),
            # Saturation explorer views of a build (``?max_suppliers=m``, D-420).
            models.Index(
                fields=["build_version", "sat_view_m"], name="winners_v2_sat_view_idx",
                condition=models.Q(sat_view_m__isnull=False),
            ),
        ]


class PairLabel(models.Model):
    """Etiqueta (humana, de Claude o de modelo) sobre un par de listados: base del conjunto de evaluación."""

    LABEL_SAME = "SAME"
    LABEL_VARIANT = "VARIANT"
    LABEL_DIFFERENT = "DIFFERENT"
    LABEL_UNSURE = "UNSURE"
    LABEL_CHOICES = [
        (LABEL_SAME, "Mismo producto"),
        (LABEL_VARIANT, "Variante del mismo producto"),
        (LABEL_DIFFERENT, "Producto distinto"),
        (LABEL_UNSURE, "No estoy seguro"),
    ]
    SOURCE_HUMAN = "HUMAN"
    #: Claude como anotador (scripts/import_claude_labels.py). Verdad-terreno de confianza como HUMAN,
    #: pero HUMAN gana si el par tiene las dos; la cola de revisión no excluye estos pares (D-190…D-192).
    #: Las fuentes de confianza y su orden: ``services.labels_common.TRUSTED_LABEL_SOURCES``.
    SOURCE_CLAUDE = "CLAUDE"
    SOURCE_LLM = "LLM"

    pid_a = models.BigIntegerField(db_index=True)
    pid_b = models.BigIntegerField(db_index=True)
    label = models.CharField(max_length=16, choices=LABEL_CHOICES)
    source = models.CharField(max_length=16, default=SOURCE_HUMAN)
    labeled_by = models.CharField(max_length=128, null=True, blank=True)
    # Cola de revisión de la que salió el par (gray | winners | random | csv ...): solo
    # las etiquetas de la cola `random` dan tasas sin sesgo de selección.
    origin = models.CharField(max_length=64, null=True, blank=True, db_index=True)
    notes = models.TextField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "pair_labels"
        constraints = [
            models.UniqueConstraint(
                fields=["pid_a", "pid_b", "source", "labeled_by"], name="pair_labels_uniq"
            ),
        ]

    def save(self, *args, **kwargs):
        if self.pid_a > self.pid_b:
            self.pid_a, self.pid_b = self.pid_b, self.pid_a
        super().save(*args, **kwargs)
