from __future__ import annotations

import json
import os
import platform
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

SANDBOX = Path(__file__).resolve().parents[1] / "lib" / "judge-sandbox.sh"
SUPPORTED = (platform.system() == "Linux" and shutil.which("bwrap")) or (
    platform.system() == "Darwin" and shutil.which("sandbox-exec")
)


@unittest.skipUnless(SUPPORTED, "needs bubblewrap (Linux/WSL) or sandbox-exec (macOS)")
class JudgeSandboxTest(unittest.TestCase):
    def run_sandboxed(self, work: Path, hide: Path, *command: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            ["bash", str(SANDBOX), str(hide), "--", *command], cwd=work, capture_output=True, text=True
        )

    def test_reads_work_but_blocks_writes_and_hidden_reports(self) -> None:
        with tempfile.TemporaryDirectory(dir=Path.home()) as directory:
            work = Path(directory) / "work"
            hide = Path(directory) / "reports"
            work.mkdir()
            hide.mkdir()
            (work / "subject.md").write_text("subject", encoding="utf-8")
            (hide / "other-judge.md").write_text("secret", encoding="utf-8")

            done = self.run_sandboxed(work, hide, "cat", "subject.md")
            self.assertEqual((done.returncode, done.stdout), (0, "subject"), done.stderr)

            done = self.run_sandboxed(work, hide, "/bin/sh", "-c", "echo x > written.txt")
            self.assertNotEqual(done.returncode, 0)
            self.assertFalse((work / "written.txt").exists())

            done = self.run_sandboxed(work, hide, "cat", str(hide / "other-judge.md"))
            self.assertNotEqual(done.returncode, 0)
            self.assertNotIn("secret", done.stdout)
            self.assertEqual(sorted(p.name for p in hide.iterdir()), ["other-judge.md"])

    def claude_login_seen_by_judge(self, token_file: str | None) -> tuple[str, dict]:
        with tempfile.TemporaryDirectory(dir=Path.home()) as directory:
            home = Path(directory) / "home"
            work = Path(directory) / "work"
            hide = Path(directory) / "reports"
            for folder in (home / ".claude", work, hide):
                folder.mkdir(parents=True)
            original = {"claudeAiOauth": {"accessToken": "a", "refreshToken": "r", "expiresAt": 1}}
            credentials = home / ".claude" / ".credentials.json"
            credentials.write_text(json.dumps(original), encoding="utf-8")
            env = {k: v for k, v in os.environ.items() if k != "CLAUDE_CODE_OAUTH_TOKEN"} | {"HOME": str(home)}
            if token_file is not None:
                (home / ".config" / "ootbt-judge").mkdir(parents=True)
                (home / ".config" / "ootbt-judge" / "claude-oauth-token").write_text(token_file, encoding="utf-8")
            script = 'printf "%s|" "${CLAUDE_CODE_OAUTH_TOKEN:-}"; cat "$HOME/.claude/.credentials.json" 2>/dev/null || true'
            done = subprocess.run(
                ["bash", str(SANDBOX), str(hide), "--", "/bin/sh", "-c", script],
                cwd=work, capture_output=True, text=True, env=env,
            )
            self.assertEqual(done.returncode, 0, done.stderr)
            self.assertEqual(json.loads(credentials.read_text(encoding="utf-8")), original)
            token, _, copied = done.stdout.partition("|")
            return token, json.loads(copied) if copied else {}

    def test_claude_copy_has_no_refresh_token(self) -> None:
        token, copied = self.claude_login_seen_by_judge(None)
        self.assertEqual(token, "")
        self.assertEqual(copied, {"claudeAiOauth": {"accessToken": "a", "expiresAt": 1}})

    def test_claude_setup_token_replaces_the_copy(self) -> None:
        token, copied = self.claude_login_seen_by_judge("sk-test\n")
        self.assertEqual((token, copied), ("sk-test", {}))


if __name__ == "__main__":
    unittest.main()
