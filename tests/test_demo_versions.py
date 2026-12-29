import runpy
import subprocess
import sys
from pathlib import Path

import pytest

TOOL = Path(__file__).parents[1] / "tools" / "check_demo_versions.py"


def test_missing_interpreter_and_git(tmp_path, capsys, monkeypatch):
    demo = runpy.run_path(str(TOOL))
    wheel = tmp_path / "example.whl"
    wheel.touch()
    args = [str(wheel), str(tmp_path / "absent")]
    assert demo["main"](args) == 1
    assert "interpreter unavailable" in capsys.readouterr().err
    monkeypatch.setenv("PATH", str(tmp_path))
    with pytest.raises(SystemExit) as exc:
        demo["main"](args)
    assert exc.value.code == 2
    assert "Git is required" in capsys.readouterr().err


@pytest.mark.parametrize("fail", [False, True])
def test_matrix_removes_workspaces_even_after_failed_install(
    fail, tmp_path, monkeypatch, capsys
):
    demo = runpy.run_path(str(TOOL))
    wheel = tmp_path / "example.whl"
    wheel.touch()
    roots = []

    def run(root, *args):
        roots.append(root)
        if "-c" in args:
            return "3.12.0"
        if "install" in args:
            assert "--no-index" in args and "--no-deps" in args
            if fail:
                raise subprocess.CalledProcessError(1, "private contents")
        return "Passed offline"

    monkeypatch.setitem(demo["check"].__globals__, "_run", run)
    assert demo["main"]([str(wheel), sys.executable, sys.executable]) == int(fail)
    out, err = capsys.readouterr()
    assert "private contents" not in err
    assert out.count("offline demo passed") == (0 if fail else 2)
    assert len(set(roots)) == 2 and all(not r.exists() for r in roots)
