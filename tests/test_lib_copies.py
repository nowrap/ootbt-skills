"""lib/ is the single source of the shared judge tooling. Each skill that uses it carries a
byte-identical copy in <skill>/lib/, so every skill works when installed on its own (no symlinks,
no skill calling another skill). After changing lib/, refresh the copies with:

    python tests/test_lib_copies.py sync
"""
from __future__ import annotations

import shutil
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LIB = ROOT / "lib"
LIB_SKILLS = ("ootbt-dual-judge-markdown-review", "ootbt-mr-review", "ootbt-review",
              "ootbt-ticket-technical-ak-review")


def files(directory: Path) -> dict[str, bytes]:
    return {
        path.relative_to(directory).as_posix(): path.read_bytes()
        for path in sorted(directory.rglob("*"))
        if path.is_file() and "__pycache__" not in path.parts
    }


class LibCopiesTest(unittest.TestCase):
    def test_every_skill_copy_equals_lib(self) -> None:
        source = files(LIB)
        self.assertTrue(source)
        for skill in LIB_SKILLS:
            with self.subTest(skill=skill):
                copy = files(ROOT / "skills" / skill / "lib")
                differing = sorted(name for name in source.keys() | copy.keys() if source.get(name) != copy.get(name))
                self.assertEqual(differing, [], "run: python tests/test_lib_copies.py sync")


if __name__ == "__main__":
    if sys.argv[1:] == ["sync"]:
        for skill in LIB_SKILLS:
            target = ROOT / "skills" / skill / "lib"
            shutil.rmtree(target, ignore_errors=True)
            shutil.copytree(LIB, target, ignore=shutil.ignore_patterns("__pycache__"))
        print(f"synced lib/ into {len(LIB_SKILLS)} skills")
    else:
        unittest.main()
