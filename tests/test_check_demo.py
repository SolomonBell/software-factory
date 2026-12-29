import runpy
import subprocess
import sys
from pathlib import Path

import pytest

TOOL = Path(__file__).parents[1] / "tools" / "check_demo.py"


def test_offline_demo_from_an_empty_directory(tmp_path, monkeypatch):
    monkeypatch.setenv("GIT_DIR", str(tmp_path / "wrong"))
    monkeypatch.setenv("TMPDIR", str(tmp_path))
    result = subprocess.run(
        [sys.executable, "-I", str(TOOL)], cwd=tmp_path, capture_output=True, text=True
    )
    assert result.returncode == 0, result.stderr
    assert "Passed offline" in result.stdout
    assert "empty list" not in result.stdout and not result.stderr
    assert not list(tmp_path.iterdir())


@pytest.mark.parametrize("stage", ["replay", "codex", "paired"])
def test_bad_output_is_private_and_cleaned_up(stage, monkeypatch, capsys):
    demo = runpy.run_path(str(TOOL))
    original = demo["_module"]
    calls = []

    def fake(root, name, *args, data=""):
        calls.append(root)
        assert "--execute" not in args
        if name == stage:
            if name == "codex":
                raise subprocess.CalledProcessError(1, "private-marker")
            return '{"private-marker": "invalid"}'
        return original(root, name, *args, data=data)

    monkeypatch.setitem(demo["main"].__globals__, "_module", fake)
    assert demo["main"]() == 1
    out, err = capsys.readouterr()
    assert not out and "failed" in err and "private-marker" not in err
    assert calls and all(not root.exists() for root in calls)
