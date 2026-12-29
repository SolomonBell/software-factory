"""Use a real disposable log and synthetic GitHub snapshots at the CLI boundary."""

import io
import json

import pytest
from test_recovery import interrupted, opened
from test_runlog import claim, listed
from test_task import issue

from software_factory import queue_snapshot, runlog
from software_factory.cli import main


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
        {"number": True},
        {"number": 0},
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


@pytest.mark.parametrize(
    "raw",
    [
        '{"me/factory": [], "me/factory": []}',
        '[{"labels":[{"name":"pause"}],"labels":[]}]',
        '[{"labels":[{"name":"pause","name":"other"}]}]',
        '[{"private-marker":',
    ],
)
def test_bad_json_never_reaches_log(online, monkeypatch, capsys, raw):
    interrupted(online)
    listed(online)
    before = runlog.read(online)
    monkeypatch.setattr("sys.stdin", io.StringIO(raw))
    options = ["--projects"] if raw.startswith("{") else []
    assert main(["next", str(online), "--now", *options]) == 1
    error = capsys.readouterr().err
    assert "refresh GitHub lists" in error and "private-marker" not in error
    assert runlog.read(online) == before


@pytest.mark.parametrize(
    "change",
    [
        {"labels": None},
        {"labels": {}},
        {"labels": ["pause"]},
        {"labels": [{"name": None}]},
        {"author_association": None},
        {"body": 1},
        {"number": True},
        {"title": "  "},
        {"state": "closed"},
    ],
)
def test_invalid_issue_blocks_other_project_repair(online, monkeypatch, capsys, change):
    interrupted(online, "me/game")
    before = runlog.read(online)
    pause = issue(number=99, labels=[{"name": "pause"}]) | change
    assert start(online, monkeypatch, [pause], [opened()]) == 1
    assert "refresh GitHub lists" in capsys.readouterr().err
    assert runlog.read(online) == before


def test_duplicate_labels_cannot_hide_home_pause(online, monkeypatch):
    interrupted(online, "me/game")
    listed(online)
    before = runlog.read(online)
    pause = issue(number=99, labels=[{"name": "pause"}])
    raw = json.dumps({"me/factory": [pause], "me/game": [opened()]})
    ambiguous = raw.replace('"pause"}]', '"pause"}], "labels": []')
    assert json.loads(ambiguous)["me/factory"][0]["labels"] == []
    monkeypatch.setattr("sys.stdin", io.StringIO(ambiguous))
    assert main(["next", str(online), "--projects", "--now"]) == 1
    assert runlog.read(online) == before


@pytest.mark.parametrize("key", ["state", "title"])
def test_missing_issue_field_stops_before_repair(online, monkeypatch, capsys, key):
    interrupted(online, "me/game")
    before = runlog.read(online)
    row = issue(body="private-marker")
    del row[key]
    assert start(online, monkeypatch, [row], [opened()]) == 1
    error = capsys.readouterr().err
    assert "refresh GitHub lists" in error and "private-marker" not in error
    assert runlog.read(online) == before


@pytest.mark.parametrize("reverse", [False, True])
def test_conflicting_issues_stop_before_repair(online, monkeypatch, capsys, reverse):
    interrupted(online, "me/game")
    before = runlog.read(online)
    home = [issue(), issue(labels=[], title="private-marker")]
    if reverse:
        home.reverse()
    assert start(online, monkeypatch, home, [opened()]) == 1
    error = capsys.readouterr().err
    assert "refresh GitHub lists" in error and "private-marker" not in error
    assert runlog.read(online) == before


def test_issue_numbers_are_local_to_each_list(tmp_path):
    listed(tmp_path)
    items = {
        "me/factory": [issue(), issue()],
        "me/game": [
            issue(labels=[]),
            issue(number=8, pull_request={}),
            opened() | {"number": 8},
        ],
    }
    assert queue_snapshot.prepare(tmp_path, items, None, fresh=False) == items


@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize("source", ["pull", "stub"])
def test_ambiguous_draft_status_cannot_repair_receipt(
    online, monkeypatch, capsys, reverse, source
):
    interrupted(online, "me/game")
    before = runlog.read(online)
    ready = opened() | {"number": 12}
    draft = ready if source == "pull" else issue(number=12, pull_request={})
    game = [ready, draft | {"draft": True, "title": "private-marker"}]
    if reverse:
        game.reverse()
    assert start(online, monkeypatch, [], game) == 1
    error = capsys.readouterr().err
    assert "refresh GitHub lists" in error and "private-marker" not in error
    assert runlog.read(online) == before


def test_repeated_pr_and_matching_stub_repair_only_once(online, monkeypatch):
    interrupted(online, "me/game")
    pull = opened() | {"number": 12}
    stub = issue(number=12, pull_request={}, draft=False, labels=[])
    assert start(online, monkeypatch, [], [pull, stub, pull]) == 0
    assert [e.event for e in runlog.read(online)].count("pull-request") == 1


def test_conflicting_pull_targets_require_refresh(tmp_path):
    listed(tmp_path)
    pull = opened() | {"number": 12}
    other = pull | {"base": pull["base"] | {"ref": "other"}}
    with pytest.raises(queue_snapshot.SettingsError, match="refresh GitHub lists"):
        queue_snapshot.prepare(tmp_path, {"me/game": [pull, other]}, None, fresh=False)


def test_pull_numbers_are_local_to_a_project(tmp_path):
    listed(tmp_path)
    game = opened() | {"number": 12}
    home = game | {
        "base": {"ref": "main", "repo": {"id": 2, "full_name": "me/factory"}}
    }
    items = {"me/game": [game], "me/factory": [home]}
    assert queue_snapshot.prepare(tmp_path, items, None, fresh=False) == items


@pytest.mark.parametrize(
    ("command", "raw"),
    [
        (["task"], '{"author_association":"NONE",' + json.dumps(issue())[1:]),
        (
            ["task"],
            json.dumps(issue()).replace('"name":', '"name":"private-marker","name":'),
        ),
        (["summary"], '[{"draft":true,"draft":false,"title":"private-marker"}]'),
        (
            ["summary", "--projects"],
            '{"me/game":[{"title":"private-marker"}],"me/game":[]}',
        ),
        (["summary"], '{"private-marker":'),
        (["task"], '{"private-marker":NaN,' + json.dumps(issue())[1:]),
        (["task"], "[" * 10000 + "]" * 10000),
    ],
)
def test_ambiguous_input_cannot_produce_task_or_summary(
    tmp_path, monkeypatch, capsys, command, raw
):
    listed(tmp_path)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr("sys.stdin", io.StringIO(raw))
    assert main(command) == 1
    out, err = capsys.readouterr()
    assert out == ""
    assert "refresh GitHub lists" in err
    assert "private-marker" not in err
