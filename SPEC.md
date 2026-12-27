# context-gate

## Problem
Multi-agent frameworks like LangGraph and AutoGen accumulate conversation history and tool outputs in shared context windows. As agents exchange messages, context grows linearly, quickly exhausting token limits and degrading inference speed. Existing solutions rely on heavy compression or manual routing, lacking a lightweight, role-aware gating layer that filters context before it enters an agent’s window.

## Who it is for
Developers building multi-agent workflows in LangGraph or AutoGen who need to reduce context bloat without rewriting agent orchestration logic or introducing external model calls.

## Scope (v0.1)
A Python package providing a drop-in context gate middleware. It intercepts message streams between agents, applies role-based lexical filters (keyword matching), and passes only relevant context to each agent. Configuration is JSON-driven. Supports LangGraph `StateGraph` and AutoGen `Agent` via adapter wrappers. The method is strictly lexical; it does not understand meaning, intent, or semantics.

## Non-goals
- Semantic or embedding-based context filtering
- Automatic role discovery or dynamic role generation
- Integration with non-LangGraph/AutoGen frameworks
- Context compression, summarization, or token counting
- Runtime network access or external model calls

## Interface
CLI entry point: `context-gate`
- `context-gate filter --config roles.json --input history.json --output filtered.json`
  Applies role-based lexical filters to a conversation history file and writes the result.
- `context-gate validate --config roles.json`
  Validates role definitions and keyword lists against schema constraints.
- `context-gate stats --input history.json --output filtered.json`
  Prints message reduction metrics and matched keyword counts per role by comparing input and output files.

## Layout
```
context_gate/
├── __init__.py
├── gate.py          # Core lexical filtering logic
├── adapters/
│   ├── langgraph.py
│   └── autogen.py
├── cli.py
└── config.py
tests/
├── fixtures/
│   ├── roles.json
│   └── history.json
└── test_gate.py
pyproject.toml
README.md
```

## Fixtures
All JSON fixtures use standard JSON formatting.
- `roles.json`: `{"<role_name>": {"keywords": ["<string>", ...]}, ...}`
- `history.json`: `{"messages": [{"role": "<string>", "content": "<string>"}, ...]}`
- `filtered.json`: Same schema as `history.json`, containing only messages that passed the lexical filter.

## Tests
1. Input: `history.json` contains `{"messages": [{"role": "researcher", "content": "analyze the dataset"}]}`. `roles.json` contains `{"researcher": {"keywords": ["dataset"]}}`. Expected: `filter` outputs `filtered.json` containing the message because "dataset" matches the researcher keyword list.
2. Input: `history.json` contains `{"messages": [{"role": "coder", "content": "deploy the server"}]}`. `roles.json` contains `{"coder": {"keywords": ["code", "function", "test"]}}`. Expected: `filter` outputs `filtered.json` excluding the message because neither "deploy" nor "server" matches the coder keyword list.
3. Input: `roles.json` contains `{"coder": {"keywords": ["code", "function", "test"]}}`. Expected: `validate` exits with code 0 and prints "Valid configuration".
4. Input: `roles.json` contains `{"coder": {"keywords": []}}`. Expected: `validate` exits with code 1 and prints "Keywords list cannot be empty".
5. Input: `history.json` contains `{"messages": [{"role": "coder", "content": "write a function"}, {"role": "coder", "content": "deploy the server"}]}`. `roles.json` contains `{"coder": {"keywords": ["function"]}}`. Expected: `stats` prints `matched: 1, filtered: 1`.
6. Input: `history.json` contains `{"messages": [{"role": "reviewer", "content": "check the code structure"}]}`. `roles.json` contains `{"reviewer": {"keywords": ["code"]}}`. Expected: `filter` outputs `filtered.json` containing the message because "code" matches the reviewer keyword list.
7. Input: `history.json` contains `{"messages": [{"role": "coder", "content": ""}]}`. `roles.json` contains `{"coder": {"keywords": ["code", "function", "test"]}}`. Expected: `filter` outputs `filtered.json` excluding the message because empty content yields no keyword matches.
8. Input: `history.json` contains `{"messages": [{"role": "researcher", "content": "query the database"}]}`. `roles.json` contains `{"researcher": {"keywords": ["dataset"]}}`. Expected: `filter` outputs `filtered.json` excluding the message because "query" and "database" are not in the researcher keyword list.

## Difference from existing projects
- `vospr/context-engineering-template` uses a stateless dispatcher and blind review but lacks role-based context gating.
- `pickleshell/next-level-agent` implements risk-based routing and model pools but does not filter context windows.
- `LoadingBFX/research-synth-mcp` relies on MCP for tool collaboration without context gating.
- `harshaygadekar/role-based-context-compression` focuses on a Retriever→Reasoner→Verifier pipeline with compression, not a drop-in middleware for LangGraph/AutoGen.
- `BrooksIan/RCREfficientRouting` is a Cloudera prototype for workflow routing, not a Python package for context window management.
This project remains distinct by providing a lightweight, JSON-configured lexical filter that plugs directly into LangGraph state graphs and AutoGen agent loops without requiring pipeline restructuring or compression algorithms.

## Risks and open questions
- Lexical matching may miss semantically relevant context; this is intentional for v0.1 to keep the package offline and dependency-light.
- The JSON message schema used in tests (`{"messages": [{"role": "...", "content": "..."}]}`) is a simplified test fixture format, not a standard LangGraph/AutoGen format. Adapters will handle conversion.
- LangGraph and AutoGen APIs evolve rapidly; adapter wrappers may require minor updates per framework release.
- No built-in token counting; reduction metrics are message counts, not token counts.

## License
MIT

## Review notes
- Test 5: Updated `stats` CLI signature to accept both `--input` and `--output` so reduction metrics (`matched: 1, filtered: 1`) are achievable from the stated input alone.
- Test 7: Changed expected output to exclude the message, as empty content cannot match any lexical keywords, making the original "empty list entry" claim logically inconsistent with a filter.
- Tests 1, 2, 5, 6, 7, 8: Explicitly included the required `roles.json` fixture content within each test to ensure they are self-contained and verifiable against the stated input.
- Fixtures section: Added explicit JSON schema definitions for `roles.json`, `history.json`, and `filtered.json` to guarantee real, parseable formats and align test expectations.
- Interface: Clarified `stats` description to match the updated dual-input signature and ensure claims about "message reduction metrics" are achievable.
- All other claims, scope boundaries, and non-goals were verified as consistent with a strictly lexical, offline, JSON-configured filtering method.
