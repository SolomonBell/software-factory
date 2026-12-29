import io
import json
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from conftest import commit, git
from test_task import issue

from software_factory import commands, runlog
from software_factory.cli import main
from software_factory.git import GitError
from software_factory.report import table
from software_factory.runlog import Entry, LogError

NOW = datetime(2027, 1, 5, 2, 0, tzinfo=UTC)


def add(root, run, event, task=None, at=NOW):
    return runlog.append(root, lambda _: Entry(at, run, event, task))


def claim(monkeypatch, root, *options, issues=None):
    text = json.dumps([issue()] if issues is None else issues)
    monkeypatch.setattr("sys.stdin", io.StringIO(text))
    return main(["next", str(root), *options])


def test_entries_come_back_in_order(online):
    assert runlog.read(online) == []
    first = add(online, "a", "start", 7)
    second = add(online, "a", "stop")
    assert runlog.read(online) == [first, second]


def test_the_log_leaves_the_work_in_progress_alone(online):
    commit(online, "work.txt", "saved\n")
    (online / "work.txt").write_text("not saved\n")
    add(online, "a", "start", 7)
    assert (online / "work.txt").read_text() == "not saved\n"
    assert not (online / runlog.FILENAME).exists()


@pytest.mark.parametrize("earlier", [0, 1])
def test_two_runs_writing_at_once_both_count(online, earlier):
    for _ in range(earlier):
        add(online, "before", "stop")
    seen = []

    def make(entries):
        if not seen:  # Another run gets in between reading and writing.
            add(online, "fast", "start", 7)
        seen.append([entry.run for entry in entries])
        return Entry(NOW, "slow", "start", 8)

    runlog.append(online, make)
    before = ["before"] * earlier
    assert seen == [before, [*before, "fast"]]
    assert [entry.run for entry in runlog.read(online)] == [*before, "fast", "slow"]


def test_a_refused_push_is_not_retried_forever(online):
    def always_late(_):
        add(online, "fast", "stop")
        return Entry(NOW, "slow", "start", 7)

    with pytest.raises(LogError, match="kept changing"):
        runlog.append(online, always_late)


def test_a_push_that_fails_for_another_reason_is_an_error(online):
    hook = online.parent / "refuse"
    hook.mkdir()
    (hook / "pre-push").write_text("#!/bin/sh\nexit 1\n")
    (hook / "pre-push").chmod(0o755)
    git(online, "config", "core.hooksPath", str(hook))
    with pytest.raises(GitError):
        add(online, "a", "start", 7)


def test_a_damaged_log_stops_the_run(online):
    git(online, "checkout", "--quiet", "--orphan", "bad")
    for line in ["not json", '{"at": "2027-01-05T02:00:00", "run": "a"}', "[]", "5"]:
        commit(online, runlog.FILENAME, line + "\n")
        git(online, "push", "--force", "origin", f"HEAD:{runlog.REF}")
        with pytest.raises(LogError, match="damaged"):
            runlog.read(online)


def test_a_run_from_start_to_finish(online, monkeypatch, capsys):
    assert claim(monkeypatch, online, "--now") == 0
    run = capsys.readouterr().out.splitlines()[0].removeprefix("Run: ")

    # A second run can't take the same task.
    assert claim(monkeypatch, online, "--now") == 0
    assert capsys.readouterr().out == f"Stop: run {run} is still working\n"

    for event in ["plan", "build", "check", "review", "pull-request"]:
        assert main(["record", run, "7", event, str(online)]) == 0
    assert claim(monkeypatch, online, "--now", "--run", run) == 0
    assert "Stop: no task is ready" in capsys.readouterr().out
    assert runlog.read(online)[-1].event == "stop"

    main(["report", str(online)])
    assert "| #7 | pull-request | 0 min | 1 | 1 |" in capsys.readouterr().out


def test_a_run_that_finds_no_task_at_all_writes_nothing(online, monkeypatch, capsys):
    assert claim(monkeypatch, online, "--now", issues=[]) == 0
    assert capsys.readouterr().out == "Stop: no task is ready\n"
    assert runlog.read(online) == []


def test_the_next_run_picks_up_where_a_cut_off_run_stopped(online, monkeypatch, capsys):
    long_ago = datetime.now(UTC) - timedelta(hours=3)
    add(online, "old", "start", 7, at=long_ago)
    add(online, "old", "build", 7, at=long_ago)
    claim(monkeypatch, online, "--now")
    out = capsys.readouterr().out
    assert "Task: 7" in out
    assert "began: build" in out

    # If the old run wakes up, it must not carry on as well.
    assert main(["record", "old", "7", "check", str(online)]) == 1
    assert "not working on task 7 any more" in capsys.readouterr().err


def test_one_run_builds_two_tasks_at_once(online, monkeypatch, capsys):
    text = (Path(__file__).parents[1] / "schedule.toml").read_text(encoding="utf-8")
    assert "tasks_at_once = 3" in text
    (online / "schedule.toml").write_text(text, encoding="utf-8")
    both = [issue(), issue(number=8)]
    claim(monkeypatch, online, "--now", issues=both)
    run = capsys.readouterr().out.splitlines()[0].removeprefix("Run: ")

    beside = ("--now", "--run", run, "--beside", "7")
    # Nothing to build beside it must not end the run, as task 7 goes on.
    assert claim(monkeypatch, online, *beside) == 0
    assert capsys.readouterr().out == "Stop: no task is ready\n"
    assert runlog.read(online)[-1].event == "start"

    assert claim(monkeypatch, online, *beside, issues=both) == 0
    assert f"Run: {run}\nTask: 8\n" in capsys.readouterr().out
    for number, event in [("7", "build"), ("8", "build"), ("7", "pull-request")]:
        assert main(["record", run, number, event, str(online)]) == 0
    assert main(["record", run, "8", "pull-request", str(online)]) == 0
    main(["report", str(online)])
    assert "Pull request: 2" in capsys.readouterr().out


def test_beside_needs_the_name_of_the_run(online, monkeypatch, capsys):
    assert claim(monkeypatch, online, "--now", "--beside", "7") == 1
    assert "--beside needs --run" in capsys.readouterr().err
    assert runlog.read(online) == []


def test_a_run_that_ends_late_does_not_free_a_newer_runs_task(online, monkeypatch):
    long_ago = datetime.now(UTC) - timedelta(hours=3)
    add(online, "old", "start", 7, at=long_ago)
    real_read, reads = runlog._read, []

    def read_slowly(root):
        found = real_read(root)
        reads.append(1)
        if len(reads) == 2:  # Another run claims it while the old one is ending.
            monkeypatch.setattr(runlog, "_read", real_read)
            add(online, "new", "start", 7, at=datetime.now(UTC))
        return found

    monkeypatch.setattr(runlog, "_read", read_slowly)
    assert claim(monkeypatch, online, "--now", "--run", "old", issues=[]) == 0
    assert [entry.run for entry in runlog.read(online)] == ["old", "new"]


def test_now_reads_the_time_zone_from_the_schedule(online, monkeypatch, capsys):
    (online / "schedule.toml").write_text("broken")
    assert claim(monkeypatch, online, "--now") == 1
    assert "schedule.toml is not valid" in capsys.readouterr().err


def test_nothing_runs_on_a_schedule_until_one_is_set(online, monkeypatch, capsys):
    assert claim(monkeypatch, online) == 1
    assert "no schedule.toml" in capsys.readouterr().err
    assert runlog.read(online) == []


def test_working_time_leaves_out_the_wait_between_runs():
    hour = timedelta(hours=1)
    entries = [
        Entry(NOW, "a", "start", 7),
        Entry(NOW + hour, "a", "build", 7),
        Entry(NOW + 9 * hour, "b", "start", 7),
        Entry(NOW + 9.5 * hour, "b", "review", 7),
    ]
    assert table(entries).endswith("| #7 | unfinished | 90 min | 2 | 1 |")
    assert table([]) == "The run log is empty."


def test_the_log_branch_tells_vercel_not_to_publish_it(online):
    add(online, "a", "start", 7)
    add(online, "a", "plan", 7)
    git(online, "fetch", "origin", runlog.REF)
    git(online, "checkout", "--quiet", "FETCH_HEAD")
    settings = json.loads((online / "vercel.json").read_text())
    assert settings == {"git": {"deploymentEnabled": False}}
    assert len(runlog.read(online)) == 2


def test_an_older_log_branch_without_that_file_gets_it(online):
    entry = {"at": NOW.isoformat(), "run": "old", "event": "stop", "task": None}
    git(online, "checkout", "--quiet", "--orphan", "log")
    git(online, "rm", "-r", "--quiet", "--cached", ".")
    commit(online, runlog.FILENAME, json.dumps(entry) + "\n")
    git(online, "push", "--quiet", "origin", f"HEAD:{runlog.REF}")
    added = add(online, "a", "start", 7)
    assert runlog.read(online) == [Entry(NOW, "old", "stop"), added]
    git(online, "fetch", "origin", runlog.REF)
    git(online, "cat-file", "-e", "FETCH_HEAD:vercel.json")


def listed(root):
    text = '[[project]]\nname = "me/factory"\npriority = 1\nhome = true\n'
    text += '[[project]]\nname = "me/game"\npriority = 1\n'
    (root / "projects.toml").write_text(text)


def test_a_run_through_two_projects(online, monkeypatch, capsys):
    listed(online)
    lists = {"me/factory": [issue(number=3)], "me/game": [issue()]}

    def ask(*options):
        capsys.readouterr()
        assert claim(monkeypatch, online, "--now", *options, issues=lists) == 0
        return capsys.readouterr().out.splitlines()

    run, project, task, _ = ask("--projects")
    run = run.removeprefix("Run: ")
    assert (project, task) == ("Project: me/factory", "Task: 3")
    assert "project" not in git_show(online)[0]  # As in logs from before.
    record = ["record", run, "3", "pull-request", str(online)]
    assert main([*record, "--project", "me/Factory"]) == 0

    _, project, task, _ = ask("--projects", "--run", run)
    assert (project, task) == ("Project: me/game", "Task: 7")
    record = ["record", run, "7", "plan", str(online)]
    assert main(record) == 1
    assert main([*record, "--project", "me/game"]) == 0
    assert [e.project for e in runlog.read(online)] == [None, None, *["me/game"] * 2]

    capsys.readouterr()
    assert main(["report", str(online)]) == 0
    assert "| #3 |" in (home := capsys.readouterr().out) and "| #7 |" not in home
    assert main(["report", str(online), "--project", "ME/GAME"]) == 0
    assert "| #7 |" in (game := capsys.readouterr().out) and "| #3 |" not in game
    assert main(["history", "7", str(online), "--project", "me/game"]) == 0
    assert main(["history", "7", str(online)]) == 1


def test_a_specialist_in_one_project_dates_the_log_for_all(online, monkeypatch, capsys):
    listed(online)
    monkeypatch.setattr(commands, "_now", lambda: NOW)

    def build(hours, task, project=None, specialists=()):
        at = NOW + timedelta(hours=hours)
        entry = Entry(
            at, f"r{task}", "build", task, project=project, specialists=specialists
        )
        runlog.append(online, lambda _: entry)

    build(-90, 1)  # Older than the first specialist, which the other project used.
    build(-80, 2, "me/game", ("api-builder",))
    build(-3, 3)
    build(-2, 4, specialists=("sql-writer",))

    def rows(*options):
        assert main(["report", str(online), *options]) == 0
        out = capsys.readouterr().out
        lines = out[out.index("Tasks with and without a specialist:") :].splitlines()
        cells = [line.split(" | ")[:2] for line in lines if line.startswith("| ")]
        left_out = [line[:16] for line in lines if line.startswith("Left out")]
        return [cell for cell in cells if cell[1].isdigit()], left_out

    home = [
        ["| with a specialist", "1"],
        ["| without a specialist", "1"],
        ["| sql-writer", "1"],
    ]
    assert rows() == rows("--project", "me/factory") == (home, ["Left out: 1 task"])
    assert rows("--days", "1") == (home, [])
    game = [
        ["| with a specialist", "1"],
        ["| without a specialist", "0"],
        ["| api-builder", "1"],
    ]
    assert rows("--project", "ME/GAME") == (game, [])


def test_a_second_task_of_another_project(online, monkeypatch, capsys):
    listed(online)
    text = Path(__file__).parent.parent.joinpath("schedule.toml").read_text()
    (online / "schedule.toml").write_text(text)
    add(online, "mine", "start", 7, at=datetime.now(UTC))
    issues = [issue(number=number) for number in (7, 8, 9, 10)]
    lists = {"me/factory": issues, "me/game": [issue()]}
    options = ["--projects", "--now", "--run", "mine", "--beside", "7"]
    options += ["--project", "me/factory"]
    assert claim(monkeypatch, online, *options, issues=lists) == 0
    assert "Project: me/factory\nTask: 8\n" in capsys.readouterr().out
    assert claim(monkeypatch, online, *options, issues=lists) == 0
    assert "Project: me/factory\nTask: 9\n" in capsys.readouterr().out
    # A refused task doesn't end the run.
    assert claim(monkeypatch, online, *options, issues=lists) == 0
    assert "already working on three tasks" in capsys.readouterr().out
    assert runlog.read(online)[-1].event == "start"


def git_show(root):
    text = git_output(root, "show", f"origin/{runlog.BRANCH}:{runlog.FILENAME}")
    return [json.loads(line) for line in text.splitlines()]


def git_output(root, *args):
    git(root, "fetch", "--quiet", "origin", f"{runlog.REF}:refs/remotes/{BRANCH_REF}")
    return runlog.git.run(root, *args)


BRANCH_REF = f"origin/{runlog.BRANCH}"


def test_a_run_ends_when_no_project_has_a_task(online, monkeypatch, capsys):
    listed(online)
    add(online, "mine", "start", 7, at=datetime.now(UTC))
    lists = {"me/factory": [], "me/game": []}
    options = ["--projects", "--now", "--run", "mine"]
    assert claim(monkeypatch, online, *options, issues=lists) == 0
    assert capsys.readouterr().out == "Stop: no task is ready\n"
    assert runlog.read(online)[-1].event == "stop"


@pytest.mark.parametrize(
    ("options", "issues", "problem"),
    [
        (["--projects"], [], "must be an object"),
        ([], {}, "must be a list"),
        (["--projects", "--project", "me/game"], {}, "needs --projects and --beside"),
        (["--project", "me/game"], [], "needs --projects and --beside"),
        (["--projects", "--run", "a", "--beside", "7"], {}, "needs --project too"),
        (["--projects"], {"me/factory": []}, "no projects.toml"),
    ],
)
def test_wrong_project_options(online, monkeypatch, capsys, options, issues, problem):
    assert claim(monkeypatch, online, "--now", *options, issues=issues) == 1
    assert problem in capsys.readouterr().err
    assert runlog.read(online) == []


@pytest.fixture
def working(online):
    runlog.append(online, lambda _: Entry(NOW, "a", "start", 7))
    return online


def test_a_build_can_save_its_model(working):
    command = ["record", "a", "7", "build", str(working)]
    assert main([*command, "--model", "sonnet"]) == 0
    assert main(command) == 0
    assert [entry.model for entry in runlog.read(working)] == [None, "sonnet", None]


def test_only_a_build_takes_a_model(working, capsys):
    assert main(["record", "a", "7", "review", str(working), "--model", "opus"]) == 1
    assert "only build takes --model" in capsys.readouterr().err
    assert len(runlog.read(working)) == 1


def test_an_unknown_model_is_refused(working):
    with pytest.raises(SystemExit):
        main(["record", "a", "7", "build", str(working), "--model", "fable"])
    assert len(runlog.read(working)) == 1


def test_entries_without_a_model_are_written_as_before():
    assert "model" not in runlog._as_dict(Entry(NOW, "a", "build", 7))


def test_a_damaged_model_is_refused():
    line = json.dumps(runlog._as_dict(Entry(NOW, "a", "build", 7)) | {"model": 5})
    with pytest.raises(ValueError, match="the model is not a text"):
        runlog._parse(line)


def test_a_build_can_save_its_specialists(working):
    command = ["record", "a", "7", "build", str(working)]
    names = ["--specialist", "data-cleaner", "--specialist", "table-model-builder"]
    assert main([*command, *names]) == 0
    assert main(command) == 0
    assert [entry.specialists for entry in runlog.read(working)] == [
        (),
        ("data-cleaner", "table-model-builder"),
        (),
    ]


def test_a_build_can_save_a_specialist_that_only_its_project_has(working, monkeypatch):
    saved = []
    monkeypatch.setattr(commands.runs, "record", lambda *args: saved.append(args[-1]))
    command = ["record", "a", "7", "build", str(working), "--specialist", "tea-maker"]
    assert main(command) == 1
    assert main([*command, "--project", "someone/cafe"]) == 0
    assert main([*command[:-1], "../x", "--project", "someone/cafe"]) == 1
    assert saved == [("tea-maker",)]


@pytest.mark.parametrize(
    "event, names, problem",
    [
        ("review", ["data-cleaner"], "only build takes --specialist"),
        ("build", ["wizard"], "no specialist called wizard"),
        ("build", ["data-cleaner", "data-cleaner"], "named twice"),
    ],
)
def test_wrong_specialists_are_not_recorded(working, capsys, event, names, problem):
    options = [word for name in names for word in ("--specialist", name)]
    assert main(["record", "a", "7", event, str(working), *options]) == 1
    assert problem in capsys.readouterr().err
    assert len(runlog.read(working)) == 1


def test_entries_without_specialists_are_written_as_before():
    assert "specialists" not in runlog._as_dict(Entry(NOW, "a", "build", 7))


def test_damaged_specialists_are_refused():
    data = runlog._as_dict(Entry(NOW, "a", "build", 7)) | {"specialists": "x"}
    with pytest.raises(ValueError, match="the specialists are not a list of texts"):
        runlog._parse(json.dumps(data))


def test_no_work_goes_on_after_three_answers_with_changes(online, capsys):
    add(online, "a", "start", 7)
    more = lambda event: main(["record", "a", "7", event, str(online)])  # noqa: E731
    for _ in range(3):
        assert more("review") == 0
        add(online, "a", "changes", 7)
    for event in ("build", "check", "review"):
        assert more(event) == 1
        assert "sent task 7 back 3 times in a row" in capsys.readouterr().err
    # A restart changes nothing, but the owner's answer does.
    add(online, "a", "start", 7)
    assert more("build") == 1
    assert more("publish") == 0
    assert more("needs-owner") == 0
    add(online, "a", "start", 7)
    assert more("build") == 0


def test_only_answers_in_a_row_count_and_only_for_the_same_task(online):
    add(online, "a", "start", 7)
    for _ in range(4):  # The steps of an idea, each approved in the end.
        for event in ("review", "changes", "build", "review", "changes", "publish"):
            add(online, "a", event, 7)
        add(online, "a", "review", 7)
        add(online, "a", "publish", 7)
    add(online, "a", "start", 8)
    for _ in range(3):
        add(online, "a", "changes", 8)
        other = Entry(NOW, "a", "changes", 7, "solo/other")
        runlog.append(online, lambda _, other=other: other)
    assert main(["record", "a", "7", "build", str(online)]) == 0
    assert main(["record", "a", "8", "build", str(online)]) == 1


@pytest.mark.parametrize("end", ["needs-owner", "pull-request", "stop"])
def test_late_work_is_refused_without_writing_to_the_log(online, end):
    add(online, "worker", "start", 7)
    add(online, "worker", end, None if end == "stop" else 7)
    before = runlog.read(online)
    assert main(["record", "worker", "7", "publish", str(online)]) == 1
    assert runlog.read(online) == before
