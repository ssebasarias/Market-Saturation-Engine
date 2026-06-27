"""
Access-control adapters (DRF permissions).

In the original SaaS these mapped to a role + subscription-tier system. Here
they are thin DRF permission stubs so the API layer reads the same way; replace
the bodies with your own auth to enforce real access control.
"""

import os

from rest_framework.permissions import BasePermission


def _demo_open() -> bool:
    """Local-demo escape hatch: open the API so the showcase UI renders real
    data without an auth flow. NEVER set this in production."""
    return os.environ.get("DEMO_OPEN_API", "").strip().lower() in ("1", "true", "yes")


class IsAdminRole(BasePermission):
    """Allow only staff/admin users. Swap in your own role check."""

    def has_permission(self, request, view):
        if _demo_open():
            return True
        user = getattr(request, "user", None)
        return bool(user and user.is_authenticated and user.is_staff)


def MinSubscriptionTier(min_tier):
    """
    Factory returning a DRF permission that requires a minimum subscription
    tier. In production this compared `request.user.subscription_tier` against
    `min_tier`; here it degrades to "must be authenticated" so the views remain
    self-contained. Used as `permission_classes = [MinSubscriptionTier("TIER_3")]`.
    """

    class _MinTier(BasePermission):
        required_tier = min_tier

        def has_permission(self, request, view):
            if _demo_open():
                return True
            user = getattr(request, "user", None)
            return bool(user and user.is_authenticated)

    return _MinTier
