import json
from datetime import date
from itertools import permutations

import pytest
from conftest import commit

from software_factory import git, scores
from software_factory.benchmark import BenchmarkError
from software_factory.scores import Run, Scores, Version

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


NEW = '[new]\nissue = 3\nsolution = "c"\n'


@pytest.fixture
def at(repo):
    """Saves a list of tasks and gives the short name of its commit."""

    def save(text):
        commit(repo, "benchmark/tasks.toml", text)
        return git.run(repo, "rev-parse", "--short", "HEAD").strip()

    return save


def whole(factory, solved=1, day=5):
    return [
        line("alpha", True, day=day, factory=factory),
        line("held back", solved, day=day, total=1, factory=factory),
    ]


def load_from(root, *lines):
    (root / "benchmark" / "results.jsonl").write_text("\n".join(lines))
    return scores.load(root)


def test_a_run_is_checked_against_the_tasks_of_its_own_time(repo, at):
    old = at(TASKS)
    new = at(TASKS.replace("alpha", "renamed") + NEW)
    found = load_from(repo, *whole(old), *whole(new, day=6))
    old_run = Run(date(2027, 1, 5), 2, 2, old_tasks=True)
    assert found == Scores((old_run,), unfinished=1)


def test_a_new_task_that_is_done_first_is_not_part_of_the_run_before(repo, at):
    old, new = at(TASKS), at(NEW + TASKS)
    lines = [*whole(old), line("new", False, day=6, factory=new), *whole(new, day=6)]
    old_run = Run(date(2027, 1, 5), 2, 2, old_tasks=True)
    expected = (old_run, Run(date(2027, 1, 6), 2, 3))
    assert load_from(repo, *lines) == Scores(expected)


def test_an_unfinished_run_ends_when_the_list_of_tasks_changes(repo, at):
    old, new = at(TASKS), at(NEW + TASKS)
    lines = [
        line("alpha", True, factory=old),
        line("new", True, day=6, factory=new),
        *whole(new, day=6),
    ]
    expected = Scores((Run(date(2027, 1, 6), 3, 3),), unfinished=1)
    assert load_from(repo, *lines) == expected


def test_commits_that_are_gone_use_the_list_before_them(repo, at):
    old = at(TASKS)
    at(TASKS + NEW)
    first, last = whole(old)
    lines = [first, last.replace(old, "abc1234"), *whole("abc1234", 0, 6), ALPHA]
    runs = (date(2027, 1, 5), 2, 2), (date(2027, 1, 6), 1, 2)
    expected = tuple(Run(*run, old_tasks=True) for run in runs)
    assert load_from(repo, *lines) == Scores(expected, unfinished=1)


@pytest.mark.parametrize("factory", ["abc1234", "HEAD", "--help", 5, None])
def test_without_the_commit_only_todays_tasks_show_a_finished_run(repo, at, factory):
    at(TASKS + NEW)
    lines = [*whole(factory), line("new", True), line("alpha", True, factory=factory)]
    expected = Scores((Run(date(2027, 1, 5), 3, 3),), unclear=1)
    assert load_from(repo, *lines) == expected


@pytest.mark.parametrize("text", ["not toml", "alpha = 1", None])
def test_a_commit_without_a_usable_list_is_unknown(repo, at, text):
    if text is None:
        used = git.run(repo, "rev-parse", "--short", "HEAD").strip()
    else:
        used = at(text)
    at(TASKS)
    assert load_from(repo, line("alpha", True, factory=used)) == Scores(unclear=1)


def test_a_project_inside_a_bigger_repo(repo):
    commit(repo, "inner/benchmark/tasks.toml", TASKS)
    old = git.run(repo, "rev-parse", "--short", "HEAD").strip()
    commit(repo, "inner/benchmark/tasks.toml", TASKS + NEW)
    found = load_from(repo / "inner", *whole(old))
    assert found == Scores((Run(date(2027, 1, 5), 2, 2, old_tasks=True),))


def test_another_number_of_held_back_tasks_is_another_list(load):
    (run,) = load(ALPHA, line("held back", 1, total=3)).finished
    assert run == Run(date(2027, 1, 5), 2, 4, old_tasks=True)


def a_try(task, solved, model="haiku", **more):
    return line(task, solved, model=model, **more)


def first_tries(root, *lines):
    (root / "benchmark").mkdir(exist_ok=True)
    (root / "benchmark" / "first-builds.jsonl").write_text("\n".join(lines))
    return scores.first_tries(root)


@pytest.mark.parametrize(
    ("first", "later"), [("abc1234", "abc12345"), ("abc12345", "abc1234")]
)
def test_a_longer_name_of_a_commit_is_the_same_version(tmp_path, first, later):
    found = first_tries(
        tmp_path,
        a_try("alpha", True, factory=first),
        a_try("alpha", False, day=6, factory=later),
    )
    assert found == (Version(first, "haiku", date(2027, 1, 6), 1, 2),)


def test_two_rounds_of_first_tries_are_added_up(tmp_path):
    rounds = [
        a_try("alpha", True, factory="abc1234"),
        a_try("held back", 1, total=2, factory="abc1234"),
    ]
    found = first_tries(tmp_path, *rounds, *rounds)
    assert found == (Version("abc1234", "haiku", date(2027, 1, 5), 4, 6),)


def test_each_model_has_its_own_sum(tmp_path):
    found = first_tries(
        tmp_path,
        a_try("alpha", True, "sonnet", factory="abc1234"),
        a_try("alpha", False, factory="abc1234"),
        a_try("bravo", True, "sonnet", day=6, factory="abc12345"),
    )
    assert found == (
        Version("abc1234", "sonnet", date(2027, 1, 6), 2, 2),
        Version("abc1234", "haiku", date(2027, 1, 5), 0, 1),
    )


@pytest.mark.parametrize("factory", ["abc123", "a" * 65, "ABC1234", "HEAD~1234", ""])
def test_a_first_try_needs_a_commit(tmp_path, factory):
    with pytest.raises(BenchmarkError, match='line 1: "factory" must be a commit'):
        first_tries(tmp_path, a_try("alpha", True, factory=factory))


def test_unknown_old_suite_cannot_supply_the_next_hidden_score(load):
    result = load(
        line("retired", True, factory="1111111"),
        line("held back", 3, total=3, factory="1111111"),
        line("alpha", True, factory="2222222"),
        line("held back", 0, total=1, factory="2222222"),
    )
    assert result == Scores((Run(date(2027, 1, 5), 1, 2),), unclear=1)


@pytest.mark.parametrize(
    "names", list(permutations(["abc1234", "abc12345", "abc12346"]))
)
def test_ambiguous_short_commit_is_never_assigned_by_order(tmp_path, names):
    with pytest.raises(BenchmarkError, match="ambiguous"):
        first_tries(tmp_path, *(a_try("alpha", True, factory=c) for c in names))


def test_longer_distinct_commits_with_shared_prefix_are_separate(tmp_path):
    found = first_tries(
        tmp_path,
        a_try("alpha", True, factory="abc12345"),
        a_try("alpha", False, factory="abc12346"),
        a_try("alpha", True, factory="abc123456"),
    )
    assert [(v.commit, v.solved, v.total) for v in found] == [
        ("abc12345", 2, 2),
        ("abc12346", 0, 1),
    ]


def test_a_short_name_can_bridge_longer_spellings_across_models(tmp_path):
    found = first_tries(
        tmp_path,
        a_try("alpha", True, factory="abc123456"),
        a_try("alpha", False, "sonnet", factory="abc1234"),
        a_try("alpha", True, factory="abc12345"),
    )
    assert [(v.commit, v.model, v.total) for v in found] == [
        ("abc123456", "haiku", 2),
        ("abc1234", "sonnet", 1),
    ]


def test_conflicting_long_names_in_other_models_are_still_ambiguous(tmp_path):
    with pytest.raises(BenchmarkError, match="ambiguous"):
        first_tries(
            tmp_path,
            a_try("alpha", False, factory="abc1234"),
            a_try("alpha", False, factory="abc12345"),
            a_try("alpha", True, "sonnet", factory="abc12346"),
        )
