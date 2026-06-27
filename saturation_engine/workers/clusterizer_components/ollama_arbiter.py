"""
ollama_arbiter.py — Arbitro LLM para la ZONA GRIS del Decider (Fase 5b).

OllamaArbiter.decide(target, cand) decide si dos productos son el mismo SKU
fisico usando Ollama Llama 3.2. SOLO se invoca cuando el Decider deja el par en
zona gris (prob en [0.30, 0.85]); el Decider resuelve el 90-95% restante.

Reusa la infra de conexion de meta_scholar (resolve_ollama_base_url, con
fallbacks ollama / host.docker.internal / 127.0.0.1). NO usamos langchain aqui
a proposito: langchain_community NO esta instalado en el contenedor backend
(solo en el contenedor meta_scholar). Llamamos al endpoint HTTP de Ollama
directamente con `requests`, que si esta disponible en backend. Asi el arbiter
funciona en el mismo contenedor que el clusterizer sin dependencias extra.

Fallback graceful: si Ollama no esta accesible (sin endpoint, timeout, JSON
roto) -> devuelve {'match': None, 'confidence': 0.0, 'available': False}. El
caller traduce eso a match_method='NEEDS_AUDIT' (no revienta el ciclo).

Contrato:
    arb = OllamaArbiter()                  # resuelve endpoint una vez (perezoso)
    out = arb.decide(target, cand)
    # out = {'match': bool|None, 'confidence': float, 'available': bool,
    #        'raw': str, 'reasoning': str}
"""
from __future__ import annotations

import json
import logging
import os
import re
from typing import Optional

logger = logging.getLogger("clusterizer.arbiter")

# Reusamos la resolucion de endpoint de meta_scholar (no la reimplementamos).
from saturation_engine.services.ollama_client import resolve_ollama_base_url


_PROMPT_TEMPLATE = (
    "Eres un experto en deduplicacion de productos de e-commerce (dropshipping).\n"
    "Tu tarea: decidir si DOS publicaciones son EXACTAMENTE EL MISMO producto\n"
    "fisico (mismo SKU), publicado por proveedores distintos. Variantes muy\n"
    "cercanas del mismo producto cuentan como match; productos diferentes aunque\n"
    "se parezcan NO cuentan.\n\n"
    "PRODUCTO A:\n"
    "  Titulo: {title_a}\n"
    "  Concepto: {concept_a}\n"
    "  Peso: {weight_a}  Precio sugerido: {price_a}\n\n"
    "PRODUCTO B:\n"
    "  Titulo: {title_b}\n"
    "  Concepto: {concept_b}\n"
    "  Peso: {weight_b}  Precio sugerido: {price_b}\n\n"
    "Responde UNICAMENTE con un JSON valido, sin texto adicional, con la forma:\n"
    '{{"match": true|false, "confidence": 0.0-1.0, "reasoning": "breve"}}\n'
)


class OllamaArbiter:
    """Arbitro de zona gris sobre Ollama Llama 3.2 via HTTP directo."""

    def __init__(
        self,
        *,
        model: Optional[str] = None,
        timeout: Optional[int] = None,
        base_url: Optional[str] = None,
        resolve_now: bool = False,
    ):
        self.model = model or os.getenv("CLUSTERIZER_OLLAMA_MODEL", "llama3.2")
        self.timeout = timeout if timeout is not None else int(
            os.getenv("CLUSTERIZER_OLLAMA_TIMEOUT", "30")
        )
        # Resolucion perezosa: no tocamos la red en __init__ salvo que se pida.
        self._base_url = base_url
        self._resolved = base_url is not None
        if resolve_now:
            self._ensure_base_url()

    # ------------------------------------------------------------------
    def _ensure_base_url(self) -> Optional[str]:
        if not self._resolved:
            try:
                self._base_url = resolve_ollama_base_url()
            except Exception as e:
                logger.warning("resolve_ollama_base_url fallo: %s", e)
                self._base_url = None
            self._resolved = True
        return self._base_url

    @property
    def available(self) -> bool:
        return self._ensure_base_url() is not None

    # ------------------------------------------------------------------
    def decide(self, target, cand) -> dict:
        """
        Decide si target y cand son el mismo SKU fisico.
        Devuelve dict con keys: match (bool|None), confidence (float),
        available (bool), reasoning (str), raw (str).
        Si Ollama no esta accesible -> match=None, available=False (NEEDS_AUDIT).
        """
        base_url = self._ensure_base_url()
        if not base_url:
            return {
                "match": None,
                "confidence": 0.0,
                "available": False,
                "reasoning": "Ollama no accesible",
                "raw": "",
            }

        prompt = _PROMPT_TEMPLATE.format(
            title_a=(getattr(target, "title", "") or "")[:200],
            concept_a=getattr(target, "taxonomy_concept", None) or "N/D",
            weight_a=getattr(target, "weight", None) if getattr(target, "weight", None) is not None else "N/D",
            price_a=getattr(target, "suggested_price", None) if getattr(target, "suggested_price", None) is not None else "N/D",
            title_b=(getattr(cand, "title", "") or "")[:200],
            concept_b=getattr(cand, "taxonomy_concept", None) or "N/D",
            weight_b=getattr(cand, "weight", None) if getattr(cand, "weight", None) is not None else "N/D",
            price_b=getattr(cand, "suggested_price", None) if getattr(cand, "suggested_price", None) is not None else "N/D",
        )

        raw = self._call_ollama(base_url, prompt)
        if raw is None:
            return {
                "match": None,
                "confidence": 0.0,
                "available": False,
                "reasoning": "Sin respuesta de Ollama",
                "raw": "",
            }

        parsed = self._parse_response(raw)
        parsed["available"] = True
        parsed["raw"] = raw
        return parsed

    # ------------------------------------------------------------------
    def _call_ollama(self, base_url: str, prompt: str) -> Optional[str]:
        """POST /api/generate con format=json. Devuelve el texto o None."""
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
                logger.warning("Ollama HTTP %s en %s", resp.status_code, url)
                return None
            data = resp.json()
            return data.get("response", "")
        except Exception as e:
            logger.warning("Llamada a Ollama fallo: %s", e)
            return None

    # ------------------------------------------------------------------
    @staticmethod
    def _parse_response(raw: str) -> dict:
        """Extrae match/confidence/reasoning de la respuesta JSON del LLM."""
        match_val: Optional[bool] = None
        confidence = 0.0
        reasoning = ""

        text = (raw or "").strip()
        obj = None
        try:
            obj = json.loads(text)
        except Exception:
            # Buscar el primer bloque {...} en el texto si vino con ruido.
            m = re.search(r"\{.*\}", text, re.DOTALL)
            if m:
                try:
                    obj = json.loads(m.group(0))
                except Exception:
                    obj = None

        if isinstance(obj, dict):
            mv = obj.get("match")
            if isinstance(mv, bool):
                match_val = mv
            elif isinstance(mv, str):
                match_val = mv.strip().lower() in ("true", "yes", "si", "1", "match")
            try:
                confidence = float(obj.get("confidence", 0.0))
            except (TypeError, ValueError):
                confidence = 0.0
            reasoning = str(obj.get("reasoning", ""))[:500]

        confidence = max(0.0, min(1.0, confidence))
        return {"match": match_val, "confidence": confidence, "reasoning": reasoning}
