import re
from pathlib import Path

import pytest

from software_factory.cli import main
from software_factory.init import create
from software_factory.settings import load, loads

NEW_RULES = (
    "factory.toml",
    "schedule.toml",
    ".github/**",
    ".claude/**",
    "**/CLAUDE.md",
    "**/.mcp.json",
)

TRICKY = [
    'say "hi"',
    "it's",
    '"""',
    "'''",
    r"C:\new\users",
    "ends with \\",
    "two\nlines",
    "delete \x7f",
    "rocket \U0001f680",
    "{name} {test} %s",
]


@pytest.fixture
def project(tmp_path):
    folder = tmp_path / "my-app"
    folder.mkdir()
    return folder


def files(folder):
    return [path for path in folder.rglob("*") if path.is_file()]


def test_writes_in_the_current_folder(project, monkeypatch):
    monkeypatch.chdir(project)
    assert main(["init", "--test", "npm test"]) == 0
    assert files(project.parent) == [project / "factory.toml"]
    assert load(project).test == "npm test"
    assert load(project).name == "my-app"


def test_writes_in_the_given_folder(project, monkeypatch, capsys):
    monkeypatch.chdir(project.parent)
    assert main(["init", "my-app", "--test", "npm test"]) == 0
    assert files(project.parent) == [project / "factory.toml"]
    assert load(project).test == "npm test"
    assert load(project).name == "my-app"
    written = Path("my-app") / "factory.toml"
    assert capsys.readouterr().out == f"my-app: wrote {written}\n"


def test_name_option_changes_the_name(project):
    assert main(["init", str(project), "--test", "npm test", "--name", "shop"]) == 0
    assert load(project).name == "shop"


def test_protects_the_settings_and_github_files(project):
    main(["init", str(project), "--test", "npm test"])
    created = load(project)
    assert created.protected_paths == NEW_RULES
    assert created.protects("factory.toml")
    assert created.protects(".github/workflows/tests.yml")
    assert created.protects(".claude/agents/builder.md")
    assert created.protects(".claude/settings.json")
    assert created.protects("schedule.toml")
    assert created.protects("CLAUDE.md")
    assert created.protects("app/CLAUDE.md")
    assert created.protects(".mcp.json")
    assert not created.protects("src/app.js")


def test_the_example_in_the_docs_protects_the_same_files():
    docs = Path(__file__).parent.parent / "docs" / "commands.md"
    text = docs.read_text(encoding="utf-8")
    section = text.split("## Connecting a project\n")[1].split("\n## ")[0]
    example = loads(section.split("```toml\n")[1].split("```")[0])
    assert set(NEW_RULES) <= set(example.protected_paths)


@pytest.mark.parametrize(
    "setting",
    ["name", "priority", "setup", "test", "protected_paths", "style", "lessons"],
)
def test_each_setting_has_a_comment_above_it(project, setting):
    main(["init", str(project), "--test", "npm test"])
    text = (project / "factory.toml").read_text(encoding="utf-8")
    # Setup is only an example, so its own line is a comment too.
    assert re.search(rf"^# \w.*\n(# )?{setting} = ", text, re.MULTILINE)


def test_setup_is_not_guessed(project):
    main(["init", str(project), "--test", "npm test"])
    assert load(project).setup is None


@pytest.mark.parametrize("value", ['pip install -e ".[dev]"', *TRICKY])
def test_given_setup_is_written_and_kept(project, value):
    create(project, "npm test", setup=value)
    assert load(project).setup == value
    text = (project / "factory.toml").read_text(encoding="utf-8")
    assert "Remove the #" not in text


@pytest.mark.parametrize("value", TRICKY)
def test_tricky_text_passes_check_and_is_kept(project, value):
    assert main(["init", str(project), "--test", value, "--name", value]) == 0
    assert main(["check", str(project)]) == 0
    assert (load(project).name, load(project).test) == (value, value)


def test_folder_name_with_a_quote_passes_check(tmp_path):
    folder = tmp_path / "sam's app"
    folder.mkdir()
    assert main(["init", str(folder), "--test", "npm test"]) == 0
    assert main(["check", str(folder)]) == 0
    assert load(folder).name == "sam's app"


def test_existing_file_is_left_unchanged(project, capsys):
    path = project / "factory.toml"
    path.write_bytes(b"# mine\r\n")
    assert main(["init", str(project), "--test", "npm test"]) == 1
    assert path.read_bytes() == b"# mine\r\n"
    assert "already exists, so it was left unchanged" in capsys.readouterr().err


def test_missing_test_command_is_asked_for(project, capsys):
    with pytest.raises(SystemExit) as caught:
        main(["init", str(project)])
    assert caught.value.code == 2
    assert "required: --test" in capsys.readouterr().err
    assert files(project) == []


@pytest.mark.parametrize(
    ("options", "message"),
    [
        (["--test", " "], "commands.test is required"),
        (["--test", "npm test", "--name", ""], "project.name is required"),
        (["--test", "bad \udcff"], "characters that UTF-8 can't store"),
    ],
)
def test_unusable_text_writes_nothing(project, capsys, options, message):
    assert main(["init", str(project), *options]) == 1
    assert message in capsys.readouterr().err
    assert files(project) == []


def test_missing_folder_is_not_created(tmp_path, capsys):
    folder = tmp_path / "typo"
    assert main(["init", str(folder), "--test", "npm test"]) == 1
    assert f"no folder at {folder}" in capsys.readouterr().err
    assert not folder.exists()


def test_a_file_instead_of_a_folder_is_an_error(tmp_path, capsys):
    path = tmp_path / "app.txt"
    path.write_text("hello")
    assert main(["init", str(path), "--test", "npm test"]) == 1
    assert "can't write" in capsys.readouterr().err
    assert path.read_text() == "hello"


def test_readme_shows_the_command():
    readme = Path(__file__).parent.parent / "docs" / "commands.md"
    text = readme.read_text(encoding="utf-8")
    section = text.split("## Connecting a project\n")[1].split("\n## ")[0]
    assert 'factory init path/to/project --test "npm test"' in section
