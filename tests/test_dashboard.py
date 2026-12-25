import json
from datetime import UTC, datetime, timedelta
from html.parser import HTMLParser
from pathlib import Path

import pytest

from software_factory import report, runlog
from software_factory.cli import main
from software_factory.dashboard import approved_at_first_review, page
from software_factory.runlog import Entry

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

    @property
    def chart(self):
        return self.rows("chart")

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

    def run(entries, out=tmp_path / "page.html"):
        logs = {root: entries}
        monkeypatch.setattr(runlog, "read", lambda folder: logs[folder])
        code = main(["dashboard", "--out", str(out), str(root)])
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
    assert report.text(MIXED).splitlines()[-2:] == [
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
    assert bars == ["width: 100%", "width: 0%", "width: 50%"]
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


def test_the_readme_shows_the_command():
    readme = Path(__file__).parents[1] / "README.md"
    assert "factory dashboard --out page.html" in readme.read_text(encoding="utf-8")
