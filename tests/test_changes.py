import pytest
from conftest import commit, git

from software_factory import init
from software_factory.changes import protected_changes
from software_factory.cli import main
from software_factory.settings import SettingsError

RULES = """
[project]
name = "app"
[commands]
test = "pytest"
[rules]
protected_paths = ["factory.toml", "safe/**"]
"""


@pytest.fixture
def project(repo):
    git(repo, "checkout", "--quiet", "main")
    commit(repo, "factory.toml", RULES)
    commit(repo, "safe/rules.md", "be careful\n")
    git(repo, "checkout", "--quiet", "-B", "work")
    return repo


def test_ordinary_changes_pass(project):
    commit(project, "app.py", "x = 1\n")
    assert protected_changes(project, "main") == []


def test_protected_change_is_listed(project):
    commit(project, "safe/rules.md", "be reckless\n")
    assert protected_changes(project, "main") == ["safe/rules.md"]


def test_a_branch_cannot_loosen_its_own_rules(project):
    commit(project, "factory.toml", RULES.replace('"factory.toml", "safe/**"', ""))
    commit(project, "safe/rules.md", "be reckless\n")
    assert protected_changes(project, "main") == ["factory.toml", "safe/rules.md"]


def test_moving_a_protected_file_out_is_caught(project):
    git(project, "mv", "safe/rules.md", "rules.md")
    git(project, "commit", "--quiet", "-m", "Move the rules")
    assert protected_changes(project, "main") == ["safe/rules.md"]


def test_a_protected_name_with_other_letters_is_caught(project):
    commit(project, "safe/r\u00e8gles.md", "be reckless\n")
    assert protected_changes(project, "main") == ["safe/r\u00e8gles.md"]


def test_newer_changes_on_main_are_not_blamed_on_the_branch(project):
    commit(project, "app.py", "x = 1\n")
    git(project, "checkout", "--quiet", "main")
    commit(project, "safe/rules.md", "be very careful\n")
    git(project, "checkout", "--quiet", "work")
    assert protected_changes(project, "main") == []


def test_broken_rules_on_main_are_an_error(repo):
    git(repo, "checkout", "--quiet", "main")
    commit(repo, "factory.toml", "[project")
    git(repo, "checkout", "--quiet", "-B", "work")
    with pytest.raises(SettingsError):
        protected_changes(repo, "main")


def test_command_fails_on_a_protected_change(project, capsys):
    commit(project, "safe/rules.md", "be reckless\n")
    assert main(["changes", str(project), "--base", "main"]) == 1
    assert capsys.readouterr().err == "error: protected file changed: safe/rules.md\n"


def test_command_fails_when_main_has_no_settings(repo, capsys):
    assert main(["changes", str(repo), "--base", "main"]) == 1
    assert "nothing was checked" in capsys.readouterr().err


@pytest.fixture
def initialized(repo):
    """A project whose main has the settings of a new project, and some rules."""
    git(repo, "checkout", "--quiet", "main")
    commit(repo, "factory.toml", init.render(repo, "npm test").decode())
    commit(repo, ".claude/agents/builder.md", "be careful\n")
    git(repo, "checkout", "--quiet", "-B", "work")
    return repo


@pytest.mark.parametrize(
    ("path", "on_main"),
    [
        (".claude/agents/builder.md", False),
        ("CLAUDE.md", False),
        ("app/CLAUDE.md", True),
        (".mcp.json", False),
        ("schedule.toml", False),
        ("schedule.toml", True),
    ],
)
def test_new_settings_protect_the_agents_rules(initialized, capsys, path, on_main):
    if on_main:
        git(initialized, "checkout", "--quiet", "main")
        commit(initialized, path, "tasks_per_night = 1\n")
        git(initialized, "checkout", "--quiet", "-B", "work")
    commit(initialized, "app.js", "1\n")
    assert main(["changes", str(initialized), "--base", "main"]) == 0
    commit(initialized, path, "do anything\n")
    capsys.readouterr()
    assert main(["changes", str(initialized), "--base", "main"]) == 1
    assert capsys.readouterr().err == f"error: protected file changed: {path}\n"
