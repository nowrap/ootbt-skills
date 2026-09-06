from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "skills" / "ootbt-dual-judge-markdown-review" / "scripts"
FAKE_PROVIDER = ROOT / "tests" / "fakes" / "fake_provider.py"
FAKE_WSL = ROOT / "tests" / "fakes" / "fake_wsl.py"
PUBLICATION_VALIDATOR = ROOT / "tests" / "validate_publication.py"
VALIDATE_WORKFLOW = ROOT / ".github" / "workflows" / "validate.yml"
DUAL_JUDGE_FIXTURES = ROOT / "tests" / "fixtures" / "dual-judge"


class ToolingSmokeTest(unittest.TestCase):
    @staticmethod
    def isolated_publication_tree(parent: Path) -> Path:
        destination = parent / "publication-tree"
        shutil.copytree(
            ROOT,
            destination,
            ignore=shutil.ignore_patterns(".git", ".hermes", "__pycache__"),
        )
        return destination

    @staticmethod
    def valid_report() -> str:
        sections = [
            ("## Gesamturteil", "TRÄGT"),
            ("## Tragende Befunde", "Keine blockierenden Befunde."),
            (
                "## Claim-Matrix",
                "| ID | Tragende Aussage | Belegstatus | Stand/Ref | Gegenprüfung | Auswirkung |\n"
                "|---|---|---|---|---|---|\n"
                "| C1 | Aussage | BELEGT | ref | geprüft | keine |",
            ),
            ("## Detailprüfung der Behauptungen", "C1 wurde gegen die Quelle geprüft."),
            ("## Abhängigkeiten, Gates und offene Entscheidungen", "Keine."),
            ("## Scope-Abdeckung und nicht zugeordnete Flächen", "Der definierte Scope ist abgedeckt."),
            ("## Risiken, Lücken und Widersprüche", "Keine bekannten Widersprüche."),
            ("## Konkrete Korrekturen vor Freigabe", "Keine erforderlich."),
            ("## Belege und durchgeführte Prüfungen", "Quelle und Gegenprobe wurden gelesen."),
            (
                "## Grenzen der Methode",
                "Diese synthetische Prüfung belegt ausschließlich das Validatorschema und keine "
                "fachliche Aussage über ein reales Dokument oder Repository.",
            ),
            ("## Offene Punkte / UNBEKANNT", "Keine."),
        ]
        filler = "\n\n" + ("Reproduzierbarer neutraler Testinhalt. " * 40)
        return "# Test-Challenge — Judge A\n\n" + "\n\n".join(
            f"{heading}\n\n{body}" for heading, body in sections
        ) + filler + "\n"

    def test_fake_provider_replays_version_fixture_and_counts_invocations(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            state = Path(directory) / "state.json"
            command = [
                sys.executable,
                str(FAKE_PROVIDER),
                "astra",
                "version",
                "--fixture",
                "version-ok",
                "--state",
                str(state),
            ]

            first = subprocess.run(command, capture_output=True, text=True)
            self.assertEqual(first.returncode, 0, first.stderr)
            self.assertEqual(first.stdout, "fake-astra 1.0\n")
            self.assertEqual(json.loads(state.read_text(encoding="utf-8")), {"invocation_count": 1})

            second = subprocess.run(command, capture_output=True, text=True)
            self.assertEqual(second.returncode, 0, second.stderr)
            self.assertEqual(second.stdout, first.stdout)
            self.assertEqual(json.loads(state.read_text(encoding="utf-8")), {"invocation_count": 2})

    def test_fake_provider_replays_deterministic_astra_catalog_fixture(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            state = Path(directory) / "state.json"
            completed = subprocess.run(
                [
                    sys.executable,
                    str(FAKE_PROVIDER),
                    "astra",
                    "catalog",
                    "--fixture",
                    "catalog-ok",
                    "--state",
                    str(state),
                ],
                capture_output=True,
                text=True,
            )
            expected_stdout = (DUAL_JUDGE_FIXTURES / "catalog-ok.json").read_text(
                encoding="utf-8"
            )
            self.assertEqual(completed.returncode, 0, completed.stderr)
            self.assertEqual(completed.stdout, expected_stdout)
            self.assertEqual(json.loads(state.read_text(encoding="utf-8")), {"invocation_count": 1})

    def test_fake_provider_replays_terminal_astra_generation_fixture(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            state = Path(directory) / "state.json"
            completed = subprocess.run(
                [
                    sys.executable,
                    str(FAKE_PROVIDER),
                    "astra",
                    "generate",
                    "--fixture",
                    "terminal-ok",
                    "--state",
                    str(state),
                ],
                capture_output=True,
                text=True,
            )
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
            expected_stdout = "".join(
                json.dumps(event, sort_keys=True, separators=(",", ":")) + "\n"
                for event in events
            )
            self.assertEqual(completed.returncode, 0, completed.stderr)
            self.assertEqual(completed.stdout, expected_stdout)
            self.assertEqual(completed.stderr, "")
            self.assertEqual(json.loads(state.read_text(encoding="utf-8")), {"invocation_count": 1})

    def test_fake_provider_replays_terminal_error_fixture(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            state = Path(directory) / "state.json"
            completed = subprocess.run(
                [
                    sys.executable,
                    str(FAKE_PROVIDER),
                    "astra",
                    "generate",
                    "--fixture",
                    "terminal-error",
                    "--state",
                    str(state),
                ],
                capture_output=True,
                text=True,
            )
            expected_event = {
                "error": {"message": "fake provider terminal error"},
                "type": "turn.failed",
            }
            expected_stdout = json.dumps(
                expected_event,
                sort_keys=True,
                separators=(",", ":"),
            ) + "\n"
            self.assertEqual(completed.returncode, 42)
            self.assertEqual(completed.stdout, expected_stdout)
            self.assertEqual(completed.stderr, "fake provider terminal error\n")
            self.assertEqual(json.loads(state.read_text(encoding="utf-8")), {"invocation_count": 1})

    def test_fake_provider_replays_fable_native_terminal_error_fixture(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            state = Path(directory) / "state.json"
            completed = subprocess.run(
                [
                    sys.executable,
                    str(FAKE_PROVIDER),
                    "fable",
                    "generate",
                    "--fixture",
                    "terminal-error",
                    "--state",
                    str(state),
                ],
                capture_output=True,
                text=True,
            )
            expected = {
                "is_error": True,
                "modelUsage": {
                    "claude-fable-test": {"inputTokens": 1, "outputTokens": 0}
                },
                "permission_denials": [],
                "result": "fake provider terminal error",
            }
            expected_stdout = json.dumps(expected, sort_keys=True, separators=(",", ":")) + "\n"
            self.assertEqual(completed.returncode, 42)
            self.assertEqual(completed.stdout, expected_stdout)
            self.assertEqual(completed.stderr, "fake provider terminal error\n")
            self.assertEqual(json.loads(state.read_text(encoding="utf-8")), {"invocation_count": 1})

    def test_fake_provider_timeout_fixture_blocks_after_counting_invocation(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            state = root / "state.json"
            ready = root / "ready"
            command = [
                sys.executable,
                str(FAKE_PROVIDER),
                "astra",
                "generate",
                "--fixture",
                "timeout",
                "--state",
                str(state),
                "--delay",
                "5",
                "--ready",
                str(ready),
            ]
            process = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
            try:
                deadline = time.monotonic() + 10
                while not ready.exists() and process.poll() is None and time.monotonic() < deadline:
                    time.sleep(0.01)
                if not ready.exists():
                    stdout, stderr = process.communicate(timeout=1)
                    self.fail(f"timeout fixture never became ready: stdout={stdout!r} stderr={stderr!r}")
                with self.assertRaises(subprocess.TimeoutExpired):
                    process.communicate(timeout=0.2)
            finally:
                if process.poll() is None:
                    process.kill()
                process.communicate()
            self.assertEqual(json.loads(state.read_text(encoding="utf-8")), {"invocation_count": 1})

    def test_fake_provider_replays_independent_split_messages(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            state = Path(directory) / "state.json"
            completed = subprocess.run(
                [
                    sys.executable,
                    str(FAKE_PROVIDER),
                    "astra",
                    "generate",
                    "--fixture",
                    "split-message",
                    "--state",
                    str(state),
                ],
                capture_output=True,
                text=True,
            )
            parsed = [json.loads(line) for line in completed.stdout.splitlines()]
            messages = [
                event["item"]["text"]
                for event in parsed
                if event.get("type") == "item.completed"
            ]
            self.assertEqual(completed.returncode, 0, completed.stderr)
            self.assertEqual(messages, ["# Fake", " Review\n\nOK"])
            self.assertEqual(parsed[-1]["type"], "turn.completed")
            self.assertEqual(json.loads(state.read_text(encoding="utf-8")), {"invocation_count": 1})

    def test_fake_provider_replays_fable_model_mismatch_fixture(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            state = Path(directory) / "state.json"
            completed = subprocess.run(
                [
                    sys.executable,
                    str(FAKE_PROVIDER),
                    "fable",
                    "generate",
                    "--fixture",
                    "model-mismatch",
                    "--state",
                    str(state),
                ],
                capture_output=True,
                text=True,
            )
            expected = {
                "is_error": False,
                "modelUsage": {
                    "claude-not-fable": {"inputTokens": 1, "outputTokens": 1}
                },
                "permission_denials": [],
                "result": "# Fake Review\n\nOK",
            }
            expected_stdout = json.dumps(expected, sort_keys=True, separators=(",", ":")) + "\n"
            self.assertEqual(completed.returncode, 0, completed.stderr)
            self.assertEqual(completed.stdout, expected_stdout)
            self.assertEqual(completed.stderr, "")
            self.assertEqual(json.loads(state.read_text(encoding="utf-8")), {"invocation_count": 1})

    def test_fake_provider_replays_fable_permission_denial_fixture(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            state = Path(directory) / "state.json"
            completed = subprocess.run(
                [
                    sys.executable,
                    str(FAKE_PROVIDER),
                    "fable",
                    "generate",
                    "--fixture",
                    "permission-denial",
                    "--state",
                    str(state),
                ],
                capture_output=True,
                text=True,
            )
            expected = {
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
            expected_stdout = json.dumps(expected, sort_keys=True, separators=(",", ":")) + "\n"
            self.assertEqual(completed.returncode, 0, completed.stderr)
            self.assertEqual(completed.stdout, expected_stdout)
            self.assertEqual(completed.stderr, "")
            self.assertEqual(json.loads(state.read_text(encoding="utf-8")), {"invocation_count": 1})

    def test_fake_provider_rejects_fixture_operation_mismatch_before_counting(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            state = Path(directory) / "state.json"
            completed = subprocess.run(
                [
                    sys.executable,
                    str(FAKE_PROVIDER),
                    "astra",
                    "version",
                    "--fixture",
                    "terminal-error",
                    "--state",
                    str(state),
                ],
                capture_output=True,
                text=True,
            )
            self.assertEqual(completed.returncode, 64)
            self.assertIn("fixture 'terminal-error' is not valid for operation 'version'", completed.stderr)
            self.assertEqual(completed.stdout, "")
            self.assertFalse(state.exists())

    def test_fake_provider_rejects_provider_fixture_mismatch_before_counting(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            state = Path(directory) / "state.json"
            completed = subprocess.run(
                [
                    sys.executable,
                    str(FAKE_PROVIDER),
                    "fable",
                    "catalog",
                    "--fixture",
                    "catalog-ok",
                    "--state",
                    str(state),
                ],
                capture_output=True,
                text=True,
            )
            self.assertEqual(completed.returncode, 64)
            self.assertEqual(
                completed.stderr,
                "fixture 'catalog-ok' is not valid for provider 'fable'\n",
            )
            self.assertEqual(completed.stdout, "")
            self.assertFalse(state.exists())

    def test_fake_provider_replays_terminal_fable_generation_fixture(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            state = Path(directory) / "state.json"
            completed = subprocess.run(
                [
                    sys.executable,
                    str(FAKE_PROVIDER),
                    "fable",
                    "generate",
                    "--fixture",
                    "fable-terminal-ok",
                    "--state",
                    str(state),
                ],
                capture_output=True,
                text=True,
            )
            expected = {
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
            expected_stdout = json.dumps(expected, sort_keys=True, separators=(",", ":")) + "\n"
            self.assertEqual(completed.returncode, 0, completed.stderr)
            self.assertEqual(completed.stdout, expected_stdout)
            self.assertEqual(completed.stderr, "")
            self.assertEqual(json.loads(state.read_text(encoding="utf-8")), {"invocation_count": 1})

    def test_fake_wsl_executes_version_request(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            state = root / "state.json"
            request = root / "request.json"
            request.write_text(
                json.dumps(
                    {
                        "operation": "version",
                        "argv": [
                            sys.executable,
                            str(FAKE_PROVIDER),
                            "astra",
                            "version",
                            "--fixture",
                            "version-ok",
                            "--state",
                            str(state),
                        ],
                    }
                ),
                encoding="utf-8",
            )
            completed = subprocess.run(
                [sys.executable, str(FAKE_WSL), str(request)],
                capture_output=True,
                text=True,
            )
            self.assertEqual(completed.returncode, 0, completed.stderr)
            self.assertEqual(completed.stdout, "fake-astra 1.0\n")
            self.assertEqual(completed.stderr, "")
            self.assertEqual(json.loads(state.read_text(encoding="utf-8")), {"invocation_count": 1})

    def test_fake_wsl_rejects_unknown_operation_without_starting_child(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            state = root / "state.json"
            request = root / "request.json"
            request.write_text(
                json.dumps(
                    {
                        "operation": "shell",
                        "argv": [
                            sys.executable,
                            str(FAKE_PROVIDER),
                            "astra",
                            "version",
                            "--fixture",
                            "version-ok",
                            "--state",
                            str(state),
                        ],
                    }
                ),
                encoding="utf-8",
            )
            completed = subprocess.run(
                [sys.executable, str(FAKE_WSL), str(request)],
                capture_output=True,
                text=True,
            )
            self.assertEqual(completed.returncode, 64)
            self.assertEqual(completed.stdout, "")
            self.assertEqual(completed.stderr, "unsupported fake WSL operation: shell\n")
            self.assertFalse(state.exists())

    def test_fake_wsl_rejects_malformed_request_json(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            request = Path(directory) / "request.json"
            request.write_text("{\n", encoding="utf-8")
            completed = subprocess.run(
                [sys.executable, str(FAKE_WSL), str(request)],
                capture_output=True,
                text=True,
            )
            self.assertEqual(completed.returncode, 64)
            self.assertEqual(completed.stdout, "")
            self.assertEqual(completed.stderr, "invalid fake WSL request JSON\n")

    def test_publication_validator_accepts_approved_dual_judge_json_fixtures(self) -> None:
        completed = subprocess.run(
            [sys.executable, str(PUBLICATION_VALIDATOR)],
            capture_output=True,
            text=True,
            cwd=ROOT,
        )
        self.assertEqual(completed.returncode, 0, completed.stdout + completed.stderr)

    def test_publication_validator_rejects_json_outside_approved_locations(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = self.isolated_publication_tree(Path(directory))
            unapproved = root / "tests" / "not-approved.json"
            unapproved.write_text("{}\n", encoding="utf-8")
            completed = subprocess.run(
                [sys.executable, str(root / "tests" / "validate_publication.py")],
                capture_output=True,
                text=True,
                cwd=root,
            )
        self.assertEqual(completed.returncode, 1)
        rejected_path = str(Path("tests") / "not-approved.json")
        self.assertIn(f"{rejected_path}: unexpected non-text file", completed.stdout)

    def test_publication_validator_rejects_malformed_json_fixture(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = self.isolated_publication_tree(Path(directory))
            malformed = root / "tests" / "fixtures" / "dual-judge" / "malformed.json"
            malformed.write_text("{\n", encoding="utf-8")
            completed = subprocess.run(
                [sys.executable, str(root / "tests" / "validate_publication.py")],
                capture_output=True,
                text=True,
                cwd=root,
            )
        self.assertEqual(completed.returncode, 1)
        rejected_path = str(Path("tests") / "fixtures" / "dual-judge" / "malformed.json")
        self.assertIn(f"{rejected_path}: invalid JSON", completed.stdout)

    def test_publication_validator_rejects_malformed_jsonl_record(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = self.isolated_publication_tree(Path(directory))
            malformed = root / "tests" / "fixtures" / "dual-judge" / "malformed.jsonl"
            malformed.write_text('{}\n{"broken":\n', encoding="utf-8")
            completed = subprocess.run(
                [sys.executable, str(root / "tests" / "validate_publication.py")],
                capture_output=True,
                text=True,
                cwd=root,
            )
        self.assertEqual(completed.returncode, 1)
        rejected_path = str(Path("tests") / "fixtures" / "dual-judge" / "malformed.jsonl")
        self.assertIn(f"{rejected_path}: invalid JSONL record at line 2", completed.stdout)

    def test_publication_validator_requires_stage_a_test_infrastructure(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = self.isolated_publication_tree(Path(directory))
            required = root / "tests" / "fakes" / "fake_wsl.py"
            required.unlink()
            completed = subprocess.run(
                [sys.executable, str(root / "tests" / "validate_publication.py")],
                capture_output=True,
                text=True,
                cwd=root,
            )
        self.assertEqual(completed.returncode, 1)
        self.assertIn("missing required public file: tests/fakes/fake_wsl.py", completed.stdout)

    def test_validation_workflow_runs_unit_tests_on_three_operating_systems(self) -> None:
        workflow = VALIDATE_WORKFLOW.read_text(encoding="utf-8")
        self.assertIn("os: [ubuntu-latest, windows-latest, macos-latest]", workflow)
        self.assertIn("runs-on: ${{ matrix.os }}", workflow)
        self.assertEqual(workflow.count("python tests/validate_publication.py"), 1)
        self.assertEqual(
            workflow.count('python -m unittest discover -s tests -p "test_*.py" -v'),
            1,
        )
        self.assertIn("shell: bash", workflow)
        self.assertIn(
            "PUBLICATION_BASH: ${{ runner.os == 'Windows' && "
            "'C:/Program Files/Git/bin/bash.exe' || 'bash' }}",
            workflow,
        )

    def test_codex_preflight_accepts_completed_exact_marker(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            raw = Path(directory) / "preflight.jsonl"
            raw.write_text(
                "\n".join(
                    [
                        json.dumps(
                            {
                                "type": "item.completed",
                                "item": {
                                    "type": "agent_message",
                                    "text": "ASTRA_LATEST_AVAILABLE",
                                },
                            }
                        ),
                        json.dumps({"type": "turn.completed"}),
                    ]
                )
                + "\n",
                encoding="utf-8",
            )
            completed = subprocess.run(
                [sys.executable, str(SCRIPTS / "check-codex-preflight.py"), str(raw)],
                capture_output=True,
                text=True,
            )
            self.assertEqual(completed.returncode, 0, completed.stderr)

    def test_astra_resolver_selects_newest_catalog_version(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            codex_home = Path(directory)
            (codex_home / "models_cache.json").write_text(
                json.dumps(
                    {
                        "fetched_at": "test",
                        "models": [
                            {"slug": "gpt-6-astra", "priority": 1, "supported_in_api": True, "visibility": "list"},
                            {"slug": "gpt-6.1-astra", "priority": 2, "supported_in_api": True, "visibility": "list"},
                            {"slug": "gpt-7-astra", "priority": 0, "supported_in_api": False, "visibility": "list"},
                            {"slug": "gpt-8-astra", "priority": 0, "supported_in_api": True, "visibility": "hide"},
                            {"slug": "gpt-9-astra", "priority": 0, "visibility": "list"},
                            {"slug": "gpt-10-astra", "priority": 0, "supported_in_api": True},
                            {"slug": "gpt-11-astra-preview", "priority": 0, "supported_in_api": True, "visibility": "list"},
                        ],
                    }
                ),
                encoding="utf-8",
            )
            environment = os.environ.copy()
            environment["CODEX_HOME"] = str(codex_home)
            completed = subprocess.run(
                [
                    sys.executable,
                    str(SCRIPTS / "resolve-latest-astra.py"),
                    str(codex_home / "models_cache.json"),
                ],
                capture_output=True,
                text=True,
                env=environment,
            )
            self.assertEqual(completed.returncode, 0, completed.stderr)
            self.assertEqual(completed.stdout.strip(), "gpt-6.1-astra")

    def test_astra_resolver_rejects_unproven_catalog_entries(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            catalog = Path(directory) / "models.json"
            catalog.write_text(
                json.dumps(
                    {
                        "models": [
                            {"slug": "gpt-99-astra", "visibility": "list"},
                            {"slug": "astra-preview", "supported_in_api": True, "visibility": "list"},
                        ]
                    }
                ),
                encoding="utf-8",
            )
            completed = subprocess.run(
                [sys.executable, str(SCRIPTS / "resolve-latest-astra.py"), str(catalog)],
                capture_output=True,
                text=True,
            )
            self.assertEqual(completed.returncode, 64)
            self.assertIn("no supported Astra model", completed.stderr)

    def test_codex_parser_writes_report_and_metrics(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            raw = root / "raw.jsonl"
            report = root / "report.md"
            metrics = root / "metrics.json"
            raw.write_text(
                "\n".join(
                    [
                        json.dumps({"type": "thread.started", "thread_id": "test-thread"}),
                        json.dumps(
                            {
                                "type": "item.completed",
                                "item": {"type": "agent_message", "text": "# Review\n\nOK"},
                            }
                        ),
                        json.dumps(
                            {
                                "type": "turn.completed",
                                "usage": {
                                    "input_tokens": 10,
                                    "cached_input_tokens": 3,
                                    "output_tokens": 2,
                                },
                            }
                        ),
                    ]
                )
                + "\n",
                encoding="utf-8",
            )
            completed = subprocess.run(
                [
                    sys.executable,
                    str(SCRIPTS / "parse-agent-output.py"),
                    "codex",
                    str(raw),
                    str(report),
                    str(metrics),
                ],
                capture_output=True,
                text=True,
            )
            self.assertEqual(completed.returncode, 0, completed.stderr)
            self.assertEqual(report.read_text(encoding="utf-8"), "# Review\n\nOK\n")
            parsed = json.loads(metrics.read_text(encoding="utf-8"))
            self.assertEqual(parsed["thread_id"], "test-thread")
            self.assertEqual(parsed["input_tokens"], 7)
            self.assertEqual(parsed["cached_input_tokens"], 3)
            self.assertEqual(parsed["output_tokens"], 2)
            self.assertTrue(parsed["terminal_completion"])

    def test_claude_parser_separates_fable_alias_from_observed_version(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            raw = root / "raw.json"
            report = root / "report.md"
            metrics = root / "metrics.json"
            raw.write_text(
                json.dumps(
                    {
                        "result": "# Review\n\nOK",
                        "is_error": False,
                        "modelUsage": {
                            "claude-haiku-helper": {"inputTokens": 1, "outputTokens": 1},
                            "claude-fable-5-1": {"inputTokens": 2, "outputTokens": 3},
                        },
                        "permission_denials": [],
                    }
                ),
                encoding="utf-8",
            )
            environment = os.environ.copy()
            environment["DUAL_JUDGE_MODEL"] = "fable"
            completed = subprocess.run(
                [
                    sys.executable,
                    str(SCRIPTS / "parse-agent-output.py"),
                    "claude",
                    str(raw),
                    str(report),
                    str(metrics),
                ],
                capture_output=True,
                text=True,
                env=environment,
            )
            self.assertEqual(completed.returncode, 0, completed.stderr)
            parsed = json.loads(metrics.read_text(encoding="utf-8"))
            self.assertEqual(parsed["requested_model"], "fable")
            self.assertEqual(parsed["model"], "claude-fable-5-1")
            self.assertEqual(parsed["helper_models"], ["claude-haiku-helper"])

    def test_report_validator_enforces_contract_and_permission_gate(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            report = root / "report.md"
            source = root / "source.md"
            metrics = root / "metrics.json"
            report.write_text(self.valid_report(), encoding="utf-8")
            source.write_text("source\n", encoding="utf-8")
            base_metrics = {
                "terminal_completion": True,
                "provider": "test-provider",
                "requested_model": "test-model",
                "model": "observed-model",
                "thread_id": "thread-1",
                "permission_denials": [],
            }
            metrics.write_text(json.dumps(base_metrics), encoding="utf-8")
            command = [
                sys.executable,
                str(SCRIPTS / "validate-report.py"),
                "--report", str(report),
                "--title", "# Test-Challenge — Judge A",
                "--source", str(source),
                "--metrics", str(metrics),
                "--expected-provider", "test-provider",
                "--expected-requested-model", "test-model",
                "--expected-observed-model", "observed-model",
                "--require-thread-id",
            ]
            accepted = subprocess.run(command, capture_output=True, text=True)
            self.assertEqual(accepted.returncode, 0, accepted.stderr)

            base_metrics["permission_denials"] = ["denied"]
            metrics.write_text(json.dumps(base_metrics), encoding="utf-8")
            rejected = subprocess.run(command, capture_output=True, text=True)
            self.assertEqual(rejected.returncode, 64)
            self.assertIn("permission denials", rejected.stderr)

    def test_revision_validator_replays_only_confirmed_changes(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            original = root / "original.md"
            revised = root / "revised.md"
            contract = root / "contract.md"
            mapping = root / "changes.json"
            original.write_text("Alpha old Omega\n", encoding="utf-8")
            revised.write_text("Alpha new Omega\n", encoding="utf-8")
            contract.write_text(
                "| Claim | Disposition | Runner-Gate |\n"
                "|---|---|---|\n"
                "| C-001 | ÜBERNEHMEN | BESTÄTIGT |\n",
                encoding="utf-8",
            )

            def sha(path: Path) -> str:
                return hashlib.sha256(path.read_bytes()).hexdigest()

            payload = {
                "original_sha256": sha(original),
                "contract_sha256": sha(contract),
                "revised_sha256": sha(revised),
                "changes": [
                    {"claim_id": "C-001", "old_text": "old", "new_text": "new"}
                ],
            }
            mapping.write_text(json.dumps(payload), encoding="utf-8")
            command = [
                sys.executable,
                str(SCRIPTS / "validate-revision.py"),
                "--original", str(original),
                "--revised", str(revised),
                "--contract", str(contract),
                "--mapping", str(mapping),
            ]
            accepted = subprocess.run(command, capture_output=True, text=True)
            self.assertEqual(accepted.returncode, 0, accepted.stderr)

            revised.write_text("Alpha new Omega\nUnmapped.\n", encoding="utf-8")
            payload["revised_sha256"] = sha(revised)
            mapping.write_text(json.dumps(payload), encoding="utf-8")
            rejected = subprocess.run(command, capture_output=True, text=True)
            self.assertEqual(rejected.returncode, 64)
            self.assertIn("do not equal revised document", rejected.stderr)

            original.write_bytes(b"Alpha\r\n")
            revised.write_bytes(b"Alpha\n")
            payload = {
                "original_sha256": sha(original),
                "contract_sha256": sha(contract),
                "revised_sha256": sha(revised),
                "changes": [],
            }
            mapping.write_text(json.dumps(payload), encoding="utf-8")
            newline_bypass = subprocess.run(command, capture_output=True, text=True)
            self.assertEqual(newline_bypass.returncode, 64)
            self.assertIn("do not equal revised document", newline_bypass.stderr)

if __name__ == "__main__":
    unittest.main()
