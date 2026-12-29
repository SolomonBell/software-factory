"""Use a real disposable log and synthetic GitHub snapshots at the CLI boundary."""

import pytest
from test_recovery import interrupted, opened
from test_runlog import claim, listed
from test_task import issue

from software_factory import runlog


def start(root, monkeypatch, home, game):
    listed(root)
    return claim(
        monkeypatch,
        root,
        "--projects",
        "--now",
        issues={"me/game": game, "me/factory": home},
    )


def test_other_repos_pull_cannot_close_home_task(online, monkeypatch):
    interrupted(online)
    before = runlog.read(online)
    assert start(online, monkeypatch, [issue(), opened()], []) == 1
    assert runlog.read(online) == before


@pytest.mark.parametrize(
    "change",
    [
        {"base": None},
        {"head": {}},
        {"head": {"ref": "claude/factory-7", "repo": {"id": True}}},
        {"draft": None},
        {"state": "closed"},
        {"base": {"ref": "main", "repo": {"id": 1}}},
    ],
)
def test_invalid_snapshot_cannot_partially_repair(online, monkeypatch, change):
    interrupted(online, "me/game")
    before = runlog.read(online)
    assert start(online, monkeypatch, [], [opened(), opened() | change]) == 1
    assert runlog.read(online) == before


def test_owner_pause_blocks_receipts_across_projects(online, monkeypatch):
    interrupted(online, "me/game")
    before = runlog.read(online)
    pause = issue(number=99, labels=[{"name": "pause"}])
    assert start(online, monkeypatch, [pause], [opened()]) == 0
    assert runlog.read(online) == before


def test_paused_project_does_not_block_other_work(online, monkeypatch):
    interrupted(online, "me/game")
    pause = issue(number=99, labels=[{"name": "pause"}])
    assert start(online, monkeypatch, [issue()], [pause, opened()]) == 0
    events = runlog.read(online)
    assert events[-1].project is None and events[-1].event == "start"
    assert all(e.event != "pull-request" for e in events)


def test_same_number_in_two_projects_and_a_concurrent_receipt(online, monkeypatch):
    interrupted(online)
    interrupted(online, "me/game")
    real = runlog._push

    def compete(root, entries, parent):
        monkeypatch.setattr(runlog, "_push", real)
        assert start(root, monkeypatch, [], [opened()]) == 0
        return real(root, entries, parent)

    monkeypatch.setattr(runlog, "_push", compete)
    assert start(online, monkeypatch, [], [opened()]) == 0
    receipts = [e for e in runlog.read(online) if e.event == "pull-request"]
    assert [(e.project, e.task) for e in receipts] == [("me/game", 7)]
