#!/usr/bin/env bash
# Astra judge. Runs inside WSL, Linux or macOS under judge-sandbox.sh (read-only filesystem,
# results folder hidden) plus Codex's own read-only sandbox. No native Windows path: from
# Windows start it through WSL: wsl.exe --exec bash -lc 'bash <this script> ...' (login shell for ~/.local/bin)
set -euo pipefail
if [ "$#" -ne 3 ]; then echo "Usage: $0 <repo-root> <prompt-file> <result-file>" >&2; exit 2; fi
REPO="$1"; PROMPT="$2"; RESULT="$3"; MODEL="${ASTRA_MODEL:-}"; MODEL_SELECTOR="latest-codex-catalog"; EFFORT="${ASTRA_REASONING_EFFORT:-max}"
DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"; PARSER="$DIR/parse-agent-output.py"; PREFLIGHT_CHECKER="$DIR/check-codex-preflight.py"; ASTRA_RESOLVER="$DIR/resolve-latest-astra.py"
RAW="$RESULT.raw.jsonl"; METRICS="$RESULT.metrics.json"
PREFLIGHT_RAW="$RESULT.preflight.raw.jsonl"; PREFLIGHT_STDERR="$RESULT.preflight.stderr.log"
[ -d "$REPO" ] || { echo "ERROR: repo missing: $REPO" >&2; exit 2; }
[ -f "$PROMPT" ] || { echo "ERROR: prompt missing: $PROMPT" >&2; exit 2; }
PY="$(command -v python3 || command -v python)" || { echo "ERROR: python missing" >&2; exit 2; }
export PATH="$HOME/.local/bin:$PATH"
command -v codex >/dev/null || { echo "ERROR: codex missing" >&2; exit 2; }

HOST_OS="$(uname -s)"; EXECUTION_ENVIRONMENT="$HOST_OS"
grep -qi microsoft /proc/sys/kernel/osrelease 2>/dev/null && EXECUTION_ENVIRONMENT="wsl"
CODEX_VERSION="$(codex --version </dev/null)"

if [ -z "$MODEL" ]; then
  MODEL="$(codex debug models </dev/null | "$PY" "$ASTRA_RESOLVER" -)" || exit $?
else
  MODEL_SELECTOR="explicit-override"
  echo "INFO: explicit Astra override '$MODEL' requested; default latest-version selection is disabled for this run" >&2
fi

# No MCP servers or agentbus: the sandbox gives Codex a fresh home with the login file only, so no
# config.toml (MCP servers, plugins, instructions) is loaded.
CODEX_ARGS=()
# A frozen subject folder need not be a Git repository; the read-only sandbox stays in place.
git -C "$REPO" rev-parse --git-dir >/dev/null 2>&1 || CODEX_ARGS+=(--skip-git-repo-check)

mkdir -p "$(dirname "$RESULT")"; rm -f "$RESULT" "$RAW" "$METRICS" "$PREFLIGHT_RAW" "$PREFLIGHT_STDERR"
HIDE="${JUDGE_HIDE_DIR:-$(dirname "$RESULT")}"
case "$(cd "$(dirname "$RESULT")" && pwd -P)/" in
  "$(cd "$HIDE" && pwd -P)"/*) ;;
  *) echo "ERROR: result folder must lie inside the hidden folder $HIDE" >&2; exit 2;;
esac
case "$(cd "$(dirname "$PROMPT")" && pwd -P)/" in
  "$(cd "$HIDE" && pwd -P)"/*) echo "ERROR: prompt lies inside the hidden folder $HIDE" >&2; exit 2;;
esac

run_codex() {
  # Closed stdin: codex exec otherwise may wait for additional input and hang.
  AGENTBUS_TEAM=off bash "$DIR/judge-sandbox.sh" "$HIDE" -- \
    codex exec -C "$REPO" -s read-only --ephemeral -m "$MODEL" \
    -c "model_reasoning_effort=\"$EFFORT\"" "${CODEX_ARGS[@]}" --json "$1" </dev/null
}

if ! run_codex 'Antworte exakt mit: ASTRA_LATEST_AVAILABLE' >"$PREFLIGHT_RAW" 2>"$PREFLIGHT_STDERR"; then
  echo "ERROR: Astra preflight failed in '$EXECUTION_ENVIRONMENT' for model '$MODEL' with reasoning effort '$EFFORT'; no fallback; see $PREFLIGHT_RAW and $PREFLIGHT_STDERR" >&2
  exit 69
fi
"$PY" "$PREFLIGHT_CHECKER" "$PREFLIGHT_RAW" || {
  echo "ERROR: Astra preflight validation failed in '$EXECUTION_ENVIRONMENT' for model '$MODEL' with reasoning effort '$EFFORT'" >&2
  exit 69
}
run_codex "Lies den vollständigen Auftrag aus dieser Datei und führe ihn exakt aus: $PROMPT. Bleibe vollständig read-only. Gib nur den finalen Markdown-Bericht aus." >"$RAW"
TELEMETRY_ENV=(
  "DUAL_JUDGE_MODEL=$MODEL"
  "DUAL_JUDGE_MODEL_SELECTOR=$MODEL_SELECTOR"
  "DUAL_JUDGE_REASONING_EFFORT=$EFFORT"
  "DUAL_JUDGE_EXECUTION_ENVIRONMENT=$EXECUTION_ENVIRONMENT"
  "DUAL_JUDGE_HOST_OS=$HOST_OS"
  "DUAL_JUDGE_CODEX_VERSION=$CODEX_VERSION"
)
if [ "$EXECUTION_ENVIRONMENT" = "wsl" ]; then
  TELEMETRY_ENV+=("DUAL_JUDGE_WSL_DISTRO=${WSL_DISTRO_NAME:-unknown}" "DUAL_JUDGE_WSL_KERNEL=$(uname -sr)")
fi
env "${TELEMETRY_ENV[@]}" "$PY" "$PARSER" codex "$RAW" "$RESULT" "$METRICS"
