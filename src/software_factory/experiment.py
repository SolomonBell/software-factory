"""Reads the plan of a machine learning experiment and its results.

An experiment is a folder. The owner approves plan.toml, which says what may be tried
and for how long. The factory adds tries to tries.toml, and they have to stay inside the
plan. Each training is one line in results.jsonl, also a failed one.
"""

import hashlib
import itertools
import json
import math
import os
import shutil
import tomllib
from dataclasses import asdict, dataclass, field, replace
from pathlib import Path
from tempfile import NamedTemporaryFile

from software_factory.errors import FactoryError

PLAN = "plan.toml"
TRIES = "tries.toml"
RESULTS = "results.jsonl"
PAGE = "comparison.md"  # What the owner reads to pick a model.
MODELS = "models"  # Only on the computer that trained them.
FINALISTS = 3
LARGEST = 1e100  # A bigger number is a mistake, and adding some up could fail.
MOST = 10_000  # Settings to try. More is most likely a mistake.

DONE = "done"
FAILED = "failed"
STOPPED = "stopped"  # The hours of the plan ran out.
STARTED = "started"  # A test that may have seen the kept-aside data.
TRAIN = "train"
TEST = "test"

Value = str | int | float | bool


class ExperimentError(FactoryError):
    """The experiment can't go on. Says why, one problem each."""


@dataclass(frozen=True)
class Range:
    lowest: float
    highest: float

    def allows(self, value: Value) -> bool:
        return is_number(value) and self.lowest <= value <= self.highest

    def __str__(self) -> str:
        return f"{self.lowest} to {self.highest}"


@dataclass(frozen=True)
class Choice:
    values: tuple[Value, ...]

    def allows(self, value: Value) -> bool:
        return any(_same(value, one) for one in self.values)

    def __str__(self) -> str:
        return ", ".join(show(value) for value in self.values)


@dataclass(frozen=True)
class Plan:
    goal: str
    score: str  # What the score measures.
    higher_is_better: bool
    hours: float  # For all trainings together.
    train: str
    test: str
    data: tuple[str, ...]
    test_data: tuple[str, ...]
    space: dict[str, Range | Choice]
    repeats: int = 1
    minutes: float | None = None  # For one training.


@dataclass(frozen=True)
class Try:
    """One choice of settings."""

    name: str
    why: str
    settings: dict[str, Value]
    simple: bool = False  # The simple guess that the others have to beat.

    @property
    def id(self) -> str:
        text = json.dumps(self.settings, sort_keys=True)
        return hashlib.sha256(text.encode()).hexdigest()[:10]


@dataclass(frozen=True)
class Result:
    kind: str  # TRAIN or TEST.
    id: str
    name: str
    settings: dict[str, Value]
    seed: int
    status: str
    date: str
    seconds: float
    data: str  # Fingerprint of all data, also the kept-aside part.
    kept: str  # Fingerprint of the kept-aside part.
    code: str  # Fingerprint of the project without this experiment.
    commit: str
    why: str = ""  # It failed.
    score: float | None = None
    size: int = 0  # Of the model, in bytes.
    details: dict[str, float] = field(default_factory=dict)
    mistakes: tuple[str, ...] = ()


def load_plan(folder: Path) -> Plan:
    data = _toml(folder / PLAN)
    problems = []
    known = {
        *("goal", "score", "better", "hours", "minutes_per_training", "repeats"),
        *("train", "test", "data", "test_data", "space"),
    }
    if unknown := sorted(data.keys() - known):
        problems.append(f"unknown: {', '.join(unknown)}")
    for name in ("goal", "score", "train", "test"):
        if not (isinstance(data.get(name), str) and data[name].strip()):
            problems.append(f"{name} must be text")
    if data.get("better") not in ("higher", "lower"):
        problems.append('better must be "higher" or "lower"')
    if not _is_above_zero(data.get("hours")):
        problems.append("hours must be a number above 0")
    if "minutes_per_training" in data and not _is_above_zero(
        data["minutes_per_training"]
    ):
        problems.append("minutes_per_training must be a number above 0")
    repeats = data.get("repeats", 1)
    if type(repeats) is not int or repeats < 1:
        problems.append("repeats must be a whole number of at least 1")
    for name in ("data", "test_data"):
        paths = data.get(name)
        if not (isinstance(paths, list) and paths and all(map(_is_text, paths))):
            problems.append(f"{name} must be a list of files or folders")
    space = {}
    found = data.get("space")
    if not (isinstance(found, dict) and found):
        problems.append("[space] must list the settings that may be tried")
    else:
        for name, value in found.items():
            if (allowed := _allowed(value)) is None:
                problems.append(
                    f"space.{name} must be a list of values, or numbers such as "
                    "{ from = 1, to = 10 }"
                )
            else:
                space[name] = allowed
    if problems:
        raise ExperimentError([f"{PLAN}: {problem}" for problem in problems])
    return Plan(
        goal=data["goal"].strip(),
        score=data["score"].strip(),
        higher_is_better=data["better"] == "higher",
        hours=data["hours"],
        train=data["train"],
        test=data["test"],
        data=tuple(data["data"]),
        test_data=tuple(data["test_data"]),
        space=space,
        repeats=repeats,
        minutes=data.get("minutes_per_training"),
    )


def load_tries(folder: Path, plan: Plan) -> list[Try]:
    """Every choice of settings, in the order to try them, each only once."""
    data = _toml(folder / TRIES)
    entries = data.get("try")
    if data.keys() != {"try"} or not (isinstance(entries, list) and entries):
        raise ExperimentError(f"{TRIES} must be a list of [[try]] and nothing else")
    tries: dict[str, Try] = {}
    problems = []
    marked = [
        str(number)
        for number, entry in enumerate(entries, start=1)
        if isinstance(entry, dict) and entry.get("simple") is True
    ]
    if len(marked) > 1:
        problems.append(
            f"{TRIES}: only one try can be the simple guess, but these are marked: "
            f"{', '.join(marked)}"
        )
    for number, entry in enumerate(entries, start=1):
        if found := _problems(entry, plan):
            problems += [f"{TRIES}, try {number}: {problem}" for problem in found]
            continue
        # A list means that each of its values is tried, with each value of the others.
        names = sorted(entry["settings"])
        lists = [_as_list(entry["settings"][name]) for name in names]
        if len(tries) + math.prod(map(len, lists)) > MOST:
            raise ExperimentError(f"{TRIES} has more than {MOST:,} settings to try")
        ids = set()
        for values in itertools.product(*lists):
            one = Try(
                entry["name"], entry["why"], dict(zip(names, values, strict=True))
            )
            tries.setdefault(one.id, one)
            ids.add(one.id)
        if not entry.get("simple"):
            continue
        if len(ids) > 1:
            problems.append(
                f"{TRIES}, try {number}: the simple guess must be one choice of "
                f"settings, not {len(ids)}"
            )
        # An entry before this one may have the same settings, without the mark.
        tries |= {id: replace(tries[id], simple=True) for id in ids}
    if problems:
        raise ExperimentError(problems)
    return list(tries.values())


def simple_guess(tries: list[Try]) -> Try | None:
    return next((one for one in tries if one.simple), None)


def result_json(text: str) -> object:
    """Refuse ambiguous records in both command output and saved history."""

    def unique(pairs):
        fields = dict(pairs)
        if len(fields) != len(pairs):
            raise ValueError("duplicate result field")
        return fields

    return json.loads(text, object_pairs_hook=unique)


def load_results(folder: Path) -> list[Result]:
    path = folder / RESULTS
    try:
        lines = path.read_text(encoding="utf-8").split("\n")
    except FileNotFoundError:
        return []
    except (OSError, UnicodeDecodeError) as error:
        raise ExperimentError(f"can't read {path}: {error}") from None
    results = []
    for number, line in enumerate(lines, start=1):
        if not line.strip():
            continue
        try:
            results.append(_result(result_json(line)))
        except (TypeError, ValueError, RecursionError):
            raise ExperimentError(f"{path}, line {number} is not a result") from None
    return results


def _append(file, result: Result) -> None:
    line = json.dumps(asdict(result), allow_nan=False).encode("utf-8") + b"\n"
    # A complete JSON object at EOF is readable even without its newline.
    if file.seek(0, 2):
        file.seek(-1, 2)
        if file.read(1) != b"\n":
            line = b"\n" + line
    file.write(line)


def save(folder: Path, result: Result) -> None:
    with (folder / RESULTS).open("a+b") as file:
        _append(file, result)


def save_finalists(folder: Path, started: list[Result]) -> None:
    """Freeze every selection together under the experiment's writer lock."""
    history = folder / RESULTS
    if history.is_symlink() or history.stat().st_nlink != 1:
        raise ExperimentError(
            "final selection requires results.jsonl without symbolic or hard links"
        )
    # Keep unfinished copies out of the worktree checks on a later restart.
    stream = NamedTemporaryFile(dir=folder / MODELS, delete=False)
    temporary = Path(stream.name)
    try:
        with stream:
            with history.open("rb") as previous:
                shutil.copyfileobj(previous, stream)
            for result in started:
                _append(stream, result)
            stream.flush()
            os.fsync(stream.fileno())
        temporary.replace(history)
    finally:
        temporary.unlink(missing_ok=True)


def _result(found: object) -> Result:
    if not isinstance(found, dict):
        raise ValueError
    mistakes = found.get("mistakes", [])
    if not isinstance(mistakes, list):
        raise ValueError
    result = Result(**found | {"mistakes": tuple(mistakes)})
    texts = (
        *(result.id, result.name, result.why),
        *(result.data, result.kept, result.code, result.commit),
    )
    if not (
        result.kind in (TRAIN, TEST)
        and result.status in (DONE, FAILED, STOPPED, STARTED)
        and all(isinstance(text, str) for text in texts)
        and isinstance(result.settings, dict)
        and all(map(_is_value, result.settings.values()))
        and isinstance(result.details, dict)
        and all(map(is_number, result.details.values()))
        and all(isinstance(text, str) for text in result.mistakes)
        and type(result.seed) is int
        and result.seed >= 0
        and is_number(result.seconds)
        and result.seconds >= 0
        and type(result.size) is int
        and result.size >= 0
        and (result.status == DONE) == is_number(result.score)
    ):
        raise ValueError
    return result


def trained(results: list[Result], data: str) -> dict[tuple[str, int], Result]:
    """The newest training for each choice of settings and seed, on this data.

    One that worked stays, even if a later one failed.
    """
    newest: dict[tuple[str, int], Result] = {}
    for result in results:
        if result.kind != TRAIN or result.data != data:
            continue
        before = newest.get((result.id, result.seed))
        if not before or before.status != DONE or result.status == DONE:
            newest[result.id, result.seed] = result
    return newest


def complete(
    tries: list[Try], results: list[Result], data: str, repeats: int
) -> dict[str, list[Result]]:
    """The trainings of each choice of settings for which all repeats worked."""
    found = trained(results, data)
    groups = {}
    for one in tries:
        group = [found.get((one.id, seed)) for seed in range(repeats)]
        if all(result and result.status == DONE for result in group):
            groups[one.id] = group
    return groups


def ranked(plan: Plan, groups: dict[str, list[Result]]) -> list[str]:
    """The ids of groups of trainings, the best mean score first."""
    sign = -1 if plan.higher_is_better else 1
    return sorted(groups, key=lambda id: sign * mean(groups[id]))


def mean(group: list[Result]) -> float:
    return math.fsum(result.score for result in group) / len(group)


def used_hours(results: list[Result]) -> float:
    """What all trainings took, also failed ones and those on older data."""
    return sum(one.seconds for one in results if one.kind == TRAIN) / 3600


def seconds_left(plan: Plan, results: list[Result]) -> float:
    """The time of the plan that is left for training. Below 0 if it took longer."""
    return plan.hours * 3600 - used_hours(results) * 3600


def in_words(seconds: float) -> str:
    """A length of time for people, such as 1 second or 2.5 minutes."""
    if round(seconds, 1) <= 0:
        return "less than 0.1 seconds"
    for length, unit in ((1, "second"), (60, "minute")):
        # Rounded first, so that 59.99 seconds are 1 minute and not 60 seconds.
        if round(seconds / length, 1) < 60:
            return amount(f"{seconds / length:.1f}", unit)
    return amount(f"{seconds / 3600:.1f}", "hour")


def amount(number: str, unit: str) -> str:
    """The number with its unit, which gets an s unless the number is 1."""
    number = number.removesuffix(".0")
    return f"{number} {unit}" if number == "1" else f"{number} {unit}s"


def describe(settings: dict[str, Value]) -> str:
    return ", ".join(f"{name} {show(value)}" for name, value in settings.items())


def show(value: Value) -> str:
    return value if isinstance(value, str) else json.dumps(value)


def never_tried(plan: Plan, settings: list[dict[str, Value]]) -> list[str]:
    """What the plan allows and these settings leave out, one line for each setting."""
    lines = []
    for name, allowed in plan.space.items():
        # An older plan may have allowed other values.
        used = [one[name] for one in settings if name in one]
        used = [value for value in used if allowed.allows(value)]
        if isinstance(allowed, Choice):
            left = [
                value
                for value in allowed.values
                if not any(_same(value, one) for one in used)
            ]
            if left:
                lines.append(f"{name}: {', '.join(map(show, left))}")
        else:
            values = ", ".join(map(show, sorted(set(used))))
            but = f" except {values}" if values else ""
            lines.append(f"{name}: anything from {allowed}{but}")
    return lines


def overview(plan: Plan, tries: list[Try]) -> str:
    """The plan in plain words, for the owner to approve."""
    trainings = len(tries) * plan.repeats
    better = "higher" if plan.higher_is_better else "lower"
    lines = [
        f"Goal: {plan.goal}",
        f"Score: {plan.score}, {better} is better",
        f"To try: {len(tries)} choices of settings, {plan.repeats} times each, "
        f"so {trainings} trainings",
        f"Time: at most {plan.hours:g} hours for all of them together",
    ]
    if plan.minutes:
        lines.append(f"One training may take at most {plan.minutes:g} minutes")
    if simple := simple_guess(tries):
        lines.append(f"Simple guess to beat: {describe(simple.settings)}")
    lines += ["", "What may be tried:"]
    lines += [f"  {name}: {allowed}" for name, allowed in plan.space.items()]
    lines += ["", "What is on the list:"]
    for (name, why), group in itertools.groupby(tries, lambda one: (one.name, one.why)):
        lines.append(f"  {name}: {why}")
        lines += [f"    {describe(one.settings)}" for one in group]
    if left := never_tried(plan, [one.settings for one in tries]):
        lines += ["", "What the list leaves out:", *(f"  {line}" for line in left)]
    return "\n".join(lines)


def _problems(entry: object, plan: Plan) -> list[str]:
    needed = {"name", "why", "settings"}
    if not isinstance(entry, dict) or entry.keys() - {"simple"} != needed:
        return ["must have name, why and settings. Only simple may be added"]
    problems = [
        f"{name} must be one line of text"
        for name in ("name", "why")
        if not (_is_text(entry[name]) and len(entry[name].splitlines()) == 1)
    ]
    if not isinstance(entry.get("simple", False), bool):
        problems.append("simple must be true or false")
    settings = entry["settings"]
    if not isinstance(settings, dict) or not settings:
        return [*problems, "settings must have at least one setting"]
    for name, value in settings.items():
        if name not in plan.space:
            problems.append(f"{name} is not in the plan")
            continue
        if value == []:
            problems.append(f"{name} has no values")
        for one in _as_list(value):
            if not plan.space[name].allows(one):
                allowed = plan.space[name]
                problems.append(f"{name} can't be {one}. The plan allows {allowed}")
    return problems


def _allowed(value: object) -> Range | Choice | None:
    if isinstance(value, dict):
        if value.keys() != {"from", "to"} or not all(map(is_number, value.values())):
            return None
        if value["from"] > value["to"]:
            return None
        return Range(value["from"], value["to"])
    if isinstance(value, list) and value and all(map(_is_value, value)):
        return Choice(tuple(value))
    return None


def _toml(path: Path) -> dict:
    try:
        return tomllib.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError, RecursionError) as error:
        raise ExperimentError(f"can't read {path}: {error}") from None


def _as_list(value: object) -> list:
    return value if isinstance(value, list) else [value]


def _is_text(value: object) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _is_value(value: object) -> bool:
    return isinstance(value, str | bool) or is_number(value)


def is_number(value: object) -> bool:
    # Python counts true and false as numbers.
    return type(value) in (int, float) and abs(value) < LARGEST


def _is_above_zero(value: object) -> bool:
    return is_number(value) and value > 0


def _same(one: Value, other: Value) -> bool:
    return isinstance(one, bool) == isinstance(other, bool) and one == other
