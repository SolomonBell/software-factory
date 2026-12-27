from datetime import UTC, datetime, timedelta

import pytest

from software_factory import runlog
from software_factory.cli import main
from software_factory.runlog import Entry

NOW = datetime(2027, 1, 5, 2, 0, tzinfo=UTC)
SCHEDULE = """\
timezone = "America/Los_Angeles"
start = "02:00"
end = "07:00"
weekly_reset_day = "Saturday"
weekly_reset_time = "15:00"
tasks_per_night = 2
unlimited_nights = 2
"""


def entry(minutes, run, event, task=None):
    return Entry(NOW + timedelta(minutes=minutes), run, event, task)


@pytest.fixture
def history(monkeypatch, capsys, tmp_path):
    """Runs the command for task 12 on a log with the given entries."""

    def run(*entries):
        logs = {tmp_path: list(entries)}
        monkeypatch.setattr(runlog, "read", lambda root: logs[root])
        code = main(["history", "12", str(tmp_path)])
        return code, *capsys.readouterr()

    return run


def test_it_lists_only_the_tasks_steps_in_log_order(history):
    code, out, err = history(
        entry(0, "a", "start", 12),
        entry(1, "a", "plan", 12),
        entry(5, "b", "start", 13),
        entry(30, "a", "build", 12),
        entry(29, "a", "check", 12),  # Clocks can differ, so the log's order counts.
        entry(90, "a", "pull-request", 12),
        entry(91, "a", "stop"),
    )
    assert (code, err) == (0, "")
    # No blank line for the other task, which another run worked on in between.
    expected = """\
Times are in UTC.

2027-01-05 02:00  a  start
2027-01-05 02:01  a  plan
2027-01-05 02:30  a  build
2027-01-05 02:29  a  check
2027-01-05 03:30  a  pull-request
"""
    assert out == expected


def test_the_reasons_of_a_review_are_below_its_step(history):
    why = ("docs: the README is old", "tests: no test for an empty file")
    sent_back = Entry(NOW, "a", "changes", 12, why=why)
    code, out, _ = history(sent_back, entry(1, "a", "build", 12))
    assert code == 0
    assert out.splitlines()[2:] == [
        "2027-01-05 02:00  a  changes",
        "    docs: the README is old",
        "    tests: no test for an empty file",
        "2027-01-05 02:01  a  build",
    ]


def test_a_build_shows_its_model(history):
    built = Entry(NOW, "a", "build", 12, model="sonnet")
    _, out, _ = history(built, entry(1, "a", "build", 12))
    assert out.splitlines()[2:] == [
        "2027-01-05 02:00  a  build (sonnet)",
        "2027-01-05 02:01  a  build",
    ]


def test_a_build_shows_its_specialists(history):
    names = ("chart-maker", "data-cleaner")
    built = Entry(NOW, "a", "build", 12, model="opus", specialists=names)
    assert "build (opus, chart-maker, data-cleaner)\n" in history(built)[1]


def test_a_build_without_a_model_still_shows_its_specialists(history):
    built = Entry(NOW, "a", "build", 12, specialists=("data-cleaner",))
    assert "build (data-cleaner)\n" in history(built)[1]


def test_a_blank_line_separates_different_runs(history):
    _, out, _ = history(
        entry(0, "a", "start", 12),
        entry(1, "a", "plan", 12),
        entry(200, "b", "start", 12),
        entry(400, "a", "start", 12),
    )
    expected = """\
Times are in UTC.

2027-01-05 02:00  a  start
2027-01-05 02:01  a  plan

2027-01-05 05:20  b  start

2027-01-05 08:40  a  start
"""
    assert out == expected


@pytest.mark.parametrize(
    "entries", [[], [entry(0, "a", "start", 13), entry(1, "a", "stop")]]
)
def test_a_task_that_is_not_in_the_log_is_an_error(history, entries):
    message = "error: the run log has nothing about task 12\n"
    assert history(*entries) == (1, "", message)


def test_times_are_in_the_schedules_time_zone(history, tmp_path):
    (tmp_path / "schedule.toml").write_text(SCHEDULE)
    _, out, _ = history(entry(0, "a", "start", 12))
    expected = """\
Times are in America/Los_Angeles.

2027-01-04 18:00  a  start
"""
    assert out == expected


def test_a_broken_schedule_is_an_error_and_not_utc(history, tmp_path):
    (tmp_path / "schedule.toml").write_text('timezone = "UTC')
    code, out, err = history(entry(0, "a", "start", 12))
    assert (code, out) == (1, "")
    assert "schedule.toml is not valid TOML" in err
