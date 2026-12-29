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
import itertools
import json
import math
import os
import shutil
import signal
import subprocess
import threading
import time
from collections.abc import Iterator
from dataclasses import asdict, dataclass, replace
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
    STARTED,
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

MAKER = "-made-by.txt"
DATA, TEST_DATA = "data", "test_data"
NOT_DATA = (".DS_Store", "Thumbs.db", "desktop.ini")  # Written by the computer itself.


@dataclass(frozen=True)
class _Outcome:
    status: str
    seconds: float = 0
    why: str = ""
    score: float | None = None
    details: dict[str, float] | None = None
    mistakes: tuple[str, ...] = ()


@dataclass(frozen=True)
class _Source:
    """What a result was made from. Read before the work starts, as it can change."""

    data: str
    kept: str
    code: str
    commit: str


def run(folder: Path, again: bool = False) -> Iterator[str]:
    """Do every training that has no result yet, until the hours of the plan are used.

    Gives one line for each. With again, failed ones are done once more.
    """
    plan = experiment.load_plan(folder)
    tries = experiment.load_tries(folder, plan)
    root = _root(folder)
    with _only_one(folder):
        _refuse_unsaved(root, folder, plan)
        stamp = _stamp(root, plan)
        data, kept = fingerprints(root, plan)
        _check_data(root, plan, stamp)
        results = experiment.load_results(folder)
        if _tests(results, kept):
            raise ExperimentError(
                "the kept-aside data was used already. More training now could be "
                "steered by it, so the scores would no longer be fair. To search on, "
                "keep new data aside"
            )
        waiting = _waiting(plan, tries, results, data, again)
        waiting = waiting or _without_model(folder, plan, tries, results, data)
        number, trained = 0, set()
        while waiting:
            number += 1
            left = experiment.seconds_left(plan, results)
            if left <= 0:
                yield (
                    f"The {plan.hours:g} hours of the plan are used. Not done: "
                    f"{len(waiting)} trainings"
                )
                return
            _refuse_unsaved(root, folder, plan, new_files=False)
            one, seed = waiting.pop(0)
            source = _source(root, folder, plan, data, kept)
            _check_data(root, plan, stamp)
            result = _train(root, folder, plan, one, seed, source, left)
            _save_checked(root, folder, plan, stamp, result)
            if result.status == DONE:
                try:
                    _maker(folder, result).write_text(_model_marker(folder, result))
                except OSError as error:
                    raise ExperimentError("could not verify the saved model") from error
            results.append(result)
            trained.add((one.id, seed))
            _delete_worse_models(folder, plan, tries, results, data)
            yield f"{number} of {number + len(waiting)}: {_line(plan, result)}"
            if not waiting:
                # A new score or more repeats can lift a model that was deleted.
                gone = _without_model(folder, plan, tries, results, data)
                waiting = [
                    each for each in gone if (each[0].id, each[1]) not in trained
                ]
        yield "Everything on the list is done"


def final(folder: Path) -> Iterator[str]:
    """Test the best models and the simple guess on the kept-aside data, only once."""
    plan = experiment.load_plan(folder)
    tries = experiment.load_tries(folder, plan)
    root = _root(folder)
    with _only_one(folder):
        _refuse_unsaved(root, folder, plan)
        stamp = _stamp(root, plan)
        data, kept = fingerprints(root, plan)
        _check_data(root, plan, stamp)
        results = experiment.load_results(folder)
        tests = _tests(results, kept)
        if any(one.data != data for one in tests):
            raise ExperimentError(
                "the kept-aside data was used already, for models that learned from "
                "other data. Keep new data aside first"
            )
        # The models are chosen once. Another choice would be a second look at the data.
        chosen = tests or _choose(plan, tries, results, data)
        simple = experiment.simple_guess(tries)
        if simple and simple.id not in {one.id for one in chosen}:
            yield (
                f"The final test started without the simple guess {simple.id}, so it "
                "can't be tested any more. The comparison page can only use its first "
                "scores"
            )
        done = {(one.id, one.seed) for one in tests if one.status == DONE}
        waiting = {(one.id, one.seed): one for one in chosen}
        waiting = [one for key, one in waiting.items() if key not in done]
        trained = experiment.trained(results, data)
        _refuse_missing(folder, waiting, trained, bool(tests))
        source = _source(root, folder, plan, data, kept)
        if not tests:
            # On retry any test record fixes the entire selection.
            started = [
                _record(TEST, folder, one, one.seed, source, _Outcome(STARTED))
                for one in waiting
            ]
            experiment.save_finalists(folder, started)
        limit = (plan.minutes or plan.hours * 60) * 60
        failed = 0
        for one in waiting:
            model = _model(folder, one)
            _check_data(root, plan, stamp)
            # An earlier command could have overwritten a sibling model.
            _refuse_missing(folder, [one], trained, started=True)
            outcome = _do(root, plan.test, one.settings, one.seed, model, limit)
            result = _record(TEST, folder, one, one.seed, source, outcome)
            _save_checked(root, folder, plan, stamp, result, trained[one.id, one.seed])
            failed += result.status != DONE
            yield _line(plan, result)
        if failed:
            yield f"{failed} tests failed. Fix the test command, then use final again"
        else:
            yield "The final test is over. No more training is allowed with this data"


def _choose(
    plan: Plan, tries: list[Try], results: list[Result], data: str
) -> list[Result]:
    waiting = _waiting(plan, tries, results, data, again=False)
    if waiting and experiment.used_hours(results) < plan.hours:
        raise ExperimentError(
            f"{len(waiting)} trainings are not done yet, and after this test no "
            "more are allowed. Finish them or take them off the list first"
        )
    chosen = _finalists(plan, tries, results, data)
    if not chosen:
        raise ExperimentError(
            f"no choice of settings has {plan.repeats} finished trainings on this "
            "data. Use factory experiment run. If the hours are used, the plan needs "
            "more hours or fewer repeats, and that is the owner's choice"
        )
    simple = experiment.simple_guess(tries)
    if simple and simple.id not in {one.id for one in chosen}:
        raise ExperimentError(
            f"the simple guess {simple.id} has no {plan.repeats} finished trainings on "
            "this data, and after this test it can't be tested any more. Fix it and "
            "use factory experiment run --again, or take the mark simple = true away"
        )
    return chosen


def _refuse_missing(
    folder: Path,
    waiting: list[Result],
    trained: dict[tuple[str, int], Result],
    started: bool,
) -> None:
    gone = sorted(
        {one.id for one in waiting if not _has(folder, trained.get((one.id, one.seed)))}
    )
    if not gone:
        return
    if started:
        what = "The test has begun, so go on with it on the computer that trained them"
    else:
        what = (
            "They were trained on another one, or deleted when others were better. "
            "factory experiment run trains them again if the plan has hours left"
        )
    names = ", ".join(gone)
    raise ExperimentError(
        f"the models of {names} are not on this computer or have changed. {what}"
    )


def _tests(results: list[Result], kept: str) -> list[Result]:
    return [one for one in results if one.kind == TEST and one.kept == kept]


def final_started(results: list[Result], kept: str) -> bool:
    """If the kept-aside data was used, so that run refuses more training."""
    return bool(_tests(results, kept))


def count_left(plan: Plan, tries: list[Try], results: list[Result], data: str) -> int:
    """How many trainings run would do now, without again."""
    return len(_waiting(plan, tries, results, data, again=False))


def current_fingerprints(folder: Path, plan: Plan) -> tuple[str, str]:
    return fingerprints(_root(folder), plan)


def refuse_shared(folder: Path, plan: Plan) -> None:
    """Fail if data is also kept aside. Works before the data is there."""
    root = _root(folder)
    for one, other in itertools.product(plan.data, plan.test_data):
        first, second = (root / one).resolve(), (root / other).resolve()
        if (
            first.is_relative_to(second)
            or second.is_relative_to(first)
            or (first.is_file() and second.is_file() and first.samefile(second))
        ):
            raise ExperimentError(_shared(other))


def _shared(name: str) -> str:
    return f"{name} is in data and in test_data, so it isn't kept aside"


def fingerprints(root: Path, plan: Plan) -> tuple[str, str]:
    """One for all data and one for the kept-aside part. They change with any file."""
    files = _data_files(root, plan)
    lines = []
    for name, path in files:
        with path.open("rb") as file:
            content = hashlib.file_digest(file, "sha256").hexdigest()
        lines.append((name, content))
    kept = [line for line in lines if line[0].startswith(TEST_DATA)]
    return _hash(lines), _hash(kept)


def _hash(lines: list) -> str:
    return hashlib.sha256(json.dumps(lines).encode()).hexdigest()[:12]


def _stamp(root: Path, plan: Plan) -> list:
    """Check file metadata around each command without rehashing all inputs."""
    files = ((name, path.stat()) for name, path in _data_files(root, plan))
    return [
        (
            name,
            stat.st_dev,
            stat.st_ino,
            stat.st_size,
            stat.st_mtime_ns,
            stat.st_ctime_ns,
        )
        for name, stat in files
    ]


def _check_data(root: Path, plan: Plan, stamp: list) -> None:
    try:
        if _stamp(root, plan) == stamp:
            return
    except (ExperimentError, OSError):
        pass
    raise ExperimentError("the data changed during the run or became unavailable")


def _save_checked(
    root: Path,
    folder: Path,
    plan: Plan,
    stamp: list,
    result: Result,
    model_record: Result | None = None,
) -> None:
    """Charge elapsed time without crediting an unverified score."""
    reason = "data changed or became unavailable"
    try:
        _check_data(root, plan, stamp)
        if model_record is not None and not _has(folder, model_record):
            reason = "model changed or became unavailable during the final test"
            raise ExperimentError(
                f"{reason}. Restore the original model and retry final"
            )
    except ExperimentError:
        failed = replace(
            result,
            status=FAILED,
            why=reason,
            score=None,
            details={},
            mistakes=(),
        )
        experiment.save(folder, failed)
        raise
    experiment.save(folder, result)


def _data_files(root: Path, plan: Plan) -> list[tuple[str, Path]]:
    files: dict[str, Path] = {}
    # Resolved paths catch symlinks but hard links have distinct paths.
    training_files = set()
    for kind, names in ((DATA, plan.data), (TEST_DATA, plan.test_data)):
        for name in names:
            place = root / name
            if not place.exists():
                raise ExperimentError(f"the data {name} is not here")
            found = [place] if place.is_file() else list(_inside(place))
            if not found:
                raise ExperimentError(f"the data {name} has no files")
            for path in found:
                files[f"{kind} {name} {path.relative_to(place).as_posix()}"] = path
                info = path.stat()
                key = (info.st_dev, info.st_ino) if info.st_ino else path.resolve()
                if kind == DATA:
                    training_files.add(key)
                elif key in training_files:
                    raise ExperimentError(_shared(path.name))
    return sorted(files.items())


def _inside(place: Path) -> Iterator[Path]:
    """All files of a folder, also behind links."""
    seen = set()
    for folder, folders, names in os.walk(place, followlinks=True):
        # A link can lead back to a folder above it.
        if (real := Path(folder).resolve()) in seen:
            folders.clear()
            continue
        seen.add(real)
        folders.sort()
        for name in names:
            path = Path(folder, name)
            if name not in NOT_DATA and not path.exists():
                raise ExperimentError(f"the data {path} is a link to nothing")
            if name not in NOT_DATA and path.is_file():
                yield path


def _waiting(
    plan: Plan,
    tries: list[Try],
    results: list[Result],
    data: str,
    again: bool,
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


def _without_model(
    folder: Path, plan: Plan, tries: list[Try], results: list[Result], data: str
) -> list[tuple[Try, int]]:
    """Trainings of the finalists that have a score, but no model on this computer."""
    listed = {one.id: one for one in tries}
    best = _finalists(plan, tries, results, data)
    return [(listed[one.id], one.seed) for one in best if not _has(folder, one)]


def _train(
    root: Path,
    folder: Path,
    plan: Plan,
    one: Try,
    seed: int,
    source: _Source,
    left: float,
) -> Result:
    model = folder / MODELS / f"{one.id}-{seed}"
    # First this, so that a training that is cut off leaves no model that counts.
    model.with_name(f"{model.name}{MAKER}").unlink(missing_ok=True)
    shutil.rmtree(model, ignore_errors=True)
    model.mkdir(parents=True)
    longest = plan.minutes * 60 if plan.minutes else math.inf
    limit = min(left, longest)
    outcome = _do(root, plan.train, one.settings, seed, model, limit)
    if outcome.status == STOPPED and longest <= left:
        why = f"took longer than {plan.minutes:g} minutes"
        outcome = _Outcome(FAILED, outcome.seconds, why)
    return _record(TRAIN, folder, one, seed, source, outcome)


def _source(root: Path, folder: Path, plan: Plan, data: str, kept: str) -> _Source:
    commit = git.run(root, "rev-parse", "HEAD").strip()
    return _Source(data, kept, _code(root, folder, plan), commit)


def _record(
    kind: str,
    folder: Path,
    one: Try | Result,
    seed: int,
    source: _Source,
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
        why=outcome.why,
        score=outcome.score,
        size=sum(path.stat().st_size for path in model.rglob("*") if path.is_file()),
        details=outcome.details or {},
        mistakes=outcome.mistakes,
        **asdict(source),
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
    found = experiment.result_json(path.read_text(encoding="utf-8"))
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
    """The trainings of the best three, and of the simple guess if it is another one."""
    groups = experiment.complete(tries, results, data, plan.repeats)
    best = experiment.ranked(plan, groups)[:FINALISTS]
    simple = experiment.simple_guess(tries)
    if simple and simple.id in groups and simple.id not in best:
        best.append(simple.id)
    return [result for id in best for result in groups[id]]


def _delete_worse_models(
    folder: Path, plan: Plan, tries: list[Try], results: list[Result], data: str
) -> None:
    """Only the finalists can still be needed, and models can be big."""
    groups = experiment.complete(tries, results, data, plan.repeats)
    needed = {one.id for one in _finalists(plan, tries, results, data)}
    for id in groups.keys() - needed:
        for result in groups[id]:
            shutil.rmtree(_model(folder, result), ignore_errors=True)
    last = results[-1]
    if last.status != DONE:
        shutil.rmtree(_model(folder, last), ignore_errors=True)


def _model(folder: Path, result: Result) -> Path:
    return folder / MODELS / f"{result.id}-{result.seed}"


def _has(folder: Path, result: Result | None) -> bool:
    """If the finished model of exactly this training is here."""
    if not result or not _model(folder, result).is_dir():
        return False
    maker = _maker(folder, result)
    if not maker.is_file():
        return False
    try:
        marker = maker.read_bytes()
        # Older markers recorded only which training produced the folder.
        if marker == _identity(result).encode():
            return True
        return marker == _model_marker(folder, result).encode()
    except (ExperimentError, OSError):
        return False


def _model_marker(folder: Path, result: Result) -> str:
    """Bind the training record to a local snapshot without logging filenames."""
    model = _model(folder, result)
    files = []
    pending = [model]
    while pending:
        directory = pending.pop()
        for path in sorted(directory.iterdir()):
            if path.is_file():
                with path.open("rb") as stream:
                    digest = hashlib.file_digest(stream, "sha256").hexdigest()
                files.append((path.relative_to(model).as_posix(), digest))
            elif path.is_dir() and not path.is_symlink():
                pending.append(path)
            else:
                raise ExperimentError("save regular model files in the model folder")
    fingerprint = hashlib.sha256(json.dumps(files).encode()).hexdigest()
    return f"v2:{_identity(result)}:{fingerprint}"


def _maker(folder: Path, result: Result) -> Path:
    """The file that says which training made the model next to it."""
    model = _model(folder, result)
    return model.with_name(f"{model.name}{MAKER}")


def _identity(result: Result) -> str:
    return _hash([asdict(result)])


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
    with (place / ".lock").open("w") as lock, _end_like_ctrl_c():
        if fcntl:
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                raise ExperimentError("this experiment is running already") from None
        yield


@contextlib.contextmanager
def _end_like_ctrl_c():
    """Also stop the training when the window is closed or the program is ended."""

    def stop(*_):
        raise KeyboardInterrupt

    names = ("SIGTERM", "SIGHUP")  # Windows lacks the second.
    signals = [getattr(signal, name) for name in names if hasattr(signal, name)]
    before = {}
    if threading.current_thread() is threading.main_thread():
        for one in signals:
            # nohup ignores a closed window on purpose.
            if signal.getsignal(one) is not signal.SIG_IGN:
                before[one] = signal.signal(one, stop)
    try:
        yield
    finally:
        for one, handler in before.items():
            signal.signal(one, handler)
