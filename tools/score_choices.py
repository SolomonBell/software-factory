"""Print synthetic planner prompts or score a saved JSON list of choices."""

import argparse
import json
from pathlib import Path

from software_factory.specialists import SpecialistError, check, check_names, load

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


EXTENDED = CASES | {
    "keys": (
        "Make an existing menu work by keyboard and restore focus on close.",
        "accessibility-fixer",
    ),
    "resize": (
        "Fix a table that forces horizontal scrolling on phones.",
        "phone-layout-fixer",
    ),
    "screen": (
        "Create a new order history screen with empty and error states.",
        "page-builder",
    ),
    "route": (
        "Find the shortest legal route through a weighted transit map.",
        "algorithm-solver",
    ),
    "orders": ("Expose a paginated endpoint for retrieving orders.", "api-builder"),
    "sync": (
        "Integrate a third-party shipping API into order checkout.",
        "service-connector",
    ),
    "frames": (
        "Implement message framing for a TCP chat connection.",
        "network-builder",
    ),
    "cookie": ("Allow users to sign out of all existing sessions.", "login-builder"),
    "config": ("Move a service credential out of application source.", "secret-keeper"),
    "validation": (
        "Apply the project's existing safe escaping helper to displayed comments.",
        "security-hole-fixer",
    ),
    "flaky": ("Identify the unknown cause of sporadic incorrect totals.", "bug-hunter"),
    "buffer": (
        "Correct the lifetime of a C buffer that is freed too early.",
        "c-memory-fixer",
    ),
    "tidy": (
        "Simplify repeated validation code without changing its behavior.",
        "code-simplifier",
    ),
    "latency": (
        "Reduce the measured runtime of a correct reporting query.",
        "speed-fixer",
    ),
    "join": (
        "Fix duplicated totals caused by joining order lines to payments.",
        "sql-writer",
    ),
    "schema": (
        "Migrate existing records to a normalized address table.",
        "database-designer",
    ),
    "ingest": (
        "Collect public monthly rainfall tables from a licensed feed.",
        "data-collector",
    ),
    "clean": ("Reconcile duplicate customers in an exported table.", "data-cleaner"),
    "columns": (
        "Derive weekday features from purchase dates for model training.",
        "feature-maker",
    ),
    "trees": (
        "Train a first classifier on a spreadsheet of labeled transactions.",
        "table-model-builder",
    ),
    "search": (
        "Tune the depth of an existing decision tree on fixed folds.",
        "model-tuner",
    ),
    "leak": (
        "Audit a trained classifier for leakage between patients.",
        "model-checker",
    ),
    "pixels": ("Classify defects in product photographs.", "image-model-builder"),
    "topics": (
        "Sort short customer messages by topic with a classifier.",
        "text-model-builder",
    ),
    "waveform": (
        "Implement a neural network training loop for raw sensor signals.",
        "neural-network-builder",
    ),
    "queue": ("Simulate arrivals and wait times at a cafe.", "simulation-builder"),
    "results": (
        "Write up an existing experiment with its observed limitations.",
        "report-writer",
    ),
    "upgrade": (
        "Update a pinned dependency and verify downstream compatibility.",
        "package-updater",
    ),
    "coverage": (
        "Add tests for previously untested behavior of the working importer.",
        "test-writer",
    ),
    "mobile": (
        "Repair screen reader announcements and phone overflow in an existing form.",
        "accessibility-fixer phone-layout-fixer",
    ),
    "storage": (
        "Design a new audit table and expose its rows through a new endpoint.",
        "database-designer api-builder",
    ),
}


def _cases(version):
    if version == "v1":
        return CASES
    if version != "v2":
        raise ValueError("unknown practice set")
    catalog = load()
    for _, names in EXTENDED.values():
        check(catalog, names.split())
    return EXTENDED


def _unique(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("duplicate JSON field")
    return result


def prompts(version="v1"):
    return [{"id": key, "task": spec[0]} for key, spec in _cases(version).items()]


def score(rows, version="v1"):
    cases = _cases(version)
    if not isinstance(rows, list):
        raise ValueError("expected a JSON list")
    seen = {}
    for row in rows:
        if not isinstance(row, dict) or row.keys() != {"id", "roles"}:
            raise ValueError("each choice needs id and roles")
        key, roles = row["id"], row["roles"]
        if not isinstance(key, str) or key not in cases or key in seen:
            raise ValueError("unknown or duplicate case")
        if not isinstance(roles, list) or not all(isinstance(r, str) for r in roles):
            raise ValueError("expected a list of specialist names")
        check_names(roles)
        seen[key] = set(roles)
    differences = {}
    missing = unexpected = 0
    for key, (_, names) in cases.items():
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
        "dataset": f"synthetic specialist practice {version}",
        "cases": len(cases),
        "answered": len(seen),
        "exact": len(cases) - len(differences),
        "missing_roles": missing,
        "unexpected_roles": unexpected,
        "differences": differences,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("choices", type=Path, nargs="?")
    parser.add_argument("--version", choices=["v1", "v2"], default="v1")
    args = parser.parse_args(argv)
    try:
        if args.choices is None:
            result = prompts(args.version)
        else:
            rows = json.loads(
                args.choices.read_text("utf-8"), object_pairs_hook=_unique
            )
            result = score(rows, args.version)
    except (OSError, ValueError, SpecialistError) as error:
        parser.error(str(error))
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
