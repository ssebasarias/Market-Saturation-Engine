"""Tiny text helpers for the concept-v2 stage.

Deliberately local and dependency-free: the shared normalizer from
``feat/data-hygiene`` (``title_clean`` / ``title_core``) is not merged yet. The
orchestrator will switch :func:`dedup_key` to it later; until then the key is
conservative (only case, accents, punctuation and whitespace are folded), so two
listings share a key only when their titles are the same words in the same
order. Colour / size words are *kept*: "JOGGER NEGRO S" and "JOGGER NEGRO L"
are different keys (their concept is the same, but their variant attributes
are not, and the LLM output of the representative is copied verbatim).
"""

from __future__ import annotations

import html
import re
import unicodedata
from typing import Any, Iterable

_NON_ALNUM = re.compile(r"[^0-9a-z]+")
_SCRIPT_STYLE = re.compile(r"<(script|style)\b[^>]*>.*?</\1\s*>", re.IGNORECASE | re.DOTALL)
_TAG = re.compile(r"<[^>]+>")
_WS = re.compile(r"\s+")


def _fold_accents(text: str) -> str:
    decomposed = unicodedata.normalize("NFKD", text)
    return "".join(ch for ch in decomposed if not unicodedata.combining(ch))


def dedup_key(title: str | None) -> str:
    """Grouping key for "same listing title": NFKC, casefold, no accents, no punctuation."""
    if not title:
        return ""
    text = unicodedata.normalize("NFKC", str(title)).casefold()
    text = _fold_accents(text)
    text = _NON_ALNUM.sub(" ", text)
    return " ".join(text.split())


def strip_html(value: str | None) -> str:
    """Plain text from a (Dropi) HTML description: no tags, entities decoded, one space."""
    if not value:
        return ""
    text = _SCRIPT_STYLE.sub(" ", str(value))
    text = _TAG.sub(" ", text)
    text = html.unescape(text)
    return _WS.sub(" ", text).strip()


def product_categories(raw_data: Any) -> list[str]:
    """Distinct marketplace category names from ``raw_data['categories']`` (order kept)."""
    if not isinstance(raw_data, dict):
        return []
    cats = raw_data.get("categories")
    if not isinstance(cats, list):
        return []
    out: list[str] = []
    for cat in cats:
        name = cat.get("name") if isinstance(cat, dict) else None
        if isinstance(name, str) and name.strip() and name.strip() not in out:
            out.append(name.strip())
    return out


def format_variations(variations: Any, max_axes: int = 4, max_values: int = 6) -> str:
    """Summarise Dropi variations as ``"Color: Negro, Azul; Talla: S"``.

    Axes are matched case-insensitively (first spelling wins); values are de-duplicated
    case-insensitively and capped so the prompt stays short.
    """
    if not isinstance(variations, list):
        return ""
    axes: dict[str, tuple[str, list[str]]] = {}
    for variation in variations:
        if not isinstance(variation, dict):
            continue
        values: Iterable[Any] = variation.get("attribute_values") or []
        for attr in values:
            if not isinstance(attr, dict):
                continue
            name = str(attr.get("attribute_name") or "").strip()
            value = str(attr.get("value") or "").strip()
            if not name or not value:
                continue
            key = name.casefold()
            if key not in axes:
                if len(axes) >= max_axes:
                    continue
                axes[key] = (name, [])
            seen = axes[key][1]
            if value.casefold() not in {v.casefold() for v in seen} and len(seen) < max_values:
                seen.append(value)
    return "; ".join(f"{name}: {', '.join(vals)}" for name, vals in axes.values() if vals)
