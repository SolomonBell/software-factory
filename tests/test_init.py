import re
from pathlib import Path

import pytest

from software_factory.init import render
from software_factory.settings import SettingsError, loads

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


def text(*args, **options):
    return render(Path("my-app"), *args, **options).decode("utf-8")


def test_the_name_is_the_folder_unless_another_is_given():
    assert loads(text("npm test")).name == "my-app"
    assert loads(text("npm test", "shop")).name == "shop"


def test_protects_the_settings_and_github_files():
    created = loads(text("npm test"))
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
    page = docs.read_text(encoding="utf-8")
    section = page.split("## Connecting a project\n")[1].split("\n## ")[0]
    example = loads(section.split("```toml\n")[1].split("```")[0])
    assert set(NEW_RULES) <= set(example.protected_paths)


@pytest.mark.parametrize(
    "setting",
    ["name", "priority", "setup", "test", "protected_paths", "style", "lessons"],
)
def test_each_setting_has_a_comment_above_it(setting):
    # Setup is only an example, so its own line is a comment too.
    comment = rf"^# \w.*\n(# )?{setting} = "
    assert re.search(comment, text("npm test"), re.MULTILINE)


def test_setup_is_not_guessed():
    assert loads(text("npm test")).setup is None


@pytest.mark.parametrize("value", ['pip install -e ".[dev]"', *TRICKY])
def test_given_setup_is_written_and_kept(value):
    created = text("npm test", setup=value)
    assert loads(created).setup == value
    assert "Remove the #" not in created


@pytest.mark.parametrize("value", TRICKY)
def test_tricky_text_is_kept(value):
    created = loads(text(value, value))
    assert (created.name, created.test) == (value, value)


def test_folder_name_with_a_quote_is_kept():
    assert loads(render(Path("sam's app"), "npm test").decode()).name == "sam's app"


@pytest.mark.parametrize(
    ("options", "message"),
    [
        ([" "], "commands.test is required"),
        (["npm test", ""], "project.name is required"),
        (["bad \udcff"], "characters that UTF-8 can't store"),
    ],
)
def test_unusable_text_is_refused(options, message):
    with pytest.raises(SettingsError, match=message):
        text(*options)
