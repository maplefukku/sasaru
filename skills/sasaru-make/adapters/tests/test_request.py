import unittest
from pathlib import Path

from _lib.errors import InputError
from _lib.request import parse


TTS = {
    "need": "tts",
    "cutId": "cut-01",
    "text": "hello",
    "durationSec": 5,
    "aspect": "9:16",
    "fps": 30,
    "inputs": [],
}


class RequestParse(unittest.TestCase):
    def test_null_beat_is_input_error(self):
        with self.assertRaises(InputError) as ctx:
            parse({**TTS, "beat": None}, Path("/tmp"))
        self.assertIn("beat", str(ctx.exception))

    def test_missing_beat_is_input_error(self):
        with self.assertRaises(InputError) as ctx:
            parse(TTS, Path("/tmp"))
        self.assertIn("beat", str(ctx.exception))

    def test_all_beat_parses(self):
        req = parse({**TTS, "beat": "all"}, Path("/tmp"))
        self.assertEqual(req.beat, "all")
        self.assertEqual(req.need, "tts")


if __name__ == "__main__":
    unittest.main()
