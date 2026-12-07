#!/usr/bin/env bash
# Fable judge. Runs inside WSL, Linux or macOS under judge-sandbox.sh (read-only filesystem,
# results folder hidden). From Windows start it through WSL: wsl.exe --exec bash -lc 'bash <this script> ...' (login shell for ~/.local/bin)
set -euo pipefail
if [ "$#" -ne 2 ]; then echo "Usage: $0 <prompt-file> <result-file>" >&2; exit 2; fi
PROMPT="$1"; RESULT="$2"; MODEL="${FABLE_MODEL:-fable}"
[ "$MODEL" = "fable" ] || echo "INFO: explicit Fable override '$MODEL' requested; default latest-version behavior is disabled for this run" >&2
DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"; PARSER="$DIR/parse-agent-output.py"
RAW="$RESULT.raw.jsonl"; METRICS="$RESULT.metrics.json"
[ -f "$PROMPT" ] || { echo "ERROR: prompt missing: $PROMPT" >&2; exit 2; }
command -v claude >/dev/null || { echo "ERROR: claude missing" >&2; exit 2; }
PY="$(command -v python3 || command -v python)" || { echo "ERROR: python missing" >&2; exit 2; }
mkdir -p "$(dirname "$RESULT")"; rm -f "$RESULT" "$RAW" "$METRICS"
HIDE="${JUDGE_HIDE_DIR:-$(dirname "$RESULT")}"
case "$(cd "$(dirname "$RESULT")" && pwd -P)/" in
  "$(cd "$HIDE" && pwd -P)"/*) ;;
  *) echo "ERROR: result folder must lie inside the hidden folder $HIDE" >&2; exit 2;;
esac
case "$(cd "$(dirname "$PROMPT")" && pwd -P)/" in
  "$(cd "$HIDE" && pwd -P)"/*) echo "ERROR: prompt lies inside the hidden folder $HIDE" >&2; exit 2;;
esac
TITLE="${EXPECTED_TITLE:-# Markdown-Challenge — Judge B}"
CMD=(claude -p "Lies den vollständigen Auftrag aus dieser Datei und führe ihn exakt aus: $PROMPT" \
  --append-system-prompt "Use only Bash or Read for repository inspection. Remain read-only. Never inspect a parent, sibling, other repository, or live working-tree evidence file unless the prompt explicitly authorizes its exact root and fixed ref or frozen evidence path; for every authorized repository use ref-qualified reads only. Your final response must begin as its very first bytes, with no preamble, exactly with: $TITLE" \
  --model "$MODEL" --allowedTools "Read,Bash" \
  --disallowedTools "Agent,Edit,Write,NotebookEdit,WebSearch,WebFetch,PowerShell" \
  --permission-mode dontAsk --output-format stream-json --verbose --no-session-persistence --strict-mcp-config \
  --prompt-suggestions false --disable-slash-commands)
if [ -n "${MAX_BUDGET_USD:-}" ]; then CMD+=(--max-budget-usd "$MAX_BUDGET_USD"); fi
# No MCP servers or agentbus in judge runs; closed stdin so the CLI never waits for more input.
AGENTBUS_TEAM=off bash "$DIR/judge-sandbox.sh" "$HIDE" -- "${CMD[@]}" </dev/null >"$RAW"
DUAL_JUDGE_MODEL="$MODEL" "$PY" "$PARSER" claude "$RAW" "$RESULT" "$METRICS"
