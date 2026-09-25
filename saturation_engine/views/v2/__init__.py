"""API v2 (plan-v2 fase 5): product clusters in two levels, distinct-supplier
saturation, winner candidates with uncertainty, and the owner's pair review.

Routes live in ``saturation_engine.views.v2.urls`` (mounted at ``/api/v2/``).
See ``docs/ui-v2.md``.
"""

from .clusters import ClusterV2DetailView, FamiliesV2View  # noqa: F401
from .overview import OverviewV2View  # noqa: F401
from .review import ReviewPairsView, ReviewStatsView  # noqa: F401
from .winners import WinnersV2View  # noqa: F401
