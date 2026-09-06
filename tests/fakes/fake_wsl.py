from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ALLOWED_OPERATIONS = {"version", "catalog", "preflight", "generate"}


def main() -> int:
    if len(sys.argv) != 2:
        print("usage: fake_wsl.py <request.json>", file=sys.stderr)
        return 64
    try:
        request = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        print("invalid fake WSL request JSON", file=sys.stderr)
        return 64
    operation = request.get("operation")
    if operation not in ALLOWED_OPERATIONS:
        print(f"unsupported fake WSL operation: {operation}", file=sys.stderr)
        return 64
    argv = request.get("argv")
    if not isinstance(argv, list) or not argv or not all(isinstance(item, str) for item in argv):
        print("fake WSL request argv must be a non-empty string array", file=sys.stderr)
        return 64
    return subprocess.run(argv, check=False).returncode


if __name__ == "__main__":
    raise SystemExit(main())
