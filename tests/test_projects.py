import io
import json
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


def item(name, waiting=1, last_worked=None):
    return {"name": name, "waiting": waiting, "last_worked": last_worked}


def choose(monkeypatch, folder, items, *args):
    text = items if isinstance(items, str) else json.dumps(items)
    monkeypatch.setattr("sys.stdin", io.StringIO(text))
    return cli.main(["projects", "next", *(args or [str(folder)])])


def listed(folder, *found):
    """Write a list of projects, each as (name, priority) or with paused too."""
    text = ""
    for name, priority, *paused in found:
        extra = "paused = true" if paused else ""
        text += entry(f'"{name}"', str(priority), extra)
    write(folder, text)


@pytest.mark.parametrize("named", [True, False])
def test_next_prints_one_project_as_it_is_listed(tmp_path, capsys, monkeypatch, named):
    listed(tmp_path, ("Owner/Website", 1), ("owner/game", 2))
    items = [
        item("owner/WEBSITE", 2, "2026-12-24T03:10:00+00:00"),
        item("owner/game"),
    ]
    if named:
        assert choose(monkeypatch, tmp_path, items) == 0
    else:
        monkeypatch.chdir(tmp_path)
        monkeypatch.setattr("sys.stdin", io.StringIO(json.dumps(items)))
        assert cli.main(["projects", "next"]) == 0
    printed = capsys.readouterr()
    assert printed.out == "Owner/Website\n"
    assert printed.err == ""


def test_next_skips_paused_projects_and_those_without_tasks(
    tmp_path, capsys, monkeypatch
):
    listed(tmp_path, ("o/paused", 1, True), ("o/empty", 1), ("o/ready", 3))
    items = [item("o/paused", 50), item("o/empty", 0), item("o/ready")]
    assert choose(monkeypatch, tmp_path, items) == 0
    assert capsys.readouterr().out == "o/ready\n"


OLD = "2026-12-01T00:00:00+00:00"
NEW = "2026-12-24T00:00:00+00:00"


@pytest.mark.parametrize(
    "priorities, times, winner",
    [
        # A lower number wins, although it was worked on more recently.
        ((2, 1), (OLD, NEW), "o/b"),
        ((1, 1), (NEW, OLD), "o/b"),
        # 23:00 UTC is earlier than 01:00 UTC the next day, though its text is later.
        (
            (1, 1),
            ("2026-12-02T01:00:00+00:00", "2026-12-02T04:00:00+05:00"),
            "o/b",
        ),
        ((1, 1), (OLD, None), "o/b"),
        ((1, 1), (OLD, OLD), "o/a"),
        ((1, 1), (None, None), "o/a"),
    ],
)
def test_next_goes_by_priority_then_wait_then_list_order(
    tmp_path, capsys, monkeypatch, priorities, times, winner
):
    listed(tmp_path, ("o/b", priorities[1]), ("o/a", priorities[0]))
    items = [item("o/b", 1, times[1]), item("o/a", 1, times[0])]
    assert choose(monkeypatch, tmp_path, items) == 0
    assert capsys.readouterr().out == f"{winner}\n"


@pytest.mark.parametrize(
    "paused, waiting, reason",
    [
        ((True, True), (1, 0), "every project is paused"),
        ((True, False), (1, 0), "only paused projects have waiting tasks"),
        ((True, False), (0, 0), "no project has a waiting task"),
    ],
)
def test_next_says_why_there_is_nothing_to_do(
    tmp_path, capsys, monkeypatch, paused, waiting, reason
):
    names = ("o/a", "o/b")
    listed(
        tmp_path,
        *((n, 1, *([True] if p else [])) for n, p in zip(names, paused, strict=True)),
    )
    items = [item(name, count) for name, count in zip(names, waiting, strict=True)]
    assert choose(monkeypatch, tmp_path, items) == 0
    printed = capsys.readouterr()
    assert printed.out == f"Stop: {reason}\n"
    assert printed.err == ""


def refused(capsys):
    printed = capsys.readouterr()
    assert printed.out == ""
    return printed.err


UNKNOWN = "error: item 2: 'o/new' is not in projects.toml\n"
MISSING = "error: 'o/b' is in projects.toml but missing in the input\n"


@pytest.mark.parametrize(
    "paused, names, errors",
    [
        ((), ["o/a", "o/new", "o/b"], UNKNOWN),
        ((), ["o/a"], MISSING),
        ((True,), ["o/a"], MISSING),
        ((), ["o/a", "o/new"], UNKNOWN + MISSING),
    ],
)
def test_next_refuses_an_unknown_or_missing_project(
    tmp_path, capsys, monkeypatch, paused, names, errors
):
    listed(tmp_path, ("o/a", 1), ("o/b", 2, *paused))
    assert choose(monkeypatch, tmp_path, [item(name) for name in names]) == 1
    assert refused(capsys) == errors


TIME_RULE = "item 1: last_worked must be null or a time with a time zone, not "
WAITING_RULE = "item 1: waiting must be a whole number, 0 or more, not "
OBJECT_RULE = "item 1: it must be an object with name, waiting and last_worked"


@pytest.mark.parametrize(
    "items, problem",
    [
        ("[", "the input is not valid JSON: "),
        ("[" * 100_000, "the input is not valid JSON: "),
        ("{}", "the input must be a list of projects"),
        (["o/a"], OBJECT_RULE),
        ([{"name": "o/a", "waiting": 1}], "item 1: last_worked is missing"),
        ([item("o/a") | {"colour": 1}], "item 1: unknown key 'colour'"),
        ([item(5)], "item 1: name must be text, not 5"),
        ([item("o/a", -1)], WAITING_RULE + "-1"),
        ([item("o/a", 1.5)], WAITING_RULE + "1.5"),
        ([item("o/a", "1")], WAITING_RULE + "'1'"),
        ([item("o/a", True)], WAITING_RULE + "True"),
        ([item("o/a", 1, 5)], TIME_RULE + "5"),
        ([item("o/a", 1, "today")], TIME_RULE + "'today'"),
        ([item("o/a", 1, "2026-12-24T03:10:00")], TIME_RULE),
        ([item("o/a"), item("O/A")], "item 2: 'O/A' is given twice"),
    ],
)
def test_next_refuses_wrong_input(tmp_path, capsys, monkeypatch, items, problem):
    listed(tmp_path, ("o/a", 1))
    assert choose(monkeypatch, tmp_path, items) == 1
    assert f"error: {problem}" in refused(capsys)


def test_next_refuses_input_that_is_not_utf_8(tmp_path, capsys, monkeypatch):
    listed(tmp_path, ("o/a", 1))
    stdin = io.TextIOWrapper(io.BytesIO(b"\xff"), encoding="utf-8")
    monkeypatch.setattr("sys.stdin", stdin)
    assert cli.main(["projects", "next", str(tmp_path)]) == 1
    assert "error: the input is not UTF-8" in refused(capsys)


def test_next_needs_a_list_of_projects(tmp_path, capsys, monkeypatch):
    assert choose(monkeypatch, tmp_path, []) == 1
    assert refused(capsys) == (
        f"error: no projects.toml in {tmp_path}, so there is no list to choose from\n"
    )


def test_next_needs_a_folder_that_exists(tmp_path, capsys, monkeypatch):
    assert choose(monkeypatch, tmp_path / "missing", []) == 1
    assert "error: no such folder" in refused(capsys)


def test_next_changes_no_files(tmp_path, monkeypatch):
    listed(tmp_path, ("o/a", 1))

    def files():
        return {path: path.read_bytes() for path in tmp_path.rglob("*")}

    before = files()
    assert choose(monkeypatch, tmp_path, [item("o/a")]) == 0
    assert files() == before


def test_two_folders_are_still_a_usage_error(capsys):
    with pytest.raises(SystemExit) as stop:
        cli.main(["projects", "a", "b"])
    assert stop.value.code == 2
    assert "unrecognized arguments: b" in refused(capsys)


@pytest.mark.parametrize("args", [["./next"], []])
def test_the_list_of_a_folder_called_next(tmp_path, capsys, monkeypatch, args):
    folder = tmp_path / "next"
    folder.mkdir()
    listed(folder, ("o/a", 1))
    monkeypatch.chdir(tmp_path if args else folder)
    assert cli.main(["projects", *args]) == 0
    assert capsys.readouterr().out == "o/a, priority 1\n"


def test_the_docs_show_how_to_choose(tmp_path, capsys, monkeypatch):
    page = (ROOT / "docs" / "projects.md").read_text(encoding="utf-8")
    write(tmp_path, re.search(r"```toml\n(.*?)```", page, re.DOTALL)[1])
    section = page.split("## Try the choice by hand")[1]
    given = re.search(r"<<'END'\n(.*?)END\n", section, re.DOTALL)[1]
    output = re.search(r"```text\n(.*?)```", section, re.DOTALL)[1]
    assert choose(monkeypatch, tmp_path, given) == 0
    assert capsys.readouterr().out == output
    assert "A run doesn't need it" in " ".join(section.split())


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
