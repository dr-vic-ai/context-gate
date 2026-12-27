"""JSON configuration loading and schema validation for context-gate."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

__all__ = [
    "ConfigError",
    "load_json",
    "load_roles",
    "load_history",
    "normalize_roles",
    "validate_roles",
    "validate_history",
]


class ConfigError(ValueError):
    """Raised when a JSON configuration or history file is invalid."""


def load_json(path: str | Path) -> Any:
    """Read and parse a JSON file, raising :class:`ConfigError` on failure."""
    file_path = Path(path)
    try:
        raw = file_path.read_text(encoding="utf-8")
    except OSError as exc:  # pragma: no cover - filesystem level failure
        raise ConfigError(f"Cannot read '{file_path}': {exc}") from exc
    try:
        return json.loads(raw)
    except json.JSONDecodeError as exc:
        raise ConfigError(f"Invalid JSON in '{file_path}': {exc}") from exc


def validate_roles(data: Any) -> list[str]:
    """Return a list of human readable schema violations for a roles document.

    An empty list means the document is valid.
    """
    errors: list[str] = []
    if not isinstance(data, dict):
        return [
            "Configuration root must be a JSON object mapping role names to definitions"
        ]
    if not data:
        errors.append("Configuration must define at least one role")
    for role, spec in data.items():
        if not isinstance(role, str) or not role.strip():
            errors.append("Role names must be non-empty strings")
            continue
        if not isinstance(spec, dict):
            errors.append(f"Role '{role}': definition must be an object with a 'keywords' list")
            continue
        if "keywords" not in spec:
            errors.append(f"Role '{role}': missing required 'keywords' list")
            continue
        keywords = spec["keywords"]
        if not isinstance(keywords, list):
            errors.append(f"Role '{role}': 'keywords' must be a list")
            continue
        if not keywords:
            errors.append(f"Role '{role}': Keywords list cannot be empty")
            continue
        for keyword in keywords:
            if not isinstance(keyword, str) or not keyword.strip():
                errors.append(f"Role '{role}': keywords must be non-empty strings")
                break
    return errors


def normalize_roles(data: Any) -> dict[str, list[str]]:
    """Validate a roles document and return ``{role: [keywords...]}``."""
    errors = validate_roles(data)
    if errors:
        raise ConfigError("; ".join(errors))
    return {role: [str(k) for k in spec["keywords"]] for role, spec in data.items()}


def load_roles(path: str | Path) -> dict[str, list[str]]:
    """Load and validate a roles JSON file."""
    return normalize_roles(load_json(path))


def validate_history(data: Any) -> list[str]:
    """Return a list of schema violations for a history document."""
    errors: list[str] = []
    if not isinstance(data, dict):
        return ["History root must be a JSON object with a 'messages' list"]
    if "messages" not in data:
        return ["History is missing a 'messages' list"]
    messages = data["messages"]
    if not isinstance(messages, list):
        return ["'messages' must be a list"]
    for index, message in enumerate(messages):
        if not isinstance(message, dict):
            errors.append(f"messages[{index}]: must be an object")
            continue
        for field in ("role", "content"):
            if field not in message:
                errors.append(f"messages[{index}]: missing '{field}'")
            elif not isinstance(message[field], str):
                errors.append(f"messages[{index}]: '{field}' must be a string")
    return errors


def load_history(path: str | Path) -> dict[str, list[dict[str, str]]]:
    """Load and validate a history JSON file."""
    data = load_json(path)
    errors = validate_history(data)
    if errors:
        raise ConfigError("; ".join(errors))
    return {"messages": [dict(m) for m in data["messages"]]}
