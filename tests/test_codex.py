import json
import os
from io import StringIO

import pytest
from conftest import commit, git

from software_factory import codex
from software_factory.errors import FactoryError

OK = b'{"type":"item.completed","item":{"type":"agent_message","text":"done"}}\n'
END = b'{"type":"turn.completed","usage":{"input_tokens":9,"output_tokens":2}}\n'


@pytest.fixture
def project(repo):
    commit(
        repo,
        "factory.toml",
        """
[project]
name = "sample"
[commands]
test = "true"
[rules]
protected_paths = ["locked.txt"]
""",
    )
    return repo


def test_preview_is_offline_and_uses_packaged_instructions(
    project, monkeypatch, capsys
):
    monkeypatch.setattr(codex, "_launch", lambda *a: pytest.fail("live call"))
    monkeypatch.setattr(codex.sys, "stdin", StringIO("test a boundary"))
    codex.main(["builder", "--root", str(project), "--specialist", "test-writer"])
    result = json.loads(capsys.readouterr().out)
    assert not result["executed"]
    assert "test-writer" in result["prompt"]
    assert "test a boundary" in result["prompt"]
    assert "Commit after each step" not in result["prompt"]


@pytest.mark.parametrize("role", ["planner", "reviewer"])
def test_read_only_roles(project, monkeypatch, role):
    monkeypatch.setattr(codex, "_launch", lambda *a: OK + END)
    answer = codex.run(project, role, "check", [], execute=True)
    assert answer["sandbox"] == "read-only"
    assert answer["tokens"] == 11
    assert answer["files"] == []


def test_builder_rejects_wrong_branch_and_dirty_tree(project):
    with pytest.raises(FactoryError, match="branch"):
        codex.run(project, "builder", "work", [], True)
    git(project, "checkout", "-b", "codex/example")
    (project / "mine.txt").touch()
    with pytest.raises(FactoryError, match="clean"):
        codex.run(project, "builder", "work", [], True)


@pytest.mark.parametrize("name", ["locked.txt", "factory.toml", "ok.txt"])
def test_postflight_uses_original_rules(project, monkeypatch, name):
    git(project, "checkout", "-b", "codex/example")

    def fake(root, *args):
        (root / name).write_text("sample")
        return OK + END

    monkeypatch.setattr(codex, "_launch", fake)
    if name == "ok.txt":
        assert codex.run(project, "builder", "work", [], True)["files"] == [name]
    else:
        with pytest.raises(FactoryError, match="protected"):
            codex.run(project, "builder", "work", [], True)


@pytest.mark.parametrize("data", [OK, END, b'{"type":"turn.failed"}', OK + END + OK])
def test_incomplete_or_ambiguous_output_is_not_success(data):
    with pytest.raises(FactoryError):
        codex.summary(data)


def test_unknown_usage_and_dropped_output():
    hidden = b'{"type":"item.completed","item":{"type":"command_execution"}}\n'
    result = codex.summary(hidden + OK + b'{"type":"turn.completed"}')
    assert result == {"message": "done", "tokens": None}


@pytest.mark.skipif(os.name != "posix", reason="shell fixture")
def test_real_process_with_fake_cli_and_timeout(project, tmp_path_factory, monkeypatch):
    folder = tmp_path_factory.mktemp("fake-cli")
    command = folder / "codex"
    command.write_text(
        "#!/bin/sh\nset -eu\n"
        '[ "$*" = "exec --ephemeral --sandbox read-only --json -" ]\n'
        'grep -q "an ordinary task"\n'
        "cat <<'EVENTS'\n" + (OK + END).decode() + "EVENTS\n"
    )
    command.chmod(0o755)
    monkeypatch.setenv("PATH", f"{folder}:{os.environ['PATH']}")
    assert codex.run(project, "planner", "an ordinary task", [], True)["tokens"] == 11
    command.write_text("#!/bin/sh\nsleep 30\n")
    with pytest.raises(FactoryError, match="timed out"):
        codex.run(project, "reviewer", "work", [], True, timeout=1)


@pytest.mark.parametrize(
    "bad",
    [
        b'{"type":"turn.failed","type":"turn.completed"}',
        b'{"type":"turn.started"}',
        b'{"type":"thread.started"}',
        b'{"type":"item.completed","item":{"type":"agent_message","text":""}}',
        b'{"type":"item.completed","item":null}',
        b'{"type":[]}',
        b'{"private":"private-marker"}',
        b'{"type":"error","message":"private-marker"}',
        b'{"type":"private-marker"',
        b"\xff",
    ],
)
def test_corrupt_event_cannot_be_hidden_by_later_success(bad):
    with pytest.raises(FactoryError) as caught:
        codex.summary(OK + bad + b"\n" + OK + END)
    assert "private-marker" not in str(caught.value)


def test_single_turn_can_report_progress_before_final_answer():
    start = b'{"type":"thread.started"}\n{"type":"turn.started"}\n'
    data = start + OK.replace(b"done", b"working") + OK + END
    assert codex.summary(data) == {"message": "done", "tokens": 11}
    with pytest.raises(FactoryError):
        codex.summary(start + start + OK + END)


@pytest.mark.parametrize("count", [True, -1, "5", None])
def test_partial_or_invalid_usage_is_unknown(count):
    end = {
        "type": "turn.completed",
        "usage": {"input_tokens": count, "output_tokens": 2},
    }
    assert codex.summary(OK + json.dumps(end).encode())["tokens"] is None


@pytest.mark.parametrize("role", ["planner", "reviewer", "builder"])
def test_staged_edit_is_visible_after_restoring_worktree(project, monkeypatch, role):
    name = "locked.txt" if role == "builder" else "note.txt"
    commit(project, name, "original")
    git(project, "checkout", "-b", "codex/index")

    def fake(root, *args):
        (root / name).write_text("staged")
        git(root, "add", name)
        (root / name).write_text("original")
        return OK + END

    monkeypatch.setattr(codex, "_launch", fake)
    expected = "protected" if role == "builder" else "read-only"
    with pytest.raises(FactoryError, match=expected):
        codex.run(project, role, "task", [], True)
    assert codex.git.run(project, "show", ":" + name) == "staged"
    assert (project / name).read_text() == "original"


def test_builder_unions_index_worktree_and_new_paths(project, monkeypatch):
    for name in ("one.txt", "two.txt", "three.txt"):
        commit(project, name, "original")
    git(project, "checkout", "-b", "codex/index")

    def fake(root, *args):
        for name in ("one.txt", "two.txt", "three.txt", "four.txt"):
            (root / name).write_text("changed")
        git(root, "add", "one.txt", "two.txt")
        (root / "one.txt").write_text("original")
        return OK + END

    monkeypatch.setattr(codex, "_launch", fake)
    answer = codex.run(project, "builder", "task", [], True)
    assert answer["files"] == ["four.txt", "one.txt", "three.txt", "two.txt"]
