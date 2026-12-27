"""Checks the example in examples/waiting-line."""

import ast
import importlib.util
import re
import shlex
import sys
from fractions import Fraction
from pathlib import Path

import pytest

ROOT = Path(__file__).parents[1]
CAFE = ROOT / "examples" / "waiting-line"

spec = importlib.util.spec_from_file_location("waiting_line", CAFE / "waiting_line.py")
program = importlib.util.module_from_spec(spec)
spec.loader.exec_module(program)

# Worked out by hand from the formulas, for 24 guests per hour and 2 minutes.
EXACT = {1: 8.0, 2: 8 / 21}
GROWS = "The line grows without end: "


def answer(capsys, *arguments):
    """What the program prints. The runs are short, because only the words count."""
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(program, "WARM_UP", 100)
        patch.setattr(program, "COUNTED", 300)
        program.main([*arguments, "--repeats", "30"])
    return capsys.readouterr().out


def refused(*arguments):
    with pytest.raises(SystemExit) as stop:
        program.main(list(arguments))
    return stop.value.code


@pytest.fixture(scope="module")
def usual():
    """The usual run, once: its text, and the averages and longest waits behind it."""
    seen = []
    imitate = program.imitate

    def remember(*arguments):
        seen.append(imitate(*arguments))
        return seen[-1]

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(program, "imitate", remember)
        printed = []
        patch.setattr(program, "print", printed.append, raising=False)
        program.main([])
    [text], [(averages, longest)] = printed, seen
    return text, averages, longest


# The line itself


@pytest.mark.parametrize(
    "people, expected", [(1, [0, 3, 5, 5, 0]), (2, [0, 0, 2, 1, 0])]
)
def test_the_waits_of_a_tiny_line_are_those_worked_out_by_hand(people, expected):
    # With one person, the last guest comes in the minute when the counter gets free.
    assert program.waits([0, 1, 2, 3, 10], [4, 3, 1, 2, 1], people) == expected
    assert program.waits([], [], people) == []
    assert program.waits([5], [3], people) == [0]


def test_guests_come_and_are_served_at_the_given_rates():
    numbers = program.random.Random(1)
    arrivals, servings = program.make_guests(numbers, 20_000, 2.5, 4)
    assert arrivals == sorted(arrivals) and arrivals[0] > 0 and min(servings) > 0
    assert arrivals[-1] / 20_000 == pytest.approx(2.5, rel=0.03)
    assert sum(servings) / 20_000 == pytest.approx(4, rel=0.03)


def test_both_cases_get_the_same_guests_and_each_repeat_gets_new_ones(monkeypatch):
    given, results = [], []
    waits = program.waits

    def remember(arrivals, servings, people):
        given.append((people, list(arrivals), list(servings)))
        results.append(waits(arrivals, servings, people))
        return results[-1]

    monkeypatch.setattr(program, "waits", remember)
    averages, longest = program.imitate(Fraction(24), Fraction(2), 3, 1, [1, 2])
    assert [people for people, *_ in given] == [1, 2] * 3
    for number in (0, 2, 4):
        assert given[number][1:] == given[number + 1][1:]
        one, two = results[number], results[number + 1]
        assert len(one) == 4000
        assert all(b <= a + 1e-6 for a, b in zip(one, two, strict=True))
        # The first 1000 guests aren't counted.
        assert averages[1][number // 2] == pytest.approx(sum(one[1000:]) / 3000)
        assert longest[2][number // 2] == max(two[1000:])
    assert given[0][1] != given[2][1] != given[4][1] != given[0][1]


def test_an_impossible_wait_stops_the_program():
    program.check({1: [0, 3], 2: [0, 3]})
    with pytest.raises(RuntimeError, match="less than no time"):
        program.check({2: [0, -1]})
    with pytest.raises(RuntimeError, match="longer with two"):
        program.check({1: [0, 3], 2: [0, 4]})


# How sure it is


def test_the_range_is_the_one_worked_out_by_hand():
    # The mean is 5, the squares of the distances add up to 20, and 20 / (5 - 1) = 5.
    # So the range is 1.96 x the root of 5 / 5, which is 1.96.
    middle, half = program.mean_and_range([2, 4, 5, 6, 8])
    assert middle == 5
    assert half == pytest.approx(1.96, abs=0.0001)


def test_the_time_saved_is_compared_within_each_repeat():
    averages = {1: [5, 15, 40], 2: [2, 12, 37]}
    assert program.mean_and_range(averages[1])[1] > 10
    assert program.saved(averages) == (3, 0)


def test_the_result_agrees_with_the_formula_within_its_own_range(usual):
    text, averages, _ = usual
    for people, exact in EXACT.items():
        middle, half = program.mean_and_range(averages[people])
        assert abs(middle - exact) <= half < exact / 20
    middle, half = program.saved(averages)
    assert abs(middle - (EXACT[1] - EXACT[2])) <= half
    assert text.count("inside the range") == 2


def test_the_formula_gives_the_values_worked_out_by_hand():
    for people, exact in EXACT.items():
        found = program.exact_average(Fraction(24), Fraction(2), people)
        assert found == pytest.approx(exact)


def test_an_average_that_misses_the_exact_one_is_called_outside():
    lines = program.table({1: [1, 2, 3]}, {1: [4, 5, 6]}, {1: 9})
    assert "outside the range" in "\n".join(lines)


def test_the_usual_run_shows_averages_ranges_and_longest_waits(usual):
    text, averages, longest = usual
    assert [len(averages[n]) for n in (1, 2)] == [200, 200]
    rows = {line[:26].strip(): line[26:] for line in text.splitlines()}
    for column, people in enumerate((1, 2)):
        middle, half = re.findall(r"([\d.]+) \+- ([\d.]+)", rows["average"])[column]
        assert float(middle) == pytest.approx(sum(averages[people]) / 200, rel=0.01)
        assert float(half) > 0
        found = sorted(longest[people])
        shown = rows["longest, middle repeat"].split()[column]
        assert float(shown) == pytest.approx((found[99] + found[100]) / 2, rel=0.01)
        shown = rows["longest, all repeats"].split()[column]
        assert float(shown) == pytest.approx(found[-1], rel=0.01)
    assert re.search(r"A second person saves [\d.]+ \+- [\d.]+ minutes", text)


# Lines that grow, or settle too slowly


@pytest.mark.parametrize(
    "guests, minutes, sentence",
    [
        ("40", "2", "40 guests an hour arrive, and 1 person can serve 30."),
        ("30", "2", "30 guests an hour arrive, and 1 person can serve exactly as many"),
        ("0.1", "600", "0.1 guests an hour arrive, and 1 person can serve exactly"),
        ("8.58", "7", "arrive, and 1 person can serve about 8.57."),
        ("1", "100", "1 guest an hour arrives, and 1 person can serve 0.6."),
    ],
)
def test_too_few_with_one_person_shows_only_two(capsys, guests, minutes, sentence):
    text = answer(capsys, "--guests-per-hour", guests, "--minutes-to-serve", minutes)
    assert text.startswith(GROWS) and sentence in text
    assert "two people" in text and "one person  " not in text
    assert text.count("+-") == 2  # One average, and the line that explains the sign.
    assert "no number for the time saved" in text and "saves" not in text


@pytest.mark.parametrize("guests, end", [("60", "exactly as many"), ("70", "60.\n")])
def test_too_few_with_two_people_shows_no_number(capsys, monkeypatch, guests, end):
    monkeypatch.setattr(program, "random", None)  # Decided without random numbers.
    text = answer(capsys, "--guests-per-hour", guests)
    assert text.count(GROWS) == len(text.splitlines()) == 2
    assert f"2 people can serve {end}" in text
    assert "average" not in text and "+-" not in text


def test_a_line_that_settles_too_slowly_shows_no_average(capsys):
    text = answer(capsys, "--guests-per-hour", "29")
    assert text.startswith(
        "With 1 person more than 90% busy, the line settles, but too"
    )
    assert GROWS not in text and "one person  " not in text
    text = answer(capsys, "--guests-per-hour", "57")
    assert "With 2 people more than 90% busy" in text and "+-" not in text
    # Exactly 90% is still shown.
    text = answer(capsys, "--guests-per-hour", "27")
    assert "A second person saves" in text and "90%" not in text


@pytest.mark.parametrize("guests, minutes", [("1000", "0.01"), ("60", "0.02")])
def test_the_columns_of_a_quiet_cafe_stay_apart(capsys, guests, minutes):
    # Hardly anybody waits, so the numbers are small and have many digits.
    text = answer(capsys, "--guests-per-hour", guests, "--minutes-to-serve", minutes)
    table = text.split("\n\n")[1]
    rows = [line[26:] for line in table.splitlines()]
    assert len(rows) == 6
    for row in rows:
        assert len(re.split(r" {2,}", row.strip())) == 2, row


def test_a_cafe_where_nobody_waits_gets_no_range(capsys):
    text = answer(capsys, "--guests-per-hour", "0.01", "--minutes-to-serve", "0.01")
    assert text.count("nobody waited") == text.count("not comparable") == 2
    assert "saves no minutes" in text


# The command


@pytest.mark.parametrize("name", ["--guests-per-hour", "--minutes-to-serve"])
@pytest.mark.parametrize(
    "value", ["0", "-1", "nan", "sNaN", "inf", "word", "", "1e999999999", "1000.1"]
)
def test_a_wrong_number_is_refused(name, value):
    expected = f"Stopped: {name} needs a number from 0.01 to 1000, not {value!r}"
    assert refused(name, value) == expected


def test_a_wrong_number_of_repeats_or_seed_is_refused():
    for repeats in ("29", "1001", "-5"):
        expected = f"Stopped: --repeats needs 30 to 1000, not {repeats}"
        assert refused("--repeats", repeats) == expected
    assert refused("--seed", "-1") == "Stopped: --seed needs 0 or more, not -1"


def test_the_same_seed_gives_the_same_text_and_another_one_does_not(capsys):
    given = ("--guests-per-hour", "12.5", "--minutes-to-serve", "3")
    first = answer(capsys, *given, "--seed", "1")
    assert "Guests per hour: 12.5. Minutes to serve one: 3." in first
    assert answer(capsys, *given, "--seed", "1") == first
    other = answer(capsys, *given, "--seed", "2")
    assert other.splitlines()[3:] != first.splitlines()[3:]


def test_only_pythons_own_modules_are_used_and_none_for_a_connection():
    tree = ast.parse((CAFE / "waiting_line.py").read_text(encoding="utf-8"))
    used = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            used |= {name.name.partition(".")[0] for name in node.names}
        elif isinstance(node, ast.ImportFrom):
            used.add(node.module.partition(".")[0])
    assert "random" in used
    assert used <= sys.stdlib_module_names
    network = {"socket", "ssl", "http", "urllib", "ftplib", "smtplib", "asyncio"}
    assert not used & (network | {"subprocess", "importlib"})


# What a reader sees


def test_the_readme_shows_the_real_answer(usual):
    readme = (CAFE / "README.md").read_text(encoding="utf-8")
    first, *_ = re.findall(r"^```text\n(.*?)\n```$", readme, re.M | re.S)
    assert first == usual[0]


def test_the_commands_in_the_readme_work(capsys):
    readme = (CAFE / "README.md").read_text(encoding="utf-8")
    commands = re.findall(r"^```sh\n(.*?)\n```$", readme, re.M | re.S)
    assert len(commands) == 3
    texts = []
    for command in commands:
        python, path, *arguments = shlex.split(command)
        assert python == "python" and ROOT / path == CAFE / "waiting_line.py"
        texts.append(answer(capsys, *arguments))
    assert "A second person saves" in texts[1]
    assert texts[2].startswith(GROWS)


def test_the_example_is_linked_where_a_reader_looks():
    assert "examples/waiting-line/README.md" in (ROOT / "README.md").read_text("utf-8")
    guide = (ROOT / "docs" / "using-it.md").read_text("utf-8")
    assert "../examples/waiting-line)" in guide
