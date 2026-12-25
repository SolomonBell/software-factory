from datetime import UTC, datetime, timedelta

import pytest

from software_factory import cli, runlog
from software_factory.cli import main
from software_factory.report import table, text
from software_factory.runlog import Entry

NOW = datetime(2027, 1, 5, 2, 0, tzinfo=UTC)


def work(task, minutes, last, run="a", begin=0):
    """One run's work on a task, from start to its last event."""
    start = NOW + timedelta(minutes=begin)
    return [
        Entry(start, run, "start", task),
        Entry(start + timedelta(minutes=minutes), run, last, task),
    ]


# Rounding each task first would give (10 + 11) / 2, which rounds to 10, not 11.
MIXED = [
    *work(1, 5.2, "build"),
    *work(1, 5.2, "pull-request", run="b", begin=300),
    *work(2, 11.4, "pull-request"),
    *work(3, 90, "needs-owner"),
    *work(4, 120, "review"),
    *work(5, 60, "pull-request"),
    *work(5, 60, "plan", run="b", begin=300),
    Entry(NOW + timedelta(minutes=400), "b", "stop"),
]
COUNTS = "Pull request: 2, back to the owner: 1, unfinished: 2"
AVERAGE = "Average working time with a pull request: 11 min"


def test_the_table_comes_first_and_stays_as_it_is():
    expected = """\
| Task | Result | Working time | Runs | Reviews |
| --- | --- | --- | --- | --- |
| #1 | pull-request | 10 min | 2 | 0 |
| #2 | pull-request | 11 min | 1 | 0 |
| #3 | needs-owner | 90 min | 1 | 0 |
| #4 | unfinished | 120 min | 1 | 1 |
| #5 | unfinished | 120 min | 2 | 0 |"""
    assert table(MIXED) == expected
    assert text(MIXED).startswith(expected + "\n\n")


def test_each_task_counts_once_by_its_last_result():
    assert text(MIXED).splitlines()[-2] == COUNTS


def test_the_average_is_of_tasks_with_a_pull_request_only():
    assert text(MIXED).splitlines()[-1] == AVERAGE


def test_without_a_pull_request_there_is_no_average():
    entries = [*work(3, 90, "needs-owner"), *work(4, 120, "review")]
    counts = "Pull request: 0, back to the owner: 1, unfinished: 1"
    assert text(entries) == f"{table(entries)}\n\n{counts}"


@pytest.mark.parametrize("entries", [[], [Entry(NOW, "a", "stop")]])
def test_a_log_without_tasks_only_says_that_it_is_empty(entries):
    assert text(entries) == "The run log is empty."


def test_the_command_prints_the_totals(monkeypatch, capsys):
    monkeypatch.setattr(runlog, "read", lambda _: MIXED)
    assert main(["report"]) == 0
    assert capsys.readouterr().out == f"{table(MIXED)}\n\n{COUNTS}\n{AVERAGE}\n"


DAY = timedelta(days=1)
# Task 6 was finished long ago. Task 7 ran 10 days ago and again yesterday.
OLD = work(6, 30, "pull-request", begin=-30 * 24 * 60)
AGAIN = [
    *work(7, 20, "review", begin=-10 * 24 * 60),
    *work(7, 40, "pull-request", run="b", begin=-24 * 60),
]


def report(monkeypatch, capsys, entries, *options, now=NOW):
    """What factory report prints for a log, at a fixed time."""
    monkeypatch.setattr(runlog, "read", lambda _: entries)
    monkeypatch.setattr(cli, "_now", lambda: now)
    assert main(["report", *options]) == 0
    return capsys.readouterr().out


def test_days_shows_recent_tasks_with_their_full_numbers(monkeypatch, capsys):
    expected = """\
| Task | Result | Working time | Runs | Reviews |
| --- | --- | --- | --- | --- |
| #7 | pull-request | 60 min | 2 | 1 |

Pull request: 1, back to the owner: 0, unfinished: 0
Average working time with a pull request: 60 min
"""
    assert report(monkeypatch, capsys, OLD + AGAIN, "--days", "7") == expected


@pytest.mark.parametrize(
    "age, shown", [(7 * DAY, True), (7 * DAY + timedelta(minutes=1), False)]
)
def test_an_entry_counts_up_to_exactly_that_old(monkeypatch, capsys, age, shown):
    entries = [Entry(NOW - age, "a", "start", 8)]
    out = report(monkeypatch, capsys, entries, "--days", "7")
    assert ("| #8 |" in out) == shown


def test_without_days_old_tasks_still_show(monkeypatch, capsys):
    out = report(monkeypatch, capsys, OLD + AGAIN, now=NOW + 1000 * DAY)
    assert out == text(OLD + AGAIN) + "\n"
    assert "| #6 |" in out


@pytest.mark.parametrize("entries", [OLD, [], [Entry(NOW, "a", "stop")]])
@pytest.mark.parametrize(
    "days, period", [("7", "in the last 7 days"), ("1", "in the last day")]
)
def test_no_recent_work_is_said_in_one_line(monkeypatch, capsys, entries, days, period):
    out = report(monkeypatch, capsys, entries, "--days", days)
    assert out == f"Nothing was worked on {period}.\n"


def test_a_huge_number_of_days_shows_everything(monkeypatch, capsys):
    out = report(monkeypatch, capsys, OLD + AGAIN, "--days", "9999999999999")
    assert out == text(OLD + AGAIN) + "\n"


@pytest.mark.parametrize("days", ["0", "-1", "seven", "7.5", ""])
def test_days_must_be_a_whole_number_of_1_or_more(monkeypatch, capsys, days):
    monkeypatch.setattr(runlog, "read", lambda _: pytest.fail("the log was read"))
    with pytest.raises(SystemExit) as stopped:
        main(["report", "--days", days])
    assert stopped.value.code == 2
    out, err = capsys.readouterr()
    assert out == ""
    assert f"--days: must be a whole number, 1 or more, not '{days}'" in err
