import json
from datetime import date

import pytest

from software_factory import scores
from software_factory.benchmark import BenchmarkError
from software_factory.scores import Run, Scores

TASKS = """\
[alpha]
issue = 1
solution = "a"

[bravo]
issue = 2
solution = "b"
held_back = true
"""


def line(task, solved, day=5, **more):
    found = {"date": f"2027-01-{day:02}", "task": task, "solved": solved}
    return json.dumps(found | more, ensure_ascii=False)


@pytest.fixture
def load(tmp_path):
    (tmp_path / "benchmark").mkdir()
    (tmp_path / "benchmark" / "tasks.toml").write_text(TASKS)

    def run(*lines):
        path = tmp_path / "benchmark" / "results.jsonl"
        path.write_bytes("\r\n".join(lines).encode())
        return scores.load(tmp_path)

    return run


ALPHA = line("alpha", True)
HELD = line("held back", 1, total=1)


def test_two_rounds_on_one_commit_are_two_runs(load):
    rounds = [line("alpha", True, factory="abc1234"), line("held back", 0, total=1)]
    assert load(*rounds, *rounds).finished == (Run(date(2027, 1, 5), 1, 2),) * 2


def test_the_commit_may_change_within_a_run(load):
    found = load(
        line("alpha", True, day=5, factory="aaaaaaa"),
        line("extra", False, day=6, factory="bbbbbbb"),
        line("held back", 1, day=7, total=1, factory="ccccccc"),
    )
    assert found == Scores((Run(date(2027, 1, 7), 2, 3),))


def test_a_run_without_a_held_back_task_needs_no_held_back_line(load, tmp_path):
    (tmp_path / "benchmark" / "tasks.toml").write_text(TASKS.split("[bravo]")[0])
    assert load(ALPHA) == Scores((Run(date(2027, 1, 5), 1, 1),))


def test_a_character_that_looks_like_a_line_break_keeps_the_count(load):
    with pytest.raises(BenchmarkError, match="line 2: not a JSON object"):
        load(line("alpha", True, note="a\u2028b"), "1")


@pytest.mark.parametrize(
    ("bad", "reason"),
    [
        ("[" * 100_000, "not valid JSON"),
        (line(3, True), '"task" must be text'),
        (line("alpha", 1), '"solved" must be true or false'),
        (line("held back", True, total=1), "must be whole numbers"),
        (line("held back", 0), "must be whole numbers"),
        (line("held back", 0, total=0), "at least 1"),
        (line("held back", -1, total=1), "from 0"),
        (ALPHA.replace("2027-01-05", "20270105"), '"date" must be'),
        (ALPHA.replace('"2027-01-05"', "5"), '"date" must be'),
    ],
)
def test_a_line_that_is_not_a_result(load, bad, reason):
    with pytest.raises(BenchmarkError, match=f"line 2: .*{reason}"):
        load(HELD, bad)


def test_results_that_cant_be_read(tmp_path):
    (tmp_path / "benchmark" / "results.jsonl").mkdir(parents=True)
    with pytest.raises(BenchmarkError, match="can't read"):
        scores.load(tmp_path)
