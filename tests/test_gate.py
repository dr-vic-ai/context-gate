"""Spec tests 1-8 for the context-gate CLI."""

from __future__ import annotations

import json
from pathlib import Path

from context_gate.cli import main


def _write(path: Path, payload: object) -> Path:
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return path


def _read(path: Path) -> object:
    return json.loads(path.read_text(encoding="utf-8"))


def test_01_filter_keeps_matching_message(tmp_path, capsys):
    roles = _write(tmp_path / "roles.json", {"researcher": {"keywords": ["dataset"]}})
    history = _write(
        tmp_path / "history.json",
        {"messages": [{"role": "researcher", "content": "analyze the dataset"}]},
    )
    output = tmp_path / "filtered.json"

    code = main(["filter", "--config", str(roles), "--input", str(history), "--output", str(output)])

    assert code == 0
    assert _read(output) == {
        "messages": [{"role": "researcher", "content": "analyze the dataset"}]
    }


def test_02_filter_drops_non_matching_message(tmp_path):
    roles = _write(
        tmp_path / "roles.json", {"coder": {"keywords": ["code", "function", "test"]}}
    )
    history = _write(
        tmp_path / "history.json",
        {"messages": [{"role": "coder", "content": "deploy the server"}]},
    )
    output = tmp_path / "filtered.json"

    code = main(["filter", "--config", str(roles), "--input", str(history), "--output", str(output)])

    assert code == 0
    assert _read(output) == {"messages": []}


def test_03_validate_accepts_good_config(tmp_path, capsys):
    roles = _write(
        tmp_path / "roles.json", {"coder": {"keywords": ["code", "function", "test"]}}
    )

    code = main(["validate", "--config", str(roles)])

    assert code == 0
    assert "Valid configuration" in capsys.readouterr().out


def test_04_validate_rejects_empty_keywords(tmp_path, capsys):
    roles = _write(tmp_path / "roles.json", {"coder": {"keywords": []}})

    code = main(["validate", "--config", str(roles)])

    assert code == 1
    assert "Keywords list cannot be empty" in capsys.readouterr().out


def test_05_stats_reports_reduction(tmp_path, capsys):
    roles = _write(tmp_path / "roles.json", {"coder": {"keywords": ["function"]}})
    history = _write(
        tmp_path / "history.json",
        {
            "messages": [
                {"role": "coder", "content": "write a function"},
                {"role": "coder", "content": "deploy the server"},
            ]
        },
    )
    output = tmp_path / "filtered.json"

    assert main(["filter", "--config", str(roles), "--input", str(history), "--output", str(output)]) == 0
    capsys.readouterr()

    code = main(["stats", "--config", str(roles), "--input", str(history), "--output", str(output)])

    assert code == 0
    assert "matched: 1, filtered: 1" in capsys.readouterr().out


def test_06_filter_keeps_reviewer_message(tmp_path):
    roles = _write(tmp_path / "roles.json", {"reviewer": {"keywords": ["code"]}})
    history = _write(
        tmp_path / "history.json",
        {"messages": [{"role": "reviewer", "content": "check the code structure"}]},
    )
    output = tmp_path / "filtered.json"

    code = main(["filter", "--config", str(roles), "--input", str(history), "--output", str(output)])

    assert code == 0
    assert _read(output) == {
        "messages": [{"role": "reviewer", "content": "check the code structure"}]
    }


def test_07_filter_drops_empty_content(tmp_path):
    roles = _write(
        tmp_path / "roles.json", {"coder": {"keywords": ["code", "function", "test"]}}
    )
    history = _write(
        tmp_path / "history.json", {"messages": [{"role": "coder", "content": ""}]}
    )
    output = tmp_path / "filtered.json"

    code = main(["filter", "--config", str(roles), "--input", str(history), "--output", str(output)])

    assert code == 0
    assert _read(output) == {"messages": []}


def test_08_filter_drops_unrelated_role_content(tmp_path):
    roles = _write(tmp_path / "roles.json", {"researcher": {"keywords": ["dataset"]}})
    history = _write(
        tmp_path / "history.json",
        {"messages": [{"role": "researcher", "content": "query the database"}]},
    )
    output = tmp_path / "filtered.json"

    code = main(["filter", "--config", str(roles), "--input", str(history), "--output", str(output)])

    assert code == 0
    assert _read(output) == {"messages": []}
