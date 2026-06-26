"""LoaderSaturationFilter — decide si un producto del JSONL se ingesta.

Versión SYNC del filter (la del scraper era async). Vive en el loader
porque arquitectónicamente es el loader quien decide qué entra a la BD:
el scraper produce JSONLs (verdad bruta de marketplace), el loader es el gateway.

Reglas configurables por env var:
    LOADER_SKIP_SATURATED_CLUSTER  (default True)
        Skipea si el product_id pertenece a un cluster con > N competidores.
        Solo aplica para productos ya conocidos. Productos NUEVOS siempre
        entran (no hay cluster aún).

    LOADER_SKIP_MASS_SUPPLIER  (default False)
        Skipea si el supplier tiene > N productos en su catálogo.
        Default OFF — los productos de mayoristas son data útil aunque
        sean candidatos débiles a ganador.

    LOADER_SKIP_RECENT  (default False)
        Skipea si el product_id ya tiene last_seen_at < N horas atrás.
        Útil si el loader corre cada 5 min — no vale la pena reprocesar
        productos que ya están frescos. Default OFF — el upsert es
        idempotente y barato, mejor refrescar.

Cada decisión queda registrada en stats() con motivo.
"""

from __future__ import annotations

import logging
import os
from typing import Any

from .db_intel import LoaderIntel

logger = logging.getLogger("loader")


def _env_flag(name: str, default: bool = False) -> bool:
    val = os.environ.get(name)
    if val is None:
        return default
    return val.strip().lower() in ("1", "true", "yes", "on")


class LoaderSaturationFilter:
    """Filtro sync pre-upsert. Returns (should_skip, reason)."""

    def __init__(
        self,
        intel: LoaderIntel | None = None,
        skip_saturated_cluster: bool | None = None,
        skip_mass_supplier: bool | None = None,
        skip_recent: bool | None = None,
    ) -> None:
        self._intel = intel or LoaderIntel()
        self._skip_saturated = (
            skip_saturated_cluster if skip_saturated_cluster is not None
            else _env_flag("LOADER_SKIP_SATURATED_CLUSTER", default=True)
        )
        self._skip_mass = (
            skip_mass_supplier if skip_mass_supplier is not None
            else _env_flag("LOADER_SKIP_MASS_SUPPLIER", default=False)
        )
        self._skip_recent = (
            skip_recent if skip_recent is not None
            else _env_flag("LOADER_SKIP_RECENT", default=False)
        )

        # Stats por motivo.
        self.skipped_saturated_cluster = 0
        self.skipped_mass_supplier = 0
        self.skipped_recent = 0
        self.passed = 0

    def should_skip(self, record: dict) -> tuple[bool, str | None]:
        """Decide si el record (del JSONL) se omite. Returns (skip, reason)."""
        pid = record.get("id")
        supplier = record.get("supplier") or {}
        sid = supplier.get("id") if isinstance(supplier, dict) else None

        # 1. Cluster saturado
        if self._skip_saturated and pid and self._intel.cluster_is_saturated(pid):
            self.skipped_saturated_cluster += 1
            return True, f"saturated_cluster({pid})"

        # 2. Recently seen
        if self._skip_recent and pid and self._intel.is_recently_seen(pid):
            self.skipped_recent += 1
            return True, f"recently_seen({pid})"

        # 3. Mass supplier
        if self._skip_mass and sid and self._intel.supplier_is_mass(sid):
            self.skipped_mass_supplier += 1
            return True, f"mass_supplier({sid})"

        self.passed += 1
        return False, None

    def stats(self) -> dict[str, Any]:
        return {
            "passed": self.passed,
            "skipped_saturated_cluster": self.skipped_saturated_cluster,
            "skipped_mass_supplier": self.skipped_mass_supplier,
            "skipped_recent": self.skipped_recent,
            "skipped_total": (
                self.skipped_saturated_cluster
                + self.skipped_mass_supplier
                + self.skipped_recent
            ),
            "flags": {
                "skip_saturated_cluster": self._skip_saturated,
                "skip_mass_supplier": self._skip_mass,
                "skip_recent": self._skip_recent,
            },
            "intel_stats": self._intel.stats(),
        }
