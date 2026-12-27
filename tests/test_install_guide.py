"""A beginner can follow the setup guides from the first line to the last."""

import os
import re
import shlex
import subprocess
import sys
from datetime import datetime
from pathlib import Path

import pytest

from software_factory import schedule, upcoming

REPO = Path(__file__).parent.parent
GUIDE = (REPO / "docs" / "install.md").read_text(encoding="utf-8")
SCHEDULE = (REPO / "docs" / "schedule.md").read_text(encoding="utf-8")
BUILDER = ".claude/agents/builder.md"

on_unix = pytest.mark.skipif(sys.platform == "win32", reason="these are Unix commands")


def part(heading):
    return GUIDE.split(f"\n## {heading}\n")[1].split("\n## ")[0]


def step(section, number):
    return re.split(r"^\d\. ", section, flags=re.MULTILINE)[number]


def block(text, language, start=""):
    """The first code block in this language that starts with these words."""
    found = re.findall(rf"^```{language}\n(.*?)^```$", text, re.MULTILINE | re.DOTALL)
    return next(content for content in found if content.startswith(start))


@pytest.fixture
def follow(tmp_path):
    """Run commands from the guide in the folder that holds the factory's clone."""
    (tmp_path / "software-factory").mkdir()
    tools = tmp_path / "tools"
    tools.mkdir()
    command = tools / "factory"
    python = shlex.quote(sys.executable)
    code = "import sys; from software_factory.cli import main; sys.exit(main())"
    command.write_text(f'#!/bin/sh\nexec {python} -c "{code}" "$@"\n')
    command.chmod(0o755)
    path = f"{tools}{os.pathsep}{os.environ['PATH']}"

    def run(commands):
        result = subprocess.run(
            ["bash", "-e", "-c", commands],
            cwd=tmp_path / "software-factory",
            env=os.environ | {"PATH": path},
            capture_output=True,
            text=True,
        )
        assert result.returncode == 0, result.stderr
        return result.stdout

    return run


def test_the_start_says_what_you_need_get_and_must_do_yourself():
    start = GUIDE.split("\n## 1. Run the command\n")[0]
    for title in (
        "**What you will have at the end:**",
        "**What you need:**",
        "**What only the project's owner can do:**",
    ):
        assert title in start
    owner = start.split("**What only the project's owner can do:**")[1].split("\n\n")[0]
    for word in ("permission", "secret", "labels", "`main`", "scheduled"):
        assert word in owner


def test_the_guide_is_shorter_than_before():
    assert len(GUIDE.split()) < 2377


@on_unix
def test_a_new_project_and_its_removal_work_as_written(follow, tmp_path):
    first = part("1. Run the command")
    assert first.index("```sh\ncd ..\n```") < first.index("```sh\nfactory new ")
    follow(block(first, "sh", "cd ..") + block(first, "sh", "factory new "))
    assert not list((tmp_path / "software-factory").iterdir())
    root = tmp_path / "my-app"
    settings = (root / "factory.toml").read_bytes()
    assert (root / ".claude" / "factory-files.json").is_file()
    (root / BUILDER).write_text("mine\n")

    remove = block(part("Take it out again"), "sh", "factory install ")
    out = follow(remove.replace("path/to/project", str(root)))
    assert BUILDER in out.split("Left as they are")[1]
    assert (root / BUILDER).read_text() == "mine\n"
    assert (root / "factory.toml").read_bytes() == settings
    assert [path for path in (root / ".claude").rglob("*") if path.is_file()] == [
        root / BUILDER
    ]
    assert not (root / ".github").exists()


def test_the_placeholder_is_explained_before_its_first_command():
    explained = GUIDE.index("`path/to/project` stands for")
    assert explained < GUIDE.index("factory install path/to/project")


def test_the_hours_are_added_before_main_is_protected():
    setup = part("2. Finish the setup")
    assert "**Commit and push.**" in step(setup, 2)
    assert "`schedule.toml`" in step(setup, 2)
    assert "**Protect `main`.**" in step(setup, 4)


def test_one_task_is_tried_before_the_schedule_is_on():
    last = step(part("2. Finish the setup"), 6)
    assert last.index("(#3-try-one-task)") < last.index("claude.ai/code/routines")


def test_an_update_gets_into_a_protected_main_through_a_branch():
    section = part("Update the files")
    fresh = section.index("`git switch main` and `git pull`")
    assert fresh < section.index("factory install path/to/project --update")
    commands = block(section, "sh", "cd path/to/project")
    [branch] = re.findall(r"^git switch -c (\S+)$", commands, re.MULTILINE)
    assert f"git push -u origin {branch}\n" in commands
    # The check on GitHub refuses changed factory files in branches of the factory.
    assert not branch.startswith("claude/factory-")


def test_the_example_schedule_gives_the_seven_lines_in_the_guide(tmp_path):
    example = block(SCHEDULE, "toml", "timezone")
    options = block(SCHEDULE, "toml", "nonstop_until") + block(
        SCHEDULE, "toml", "tasks_at_once"
    )
    shown = block(SCHEDULE, "text", "Monday 2027-01-04").rstrip("\n")
    assert len(shown.splitlines()) == 7
    for content in (example, example + options):
        (tmp_path / "schedule.toml").write_text(content, encoding="utf-8")
        hours = schedule.load(tmp_path)
        afternoon = datetime(2027, 1, 4, 15, tzinfo=hours.timezone)
        assert upcoming.text(hours, afternoon) == shown


def test_the_schedule_guide_speaks_about_the_readers_project():
    assert "this repo" not in SCHEDULE
    assert "your project's main folder" in SCHEDULE
    assert "pip install tzdata" in SCHEDULE
