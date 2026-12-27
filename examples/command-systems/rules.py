"""Decides what is compared with what, and how sure the answer is.

It needs only Python itself. It never trains a model: that is handed in as `guess`.
Rows are positions in the table here. Started alone, it shows the saved result again.
"""

import csv
import hashlib
import json
import random
import re
import sys
from collections import Counter, defaultdict
from collections.abc import Callable, Iterable, Sequence
from pathlib import Path
from statistics import fmean

HERE = Path(__file__).parent
TABLE = HERE / "commands.csv"
RESULT = HERE / "result.json"

GROUPS = ("common", "linux", "osx", "windows")
USUAL = "common"  # The most common group, also in the learning part.

TEST = 800  # Rows kept aside for the final test.
PARTS = 5
SEED = "split"
DRAWS = 2000

# Exactly these spellings, as whole words, so "window" and "windows" don't count.
SYSTEM_WORDS = {
    "linux": (
        "Linux", "Ubuntu", "Debian", "Fedora", "Red Hat", "openSUSE", "Gentoo",
        "systemd",
    ),
    "osx": ("macOS", "Mac", "OS X", "Apple"),
    "windows": ("Windows", "PowerShell"),
}  # fmt: skip
_WORDS = {
    group: re.compile(rf"\b({'|'.join(words)})\b")
    for group, words in SYSTEM_WORDS.items()
}
_ANY = re.compile("|".join(one.pattern for one in _WORDS.values()), re.IGNORECASE)

MODEL, WITHOUT = "model", "model without system words"
RULE, ALWAYS = "word rule", f"always {USUAL}"
NAMES = (MODEL, WITHOUT, RULE, ALWAYS)

Row = tuple[str, str, str]  # Command, sentence, group.
Positions = list[int]
Settings = dict[str, object]
# Trains with the first sentences and their groups, and guesses for the last ones.
Guess = Callable[[Settings, list[str], list[str], list[str]], list[str]]
Range = tuple[float, float, float]  # The number itself, and its lowest and highest.

# How strictly the model is held back from trusting single words, and if a rare group
# counts as much as a common one. The first one wins if two are equal.
CHOICES: list[Settings] = [
    {"C": c, "class_weight": weight} for weight in (None, "balanced") for c in (1, 10)
]


class CannotScore(Exception):
    """The table doesn't fit, or the final test was already done."""


def read_table(path: Path = TABLE) -> list[Row]:
    with path.open(encoding="utf-8", newline="") as file:
        lines = csv.reader(file)
        if next(lines, None) != ["command", "sentence", "group"]:
            raise CannotScore(f"{path.name} has other columns than expected")
        rows = [tuple(line) for line in lines]
    if any(len(row) != 3 or row[2] not in GROUPS for row in rows):
        raise CannotScore(f"{path.name} has a row that doesn't fit")
    return rows


def table_checksum(path: Path = TABLE) -> str:
    """Of the text, so that another kind of line end doesn't change it."""
    return hashlib.sha256(path.read_text(encoding="utf-8").encode()).hexdigest()


# Which rows belong together, and the split


def family(command: str) -> str:
    """`pacman --query`, `pacman-key` and `Pacman` are all `pacman`."""
    whole = command.lower()
    return re.split(r"[ .-]", whole)[0] or whole


def plain(sentence: str) -> str:
    """The sentence without capitals, signs and spaces, to find equal ones."""
    return re.sub(r"[\W_]", "", sentence.lower())


def chains(rows: Sequence[Row]) -> list[Positions]:
    """Rows that share a family or a sentence, also over several steps."""
    leader = list(range(len(rows)))

    def find(row: int) -> int:
        while leader[row] != row:
            leader[row] = row = leader[leader[row]]
        return row

    first: dict[tuple[str, str], int] = {}
    for place, (command, sentence, _) in enumerate(rows):
        for link in (("family", family(command)), ("sentence", plain(sentence))):
            other = first.setdefault(link, place)
            leader[find(place)] = find(other)
    together = defaultdict(list)
    for place in range(len(rows)):
        together[find(place)].append(place)
    return list(together.values())


def split(rows: Sequence[Row]) -> tuple[list[Positions], Positions]:
    """Five blocks for learning, and the test part. Chains are never cut."""
    groups = chains(rows)
    random.Random(SEED).shuffle(groups)
    test: Positions = []
    blocks: list[Positions] = [[] for _ in range(PARTS)]
    for chain in groups:
        if len(test) + len(chain) <= TEST:
            test += chain
        else:
            min(blocks, key=len).extend(chain)
    return [sorted(block) for block in blocks], sorted(test)


# The two simple ways, and the words that are taken out


def word_rule(sentence: str) -> str:
    """The system that the sentence names. None or several mean `common`."""
    named = [group for group, words in _WORDS.items() if words.search(sentence)]
    return named[0] if len(named) == 1 else USUAL


def names_a_system(sentence: str) -> bool:
    return any(words.search(sentence) for words in _WORDS.values())


def take_out(sentence: str) -> str:
    """The sentence without the words of the rule, in any spelling."""
    return " ".join(_ANY.sub(" ", sentence).split())


# Scores


def right(real: Sequence[str], guesses: Sequence[str]) -> float:
    return fmean(a == b for a, b in zip(real, guesses, strict=True))


def each_group(real: Sequence[str], guesses: Sequence[str]) -> dict[str, float]:
    """The share right in each group that is there."""
    pairs = list(zip(real, guesses, strict=True))
    return {
        group: fmean(guess == group for one, guess in pairs if one == group)
        for group in GROUPS
        if group in real
    }


def average_right(real: Sequence[str], guesses: Sequence[str]) -> float:
    """The average of the groups, so that a rare one counts as much as `common`."""
    return fmean(each_group(real, guesses).values())


SCORES = {"right": right, "average": average_right}


def mix_ups(real: Sequence[str], guesses: Sequence[str]) -> dict[tuple, int]:
    """How often each group was taken for each one. Real group first."""
    return Counter(zip(real, guesses, strict=True))


def _tallies(
    real: Sequence[str], guesses: dict[str, Sequence[str]], parts: list[Positions]
) -> list[tuple[Counter, dict[str, Counter]]]:
    """2,000 times: rows, and right ones by group, of chains drawn at random.

    Each chain is one large number with a field of 20 bits for each count, so that
    adding them up is fast. The table is far too small to fill a field.
    """
    fields = [(None, group) for group in GROUPS]
    fields += [(name, group) for name in guesses for group in GROUPS]
    place = {field: 20 * number for number, field in enumerate(fields)}
    packed = []
    for part in parts:
        total = 0
        for row in part:
            total += 1 << place[None, real[row]]
            for name, all_ in guesses.items():
                if all_[row] == real[row]:
                    total += 1 << place[name, real[row]]
        packed.append(total)
    draw = random.Random("range")
    found = []
    for _ in range(DRAWS):
        total = sum(draw.choices(packed, k=len(packed)))
        counts = {field: total >> bits & 0xFFFFF for field, bits in place.items()}
        found.append(
            (
                {group: counts[None, group] for group in GROUPS},
                {name: {g: counts[name, g] for g in GROUPS} for name in guesses},
            )
        )
    return found


def _score(kind: str, rows: dict[str, int], hits: dict[str, int]) -> float:
    if kind == "right":
        return sum(hits.values()) / sum(rows.values())
    return fmean(hits[group] / many for group, many in rows.items() if many)


def _middle(value: float, drawn: list[float]) -> Range:
    """The value, and the range that holds 95 of 100 draws."""
    drawn = sorted(drawn)
    cut = len(drawn) // 40
    return value, drawn[cut], drawn[-cut - 1]


def ranges(
    real: Sequence[str],
    guesses: dict[str, Sequence[str]],
    parts: list[Positions],
    leads: Iterable[tuple[str, str]],
) -> dict:
    """Each score with its range, and how far the first of each pair is ahead."""
    tallies = _tallies(real, guesses, parts)
    found: dict = {}
    for kind, score in SCORES.items():
        value = {name: score(real, all_) for name, all_ in guesses.items()}
        drawn = {
            name: [_score(kind, rows, hits[name]) for rows, hits in tallies]
            for name in guesses
        }
        for name in guesses:
            found[kind, name] = _middle(value[name], drawn[name])
        for one, other in leads:
            ahead = [a - b for a, b in zip(drawn[one], drawn[other], strict=True)]
            found[kind, one, other] = _middle(value[one] - value[other], ahead)
    return found


def ahead(found: dict, one: str, other: str) -> bool:
    """Better in both scores, and not only by luck: both whole ranges are above 0."""
    return all(found[kind, one, other][1] > 0 for kind in SCORES)


# What is trained, and with which rows


def pick(scores: list[dict]) -> Settings:
    best = max(scores, key=lambda one: one["average"])
    return best["settings"]


def compare(guess: Guess, rows: Sequence[Row]) -> tuple[list[dict], list[str]]:
    """The scores of each choice on the learning part, and the guesses of the best.

    Each of the five blocks is guessed once by a model that learned from the others.
    """
    blocks, _ = split(rows)
    order = [row for block in blocks for row in block]
    real = [rows[row][2] for row in order]
    scores, guesses = [], []
    for settings in CHOICES:
        found = []
        for block in blocks:
            learn = [row for other in blocks if other is not block for row in other]
            found += guess(settings, *_sentences(rows, learn, block))
        guesses.append(found)
        scores.append({"settings": settings} | _both(real, found))
    best = [one["settings"] for one in scores].index(pick(scores))
    return scores, guesses[best]


def _both(real: Sequence[str], guesses: Sequence[str]) -> dict[str, float]:
    return {kind: score(real, guesses) for kind, score in SCORES.items()}


def _sentences(
    rows: Sequence[Row], learn: Positions, check: Positions, change=str
) -> tuple[list[str], list[str], list[str]]:
    """All that a model gets. The command and the group to guess aren't among it."""
    return (
        [change(rows[row][1]) for row in learn],
        [rows[row][2] for row in learn],
        [change(rows[row][1]) for row in check],
    )


def final(guess: Guess, rows: Sequence[Row], settings: Settings) -> dict[str, list]:
    """The only place that hands out the test part, once to each of the two models."""
    blocks, test = split(rows)
    learn = sorted(row for block in blocks for row in block)
    sentences = [rows[row][1] for row in test]
    return {
        MODEL: guess(settings, *_sentences(rows, learn, test)),
        WITHOUT: guess(settings, *_sentences(rows, learn, test, take_out)),
        RULE: [word_rule(sentence) for sentence in sentences],
        ALWAYS: [USUAL] * len(test),
    }


# The saved result


def pack(guesses: Iterable[str]) -> str:
    """One letter for each guess: c, l, o or w."""
    return "".join(guess[0] for guess in guesses)


def unpack(letters: str) -> list[str]:
    names = {group[0]: group for group in GROUPS}
    return [names[letter] for letter in letters]


def judge(rows: Sequence[Row], packed: dict[str, str]) -> dict:
    """Everything that is worked out from the guesses for the test part."""
    _, test = split(rows)
    return {
        "all": _judge(rows, test, packed, lambda sentence: True),
        "unnamed": _judge(rows, test, packed, lambda text: not names_a_system(text)),
    }


def _judge(rows, test: Positions, packed: dict[str, str], wanted) -> dict:
    """The same for the sentences that are wanted."""
    kept = [place for place, row in enumerate(test) if wanted(rows[row][1])]
    real = [rows[test[place]][2] for place in kept]
    guesses = {}
    for name, letters in packed.items():
        all_ = unpack(letters)
        if len(all_) != len(test):
            raise CannotScore("the saved guesses don't fit the table")
        guesses[name] = [all_[place] for place in kept]
    new = {place: number for number, place in enumerate(kept)}
    whole = chains([rows[row] for row in test])
    parts = [[new[place] for place in chain if place in new] for chain in whole]
    parts = [part for part in parts if part]
    leads = [(MODEL, RULE), (MODEL, ALWAYS), (WITHOUT, ALWAYS), (WITHOUT, RULE)]
    return {
        "real": real,
        "guesses": guesses,
        "ranges": ranges(real, guesses, parts, leads),
    }


def more_than_names(judged: dict) -> bool:
    """If the model finds more than the name of a system. Fixed before the test.

    Where no system is named, and also when those words are taken out, its average over
    the groups has to be above that of always `common`, with the whole range.
    """
    lead = judged["unnamed"]["ranges"]["average", MODEL, ALWAYS]
    other = judged["all"]["ranges"]["average", WITHOUT, ALWAYS]
    return lead[1] > 0 and other[1] > 0


def _line(name: str, found: dict) -> str:
    cells = []
    for kind in SCORES:
        value, low, high = found[kind, name]
        cells.append(f"{value:.3f} ({low:.3f} to {high:.3f})")
    return f"  {name:28} " + "   ".join(cells)


def show_choices(scores: list[dict]) -> str:
    lines = ["On the learning part:  share right, average of the four groups"]
    for one in scores:
        lines.append(f"  {one['settings']}: {one['right']:.3f}, {one['average']:.3f}")
    return "\n".join(lines)


def show(result: dict, rows: Sequence[Row]) -> str:
    """Everything that was saved, in words and numbers."""
    judged = judge(rows, result["guesses"])
    lines = [show_choices(result["choices"]), f"Chosen: {result['settings']}"]
    titles = {"all": "All test sentences", "unnamed": "Those that name no system"}
    for part, title in titles.items():
        found = judged[part]["ranges"]
        lines.append(f"{title}, {len(judged[part]['real'])}: share right, average")
        lines += [_line(name, found) for name in NAMES]
        for key, (value, low, high) in found.items():
            if len(key) == 3:
                kind, one, other = key
                lead = f"{value:+.3f}, {low:+.3f} to {high:+.3f}"
                lines.append(f"  lead in {kind}, {one} over {other}: {lead}")
    everything = judged["all"]
    lines.append("Mix-ups of the model, real group first:")
    counts = mix_ups(everything["real"], everything["guesses"][MODEL])
    for group in GROUPS:
        each = "".join(f"{counts[group, other]:9}" for other in GROUPS)
        lines.append(f"  {group:10}{each}")
    better = ahead(everything["ranges"], MODEL, RULE)
    lines.append(f"Better than the word rule in both scores: {better}")
    lines.append(f"More than the name of a system: {more_than_names(judged)}")
    for group, words in result["words"].items():
        lines.append(f"Strongest words for {group}: {', '.join(words)}")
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
        result = json.loads(RESULT.read_text(encoding="utf-8"))
    except FileNotFoundError:
        sys.exit(f"Stopped: there is no {RESULT}. train.py --final makes it")
    if table_checksum() != result["table"]:
        sys.exit(f"Stopped: {TABLE.name} isn't the table of the saved result")
    print(show(result, read_table()))


if __name__ == "__main__":
    main()
