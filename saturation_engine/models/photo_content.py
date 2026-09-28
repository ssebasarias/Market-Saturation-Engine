from django.db import models
from django.utils import timezone


class PhotoContent(models.Model):
    """¿La foto muestra el producto? Clasificación de una imagen del gallery por un detector sin descarga (H-537).

    El detector (``services/photo_content.py``, archivo ``services/photo_detectors/<versión>.json``) lee el
    embedding visual SigLIP ya guardado en ``image_embeddings`` y lo compara con los embeddings de texto de SigLIP de
    frases como «a company logo», «the words PRODUCTO PRIVADO» o «a photo of a physical product»: una regresión
    logística sobre esas similitudes, que se reduce a un solo vector ``v`` (``score = v · embedding + b``).

    Una fila por (imagen, versión del detector). ``score ≥ umbral`` = la foto no muestra el producto (logo, letrero
    «PRIVADO», captura de pantalla, solo texto, imagen vacía o de relleno); ``is_product_photo`` guarda la decisión
    con el umbral de la versión. ``embedding_processed_at`` es el ``processed_at`` del embedding clasificado: si el
    vectorizador lo rehace, ``mark_photo_content`` vuelve a clasificar la imagen (idempotente).
    """

    image = models.ForeignKey(
        "ProductImage",
        on_delete=models.CASCADE,
        db_column="image_id",
        related_name="photo_contents",
        db_index=False,  # the unique (image, detector_version) index covers it
    )
    # FK redundante (como image_embeddings / image_hashes) para agrupar por producto sin JOIN.
    product = models.ForeignKey(
        "Product",
        on_delete=models.CASCADE,
        db_column="product_id",
        related_name="photo_contents",
        db_index=False,  # the (product, detector_version) index covers it
    )
    detector_version = models.CharField(max_length=40)
    score = models.FloatField()
    is_product_photo = models.BooleanField()
    embedding_model_version = models.CharField(max_length=50)
    embedding_processed_at = models.DateTimeField(null=True, blank=True)
    classified_at = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = "photo_content"
        constraints = [
            models.UniqueConstraint(fields=["image", "detector_version"], name="photo_content_image_version_uniq"),
        ]
        indexes = [
            models.Index(fields=["product", "detector_version"], name="photo_content_product_idx"),
        ]

    def __str__(self):
        kind = "foto del producto" if self.is_product_photo else "no es foto del producto"
        return f"PhotoContent image={self.image_id} {self.detector_version}: {kind} ({self.score:.2f})"
