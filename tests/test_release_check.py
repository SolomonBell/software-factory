import runpy
import subprocess
import sys
from pathlib import Path
from zipfile import ZipFile

import pytest

ROOT = Path(__file__).parents[1]
CHECK = runpy.run_path(str(ROOT / "tools" / "check_release.py"))


@pytest.mark.parametrize("problem", ["missing", "different", None])
def test_package_inputs_must_match_checkout(tmp_path, problem):
    files = CHECK["resources"](ROOT)
    for path in (
        "checks.yml",
        "claude/agents/builder.md",
        "claude/skills/run-task/SKILL.md",
        "claude/skills/take-pictures/shoot.js",
        "claude/specialists/shared/rules.md",
        "forms/task.yml",
        "cli.py",
    ):
        assert "software_factory/" + path in files
    wheel = tmp_path / "fixture.whl"
    with ZipFile(wheel, "w") as archive:
        for name, source in files.items():
            if name.endswith("/builder.md") and problem:
                if problem == "different":
                    archive.writestr(name, b"obsolete instructions")
                continue
            archive.write(source, name)
    verify = CHECK["verify_bundle"]
    if problem:
        with pytest.raises(ValueError, match=problem):
            verify(wheel, ROOT)
    else:
        assert verify(wheel, ROOT) == len(files)


@pytest.mark.parametrize(
    "extra",
    [
        "software_factory/removed.py",
        "software_factory/claude/skills/run-task/notes.txt",
        "unrelated/__init__.py",
        "software_factory-0.1.0.dist-info/notes.txt",
        "different-0.1.0.dist-info/METADATA",
    ],
)
def test_unexpected_wheel_content_stops_before_install(tmp_path, monkeypatch, extra):
    wheel = tmp_path / "fixture.whl"
    with ZipFile(wheel, "w") as archive:
        for name, source in CHECK["resources"](ROOT).items():
            archive.write(source, name)
        archive.writestr(extra, b"private-marker")

    def forbidden(*args, **kwargs):
        pytest.fail("started installation")

    monkeypatch.setattr(CHECK["venv"], "create", forbidden)
    with pytest.raises(ValueError, match="unexpected"):
        CHECK["check"](wheel, ROOT)


@pytest.mark.parametrize("broken", [True, False])
def test_bad_wheel_diagnostics_do_not_disclose_paths(tmp_path, broken):
    wheel = tmp_path / "private-marker.whl"
    if broken:
        wheel.write_bytes(b"invalid archive")
    else:
        with ZipFile(wheel, "w") as archive:
            archive.writestr("private-marker", "private contents")
    result = subprocess.run(
        [sys.executable, str(ROOT / "tools/check_release.py"), str(wheel)],
        capture_output=True,
        text=True,
    )
    assert result.returncode != 0 and not result.stdout
    assert "wheel" in result.stderr.lower()
    for secret in ("Traceback", "private-marker", str(ROOT), str(tmp_path)):
        assert secret not in result.stderr


def test_failed_install_does_not_echo_subprocess_errors(monkeypatch, capsys):
    def fail(*args):
        raise subprocess.CalledProcessError(
            1, "private-command", stderr="private-error"
        )

    monkeypatch.setitem(CHECK["main"].__globals__, "check", fail)
    with pytest.raises(SystemExit) as exc:
        CHECK["main"](["private-path.whl"])
    assert exc.value.code == 2
    out, err = capsys.readouterr()
    assert not out and "offline lifecycle failed" in err
    assert "private" not in err
