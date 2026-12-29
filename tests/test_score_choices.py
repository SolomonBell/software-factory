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


def test_extended_catalog_is_covered_without_exposing_keys():
    cases = tool["EXTENDED"]
    prompts = tool["prompts"]("v2")
    assert len(prompts) == len(cases) == 42
    assert prompts[:11] == tool["prompts"]()
    assert all(row.keys() == {"id", "task"} for row in prompts)
    rows = [{"id": k, "roles": v[1].split()[::-1]} for k, v in cases.items()]
    assert {name for row in rows for name in row["roles"]} == set(tool["load"]())
    assert score(rows[::-1], "v2")["exact"] == 42
    assert score([], "v2")["exact"] == 0


def test_cli_rejects_duplicate_fields(tmp_path, capsys):
    path = tmp_path / "choices.json"
    path.write_text('[{"id":"typo","roles":[],"roles":["test-writer"]}]')
    with pytest.raises(SystemExit):
        tool["main"](["--version", "v2", str(path)])
    assert "duplicate JSON field" in capsys.readouterr().err
