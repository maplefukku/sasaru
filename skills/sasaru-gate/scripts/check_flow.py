# /// script
# requires-python = ">=3.10"
# dependencies = ["pyyaml>=6,<7"]
# ///
"""Read verbalization, spread, and scenario for a watched-to-the-end playbook.

Usage: uv run --script check_flow.py --playbook <playbook.md>
Prints one JSON object. Exit 0 pass, 2 unreadable input, 3 the reading failed.
"""
import argparse
import json
import re
import sys
from pathlib import Path

import yaml

QTY = re.compile(
    r"(?:"
    r"\d[\d,.]*"
    r"|\b(?:tens?|hundreds?|thousands?|millions?|billions?)\b"
    r"|\b(?:one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve)\b"
    r"|\b(?:twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety)\b"
    r"|\b(?:hundred|thousand|million|billion)s?\b"
    r"|万|億|千|百|何万|何億|何千|何百"
    r")",
    re.IGNORECASE,
)
SPREAD = re.compile(
    r"(?:"
    r"\bviews?\b|\bplays?\b|\bplayed\b|\bcomments?\b|\bshares?\b|\blikes?\b"
    r"|\bwatchers?\b|\bviewers?\b|\bwatched\b|\bfollowers?\b|\bimpressions?\b"
    r"|再生|視聴|コメント|シェア|いいね|高評価|保存|フォロワー|インプレッション|完走|万人"
    r")",
    re.IGNORECASE,
)
MARK = re.compile(r"(?:数(?!え)|\bcounts?\b|率|(?<=\d)割|\bpercent\b|%|％)", re.IGNORECASE)
SKIP = {("spread", "comment", "count")}


def split_playbook(text):
    m = re.match(r"^---\n(.*?)\n---\n?(.*)$", text, re.S)
    if not m:
        raise ValueError("no YAML frontmatter between --- lines")
    loaded = yaml.safe_load(m.group(1))
    if not isinstance(loaded, dict):
        raise ValueError("frontmatter is not a mapping")
    return loaded


def _count_claim(value) -> bool:
    if isinstance(value, bool):
        return False
    if isinstance(value, (int, float)):
        return True
    if not isinstance(value, str):
        return False
    qty = QTY.search(value) is not None
    noun = SPREAD.search(value) is not None
    mark = MARK.search(value) is not None
    return (qty and noun) or (noun and mark) or (qty and mark)


def _walk(obj, path, errors, seen):
    if isinstance(obj, (dict, list)):
        ident = id(obj)
        if ident in seen:
            return
        seen.add(ident)
    if isinstance(obj, str):
        if tuple(path) in SKIP:
            return
        if _count_claim(obj):
            errors.append(".".join(path) + ": this field is words, not a view-count claim.")
        return
    if isinstance(obj, dict):
        for key, value in obj.items():
            _walk(value, path + [str(key)], errors, seen)
        return
    if isinstance(obj, list):
        for i, value in enumerate(obj):
            _walk(value, path + [str(i)], errors, seen)


def check_flow(playbook) -> dict:
    errors = []
    fm = playbook if isinstance(playbook, dict) else {}
    if not isinstance(playbook, dict):
        errors.append("playbook: frontmatter is not a mapping")
        return {"ok": False, "errors": errors}
    seen = set()
    for key in ("verbalization", "spread", "scenario"):
        if key in fm:
            _walk(fm[key], [key], errors, seen)
    return {"ok": not errors, "errors": errors}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--playbook", required=True)
    args = ap.parse_args(argv)
    try:
        fm = split_playbook(Path(args.playbook).read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, ValueError, yaml.YAMLError, RecursionError) as exc:
        print(json.dumps({"ok": False, "errors": [f"unreadable: {exc}"]}, ensure_ascii=False))
        return 2
    result = check_flow(fm)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result["ok"] else 3


if __name__ == "__main__":
    sys.exit(main())
