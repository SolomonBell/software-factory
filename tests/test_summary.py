import io
import json
from datetime import UTC, datetime, timedelta

import pytest
from test_runlog import listed
from test_task import issue

from software_factory import cli, queue, runlog
from software_factory.cli import main
from software_factory.runlog import Entry
from software_factory.summary import text

NOW = datetime(2027, 1, 5, 7, 0, tzinfo=UTC)
NOTHING = "Nothing was worked on in the last 24 hours."
MINUTE = timedelta(minutes=1)
DAY = timedelta(hours=24)


def log(number, event="build", age=timedelta(hours=3), run="a", project=None):
    return Entry(NOW - age, run, event, number, project)


def starts(number, count=queue.MAX_ATTEMPTS, age=timedelta(hours=3), project=None):
    """Attempts by different runs: run1, run2 and so on."""
    runs = [f"run{n}" for n in range(1, count + 1)]
    return [log(number, "start", age, run, project) for run in runs]


def pull(number, age=timedelta(hours=2), from_repo=1, **changes):
    """A pull request for a task. Its own number is 100 higher."""
    repo = from_repo and {"id": from_repo}
    return {
        "number": number + 100,
        "title": f"Pull for {number}",
        "html_url": link(number),
        "created_at": f"{NOW - age:%Y-%m-%dT%H:%M:%SZ}",
        "head": {"ref": f"claude/factory-{number}", "repo": repo},
        "base": {"repo": {"id": 1}},
    } | changes


def link(number):
    return f"https://github.com/o/r/pull/{number + 100}"


def asking(number, **changes):
    labels = [{"name": "ready"}, {"name": "needs-owner"}]
    return issue(number=number, labels=labels, **changes)


ITEMS = [
    issue(number=12, title="Add a clock"),
    asking(4, title="Pick a color"),
    issue(number=9, title="Fix the bell"),
    issue(number=20, title="Not started"),
    pull(12),
    pull(2, age=timedelta(days=3)),
]
ENTRIES = [
    log(12, "start"),
    log(12, "pull-request"),
    log(4, "needs-owner"),
    log(9, "start"),
    log(9, "build"),
    Entry(NOW, "a", "stop"),
]
SUMMARY = f"""\
Ready for your yes:
- #12: Add a clock {link(12)}

Waiting for an answer:
- #4: Pick a color

Unfinished:
- #9: Fix the bell

Open for more than 24 hours:
- #2: Pull for 2 {link(2)}"""


def test_each_task_is_listed_once_in_its_group():
    assert text(ITEMS, ENTRIES, NOW) == SUMMARY


def test_the_command_reads_stdin_and_the_run_log(monkeypatch, capsys, tmp_path):
    roots = []
    monkeypatch.setattr("sys.stdin", io.StringIO(json.dumps(ITEMS)))
    monkeypatch.setattr(runlog, "read", lambda root: roots.append(root) or ENTRIES)
    monkeypatch.setattr(cli, "_now", lambda: NOW)
    assert main(["summary", str(tmp_path)]) == 0
    assert capsys.readouterr().out == SUMMARY + "\n"
    assert roots == [tmp_path]


def test_the_command_uses_the_current_time():
    before = datetime.now(UTC)
    assert before <= cli._now() <= datetime.now(UTC)


def test_only_the_last_24_hours_count():
    items = [issue(number=3, title="Just in"), issue(number=5, title="Too old")]
    entries = [log(5, age=DAY + MINUTE), log(3, age=DAY)]
    assert text(items, entries, NOW) == "Unfinished:\n- #3: Just in"


def test_tasks_are_sorted_by_number():
    items = [issue(number=n, title="T") for n in (10, 9, 30)]
    entries = [log(30), log(9), log(10)]
    assert text(items, entries, NOW) == "Unfinished:\n- #9: T\n- #10: T\n- #30: T"


def test_a_pull_request_that_the_log_missed_is_ready():
    found = text([issue(title="T"), pull(7)], [log(7, "publish")], NOW)
    assert found == f"Ready for your yes:\n- #7: T {link(7)}"


def test_a_question_goes_before_a_pull_request():
    found = text([asking(7, title="T"), pull(7)], [log(7, "pull-request")], NOW)
    assert found == "Waiting for an answer:\n- #7: T"


@pytest.mark.parametrize("last", ["needs-owner", "pull-request"])
def test_a_task_that_is_back_in_the_queue_is_unfinished(last):
    assert text([issue(title="T")], [log(7, last)], NOW) == "Unfinished:\n- #7: T"


@pytest.mark.parametrize("from_repo", [2, None])
def test_a_strangers_pull_request_is_ignored(from_repo):
    items = [issue(title="T"), pull(7, age=2 * DAY, from_repo=from_repo)]
    assert text(items, [log(7)], NOW) == "Unfinished:\n- #7: T"


@pytest.mark.parametrize("entries", [[], [log(7, age=2 * DAY)], [log(None, "stop")]])
def test_a_night_without_work_takes_one_line(entries):
    assert text([issue(), pull(7)], entries, NOW) == NOTHING


def test_old_pull_requests_are_listed_even_if_nothing_was_worked_on():
    items = [pull(8, age=DAY + MINUTE), pull(6, age=DAY)]
    old = f"Open for more than 24 hours:\n- #8: Pull for 8 {link(8)}"
    assert text(items, [], NOW) == f"{NOTHING}\n\n{old}"


@pytest.mark.parametrize("branch", ["fix", "claude/factory-log", "my/claude/factory-8"])
def test_other_old_pull_requests_are_left_out(branch):
    other = pull(8, age=2 * DAY)
    other["head"]["ref"] = branch
    assert text([other], [], NOW) == NOTHING


def test_an_old_pull_request_that_is_ready_is_not_repeated():
    found = text([issue(title="T"), pull(7, age=2 * DAY)], [log(7)], NOW)
    assert found == f"Ready for your yes:\n- #7: T {link(7)}"


def test_an_old_pull_request_with_a_question_keeps_its_link():
    found = text([asking(7, title="T"), pull(7, age=2 * DAY)], [log(7)], NOW)
    assert found == (
        "Waiting for an answer:\n- #7: T\n\n"
        f"Open for more than 24 hours:\n- #7: Pull for 7 {link(7)}"
    )


def test_tasks_that_github_no_longer_lists_are_still_mentioned():
    # GitHub's issue list has pull requests in it too, in a shorter form.
    items = [issue(number=5, pull_request={})]
    found = text(items, [log(5), log(3)], NOW)
    assert found == "Closed or no longer labeled ready: #3, #5"


def test_an_open_pull_request_without_its_issue_uses_its_own_title():
    found = text([pull(7)], [log(7)], NOW)
    assert found == f"Ready for your yes:\n- #7: Pull for 7 {link(7)}"


def test_a_title_the_output_cannot_show_is_escaped(monkeypatch):
    out = io.TextIOWrapper(io.BytesIO(), encoding="ascii")
    items = [issue(title="Caf\u00e9")]
    monkeypatch.setattr("sys.stdin", io.StringIO(json.dumps(items)))
    monkeypatch.setattr("sys.stdout", out)
    monkeypatch.setattr(runlog, "read", lambda _: [log(7)])
    monkeypatch.setattr(cli, "_now", lambda: NOW)
    assert main(["summary"]) == 0
    out.seek(0)
    assert out.read() == "Unfinished:\n- #7: Caf\\xe9\n"


def test_a_pull_request_that_undoes_a_change_comes_first():
    head = {"ref": "claude/factory-undo-30", "repo": {"id": 1}}
    undo = pull(1, title='Undo "Add a clock"', head=head)
    stranger = pull(2, head=head | {"repo": {"id": 2}})
    found = text([issue(title="T"), undo, stranger], [log(7)], NOW)
    assert found == (
        "Main is broken, and new tasks wait for your answer to this:\n"
        f'- #101: Undo "Add a clock" {link(1)}\n\n'
        "Unfinished:\n- #7: T"
    )


GIVEN_UP = """\
Given up after 5 attempts that were cut off. No scheduled run tries these again.
Type /run-task with the number in Claude Code, or split the task into smaller ones \
and close it:
- #7: T"""
UNFINISHED = "Unfinished:\n- #7: T"
HOUR = timedelta(hours=1)


def test_a_task_that_was_given_up_is_listed_days_later():
    found = text([issue(title="T")], starts(7, age=5 * DAY), NOW)
    assert found == f"{NOTHING}\n\n{GIVEN_UP}"


def test_a_task_that_was_given_up_last_night_is_listed_once():
    entries = [*starts(7), log(7, "build", run="run5")]
    assert text([issue(title="T")], entries, NOW) == GIVEN_UP


def test_the_other_groups_go_around_the_tasks_that_were_given_up():
    items = [issue(title="T"), asking(4, title="Q"), issue(number=9, title="U")]
    entries = [*starts(7), log(4, "needs-owner"), log(9, "start")]
    assert text(items, entries, NOW) == (
        f"Waiting for an answer:\n- #4: Q\n\n{GIVEN_UP}\n\nUnfinished:\n- #9: U"
    )


def test_tasks_that_were_given_up_are_sorted_by_number():
    items = [issue(number=n, title="T") for n in (10, 7)]
    entries = [*starts(10), *starts(7)]
    assert text(items, entries, NOW) == f"{GIVEN_UP}\n- #10: T"


def test_four_attempts_are_not_given_up():
    items = [issue(title="T")]
    assert text(items, starts(7, count=4), NOW) == UNFINISHED
    assert text(items, starts(7, count=4, age=5 * DAY), NOW) == NOTHING


def test_a_task_with_an_open_pull_request_is_not_given_up():
    items = [issue(title="T"), pull(7)]
    assert text(items, starts(7), NOW) == f"Ready for your yes:\n- #7: T {link(7)}"
    assert text(items, starts(7, age=5 * DAY), NOW) == NOTHING


def test_a_strangers_pull_request_does_not_hide_a_task_that_was_given_up():
    items = [issue(title="T"), pull(7, from_repo=2)]
    assert text(items, starts(7), NOW) == GIVEN_UP


def test_a_task_that_waits_for_the_owner_is_not_given_up():
    items = [asking(7, title="T")]
    assert text(items, starts(7), NOW) == "Waiting for an answer:\n- #7: T"
    assert text(items, starts(7, age=5 * DAY), NOW) == NOTHING


def test_a_task_without_the_ready_label_is_not_given_up():
    items = [issue(title="T", labels=[])]
    assert text(items, starts(7, age=5 * DAY), NOW) == NOTHING


def test_attempts_before_a_result_do_not_count():
    entries = [*starts(7), log(7, "needs-owner"), log(7, "start", run="run6")]
    assert text([issue(title="T")], entries, NOW) == UNFINISHED


@pytest.mark.parametrize(
    ("last", "expected"),
    [
        (log(7, "build", HOUR, "run5"), UNFINISHED),
        (log(7, "build", queue.SILENCE - MINUTE, "run5"), UNFINISHED),
        (log(7, "build", queue.SILENCE, "run5"), GIVEN_UP),
        (log(None, "stop", HOUR, "run5"), GIVEN_UP),
        # The run's newest step can be about another task that it works on.
        (log(8, "build", HOUR, "run5"), UNFINISHED),
        # Another run is working, so the last attempt at this task is over.
        (log(8, "build", HOUR, "run6"), GIVEN_UP),
        (log(8, "build", HOUR, "run5", "me/game"), UNFINISHED),
    ],
)
def test_the_fifth_attempt_counts_once_its_run_is_over(last, expected):
    found = text([issue(title="T")], [*starts(7), last], NOW)
    assert found.removesuffix("\n\nClosed or no longer labeled ready: #8") == expected


def test_attempts_in_another_project_do_not_count():
    items, entries = [issue(title="T")], starts(7, project="me/game")
    assert text(items, entries, NOW) == NOTHING
    assert text(items, entries, NOW, "me/game") == GIVEN_UP


def test_the_command_sees_that_a_run_in_another_project_is_over(
    monkeypatch, capsys, tmp_path
):
    listed(tmp_path)
    # The end of a run is recorded without a project.
    entries = [*starts(7, age=HOUR, project="me/game"), log(None, "stop", MINUTE)]
    monkeypatch.setattr("sys.stdin", io.StringIO(json.dumps([issue(title="T")])))
    monkeypatch.setattr(runlog, "read", lambda _: entries)
    monkeypatch.setattr(cli, "_now", lambda: NOW)
    assert main(["summary", str(tmp_path), "--project", "me/game"]) == 0
    assert capsys.readouterr().out == GIVEN_UP + "\n"
