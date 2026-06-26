"""
Heavy-pipeline scheduling lock (adapter).

The saturation pipeline is compute-heavy (GPU embedding, clustering, LLM
arbitration), so in production it ran inside a nightly window and held a single
distributed lock in Redis to guarantee only one heavy owner ran at a time.

This module preserves that contract with a process-local implementation:
`is_winners_window()` enforces the real 18:00–05:59 schedule, while the lock
itself is an in-memory placeholder. Point `acquire_or_refresh_heavy_lock` /
`get_heavy_lock_owner` / `release_heavy_lock` at Redis to make it distributed.
"""

from datetime import time as dt_time

from django.utils import timezone

# Logical owners arbitrated by the heavy lock: the saturation pipeline holds it
# overnight ("winners"), and an unrelated daytime workload holds it by day.
OWNER_WINNERS = "winners"
OWNER_DAYTIME = "daytime"

WINDOW_OPEN_TIME = dt_time(18, 0)   # 18:00 local
WINDOW_CLOSE_TIME = dt_time(5, 59)  # 05:59 local (next day)

# Process-local lock state (replace with Redis for multi-process deployments).
_LOCK_STATE = {"owner": None}


def is_winners_window(now=None) -> bool:
    """True if the current local time falls inside the 18:00–05:59 window."""
    now = now or timezone.localtime(timezone.now(), timezone.get_current_timezone())
    t = now.time()
    # Window wraps midnight: open if after 18:00 OR before 05:59.
    return t >= WINDOW_OPEN_TIME or t <= WINDOW_CLOSE_TIME


def acquire_or_refresh_heavy_lock(owner: str, ttl_seconds: int = 43200) -> bool:
    """Acquire the heavy lock for `owner`, or refresh it if already held by them."""
    current = _LOCK_STATE["owner"]
    if current in (None, owner):
        _LOCK_STATE["owner"] = owner
        return True
    return False


def get_heavy_lock_owner():
    """Return the current lock owner, or None if free."""
    return _LOCK_STATE["owner"]


def release_heavy_lock(owner: str | None = None) -> None:
    """Release the lock if held by `owner` (or unconditionally if owner is None)."""
    if owner is None or _LOCK_STATE["owner"] == owner:
        _LOCK_STATE["owner"] = None
