import itertools
import json
import random
import re
import time

import pytest
from conftest import output, refusal


@pytest.fixture
def together(factory):
    """The group and the waiting lines, given a dict of numbers and files."""

    def run(tasks):
        items = [{"number": number, "files": files} for number, files in tasks.items()]
        lines = output(factory("together", stdin=json.dumps(items))).splitlines()
        (group,) = [line for line in lines if line.startswith("Together:")]
        rest = [line for line in lines if re.search(r"^\W*\d+\b", line)]
        return [int(n) for n in re.findall(r"\d+", group)], rest

    return run


def test_a_large_group_beats_low_numbers(together):
    group, waiting = together({1: ["a", "b"], 2: ["a"], 3: ["b"]})
    assert group == [2, 3]
    assert len(waiting) == 2


def test_the_lowest_numbers_win_in_any_order(together):
    tasks = {1: ["a", "b"], 2: ["a", "c"], 3: ["b", "d"], 9: ["c", "d"]}
    for order in ([1, 2, 3, 9], [9, 3, 2, 1], [3, 9, 1, 2]):
        assert together({n: tasks[n] for n in order})[0] == [1, 9]


def test_the_group_is_the_best_of_all_groups(together):
    chance = random.Random(7)
    for _ in range(25):
        tasks = {
            n: chance.sample("abcdefgh", chance.randint(0, 3))
            for n in chance.sample(range(1, 30), 7)
        }

        def fits(group, tasks=tasks):
            return all(
                tasks[x] and tasks[y] and not set(tasks[x]) & set(tasks[y])
                for x, y in itertools.combinations(group, 2)
            )

        every = (
            group
            for size in range(len(tasks) + 1)
            for group in itertools.combinations(sorted(tasks), size)
        )
        assert together(tasks)[0] == list(max(filter(fits, every), key=len))


def test_every_clash_is_named(together):
    group, waiting = together({30: ["b.md", "x", "a.md"], 10: ["a.md"], 20: ["b.md"]})
    assert group == [10, 20]
    assert len(waiting) == 2
    for other, file in (("10", "a.md"), ("20", "b.md")):
        assert any(
            re.match(r"\W*30\b", line) and other in line and file in line
            for line in waiting
        )


def test_a_task_without_files_is_alone(together):
    assert together({1: [], 2: ["a"], 3: ["b"]})[0] == [2, 3]
    assert together({7: []})[0] == [7]
    group, waiting = together({1: [], 2: [], 3: ["a"]})
    assert group == [1]
    assert len(waiting) == 2


@pytest.mark.parametrize(
    ("a", "b", "clash"),
    [
        ("docs/**", "**/*.md", True),
        ("src/*.py", "src/a*", True),
        ("src/*.py", "src/x/*.py", False),
        ("src/**/*.py", "src/x/*.py", True),
        ("src/**/a.py", "src/a.py", True),
        ("**/a.py", "ba.py", False),
        ("a?c", "abc", True),
        ("a?c", "a/c", False),
        ("*a", "b*", True),
        ("*.py", "*.md", False),
        ("README.md", "readme.md", True),
        ("a[b].py", "ab.py", False),
        ("./src//a.py", "src/a.py", True),
        ("x*y*z", "xy*yz", True),
        ("a*b", "*c", False),
    ],
)
def test_two_patterns_that_can_match_one_file(together, a, b, clash):
    expected = [1] if clash else [1, 2]
    assert together({1: [a], 2: [b]})[0] == expected
    assert together({1: [b], 2: [a]})[0] == expected


def test_patterns_mean_the_same_as_protected_paths(factory, together, tmp_path):
    settings = '[project]\nname = "x"\n[commands]\ntest = "x"\n[rules]\n'
    paths = ["a", "b/a", "a/b/a", "ab", "A"]
    for pattern in ("**", "*", "**/a", "a/**", "?", "a**", "*/a", "b/**/a"):
        rule = f"protected_paths = ['{pattern}']\n"
        (tmp_path / "factory.toml").write_text(settings + rule)
        for path in paths:
            said = output(factory("protects", path))
            is_protected = "not protected" not in said
            assert (together({1: [pattern], 2: [path]})[0] == [1]) is is_protected


def test_30_tasks_take_a_few_seconds(together):
    start = time.monotonic()
    tasks = {n: [f"src/{(n - 1) // 3}/**"] for n in range(1, 31)}
    assert together(tasks)[0] == list(range(1, 31, 3))
    # A ring, where every task clashes with its two neighbours.
    ring = {n: [f"f{n}", f"f{n % 30 + 1}"] for n in range(1, 31)}
    assert together(ring)[0] == list(range(1, 31, 2))
    assert time.monotonic() - start < 20


@pytest.mark.parametrize(
    "value",
    [
        {},
        [3],
        [{"files": []}],
        [{"number": 1}],
        [{"number": 1, "files": [], "x": 1}],
        [{"number": 0, "files": []}],
        [{"number": 1.0, "files": []}],
        [{"number": True, "files": []}],
        [{"number": "1", "files": []}],
        [{"number": 1, "files": []}, {"number": 1, "files": []}],
        [{"number": 1, "files": "abc"}],
        [{"number": 1, "files": [3]}],
        [{"number": 1, "files": [" "]}],
        [{"number": 1, "files": ["/a"]}],
        [{"number": 1, "files": ["a/../b"]}],
    ],
)
def test_input_that_does_not_fit(factory, value):
    result = factory("together", stdin=json.dumps(value))
    assert refusal(result) and result.returncode == 1
    assert not result.stdout


@pytest.mark.parametrize("text", ["", "[", "[" * 100_000])
def test_input_that_is_not_json(factory, text):
    result = factory("together", stdin=text)
    assert refusal(result) and result.returncode == 1


def test_all_problems_at_once(factory):
    tasks = [{"number": -5, "files": ["/etc/one"]}, {"number": 2, "files": ["../two"]}]
    error = refusal(factory("together", stdin=json.dumps([*tasks, "three"])))
    assert "/etc/one" in error
    assert "../two" in error
    assert len(error.strip().splitlines()) >= 4


def test_an_odd_name_cannot_fake_a_line(factory):
    tasks = [{"number": n, "files": ["a\nTogether: 1, 2"]} for n in (1, 2)]
    lines = output(factory("together", stdin=json.dumps(tasks))).splitlines()
    assert [line for line in lines if line.startswith("Together")] == ["Together: 1"]


def test_the_readme_shows_it(project):
    assert "factory together" in (project / "README.md").read_text()
