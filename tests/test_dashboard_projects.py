import json
import re
from datetime import UTC, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest
from test_dashboard import MIXED, NAMES, SCHEDULE, Page, merged, steps

from software_factory import runlog
from software_factory.cli import main
from software_factory.dashboard import page, page_of_all
from software_factory.projects import Project
from software_factory.pulls import Pull
from software_factory.runlog import Entry
from software_factory.scores import Run, Scores, Version

LISTING = """\
[[project]]
name = "owner/factory"
priority = 1
home = true

[[project]]
name = "Owner/Website"
priority = 2

[[project]]
name = "owner/game"
priority = 3
"""
HOME = Project("owner/factory", 1, home=True)
WEBSITE = Project("Owner/Website", 2)
GAME = Project("owner/game", 3)
OPEN = Pull(True, None)
SCORES = Scores(finished=[Run("2027-01-12", 7, 10)])
TRIES = [Version("abc1234", "haiku", "2027-01-13", 3, 4)]


def of(project, *entries):
    return [
        Entry(e.at, e.run, e.event, e.task, project, e.why, e.model) for e in entries
    ]


# The name has other capital letters than in the list.
LOG = [*MIXED, *of("owner/website", *steps(3, "start", "review", "pull-request"))]


@pytest.fixture
def command(monkeypatch, capsys, tmp_path):
    """Runs the command on a project folder with a list of three projects."""
    root = tmp_path / "project"
    root.mkdir()
    (root / "projects.toml").write_text(LISTING)

    def run(*extra, log=LOG):
        monkeypatch.setattr(runlog, "read", lambda folder: {root: log}[folder])
        out = tmp_path / "page.html"
        code = main(["dashboard", "--projects", *extra, "--out", str(out), str(root)])
        return code, *capsys.readouterr()

    return run


def written(tmp_path):
    return (tmp_path / "page.html").read_text(encoding="utf-8")


def show(*listed, log=LOG, timezone=UTC, **more):
    return page_of_all(list(listed), log, timezone, **more)


def part(html, number):
    """The HTML of one project's part."""
    start = html.index(f'<section aria-labelledby="project-{number}">')
    return html[start : html.index("</section>", start) + len("</section>")]


def overview(html):
    """The facts about each project in the overview."""
    start = html.index("<h2>Overview</h2>")
    end = html.index("</dl>", start) + len("</dl>")
    assert end < html.index("<section")
    return Page(html[start:end]).numbers


def headings(html):
    found = re.findall(r"<h(\d)[^>]*>(.*?)</h\d>", html)
    return [(int(level), title) for level, title in found]


def test_one_page_starts_with_an_overview_of_every_project(command, tmp_path):
    assert command() == (0, f"wrote {tmp_path / 'page.html'}\n", "")
    html = written(tmp_path)
    facts = overview(html)
    assert list(facts) == ["owner/factory", "Owner/Website", "owner/game"]
    assert facts == {
        "owner/factory": [
            "2 tasks with a pull request",
            "33% of first tries approved (1 of 3 reviewed tasks)",
            "Last worked on 2027-01-05",
        ],
        "Owner/Website": [
            "1 task with a pull request",
            "100% of first tries approved (1 of 1 reviewed tasks)",
            "Last worked on 2027-01-05",
        ],
        "owner/game": ["No work yet"],
    }
    names = [title for level, title in headings(html) if level == 2]
    assert names == ["Overview", *facts, "Benchmark score"]


def test_the_overview_never_guesses_a_share():
    facts = overview(show(HOME, log=steps(1, "start", "build")))
    assert facts["owner/factory"][:2] == [
        "0 tasks with a pull request",
        "First tries approved: none yet",
    ]


def test_the_last_day_is_in_the_time_zone_and_only_about_tasks(command, tmp_path):
    (tmp_path / "project" / "schedule.toml").write_text(SCHEDULE)
    work = Entry(datetime(2027, 1, 5, 0, 5, tzinfo=UTC), "a", "pull-request", 1)
    stop = Entry(work.at + timedelta(days=2), "a", "stop")
    assert command(log=[work, stop])[0] == 0
    html = written(tmp_path)
    assert overview(html)["owner/factory"][-1] == "Last worked on 2027-01-04"
    assert html.count("Times are in America/Los_Angeles.") == 1


@pytest.mark.parametrize("pulls", [None, [merged(2027, 1, 5), OPEN]])
def test_a_part_shows_what_the_page_of_one_project_shows(pulls):
    given = None if pulls is None else {"owner/factory": pulls}
    zone = ZoneInfo("America/Los_Angeles")
    html = part(show(HOME, WEBSITE, timezone=zone, pulls=given), 1)
    alone = page(MIXED, zone, pulls=pulls)
    alone = alone[alone.index('<dl class="numbers">') : alone.index("<h2>Benchmark")]

    # Apart from the levels and the ids, not a letter may differ.
    same = html.partition("</h2>\n")[2].removesuffix("\n</section>")
    same = same.replace('"project-1 tasks-1"', '"tasks"').replace("tasks-1", "tasks")
    same = re.sub(r"(</?h)(\d)", lambda m: f"{m[1]}{int(m[2]) - 1}", same)
    assert same == alone.strip()


def test_what_belongs_to_the_factory_is_there_once_after_the_projects(
    command, tmp_path
):
    html = show(HOME, WEBSITE, GAME, scores=SCORES, first_tries=TRIES)
    end = html.rindex("</section>")
    for title in ("Benchmark score", "First tries of the builder"):
        assert html.count(f"<h2>{title}</h2>") == html.count(title) == 1
        assert html.index(title) > end
    assert "7 of 10" in html
    assert "3 of 4" in html

    folder = tmp_path / "project" / "benchmark"
    folder.mkdir()
    line = {"date": "2027-01-05", "factory": "abc1234", "task": "a", "solved": True}
    (folder / "first-builds.jsonl").write_text(json.dumps(line | {"model": "haiku"}))
    assert command()[0] == 0
    assert "First tries of the builder" in written(tmp_path)


def test_a_project_without_work_gets_one_short_line():
    html = show(HOME, GAME)
    assert part(html, 2).splitlines()[2:-1] == ["<p>No work yet.</p>"]


def test_a_paused_project_without_work_says_both():
    paused = Project("owner/old", 1, paused=True)
    html = show(HOME, paused)
    assert part(html, 2).splitlines()[2:-1] == ["<p>Paused. No work yet.</p>"]
    assert overview(html)["owner/old"] == ["Paused", "No work yet"]


def test_a_paused_project_with_work_says_that_it_is_paused():
    html = show(HOME, Project("owner/website", 1, paused=True))
    assert part(html, 2).splitlines()[2] == "<p>This project is paused.</p>"
    assert Page(part(html, 2)).tasks[0][0] == "#3"
    assert overview(html)["owner/website"][:2] == [
        "Paused",
        "1 task with a pull request",
    ]
    assert "aused" not in part(html, 1)


def test_pull_requests_without_a_log_are_still_shown():
    html = show(HOME, GAME, pulls={"owner/game": [merged(2027, 1, 5)]})
    assert "The run log is empty for this project." in part(html, 2)
    assert Page(part(html, 2)).numbers["Merged"] == ["1"]
    assert "No work yet" not in html
    assert overview(html)["owner/game"] == ["No work in the run log"]


def test_the_merge_rate_is_only_there_where_it_is_known(command, tmp_path):
    item = {
        "number": 1,
        "state": "closed",
        "merged_at": "2027-01-05T10:00:00Z",
        "head": {"ref": "claude/factory-3", "repo": {"id": 1}},
        "base": {"repo": {"id": 1}},
    }
    file = tmp_path / "pulls.json"
    file.write_text(json.dumps({"owner/WEBSITE": [item]}))
    assert command("--pulls", str(file))[0] == 0
    html = written(tmp_path)
    share = ["100%", "1 of 1 finished pull requests"]
    assert Page(part(html, 2)).numbers["Share merged"] == share
    assert html.count("Pull requests</h3>") == html.count("Share merged") == 1

    assert command()[0] == 0
    assert "Share merged" not in written(tmp_path)


def test_a_list_without_pull_requests_has_no_share():
    html = part(show(HOME, pulls={"owner/factory": []}), 1)
    assert Page(html).numbers["Share merged"] == ["None yet"]


def test_the_page_of_one_project_doesnt_get_the_new_style():
    assert "h4 {" not in page(MIXED, UTC)
    assert "h4 {" in show(HOME)


BAD = {
    "not an object": "[]",
    "unknown project": '{"owner/other": []}',
    "bad item": '{"owner/game": [1]}',
}


@pytest.mark.parametrize("content", BAD.values(), ids=BAD)
def test_a_bad_file_leaves_the_old_page_alone(command, tmp_path, content):
    file = tmp_path / "pulls.json"
    file.write_text(content)
    (tmp_path / "page.html").write_text("old")
    code, printed, errors = command("--pulls", str(file))
    assert (code, printed) == (1, "")
    assert errors.startswith(f"error: {file}")
    assert written(tmp_path) == "old"


@pytest.mark.parametrize("name", ["owner/game", ""])
def test_all_projects_and_one_project_cant_be_combined(command, tmp_path, name):
    (tmp_path / "page.html").write_text("old")
    reason = "--projects shows every project, so it can't be used with --project"
    assert command("--project", name) == (1, "", f"error: {reason}\n")
    assert written(tmp_path) == "old"


def test_without_a_list_of_projects_there_is_no_page(command, tmp_path):
    root = tmp_path / "project"
    (root / "projects.toml").unlink()
    (tmp_path / "page.html").write_text("old")
    assert command() == (1, "", f"error: no projects.toml in {root}\n")
    assert written(tmp_path) == "old"


def full_page():
    pulls = {"owner/factory": [merged(2027, 1, 5)], "owner/website": [OPEN]}
    old = Project("owner/old", 1, paused=True)
    listed = [HOME, WEBSITE, GAME, old]
    return show(*listed, scores=SCORES, pulls=pulls, first_tries=TRIES)


def test_it_fits_phones_and_both_color_schemes():
    html = full_page()
    shown = Page(html)
    viewport = {"name": "viewport", "content": "width=device-width, initial-scale=1"}
    assert ("meta", viewport) in shown.tags
    assert "color-scheme: light dark;" in html
    assert "@media (prefers-color-scheme: dark)" in html
    assert "@media (max-width: 30rem)" in html
    # Only a table that scrolls within itself may be wider than the screen.
    wide = [around for name, around, _ in shown.tables if name is None]
    assert len(wide) == 2
    assert all(around[-1][1]["class"] == "scroll" for around in wide)
    kinds = {name for name, _, _ in shown.tables}
    assert kinds <= {None, "chart", "mistakes"}
    for _, attrs in shown.tags:
        assert "style" not in attrs or attrs["class"] == "bar"


def test_it_works_offline():
    html = full_page()
    for text in ("http:", "https:", "url(", "@import"):
        assert text not in html
    for tag, attrs in Page(html).tags:
        assert tag not in ("script", "link", "img", "iframe")
        assert not {"src", "href"} & set(attrs)


def test_a_screen_reader_finds_its_way():
    html = full_page()
    levels = [level for level, _ in headings(html)]
    assert levels[0] == 1
    assert levels.count(1) == 1
    assert max(levels) == 4
    for before, after in zip(levels, levels[1:], strict=False):
        assert after <= before + 1

    attributes = [attrs for _, attrs in Page(html).tags]
    ids = [attrs["id"] for attrs in attributes if "id" in attrs]
    assert len(ids) == len(set(ids))
    names = [a["aria-labelledby"] for a in attributes if "aria-labelledby" in a]
    assert "project-2 tasks-2" in names
    assert len(names) == len(set(names))
    assert {name for text in names for name in text.split()} <= set(ids)


def test_the_same_number_in_two_projects_stays_apart():
    # The steps of the two tasks alternate in the log.
    website = of("owner/website", *steps(3, "start", "build", "build"))
    log = [
        *steps(3, "start"),
        *website[:2],
        *steps(3, "review", "pull-request", begin=9),
        website[2],
    ]
    html = show(HOME, WEBSITE, log=log)
    home, other = (Page(part(html, number)) for number in (1, 2))
    assert [row[:4] for row in home.tasks] == [["#3", "pull-request", "10 min", "1"]]
    assert [row[:4] for row in other.tasks] == [["#3", "unfinished", "2 min", "1"]]
    assert home.numbers[NAMES[0]] == ["1"]
    assert other.numbers[NAMES[0]] == ["0"]
    facts = overview(html)
    assert facts["owner/factory"][0] == "1 task with a pull request"
    assert facts["Owner/Website"][0] == "0 tasks with a pull request"


def test_the_docs_explain_the_page():
    root = Path(__file__).parents[1]
    commands = (root / "docs" / "commands.md").read_text(encoding="utf-8")
    item = commands.split("**See it as a web page:**")[1].split("\n- **")[0]
    assert "factory dashboard --projects --out" in item
    assert "factory dashboard --projects --pulls" in item
    listing = (root / "docs" / "projects.md").read_text(encoding="utf-8")
    assert "factory dashboard --projects --out" in listing
    guide = (root / "docs" / "using-it.md").read_text(encoding="utf-8")
    assert "\nfactory dashboard --projects --out" in guide
    status = (root / "docs" / "status.md").read_text(encoding="utf-8")
    for phase in ("\n### 6. Measure\n", "\n### 9. Many projects\n"):
        part = " ".join(status.split(phase)[1].split("\n#")[0].split())
        assert "every project on one" in part
