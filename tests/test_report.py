from dataclasses import replace
from datetime import UTC, datetime, timedelta

import pytest

from software_factory import commands, runlog
from software_factory.cli import main
from software_factory.dashboard import page
from software_factory.report import (
    group_by_task,
    recent_text,
    step_times,
    table,
    text,
    working_time,
)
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


# The usage limit stopped this run for 47 minutes in the middle of its build.
STOPPED = log(
    (0, "start"),
    (2, "plan"),
    (12, "build"),
    (59, "start"),
    (60, "build"),
    (70, "check"),
    (80, "pull-request"),
)
# This run asked the owner about its task and went on with it after 87 minutes.
ANSWERED = log((0, "start"), (10, "needs-owner"), (97, "start"), (100, "build"))


@pytest.mark.parametrize(
    "entries",
    [
        MIXED,
        REVIEWED,
        log((9, "check"), (0, "start"), (4, "build"), (11, "review")),
        STOPPED,
        ANSWERED,
    ],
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
    monkeypatch.setattr(commands, "_now", lambda: now)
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


def wait_line(times, waited):
    return (
        f"Runs that stopped and went on by themselves: {times}, "
        f"waiting {waited} min in all. This wait isn't working time."
    )


def waiting_pace(runs, tasks, average, hourly):
    """The lines of pace, for runs that were stopped and went on."""
    first, last = pace(runs, tasks, average, hourly)
    return [first.replace("last entry:", "last entry, without the waits:"), last]


def test_a_wait_in_the_middle_of_a_build_is_not_working_time():
    assert parts(*STOPPED) == [10, 10, 10, 0, 3]
    assert working_time(STOPPED) == timedelta(minutes=33)
    lines = text(STOPPED).splitlines()
    assert "| #1 | pull-request | 33 min | 1 | 0 |" in lines
    assert lines[4:] == [
        "Total working time 33 min: plan 10 min (31%), build 10 min (30%), "
        "check 10 min (30%), review 0 min (0%), other 3 min (9%)",
        wait_line("1 time", 47),
        "Pull request: 1, back to the owner: 0, unfinished: 0",
        "Average working time with a pull request: 33 min",
        *waiting_pace(1, 1, 33, "1.8"),
    ]


def test_a_wait_does_not_count_on_the_dashboard_page():
    shown = page(STOPPED, UTC)
    assert "Total working time 33 min." in shown
    assert '<th scope="row">#1</th><td>pull-request</td><td>33 min</td>' in shown


def test_two_tasks_that_were_stopped_together_are_one_wait():
    one = log(
        (0, "start"), (5, "build"), (60, "start"), (61, "build"), (80, "pull-request")
    )
    two = log(
        (1, "start"),
        (6, "build"),
        (10, "check"),
        (62, "start"),
        (63, "check"),
        (90, "pull-request"),
        task=2,
    )
    assert working_time(one) == timedelta(minutes=25)
    assert working_time(two) == timedelta(minutes=37)
    lines = text(one + two).splitlines()
    assert wait_line("1 time", 50) in lines
    assert lines[-2:] == waiting_pace(1, 2, 40, "3.0")


@pytest.mark.parametrize(
    "other",
    [
        [(1, "start"), (6, "build"), (40, "pull-request")],
        [(1, "start"), (6, "build"), (40, "check"), (70, "pull-request")],
    ],
)
def test_time_in_which_another_task_was_worked_on_still_counts(other):
    one = log((0, "start"), (5, "build"), (60, "start"), (80, "pull-request"))
    two = log(*other, task=2)
    assert working_time(one) == timedelta(minutes=25)
    assert working_time(two) == timedelta(minutes=other[-1][0] - 1)
    lines = text(one + two).splitlines()
    assert wait_line("1 time", 20) in lines
    assert lines[-2:] == waiting_pace(1, 2, 60, "2.0")


def test_every_stop_counts_also_in_a_run_that_finished_no_task():
    entries = [
        *log((0, "start"), (5, "build"), (35, "start"), (40, "build"), (60, "start")),
        *log((0, "start"), (7, "start"), task=2, run="b"),
    ]
    assert wait_line("2 times", 50) in text(entries[:5]).splitlines()
    assert wait_line("3 times", 57) in text(entries).splitlines()
    assert text(entries).splitlines()[-1] == NO_PACE


def test_a_stopped_task_that_goes_on_after_the_other_one_is_no_second_stop():
    one = log((0, "start"), (5, "build"), (60, "start"), (80, "pull-request"))
    two = log((1, "start"), (10, "build"), (81, "start"), (90, "pull-request"), task=2)
    lines = text(one + two).splitlines()
    assert wait_line("1 time", 51) in lines
    assert lines[-2:] == waiting_pace(1, 2, 39, "3.1")


@pytest.mark.parametrize(
    ("other", "waited", "average", "hourly"),
    [
        ([(59, "start"), (90, "pull-request")], 54, 36, "3.3"),
        ([(30, "start"), (40, "pull-request")], 45, 35, "3.4"),
    ],
)
def test_time_before_another_task_first_starts_is_part_of_the_wait(
    other, waited, average, hourly
):
    one = log((0, "start"), (5, "build"), (60, "start"), (80, "pull-request"))
    lines = text(one + log(*other, task=2)).splitlines()
    assert wait_line("1 time", waited) in lines
    assert lines[-2:] == waiting_pace(1, 2, average, hourly)


@pytest.mark.parametrize(("last", "waited"), [(55, 5), (56, 0)])
def test_only_a_long_silence_counts_while_another_task_has_no_restart(last, waited):
    one = log((0, "start"), (5, "build"), (60, "start"), (80, "pull-request"))
    two = log((1, "start"), (last, "check"), (70, "pull-request"), task=2)
    lines = text(one + two).splitlines()
    assert (wait_line("1 time", waited) in lines) == bool(waited)
    assert any("went on by themselves" in line for line in lines) == bool(waited)


def test_a_long_wait_after_the_first_restart_is_a_second_stop():
    one = log((0, "start"), (5, "build"), (60, "start"), (61, "pull-request"))
    two = log(
        (1, "start"), (10, "build"), (120, "start"), (130, "pull-request"), task=2
    )
    lines = text(one + two).splitlines()
    assert wait_line("2 times", 109) in lines
    assert lines[-2:] == waiting_pace(1, 2, 21, "5.7")


@pytest.mark.parametrize(("again", "times"), [(84, "1 time"), (85, "2 times")])
def test_a_pause_between_two_restarts_is_a_new_stop_from_five_minutes(again, times):
    one = log((0, "start"), (5, "build"), (60, "start"), (80, "pull-request"))
    two = log((1, "start"), (10, "build"), (again, "start"), task=2)
    assert wait_line(times, 50 + again - 80) in text(one + two).splitlines()


def test_idle_time_before_a_counted_stop_ended_is_no_second_stop():
    # Task 2 first starts at 10 and goes on first, so only task 1 waited from 0 to 10.
    one = log((0, "start"), (61, "start"), (80, "pull-request"))
    two = log((10, "start"), (60, "start"), (70, "pull-request"), task=2)
    assert wait_line("1 time", 60) in text(one + two).splitlines()


def test_without_a_restart_nothing_is_said_about_waits():
    taken_over = [
        *log((0, "start"), (5, "build")),
        *log((300, "start"), (330, "pull-request"), run="b"),
    ]
    for entries in (REVIEWED, taken_over):
        assert "wait" not in text(entries)
    assert working_time(taken_over) == timedelta(minutes=35)


def test_a_wait_of_less_than_half_a_minute_gets_no_line():
    entries = log((0, "start"), (0.4, "start"), (10, "needs-owner"))
    assert "went on by themselves" not in text(entries)


def owner_line(times, waited):
    return (
        f"Tasks waited for the owner within a run: {times}, "
        f"{waited} min in all. This wait isn't working time."
    )


def test_the_wait_for_the_owner_is_not_working_time():
    assert working_time(ANSWERED) == timedelta(minutes=13)
    assert parts(*ANSWERED) == [0, 0, 0, 0, 13]
    assert text(ANSWERED).splitlines()[2:] == [
        "| #1 | unfinished | 13 min | 1 | 0 |",
        "",
        "Total working time 13 min: plan 0 min (0%), build 0 min (0%), "
        "check 0 min (0%), review 0 min (0%), other 13 min (100%)",
        owner_line("1 time", 87),
        "Pull request: 0, back to the owner: 0, unfinished: 1",
        NO_PACE,
    ]


def test_a_task_can_wait_for_the_owner_twice():
    entries = log(
        (0, "start"),
        (10, "needs-owner"),
        (40, "start"),
        (45, "needs-owner"),
        (65, "start"),
        (75, "pull-request"),
    )
    assert working_time(entries) == timedelta(minutes=25)
    lines = text(entries).splitlines()
    assert owner_line("2 times", 50) in lines
    assert "Average working time with a pull request: 25 min" in lines
    assert lines[-2:] == waiting_pace(1, 1, 25, "2.4")


def test_two_tasks_that_wait_for_the_owner_together_leave_a_run_its_time_once():
    # Nothing was worked on from 20 to 60. Each task's own wait is longer.
    one = log((0, "start"), (10, "needs-owner"), (60, "start"), (80, "pull-request"))
    two = log(
        (0, "start"), (20, "needs-owner"), (70, "start"), (90, "pull-request"), task=2
    )
    lines = text(one + two).splitlines()
    assert owner_line("2 times", 100) in lines
    assert lines[-2:] == waiting_pace(1, 2, 50, "2.4")


@pytest.mark.parametrize(
    ("other", "expected"),
    [
        # Only the time from 70 to 100 was idle.
        ([(10, "start"), (70, "pull-request")], waiting_pace(1, 2, 80, "1.5")),
        # A long step without an entry is work, also right before the answer.
        ([(10, "start"), (20, "build"), (105, "pull-request")], pace(1, 2, 110, "1.1")),
    ],
)
def test_work_on_another_task_during_the_wait_for_the_owner_counts(other, expected):
    one = log((0, "start"), (10, "needs-owner"), (100, "start"), (110, "pull-request"))
    two = log(*other, task=2)
    assert working_time(one) == timedelta(minutes=20)
    assert working_time(two) == timedelta(minutes=other[-1][0] - 10)
    lines = text(one + two).splitlines()
    assert owner_line("1 time", 90) in lines
    assert lines[-2:] == expected


def test_a_wait_for_the_owner_and_then_a_stop_are_both_left_out():
    entries = log(
        (0, "start"),
        (10, "needs-owner"),
        (97, "start"),
        (100, "build"),
        (147, "start"),
        (148, "build"),
        (160, "pull-request"),
    )
    assert working_time(entries) == timedelta(minutes=26)
    lines = text(entries).splitlines()
    assert wait_line("1 time", 47) in lines
    assert owner_line("1 time", 87) in lines
    assert lines[-2:] == waiting_pace(1, 1, 26, "2.3")


def test_a_stop_during_a_wait_for_the_owner_is_not_left_out_twice():
    one = log((0, "start"), (10, "needs-owner"), (100, "start"), (110, "pull-request"))
    two = log((1, "start"), (40, "build"), (90, "start"), (95, "pull-request"), task=2)
    assert working_time(one) == timedelta(minutes=20)
    assert working_time(two) == timedelta(minutes=44)
    lines = text(one + two).splitlines()
    assert wait_line("1 time", 50) in lines
    assert owner_line("1 time", 90) in lines
    # Nothing was worked on from 40 to 90 and from 95 to 100.
    assert lines[-2:] == waiting_pace(1, 2, 55, "2.2")


def test_an_answer_in_a_later_run_gets_no_line():
    entries = [
        *log((0, "start"), (10, "needs-owner")),
        *log((300, "start"), (320, "pull-request"), run="b"),
    ]
    assert working_time(entries) == timedelta(minutes=30)
    assert "wait" not in text(entries)


def test_a_wait_for_the_owner_of_less_than_half_a_minute_gets_no_line():
    entries = log((0, "start"), (10, "needs-owner"), (10.4, "start"))
    assert "waited for the owner" not in text(entries)


def test_the_page_and_the_report_leave_out_the_same_wait_for_the_owner():
    assert "Total working time 13 min:" in text(ANSWERED)
    assert "| #1 | unfinished | 13 min |" in text(ANSWERED)
    shown = page(ANSWERED, UTC)
    assert "Total working time 13 min." in shown
    assert '<th scope="row">#1</th><td>unfinished</td><td>13 min</td>' in shown


def tries(task, *steps):
    """A task's entries, a minute apart. "build:opus" is a build by opus."""
    entries = []
    for minute, step in enumerate(steps):
        event, _, model = step.partition(":")
        entry = log((minute, event), task=task)[0]
        entries.append(replace(entry, model=model or None))
    return entries


def many(model, count, first=1):
    """Tasks of one model that were approved at the first review."""
    return [
        entry
        for task in range(first, first + count)
        for entry in tries(task, f"build:{model}", "review", "publish")
    ]


APPROVED = ("review", "publish", "pull-request")
SENT_BACK = ("review", "changes")
LIGHTER = (
    "The lighter model gets the smaller tasks, "
    "so a higher share doesn't show that it is better."
)
COUNTS_FOR_FIRST = (
    "A task counts for the model that built it first, "
    "also if a stronger model took over before the review."
)


def section(entries):
    """The report's lines about the models, from the heading on."""
    lines = text(entries).splitlines()
    return lines[lines.index("First tries of each model:") :]


def rows(entries):
    """The table rows about the models, without the two header lines."""
    return [line for line in section(entries) if line.startswith("| ")][2:]


def test_each_model_shows_its_tasks_and_approvals():
    entries = [
        # Opus comes first in the log, but the lighter model comes first in the table.
        *tries(1, "build:opus", *APPROVED),
        *tries(2, "build:sonnet", *APPROVED),
        *tries(3, "build:sonnet", *SENT_BACK),
        *tries(4, "build:sonnet", "check"),
        *tries(5, "build:haiku"),
        *tries(6, "plan", "needs-owner"),
    ]
    assert section(entries) == [
        "First tries of each model:",
        "",
        "| First built by | Tasks | Approved at the first review "
        "| A stronger model took over |",
        "| --- | --- | --- | --- |",
        "| haiku | 1 | none reviewed yet | 0 |",
        "| sonnet | 3 | 1 of 2 reviewed | 0 |",
        "| opus | 1 | 1 of 1 reviewed | 0 |",
        "",
        "haiku: 1 task is too few to compare. It takes at least 10.",
        "sonnet: 3 tasks are too few to compare. It takes at least 10.",
        "opus: 1 task is too few to compare. It takes at least 10.",
        COUNTS_FOR_FIRST,
        LIGHTER,
    ]


def test_unknown_names_come_last_in_alphabetical_order():
    names = ["zeta", "opus", "alpha"]
    entries = [e for n, m in enumerate(names, 1) for e in tries(n, f"build:{m}")]
    assert [row.split()[1] for row in rows(entries)] == ["opus", "alpha", "zeta"]


def test_a_task_counts_for_its_first_model_after_a_takeover():
    entries = tries(1, "build:sonnet", *SENT_BACK, "build:opus", *APPROVED)
    assert rows(entries) == ["| sonnet | 1 | 0 of 1 reviewed | 1 |"]


@pytest.mark.parametrize(
    "steps",
    [
        ("build:sonnet", "build:opus", *APPROVED),
        # A review that was cut off doesn't count as the first one.
        ("build:sonnet", "review", "start", "build:opus", *APPROVED),
    ],
)
def test_a_takeover_before_the_first_review_is_said(steps):
    row = "| sonnet | 1 | 1 of 1 reviewed | 1 (1 before the first review) |"
    assert rows(tries(1, *steps)) == [row]


def test_each_task_with_a_takeover_counts_once():
    entries = [
        *tries(1, "build:sonnet", "build:opus", "build:opus", *APPROVED),
        *tries(2, "build:sonnet", *SENT_BACK, "build:opus", "build:opus"),
    ]
    row = "| sonnet | 2 | 1 of 2 reviewed | 2 (1 before the first review) |"
    assert rows(entries) == [row]


@pytest.mark.parametrize(
    "first, later",
    [
        ("sonnet", "build:sonnet"),
        ("sonnet", "build:haiku"),
        ("sonnet", "build:zeta"),
        ("zeta", "build:opus"),
    ],
)
def test_other_later_builds_are_no_takeover(first, later):
    entries = tries(1, f"build:{first}", *SENT_BACK, later)
    assert rows(entries) == [f"| {first} | 1 | 0 of 1 reviewed | 0 |"]


@pytest.mark.parametrize(
    "steps, approved",
    [
        (("check", "build", *APPROVED), 1),
        ((*SENT_BACK, "build", *APPROVED), 0),
        # Each task counts once, also if a later build has a known model.
        ((*SENT_BACK, "build", "build", "build:sonnet"), 0),
    ],
)
def test_a_later_build_without_a_model_may_be_a_takeover(steps, approved):
    entries = tries(1, "build:sonnet", *steps)
    row = f"| sonnet | 1 | {approved} of 1 reviewed | 0, not known for 1 task |"
    assert rows(entries) == [row]


def test_known_and_not_known_takeovers_are_counted_apart():
    entries = [
        # A known takeover is certain, whatever the other builds were.
        *tries(1, "build:sonnet", "build:opus", "build", *APPROVED),
        *tries(2, "build:sonnet", *SENT_BACK, "build", "build:opus"),
        *tries(3, "build:sonnet", *SENT_BACK, "build"),
        *tries(4, "build:sonnet", *SENT_BACK, "build"),
        *tries(5, "build:opus", *APPROVED),
    ]
    assert rows(entries) == [
        "| sonnet | 4 | 1 of 4 reviewed "
        "| 2 (1 before the first review), not known for 2 tasks |",
        "| opus | 1 | 1 of 1 reviewed | 0 |",
    ]


@pytest.mark.parametrize(
    "count, line",
    [
        (1, "1 task. It is not in this table."),
        (2, "2 tasks. They are not in this table."),
    ],
)
def test_a_first_build_without_a_model_is_not_known(count, line):
    old = [e for n in range(count) for e in tries(n + 2, "build", "build:opus")]
    entries = tries(1, "build:sonnet") + old
    assert rows(entries) == ["| sonnet | 1 | none reviewed yet | 0 |"]
    assert f"Model of the first build not known: {line}" in section(entries)


def test_without_a_first_model_there_is_no_table():
    entries = tries(1, "build", *SENT_BACK, "build:opus")
    assert section(entries) == [
        "First tries of each model:",
        "",
        "Model of the first build not known: 1 task. It is not in this table.",
        LIGHTER,
    ]


@pytest.mark.parametrize("count, too_few", [(9, True), (10, False)])
def test_fewer_than_ten_tasks_are_too_few_to_compare(count, too_few):
    lines = section(many("sonnet", count) + tries(50, "build"))
    line = "sonnet: 9 tasks are too few to compare. It takes at least 10."
    assert (line in lines) == too_few
    assert sum("too few" in other for other in lines) == too_few


def test_the_lighter_model_is_mentioned_also_with_enough_tasks():
    lines = section(many("sonnet", 10) + many("opus", 10, first=11))
    assert lines[-2:] == [COUNTS_FOR_FIRST, LIGHTER]
    assert not any("too few" in line or "not known" in line for line in lines)


def test_without_a_saved_model_there_is_no_section():
    entries = tries(1, "build", *APPROVED)
    assert "First tries" not in text(entries)
    assert LIGHTER not in text(entries)


def test_the_section_comes_after_the_unchanged_report():
    with_model = tries(1, "build:sonnet", *APPROVED)
    without = [replace(entry, model=None) for entry in with_model]
    assert text(with_model).startswith(f"{text(without)}\n\nFirst tries")


def test_days_compares_only_recent_tasks(monkeypatch, capsys):
    old = log((-30 * 24 * 60, "build"), task=1, run="old")
    old = [replace(entry, model="opus") for entry in old]
    recent = tries(2, "build:sonnet", *APPROVED)
    out = report(monkeypatch, capsys, old + recent, "--days", "7")
    assert "| sonnet | 1 | 1 of 1 reviewed | 0 |" in out
    assert "opus" not in out
    unsaved = tries(2, "build", *APPROVED)
    out = report(monkeypatch, capsys, old + unsaved, "--days", "7")
    assert "First tries" not in out


def built(task, specialists, *after, begin=0, took=None):
    """A task whose first build has these specialists, as a text with spaces.

    after is what follows the build, a minute apart. took is the working time, if the
    task ends with a pull request.
    """
    entries = log(*enumerate(("build", *after), begin), task=task, run=f"r{task}")
    entries[0] = replace(entries[0], specialists=tuple(specialists.split()))
    if took is not None:
        entries += log((begin + took, "pull-request"), task=task, run=f"r{task}")
    return entries


def good(task, specialists, took, begin=0):
    """A finished task that was approved at the first review."""
    return built(task, specialists, "review", "publish", begin=begin, took=took)


def several(specialists, count, first):
    """Finished tasks with the same specialists."""
    return [e for n in range(count) for e in good(first + n, specialists, 10)]


BUILT_HEADING = "Tasks with and without a specialist:"
BUILT_COLUMNS = "Tasks | Approved at the first review | Usual working time |"
BOTH_LINES = (
    "A task with two specialists counts in both of their lines, "
    "so those can add up to more than the total."
)
EACH_TOO_FEW = (
    "Each specialist by itself has too few tasks to compare. It takes at least 10."
)
LIMITS = [
    "Usual working time: half of the finished tasks took that long or less.",
    "The planner picks a specialist for other kinds of tasks than the rest, "
    "so a difference doesn't show that the specialist caused it.",
    "In the factory's own projects, many of the first tasks with a specialist "
    "were made to try one out.",
]


def built_section(printed):
    """The lines about specialists of a printed report, from the heading on."""
    lines = printed.splitlines()
    return lines[lines.index(BUILT_HEADING) :]


def built_rows(printed):
    """The rows of both tables about specialists, without their header lines."""
    return [
        line
        for line in built_section(printed)
        if line.startswith("| ") and not line.endswith((BUILT_COLUMNS, "| --- |"))
    ]


def test_tasks_with_and_without_a_specialist_are_compared():
    entries = [
        *good(1, "data-cleaner", 10),
        *built(2, "data-cleaner", *SENT_BACK, took=20),
        # Its hour must not count, as it isn't finished.
        *built(3, "chart-maker", *["check"] * 60),
        *good(4, "", 30),
        *good(5, "", 40),
        *built(6, "", *SENT_BACK, took=90),
    ]
    assert built_section(text(entries)) == [
        BUILT_HEADING,
        "",
        f"| Built | {BUILT_COLUMNS}",
        "| --- | --- | --- | --- |",
        "| with a specialist | 3 | 1 of 2 reviewed | 15 min |",
        "| without a specialist | 3 | 2 of 3 reviewed | 40 min |",
        "",
        f"| Specialist | {BUILT_COLUMNS}",
        "| --- | --- | --- | --- |",
        "| data-cleaner | 2 | 1 of 2 reviewed | 15 min |",
        "| chart-maker | 1 | none reviewed yet | none finished yet |",
        "",
        "with a specialist: 3 tasks are too few to compare. It takes at least 10.",
        "without a specialist: 3 tasks are too few to compare. It takes at least 10.",
        EACH_TOO_FEW,
        *LIMITS,
    ]


def test_without_any_task_that_had_none_that_line_shows_zero():
    printed = text(good(1, "data-cleaner", 10))
    row = "| without a specialist | 0 | none reviewed yet | none finished yet |"
    assert built_rows(printed)[1] == row
    line = "without a specialist: 0 tasks are too few to compare. It takes at least 10."
    assert line in built_section(printed)


def test_a_task_with_two_specialists_counts_in_both_lines():
    # home-made is no specialist of the factory, but a project can have its own.
    entries = [
        *good(1, "sql-writer home-made", 10),
        *good(2, "sql-writer", 20),
        *good(3, "api-builder", 30),
    ]
    assert built_rows(text(entries)) == [
        "| with a specialist | 3 | 3 of 3 reviewed | 20 min |",
        "| without a specialist | 0 | none reviewed yet | none finished yet |",
        "| sql-writer | 2 | 2 of 2 reviewed | 15 min |",
        "| api-builder | 1 | 1 of 1 reviewed | 30 min |",
        "| home-made | 1 | 1 of 1 reviewed | 10 min |",
    ]
    assert BOTH_LINES in built_section(text(entries))
    assert BOTH_LINES not in built_section(text(entries[4:]))


def test_later_builds_do_not_change_where_a_task_counts():
    def again(task, first, later):
        entries = built(task, first, *SENT_BACK)
        return entries + built(task, later, "review", "publish", begin=5, took=8)

    entries = again(1, "sql-writer", "api-builder") + again(2, "", "api-builder")
    assert [row.split(" | ")[:2] for row in built_rows(text(entries))] == [
        ["| with a specialist", "1"],
        ["| without a specialist", "1"],
        ["| sql-writer", "1"],
    ]


@pytest.mark.parametrize(
    "count, line",
    [
        (1, "Left out: 1 task that was first built"),
        (2, "Left out: 2 tasks that were first built"),
    ],
)
def test_older_tasks_are_left_out_and_counted(count, line):
    # The second build of an older task is late enough, but the first one counts.
    older = [
        entry
        for n in range(count)
        for entry in built(n + 1, "", *SENT_BACK, begin=-9) + built(n + 1, "", begin=5)
    ]
    entries = [
        *older,
        *good(5, "sql-writer", 10),
        *good(6, "", 20, begin=1),
        *log((2, "plan"), (3, "needs-owner"), task=7),
    ]
    printed = text(entries)
    assert built_rows(printed)[:2] == [
        "| with a specialist | 1 | 1 of 1 reviewed | 10 min |",
        "| without a specialist | 1 | 1 of 1 reviewed | 20 min |",
    ]
    line += " before the log had an entry for specialists."
    assert line in built_section(printed)
    assert "Left out" not in text(entries[len(older) :])


@pytest.mark.parametrize(
    "with_one, without, expected",
    [
        (9, 10, ["with a specialist: 9 tasks are", EACH_TOO_FEW]),
        (10, 9, ["without a specialist: 9 tasks are"]),
        (10, 10, []),
    ],
)
def test_fewer_than_ten_tasks_in_a_line_are_too_few(with_one, without, expected):
    entries = several("sql-writer", with_one, 1) + several("", without, 50)
    lines = built_section(text(entries))
    few = [line for line in lines if "too few" in line]
    ending = " too few to compare. It takes at least 10."
    assert few == [e if e == EACH_TOO_FEW else e + ending for e in expected]
    # What the numbers can't show is said however many tasks there are.
    assert lines[-3:] == LIMITS


def test_only_specialists_with_too_few_tasks_are_named():
    entries = [
        *several("sql-writer", 10, 1),
        *several("chart-maker", 9, 20),
        *several("api-builder", 1, 40),
        *several("", 10, 50),
    ]
    assert [line for line in built_section(text(entries)) if "too few" in line] == [
        "Specialists with too few tasks to compare: chart-maker, api-builder. "
        "It takes at least 10."
    ]


def test_without_any_specialist_the_report_stays_as_it_was():
    entries = good(1, "sql-writer", 10) + good(2, "", 20)
    before = text([replace(entry, specialists=()) for entry in entries])
    assert "specialist" not in before
    assert text(entries).startswith(f"{before}\n\n{BUILT_HEADING}\n")


def test_days_uses_the_first_specialist_of_the_whole_log(monkeypatch, capsys):
    day = 24 * 60
    entries = [
        *good(1, "sql-writer", 10, begin=-30 * day),
        # First built after that, and before the first specialist within the days.
        *good(2, "", 20, begin=-day),
        *good(3, "api-builder", 30),
    ]
    out = report(monkeypatch, capsys, entries, "--days", "7", now=NOW + DAY)
    assert built_rows(out) == [
        "| with a specialist | 1 | 1 of 1 reviewed | 30 min |",
        "| without a specialist | 1 | 1 of 1 reviewed | 20 min |",
        "| api-builder | 1 | 1 of 1 reviewed | 30 min |",
    ]
    assert "Left out" not in out
    assert recent_text(entries, 7, NOW + DAY) + "\n" == out


def test_without_a_shown_task_that_had_one_there_is_no_comparison(monkeypatch, capsys):
    old = good(1, "sql-writer", 10, begin=-30 * 24 * 60)
    out = report(monkeypatch, capsys, old + good(2, "", 20), "--days", "7")
    assert "| #2 |" in out
    assert "specialist" not in out
