"""Core lexical filtering logic.

Matching is strictly lexical: a keyword matches when it appears as a
whole word (case-insensitively) in the message content. No semantics,
no embeddings, no token counting.
"""

from __future__ import annotations

import re
from typing import Any, Iterable, Mapping, Sequence

__all__ = [
    "matched_keywords",
    "message_matches",
    "filter_messages",
    "filter_history",
    "compute_stats",
]

_WORD_CACHE: dict[str, re.Pattern[str]] = {}


def _keyword_pattern(keyword: str) -> re.Pattern[str]:
    """Compile (and cache) a case‑insensitive whole‑word pattern."""
    key = keyword.strip().lower()
    pattern = _WORD_CACHE.get(key)
    if pattern is None:
        # Use IGNORECASE to make matching case‑insensitive while still respecting word boundaries.
        pattern = re.compile(r"\b" + re.escape(key) + r"\b", flags=re.IGNORECASE)
        _WORD_CACHE[key] = pattern
    return pattern


def matched_keywords(content: str, keywords: Iterable[str]) -> list[str]:
    """Return the keywords from ``keywords`` that occur in ``content``."""
    if not isinstance(content, str) or not content:
        return []
    found: list[str] = []
    for keyword in keywords:
        if not isinstance(keyword, str) or not keyword.strip():
            continue
        if _keyword_pattern(keyword).search(content):
            found.append(keyword)
    return found


def message_matches(message: Mapping[str, Any], keywords: Sequence[str]) -> bool:
    """Return True when ``message`` content matches any of ``keywords``."""
    if not keywords:
        return False
    content = message.get("content") if isinstance(message, Mapping) else None
    return bool(matched_keywords(content or "", keywords))


def _role_keywords(roles: Mapping[str, Sequence[str]], role: Any) -> list[str]:
    if not isinstance(role, str):
        return []
    keywords = roles.get(role)
    if not keywords:
        return []
    return list(keywords)


def filter_messages(
    messages: Iterable[Mapping[str, Any]], roles: Mapping[str, Sequence[str]]
) -> list[dict[str, str]]:
    """Keep only messages whose role has a keyword match in their content.

    Messages from roles that are not defined in ``roles`` are dropped, because
    no keyword list exists for them.
    """
    kept: list[dict[str, str]] = []
    for message in messages:
        if not isinstance(message, Mapping):
            continue
        role = message.get("role")
        content = message.get("content")
        if not isinstance(role, str) or not isinstance(content, str):
            continue
        if message_matches({"role": role, "content": content}, _role_keywords(roles, role)):
            kept.append({"role": role, "content": content})
    return kept


def filter_history(
    history: Mapping[str, Any], roles: Mapping[str, Sequence[str]]
) -> dict[str, list[dict[str, str]]]:
    """Filter a ``{"messages": [...]}`` history document."""
    messages = history.get("messages", []) if isinstance(history, Mapping) else []
    return {"messages": filter_messages(messages, roles)}


def compute_stats(
    input_history: Mapping[str, Any],
    output_history: Mapping[str, Any],
    roles: Mapping[str, Sequence[str]],
) -> dict[str, Any]:
    """Compare an input history with a filtered output history.

    Returns message counts, reduction ratio and per‑role matched keyword counts.
    """
    input_messages = input_history.get("messages", []) if isinstance(input_history, Mapping) else []
    output_messages = (
        output_history.get("messages", []) if isinstance(output_history, Mapping) else []
    )

    matched = 0
    per_role: dict[str, dict[str, int]] = {}
    for message in input_messages:
        if not isinstance(message, Mapping):
            continue
        role = message.get("role")
        content = message.get("content")
        if not isinstance(role, str) or not isinstance(content, str):
            continue
        hits = matched_keywords(content, _role_keywords(roles, role))
        if not hits:
            continue
        matched += 1
        role_stats = per_role.setdefault(role, {})
        for keyword in hits:
            role_stats[keyword] = role_stats.get(keyword, 0) + 1

    input_count = len(input_messages)
    output_count = len(output_messages)
    reduction = 0.0 if input_count == 0 else (input_count - output_count) / input_count
    return {
        "matched": matched,
        "filtered": output_count,
        "input_messages": input_count,
        "output_messages": output_count,
        "reduction": reduction,
        "per_role": per_role,
    }
