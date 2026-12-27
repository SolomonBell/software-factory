"""Decides what is compared with what, and what counts as more than luck.

It needs only Python itself. It never trains a model: that is handed in as `error` or
`guess`. Wines are positions here, 0 to 139 for choosing and 140 to 177 for the final
test. Started alone, it shows the saved result again.
"""

import json
import math
import random
import sys
from collections import Counter
from collections.abc import Callable, Sequence
from pathlib import Path
from statistics import fmean, stdev

RESULT = Path(__file__).parent / "result.json"

KEPT_ASIDE = 38  # For the final test only, the same wines as in examples/wine.
WINES = 178
LEARNING = WINES - KEPT_ASIDE
REPEATS, PARTS = 10, 5

# The measurements in the order of the data. Alcohol is the number to guess, and who
# grew the wine isn't used.
COLUMNS = (
    "malic_acid",
    "ash",
    "alcalinity_of_ash",
    "magnesium",
    "total_phenols",
    "flavanoids",
    "nonflavanoid_phenols",
    "proanthocyanins",
    "color_intensity",
    "hue",
    "od280/od315_of_diluted_wines",
    "proline",
)

LOGARITHM, RATIO = "logarithm", "ratio"
# Name, group, the measurements that it uses, and why it could help. A logarithm uses
# one measurement. A ratio divides the first by the second.
NEW = (
    (
        "log_proline",
        LOGARITHM,
        ("proline",),
        "A few wines have very much proline, and doubling it may matter more than "
        "adding a fixed amount",
    ),
    (
        "log_color_intensity",
        LOGARITHM,
        ("color_intensity",),
        "A few wines are very dark, and one step among pale wines may mean more than "
        "the same step among dark ones",
    ),
    (
        "log_malic_acid",
        LOGARITHM,
        ("malic_acid",),
        "Most wines have little of this acid and a few have a lot, so the few would "
        "count too much",
    ),
    (
        "flavanoids_per_phenol",
        RATIO,
        ("flavanoids", "total_phenols"),
        "It says which kind of phenols a wine has, and not only how many",
    ),
    (
        "color_per_phenol",
        RATIO,
        ("color_intensity", "total_phenols"),
        "It separates wines that are dark for their phenols from wines that just have "
        "a lot of everything",
    ),
    (
        "alcalinity_per_ash",
        RATIO,
        ("alcalinity_of_ash", "ash"),
        "It says how alkaline the ash is for its amount",
    ),
)

Settings = dict[str, float]
Columns = tuple[str, ...]
Positions = list[int]
# Trains with the first wines and gives the average error for the second ones.
Error = Callable[[Columns, Settings, Positions, Positions], float]

LOGARITHMS: Columns = tuple(name for name, group, *_ in NEW if group == LOGARITHM)
RATIOS: Columns = tuple(name for name, group, *_ in NEW if group == RATIO)
ALL: Columns = COLUMNS + tuple(name for name, *_ in NEW)

# scikit-learn's own. Gamma is divided by the number of columns before it is used.
USUAL: Settings = {"C": 1, "gamma": 1, "epsilon": 0.1}
_GRID: list[Settings] = [
    {"C": c, "gamma": gamma, "epsilon": epsilon}
    for c in (0.3, 1, 3, 10)
    for gamma in (0.1, 0.3, 1, 3)
    for epsilon in (0.1, 0.3)
]
TRIES = [USUAL, *(settings for settings in _GRID if settings != USUAL)]

AS_IT_IS = "as it is"
# The columns of each case, and if its settings are chosen.
CASES: dict[str, tuple[Columns, bool]] = {
    AS_IT_IS: (COLUMNS, False),
    "new columns": (ALL, False),
    "better settings": (COLUMNS, True),
    "both": (ALL, True),
}

LINE, GUESS = "straight line", "simplest guess"
SIMPLE: dict[str, Settings] = {LINE: {"alpha": 1}, GUESS: {}}
# Only shown. They don't count as comparisons, and can't win.
GROUPS: dict[str, Columns] = {
    "only the logarithms": COLUMNS + LOGARITHMS,
    "only the ratios": COLUMNS + RATIOS,
}
COMPARED = ("new columns", "better settings", "both", LINE)

# Student's t for 49 degrees of freedom, 5 percent shared between four comparisons.
WIDTH = 2.594


class CannotScore(Exception):
    """The data doesn't fit, or the final test was already done."""


def new_columns(row: Sequence[float]) -> list[float]:
    """The new columns of one wine, only from its own 12 measurements."""
    values = dict(zip(COLUMNS, row, strict=True))
    found = []
    for _, group, used, _ in NEW:
        for name in used:
            if not (math.isfinite(values[name]) and values[name] > 0):
                raise CannotScore(f"{name} is {values[name]}, but has to be above 0")
        if group == LOGARITHM:
            found.append(math.log(values[used[0]]))
        else:
            found.append(values[used[0]] / values[used[1]])
    return found


def splits(rows: Positions, parts: int, name: str) -> list[tuple[Positions, Positions]]:
    """Pairs of learn and check. Each row is in exactly one check part."""
    mixed = list(rows)
    random.Random(name).shuffle(mixed)
    return [
        (
            [row for place, row in enumerate(mixed) if place % parts != part],
            mixed[part::parts],
        )
        for part in range(parts)
    ]


def pick(error: Error, columns: Columns, learn: Positions, name: str) -> Settings:
    """The settings with the lowest average error, seeing only `learn`.

    The first one in the list wins if equal, so the usual ones are preferred.
    """
    inner = splits(learn, PARTS, name)
    return min(
        TRIES,
        key=lambda settings: fmean(error(columns, settings, *pair) for pair in inner),
    )


def compare(error: Error) -> dict:
    """The error of everything in each split, and the settings that were chosen."""
    scores = {name: [] for name in (GUESS, LINE, *CASES, *GROUPS)}
    chosen = {name: [] for name, (_, choose) in CASES.items() if choose}
    for repeat in range(REPEATS):
        pairs = splits(list(range(LEARNING)), PARTS, f"split {repeat}")
        for part, (learn, check) in enumerate(pairs):
            for name, (columns, choose) in CASES.items():
                settings = USUAL
                if choose:
                    settings = pick(error, columns, learn, f"inside {repeat} {part}")
                    chosen[name].append(settings)
                scores[name].append(error(columns, settings, learn, check))
            for name, settings in SIMPLE.items():
                scores[name].append(error(COLUMNS, settings, learn, check))
            for name, columns in GROUPS.items():
                scores[name].append(error(columns, USUAL, learn, check))
    return {"scores": scores, "chosen": chosen}


def lead(scores: list[float], others: list[float]) -> tuple[float, float, float]:
    """How much lower the errors are than the others, and the range around it.

    The splits share wines, so their spread alone would make the range too narrow.
    1/4 is the size of a check part divided by the learning part, 28/112. This is the
    correction of Nadeau and Bengio (2003).
    """
    ahead = [other - score for score, other in zip(scores, others, strict=True)]
    average = fmean(ahead)
    half = WIDTH * stdev(ahead) * math.sqrt(1 / len(ahead) + 1 / (PARTS - 1))
    return average, average - half, average + half


def leads(scores: dict[str, list[float]]) -> dict[str, tuple[float, float, float]]:
    return {name: lead(scores[name], scores[AS_IT_IS]) for name in COMPARED}


def helped(scores: dict[str, list[float]]) -> list[str]:
    """The cases that helped more than luck: their whole range is above 0."""
    return [name for name, (_, low, _) in leads(scores).items() if low > 0]


def winner(scores: dict[str, list[float]]) -> str:
    """The case for the final test. The straight line is no case, so it can't win."""
    good = [name for name in helped(scores) if name in CASES]
    return min(good, key=lambda name: fmean(scores[name]), default=AS_IT_IS)


def about_the_line(scores: dict[str, list[float]]) -> str:
    _, low, high = leads(scores)[LINE]
    if low > 0:
        return "The straight line, the simple model, is better than the model as it is"
    if high < 0:
        return "The straight line, the simple model, is worse than the model as it is"
    return "The straight line and the model as it is are too close to call"


def final(
    error: Error,
    guess: Callable[[Columns, Settings, Positions, Positions], list[float]],
    best: str,
) -> dict[str, dict]:
    """The only place that hands out the wines of the final test, once to each model."""
    learn, check = list(range(LEARNING)), list(range(LEARNING, WINES))
    tested = {}
    for name in dict.fromkeys((best, AS_IT_IS)):
        columns, choose = CASES[name]
        settings = pick(error, columns, learn, "inside final") if choose else USUAL
        tested[name] = {
            "settings": settings,
            "guesses": guess(columns, settings, learn, check),
        }
    for name, settings in SIMPLE.items():
        tested[name] = {
            "settings": settings,
            "guesses": guess(COLUMNS, settings, learn, check),
        }
    return tested


def average_error(real: Sequence[float], guesses: Sequence[float]) -> float:
    return fmean(abs(a - b) for a, b in zip(real, guesses, strict=True))


def named(settings: Settings) -> str:
    return ", ".join(f"{name} {value:g}" for name, value in settings.items())


def comparison(result: dict) -> str:
    """The comparison in words and numbers."""
    scores = result["scores"]
    ranges = leads(scores)
    lines = [
        "Average error in points of alcohol, lower is better:",
        f"  {'':20} average  lowest highest  lead, and its range",
    ]
    for name, errors in scores.items():
        numbers = f"{fmean(errors):7.3f} {min(errors):7.3f} {max(errors):7.3f}"
        line = f"  {name:20} {numbers}"
        if name in ranges:
            average, low, high = ranges[name]
            line += f"  {average:+.3f}, {low:+.3f} to {high:+.3f}"
        lines.append(line)
    for name, choices in result["chosen"].items():
        lines.append(f"Chosen for {name}, of {len(TRIES)} choices:")
        for settings, times in Counter(map(named, choices)).most_common():
            lines.append(f"  {times:2} x {settings}")
    good = [name for name in helped(scores) if name in CASES]
    lines.append(f"Helped more than luck: {', '.join(good) or 'nothing'}")
    lines.append(about_the_line(scores))
    return "\n".join(lines)


def show(result: dict) -> str:
    """Everything that was saved, in words and numbers."""
    lines = [
        comparison(result),
        f"Final test of: {result['winner']}, {len(result['alcohol'])} wines",
    ]
    for name, tested in result["final"].items():
        error = average_error(result["alcohol"], tested["guesses"])
        settings = f" ({named(tested['settings'])})" if tested["settings"] else ""
        lines.append(f"  {name:20} {error:7.3f}{settings}")
    return "\n".join(lines)


def refuse_twice(path: Path) -> None:
    if path.exists():
        raise CannotScore(
            f"the final test was already done, and {path} has its result. To repeat "
            "it, delete that file in a copy of this folder"
        )


def save(result: dict, path: Path) -> None:
    """All or nothing: a program that is stopped leaves no half file behind."""
    unfinished = path.with_name(path.name + ".new")
    text = json.dumps(result, indent=1) + "\n"
    unfinished.write_text(text, encoding="utf-8", newline="")
    unfinished.replace(path)


def main() -> None:
    try:
        print(show(json.loads(RESULT.read_text(encoding="utf-8"))))
    except FileNotFoundError:
        sys.exit(f"Stopped: there is no {RESULT}. train.py --final makes it")


if __name__ == "__main__":
    main()
