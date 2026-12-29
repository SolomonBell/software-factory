import io
import json
import re
import tomllib
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from test_runlog import listed
from test_task import issue

from software_factory import commands, projects, queue, runlog
from software_factory.cli import main
from software_factory.projects import Project
from software_factory.runlog import Entry
from software_factory.settings import SettingsError
from software_factory.summary import text, text_of_all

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
    monkeypatch.setattr(commands, "_now", lambda: NOW)
    assert main(["summary", str(tmp_path)]) == 0
    assert capsys.readouterr().out == SUMMARY + "\n"
    assert roots == [tmp_path]


def test_the_command_uses_the_current_time():
    before = datetime.now(UTC)
    assert before <= commands._now() <= datetime.now(UTC)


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
    monkeypatch.setattr(commands, "_now", lambda: NOW)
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
    monkeypatch.setattr(commands, "_now", lambda: NOW)
    assert main(["summary", str(tmp_path), "--project", "me/game"]) == 0
    assert capsys.readouterr().out == GIVEN_UP + "\n"


ROOT = Path(__file__).parents[1]
HOME = Project("me/factory", 1, home=True)
GAME = Project("me/game", 1)
SITE = Project("me/site", 2)
OLD_APP = Project("me/old-app", 1, paused=True)
NOT_READ = "Not read, so something may wait there:"
ALL_PAUSED = "Every project is paused, and nothing waits for you."


def undo(number=1):
    head = {"ref": f"claude/factory-undo-{number}", "repo": {"id": 1}}
    return pull(number, title=f"Undo {number}", head=head)


def summed(monkeypatch, capsys, root, given, entries=(), *options):
    """Run `summary --projects` and return the exit code and what it printed."""
    monkeypatch.setattr("sys.stdin", io.StringIO(json.dumps(given)))
    monkeypatch.setattr(runlog, "read", lambda _: list(entries))
    monkeypatch.setattr(commands, "_now", lambda: NOW)
    code = main(["summary", str(root), "--projects", *options])
    out, err = capsys.readouterr()
    return code, out, err


def test_the_command_sums_up_every_project(monkeypatch, capsys, tmp_path):
    listed(tmp_path)
    pause = issue(number=30, title="Pause", labels=[{"name": "pause"}])
    given = {
        "me/factory": [pause, issue(number=3, title="Mine")],
        "Me/Game": [issue(number=3, title="Theirs"), pull(3)],
    }
    entries = [log(3), log(3, project="me/game")]
    code, out, err = summed(monkeypatch, capsys, tmp_path, given, entries)
    assert (code, err) == (0, "")
    assert out == (
        f"Ready for your yes:\n- me/game #3: Theirs {link(3)}\n\n"
        "Unfinished:\n- me/factory #3: Mine\n"
    )


@pytest.mark.parametrize(
    ("given", "error"),
    [
        ([], "must be an object with a list for each project"),
        (None, "must be an object with a list for each project"),
        ({"me/other": []}, "not in projects.toml: me/other"),
        ({"me/game": [], "Me/Game": []}, "a project is given twice"),
        ({"me/game": {}}, "the input for me/game must be a list"),
        ({"me/game": None}, "the input for me/game must be a list"),
    ],
)
def test_wrong_input_for_every_project_is_refused(
    monkeypatch, capsys, tmp_path, given, error
):
    listed(tmp_path)
    code, out, err = summed(monkeypatch, capsys, tmp_path, given)
    assert (code, out) == (1, "")
    assert error in err


def test_summing_up_every_project_needs_the_list(monkeypatch, capsys, tmp_path):
    code, out, err = summed(monkeypatch, capsys, tmp_path, {})
    assert (code, out) == (1, "")
    assert "no projects.toml in" in err


def test_one_project_and_every_project_cannot_be_asked_together(
    monkeypatch, capsys, tmp_path
):
    listed(tmp_path)
    options = ("--project", "me/game")
    code, out, err = summed(monkeypatch, capsys, tmp_path, {}, (), *options)
    assert (code, out) == (1, "")
    assert "--projects" in err and "--project\n" in err


def test_one_message_has_the_owners_part_first_and_names_each_project():
    lists = {
        "me/factory": [
            issue(number=2, title="Cut off"),
            issue(number=5, title="Half done"),
            asking(4, title="Which font?"),
            issue(number=12, title="Add a clock"),
            pull(12),
            pull(20, age=2 * DAY),
            undo(2),
            undo(1),
        ],
        "me/game": [
            issue(number=1, title="Stuck"),
            issue(number=8, title="Half built"),
            asking(6, title="Which color?"),
            issue(number=9, title="Add a map"),
            pull(9),
            pull(11, age=2 * DAY),
            undo(3),
        ],
    }
    entries = [
        *starts(2),
        log(5),
        log(12),
        log(3),
        *starts(1, project="me/game"),
        log(8, project="me/game"),
        log(9, project="me/game"),
        log(7, project="me/game"),
    ]
    assert (
        text_of_all(lists, [HOME, GAME], entries, NOW)
        == f"""\
Main is broken, and new tasks wait for your answer to this:
- me/factory #101: Undo 1 {link(1)}
- me/factory #102: Undo 2 {link(2)}
- me/game #103: Undo 3 {link(3)}

Ready for your yes:
- me/factory #12: Add a clock {link(12)}
- me/game #9: Add a map {link(9)}

Waiting for an answer:
- me/factory #4: Which font?
- me/game #6: Which color?

Open for more than 24 hours:
- me/factory #20: Pull for 20 {link(20)}
- me/game #11: Pull for 11 {link(11)}

Closed or no longer labeled ready:
- me/factory: 1 task (#3)
- me/game: 1 task (#7)

Unfinished:
- me/factory #5: Half done
- me/game #8: Half built

Given up after 5 attempts that were cut off. No scheduled run tries these again.
Type /run-task with the project and the number in Claude Code, or split the task \
into smaller ones and close it:
- me/factory #2: Cut off
- me/game #1: Stuck"""
    )


def test_the_same_number_in_two_projects_is_two_tasks():
    lists = {
        "me/factory": [issue(title="Mine"), pull(7)],
        "me/game": [issue(title="Theirs")],
    }
    entries = [log(7), log(7, project="Me/Game")]
    assert text_of_all(lists, [HOME, GAME], entries, NOW) == (
        f"Ready for your yes:\n- me/factory #7: Mine {link(7)}\n\n"
        "Unfinished:\n- me/game #7: Theirs"
    )


def test_attempts_at_a_task_do_not_give_up_the_same_number_elsewhere():
    lists = {"me/factory": [issue(title="Mine")], "me/game": [issue(title="Theirs")]}
    entries = [*starts(7, project="me/game"), log(7, run="other")]
    found = text_of_all(lists, [HOME, GAME], entries, NOW)
    assert found.startswith("Unfinished:\n- me/factory #7: Mine\n\nGiven up")
    assert found.endswith(":\n- me/game #7: Theirs")


def test_a_task_closed_in_one_project_can_be_open_in_another():
    lists = {"me/factory": [], "me/game": [issue(title="Theirs")]}
    entries = [log(7), log(7, project="me/game")]
    assert text_of_all(lists, [HOME, GAME], entries, NOW) == (
        "Closed or no longer labeled ready:\n- me/factory: 1 task (#7)\n\n"
        "Unfinished:\n- me/game #7: Theirs"
    )


FINISHED = "Closed or no longer labeled ready:"


def finished(count, project=None):
    """Tasks 1 to count that GitHub no longer lists, logged newest first."""
    return [log(number, project=project) for number in range(count, 0, -1)]


@pytest.mark.parametrize(
    ("count", "line"),
    [
        (1, "1 task (#1)"),
        (10, "10 tasks (#1, #2, #3, #4, #5, #6, #7, #8, #9, #10)"),
        (11, "11 tasks (#2, #3, #4, #5, #6, #7, #8, #9, #10, #11 and 1 more)"),
    ],
)
def test_finished_tasks_take_one_line_for_a_project(count, line):
    found = text_of_all({"me/factory": []}, [HOME], finished(count), NOW)
    assert found == f"{FINISHED}\n- me/factory: {line}"


def test_each_project_has_its_own_line_of_finished_tasks():
    lists = {"me/factory": [], "me/game": []}
    entries = [*finished(11), *finished(3, project="me/game")]
    assert text_of_all(lists, [HOME, GAME], entries, NOW) == (
        f"{FINISHED}\n"
        "- me/factory: 11 tasks (#2, #3, #4, #5, #6, #7, #8, #9, #10, #11 and 1 more)\n"
        "- me/game: 3 tasks (#1, #2, #3)"
    )


def test_everything_that_needs_the_owner_keeps_its_own_line():
    undos, ready, asked = range(20, 31), range(31, 42), range(42, 53)
    old, stuck = range(53, 64), range(64, 75)
    items = [
        *(undo(n) for n in undos),
        *(issue(number=n, title=f"Ready {n}") for n in ready),
        *(pull(n) for n in ready),
        *(asking(n, title=f"Ask {n}") for n in asked),
        *(pull(n, age=2 * DAY) for n in old),
        *(issue(number=n, title=f"Stuck {n}") for n in stuck),
    ]
    entries = [*finished(11), *(log(n) for n in (*ready, *asked))]
    for number in stuck:
        entries += starts(number)
    lines = text_of_all({"me/factory": items}, [HOME], entries, NOW).split("\n")
    expected = [
        *(f"- me/factory #{n + 100}: Undo {n} {link(n)}" for n in undos),
        *(f"- me/factory #{n}: Ready {n} {link(n)}" for n in ready),
        *(f"- me/factory #{n}: Ask {n}" for n in asked),
        *(f"- me/factory #{n}: Pull for {n} {link(n)}" for n in old),
        "- me/factory: 11 tasks (#2, #3, #4, #5, #6, #7, #8, #9, #10, #11 and 1 more)",
        *(f"- me/factory #{n}: Stuck {n}" for n in stuck),
    ]
    assert [line for line in lines if line.startswith("- ")] == expected


def test_one_project_alone_names_every_finished_task():
    assert text([], finished(11), NOW) == (
        "Closed or no longer labeled ready: "
        "#1, #2, #3, #4, #5, #6, #7, #8, #9, #10, #11"
    )


def test_a_project_without_news_takes_one_line():
    lists = {"me/factory": [issue(title="T")], "me/game": [issue()]}
    found = text_of_all(lists, [HOME, GAME], [log(7)], NOW)
    assert found == "Unfinished:\n- me/factory #7: T\n\nNo news:\n- me/game"
    lists = {"me/factory": [], "me/game": []}
    found = text_of_all(lists, [HOME, GAME], [], NOW)
    assert found == "No news:\n- me/factory\n- me/game"


@pytest.mark.parametrize("missing", [HOME, GAME, OLD_APP])
def test_a_project_that_is_missing_in_the_input_is_not_read(missing):
    every = [HOME, GAME, OLD_APP]
    lists = {p.name: [] for p in every if p != missing}
    found = text_of_all(lists, every, [], NOW)
    assert found.endswith(f"{NOT_READ}\n- {missing.name}")
    assert found.count(missing.name) == 1


@pytest.mark.parametrize(
    ("items", "entries"),
    [
        ([issue()], []),
        ([issue()], [log(7, project="me/old-app")]),
        ([issue()], starts(7, age=5 * DAY, project="me/old-app")),
    ],
)
def test_a_paused_project_is_left_out_unless_something_waits(items, entries):
    lists = {"me/factory": [], "me/old-app": items}
    found = text_of_all(lists, [HOME, OLD_APP], entries, NOW)
    assert found == "No news:\n- me/factory"


@pytest.mark.parametrize(
    ("item", "heading"),
    [
        (undo(), "Main is broken"),
        (pull(7), "Ready for your yes"),
        (asking(7), "Waiting for an answer"),
        (pull(8, age=2 * DAY), "Open for more than 24 hours"),
    ],
)
def test_a_paused_project_is_shown_when_something_waits(item, heading):
    entries = [log(7, age=5 * DAY if "labels" in item else HOUR, project="me/old-app")]
    lists = {"me/old-app": [item, issue(number=9, title="Half done")]}
    entries.append(log(9, project="me/old-app"))
    found = text_of_all(lists, [OLD_APP], entries, NOW)
    assert found.startswith(heading)
    assert "Unfinished:\n- me/old-app #9: Half done" in found


def test_paused_projects_with_nothing_waiting_take_one_line():
    assert text_of_all({"me/old-app": []}, [OLD_APP], [], NOW) == ALL_PAUSED


def test_old_questions_are_listed_for_every_project_but_not_for_one():
    items = [asking(7, title="Q")]
    entries = [log(7, "needs-owner", 5 * DAY)]
    assert text_of_all({"me/factory": items}, [HOME], entries, NOW) == (
        "Waiting for an answer:\n- me/factory #7: Q"
    )
    assert text(items, entries, NOW) == NOTHING


def test_a_question_from_last_night_is_listed_once_for_every_project():
    lists = {"me/factory": [asking(7, title="Q")]}
    found = text_of_all(lists, [HOME], [log(7, "needs-owner")], NOW)
    assert found == "Waiting for an answer:\n- me/factory #7: Q"


def test_a_list_without_a_home_works():
    found = text_of_all({"me/game": []}, [GAME, SITE], [], NOW)
    assert found == f"No news:\n- me/game\n\n{NOT_READ}\n- me/site"


def test_an_unknown_project_is_refused():
    with pytest.raises(SettingsError, match="not in projects.toml: me/other"):
        text_of_all({"Me/Other": []}, [HOME], [], NOW)


def test_the_docs_show_the_summary_of_every_project():
    page = (ROOT / "docs" / "projects.md").read_text(encoding="utf-8")
    listing = re.search(r"```toml\n(.*?)```", page, re.DOTALL)[1]
    section = page.split("## Sum up every project")[1].split("\n## ")[0]
    output = re.search(r"```text\n(.*?)```", section, re.DOTALL)[1]
    url = "https://github.com/owner/software-factory/pull/31"
    lists = {
        "owner/software-factory": [
            issue(number=12, title="Add a clock"),
            pull(12) | {"number": 31, "html_url": url},
        ],
        "owner/website": [
            asking(12, title="Pick a color"),
            issue(number=9, title="Fix the menu"),
        ],
        "owner/game": [],
        "owner/old-app": [],
    }
    entries = [
        log(12, "pull-request"),
        log(12, "needs-owner", 5 * DAY, project="owner/website"),
        log(9, project="owner/website"),
        *(log(number, project="owner/website") for number in (5, 7, 8)),
    ]
    found = projects.parse(tomllib.loads(listing))
    assert text_of_all(lists, found, entries, NOW) + "\n" == output


@pytest.mark.parametrize("run,minutes", [("supervised-private", 15), ("private", 120)])
def test_recovery_summary_uses_shared_deadline(run, minutes):
    from software_factory.summary import claim_status

    entries = [Entry(NOW, run, "build", 9, "private/project")]
    deadline = NOW + minutes * MINUTE
    active = claim_status(entries, deadline - MINUTE)
    assert "expires unless renewed" in active and deadline.isoformat() in active
    assert "private" not in active
    assert "expired" in claim_status(entries, deadline)
    entries.append(Entry(deadline, run, "stop"))
    assert "released" in claim_status(entries, deadline)
    assert "No activity" in claim_status([], NOW)


def test_recovery_option_across_projects(monkeypatch, capsys, tmp_path):
    listed(tmp_path)
    entries = [
        log(3, project="me/game"),
        log(None, "heartbeat", MINUTE, "supervised-secret"),
    ]
    code, out, err = summed(
        monkeypatch,
        capsys,
        tmp_path,
        {"me/factory": [], "me/game": []},
        entries,
        "--recovery",
    )
    assert (code, err) == (0, "")
    assert out.count("Queue ·") == 1 and "progress unconfirmed" in out
    assert "secret" not in out and (NOW + 14 * MINUTE).isoformat() in out


@pytest.mark.parametrize(
    "change",
    [{"draft": True}, {"base": {"repo": {"id": 1}, "ref": "experiment"}}],
)
def test_unfinished_pull_is_not_an_approval_request(change):
    pending = pull(7, **change)
    for items in ([pending], [issue(), pending]):
        result = text(items, [log(7)], NOW)
        assert result.startswith("Unfinished:") and link(7) in result
        assert "Ready for your yes" not in result
        grouped = text_of_all({"me/factory": items}, [HOME], [log(7)], NOW)
        assert "Unfinished:\n- me/factory #7" in grouped and link(7) in grouped
    assert text([asking(7, title="Q"), pending], [log(7)], NOW) == (
        "Waiting for an answer:\n- #7: Q"
    )


def test_closed_pull_does_not_hide_unfinished_issue():
    assert text([issue(title="T"), pull(7, state="closed")], [log(7)], NOW) == (
        "Unfinished:\n- #7: T"
    )


def test_main_candidate_wins_in_either_order():
    ready = pull(7, draft=False, state="open", base={"repo": {"id": 1}, "ref": "main"})
    draft = pull(7, draft=True, html_url="other")
    for items in ([ready, draft], [draft, ready]):
        assert (
            text(items, [log(7)], NOW)
            == f"Ready for your yes:\n- #7: Pull for 7 {link(7)}"
        )


@pytest.mark.parametrize("projects", [False, True])
def test_resolved_items_do_not_request_owner_action(projects):
    def report(items):
        if projects:
            return text_of_all({"me/factory": items}, [HOME], [log(7)], NOW)
        return text(items, [log(7)], NOW)

    closed = [
        undo(1) | {"state": "closed"},
        asking(7, title="Resolved") | {"state": "closed"},
    ]
    assert report(closed) == report([])
    assert "Closed or no longer labeled ready" in report(closed)
    active = [undo(2), pull(7, state="open")]
    expected = report(active)
    assert "Main is broken" in expected and link(2) in expected
    assert "Ready for your yes" in expected and link(7) in expected
    assert report(closed + active) == expected
