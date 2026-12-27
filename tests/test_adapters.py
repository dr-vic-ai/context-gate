"""Adapter smoke tests (not part of the numbered spec tests)."""

from __future__ import annotations

from context_gate.adapters import AutoGenContextGate, LangGraphContextGate, gate_state


def test_langgraph_adapter_filters_state():
    gate = LangGraphContextGate({"coder": ["function"]})
    state = {
        "messages": [
            {"role": "coder", "content": "write a function"},
            {"role": "coder", "content": "deploy the server"},
        ],
        "other": "kept",
    }

    result = gate(state)

    assert result["messages"] == [{"role": "coder", "content": "write a function"}]
    assert result["other"] == "kept"
    assert gate_state(state, {"coder": ["function"]}) == result


def test_autogen_adapter_filters_and_wraps():
    gate = AutoGenContextGate({"reviewer": ["code"]})
    messages = [
        {"role": "reviewer", "content": "check the code structure"},
        {"role": "reviewer", "content": "ship it"},
    ]

    assert gate.filter_messages(messages) == [
        {"role": "reviewer", "content": "check the code structure"}
    ]
    assert gate.should_forward({"role": "reviewer", "content": "check the code"}) is True
    assert gate.should_forward({"role": "reviewer", "content": "ship it"}) is False

    class EchoAgent:
        def run(self, msgs):
            return msgs

    proxy = gate.wrap(EchoAgent())
    assert proxy.run(messages) == [{"role": "reviewer", "content": "check the code structure"}]
