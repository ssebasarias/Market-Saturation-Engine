"""
`SampleDataSource` — replays a synthetic catalog from JSONL on disk.

This is the reference data source shipped with the public repo. It reads every
`*.jsonl` file under a directory (default: the repo's `sample_data/`) and yields
each line as a product record. It lets you exercise the whole pipeline
(loader → vectorizer → clusterizer → decider → scorer) end-to-end without any
live marketplace.

Generate or regenerate the synthetic catalog with:

    python sample_data/generate_sample_catalog.py --products 600 --out sample_data/catalog.jsonl
"""

from __future__ import annotations

import json
import logging
import os
from pathlib import Path
from typing import Iterator

from .base import MarketplaceDataSource, ProductRecord

logger = logging.getLogger("ingestion")


def _default_sample_dir() -> Path:
    # repo_root/sample_data — this file lives at repo_root/saturation_engine/ingestion/
    return Path(__file__).resolve().parents[2] / "sample_data"


class SampleDataSource(MarketplaceDataSource):
    """Yields product records from synthetic JSONL files on disk."""

    name = "sample"

    def __init__(self, sample_dir: str | os.PathLike | None = None) -> None:
        self.sample_dir = Path(sample_dir) if sample_dir else _default_sample_dir()

    def iter_products(self) -> Iterator[ProductRecord]:
        files = sorted(self.sample_dir.glob("*.jsonl"))
        if not files:
            logger.warning(
                "No *.jsonl found in %s. Run sample_data/generate_sample_catalog.py first.",
                self.sample_dir,
            )
            return
        for fp in files:
            with fp.open("r", encoding="utf-8") as fh:
                for line_no, line in enumerate(fh, 1):
                    line = line.strip()
                    if not line:
                        continue
                    try:
                        yield json.loads(line)
                    except json.JSONDecodeError as exc:
                        logger.warning("Skipping malformed line %s:%d (%s)", fp.name, line_no, exc)
