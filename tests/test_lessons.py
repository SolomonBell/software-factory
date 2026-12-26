import json
from datetime import UTC, datetime

import pytest
from conftest import commit
from test_task import issue

from software_factory import dashboard, queue, runlog, settings
from software_factory.cli import main
from software_factory.runlog import Entry

NOW = datetime(2027, 1, 5, 2, 0, tzinfo=UTC)
# Built here, so that the check for passwords doesn't find it in this file.
KEY = "ghp_" + "a1" * 20


@pytest.fixture
def claimed(online):
    runlog.append(online, lambda _: Entry(NOW, "a", "start", 7))
    return online


def record(root, event, *why, task="7"):
    options = [part for text in why for part in ("--why", text)]
    return main(["record", "a", task, event, str(root), *options])


def test_reasons_are_saved_and_shown_by_kind(claimed, capsys):
    assert record(claimed, "changes", "docs: the README is old") == 0
    assert record(claimed, "changes", "tests: none  for\nan empty file") == 0
    runlog.append(claimed, lambda _: Entry(NOW, "a", "start", 8))
    assert (
        record(claimed, "changes", "tests: too weak", "tests: skipped", task="8") == 0
    )
    capsys.readouterr()

    assert main(["lessons", str(claimed)]) == 0
    assert capsys.readouterr().out == (
        "tests: 2 tasks, so there may be a pattern "
        "(a test was missing, too weak or loosened)\n"
        "  #7 none for an empty file\n"
        "  #8 too weak\n"
        "  #8 skipped\n"
        "\n"
        "docs: 1 task (the README or another document was wrong or incomplete)\n"
        "  #7 the README is old\n"
    )


def test_a_log_without_reasons(claimed, capsys):
    assert main(["lessons", str(claimed)]) == 0
    assert "no reasons from the reviewer yet" in capsys.readouterr().out


@pytest.mark.parametrize(
    "why",
    [
        "the README is old",
        "readme: it is old",
        "docs:  ",
        ": it is old",
        "docs: " + "x" * 201,
        f"security: it prints {KEY}",
    ],
)
def test_a_bad_reason_is_refused(claimed, why, capsys):
    with pytest.raises(SystemExit):
        record(claimed, "changes", why)
    assert runlog.read(claimed)[-1].event == "start"
    assert KEY not in capsys.readouterr().err


def test_only_changes_have_reasons(claimed, capsys):
    assert record(claimed, "changes") == 1
    assert record(claimed, "review", "docs: the README is old") == 1
    assert capsys.readouterr().err.count("changes needs --why") == 2
    assert runlog.read(claimed)[-1].event == "start"


@pytest.mark.parametrize("why", ['"docs: old"', "[1]", "null"])
def test_a_log_with_damaged_reasons_stops_the_run(online, why):
    runlog.append(online, lambda _: Entry(NOW, "a", "start", 7))
    line = {"at": NOW.isoformat(), "run": "a", "event": "changes", "task": 7}
    text = json.dumps(line)[:-1] + f', "why": {why}}}'
    with pytest.raises((KeyError, TypeError, ValueError)):
        runlog._parse(text)


def test_lines_without_reasons_look_as_before():
    assert "why" not in runlog._as_dict(Entry(NOW, "a", "review", 7))


def test_a_task_that_was_sent_back_was_not_approved_at_first():
    steps = ["start", "review", "changes", "build", "review", "publish", "pull-request"]
    entries = [Entry(NOW, "a", step, 7) for step in steps]
    assert dashboard.approved_at_first_review(entries) is False


def test_a_task_that_was_sent_back_goes_on_from_the_review():
    steps = ["start", "plan", "build", "check", "review", "changes"]
    entries = [Entry(NOW, "a", step, 7) for step in steps]
    entries.append(Entry(NOW, "a", "stop"))
    picked = queue.pick([issue()], entries, "b", NOW, None, ignore_schedule=True)
    assert picked == queue.Pick(7, "review")


def project(lessons):
    data = {"project": {"name": "a"}, "commands": {"test": "b"}}
    return settings.parse(data | {"rules": {"lessons": lessons}})


def test_a_project_can_have_lessons(repo, capsys):
    assert project(["Try an empty file."] * 10).lessons == ("Try an empty file.",) * 10
    text = '[project]\nname = "a"\n[commands]\ntest = "b"\n'
    text += '[rules]\nlessons = ["Try it."]\n'
    commit(repo, "factory.toml", text)
    assert main(["check", str(repo)]) == 0
    assert "Lessons for the builder:\n  Try it.\n" in capsys.readouterr().out


@pytest.mark.parametrize(
    "lessons", ["Try it.", [""], [1], ["one\ntwo"], ["x" * 201], ["Try it."] * 11]
)
def test_lessons_must_be_few_and_short(lessons):
    with pytest.raises(settings.SettingsError, match="rules.lessons"):
        project(lessons)
