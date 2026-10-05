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
from .clustering_v2 import (  # noqa: F401
    ClusterMembershipV2,
    ClusterV2,
    PairLabel,
    WinnerV2,
)
from .eval import WinnerProductsEvalPair, WinnerProductsEvalReport  # noqa: F401

from .image_hash import ImageHash  # noqa: F401
from .retrieval import CandidatePair, ProductTitleEmbedding  # noqa: F401
from .judge import PairJudgment  # noqa: F401
from .concept import Concept, ProductConcept  # noqa: F401
from .pair_decision import PairDecision  # noqa: F401
from .pair_score import PairScore  # noqa: F401
from .build_registry import BuildRegistry  # noqa: F401
from .supplier_identity import SupplierGroup  # noqa: F401
from .photo_content import PhotoContent  # noqa: F401
from .trends import ConceptTrend  # noqa: F401
from .ad_probe import AdProbe, AdProbeQueue  # noqa: F401
from .competition import MarketCompetitor, MarketScan  # noqa: F401
