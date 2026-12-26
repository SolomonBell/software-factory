import subprocess

import pytest
from conftest import commit, git

from software_factory.cli import main


def read(root, *args):
    done = subprocess.run(["git", *args], cwd=root, check=True, capture_output=True)
    return done.stdout.decode().strip()


@pytest.fixture
def work(online):
    git(online, "push", "--quiet", "origin", "main")
    git(online, "fetch", "--quiet", "origin")
    commit(online, "app.py", "print(1)\n")
    git(online, "push", "--quiet", "origin", "work")
    return online


@pytest.fixture
def copied(work, tmp_path_factory, capsys):
    """The path of a copy for the reviewer, and its commit."""
    folder = tmp_path_factory.mktemp("review") / "copy"
    assert main(["copy", str(folder), str(work)]) == 0
    first, second = capsys.readouterr().out.splitlines()
    assert first == f"Copied to {folder}"
    return folder, second.removeprefix("Commit: ")


def test_the_copy_has_the_work_and_what_to_compare_it_with(work, copied):
    folder, head = copied
    assert head == read(work, "rev-parse", "HEAD") == read(folder, "rev-parse", "HEAD")
    assert (folder / "app.py").read_text() == "print(1)\n"
    assert read(folder, "branch", "--show-current") == "work"
    assert read(folder, "diff", "--name-only", "origin/main...HEAD") == "app.py"


def test_the_copy_cant_reach_github(copied):
    assert read(copied[0], "remote") == ""


def test_what_happens_in_the_copy_changes_nothing(work, copied, capsys):
    folder, head = copied
    git(folder, "config", "user.name", "Test")
    git(folder, "config", "user.email", "test@example.com")
    commit(folder, "app.py", "print(2)\n")
    assert main(["unchanged", head, str(work)]) == 0
    assert "still what was reviewed" in capsys.readouterr().out


def new_commit(root):
    commit(root, "app.py", "print(2)\n")


def push_something_else(root):
    git(root, "commit", "--quiet", "--allow-empty", "-m", "More")
    git(root, "push", "--quiet", "origin", "work")
    git(root, "reset", "--quiet", "--hard", "HEAD^")


@pytest.mark.parametrize(
    ("change", "problem"),
    [
        (new_commit, "the work is now commit"),
        (lambda root: (root / "app.py").write_text(""), "not committed"),
        (lambda root: (root / "new.py").write_text(""), "not committed"),
        (push_something_else, "work on GitHub is at"),
        (lambda root: git(root, "checkout", "--detach"), "no branch"),
    ],
)
def test_a_change_during_the_review_is_found(work, copied, capsys, change, problem):
    change(work)
    assert main(["unchanged", copied[1], str(work)]) == 1
    assert problem in capsys.readouterr().err


def test_work_that_is_not_on_github_yet_is_fine(online, tmp_path_factory, capsys):
    folder = tmp_path_factory.mktemp("review") / "copy"
    assert main(["copy", str(folder), str(online)]) == 0
    head = read(online, "rev-parse", "HEAD")
    assert main(["unchanged", head, str(online)]) == 0


def test_no_copy_of_unfinished_work_or_over_other_files(work, tmp_path_factory, capsys):
    folder = tmp_path_factory.mktemp("review")
    assert main(["copy", str(folder), str(work)]) == 1
    assert "exists already" in capsys.readouterr().err
    (work / "new.py").write_text("")
    assert main(["copy", str(folder / "copy"), str(work)]) == 1
    assert "not committed" in capsys.readouterr().err
    assert not (folder / "copy").exists()


def test_a_copy_from_a_worktree_and_a_shallow_clone(work, tmp_path_factory):
    folder = tmp_path_factory.mktemp("review")
    git(work, "worktree", "add", "--quiet", "-b", "other", str(folder / "tree"))
    assert main(["copy", str(folder / "a"), str(folder / "tree")]) == 0
    assert read(folder / "a", "branch", "--show-current") == "other"
    git(work, "clone", "--quiet", "--depth=1", f"file://{work}", str(folder / "small"))
    assert main(["copy", str(folder / "b"), str(folder / "small")]) == 0
    assert (folder / "b" / "app.py").exists()
