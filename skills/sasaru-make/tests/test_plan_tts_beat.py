# /// script
# requires-python = ">=3.10"
# dependencies = ["pyyaml>=6,<7"]
# ///
"""plan.py must not write beat:null for a whole-cut TTS step."""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
PLAN = ROOT / "skills" / "sasaru-make" / "scripts" / "plan.py"
PLAYBOOK = ROOT / "skills" / "sasaru-make" / "examples" / "caption-only-smoke.md"


def main() -> int:
    text = PLAYBOOK.read_text(encoding="utf-8").replace("  voice: none\n", "  voice: tts-voiceover\n", 1)
    with tempfile.TemporaryDirectory() as home:
        pb = Path(home) / "caption-only-smoke.md"
        pb.write_text(text, encoding="utf-8")
        content = Path(home) / "content.yaml"
        content.write_text(
            "cut: tts-cut\ndurationSec: 10\nbeats:\n  b1: { c1: ['問い'] }\n  b2: { c1: ['中'] }\n  b3: { c1: ['結び'] }\n",
            encoding="utf-8",
        )
        proc = subprocess.run(
            [sys.executable, str(PLAN), str(pb), str(content), "--home", home, "--no-quote"],
            check=False, capture_output=True, text=True,
        )
        if proc.returncode != 0:
            print(proc.stderr, proc.stdout, file=sys.stderr)
            return 1
        req_path = Path(home) / "cuts" / "tts-cut" / "requests" / "tts-all.json"
        if not req_path.is_file():
            print("missing", req_path, file=sys.stderr)
            return 1
        req = json.loads(req_path.read_text(encoding="utf-8"))
        if req.get("beat") != "all":
            print(json.dumps(req, ensure_ascii=False), file=sys.stderr)
            return 1
    print("ok plan tts beat")
    return 0


if __name__ == "__main__":
    sys.exit(main())
