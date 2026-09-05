#!/usr/bin/env bash
set -euo pipefail
DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
echo "WARNING: run-sol-codex-wsl.sh is deprecated; use run-astra-codex-wsl.sh" >&2
exec bash "$DIR/run-astra-codex-wsl.sh" "$@"
