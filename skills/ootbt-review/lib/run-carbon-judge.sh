#!/usr/bin/env bash
# Carbon judge (agy). Runs inside WSL, Linux or macOS under judge-sandbox.sh (read-only filesystem,
# results folder hidden). agy's own permission modes do not protect files; the sandbox does.
set -euo pipefail
if [ "$#" -ne 2 ]; then echo "Usage: $0 <prompt-file> <result-file>" >&2; exit 2; fi
PROMPT="$1"; RESULT="$2"
# CARBON_MODEL: a full slug, or a family-tier suffix resolved to the newest version in `agy models`
# (top: carbon-high, strong: neon-xhigh, medium: neon-medium).
WANT="${CARBON_MODEL:-carbon-high}"
DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"; PARSER="$DIR/parse-agent-output.py"
RAW="$RESULT.raw.jsonl"; METRICS="$RESULT.metrics.json"
[ -f "$PROMPT" ] || { echo "ERROR: prompt missing: $PROMPT" >&2; exit 2; }
command -v agy >/dev/null || { echo "ERROR: agy missing" >&2; exit 2; }
PY="$(command -v python3 || command -v python)" || { echo "ERROR: python missing" >&2; exit 2; }
case "$WANT" in
  gemini-*) MODEL="$WANT";;
  *) MODEL="$(agy models 2>/dev/null | awk '{print $1}' | grep -E "^gemini-[0-9.]+-$WANT\$" | sort -V | tail -1)" || true;;
esac
[ -n "${MODEL:-}" ] || { echo "ERROR: no agy model matches '$WANT'" >&2; exit 2; }
mkdir -p "$(dirname "$RESULT")"; rm -f "$RESULT" "$RAW" "$METRICS"
HIDE="${JUDGE_HIDE_DIR:-$(dirname "$RESULT")}"
case "$(cd "$(dirname "$RESULT")" && pwd -P)/" in
  "$(cd "$HIDE" && pwd -P)"/*) ;;
  *) echo "ERROR: result folder must lie inside the hidden folder $HIDE" >&2; exit 2;;
esac
case "$(cd "$(dirname "$PROMPT")" && pwd -P)/" in
  "$(cd "$HIDE" && pwd -P)"/*) echo "ERROR: prompt lies inside the hidden folder $HIDE" >&2; exit 2;;
esac
TITLE="${EXPECTED_TITLE:-# Review — Judge Carbon}"
# Default permission mode: reads and shell commands run headless; writes fail on the read-only
# filesystem. The fresh judge home has no settings, plugins or MCP servers.
AGENTBUS_TEAM=off bash "$DIR/judge-sandbox.sh" "$HIDE" -- agy --model "$MODEL" --disable-slash-commands \
  --output-format stream-json --print-timeout 0s \
  -p "Lies den vollständigen Auftrag aus dieser Datei und führe ihn exakt aus: $PROMPT. Bleibe read-only. Deine finale Antwort beginnt mit genau: $TITLE" \
  </dev/null >"$RAW"
DUAL_JUDGE_MODEL="$MODEL" "$PY" "$PARSER" agy "$RAW" "$RESULT" "$METRICS"
