from datetime import UTC, datetime, timedelta

import pytest

from software_factory import runlog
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
