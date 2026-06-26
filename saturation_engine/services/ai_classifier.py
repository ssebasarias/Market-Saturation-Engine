from __future__ import annotations

import json
import logging
import os
from collections import Counter

from openai import OpenAI

# Log Setup
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# --- Config desde entorno ---
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "").strip()
OPENAI_CLASSIFIER_MODEL = os.getenv("OPENAI_CLASSIFIER_MODEL", "gpt-4o-mini")

# Consenso: solo vecinos con similitud > 0.88; concepto dominante >= 80%
SIMILARITY_THRESHOLD = 0.88
CONSENSUS_MIN_CONFIDENCE = 0.80
CONSENSUS_MIN_VALID_NEIGHBORS = 1


def compute_concept_consensus(neighbors_with_similarity: list[dict]) -> dict:
    """
    Evalúa consenso de concepto entre vecinos con similitud > SIMILARITY_THRESHOLD.
    Normaliza concepto a minúsculas para contar; asigna la forma más frecuente.
    Returns: {
        "concept": str | None,
        "confidence": float,
        "dominant_neighbor": dict | None,
        "valid_count": int,
    }
    """
    valid = [
        n for n in neighbors_with_similarity
        if (n.get("similarity") or 0) > SIMILARITY_THRESHOLD
        and (n.get("concept") or "").strip()
    ]
    valid_count = len(valid)
    if valid_count < CONSENSUS_MIN_VALID_NEIGHBORS:
        return {"concept": None, "confidence": 0.0, "dominant_neighbor": None, "valid_count": valid_count}

    # Contar por concepto normalizado (minúsculas)
    normalized_counts: Counter = Counter()
    # Guardar una forma "original" por concepto normalizado (la que más se repite)
    form_by_normalized: dict[str, str] = {}
    count_by_normalized: dict[str, int] = {}

    for n in valid:
        raw = (n.get("concept") or "").strip()
        norm = raw.lower()
        normalized_counts[norm] += 1
        count_by_normalized[norm] = normalized_counts[norm]
        # Mantener la forma que más aparece (cualquiera de las que tienen ese count)
        form_by_normalized[norm] = raw

    if not normalized_counts:
        return {"concept": None, "confidence": 0.0, "dominant_neighbor": None, "valid_count": valid_count}

    dominant_norm, dominant_count = normalized_counts.most_common(1)[0]
    confidence = dominant_count / valid_count
    concept_display = form_by_normalized.get(dominant_norm) or dominant_norm

    # Vecino dominante: uno que tenga ese concepto (preferir el de mayor similitud)
    candidates = [n for n in valid if (n.get("concept") or "").strip().lower() == dominant_norm]
    dominant_neighbor = max(candidates, key=lambda x: x.get("similarity") or 0) if candidates else None

    return {
        "concept": concept_display,
        "confidence": confidence,
        "dominant_neighbor": dominant_neighbor,
        "valid_count": valid_count,
    }


def should_call_llm(consensus_result: dict, neighbors_filtered: list) -> bool:
    """
    True si hay que usar LLM: pocos vecinos válidos, sin concepto, sin consenso >= 80%.
    False si hay consenso fuerte (>= 80% y al menos 1 vecino válido).
    """
    if consensus_result["valid_count"] < CONSENSUS_MIN_VALID_NEIGHBORS:
        return True
    if consensus_result["concept"] is None:
        return True
    if consensus_result["confidence"] < CONSENSUS_MIN_CONFIDENCE:
        return True
    return False


def assign_concept_from_neighbors(consensus_result: dict) -> dict:
    """
    Devuelve dict compatible con el classifier: concept_name, parent_industry, taxonomy_level.
    industry/level del vecino dominante; si no tiene, None.
    """
    concept_name = (consensus_result.get("concept") or "").strip()
    dominant = consensus_result.get("dominant_neighbor") or {}
    return {
        "concept_name": concept_name or "UNKNOWN",
        "parent_industry": (dominant.get("taxonomy_industry") or "").strip() or None,
        "classification": (dominant.get("taxonomy_level") or "").strip() or None,
    }


# Prompt reducido para uso como fallback (máx 5 vecinos en contexto)
SYSTEM_PROMPT = """Eres un taxónomo de e-commerce. Clasifica el producto en un concepto corto y general.

Niveles: INDUSTRY (sector amplio), CONCEPT (tipo de producto), PRODUCT (item concreto).
Responde solo con este JSON (sin markdown):
{"term": "...", "classification": "INDUSTRY|CONCEPT|PRODUCT|UNKNOWN", "concept_name": "Nombre Estandarizado", "parent_industry": "Industria", "reason": "Breve."}
"""


def _build_user_message(term: str, context_visual: str, source_categories: str) -> str:
    return f"""Producto: '{term}'
Categorías: {source_categories}

Vecinos visuales (título, concepto, similitud):
{context_visual}
"""


class TaxonomistAI:
    """Clasificador taxonómico usando OpenAI API (cloud)."""

    def __init__(self, model_name: str | None = None, api_key: str | None = None):
        self.model = (model_name or OPENAI_CLASSIFIER_MODEL).strip() or "gpt-4o-mini"
        key = (api_key or OPENAI_API_KEY).strip()
        if not key:
            raise ValueError(
                "OPENAI_API_KEY no está configurada. Añade OPENAI_API_KEY=sk-... en tu archivo .env"
            )
        self.client = OpenAI(api_key=key)

    def classify(
        self,
        term: str,
        visual_context: list[dict] | None = None,
        source_categories: list[str] | None = None,
    ) -> dict | None:
        """
        Clasifica un término con contexto enriquecido (vecinos visuales + categorías fuente).
        Devuelve dict con concept_name, parent_industry, classification, reason (y term).
        """
        try:
            ctx_str = "No disponible"
            if visual_context and len(visual_context) > 0:
                lines = []
                for i, v in enumerate(visual_context[:5]):  # Máximo 5 vecinos para reducir tokens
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

            cats_str = "No disponibles"
            if source_categories and len(source_categories) > 0:
                cats_str = ", ".join(source_categories)

            user_content = _build_user_message(term, ctx_str, cats_str)

            response = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": user_content},
                ],
                temperature=0,
                response_format={"type": "json_object"},
            )

            content = (response.choices[0].message.content or "").strip()
            if not content:
                logger.error("❌ Respuesta vacía de OpenAI")
                return None

            # Extracción robusta de JSON (por si viene envuelto en markdown)
            start = content.find("{")
            end = content.rfind("}") + 1
            if start != -1 and end > start:
                json_str = content[start:end]
                data = json.loads(json_str)
                return data
            logger.error(f"❌ No se pudo extraer JSON de la respuesta: {content[:200]}")
            return None

        except json.JSONDecodeError as e:
            logger.error(f"❌ Error parseando JSON de OpenAI: {e}")
            return None
        except Exception as e:
            logger.error(f"❌ AI Classification Error: {e}")
            return None


# Singleton Helper (misma interfaz que antes)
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
