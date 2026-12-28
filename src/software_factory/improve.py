"""Decides if a change to the builder's instructions made its work better.

The factory may suggest changes to its own instructions. This code, which it may not
change, says what such a change may touch and when a score is clearly better.
"""

import json
import re
from collections import Counter
from dataclasses import dataclass
from math import comb
from pathlib import Path

from software_factory import benchmark, git
from software_factory.errors import FactoryError

# What the builder's first try is worth, before the reviewer finds its mistakes. The
# scores of the whole factory are in another file, because they mean something else.
RESULTS = f"{benchmark.FOLDER}/first-builds.jsonl"
# A change is tested on the smallest model, because it makes the most mistakes and costs
# the least. The other one only shows that the change doesn't harm its work.
MODEL = "haiku"
MODELS = (MODEL, "sonnet")
BUILDER = ".claude/agents/builder.md"
HELD_BACK = "held back"

# Agents don't work the same way twice, so a small gain can be luck. This is the
# chance of seeing such a gain, or a bigger one, when nothing really changed.
LUCK = 0.1
ROUNDS = 2  # Each version does every task at least this often.


class NotComparable(FactoryError):
    """The two versions can't be compared. Says why."""


@dataclass(frozen=True)
class Count:
    solved: int
    total: int

    def __str__(self) -> str:
        return f"{self.solved} of {self.total}"


@dataclass(frozen=True)
class Comparison:
    old: Count
    new: Count
    old_held_back: Count
    new_held_back: Count

    @property
    def luck(self) -> float:
        return chance(self.old, self.new)

    @property
    def is_better(self) -> bool:
        """Better overall, and not worse on the tasks nobody could aim for."""
        held = self.new_held_back.solved >= self.old_held_back.solved
        return self.luck <= LUCK and held

    def text(self) -> str:
        if self.is_better:
            verdict = "Clearly better. The owner can decide on it."
        elif self.luck <= LUCK:
            verdict = "Not better: it did worse on the held-back tasks."
        else:
            verdict = "Not clearly better, so don't suggest it."
        return "\n".join(
            [
                "| | Old | New |",
                "| --- | --- | --- |",
                f"| Tasks solved | {self.old} | {self.new} |",
                f"| Of these, held back | {self.old_held_back} "
                f"| {self.new_held_back} |",
                "",
                f"Chance that luck alone gives this gain: {self.luck:.0%}",
                verdict,
            ]
        )


def check(root: Path, old: str, new: str) -> list[str]:
    """Problems with a suggested change, apart from its score."""
    start = git.run(root, "merge-base", "--end-of-options", old, new).strip()
    if start != _commit(root, old):
        return [f"{new} must build on {old}, or the scores compare something else"]
    names = git.run(root, "diff", "--name-only", "--no-renames", "-z", start, new)
    # The results of the runs are saved on the same branch.
    changed = [name for name in names.split("\0") if name and name != RESULTS]
    problems = [
        f"only {BUILDER} may change, not {name}" for name in changed if name != BUILDER
    ]
    if BUILDER not in changed:
        problems.append(f"{BUILDER} is still the same")
    before, after = _show(root, start, BUILDER), _show(root, new, BUILDER)
    if _heading(before) != _heading(after):
        problems.append(f"{BUILDER}: its name, description and tools must stay")
    kept = _sentences(after)
    # Any sentence can be a safety rule, so a change may only add to them.
    problems += [
        f"{BUILDER}: this is gone or changed: {sentence}"
        for sentence in _sentences(before)
        if sentence not in kept
    ]
    return problems + _later_problems(root, start, new)


def _later_problems(root: Path, old: str, new: str) -> list[str]:
    """Problems with what came after the change, up to what is checked out.

    The results are saved there, and all of it would go into the pull request.
    """
    if git.run(root, "status", "--porcelain").strip():
        return ["some work here is not committed"]
    new = _commit(root, new)
    if git.run(root, "merge-base", new, "HEAD").strip() != new:
        return ["check out the branch with the change and its results first"]
    problems = []
    commits = git.run(root, "rev-list", "--reverse", f"{old}..HEAD").split()
    for commit in commits:
        before, after = (_show(root, c, RESULTS) for c in (f"{commit}^", commit))
        if not after.startswith(before):
            problems.append(f"{commit[:7]} changes earlier lines in {RESULTS}")
    names = git.run(root, "diff", "--name-only", "--no-renames", "-z", new, "HEAD")
    problems += [
        f"only results may be added after the change, not {name}"
        for name in names.split("\0")
        if name and name != RESULTS
    ]
    return problems


def compare(root: Path, old: str, new: str) -> Comparison:
    """Compare two versions by what MODEL did, as saved for their commits."""
    lines = _results(root)
    counts = {}
    for name in (old, new):
        commit = _commit(root, name)
        counts[name] = [
            r for r in lines if _is_for(r, commit) and r.get("model") == MODEL
        ]
    all_old, all_new = (_count(counts[name]) for name in (old, new))
    # One round is enough to give up, but never enough to call a change better.
    gave_up = all_new.solved <= all_old.solved and not _gaps(root, counts, 1)
    if not gave_up and (problems := _gaps(root, counts, ROUNDS)):
        raise NotComparable(problems)
    held_old, held_new = (
        _count([r for r in counts[name] if r["task"] == HELD_BACK])
        for name in (old, new)
    )
    return Comparison(all_old, all_new, held_old, held_new)


def chance(old: Count, new: Count) -> float:
    """How often luck alone would give the new version this many or more.

    This is Fisher's exact test: deal the same solved tasks out at random.
    """
    solved, total = old.solved + new.solved, old.total + new.total
    most = min(new.total, solved)
    ways = sum(
        comb(new.total, n) * comb(old.total, solved - n)
        for n in range(new.solved, most + 1)
        if solved - n <= old.total
    )
    return ways / comb(total, solved)


def _commit(root: Path, name: str) -> str:
    found = f"{name}^{{commit}}"
    return git.run(root, "rev-parse", "--verify", "--end-of-options", found).strip()


def _gaps(root: Path, counts: dict[str, list[dict]], least: int) -> list[str]:
    """Both versions must have done every task equally often."""
    tasks = benchmark.tasks(root).values()
    expected = {task.name for task in tasks if not task.held_back}
    if any(task.held_back for task in tasks):
        expected.add(HELD_BACK)
    done = {
        name: Counter(result["task"] for result in results)
        for name, results in counts.items()
    }
    rounds = max((n for counter in done.values() for n in counter.values()), default=0)
    rounds = max(rounds, least)
    return [
        f"{name}: {task} was done {done[name][task]} times, not {rounds}"
        for name in counts
        for task in sorted(expected | done[name].keys())
        if done[name][task] != rounds
    ]


def _results(root: Path) -> list[dict]:
    path = root / RESULTS
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
        results = [json.loads(line) for line in lines if line.strip()]
        for result in results:
            result["factory"], result["task"], _count([result])
        return results
    except FileNotFoundError:
        raise NotComparable([f"no {path}"]) from None
    except (KeyError, TypeError, ValueError) as error:
        raise NotComparable([f"{path} is not valid: {error!r}"]) from None


def _is_for(result: dict, commit: str) -> bool:
    return len(result["factory"]) >= 7 and commit.startswith(result["factory"])


def result_counts(found: dict) -> tuple[int, int]:
    """Validate a single trial before either report uses it."""
    task = found["task"]
    if task == HELD_BACK:
        solved, total = found.get("solved"), found.get("total")
        # Not isinstance, because true and false would count as numbers.
        if type(solved) is not int or type(total) is not int:
            raise ValueError('"solved" and "total" must be whole numbers')
        if not (0 <= solved <= total and total >= 1):
            raise ValueError('"solved" must be from 0 to "total", which is at least 1')
    else:
        solved, total = found.get("solved"), 1
        if not isinstance(solved, bool):
            raise ValueError('"solved" must be true or false')
    return int(solved), total


def _count(results: list[dict]) -> Count:
    counts = [result_counts(result) for result in results]
    return Count(sum(n for n, _ in counts), sum(m for _, m in counts))


def _show(root: Path, commit: str, name: str) -> str:
    if not git.run(root, "ls-tree", commit, "--", name).strip():
        return ""  # Not there in this version.
    return git.run(root, "show", f"{commit}:{name}")


def _heading(text: str) -> str:
    """The settings between two lines of dashes, which only count at the very top."""
    found = re.match(r"---\n.*?^---$", text, re.DOTALL | re.MULTILINE)
    return found[0] if found else ""


def _sentences(text: str) -> list[str]:
    """Sentences and list items, each on one line however they were wrapped."""
    text = re.sub(r"\n\s*(?:[-*]|\d+\.)\s+", "\n\n", text)
    blocks = [" ".join(block.split()) for block in re.split(r"\n\s*\n", text)]
    return [s for block in blocks for s in re.split(r"(?<=[.:?])\s+", block) if s]
