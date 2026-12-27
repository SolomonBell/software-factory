import re
import tomllib
from pathlib import Path

import pytest

from software_factory import cli, projects
from software_factory.projects import Project
from software_factory.settings import SettingsError

ROOT = Path(__file__).parent.parent


def write(folder, text):
    (folder / "projects.toml").write_text(text, encoding="utf-8")


def entry(name='"owner/repo"', priority="1", extra=""):
    lines = ["[[project]]"]
    if name is not None:
        lines.append(f"name = {name}")
    if priority is not None:
        lines.append(f"priority = {priority}")
    return "\n".join([*lines, extra, ""])


def problems(text):
    with pytest.raises(SettingsError) as error:
        projects.parse(tomllib.loads(text))
    return error.value.problems


def test_the_file_lists_projects(tmp_path):
    write(tmp_path, entry('"a/one"') + entry('"b/two"', "7", "paused = true"))
    assert projects.load(tmp_path) == [
        Project("a/one", 1, paused=False),
        Project("b/two", 7, paused=True),
    ]


@pytest.mark.parametrize(
    "name", ["a/b", "Some-Owner/my_app.js", "0x/.github", "a_b/-repo"]
)
def test_names_that_github_uses_are_accepted(name):
    assert projects.parse({"project": [{"name": name, "priority": 1}]})


def test_the_command_prints_the_order_of_work(tmp_path, capsys):
    write(
        tmp_path,
        entry('"o/later"', "3")
        + entry('"o/asleep"', "2", "paused = true")
        + entry('"o/beta"', "2")
        + entry('"o/Zulu"', "1", "paused = true")
        + entry('"o/Alpha"', "2", "paused = false")
        + entry('"o/first"', "1"),
    )
    assert cli.main(["projects", str(tmp_path)]) == 0
    assert capsys.readouterr().out == (
        "o/first, priority 1\n"
        "o/Alpha, priority 2\n"
        "o/beta, priority 2\n"
        "o/later, priority 3\n"
        "o/Zulu, priority 1, paused\n"
        "o/asleep, priority 2, paused\n"
    )


@pytest.mark.parametrize(
    "name",
    [
        '"repo"',
        '"a/b/c"',
        '"a/my repo"',
        '"https://github.com/a/b"',
        '"a/b\\n"',
        '"a/b.git"',
        '"a/b.GIT"',
        '"a/."',
        '"a/.."',
        '"-a/b"',
        '"a.b/c"',
        '"a/"',
        '"/b"',
        '"a/bé"',
        "5",
    ],
)
def test_a_wrong_name_is_refused(name):
    (problem,) = problems(entry(name))
    assert problem.startswith('project 1: name must be like "owner/repo", not ')


@pytest.mark.parametrize("priority", ['"1"', "1.5", "1.0", "true", "0", "-2"])
def test_a_priority_that_is_not_a_whole_number_is_refused(priority):
    (problem,) = problems(entry(priority=priority))
    assert problem.startswith("project 1: priority must be a whole number")


@pytest.mark.parametrize(
    "text, problem",
    [
        (entry(name=None), "project 1: name is required"),
        (entry(priority=None), "project 1: priority is required"),
        (
            entry(extra='paused = "yes"'),
            "project 1: paused must be true or false, not 'yes'",
        ),
        (entry() + entry(), "project 2: 'owner/repo' is listed twice"),
        (entry() + entry('"Owner/REPO"'), "project 2: 'Owner/REPO' is listed twice"),
        ("colour = 1\n" + entry(), "unknown setting: 'colour'"),
        (entry(extra="pause = true"), "project 1: unknown setting: 'pause'"),
    ],
)
def test_a_wrong_entry_is_refused(text, problem):
    assert problems(text) == [problem]


@pytest.mark.parametrize(
    "text",
    ["", "project = []", 'project = "a/b"', '[project]\nname = "a/b"\npriority = 1'],
)
def test_a_file_without_a_list_of_projects_is_refused(text):
    assert problems(text) == [
        "project must be a list of one or more [[project]] entries"
    ]


def test_an_entry_that_is_not_a_table_is_refused():
    assert problems('project = ["a/b"]') == ["project 1: must be a [[project]] entry"]


@pytest.mark.parametrize("content", [b"[[project]\n", b"\xff"])
def test_a_broken_file_is_refused(tmp_path, capsys, content):
    (tmp_path / "projects.toml").write_bytes(content)
    assert cli.main(["projects", str(tmp_path)]) == 1
    assert "error: projects.toml is not valid TOML" in capsys.readouterr().err


def test_all_problems_are_listed_at_once(tmp_path, capsys):
    write(
        tmp_path,
        entry('"nope"')
        + entry('"a/b"', "1.5")
        + entry('"A/B"')
        + entry('"c/d"', extra="colour = 1"),
    )
    assert cli.main(["projects", str(tmp_path)]) == 1
    printed = capsys.readouterr()
    assert printed.out == ""
    assert printed.err == (
        "error: project 1: name must be like \"owner/repo\", not 'nope'\n"
        "error: project 2: priority must be a whole number, 1 or more, not 1.5\n"
        "error: project 3: 'A/B' is listed twice\n"
        "error: project 4: unknown setting: 'colour'\n"
    )


def test_without_the_file_only_this_project_is_worked_on(tmp_path, capsys):
    assert cli.main(["projects", str(tmp_path)]) == 0
    printed = capsys.readouterr()
    assert printed.out == (
        "No projects.toml, so the factory works on this project only.\n"
    )
    assert printed.err == ""


def test_a_folder_that_does_not_exist_is_an_error(tmp_path, capsys):
    assert cli.main(["projects", str(tmp_path / "missing")]) == 1
    printed = capsys.readouterr()
    assert printed.out == ""
    assert "error: no such folder" in printed.err


def test_the_docs_show_an_example_and_its_order():
    page = (ROOT / "docs" / "projects.md").read_text(encoding="utf-8")
    example = re.search(r"```toml\n(.*?)```", page, re.DOTALL)[1]
    output = re.search(r"```text\n(.*?)```", page, re.DOTALL)[1]
    found = projects.parse(tomllib.loads(example))
    assert any(project.paused for project in found)
    assert output == projects.text(found) + "\n"
    tried = "Several runs have worked on two projects since December 26, 2026"
    assert tried in " ".join(page.split())


def test_the_readme_links_to_the_page():
    assert "](docs/projects.md)" in (ROOT / "README.md").read_text(encoding="utf-8")


def test_one_project_can_be_the_home(tmp_path):
    write(tmp_path, entry('"a/one"', extra="home = true") + entry('"b/two"'))
    home, other = projects.load(tmp_path)
    assert (home.home, other.home) == (True, False)
    assert projects.text([home, other]) == "a/one, priority 1, home\nb/two, priority 1"
    assert projects.log_name(tmp_path, "A/One") is None
    assert projects.log_name(tmp_path, "b/two") == "b/two"
    two = entry('"a/one"', extra="home = true") + entry('"b/two"', extra="home = true")
    assert problems(two) == ["only one project can have home = true"]
    assert "home must be true" in problems(entry(extra="home = 1"))[0]
