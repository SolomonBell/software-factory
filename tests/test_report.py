from datetime import UTC, datetime, timedelta

import pytest

from software_factory import cli, runlog
from software_factory.cli import main
from software_factory.report import group_by_task, step_times, table, text, working_time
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
NO_PACE = "No run has finished a task yet, so what fits in an hour isn't known."
TOO_SHORT = (
    "What fits in an hour isn't known yet, because these runs took less than a minute."
)


def pace(runs, tasks, average, hourly):
    """The two lines about what fits in a night."""
    return [
        f"Runs that finished a task: {runs}, tasks finished: {tasks}, "
        f"average run from first to last entry: {average} min",
        f"Tasks that fit in an hour of a run at that pace: about {hourly}",
    ]


MIXED_PACE = "\n".join(pace(2, 3, 110, "0.8"))
# The work helper only records a start and an end, so all its time is "other".
MIXED_STEPS = (
    "Total working time 352 min: plan 0 min (0%), build 0 min (0%), "
    "check 0 min (0%), review 0 min (0%), other 352 min (100%)"
)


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
    assert text(MIXED).splitlines()[-4] == COUNTS


def test_the_average_is_of_tasks_with_a_pull_request_only():
    assert text(MIXED).splitlines()[-3] == AVERAGE


def test_without_a_pull_request_there_is_no_average():
    entries = [*work(3, 90, "needs-owner"), *work(4, 120, "review")]
    counts = "Pull request: 0, back to the owner: 1, unfinished: 1"
    steps = (
        "Total working time 210 min: plan 0 min (0%), build 0 min (0%), "
        "check 0 min (0%), review 0 min (0%), other 210 min (100%)"
    )
    assert text(entries) == f"{table(entries)}\n\n{steps}\n{counts}\n{NO_PACE}"


@pytest.mark.parametrize("entries", [[], [Entry(NOW, "a", "stop")]])
def test_a_log_without_tasks_only_says_that_it_is_empty(entries):
    assert text(entries) == "The run log is empty."


def test_the_command_prints_the_totals(monkeypatch, capsys):
    monkeypatch.setattr(runlog, "read", lambda _: MIXED)
    assert main(["report"]) == 0
    lines = f"{MIXED_STEPS}\n{COUNTS}\n{AVERAGE}\n{MIXED_PACE}"
    expected = f"{table(MIXED)}\n\n{lines}\n"
    assert capsys.readouterr().out == expected


def log(*events, task=1, run="a"):
    """One run's entries for a task, each as (minutes after NOW, event)."""
    return [Entry(NOW + timedelta(minutes=m), run, event, task) for m, event in events]


def parts(*entries):
    """The minutes of plan, build, check, review and other."""
    times = step_times({1: list(entries)})
    assert list(times) == ["plan", "build", "check", "review", "other"]
    return [time / timedelta(minutes=1) for time in times.values()]


# A task that the reviewer sent back once.
REVIEWED = log(
    (0, "start"),
    (2, "plan"),
    (12, "publish"),
    (14, "build"),
    (44, "check"),
    (49, "publish"),
    (50, "review"),
    (60, "changes"),
    (61, "build"),
    (71, "check"),
    (73, "review"),
    (83, "publish"),
    (85, "pull-request"),
)


def test_the_time_of_each_step_is_shown_below_the_table():
    line = (
        "Total working time 85 min: plan 10 min (12%), build 40 min (47%), "
        "check 7 min (8%), review 20 min (24%), other 8 min (9%)"
    )
    counts = "Pull request: 1, back to the owner: 0, unfinished: 0"
    average = "Average working time with a pull request: 85 min"
    night = "\n".join(pace(1, 1, 85, "0.7"))
    expected = f"{table(REVIEWED)}\n\n{line}\n{counts}\n{average}\n{night}"
    assert text(REVIEWED) == expected


@pytest.mark.parametrize(
    "entries",
    [MIXED, REVIEWED, log((9, "check"), (0, "start"), (4, "build"), (11, "review"))],
)
def test_the_parts_add_up_to_the_working_time(entries):
    by_task = group_by_task(entries)
    total = sum((working_time(e) for e in by_task.values()), timedelta())
    assert sum(step_times(by_task).values(), timedelta()) == total


def test_entries_out_of_time_order_are_sorted_first():
    entries = log((9, "check"), (0, "start"), (4, "build"), (11, "review"))
    assert parts(*entries) == [0, 5, 2, 0, 4]


def test_rounded_minutes_and_shares_add_up_to_the_total():
    entries = log((0, "plan"), (1.4, "build"), (2.8, "check"), (4.2, "pull-request"))
    assert (
        "Total working time 4 min: plan 2 min (34%), build 1 min (33%), "
        "check 1 min (33%), review 0 min (0%), other 0 min (0%)"
    ) in text(entries).splitlines()


def test_the_wait_between_two_runs_is_in_no_part():
    first = log((0, "start"), (1, "plan"), (3, "build"))
    second = log((303, "start"), (304, "build"), (309, "pull-request"), run="b")
    assert parts(*first, *second) == [2, 5, 0, 0, 2]


def test_a_step_that_was_cut_off_adds_no_time():
    entries = log((0, "start"), (2, "plan"), (10, "build"))
    assert parts(*entries) == [8, 0, 0, 0, 2]
    assert "| #1 | unfinished | 10 min |" in text(entries)
    assert "Total working time 10 min: plan 8 min (80%), build 0 min" in text(entries)


def test_without_any_working_time_there_is_no_step_line():
    entries = log((0, "start"))
    counts = "Pull request: 0, back to the owner: 0, unfinished: 1"
    assert text(entries) == f"{table(entries)}\n\n{counts}\n{NO_PACE}"


def test_tasks_built_at_the_same_time_each_get_their_full_step_times():
    one = log((0, "plan"), (10, "build"), (30, "pull-request"))
    two = log((5, "build"), (15, "check"), (20, "pull-request"), task=2)
    mixed = sorted(one + two, key=lambda e: e.at)
    times = step_times(group_by_task(mixed))
    assert [t / timedelta(minutes=1) for t in times.values()] == [10, 30, 5, 0, 0]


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

Total working time 60 min: plan 0 min (0%), build 0 min (0%), \
check 0 min (0%), review 0 min (0%), other 60 min (100%)
Pull request: 1, back to the owner: 0, unfinished: 0
Average working time with a pull request: 60 min
Runs that finished a task: 1, tasks finished: 1, average run from first to last entry: \
40 min
Tasks that fit in an hour of a run at that pace: about 1.5
"""
    assert report(monkeypatch, capsys, OLD + AGAIN, "--days", "7") == expected


def test_days_counts_the_same_tasks_in_the_step_times(monkeypatch, capsys):
    # Task 9 is recent and has real steps. Old task 6 would make the total 90 more.
    steps = log((0, "plan"), (15, "build"), (45, "pull-request"), task=9)
    old = log((-40000, "build"), (-39970, "pull-request"), task=6, run="old")
    out = report(monkeypatch, capsys, old + steps, "--days", "7", now=NOW + DAY)
    assert "| #6 |" not in out
    assert (
        "Total working time 45 min: plan 15 min (33%), build 30 min (67%), "
        "check 0 min (0%), review 0 min (0%), other 0 min (0%)\n"
    ) in out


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


def stop(minutes, run="a"):
    return Entry(NOW + timedelta(minutes=minutes), run, "stop")


def test_the_last_lines_count_only_runs_that_finished_a_task():
    finished = [
        *log((0, "start"), (30, "pull-request")),
        stop(40),
        *log((100, "start"), (160, "pull-request"), task=2, run="b"),
    ]
    other = log((200, "start"), (500, "needs-owner"), task=3, run="c")
    for entries in (finished, finished + other):
        assert text(entries).splitlines()[-2:] == pace(2, 2, 50, "1.2")


def test_tasks_built_at_the_same_time_count_by_the_time_that_passed():
    entries = [
        *log((0, "start"), (25, "pull-request")),
        *log((5, "start"), (30, "pull-request"), task=2),
    ]
    assert text(entries).splitlines()[-2:] == pace(1, 2, 30, "4.0")


def test_the_pace_comes_from_the_total_time_of_all_runs():
    # The runs' own paces are 6 and 0.5, and their average would be 3.2.
    entries = [
        *log((0, "start"), (10, "pull-request")),
        *log((100, "start"), (220, "pull-request"), task=2, run="b"),
    ]
    assert text(entries).splitlines()[-2:] == pace(2, 2, 65, "0.9")


def test_a_run_that_was_cut_off_counts_up_to_its_last_entry():
    entries = [
        *log((0, "start"), (20, "pull-request")),
        *log((21, "start"), (60, "build"), task=2),
    ]
    assert text(entries).splitlines()[-2:] == pace(1, 1, 60, "1.0")
    cut_off = log((100, "start"), (400, "build"), task=3, run="b")
    assert text(entries + cut_off).splitlines()[-2:] == pace(1, 1, 60, "1.0")


@pytest.mark.parametrize(
    "entries",
    [
        log((0, "start")),
        log((0, "start"), (9, "build")),
        log((0, "start"), (9, "needs-owner")),
    ],
)
def test_without_a_finished_task_there_is_no_pace(entries):
    lines = text(entries).splitlines()
    assert lines[-1] == NO_PACE
    assert "Tasks that fit" not in text(entries)


def test_a_run_of_no_time_has_no_pace_yet():
    entries = log((0, "pull-request"))
    first = pace(1, 1, 0, "")[0]
    assert text(entries).splitlines()[-2:] == [first, TOO_SHORT]


def test_days_leaves_other_tasks_out_of_the_pace(monkeypatch, capsys):
    day = 24 * 60
    recent = [*log((0, "start"), (30, "pull-request"), task=9), stop(40)]
    old = [
        *log((-30 * day, "start"), (-30 * day + 90, "pull-request"), run="old"),
        stop(-30 * day + 100, run="old"),
    ]
    # An old task in the recent run: neither it nor its time counts.
    same_run = log((-20 * day, "start"), (-20 * day + 5, "pull-request"), task=2)
    entries = old + same_run + recent
    out = report(monkeypatch, capsys, entries, "--days", "7", now=NOW + DAY)
    assert out.splitlines()[-2:] == pace(1, 1, 40, "1.5")
