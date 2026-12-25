import os
import shutil
import subprocess
import sys

import pytest
from conftest import git, output, refusal

BUILDER = ".claude/agents/builder.md"
PLANNER = ".claude/agents/planner.md"
REVIEWER = ".claude/agents/reviewer.md"
TESTER = ".claude/agents/tester.md"
GONE = ".claude/agents/helper.md"


@pytest.fixture(scope="session")
def older(tmp_path_factory):
    """The command of a factory from before: other agents, and one it lacks."""
    place = tmp_path_factory.mktemp("older")
    source = place / "source"
    ignored = shutil.ignore_patterns(".git", "build", "*.egg-info")
    shutil.copytree(os.environ["BENCHMARK_PROJECT"], source, ignore=ignored)
    for name in (BUILDER, PLANNER, REVIEWER):
        with (source / name).open("a") as file:
            file.write("\nAn older sentence.\n")
    (source / GONE).write_text("---\nname: helper\n---\n\nHelp.\n")
    (source / TESTER).unlink()
    subprocess.run([sys.executable, "-m", "venv", place / "env"], check=True)
    pip = [place / "env" / "bin" / "pip", "install", "--quiet", source]
    subprocess.run(pip, check=True, timeout=300)
    return place / "env" / "bin" / "factory"


@pytest.fixture
def installed(repo, older):
    """A project where the older factory was installed."""
    subprocess.run([older, "install", repo, "--test", "true"], check=True)
    return repo


@pytest.fixture
def update(factory, installed):
    return lambda: factory("install", installed, "--update")


def tree(root):
    """Every file, folder and link, but not what git keeps for itself."""
    found = {}
    for path in root.rglob("*"):
        name = path.relative_to(root).as_posix()
        if name == ".git" or name.startswith(".git/"):
            continue
        if path.is_symlink():
            found[name] = os.readlink(path)
        else:
            found[name] = path.read_bytes() if path.is_file() else None
    return found


def new(project, name):
    return (project / name).read_bytes()


def record(root):
    """The list of written files: a small file in .claude/ that names them all."""
    (found,) = [
        path
        for path in (root / ".claude").rglob("*")
        if path.is_file()
        and all(name.split("/")[-1] in path.read_text() for name in (BUILDER, GONE))
    ]
    return found


def test_replaces_and_adds(installed, update, project):
    before = tree(installed)
    said = output(update())
    after = tree(installed)
    for name in (BUILDER, PLANNER, REVIEWER, TESTER):
        assert after[name] == new(project, name)
        assert name in said
    changed = {name for name in after if after[name] != before.get(name)}
    record_name = record(installed).relative_to(installed).as_posix()
    assert changed == {BUILDER, PLANNER, REVIEWER, TESTER, record_name}


def test_again_changes_nothing(installed, update):
    output(update())
    before = tree(installed)
    times = {p: p.stat().st_mtime_ns for p in installed.rglob("*")}
    output(update())
    assert tree(installed) == before
    assert {p: p.stat().st_mtime_ns for p in installed.rglob("*")} == times


def test_the_next_update_works_too(installed, update, factory, older, project):
    """Back to the older files, and then to the new ones again."""
    output(update())
    result = subprocess.run([older, "install", installed, "--update"])
    assert result.returncode == 0
    assert b"An older sentence." in (installed / BUILDER).read_bytes()
    output(update())
    assert (installed / BUILDER).read_bytes() == new(project, BUILDER)


def test_changes_of_the_owner_are_kept(installed, update, project):
    (installed / BUILDER).write_text("mine\n")
    (installed / TESTER).write_text("also mine\n")
    for _ in range(2):
        said = output(update())
        assert (installed / BUILDER).read_text() == "mine\n"
        assert (installed / TESTER).read_text() == "also mine\n"
        assert BUILDER in said
        assert TESTER in said
    assert (installed / PLANNER).read_bytes() == new(project, PLANNER)


def test_a_link_is_left_alone(installed, update, tmp_path):
    outside = tmp_path / "outside.md"
    outside.write_bytes((installed / BUILDER).read_bytes())
    before = outside.read_bytes()
    (installed / BUILDER).unlink()
    (installed / BUILDER).symlink_to(outside)
    assert BUILDER in output(update())
    assert (installed / BUILDER).is_symlink()
    assert outside.read_bytes() == before


def test_deleted_files_stay_deleted(installed, update):
    (installed / PLANNER).unlink()
    for _ in range(2):
        assert PLANNER in output(update())
        assert not (installed / PLANNER).exists()


def test_files_the_factory_dropped_are_only_listed(installed, update):
    before = (installed / GONE).read_bytes()
    assert GONE in output(update())
    assert (installed / GONE).read_bytes() == before


@pytest.mark.parametrize("text", ["# mine\nnot [ valid", None])
def test_the_settings_are_never_changed(installed, update, project, text):
    path = installed / "factory.toml"
    path.write_text(text) if text else path.unlink()
    output(update())
    assert (path.read_text() if path.exists() else None) == text
    assert (installed / BUILDER).read_bytes() == new(project, BUILDER)


@pytest.mark.parametrize("damage", [None, b"", b"{", b"[]", b"\xff\xfe"])
def test_without_a_good_list(installed, update, damage):
    path = record(installed)
    path.unlink() if damage is None else path.write_bytes(damage)
    before = tree(installed)
    result = update()
    assert refusal(result) and result.returncode == 1
    assert tree(installed) == before


def test_a_full_disk_puts_everything_back(installed, project, tmp_path):
    """No file may get bigger than a limit, so a bigger one fails when it is written."""
    size = max(len(new(project, name)) for name in (BUILDER, PLANNER, REVIEWER))
    before = tree(installed)
    outcomes = set()
    for limit in range(1, size // 1024 + 2):
        program = f'ulimit -f {limit}; exec "$0" "$@"'
        command = [os.environ["BENCHMARK_FACTORY"], "install", installed, "--update"]
        result = subprocess.run(["bash", "-c", program, *command], capture_output=True)
        outcomes.add(result.returncode)
        if result.returncode == 0:
            break
        assert refusal(result) and result.returncode == 1
        assert tree(installed) == before
    assert 1 in outcomes


def test_a_folder_that_is_no_project(factory, tmp_path):
    assert refusal(factory("install", tmp_path / "gone", "--update"))
    assert not (tmp_path / "gone").exists()


def test_it_does_not_commit(installed, update):
    git(installed, "add", "--all")
    git(installed, "commit", "--quiet", "-m", "Install")
    show = ["git", "rev-parse", "HEAD"]
    before = subprocess.check_output(show, cwd=installed)
    output(update())
    assert subprocess.check_output(show, cwd=installed) == before
    staged = ["git", "diff", "--cached", "--name-only"]
    assert not subprocess.check_output(staged, cwd=installed)


def test_the_guide_explains_it(project):
    text = (project / "docs" / "install.md").read_text()
    assert "--update" in text
