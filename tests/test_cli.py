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

FULL = """
[project]
name = "app"
priority = 2
[commands]
setup = "npm ci"
test = "npm test"
[rules]
protected_paths = [".github/**", "secrets/**"]
style = "Keep functions short."
"""

MINIMAL = """
[project]
name = "app"
[commands]
test = "pytest"
"""


def test_check_accepts_a_valid_file(tmp_path, capsys):
    (tmp_path / "factory.toml").write_text(VALID)
    assert main(["check", str(tmp_path)]) == 0
    assert capsys.readouterr().out == (
        "app: settings are valid\n"
        "Priority: 100 (the default; lower numbers go first)\n"
        "Setup command: not set\n"
        "Test command: pytest\n"
        "Protected paths:\n"
        "  secrets/**\n"
        "Style: not set\n"
    )


def test_check_shows_every_setting_in_a_full_file(tmp_path, capsys):
    (tmp_path / "factory.toml").write_text(FULL)
    assert main(["check", str(tmp_path)]) == 0
    assert capsys.readouterr().out == (
        "app: settings are valid\n"
        "Priority: 2 (lower numbers go first)\n"
        "Setup command: npm ci\n"
        "Test command: npm test\n"
        "Protected paths:\n"
        "  .github/**\n"
        "  secrets/**\n"
        "Style: Keep functions short.\n"
    )


def test_check_shows_what_a_minimal_file_leaves_out(tmp_path, capsys):
    (tmp_path / "factory.toml").write_text(MINIMAL)
    assert main(["check", str(tmp_path)]) == 0
    assert capsys.readouterr().out == (
        "app: settings are valid\n"
        "Priority: 100 (the default; lower numbers go first)\n"
        "Setup command: not set\n"
        "Test command: pytest\n"
        "Protected paths: not set\n"
        "Style: not set\n"
    )


def test_check_indents_the_extra_lines_of_a_long_style(tmp_path, capsys):
    style = '[rules]\nstyle = """\nShort functions.\n\nTest command: none\n"""\n'
    (tmp_path / "factory.toml").write_text(MINIMAL + style)
    assert main(["check", str(tmp_path)]) == 0
    assert capsys.readouterr().out.endswith(
        "\nStyle: Short functions.\n\n  Test command: none\n"
    )


def test_check_shows_a_blank_style_as_not_set(tmp_path, capsys):
    (tmp_path / "factory.toml").write_text(MINIMAL + '[rules]\nstyle = "  "\n')
    assert main(["check", str(tmp_path)]) == 0
    assert capsys.readouterr().out.endswith("\nStyle: not set\n")


def test_check_prints_only_errors_for_an_invalid_file(tmp_path, capsys):
    (tmp_path / "factory.toml").write_text(FULL.replace("priority = 2", "priority = 0"))
    assert main(["check", str(tmp_path)]) == 1
    output = capsys.readouterr()
    assert output.out == ""
    assert output.err == ("error: project.priority must be a whole number, 1 or more\n")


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
