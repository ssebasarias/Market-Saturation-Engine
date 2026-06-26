"""
Supply-side lookup tables: `Warehouse` and `Supplier`.

These are marketplace-agnostic: a product is offered by a supplier and stocked
in one or more warehouses. The enriched `Supplier` fields (products_count,
cities, categories, reputation) are populated by the ingestion layer and are
the raw signal the loader and clusterizer use to weight the **saturation
score** of a product concept.
"""

from django.db import models


class Warehouse(models.Model):
    warehouse_id = models.BigIntegerField(primary_key=True)
    city = models.CharField(max_length=100, null=True, blank=True)
    first_seen_at = models.DateTimeField(auto_now_add=True)
    last_seen_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "warehouses"

    def __str__(self):
        return f"Warehouse {self.warehouse_id} - {self.city}"


class Supplier(models.Model):
    supplier_id = models.BigIntegerField(primary_key=True)
    name = models.CharField(max_length=255, null=True, blank=True)
    store_name = models.CharField(max_length=255, null=True, blank=True)
    plan_name = models.CharField(max_length=100, null=True, blank=True)
    is_verified = models.BooleanField(default=False)
    reputation_score = models.DecimalField(max_digits=3, decimal_places=2, null=True, blank=True)

    # Enriched supplier fields populated by the ingestion layer; consumed by the
    # loader and clusterizer to compute a weighted saturation_score.
    products_count = models.IntegerField(null=True, blank=True)
    user_verified = models.BooleanField(null=True, blank=True)  # 3-state: true/false/null
    cities = models.JSONField(null=True, blank=True, default=list)
    categories = models.JSONField(null=True, blank=True, default=list)
    store_phone = models.CharField(max_length=50, null=True, blank=True)
    store_url = models.TextField(null=True, blank=True)
    urls3_logo = models.TextField(null=True, blank=True)
    enriched_at = models.DateTimeField(null=True, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "suppliers"

    def __str__(self):
        return f"{self.store_name or self.name}"
