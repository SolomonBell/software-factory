"""Checks the example in examples/timetable against rules and a search of its own."""

import ast
import importlib.util
import os
import random
import re
import subprocess
import sys
from itertools import permutations
from pathlib import Path

import pytest

ROOT = Path(__file__).parents[1]
TIMETABLE = ROOT / "examples" / "timetable"
CONFERENCE = TIMETABLE / "conference.toml"


def load(patch, name):
    spec = importlib.util.spec_from_file_location(name, TIMETABLE / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    patch.setitem(sys.modules, name, module)
    spec.loader.exec_module(module)
    return module


with pytest.MonkeyPatch.context() as patch:
    program = load(patch, "timetable")
    measure = load(patch, "measure")  # It imports timetable.
Talk = program.Talk


def broken_rules(rooms, talks, plan):
    """What is wrong with a plan. It uses nothing from the program."""
    wrong = []
    for slot in plan:
        used = [room for room, _ in slot]
        if len(set(used)) < len(used):
            wrong.append("a room twice")
        if not set(used) <= rooms.keys():
            wrong.append("an unknown room")
        speakers = [talk.speaker for _, talk in slot]
        if len(set(speakers)) < len(speakers):
            wrong.append("a speaker twice")
        groups = [group for _, talk in slot for group in set(talk.groups)]
        if len(set(groups)) < len(groups):
            wrong.append("a group twice")
        if any(talk.seats > rooms.get(room, talk.seats) for room, talk in slot):
            wrong.append("too few seats")
    planned = sorted(talk.title for slot in plan for _, talk in slot)
    if planned != sorted(talk.title for talk in talks):
        wrong.append("not every talk once")
    return wrong


def divisions(talks):
    """Every way to divide the talks into slots."""
    if not talks:
        yield []
        return
    first, *rest = talks
    for slots in divisions(rest):
        yield [[first], *slots]
        for number, slot in enumerate(slots):
            yield [*slots[:number], [first, *slot], *slots[number + 1 :]]


def fewest_slots(rooms, talks):
    """Tries everything. None if there is no plan."""
    known = {}

    def works(slot):
        key = tuple(talk.title for talk in slot)
        if key not in known:
            known[key] = any(
                not broken_rules(rooms, slot, [list(zip(order, slot, strict=True))])
                for order in permutations(rooms, len(slot))
            )
        return known[key]

    return min(
        (len(slots) for slots in divisions(talks) if all(map(works, slots))),
        default=None,
    )


def talk(title, speaker=None, groups=(), seats=10):
    return Talk(title, speaker or f"speaker of {title}", tuple(groups), seats)


def run(capsys, *arguments):
    program.main([str(argument) for argument in arguments])
    return capsys.readouterr().out


# The plan


def test_the_example_needs_six_slots():
    rooms, talks = program.read(CONFERENCE)
    assert (len(rooms), len(talks)) == (4, 16)
    answer = program.solve(rooms, talks)
    assert broken_rules(rooms, talks, answer.plan) == []
    assert (len(answer.plan), answer.greedy, answer.bound) == (6, 8, 6)
    assert answer.proven


ONE, TWO = talk("one", "Ann", ["a"]), talk("two", "Bob", ["b"], 20)


@pytest.mark.parametrize(
    ("plan", "mistake"),
    [
        ([[("big", ONE), ("big", TWO)]], "a room twice"),
        ([[("big", TWO), ("cellar", ONE)]], "an unknown room"),
        ([[("big", TWO), ("small", talk("one", "Bob"))]], "a speaker twice"),
        ([[("big", TWO), ("small", talk("one", "Ann", "ab"))]], "a group twice"),
        ([[("big", ONE), ("small", TWO)]], "too few seats"),
        ([[("big", TWO)]], "not every talk once"),
        ([[("big", TWO), ("small", ONE)], [("big", ONE)]], "not every talk once"),
    ],
)
def test_the_check_finds_each_kind_of_mistake(plan, mistake):
    rooms = {"big": 20, "small": 10}
    assert broken_rules(rooms, [ONE, TWO], [[("big", TWO), ("small", ONE)]]) == []
    assert broken_rules(rooms, [ONE, TWO], plan) == [mistake]


def small_conference(chance):
    names = [f"room {number}" for number in range(chance.randint(1, 3))]
    rooms = {name: chance.choice([10, 20, 30]) for name in names}
    talks = [
        Talk(
            f"talk {number}",
            f"speaker {chance.randint(1, 5)}",
            tuple(chance.sample("abcdef", chance.randint(0, 2))),
            chance.choice([5, 10, 10, 20, 20, 30]),
        )
        for number in range(chance.randint(0, 6))
    ]
    return rooms, talks


def test_it_agrees_with_a_program_that_tries_everything():
    chance = random.Random(187)
    impossible = greedy_was_longer = searched = 0
    for _ in range(300):
        rooms, talks = small_conference(chance)
        fewest = fewest_slots(rooms, talks)
        if fewest is None:
            impossible += 1
            with pytest.raises(program.Impossible):
                program.solve(rooms, talks)
            continue
        answer = program.solve(rooms, talks)
        assert broken_rules(rooms, talks, answer.plan) == []
        assert len(answer.plan) == fewest
        assert answer.proven
        greedy_was_longer += answer.greedy > fewest
        searched += answer.steps > 0
    # Otherwise these conferences would be too easy to show anything.
    assert min(impossible, greedy_was_longer, searched) >= 5


@pytest.mark.parametrize(
    ("rooms", "talks", "slots"),
    [
        ({}, [], 0),
        ({"a": 10}, [talk("only")], 1),
        ({"a": 10, "b": 10}, [talk(str(n), "Ann") for n in range(5)], 5),
        ({"a": 10, "b": 10}, [talk(str(n)) for n in range(5)], 3),
        # The small room is no help for large talks.
        ({"a": 10, "b": 5}, [talk(str(n)) for n in range(4)], 4),
    ],
)
def test_small_cases_that_a_person_can_check(rooms, talks, slots):
    answer = program.solve(rooms, talks)
    assert broken_rules(rooms, talks, answer.plan) == []
    assert (len(answer.plan), answer.proven) == (slots, True)


# What it says about the proof


def test_it_says_that_the_plan_is_proven(capsys):
    last = run(capsys).splitlines()[-1]
    assert last == "Proven: no plan with fewer than 6 slots exists."


def test_it_says_that_a_stopped_search_proves_nothing(capsys):
    text = run(capsys, "--steps", 5)
    assert "Slot 8\n" in text and "Slot 9\n" not in text
    assert "Proven:" not in text
    assert text.splitlines()[-1] == (
        "Not proven: the search stopped at its limit of 5 steps. "
        "A shorter plan may exist, but none with fewer than 5 slots."
    )


def test_every_limit_gives_a_true_answer():
    rooms, talks = program.read(CONFERENCE)
    proven = set()
    for steps in range(51):
        answer = program.solve(rooms, talks, steps)
        assert broken_rules(rooms, talks, answer.plan) == []
        assert answer.steps <= steps
        assert answer.bound <= 6 <= len(answer.plan)
        assert not answer.proven or len(answer.plan) == 6
        proven.add(answer.proven)
    assert proven == {True, False}


def test_a_first_plan_as_short_as_the_bound_needs_no_step():
    answer = program.solve({"a": 10}, [talk("one"), talk("two")], 0)
    assert (len(answer.plan), answer.proven, answer.steps) == (2, True, 0)


def test_a_limit_below_zero_is_refused(capsys):
    with pytest.raises(SystemExit) as stop:
        program.main(["--steps", "-1"])
    assert stop.value.code == 2
    assert "--steps" in capsys.readouterr().err


# The file


ROOMS = "[rooms]\nhall = 100\n"
GOOD = {"title": '"One"', "speaker": '"Ann"', "groups": '["a"]', "seats": "50"}


def part(**changes):
    values = GOOD | changes
    lines = [f"{key} = {value}" for key, value in values.items() if value is not None]
    return "\n".join(["[[talks]]", *lines, ""])


def written(tmp_path, text):
    path = tmp_path / "some.toml"
    path.write_bytes(text if isinstance(text, bytes) else text.encode())
    return path


@pytest.mark.parametrize(
    ("text", "problem"),
    [
        ("[rooms", "not right TOML"),
        (b"\xff", "not a text in UTF-8"),
        (ROOMS, "missing: talks"),
        ("talks = []", "missing: rooms"),
        ("snacks = 1\n" + ROOMS + part(), "unknown: 'snacks'"),
        ("rooms = 1\ntalks = []", "[rooms]"),
        ("talks = 1\n" + ROOMS, "[[talks]]"),
        ("talks = [1]\n" + ROOMS, "talk 1 must be"),
        (ROOMS + part(speaker=None), "talk 1 has something wrong: missing: speaker"),
        (ROOMS + part(groups=None, group='["a"]'), "missing: groups; unknown: 'group'"),
        (ROOMS + part(title='" "'), "the title of talk 1"),
        (ROOMS + part(speaker='""'), "the speaker of talk 1, 'One'"),
        (ROOMS + part(speaker="7"), "the speaker of talk 1, 'One'"),
        (ROOMS + part(title='"One\\nSlot 2"'), "on one line"),
        ('[rooms]\n"" = 5\n' + part(), "the name of a room"),
        ("[rooms]\nhall = 0\n" + part(), "room 'hall' must be a whole number"),
        (ROOMS + part(seats="0"), "talk 1, 'One' must be a whole number"),
        (ROOMS + part(seats="2.5"), "not 2.5"),
        (ROOMS + part(seats="true"), "not True"),
        (ROOMS + part(groups='"a"'), "must be a list"),
        (ROOMS + part(groups="[1]"), "each group of talk 1, 'One'"),
        (ROOMS + part(groups='[""]'), "each group of talk 1, 'One'"),
        (ROOMS + part() * 2, "two talks have the title 'One'"),
        (ROOMS + part() + part(title='"Two"', speaker='"ann "'), "the speakers 'Ann'"),
        (ROOMS + part(groups='["a b", "A  B"]'), "the groups 'a b' and 'A  B'"),
        (ROOMS + part(groups='["\\u00e9", "e\\u0301"]'), "the same name"),
        (ROOMS + part() * 101, "101 talks are too many, the limit is 100"),
    ],
)
def test_a_wrong_file_stops_with_the_reason(tmp_path, text, problem):
    with pytest.raises(SystemExit) as stop:
        program.main([str(written(tmp_path, text))])
    assert str(stop.value).startswith("Stopped: ")  # A text means exit code 1.
    assert problem in str(stop.value)


def test_a_missing_file_stops_with_its_name(tmp_path):
    with pytest.raises(SystemExit, match=r"^Stopped: .*none\.toml can't be read"):
        program.main([str(tmp_path / "none.toml")])


def test_a_talk_may_have_no_group_and_a_hundred_talks_are_fine(tmp_path):
    parts = [part(title=f'"{number}"', groups="[]") for number in range(100)]
    _, talks = program.read(written(tmp_path, ROOMS + "".join(parts)))
    assert len(talks) == 100
    assert talks[0].groups == ()


def test_no_talks_need_no_slots(tmp_path, capsys):
    text = run(capsys, written(tmp_path, "talks = []\n[rooms]\n"))
    assert text.splitlines()[-1] == "Proven: no plan with fewer than 0 slots exists."


def test_it_says_why_no_plan_is_possible(tmp_path, capsys):
    large = part(title='"Two"', seats="200") + part(title='"Three"', seats="101")
    text = run(capsys, written(tmp_path, ROOMS + part() + large))
    assert text == (
        "No plan is possible:\n"
        "'Two' needs 200 seats, but the largest room has 100.\n"
        "'Three' needs 101 seats, but the largest room has 100.\n"
    )
    text = run(capsys, written(tmp_path, "[rooms]\n" + part()))
    assert text == "No plan is possible:\nThere is no room.\n"


# The same each time, and what a reader sees


def test_the_order_that_python_picks_changes_nothing_and_the_readme_is_real():
    texts = [
        subprocess.run(
            [sys.executable, "-B", TIMETABLE / "timetable.py"],
            env={**os.environ, "PYTHONHASHSEED": seed},
            capture_output=True, text=True, check=True,
        ).stdout
        for seed in ("1", "2")
    ]  # fmt: skip
    assert texts[0] == texts[1]
    readme = (TIMETABLE / "README.md").read_text(encoding="utf-8")
    blocks = re.findall(r"^```text\n(.*?)^```$", readme, re.M | re.S)
    assert blocks[0] == texts[0]


@pytest.mark.parametrize("name", ["timetable.py", "measure.py"])
def test_only_pythons_own_modules_are_used_and_none_for_a_connection(name):
    tree = ast.parse((TIMETABLE / name).read_text(encoding="utf-8"))
    used = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            used |= {one.name.partition(".")[0] for one in node.names}
        elif isinstance(node, ast.ImportFrom):
            used.add(node.module.partition(".")[0])
    assert "argparse" in used
    assert used <= sys.stdlib_module_names | {"timetable"}
    network = {"socket", "ssl", "http", "urllib", "ftplib", "smtplib", "asyncio"}
    assert not used & (network | {"subprocess", "importlib"})


def test_the_measurement_gives_the_same_table_twice():
    first = measure.table((10,), 3)
    assert first == measure.table((10,), 3)
    assert first.splitlines()[1].endswith("3 of 3")
    assert "seconds" not in first
    assert "seconds" in measure.table((10,), 1, seconds=True)


def test_the_readme_has_the_real_numbers_and_commands():
    readme = (TIMETABLE / "README.md").read_text(encoding="utf-8")
    assert "**6 slots are enough, and 5 are not.**" in readme
    assert re.search(r"simple way to plan.*needs 8\.", readme, re.S)
    for command in ("timetable.py\n", "timetable.py --steps 5\n", "measure.py"):
        assert f"\npython examples/timetable/{command}" in readme
    sizes = re.findall(r"^\| (\d+) \|", readme, re.M)
    assert sizes == [str(size) for size in measure.SIZES]
    # The larger sizes would take too long here.
    for line in measure.table((10, 20, 30), measure.CONFERENCES).splitlines()[1:]:
        assert f"| {' | '.join(re.split('  +', line.strip()))} |" in readme


def test_the_example_is_linked_and_its_links_work():
    assert "(examples/timetable/README.md)" in (ROOT / "README.md").read_text("utf-8")
    guide = (ROOT / "docs" / "using-it.md").read_text("utf-8")
    assert "(../examples/timetable)" in guide
    readme = (TIMETABLE / "README.md").read_text("utf-8")
    links = re.findall(r"\]\((?!https?:|#)([^)#]+)", readme)
    assert links
    assert [link for link in links if not (TIMETABLE / link).exists()] == []
