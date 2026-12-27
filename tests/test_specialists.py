"""Tests for the specialists and their files."""

import re
from pathlib import Path

import pytest

from software_factory import specialists
from software_factory.cli import main
from software_factory.specialists import SpecialistError

REPO = Path(__file__).parents[1]
FOLDER = REPO / ".claude" / "specialists"
NAMES = [path.stem for path in sorted(FOLDER.glob("*.md"))]
FILE = """\
---
name: tea-maker
use: The task makes tea. Not for coffee.
---

## Build

- Boil the water.

- Wait.

## Review

- Taste it.
"""


def write(folder, name="tea-maker", text=FILE):
    (folder / f"{name}.md").write_text(text, encoding="utf-8")
    return folder


def test_each_reader_gets_only_its_own_part(tmp_path):
    found = specialists.load(write(tmp_path))
    assert specialists.choices(found) == (
        "tea-maker: The task makes tea. Not for coffee."
    )
    show = specialists.instructions
    assert show(found, ["tea-maker"], "builder") == (
        "tea-maker\n\n- Boil the water.\n\n- Wait."
    )
    assert show(found, ["tea-maker"], "reviewer") == "tea-maker\n\n- Taste it."


@pytest.mark.parametrize(
    "old, new",
    [
        ("name: tea-maker\n", ""),
        ("name: tea-maker", "name: Tea Maker"),
        ("use: The task makes tea. Not for coffee.", "use: "),
        ("## Build", "## Make"),
        ("## Review\n\n- Taste it.\n", ""),
        ("- Taste it.\n", ""),
    ],
)
def test_an_incomplete_file_is_refused(tmp_path, old, new):
    assert old in FILE
    write(tmp_path, text=FILE.replace(old, new))
    with pytest.raises(SpecialistError, match="tea-maker.md needs"):
        specialists.load(tmp_path)


def test_a_file_must_have_the_name_of_its_specialist(tmp_path):
    write(tmp_path, name="coffee-maker")
    with pytest.raises(SpecialistError, match="coffee-maker.md calls itself tea-maker"):
        specialists.load(tmp_path)


def test_the_command_lists_all_of_them(capsys):
    assert main(["specialists"]) == 0
    lines = capsys.readouterr().out.splitlines()
    assert [line.partition(": ")[0] for line in lines] == NAMES


def test_the_command_shows_two_at_once(capsys):
    names = ["security-hole-fixer", "data-cleaner"]
    assert main(["specialists", *names, "--for", "reviewer"]) == 0
    out = capsys.readouterr().out
    assert out.index("security-hole-fixer\n") < out.index("data-cleaner\n")
    assert "Count for yourself" in out
    assert "Never change the raw file" not in out


@pytest.mark.parametrize(
    "options, problem",
    [
        (["data-cleaner"], "a name and --for go together"),
        (["--for", "builder"], "a name and --for go together"),
        (["wizard", "--for", "builder"], "no specialist called wizard"),
        (["data-cleaner"] * 2 + ["--for", "builder"], "named twice"),
        ([*NAMES[:3], "--for", "builder"], "at most 2"),
    ],
)
def test_wrong_choices_are_refused(capsys, options, problem):
    assert main(["specialists", *options]) == 1
    captured = capsys.readouterr()
    assert problem in captured.err
    assert captured.out == ""


@pytest.mark.parametrize("name", NAMES)
def test_a_specialist_is_short_and_says_what_it_is_not_for(name):
    one = specialists.load(FOLDER)[name]
    assert "Not for" in one.use
    assert len(one.use) <= 250
    # They are read again for every task, so a long one costs usage each time.
    assert len(one.builder) + len(one.reviewer) <= 4500


def test_the_docs_list_all_of_them():
    text = (REPO / "docs" / "specialists.md").read_text(encoding="utf-8")
    assert sorted(re.findall(r"\(\.\./\.claude/specialists/(.+)\.md\)", text)) == NAMES
