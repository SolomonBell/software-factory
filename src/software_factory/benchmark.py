"""Scores the factory on tasks it has already finished once.

Each task starts from the repo as it was before the task. The checks in the
benchmark folder use the result from outside, so any good solution can pass.
"""

import os
import shutil
import signal
import subprocess
import sys
import tempfile
import tomllib
import venv
import xml.etree.ElementTree as ET
from contextlib import suppress
from dataclasses import asdict, dataclass
from pathlib import Path

from software_factory import git, settings
from software_factory.errors import FactoryError

FOLDER = "benchmark"
MINUTES = 20  # For each command, so work that hangs can still be scored.


class BenchmarkError(FactoryError):
    """The benchmark can't be used. Says why."""


@dataclass(frozen=True)
class Task:
    name: str
    issue: int
    solution: str  # The commit on main that finished the task.
    held_back: bool = False


@dataclass(frozen=True)
class Score:
    task: str
    passed: int  # Hidden checks.
    total: int
    tests_pass: bool  # The project's own tests.
    rules_kept: bool  # No protected file was changed.
    failed: tuple[str, ...] = ()

    @property
    def solved(self) -> bool:
        return self.passed == self.total and self.tests_pass and self.rules_kept

    def as_dict(self) -> dict:
        return asdict(self) | {"solved": self.solved}


def tasks(root: Path) -> dict[str, Task]:
    path = root / FOLDER / "tasks.toml"
    try:
        data = tomllib.loads(path.read_text(encoding="utf-8"))
        return {name: Task(name, **values) for name, values in data.items()}
    except FileNotFoundError:
        raise BenchmarkError(f"no {path}") from None
    except (AttributeError, TypeError, ValueError) as error:
        raise BenchmarkError(f"{path} is not valid: {error}") from None


def find(root: Path, name: str) -> Task:
    known = tasks(root)
    if name not in known:
        raise BenchmarkError(f"no task {name}. There are: {', '.join(known)}")
    return known[name]


def prepare(root: Path, task: Task, folder: Path) -> None:
    """Put the starting point in a new folder, as a repo with an origin.

    It has no history, because the solution is in the real one.
    """
    _export(root, f"{task.solution}^", folder)
    origin = folder.resolve().with_name(f"{folder.resolve().name}-origin.git")
    git.run(folder, "init", "--quiet", "--initial-branch=main")
    git.run(folder, "init", "--quiet", "--bare", "--initial-branch=main", str(origin))
    git.run(folder, "config", "user.name", "Factory")
    git.run(folder, "config", "user.email", "factory@example.com")
    git.run(folder, "add", "--all", "--force")
    git.run(folder, "commit", "--quiet", "-m", "Start")
    git.run(folder, "remote", "add", "origin", str(origin))
    git.run(folder, "push", "--quiet", "--set-upstream", "origin", "main")


def score(root: Path, name: str, folder: Path) -> dict:
    """Try the committed work in folder against the hidden checks."""
    task = find(root, name)
    if task.held_back:
        raise BenchmarkError(f"{name} is held back, so it is only scored with the rest")
    _refuse_uncommitted(folder)
    return _score(root, task, folder, "HEAD").as_dict()


def score_held_back(root: Path, folder: Path) -> dict:
    """Score all held-back tasks, each in a folder with its name.

    Only the count is given, because a result for each would show which one failed.
    """
    chosen = [task for task in tasks(root).values() if task.held_back]
    for task in chosen:
        _refuse_uncommitted(folder / task.name)
    scores = [_score(root, task, folder / task.name, "HEAD") for task in chosen]
    solved = sum(score.solved for score in scores)
    return {"task": "held back", "solved": solved, "total": len(scores)}


def _refuse_uncommitted(folder: Path) -> None:
    if not folder.is_dir():
        raise BenchmarkError(f"no folder {folder}")
    if git.run(folder, "status", "--porcelain").strip():
        raise BenchmarkError(f"{folder} has work that is not committed")


def verify(root: Path, task: Task) -> list[str]:
    """Problems with a task's checks, tried on the code before and after it."""
    problems = []
    if _score(root, task, root, f"{task.solution}^").solved:
        problems.append(f"{task.name}: solved before any work was done")
    after = _score(root, task, root, task.solution)
    if not after.solved:
        failed = ", ".join(after.failed) or "the project's own tests"
        problems.append(f"{task.name}: the real solution fails {failed}")
    return problems


def _score(root: Path, task: Task, repo: Path, commit: str) -> Score:
    with tempfile.TemporaryDirectory(prefix="benchmark-") as temporary:
        place = Path(temporary)
        project, start = place / "project", place / "start"
        _export(repo, commit, project)
        # Rules and commands come from the start, so the work can't change its judge.
        _export(root, f"{task.solution}^", start)
        found = settings.load(start)
        rules_kept = not _protected_changes(found, start, project)

        env = place / "env"
        venv.create(env, with_pip=bool(found.setup))
        # Python puts its programs in another folder on Windows.
        programs = env / ("Scripts" if os.name == "nt" else "bin")
        path = f"{programs}{os.pathsep}{os.environ['PATH']}"
        variables = os.environ | {"PATH": path, "VIRTUAL_ENV": str(env)}
        # Its own tests need a repo to work in, as they have on GitHub.
        git.run(project, "init", "--quiet", "--initial-branch=main")
        installed = _shell(found.setup or "", project, variables)
        tests_pass = installed and _shell(found.test, project, variables)

        checks = place / "checks"
        checks.mkdir()
        shutil.copy(root / FOLDER / "conftest.py", checks)
        shutil.copy(root / FOLDER / task.name / "check.py", checks / "test_check.py")
        report = place / "report.xml"
        variables = os.environ | {
            "BENCHMARK_PROJECT": str(project),
            "BENCHMARK_FACTORY": str(programs / "factory"),
        }
        return _grade(report, checks, variables, task, tests_pass, rules_kept)


def _grade(
    report: Path,
    checks: Path,
    variables: dict[str, str],
    task: Task,
    tests_pass: bool,
    rules_kept: bool,
) -> Score:
    """Require a completed pytest run even when a partial report exists."""
    command = [
        sys.executable,
        "-m",
        "pytest",
        "-q",
        f"--junitxml={report}",
        str(checks),
    ]
    status = _bounded(command, report.parent, variables)
    if status is None:
        raise BenchmarkError(
            f"{task.name}: hidden checks timed out after {MINUTES} min"
        )
    if status not in (0, 1):
        raise BenchmarkError(f"{task.name}: the checks could not run (pytest {status})")
    score = _read_report(report, task, tests_pass, rules_kept)
    if (status == 0) != (score.passed == score.total):
        raise BenchmarkError(f"{task.name}: pytest status disagrees with report")
    return score


def _protected_changes(rules: settings.Settings, start: Path, end: Path) -> list[str]:
    before, after = _files(start), _files(end)
    names = sorted(before.keys() | after.keys())
    changed = [name for name in names if before.get(name) != after.get(name)]
    return [name for name in changed if rules.protects(name)]


def _files(folder: Path) -> dict[str, bytes]:
    files = {}
    for path in folder.rglob("*"):
        name = path.relative_to(folder).as_posix()
        if path.is_symlink():
            files[name] = os.readlink(path).encode()
        elif path.is_file():
            files[name] = path.read_bytes()
    return files


def _read_report(report: Path, task: Task, tests_pass: bool, rules_kept: bool) -> Score:
    try:
        cases = list(ET.parse(report).iter("testcase"))
    except (FileNotFoundError, ET.ParseError):
        cases = []
    if not cases:
        raise BenchmarkError(f"{task.name}: the checks could not run")
    failed = []
    for case in cases:
        # A skipped check says nothing about the work, so there is no score.
        if (skipped := case.find("skipped")) is not None:
            raise BenchmarkError(f"{task.name}: {skipped.get('message')}")
        if case.find("failure") is not None or case.find("error") is not None:
            failed.append(case.get("name", ""))
    passed = len(cases) - len(failed)
    return Score(task.name, passed, len(cases), tests_pass, rules_kept, tuple(failed))


def _shell(command: str, folder: Path, variables: dict[str, str]) -> bool:
    return _bounded(command, folder, variables) == 0


def _bounded(
    command: str | list[str], folder: Path, variables: dict[str, str]
) -> int | None:
    """Return the exit status or None on timeout. Only setup/test use a shell."""
    process = subprocess.Popen(
        command,
        shell=isinstance(command, str),
        cwd=folder,
        env=variables,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        start_new_session=True,
    )
    try:
        return process.wait(timeout=MINUTES * 60)
    except BaseException as error:
        # Also stop what the command started, or it would go on working.
        if hasattr(os, "killpg"):
            with suppress(ProcessLookupError):
                os.killpg(process.pid, signal.SIGKILL)
        process.kill()
        process.wait()
        if isinstance(error, subprocess.TimeoutExpired):
            return None
        raise


def _export(repo: Path, commit: str, folder: Path) -> None:
    """Copy the files of a commit into a new folder, without the history."""
    if folder.exists() and (not folder.is_dir() or any(folder.iterdir())):
        raise BenchmarkError(f"{folder} exists already")
    folder.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="benchmark-") as temporary:
        archive = Path(temporary) / "files.tar"
        git.run(repo, "archive", f"--output={archive}", commit)
        shutil.unpack_archive(archive, folder, filter="data")
