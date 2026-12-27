"""AutoGen adapter: filter messages before they enter an agent's context."""

from __future__ import annotations

from typing import Any, Mapping, Sequence

from ..config import load_roles
from ..gate import filter_messages, matched_keywords

__all__ = ["AutoGenContextGate"]


class AutoGenContextGate:
    """Lexical gate for AutoGen style message streams.

    ``filter_messages`` trims a whole stream, ``should_forward`` decides about a
    single incoming message, and ``wrap`` returns a thin proxy that filters
    messages before delegating to another agent object.
    """

    def __init__(self, roles: Mapping[str, Sequence[str]]) -> None:
        self.roles = dict(roles)

    @classmethod
    def from_file(cls, path: str) -> "AutoGenContextGate":
        return cls(load_roles(path))

    def filter_messages(self, messages: Sequence[Mapping[str, Any]]) -> list[dict[str, str]]:
        return filter_messages(messages, self.roles)

    def should_forward(self, message: Mapping[str, Any]) -> bool:
        role = message.get("role") if isinstance(message, Mapping) else None
        content = message.get("content") if isinstance(message, Mapping) else None
        if not isinstance(role, str) or not isinstance(content, str):
            return False
        return bool(matched_keywords(content, self.roles.get(role, [])))

    def wrap(self, agent: Any) -> "GatedAgentProxy":
        """Wrap ``agent`` so incoming messages are gated before delegation."""
        return GatedAgentProxy(agent, self)


class GatedAgentProxy:
    """Proxy that filters a message list, then forwards to the wrapped agent."""

    def __init__(self, agent: Any, gate: AutoGenContextGate) -> None:
        self._agent = agent
        self._gate = gate

    def run(self, messages: Sequence[Mapping[str, Any]]) -> Any:
        return self._agent.run(self._gate.filter_messages(messages))

    def __getattr__(self, name: str) -> Any:
        return getattr(self._agent, name)
