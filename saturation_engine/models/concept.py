"""Concept-v2 tables: one concept card per product + canonical concepts.

* ``ProductConcept`` (``product_concepts``): what a listing IS and what it is FOR,
  extracted by a local LLM (``source=LLM``) or copied from a representative with
  the same normalised title (``PROPAGATED_TITLE``) or from agreeing title
  neighbours (``PROPAGATED_KNN``).
* ``Concept`` (``concepts``): canonical concept per use domain, key
  ``{dominio_uso}|{slug}``, built by ``canonicalize_concepts`` (bge-m3 +
  agglomerative clustering inside each domain).
"""

from django.db import models
from pgvector.django import VectorField

from saturation_engine.services.concept_taxonomy import DOMINIO_CHOICES

CONCEPT_EMBED_DIM = 1024  # bge-m3


class Concept(models.Model):
    concept_key = models.CharField(max_length=200, primary_key=True)  # "{dominio}|{slug}"
    dominio_uso = models.CharField(max_length=64, choices=DOMINIO_CHOICES, db_index=True)
    nombre_canonico = models.CharField(max_length=255)
    n_products = models.IntegerField(default=0)
    # distinct `concepto` strings merged into this concept (for audit / stable re-assignment)
    aliases = models.JSONField(default=list, blank=True)
    embedding = VectorField(dimensions=CONCEPT_EMBED_DIM, null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "concepts"
        ordering = ["-n_products", "concept_key"]

    def __str__(self):
        return f"{self.concept_key} ({self.n_products})"


class ProductConcept(models.Model):
    class Source(models.TextChoices):
        LLM = "LLM", "LLM"
        PROPAGATED_TITLE = "PROPAGATED_TITLE", "Propagado por título idéntico"
        PROPAGATED_KNN = "PROPAGATED_KNN", "Propagado por vecinos de título"

    product = models.OneToOneField(
        "saturation_engine.Product",
        on_delete=models.CASCADE,
        db_column="product_id",
        primary_key=True,
        related_name="concept_card",
    )
    dominio_uso = models.CharField(max_length=64, choices=DOMINIO_CHOICES, db_index=True)
    tipo_objeto = models.CharField(max_length=255, blank=True, default="")
    funcion_principal = models.CharField(max_length=255, blank=True, default="")
    usuario_objetivo = models.CharField(max_length=64, blank=True, default="")
    concepto = models.CharField(max_length=255, blank=True, default="", db_index=True)
    atributos_variante = models.JSONField(default=dict, blank=True)
    marca_modelo = models.CharField(max_length=255, null=True, blank=True)
    es_combo = models.BooleanField(default=False)
    es_producto_vendible = models.BooleanField(default=True)
    motivo_no_vendible = models.CharField(max_length=255, null=True, blank=True)
    source = models.CharField(max_length=32, choices=Source.choices, db_index=True)
    model = models.CharField(max_length=64, blank=True, default="")
    prompt_version = models.CharField(max_length=32, blank=True, default="")
    raw_json = models.JSONField(default=dict, blank=True)
    concept_key = models.ForeignKey(
        Concept,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        db_column="concept_key",
        related_name="products",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "product_concepts"
        indexes = [
            models.Index(fields=["dominio_uso", "concepto"], name="prodconcept_dom_conc_idx"),
        ]

    def __str__(self):
        return f"{self.product_id}: {self.dominio_uso} | {self.concepto} ({self.source})"
