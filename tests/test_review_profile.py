from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

VALIDATOR = Path(__file__).resolve().parents[1] / "lib" / "validate-report.py"
REPORT = """# Review — Judge A

## Gesamturteil

TRÄGT MIT ÄNDERUNGEN. {filler}

## Befunde

### HOCH
- Claim mit Beleg `subject.md:1`, Gegenprobe und Evidenzstatus BELEGT. {filler}

## Methodengrenzen

Nur gelesen, nichts ausgeführt; Laufzeitverhalten UNBEKANNT. {filler}
"""


class ReviewProfileTest(unittest.TestCase):
    def validate(self, report: str) -> subprocess.CompletedProcess[str]:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "r.md").write_text(report, encoding="utf-8")
            (root / "MANIFEST.txt").write_text("x", encoding="utf-8")
            (root / "m.json").write_text(
                json.dumps({"terminal_completion": True, "provider": "anthropic", "permission_denials": []}),
                encoding="utf-8",
            )
            return subprocess.run(
                [sys.executable, str(VALIDATOR), "--profile", "review", "--title", "# Review — Judge A",
                 "--report", str(root / "r.md"), "--source", str(root / "MANIFEST.txt"), "--metrics", str(root / "m.json")],
                capture_output=True, text=True,
            )

    def test_accepts_three_section_review(self) -> None:
        done = self.validate(REPORT.format(filler="Begründung. " * 40))
        self.assertEqual(done.returncode, 0, done.stderr)

    def test_accepts_merge_recommendation_as_verdict(self) -> None:
        report = REPORT.format(filler="Begründung. " * 40).replace("TRÄGT MIT ÄNDERUNGEN", "NACH KORREKTUR")
        done = self.validate(report)
        self.assertEqual(done.returncode, 0, done.stderr)

    def test_rejects_missing_findings_section(self) -> None:
        done = self.validate(REPORT.format(filler="Begründung. " * 40).replace("## Befunde", "## Notizen"))
        self.assertNotEqual(done.returncode, 0)
        self.assertIn("## Befunde", done.stderr)


if __name__ == "__main__":
    unittest.main()
