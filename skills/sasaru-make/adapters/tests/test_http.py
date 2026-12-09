import unittest

from helpers import ADAPTERS

from _lib.errors import ProviderError
from _lib.http import hostname, require_public_https


class PublicHttps(unittest.TestCase):
    def test_trailing_dot_localhost_is_blocked(self):
        for url in (
            "https://localhost./r.mp4",
            "https://foo.localhost./r.mp4",
            "https://metadata.google.internal./latest/meta-data/",
            "https://printer.local/r.mp4",
        ):
            with self.assertRaises(ProviderError, msg=url):
                require_public_https(url)

    def test_public_hostname_is_allowed(self):
        require_public_https("https://vidgen.x.ai/out/req-1.mp4")
        require_public_https("https://api.x.ai./v1/videos/r")

    def test_hostname_strips_trailing_dot(self):
        self.assertEqual(hostname("https://localhost./x"), "localhost")
        self.assertEqual(hostname("https://API.X.AI./v1"), "api.x.ai")

    def test_ip_and_http_still_blocked(self):
        for url in (
            "http://vidgen.x.ai/r.mp4",
            "https://127.0.0.1/r.mp4",
            "https://169.254.169.254/latest/",
            "https://2130706433/secret",
            "https://127.1/secret",
            "https://0x7f000001/secret",
            "https://0177.0.0.1/secret",
        ):
            with self.assertRaises(ProviderError, msg=url):
                require_public_https(url)


# helpers is imported so unittest discovery on this folder keeps ADAPTERS on sys.path
assert ADAPTERS.name == "adapters"


if __name__ == "__main__":
    unittest.main()
