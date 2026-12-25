"""Finds which waiting tasks could be built at the same time.

Two tasks clash if their plans could change the same file. A task that lists no
files clashes with every other, because nobody knows what it will change.
"""

import json
import re
from dataclasses import dataclass
from functools import cache

MAX_TASKS = 30  # Every group is weighed, and that gets slow with many more.
KEYS = ("number", "files")


class TogetherError(Exception):
    """The list of tasks can't be used. Lists every problem found."""

    def __init__(self, problems: list[str]):
        self.problems = problems
        super().__init__("; ".join(problems))


@dataclass(frozen=True)
class Task:
    number: int
    files: tuple[str, ...]  # As given. They are only cleaned up to compare them.


def parse(text: str) -> list[Task]:
    """Read the tasks, and put them in order of their numbers."""
    try:
        items = json.loads(text)
    except (ValueError, RecursionError) as error:
        raise TogetherError([f"the input is not valid JSON: {error}"]) from None
    if not isinstance(items, list):
        raise TogetherError(["the input must be a list of tasks"])

    problems, tasks, seen = [], [], set()
    if len(items) > MAX_TASKS:
        problems.append(f"at most {MAX_TASKS} tasks fit, and there are {len(items)}")
    for position, item in enumerate(items, 1):
        wrong = _item_problems(item)
        problems += [f"item {position}: {problem}" for problem in wrong]
        if wrong:
            continue
        if item["number"] in seen:
            problems.append(f"item {position}: task {item['number']} is already listed")
        seen.add(item["number"])
        tasks.append(Task(item["number"], tuple(item["files"])))
    if problems:
        raise TogetherError(problems)
    return sorted(tasks, key=lambda task: task.number)


def _item_problems(item) -> list[str]:
    if not isinstance(item, dict):
        return ["it must be an object with number and files"]
    problems = [f"{key} is missing" for key in KEYS if key not in item]
    problems += [f"unknown key {key!r}" for key in item if key not in KEYS]
    # In Python, True counts as an int, so rule it out by type.
    number = item.get("number", 1)
    if type(number) is not int or number < 1:
        problems.append("number must be a whole number, 1 or more")
    files = item.get("files", [])
    if not isinstance(files, list):
        return [*problems, "files must be a list"]
    return problems + [found for file in files if (found := _file_problem(file))]


def _file_problem(file) -> str | None:
    if not isinstance(file, str) or not file.strip():
        return f"each file must be text that isn't blank, not {file!r}"
    path = file.replace("\\", "/")
    if path.startswith("/"):
        return f"{file!r} must be a path inside the project, without a / in front"
    if ".." in path.split("/"):
        return f"{file!r} must not contain .."
    if not _clean(file):
        return f"{file!r} doesn't name a file"
    if path.endswith(("/", "/.")):
        return f"{file!r} is a folder: use {_clean(file) + '/**'!r} for all of it"
    return None


def _clean(file: str) -> str:
    """The same path without the parts that change nothing, such as ./"""
    parts = file.replace("\\", "/").split("/")
    return "/".join(part for part in parts if part not in ("", "."))


@cache
def _tokens(file: str) -> tuple[str, ...]:
    """Split a pattern as settings._matches does, with other text per character.

    There, **/ stands for nothing or for ** and then /. Here "skip" goes in front
    of those two, and says that they may be left out.
    """
    tokens = []
    for token in re.findall(r"\*\*/|\*\*|\*|\?|[^*?]", _clean(file), re.DOTALL):
        if token == "**/":
            tokens += ["skip", "**", "/"]
        else:
            # Ignore case. One letter, İ, becomes two characters in lower case.
            tokens.append(token.lower()[0] if len(token) == 1 else token)
    return tuple(tokens)


def overlap(a: str, b: str) -> bool:
    """Whether some path matches both. Each can be a file or a pattern.

    Walks through both at once. A pair says how far each one has got.
    """
    first, second = _tokens(a), _tokens(b)
    todo, seen = [(0, 0)], {(0, 0)}
    while todo:
        i, j = todo.pop()
        if (i, j) == (len(first), len(second)):
            return True
        # Move on in one of them without using up a character of the path.
        steps = [(i + n, j) for n in _free_steps(first, i)]
        steps += [(i, j + n) for n in _free_steps(second, j)]
        # Or use up one character that both accept.
        if i < len(first) and j < len(second) and _share(first[i], second[j]):
            steps.append((_after(first, i), _after(second, j)))
        todo += set(steps) - seen
        seen.update(steps)
    return False


def _free_steps(tokens: tuple[str, ...], at: int) -> tuple[int, ...]:
    token = tokens[at] if at < len(tokens) else ""
    return {"*": (1,), "**": (1,), "skip": (1, 3)}.get(token, ())


def _after(tokens: tuple[str, ...], at: int) -> int:
    """The position after one character. Stars can take another."""
    return at if tokens[at] in ("*", "**") else at + 1


def _share(a: str, b: str) -> bool:
    """Whether one character can match both tokens."""
    if "skip" in (a, b):
        return False
    wild = ("*", "?", "**")
    if a in wild and b in wild:
        return True
    if a in wild:
        a, b = b, a
    return a == b or b == "**" or (b in wild and a != "/")


def _clash(a: Task, b: Task) -> tuple[str, str] | None:
    """The first file of each that could be the same one."""
    pairs = ((x, y) for x in a.files for y in b.files)
    return next((pair for pair in pairs if overlap(*pair)), None)


def group(tasks: list[Task]) -> list[Task]:
    """The largest group without a clash. The lowest numbers win a tie."""
    tasks = sorted(tasks, key=lambda task: task.number)
    clashes = {
        task.number: {
            other.number
            for other in tasks
            if other != task
            and (not task.files or not other.files or _clash(task, other))
        }
        for task in tasks
    }
    best = _largest([task.number for task in tasks], clashes)
    return [task for task in tasks if task.number in best]


def _largest(numbers: list[int], clashes: dict[int, set[int]]) -> list[int]:
    """Compare the best group with the first number to the best one without it."""
    if not numbers:
        return []
    first, *rest = numbers
    free = [number for number in rest if number not in clashes[first]]
    with_first = [first, *_largest(free, clashes)]
    if len(rest) - len(free) <= 1:
        return with_first  # Leaving it out makes room for one other at most.
    without = _largest(rest, clashes)
    return without if len(without) > len(with_first) else with_first


def lines(tasks: list[Task]) -> list[str]:
    """The group, and why each other task has to wait."""
    if not tasks:
        return ["No tasks given."]
    chosen = group(tasks)
    found = [f"Together: {', '.join(str(task.number) for task in chosen)}"]
    waiting = [task for task in tasks if task not in chosen]
    if waiting:
        found.append("Waiting:")
    for task in waiting:
        found += [f"  {task.number}: {reason}" for reason in _reasons(task, chosen)]
    return found


def _reasons(task: Task, chosen: list[Task]) -> list[str]:
    if not task.files:
        return ["lists no files, so it can't be grouped"]
    reasons = []
    for other in chosen:
        if not other.files:
            reasons.append(f"clashes with {other.number}, which lists no files")
        elif pair := _clash(task, other):
            mine, theirs = pair
            note = "" if mine == theirs else f" ({other.number} lists {theirs})"
            reasons.append(f"clashes with {other.number} on {mine}{note}")
    return reasons
