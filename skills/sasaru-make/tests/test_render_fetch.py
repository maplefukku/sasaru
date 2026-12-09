"""Fetch URL and filename gates for render_code_motion.py. No network."""

from __future__ import annotations

import importlib.util
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "render_code_motion.py"


def load_mod():
    spec = importlib.util.spec_from_file_location("render_code_motion", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class RenderFetch(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.m = load_mod()

    def test_dest_name_rejects_path_segments(self):
        self.assertEqual(self.m.dest_name("NotoSansJP-Regular.ttf"), "NotoSansJP-Regular.ttf")
        for name in ("../evil.ttf", "ofl/foo.ttf", "..", ".", "", "/etc/passwd"):
            with self.assertRaises(self.m.InputError, msg=name):
                self.m.dest_name(name)

    def test_fetch_url_must_be_allowlisted_https(self):
        for url in (
            "http://cdn.jsdelivr.net/npm/gsap.min.js",
            "https://evil.example/gsap.min.js",
            "https://cdn.jsdelivr.net.evil.example/x",
            "file:///etc/passwd",
        ):
            with self.assertRaises(self.m.InputError, msg=url):
                self.m.require_https_host(url, self.m.FETCH_HOSTS)

    def test_jsdelivr_and_github_raw_are_allowed(self):
        self.m.require_https_host(
            "https://cdn.jsdelivr.net/npm/gsap@3.14.2/dist/gsap.min.js", self.m.FETCH_HOSTS
        )
        self.m.require_https_host(
            "https://raw.githubusercontent.com/google/fonts/main/ofl/notosansjp/NotoSansJP-Regular.ttf",
            self.m.FETCH_HOSTS,
        )
        self.m.require_https_host("https://api.github.com/repos/google/fonts/contents/ofl/x", self.m.API_HOSTS)


if __name__ == "__main__":
    unittest.main()
