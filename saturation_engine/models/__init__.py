"""
Modelos canónicos del dominio Winner Products.
"""

from .product import (  # noqa: F401
    ImageEmbedding,
    Product,
    ProductCategory,
    ProductEmbedding,
    ProductImage,
    ProductStockLog,
    ProductTextEmbedding,
)
from .category import Category  # noqa: F401
from .clustering import (  # noqa: F401
    AIFeedback,
    ClusterConfig,
    ClusterDecisionLog,
    ConceptWeights,
    ProductClusterMembership,
    UniqueProductCluster,
)
from .market_intelligence import (  # noqa: F401
    MarketAnalysisReport,
    CompetitorFinding,
    DomainReputation,
    MarketIntelligenceLog,
)
from .decider import DeciderModelVersion  # noqa: F401
from .eval import WinnerProductsEvalPair, WinnerProductsEvalReport  # noqa: F401

from .retrieval import CandidatePair, ProductTitleEmbedding  # noqa: F401
