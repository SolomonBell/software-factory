import json
import runpy
import subprocess
import sys
from pathlib import Path

import pytest

TOOL = Path(__file__).parents[1] / "tools" / "check_demo.py"


def test_offline_demo_from_an_empty_directory(tmp_path, monkeypatch):
    monkeypatch.setenv("GIT_DIR", str(tmp_path / "wrong"))
    monkeypatch.setenv("TMPDIR", str(tmp_path))
    result = subprocess.run(
        [sys.executable, "-I", str(TOOL)], cwd=tmp_path, capture_output=True, text=True
    )
    assert result.returncode == 0, result.stderr
    assert "Passed offline" in result.stdout
    assert "empty list" not in result.stdout and not result.stderr
    assert not list(tmp_path.iterdir())


@pytest.mark.parametrize("stage", ["replay", "codex", "paired"])
def test_bad_output_is_private_and_cleaned_up(stage, monkeypatch, capsys):
    demo = runpy.run_path(str(TOOL))
    original = demo["_module"]
    calls = []

    def fake(root, name, *args, data=""):
        calls.append(root)
        assert "--execute" not in args
        if name == stage:
            if name == "codex":
                raise subprocess.CalledProcessError(1, "private-marker")
            return '{"private-marker": "invalid"}'
        return original(root, name, *args, data=data)

    monkeypatch.setitem(demo["main"].__globals__, "_module", fake)
    assert demo["main"]() == 1
    out, err = capsys.readouterr()
    assert not out and "failed" in err and "private-marker" not in err
    assert calls and all(not root.exists() for root in calls)


@pytest.mark.parametrize(
    "fault",
    ["missing", "mixed", "duplicate", "wrong-arm", "wrong-report", "unverified"],
)
def test_comparison_rejects_inconsistent_evidence(fault, monkeypatch, capsys):
    demo = runpy.run_path(str(TOOL))
    original = demo["_module"]
    roots = []

    def corrupt(root, name, *args, data=""):
        roots.append(root)
        if name != "paired":
            return original(root, name, *args, data=data)
        if len(args) == 1:
            rows = list(map(json.loads, original(root, name, *args).splitlines()))
            if fault == "missing":
                for row in rows:
                    del row["plan_id"]
            if fault == "mixed":
                rows[-1]["plan_id"] = "private-marker"
            if fault == "duplicate":
                rows[1] = rows[0]
            if fault == "wrong-arm":
                rows[1]["arm"] = "private-marker"
            return "\n".join(map(json.dumps, rows))

        # A broken scorer may still return plausible aggregate counts.
        first = json.loads((root / "results.jsonl").read_text().splitlines()[0])
        return json.dumps(
            dict(
                distinct_tasks=2,
                factory_wins=1,
                ties=1,
                baseline_wins=0,
                paired_acceptance_gain=0.5,
                plan_id="private-marker"
                if fault == "wrong-report"
                else first.get("plan_id"),
                origin="unverified" if fault == "unverified" else "simulated",
            )
        )

    monkeypatch.setitem(demo["main"].__globals__, "_module", corrupt)
    assert demo["main"]() == 1
    out, err = capsys.readouterr()
    assert not out and err.strip() == "Offline demo failed during comparison."
    assert roots and all(not root.exists() for root in roots)
