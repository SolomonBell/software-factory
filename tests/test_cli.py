import tomllib
from importlib import metadata
from pathlib import Path

import pytest

from software_factory.cli import main

PYPROJECT = Path(__file__).parents[1] / "pyproject.toml"

VALID = """
[project]
name = "app"
[commands]
test = "pytest"
[rules]
protected_paths = ["secrets/**"]
"""


def test_check_accepts_a_valid_file(tmp_path, capsys):
    (tmp_path / "factory.toml").write_text(VALID)
    assert main(["check", str(tmp_path)]) == 0
    assert capsys.readouterr().out == "app: settings are valid\n"


def test_check_fails_when_the_file_is_missing(tmp_path, capsys):
    assert main(["check", str(tmp_path)]) == 1
    assert "error: no factory.toml" in capsys.readouterr().err


def test_protects_reports_both_answers(tmp_path, capsys):
    (tmp_path / "factory.toml").write_text(VALID)
    main(["protects", "secrets/key.txt", str(tmp_path)])
    main(["protects", "app.py", str(tmp_path)])
    assert capsys.readouterr().out == (
        "secrets/key.txt: protected\napp.py: not protected\n"
    )


def test_version_matches_pyproject(capsys):
    expected = tomllib.loads(PYPROJECT.read_text())["project"]["version"]
    with pytest.raises(SystemExit) as stopped:
        main(["--version"])
    assert stopped.value.code == 0
    assert capsys.readouterr().out == f"factory {expected}\n"


def test_other_commands_do_not_look_up_the_version(tmp_path, monkeypatch):
    def missing(name):
        raise metadata.PackageNotFoundError(name)

    monkeypatch.setattr(metadata, "version", missing)
    (tmp_path / "factory.toml").write_text(VALID)
    assert main(["check", str(tmp_path)]) == 0
