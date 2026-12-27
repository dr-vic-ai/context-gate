"""LangGraph adapter: gate a StateGraph state before it reaches an agent node."""

from __future__ import annotations

from typing import Any, Callable, Mapping, Sequence

from ..config import load_roles
from ..gate import filter_messages

__all__ = ["gate_state", "LangGraphContextGate"]


def gate_state(
    state: Mapping[str, Any], roles: Mapping[str, Sequence[str]]
) -> dict[str, Any]:
    """Return a copy of ``state`` whose ``messages`` list has been filtered."""
    messages = state.get("messages", []) if isinstance(state, Mapping) else []
    new_state = dict(state) if isinstance(state, Mapping) else {}
    new_state["messages"] = filter_messages(messages, roles)
    return new_state


class LangGraphContextGate:
    """Callable gate usable directly as a LangGraph node function.

    Example::

        graph = StateGraph(State)
        gate = LangGraphContextGate.from_file("roles.json")
        graph.add_node("gate", gate)
    """

    def __init__(self, roles: Mapping[str, Sequence[str]]) -> None:
        self.roles = dict(roles)

    @classmethod
    def from_file(cls, path: str) -> "LangGraphContextGate":
        return cls(load_roles(path))

    def __call__(self, state: Mapping[str, Any]) -> dict[str, Any]:
        return gate_state(state, self.roles)

    def as_node(self) -> Callable[[Mapping[str, Any]], dict[str, Any]]:
        """Return the callable form expected by ``StateGraph.add_node``."""
        return self
