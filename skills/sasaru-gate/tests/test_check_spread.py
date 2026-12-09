# /// script
# requires-python = ">=3.10"
# dependencies = ["pyyaml>=6,<7", "jsonschema>=4.21,<5"]
# ///
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
SCHEMA = ROOT / "schema" / "playbook.schema.json"
TEMPLATE = ROOT / "templates" / "playbook.md"
SCRIPTS = ROOT / "skills" / "sasaru-gate" / "scripts"
PICK = ROOT / "skills" / "sasaru-pick" / "scripts" / "pick.py"
sys.path.insert(0, str(SCRIPTS))

from check_spread import check_spread, split_playbook  # noqa: E402
from validate_playbook import validate  # noqa: E402

BRIDGE = {
    "plays": {
        "mechanism": "情報の隙間。到達点の名前は先に渡されていて、そこへの道が不可能に見えるので、未完了が注意を残す",
        "trigger": "完成した物の名前が先に出て、その完成が不可能に見える。見る人は変化を見届けるまで再生を閉じない",
        "basis": "inferred",
    },
    "comments": {
        "mechanism": "見えた変化の原因を、自分の文で埋めたい。因果の穴を自分で閉じる",
        "trigger": "変化は見せるが、作り方の名前は言わない。コメントがその穴の一文になる",
        "basis": "inferred",
    },
    "shares": {
        "mechanism": "相手がまだ持っていない到達を渡す社会的通貨",
        "trigger": "名前の付いた結末が、変化のあとでしか像にならない。送る人は、その到達を相手より先に持っている",
        "basis": "inferred",
    },
}


def base():
    text = TEMPLATE.read_text(encoding="utf-8")
    fm = split_playbook(text)
    body = text.split("---\n", 2)[2]
    return fm, body


def payoff():
    return {"beats": [{"id": "b1", "role": "hook"}, {"id": "b2", "role": "payoff"}]}


def no_payoff():
    return {"beats": [{"id": "b1", "role": "hook"}, {"id": "b2", "role": "item"}]}


body_of = [None]


def spread_errors(fm):
    result = check_spread(fm)
    errs, _, _ = validate(fm, body_of[0], schema_path=str(SCHEMA), template_path=str(TEMPLATE))
    return result, [e for e in errs if e.startswith("spread:")]


def case_bridge_shape_names_three_mechanisms():
    fm = payoff()
    fm["spreadPsychology"] = BRIDGE
    result = check_spread(fm)
    assert result["ok"], result
    reading = result["spreadPsychology"]
    assert reading["watchToEnd"] is True
    mechanisms = []
    for name in ("plays", "comments", "shares"):
        part = reading[name]
        assert part["basis"] == "inferred", part
        assert part["mechanism"] != part["trigger"]
        mechanisms.append(part["mechanism"])
    assert len(set(mechanisms)) == 3
    assert "不可能" in reading["plays"]["trigger"] and "変化" in reading["plays"]["trigger"]
    assert "名前" in reading["plays"]["trigger"]
    blob = json.dumps(reading, ensure_ascii=False)
    assert "再生数" not in blob and "views" not in blob.lower()


def case_omit_on_watch_to_end_fails():
    fm, _ = base()
    assert any(b["role"] == "payoff" for b in fm["beats"])
    fm.pop("spreadPsychology")
    result, wired = spread_errors(fm)
    assert not result["ok"], result
    assert any("watched to the end" in e for e in result["errors"]), result
    assert any("watched to the end" in e for e in wired), wired
    assert result["spreadPsychology"] == {"watchToEnd": True}
    bare = check_spread(payoff())
    assert not bare["ok"] and bare["spreadPsychology"] == {"watchToEnd": True}


def case_null_is_invalid():
    fm = payoff()
    fm["spreadPsychology"] = None
    result = check_spread(fm)
    assert not result["ok"], result
    assert any("null is not a reading" in e for e in result["errors"]), result
    fm["spreadPsychology"] = dict(BRIDGE)
    fm["spreadPsychology"]["comments"] = None
    result = check_spread(fm)
    assert not result["ok"] and any("comments" in e and "null" in e for e in result["errors"]), result


VIEW_COUNT_CLAIMS = (
    "120万回再生されたから止まる",
    "1.2 million views keep people watching this format forever now",
    "10k views from the countdown structure of this format",
    "1.2M views from unfinished counting of the list",
    "再生回数120万だから最後まで見る人が止まらない",
    "a million views because the hook is strong enough here",
    "100 thousand views come from the unfinished countdown",
    "millions of views come from the unfinished list ending",
    "何万回も再生されるので最後まで視線が残る",
    "comment count is the reason the format keeps going",
    "follower count grew because the last tier stays hidden",
    "100万人が最後まで見た理由は未完了の穴である",
    "8割まで見られる密度の表で視線が残る",
    "ten million impressions come from the unfinished list ending",
)


def case_view_count_is_not_the_field():
    for claim in VIEW_COUNT_CLAIMS:
        fm = payoff()
        fm["spreadPsychology"] = json.loads(json.dumps(BRIDGE))
        fm["spreadPsychology"]["plays"]["mechanism"] = claim
        result = check_spread(fm)
        assert not result["ok"], (claim, result)
        assert any("view-count" in e for e in result["errors"]), (claim, result)
    fm = payoff()
    fm["spreadPsychology"] = json.loads(json.dumps(BRIDGE))
    fm["spreadPsychology"]["plays"]["mechanism"] = (
        "Zeigarnik unfinished tasks keep attention until the last beat lands"
    )
    allowed = check_spread(fm)
    assert allowed["ok"], allowed
    fm["spreadPsychology"]["plays"]["mechanism"] = (
        "the 1 playbook form keeps attention through the last beat"
    )
    playbook_ok = check_spread(fm)
    assert playbook_ok["ok"], playbook_ok
    for allowed_claim in (
        "the work is done after comments fill the last remaining gap",
        "attention stays because comments fill the unfinished last item",
        "何かのコメントで穴を埋めたくなる形式である仕組み",
        "数えのコメントが最後の一行まで残る形式である",
        "役割が3つある形式で最後まで視線が残る文章",
        "FOMO loop",
    ):
        fm["spreadPsychology"]["plays"]["mechanism"] = allowed_claim
        allowed_result = check_spread(fm)
        assert allowed_result["ok"], (allowed_claim, allowed_result)


def case_basis_must_be_inferred():
    fm = payoff()
    fm["spreadPsychology"] = json.loads(json.dumps(BRIDGE))
    fm["spreadPsychology"]["shares"]["basis"] = "measured"
    result = check_spread(fm)
    assert not result["ok"], result
    assert any("mark this inference as inferred" in e for e in result["errors"]), result


def case_omit_when_not_watch_to_end():
    result = check_spread(no_payoff())
    assert result["ok"], result
    assert result["spreadPsychology"] == {"watchToEnd": False}
    glued = check_spread(no_payoff() | {"spreadPsychology": None})
    assert not glued["ok"] and any("null is not a reading" in e for e in glued["errors"]), glued
    for path in (
        ROOT / "skills" / "sasaru-pick" / "tests" / "fixtures" / "playbooks" / "hands-desk-broll.md",
        ROOT / "skills" / "sasaru-pick" / "tests" / "fixtures" / "playbooks" / "screen-demo-voiceover.md",
    ):
        play = split_playbook(path.read_text(encoding="utf-8"))
        assert "spreadPsychology" not in play
        got = check_spread(play)
        assert got["ok"] and got["spreadPsychology"] == {"watchToEnd": False}, (path.name, got)


def case_shipped_playbooks_are_words():
    import jsonschema

    schema = json.loads(SCHEMA.read_text(encoding="utf-8"))
    validator = jsonschema.Draft202012Validator(schema, format_checker=jsonschema.FormatChecker())
    paths = list((ROOT / "playbooks").glob("*.md"))
    paths.append(TEMPLATE)
    paths.append(ROOT / "skills" / "sasaru-make" / "examples" / "caption-only-smoke.md")
    paths.append(ROOT / "skills" / "sasaru-pick" / "tests" / "fixtures" / "playbooks" / "list-countdown-captions.md")
    paths.append(ROOT / "skills" / "sasaru-pick" / "tests" / "fixtures" / "playbooks" / "talking-confession.md")
    for path in paths:
        play = split_playbook(path.read_text(encoding="utf-8"))
        errors = sorted(validator.iter_errors(play), key=lambda e: list(e.absolute_path))
        assert not errors, (path.name, [f"{list(e.absolute_path)}: {e.message}" for e in errors[:4]])
        got = check_spread(play)
        assert got["ok"] and got["spreadPsychology"]["watchToEnd"] is True, (path.name, got)
        for name in ("plays", "comments", "shares"):
            assert got["spreadPsychology"][name]["basis"] == "inferred"


def case_copied_mechanism_is_refused():
    fm = payoff()
    fm["spreadPsychology"] = json.loads(json.dumps(BRIDGE))
    copied = fm["spreadPsychology"]["plays"]["mechanism"]
    fm["spreadPsychology"]["comments"]["mechanism"] = copied
    fm["spreadPsychology"]["shares"]["mechanism"] = copied
    result = check_spread(fm)
    assert not result["ok"], result
    assert any("copied" in e for e in result["errors"]), result
    spaced = payoff()
    spaced["spreadPsychology"] = json.loads(json.dumps(BRIDGE))
    base = spaced["spreadPsychology"]["plays"]["mechanism"]
    spaced["spreadPsychology"]["comments"]["mechanism"] = base + " "
    spaced["spreadPsychology"]["shares"]["mechanism"] = base + "  "
    spaced_result = check_spread(spaced)
    assert not spaced_result["ok"], spaced_result
    assert any("copied" in e for e in spaced_result["errors"]), spaced_result
    cased = payoff()
    cased["spreadPsychology"] = json.loads(json.dumps(BRIDGE))
    cased["spreadPsychology"]["comments"]["mechanism"] = base.swapcase()
    cased["spreadPsychology"]["shares"]["mechanism"] = base
    cased_result = check_spread(cased)
    assert not cased_result["ok"], cased_result
    zw = payoff()
    zw["spreadPsychology"] = json.loads(json.dumps(BRIDGE))
    zw["spreadPsychology"]["comments"]["mechanism"] = base + "\u200b"
    zw["spreadPsychology"]["shares"]["mechanism"] = base
    zw_result = check_spread(zw)
    assert not zw_result["ok"], zw_result


def case_short_mechanism_is_not_words():
    fm = payoff()
    fm["spreadPsychology"] = json.loads(json.dumps(BRIDGE))
    fm["spreadPsychology"]["plays"]["mechanism"] = "FOMO"
    result = check_spread(fm)
    assert not result["ok"], result
    assert any("psychological mechanism" in e for e in result["errors"]), result


def case_pick_skips_a_view_count():
    src = (ROOT / "skills" / "sasaru-pick" / "tests" / "fixtures" / "playbooks" / "list-countdown-captions.md").read_text(encoding="utf-8")
    old = "数えの未完了。約束した個数に届くまで、課題が閉じない"
    for claim in (
        "120万回再生されたから止まる",
        "1.2 million views keep people watching this format forever now",
        "100 thousand views come from the unfinished countdown",
    ):
        with tempfile.TemporaryDirectory() as d:
            Path(d, "list-countdown-captions.md").write_text(src.replace(old, claim), encoding="utf-8")
            brief = Path(d) / "brief.yaml"
            brief.write_text("content:\n  kind: 勉強法のコツ\n", encoding="utf-8")
            proc = subprocess.run(
                [sys.executable, str(PICK), "--brief", str(brief), "--library", d],
                check=False, capture_output=True, text=True,
            )
        result = json.loads(proc.stdout)
        assert proc.returncode == 0, (claim, proc.stderr)
        assert result["status"] == "empty-library", (claim, result)
        assert result["skipped"] and "view-count" in result["skipped"][0]["reason"], (claim, result["skipped"])


def case_cli_on_template():
    proc = subprocess.run(
        [sys.executable, str(SCRIPTS / "check_spread.py"), "--playbook", str(TEMPLATE)],
        check=False, capture_output=True, text=True,
    )
    result = json.loads(proc.stdout)
    assert proc.returncode == 0 and result["ok"] and result["spreadPsychology"]["watchToEnd"] is True, result


def case_cli_alias_cycle_is_unreadable():
    cycle = (
        "---\n"
        "schema: x\n"
        "subject: &s\n"
        "  words: *s\n"
        "beats:\n"
        "  - {id: b1, role: payoff}\n"
        "---\n"
        "body\n"
    )
    with tempfile.NamedTemporaryFile("w", suffix=".md", delete=False, encoding="utf-8") as f:
        f.write(cycle)
        path = f.name
    try:
        proc = subprocess.run(
            [sys.executable, str(SCRIPTS / "check_spread.py"), "--playbook", path],
            check=False, capture_output=True, text=True,
        )
    finally:
        Path(path).unlink(missing_ok=True)
    assert proc.returncode == 2, (proc.returncode, proc.stderr, proc.stdout)
    result = json.loads(proc.stdout)
    assert result["ok"] is False
    assert any("unreadable" in e and "yaml alias cycle" in e for e in result["errors"]), result


def main() -> int:
    global body_of
    _, body = base()
    body_of = [body]
    tests = [
        case_bridge_shape_names_three_mechanisms,
        case_omit_on_watch_to_end_fails,
        case_null_is_invalid,
        case_view_count_is_not_the_field,
        case_copied_mechanism_is_refused,
        case_short_mechanism_is_not_words,
        case_basis_must_be_inferred,
        case_omit_when_not_watch_to_end,
        case_shipped_playbooks_are_words,
        case_pick_skips_a_view_count,
        case_cli_on_template,
        case_cli_alias_cycle_is_unreadable,
    ]
    failed = 0
    for fn in tests:
        try:
            fn()
        except Exception as exc:
            failed += 1
            print(f"FAIL {fn.__name__}: {exc}", file=sys.stderr)
        else:
            print(f"ok {fn.__name__}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
