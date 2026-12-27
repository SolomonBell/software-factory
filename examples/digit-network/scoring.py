"""Decides what is compared with what, and who wins. It needs only Python itself.

It never sees a trained model. It works with the positions of the pictures (0 to 1796)
and with the digits that were read. Started alone, it shows the saved result again.
"""

import json
import random
import sys
from collections import Counter
from collections.abc import Callable, Sequence
from pathlib import Path

RESULT = Path(__file__).parent / "result.json"
DRAWING = Path(__file__).parent / "wrong.svg"

PICTURES = 1797
KEPT_ASIDE = 360  # The last pictures, for the final test only, as in examples/digits.
LEARNING = PICTURES - KEPT_ASIDE
BLOCKS = 5
TRAININGS = 10
DRAWS = 10_000

BETTER, WORSE = "better", "worse"
EQUAL = f"as good, as far as {KEPT_ASIDE} pictures can tell"

DRAWN = 12  # At most so many wrong pictures are drawn.
ACROSS, DOT = 3, 10
CELL_WIDTH, CELL_HEIGHT = 116, 126
WIDTH, TOP = 360, 74
FONT = "-apple-system, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif"

Positions = list[int]
Candidate = dict[str, float]  # The settings of one model.
# One digit for each picture of the test part, as text or as a list.
Answers = Sequence[int] | str


class CannotScore(Exception):
    """The final test was already done, or the comparison wouldn't be fair."""


def blocks() -> list[tuple[Positions, Positions]]:
    """Five times: the pictures to learn from, and the ones to check with.

    Each block is made of neighbors, because the same person probably wrote them.
    """
    size, larger = divmod(LEARNING, BLOCKS)
    parts, start = [], 0
    for number in range(BLOCKS):
        end = start + size + (number < larger)
        check = list(range(start, end))
        learn = [*range(start), *range(end, LEARNING)]
        parts.append((learn, check))
        start = end
    return parts


def choose(
    candidates: list[Candidate],
    read: Callable[[Candidate, int, Positions, Positions], Sequence[int]],
    digits: Sequence[int],
) -> tuple[Candidate, list[int]]:
    """The best candidate, and how many pictures each one read right.

    It never touches the test part. The first one in the list wins if equal.
    """
    scores = []
    for candidate in candidates:
        right = 0
        for seed, (learn, check) in enumerate(blocks()):
            answers = read(candidate, seed, learn, check)
            right += count_right([digits[i] for i in check], answers)
        scores.append(right)
    return candidates[scores.index(max(scores))], scores


def refuse_twice(path: Path) -> None:
    if path.exists():
        raise CannotScore(
            f"the final test was already done, and {path} has its result. To repeat "
            "it, delete that file in a copy of this folder"
        )


def final(
    network: Candidate,
    vectors: Candidate,
    read: Callable[[Candidate, int, Positions, Positions], tuple[Sequence[int], str]],
) -> tuple[list[tuple[Sequence[int], str]], tuple[Sequence[int], str]]:
    """The only place that hands out the test part.

    `read` gives the answers and a fingerprint of what the model got.
    """

    def test(candidate: Candidate, seed: int) -> tuple[Sequence[int], str]:
        learn, check = list(range(LEARNING)), list(range(LEARNING, PICTURES))
        return read(candidate, seed, learn, check)

    trainings = [test(network, seed) for seed in range(TRAININGS)]
    simple = test(vectors, 0)  # There is no chance in this one.
    if {mark for _, mark in trainings} != {simple[1]}:
        raise CannotScore("the two models didn't get the same pictures")
    return trainings, simple


def count_right(digits: Answers, answers: Answers) -> int:
    return sum(1 for a, b in zip(digits, answers, strict=True) if a == b)


def mix_ups(digits: Answers, trainings: list[Answers]) -> list[tuple[int, int, int]]:
    """The digit, what it was read as, and how often in all trainings together.

    The most common ones first, and the smaller digit first if equally common.
    """
    counts = Counter(
        (int(digit), int(answer))
        for answers in trainings
        for digit, answer in zip(digits, answers, strict=True)
        if digit != answer
    )
    order = sorted(counts.items(), key=lambda item: (-item[1], item[0]))
    return [(digit, answer, count) for (digit, answer), count in order]


def by_digit(digits: Answers, trainings: list[Answers]) -> dict[int, tuple[float, int]]:
    """For each digit, how many were read right on average, and how many there are."""
    totals = Counter(map(int, digits))
    wrong = Counter()
    for digit, _, count in mix_ups(digits, trainings):
        wrong[digit] += count
    return {
        digit: (totals[digit] - wrong[digit] / len(trainings), totals[digit])
        for digit in sorted(totals)
    }


def advantage(
    digits: Answers, trainings: list[Answers], simple: Answers
) -> tuple[float, float, float]:
    """How many points the network is ahead, and the 95% range of that.

    Below 0, it is behind. The range comes from drawing pictures with repetition.
    """
    # Whole numbers, so that no computer rounds them in another way.
    ahead = [
        sum(answer == digit for answer in answers) - len(trainings) * (other == digit)
        for digit, other, *answers in zip(digits, simple, *trainings, strict=True)
    ]
    size = len(ahead)
    chance = random.Random(0)
    sums = sorted(sum(chance.choices(ahead, k=size)) for _ in range(DRAWS))
    low, high = sums[DRAWS * 25 // 1000 - 1], sums[DRAWS * 975 // 1000 - 1]
    average, low, high = (
        100 * total / (len(trainings) * size) for total in (sum(ahead), low, high)
    )
    return average, low, high


def verdict(low: float, high: float) -> str:
    """This rule was fixed before the final test."""
    if low > 0:
        return BETTER
    if high < 0:
        return WORSE
    return EQUAL


def often_wrong(
    digits: Answers, trainings: list[Answers]
) -> list[tuple[int, int, int, int]]:
    """The pictures to draw: position, digit, most common wrong answer, times wrong."""
    found = []
    for number, (digit, *answers) in enumerate(zip(digits, *trainings, strict=True)):
        wrong = Counter(int(answer) for answer in answers if answer != digit)
        if wrong:
            common = min(wrong, key=lambda answer: (-wrong[answer], answer))
            found.append((LEARNING + number, int(digit), common, wrong.total()))
    found.sort(key=lambda one: (-one[3], one[0]))
    # Wrong in at least half of the trainings, or simply the worst ones.
    half = [one for one in found if 2 * one[3] >= len(trainings)]
    return (half or found)[:DRAWN]


def text(x: float, y: float, words: str, more: str = "") -> str:
    return f'<text x="{x}" y="{y}"{more}>{words}</text>'


def draw(result: dict) -> str:
    """The pictures that were read wrong most often, as an SVG picture."""
    trainings = result["network"]["answers"]
    shown = often_wrong(result["digits"], trainings)
    height = TOP + CELL_HEIGHT * -(-len(shown) // ACROSS)
    title = "Digits that the network read wrong most often"
    meaning = f"Below each: in how many of {len(trainings)} trainings it was wrong"
    words, cells = [], []
    for number, (position, digit, answer, times) in enumerate(shown):
        down, right = divmod(number, ACROSS)
        x, y = 12 + right * CELL_WIDTH, TOP + down * CELL_HEIGHT
        said = f"really {digit}, read as {answer}"
        words.append(f"{said}, {times} of {len(trainings)}.")
        cells.append(f'<g id="picture-{position}">')
        levels = map(int, result["pictures"][str(position)].split())
        for dot, level in enumerate(levels):
            row, column = divmod(dot, 8)
            grey = 255 - 255 * level // 16
            cells.append(
                f'<rect x="{x + DOT * column}" y="{y + DOT * row}" width="{DOT}" '
                f'height="{DOT}" fill="#{grey:02x}{grey:02x}{grey:02x}"/>'
            )
        cells += [
            f'<rect x="{x}" y="{y}" width="{8 * DOT}" height="{8 * DOT}" '
            'fill="none" stroke="#59636e"/>',
            text(x, y + 8 * DOT + 15, said),
            text(x, y + 8 * DOT + 30, f"{times} of {len(trainings)}"),
            "</g>",
        ]
    lines = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {WIDTH} {height}" '
        f'role="img" font-family="{FONT}" font-size="11" fill="#1f2328" '
        'shape-rendering="crispEdges">',
        f"<title>{title}</title>",
        f"<desc>{len(shown)} pictures of 8 by 8 dots. {' '.join(words)}</desc>",
        f'<rect width="{WIDTH}" height="{height}" fill="#ffffff"/>',
        text(12, 26, title, ' font-size="14" font-weight="bold"'),
        text(12, 48, meaning),
        *cells,
        "</svg>",
    ]
    return "\n".join(lines) + "\n"


def of_all(right: float, total: int = KEPT_ASIDE) -> str:
    return f"{right:g} of {total} ({100 * right / total:.1f}%)"


def outcome(result: dict) -> str:
    """The result of the final test in words and numbers."""
    digits = result["digits"]
    trainings, simple = result["network"]["answers"], result["vectors"]["answers"]
    scores = [count_right(digits, answers) for answers in trainings]
    average, low, high = advantage(digits, trainings, simple)
    lines = [
        f"Final test: {len(digits)} pictures that no model had seen",
        f"  support vectors    {of_all(count_right(digits, simple))}",
        f"  network, average   {of_all(sum(scores) / len(scores))}",
        f"  network, lowest    {of_all(min(scores))}",
        f"  network, highest   {of_all(max(scores))}",
        f"  each training      {', '.join(map(str, scores))}",
        f"Advantage of the network: {average:+.2f} points, "
        f"95% range {low:+.2f} to {high:+.2f}",
        f"So the network is {verdict(low, high)}.",
        "Most common mix-ups of the network, times per training on average:",
    ]
    for digit, answer, count in mix_ups(digits, trainings)[:5]:
        lines.append(f"  {digit} read as {answer}: {count / len(trainings):.1f}")
    lines.append("Right for each digit, network on average and support vectors:")
    others = by_digit(digits, [simple])
    for digit, (right, total) in by_digit(digits, trainings).items():
        lines.append(f"  {digit}: {right:.1f} and {others[digit][0]:g} of {total}")
    return "\n".join(lines)


def write(path: Path, words: str) -> None:
    """All or nothing: a program that is stopped leaves no half file behind."""
    unfinished = path.with_name(path.name + ".new")
    unfinished.write_text(words, encoding="utf-8", newline="")
    unfinished.replace(path)


def save(result: dict, path: Path) -> None:
    write(path, json.dumps(result, indent=2) + "\n")


def show(source: Path, target: Path) -> str:
    """Draw the wrong pictures of a saved result, and give the outcome in words."""
    result = json.loads(source.read_text(encoding="utf-8"))
    write(target, draw(result))
    return f"{outcome(result)}\nWrote {target}"


def main() -> None:
    try:
        print(show(RESULT, DRAWING))
    except FileNotFoundError:
        sys.exit(f"Stopped: there is no {RESULT}. train.py --final makes it")


if __name__ == "__main__":
    main()
