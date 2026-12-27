"""The two safety checks must not depend on a file that agents may change."""

import subprocess
import sys
from pathlib import Path

import pytest
from conftest import commit, git

from software_factory import guard, settings

REPO = Path(__file__).parent.parent
RULES = """
[project]
name = "app"
[commands]
test = "pytest"
[rules]
protected_paths = ["safe/**"]
"""


@pytest.fixture
def project(repo, monkeypatch):
    git(repo, "checkout", "--quiet", "main")
    commit(repo, "factory.toml", RULES)
    git(repo, "checkout", "--quiet", "-B", "work")
    monkeypatch.chdir(repo)
    return repo


def test_clean_work_passes(project, capsys):
    commit(project, "app.py", "x = 1\n")
    assert guard.main(["secrets", "--base", "main"]) == 0
    assert guard.main(["changes", "--base", "main"]) == 0
    assert capsys.readouterr().out == (
        "no passwords or keys found\nno protected files changed\n"
    )


def test_problems_fail(project, capsys):
    commit(project, "safe/rules.md", "AKIA" + "A1B2" * 4)
    assert guard.main(["secrets", "--base", "main"]) == 1
    assert "AWS key at safe/rules.md:1" in capsys.readouterr().err
    assert guard.main(["changes", "--base", "main"]) == 1
    err = capsys.readouterr().err
    assert err == "error: protected file changed: safe/rules.md\n"


def as_github_does(root, check):
    """Run a check as its own program, because GitHub only sees how that ends."""
    command = [sys.executable, "-I", "-m", "software_factory.guard", check]
    return subprocess.run(
        [*command, "--base", "main"], cwd=root, capture_output=True, text=True
    )


@pytest.mark.parametrize("check", guard.CHECKS)
def test_the_program_that_github_starts_ends_with_the_result(project, check):
    commit(project, "app.py", "x = 1\n")
    clean = as_github_does(project, check)
    assert (clean.returncode, clean.stderr) == (0, "")
    commit(project, "safe/rules.md", "AKIA" + "A1B2" * 4)
    bad = as_github_does(project, check)
    assert (bad.returncode, bad.stdout) == (1, "")
    assert "safe/rules.md" in bad.stderr


def test_broken_rules_on_main_are_not_taken_for_no_rules(project, capsys):
    git(project, "checkout", "--quiet", "main")
    commit(project, "factory.toml", "[project")
    git(project, "checkout", "--quiet", "-B", "work")
    assert guard.main(["changes", "--base", "main"]) == 1
    out, err = capsys.readouterr()
    assert "factory.toml is not valid TOML" in err
    assert out == ""


@pytest.mark.parametrize("base", ["nowhere", ""])
@pytest.mark.parametrize("check", guard.CHECKS)
def test_a_check_that_could_not_run_fails(project, capsys, check, base):
    assert guard.main([check, "--base", base]) == 1
    assert "nothing was checked" in capsys.readouterr().err


def test_everything_that_the_checks_use_is_protected():
    code = (
        "import sys, software_factory.guard; print(*(m.__file__ for n, m in "
        "sys.modules.items() if n.startswith('software_factory') and m.__file__))"
    )
    used = subprocess.check_output([sys.executable, "-c", code], text=True).split()
    names = {Path(name).name for name in used}
    assert {"guard.py", "changes.py", "secrets.py", "settings.py"} <= names
    rules = settings.load(REPO)
    assert all(rules.protects(f"src/software_factory/{name}") for name in names)


@pytest.mark.parametrize(
    "path", [".github/workflows/tests.yml", "src/software_factory/checks.yml"]
)
def test_github_uses_only_the_protected_checks(path):
    assert settings.load(REPO).protects(path)
    text = (REPO / path).read_text()
    for check in guard.CHECKS:
        assert f'/python" -I -m software_factory.guard {check} --base' in text
        assert f'/factory" {check}' not in text
