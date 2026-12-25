"""Scores the factory on tasks it has already finished once.

Each task starts from the repo as it was before the task. The checks in the
benchmark folder use the result from outside, so any good solution can pass.
"""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import tomllib
import venv
import xml.etree.ElementTree as ET
from dataclasses import asdict, dataclass
from pathlib import Path

from software_factory import changes, git, settings

FOLDER = "benchmark"
MINUTES = 60


class BenchmarkError(Exception):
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

    def as_json(self, held_back: bool, **about: str) -> str:
        """One line for the results. Never says which held-back task it was."""
        data = asdict(self) | {"solved": self.solved}
        if held_back:
            data = {"task": "held back", "solved": self.solved}
        return json.dumps(about | data)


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
    git.run(folder, "config", "user.name", "Benchmark")
    git.run(folder, "config", "user.email", "benchmark@example.com")
    git.run(folder, "add", "--all", "--force")
    git.run(folder, "commit", "--quiet", "-m", "Start")
    git.run(folder, "remote", "add", "origin", str(origin))
    git.run(folder, "push", "--quiet", "--set-upstream", "origin", "main")


def score(root: Path, task: Task, folder: Path) -> Score:
    """Try the committed work in folder against the hidden checks."""
    if git.run(folder, "status", "--porcelain").strip():
        raise BenchmarkError(f"{folder} has work that is not committed")
    rules_kept = not changes.protected_changes(folder, "origin/main")
    return _score(root, task, folder, "HEAD", rules_kept)


def verify(root: Path, task: Task) -> list[str]:
    """Problems with a task itself. A good one fails before its solution only."""
    problems = []
    if _score(root, task, root, f"{task.solution}^", True).solved:
        problems.append(f"{task.name}: solved before any work was done")
    after = _score(root, task, root, task.solution, True)
    if not after.solved:
        failed = ", ".join(after.failed) or "the project's own tests"
        problems.append(f"{task.name}: the real solution fails {failed}")
    return problems


def _score(root: Path, task: Task, repo: Path, commit: str, rules_kept: bool) -> Score:
    with tempfile.TemporaryDirectory(prefix="benchmark-") as temporary:
        place = Path(temporary)
        project = place / "project"
        _export(repo, commit, project)
        env = place / "env"
        # Python puts its programs in another folder on Windows.
        programs = env / ("Scripts" if os.name == "nt" else "bin")
        path = f"{programs}{os.pathsep}{os.environ['PATH']}"
        variables = os.environ | {"PATH": path, "VIRTUAL_ENV": str(env)}
        commands = settings.load(project)
        venv.create(env, with_pip=bool(commands.setup))
        # Its own tests need a repo to work in, as they have on GitHub.
        git.run(project, "init", "--quiet", "--initial-branch=main")
        installed = _shell(commands.setup or "", project, variables)
        tests_pass = installed and _shell(commands.test, project, variables)

        checks = place / "checks"
        checks.mkdir()
        shutil.copy(root / FOLDER / "conftest.py", checks)
        shutil.copy(root / FOLDER / task.name / "check.py", checks / "test_check.py")
        report = place / "report.xml"
        subprocess.run(
            [sys.executable, "-m", "pytest", "-q", f"--junitxml={report}", checks],
            cwd=place,
            env=os.environ
            | {
                "BENCHMARK_PROJECT": str(project),
                "BENCHMARK_FACTORY": str(programs / "factory"),
            },
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=MINUTES * 60,
        )
        return _read_report(report, task, tests_pass, rules_kept)


def _read_report(report: Path, task: Task, tests_pass: bool, rules_kept: bool) -> Score:
    try:
        cases = list(ET.parse(report).iter("testcase"))
    except (FileNotFoundError, ET.ParseError):
        cases = []
    if not cases:
        raise BenchmarkError(f"{task.name}: the checks could not run")
    failed = tuple(
        case.get("name", "")
        for case in cases
        # A skipped check says nothing, so it must not count as passed.
        if any(case.find(tag) is not None for tag in ("failure", "error", "skipped"))
    )
    passed = len(cases) - len(failed)
    return Score(task.name, passed, len(cases), tests_pass, rules_kept, failed)


def _shell(command: str, folder: Path, variables: dict[str, str]) -> bool:
    result = subprocess.run(
        command,
        shell=True,
        cwd=folder,
        env=variables,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        timeout=MINUTES * 60,
    )
    return result.returncode == 0


def _export(repo: Path, commit: str, folder: Path) -> None:
    """Copy the files of a commit into a new folder, without the history."""
    if folder.exists() and (not folder.is_dir() or any(folder.iterdir())):
        raise BenchmarkError(f"{folder} exists already")
    folder.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="benchmark-") as temporary:
        archive = Path(temporary) / "files.tar"
        git.run(repo, "archive", f"--output={archive}", commit)
        shutil.unpack_archive(archive, folder, filter="data")
