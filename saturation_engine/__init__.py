"""
market-saturation-engine — a saturation-aware product discovery pipeline.

Stages: ingestion -> loader (saturation filter) -> vectorizer (SigLIP + MiniLM)
-> classifier (taxonomy) -> clusterizer (+ Decider) -> scorers (winner /
market-opportunity). See the top-level README and docs/ for details.
"""

__version__ = "0.1.0"
