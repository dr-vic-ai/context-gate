"""Framework adapters for context-gate.

The adapters are duck-typed: they operate on plain ``{"role": ..., "content": ...}``
message dictionaries so they work with LangGraph state graphs and AutoGen agent
loops without importing those frameworks at package import time.
"""

from .autogen import AutoGenContextGate
from .langgraph import LangGraphContextGate, gate_state

__all__ = ["AutoGenContextGate", "LangGraphContextGate", "gate_state"]
