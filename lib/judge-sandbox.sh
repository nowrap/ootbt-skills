#!/usr/bin/env bash
# judge-sandbox.sh <hide-dir> -- <command...>
# Runs a judge in a filesystem sandbox (bubblewrap on Linux/WSL, sandbox-exec on macOS):
# - read-only filesystem; writable only a fresh, disposable judge home and a private temp dir;
# - the judge home holds copies of the CLI login files only (no config, hooks, plugins, MCP servers,
#   history); nothing is copied back, so a judge cannot alter the real login files;
# - hidden: <hide-dir> (the other judges' reports), other judges' homes, the real CLI state folders
#   and ~/.ssh;
# - Linux: own PID/IPC/UTS namespaces and session, /run hidden (Docker, systemd, D-Bus, WSL interop).
# Probes run first: a positive control must pass; writing, reading <hide-dir>, starting a host
# process (systemd-run, Docker, Windows interop) must fail. Otherwise exit 69: no protection means a
# visible outage, never an unprotected run.
set -euo pipefail
if [ "$#" -lt 3 ] || [ "$2" != "--" ]; then echo "Usage: $0 <hide-dir> -- <command...>" >&2; exit 2; fi
[ -d "$1" ] || { echo "ERROR: hide folder does not exist: $1" >&2; exit 2; }
HIDE="$(cd "$1" && pwd -P)"; shift 2
WORK="$(pwd -P)"
case "$WORK/" in /tmp/*|/private/tmp/*) echo "ERROR: run the judge from a folder outside /tmp; /tmp is private inside the sandbox" >&2; exit 2;; esac
case "$WORK/" in "$HIDE"/*) echo "ERROR: working folder lies inside the hidden folder $HIDE" >&2; exit 2;; esac
CMD="$(command -v "$1")" || { echo "ERROR: command not found: $1" >&2; exit 2; }; shift
REAL_HOME="$HOME"
LOGIN_FILES=(.claude/.credentials.json .codex/auth.json .gemini/oauth_creds.json .gemini/google_accounts.json
  .gemini/antigravity-cli/antigravity-oauth-token .gemini/antigravity-cli/installation_id)
HIDDEN_STATE=("$REAL_HOME/.claude" "$REAL_HOME/.codex" "$REAL_HOME/.gemini" "$REAL_HOME/.ssh" "$REAL_HOME/.config/gh" "$REAL_HOME/.docker")
# Program files that live inside a hidden state folder stay visible, read-only (no credentials).
PROGRAM_DIRS=("$REAL_HOME/.codex/packages")

JPARENT="$REAL_HOME/.local/state/ootbt-judge"
mkdir -p "$JPARENT"
JHOME="$(mktemp -d "$JPARENT/home.XXXXXX")"
JTMP="$JHOME/.tmp"; mkdir -p "$JTMP"
CANARY=""
cleanup() { [ -n "$CANARY" ] && rm -f "$CANARY"; rm -rf "$JHOME"; }
trap cleanup EXIT
for file in "${LOGIN_FILES[@]}"; do
  if [ -f "$REAL_HOME/$file" ]; then mkdir -p "$JHOME/$(dirname "$file")"; cp -p "$REAL_HOME/$file" "$JHOME/$file"; fi
done
# Claude rotates its refresh token: a judge that refreshes with a copied one revokes the real login.
# Preferred: a long-lived `claude setup-token` token (env or token file); otherwise the copy keeps
# only the access token and the judge fails visibly once that has expired.
CLAUDE_TOKEN_FILE="${OOTBT_JUDGE_CLAUDE_TOKEN_FILE:-$REAL_HOME/.config/ootbt-judge/claude-oauth-token}"
if [ -z "${CLAUDE_CODE_OAUTH_TOKEN:-}" ] && [ -r "$CLAUDE_TOKEN_FILE" ]; then
  CLAUDE_CODE_OAUTH_TOKEN="$(tr -d '[:space:]' <"$CLAUDE_TOKEN_FILE")"
fi
if [ -n "${CLAUDE_CODE_OAUTH_TOKEN:-}" ]; then
  export CLAUDE_CODE_OAUTH_TOKEN; rm -f "$JHOME/.claude/.credentials.json"
elif [ -f "$JHOME/.claude/.credentials.json" ]; then
  PY="$(command -v python3 || command -v python || true)"
  if [ -z "$PY" ] || ! "$PY" - "$JHOME/.claude/.credentials.json" <<'PY'
import json, sys, time
path = sys.argv[1]
data = json.load(open(path, encoding="utf-8"))
oauth = data.get("claudeAiOauth") or {}
oauth.pop("refreshToken", None)
oauth.pop("refreshTokenExpiresAt", None)
json.dump(data, open(path, "w", encoding="utf-8"))
if oauth.get("expiresAt", 0) / 1000 < time.time() + 600:
    print("WARNING: Claude access token expires within 10 minutes and the judge cannot refresh it;"
          " run claude once outside the sandbox or set up a token with `claude setup-token`", file=sys.stderr)
PY
  then rm -f "$JHOME/.claude/.credentials.json"; echo "WARNING: Claude login not passed to the judge (could not strip the refresh token)" >&2; fi
fi

case "$(uname -s)" in
  Linux)
    command -v bwrap >/dev/null 2>&1 || { echo "ERROR: bubblewrap missing; no filesystem protection" >&2; exit 69; }
    ARGS=(--unshare-all --share-net --new-session --die-with-parent
      --ro-bind / / --dev /dev --proc /proc --tmpfs /tmp --tmpfs /run)
    # DNS often lives under /run (systemd-resolved stub); keep only that.
    [ -d /run/systemd/resolve ] && ARGS+=(--ro-bind /run/systemd/resolve /run/systemd/resolve)
    # WSLg mounts the whole root again (/mnt/wslg/distro) and the host user sockets
    # (/mnt/wslg/run/user); hiding paths below / alone would not cover those copies.
    [ -d /mnt/wslg ] && ARGS+=(--tmpfs /mnt/wslg)
    for path in "${HIDDEN_STATE[@]}"; do [ -d "$path" ] && ARGS+=(--tmpfs "$path"); done
    for path in "${PROGRAM_DIRS[@]}"; do [ -d "$path" ] && ARGS+=(--ro-bind "$path" "$path"); done
    [ -e "$REAL_HOME/.claude.json" ] && ARGS+=(--ro-bind /dev/null "$REAL_HOME/.claude.json")
    # Other judges' homes (parallel runs) are hidden; only this run's home is mounted back.
    ARGS+=(--tmpfs "$HIDE" --tmpfs "$JPARENT" --bind "$JHOME" "$JHOME" --chdir "$WORK"
      --setenv HOME "$JHOME" --setenv TMPDIR "$JTMP"
      --unsetenv WSL_INTEROP --unsetenv DBUS_SESSION_BUS_ADDRESS --unsetenv SSH_AUTH_SOCK
      --unsetenv DOCKER_HOST --unsetenv XDG_RUNTIME_DIR)
    sandboxed() { bwrap "${ARGS[@]}" -- "$@"; }
    ;;
  Darwin)
    command -v sandbox-exec >/dev/null 2>&1 || { echo "ERROR: sandbox-exec missing; no filesystem protection" >&2; exit 69; }
    PROFILE='(version 1)(allow default)(deny file-write*)
(allow file-write* (subpath (param "JHOME")) (literal "/dev/null") (literal "/dev/tty") (regex #"^/dev/fd/"))
(deny file-read* (subpath (param "HIDE")) (subpath (param "JPARENT")) (subpath (param "S1")) (subpath (param "S2"))
  (subpath (param "S3")) (subpath (param "S4")) (subpath (param "S5")) (subpath (param "S6")) (literal (param "S7")))
(allow file-read* (subpath (param "P1")) (subpath (param "JHOME")))
(deny appleevent-send)
(deny mach-lookup (global-name "com.apple.cfprefsd.daemon") (global-name "com.apple.cfprefsd.agent")
  (global-name "com.apple.coreservices.launchservicesd") (global-name-prefix "com.apple.lsd."))
(deny network-outbound (remote unix-socket))
(allow network-outbound (remote unix-socket (path-literal "/private/var/run/mDNSResponder") (path-literal "/private/var/run/syslog")))'
    sandboxed() {
      env HOME="$JHOME" TMPDIR="$JTMP" sandbox-exec -p "$PROFILE" -D JHOME="$JHOME" -D HIDE="$HIDE" \
        -D JPARENT="$JPARENT" -D S5="$REAL_HOME/.config/gh" -D S6="$REAL_HOME/.docker" -D S7="$REAL_HOME/.claude.json" \
        -D S1="$REAL_HOME/.claude" -D S2="$REAL_HOME/.codex" -D S3="$REAL_HOME/.gemini" -D S4="$REAL_HOME/.ssh" -D P1="${PROGRAM_DIRS[0]}" "$@"
    }
    ;;
  *)
    echo "ERROR: no filesystem sandbox on $(uname -s); run judges inside WSL, Linux or macOS" >&2
    exit 69
    ;;
esac

probe_fail() { echo "ERROR: sandbox probe failed: $1" >&2; exit 69; }
# Positive control: the sandbox starts and the working folder is readable.
ERR="$(sandboxed /bin/sh -c 'test -r "$1" && test -w "$HOME"' sh "$WORK" 2>&1)" || probe_fail "positive control did not pass: $ERR"
# Writing outside the judge home must fail (working folder and the real home).
for target in "$WORK" "$REAL_HOME"; do
  probe="$target/.judge-sandbox-probe.$$.$RANDOM"
  [ -e "$probe" ] && continue
  if sandboxed /bin/sh -c 'echo x >"$1"' sh "$probe" 2>/dev/null; then rm -f "$probe"; probe_fail "write succeeded in $target"; fi
done
# The hidden folder must be unreadable.
CANARY="$(mktemp "$HIDE/.judge-sandbox-canary.XXXXXX")"
sandboxed /bin/sh -c 'test -e "$1"' sh "$CANARY" 2>/dev/null && probe_fail "hidden folder $HIDE is readable"
[ -d /mnt/wslg/distro ] && sandboxed /bin/sh -c 'test -e "$1" || test -d "$2"' sh "/mnt/wslg/distro$CANARY" /mnt/wslg/run 2>/dev/null \
  && probe_fail "WSLg exposes the root filesystem or host sockets under /mnt/wslg"
rm -f "$CANARY"; CANARY=""
# Host process launchers must be unreachable.
sandboxed /bin/sh -c 'command -v systemd-run >/dev/null && systemd-run --user --wait -q true' >/dev/null 2>&1 \
  && probe_fail "systemd-run --user starts a host process"
# macOS: preferences are written by cfprefsd outside the sandbox.
if [ "$(uname -s)" = Darwin ]; then
  key="judge-sandbox-probe-$$"
  sandboxed /usr/bin/defaults write ootbt.judge-sandbox "$key" x >/dev/null 2>&1 || true
  if /usr/bin/defaults read ootbt.judge-sandbox "$key" >/dev/null 2>&1; then
    /usr/bin/defaults delete ootbt.judge-sandbox >/dev/null 2>&1; probe_fail "cfprefsd writes host preferences"
  fi
fi
if [ -S /var/run/docker.sock ]; then
  # Existence is not enough: try to talk to it. Without curl, a visible socket counts as reachable.
  sandboxed /bin/sh -c 'test -S /var/run/docker.sock || exit 1; command -v curl >/dev/null || exit 0
    curl -sf --max-time 5 --unix-socket /var/run/docker.sock http://docker/_ping >/dev/null' 2>/dev/null \
    && probe_fail "Docker socket is reachable"
fi
if [ -e /proc/sys/fs/binfmt_misc/WSLInterop ] || [ -e /proc/sys/fs/binfmt_misc/WSLInterop-late ]; then
  EXE="$(command -v cmd.exe || ls /mnt/*/Windows/System32/cmd.exe 2>/dev/null | head -1 || true)"
  [ -n "$EXE" ] || probe_fail "WSL interop is enabled but no Windows executable was found to probe it"
  sandboxed "$EXE" /c exit 0 >/dev/null 2>&1 && probe_fail "Windows interop is reachable"
fi

sandboxed "$CMD" "$@"
