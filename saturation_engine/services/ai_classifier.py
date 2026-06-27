"""
Taxonomy classifier — assigns a short, general *concept* to a product.

Two-tier design (cheap first, LLM only when needed):

1. **Neighbor consensus (free, no model call).** If the product's visual
   nearest-neighbors already agree on a concept with high similarity, we adopt
   that concept directly. `compute_concept_consensus` / `should_call_llm`
   implement this — it resolves the large majority of products with zero LLM
   cost.
2. **Local LLM fallback (Ollama).** Only the ambiguous remainder is sent to a
   **local** Ollama model (Llama 3.x by default). No cloud API, no API key — the
   whole pipeline is reproducible offline. If Ollama is unreachable the
   classifier degrades gracefully (returns None; the worker keeps UNKNOWN).
"""

from __future__ import annotations

import json
import logging
import os
import re
from collections import Counter

# Reuse the same Ollama endpoint resolution the cluster arbiter uses (handles
# localhost / host.docker.internal / container-name fallbacks).
from saturation_engine.services.ollama_client import resolve_ollama_base_url

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)

# --- Config (local Ollama only) ---
CLASSIFIER_OLLAMA_MODEL = os.getenv("CLASSIFIER_OLLAMA_MODEL", "llama3.2")
CLASSIFIER_OLLAMA_TIMEOUT = int(os.getenv("CLASSIFIER_OLLAMA_TIMEOUT", "30"))

# Consensus: only neighbors with similarity > 0.88; dominant concept >= 80%.
SIMILARITY_THRESHOLD = 0.88
CONSENSUS_MIN_CONFIDENCE = 0.80
CONSENSUS_MIN_VALID_NEIGHBORS = 1


def compute_concept_consensus(neighbors_with_similarity: list[dict]) -> dict:
    """
    Evaluate concept consensus among neighbors with similarity > SIMILARITY_THRESHOLD.
    Normalizes concepts to lowercase to count; assigns the most frequent form.
    Returns: {"concept": str|None, "confidence": float, "dominant_neighbor": dict|None, "valid_count": int}
    """
    valid = [
        n for n in neighbors_with_similarity
        if (n.get("similarity") or 0) > SIMILARITY_THRESHOLD
        and (n.get("concept") or "").strip()
    ]
    valid_count = len(valid)
    if valid_count < CONSENSUS_MIN_VALID_NEIGHBORS:
        return {"concept": None, "confidence": 0.0, "dominant_neighbor": None, "valid_count": valid_count}

    normalized_counts: Counter = Counter()
    form_by_normalized: dict[str, str] = {}

    for n in valid:
        raw = (n.get("concept") or "").strip()
        norm = raw.lower()
        normalized_counts[norm] += 1
        form_by_normalized[norm] = raw

    if not normalized_counts:
        return {"concept": None, "confidence": 0.0, "dominant_neighbor": None, "valid_count": valid_count}

    dominant_norm, dominant_count = normalized_counts.most_common(1)[0]
    confidence = dominant_count / valid_count
    concept_display = form_by_normalized.get(dominant_norm) or dominant_norm

    candidates = [n for n in valid if (n.get("concept") or "").strip().lower() == dominant_norm]
    dominant_neighbor = max(candidates, key=lambda x: x.get("similarity") or 0) if candidates else None

    return {
        "concept": concept_display,
        "confidence": confidence,
        "dominant_neighbor": dominant_neighbor,
        "valid_count": valid_count,
    }


def should_call_llm(consensus_result: dict, neighbors_filtered: list) -> bool:
    """True if we must fall back to the LLM: too few valid neighbors, no concept, or weak consensus."""
    if consensus_result["valid_count"] < CONSENSUS_MIN_VALID_NEIGHBORS:
        return True
    if consensus_result["concept"] is None:
        return True
    if consensus_result["confidence"] < CONSENSUS_MIN_CONFIDENCE:
        return True
    return False


def assign_concept_from_neighbors(consensus_result: dict) -> dict:
    """Return a classifier-compatible dict: concept_name, parent_industry, classification."""
    concept_name = (consensus_result.get("concept") or "").strip()
    dominant = consensus_result.get("dominant_neighbor") or {}
    return {
        "concept_name": concept_name or "UNKNOWN",
        "parent_industry": (dominant.get("taxonomy_industry") or "").strip() or None,
        "classification": (dominant.get("taxonomy_level") or "").strip() or None,
    }


# Compact prompt for the LLM fallback (max 5 neighbors in context).
SYSTEM_PROMPT = """You are an e-commerce taxonomist. Classify the product into a short, general concept.

Levels: INDUSTRY (broad sector), CONCEPT (product type), PRODUCT (specific item).
Reply ONLY with this JSON (no markdown):
{"term": "...", "classification": "INDUSTRY|CONCEPT|PRODUCT|UNKNOWN", "concept_name": "Standardized Name", "parent_industry": "Industry", "reason": "Brief."}
"""


def _build_user_message(term: str, context_visual: str, source_categories: str) -> str:
    return f"""Product: '{term}'
Categories: {source_categories}

Visual neighbors (title, concept, similarity):
{context_visual}
"""


class TaxonomistAI:
    """Taxonomy classifier backed by a LOCAL Ollama model (no cloud API)."""

    def __init__(self, model_name: str | None = None, base_url: str | None = None):
        self.model = (model_name or CLASSIFIER_OLLAMA_MODEL).strip() or "llama3.2"
        self.timeout = CLASSIFIER_OLLAMA_TIMEOUT
        self._base_url = base_url
        self._resolved = base_url is not None

    def _ensure_base_url(self) -> str | None:
        if not self._resolved:
            try:
                self._base_url = resolve_ollama_base_url()
            except Exception as e:
                logger.warning("resolve_ollama_base_url failed: %s", e)
                self._base_url = None
            self._resolved = True
        return self._base_url

    def classify(
        self,
        term: str,
        visual_context: list[dict] | None = None,
        source_categories: list[str] | None = None,
    ) -> dict | None:
        """Classify a term with enriched context (visual neighbors + source categories)."""
        base_url = self._ensure_base_url()
        if not base_url:
            logger.warning("Ollama not reachable; skipping LLM classification for '%s'.", term)
            return None

        ctx_str = "Not available"
        if visual_context:
            lines = []
            for v in visual_context[:5]:  # max 5 neighbors to keep the prompt small
                t = v.get("title", "N/A")
                con = v.get("concept", "")
                sim = v.get("similarity")
                line = f"- {t}"
                if con:
                    line += f" | Concept: {con}"
                if sim is not None:
                    line += f" | sim: {sim:.2f}"
                lines.append(line)
            ctx_str = "\n".join(lines)

        cats_str = ", ".join(source_categories) if source_categories else "Not available"
        prompt = f"{SYSTEM_PROMPT}\n\n{_build_user_message(term, ctx_str, cats_str)}"

        raw = self._call_ollama(base_url, prompt)
        if not raw:
            return None
        try:
            start, end = raw.find("{"), raw.rfind("}") + 1
            if start != -1 and end > start:
                return json.loads(raw[start:end])
        except json.JSONDecodeError as e:
            logger.error("Could not parse JSON from Ollama: %s", e)
        return None

    def _call_ollama(self, base_url: str, prompt: str) -> str | None:
        """POST /api/generate with format=json. Returns the response text or None."""
        import requests

        url = f"{base_url.rstrip('/')}/api/generate"
        payload = {
            "model": self.model,
            "prompt": prompt,
            "stream": False,
            "format": "json",
            "options": {"temperature": 0.0},
        }
        try:
            resp = requests.post(url, json=payload, timeout=self.timeout)
            if resp.status_code != 200:
                logger.warning("Ollama HTTP %s at %s", resp.status_code, url)
                return None
            return resp.json().get("response", "")
        except Exception as e:
            logger.warning("Ollama call failed: %s", e)
            return None


# Singleton helper (same interface as before).
_taxonomist: TaxonomistAI | None = None


def classify_term(
    term: str,
    visual_context: list[dict] | None = None,
    source_categories: list[str] | None = None,
) -> dict | None:
    global _taxonomist
    if _taxonomist is None:
        _taxonomist = TaxonomistAI()
    return _taxonomist.classify(term, visual_context, source_categories)
