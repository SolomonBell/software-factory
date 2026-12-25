import re
import shutil
import subprocess
import sys
import textwrap
from pathlib import Path

import pytest
from conftest import commit, git
from test_new import make_venv, run

from software_factory import install
from software_factory.cli import main
from software_factory.settings import load

REPO = Path(__file__).parents[1]
CHECKS = REPO / "src" / "software_factory" / "checks.yml"
FORM = ".github/ISSUE_TEMPLATE/task.yml"
WORKFLOW = ".github/workflows/factory.yml"


def originals():
    """What must be copied, read from this repo without the code under test."""
    paths = [
        path
        for folder in ("agents", "skills")
        for path in (REPO / ".claude" / folder).rglob("*")
        if path.is_file()
    ]
    copies = {path.relative_to(REPO).as_posix(): path.read_bytes() for path in paths}
    assert ".claude/agents/builder.md" in copies
    assert ".claude/skills/take-pictures/shoot.js" in copies
    form = (REPO / FORM).read_bytes()
    return copies | {FORM: form, WORKFLOW: CHECKS.read_bytes()}


def tree(root):
    """Every path outside .git, with the content of the files."""
    return {
        path.relative_to(root).as_posix(): path.read_bytes() if path.is_file() else None
        for path in root.rglob("*")
        if ".git" not in path.relative_to(root).parts
    }


def files(root):
    return {name: content for name, content in tree(root).items() if content}


def start(root, *options):
    return main(["install", str(root), "--test", "npm test", *options])


def test_copies_every_file_and_writes_the_settings(repo, tmp_path_factory, capsys):
    other = tmp_path_factory.mktemp("other")
    main(["init", str(other), "--test", "npm test", "--name", "shop"])
    capsys.readouterr()
    assert start(repo, "--name", "shop") == 0
    settings = (other / "factory.toml").read_bytes()
    expected = originals() | {"factory.toml": settings}
    assert files(repo) == expected | {"README.md": b"hello\n"}
    out = capsys.readouterr().out
    assert out.startswith(f"Wrote {len(expected)} files in {repo}:\n")
    assert all(f"\n  {name}\n" in out for name in expected)


def test_the_new_repo_passes_check(repo, capsys):
    assert start(repo) == 0
    assert main(["check", str(repo)]) == 0
    assert f"{repo.name}: settings are valid" in capsys.readouterr().out
    assert load(repo).test == "npm test"


def test_works_after_pip_install(repo, tmp_path_factory):
    """Slow, and needs internet: it installs the factory from a copy."""
    source = tmp_path_factory.mktemp("source")
    for name in ("pyproject.toml", "README.md"):
        shutil.copy(REPO / name, source)
    skip = shutil.ignore_patterns("*.egg-info", "__pycache__")
    for name in ("src", ".claude", ".github/ISSUE_TEMPLATE"):
        shutil.copytree(REPO / name, source / name, ignore=skip)
    factory = make_venv(tmp_path_factory.mktemp("venv") / "factory")
    run("pip install .", source, factory)
    shutil.rmtree(source)

    run('factory install . --test "npm test"', repo, factory)
    installed = files(repo)
    assert installed.pop("README.md") == b"hello\n"
    assert load(repo).test == "npm test"
    del installed["factory.toml"]
    assert installed == originals()
    assert "settings are valid" in run("factory check", repo, factory)
    again = run('factory install . --test "npm test"', repo, factory)
    assert "nothing was changed" in again


def test_all_files_with_other_content_are_listed_and_nothing_changes(repo, capsys):
    for name in (".claude/agents/builder.md", WORKFLOW):
        (repo / name).parent.mkdir(parents=True)
        (repo / name).write_text("mine\n")
    before = tree(repo)
    assert start(repo) == 1
    assert tree(repo) == before
    shown = capsys.readouterr()
    assert shown.out == ""
    assert shown.err == (
        "error: .claude/agents/builder.md is already there with other content\n"
        f"error: {WORKFLOW} is already there with other content\n"
        "error: nothing was changed\n"
    )


def test_other_settings_are_a_clash_too(repo, capsys):
    assert start(repo) == 0
    before = tree(repo)
    assert main(["install", str(repo), "--test", "pytest"]) == 1
    assert tree(repo) == before
    assert "factory.toml is already there with other" in capsys.readouterr().err


def test_a_file_in_place_of_a_folder_is_a_clash(repo, capsys):
    (repo / ".claude").write_text("mine")
    before = tree(repo)
    assert start(repo) == 1
    assert tree(repo) == before
    message = "error: .claude is in the way, because it is not a folder\n"
    assert capsys.readouterr().err.count(message) == 1


def test_a_linked_folder_is_a_clash(repo, tmp_path_factory, capsys):
    outside = tmp_path_factory.mktemp("outside")
    (repo / ".github").symlink_to(outside)
    assert start(repo) == 1
    assert list(outside.iterdir()) == []
    assert not (repo / "factory.toml").exists()
    assert ".github is in the way" in capsys.readouterr().err


def test_a_folder_or_broken_link_in_place_of_a_file_is_a_clash(repo, capsys):
    (repo / "factory.toml").mkdir()
    (repo / FORM).parent.mkdir(parents=True)
    (repo / FORM).symlink_to(repo / "gone")
    before = tree(repo)
    assert start(repo) == 1
    assert tree(repo) == before
    error = capsys.readouterr().err
    assert "factory.toml is already there, but is not a file" in error
    assert f"{FORM} is already there, but is not a file" in error


def test_a_failed_write_leaves_nothing_behind(repo, capsys, monkeypatch):
    before = tree(repo)
    real = Path.open

    def refuse(path, *args, **kwargs):
        if path == repo / WORKFLOW:
            raise OSError(28, "No space left on device")
        return real(path, *args, **kwargs)

    monkeypatch.setattr(Path, "open", refuse)
    assert start(repo) == 1
    assert tree(repo) == before
    message = f"can't write {WORKFLOW}: No space left on device"
    assert message in capsys.readouterr().err


def test_again_changes_nothing_and_says_so(repo, capsys):
    assert start(repo) == 0
    before = tree(repo)
    times = {path: path.stat().st_mtime_ns for path in repo.rglob("*")}
    capsys.readouterr()
    assert start(repo) == 0
    assert tree(repo) == before
    assert {path: path.stat().st_mtime_ns for path in repo.rglob("*")} == times
    out = capsys.readouterr().out
    assert f"{repo} already has everything, so nothing was changed." in out
    assert "Wrote" not in out


def test_other_line_endings_are_the_same_content(repo, capsys):
    assert start(repo) == 0
    path = repo / ".claude" / "agents" / "builder.md"
    windows = path.read_bytes().replace(b"\n", b"\r\n")
    path.write_bytes(windows)
    assert start(repo) == 0
    assert path.read_bytes() == windows
    assert "nothing was changed" in capsys.readouterr().out


def test_only_missing_files_are_added(repo, capsys):
    assert start(repo) == 0
    before = tree(repo)
    (repo / FORM).unlink()
    capsys.readouterr()
    assert start(repo) == 0
    assert tree(repo) == before
    assert f"Wrote 1 file in {repo}:\n  {FORM}\n\n" in capsys.readouterr().out


def test_ends_with_what_is_left_to_do(repo, capsys):
    for _ in range(2):
        assert start(repo) == 0
        last = capsys.readouterr().out.split("\n\n")[-1]
        assert last.startswith("What you still have to do")
        steps = re.findall(r"^  \d\. (.+)$", last, re.MULTILINE)
        assert len(steps) == 6
        for word in (
            *("FACTORY_TOKEN", "push", "ready, needs-owner, pause and idea"),
            *("require pull requests", "schedule.toml", "claude.ai", "credits off"),
        ):
            assert any(word in step for step in steps), word


def test_never_commits_or_stages(repo):
    def state():
        head = (repo / ".git" / "logs" / "HEAD").read_bytes()
        return head, (repo / ".git" / "index").read_bytes()

    before = state()
    assert start(repo) == 0
    assert state() == before


def test_never_runs_another_program(repo, monkeypatch):
    def refuse(*args, **kwargs):
        raise AssertionError("no program may be started")

    monkeypatch.setattr(subprocess, "Popen", refuse)
    assert start(repo) == 0


def test_a_folder_without_git_is_refused(tmp_path, capsys):
    assert start(tmp_path) == 1
    assert list(tmp_path.iterdir()) == []
    assert "is not the main folder of a git repo" in capsys.readouterr().err


def test_a_missing_folder_is_not_created(tmp_path, capsys):
    assert start(tmp_path / "typo") == 1
    assert list(tmp_path.iterdir()) == []
    assert f"no folder at {tmp_path / 'typo'}" in capsys.readouterr().err


def test_an_empty_test_command_writes_nothing(repo, capsys):
    before = tree(repo)
    assert main(["install", str(repo), "--test", " "]) == 1
    assert tree(repo) == before
    assert "commands.test is required" in capsys.readouterr().err


def workflow_script():
    """The Python that the workflow runs, cut out of the YAML."""
    text = CHECKS.read_text(encoding="utf-8")
    after = text.split("shell: python\n        run: |\n")[1]
    return textwrap.dedent(after.split("\n      - ")[0])


@pytest.mark.parametrize(
    ("setup", "test", "passes", "tested"),
    [
        (None, "echo ran> tested", True, True),
        ("echo ran> ready", "echo ran> tested", True, True),
        (None, "echo ran> tested && exit 3", False, True),
        ("exit 3", "echo ran> tested", False, False),
    ],
)
def test_workflow_runs_the_commands_of_the_project(
    tmp_path, setup, test, passes, tested
):
    lines = ["[commands]", f"test = '{test}'"]
    lines += [f"setup = '{setup}'"] if setup else []
    (tmp_path / "factory.toml").write_text("\n".join(lines))
    done = subprocess.run([sys.executable, "-c", workflow_script()], cwd=tmp_path)
    assert (done.returncode == 0) == passes
    assert (tmp_path / "tested").exists() == tested
    assert (tmp_path / "ready").exists() == (passes and setup is not None)


def test_workflow_runs_every_factory_check():
    text = CHECKS.read_text(encoding="utf-8")
    assert "\n  factory:\n    name: factory\n" in text
    assert "repository: SolomonBell/software-factory\n" in text
    assert "token: ${{ secrets.FACTORY_TOKEN || github.token }}\n" in text
    assert "- run: factory check\n" in text
    assert "- run: factory secrets --base origin/main\n" in text
    only_for_agents = (
        "        if: startsWith(github.head_ref, 'claude/factory-')\n"
        "        run: factory changes --base origin/main\n"
    )
    assert only_for_agents in text


def test_installed_files_pass_the_factory_checks(repo):
    """The commands that the workflow runs, on a repo that has just installed it."""
    assert start(repo) == 0
    git(repo, "add", ".")
    git(repo, "commit", "--quiet", "-m", "Install the factory")
    assert main(["secrets", str(repo), "--base", "main"]) == 0
    git(repo, "branch", "--force", "main", "work")
    commit(repo, "app.js", "1\n")
    assert main(["changes", str(repo), "--base", "main"]) == 0
    commit(repo, WORKFLOW, "name: nothing\n")
    assert main(["changes", str(repo), "--base", "main"]) == 1


def test_docs_explain_the_command():
    text = (REPO / "docs" / "install.md").read_text(encoding="utf-8")
    assert '\nfactory install path/to/project --test "npm test"\n' in text
    assert "**No run has been tested in another repo yet.**" in text
    assert "nothing is changed at all" in text
    for label in ("ready", "needs-owner", "pause", "idea"):
        assert f"`{label}`" in text
    for word in ("`FACTORY_TOKEN`", "`schedule.toml`", "usage credits", "/run-queue"):
        assert word in text


def test_docs_explain_every_step_of_the_list():
    text = (REPO / "docs" / "install.md").read_text(encoding="utf-8")
    section = text.split("## 2. Finish the setup\n")[1].split("\n## ")[0]
    explained = re.findall(r"^\d\. \*\*", section, re.MULTILINE)
    assert len(explained) == len(re.findall(r"^  \d\. ", install.TO_DO, re.MULTILINE))


def test_readme_links_to_the_guide():
    text = (REPO / "docs" / "commands.md").read_text(encoding="utf-8")
    section = text.split("## Connecting a project\n")[1].split("\n## ")[0]
    assert "(install.md)" in section
