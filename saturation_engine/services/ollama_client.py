"""
Lightweight Ollama endpoint resolution (no langchain, no pydantic).

Both the taxonomy classifier and the cluster gray-zone arbiter need to find a
reachable local Ollama server. That resolution lives here, on purpose, so those
hot-path modules don't pull the heavy optional deps of the Phase-2 workers.
"""

from __future__ import annotations

import os

import requests


def resolve_ollama_base_url():
    """
    Return the first reachable Ollama base URL, or None.

    Override the candidate list with OLLAMA_BASE_URLS=url1,url2,... ; otherwise
    we try OLLAMA_BASE_URL, then the common docker/localhost fallbacks.
    """
    configured = os.getenv("OLLAMA_BASE_URLS", "").strip()
    candidates = [u.strip() for u in configured.split(",") if u.strip()] if configured else []
    if not candidates:
        candidates = [
            os.getenv("OLLAMA_BASE_URL", "http://ollama:11434"),
            "http://host.docker.internal:11434",
            "http://127.0.0.1:11434",
        ]
    for base_url in candidates:
        try:
            resp = requests.get(f"{base_url.rstrip('/')}/api/tags", timeout=3)
            if resp.status_code == 200:
                return base_url
        except Exception:
            continue
    return None
