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
