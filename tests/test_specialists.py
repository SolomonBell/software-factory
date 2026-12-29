"""Tests for the specialists and their files."""

import re
from pathlib import Path

import pytest

from software_factory import settings, specialists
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
    for reader, own, other in [
        ("builder", "- Boil the water.\n\n- Wait.", "Taste"),
        ("reviewer", "- Taste it.", "Boil"),
    ]:
        text = show(found, ["tea-maker"], reader)
        assert text.startswith(f"{specialists.ORDER}\n\nfor every specialist\n\n- ")
        assert text.endswith(f"\n\ntea-maker\n\n{own}")
        assert other not in text


def test_the_shared_rules_come_once_for_two_specialists():
    text = specialists.instructions(specialists.load(), NAMES[:2], "builder")
    assert text.count("\n\nfor every specialist\n") == 1
    assert text.index("Look first") < text.index(f"\n\n{NAMES[0]}\n")


SKILL = """\
---
use: The tea is green.
---

1. Wait until the water is less hot.
"""
SETTINGS = '[project]\nname = "cafe"\n[commands]\ntest = "true"\n'


def project(root, changes="", files=()):
    """A project with its own tea maker, and what it changes."""
    own = root / ".specialists"
    own.mkdir(parents=True)
    write(own)
    (root / "factory.toml").write_text(SETTINGS + changes, encoding="utf-8")
    for name, text in files:
        (own / name).parent.mkdir(parents=True, exist_ok=True)
        (own / name).write_text(text, encoding="utf-8")
    return root


def test_only_the_builder_gets_the_skills_with_their_files(tmp_path):
    root = project(tmp_path, files=[("tea-maker/green.md", SKILL)])
    found = specialists.for_project(root)
    text = specialists.instructions(found, ["tea-maker"], "builder")
    file = root.resolve() / ".specialists/tea-maker/green.md"
    assert text.endswith(f"- green: The tea is green. {file}")
    assert "Wait until" not in text
    assert "green" not in specialists.instructions(found, ["tea-maker"], "reviewer")


def test_a_project_can_add_a_skill_to_one_of_the_factory(tmp_path):
    root = project(tmp_path, files=[("data-cleaner/tea.md", SKILL)])
    text = specialists.instructions(
        specialists.for_project(root), ["data-cleaner"], "builder"
    )
    assert "- tea: The tea is green. " in text


def test_a_skill_of_the_project_takes_the_place_of_one_with_its_name(tmp_path):
    first = project(tmp_path / "a", files=[("tea-maker/green.md", SKILL)])
    found = specialists.for_project(first)
    other = tmp_path / "b" / "tea-maker"
    other.mkdir(parents=True)
    (other / "green.md").write_text(SKILL.replace("is green", "is mine"), "utf-8")
    [(name, use, file)] = specialists.with_skills(found, tmp_path / "b")[
        "tea-maker"
    ].skills
    assert (name, use) == ("green", "The tea is mine.")
    assert file.is_relative_to(other.resolve())


def test_a_project_adds_rules_and_checks_for_the_right_reader(tmp_path, capsys):
    changes = (
        '[specialists.data-cleaner]\nrules = ["Month first"]\nchecks = ["9 digits"]\n'
    )
    root = str(project(tmp_path, changes))
    for reader, mine, other in [
        ("builder", "Month first", "9 digits"),
        ("reviewer", "9 digits", "Month first"),
    ]:
        options = ["data-cleaner", "tea-maker", "--for", reader, "--root", root]
        assert main(["specialists", *options]) == 0
        out = capsys.readouterr().out
        assert (
            f"\n\nFrom the owner of this project, for the data-cleaner:\n\n- {mine}"
            in out
        )
        assert other not in out
        assert out.count("From the owner") == 1


def test_a_project_can_switch_one_off(tmp_path, capsys):
    root = str(project(tmp_path, "[specialists.data-cleaner]\noff = true\n"))
    assert main(["specialists", "--root", root]) == 0
    listed = capsys.readouterr().out
    assert "data-cleaner: " not in listed
    assert "tea-maker: " in listed
    options = ["data-cleaner", "--for", "builder", "--root", root]
    assert main(["specialists", *options]) == 1
    assert "factory.toml switches off data-cleaner" in capsys.readouterr().err


def test_check_refuses_changes_to_an_unknown_specialist(tmp_path, capsys):
    root = project(tmp_path, "[specialists.wizard]\noff = true\n")
    assert main(["check", str(root)]) == 1
    assert "no specialist called wizard" in capsys.readouterr().err


@pytest.mark.parametrize(
    "name, text, problem",
    [
        ("wizard/magic.md", SKILL, "wizard/magic.md belongs to no specialist"),
        ("tea-maker/green.md", "Just wait.\n", "tea-maker/green.md needs a line with"),
        (
            "data-cleaner.md",
            FILE.replace("tea-maker", "data-cleaner"),
            "uses the name data-cleaner itself",
        ),
        ("shared.md", FILE.replace("tea-maker", "shared"), "uses the name shared"),
        ("shared/rules.md", SKILL, "can't have a folder called shared"),
        ("tea-maker/green.txt", SKILL, "green.txt is in the wrong place or has"),
        ("tea-maker/.green.md", SKILL, "tea-maker/.green.md is in the wrong place"),
        ("tea-maker/green.MD", SKILL, "green.MD is in the wrong place or has"),
        ("tea-maker/more/green.md", SKILL, "tea-maker/more is in the wrong place"),
    ],
)
def test_wrong_files_of_a_project_are_refused(tmp_path, name, text, problem):
    root = project(tmp_path, files=[(name, text)])
    with pytest.raises(SpecialistError, match=problem):
        specialists.for_project(root)


def test_no_task_may_change_what_a_project_added():
    found = settings.loads(SETTINGS)
    assert found.protects(".specialists/tea-maker/green.md")
    assert found.protects(".specialists")  # A link could take the folder's place.
    assert found.protects("factory.toml")
    assert not found.protects("specialists/tea.md")


def test_githubs_check_does_not_delete_what_a_project_added():
    checks = (REPO / "src/software_factory/checks.yml").read_text(encoding="utf-8")
    assert "rm -r .factory\n" in checks
    assert settings.OWN not in checks


@pytest.mark.parametrize("name", ["green.md", ".green.md", ".DS_Store"])
def test_links_are_refused(tmp_path, name):
    root = project(tmp_path)
    (root / "notes.md").write_text(SKILL, encoding="utf-8")
    (root / ".specialists" / "tea-maker").mkdir()
    link = root / ".specialists" / "tea-maker" / name
    link.symlink_to(root / "notes.md")
    with pytest.raises(SpecialistError, match=f"tea-maker/{name} is a link"):
        specialists.for_project(root)


def test_a_link_in_place_of_the_folder_is_refused(tmp_path):
    root = project(tmp_path)
    (root / ".specialists").rename(root / "notes")
    (root / ".specialists").symlink_to(root / "notes")
    with pytest.raises(SpecialistError, match="must be a folder, and not a link"):
        specialists.for_project(root)


def test_a_file_that_is_not_text_is_named(tmp_path, capsys):
    root = project(tmp_path, files=[("tea-maker/green.md", SKILL)])
    file = root / ".specialists" / "tea-maker" / "green.md"
    file.write_bytes(b"\xff\xfe")
    assert main(["check", str(root)]) == 1
    assert "can't read green.md" in capsys.readouterr().err


def test_small_differences_between_editors_do_not_matter(tmp_path):
    root = project(tmp_path, files=[(".DS_Store", "x"), ("tea-maker/green.md", SKILL)])
    file = root / ".specialists" / "tea-maker" / "green.md"
    text = SKILL.rstrip().replace("\n", "\r\n")
    file.write_bytes(text.encode("utf-8-sig"))
    [(name, use, _)] = specialists.for_project(root)["tea-maker"].skills
    assert (name, use) == ("green", "The tea is green.")


@pytest.mark.parametrize("file", sorted(FOLDER.glob("*/*.md")), ids=str)
def test_a_skill_is_short(file):
    assert len(file.read_text(encoding="utf-8")) <= 3000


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


def test_the_command_says_when_it_sees_no_project(tmp_path, capsys):
    root = project(tmp_path)
    below = root / "data"
    below.mkdir()
    assert main(["specialists", "--root", str(below)]) == 0
    assert "no factory.toml in" in capsys.readouterr().err
    assert main(["specialists", "--root", str(root)]) == 0
    assert capsys.readouterr().err == ""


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
    listed = re.findall(r"\(\.\./\.claude/specialists/([a-z-]+)\.md\)", text)
    assert sorted(listed) == NAMES


@pytest.mark.parametrize("name", NAMES)
def test_catalog_separates_worked_examples_from_independent_review(name):
    found = specialists.load(FOLDER)
    role = found[name]
    build = specialists.instructions(found, [name], "builder")
    review = specialists.instructions(found, [name], "reviewer")
    assert role.builder in build and role.builder not in review
    assert role.reviewer in review and role.reviewer not in build
    assert role.skills
    for _, _, path in role.skills:
        assert str(path) in build and str(path) not in review
        example = path.read_text(encoding="utf-8").split("---\n\n", 1)[1].strip()
        assert example and example not in build and example not in review


def test_catalog_size_in_readme_tracks_planner_choices():
    readme = (REPO / "README.md").read_text(encoding="utf-8")
    assert f"[{len(NAMES)} specialists](docs/specialists.md#the-list)" in readme
