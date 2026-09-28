from django.db import models
from saturation_engine.models.base import VectorField, EMBED_DIM
from saturation_engine.models.warehouse import Supplier, Warehouse
from .category import Category


class Product(models.Model):
    # Clave compuesta: (product_id, supplier_id)
    # Permite que múltiples proveedores vendan el mismo producto
    product_id = models.BigIntegerField(primary_key=True)  # RESTORED PK to avoid migration hell

    supplier = models.ForeignKey(
        Supplier, 
        on_delete=models.CASCADE, 
        db_column='supplier_id',
        null=True,  # Restore to avoid interactive prompt
        blank=True
    )

    sku = models.CharField(max_length=100, null=True, blank=True)

    title = models.TextField()
    description = models.TextField(null=True, blank=True)
    sale_price = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    suggested_price = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    profit_margin = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    product_type = models.CharField(max_length=50, null=True, blank=True)
    url_image_s3 = models.TextField(null=True, blank=True)
    
    # Taxonomia Jerarquica (V7 - Agent 1 Output)
    taxonomy_concept = models.CharField(max_length=255, null=True, blank=True)  # "Silla Gamer"
    taxonomy_industry = models.CharField(max_length=255, null=True, blank=True)  # "Muebles"
    taxonomy_level = models.CharField(max_length=50, null=True, blank=True)  # "CONCEPT", "PRODUCT"
    
    # Metadata de Rastreo (V2)
    source_platform = models.CharField(max_length=50, default='marketplace', null=True, blank=True)
    last_seen_at = models.DateTimeField(null=True, blank=True)
    raw_data = models.JSONField(default=dict, null=True, blank=True)

    # ──────────────────────────────────────────────────────────────────────
    # Enriched fields desde marketplace detail endpoint
    # (populated by the ingestion detail-enrichment pass)
    # Written by the loader after enrichment.
    # ──────────────────────────────────────────────────────────────────────
    # Dimensiones físicas — no se pueden disfrazar, señal fuerte para clustering.
    weight = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    length = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    width = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    height = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)

    # Identificadores adicionales.
    bar_code = models.CharField(max_length=100, null=True, blank=True)
    external_code = models.CharField(max_length=255, null=True, blank=True)

    # Descripciones alternas.
    app_description = models.TextField(null=True, blank=True)

    # Datos estructurados (mantener en JSONB para flexibilidad).
    variations = models.JSONField(null=True, blank=True, default=list)
    attributes = models.JSONField(null=True, blank=True, default=list)
    shared_warehouses = models.JSONField(null=True, blank=True, default=list)
    combo_combinations = models.JSONField(null=True, blank=True, default=list)

    # Cuándo se enriqueció (para evitar re-enrichment frecuente).
    enriched_at = models.DateTimeField(null=True, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    is_active = models.BooleanField(default=True)

    # ──────────────────────────────────────────────────────────────────────
    # Data hygiene (filled by `manage.py normalize_products`, see docs/hygiene.md).
    # Raw columns above are never modified; these are derived, re-computable.
    # ──────────────────────────────────────────────────────────────────────
    # normalize_title(): NFKC, lowercase, no supplier prefixes / SKU codes / emojis.
    title_clean = models.TextField(null=True, blank=True)
    # title_core(): title_clean without quantity/size/colour tokens, accent-folded.
    # Product-identity key to compare / embed.
    title_core = models.TextField(null=True, blank=True, db_index=True)
    # strip_html(description): plain text to embed instead of raw HTML.
    description_clean = models.TextField(null=True, blank=True)
    # extract_title_signals(): {quantity, is_combo, size_tokens, color_tokens, variant_tokens}
    title_signals = models.JSONField(null=True, blank=True)
    # classify_listing(): PRODUCT | SHIPPING_FEE | SERVICE_OR_ADJUSTMENT | TEST_OR_PLACEHOLDER | DIGITAL
    # db_default keeps a DEFAULT in PostgreSQL: the loader (SQLAlchemy insert) and
    # scripts/import_droptools_dataset.sh (psql copy) insert rows without this column.
    listing_kind = models.CharField(
        max_length=32, default='PRODUCT', db_default='PRODUCT', db_index=True
    )
    listing_kind_reason = models.CharField(max_length=255, null=True, blank=True)
    # normalize_physical(): placeholders (1.00 kg, 0/1/10 cubes…) -> NULL, grams -> kg.
    weight_kg_norm = models.DecimalField(max_digits=10, decimal_places=3, null=True, blank=True)
    volume_cm3_norm = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True)
    # Version of the rules that produced the fields above (NULL = never processed).
    hygiene_version = models.CharField(max_length=16, null=True, blank=True)

    # ──────────────────────────────────────────────────────────────────────
    # Dropi category, cleaned (filled by `manage.py compute_product_categories`,
    # see docs/ui-v2.md and saturation_engine/services/product_categories.py).
    # Derived from raw_data['categories'] (Dropi's own tags), never taxonomy_concept
    # (never computed, D-472 (b), H-515). Re-computable, not a change of the source listing.
    # ──────────────────────────────────────────────────────────────────────
    category_primary = models.CharField(max_length=100, null=True, blank=True)
    # Version of the rules that produced category_primary (NULL = never processed).
    category_version = models.CharField(max_length=16, null=True, blank=True)

    class Meta:
        db_table = 'products'
        # Clave compuesta: Un proveedor puede vender un producto solo UNA vez
        # Diferentes proveedores pueden vender el MISMO producto (competencia)
        unique_together = ('product_id', 'supplier')
        indexes = [
            models.Index(fields=['-profit_margin', '-created_at']),
            models.Index(fields=['product_id']),  # Para búsquedas por producto
            models.Index(fields=['supplier']),     # Para búsquedas por proveedor
        ]

    def __str__(self):
        supplier_name = self.supplier.store_name if self.supplier else 'N/A'
        return f"{self.title[:50]} (Proveedor: {supplier_name})"


class ProductCategory(models.Model):
    product = models.ForeignKey(Product, on_delete=models.CASCADE, db_column='product_id')
    category = models.ForeignKey(Category, on_delete=models.CASCADE, db_column='category_id')

    class Meta:
        db_table = 'product_categories'
        unique_together = ('product', 'category')


class ProductStockLog(models.Model):
    id = models.AutoField(primary_key=True)
    product = models.ForeignKey(Product, on_delete=models.CASCADE, db_column='product_id')
    warehouse = models.ForeignKey(Warehouse, on_delete=models.CASCADE, db_column='warehouse_id')
    stock_qty = models.IntegerField()
    snapshot_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'product_stock_log'


class ProductImage(models.Model):
    """Imágenes individuales del gallery de un producto.

    Mantener una fila por imagen permite:
      - Que el vectorizer genere embedding por imagen (no solo el thumbnail)
      - Que el clusterizer compare max_similarity(any_img_A, any_img_B)
        entre 2 productos, en lugar de solo la imagen principal
      - Que el frontend pueda mostrar el carrusel completo del producto

    El campo `position` mantiene el orden del gallery original. `is_main`
    marca la imagen principal (la del listing).
    """
    id = models.BigAutoField(primary_key=True)
    product = models.ForeignKey(
        'Product',
        on_delete=models.CASCADE,
        db_column='product_id',
        related_name='images',
    )
    url = models.TextField()
    position = models.IntegerField(default=0)
    is_main = models.BooleanField(default=False)
    external_id = models.BigIntegerField(null=True, blank=True)  # id de marketplace para la imagen
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'product_images'
        unique_together = ('product', 'position')
        indexes = [
            models.Index(fields=['product', '-is_main']),
        ]

    def __str__(self):
        return f"Image {self.id} of product {self.product_id} (pos={self.position}, main={self.is_main})"


class ProductEmbedding(models.Model):
    """Embedding visual del producto a nivel CENTROIDE.

    El vector es el promedio L2-normalizado de los embeddings de las imágenes
    del producto (image_embeddings). Una sola fila por producto = consultas
    KNN rápidas tipo "dame los 50 productos más parecidos a este".

    Para clustering preciso usar `image_embeddings` (vector por imagen).
    """
    product = models.OneToOneField(
        Product,
        on_delete=models.CASCADE,
        db_column='product_id',
        primary_key=True,
    )

    # Vector Visual centroide (promedio L2-normalizado de las imágenes del producto)
    embedding_visual = VectorField(dimensions=EMBED_DIM, null=True, blank=True)

    processed_at = models.DateTimeField(null=True, blank=True)
    model_version = models.CharField(max_length=50, default='siglip-so400m-v1', null=True, blank=True)
    # Cuántas imágenes del producto se usaron para calcular el centroide
    images_used = models.IntegerField(default=0)

    class Meta:
        db_table = 'product_embeddings'


class ImageEmbedding(models.Model):
    """Embedding visual a nivel IMAGEN individual.

    Una fila por imagen del gallery (selectionada por image_selector).
    Permite que el clusterizer haga `max_similarity(any_img_A, any_img_B)`
    entre dos productos, captando duplicados disfrazados desde ángulos
    distintos.
    """
    image = models.OneToOneField(
        'ProductImage',
        on_delete=models.CASCADE,
        db_column='image_id',
        primary_key=True,
    )
    # FK redundante a product_id para queries del clusterizer sin JOIN extra.
    product = models.ForeignKey(
        Product,
        on_delete=models.CASCADE,
        db_column='product_id',
        related_name='image_embeddings',
    )
    embedding_visual = VectorField(dimensions=EMBED_DIM, null=True, blank=True)
    processed_at = models.DateTimeField(null=True, blank=True)
    model_version = models.CharField(max_length=50, default='siglip-so400m-v1')
    # H-566 / D-550: la foto vectorizada. ``source_url`` = ``product_images.url`` leída al vectorizar (NULL: anterior
    # a la migración 0029). ``stale_since`` = la fila cambió de foto después (lo marcan el loader, el vectorizador o
    # ``mark_stale_embeddings``); el vectorizador vuelve a vectorizarla y limpia la marca. Nunca se borra el embedding.
    source_url = models.TextField(null=True, blank=True)
    stale_since = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = 'image_embeddings'
        indexes = [
            models.Index(fields=['product'], name='img_emb_product_idx'),
            models.Index(fields=['model_version'], name='img_emb_model_version_idx'),
            # Cola del vectorizador: pocas filas marcadas entre cientos de miles.
            models.Index(fields=['product'], name='img_emb_stale_idx',
                         condition=models.Q(stale_since__isnull=False)),
        ]


TEXT_EMBED_DIM = 384  # paraphrase-multilingual-MiniLM-L12-v2


class ProductTextEmbedding(models.Model):
    """Embedding de texto del producto (título + descripción).

    Vector MiniLM-L12-multilingual de 384 dimensiones, codificando el texto
    concatenado de título y descripción del producto. Tabla separada de
    ProductEmbedding (visual 1152-d) para:
      - No requerir migración destructiva si se cambia el modelo de texto.
      - Mantener independencia entre el pipeline visual y el pipeline textual.
      - Permitir que el blocking de Fase 5 haga KNN por texto sin tocar
        la tabla product_embeddings (visual).

    Una sola fila por producto (OneToOneField PK). Relación 1-a-1 con Product.
    """
    product = models.OneToOneField(
        Product,
        on_delete=models.CASCADE,
        db_column='product_id',
        primary_key=True,
        related_name='text_embedding',
    )
    # Vector de texto (MiniLM-L12-multilingual, 384-d, L2-normalizado)
    embedding_text = VectorField(dimensions=TEXT_EMBED_DIM)
    # Texto que se encodificó (auditoría: title + description concatenados)
    text_source = models.TextField(blank=True, default='')
    processed_at = models.DateTimeField(null=True, blank=True)
    model_version = models.CharField(
        max_length=50,
        default='minilm-l12-multilingual-v1',
    )

    class Meta:
        db_table = 'product_text_embeddings'
        indexes = [
            # Índice btree sobre processed_at para queries de backfill incremental
            # (WHERE processed_at IS NULL o processed_at < threshold).
            models.Index(fields=['processed_at'], name='pte_processed_at_idx'),
            # Índice btree sobre model_version para migración entre versiones de modelo.
            models.Index(fields=['model_version'], name='pte_model_version_idx'),
        ]

    def __str__(self):
        return f"TextEmbedding product_id={self.product_id} model={self.model_version}"
