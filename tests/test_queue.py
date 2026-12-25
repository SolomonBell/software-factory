from datetime import UTC, date, datetime, timedelta

import pytest
from test_schedule import at, parse
from test_task import issue

from software_factory.queue import Pick, Stop, check_owner, pick
from software_factory.runlog import Entry

NOW = at("2027-01-05 02:00")  # A Tuesday night, far from the weekly reset.


def ago(hours, run, event, task=None):
    return Entry(NOW - timedelta(hours=hours), run, event, task)


def pause(body="", **changes):
    labels = [{"name": "pause"}]
    return issue(number=1, labels=labels, body=body, **changes)


def choose(items, entries=(), run="new", now=NOW, schedule=None, ignore=None):
    ignore = schedule is None if ignore is None else ignore
    return pick(items, list(entries), run, now, schedule, ignore)


def pull(branch, from_repo=1):
    repo = from_repo and {"id": from_repo}
    return {"head": {"ref": branch, "repo": repo}, "base": {"repo": {"id": 1}}}


def test_the_oldest_ready_issue_goes_first():
    unready = issue(number=2, labels=[])
    assert choose([issue(number=9), issue(number=4), unready]) == Pick(4, None)


def test_unfinished_work_goes_before_older_issues():
    entries = [ago(5, "old", "start", 9), ago(4, "old", "build", 9)]
    assert choose([issue(number=4), issue(number=9)], entries) == Pick(9, "build")


def test_a_task_whose_pull_request_is_waiting_is_left_alone():
    entries = [ago(5, "old", "start", 7), ago(4, "old", "pull-request", 7)]
    with pytest.raises(Stop, match="no task is ready"):
        choose([issue()], entries)


def test_an_open_pull_request_counts_even_if_the_log_misses_it():
    with pytest.raises(Stop, match="no task is ready"):
        choose([issue(), pull("claude/factory-7")])
    assert choose([issue(), pull("claude/factory-70")]).task == 7


@pytest.mark.parametrize("from_repo", [2, None])
def test_a_strangers_pull_request_cannot_block_a_task(from_repo):
    assert choose([issue(), pull("claude/factory-7", from_repo)]).task == 7


def test_nothing_starts_while_an_undo_waits_for_the_owner():
    entries = [ago(5, "old", "start", 7), ago(4, "old", "plan", 7)]
    with pytest.raises(Stop, match="main is broken until the undo of 30 is merged"):
        choose([issue(), pull("claude/factory-undo-30")], entries)
    stranger = pull("claude/factory-undo-30", from_repo=2)
    assert choose([issue(), stranger], entries).task == 7


def test_a_task_can_start_again_once_the_owner_has_answered():
    entries = [ago(5, "old", "review", 7), ago(4, "old", "needs-owner", 7)]
    assert choose([issue()], entries) == Pick(7, None)
    waiting = issue(labels=[{"name": "ready"}, {"name": "needs-owner"}])
    with pytest.raises(Stop, match="no task is ready"):
        choose([waiting], entries)


def test_only_one_run_works_at_a_time():
    entries = [ago(1.9, "old", "build", 7)]
    with pytest.raises(Stop, match="run old is still working"):
        choose([issue()], entries)
    assert choose([issue()], entries, run="old").task == 7


def test_a_run_is_over_once_it_stops_or_goes_silent():
    assert choose([issue()], [ago(0.1, "old", "stop")]).task == 7
    assert choose([issue()], [ago(2, "old", "build", 7)]).task == 7


def test_a_task_that_keeps_getting_cut_off_is_skipped():
    entries = [ago(20 - n, f"run{n}", "start", 7) for n in range(5)]
    assert choose([issue(), issue(number=8)], entries).task == 8
    with pytest.raises(Stop, match="cut off 5 times: 7"):
        choose([issue()], entries)
    assert choose([issue()], entries[1:]).task == 7


def test_nothing_starts_outside_working_hours():
    with pytest.raises(Stop, match="outside working hours"):
        choose([issue()], now=at("2027-01-05 12:00"), schedule=parse())


def test_the_nightly_limit_allows_unfinished_work_only():
    entries = [
        ago(30, "old", "start", 3),  # The night before, so it doesn't count.
        ago(2.6, "old", "start", 5),
        ago(2.5, "old", "pull-request", 5),
        ago(2.4, "old", "start", 7),
    ]
    issues = [issue(number=5), issue(number=6), issue(number=7)]
    assert choose(issues, entries, schedule=parse()).task == 7
    done = [*entries, ago(2.3, "old", "pull-request", 7)]
    with pytest.raises(Stop, match="limit of 2"):
        choose(issues, done, schedule=parse())
    assert choose(issues, done).task == 6
    assert choose(issues, done, schedule=parse(tasks_per_night=3)).task == 6


@pytest.mark.parametrize(
    "body",
    [
        "",
        None,
        "### Start again on\n\n2027-01-06",
        "### Start again on\r\n\r\n2027-01-06\r\n",
        "### Start again on\n\nafter exams",
        "### Start again on\n\n2027-02-31",
        "### Start again on\n\n_No response_",
    ],
)
def test_the_owner_can_pause(body):
    with pytest.raises(Stop, match="paused by issue 1"):
        choose([issue(), pause(body)])


def test_a_pause_ends_on_its_date_in_the_schedules_time_zone():
    paused = [issue(), pause("### Start again on\n\n2027-01-05")]
    assert choose(paused, schedule=parse()).task == 7
    with pytest.raises(Stop, match="until 2027-01-05"):
        choose(paused, now=at("2027-01-04 23:30"), schedule=parse())


def test_the_owner_can_ignore_the_schedule_but_not_a_pause():
    noon = {"now": at("2027-01-05 12:00"), "schedule": parse(), "ignore": True}
    assert choose([issue()], **noon).task == 7
    # In New York it is still the day before.
    late = noon | {"now": at("2027-01-04 23:30").astimezone(UTC)}
    with pytest.raises(Stop, match="paused"):
        choose([issue(), pause("### Start again on\n\n2027-01-05")], **late)


def test_without_a_schedule_a_pause_lasts_until_the_date_has_begun_everywhere():
    paused = [issue(), pause("### Start again on\n\n2027-01-05")]
    began = datetime(2027, 1, 5, 12, tzinfo=UTC)
    assert choose(paused, now=began).task == 7
    with pytest.raises(Stop, match="paused"):
        choose(paused, now=began - timedelta(minutes=1))


def test_no_schedule_means_no_start():
    with pytest.raises(Stop, match="no schedule"):
        choose([issue()], ignore=False)


def test_nobody_else_can_pause():
    assert choose([issue(), pause(author_association="NONE")]).task == 7


def test_a_replaced_run_must_stop():
    entries = [ago(5, "old", "start", 7), ago(1, "new", "start", 7)]
    check_owner(entries, "new", 7)
    for run, number in [("old", 7), ("new", 8)]:
        with pytest.raises(Stop):
            check_owner(entries, run, number)
    with pytest.raises(Stop):
        check_owner([], "new", 7)


def test_around_the_clock_has_no_hours_or_limit_but_can_be_paused():
    noon = at("2027-01-05 12:00")
    hours = parse(tasks_per_night=0, nonstop_until=date(2027, 1, 5))
    assert choose([issue()], now=noon, schedule=hours).task == 7
    with pytest.raises(Stop, match="paused"):
        choose([issue(), pause()], now=noon, schedule=hours)
    with pytest.raises(Stop, match="outside working hours"):
        choose([issue()], now=noon + timedelta(days=1), schedule=hours)


TWO = {"tasks_at_once": 2}
WORKING = [ago(2, "new", "start", 4), ago(1, "new", "plan", 4)]


def second(items, entries=WORKING, beside=4, **settings):
    hours = parse(**(TWO | settings))
    return pick(items, list(entries), "new", NOW, hours, beside=beside)


def test_a_run_can_start_a_second_task_beside_its_first():
    issues = [issue(number=4), issue(number=9), issue(number=7)]
    assert second(issues) == Pick(7, None)
    # Without beside, a run gets its own unfinished task back.
    assert choose(issues, WORKING) == Pick(4, "plan")


def test_two_at_once_must_be_switched_on():
    for settings in ({}, {"tasks_at_once": 1}):
        with pytest.raises(Stop, match="one task at a time"):
            pick([issue()], WORKING, "new", NOW, parse(**settings), beside=4)
    with pytest.raises(Stop, match="one task at a time"):
        pick([issue()], WORKING, "new", NOW, None, True, 4)


def test_a_third_task_has_to_wait():
    entries = [*WORKING, ago(0.5, "new", "start", 7)]
    issues = [issue(number=4), issue(number=7), issue(number=9)]
    with pytest.raises(Stop, match="already working on two"):
        second(issues, entries)
    done = [*entries, ago(0.2, "new", "pull-request", 7)]
    assert second(issues, done, tasks_per_night=5).task == 9


def test_a_second_task_needs_an_unfinished_first_one_of_the_same_run():
    finished = [*WORKING, ago(0.5, "new", "pull-request", 4)]
    with pytest.raises(Stop, match="has finished task 4"):
        second([issue()], finished)
    with pytest.raises(Stop, match="not working on task 5"):
        second([issue()], beside=5)
    with pytest.raises(Stop, match="run other is still working"):
        second([issue()], [*WORKING, ago(0.5, "other", "start", 9)])


def test_an_app_is_built_alone():
    idea = {"labels": [{"name": "ready"}, {"name": "idea"}]}
    with pytest.raises(Stop, match="no task is ready"):
        second([issue(number=4), issue(number=7, **idea)])
    with pytest.raises(Stop, match="built alone"):
        second([issue(number=4, **idea), issue(number=7)])


def test_a_second_task_follows_the_pause_and_the_nightly_limit():
    with pytest.raises(Stop, match="paused"):
        second([issue(), pause()])
    with pytest.raises(Stop, match="tonight's limit of 1"):
        entries = [Entry(NOW + timedelta(minutes=1), "new", "start", 4)]
        second([issue()], entries, tasks_per_night=1, start="02:00")


def test_a_run_can_record_steps_of_both_tasks():
    entries = [*WORKING, ago(0.5, "new", "start", 7)]
    check_owner(entries, "new", 4)
    check_owner(entries, "new", 7)
    taken_over = [*entries, ago(0.1, "other", "start", 7)]
    for number in (4, 7):
        with pytest.raises(Stop):
            check_owner(taken_over, "new", number)
