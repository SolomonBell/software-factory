import json
import os
import re
from datetime import UTC, datetime, timedelta
from html.parser import HTMLParser
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest
from conftest import commit as save
from conftest import git, guide_part

from software_factory import git as software_git
from software_factory import lessons, report, runlog
from software_factory.cli import main
from software_factory.dashboard import approved_at_first_review, page
from software_factory.pulls import Pull
from software_factory.runlog import Entry
from software_factory.scores import Run, Scores, Version

NOW = datetime(2027, 1, 5, 2, 0, tzinfo=UTC)
NAMES = [
    "Pull request",
    "Back to the owner",
    "Unfinished",
    "Average working time with a pull request",
    "Approved at the first review",
]
SCHEDULE = """\
timezone = "America/Los_Angeles"
start = "02:00"
end = "07:00"
weekly_reset_day = "Saturday"
weekly_reset_time = "15:00"
tasks_per_night = 2
unlimited_nights = 2
"""
VOID = {"meta", "link", "img", "br", "input"}


class Page(HTMLParser):
    """Collects what the tests look at, as a browser would understand it."""

    def __init__(self, html):
        super().__init__()
        self.html = html
        self.tags = []  # Each tag with its attributes.
        self.open = []  # The tags around the current place.
        self.tables = []  # Each table's class, the tags around it and its rows.
        self.numbers = {}  # Each label's values.
        self.text = ""
        self.feed(html)
        self.close()
        assert self.open == []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        self.tags.append((tag, attrs))
        if tag == "table":
            self.tables.append((attrs.get("class"), list(self.open), []))
        elif tag == "tr":
            self.tables[-1][2].append([])
        elif tag in ("td", "th"):
            self.tables[-1][2][-1].append("")
        elif tag in ("dt", "dd"):
            self.item = ""
        if tag not in VOID:
            self.open.append((tag, attrs))

    def handle_endtag(self, tag):
        assert self.open.pop()[0] == tag
        if tag == "dt":
            self.values = self.numbers[self.item] = []
        elif tag == "dd":
            self.values.append(self.item)

    def handle_data(self, data):
        around = [tag for tag, _ in self.open]
        if "style" in around:
            return
        self.text += data
        if "td" in around or "th" in around:
            self.tables[-1][2][-1][-1] += data
        elif "dt" in around or "dd" in around:
            self.item += data

    def rows(self, kind):
        """The rows below the header, of the chart or of the other table."""
        found = [rows for name, _, rows in self.tables if name == kind]
        return found[0][1:] if found else None

    def headed(self, first):
        """The rows below the header that starts with this word."""
        found = [rows for _, _, rows in self.tables if rows[0][0] == first]
        assert len(found) <= 1
        return found[0][1:] if found else None

    @property
    def chart(self):
        return self.headed("Day")

    @property
    def tasks(self):
        return self.rows(None)


def steps(task, *events, run="a", begin=0):
    """One entry per minute."""
    return [
        Entry(NOW + timedelta(minutes=begin + n), run, event, task)
        for n, event in enumerate(events)
    ]


def finished(task, days=0):
    return Entry(NOW + timedelta(days=days), "a", "pull-request", task)


def show(*entries):
    return Page(page(list(entries), UTC))


MIXED = [
    *steps(1, "start", "review", "publish", "pull-request"),
    *steps(2, "start", "build", "review", "check", "review", "pull-request"),
    *steps(3, "review", "build", "review", "needs-owner"),
    *steps(4, "start", "plan"),
    *steps(5, "start", "review"),
    *steps(4, "start", "plan", "build", run="b", begin=300),
    Entry(NOW + timedelta(minutes=400), "b", "stop"),
]


@pytest.fixture
def command(monkeypatch, capsys, tmp_path):
    """Runs the command on a project folder whose log has the given entries."""
    root = tmp_path / "project"
    root.mkdir()

    def run(entries, out=tmp_path / "page.html", extra=()):
        logs = {root: entries}
        monkeypatch.setattr(runlog, "read", lambda folder: logs[folder])
        code = main(["dashboard", *extra, "--out", str(out), str(root)])
        return code, *capsys.readouterr()

    return run


def test_it_writes_one_file_that_works_without_internet(command, tmp_path):
    out = tmp_path / "page.html"
    assert command(MIXED) == (0, f"wrote {out}\n", "")
    assert sorted(tmp_path.rglob("*")) == [out, tmp_path / "project"]
    html = out.read_text(encoding="utf-8")
    assert html.startswith("<!doctype html>")
    for text in ("http:", "https:", "url(", "@import"):
        assert text not in html
    for tag, attrs in Page(html).tags:
        assert tag not in ("script", "link", "img", "iframe")
        assert not {"src", "href"} & set(attrs)


def test_the_output_file_must_be_named():
    with pytest.raises(SystemExit):
        main(["dashboard"])


def test_the_numbers():
    numbers = show(*MIXED).numbers
    assert list(numbers) == NAMES
    share = ["33%", "1 of 3 reviewed tasks"]
    assert list(numbers.values()) == [["2"], ["1"], ["2"], ["4 min"], share]
    assert report.text(MIXED).splitlines()[-4:-2] == [
        "Pull request: 2, back to the owner: 1, unfinished: 2",
        "Average working time with a pull request: 4 min",
    ]


def test_numbers_that_cant_be_calculated_yet():
    numbers = show(*steps(4, "start", "plan")).numbers
    assert numbers[NAMES[3]] == numbers[NAMES[4]] == ["None yet"]


@pytest.mark.parametrize(
    ("events", "approved"),
    [
        ("review publish pull-request", True),
        ("review pull-request", True),
        ("review build check review pull-request", False),
        ("review check review pull-request", False),
        ("review review pull-request", False),
        ("review needs-owner", False),
        ("review publish needs-owner", False),
        ("review publish publish needs-owner", False),
        ("review publish", True),
        ("review publish build check review build", True),
        ("review start review pull-request", True),
        ("review start build review check", False),
        ("start plan review", None),
        ("start plan build", None),
    ],
)
def test_approval_at_the_first_review(events, approved):
    assert approved_at_first_review(steps(1, *events.split())) is approved


def test_the_share_leaves_out_tasks_without_a_verdict():
    # Task 2's step comes between the review of task 1 and its approval.
    entries = [
        *steps(1, "review"),
        *steps(2, "review", "build"),
        *steps(1, "publish"),
        *steps(3, "review", "pull-request"),
        *steps(4, "review"),
    ]
    assert show(*entries).numbers[NAMES[4]] == ["67%", "2 of 3 reviewed tasks"]


def test_the_chart_has_a_row_and_a_bar_for_each_day():
    shown = show(
        finished(1),
        finished(2, days=2),
        finished(3, days=2),
        *steps(4, "start", "needs-owner"),
        *steps(5, "pull-request", "start"),
    )
    assert shown.chart == [
        ["2027-01-07", "2"],
        ["2027-01-06", "0"],
        ["2027-01-05", "1"],
    ]
    bars = [a["style"] for _, a in shown.tags if a.get("class") == "bar"]
    assert bars[:3] == ["width: 100%", "width: 0%", "width: 50%"]
    assert "finished earlier" not in shown.text


def test_days_are_in_the_schedules_time_zone(command, tmp_path):
    (tmp_path / "project" / "schedule.toml").write_text(SCHEDULE)
    command([Entry(datetime(2027, 1, 5, 0, 5, tzinfo=UTC), "a", "pull-request", 1)])
    shown = Page((tmp_path / "page.html").read_text(encoding="utf-8"))
    assert shown.chart == [["2027-01-04", "1"]]
    assert shown.tasks[0][-1] == "2027-01-04 16:05"
    assert "Times are in America/Los_Angeles." in shown.text


def test_without_a_schedule_the_page_says_utc(command, tmp_path):
    command(MIXED)
    assert "Times are in UTC." in (tmp_path / "page.html").read_text(encoding="utf-8")


@pytest.mark.parametrize(
    ("early", "note"), [(1, "1 task finished"), (3, "3 tasks finished")]
)
def test_the_chart_shows_thirty_days_at_most(early, note):
    old = [finished(10 + n) for n in range(early)]
    shown = show(*old, finished(1, days=1), finished(2, days=30))
    assert len(shown.chart) == 30
    assert shown.chart[0] == ["2027-02-04", "1"]
    assert shown.chart[-1] == ["2027-01-06", "1"]
    assert f"Only the last 30 days are shown. {note} earlier." in shown.text
    # The busy day that is left out doesn't make the bars shorter.
    assert "width: 100%" in shown.html


def test_without_a_finished_task_there_is_no_chart():
    shown = show(*steps(4, "start", "plan"))
    assert shown.chart is None
    assert "No task is finished yet." in shown.text


def test_the_table_has_one_row_per_task_with_the_newest_first():
    assert show(*MIXED).tasks == [
        ["#4", "unfinished", "3 min", "2", "0", "build", "2027-01-05 07:02"],
        ["#5", "unfinished", "1 min", "1", "1", "review", "2027-01-05 02:01"],
        ["#3", "needs-owner", "3 min", "1", "2", "needs-owner", "2027-01-05 02:03"],
        ["#2", "pull-request", "5 min", "1", "2", "pull-request", "2027-01-05 02:05"],
        ["#1", "pull-request", "3 min", "1", "1", "pull-request", "2027-01-05 02:03"],
    ]


def test_it_is_made_for_phones_and_for_light_and_dark_mode():
    shown = show(*MIXED)
    viewport = {"name": "viewport", "content": "width=device-width, initial-scale=1"}
    assert ("meta", viewport) in shown.tags
    assert "color-scheme: light dark;" in shown.html
    assert "@media (prefers-color-scheme: dark)" in shown.html
    around = next(around for name, around, _ in shown.tables if name is None)
    box = around[-1][1]
    assert (box["class"], box["tabindex"], box["role"]) == ("scroll", "0", "region")
    assert ("h2", {"id": box["aria-labelledby"]}) in shown.tags
    assert ".scroll {\n  overflow-x: auto;\n}" in shown.html


def test_text_from_the_log_cant_break_the_page():
    bad = "</td><script>alert(1)</script>\"'&amp;{x}"
    shown = show(Entry(NOW, bad, bad, bad))
    assert shown.tasks[0][0] == f"#{bad}"
    assert shown.tasks[0][5] == bad
    assert "script" not in [tag for tag, _ in shown.tags]


def test_text_that_utf_8_cant_store_is_escaped(command, tmp_path):
    event = json.loads('"\\ud800"')
    assert command(steps(1, event))[0] == 0
    assert "\\ud800" in (tmp_path / "page.html").read_text(encoding="utf-8")


@pytest.mark.parametrize("entries", [[], [Entry(NOW, "a", "stop")]])
def test_an_empty_log_gives_a_page_that_says_so(command, tmp_path, entries):
    assert command(entries)[0] == 0
    shown = Page((tmp_path / "page.html").read_text(encoding="utf-8"))
    assert "The run log is empty." in shown.text
    assert (shown.tables, shown.numbers) == ([], {})


def test_an_existing_file_is_replaced(command, tmp_path):
    out = tmp_path / "page.html"
    out.write_text("old" * 100_000)
    command(MIXED)
    assert out.read_text(encoding="utf-8") == page(MIXED, UTC)


def test_a_log_error_leaves_the_old_file_alone(monkeypatch, capsys, tmp_path):
    def fail(_):
        raise runlog.LogError("the run log is damaged")

    monkeypatch.setattr(runlog, "read", fail)
    out = tmp_path / "page.html"
    out.write_text("old")
    assert main(["dashboard", "--out", str(out), str(tmp_path)]) == 1
    assert capsys.readouterr() == ("", "error: the run log is damaged\n")
    assert out.read_text() == "old"


@pytest.mark.parametrize(
    ("name", "reason"),
    [("missing/page.html", "No such file or directory"), ("project", "Is a directory")],
)
def test_a_file_that_cant_be_written_is_an_error(command, tmp_path, name, reason):
    out = tmp_path / name
    assert command(MIXED, out) == (1, "", f"error: can't write {out}: {reason}\n")


def test_the_guide_shows_the_command():
    root = Path(__file__).parents[1]
    guide = (root / "docs" / "using-it.md").read_text(encoding="utf-8")
    line = next(
        line
        for line in guide.splitlines()
        if line.startswith("factory dashboard --out page.html")
    )
    assert "benchmark scores" in line
    section = guide_part("dashboard")
    assert "benchmark" in section
    assert "benchmark/results.jsonl" in section


TASKS = """\
[alpha]
issue = 1
solution = "a"

[bravo]
issue = 2
solution = "b"

[charlie]
issue = 3
solution = "c"
held_back = true

[delta]
issue = 4
solution = "d"
held_back = true
"""


START = "START"


def result(task, solved, date="2027-01-05", commit=START, **more):
    found = {"date": date, "factory": commit, "task": task, "solved": solved}
    return json.dumps(found | more)


def full_run(alpha=True, bravo=True, held=2, **more):
    return [
        result("alpha", alpha, **more),
        result("bravo", bravo, **more),
        result("held back", held, total=2, **more),
    ]


@pytest.fixture
def benchmark_page(command, tmp_path):
    """Runs the command with these lines of results and gives the page.

    The list of tasks is in the project's history, at the commit START.
    """
    project = tmp_path / "project"
    folder = project / "benchmark"
    git(project, "init", "--quiet")
    git(project, "config", "user.name", "Test")
    git(project, "config", "user.email", "test@example.com")
    git(project, "config", "commit.gpgsign", "false")
    save(project, "benchmark/tasks.toml", TASKS)
    git(project, "tag", "start")
    start = software_git.run(project, "rev-parse", "--short", "start").strip()

    def run(*lines, entries=MIXED):
        text = "".join(f"{line}\n" for line in lines).replace(START, start)
        (folder / "results.jsonl").write_text(text, encoding="utf-8")
        assert command(entries)[0] == 0
        return Page((tmp_path / "page.html").read_text(encoding="utf-8"))

    return run


def score_rows(shown):
    """The rows of the benchmark's table, which comes after the log's chart."""
    found = [rows for _, _, rows in shown.tables if rows[0][0] == "Date"]
    assert len(found) <= 1
    return found[0][1:] if found else None


def bar_widths(shown):
    return [a["style"] for _, a in shown.tags if a.get("class") == "bar"]


def test_each_benchmark_run_has_a_row_and_a_bar(benchmark_page):
    shown = benchmark_page(
        *full_run(bravo=False, held=0, date="2027-01-05"),
        *full_run(bravo=False, date="2027-01-12"),
        entries=[],
    )
    assert score_rows(shown) == [["2027-01-12", "3 of 4"], ["2027-01-05", "1 of 4"]]
    assert bar_widths(shown) == ["width: 75%", "width: 25%"]
    assert [name for name, _, _ in shown.tables] == ["chart"]
    assert shown.tables[0][2][0] == ["Date", "Tasks solved"]
    assert "The run log is empty." in shown.text
    assert "Dates are in UTC." in shown.text
    assert "isn't finished" not in shown.text


def test_the_benchmark_comes_after_the_logs_tables(benchmark_page):
    shown = benchmark_page(*full_run())
    names = [name for name, _, _ in shown.tables]
    assert names == ["chart", "chart", None, "chart"]
    assert score_rows(shown) == [["2027-01-05", "4 of 4"]]
    assert shown.html.index('id="tasks"') < shown.html.index("Benchmark score")


def test_held_back_tasks_count_only_in_the_total(benchmark_page):
    failed = ["secret-check"]
    first = benchmark_page(*full_run(alpha=True, bravo=True, held=0, failed=failed))
    second = benchmark_page(*full_run(alpha=False, bravo=False, held=2))
    assert first.html == second.html
    assert score_rows(first) == [["2027-01-05", "2 of 4"]]
    for text in ("alpha", "bravo", "charlie", "delta", "held", "secret-check"):
        assert text not in first.html.lower()


@pytest.mark.parametrize(
    "partial",
    [
        [result("alpha", True), result("held back", 2, total=2)],
        [result("alpha", True), result("bravo", True)],
    ],
    ids=["a task is missing", "the held-back line is missing"],
)
@pytest.mark.parametrize("first", [True, False], ids=["before", "after"])
def test_an_unfinished_run_is_left_out(benchmark_page, partial, first):
    whole = full_run(bravo=False, date="2027-01-12")
    lines = [*partial, *whole] if first else [*whole, *partial]
    shown = benchmark_page(*lines)
    assert score_rows(shown) == [["2027-01-12", "3 of 4"]]
    note = "1 run isn't finished, because some tasks have no result. It is left out."
    assert note in shown.text


def test_adding_a_task_keeps_the_earlier_runs(benchmark_page, tmp_path):
    more = '[echo]\nissue = 5\nsolution = "e"\n'
    save(tmp_path / "project", "benchmark/tasks.toml", TASKS + more)
    shown = benchmark_page(
        *full_run(bravo=False),
        *full_run(date="2027-01-12"),
        result("alpha", True),
    )
    assert score_rows(shown) == [
        ["2027-01-12(older tasks)", "4 of 4"],
        ["2027-01-05(older tasks)", "3 of 4"],
    ]
    assert "can't be compared" in shown.text
    assert "1 run isn't finished" in shown.text
    assert "may not be" not in shown.text


@pytest.mark.parametrize(
    ("count", "note"),
    [
        (1, "1 run may not be finished. This copy of the project lacks the history"),
        (2, "2 runs may not be finished. This copy of the project lacks the history"),
    ],
)
def test_a_run_that_cant_be_checked_is_not_called_unfinished(
    benchmark_page, count, note
):
    shown = benchmark_page(*[result("alpha", True, commit="abc1234")] * count)
    assert note in shown.text
    assert score_rows(shown) is None
    assert "n't finished" not in shown.text
    assert "hasn't been run yet" not in shown.text


def test_several_unfinished_runs_and_no_finished_one(benchmark_page):
    shown = benchmark_page(result("alpha", True), result("alpha", True))
    note = "2 runs aren't finished, because some tasks have no result. They are"
    assert note in shown.text
    assert score_rows(shown) is None
    assert "hasn't been run yet" not in shown.text


@pytest.mark.parametrize("text", [None, "", "\n  \n\n"])
def test_without_results_the_page_says_so(command, tmp_path, text):
    if text is not None:
        (tmp_path / "project" / "benchmark").mkdir()
        (tmp_path / "project" / "benchmark" / "results.jsonl").write_text(text)
    assert command(MIXED)[0] == 0
    shown = Page((tmp_path / "page.html").read_text(encoding="utf-8"))
    assert "The benchmark hasn't been run yet." in shown.text
    assert score_rows(shown) is None


@pytest.mark.parametrize(
    "bad",
    [
        b'{"private":',
        b"[1]",
        b'{"date": "2027-01-05", "solved": true}',
        result("alpha", True, date="2027-13-01").encode(),
        result("alpha", "private").encode(),
        result("held back", 3, total=2).encode(),
        b'{"private": "\xff"}',
    ],
)
@pytest.mark.parametrize("old", [None, "old"])
def test_a_line_that_cant_be_read_writes_no_page(command, tmp_path, bad, old):
    folder = tmp_path / "project" / "benchmark"
    folder.mkdir()
    path = folder / "results.jsonl"
    path.write_bytes(result("alpha", True).encode() + b"\n\n" + bad + b"\n")
    out = tmp_path / "page.html"
    if old:
        out.write_text(old)
    code, printed, error = command(MIXED, out)
    assert (code, printed) == (1, "")
    assert error.startswith(f"error: {path}, line 3: ")
    assert "private" not in error
    assert (out.read_text() if out.exists() else None) == old


def test_the_page_with_scores_works_offline_on_a_phone_and_in_dark_mode(
    benchmark_page, tmp_path
):
    path = tmp_path / "project" / "benchmark" / "first-builds.jsonl"
    path.write_text(result("alpha", True, commit="abc1234", model="haiku"))
    shown = benchmark_page(*full_run())
    assert "First tries of the builder" in shown.text
    for text in ("http:", "https:", "url(", "@import"):
        assert text not in shown.html
    for tag, attrs in shown.tags:
        assert tag not in ("script", "link", "img", "iframe")
        assert not {"src", "href"} & set(attrs)
    viewport = {"name": "viewport", "content": "width=device-width, initial-scale=1"}
    assert ("meta", viewport) in shown.tags
    assert "color-scheme: light dark;" in shown.html
    assert "background: var(--accent);" in shown.html
    assert ".count.wide {\n  min-width: 4.5rem;\n}" in shown.html
    assert ("span", {"class": "count wide"}) in shown.tags


PULL_NAMES = ["Merged", "Closed without merging", "Still open", "Share merged"]
OPEN = Pull(True, None)
CLOSED = Pull(False, None)


def merged(*day, hour=12):
    return Pull(False, datetime(*day, hour, tzinfo=UTC))


def with_pulls(*pulls, entries=MIXED, timezone=UTC):
    return Page(page(entries, timezone, pulls=list(pulls)))


def pull_numbers(shown):
    return [shown.numbers[name] for name in PULL_NAMES]


def weeks(shown):
    """The rows of the week chart."""
    return shown.headed("Week from")


def test_the_command_reads_the_pull_requests_from_a_file(command, tmp_path):
    items = [
        {
            "number": number,
            "state": state,
            "merged_at": merged_at,
            "head": {"ref": f"claude/factory-{number}", "repo": {"id": 1}},
            "base": {"repo": {"id": 1}},
        }
        for number, state, merged_at in [
            (1, "open", None),
            (2, "closed", "2027-01-05T10:00:00Z"),
            (3, "closed", None),
        ]
    ]
    file = tmp_path / "pulls.json"
    file.write_text(json.dumps(items))
    out = tmp_path / "page.html"
    result = command(MIXED, extra=["--pulls", str(file)])
    assert result == (0, f"wrote {out}\n", "")
    shown = Page(out.read_text(encoding="utf-8"))
    share = ["50%", "1 of 2 finished pull requests"]
    assert pull_numbers(shown) == [["1"], ["1"], ["1"], share]
    assert weeks(shown) == [["2027-01-04", "1"]]


def test_a_bad_pulls_file_writes_no_page(command, tmp_path):
    file = tmp_path / "pulls.json"
    file.write_text("[1]")
    out = tmp_path / "page.html"
    extra = ["--pulls", str(file)]
    code, printed, errors = command(MIXED, extra=extra)
    assert (code, printed) == (1, "")
    assert errors.startswith(f"error: {file}, item 1: ")
    assert errors.count("\n") == 1
    assert not out.exists()
    out.write_text("old")
    assert command(MIXED, extra=extra)[0] == 1
    assert out.read_text() == "old"


def test_the_pull_request_counts_and_share():
    pulls = [merged(2027, 1, 5)] * 3 + [CLOSED, OPEN, OPEN]
    shown = with_pulls(*pulls)
    share = ["75%", "3 of 4 finished pull requests"]
    assert pull_numbers(shown) == [["3"], ["1"], ["2"], share]
    assert "from claude/factory- branches in the list" in shown.text


@pytest.mark.parametrize("pulls", [[], [OPEN, OPEN]])
def test_without_a_finished_pull_request_there_is_no_share(pulls):
    shown = with_pulls(*pulls)
    assert pull_numbers(shown) == [["0"], ["0"], [str(len(pulls))], ["None yet"]]
    assert "No pull request is merged yet." in shown.text
    assert weeks(shown) is None


def test_merged_pull_requests_per_week():
    # January 10, 2027 is a Sunday.
    shown = with_pulls(
        merged(2027, 1, 10),
        merged(2027, 1, 10),
        merged(2027, 1, 11),
        merged(2027, 1, 25),
    )
    assert weeks(shown) == [
        ["2027-01-25", "1"],
        ["2027-01-18", "0"],
        ["2027-01-11", "1"],
        ["2027-01-04", "2"],
    ]
    bars = [a["style"] for _, a in shown.tags if a.get("class") == "bar"]
    assert bars[-4:] == ["width: 50%", "width: 0%", "width: 50%", "width: 100%"]
    assert ["Week from", "Merged"] in [rows[0] for _, _, rows in shown.tables]
    assert "merged earlier" not in shown.text


def test_weeks_are_in_the_pages_time_zone():
    pull = merged(2027, 1, 4, hour=5)
    assert weeks(with_pulls(pull)) == [["2027-01-04", "1"]]
    zone = ZoneInfo("America/Los_Angeles")
    assert weeks(with_pulls(pull, timezone=zone)) == [["2026-12-28", "1"]]


@pytest.mark.parametrize(
    ("early", "note"), [(1, "1 pull request was"), (3, "3 pull requests were")]
)
def test_the_week_chart_shows_26_weeks_at_most(early, note):
    last = datetime(2027, 6, 28, 12, tzinfo=UTC)  # A Monday.
    ages = [0, 25] + [26 + n for n in range(early)]
    shown = with_pulls(*[Pull(False, last - timedelta(weeks=age)) for age in ages])
    assert len(weeks(shown)) == 26
    assert weeks(shown)[-1] == ["2027-01-04", "1"]
    assert f"Only the last 26 weeks are shown. {note} merged earlier." in shown.text


def test_without_the_option_the_page_has_no_pull_request_section():
    without = page(MIXED, UTC)
    assert "Pull requests" not in without
    given = page(MIXED, UTC, pulls=[merged(2027, 1, 5), OPEN])
    start = given.index("<h2>Pull requests</h2>")
    end = given.index('<h2 id="tasks">')
    assert given.index("<h2>Finished tasks per day</h2>") < start < end
    assert given[:start] + given[end:] == without


def test_an_empty_log_still_shows_the_pull_requests():
    shown = with_pulls(merged(2027, 1, 5), entries=[])
    assert "The run log is empty." in shown.text
    assert "Times are in UTC." in shown.text
    assert list(shown.numbers) == PULL_NAMES
    assert weeks(shown) == [["2027-01-04", "1"]]
    assert "Times are in" not in with_pulls(OPEN, entries=[]).text


def test_the_docs_show_how_to_get_the_list():
    item = guide_part("dashboard")
    for part in ("--pulls", "gh api --paginate", "state=all", "per_page=100"):
        assert part in item
    assert "jq -s add" in item


def test_pull_requests_and_scores_are_on_the_same_page():
    scores = Scores(finished=[Run("2027-01-12", 7, 10)])
    text = page(MIXED, UTC, scores, pulls=[merged(2027, 1, 5), OPEN])
    places = [
        text.index(f">{title}</h2>")
        for title in ("Pull requests", "Tasks", "Benchmark score")
    ]
    assert places == sorted(places)
    shown = Page(text)
    assert pull_numbers(shown)[0] == ["1"]
    assert score_rows(shown) == [["2027-01-12", "7 of 10"]]


HEADING = "First tries of the builder"


def a_try(task, solved, commit, date="2027-01-05", **more):
    return result(task, solved, date=date, commit=commit, **{"model": "haiku"} | more)


@pytest.fixture
def tries_page(command, tmp_path):
    """Runs the command with these first tries, on a project without tasks.toml."""
    folder = tmp_path / "project" / "benchmark"
    folder.mkdir()

    def run(*lines):
        text = "".join(f"{line}\n" for line in lines)
        (folder / "first-builds.jsonl").write_text(text, encoding="utf-8")
        assert command(MIXED)[0] == 0
        return Page((tmp_path / "page.html").read_text(encoding="utf-8"))

    return run


def try_rows(shown):
    found = [rows for _, _, rows in shown.tables if rows[0][0] == "Version"]
    assert len(found) <= 1
    return found[0][1:] if found else None


def test_first_tries_come_below_the_benchmark_score(tries_page):
    shown = tries_page(a_try("alpha", True, "abc1234"))
    assert shown.html.index("Benchmark score") < shown.html.index(HEADING)
    assert try_rows(shown) == [["abc1234(haiku)", "2027-01-05", "1 of 1"]]


def test_each_version_has_a_row_and_a_bar_in_the_files_order(tries_page):
    shown = tries_page(
        a_try("alpha", True, "bbbbbbb"),
        a_try("alpha", False, "aaaaaaa", date="2027-01-07"),
        a_try("bravo", True, "bbbbbbb", date="2027-01-06"),
        a_try("held back", 2, "bbbbbbb", date="2027-01-06", total=4),
        a_try("bravo", False, "aaaaaaa", date="2027-01-08"),
    )
    assert try_rows(shown) == [
        ["bbbbbbb(haiku)", "2027-01-06", "4 of 6"],
        ["aaaaaaa(haiku)", "2027-01-08", "0 of 2"],
    ]
    headers = [rows[0] for _, _, rows in shown.tables]
    assert ["Version", "Last result (UTC)", "Tasks solved"] in headers
    assert bar_widths(shown)[-2:] == ["width: 67%", "width: 0%"]


def test_the_first_tries_are_explained(tries_page):
    text = tries_page(a_try("alpha", True, "abc1234")).text
    for part in (
        "lighter model",
        "before anyone reviewed",
        "can't be compared with the benchmark score",
        "only rows of the same model",
        "can be luck",
    ):
        assert part in text


def test_first_tries_never_show_how_a_task_went(tries_page):
    def lines(alpha, held, **more):
        return [
            a_try("alpha", alpha, "abc1234", **more),
            a_try("bravo", not alpha, "abc1234"),
            a_try("held back", held, "abc1234", total=2),
        ]

    first = tries_page(*lines(True, 1, failed=["secret-check"]))
    second = tries_page(*lines(False, 1))
    assert first.html == second.html
    assert try_rows(first) == [["abc1234(haiku)", "2027-01-05", "2 of 4"]]
    for text in ("alpha", "bravo", "held", "secret-check"):
        assert text not in first.html.lower()


@pytest.mark.parametrize("text", [None, "", "\n  \n\n"])
def test_without_first_tries_the_page_is_the_same(command, tmp_path, text):
    if text is not None:
        (tmp_path / "project" / "benchmark").mkdir()
        (tmp_path / "project" / "benchmark" / "first-builds.jsonl").write_text(text)
    assert command(MIXED)[0] == 0
    html = (tmp_path / "page.html").read_text(encoding="utf-8")
    assert html == page(MIXED, UTC)
    assert HEADING not in html


def test_the_section_changes_nothing_else_on_the_page(benchmark_page, tmp_path):
    without = benchmark_page(*full_run())
    path = tmp_path / "project" / "benchmark" / "first-builds.jsonl"
    path.write_text(a_try("alpha", False, "abc1234"))
    given = benchmark_page(*full_run())
    start = given.html.index(f"<h2>{HEADING}</h2>")
    end = given.html.index("</main>")
    assert given.html[:start] + given.html[end:] == without.html
    assert score_rows(given) == score_rows(without) == [["2027-01-05", "4 of 4"]]


@pytest.mark.parametrize(
    "bad",
    [
        b'{"private":',
        b"[1]",
        b'{"private": "\xff"}',
        a_try("alpha", True, "abc1234", date="2027-13-01").encode(),
        a_try("alpha", "private", "abc1234").encode(),
        b'{"date": "2027-01-05", "task": "alpha", "solved": true}',
        a_try("alpha", True, 1234567).encode(),
        a_try("alpha", True, "private").encode(),
        a_try("alpha", True, "abc1234", model="private").encode(),
        a_try("alpha", True, "abc1234", model=None).encode(),
    ],
)
@pytest.mark.parametrize("old", [None, "old"])
def test_a_bad_first_try_writes_no_page(command, tmp_path, bad, old):
    folder = tmp_path / "project" / "benchmark"
    folder.mkdir()
    path = folder / "first-builds.jsonl"
    good = a_try("alpha", True, "abc1234").encode()
    path.write_bytes(good + b"\n\n" + bad + b"\n")
    out = tmp_path / "page.html"
    if old:
        out.write_text(old)
    code, printed, error = command(MIXED, out)
    assert (code, printed) == (1, "")
    assert error.startswith(f"error: {path}, line 3: ")
    assert "private" not in error
    assert (out.read_text() if out.exists() else None) == old


def test_the_docs_describe_the_first_tries():
    item = guide_part("dashboard")
    assert HEADING in item
    assert "benchmark/first-builds.jsonl" in item


TIME_HEADING = "Time per step"
MISTAKES_HEADING = "Mistakes found in reviews"


def timed(*steps_and_minutes, task=1):
    """One run in which each step takes this many minutes."""
    entries, at = [], NOW
    for event, length in steps_and_minutes:
        entries.append(Entry(at, "a", event, task))
        at += timedelta(minutes=length)
    return [*entries, Entry(at, "a", "pull-request", task)]


def sent_back(task, *why):
    return Entry(NOW, "a", "changes", task, why=why)


def sections(shown):
    """The HTML of the sections about the time and the mistakes."""
    start = shown.html.index(f"<h2>{TIME_HEADING}</h2>")
    return shown.html[start : shown.html.index('<h2 id="tasks">')]


def test_each_step_has_its_minutes_share_and_bar():
    log = timed(
        ("start", 5), ("plan", 10), ("build", 50), ("check", 15), ("review", 20)
    )
    shown = show(*log)
    assert shown.headed("Step") == [
        ["Plan", "10 min", "10%"],
        ["Build", "50 min", "50%"],
        ["Check", "15 min", "15%"],
        ["Review", "20 min", "20%"],
        ["Other", "5 min", "5%"],
    ]
    assert ["Step", "Working time", "Share"] in [rows[0] for *_, rows in shown.tables]
    widths = [f"width: {share}%" for share in (10, 50, 15, 20, 5)]
    assert bar_widths(shown)[-5:] == widths
    assert "Total working time 100 min." in shown.text


@pytest.mark.parametrize(
    "log",
    [
        timed(("plan", 1), ("build", 1), ("check", 1)),
        timed(("start", 1.4), ("plan", 1.4), ("build", 1.4), ("review", 1.4)),
        MIXED,
    ],
)
def test_the_time_per_step_agrees_with_the_report(log):
    shown = show(*log)
    total = shown.text.split("Total working time ")[1].split(" min.")[0]
    parts = ", ".join(
        f"{step.lower()} {amount} ({share})"
        for step, amount, share in shown.headed("Step")
    )
    assert f"Total working time {total} min: {parts}" in report.text(log).splitlines()


def test_each_kind_of_mistake_has_its_number_of_tasks():
    log = [
        sent_back(1, "wrong: a", "wrong: b", "tests: c"),
        sent_back(1, "wrong: d"),
        sent_back(2, "tests: e", "docs: f"),
        sent_back(3, "tests: g", "security: h"),
        sent_back(4, "wrong: i"),
        sent_back(5, "wrong: j"),
    ]
    shown = show(*log)
    assert shown.headed("Kind") == [
        [kind, count, lessons.KINDS[kind]]
        for kind, count in [
            ("tests", "3"),
            ("wrong", "3"),
            ("docs", "1"),
            ("security", "1"),
        ]
    ]
    assert "A task counts once for each kind." in shown.text


def test_the_reviewers_sentences_are_not_on_the_page():
    log = [
        sent_back(1, "wrong: first-secret"),
        sent_back(2, "second-secret without a colon", "third-kind: fourth-secret"),
    ]
    shown = show(*log)
    for text in ("first-secret", "second-secret", "third-kind", "fourth-secret"):
        assert text not in shown.html
    rows = [row[:2] for row in shown.headed("Kind")]
    assert rows == [["other", "1"], ["wrong", "1"]]


def test_without_working_time_there_is_a_sentence_instead_of_a_table():
    shown = show(*steps(1, "start"))
    assert "No working time is in the log yet." in shown.text
    assert shown.headed("Step") is None


def test_without_reasons_there_is_a_sentence_instead_of_a_table():
    shown = show(*MIXED)
    assert "The log has no reasons from the reviewer yet." in shown.text
    assert shown.rows("mistakes") is None


def test_the_log_cant_break_the_time_and_mistake_sections():
    bad = "</td><script>alert(1)</script>"
    log = [
        Entry(NOW, bad, bad, 1, why=(bad, f"{bad}: {bad}", f"wrong: {bad}")),
        Entry(NOW + timedelta(minutes=3), bad, "stop", 1),
    ]
    shown = show(*log)
    assert "script" not in [tag for tag, _ in shown.tags]
    assert "script" not in sections(shown)
    assert "alert" not in sections(shown)
    assert shown.headed("Step")[-1] == ["Other", "3 min", "100%"]
    assert [row[0] for row in shown.headed("Kind")] == ["other", "wrong"]


def test_the_two_tables_work_offline_on_a_phone_and_in_dark_mode():
    shown = show(*MIXED, sent_back(1, "wrong: a"))
    assert shown.headed("Step") and shown.headed("Kind")
    for text in ("http:", "https:", "url(", "@import"):
        assert text not in shown.html
    for tag, attrs in shown.tags:
        assert tag not in ("script", "link", "img", "iframe")
        assert not {"src", "href"} & set(attrs)
    viewport = {"name": "viewport", "content": "width=device-width, initial-scale=1"}
    assert ("meta", viewport) in shown.tags
    assert "@media (prefers-color-scheme: dark)" in shown.html
    wrap = (
        ".mistakes td:last-child {\n  width: 100%;\n  padding-right: 0;\n"
        "  white-space: normal;\n}"
    )
    assert wrap in shown.html


def test_the_tables_with_bars_can_get_narrow_on_a_phone(tries_page):
    # A test without a browser can't measure widths, so this checks what the
    # fitting is made of: nothing in the HTML that the phone rules can't change.
    shown = tries_page(a_try("alpha", True, "abc1234"))
    middle = [attrs for tag, attrs in shown.tags if tag == "td" and attrs]
    assert middle and all(attrs == {"class": "between"} for attrs in middle)
    assert shown.headed("Step") and try_rows(shown)
    styled = {attrs.get("class") for _, attrs in shown.tags if "style" in attrs}
    assert styled == {"bar"}
    # The bar can only move below the count if it comes right after it.
    assert re.search(
        r'<span class="count wide">[^<]*</span><span class="track">', shown.html
    )

    style = shown.html.split("<style>\n")[1].split("</style>")[0]
    wide, phone = style.split("@media (max-width: 30rem) {\n")
    assert ".chart .between {\n  width: 1%;\n  padding-right: 1rem;\n}" in wide
    assert wide.count("white-space: normal") == 1  # The meaning of a mistake.
    assert "overflow-wrap: break-word" not in wide
    # The block is the last one, so that it wins over the rules above it.
    assert phone.endswith("\n  }\n}\n")
    assert "\n}" not in phone.removesuffix("}\n")
    rules = {
        " ".join(selectors.split()): body.split()
        for selectors, body in re.findall(r"([^{}]+)\{([^{}]*)\}", phone)
    }

    def rule(selectors):
        return " ".join(rules[selectors])

    header = rule(".chart thead th, .mistakes thead th")
    assert "white-space: normal;" in header
    assert "overflow-wrap: break-word;" in header
    gaps = ".chart th, .chart .between, .mistakes th, .mistakes td:not(:last-child)"
    assert rule(gaps) == "padding-right: 0.5rem;"
    assert rule(".day") == "flex-wrap: wrap;"
    assert rule(".count.wide, .count.wide + .track") == "flex-basis: 100%;"


def test_the_docs_describe_the_time_and_the_mistakes():
    item = guide_part("dashboard")
    assert TIME_HEADING in item
    assert MISTAKES_HEADING in item


@pytest.mark.parametrize("alias", ["direct", "hard", "symbolic", "linked-input"])
def test_output_cannot_replace_pull_evidence(command, tmp_path, alias):
    data = tmp_path / "pulls.json"
    data.write_text("[]")
    out = tmp_path / "alias"
    if alias == "hard":
        out.hardlink_to(data)
    elif alias == "direct":
        out = data
    else:
        out.symlink_to(data)
        if alias == "linked-input":
            data, out = out, data
    code, message, error = command(MIXED, out, ["--pulls", str(data)])
    assert code == 1 and not message and "output" in error
    assert data.read_text() == out.read_text() == "[]"


@pytest.mark.parametrize(
    "name",
    [
        "factory.toml",
        "projects.toml",
        "schedule.toml",
        "benchmark/results.jsonl",
        "benchmark/first-builds.jsonl",
        "benchmark/tasks.toml",
    ],
)
def test_dashboard_cannot_create_or_replace_project_inputs(command, tmp_path, name):
    out = tmp_path / "project" / name
    out.parent.mkdir(exist_ok=True)
    assert command(MIXED, out)[0] == 1
    assert not out.exists()


def test_dashboard_replacement_is_private(command, tmp_path):
    out = tmp_path / "page.html"
    out.write_text("previous")
    out.chmod(0o644)
    assert command(MIXED, out)[0] == 0
    assert not out.stat().st_mode & 0o077


def test_dashboard_replace_failure_leaves_previous_page(command, tmp_path, monkeypatch):
    out = tmp_path / "page.html"
    out.write_text("previous")

    def fail(source, dest):
        assert source.parent == dest.parent == tmp_path
        assert source.read_text().startswith("<!doctype html>")
        raise OSError(28, "No space left on device")

    monkeypatch.setattr(Path, "replace", fail)
    assert command(MIXED, out)[0] == 1
    assert out.read_text() == "previous"
    assert set(tmp_path.iterdir()) == {out, tmp_path / "project"}


def test_dashboard_refuses_a_dangling_symlink(command, tmp_path):
    out = tmp_path / "link"
    target = tmp_path / "unexpected"
    out.symlink_to(target)
    assert command(MIXED, out)[0] == 1
    assert out.is_symlink() and not target.exists()


@pytest.mark.skipif(not hasattr(os, "mkfifo"), reason="requires POSIX")
def test_dashboard_refuses_a_pipe(command, tmp_path):
    out = tmp_path / "pipe"
    os.mkfifo(out)
    # A reader prevents a regression from hanging on open.
    reader = os.open(out, os.O_RDONLY | os.O_NONBLOCK)
    try:
        assert command([], out)[0] == 1
        assert out.is_fifo()
    finally:
        os.close(reader)


@pytest.mark.parametrize("filename", ["results.jsonl", "first-builds.jsonl"])
def test_duplicate_score_fields_keep_old_page_private(command, tmp_path, filename):
    folder = tmp_path / "project" / "benchmark"
    folder.mkdir()
    record = a_try("private-marker", True, "abc1234")
    ambiguous = '{"solved": false, ' + record[1:]
    (folder / filename).write_text(record + "\n" + ambiguous)
    out = tmp_path / "page.html"
    out.write_text("previous")
    code, printed, error = command(MIXED, out)
    assert code == 1 and not printed
    assert "line 2" in error and "duplicate" in error and "private-marker" not in error
    assert out.read_text() == "previous"


@pytest.mark.parametrize(
    ("count", "share"), [(0, "0%"), (1, "<1%"), (199, ">99%"), (200, "100%")]
)
def test_partial_dashboard_counts_stay_distinct_from_endpoints(count, share):
    pulls = [merged(2027, 1, 5)] * count + [CLOSED] * (200 - count)
    assert pull_numbers(with_pulls(*pulls))[-1] == [
        share,
        f"{count} of 200 finished pull requests",
    ]
    day = NOW.date()
    scores = Scores((Run(day, count, 200),))
    versions = [Version("abc1234", "haiku", day, count, 200)]
    shown = Page(page([], UTC, scores, first_tries=versions))
    widths = bar_widths(shown)
    assert len(widths) == 2
    for width in widths:
        if count in (0, 200):
            assert width == f"width: {share}"
        else:
            assert 0 < float(width.removeprefix("width: ").removesuffix("%")) < 100


def test_one_merge_remains_visible_beside_a_busy_week():
    shown = with_pulls(merged(2027, 1, 12), *[merged(2027, 1, 5)] * 200)
    assert bar_widths(shown)[-2:] == ["width: 1%", "width: 100%"]
