"""
clusterizer_components — piezas del path NUEVO del clusterizer (Fase 5b, winner-v2).

Estos componentes SOLO se usan cuando el feature flag CLUSTERIZER_USE_DECIDER
está activo. El path legacy (fórmula lineal visual+texto) vive intacto en
`workers/clusterizer.py` y NO depende de este paquete.

Arquitectura de tres etapas (Entity Resolution, ref. Hepsiburada arXiv:2509.15858):

    Blocking  →  Matching (Decider LightGBM)  →  Clustering (connected components)
       │               │                              │
   alto recall     P(mismo SKU)                  transitividad
   (7 vías)        zona gris → Ollama arbiter    de pares MATCH

Reusa (NO duplica):
  - services/feature_builder.compute_features   (las 22 features)
  - services/decider_predictor.DeciderPredictor (LightGBM, load_active)
  - workers/meta_scholar.resolve_ollama_base_url (infra de Ollama)

Componentes:
  - BlockingEngine : generación de candidatos (7 vías paralelas, permisivo).
  - OllamaArbiter  : árbitro LLM para la zona gris (graceful si Ollama N/D).
  - ClusterBuilder : connected components sobre los pares MATCH.

Import perezoso: no importamos los submódulos aquí para no arrastrar deps
(scipy, requests) cuando el clusterizer corre en modo legacy.
"""

__all__ = [
    "BlockingEngine",
    "OllamaArbiter",
    "ClusterBuilder",
]


def __getattr__(name):
    # Lazy re-export: solo carga el submódulo cuando alguien pide el símbolo.
    if name == "BlockingEngine":
        from .blocking_engine import BlockingEngine
        return BlockingEngine
    if name == "OllamaArbiter":
        from .ollama_arbiter import OllamaArbiter
        return OllamaArbiter
    if name == "ClusterBuilder":
        from .cluster_builder import ClusterBuilder
        return ClusterBuilder
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
