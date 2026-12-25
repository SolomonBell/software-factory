import io
import itertools
import json
import random
import re
import time
from pathlib import Path

import pytest

from software_factory import settings, together
from software_factory.cli import main
from software_factory.together import Task, TogetherError


def run(monkeypatch, tasks):
    monkeypatch.setattr("sys.stdin", io.StringIO(json.dumps(tasks)))
    return main(["together"])


def problems(value):
    text = value if isinstance(value, str) else json.dumps(value)
    with pytest.raises(TogetherError) as error:
        together.parse(text)
    return error.value.problems


def numbers(tasks):
    """The numbers of the best group, given a dict of numbers and files."""
    found = together.group([Task(n, tuple(files)) for n, files in tasks.items()])
    return [task.number for task in found]


def lines(tasks):
    items = [{"number": n, "files": files} for n, files in tasks.items()]
    return together.lines(together.parse(json.dumps(items)))


def test_the_example_in_the_readme(monkeypatch, capsys):
    page = Path(__file__).parent.parent / "docs" / "commands.md"
    readme = page.read_text(encoding="utf-8")
    example = re.search(
        r"factory together <<'END'\n(.*?)END\n.*?```text\n(.*?)```", readme, re.DOTALL
    )
    assert run(monkeypatch, json.loads(example[1])) == 0
    out = capsys.readouterr().out
    assert out == example[2]
    assert out == (
        "Together: 12, 14\n"
        "Waiting:\n"
        "  15: clashes with 12 on docs/start.md (12 lists docs/**)\n"
        "  16: lists no files, so it can't be grouped\n"
    )


def test_a_large_group_beats_low_numbers():
    assert numbers({1: ["a", "b"], 2: ["a"], 3: ["b"]}) == [2, 3]


def test_the_lowest_numbers_win_a_tie_in_any_order():
    # 1 and 9 beat 2 and 3, because the lowest number is compared first.
    tasks = {1: ["a", "b"], 2: ["a", "c"], 3: ["b", "d"], 9: ["c", "d"]}
    for order in itertools.permutations(tasks):
        assert numbers({n: tasks[n] for n in order}) == [1, 9]


def test_the_group_is_the_same_as_when_trying_every_group():
    chance = random.Random(40)
    for _ in range(300):
        tasks = {
            n: chance.sample("abcdefgh", chance.randint(0, 3))
            for n in chance.sample(range(1, 30), chance.randint(1, 8))
        }

        def fits(group, tasks=tasks):
            return all(
                tasks[x] and tasks[y] and not set(tasks[x]) & set(tasks[y])
                for x, y in itertools.combinations(group, 2)
            )

        # combinations() starts with the lowest numbers, and max() keeps the first.
        every = (
            group
            for size in range(len(tasks) + 1)
            for group in itertools.combinations(sorted(tasks), size)
        )
        assert numbers(tasks) == list(max(filter(fits, every), key=len))


def test_every_clash_of_a_waiting_task_is_listed():
    assert lines({3: ["b", "x", "a"], 1: ["a"], 2: ["b"]}) == [
        "Together: 1, 2",
        "Waiting:",
        "  3: clashes with 1 on a",
        "  3: clashes with 2 on b",
    ]


def test_nothing_waits_without_a_clash():
    assert lines({2: ["b"], 1: ["a"]}) == ["Together: 1, 2"]


def test_a_task_without_files_is_never_grouped_with_another():
    assert numbers({1: [], 2: ["a"], 3: ["b"]}) == [2, 3]
    assert lines({7: []}) == ["Together: 7"]
    assert lines({1: [], 2: [], 3: ["a"]}) == [
        "Together: 1",
        "Waiting:",
        "  2: lists no files, so it can't be grouped",
        "  3: clashes with 1, which lists no files",
    ]


def test_no_tasks(monkeypatch, capsys):
    assert run(monkeypatch, []) == 0
    assert capsys.readouterr().out == "No tasks given.\n"


@pytest.mark.parametrize(
    ("value", "message"),
    [
        ({}, "the input must be a list of tasks"),
        ([3], "item 1: it must be an object with number and files"),
        ([{"files": []}], "item 1: number is missing"),
        ([{"number": 1}], "item 1: files is missing"),
        ([{"number": 1, "files": [], "x": 1}], "item 1: unknown key 'x'"),
        *(
            (
                [{"number": number, "files": []}],
                "item 1: number must be a whole number, 1 or more",
            )
            for number in (0, -1, 1.0, "1", True, None)
        ),
        ([{"number": 1, "files": []}] * 2, "item 2: task 1 is already listed"),
        ([{"number": 1, "files": "a"}], "item 1: files must be a list"),
        (
            [{"number": n, "files": []} for n in range(1, 32)],
            "at most 30 tasks fit, and there are 31",
        ),
    ],
)
def test_input_that_does_not_fit_is_refused(value, message):
    assert problems(value) == [message]


@pytest.mark.parametrize(
    ("file", "message"),
    [
        (3, "each file must be text that isn't blank, not 3"),
        (" ", "each file must be text that isn't blank, not ' '"),
        ("/a", "'/a' must be a path inside the project, without a / in front"),
        ("\\a", r"'\\a' must be a path inside the project, without a / in front"),
        ("a/../b", "'a/../b' must not contain .."),
        ("./", "'./' doesn't name a file"),
        ("docs/", "'docs/' is a folder: use 'docs/**' for all of it"),
        ("docs/.", "'docs/.' is a folder: use 'docs/**' for all of it"),
    ],
)
def test_a_file_that_does_not_fit_is_refused(file, message):
    assert problems([{"number": 1, "files": [file]}]) == [f"item 1: {message}"]


@pytest.mark.parametrize("text", ["", "[", "[" * 100_000, "[" + "1" * 5000 + "]"])
def test_input_that_is_not_json_is_refused(text):
    [problem] = problems(text)
    assert problem.startswith("the input is not valid JSON: ")


def test_all_problems_are_shown(monkeypatch, capsys):
    assert run(monkeypatch, [{"number": 0, "files": ["/a", "b/"]}, 5]) == 1
    shown = capsys.readouterr()
    assert shown.out == ""
    assert shown.err == (
        "error: item 1: number must be a whole number, 1 or more\n"
        "error: item 1: '/a' must be a path inside the project, without a / in front\n"
        "error: item 1: 'b/' is a folder: use 'b/**' for all of it\n"
        "error: item 2: it must be an object with number and files\n"
    )


def test_input_that_is_not_utf_8_is_refused(monkeypatch, capsys):
    stdin = io.TextIOWrapper(io.BytesIO(b'["\xff"]'), encoding="utf-8")
    monkeypatch.setattr("sys.stdin", stdin)
    assert main(["together"]) == 1
    assert capsys.readouterr().err.startswith("error: the input is not UTF-8: ")


def test_odd_file_names_are_printed_safely(monkeypatch):
    out = io.TextIOWrapper(io.BytesIO(), encoding="ascii", newline="")
    monkeypatch.setattr("sys.stdout", out)
    files = ["caf\xe9\nTogether: 1, 2"]
    assert run(monkeypatch, [{"number": n, "files": files} for n in (1, 2)]) == 0
    out.seek(0)
    assert out.read().splitlines() == [
        "Together: 1",
        "Waiting:",
        r"  2: clashes with 1 on caf\xe9\nTogether: 1, 2",
    ]


@pytest.mark.parametrize(
    ("a", "b", "expected"),
    [
        ("docs/**", "**/*.md", True),
        ("src/*.py", "src/a*", True),
        ("src/*.py", "src/x/*.py", False),
        ("src/**/*.py", "src/x/*.py", True),
        ("src/**/a.py", "src/a.py", True),
        ("**/a.py", "ba.py", False),
        ("**/a.py", "?a.py", False),
        ("**/a.py", "b/a.py", True),
        ("docs/**", "docs", False),
        ("a?c", "abc", True),
        ("a?c", "a/c", False),
        ("a*c", "a/c", False),
        ("a**c", "a/c", True),
        ("*a", "b*", True),
        ("*.py", "*.md", False),
        ("README.md", "readme.md", True),
        ("?.md", "\u0130.md", True),
        ("a[b].py", "ab.py", False),
        ("./src//a.py", "src\\a.py", True),
        ("skip", "**/skip", True),
        ("skip", "s", False),
    ],
)
def test_two_patterns_overlap_if_one_file_can_match_both(a, b, expected):
    assert together.overlap(a, b) is expected
    assert together.overlap(b, a) is expected


def test_patterns_mean_the_same_as_in_protected_paths():
    chance = random.Random(40)
    paths = [
        "".join(letters)
        for size in range(1, 6)
        for letters in itertools.product("ab/", repeat=size)
        if "" not in "".join(letters).split("/")
    ]
    for _ in range(300):
        size = chance.randint(1, 4)
        pattern = "/".join(
            "".join(chance.choices(["a", "b", "*", "**", "?"], k=chance.randint(1, 2)))
            for _ in range(size)
        )
        rules = settings.Settings("x", "x", protected_paths=(pattern,))
        for path in chance.sample(paths, 30):
            assert together.overlap(pattern, path) == rules.protects(path)


def test_the_most_tasks_are_grouped_quickly():
    start = time.monotonic()
    tasks = {n: [f"src/{(n - 1) // 3}/**"] for n in range(1, 31)}
    assert numbers(tasks) == list(range(1, 31, 3))
    assert time.monotonic() - start < 5
