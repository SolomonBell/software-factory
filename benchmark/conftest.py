"""Helpers for the hidden checks. They only use the factory command from outside."""

import json
import os
import subprocess
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

LOG = "claude/factory-log"


@pytest.fixture
def project():
    """The finished project that is being scored."""
    return Path(os.environ["BENCHMARK_PROJECT"])


@pytest.fixture
def factory(tmp_path):
    """Runs the factory command in tmp_path, or in the folder given as cwd."""

    def run(*args, cwd=tmp_path, stdin="", **env):
        return subprocess.run(
            [os.environ["BENCHMARK_FACTORY"], *map(str, args)],
            cwd=cwd,
            input=stdin.encode(),
            capture_output=True,
            env=os.environ | env,
            timeout=300,
        )

    return run


@pytest.fixture
def repo(tmp_path):
    """A git repo with an origin, for commands that use the run log."""
    folder, origin = tmp_path / "repo", tmp_path / "origin.git"
    git(tmp_path, "init", "--quiet", "--bare", origin)
    git(tmp_path, "init", "--quiet", "--initial-branch=main", folder)
    git(folder, "config", "user.name", "Check")
    git(folder, "config", "user.email", "check@example.com")
    git(folder, "commit", "--quiet", "--allow-empty", "-m", "Start")
    git(folder, "remote", "add", "origin", origin)
    git(folder, "push", "--quiet", "origin", "main")
    return folder


def git(folder, *args):
    subprocess.run(["git", *map(str, args)], cwd=folder, check=True, timeout=60)


def write_log(repo, entries):
    """Each entry is (time, run, event, task)."""
    lines = [
        json.dumps({"at": at.isoformat(), "run": run, "event": event, "task": task})
        for at, run, event, task in entries
    ]
    git(repo, "checkout", "--quiet", "--orphan", "log")
    (repo / "log.jsonl").write_text("\n".join(lines) + "\n")
    git(repo, "add", "log.jsonl")
    git(repo, "commit", "--quiet", "-m", "Log")
    git(repo, "push", "--quiet", "origin", f"HEAD:{LOG}")
    git(repo, "checkout", "--quiet", "--force", "main")


def ago(**time):
    return datetime.now(UTC) - timedelta(**time)


def output(result):
    """The printed text of a command that must succeed."""
    assert result.returncode == 0, result.stderr.decode()
    return result.stdout.decode()


def refusal(result):
    """The error of a command that must fail, without a Python crash."""
    error = result.stderr.decode()
    assert result.returncode != 0
    assert error.strip()
    assert "Traceback" not in error
    return error
