"""--id must be kebab-case before ingest writes work/<id>/."""

from __future__ import annotations

import importlib.util
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "ingest.py"


def load_mod():
    spec = importlib.util.spec_from_file_location("sasaru_ingest", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class IngestId(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.m = load_mod()

    def test_accepts_kebab_case(self):
        self.assertTrue(self.m.valid_playbook_id("plan-vs-reality-before-after"))
        self.assertTrue(self.m.valid_playbook_id("a"))

    def test_rejects_path_segments(self):
        for pid in ("../outside", "foo/bar", "foo\\bar", "", "Work", "a_b", "-x", "x-", "a--b"):
            self.assertFalse(self.m.valid_playbook_id(pid), pid)

    def test_rejects_too_long(self):
        self.assertFalse(self.m.valid_playbook_id("a" * 65))


if __name__ == "__main__":
    unittest.main()
