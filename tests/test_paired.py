import json

import pytest

from software_factory import paired

SPEC = dict(
    study="pilot",
    model="fixed",
    seed=7,
    seconds_limit=5,
    repeats=1,
    tasks={"a": "first", "b": "second"},
)


def trials(spec=SPEC):
    return [
        row | dict(outcome="pass", tokens=20, elapsed_ms=50)
        for row in paired.plan(spec)
    ]


def test_plan_is_reproducible_and_alternates():
    rows = paired.plan(SPEC)
    assert rows == paired.plan(SPEC)
    assert [r["arm"] for r in rows] == ["baseline", "factory", "factory", "baseline"]
    assert rows[0]["task"] == rows[1]["task"] != rows[2]["task"]


def test_repeated_measurements_are_not_independent_tasks():
    spec = SPEC | dict(repeats=50)
    rows = trials(spec)
    for row in rows:
        if row["arm"] == "baseline":
            row["outcome"] = "timeout"
    report = paired.compare(spec, reversed(rows))
    assert report["distinct_tasks"] == report["factory_wins"] == 2
    assert report["two_sided_task_sign_p"] == 0.5
    assert report["paired_acceptance_gain"] == 1
    assert report["arms"]["baseline"]["tokens_per_pass"] is None


def test_missing_usage_and_failures_are_counted_honestly():
    rows = trials()
    rows[0].update(outcome="error", elapsed_ms=210)
    rows[1].update(tokens=None)
    report = paired.compare(SPEC, rows)
    assert report["ties"] == 1
    assert report["paired_acceptance_gain"] == 0.5
    assert report["arms"]["baseline"]["tokens_per_pass"] == 40
    assert report["arms"]["baseline"]["p95_ms"] == 210
    assert report["arms"]["factory"]["tokens_per_pass"] is None


@pytest.mark.parametrize(
    "change",
    [
        dict(trial=True),
        dict(arm="other"),
        dict(revision="wrong"),
        dict(study="wrong"),
        dict(model="other"),
        dict(seconds_limit=6),
        dict(outcome="unknown"),
        dict(elapsed_ms=5001),
        dict(tokens=-1),
        dict(tokens=True),
    ],
)
def test_unmatched_or_invalid_observations_are_rejected(change):
    rows = trials()
    rows[0].update(change)
    with pytest.raises(ValueError):
        paired.compare(SPEC, rows)


def test_omitted_and_repeated_trials_are_rejected():
    rows = trials()
    with pytest.raises(ValueError, match="missing"):
        paired.compare(SPEC, rows[1:])
    with pytest.raises(ValueError, match="duplicate"):
        paired.compare(SPEC, rows + rows[:1])


def test_cli_round_trip_and_repeated_keys(tmp_path, capsys):
    spec = tmp_path / "spec.json"
    spec.write_text(json.dumps(SPEC))
    paired.main([str(spec)])
    assert list(map(json.loads, capsys.readouterr().out.splitlines())) == paired.plan(
        SPEC
    )
    data = tmp_path / "data.jsonl"
    data.write_text("\n".join(map(json.dumps, trials())))
    paired.main([str(spec), str(data)])
    assert json.loads(capsys.readouterr().out)["ties"] == 2
    spec.write_text('{"study": "first", "study": "other"}')
    with pytest.raises(SystemExit):
        paired.main([str(spec)])
    assert "duplicate key" in capsys.readouterr().err
