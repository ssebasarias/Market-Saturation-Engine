"""LoaderIntel — consultas read-only sincrónicas a la BD para que el loader
decida qué se ingesta y qué se omite.

Diferencia con el ScraperIntel (que vivía en scraper_components):
    - Loader es sync (SQLAlchemy + Django ORM acceso directo), no async
    - Por eso no usa sync_to_async wrapping; llama ORM directamente

Consultas:
    is_recently_seen(product_id, hours) → True/False
        ¿El product_id ya fue actualizado hace menos de N horas?
        Si sí, no vale la pena reprocesar; solo actualizar last_seen_at.

    cluster_is_saturated(product_id, threshold) → True/False
        ¿El product_id pertenece a un cluster con total_competitors > N?
        Si sí, ya descartamos ese cluster por saturación; nuevos productos
        del mismo cluster no aportan información.

    supplier_is_mass(supplier_id, threshold) → True/False
        ¿El supplier tiene products_count > N?
        Si sí, es mayorista masivo, sus productos aportan poca señal de
        baja saturación.

NUNCA escribe a la BD. Solo lee. La escritura sigue siendo monopolio del
loader (upserts) y de los demás daemons del pipeline.

Cachea resultados en memoria por la duración de un ciclo del loader para
no repetir queries.
"""

from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone
from typing import Any

logger = logging.getLogger("loader")


class LoaderIntel:
    """Consultas read-only sincrónicas a la BD para decisiones del loader."""

    def __init__(
        self,
        recently_seen_hours: int = 24,
        mass_supplier_threshold: int = 2000,
        cluster_saturation_threshold: int = 5,
    ) -> None:
        self._recent_hours = recently_seen_hours
        self._mass_threshold = mass_supplier_threshold
        self._cluster_threshold = cluster_saturation_threshold
        # Caches de un ciclo del loader.
        self._supplier_mass_cache: dict[int, bool] = {}
        self._cluster_saturated_cache: dict[int, bool] = {}
        # Stats.
        self.queries_total = 0
        self.errors = 0

    # ────────────────────────────────────────────────────────────────────
    # Public API (sync)
    # ────────────────────────────────────────────────────────────────────

    def is_recently_seen(self, product_id: int) -> bool:
        """¿El product_id fue actualizado en las últimas N horas?

        Si sí, el loader puede skipearlo o solo refresh last_seen_at sin
        re-correr enrichment downstream.
        """
        if not product_id:
            return False
        self.queries_total += 1
        try:
            from saturation_engine.models import Product
            cutoff = datetime.now(timezone.utc) - timedelta(hours=self._recent_hours)
            return Product.objects.filter(
                product_id=product_id,
                last_seen_at__gte=cutoff,
            ).exists()
        except Exception as exc:
            self.errors += 1
            logger.debug(f"[intel] is_recently_seen({product_id}) error: {exc}")
            return False

    def cluster_is_saturated(self, product_id: int) -> bool:
        """¿El producto pertenece a un cluster con > N competidores?"""
        if not product_id:
            return False
        if product_id in self._cluster_saturated_cache:
            return self._cluster_saturated_cache[product_id]
        self.queries_total += 1
        try:
            from saturation_engine.models import ProductClusterMembership
            membership = (
                ProductClusterMembership.objects
                .filter(product_id=product_id)
                .select_related("cluster")
                .first()
            )
            if not membership or not membership.cluster:
                self._cluster_saturated_cache[product_id] = False
                return False
            tc = membership.cluster.total_competitors or 0
            result = tc > self._cluster_threshold
            self._cluster_saturated_cache[product_id] = result
            return result
        except Exception as exc:
            self.errors += 1
            logger.debug(f"[intel] cluster_is_saturated({product_id}) error: {exc}")
            return False

    def supplier_is_mass(self, supplier_id: int) -> bool:
        """¿El supplier tiene products_count > N?

        Lee de la tabla `suppliers`. Si la columna no existe todavía
        (migration aún no aplicada), defensively retorna False.
        """
        if not supplier_id:
            return False
        if supplier_id in self._supplier_mass_cache:
            return self._supplier_mass_cache[supplier_id]
        self.queries_total += 1
        try:
            from saturation_engine.models.warehouse import Supplier
            sup = Supplier.objects.filter(supplier_id=supplier_id).first()
            if not sup:
                self._supplier_mass_cache[supplier_id] = False
                return False
            count = getattr(sup, "products_count", None) or 0
            result = count > self._mass_threshold
            self._supplier_mass_cache[supplier_id] = result
            return result
        except Exception as exc:
            self.errors += 1
            logger.debug(f"[intel] supplier_is_mass({supplier_id}) error: {exc}")
            return False

    # ────────────────────────────────────────────────────────────────────
    # Stats
    # ────────────────────────────────────────────────────────────────────

    def stats(self) -> dict[str, Any]:
        return {
            "queries_total": self.queries_total,
            "errors": self.errors,
            "cached_suppliers": len(self._supplier_mass_cache),
            "cached_clusters": len(self._cluster_saturated_cache),
        }
