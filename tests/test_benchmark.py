import json
import os
import tomllib
from pathlib import Path

import pytest
from conftest import commit, git, make_repo, once_started

from software_factory import benchmark
from software_factory.cli import main

REPO = Path(__file__).parents[1]

SETTINGS = """
[project]
name = "tiny"
[commands]
test = "{}"
[rules]
protected_paths = ["factory.toml", "locked.txt"]
"""
CHECK = """
def test_answer(project):
    assert (project / "answer.txt").read_text() == "42\\n"

def test_file(project):
    assert (project / "answer.txt").exists()
"""


def make_factory(repo):
    make_repo(repo)
    commit(repo, "factory.toml", SETTINGS.format("test ! -e broken"))
    commit(repo, "locked.txt", "locked\n")
    commit(repo, "answer.txt", "42\n")
    done = benchmark.git.run(repo, "rev-parse", "HEAD").strip()
    commit(repo, "benchmark/conftest.py", (REPO / "benchmark/conftest.py").read_text())
    commit(repo, "benchmark/answer/check.py", CHECK)
    set_tasks(repo, f'[answer]\nissue = 7\nsolution = "{done}"\n')


@pytest.fixture
def factory(copy_of, tmp_path):
    """A repo with one benchmark task: write 42 in answer.txt."""
    return copy_of(make_factory, tmp_path)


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


def test_a_link_in_place_of_a_protected_file_is_not_solved(factory, work, capsys):
    commit(work, "answer.txt", "42\n")
    commit(work, "mine.txt", "locked\n")
    (work / "locked.txt").unlink()
    (work / "locked.txt").symlink_to("mine.txt")
    git(work, "commit", "--quiet", "--all", "-m", "Link")
    result = score(factory, work, capsys)
    assert result["passed"] == 2
    assert not result["rules_kept"]
    assert not result["solved"]


def test_a_setup_that_fails_is_not_solved(
    factory, tmp_path_factory, capsys, monkeypatch
):
    # Nothing is installed here, and an environment with pip takes seconds.
    real = benchmark.venv.create
    monkeypatch.setattr(benchmark.venv, "create", lambda env, with_pip: real(env))
    for number, setup in enumerate(("exit 0", "exit 1")):
        text = SETTINGS.format("exit 0").replace("test =", f'setup = "{setup}"\ntest =')
        commit(factory, "factory.toml", text)
        commit(factory, "done.txt", f"{number}\n")
        done = benchmark.git.run(factory, "rev-parse", "HEAD").strip()
        set_tasks(factory, f'[answer]\nissue = 7\nsolution = "{done}"\n')
        folder = tmp_path_factory.mktemp("setup") / "app"
        benchmark.prepare(factory, benchmark.find(factory, "answer"), folder)
        result = score(factory, folder, capsys)
        assert result["passed"] == 2
        assert result["tests_pass"] == result["solved"] == (setup == "exit 0")


def test_failing_project_tests_are_not_solved(factory, work, capsys):
    commit(work, "answer.txt", "42\n")
    commit(work, "broken", "")
    result = score(factory, work, capsys)
    assert result["passed"] == 2
    assert not result["tests_pass"]
    assert not result["solved"]


def test_work_that_is_not_committed_is_refused(factory, work, capsys):
    (work / "answer.txt").write_text("42\n")
    args = ["benchmark", "--root", str(factory), "score", "answer", str(work)]
    assert main(args) == 1
    assert "not committed" in capsys.readouterr().err


def test_the_work_cannot_change_the_rules_it_is_scored_by(factory, work, capsys):
    commit(work, "answer.txt", "42\n")
    commit(work, "factory.toml", "broken")
    git(work, "push", "--quiet", "origin", "HEAD:main")
    result = score(factory, work, capsys)
    assert result["tests_pass"]
    assert not result["rules_kept"]


def test_held_back_tasks_only_give_a_count(factory, tmp_path_factory, capsys):
    done = benchmark.find(factory, "answer").solution
    names = ("one", "two")
    text = "[{}]\nissue = 7\nsolution = '{}'\nheld_back = true\n"
    set_tasks(factory, "".join(text.format(name, done) for name in names))
    folder = tmp_path_factory.mktemp("held")
    for name, answer in zip(names, ("42\n", "41\n"), strict=True):
        commit(factory, f"benchmark/{name}/check.py", CHECK)
        benchmark.prepare(factory, benchmark.find(factory, name), folder / name)
        commit(folder / name, "answer.txt", answer)
    start = ["benchmark", "--root", str(factory)]
    assert main([*start, "score-held-back", str(folder)]) == 0
    out, err = capsys.readouterr()
    result = json.loads(out)
    assert set(result) == {"date", "factory", "task", "solved", "total"}
    assert (result["task"], result["solved"], result["total"]) == ("held back", 1, 2)
    assert err == ""
    assert main([*start, "score-held-back", str(folder), "--model", "sonnet"]) == 0
    assert json.loads(capsys.readouterr().out) == result | {"model": "sonnet"}
    # One alone would show how that task went.
    assert main([*start, "score", "one", str(folder / "one")]) == 1
    assert "held back" in capsys.readouterr().err


def test_held_back_work_that_is_not_committed_is_refused(
    factory, tmp_path_factory, capsys
):
    done = benchmark.find(factory, "answer").solution
    set_tasks(factory, f'[one]\nissue = 7\nsolution = "{done}"\nheld_back = true\n')
    commit(factory, "benchmark/one/check.py", CHECK)
    folder = tmp_path_factory.mktemp("held")
    benchmark.prepare(factory, benchmark.find(factory, "one"), folder / "one")
    (folder / "one/answer.txt").write_text("42\n")
    args = ["benchmark", "--root", str(factory), "score-held-back", str(folder)]
    assert main(args) == 1
    out, err = capsys.readouterr()
    assert "not committed" in err
    assert out == ""


def test_a_skipped_check_gives_no_score(factory, work, capsys):
    skipped = "import pytest\n@pytest.mark.skip(reason='No Node')\ndef test_a(): pass\n"
    commit(factory, "benchmark/answer/check.py", skipped)
    args = ["benchmark", "--root", str(factory), "score", "answer", str(work)]
    assert main(args) == 1
    assert "No Node" in capsys.readouterr().err


def test_a_command_that_hangs_does_not_pass(tmp_path, monkeypatch, pipe):
    monkeypatch.setattr(benchmark, "MINUTES", 0.001)
    once_started(monkeypatch, pipe)
    command = f"(echo started; sleep 2; echo late) > '{pipe.path}'; true"
    assert not benchmark._shell(command, tmp_path, os.environ)
    assert pipe.rest() == ""


def test_ctrl_c_also_stops_what_a_command_started(tmp_path, monkeypatch, pipe):
    with monkeypatch.context() as patch:

        def interrupted(process, timeout=None):
            patch.undo()
            pipe.wait_for_start()
            raise KeyboardInterrupt

        patch.setattr(benchmark.subprocess.Popen, "wait", interrupted)
        command = f"(echo started; sleep 2; echo late) > '{pipe.path}'; true"
        with pytest.raises(KeyboardInterrupt):
            benchmark._shell(command, tmp_path, os.environ)
    # The pipe ends once every program that could write in it is gone.
    assert pipe.rest() == ""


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
    assert len(found) == 6
    assert sum(task.held_back for task in found.values()) == 2
    for name in found:
        assert (REPO / "benchmark" / name / "check.py").exists()
        plan = (REPO / "benchmark" / name / "plan.txt").read_text()
        assert plan.startswith("PLAN\nSize: ")
        assert "## Done means" in (REPO / "benchmark" / name / "task.md").read_text()
    rules = tomllib.loads((REPO / "factory.toml").read_text())["rules"]
    assert "benchmark/**" in rules["protected_paths"]
    assert main(["benchmark", "--root", str(REPO), "list"]) == 0
    assert "doctor (held back)" in capsys.readouterr().out


@pytest.mark.parametrize(
    ("status", "message"),
    [(None, "timed out"), (2, "could not run"), (1, "disagrees")],
)
def test_a_partial_green_report_cannot_override_a_broken_run(
    status, message, tmp_path, monkeypatch
):
    report = tmp_path / "report.xml"
    report.write_text('<testsuite><testcase name="ok"/></testsuite>')
    monkeypatch.setattr(benchmark, "_bounded", lambda *args: status)
    task = benchmark.Task("sample", 1, "abc")
    with pytest.raises(benchmark.BenchmarkError, match=message):
        benchmark._grade(report, tmp_path, {}, task, True, True)


def test_a_stuck_grader_is_stopped_and_the_next_run_works(tmp_path, monkeypatch):
    check = tmp_path / "test_example.py"
    check.write_text("def test_wait():\n    import time\n    time.sleep(60)\n")
    task = benchmark.Task("sample", 1, "abc")
    report = tmp_path / "result.xml"
    with monkeypatch.context() as patch:
        patch.setattr(benchmark, "MINUTES", 0.01)
        with pytest.raises(benchmark.BenchmarkError, match="timed out"):
            benchmark._grade(report, check, dict(os.environ), task, True, True)
    check.write_text("def test_ready(): pass\n")
    assert benchmark._grade(report, check, dict(os.environ), task, True, True).solved
