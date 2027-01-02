# context-gate

`context-gate` is a small, offline, JSON-configured context gate for multi-agent workflows. It reads a roles file that maps each agent role to a list of keywords, reads a conversation history of `{"role", "content"}` messages, and keeps only the messages whose content contains one of the keywords configured for that message's role. Matching is strictly lexical — whole-word, case-insensitive regular expressions — with no model calls, embeddings, token counting, compression or network access. It ships a CLI (`filter`, `validate`, `stats`), a small Python API, and duck-typed adapters for LangGraph state graphs and AutoGen agent loops.

## How it works

```mermaid
flowchart TD
    A["roles.json"] --> B["load_json + validate_roles"]
    B -- "schema errors" --> E["print each error, exit 1"]
    B -- "ok" --> C["load_roles: role to keyword list"]
    H["history.json"] --> D["load_history + validate_history"]
    D -- "schema errors" --> E
    C --> F["filter_messages"]
    D --> F
    F --> G{"role present in roles.json?"}
    G -- "no" --> X["drop message"]
    G -- "yes" --> I{"whole-word, case-insensitive keyword hit in content?"}
    I -- "no" --> X
    I -- "yes" --> K["keep role and content"]
    K --> J["write filtered.json"]
    J --> S["stats: compare input and output message counts"]
```

Each keyword is compiled once into a cached `\b<escaped keyword>\b` pattern with `re.IGNORECASE`, so `dataset` matches `Dataset` but not `databases`. A message survives only if its role is declared in the config and at least one of that role's keywords occurs as a whole word in its content; everything else — including messages from unknown roles, empty content, and messages whose `role` or `content` is not a string — is dropped without a warning.

| Path | What it does |
| --- | --- |
| `src/context_gate/config.py` | `load_json`, `load_history`, `load_roles`, `normalize_roles`, `validate_roles`, `validate_history`, and `ConfigError` for unreadable/invalid JSON and schema violations |
| `src/context_gate/gate.py` | Core filtering: `_keyword_pattern` regex cache, `matched_keywords`, `message_matches`, `filter_messages`, `filter_history`, `compute_stats` |
| `src/context_gate/cli.py` | `build_parser` / `main` with the `filter`, `validate` and `stats` subcommands; maps `ConfigError` to exit code 1 |
| `src/context_gate/adapters/langgraph.py` | `LangGraphContextGate` (callable node, `from_file`, `as_node`) and `gate_state`, which copies a state dict and replaces its `messages` list |
| `src/context_gate/adapters/autogen.py` | `AutoGenContextGate` (`filter_messages`, `should_forward`, `wrap`) and `GatedAgentProxy`, which filters a message list before delegating `run` and forwards other attributes |
| `src/context_gate/__init__.py` | Re-exports the public API and `__version__` |
| `tests/` | `test_gate.py` (spec cases 1–8), `test_case_insensitivity.py`, `test_adapters.py`, plus `fixtures/roles.json` and `fixtures/history.json` |

## Usage

```bash
context-gate filter   --config roles.json --input history.json --output filtered.json
context-gate validate --config roles.json
context-gate stats    --config roles.json --input history.json --output filtered.json
```

`filter` writes the surviving messages to `--output` and prints `filtered: <kept>/<total> messages -> <path>`. `validate` prints `Valid configuration` and exits `0`, or prints one line per schema violation and exits `1`. `stats` re-reads both files and prints matched/filtered counts, input and output message counts, a reduction percentage, and per-role keyword hit counts.

| Command | Option | Required | Description |
| --- | --- | --- | --- |
| `filter` | `--config` | yes | Path to the roles JSON file; validated before filtering |
| `filter` | `--input` | yes | Path to the history JSON file |
| `filter` | `--output` | yes | Path written with the filtered history (pretty-printed JSON) |
| `validate` | `--config` | yes | Path to the roles JSON file to check against the schema |
| `stats` | `--config` | yes | Path to the roles JSON file, used to recompute keyword hits |
| `stats` | `--input` | yes | Path to the original history JSON file |
| `stats` | `--output` | yes | Path to the filtered history JSON file to compare against |

The same logic is available from Python:

```python
from context_gate import filter_history, load_roles
from context_gate.adapters import LangGraphContextGate, AutoGenContextGate

roles = load_roles("roles.json")
filter_history({"messages": [{"role": "coder", "content": "write a function"}]}, roles)

graph.add_node("context_gate", LangGraphContextGate(roles))   # gate(state) -> state copy
AutoGenContextGate(roles).wrap(my_agent).run(messages)        # filters, then delegates
```

## Example

```
$ context-gate validate --config tests/fixtures/roles.json
Valid configuration

$ context-gate validate --config bad_roles.json
Role 'coder': Keywords list cannot be empty
$ echo $?
1

$ context-gate filter --config tests/fixtures/roles.json \
      --input tests/fixtures/history.json --output /tmp/filtered.json
filtered: 2/3 messages -> /tmp/filtered.json

$ context-gate stats --config tests/fixtures/roles.json \
      --input tests/fixtures/history.json --output /tmp/filtered.json
matched: 2, filtered: 2
input messages: 3
output messages: 2
reduction: 33.3%
matched keywords by role:
  coder: function x1
  researcher: analyze x1, dataset x1
```

Data layout for the run above:

```
roles.json                      history.json                     /tmp/filtered.json
{                               {                               {
  "researcher": {                 "messages": [                   "messages": [
    "keywords": [                  {"role": "researcher",           {"role": "researcher",
      "dataset","analyze",          "content": "analyze the          "content": "analyze the
      "query"]                       dataset"},                      dataset"},
  },                                {"role": "coder",               {"role": "coder",
  "coder": {                        "content": "write a             "content": "write a
    "keywords": [                   function for the                function for the
      "code","function","test"]      dataset loader"},              dataset loader"}
  },                                {"role": "coder",           ]
  "reviewer": {                     "content": "deploy the       }
    "keywords": ["code",          "server"}
    "structure"]                  ]
  }                              }
}
```

The third message is dropped because neither `code`, `function` nor `test` occurs in `deploy the server`.

## Limitations

- Matching is lexical only. Synonyms, paraphrases and semantic relevance are invisible: `database` does not match the keyword `dataset`, and `functions` does not match `function` because matching is whole-word with no stemming or lemmatization.
- Messages from roles that are not declared in `roles.json` are dropped silently, as are messages whose `role` or `content` is missing or not a string. Nothing is reported about what was discarded or why.
- Metrics are message counts, not tokens. There is no token counting, compression or summarization anywhere in the package.
- `stats` recomputes `matched` from the input file plus the roles config and takes `filtered` from the output file's message count; it never checks that the output file was actually produced by `filter` or that the two files correspond.
- The `stats` subcommand requires `--config`, although the documented interface lists only `--input` and `--output`.
- Schema validation is only exposed for roles files. There is no `validate` command for a history file; history documents are checked when they are loaded, and failures surface as `ConfigError` (message printed, exit code 1).
- The adapters work on the simplified `{"role", "content"}` dictionaries. They do not convert real LangGraph or AutoGen message objects, and neither framework is imported, so adapter behaviour against current framework releases is unverified.
- The JSON files under `tests/fixtures/` are not referenced by the test suite; the tests build their own temporary files instead.
- The compiled keyword pattern cache is process-global and never evicted, so it grows with the number of distinct keywords used.
- No automatic role discovery, no dynamic role generation, no support for frameworks other than LangGraph and AutoGen, and no runtime network access.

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

Result before publishing: `12 passed in 0.02s`

## Verification

| Check | Result |
|---|---|
| Tests written from the spec | pass |
| Clean-room re-test, no network | pass |
| Fresh install following this README | pass |
| Secret scan | clean |
| Independent acceptance check | pass |

```
PASS  keyword 'database' in 'query the database': expected kept=True, got True
PASS  keyword 'database' in 'Query The Database': expected kept=True, got True
PASS  keyword 'database' in 'THE DATABASE IS DOWN': expected kept=True, got True
PASS  keyword 'Database' in 'query the database': expected kept=True, got True
PASS  keyword 'aws' in 'Deploy to AWS today': expected kept=True, got True
PASS  keyword 'database' in 'the databases are fine': expected kept=False, got False
PASS  keyword 'database' in 'DataBaseless claim': expected kept=False, got False
PASS  keyword 'database' in 'nothing relevant here': expected kept=False, got False
SCORE 8/8
```

### Automated code review (another local model; a hint, not a proof)

(Qwen3.6-35B-A3B-oQ8e-mtp; treat as a hint)
VERDICT: PASS
- `src/context_gate/gate.py` and `src/context_gate/cli.py` correctly implement all 8 spec tests, including empty content filtering and undefined role dropping.
- `tests/fixtures/` files are present but completely unused; tests generate temporary files via `tmp_path` instead.
- `src/context_gate/cli.py` adds a `--config` flag to the `stats` command, deviating slightly from the Interface section but aligning with the Review notes.
- `README.md` claims (whole-word/case-insensitive matching, message-count metrics, role dropping, no network/external calls) are fully supported by the implementation.
- No network access or unsafe file writes; all I/O is strictly scoped to CLI-provided paths via `pathlib`.
- Code structure and logic appear original, with no signs of copy-pasting or hidden dependencies.
- `pyproject.toml` correctly configures the `context-gate` entry point and enforces the Python 3.11+ requirement.
- Adapter wrappers in `src/context_gate/adapters/` are duck-typed as specified, avoiding hard imports of LangGraph/AutoGen at runtime.

## Provenance

The code, tests and README prose were generated by AI models running locally
(Qwen4-35B-A3B-oQ4e-mtp, with fixes by gpt-oss-120b-MXFP4-Q4; review by Qwen3.6-35B-A3B-oQ8e-mtp). See BUILD_REPORT.md and SPEC.md.

## Author

Developed and owned by [Waqas Rasheed](https://www.linkedin.com/in/waqasrasheed/). The code was generated with AI models running locally; see Provenance.

## License

MIT, see LICENSE.
