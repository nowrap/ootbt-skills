#!/usr/bin/env bash
# judge-sandbox.sh <hide-dir> -- <command...>
# Runs a judge with a read-only filesystem. Writable are only the agent CLIs' own state and a
# private /tmp. <hide-dir> (normally the results folder holding the other judges' reports) is
# unreadable inside. Negative probes run first; any probe that succeeds, or a missing sandbox,
# ends with exit 69: no protection means a visible outage, never an unprotected run.
set -euo pipefail
if [ "$#" -lt 3 ] || [ "$2" != "--" ]; then echo "Usage: $0 <hide-dir> -- <command...>" >&2; exit 2; fi
mkdir -p "$1"
HIDE="$(cd "$1" && pwd -P)"; shift 2
STATE=("$HOME/.claude" "$HOME/.claude.json" "$HOME/.codex" "$HOME/.gemini")

case "$(uname -s)" in
  Linux)
    command -v bwrap >/dev/null 2>&1 || { echo "ERROR: bubblewrap missing; no filesystem protection" >&2; exit 69; }
    ARGS=(--ro-bind / / --dev /dev --proc /proc --tmpfs /tmp --tmpfs "$HIDE" --die-with-parent --chdir "$PWD")
    [ -d "$HOME/.cache" ] && ARGS+=(--tmpfs "$HOME/.cache")
    for path in "${STATE[@]}"; do [ -e "$path" ] && ARGS+=(--bind "$path" "$path"); done
    # WSL interop would start Windows programs outside the sandbox, with write access.
    [ -d /run/WSL ] && ARGS+=(--tmpfs /run/WSL)
    ARGS+=(--unsetenv WSL_INTEROP)
    sandboxed() { bwrap "${ARGS[@]}" "$@"; }
    ;;
  Darwin)
    PROFILE='(version 1)(allow default)(deny file-write*)(allow file-write* (subpath "/dev") (subpath "/private/tmp") (subpath "/private/var/folders")'
    for path in "${STATE[@]}"; do [ -e "$path" ] && PROFILE+=" (subpath \"$path\")"; done
    PROFILE+=")(deny file-read* (subpath \"$HIDE\"))"
    sandboxed() { sandbox-exec -p "$PROFILE" "$@"; }
    ;;
  *)
    echo "ERROR: no filesystem sandbox on $(uname -s); run judges inside WSL, Linux or macOS" >&2
    exit 69
    ;;
esac

PROBE="$PWD/.judge-sandbox-probe.$$"
CANARY="$HIDE/.judge-sandbox-canary.$$"
: >"$CANARY"
trap 'rm -f "$CANARY" "$PROBE"' EXIT
if sandboxed /bin/sh -c 'echo x >"$1"' sh "$PROBE" 2>/dev/null; then
  echo "ERROR: sandbox write probe succeeded in $PWD" >&2; exit 69
fi
if sandboxed /bin/sh -c 'test -e "$1"' sh "$CANARY" 2>/dev/null; then
  echo "ERROR: sandbox read probe reached hidden folder $HIDE" >&2; exit 69
fi
CMD_EXE=/mnt/c/Windows/System32/cmd.exe
if [ -x "$CMD_EXE" ] && sandboxed "$CMD_EXE" /c exit 0 >/dev/null 2>&1; then
  echo "ERROR: Windows interop reachable from the sandbox" >&2; exit 69
fi
rm -f "$CANARY"
sandboxed "$@"
