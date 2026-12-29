import json
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from test_task import issue

from software_factory import queue, recovery, report, runlog, runs, summary
from software_factory.errors import FactoryError
from software_factory.runlog import Entry

NOW = datetime.now(UTC)
ID = "supervised-example"
ROOT = Path(__file__).parents[1]


@pytest.fixture
def scheduled(online, monkeypatch):
    monkeypatch.delenv(recovery.ENV, raising=False)
    text = (ROOT / "schedule.toml").read_text()
    text = text.split("nonstop_until =")[0] + "nonstop_until = 2100-01-01\n"
    (online / "schedule.toml").write_text(text)
    return online


def test_healthy_150_minute_build_and_dead_supervisor():
    log = [Entry(NOW, ID, "start", 7), Entry(NOW, ID, "build", 7)]
    for minute in range(3, 151, 3):
        at = NOW + timedelta(minutes=minute)
        recovery._owned(log, ID, at)
        log.append(Entry(at, ID, "heartbeat"))
        with pytest.raises(queue.Stop, match="still working"):
            queue.pick([issue()], log, "other", at, None, True)
    assert list(report.group_by_task(log)) == [7]
    assert len(report.group_by_task(log)[7]) == 2
    expired = at + queue.LEASE
    assert summary._working_run(log, expired) is None
    assert queue.pick([issue()], log, "other", expired, None, True).last_step == "build"
    with pytest.raises(recovery.Lost):
        recovery._owned(log, ID, expired)
    with pytest.raises(queue.Stop):
        queue.pick([issue()], log, ID, expired, None, True)


def test_pulse_never_revives_a_closed_or_superseded_claim(online):
    assert not recovery.heartbeat(online, ID)
    runlog.append(online, lambda _: Entry(NOW, ID, "start", 7))
    assert recovery.heartbeat(online, ID)
    assert runlog.read(online)[-1].task is None
    runs._end(online, ID, NOW)
    assert not recovery.heartbeat(online, ID)
    runs.claim(online, [issue()], "replacement", True)
    with pytest.raises(recovery.Lost):
        recovery.heartbeat(online, ID)
    with pytest.raises(queue.Stop):
        runs.record(online, ID, 7, "publish")
    assert runlog.read(online)[-1].run == "replacement"


def test_expired_claim_cannot_publish_even_before_takeover(online):
    earlier = NOW - queue.LEASE
    runlog.append(online, lambda _: Entry(earlier, ID, "start", 7))
    with pytest.raises(queue.Stop, match="expired"):
        runs.record(online, ID, 7, "publish")
    assert len(runlog.read(online)) == 1


def test_racing_takeovers_have_one_winner(online, monkeypatch):
    runlog.append(online, lambda _: Entry(NOW - queue.LEASE, ID, "start", 7))
    real = runlog._push

    def race(root, entries, parent):
        monkeypatch.setattr(runlog, "_push", real)
        runs.claim(root, [issue()], "winner", True)
        return real(root, entries, parent)

    monkeypatch.setattr(runlog, "_push", race)
    with pytest.raises(queue.Stop, match="still working"):
        runs.claim(online, [issue()], "loser", True)
    assert [e.run for e in runlog.read(online)] == [ID, "winner"]


def test_project_and_task_is_the_identity():
    log = [Entry(NOW, ID, "start", 7, name) for name in (None, "me/other")]
    log.append(Entry(NOW, ID, "pull-request", 7))
    assert recovery._pending(log, ID)
    log.append(Entry(NOW, ID, "needs-owner", 7, "ME/other"))
    assert not recovery._pending(log, ID)


def test_schedule_cannot_be_bypassed(scheduled, monkeypatch):
    monkeypatch.setenv(recovery.ENV, ID)
    with pytest.raises(queue.Stop, match="schedule"):
        runs.claim(scheduled, [issue()], None, True)
    with pytest.raises(queue.Stop, match="different run"):
        runs.claim(scheduled, [issue()], "other", False)
    assert not runlog.read(scheduled)


@pytest.mark.parametrize("lose_branch", [False, True], ids=["recover", "missing"])
def test_foreground_command_crashes_then_resumes_from_pushed_state(
    scheduled, monkeypatch, lose_branch
):
    from tempfile import TemporaryDirectory

    from software_factory import git

    branch = "refs/heads/claude/factory-7"
    delays = []
    pushed = []

    def before_restart(delay):
        # This hook replaces the wait after the first process has died.
        delays.append(delay)
        tip = git.run(scheduled, "ls-remote", "origin", branch).split()[0]
        assert tip != git.run(scheduled, "rev-parse", "HEAD").strip()
        pushed.append(tip)
        if lose_branch:
            git.run(scheduled, "push", "origin", ":" + branch)

    monkeypatch.setattr(recovery, "_delay", before_restart)
    script = """
import json, os, signal, sys
from pathlib import Path
from software_factory import runs, git

root = Path.cwd()
items = json.loads((root / "input.json").read_text())
name, pick = runs.claim(root, items, None, False)
branch, destination = sys.argv[1:]
if pick.last_step is None:
    runs.record(root, name, 7, "build")
    (root / "answer.txt").write_text("hello Ada")
    git.run(root, "add", "answer.txt")
    git.run(root, "commit", "-m", "checkpoint")
    git.run(root, "push", "origin", "HEAD:" + branch)
    git.run(root, "switch", "main")
    os.kill(os.getpid(), signal.SIGKILL)

if pick.last_step != "build":
    raise RuntimeError("lost build checkpoint")
if not git.run(root, "ls-remote", "origin", branch).strip():
    runs.record(root, name, 7, "needs-owner")
    sys.exit(0)

# Rebuild in a clean clone. A local object left by worker one cannot pass.
copy = Path(destination)
origin = git.run(root, "remote", "get-url", "origin").strip()
git.run(root, "clone", "--no-local", "--single-branch", "--branch",
        branch.removeprefix("refs/heads/"), origin, destination)
if (copy / "answer.txt").read_text() != "hello Ada":
    raise RuntimeError("wrong checkpoint content")
runs.record(root, name, 7, "check")
runs.record(root, name, 7, "pull-request")
"""
    (scheduled / "input.json").write_text(json.dumps([issue()]))
    with TemporaryDirectory() as folder:
        copy = Path(folder) / "replacement"
        command = [sys.executable, "-c", script, branch, str(copy)]
        assert recovery.supervise(scheduled, command, seconds=60) == 0
        assert delays == [30]
        events = runlog.read(scheduled)
        assert events[0].run != events[3].run
        assert not (scheduled / "answer.txt").exists()
        steps = [e.event for e in events]
        assert steps[:4] == ["start", "build", "stop", "start"]
        if lose_branch:
            assert not copy.exists()
            assert steps[4:] == ["needs-owner", "stop"]
            print("Missing branch · owner needed · zero simulated PRs")
        else:
            recovered = git.run(copy, "rev-parse", "HEAD").strip()
            assert pushed == [recovered]
            assert steps[4:] == ["check", "pull-request", "stop"]
            print(f"Recovered {recovered} in a fresh clone · one simulated PR")
    assert not copy.exists()


@pytest.mark.parametrize("status", [0, 1, 75])
def test_bounded_retries_and_deferred_quota(scheduled, monkeypatch, status):
    calls = []

    def crash(root, command, run, seconds):
        calls.append(run)
        runs.claim(root, [issue()], run, False)
        return status

    monkeypatch.setattr(recovery, "_attempt", crash)
    monkeypatch.setattr(recovery, "_delay", lambda _: None)
    if status == 75:
        assert recovery.supervise(scheduled, ["fake"], retries=1) == 75
        assert len(calls) == 1
    else:
        with pytest.raises(FactoryError, match="retry budget"):
            recovery.supervise(scheduled, ["fake"], retries=1)
        assert len(set(calls)) == 2
    assert runlog.read(scheduled)[-1].event == "stop"


def test_hung_process_is_killed(scheduled):
    command = [sys.executable, "-c", "import time; time.sleep(60)"]
    assert recovery._attempt(scheduled, command, ID, 0.2) == 124


def test_supervisor_rejects_bad_configuration(scheduled):
    for options in ({"retries": 5}, {"seconds": 0}):
        with pytest.raises(FactoryError):
            recovery.supervise(scheduled, ["fake"], **options)
    with pytest.raises(FactoryError, match="normal schedule"):
        recovery.supervise(scheduled, ["fake", "--now"])


def opened(repo_id=1):
    return {
        "head": {"ref": "claude/factory-7", "repo": {"id": repo_id}},
        "base": {"ref": "main", "repo": {"id": 1, "full_name": "me/game"}},
        "state": "open",
        "draft": False,
    }


def interrupted(root, name=None):
    for event in ("start", "build", "publish"):
        item = Entry(NOW - timedelta(hours=4), "old", event, 7, name)
        runlog.append(root, lambda _, entry=item: entry)


def test_crash_after_opening_pr_repairs_the_log_once(online):
    interrupted(online)
    for _ in range(2):
        with pytest.raises(queue.Stop, match="no task is ready"):
            runs.claim(online, [issue(), opened()], None, True)
    events = runlog.read(online)
    assert [e.event for e in events] == [
        "start",
        "build",
        "publish",
        "pull-request",
        "stop",
    ]
    assert events[-2].task == 7


def test_repair_cannot_cross_projects(scheduled):
    (scheduled / "projects.toml").write_text(
        '[[project]]\nname = "me/home"\nhome = true\npriority = 1\n'
        '[[project]]\nname = "me/game"\npriority = 1\n'
    )
    interrupted(scheduled, "me/game")
    items = {"me/home": [issue()], "me/game": [issue(), opened()]}
    _, project, task = runs.claim_in_projects(scheduled, items, None, True)
    assert (project, task.task) == ("me/home", 7)
    assert runlog.read(scheduled)[-2].project == "me/game"


@pytest.mark.parametrize(
    "pr", [opened(2), opened() | {"draft": True}, opened() | {"state": "closed"}]
)
def test_unrelated_pull_requests_do_not_finish_work(pr):
    assert not list(runs._published({None: [pr]}))


def test_hosted_pulse_is_taskless_and_preserves_report(scheduled):
    run, _ = runs.claim(scheduled, [issue()], None, False)
    before = report.table(runlog.read(scheduled))
    assert recovery.main(["--root", str(scheduled), "--pulse", run]) == 0
    log = runlog.read(scheduled)
    assert log[-1].event == "heartbeat"
    assert report.table(log) == before


def test_next_invocation_checks_for_a_new_pause(scheduled, monkeypatch):
    calls = []

    def worker(root, command, run, seconds):
        calls.append(run)
        items = [issue()]
        if len(calls) > 1:
            items.append(issue(number=8, labels=[{"name": "pause"}]))
        try:
            runs.claim(root, items, run, False)
        except queue.Stop as error:
            assert "paused" in str(error)
            return 0
        return 1

    monkeypatch.setattr(recovery, "_attempt", worker)
    monkeypatch.setattr(recovery, "_delay", lambda _: None)
    assert recovery.supervise(scheduled, ["fake"]) == 0
    assert len(calls) == 2
    assert [e.event for e in runlog.read(scheduled)] == ["start", "stop"]


def test_supervised_child_renews_and_exits_with_no_extra_attempts(
    scheduled, monkeypatch
):
    monkeypatch.setattr(recovery, "INTERVAL", 0.1)
    script = """
from pathlib import Path
from software_factory import runs, runlog
import json, time
root = Path.cwd()
name, _ = runs.claim(root, json.loads((root / "input.json").read_text()), None, False)
for i in range(40):
    if any(e.event == "heartbeat" for e in runlog.read(root)):
        runs.record(root, name, 7, "needs-owner")
        break
    time.sleep(0.1)
else:
    raise AssertionError("no heartbeat")
"""
    (scheduled / "input.json").write_text(json.dumps([issue()]))
    code = recovery.supervise(scheduled, [sys.executable, "-c", script], retries=0)
    assert code == 0
    log = runlog.read(scheduled)
    assert sum(e.event == "start" for e in log) == 1
    assert log[-1].event == "stop"


def test_unreachable_log_has_a_deadline_and_no_new_claim(scheduled, monkeypatch):
    import subprocess

    from software_factory import git

    def timeout(args, **options):
        assert args[1] == "ls-remote"
        assert options["timeout"] == 45
        raise subprocess.TimeoutExpired(args, 45)

    with monkeypatch.context() as patch:
        patch.setattr(git.subprocess, "run", timeout)
        with pytest.raises(git.GitError, match="45 seconds"):
            recovery.supervise(scheduled, ["never-run"])
    assert runlog.read(scheduled) == []
