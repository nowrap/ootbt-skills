# Dual-Judge test fixtures

These synthetic fixtures exercise deterministic parser and provider behavior. They contain no live
provider output, credentials, private paths, or production model assertions.

Only UTF-8 text fixtures with documented `.json` or `.jsonl` schemas belong in this directory.
JSON files contain exactly one JSON value. JSONL files contain exactly one JSON value per line.

## Standalone fake-provider fixtures

| Fixture | Provider | Operation | Contract |
|---|---|---|---|
| `version-ok` | Astra or Fable | `version` | Deterministic synthetic CLI version. |
| `catalog-ok` | Astra | `catalog` | Supported, visible synthetic Astra catalog entry. |
| `terminal-ok` | Astra | `generate` | Successful Codex-style JSONL turn. |
| `terminal-error` | Astra or Fable | `generate` | Structured terminal error, stderr, and exit 42. |
| `timeout` | Astra or Fable | `generate` | Counts the invocation, then blocks for `--delay`. |
| `split-message` | Astra | `generate` | Two independent completed agent messages. |
| `model-mismatch` | Fable | `generate` | Successful result whose observed model is not Fable. |
| `permission-denial` | Fable | `generate` | Plausible result with a non-empty denial list. |
| `fable-terminal-ok` | Fable | `generate` | Successful Fable-style single JSON document. |

Operation/fixture and provider/fixture mismatches fail before the invocation counter changes.
`fake_wsl.py` accepts only `version`, `catalog`, `preflight`, or `generate` requests and never uses a
shell to start the explicit test `argv`.

## Materialized parser fixtures

- `catalog-ok.json`: canonical single-document catalog example.
- `terminal-ok.jsonl`: canonical successful Codex-style event stream.
