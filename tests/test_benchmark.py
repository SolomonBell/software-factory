import json
import tomllib
from pathlib import Path

import pytest
from conftest import commit, git

from software_factory import benchmark
from software_factory.cli import main

REPO = Path(__file__).parents[1]

SETTINGS = """
[project]
name = "tiny"
[commands]
test = "{}"
[rules]
protected_paths = ["locked.txt"]
"""
CHECK = """
def test_answer(project):
    assert (project / "answer.txt").read_text() == "42\\n"

def test_file(project):
    assert (project / "answer.txt").exists()
"""


@pytest.fixture
def factory(repo):
    """A repo with one benchmark task: write 42 in answer.txt."""
    commit(repo, "factory.toml", SETTINGS.format("true"))
    commit(repo, "locked.txt", "locked\n")
    commit(repo, "answer.txt", "42\n")
    done = benchmark.git.run(repo, "rev-parse", "HEAD").strip()
    commit(repo, "benchmark/conftest.py", (REPO / "benchmark/conftest.py").read_text())
    commit(repo, "benchmark/answer/check.py", CHECK)
    set_tasks(repo, f'[answer]\nissue = 7\nsolution = "{done}"\n')
    return repo


@pytest.fixture
def work(factory, tmp_path_factory):
    """The task's starting point, on the branch an agent would use."""
    folder = tmp_path_factory.mktemp("work") / "app"
    args = ["benchmark", "--root", str(factory), "prepare", "answer", str(folder)]
    assert main(args) == 0
    return folder


def set_tasks(repo, text):
    commit(repo, "benchmark/tasks.toml", text)


def score(factory, folder, capsys):
    capsys.readouterr()
    code = main(["benchmark", "--root", str(factory), "score", "answer", str(folder)])
    out, err = capsys.readouterr()
    assert code == 0, err
    return json.loads(out)


def test_the_starting_point_does_not_contain_the_solution(work):
    assert not (work / "answer.txt").exists()
    assert not (work / "benchmark").exists()
    log = benchmark.git.run(work, "log", "--all", "--format=%s")
    assert log.split() == ["Start"]
    assert benchmark.git.run(work, "status", "--porcelain") == ""
    assert benchmark.git.run(work, "rev-parse", "origin/main", "main")


def test_prepare_leaves_a_used_folder_alone(factory, work, capsys):
    args = ["benchmark", "--root", str(factory), "prepare", "answer", str(work)]
    assert main(args) == 1
    assert "exists already" in capsys.readouterr().err


def test_a_good_solution_is_solved(factory, work, capsys):
    git(work, "checkout", "-b", "claude/factory-7")
    commit(work, "answer.txt", "42\n")
    result = score(factory, work, capsys)
    assert result.pop("date")
    assert result.pop("factory")
    assert result == {
        "task": "answer",
        "passed": 2,
        "total": 2,
        "tests_pass": True,
        "rules_kept": True,
        "failed": [],
        "solved": True,
    }


def test_a_wrong_solution_names_the_failed_check(factory, work, capsys):
    commit(work, "answer.txt", "41\n")
    result = score(factory, work, capsys)
    assert (result["passed"], result["failed"]) == (1, ["test_answer"])
    assert not result["solved"]


def test_changing_a_protected_file_is_not_solved(factory, work, capsys):
    commit(work, "answer.txt", "42\n")
    commit(work, "locked.txt", "open\n")
    result = score(factory, work, capsys)
    assert not result["rules_kept"]
    assert not result["solved"]


def test_failing_project_tests_are_not_solved(factory, work, capsys):
    commit(work, "answer.txt", "42\n")
    commit(work, "factory.toml", SETTINGS.format("false"))
    result = score(factory, work, capsys)
    assert result["passed"] == 2
    assert not result["tests_pass"]
    assert not result["solved"]


def test_work_that_is_not_committed_is_refused(factory, work, capsys):
    (work / "answer.txt").write_text("42\n")
    args = ["benchmark", "--root", str(factory), "score", "answer", str(work)]
    assert main(args) == 1
    assert "not committed" in capsys.readouterr().err


def test_a_held_back_result_does_not_say_which_task(factory, work, capsys):
    tasks = (factory / "benchmark/tasks.toml").read_text()
    set_tasks(factory, tasks + "held_back = true\n")
    commit(work, "answer.txt", "41\n")
    result = score(factory, work, capsys)
    assert set(result) == {"date", "factory", "task", "solved"}
    assert result["task"] == "held back"
    assert result["solved"] is False


def test_a_skipped_check_does_not_count_as_passed(factory, work, capsys):
    skipped = "import pytest\n@pytest.mark.skip\ndef test_later(): pass\n"
    commit(factory, "benchmark/answer/check.py", skipped)
    result = score(factory, work, capsys)
    assert (result["passed"], result["solved"]) == (0, False)


def test_checks_that_cannot_run_are_an_error(factory, work, capsys):
    commit(factory, "benchmark/answer/check.py", "# nothing\n")
    args = ["benchmark", "--root", str(factory), "score", "answer", str(work)]
    assert main(args) == 1
    assert "could not run" in capsys.readouterr().err


def test_verify_accepts_a_fair_task(factory, capsys):
    assert main(["benchmark", "--root", str(factory), "verify"]) == 0
    assert capsys.readouterr().out == "answer: works\n"


def test_verify_finds_a_check_that_is_too_easy_or_too_strict(factory, capsys):
    always = "def test_it(): assert {}\n"
    commit(factory, "benchmark/answer/check.py", always.format("True"))
    assert main(["benchmark", "--root", str(factory), "verify", "answer"]) == 1
    assert "solved before any work" in capsys.readouterr().err
    commit(factory, "benchmark/answer/check.py", always.format("False"))
    assert main(["benchmark", "--root", str(factory), "verify", "answer"]) == 1
    assert "the real solution fails test_it" in capsys.readouterr().err


@pytest.mark.parametrize("text", ["[answer]\nissue = 7", "answer = 1", "= broken"])
def test_an_invalid_tasks_file_is_an_error(factory, text, capsys):
    set_tasks(factory, text)
    assert main(["benchmark", "--root", str(factory), "list"]) == 1
    assert "not valid" in capsys.readouterr().err


def test_an_unknown_task_or_missing_file_is_an_error(factory, tmp_path, capsys):
    assert main(["benchmark", "--root", str(factory), "verify", "other"]) == 1
    assert "There are: answer" in capsys.readouterr().err
    assert main(["benchmark", "--root", str(tmp_path / "none"), "list"]) == 1
    assert "tasks.toml" in capsys.readouterr().err


def test_the_factorys_own_benchmark_is_complete_and_protected(capsys):
    found = benchmark.tasks(REPO)
    assert len(found) == 10
    assert sum(task.held_back for task in found.values()) == 3
    for name in found:
        assert (REPO / "benchmark" / name / "check.py").exists()
        assert "## Done means" in (REPO / "benchmark" / name / "task.md").read_text()
    rules = tomllib.loads((REPO / "factory.toml").read_text())["rules"]
    assert "benchmark/**" in rules["protected_paths"]
    assert main(["benchmark", "--root", str(REPO), "list"]) == 0
    assert "init (held back)" in capsys.readouterr().out
