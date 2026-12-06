#!/usr/bin/env bash
set -euo pipefail
DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
echo "WARNING: run-sol-judge.sh is deprecated; use run-astra-judge.sh" >&2
exec bash "$DIR/../lib/run-astra-judge.sh" "$@"
