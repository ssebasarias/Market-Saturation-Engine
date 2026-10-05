"""Explicit-field serializers for the v2 API.

The views assemble plain dicts (model rows + bulk SQL lookups); these
serializers fix the public contract field by field so the React UI and the
tests depend on names, not on whatever a query happened to return.
"""

from __future__ import annotations

import re

from rest_framework import serializers

from saturation_engine.models import PairLabel, Product, WinnerV2


# ── products / members ────────────────────────────────────────────────────────
class ProductBriefSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    title = serializers.CharField(allow_blank=True)
    title_core = serializers.CharField(allow_null=True, allow_blank=True)
    price = serializers.FloatField(allow_null=True)
    suggested_price = serializers.FloatField(allow_null=True)
    supplier_id = serializers.IntegerField(allow_null=True)
    # supplier identity of the account (supplier_groups.group_id; = supplier_id without a row), D-221
    group_id = serializers.IntegerField(allow_null=True, required=False)
    supplier = serializers.CharField(allow_blank=True)
    image = serializers.CharField(allow_null=True)
    gallery = serializers.ListField(child=serializers.CharField())
    listing_kind = serializers.CharField(allow_null=True)
    is_active = serializers.BooleanField()


class MemberSerializer(ProductBriefSerializer):
    join_method = serializers.CharField()
    join_confidence = serializers.FloatField(allow_null=True)
    level = serializers.CharField()


# ── winners / clusters ────────────────────────────────────────────────────────
class ExplorerSerializer(serializers.Serializer):
    """Saturation explorer ``sat-v1`` of a winner (D-420): see ``builders.winner_explorer``."""

    version = serializers.CharField()
    p_le = serializers.DictField(child=serializers.FloatField(allow_null=True))  # {"1": P(S≤1), … "4": P(S≤4)}
    s_ci90 = serializers.ListField(child=serializers.IntegerField(), allow_null=True)  # [lo, hi] of S, 90 %
    p_source = serializers.CharField(allow_null=True)  # posterior / breakdown / reloaded / upper_bound
    view_m = serializers.IntegerField(allow_null=True)  # smallest m whose view contains it
    not_eligible = serializers.DictField(child=serializers.CharField())
    gate_passed = serializers.BooleanField(allow_null=True)
    gate_failed = serializers.ListField(child=serializers.CharField())
    sale_price = serializers.FloatField(allow_null=True)
    suggested_price = serializers.FloatField(allow_null=True)
    margin_abs = serializers.FloatField(allow_null=True)
    margin_rel = serializers.FloatField(allow_null=True)
    margin_bounded = serializers.FloatField(allow_null=True)
    markup = serializers.FloatField(allow_null=True)
    markup_warning = serializers.BooleanField(allow_null=True)  # D-395: suggested > 5 × supplier price
    # D-472 (a), ranking-v4: price position among same-type products from other suppliers (the value basis)
    value_basis = serializers.CharField(allow_null=True, required=False)  # price_position / margin
    n_peers = serializers.IntegerField(allow_null=True, required=False)
    peer_cost_median = serializers.FloatField(allow_null=True, required=False)
    price_position = serializers.FloatField(allow_null=True, required=False)  # 0 = cheapest, 1 = dearest
    price_ratio = serializers.FloatField(allow_null=True, required=False)  # cost / peer_cost_median
    stock = serializers.FloatField(allow_null=True)
    established = serializers.IntegerField(allow_null=True)
    signals = serializers.DictField(child=serializers.BooleanField(), allow_null=True)
    value_score = serializers.FloatField(allow_null=True)
    score_m = serializers.FloatField(allow_null=True)
    demand_users = serializers.IntegerField(allow_null=True)
    demand_units = serializers.FloatField(allow_null=True)
    image = serializers.CharField(allow_null=True)


class TypeExampleSerializer(serializers.Serializer):
    product_id = serializers.IntegerField()
    title = serializers.CharField(allow_null=True, allow_blank=True)
    sim = serializers.FloatField(allow_null=True)


class TypeGroupSerializer(serializers.Serializer):
    """Type group of a winner (D-473): see ``builders._type_group``."""

    id = serializers.IntegerField()
    noun = serializers.CharField(allow_null=True)
    label = serializers.CharField(allow_null=True, allow_blank=True)  # title of the group's most central cluster
    medoid_cluster_id = serializers.IntegerField(allow_null=True)
    models = serializers.IntegerField()  # PRODUCT clusters of the group in the build
    identities = serializers.IntegerField()
    mpi = serializers.FloatField(allow_null=True)  # models per supplier identity
    kind = serializers.CharField(allow_null=True)  # catalog / hero
    in_list = serializers.IntegerField(allow_null=True)  # rows of the group in the list (?group_catalog=1)


class TypeCompetitionSerializer(serializers.Serializer):
    """Competencia del tipo ``tipo-v1`` of a winner (D-505): see ``builders.winner_type``."""

    version = serializers.CharField()
    suppliers = serializers.IntegerField()  # identities selling the same type (own included)
    listings = serializers.IntegerField()
    level = serializers.CharField(allow_null=True)  # low / mid / high
    noun = serializers.CharField(allow_null=True)  # head noun of the type ("reloj")
    noun_suppliers = serializers.IntegerField(allow_null=True)  # identities of the whole noun
    own_identities = serializers.IntegerField(allow_null=True)
    nearest_other_sim = serializers.FloatField(allow_null=True)
    examples = TypeExampleSerializer(many=True)
    kind = serializers.CharField(allow_null=True, required=False)  # catalog / hero (D-473)
    group = TypeGroupSerializer(allow_null=True, required=False)


class ConceptExampleSerializer(serializers.Serializer):
    product_id = serializers.IntegerField()
    identity = serializers.IntegerField(allow_null=True, required=False)
    cluster_id = serializers.IntegerField(allow_null=True, required=False)
    title = serializers.CharField(allow_null=True, allow_blank=True, required=False)


class ConceptCompetitionSerializer(serializers.Serializer):
    """Competencia por concepto ``concepto-v1`` of a winner (D-535): see ``builders.winner_concept``."""

    version = serializers.CharField()
    suppliers = serializers.IntegerField()  # identities selling the concept (own included)
    listings = serializers.IntegerField()
    level = serializers.CharField(allow_null=True)  # low / mid / high / saturated; None = undetermined
    queries = serializers.ListField(child=serializers.CharField())  # what a dropshipper would type in Dropi
    kind = serializers.CharField(allow_null=True)  # noun+hook / noun / named / name / none
    method = serializers.CharField(allow_null=True)  # rules / llm
    noun = serializers.CharField(allow_null=True)
    hook = serializers.CharField(allow_null=True)
    clusters = serializers.IntegerField(allow_null=True)  # clusters of the build selling it
    own_suppliers = serializers.IntegerField(allow_null=True)
    examples = ConceptExampleSerializer(many=True)
    # «concepto concurrido, uso distinto» (agente-marca, D-562): the listings counted do not carry the product's use
    # («cólicos»); the concept then neither buries the card nor moves its level
    use_words = serializers.ListField(child=serializers.CharField(), required=False)
    use_suppliers = serializers.IntegerField(allow_null=True, required=False)
    use_mismatch = serializers.BooleanField(required=False)


class BrandExampleSerializer(serializers.Serializer):
    product_id = serializers.IntegerField()
    identity = serializers.IntegerField(allow_null=True, required=False)
    cos = serializers.FloatField(allow_null=True, required=False)
    title = serializers.CharField(allow_null=True, allow_blank=True, required=False)


class BrandCompetitionSerializer(serializers.Serializer):
    """Competencia por marca o nombre propio ``marca-v1`` of a winner (D-524, D-560…D-564): see
    ``builders.winner_brand``."""

    version = serializers.CharField()
    phrase = serializers.CharField(allow_null=True)  # the name in the title («truly»); None = no distinctive name
    suppliers = serializers.IntegerField(allow_null=True)  # identities selling the product with that name (own incl.)
    listings = serializers.IntegerField(allow_null=True)
    lexical_suppliers = serializers.IntegerField(allow_null=True)  # every listing with the name, any product
    use_words = serializers.ListField(child=serializers.CharField())
    protected = serializers.BooleanField()  # a guard (use or product type) kept it below the «media» floor
    raises_level = serializers.BooleanField()  # the name moved the card up from its sat-v1 level
    level_without = serializers.CharField(allow_null=True)  # sat-v1 level without the brand
    clusters = serializers.IntegerField(allow_null=True)  # clusters of the build the counted listings fall in
    examples = BrandExampleSerializer(many=True)


class TrendRisingSerializer(serializers.Serializer):
    query = serializers.CharField()
    formatted = serializers.CharField(allow_null=True, required=False)  # «+250 %» o «Aumento puntual» (Breakout)
    need = serializers.CharField(allow_null=True, required=False)  # necesidad / producto_marca / precio / compra
    need_sub = serializers.CharField(allow_null=True, required=False)  # problema / uso / pregunta


class TrendsSerializer(serializers.Serializer):
    """Google Trends ``tr-v1`` of a winner (agente-tendencias, D-620…D-624): see ``services/trends/service.trend_block``.
    Informative only: it does not change the order or the level (D-623)."""

    version = serializers.CharField()
    geo = serializers.CharField()
    query = serializers.CharField()  # the search sent to Trends
    query_role = serializers.CharField(allow_null=True)  # concepto (concept search) / titulo (clean title)
    status = serializers.CharField()  # ok / sin_datos (too niche) / fallido
    anchor = serializers.CharField(allow_null=True)
    interest = serializers.FloatField(allow_null=True)  # 100 × Σ query / Σ anchor, 12 months (comparable)
    interest_resolution = serializers.IntegerField(allow_null=True)  # weekly max of the query next to the anchor
    level_own = serializers.FloatField(allow_null=True)  # mean on its own 0–100 scale (shape, not volume)
    slope_3m = serializers.FloatField(allow_null=True)  # last 13 weeks / last 52 − 1
    yoy = serializers.FloatField(allow_null=True)  # last 52 weeks / previous 52 − 1
    recent_yoy = serializers.FloatField(allow_null=True)  # last 13 weeks / same weeks a year earlier − 1
    sparse = serializers.BooleanField(allow_null=True)
    peak_months_12m = serializers.ListField(child=serializers.IntegerField())
    season_peak_months = serializers.ListField(child=serializers.IntegerField())
    seasonal = serializers.BooleanField()
    season_strength = serializers.FloatField(allow_null=True)
    rising = TrendRisingSerializer(many=True)
    needs = serializers.DictField()
    fetched_at = serializers.DateTimeField(allow_null=True)


class MetaProbeSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    active_ads = serializers.IntegerField(allow_null=True)  # cabecera «~N resultados» (aprox.; cuenta creativos)
    advertisers = serializers.IntegerField(allow_null=True)  # páginas anunciantes distintas
    oldest_ad_date = serializers.CharField(allow_null=True)
    age_days = serializers.IntegerField(allow_null=True)
    uses_video = serializers.BooleanField(allow_null=True)
    notes = serializers.CharField(allow_blank=True)
    probed_by = serializers.CharField(allow_blank=True)
    probed_at = serializers.DateTimeField()
    pauta = serializers.CharField(allow_null=True)  # ninguna / baja / media / alta por anunciantes (a calibrar)
    cluster_id = serializers.IntegerField(allow_null=True)
    build_version = serializers.CharField(allow_null=True)


class MetaSerializer(serializers.Serializer):
    """Sonda de pauta en Meta ``meta-v0`` of a winner (agente-meta-2, D-670…D-674, propuestas): the search and the
    Ad Library URL (CO, active, exact phrase) the browser opens, plus the latest probe a person wrote down.
    Informative only: it does not change the order or the filters."""

    version = serializers.CharField()
    query = serializers.CharField()
    query_role = serializers.CharField(allow_null=True)  # concepto / titulo
    country = serializers.CharField()
    url = serializers.CharField(allow_null=True)
    consulted = serializers.BooleanField()
    n_probes = serializers.IntegerField()
    probe = MetaProbeSerializer(allow_null=True)


class WinnerMiniSerializer(serializers.Serializer):
    winner_id = serializers.IntegerField()
    verification_status = serializers.CharField()
    verification_basis = serializers.CharField(allow_null=True)  # judge / scorer / claude / mixed / none (D-321)
    n_pairs_claude = serializers.IntegerField(allow_null=True, required=False)  # pairs a CLAUDE label decided
    winner_score = serializers.FloatField()
    p_low_saturation = serializers.FloatField(allow_null=True)
    s_upper90 = serializers.FloatField(allow_null=True)
    rank = serializers.IntegerField(allow_null=True)
    is_candidate = serializers.BooleanField()
    # ranking-v2 (D-230; NULL = the build was not ranked with ranking-v2)
    is_deliverable = serializers.BooleanField(allow_null=True, required=False)
    rank_v2 = serializers.IntegerField(allow_null=True, required=False)


class WinnerDetailSerializer(WinnerMiniSerializer):
    n_suppliers = serializers.IntegerField()
    n_accounts = serializers.IntegerField(allow_null=True, required=False)
    margin_est = serializers.FloatField(allow_null=True)
    breakdown = serializers.DictField()
    # ranking-v2: {version, is_deliverable, winner_score_v2, rank_v2, breakdown (gate + order)}; None if not ranked
    ranking = serializers.DictField(allow_null=True, required=False)
    explorer = ExplorerSerializer(allow_null=True, required=False)
    type_competition = TypeCompetitionSerializer(allow_null=True, required=False)  # tipo-v1 (D-505)
    concept_competition = ConceptCompetitionSerializer(allow_null=True, required=False)  # concepto-v1 (D-535)
    brand_competition = BrandCompetitionSerializer(allow_null=True, required=False)  # marca-v1 (D-560)
    verification_log = serializers.ListField(child=serializers.JSONField())
    build_version = serializers.CharField()
    # vigencia del censo vig-v1 (H-544): vista / sin_ver_censo; None = build no medido (mark_vigencia)
    vigencia = serializers.CharField(allow_null=True, required=False)
    last_seen_max = serializers.DateTimeField(allow_null=True, required=False)
    # vendibilidad vend-v1 (agente-senales, propuesta): {version, score, stock, private, price, category, breakdown};
    # None = build no medido (score_sellability). Solo informativa: no cambia el orden ni los filtros.
    sellability = serializers.DictField(allow_null=True, required=False)
    # orden «éxito» exito-v0 (agente-exito, propuesta): {version, score, por_que, breakdown}; None = no medido
    exito = serializers.DictField(allow_null=True, required=False)
    # INVIMA invima-v0 (agente-invima, propuesta): {version, nivel, declarado, verificado, numero, titular, vence, por_que}
    invima = serializers.DictField(allow_null=True, required=False)
    trends = TrendsSerializer(allow_null=True, required=False)  # Google Trends tr-v1 (D-620…D-624)
    meta = MetaSerializer(allow_null=True, required=False)  # sonda de pauta en Meta meta-v0 (D-670…D-674)
    # competidores reales comp-v0 (agente-competencia, propuesta): ver services/competition/service.market_block
    market = serializers.DictField(allow_null=True, required=False)


class ClusterSummarySerializer(serializers.Serializer):
    cluster_id = serializers.IntegerField()
    level = serializers.CharField()
    canonical_title = serializers.CharField(allow_null=True, allow_blank=True)
    image = serializers.CharField(allow_null=True)
    n_listings = serializers.IntegerField()
    n_suppliers = serializers.IntegerField()
    n_suppliers_verified = serializers.IntegerField(allow_null=True)
    # D-221: accounts behind n_suppliers and the supplier_groups version n_suppliers was counted with (None = accounts)
    n_accounts = serializers.IntegerField(allow_null=True)
    supplier_identity_version = serializers.CharField(allow_null=True)
    competition_tier = serializers.CharField(allow_null=True)
    price_min = serializers.FloatField(allow_null=True)
    price_median = serializers.FloatField(allow_null=True)
    price_max = serializers.FloatField(allow_null=True)
    dominio_uso = serializers.CharField(allow_null=True)
    # Categoría de Dropi limpia del clúster (D-472 (b)): moda de category_primary entre sus listados
    # vendibles. Distinta de dominio_uso (taxonomía LLM de concept-v2, baja cobertura, H-515).
    category_primary = serializers.CharField(allow_null=True)
    concept_key = serializers.CharField(allow_null=True)
    concept_name = serializers.CharField(allow_null=True)
    supplier_names = serializers.ListField(child=serializers.CharField())
    build_version = serializers.CharField()
    winner = WinnerMiniSerializer(allow_null=True)


class WinnerCardSerializer(serializers.Serializer):
    # D-530 (propuesta, agente-lista): nivel de saturación de la vista "todos" (builders.saturation_level);
    # se calcula siempre, no solo con scope=todos.
    nivel = serializers.CharField()
    nivel_label = serializers.CharField()
    winner_id = serializers.IntegerField()
    cluster_id = serializers.IntegerField()
    canonical_title = serializers.CharField(allow_null=True, allow_blank=True)
    image = serializers.CharField(allow_null=True)
    n_suppliers = serializers.IntegerField()
    n_suppliers_verified = serializers.IntegerField(allow_null=True)
    # D-221: accounts behind n_suppliers (identities when supplier_identity_version is set)
    n_accounts = serializers.IntegerField(allow_null=True)
    supplier_identity_version = serializers.CharField(allow_null=True)
    competition_tier = serializers.CharField(allow_null=True)
    p_low_saturation = serializers.FloatField(allow_null=True)
    s_upper90 = serializers.FloatField(allow_null=True)
    verification_status = serializers.CharField()
    verification_basis = serializers.CharField(allow_null=True)  # judge / scorer / claude / mixed / none (D-321)
    n_pairs_claude = serializers.IntegerField(allow_null=True, required=False)  # pairs a CLAUDE label decided
    price_min = serializers.FloatField(allow_null=True)
    price_median = serializers.FloatField(allow_null=True)
    price_max = serializers.FloatField(allow_null=True)
    margin_est = serializers.FloatField(allow_null=True)
    winner_score = serializers.FloatField()
    rank = serializers.IntegerField(allow_null=True)
    is_candidate = serializers.BooleanField()
    # ranking-v2 (D-230): value gate and order; all NULL when the build was not ranked with ranking-v2
    is_deliverable = serializers.BooleanField(allow_null=True)
    winner_score_v2 = serializers.FloatField(allow_null=True)
    rank_v2 = serializers.IntegerField(allow_null=True)
    ranking_version = serializers.CharField(allow_null=True)
    gate_failed = serializers.ListField(child=serializers.CharField())  # rules of the value gate that excluded it
    dominio_uso = serializers.CharField(allow_null=True)
    # Categoría de Dropi limpia del clúster (D-472 (b)); ver ClusterSummarySerializer.category_primary.
    category_primary = serializers.CharField(allow_null=True)
    concept_key = serializers.CharField(allow_null=True)
    concept_name = serializers.CharField(allow_null=True)
    n_listings = serializers.IntegerField()
    supplier_names = serializers.ListField(child=serializers.CharField())
    family_id = serializers.IntegerField(allow_null=True)
    family_title = serializers.CharField(allow_null=True, allow_blank=True)
    build_version = serializers.CharField()
    # saturation explorer sat-v1 (D-420); None when the build was not scored with it
    explorer = ExplorerSerializer(allow_null=True, required=False)
    # competencia del tipo tipo-v1 (D-505); None when the build was not measured
    type_competition = TypeCompetitionSerializer(allow_null=True, required=False)
    # competencia por concepto concepto-v1 (D-535); None when the build was not measured
    concept_competition = ConceptCompetitionSerializer(allow_null=True, required=False)
    # competencia por marca marca-v1 (D-560); None when the build was not measured
    brand_competition = BrandCompetitionSerializer(allow_null=True, required=False)
    # D-395: «sugerido > 5 × el costo: verifique el precio de mercado» (None = no gate values for this row)
    markup_warning = serializers.BooleanField(allow_null=True, required=False)
    # precio anómalo precio-v1 (agente-insumos-2, propuesta): aviso informativo {version, rule, device, cost,
    # reference, ratio, n_peers, label}; None = sin aviso. No cambia el orden ni los filtros.
    price_anomaly = serializers.DictField(allow_null=True, required=False)
    # vigencia del censo vig-v1 (H-544, agente-vigencia): vista / sin_ver_censo; None = build no medido
    vigencia = serializers.CharField(allow_null=True, required=False)
    last_seen_max = serializers.DateTimeField(allow_null=True, required=False)
    # vendibilidad vend-v1 (agente-senales, propuesta); None = build no medido. No cambia el orden ni los filtros.
    sellability = serializers.DictField(allow_null=True, required=False)
    # orden «éxito» exito-v0 (agente-exito, propuesta): {version, score, por_que, breakdown}; None = no medido
    exito = serializers.DictField(allow_null=True, required=False)
    # INVIMA invima-v0 (agente-invima, propuesta): {version, nivel, declarado, verificado, numero, titular, vence, por_que}
    invima = serializers.DictField(allow_null=True, required=False)
    # Google Trends tr-v1 (agente-tendencias, D-620…D-624); None = no query of the winner was measured
    trends = TrendsSerializer(allow_null=True, required=False)
    meta = MetaSerializer(allow_null=True, required=False)  # sonda de pauta en Meta meta-v0 (D-670…D-674)
    # competidores reales comp-v0 (agente-competencia, propuesta): {version, n_competitors, n_shopify, n_similar,
    # no_competitors, price_min/median/max, competitors[≤5], pricing{suggested_price, margin_pct, label, …}}; None =
    # nunca buscado (fetch_competitors). Informativo: no cambia el orden ni los filtros.
    market = serializers.DictField(allow_null=True, required=False)


# ── evidence ──────────────────────────────────────────────────────────────────
class SignalsSerializer(serializers.Serializer):
    visual_cos = serializers.FloatField(allow_null=True)
    visual_max_img = serializers.FloatField(allow_null=True)
    title_cos_minilm = serializers.FloatField(allow_null=True)
    title_cos_bge = serializers.FloatField(allow_null=True)
    title_core_equal = serializers.BooleanField(allow_null=True)
    token_jaccard = serializers.FloatField(allow_null=True)
    price_ratio = serializers.FloatField(allow_null=True)
    phash_min_hamming = serializers.IntegerField(allow_null=True)
    same_supplier = serializers.BooleanField(allow_null=True)
    lanes = serializers.JSONField(allow_null=True)
    mutual_visual = serializers.BooleanField(allow_null=True)
    mutual_title = serializers.BooleanField(allow_null=True)


class PairSignalsSerializer(SignalsSerializer):
    pid_a = serializers.IntegerField()
    pid_b = serializers.IntegerField()


class JudgmentSerializer(serializers.Serializer):
    pid_a = serializers.IntegerField()
    pid_b = serializers.IntegerField()
    mode = serializers.CharField(allow_null=True)
    model = serializers.CharField(allow_null=True)
    same_product = serializers.BooleanField(allow_null=True)
    confidence = serializers.FloatField(allow_null=True)
    relation = serializers.CharField(allow_null=True)
    reasoning = serializers.CharField(allow_null=True, allow_blank=True)
    created_at = serializers.DateTimeField(allow_null=True)


class PairLabelSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    pid_a = serializers.IntegerField()
    pid_b = serializers.IntegerField()
    label = serializers.CharField()
    source = serializers.CharField()
    labeled_by = serializers.CharField(allow_null=True)
    origin = serializers.CharField(allow_null=True, required=False)
    notes = serializers.CharField(allow_null=True, allow_blank=True)
    created_at = serializers.DateTimeField()


class OutsideDecisionSerializer(serializers.Serializer):
    """What the cluster's build decided about the pair (``pair_decisions``)."""

    band = serializers.CharField()
    reason = serializers.CharField(allow_null=True, allow_blank=True)
    # calibrated P(same product) of the pair scorer the build used (NULL = not scored)
    p_same = serializers.FloatField(allow_null=True)
    scorer_version = serializers.CharField(allow_null=True, allow_blank=True)
    band_source = serializers.CharField(allow_null=True, allow_blank=True)


class OutsideCandidateSerializer(serializers.Serializer):
    member_id = serializers.IntegerField()
    product = ProductBriefSerializer()
    other_cluster_id = serializers.IntegerField(allow_null=True)
    other_cluster_title = serializers.CharField(allow_null=True, allow_blank=True)
    # strongest cosine (photo or title): a resemblance, not a probability (D-513)
    strength = serializers.FloatField()
    strength_kind = serializers.ChoiceField(choices=["visual", "title"], allow_null=True, required=False)
    visual_sim = serializers.FloatField(allow_null=True, required=False)
    title_sim = serializers.FloatField(allow_null=True, required=False)
    decision = OutsideDecisionSerializer(allow_null=True, required=False)
    signals = SignalsSerializer()


class EvidenceSerializer(serializers.Serializer):
    available = serializers.DictField(child=serializers.BooleanField())
    pair_signals = PairSignalsSerializer(many=True)
    judgments = JudgmentSerializer(many=True)
    labels = PairLabelSerializer(many=True)
    outside_candidates = OutsideCandidateSerializer(many=True)


class ClusterDetailSerializer(ClusterSummarySerializer):
    coherence_mean = serializers.FloatField(allow_null=True)
    coherence_min = serializers.FloatField(allow_null=True)
    representative_product_id = serializers.IntegerField(allow_null=True)
    parent = ClusterSummarySerializer(allow_null=True)
    children = ClusterSummarySerializer(many=True)
    n_children = serializers.IntegerField()
    members = MemberSerializer(many=True)
    n_members = serializers.IntegerField()
    winner_detail = WinnerDetailSerializer(allow_null=True)
    evidence = EvidenceSerializer()


class FamilySerializer(serializers.Serializer):
    cluster_id = serializers.IntegerField()
    canonical_title = serializers.CharField(allow_null=True, allow_blank=True)
    image = serializers.CharField(allow_null=True)
    dominio_uso = serializers.CharField(allow_null=True)
    concept_key = serializers.CharField(allow_null=True)
    concept_name = serializers.CharField(allow_null=True)
    n_listings = serializers.IntegerField()
    n_products = serializers.IntegerField()
    total_suppliers = serializers.IntegerField()  # identities when the build counted them (D-221)
    total_accounts = serializers.IntegerField(allow_null=True, required=False)
    winners_inside = serializers.IntegerField()
    candidates_inside = serializers.IntegerField()
    price_min = serializers.FloatField(allow_null=True)
    price_max = serializers.FloatField(allow_null=True)
    children = ClusterSummarySerializer(many=True)
    children_truncated = serializers.BooleanField()
    build_version = serializers.CharField()


# ── review ────────────────────────────────────────────────────────────────────
class ReviewContextSerializer(serializers.Serializer):
    cluster_a = serializers.IntegerField(allow_null=True)
    cluster_b = serializers.IntegerField(allow_null=True)
    same_cluster = serializers.BooleanField()
    winner_cluster_id = serializers.IntegerField(allow_null=True)
    winner_cluster_title = serializers.CharField(allow_null=True, allow_blank=True)
    winner_rank = serializers.IntegerField(allow_null=True, required=False)
    winner_is_candidate = serializers.BooleanField(allow_null=True, required=False)
    relation = serializers.CharField(allow_null=True)
    band = serializers.CharField(allow_null=True, required=False)
    judge_priority = serializers.CharField(allow_null=True, required=False)
    fused = serializers.FloatField(allow_null=True, required=False)


class ClaudeLabelSerializer(serializers.Serializer):
    """The CLAUDE label of a review pair (``pair_labels.source = 'CLAUDE'``), to show the agreement (D-192)."""

    label = serializers.CharField()
    notes = serializers.CharField(allow_null=True, allow_blank=True)
    labeled_by = serializers.CharField(allow_null=True)
    created_at = serializers.DateTimeField()


class ReviewPairSerializer(serializers.Serializer):
    key = serializers.CharField()
    pid_a = serializers.IntegerField()
    pid_b = serializers.IntegerField()
    origin = serializers.CharField()
    a = ProductBriefSerializer()
    b = ProductBriefSerializer()
    signals = SignalsSerializer(allow_null=True)
    judgments = JudgmentSerializer(many=True)
    claude_label = ClaudeLabelSerializer(allow_null=True, required=False)
    context = ReviewContextSerializer()


class PairLabelInputSerializer(serializers.Serializer):
    pid_a = serializers.IntegerField(min_value=1)
    pid_b = serializers.IntegerField(min_value=1)
    label = serializers.ChoiceField(choices=[c for c, _ in PairLabel.LABEL_CHOICES])
    notes = serializers.CharField(required=False, allow_blank=True, allow_null=True, max_length=4000)
    labeled_by = serializers.CharField(required=False, allow_blank=True, allow_null=True, max_length=128)
    # Queue the pair came from (e.g. "candidate_pairs:gray"): stored in PairLabel.origin
    # (migration 0011) and, for older readers, as a parseable "[origen=...]" prefix of `notes` (D-116).
    origin = serializers.RegexField(r"^[a-z0-9_:.-]{1,64}$", required=False, allow_blank=True, allow_null=True)

    def validate(self, attrs):
        a, b = attrs["pid_a"], attrs["pid_b"]
        if a == b:
            raise serializers.ValidationError({"pid_b": "pid_a y pid_b deben ser productos distintos."})
        found = set(Product.objects.filter(product_id__in=[a, b]).values_list("product_id", flat=True))
        missing = sorted({a, b} - found)
        if missing:
            raise serializers.ValidationError({"pid_a": f"Producto(s) inexistente(s): {missing}"})
        attrs["pid_a"], attrs["pid_b"] = min(a, b), max(a, b)
        attrs["labeled_by"] = (attrs.get("labeled_by") or "").strip() or DEFAULT_LABELED_BY
        notes = (attrs.get("notes") or "").strip()
        origin = (attrs.pop("origin", None) or "").strip()
        if origin:
            notes = f"{ORIGIN_PREFIX}{origin}] {notes}".strip()
        attrs["origin"] = origin or None
        attrs["notes"] = notes or None
        return attrs


#: ``labeled_by`` used when the client sends none. A non-NULL default keeps the
#: ``pair_labels_uniq`` constraint effective (PostgreSQL treats NULLs as distinct) — D-114.
DEFAULT_LABELED_BY = "dueño"

#: Prefix of `PairLabel.notes` that records the review queue (see PairLabelInputSerializer.origin).
ORIGIN_PREFIX = "[origen="
ORIGIN_RE = re.compile(r"^\[origen=([a-z0-9_:.-]+)\]")

WINNER_STATUSES = [c for c, _ in WinnerV2.STATUS_CHOICES]
