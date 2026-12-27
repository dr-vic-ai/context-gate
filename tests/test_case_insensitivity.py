"""Tests for case‑insensitive matching and word‑boundary handling."""

from __future__ import annotations

import json
from pathlib import Path

from context_gate.cli import main


def _write(path: Path, payload: object) -> Path:
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return path


def _read(path: Path) -> object:
    return json.loads(path.read_text(encoding="utf-8"))


def test_case_insensitive_matching_keeps_message(tmp_path):
    # Keyword lower‑case, content mixed case
    roles = _write(tmp_path / "roles.json", {"researcher": {"keywords": ["database"]}})
    history = _write(
        tmp_path / "history.json",
        {"messages": [{"role": "researcher", "content": "Query The Database"}]},
    )
    output = tmp_path / "filtered.json"

    code = main(["filter", "--config", str(roles), "--input", str(history), "--output", str(output)])
    assert code == 0
    assert _read(output) == {
        "messages": [{"role": "researcher", "content": "Query The Database"}]
    }


def test_word_boundary_respects_exact_word(tmp_path):
    # Keyword should not match when it appears as a substring of a longer word
    roles = _write(tmp_path / "roles.json", {"researcher": {"keywords": ["database"]}})
    history = _write(
        tmp_path / "history.json",
        {"messages": [{"role": "researcher", "content": "the databases are fine"}]},
    )
    output = tmp_path / "filtered.json"

    code = main(["filter", "--config", str(roles), "--input", str(history), "--output", str(output)])
    assert code == 0
    # No match because "databases" is not the exact word "database"
    assert _read(output) == {"messages": []}
