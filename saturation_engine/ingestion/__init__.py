"""
Ingestion layer.

The pipeline consumes a stream of raw product records (one JSON object per
product) and writes them to disk as JSONL for the loader to pick up. The
*source* of that stream is pluggable: any object implementing
`MarketplaceDataSource` works.

This public repo ships a single reference source, `SampleDataSource`, which
replays a synthetic catalog from `sample_data/`. A real deployment would add a
browser/API adapter for a specific marketplace behind the same interface — the
rest of the engine (loader → vectorizer → clusterizer → decider → scorer) is
completely agnostic to where the records came from.
"""

from .base import MarketplaceDataSource, ProductRecord
from .sample_source import SampleDataSource

__all__ = ["MarketplaceDataSource", "ProductRecord", "SampleDataSource"]
