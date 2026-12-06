#!/usr/bin/env python
"""Resolve the newest supported Astra model from a Codex catalog."""
from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path
from typing import Any

VERSION = re.compile(r"gpt-(\d+(?:\.\d+)*)-astra", re.IGNORECASE)


def cache_candidates() -> list[Path]:
    paths: list[Path] = []
    if os.environ.get("CODEX_HOME"):
        paths.append(Path(os.environ["CODEX_HOME"]) / "models_cache.json")
    paths.append(Path.home() / ".codex" / "models_cache.json")
    if os.environ.get("USERPROFILE"):
        paths.append(Path(os.environ["USERPROFILE"]) / ".codex" / "models_cache.json")
    return list(dict.fromkeys(paths))


def version(slug: str) -> tuple[int, ...]:
    match = VERSION.fullmatch(slug)
    return tuple(int(part) for part in match.group(1).split(".")) if match else ()


def read_catalog() -> tuple[Any, str]:
    if len(sys.argv) > 2:
        raise ValueError("usage: resolve-latest-astra.py [<catalog-json>|-]")
    if len(sys.argv) == 2 and sys.argv[1] == "-":
        return json.load(sys.stdin), "live Codex catalog"
    if len(sys.argv) == 2:
        path = Path(sys.argv[1])
    else:
        path = next((candidate for candidate in cache_candidates() if candidate.is_file()), None)
        if path is None:
            raise ValueError("Codex models_cache.json not found")
    return json.loads(path.read_text(encoding="utf-8", errors="strict")), str(path)


def main() -> int:
    try:
        data, source = read_catalog()
        models = data.get("models") if isinstance(data, dict) else None
        if not isinstance(models, list):
            raise ValueError("catalog has no models array")
        astra = [
            model
            for model in models
            if isinstance(model, dict)
            and isinstance(model.get("slug"), str)
            and VERSION.fullmatch(model["slug"]) is not None
            and model.get("supported_in_api") is True
            and model.get("visibility") == "list"
        ]
        if not astra:
            raise ValueError("catalog contains no supported Astra model")
        astra.sort(
            key=lambda model: (
                version(model["slug"]),
                -int(model.get("priority", 1_000_000))
                if isinstance(model.get("priority"), int)
                else -1_000_000,
            ),
            reverse=True,
        )
        selected = astra[0]["slug"]
        print(f"INFO: selected latest Astra catalog entry '{selected}' from {source}", file=sys.stderr)
        print(selected)
    except (OSError, ValueError, json.JSONDecodeError) as error:
        print(f"ERROR: Astra catalog resolution failed: {error}", file=sys.stderr)
        return 64
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
