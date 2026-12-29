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


@pytest.mark.parametrize("limit", [False, None, "20", 0, -5, 1.5])
def test_optional_limit_requires_a_positive_integer(limit):
    with pytest.raises(ValueError, match="tokens_limit"):
        paired.plan(SPEC | dict(tokens_limit=limit))


def test_legacy_plan_cannot_acquire_a_limit_in_observations():
    rows = trials()
    assert all("tokens_limit" not in row for row in rows)
    rows[0]["tokens_limit"] = 20
    with pytest.raises(ValueError, match="unplanned"):
        paired.compare(SPEC, rows)


@pytest.mark.parametrize("usage", [None, 21])
def test_budget_rejects_unverified_passes_but_keeps_failures(usage):
    spec = SPEC | dict(tokens_limit=20)
    rows = trials(spec)
    assert all(row["tokens_limit"] == 20 for row in rows)
    assert paired.compare(spec, rows)["ties"] == 2
    rows[0]["tokens"] = usage
    with pytest.raises(ValueError, match="token budget"):
        paired.compare(spec, rows)
    rows[0]["outcome"] = "timeout"
    stats = paired.compare(spec, rows)["arms"]["baseline"]
    assert stats["attempts"] == 2
    assert stats["tokens_per_pass"] == (None if usage is None else 41)


def test_token_limit_round_trip(tmp_path, capsys):
    spec = tmp_path / "study.json"
    spec.write_text(json.dumps(SPEC | dict(tokens_limit=20)))
    paired.main([str(spec)])
    rows = list(map(json.loads, capsys.readouterr().out.splitlines()))
    results = tmp_path / "data.jsonl"
    for row in rows:
        row.update(outcome="pass", tokens=20, elapsed_ms=1)
    results.write_text("\n".join(map(json.dumps, rows)))
    paired.main([str(spec), str(results)])
    assert json.loads(capsys.readouterr().out)["ties"] == 2
    for cap in (21, 20.0, None):
        rows[0]["tokens_limit"] = cap
        with pytest.raises(ValueError, match="differs"):
            paired.compare(SPEC | dict(tokens_limit=20), rows)


def test_resume_preserves_order_and_skips_observed_failures():
    spec = SPEC | dict(repeats=3, tokens_limit=20)
    rows = trials(spec)
    plan = paired.plan(spec)
    rows[0].update(outcome="error", tokens=None)
    rows[2].update(outcome="timeout", tokens=25)
    assert paired.remaining(spec, []) == plan
    assert paired.remaining(spec, rows) == []
    assert paired.remaining(spec, reversed(rows[::2])) == plan[1::2]
    with pytest.raises(ValueError, match="missing"):
        paired.compare(spec, rows[::2])


@pytest.mark.parametrize(
    "change",
    [
        dict(revision="other"),
        dict(tokens=21),
        dict(elapsed_ms=6000),
        dict(tokens_limit=40),
    ],
)
def test_resume_reuses_validation(change):
    spec = SPEC | dict(tokens_limit=20)
    rows = trials(spec)
    rows[1].update(change)
    with pytest.raises(ValueError):
        paired.remaining(spec, rows[:2])


def test_remaining_cli_validates_before_output(tmp_path, capsys):
    spec = tmp_path / "study.json"
    spec.write_text(json.dumps(SPEC))
    file = tmp_path / "saved.jsonl"
    args = [str(spec), str(file), "--remaining"]
    row = json.dumps(trials()[0]) + "\n"
    file.write_text(row)
    paired.main(args)
    assert (
        list(map(json.loads, capsys.readouterr().out.splitlines()))
        == paired.plan(SPEC)[1:]
    )
    file.write_text(row * 2)
    with pytest.raises(SystemExit):
        paired.main(args)
    captured = capsys.readouterr()
    assert captured.out == "" and "duplicate" in captured.err
    assert file.read_text() == row * 2


@pytest.mark.parametrize("operation", [paired.compare, paired.remaining])
@pytest.mark.parametrize(
    "change",
    [
        dict(seed=99),
        dict(repeats=2),
        dict(tasks=SPEC["tasks"] | {"c": "third"}),
        dict(tasks={"a": "first", "b": "updated"}),
        dict(grader="another revision"),
    ],
)
def test_checkpoint_belongs_to_entire_study(operation, change):
    rows = trials()
    if operation is paired.remaining:
        rows = [row for row in rows if row["task"] == "a"]
    with pytest.raises(ValueError, match="differs"):
        operation(SPEC | change, rows)


def test_plan_identity_is_stable_and_does_not_export_metadata():
    spec = SPEC | {"notes": {"private": "hidden-marker", "version": 1}}
    other = dict(reversed(list(spec.items())))
    other["tasks"] = dict(reversed(list(spec["tasks"].items())))
    other["notes"] = {"version": 1, "private": "hidden-marker"}
    rows = trials(spec)
    assert "hidden-marker" not in json.dumps(rows)
    assert paired.plan(spec) == paired.plan(other)
    assert paired.compare(other, reversed(rows))["plan_id"] == rows[0]["plan_id"]


def test_legacy_and_new_records_never_mix():
    rows = trials()
    del rows[0]["plan_id"]
    for mode in (True, False):
        with pytest.raises(ValueError):
            paired.compare(SPEC, rows, legacy=mode)
    with pytest.raises(ValueError, match="missing plan_id"):
        paired.remaining(SPEC, rows)
    for row in rows:
        row.pop("plan_id", None)
    assert paired.compare(SPEC, rows, legacy=True)["plan_id"] is None
    with pytest.raises(ValueError, match="missing trials"):
        paired.compare(SPEC, rows[:-1], legacy=True)


def test_legacy_cli_does_not_resume(tmp_path, capsys):
    spec = tmp_path / "study.json"
    spec.write_text(json.dumps(SPEC))
    file = tmp_path / "old.jsonl"
    rows = trials()
    for row in rows:
        del row["plan_id"]
    file.write_text("\n".join(map(json.dumps, rows)))
    args = [str(spec), str(file), "--legacy"]
    paired.main(args)
    assert json.loads(capsys.readouterr().out)["plan_id"] is None
    with pytest.raises(SystemExit):
        paired.main(args + ["--remaining"])
    assert not capsys.readouterr().out


def test_sign_test_agrees_with_direct_binomial_tail():
    from math import comb

    assert paired._sign(0, 0) is None
    for n in range(1, 51):
        for wins in range(n + 1):
            losses = n - wins
            tail = sum(comb(n, k) for k in range(min(wins, losses) + 1))
            expected = min(1, 2 * tail / 2**n)
            assert paired._sign(wins, losses) == expected
            assert paired._sign(losses, wins) == expected


def test_sign_test_at_study_limit():
    from math import comb

    assert paired._sign(5000, 5000) == 1
    assert paired._sign(4999, 5001) == (2**10000 - comb(10000, 5000)) / 2**10000
    assert paired._sign(9999, 1) == paired._sign(1, 9999)
    assert paired._sign(99, 1) == 202 / 2**100


@pytest.mark.parametrize(
    ("marker", "origin"),
    [
        ({"simulated": True}, "simulated"),
        ({"model": " Fixture "}, "simulated"),
        ({"study": "SIMULATED"}, "simulated"),
        ({"study": "synthetic", "simulated": False}, "simulated"),
        ({"simulated": False}, "unverified"),
        ({}, "unverified"),
    ],
)
@pytest.mark.parametrize("legacy", [False, True])
def test_json_origin(tmp_path, capsys, marker, origin, legacy):
    spec = SPEC | marker | {"notes": "private-marker"}
    rows = trials(spec)
    if legacy:
        for row in rows:
            del row["plan_id"]
    study = tmp_path / "study.json"
    data = tmp_path / "results.jsonl"
    study.write_text(json.dumps(spec))
    data.write_text("\n".join(map(json.dumps, rows)))
    paired.main([str(study), str(data)] + (["--legacy"] if legacy else []))
    output = capsys.readouterr().out
    report = json.loads(output)
    assert report["origin"] == origin
    assert report["plan_id"] == rows[0].get("plan_id")
    assert "private-marker" not in output


@pytest.mark.parametrize(
    ("count", "options"),
    [(None, []), (1, ["--remaining"]), (4, ["--remaining"]), (4, []), (4, ["--html"])],
)
def test_exclusive_export_matches_stdout(tmp_path, capsys, count, options):
    spec = tmp_path / "study.json"
    spec.write_text(json.dumps(SPEC))
    args = [str(spec)]
    if count is not None:
        data = tmp_path / "observed.jsonl"
        data.write_text("\n".join(map(json.dumps, trials()[:count])))
        args.append(str(data))
    args += options
    paired.main(args)
    expected = capsys.readouterr().out
    out = tmp_path / "result"
    paired.main([*args, "--out", str(out)])
    assert not capsys.readouterr().out
    assert out.read_text() == expected
    assert not out.stat().st_mode & 0o077


def test_export_preserves_inputs_and_aliases(tmp_path, capsys):
    spec = tmp_path / "study.json"
    spec.write_text(json.dumps(SPEC))
    data = tmp_path / "observed.jsonl"
    data.write_text(json.dumps(trials()[0]))
    alias = tmp_path / "alias"
    alias.symlink_to(data)
    existing = tmp_path / "old"
    existing.write_text("keep")
    before = {p: p.read_bytes() for p in tmp_path.iterdir()}
    for dest in before:
        with pytest.raises(SystemExit):
            paired.main([str(spec), str(data), "--remaining", "--out", str(dest)])
        captured = capsys.readouterr()
        assert not captured.out and "exists" in captured.err
        assert {p: p.read_bytes() for p in tmp_path.iterdir()} == before
        assert alias.is_symlink()


def test_invalid_checkpoint_creates_no_export(tmp_path, capsys):
    spec = tmp_path / "study.json"
    spec.write_text(json.dumps(SPEC))
    data = tmp_path / "observed.jsonl"
    data.write_text((json.dumps(trials()[0]) + "\n") * 2)
    with pytest.raises(SystemExit):
        paired.main(
            [str(spec), str(data), "--remaining", "--out", str(tmp_path / "new")]
        )
    assert "duplicate" in capsys.readouterr().err
    assert set(tmp_path.iterdir()) == {spec, data}


def test_interrupted_export_removes_partial_file(tmp_path):
    def interrupted():
        yield "partial"
        raise OSError("simulated failure")

    with pytest.raises(OSError, match="simulated failure"):
        paired._emit(interrupted(), tmp_path / "result")
    assert not list(tmp_path.iterdir())


def test_another_writer_can_claim_the_name_mid_export(tmp_path):
    dest = tmp_path / "result"

    def concurrent():
        yield "partial"
        assert not dest.exists()
        dest.write_text("winner")
        yield "last"

    with pytest.raises(FileExistsError):
        paired._emit(concurrent(), dest)
    assert list(tmp_path.iterdir()) == [dest]
    assert dest.read_text() == "winner"
