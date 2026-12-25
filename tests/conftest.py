import subprocess

import pytest


@pytest.fixture
def repo(tmp_path):
    """A git repo with one commit on main, checked out on a branch called work."""
    git(tmp_path, "init", "--quiet", "--initial-branch=main")
    git(tmp_path, "config", "user.name", "Test")
    git(tmp_path, "config", "user.email", "test@example.com")
    git(tmp_path, "config", "commit.gpgsign", "false")
    commit(tmp_path, "README.md", "hello\n")
    git(tmp_path, "checkout", "--quiet", "-b", "work")
    return tmp_path


@pytest.fixture
def online(repo, tmp_path_factory):
    """The repo above, with a stand-in for GitHub as its origin."""
    github = tmp_path_factory.mktemp("github")
    git(github, "init", "--quiet", "--bare")
    git(repo, "remote", "add", "origin", str(github))
    return repo


def git(root, *args):
    subprocess.run(["git", *args], cwd=root, check=True, capture_output=True)


def commit(root, name, text):
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)
    git(root, "add", "--force", name)
    git(root, "commit", "--quiet", "-m", f"Change {name}")
