# /// script
# requires-python = ">=3.10"
# dependencies = ["pyyaml>=6,<7", "jsonschema>=4.21,<5"]
# ///

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
SCHEMA = ROOT / "schema" / "playbook.schema.json"
TEMPLATE = ROOT / "templates" / "playbook.md"
SCRIPTS = ROOT / "skills" / "sasaru-gate" / "scripts"
sys.path.insert(0, str(SCRIPTS))

from check_placement import check_placement, pitch_shaped, split_playbook  # noqa: E402
from validate_playbook import validate  # noqa: E402


def base():
    text = TEMPLATE.read_text(encoding="utf-8")
    fm = split_playbook(text)
    body = text.split("---\n", 2)[2]
    return fm, body


def placement_errors(fm, content=None):
    result = check_placement(fm, content)
    errs, _, _ = validate(fm, body_of[0], schema_path=str(SCHEMA), template_path=str(TEMPLATE))
    return result, [e for e in errs if e.startswith("placement:")]


body_of = [None]


def case_missing_on_product_route():
    fm, _ = base()
    fm["contentRoute"] = "in-world"
    fm.pop("productPlacement", None)
    result, wired = placement_errors(fm)
    assert not result["ok"], result
    assert any("product route" in e for e in result["errors"]), result
    assert any("product route" in e for e in wired), wired
    assert result["productPlacement"] == {"slot": False}
    assert "end-card" not in json.dumps(result["productPlacement"])


def case_pitch_subject():
    fm, _ = base()
    fm["subject"] = {"of": "reference-world", "words": "商品の機能を紹介してダウンロードして"}
    result, wired = placement_errors(fm)
    assert not result["ok"], result
    assert any("pitch-shaped" in e for e in result["errors"]), result
    assert any("pitch-shaped" in e for e in wired), wired
    script = check_placement(base()[0], {"subject": "商品の機能を紹介してダウンロードして"})
    assert not script["ok"] and any("content.subject" in e for e in script["errors"]), script


def case_omit_when_no_slot():
    fm, body = base()
    assert "productPlacement" not in fm
    result = check_placement(fm)
    errs, _, _ = validate(fm, body, schema_path=str(SCHEMA), template_path=str(TEMPLATE))
    assert result["ok"], result
    assert result["productPlacement"] == {"slot": False}
    assert not any(e.startswith("placement:") for e in errs), errs
    for path in sorted((ROOT / "playbooks").glob("*.md")):
        play = split_playbook(path.read_text(encoding="utf-8"))
        got = check_placement(play)
        assert got["ok"] and got["productPlacement"] == {"slot": False}, (path.name, got)


def case_null_is_not_an_end_card():
    fm, _ = base()
    fm["productPlacement"] = None
    result, wired = placement_errors(fm)
    assert not result["ok"], result
    assert any("null is not a placement" in e for e in result["errors"]), result
    assert any("null is not a placement" in e for e in wired), wired
    assert result["productPlacement"].get("role") != "end-card"


def case_in_world_prop_passes():
    fm, _ = base()
    fm["contentRoute"] = "in-world"
    fm["productPlacement"] = {
        "beat": "b2",
        "role": "prop",
        "directness": "世界の小道具として一度だけ映し、名前は出さない",
    }
    result = check_placement(fm)
    assert result["ok"], result
    assert result["productPlacement"]["role"] == "prop"
    assert result["productPlacement"]["slot"] is True


def case_end_card_mapping_is_pitch_shaped():
    fm, _ = base()
    fm["productPlacement"] = {
        "beat": "b2",
        "role": "end-card",
        "directness": "最後に名前だけ出す",
    }
    result = check_placement(fm, {"endCard": {"of": "product", "words": "buy now"}})
    assert not result["ok"], result
    assert any("content.endCard" in e for e in result["errors"]), result
    cta = check_placement(fm, {"endCard": {"cta": "今すぐダウンロード"}})
    assert not cta["ok"] and any("content.endCard" in e for e in cta["errors"]), cta


def case_pitch_shaped_does_not_follow_cycles():
    cycle = {}
    cycle["of"] = "reference-world"
    cycle["words"] = cycle
    assert pitch_shaped(cycle) is False
    nested = {"of": "product", "words": cycle}
    assert pitch_shaped(nested) is True


def case_bare_directness_is_not_words():
    fm, _ = base()
    fm["productPlacement"] = {"beat": "b2", "role": "prop", "directness": "true"}
    result = check_placement(fm)
    assert not result["ok"], result
    assert any("directness" in e for e in result["errors"]), result


def case_english_and_download_now_are_pitch():
    fm, _ = base()
    for words in ("Download the app now", "今すぐダウンロード"):
        fm["subject"] = {"of": "reference-world", "words": words}
        result = check_placement(fm)
        assert not result["ok"] and any("pitch-shaped" in e for e in result["errors"]), (words, result)
    assert pitch_shaped("アプリの使い方") is False
    assert pitch_shaped("今すぐ試して") is True
    assert pitch_shaped("商品の機能を紹介してダウンロードして") is True


def case_study_copy_is_not_a_pitch():
    for words in ("今すぐ試せる勉強法を一つ見せる", "参考書をダウンロードして読んだ日の話"):
        assert pitch_shaped(words) is False, words
        fm, _ = base()
        fm["subject"] = {"of": "reference-world", "words": words}
        result = check_placement(fm)
        assert result["ok"], (words, result)


def case_content_subject_list_is_pitch():
    result = check_placement(base()[0], {"subject": ["商品の機能を紹介してダウンロードして"]})
    assert not result["ok"] and any("content.subject" in e for e in result["errors"]), result
    nested = check_placement(base()[0], {"subject": {"text": "商品の機能を紹介してダウンロードして"}})
    assert not nested["ok"] and any("content.subject" in e for e in nested["errors"]), nested


def case_unknown_beat_is_not_a_placement():
    fm, _ = base()
    fm["productPlacement"] = {
        "beat": "b99",
        "role": "prop",
        "directness": "世界の小道具として一度だけ映し、名前は出さない",
    }
    result = check_placement(fm)
    assert not result["ok"], result
    assert any("beat" in e for e in result["errors"]), result


def case_cli_cycle_does_not_crash():
    import tempfile

    text = TEMPLATE.read_text(encoding="utf-8")
    text = text.replace(
        "  words: 参照の世界で起きる出来事を一文で書く\n",
        "  words: &s\n    of: reference-world\n    extra: *s\n",
    )
    with tempfile.NamedTemporaryFile("w", suffix=".md", delete=False, encoding="utf-8") as fh:
        fh.write(text)
        path = fh.name
    proc = subprocess.run(
        [sys.executable, str(SCRIPTS / "check_placement.py"), "--playbook", path],
        check=False, capture_output=True, text=True,
    )
    Path(path).unlink()
    blob = (proc.stdout or "") + (proc.stderr or "")
    assert proc.returncode == 3, (proc.returncode, proc.stdout, proc.stderr)
    assert "RecursionError" not in blob


def case_cli_on_template():
    proc = subprocess.run(
        [sys.executable, str(SCRIPTS / "check_placement.py"), "--playbook", str(TEMPLATE)],
        check=False, capture_output=True, text=True,
    )
    result = json.loads(proc.stdout)
    assert proc.returncode == 0 and result["ok"] and result["productPlacement"] == {"slot": False}, result


def main() -> int:
    global body_of
    _, body = base()
    body_of = [body]
    tests = [
        case_missing_on_product_route,
        case_pitch_subject,
        case_omit_when_no_slot,
        case_null_is_not_an_end_card,
        case_in_world_prop_passes,
        case_end_card_mapping_is_pitch_shaped,
        case_pitch_shaped_does_not_follow_cycles,
        case_bare_directness_is_not_words,
        case_english_and_download_now_are_pitch,
        case_study_copy_is_not_a_pitch,
        case_content_subject_list_is_pitch,
        case_unknown_beat_is_not_a_placement,
        case_cli_cycle_does_not_crash,
        case_cli_on_template,
    ]
    failed = 0
    for fn in tests:
        try:
            fn()
        except AssertionError as exc:
            failed += 1
            print(f"FAIL {fn.__name__}: {exc}", file=sys.stderr)
        else:
            print(f"ok {fn.__name__}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
