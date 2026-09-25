from django.db import models
from django.utils import timezone


class ImageHash(models.Model):
    """Hashes perceptuales (pHash / dHash / aHash 8x8) de una imagen del gallery.

    Una fila por ``product_images.id``. Señal barata y de alta precisión para
    "la misma foto re-subida por otro proveedor" (research 01 §5, plan v2
    fase 0c). Los bytes descargados no se guardan: solo los hashes.

    * ``phash``/``dhash``/``ahash``: 16 caracteres hex (64 bits).
    * ``phash_int``: los mismos 64 bits del pHash como ``bigint`` con signo,
      para calcular distancias Hamming en SQL:
      ``bit_count((a.phash_int # b.phash_int)::bit(64))``.
    * Las filas con ``status != OK`` registran el error (``error``) para poder
      reintentar con ``compute_image_hashes --retry-errors``.
    """

    class Status(models.TextChoices):
        OK = "OK", "OK"
        DOWNLOAD_ERROR = "DOWNLOAD_ERROR", "Error de descarga"
        DECODE_ERROR = "DECODE_ERROR", "Error de decodificación"

    image = models.OneToOneField(
        "ProductImage",
        on_delete=models.CASCADE,
        db_column="image_id",
        primary_key=True,
        related_name="hash",
    )
    # FK redundante (como image_embeddings) para agrupar por producto sin JOIN.
    product = models.ForeignKey(
        "Product",
        on_delete=models.CASCADE,
        db_column="product_id",
        related_name="image_hashes",
    )
    phash = models.CharField(max_length=16, null=True, blank=True, db_index=True)
    dhash = models.CharField(max_length=16, null=True, blank=True, db_index=True)
    ahash = models.CharField(max_length=16, null=True, blank=True)
    phash_int = models.BigIntegerField(null=True, blank=True)
    width = models.PositiveIntegerField(null=True, blank=True)
    height = models.PositiveIntegerField(null=True, blank=True)
    bytes = models.PositiveIntegerField(null=True, blank=True)
    status = models.CharField(
        max_length=20, choices=Status.choices, default=Status.OK, db_index=True
    )
    error = models.CharField(max_length=200, blank=True, default="")
    computed_at = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = "image_hashes"

    def __str__(self):
        return f"ImageHash image={self.image_id} phash={self.phash} ({self.status})"
