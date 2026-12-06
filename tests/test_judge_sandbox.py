from __future__ import annotations

import platform
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

SANDBOX = Path(__file__).resolve().parents[1] / "skills" / "ootbt-dual-judge-markdown-review" / "scripts" / "judge-sandbox.sh"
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


if __name__ == "__main__":
    unittest.main()
