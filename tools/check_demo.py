"""Verify the installed factory demo offline, emitting only fixed status messages."""

import json
import os
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory


def _run(root, *command, data=""):
    # Never inherit a caller's Git index, repository, helpers or hooks.
    env = {
        "PATH": os.environ.get("PATH", os.defpath),
        "HOME": str(root),
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_CONFIG_GLOBAL": os.devnull,
        "GIT_TERMINAL_PROMPT": "0",
    }
    return subprocess.run(
        command,
        cwd=root,
        env=env,
        input=data,
        text=True,
        encoding="utf-8",
        capture_output=True,
        timeout=30,
        check=True,
    ).stdout


def _module(root, name, *args, data=""):
    return _run(
        root, sys.executable, "-I", "-m", f"software_factory.{name}", *args, data=data
    )


def replay(root):
    page = _module(root, "replay")
    expected = (
        "Simulated tasks",
        "Needs attention (1)",
        "In progress (1)",
        "Pull request recorded (1)",
        "Run 2 · check",
    )
    return all(marker in page for marker in expected) and "<script" not in page.lower()


def preview(root):
    _run(root, "git", "init", "--quiet", "--template=", "--initial-branch=main")
    _run(
        root,
        "git",
        "-c",
        "user.name=Demo",
        "-c",
        "user.email=demo@example.invalid",
        "commit",
        "--quiet",
        "--allow-empty",
        "-m",
        "Offline fixture",
    )
    (root / "factory.toml").write_text(
        '[project]\nname = "demo"\n[commands]\ntest = "true"\n', encoding="utf-8"
    )
    task = "Plan a test for an empty list."
    result = json.loads(_module(root, "codex", "planner", data=task))
    return (
        isinstance(result, dict)
        and result.get("executed") is False
        and result.get("role") == "planner"
        and result.get("sandbox") == "read-only"
        and isinstance(result.get("prompt"), str)
        and task in result["prompt"]
        and "test-writer" in result["prompt"]
    )


def comparison(root):
    study = dict(
        study="synthetic",
        model="fixture",
        seed=7,
        repeats=1,
        seconds_limit=5,
        tokens_limit=20,
        tasks={"a": "one", "b": "two"},
    )
    (root / "study.json").write_text(json.dumps(study), encoding="utf-8")
    plan = _module(root, "paired", "study.json")
    rows = [json.loads(line) for line in plan.splitlines()]
    if len(rows) != 4 or any(not isinstance(row, dict) for row in rows):
        return False
    plan_id = rows[0].get("plan_id")
    if not isinstance(plan_id, str) or not plan_id.strip():
        return False
    expected = [
        (task, arm) for task in study["tasks"] for arm in ("baseline", "factory")
    ]
    for row in rows:
        pair = row.get("task"), row.get("arm")
        if row.get("plan_id") != plan_id or pair not in expected:
            return False
        expected.remove(pair)
        missed = row.get("arm") == "baseline" and row.get("task") == "a"
        row.update(outcome="fail" if missed else "pass", elapsed_ms=25, tokens=10)
    (root / "results.jsonl").write_text(
        "\n".join(map(json.dumps, rows)), encoding="utf-8"
    )
    report = json.loads(_module(root, "paired", "study.json", "results.jsonl"))
    return (
        isinstance(report, dict)
        and report.get("origin") == "simulated"
        and report.get("plan_id") == plan_id
        and report.get("distinct_tasks") == 2
        and report.get("factory_wins") == 1
        and report.get("ties") == 1
        and report.get("baseline_wins") == 0
        and report.get("paired_acceptance_gain") == 0.5
    )


def main():
    stage = "temporary workspace"
    try:
        with TemporaryDirectory() as directory:
            for check in (replay, preview, comparison):
                stage = check.__name__
                if not check(Path(directory)):
                    raise ValueError("unexpected demo output")
            stage = "cleanup"
    except (OSError, ValueError, subprocess.SubprocessError):
        print(f"Offline demo failed during {stage}.", file=sys.stderr)
        return 1
    print("Passed offline · synthetic replay, Codex preview and simulated comparison")
    return 0


if __name__ == "__main__":
    sys.exit(main())
