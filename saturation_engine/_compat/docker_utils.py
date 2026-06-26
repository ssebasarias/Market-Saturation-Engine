"""
Container orchestration (adapter).

Each heavy pipeline stage ran as its own long-lived container, started and
stopped by the admin control panel. These helpers wrapped the Docker SDK to
start/stop containers, tail logs, and read resource stats.

They are stubbed here so the control views read the same way without shipping
a Docker dependency. Implement them against `docker.from_env()` (or your
orchestrator's API) to drive a real deployment.
"""

from __future__ import annotations


def control_container(name: str, action: str) -> tuple[bool, str]:
    """Start/stop/restart a container by name. Returns (ok, message)."""
    return False, f"docker adapter not configured (would {action} '{name}')"


def get_docker_logs(name: str, tail: int = 200) -> list[str]:
    """Return the last `tail` log lines of a container."""
    return []


def get_container_stats(name: str) -> dict:
    """Return a container's status/resource snapshot, e.g. {'status': 'running'}."""
    return {"status": "unknown"}
