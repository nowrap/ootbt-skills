from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

FIXTURE_ROOT = Path(__file__).resolve().parents[1] / "fixtures" / "dual-judge"

FIXTURE_OPERATIONS = {
    "version-ok": "version",
    "catalog-ok": "catalog",
    "terminal-ok": "generate",
    "terminal-error": "generate",
    "timeout": "generate",
    "split-message": "generate",
    "model-mismatch": "generate",
    "permission-denial": "generate",
    "fable-terminal-ok": "generate",
}
FIXTURE_PROVIDERS = {
    "version-ok": {"astra", "fable"},
    "catalog-ok": {"astra"},
    "terminal-ok": {"astra"},
    "terminal-error": {"astra", "fable"},
    "timeout": {"astra", "fable"},
    "split-message": {"astra"},
    "model-mismatch": {"fable"},
    "permission-denial": {"fable"},
    "fable-terminal-ok": {"fable"},
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("provider", choices=("astra", "fable"))
    parser.add_argument("operation", choices=("version", "catalog", "generate"))
    parser.add_argument(
        "--fixture",
        required=True,
        choices=tuple(FIXTURE_OPERATIONS),
    )
    parser.add_argument("--state", required=True, type=Path)
    parser.add_argument("--delay", type=float, default=1.0)
    parser.add_argument("--ready", type=Path)
    return parser.parse_args()


def increment_counter(path: Path) -> None:
    invocation_count = 0
    if path.exists():
        invocation_count = json.loads(path.read_text(encoding="utf-8"))["invocation_count"]
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps({"invocation_count": invocation_count + 1}, sort_keys=True) + "\n",
        encoding="utf-8",
    )


def main() -> int:
    args = parse_args()
    expected_operation = FIXTURE_OPERATIONS[args.fixture]
    if args.operation != expected_operation:
        print(
            f"fixture '{args.fixture}' is not valid for operation '{args.operation}'",
            file=sys.stderr,
        )
        return 64
    if args.provider not in FIXTURE_PROVIDERS[args.fixture]:
        print(
            f"fixture '{args.fixture}' is not valid for provider '{args.provider}'",
            file=sys.stderr,
        )
        return 64
    increment_counter(args.state)
    if args.fixture == "timeout":
        if args.ready is not None:
            args.ready.parent.mkdir(parents=True, exist_ok=True)
            args.ready.write_text("ready\n", encoding="utf-8")
        time.sleep(args.delay)
        return 0
    if args.fixture == "model-mismatch":
        result = {
            "is_error": False,
            "modelUsage": {
                "claude-not-fable": {"inputTokens": 1, "outputTokens": 1}
            },
            "permission_denials": [],
            "result": "# Fake Review\n\nOK",
        }
        print(json.dumps(result, sort_keys=True, separators=(",", ":")))
        return 0
    if args.fixture == "permission-denial":
        result = {
            "is_error": False,
            "modelUsage": {
                "claude-fable-test": {"inputTokens": 2, "outputTokens": 3}
            },
            "permission_denials": [
                {
                    "input": {"file_path": "forbidden-sibling-review.md"},
                    "tool_name": "Read",
                    "tool_use_id": "fake-denial-1",
                }
            ],
            "result": "# Fake Review\n\nPlausible but invalid because a read was denied.",
        }
        print(json.dumps(result, sort_keys=True, separators=(",", ":")))
        return 0
    if args.fixture == "fable-terminal-ok":
        result = {
            "is_error": False,
            "modelUsage": {
                "claude-fable-test": {
                    "cacheReadInputTokens": 3,
                    "inputTokens": 10,
                    "outputTokens": 2,
                }
            },
            "permission_denials": [],
            "result": "# Fake Review\n\nOK",
        }
        print(json.dumps(result, sort_keys=True, separators=(",", ":")))
        return 0
    if args.operation == "catalog":
        sys.stdout.write((FIXTURE_ROOT / "catalog-ok.json").read_text(encoding="utf-8"))
    elif args.operation == "generate":
        if args.fixture == "terminal-error":
            if args.provider == "fable":
                result = {
                    "is_error": True,
                    "modelUsage": {
                        "claude-fable-test": {"inputTokens": 1, "outputTokens": 0}
                    },
                    "permission_denials": [],
                    "result": "fake provider terminal error",
                }
                print(json.dumps(result, sort_keys=True, separators=(",", ":")))
            else:
                event = {
                    "error": {"message": "fake provider terminal error"},
                    "type": "turn.failed",
                }
                print(json.dumps(event, sort_keys=True, separators=(",", ":")))
            print("fake provider terminal error", file=sys.stderr)
            return 42
        if args.fixture == "split-message":
            events = [
                {"thread_id": "fake-astra-thread", "type": "thread.started"},
                {
                    "item": {"text": "# Fake", "type": "agent_message"},
                    "type": "item.completed",
                },
                {
                    "item": {"text": " Review\n\nOK", "type": "agent_message"},
                    "type": "item.completed",
                },
                {"type": "turn.completed"},
            ]
            for event in events:
                print(json.dumps(event, sort_keys=True, separators=(",", ":")))
            return 0
        events = [
            {"thread_id": "fake-astra-thread", "type": "thread.started"},
            {
                "item": {
                    "text": "# Fake Review\n\nOK",
                    "type": "agent_message",
                },
                "type": "item.completed",
            },
            {
                "type": "turn.completed",
                "usage": {
                    "cached_input_tokens": 3,
                    "input_tokens": 10,
                    "output_tokens": 2,
                },
            },
        ]
        for event in events:
            print(json.dumps(event, sort_keys=True, separators=(",", ":")))
    else:
        print(f"fake-{args.provider} 1.0")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
