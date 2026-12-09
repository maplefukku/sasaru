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
TEMPLATE = ROOT / "templates" / "playbook.md"
SCRIPTS = ROOT / "skills" / "sasaru-gate" / "scripts"
PLAN = ROOT / "skills" / "sasaru-make" / "scripts" / "plan.py"
PICK = ROOT / "skills" / "sasaru-pick" / "scripts" / "pick.py"
sys.path.insert(0, str(SCRIPTS))

from check_flow import check_flow, split_playbook  # noqa: E402

THOUSAND = "100 thousand views come from the unfinished countdown and last beat。"
MILLIONS = "millions of views come from the unfinished list ending that stays open。"
MANY_WAN = "何万回も再生されるので最後まで視線が残る形式であり、見る人は最後の拍まで残る。"
COMMENT = "comment count is the reason the format keeps going until the last beat。"
IMPRESSIONS = "ten million impressions come from the unfinished list ending that stays open。"
ZEIGARNIK = "Zeigarnik unfinished tasks keep attention until the last beat lands here。"
MACHINE = "物語の機械: 完成の名前が先に出て、普通の一手では届かない止まりが続き、その止まりがほどけるまで見る人は次の秒を待つ。人がその場でこの順を言い直せる。"
ORDINARY = (
    "the work is done after comments fill the last remaining gap until the last beat。",
    "attention stays because comments fill the unfinished last item on this format。",
    "何かのコメントで穴を埋めたくなる形式であり、見る人は最後の拍まで視線が残る約束である。",
    "数えのコメントが最後の一行まで残る形式であり、見る人は最後の拍まで残る約束である。",
    "役割が3つある形式で最後まで視線が残る文章であり、見る人は最後まで残る約束である。",
)


def story_of(text: str) -> str:
    for line in text.splitlines():
        if line.startswith("  story: "):
            return line[len("  story: ") :]
    raise SystemExit("template has no scenario.story")


def playbook_text() -> str:
    return TEMPLATE.read_text(encoding="utf-8").replace("id: replace-with-format-id", "id: flow-v4", 1)


def plan(text: str, cut: str) -> tuple[int, Path]:
    home = Path(tempfile.mkdtemp(prefix="sasaru-flow-"))
    path = home / "flow-v4.md"
    path.write_text(text, encoding="utf-8")
    content = home / "content.yaml"
    content.write_text(
        f"cut: {cut}\ndurationSec: 6\nbeats:\n  b1: {{ c1: ['完成'] }}\n  b2: {{ c1: ['着地'] }}\n",
        encoding="utf-8",
    )
    proc = subprocess.run(
        [sys.executable, str(PLAN), str(path), str(content), "--home", str(home), "--no-quote"],
        check=False,
        capture_output=True,
        text=True,
    )
    return proc.returncode, home / "cuts" / cut / "cut.json"


def case_template_is_not_a_count():
    fm = split_playbook(playbook_text())
    result = check_flow(fm)
    assert result["ok"], result


def case_thousand_views_story_is_refused():
    text = playbook_text()
    bad = text.replace(f"  story: {story_of(text)}", f"  story: {THOUSAND}", 1)
    assert check_flow(split_playbook(bad))["ok"] is False
    code, cut = plan(bad, "flow-thousand")
    assert code == 3 and not cut.exists(), (code, cut)


def case_millions_and_comment_count_are_refused():
    text = playbook_text()
    story = story_of(text)
    for label, claim in (
        ("millions", MILLIONS),
        ("comment", COMMENT),
        ("wan", MANY_WAN),
        ("impressions", IMPRESSIONS),
    ):
        bad = text.replace(f"  story: {story}", f"  story: {claim}", 1)
        code, cut = plan(bad, f"flow-{label}")
        assert code == 3 and not cut.exists(), (label, code)


def case_zeigarnik_story_still_plans():
    text = playbook_text()
    good = text.replace(f"  story: {story_of(text)}", f"  story: {ZEIGARNIK}", 1)
    assert check_flow(split_playbook(good))["ok"], check_flow(split_playbook(good))
    code, cut = plan(good, "flow-zeigarnik")
    assert code == 0 and cut.is_file(), (code, cut)


def case_ordinary_readings_still_plan():
    text = playbook_text()
    story = story_of(text)
    for i, claim in enumerate(ORDINARY):
        good = text.replace(f"  story: {story}", f"  story: {claim}", 1)
        result = check_flow(split_playbook(good))
        assert result["ok"], (claim, result)
        code, cut = plan(good, f"flow-ordinary-{i}")
        assert code == 0 and cut.is_file(), (claim, code, cut)


def case_account_pattern_thousand_is_refused():
    text = playbook_text().replace(
        MACHINE,
        "物語の機械: 完成の名前が先に出て、100 thousand views keep people watching this account until the last beat。人がその場でこの順を言い直せる。",
        1,
    )
    code, cut = plan(text, "flow-pattern-thousand")
    assert code == 3 and not cut.exists(), (code, cut)


def case_pick_skips_a_thousand_story():
    text = playbook_text()
    bad = text.replace(f"  story: {story_of(text)}", f"  story: {THOUSAND}", 1)
    with tempfile.TemporaryDirectory() as d:
        Path(d, "flow-v4.md").write_text(bad, encoding="utf-8")
        brief = Path(d) / "brief.yaml"
        brief.write_text("content:\n  kind: 勉強法のコツ\n  message: 25分で区切ると続く\n", encoding="utf-8")
        proc = subprocess.run(
            [sys.executable, str(PICK), "--brief", str(brief), "--library", d],
            check=False,
            capture_output=True,
            text=True,
        )
    result = json.loads(proc.stdout)
    assert proc.returncode == 0 and result["status"] == "empty-library", result
    assert result["skipped"] and "view-count" in result["skipped"][0]["reason"], result["skipped"]


def case_cli_on_template():
    proc = subprocess.run(
        [sys.executable, str(SCRIPTS / "check_flow.py"), "--playbook", str(TEMPLATE)],
        check=False,
        capture_output=True,
        text=True,
    )
    result = json.loads(proc.stdout)
    assert proc.returncode == 0 and result["ok"], result


def main() -> int:
    for fn in (
        case_template_is_not_a_count,
        case_thousand_views_story_is_refused,
        case_millions_and_comment_count_are_refused,
        case_zeigarnik_story_still_plans,
        case_ordinary_readings_still_plan,
        case_account_pattern_thousand_is_refused,
        case_pick_skips_a_thousand_story,
        case_cli_on_template,
    ):
        fn()
        print("ok", fn.__name__)
    return 0


if __name__ == "__main__":
    sys.exit(main())
