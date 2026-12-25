import io

import pytest

from software_factory import plan
from software_factory.cli import main
from software_factory.plan import PlanError

PLAN = """# Tip calculator

## Summary

Splits a restaurant bill between friends.

## Stories

Each story starts with an empty screen.

1. Ada enters 100 and 20%, and sees 120.
2. Bo enters nothing,
   and is asked for an amount.

## Step 1: Work out the tip

### Goal

Add the tip to the bill.

### Done means

- 100 with 20% gives 120

## Step 2: Split the bill

### Goal

Divide the total.

### Done means

- 120 between 4 people gives 30

### Do not touch

Don't round.
"""


def run(monkeypatch, text, *options):
    monkeypatch.setattr("sys.stdin", io.StringIO(text))
    return main(["plan", *options])


def problems(text):
    with pytest.raises(PlanError) as error:
        plan.parse(text)
    return error.value.problems


def test_a_plan_is_split_into_its_parts():
    found = plan.parse(PLAN)
    assert found.title == "Tip calculator"
    assert found.summary == "Splits a restaurant bill between friends."
    assert found.story_count == 2
    assert found.stories.endswith("and is asked for an amount.")
    assert [step.title for step in found.steps] == [
        "Work out the tip",
        "Split the bill",
    ]
    assert found.steps[1].avoid == "Don't round."
    assert plan.parse(PLAN.replace("\n", "\r\n")) == found


def test_the_builder_sees_its_step_but_no_story(monkeypatch, capsys):
    assert run(monkeypatch, PLAN, "--step", "2") == 0
    out = capsys.readouterr().out
    assert "120 between 4 people gives 30" in out
    assert "1. Work out the tip" in out
    assert "Add the tip to the bill." not in out
    for hidden in ("Ada", "Bo", "Stories", "stories"):
        assert hidden not in out


def test_the_tester_sees_the_stories_but_no_step(monkeypatch, capsys):
    assert run(monkeypatch, PLAN, "--stories") == 0
    out = capsys.readouterr().out
    assert "Each story starts with an empty screen." in out
    assert "1. Ada enters 100" in out
    assert "2. Bo enters nothing" in out
    assert "Work out the tip" not in out


def test_a_valid_plan_is_counted(monkeypatch, capsys):
    assert run(monkeypatch, PLAN) == 0
    out = capsys.readouterr().out
    assert out == "Tip calculator: the plan is valid (2 steps, 2 stories)\n"


@pytest.mark.parametrize("number", ["0", "3", "-1"])
def test_a_step_that_does_not_exist_is_an_error(monkeypatch, capsys, number):
    assert run(monkeypatch, PLAN, "--step", number) == 1
    assert f"there is no step {number}" in capsys.readouterr().err


@pytest.mark.parametrize(
    "old, new, problem",
    [
        ("# Tip calculator\n", "", "must start with its title"),
        ("# Tip calculator\n", "# Tip calculator\n\nHi\n", "must start with its title"),
        ("# Tip calculator\n", "# Tip\n# Calculator\n", "must start with its title"),
        ("Splits a restaurant bill between friends.", "", "Summary is empty"),
        ("1. Ada", "Ada", "Stories must be a list"),
        ("2. Bo", "3. Bo", "Stories must be a list"),
        ("2. Bo", "2) Bo", "Stories must be a list"),
        ("2. Bo", "2.Bo", "Stories must be a list"),
        ("2. Bo", "4.Bo", "Stories must be a list"),
        ("2. Bo", "(2) Bo", "Stories must be a list"),
        ("2. Bo", "2: Bo", "Stories must be a list"),
        ("2. Bo", "**2.** Bo", "Stories must be a list"),
        ("2. Bo", "Story 2: Bo", "Stories must be a list"),
        ("## Step 2", "---\n\n## Step 2", "must not contain dividers"),
        ("## Step 2", "* * *\n\n## Step 2", "must not contain dividers"),
        ("2. Bo", "  2. Bo", "Stories must be a list"),
        ("2. Bo", "- Bo", "Stories must be a list"),
        ("2. Bo enters nothing,", "2. ", "Stories must be a list"),
        ("Splits a", "### Stories\n\nAda.\n\nSplits a", "Summary must not contain"),
        ("### Goal\n\nAdd", "Hi\n\n### Goal\n\nAdd", "step 1: text before"),
        ("### Goal\n\nAdd", "### Goal\n\nx\n\n### Goal\n\nAdd", "Goal appears twice"),
        ("### Do not touch", "### Don't touch", "step 2: unexpected section: Don't"),
        ("### Do not touch", "### Stories", "step 2: unexpected section: Stories"),
        ("1. Ada enters 100 and 20%, and sees 120.", "1. ", "Stories must be a list"),
        ("## Stories", "## Story", "unexpected section: Story"),
        ("## Step 2", "## Step 3", "expected step 2, found step 3"),
        ("Add the tip to the bill.", "", "step 1: Goal is empty"),
        ("- 120 between 4 people gives 30", "", "step 2: Done means is empty"),
        ("## Step 2: Split", "## Notes\n\nHi\n\n## Step 2: Split", "section: Notes"),
    ],
)
def test_a_broken_plan_says_what_is_wrong(old, new, problem):
    assert old in PLAN
    assert any(problem in found for found in problems(PLAN.replace(old, new)))


def test_a_plan_needs_stories_and_a_sensible_number_of_steps():
    start = PLAN.split("## Step 1")[0]
    assert "the plan needs 1 to 10 steps, and it has 0" in problems(start)
    step = "## Step {}: More\n\n### Goal\n\nx\n\n### Done means\n\ny\n\n"
    many = start + "".join(step.format(n) for n in range(1, 12))
    assert "the plan needs 1 to 10 steps, and it has 11" in problems(many)
    without = start.split("## Stories")[0] + step.format(1)
    assert problems(without) == [
        "Stories must be a list numbered 1. 2. 3. and so on, "
        "with the other lines of a story indented"
    ]


@pytest.mark.parametrize("heading", ["#", " ##", "##", " ###", "####"])
@pytest.mark.parametrize("before", ["- 100 with 20% gives 120", "Don't round."])
def test_no_other_heading_can_carry_a_story_to_the_builder(heading, before):
    text = PLAN.replace(before, f"{before}\n\n{heading} Stories\n\n1. Zed sees 7.")
    assert problems(text)


def test_lines_with_only_spaces_count_as_blank():
    text = PLAN.replace("2. Bo", "   \n2. Bo")
    assert plan.parse(text).story_count == 2
