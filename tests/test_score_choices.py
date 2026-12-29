import runpy
from pathlib import Path

import pytest

from software_factory.specialists import SpecialistError

tool = runpy.run_path(str(Path(__file__).parents[1] / "tools" / "score_choices.py"))
score = tool["score"]


def test_prompts_hide_answers_and_choice_order_does_not_matter():
    tasks = tool["prompts"]()
    assert all(row.keys() == {"id", "task"} for row in tasks)
    cases = tool["CASES"]
    rows = [{"id": k, "roles": v[1].split()[::-1]} for k, v in cases.items()]
    assert score(rows[::-1])["exact"] == len(tasks) == 11
    assert score(rows)["differences"] == {}


def test_missing_empty_and_extra_roles_are_distinct():
    result = score(
        [
            {"id": "typo", "roles": []},
            {"id": "handoff", "roles": ["observability-engineer", "chart-maker"]},
        ]
    )
    assert result["answered"] == 2 and result["exact"] == 1
    assert result["differences"]["calendar"]["unanswered"]
    assert result["differences"]["handoff"] == {
        "unanswered": False,
        "missing": ["reliability-engineer"],
        "unexpected": ["chart-maker"],
    }
    assert result["missing_roles"] == 9 and result["unexpected_roles"] == 1
    assert score([])["exact"] == 0


@pytest.mark.parametrize(
    "rows",
    [
        None,
        [{}],
        [{"id": "typo", "roles": []}] * 2,
        [{"id": "bad", "roles": []}],
        *(
            [
                [{"id": "typo", "roles": x}]
                for x in ("text", [1], ["a", "a"], ["a", "b", "c"])
            ]
        ),
    ],
)
def test_invalid_rows(rows):
    with pytest.raises((ValueError, SpecialistError)):
        score(rows)
