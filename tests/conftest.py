import re
import subprocess
from pathlib import Path

import pytest

GUIDE = Path(__file__).parents[1] / "docs" / "commands.md"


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


def guide_headings():
    """The guide's text, and the start, level and title of its headings.

    A line in a code block is no heading, even if it starts with #.
    """
    text = GUIDE.read_text(encoding="utf-8")
    prose = re.sub(
        r"^```.*?^```$",
        lambda block: re.sub(r"[^\n]", " ", block[0]),
        text,
        flags=re.MULTILINE | re.DOTALL,
    )
    found = re.finditer(r"^(##|###) (.+)$", prose, re.MULTILINE)
    return text, [(each.start(), each[1], each[2]) for each in found]


def guide_part(name):
    """The part of the commands guide about one command, such as "report"."""
    text, headings = guide_headings()
    ends = [start for start, _, _ in headings[1:]] + [len(text)]
    parts = [
        text[start:end]
        for (start, level, title), end in zip(headings, ends, strict=True)
        if (level, title) == ("###", f"`factory {name}`")
    ]
    assert len(parts) == 1, f"{len(parts)} parts about factory {name}"
    return parts[0]


def git(root, *args):
    subprocess.run(["git", *args], cwd=root, check=True, capture_output=True)


def commit(root, name, text):
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)
    git(root, "add", "--force", name)
    git(root, "commit", "--quiet", "-m", f"Change {name}")
