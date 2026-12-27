# context-gate

`context-gate` is a small, offline Python package that filters multi-agent conversation history by role using plain keyword matching. It reads a `roles.json` file that maps role names to keyword lists, reads a `history.json` file of `{"role", "content"}` messages, and keeps only the messages whose content contains a whole-word keyword from that message's own role. There are no model calls, no embeddings, no network access and no compression — the whole pipeline is lexical, JSON-driven and exposed both as a `context-gate` CLI (`filter`, `validate`, `stats`) and as a Python API with duck-typed LangGraph and AutoGen adapters.

## How it works

```mermaid
flowchart TD
    R["roles.json"] --> LJ["config.load_json"]
    LJ --> VR["config.validate_roles"]
    VR -->|"violations"| VE["print each violation, exit 1"]
    VR -->|"no violations"| CMD{"subcommand"}
    H["history.json"] --> LH["config.load_history"]
    LH --> CMD
    CMD -->|"validate"| OK["print 'Valid configuration', exit 0"]
    CMD -->|"filter"| FH["gate.filter_history"]
    FH --> FM["gate.filter_messages, message by message"]
    FM --> RW{"role present in roles.json?"}
    RW -->|"no"| DROP["drop message"]
    RW -->|"yes"| MK["gate.matched_keywords, whole-word search"]
    MK -->|"no hit"| DROP
    MK -->|"hit"| KEEP["keep {role, content}"]
    KEEP --> OUT["write filtered.json, indent 2"]
    DROP --> OUT
    CMD -->|"stats"| CS["gate.compute_stats"]
    OUT --> CS
    CS --> STDOUT["print matched / filtered / reduction / per-role keywords"]
    FM -.-> AD["adapters: LangGraphContextGate, AutoGenContextGate"]
```

| Module | What it does |
| --- | --- |
| `src/context_gate/__init__.py` | Re-exports the public API (`load_roles`, `load_history`, `validate_roles`, `validate_history`, `filter_history`, `filter_messages`, `matched_keywords`, `message_matches`, `compute_stats`, `ConfigError`) and defines `__version__`. |
| `src/context_gate/config.py` | Reads and parses JSON, raising `ConfigError` on missing files or bad JSON; `validate_roles` collects schema violations for a roles document; `normalize_roles` turns a valid document into `{role: [keywords]}`; `validate_history` checks the `{"messages": [...]}` shape. |
| `src/context_gate/gate.py` | Core filtering. `_keyword_pattern` compiles and caches `\b<keyword>\b` patterns; `matched_keywords` returns the keywords found in a string; `filter_messages` / `filter_history` keep matching messages; `compute_stats` compares an input and an output history. |
| `src/context_gate/cli.py` | `argparse` CLI with `filter`, `validate` and `stats` subcommands, JSON output writing, and `ConfigError` handling that prints the message and returns exit code 1. |
| `src/context_gate/adapters/langgraph.py` | `gate_state(state, roles)` returns a copy of a state dict with `messages` replaced by the filtered list; `LangGraphContextGate` wraps it as a callable node (`__call__`, `from_file`, `as_node`). |
| `src/context_gate/adapters/autogen.py` | `AutoGenContextGate` offers `filter_messages`, `should_forward` and `wrap`; `wrap` returns a `GatedAgentProxy` whose `run` filters the message list before delegating, and which forwards any other attribute to the wrapped agent. |
| `tests/fixtures/roles.json`, `tests/fixtures/history.json` | Sample role definitions and a three-message history used by the test suite. |

## Usage

```bash
# Apply role-based lexical filters and write the result
context-gate filter --config roles.json --input history.json --output filtered.json

# Check a roles file against the schema constraints
context-gate validate --config roles.json

# Compare an input history with a filtered output and print reduction metrics
context-gate stats --config roles.json --input history.json --output filtered.json
```

The same functionality is available from Python:

```python
from context_gate import filter_history, load_roles
from context_gate.adapters import LangGraphContextGate, AutoGenContextGate

roles = load_roles("roles.json")
filtered = filter_history({"messages": [{"role": "coder", "content": "write a function"}]}, roles)

graph.add_node("context_gate", LangGraphContextGate(roles))   # gate(state) -> state copy
AutoGenContextGate(roles).wrap(my_agent).run(messages)        # filters, then delegates
```

| Command | Option | Required | Meaning |
| --- | --- | --- | --- |
| `filter` | `--config` | yes | Path to the roles file (`{role: {"keywords": [...]}}`). |
| `filter` | `--input` | yes | Path to the history file (`{"messages": [{"role", "content"}]}`). |
| `filter` | `--output` | yes | Path written with the surviving messages, JSON with indent 2 and a trailing newline. |
| `validate` | `--config` | yes | Path to the roles file; prints `Valid configuration` and exits 0, or prints each violation and exits 1. |
| `stats` | `--config` | yes | Roles file used to recompute keyword hits per role. |
| `stats` | `--input` | yes | The original, unfiltered history. |
| `stats` | `--output` | yes | The filtered history whose message count is reported. |

Exit codes: `0` on success, `1` for schema violations, invalid JSON, unreadable files or malformed history documents.

## Example

```
$ cat roles.json
{
  "researcher": {"keywords": ["dataset", "analyze", "query"]},
  "coder":      {"keywords": ["code", "function", "test"]},
  "reviewer":   {"keywords": ["code", "structure"]}
}

$ cat history.json
{
  "messages": [
    {"role": "researcher", "content": "analyze the dataset"},
    {"role": "coder",      "content": "write a function for the dataset loader"},
    {"role": "coder",      "content": "deploy the server"}
  ]
}

$ context-gate validate --config roles.json
Valid configuration

$ context-gate filter --config roles.json --input history.json --output filtered.json
filtered: 2/3 messages -> filtered.json

$ cat filtered.json
{
  "messages": [
    {"role": "researcher", "content": "analyze the dataset"},
    {"role": "coder", "content": "write a function for the dataset loader"}
  ]
}

$ context-gate stats --config roles.json --input history.json --output filtered.json
matched: 2, filtered: 2
input messages: 3
output messages: 2
reduction: 33.3%
matched keywords by role:
  coder: function x1
  researcher: analyze x1, dataset x1

$ printf '{"coder": {"keywords": []}}' > bad.json
$ context-gate validate --config bad.json; echo "exit=$?"
Role 'coder': Keywords list cannot be empty
exit=1
```

## Limitations

- **Matching is case-sensitive, despite the documentation.** `_keyword_pattern` lowercases and strips the *keyword* but compiles the pattern without `re.IGNORECASE`, and `matched_keywords` searches the content as-is. A message containing `"Dataset"` will not match the keyword `dataset`. The module docstring and the shipped README both claim case-insensitive matching; the code does not implement it.
- Roles that are not declared in `roles.json` are dropped silently, with no warning or log line, because no keyword list exists for them.
- Messages that are not objects, or whose `role`/`content` fields are missing or not strings, are dropped silently by `filter_messages`.
- `stats` recomputes keyword hits from the input file and counts messages from the output file independently; it never checks that the output was actually produced by `filter`, so the reported numbers can disagree if the two files come from different runs.
- `stats` requires `--config`, an argument that the original interface description did not list; it is needed for the per-role keyword breakdown.
- The adapters are duck-typed over plain `{"role": ..., "content": ...}` dictionaries. Real LangGraph and AutoGen message objects are not mappings with string fields, so `filter_messages` would drop them; no conversion layer between framework message types and this fixture schema exists.
- There is no token counting or compression: reduction is a ratio of message counts only.
- Matching is whole-word with no stemming or lemmatization, so `function` does not match `functions`.
- `validate_history` exists in the library but no CLI subcommand exposes it; `validate` only checks roles files.
- `requirements.txt` contains a single comment line; all dependency metadata lives in `pyproject.toml`, which declares no runtime dependencies.
- The package uses a `src/` layout (`src/context_gate/`), not the flat `context_gate/` directory shown in the project layout sketch.
- No automatic role discovery or dynamic role generation: every role must be declared by hand.

## Installation

Needs Python 3.11 or newer. These steps were run in a fresh container before publishing.

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
pip install pytest .
```

## Reproducing the results

```bash
python -m pytest -q tests
```

Result before publishing: `10 passed in 0.02s`

## Verification

| Check | Result |
|---|---|
| Tests written from the spec | pass |
| Clean-room re-test, no network | pass |
| Fresh install following this README | pass |
| Secret scan | clean |
| Independent acceptance check | none available |

No independent acceptance check exists for this project. The tests were written by the same model that wrote the code, so passing them is weak evidence.

### Automated code review (another local model; a hint, not a proof)

(Qwen3.6-35B-A3B-oQ8e-mtp; treat as a hint)
VERDICT: CONCERNS
- Case-insensitive matching claimed in README and `_keyword_pattern` docstring is not implemented; `re.compile` in `src/context_gate/gate.py` lacks the `re.IGNORECASE` flag.
- `stats` CLI adds a `--config` argument not present in the original spec interface, though review notes justify it for per-role keyword metrics.
- `requirements.txt` contains only a comment; all dependency management is correctly delegated to `pyproject.toml`, but the file is otherwise empty.
- All 8 spec tests are accurately mapped to CLI behavior and assertions; no trivial or misaligned tests detected.
- No network access or unsafe file operations; writes are strictly confined to specified paths or `tmp_path` in tests.
- No evidence of copied code; module structure, typing, and logic appear original and consistent.
- README claims "Messages from roles not defined in `roles.json` are dropped", which correctly matches the `_role_keywords` fallback behavior.
- Adapter wrappers (`src/context_gate/adapters/langgraph.py`, `autogen.py`) correctly implement duck-typed interfaces without importing LangGraph/AutoGen at runtime.

## Provenance

The code, tests and README prose were generated by AI models running locally
(Qwen4-35B-A3B-oQ4e-mtp; review by Qwen3.6-35B-A3B-oQ8e-mtp). See BUILD_REPORT.md and SPEC.md.

## License

MIT, see LICENSE.
