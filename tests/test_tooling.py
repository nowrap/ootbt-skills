from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "lib"
DUAL_JUDGE_SCRIPTS = ROOT / "skills" / "ootbt-dual-judge-markdown-review" / "scripts"


class ToolingSmokeTest(unittest.TestCase):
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

    def test_claude_parser_joins_all_report_blocks_from_stream(self) -> None:
        rows = [
            {"type": "assistant", "message": {"content": [{"type": "text", "text": "Status: reading files."}]}},
            {"type": "assistant", "message": {"content": [{"type": "tool_use", "name": "Read"}]}},
            {"type": "assistant", "message": {"content": [{"type": "text", "text": "# Review\n\nPart 1"}]}},
            {"type": "assistant", "message": {"content": [{"type": "text", "text": "Part 2"}]}},
            {
                "type": "result",
                "result": "Part 2",
                "is_error": False,
                "modelUsage": {"claude-fable-5-1": {"inputTokens": 2, "outputTokens": 3}},
                "permission_denials": [],
            },
        ]
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            raw = root / "raw.jsonl"
            report = root / "report.md"
            metrics = root / "metrics.json"
            raw.write_text("\n".join(json.dumps(row) for row in rows) + "\n", encoding="utf-8")
            completed = subprocess.run(
                [sys.executable, str(SCRIPTS / "parse-agent-output.py"), "claude", str(raw), str(report), str(metrics)],
                capture_output=True,
                text=True,
            )
            self.assertEqual(completed.returncode, 0, completed.stderr)
            text = report.read_text(encoding="utf-8")
            self.assertTrue(text.startswith("# Review"), text)
            self.assertIn("Part 1", text)
            self.assertIn("Part 2", text)
            self.assertNotIn("Status: reading files.", text)

    def test_agy_parser_keeps_text_after_last_tool_and_observed_model(self) -> None:
        def step(kind: str, **extra: object) -> dict:
            return {"event": "step_update", "step_update": {"step_type": kind, **extra}}
        rows = [
            {"event": "init", "init": {"model": "gemini-4-carbon-high"}},
            step("agent_response", text_delta="Ich lese erst."),
            step("tool", tool_name="run_command", state="DONE"),
            step("agent_response", text_delta="# Review\n\nTeil "),
            step("agent_response", text_delta="eins"),
            {"event": "result", "result": {"status": "SUCCESS", "response": "eins", "conversation_id": "c1",
                                           "usage": {"input_tokens": 5, "output_tokens": 2}}},
        ]
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            raw, report, metrics = root / "raw.jsonl", root / "report.md", root / "metrics.json"
            raw.write_text("\n".join(json.dumps(row) for row in rows) + "\n", encoding="utf-8")
            completed = subprocess.run(
                [sys.executable, str(SCRIPTS / "parse-agent-output.py"), "agy", str(raw), str(report), str(metrics)],
                capture_output=True,
                text=True,
            )
            self.assertEqual(completed.returncode, 0, completed.stderr)
            self.assertEqual("# Review\n\nTeil eins\n", report.read_text(encoding="utf-8"))
            meta = json.loads(metrics.read_text(encoding="utf-8"))
            self.assertEqual("gemini-4-carbon-high", meta["model"])
            self.assertEqual([], meta["permission_denials"])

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
                str(DUAL_JUDGE_SCRIPTS / "validate-revision.py"),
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
