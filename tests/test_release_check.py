import hashlib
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


def test_install_and_digest_use_verified_copy_if_original_is_replaced(
    tmp_path, monkeypatch
):
    wheel = tmp_path / "fixture.whl"
    original = b"verified wheel"
    wheel.write_bytes(original)
    staged = []

    def verify(path, source):
        assert path != wheel and path.name == wheel.name
        assert path.read_bytes() == original
        staged.append(path)
        wheel.write_bytes(b"new build")
        return 12

    def install(args, **kwargs):
        path = Path(args[-1])
        assert path == staged[0]
        assert path.read_bytes() == original

    globals_ = CHECK["check"].__globals__
    monkeypatch.setitem(globals_, "verify_bundle", verify)
    monkeypatch.setitem(globals_, "exercise", lambda *args: None)
    monkeypatch.setattr(CHECK["venv"], "create", lambda *args, **kwargs: None)
    monkeypatch.setattr(CHECK["subprocess"], "run", install)

    result = CHECK["check"](wheel, ROOT)
    assert result == {
        "wheel": wheel.name,
        "sha256": hashlib.sha256(original).hexdigest(),
        "files_verified": 12,
        "lifecycle": "passed",
    }
    assert wheel.read_bytes() == b"new build"
    assert not staged[0].exists()


@pytest.mark.parametrize("when", ["verify", "install", "exercise"])
def test_changed_staged_wheel_fails(tmp_path, monkeypatch, when):
    wheel = tmp_path / "fixture.whl"
    wheel.write_bytes(b"verified wheel")
    staged = []
    calls = []

    def verify(path, source):
        staged.append(path)
        calls.append("verify")
        if when == "verify":
            path.write_bytes(b"changed wheel")
        return 12

    def install(args, **kwargs):
        calls.append("install")
        if when == "install":
            Path(args[-1]).write_bytes(b"changed wheel")

    def exercise(*args):
        calls.append("exercise")
        if when == "exercise":
            staged[0].write_bytes(b"changed wheel")

    globals_ = CHECK["check"].__globals__
    monkeypatch.setitem(globals_, "verify_bundle", verify)
    monkeypatch.setitem(globals_, "exercise", exercise)
    monkeypatch.setattr(CHECK["venv"], "create", lambda *args, **kwargs: None)
    monkeypatch.setattr(CHECK["subprocess"], "run", install)

    with pytest.raises(ValueError, match="staged wheel changed"):
        CHECK["check"](wheel, ROOT)
    expected = ["verify", "install", "exercise"]
    assert calls == expected[: expected.index(when) + 1]
    assert not staged[0].exists()
