"""Compare a frozen two-arm task set. No model calls."""

import argparse
import hashlib
import json
import math
from collections import Counter, defaultdict
from pathlib import Path
from random import Random
from statistics import mean, median
from tempfile import NamedTemporaryFile

from software_factory import paired_html

ARMS = ("baseline", "factory")
OUTCOMES = {"pass", "fail", "timeout", "error"}


def _text(row, name):
    value = row.get(name)
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"missing or invalid {name}")
    return value


def _number(row, name, minimum=0):
    number = row.get(name)
    if type(number) is not int or number < minimum:
        raise ValueError(f"{name} must be an integer >= {minimum}")
    return number


def plan(spec):
    """Return the exact trial order, including the arm to start each pair."""
    if not isinstance(spec, dict):
        raise ValueError("expected a study object")
    study = _text(spec, "study")
    model = _text(spec, "model")
    seconds = _number(spec, "seconds_limit", 1)
    budget = {}
    if "tokens_limit" in spec:
        budget["tokens_limit"] = _number(spec, "tokens_limit", 1)
    repeats = _number(spec, "repeats", 1)
    rng = Random(_number(spec, "seed"))
    tasks = spec.get("tasks")
    if not isinstance(tasks, dict) or not tasks:
        raise ValueError("supply task IDs mapped to frozen input revisions")
    if len(tasks) * repeats > 10000:
        raise ValueError("at most 10000 pairs per study")
    pairs = []
    for task in sorted(tasks):
        if not task.strip():
            raise ValueError("empty task ID")
        revision = _text(tasks, task)
        for trial in range(1, repeats + 1):
            pairs.append(
                dict(
                    study=study,
                    task=task,
                    revision=revision,
                    trial=trial,
                    model=model,
                    seconds_limit=seconds,
                    **budget,
                )
            )
    rng.shuffle(pairs)
    # Bind each observation to the full specification and realized assignment.
    # Never copy free-form study metadata into the trial file.
    order = [(pair["task"], pair["trial"]) for pair in pairs]
    encoded = json.dumps(
        [spec, order, ARMS], sort_keys=True, separators=(",", ":"), allow_nan=False
    ).encode("utf-8")
    plan_id = "v1-" + hashlib.sha256(encoded).hexdigest()
    return [
        pair | {"arm": arm, "plan_id": plan_id}
        for i, pair in enumerate(pairs)
        for arm in (ARMS if i % 2 == 0 else ARMS[::-1])
    ]


def _key(row):
    return _text(row, "task"), _number(row, "trial", 1), _text(row, "arm")


def _collect(spec, rows, *, partial=False, legacy=False):
    expected = {_key(row): row for row in plan(spec)}
    if legacy:
        for trial in expected.values():
            del trial["plan_id"]
    results = {}
    for row in rows:
        if not isinstance(row, dict):
            raise ValueError("expected a trial object")
        if legacy and "plan_id" in row:
            raise ValueError("legacy scoring requires only untagged rows")
        if not legacy and "plan_id" not in row:
            raise ValueError("missing plan_id. Legacy rows cannot be resumed")
        key = _key(row)
        if key in results:
            raise ValueError(f"duplicate trial {key}")
        if key not in expected or any(
            row.get(k) != v or type(row[k]) is not type(v)
            for k, v in expected[key].items()
        ):
            raise ValueError(f"trial differs from plan {key}")
        if "tokens_limit" in row and "tokens_limit" not in spec:
            raise ValueError(f"unplanned token limit {key}")
        if _text(row, "outcome") not in OUTCOMES:
            raise ValueError(f"invalid outcome {key}")
        elapsed = _number(row, "elapsed_ms")
        if elapsed > row["seconds_limit"] * 1000 and row["outcome"] == "pass":
            raise ValueError(f"late pass {key}")
        if row.get("tokens") is not None:
            _number(row, "tokens")
        if row["outcome"] == "pass" and "tokens_limit" in spec:
            if row.get("tokens") is None or row["tokens"] > spec["tokens_limit"]:
                raise ValueError(f"cannot verify pass within token budget {key}")
        results[key] = row
    if not partial and (missing := expected.keys() - results.keys()):
        raise ValueError(f"{len(missing)} missing trials, including {min(missing)}")
    return results


def remaining(spec, rows):
    """Validate the entire checkpoint before returning any unobserved attempts."""
    results = _collect(spec, rows, partial=True)
    return [trial for trial in plan(spec) if _key(trial) not in results]


def _stats(rows):
    times = sorted(row["elapsed_ms"] for row in rows)
    counts = Counter(row["outcome"] for row in rows)
    tokens = [row["tokens"] for row in rows if row.get("tokens") is not None]
    complete = len(tokens) == len(rows)
    return {
        "attempts": len(rows),
        "outcomes": dict(sorted(counts.items())),
        "acceptance": counts["pass"] / len(rows),
        "median_ms": median(times),
        "p95_ms": times[math.ceil(0.95 * len(times)) - 1],
        "usage_observed": len(tokens),
        "tokens_per_pass": (
            sum(tokens) / counts["pass"] if complete and counts["pass"] else None
        ),
    }


def _sign(wins, losses):
    """Two-sided exact sign test, excluding tied tasks."""
    n = wins + losses
    if not n:
        return None
    # Reuse adjacent exact binomial coefficients. Computing each combination
    # from scratch dominates runtime near the 10,000-task study limit.
    term = tail = 1
    for i in range(1, min(wins, losses) + 1):
        term = term * (n - i + 1) // i
        tail += term
    return min(1.0, 2 * tail / (2**n))


def _origin(spec):
    """A plan can identify a simulation but cannot prove a live evaluation."""
    if (
        spec.get("simulated") is True
        or spec["model"].strip().lower() == "fixture"
        or spec["study"].strip().lower() in {"simulated", "synthetic"}
    ):
        return "simulated"
    return "unverified"


def compare(spec, rows, *, legacy=False):
    """Every task has equal weight, even when there are repeated attempts."""
    results = _collect(spec, rows, legacy=legacy)
    deltas = defaultdict(int)
    arms = {arm: [] for arm in ARMS}
    for (task, _, arm), row in results.items():
        arms[arm].append(row)
        deltas[task] += (1 if arm == "factory" else -1) * (row["outcome"] == "pass")
    gains = {k: v / spec["repeats"] for k, v in sorted(deltas.items())}
    wins = sum(v > 0 for v in gains.values())
    losses = sum(v < 0 for v in gains.values())
    return {
        "study": spec["study"],
        "origin": _origin(spec),
        "plan_id": next(iter(results.values())).get("plan_id"),
        "distinct_tasks": len(gains),
        "factory_wins": wins,
        "baseline_wins": losses,
        "ties": len(gains) - wins - losses,
        "paired_acceptance_gain": mean(gains.values()),
        "two_sided_task_sign_p": _sign(wins, losses),
        "arms": {arm: _stats(group) for arm, group in arms.items()},
    }


def _unique(pairs):
    result = {}
    for k, v in pairs:
        if k in result:
            raise ValueError(f"duplicate key {k}")
        result[k] = v
    return result


def _emit(lines, destination):
    if destination is None:
        for line in lines:
            print(line)
        return

    # Finish and close a private sibling first. Linking publishes it in one
    # step and fails if another process claimed the name, even with a symlink.
    stream = NamedTemporaryFile(
        mode="w", encoding="utf-8", dir=destination.parent, delete=False
    )
    temporary = Path(stream.name)
    try:
        with stream:
            for line in lines:
                print(line, file=stream)
        destination.hardlink_to(temporary)
    finally:
        temporary.unlink(missing_ok=True)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("spec", type=Path)
    parser.add_argument("results", nargs="?", type=Path)
    parser.add_argument(
        "--remaining",
        action="store_true",
        help="print unobserved trials from a partial results file",
    )
    parser.add_argument(
        "--legacy", action="store_true", help="score an entire older untagged file"
    )
    parser.add_argument("--html", action="store_true", help="render an offline report")
    parser.add_argument(
        "--out", type=Path, help="write to a new file without overwriting"
    )
    args = parser.parse_args(argv)
    if args.html and (args.remaining or args.results is None):
        parser.error("--html requires a complete results file")
    if args.legacy and (args.remaining or args.results is None):
        parser.error("--legacy only supports scoring complete results")
    if args.remaining and args.results is None:
        parser.error("--remaining needs a results file")
    try:
        spec = json.loads(
            args.spec.read_text(encoding="utf-8"), object_pairs_hook=_unique
        )
        if args.results is None:
            _emit(map(json.dumps, plan(spec)), args.out)
            return
        with args.results.open(encoding="utf-8") as stream:
            rows = [
                json.loads(line, object_pairs_hook=_unique)
                for line in stream
                if line.strip()
            ]
        if args.remaining:
            _emit(map(json.dumps, remaining(spec, rows)), args.out)
        else:
            report = compare(spec, rows, legacy=args.legacy)
            if args.html:
                result = paired_html.page(report, report["origin"] == "simulated")
            else:
                result = json.dumps(report, indent=2)
            _emit([result], args.out)
    except (OSError, ValueError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
