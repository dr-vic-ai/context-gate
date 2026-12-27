"""Command line interface for context-gate."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Sequence

from .config import ConfigError, load_history, load_json, load_roles, validate_roles
from .gate import compute_stats, filter_history

__all__ = ["main", "build_parser"]


def _write_json(path: str | Path, payload: object) -> None:
    Path(path).write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")


def _cmd_filter(args: argparse.Namespace) -> int:
    roles = load_roles(args.config)
    history = load_history(args.input)
    filtered = filter_history(history, roles)
    _write_json(args.output, filtered)
    print(
        f"filtered: {len(filtered['messages'])}/{len(history['messages'])} messages "
        f"-> {args.output}"
    )
    return 0


def _cmd_validate(args: argparse.Namespace) -> int:
    data = load_json(args.config)
    errors = validate_roles(data)
    if errors:
        for error in errors:
            print(error)
        return 1
    print("Valid configuration")
    return 0


def _cmd_stats(args: argparse.Namespace) -> int:
    roles = load_roles(args.config)
    input_history = load_history(args.input)
    output_history = load_history(args.output)
    stats = compute_stats(input_history, output_history, roles)
    print(f"matched: {stats['matched']}, filtered: {stats['filtered']}")
    print(f"input messages: {stats['input_messages']}")
    print(f"output messages: {stats['output_messages']}")
    print(f"reduction: {stats['reduction'] * 100:.1f}%")
    if stats["per_role"]:
        print("matched keywords by role:")
        for role in sorted(stats["per_role"]):
            keywords = stats["per_role"][role]
            rendered = ", ".join(f"{k} x{v}" for k, v in sorted(keywords.items()))
            print(f"  {role}: {rendered}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="context-gate",
        description="Role-aware lexical filtering for multi-agent conversation context.",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    p_filter = subparsers.add_parser(
        "filter", help="Apply role-based lexical filters to a conversation history."
    )
    p_filter.add_argument("--config", required=True, help="Path to roles.json")
    p_filter.add_argument("--input", required=True, help="Path to history.json")
    p_filter.add_argument("--output", required=True, help="Path for filtered.json")
    p_filter.set_defaults(handler=_cmd_filter)

    p_validate = subparsers.add_parser(
        "validate", help="Validate role definitions and keyword lists."
    )
    p_validate.add_argument("--config", required=True, help="Path to roles.json")
    p_validate.set_defaults(handler=_cmd_validate)

    p_stats = subparsers.add_parser(
        "stats", help="Print reduction metrics by comparing input and output files."
    )
    p_stats.add_argument("--config", required=True, help="Path to roles.json")
    p_stats.add_argument("--input", required=True, help="Path to history.json")
    p_stats.add_argument("--output", required=True, help="Path to filtered.json")
    p_stats.set_defaults(handler=_cmd_stats)

    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(list(argv) if argv is not None else None)
    try:
        return int(args.handler(args))
    except ConfigError as exc:
        print(str(exc))
        return 1


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
