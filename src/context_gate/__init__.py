"""context-gate: a role-aware lexical context gate for multi-agent workflows.

The package is strictly lexical: it matches keywords against message content
and never calls a model, an embedding service, or the network.
"""

from .config import ConfigError, load_roles, load_history, validate_roles, validate_history
from .gate import (
    compute_stats,
    filter_history,
    filter_messages,
    matched_keywords,
    message_matches,
)

__all__ = [
    "ConfigError",
    "load_roles",
    "load_history",
    "validate_roles",
    "validate_history",
    "compute_stats",
    "filter_history",
    "filter_messages",
    "matched_keywords",
    "message_matches",
    "__version__",
]

__version__ = "0.1.0"
