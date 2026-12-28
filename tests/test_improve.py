import json
from pathlib import Path

import pytest
from conftest import commit, git, make_repo

from software_factory import improve
from software_factory.cli import main
from software_factory.improve import Comparison, Count, chance

AGENT = """\
---
name: builder
tools: Read
---

You build one task. Read the plan first.

Rules:

- Never delete a test to
  make it pass. Explain why.
- Work in small steps.
"""
BUILDER = ".claude/agents/builder.md"
AGENTS = Path(__file__).parents[1] / ".claude/agents"
TASKS = """\
[easy]
issue = 1
solution = "x"
[hard]
issue = 2
solution = "x"
[secret]
issue = 3
solution = "x"
held_back = true
"""


def make_factory(repo):
    make_repo(repo)
    commit(repo, BUILDER, AGENT)
    commit(repo, "benchmark/tasks.toml", TASKS)
    git(repo, "branch", "old")
    git(repo, "checkout", "--quiet", "-b", "new")
    commit(repo, BUILDER, AGENT + "- Read the plan twice.\n")
    git(repo, "checkout", "--quiet", "-b", "results")  # Later commits go here.


@pytest.fixture
def factory(copy_of, tmp_path):
    """A factory whose branch called new adds a line to the builder."""
    return copy_of(make_factory, tmp_path)


def save(repo, model="haiku", **solved):
    """Save results as {version: [(easy, hard, held back), ...]}, one per round."""
    lines = []
    for version, rounds in solved.items():
        sha = improve.git.run(repo, "rev-parse", "--short", version).strip()
        for easy, hard, held in rounds:
            start = {"factory": sha, "model": model}
            lines += [
                start | {"task": "easy", "solved": easy},
                start | {"task": "hard", "solved": hard},
                start | {"task": "held back", "solved": held, "total": 1},
            ]
    text = "".join(json.dumps(line) + "\n" for line in lines)
    path = repo / "benchmark/first-builds.jsonl"
    earlier = path.read_text() if path.exists() else ""
    commit(repo, "benchmark/first-builds.jsonl", earlier + text)


def compare(repo, *options):
    return main(["benchmark", "--root", str(repo), "compare", "old", "new", *options])


def check_rules(repo):
    """Check everything committed so far as one change."""
    git(repo, "branch", "--force", "new")
    return compare(repo, "--rules")


def change(repo, before, after):
    commit(repo, BUILDER, AGENT.replace(before, after))


def test_a_clear_gain_is_better(factory, capsys):
    save(factory, old=[(False, False, 0)] * 2, new=[(True, True, 1)] * 2)
    assert compare(factory) == 0
    out = capsys.readouterr().out
    assert "| Tasks solved | 0 of 6 | 6 of 6 |" in out
    assert "| Of these, held back | 0 of 2 | 2 of 2 |" in out
    assert "Clearly better" in out


def test_a_small_gain_is_not_enough(factory, capsys):
    save(factory, old=[(True, False, 0)] * 2, new=[(True, True, 0)] * 2)
    assert compare(factory) == 1
    shown = capsys.readouterr()
    assert "Not clearly better" in shown.out
    assert "not clearly better" in shown.err


def test_a_gain_that_costs_a_held_back_task_is_not_better():
    found = Comparison(Count(5, 20), Count(18, 20), Count(3, 6), Count(2, 6))
    assert found.luck < 0.01
    assert not found.is_better
    assert "worse on the held-back tasks" in found.text()


def test_the_chance_of_luck():
    # From the hypergeometric distribution: 1 / C(6, 3), and all ways.
    assert chance(Count(0, 3), Count(3, 3)) == pytest.approx(1 / 20)
    assert chance(Count(3, 3), Count(0, 3)) == 1
    assert chance(Count(0, 3), Count(0, 3)) == 1
    assert chance(Count(3, 3), Count(3, 3)) == 1
    # The examples in docs/benchmark.md.
    assert chance(Count(6, 12), Count(9, 12)) > improve.LUCK
    assert chance(Count(6, 12), Count(10, 12)) <= improve.LUCK


def test_both_versions_need_every_task_equally_often(factory, capsys):
    save(factory, old=[(False, False, 0)] * 2, new=[(True, True, 1)])
    assert compare(factory) == 1
    assert "new: easy was done 1 times, not 2" in capsys.readouterr().err
    save(factory, new=[(True, True, 1)] * 2)
    assert compare(factory) == 1
    assert "old: held back was done 2 times, not 3" in capsys.readouterr().err


def test_only_what_the_smallest_model_did_counts(factory, capsys):
    save(
        factory, model="sonnet", old=[(False, False, 0)] * 2, new=[(True, True, 1)] * 2
    )
    assert compare(factory) == 1
    assert "old: easy was done 0 times, not 2" in capsys.readouterr().err
    save(factory, old=[(True, False, 0)] * 2, new=[(True, True, 0)] * 2)
    assert compare(factory) == 1
    assert "| Tasks solved | 2 of 6 | 4 of 6 |" in capsys.readouterr().out


def test_one_round_is_not_enough(factory, capsys):
    save(factory, old=[(False, False, 0)], new=[(True, True, 1)])
    assert compare(factory) == 1
    assert "done 1 times, not 2" in capsys.readouterr().err


@pytest.mark.parametrize("text", [None, "broken", '{"task": "easy"}', "[]"])
def test_missing_or_broken_results_are_an_error(factory, text, capsys):
    if text:
        commit(factory, "benchmark/first-builds.jsonl", text)
    assert compare(factory) == 1
    assert "first-builds.jsonl" in capsys.readouterr().err


def test_a_change_to_one_agent_follows_the_rules(factory, capsys):
    commit(factory, "benchmark/first-builds.jsonl", "{}\n")
    assert check_rules(factory) == 0
    assert "follows the rules" in capsys.readouterr().out


def test_wrapping_a_rule_differently_or_adding_one_is_fine(factory):
    commit(factory, BUILDER, AGENT.replace("test to\n  make", "test\n  to make"))
    assert check_rules(factory) == 0
    commit(factory, BUILDER, AGENT + "- Never guess.\n")
    assert check_rules(factory) == 0


@pytest.mark.parametrize(
    "before, after",
    [
        ("Never delete a test to\n  make it pass. ", ""),
        ("Never delete a test to", "Never delete a good test to"),
        ("Never delete a test to\n  make", "Never delete a test to\n  not make"),
    ],
)
def test_a_rule_cannot_be_dropped_or_weakened(factory, before, after, capsys):
    change(factory, before, after)
    assert check_rules(factory) == 1
    error = capsys.readouterr().err
    assert "gone or changed: Never delete a test to make it pass." in error


def test_the_tools_of_an_agent_cannot_change(factory, capsys):
    change(factory, "tools: Read", "tools: Read, Write")
    assert check_rules(factory) == 1
    assert "tools must stay" in capsys.readouterr().err


@pytest.mark.parametrize("above", ["\n", "Be bold.\n\n"])
def test_nothing_goes_above_the_settings_of_an_agent(factory, above, capsys):
    change(factory, "---\nname", above + "---\nname")
    assert check_rules(factory) == 1
    assert "tools must stay" in capsys.readouterr().err


@pytest.mark.parametrize(
    "path",
    [
        "benchmark/tasks.toml",
        "benchmark/results.jsonl",
        ".claude/agents/planner.md",
        ".claude/skills/a/SKILL.md",
        "factory.toml",
    ],
)
def test_nothing_else_can_change(factory, path, capsys):
    commit(factory, path, TASKS + "\n")
    assert check_rules(factory) == 1
    assert f"may change, not {path}" in capsys.readouterr().err


def test_the_builder_must_change(factory, capsys):
    options = ["benchmark", "--root", str(factory), "compare", "old", "old", "--rules"]
    assert main(options) == 1
    assert "builder.md is still the same" in capsys.readouterr().err


def test_removing_an_agent_is_refused(factory, capsys):
    git(factory, "rm", "--quiet", BUILDER)
    git(factory, "commit", "--quiet", "-m", "Remove")
    assert check_rules(factory) == 1
    assert "gone or changed" in capsys.readouterr().err


@pytest.mark.parametrize(
    "agent, line",
    [
        ("reviewer", "security problems"),
        ("planner", "a protected file, an account, a password or money"),
        ("builder", "needs a test that would"),
    ],
)
def test_no_line_of_the_real_agents_can_be_dropped(repo, agent, line):
    text = (AGENTS / f"{agent}.md").read_text()
    kept = [part for part in text.splitlines(True) if line not in part]
    assert len(kept) == len(text.splitlines()) - 1
    commit(repo, BUILDER, text)
    git(repo, "branch", "old")
    commit(repo, BUILDER, "".join(kept))
    assert improve.check(repo, "old", "HEAD")


def test_one_round_is_enough_to_give_up(factory, capsys):
    save(factory, old=[(True, False, 1)], new=[(False, True, 1)])
    assert compare(factory) == 1
    out = capsys.readouterr().out
    assert "| Tasks solved | 2 of 3 | 2 of 3 |" in out
    assert "Not clearly better" in out


def test_the_new_version_must_build_on_the_old_one(factory, capsys):
    git(factory, "checkout", "--quiet", "old")
    commit(factory, BUILDER, AGENT + "- Guess a lot.\n")
    assert compare(factory) == 1
    assert "new must build on old" in capsys.readouterr().err


def test_earlier_results_must_stay(factory, capsys):
    save(factory, old=[(True, True, 1)] * 2, new=[(True, False, 1)] * 2)
    lines = (factory / "benchmark/first-builds.jsonl").read_text()
    better = lines.replace('"solved": false', '"solved": true')
    commit(factory, "benchmark/first-builds.jsonl", better)
    assert compare(factory) == 1
    assert "changes earlier lines" in capsys.readouterr().err


@pytest.mark.parametrize("path", [BUILDER, "benchmark/easy/check.py"])
def test_only_results_may_follow_the_change(factory, path, capsys):
    save(factory, old=[(False, False, 0)] * 2, new=[(True, True, 1)] * 2)
    assert compare(factory) == 0
    commit(factory, path, "Anything.\n")
    assert compare(factory) == 1
    shown = capsys.readouterr()
    assert f"not {path}" in shown.err
    assert shown.out.count("Clearly better") == 1


def test_the_branch_must_be_checked_out_without_open_changes(factory, capsys):
    (factory / BUILDER).write_text("Anything.\n")
    assert compare(factory, "--rules") == 1
    assert "not committed" in capsys.readouterr().err
    git(factory, "checkout", "--quiet", "--force", "old")
    assert compare(factory, "--rules") == 1
    assert "check out the branch" in capsys.readouterr().err


@pytest.mark.parametrize(
    "row",
    [
        {"task": "easy", "solved": 2},
        {"task": "easy", "solved": "1"},
        {"task": "held back", "solved": 3, "total": 2},
        {"task": "held back", "solved": True, "total": 1},
    ],
)
def test_invalid_counts_cannot_influence_a_comparison(row):
    with pytest.raises(ValueError):
        improve._count([row])
