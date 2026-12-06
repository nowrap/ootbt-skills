from __future__ import annotations

import importlib.util
import unittest
from pathlib import Path

SPEC = importlib.util.spec_from_file_location(
    "validate_publication", Path(__file__).with_name("validate_publication.py")
)
VALIDATOR = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(VALIDATOR)


class PublicationPatternTest(unittest.TestCase):
    def test_ticket_keys_flagged_but_generic_tokens_pass(self) -> None:
        pattern = VALIDATOR.FORBIDDEN["concrete ticket key"]
        self.assertTrue(pattern.search("see ABCD" + "-24"))
        for text in ("GPT-5", "SHA-256", "UTF-8", "EXAMPLE-1", "TICKET-12"):
            self.assertIsNone(pattern.search(text), text)

    def test_sandbox_bypass_flags_flagged_but_prohibition_text_passes(self) -> None:
        pattern = VALIDATOR.FORBIDDEN["sandbox bypass"]
        self.assertTrue(pattern.search("codex exec --sandbox " + "danger-full-access"))
        self.assertTrue(pattern.search("codex exec -s " + "danger-full-access"))
        self.assertIsNone(pattern.search("no retry with `danger-full-access`"))


if __name__ == "__main__":
    unittest.main()
