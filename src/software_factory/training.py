"""Trains and tests the models of an experiment, and saves every result.

It runs on any computer with the project, without Claude. The project's own commands do
the work. They learn what to do from these variables:

- FACTORY_SETTINGS: a JSON file with "settings" and "seed".
- FACTORY_MODEL: the folder for the model. The test command gets it filled.
- FACTORY_RESULT: the JSON file to write, with "score" and, if wanted, "details"
  (numbers by name) and "mistakes" (a list of short texts).
"""

import contextlib
import datetime
import hashlib
import json
import math
import os
import shutil
import signal
import subprocess
import time
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

from software_factory import experiment, git
from software_factory.experiment import (
    DONE,
    FAILED,
    FINALISTS,
    MODELS,
    PAGE,
    PLAN,
    RESULTS,
    STOPPED,
    TEST,
    TRAIN,
    TRIES,
    ExperimentError,
    Plan,
    Result,
    Try,
)

try:
    import fcntl
except ImportError:  # Windows.
    fcntl = None


@dataclass(frozen=True)
class _Outcome:
    status: str
    seconds: float
    why: str = ""
    score: float | None = None
    details: dict[str, float] | None = None
    mistakes: tuple[str, ...] = ()


def run(folder: Path, again: bool = False) -> Iterator[str]:
    """Do every training that has no result yet, until the hours of the plan are used.

    Gives one line for each. With again, failed ones are done once more.
    """
    plan = experiment.load_plan(folder)
    tries = experiment.load_tries(folder, plan)
    root = _root(folder)
    with _only_one(folder):
        _refuse_unsaved(root, folder, plan)
        data, stamp = fingerprint(root, plan), _stamp(root, plan)
        results = experiment.load_results(folder)
        if any(one.kind == TEST and one.data == data for one in results):
            raise ExperimentError(
                "the kept-aside data was used already. More training now could be "
                "steered by it, so the scores would no longer be fair"
            )
        waiting = _waiting(plan, tries, results, data, again)
        for number, (one, seed) in enumerate(waiting, start=1):
            left = plan.hours * 3600 - experiment.used_hours(results) * 3600
            if left <= 0:
                yield f"The {plan.hours:g} hours of the plan are used. Not done: " + (
                    f"{len(waiting) - number + 1} trainings"
                )
                return
            if _stamp(root, plan) != stamp:
                raise ExperimentError("the data changed during the run")
            _refuse_unsaved(root, folder, plan, new_files=False)
            result = _train(root, folder, plan, one, seed, data, left)
            experiment.save(folder, result)
            results.append(result)
            _delete_worse_models(folder, plan, tries, results, data)
            yield f"{number} of {len(waiting)}: {_line(plan, result)}"
        yield "Everything on the list is done"


def final(folder: Path) -> Iterator[str]:
    """Test the best models on the kept-aside data, each only once."""
    plan = experiment.load_plan(folder)
    tries = experiment.load_tries(folder, plan)
    root = _root(folder)
    with _only_one(folder):
        _refuse_unsaved(root, folder, plan)
        data = fingerprint(root, plan)
        results = experiment.load_results(folder)
        waiting = _waiting(plan, tries, results, data, again=False)
        if waiting and experiment.used_hours(results) < plan.hours:
            raise ExperimentError(
                f"{len(waiting)} trainings are not done yet, and after this test no "
                "more are allowed. Finish them or take them off the list first"
            )
        chosen = _finalists(plan, tries, results, data)
        if not chosen:
            raise ExperimentError("no model was trained on this data yet")
        tested = {
            (one.id, one.seed)
            for one in results
            if one.kind == TEST and one.data == data and one.status == DONE
        }
        missing = [one for one in chosen if (one.id, one.seed) not in tested]
        gone = [one.id for one in missing if not _model(folder, one).is_dir()]
        if gone:
            raise ExperimentError(
                f"the models of {', '.join(sorted(set(gone)))} are not here. They stay "
                "on the computer that trained them"
            )
        limit = (plan.minutes or plan.hours * 60) * 60
        for one in missing:
            model = _model(folder, one)
            outcome = _do(root, plan.test, one.settings, one.seed, model, limit)
            result = _record(TEST, root, folder, plan, one, one.seed, data, outcome)
            experiment.save(folder, result)
            yield _line(plan, result)
        yield "The best models are tested. No more training is allowed on this data"


def current_data(folder: Path, plan: Plan) -> str:
    return fingerprint(_root(folder), plan)


def fingerprint(root: Path, plan: Plan) -> str:
    """Changes when any file of the data does."""
    whole = hashlib.sha256()
    for name, path in _data_files(root, plan):
        with path.open("rb") as file:
            content = hashlib.file_digest(file, "sha256").hexdigest()
        whole.update(json.dumps([name, content]).encode())
    return whole.hexdigest()[:12]


def _stamp(root: Path, plan: Plan) -> list:
    """Much faster than a fingerprint, to look before each training."""
    files = ((name, path.stat()) for name, path in _data_files(root, plan))
    return [(name, stat.st_size, stat.st_mtime_ns) for name, stat in files]


def _data_files(root: Path, plan: Plan) -> list[tuple[str, Path]]:
    files = {}
    for kind, names in (("data", plan.data), ("test_data", plan.test_data)):
        for name in names:
            place = root / name
            if not place.exists():
                raise ExperimentError(f"the data {name} is not here")
            found = [place] if place.is_file() else sorted(place.rglob("*"))
            for path in found:
                if path.is_file():
                    inside = path.relative_to(place).as_posix()
                    files[f"{kind} {name} {inside}"] = path
    if not files:
        raise ExperimentError("the data has no files")
    return sorted(files.items())


def _waiting(
    plan: Plan, tries: list[Try], results: list[Result], data: str, again: bool
) -> list[tuple[Try, int]]:
    done = experiment.trained(results, data)
    waiting = []
    for one in tries:
        for seed in range(plan.repeats):
            result = done.get((one.id, seed))
            retry = result and (
                result.status == STOPPED or (again and result.status == FAILED)
            )
            if not result or retry:
                waiting.append((one, seed))
    return waiting


def _train(
    root: Path, folder: Path, plan: Plan, one: Try, seed: int, data: str, left: float
) -> Result:
    model = folder / MODELS / f"{one.id}-{seed}"
    shutil.rmtree(model, ignore_errors=True)
    model.mkdir(parents=True)
    longest = plan.minutes * 60 if plan.minutes else math.inf
    limit = min(left, longest)
    outcome = _do(root, plan.train, one.settings, seed, model, limit)
    if outcome.status == STOPPED and longest <= left:
        why = f"took longer than {plan.minutes:g} minutes"
        outcome = _Outcome(FAILED, outcome.seconds, why)
    return _record(TRAIN, root, folder, plan, one, seed, data, outcome)


def _record(
    kind: str,
    root: Path,
    folder: Path,
    plan: Plan,
    one: Try | Result,
    seed: int,
    data: str,
    outcome: _Outcome,
) -> Result:
    model = folder / MODELS / f"{one.id}-{seed}"
    now = datetime.datetime.now(datetime.UTC)
    return Result(
        kind=kind,
        id=one.id,
        name=one.name,
        settings=one.settings,
        seed=seed,
        status=outcome.status,
        date=now.isoformat(timespec="seconds"),
        # Rounded up, so that hours which are used up also look like it.
        seconds=math.ceil(outcome.seconds * 100) / 100,
        data=data,
        code=_code(root, folder, plan),
        commit=git.run(root, "rev-parse", "HEAD").strip(),
        why=outcome.why,
        score=outcome.score,
        size=sum(path.stat().st_size for path in model.rglob("*") if path.is_file()),
        details=outcome.details or {},
        mistakes=outcome.mistakes,
    )


def _do(
    root: Path, command: str, settings: dict, seed: int, model: Path, limit: float
) -> _Outcome:
    """Run one command of the project for at most some seconds."""
    notes = model.with_name(f"{model.name}-notes")
    notes.mkdir(exist_ok=True)
    chosen, result = notes / "settings.json", notes / "result.json"
    chosen.write_text(json.dumps({"settings": settings, "seed": seed}))
    result.unlink(missing_ok=True)
    variables = os.environ | {
        "FACTORY_SETTINGS": str(chosen.resolve()),
        "FACTORY_MODEL": str(model.resolve()),
        "FACTORY_RESULT": str(result.resolve()),
    }
    begin = time.monotonic()
    with (notes / "log.txt").open("wb") as output:
        code = _shell(command, root, variables, output, limit)
    seconds = time.monotonic() - begin
    if code is None:
        return _Outcome(STOPPED, seconds, "the time was used up")
    # The output itself stays out of the results, because it could hold a password.
    if code:
        why = f"the command ended with {code}, see {MODELS}/{notes.name}/log.txt"
        return _Outcome(FAILED, seconds, why)
    try:
        return _read(result, seconds)
    except (OSError, ValueError, RecursionError) as error:
        known = isinstance(error, _Invalid)
        why = str(error) if known else "it wrote no result that can be read"
        return _Outcome(FAILED, seconds, why)


class _Invalid(ValueError):
    """The result of a command has a problem. Says which."""


def _read(path: Path, seconds: float) -> _Outcome:
    found = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(found, dict) or not experiment.is_number(found.get("score")):
        raise _Invalid("the score is not a number")
    details, mistakes = found.get("details", {}), found.get("mistakes", [])
    if not (
        isinstance(details, dict) and all(map(experiment.is_number, details.values()))
    ):
        raise _Invalid("the details are not numbers by name")
    if not (isinstance(mistakes, list) and all(isinstance(m, str) for m in mistakes)):
        raise _Invalid("the mistakes are not a list of texts")
    return _Outcome(
        DONE,
        seconds,
        "",
        found["score"],
        details,
        tuple(m[:200] for m in mistakes[:10]),
    )


def _shell(command: str, root: Path, variables: dict, output, limit: float):
    """The command's exit code, or None if it took too long."""
    process = subprocess.Popen(
        command,
        shell=True,
        cwd=root,
        env=variables,
        stdin=subprocess.DEVNULL,
        stdout=output,
        stderr=subprocess.STDOUT,
        start_new_session=True,
    )
    try:
        return process.wait(timeout=limit)
    except subprocess.TimeoutExpired:
        return None
    finally:
        # Also when someone presses Ctrl-C, and for programs that it left running.
        _kill(process)


def _kill(process: subprocess.Popen) -> None:
    if os.name == "nt":
        process.kill()
    else:
        with contextlib.suppress(ProcessLookupError, PermissionError):
            os.killpg(process.pid, signal.SIGKILL)
    process.wait()


def _finalists(
    plan: Plan, tries: list[Try], results: list[Result], data: str
) -> list[Result]:
    groups = experiment.complete(tries, results, data, plan.repeats)
    best = experiment.ranked(plan, groups)[:FINALISTS]
    return [result for id in best for result in groups[id]]


def _delete_worse_models(
    folder: Path, plan: Plan, tries: list[Try], results: list[Result], data: str
) -> None:
    """Only the best can still be needed, and models can be big."""
    groups = experiment.complete(tries, results, data, plan.repeats)
    for id in experiment.ranked(plan, groups)[FINALISTS:]:
        for result in groups[id]:
            shutil.rmtree(_model(folder, result), ignore_errors=True)
    last = results[-1]
    if last.status != DONE:
        shutil.rmtree(_model(folder, last), ignore_errors=True)


def _model(folder: Path, result: Result) -> Path:
    return folder / MODELS / f"{result.id}-{result.seed}"


def _line(plan: Plan, result: Result) -> str:
    what = f"{result.id} ({experiment.describe(result.settings)}), seed {result.seed}"
    if result.status == DONE:
        return f"{what}: {plan.score} {result.score:g} in {result.seconds:.0f} s"
    return f"{what}: {result.status}, {result.why}"


def _root(folder: Path) -> Path:
    if not folder.is_dir():
        raise ExperimentError(f"no folder {folder}")
    return Path(git.run(folder, "rev-parse", "--show-toplevel").strip())


def _refuse_unsaved(
    root: Path, folder: Path, plan: Plan, new_files: bool = True
) -> None:
    """Each result names a commit, so that commit must be the code that ran."""
    ignored = [folder / RESULTS, *(root / name for name in plan.data + plan.test_data)]
    inside = [path.resolve() for path in ignored]
    top = root.resolve()
    git_paths = [
        f":(exclude,top,literal){path.relative_to(top).as_posix()}"
        for path in inside
        if path.is_relative_to(top)
    ]
    kind = "all" if new_files else "no"
    status = git.run(
        root,
        "status",
        "--porcelain",
        f"--untracked-files={kind}",
        "--",
        ".",
        *git_paths,
    )
    if status.strip():
        names = ", ".join(line[3:] for line in status.splitlines()[:5])
        raise ExperimentError(
            f"commit this first, so a result can be repeated: {names}"
        )


def _code(root: Path, folder: Path, plan: Plan) -> str:
    """Stays the same when only the list of tries, the results or the page change."""
    own = folder.resolve().relative_to(root.resolve()).as_posix()
    names = (PLAN, TRIES, RESULTS, PAGE)
    ignored = [f":(exclude,top,literal){own}/{name}" for name in names]
    files = git.run(root, "ls-files", "-s", "--", ".", *ignored)
    return hashlib.sha256((plan.train + files).encode()).hexdigest()[:12]


@contextlib.contextmanager
def _only_one(folder: Path):
    """Two runs at once would do the same trainings and use the time twice."""
    place = folder / MODELS
    place.mkdir(exist_ok=True)
    (place / ".gitignore").write_text("*\n")
    with (place / ".lock").open("w") as lock:
        if fcntl:
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                raise ExperimentError("this experiment is running already") from None
        yield
