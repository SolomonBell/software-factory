import os
import subprocess
import sys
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
        "Always protected: factory.toml and .specialists\n"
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
        "Always protected: factory.toml and .specialists\n"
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
        "Always protected: factory.toml and .specialists\n"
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


def test_check_does_not_call_a_priority_the_file_sets_the_default(tmp_path, capsys):
    text = FULL.replace("priority = 2", "priority = 100")
    (tmp_path / "factory.toml").write_text(text)
    assert main(["check", str(tmp_path)]) == 0
    assert "\nPriority: 100 (lower numbers go first)\n" in capsys.readouterr().out


def test_check_keeps_a_path_with_line_breaks_on_one_line(tmp_path, capsys):
    rules = r"""
[rules]
protected_paths = ["a\nStyle: fake", "b\r  c", "d\u2028e"]
style = "real"
"""
    (tmp_path / "factory.toml").write_text(MINIMAL + rules)
    assert main(["check", str(tmp_path)]) == 0
    assert capsys.readouterr().out.endswith(
        "\nProtected paths:\n"
        r"  a\nStyle: fake"
        "\n"
        r"  b\r  c"
        "\n"
        r"  d\u2028e"
        "\nAlways protected: factory.toml and .specialists\n"
        "Style: real\n"
    )


UNUSUAL = """
[project]
name = "caf\u00e9"
[commands]
test = "run \u2192"
[rules]
protected_paths = ["\u00e9/**"]
style = "a \u2192 b"
"""


def test_check_escapes_characters_the_output_cannot_show(tmp_path):
    (tmp_path / "factory.toml").write_text(UNUSUAL, encoding="utf-8")
    code = "import sys; from software_factory.cli import main; sys.exit(main())"
    result = subprocess.run(
        [sys.executable, "-c", code, "check", str(tmp_path)],
        env={**os.environ, "PYTHONIOENCODING": "ascii"},
        capture_output=True,
        encoding="ascii",
    )
    assert (result.returncode, result.stderr) == (0, "")
    assert result.stdout == (
        r"caf\xe9: settings are valid"
        "\nPriority: 100 (the default; lower numbers go first)\n"
        "Setup command: not set\n"
        r"Test command: run \u2192"
        "\nProtected paths:\n"
        r"  \xe9/**"
        "\n"
        "Always protected: factory.toml and .specialists\n"
        r"Style: a \u2192 b"
        "\n"
    )


def test_check_keeps_unusual_characters_the_output_can_show(tmp_path, capsys):
    (tmp_path / "factory.toml").write_text(UNUSUAL, encoding="utf-8")
    assert main(["check", str(tmp_path)]) == 0
    output = capsys.readouterr().out
    assert output.startswith("caf\u00e9: settings are valid\n")
    assert output.endswith(
        "\n  \u00e9/**\nAlways protected: factory.toml and .specialists\n"
        "Style: a \u2192 b\n"
    )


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
