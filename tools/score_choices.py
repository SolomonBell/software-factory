"""Print synthetic planner prompts or score a saved JSON list of choices."""

import argparse
import json
from pathlib import Path

from software_factory.specialists import SpecialistError, check_names

# A public practice set, deliberately separate from hidden benchmark tasks.
CASES = {
    "receipt": (
        "Recover a queue after a write succeeds but its receipt is lost.",
        "reliability-engineer",
    ),
    "compare": (
        "Compare two coding agents on the same tasks with a blinded grader.",
        "agent-evaluator",
    ),
    "artifact": (
        "Check that CI builds an installable wheel in an empty environment.",
        "devops-engineer",
    ),
    "metrics": (
        "Separate job successes from retry counts in exported metrics.",
        "observability-engineer",
    ),
    "forecast": (
        "Backtest monthly forecasts with delayed revisions.",
        "time-series-specialist",
    ),
    "handoff": (
        "Recover stalled jobs and instrument their retry latency.",
        "reliability-engineer observability-engineer",
    ),
    "plot": ("Plot historical sales by month without forecasting.", "chart-maker"),
    "race": (
        "Repair two threads updating one in-memory counter.",
        "parallel-code-builder",
    ),
    "docs": (
        "Write a beginner README for an existing forecasting tool.",
        "readme-writer",
    ),
    "typo": ("Correct one spelling error in the footer.", ""),
    "calendar": ("Export one event as a calendar file.", ""),
}


def prompts():
    return [{"id": key, "task": spec[0]} for key, spec in CASES.items()]


def score(rows):
    if not isinstance(rows, list):
        raise ValueError("expected a JSON list")
    seen = {}
    for row in rows:
        if not isinstance(row, dict) or row.keys() != {"id", "roles"}:
            raise ValueError("each choice needs id and roles")
        key, roles = row["id"], row["roles"]
        if not isinstance(key, str) or key not in CASES or key in seen:
            raise ValueError("unknown or duplicate case")
        if not isinstance(roles, list) or not all(isinstance(r, str) for r in roles):
            raise ValueError("expected a list of specialist names")
        check_names(roles)
        seen[key] = set(roles)
    differences = {}
    missing = unexpected = 0
    for key, (_, names) in CASES.items():
        expected, actual = set(names.split()), seen.get(key, set())
        if key not in seen or actual != expected:
            differences[key] = {
                "unanswered": key not in seen,
                "missing": sorted(expected - actual),
                "unexpected": sorted(actual - expected),
            }
            missing += len(expected - actual)
            unexpected += len(actual - expected)
    return {
        "dataset": "synthetic specialist practice v1",
        "cases": len(CASES),
        "answered": len(seen),
        "exact": len(CASES) - len(differences),
        "missing_roles": missing,
        "unexpected_roles": unexpected,
        "differences": differences,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("choices", type=Path, nargs="?")
    path = parser.parse_args().choices
    try:
        result = (
            prompts() if path is None else score(json.loads(path.read_text("utf-8")))
        )
    except (OSError, ValueError, SpecialistError) as error:
        parser.error(str(error))
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
