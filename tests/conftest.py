import os
import re
import select
import shutil
import subprocess
import sys
import time
from pathlib import Path

import pytest

REPO = Path(__file__).parents[1]
GUIDE = REPO / "docs" / "commands.md"
SCRIPTS = "Scripts" if os.name == "nt" else "bin"
PATIENCE = 30  # Seconds. Only a test that fails waits this long.
STARTED = b"started\n"  # What a program writes in a pipe first.


@pytest.fixture(scope="session")
def copy_of(tmp_path_factory):
    """Gives a test its own copy of a folder that is slow to make.

    The first test that needs the folder has it made. Nobody works in that one, so no
    test can see what another one did.
    """
    made = {}

    def copy(make, target):
        # Git's files are read-only, so only root could copy over an older copy.
        assert not any(target.iterdir()), f"{target} is not empty"
        if make not in made:
            folder = tmp_path_factory.mktemp("original")
            make(folder)
            made[make] = folder
        shutil.copytree(made[make], target, symlinks=True, dirs_exist_ok=True)
        return target

    return copy


def make_repo(root):
    git(root, "init", "--quiet", "--initial-branch=main", "--template=")
    git(root, "config", "user.name", "Test")
    git(root, "config", "user.email", "test@example.com")
    git(root, "config", "commit.gpgsign", "false")
    git(root, "config", "maintenance.auto", "false")
    commit(root, "README.md", "hello\n")
    git(root, "checkout", "--quiet", "-b", "work")


@pytest.fixture
def repo(copy_of, tmp_path):
    """A git repo with one commit on main, checked out on a branch called work."""
    return copy_of(make_repo, tmp_path)


@pytest.fixture
def online(repo, tmp_path_factory):
    """The repo above, with a stand-in for GitHub as its origin."""
    github = tmp_path_factory.mktemp("github")
    git(github, "init", "--quiet", "--bare")
    git(repo, "remote", "add", "origin", str(github))
    return repo


def make_pushed(folder):
    """A repo in work, with its main pushed to a stand-in for GitHub next to it."""
    root, github = folder / "work", folder / "github"
    root.mkdir()
    github.mkdir()
    make_repo(root)
    git(github, "init", "--quiet", "--bare", "--template=")
    git(root, "remote", "add", "origin", str(github))
    git(root, "push", "--quiet", "origin", "main")
    git(root, "fetch", "--quiet", "origin")


def copy_pushed(copy_of, make, folder):
    """The path of the copied repo, which pushes to its own stand-in for GitHub."""
    copy_of(make, folder)
    git(folder / "work", "remote", "set-url", "origin", str(folder / "github"))
    return folder / "work"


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


class Pipe:
    """A named pipe. It shows when a program starts, and when all that hold it are gone.

    It never waits for ever, also if the program ends before it opens the pipe.
    """

    def __init__(self, path):
        os.mkfifo(path)
        self.path = path
        self.file = os.open(path, os.O_RDONLY | os.O_NONBLOCK)

    def wait_for_start(self):
        limit = time.monotonic() + PATIENCE
        text = b""
        # Python can write the word and the end of its line one after the other.
        while len(text) < len(STARTED) and (left := limit - time.monotonic()) > 0:
            if select.select([self.file], [], [], left)[0]:
                part = os.read(self.file, len(STARTED) - len(text))
                text += part
                if not part:  # Nobody has the pipe open at the moment.
                    time.sleep(0.01)
        assert text, f"no program wrote in the pipe within {PATIENCE} seconds"
        assert text == STARTED

    def rest(self):
        """What is still written until every program that could write is gone."""
        limit = time.monotonic() + PATIENCE
        text = b""
        while True:
            left = max(0, limit - time.monotonic())
            ready = select.select([self.file], [], [], left)[0]
            assert ready, f"a program still held the pipe after {PATIENCE} seconds"
            part = os.read(self.file, 1000)
            if not part:
                return text.decode()
            text += part


@pytest.fixture
def pipe(tmp_path_factory):
    pipe = Pipe(tmp_path_factory.mktemp("pipe") / "pipe")
    yield pipe
    os.close(pipe.file)


def once_started(monkeypatch, pipe):
    """Lets the time limit of the next program begin when it writes in this pipe."""
    started = []
    real = subprocess.Popen.wait

    def wait(process, timeout=None):
        if timeout is not None and not started:
            started.append(process)
            pipe.wait_for_start()
        return real(process, timeout)

    monkeypatch.setattr(subprocess.Popen, "wait", wait)


def make_venv(path):
    """Create a virtual environment, and return variables that activate it."""
    subprocess.run([sys.executable, "-m", "venv", path], check=True, timeout=120)
    env = {
        key: value
        for key, value in os.environ.items()
        # These could let the tests see this repo's code or settings.
        if key not in ("PYTHONPATH", "PYTHONHOME", "PYTEST_ADDOPTS")
    }
    env["PATH"] = f"{path / SCRIPTS}{os.pathsep}{env['PATH']}"
    env["VIRTUAL_ENV"] = str(path)
    return env


def run(command, folder, env):
    done = subprocess.run(
        command,
        shell=True,
        cwd=folder,
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        timeout=240,
    )
    assert done.returncode == 0, done.stdout
    return done.stdout


@pytest.fixture(scope="session")
def installed_factory(tmp_path_factory):
    """The factory, installed from a copy that is gone. Tests only run it."""
    source = tmp_path_factory.mktemp("source")
    for name in ("pyproject.toml", "README.md"):
        shutil.copy(REPO / name, source)
    skip = shutil.ignore_patterns("*.egg-info", "__pycache__")
    for name in ("src", ".claude", ".github/ISSUE_TEMPLATE"):
        shutil.copytree(REPO / name, source / name, ignore=skip)
    installed = make_venv(tmp_path_factory.mktemp("venv") / "factory")
    run("pip install .", source, installed)
    shutil.rmtree(source)
    return installed
