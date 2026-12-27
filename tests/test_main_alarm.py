"""The step on GitHub that finds changes on main without a tested pull request."""

import json
import os
import shutil
import subprocess
from pathlib import Path

import pytest

SCRIPT = Path(__file__).parents[1] / ".github/came_through_a_pull_request.sh"
HEAD = "b" * 40

pytestmark = pytest.mark.skipif(not shutil.which("jq"), reason="needs jq")

# Answers like `gh api PATH --jq FILTER`, from files.
GH = """#!/usr/bin/env bash
set -eu
case $2 in
  */pulls) file=pulls.json ;;
  */check-runs*) file=checks.json ;;
esac
jq -r "$4" "$ANSWERS/$file"
"""


@pytest.fixture
def main(tmp_path):
    """A repo with two commits, and GitHub's answers about the second one."""

    def git(*command):
        who = ["-c", "user.name=a", "-c", "user.email=a@example.com"]
        command = ["git", *who, *command]
        done = subprocess.run(
            command, cwd=tmp_path, check=True, capture_output=True, text=True
        )
        return done.stdout.strip()

    git("init", "-q")
    git("commit", "-q", "--allow-empty", "-m", "one")
    before = git("rev-parse", "HEAD")
    git("commit", "-q", "--allow-empty", "-m", "two")
    after = git("rev-parse", "HEAD")
    tools = tmp_path / "tools"
    tools.mkdir()
    (tools / "gh").write_text(GH, encoding="utf-8")
    (tools / "gh").chmod(0o755)

    def run(pulls, conclusions=("success",), swap=False, app="github-actions", at="09"):
        checks = [
            {
                "app": {"slug": app},
                "conclusion": one,
                "completed_at": f"2026-12-27T{at}:59:00Z",
            }
            for one in conclusions
        ]
        (tmp_path / "pulls.json").write_text(json.dumps(pulls))
        (tmp_path / "checks.json").write_text(json.dumps({"check_runs": checks}))
        path = f"{tools}{os.pathsep}{os.environ['PATH']}"
        answers = {"PATH": path, "ANSWERS": str(tmp_path), "GITHUB_REPOSITORY": "a/b"}
        ends = (after, before) if swap else (before, after)
        return subprocess.run(
            ["bash", str(SCRIPT), *ends],
            cwd=tmp_path,
            env=os.environ | answers,
            capture_output=True,
            text=True,
        )

    run.after = after
    return run


def pull(main, **changes):
    merged = {"merged_at": "2026-12-27T10:00:00Z", "merge_commit_sha": main.after}
    return merged | {"base": {"ref": "main"}, "head": {"sha": HEAD}} | changes


def test_a_merged_pull_request_with_passed_tests_is_fine(main):
    done = main([pull(main)], conclusions=("failure", "success"))
    assert (done.returncode, done.stdout) == (0, "")


@pytest.mark.parametrize(
    "changes",
    [
        None,
        {"merged_at": None},
        {"base": {"ref": "other"}},
        {"merge_commit_sha": "c" * 40},  # It was pushed, and is only part of a branch.
    ],
)
def test_a_push_without_a_merged_pull_request_is_found(main, changes):
    done = main([] if changes is None else [pull(main, **changes)])
    assert done.returncode == 1
    assert f"{main.after} reached main without a pull request" in done.stdout


@pytest.mark.parametrize("conclusions", [(), ("failure",), (None,)])
def test_a_merge_without_passed_tests_is_found(main, conclusions):
    done = main([pull(main)], conclusions)
    assert done.returncode == 1
    assert "hadn't passed the tests" in done.stdout


def test_tests_that_passed_only_after_the_merge_are_too_late(main):
    done = main([pull(main)], at="10")
    assert done.returncode == 1
    assert "hadn't passed the tests yet" in done.stdout


def test_another_app_cannot_pass_the_tests_for_github(main):
    assert main([pull(main)], app="stranger").returncode == 1


def test_a_rewritten_history_is_found(main):
    done = main([], swap=True)
    assert done.returncode == 1
    assert "history of main was rewritten" in done.stdout
