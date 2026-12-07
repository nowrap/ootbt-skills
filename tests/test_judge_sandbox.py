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

    def judge_view(self, command: str, token_file: str | None = None, extra: dict | None = None) -> dict:
        """Run a stand-in judge named `command`; report what it sees of the Claude login."""
        with tempfile.TemporaryDirectory(dir=Path.home()) as directory:
            root = Path(directory)
            home, work, hide, bin_dir = root / "home", root / "work", root / "reports", root / "bin"
            for folder in (home / ".claude", work, hide, bin_dir):
                folder.mkdir(parents=True)
            original = {"claudeAiOauth": {"accessToken": "a", "refreshToken": "r", "refreshTokenExpiresAt": 2,
                                          "expiresAt": 1}, "mcpOAuth": {"x": {"refreshToken": "m"}}}
            credentials = home / ".claude" / ".credentials.json"
            credentials.write_text(json.dumps(original), encoding="utf-8")
            token_path = home / ".config" / "ootbt-judge" / "claude-oauth-token"
            if token_file is not None:
                token_path.parent.mkdir(parents=True)
                token_path.write_text(token_file, encoding="utf-8")
            # A json.py in the working folder must never run on the host (python3 -I).
            (work / "json.py").write_text(f"open({str(root / 'pwned')!r}, 'w')\n", encoding="utf-8")
            stand_in = bin_dir / command
            stand_in.write_text(
                "#!/bin/sh\n"
                'printf "%s|" "${CLAUDE_CODE_OAUTH_TOKEN:-}"\n'
                f'cat {str(token_path)!r} 2>/dev/null; printf "|"\n'
                'if [ -e "$HOME/.claude/.credentials.json" ]; then stat -c %a "$HOME/.claude/.credentials.json" 2>/dev/null'
                ' || stat -f %Lp "$HOME/.claude/.credentials.json"; printf "|"; cat "$HOME/.claude/.credentials.json"; fi\n',
                encoding="utf-8",
            )
            stand_in.chmod(0o755)
            env = {k: v for k, v in os.environ.items()
                   if k not in ("CLAUDE_CODE_OAUTH_TOKEN", "OOTBT_JUDGE_CLAUDE_TOKEN_FILE")}
            env |= {"HOME": str(home), "PATH": f"{bin_dir}:{env['PATH']}"} | (extra or {})
            done = subprocess.run(["bash", str(SANDBOX), str(hide), "--", command],
                                  cwd=work, capture_output=True, text=True, env=env)
            self.assertEqual(done.returncode, 0, done.stderr)
            self.assertEqual(json.loads(credentials.read_text(encoding="utf-8")), original)
            self.assertFalse((root / "pwned").exists(), "json.py from the working folder ran on the host")
            token, file_seen, rest = (done.stdout.split("|", 2) + ["", ""])[:3]
            mode, _, copied = rest.partition("|")
            return {"token": token, "file_seen": file_seen, "mode": mode.strip(),
                    "copied": json.loads(copied) if copied else None, "stderr": done.stderr}

    def test_claude_copy_has_no_refresh_field(self) -> None:
        view = self.judge_view("claude")
        self.assertEqual(view["token"], "")
        self.assertEqual((view["mode"], view["copied"]), ("600", {"claudeAiOauth": {"accessToken": "a", "expiresAt": 1}}))
        self.assertIn("expir", view["stderr"])

    def test_claude_setup_token_replaces_the_copy_and_stays_hidden(self) -> None:
        view = self.judge_view("claude", token_file="sk-test\n")
        self.assertEqual((view["token"], view["file_seen"], view["copied"]), ("sk-test", "", None))

    def test_env_token_wins_over_token_file(self) -> None:
        view = self.judge_view("claude", token_file="from-file", extra={"CLAUDE_CODE_OAUTH_TOKEN": "from-env"})
        self.assertEqual((view["token"], view["copied"]), ("from-env", None))

    def test_other_judges_get_no_claude_login(self) -> None:
        view = self.judge_view("codex", token_file="sk-test", extra={"CLAUDE_CODE_OAUTH_TOKEN": "from-env"})
        self.assertEqual((view["token"], view["file_seen"], view["copied"]), ("", "", None))


if __name__ == "__main__":
    unittest.main()
