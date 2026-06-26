"""
Data-source contract for the ingestion layer.

A `MarketplaceDataSource` yields **product records**: plain dicts describing one
listing as offered by one supplier. The loader (`workers/loader.py`) and the
saturation filter (`workers/loader_components/`) consume exactly this shape, so
any source that emits it can feed the pipeline.

Minimal record schema (extra keys are preserved into `raw_data`):

    {
      "id": 1001,                      # marketplace product id (int)
      "title": "Bluetooth sleep mask", # listing title
      "price": 39900,                  # sale price (numeric, minor units or whole)
      "stock": 120,
      "supplier": {                    # the supplier offering this listing
          "id": 55,
          "name": "Acme Imports",
          "products_count": 340        # size of supplier catalog (saturation signal)
      },
      "gallery": [{"urlS3": "https://cdn.example.com/p/1001_1.jpg"}],
      "weight": 0.18, "length": 22, "width": 14, "height": 3,  # physical dims
      "category": "wellness",
      "description": "..."
    }

The two physical-dimension and supplier fields matter downstream: dimensions are
hard to disguise and are a strong clustering signal, and supplier catalog size
feeds the saturation heuristics.
"""

from __future__ import annotations

import abc
from typing import Any, Dict, Iterator

# A product record is an untyped JSON-like dict (see module docstring for shape).
ProductRecord = Dict[str, Any]


class MarketplaceDataSource(abc.ABC):
    """Abstract source of raw product records for the pipeline."""

    name: str = "abstract"

    @abc.abstractmethod
    def iter_products(self) -> Iterator[ProductRecord]:
        """Yield product records one at a time.

        Implementations may stream from a file, an HTTP API, or a live browser
        session. The contract is only the record *shape*, not the transport.
        """
        raise NotImplementedError

    def __iter__(self) -> Iterator[ProductRecord]:
        return self.iter_products()
