"""The factory command. Every check exits with 1 when it does not pass."""

import argparse
import json
import secrets as random
import sys
import textwrap
from datetime import UTC, datetime
from importlib import metadata
from pathlib import Path

from software_factory import (
    changes,
    git,
    init,
    queue,
    report,
    runlog,
    schedule,
    secrets,
    settings,
    task,
)


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        problems = args.run(args)
    except settings.SettingsError as error:
        problems = error.problems
    except task.NotReady as error:
        problems = error.reasons
    except git.GitError as error:
        problems = [f"git failed, so nothing was checked or saved: {error}"]
    except (queue.Stop, runlog.LogError) as error:
        problems = [str(error)]
    for problem in problems:
        print(f"error: {problem}", file=sys.stderr)
    return 1 if problems else 0


class _Version(argparse.Action):
    """Looks the version up only when asked, so other commands can't fail on it."""

    def __call__(self, parser, *_):
        print(f"factory {metadata.version('software-factory')}")
        parser.exit()


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="factory")
    parser.add_argument(
        "--version",
        action=_Version,
        nargs=0,
        default=argparse.SUPPRESS,
        help="show the installed version and exit",
    )
    commands = parser.add_subparsers(dest="command", required=True)

    def add(name, run, help):
        command = commands.add_parser(name, help=help)
        command.set_defaults(run=run)
        return command

    def add_root(command):
        command.add_argument("root", nargs="?", type=Path, default=Path("."))

    def add_base(command):
        command.add_argument("--base", default="origin/main", help="compare with this")

    start = add("init", _init, "write a starter factory.toml for a project")
    add_root(start)
    start.add_argument("--test", required=True, help="command that runs the tests")
    start.add_argument("--name", help="project name (default: the folder's name)")

    add_root(add("check", _check, "validate a project's factory.toml"))

    protects = add("protects", _protects, "say if a path is off limits")
    protects.add_argument("path")
    add_root(protects)

    scan = add("secrets", _secrets, "find passwords and keys in new commits")
    add_root(scan)
    add_base(scan)

    changed = add("changes", _changes, "fail if a branch changes protected files")
    add_root(changed)
    add_base(changed)

    add("task", _task, "read an issue as JSON on stdin and say if it may start")

    pick = add("next", _next, "claim the next task, given issues as JSON on stdin")
    add_root(pick)
    pick.add_argument(
        "--run", dest="name", help="this run's name, if it already has one"
    )
    pick.add_argument("--now", action="store_true", help="ignore the schedule")

    record = add("record", _record, "add a step or a result to the run log")
    record.add_argument("name", metavar="run")
    record.add_argument("task", type=int)
    record.add_argument("event", choices=runlog.STEPS + runlog.RESULTS)
    add_root(record)

    add_root(add("report", _report, "show the run log as a table"))
    return parser


def _init(args) -> list[str]:
    created = init.create(args.root, args.test, args.name)
    print(f"{created.name}: wrote {args.root / settings.FILENAME}")
    return []


def _check(args) -> list[str]:
    found = settings.load(args.root)
    print(f"{found.name}: settings are valid")
    print("\n".join(_describe(found)))
    return []


def _describe(found: settings.Settings) -> list[str]:
    is_default = found.priority == settings.Settings.priority
    note = "the default; " if is_default else ""
    paths = [f"  {path}" for path in found.protected_paths]
    return [
        f"Priority: {found.priority} ({note}lower numbers go first)",
        f"Setup command: {_text_or_not_set(found.setup)}",
        f"Test command: {_text_or_not_set(found.test)}",
        "Protected paths:" if paths else "Protected paths: not set",
        *paths,
        f"Style: {_text_or_not_set(found.style)}",
    ]


def _text_or_not_set(text: str | None) -> str:
    """Indent every line after the first, so it can't look like a new setting."""
    return textwrap.indent(text or "", "  ").strip() or "not set"


def _protects(args) -> list[str]:
    protected = settings.load(args.root).protects(args.path)
    print(f"{args.path}: {'protected' if protected else 'not protected'}")
    return []


def _secrets(args) -> list[str]:
    findings = secrets.scan(args.root, args.base)
    if not findings:
        print("no passwords or keys found")
    return [f"{f.kind} at {f.path}:{f.line} in commit {f.commit}" for f in findings]


def _changes(args) -> list[str]:
    paths = changes.protected_changes(args.root, args.base)
    if not paths:
        print("no protected files changed")
    return [f"protected file changed: {path}" for path in paths]


def _task(args) -> list[str]:
    ready = task.from_issue(json.load(sys.stdin))
    print(f"# {ready.number}: {ready.title}\n\n## Goal\n\n{ready.goal}\n")
    print(f"## Done means\n\n{ready.done}\n")
    print(f"## Do not touch\n\n{ready.avoid or 'Nothing listed.'}")
    return []


def _next(args) -> list[str]:
    now = datetime.now(UTC)
    hours = None if args.now else schedule.load(args.root)
    issues = json.load(sys.stdin)
    run = args.name or f"{now:%Y%m%d-%H%M}-{random.token_hex(2)}"
    picked = None

    def claim(entries):
        nonlocal picked
        picked = queue.pick(issues, entries, run, now, hours)
        return runlog.Entry(now, run, runlog.START, picked.task)

    try:
        runlog.append(args.root, claim)
    except queue.Stop as reason:
        _let_others_start(args.root, run, now)
        print(f"Stop: {reason}")
        return []
    print(f"Run: {run}\nTask: {picked.task}")
    print(f"Last step an earlier run began: {picked.last_step or 'none'}")
    return []


def _let_others_start(root: Path, run: str, now: datetime) -> None:
    """End this run in the log, if it is the one working."""
    entries = runlog.read(root)
    if entries and entries[-1].run == run and entries[-1].event != runlog.STOP:
        runlog.append(root, lambda _: runlog.Entry(now, run, runlog.STOP))


def _record(args) -> list[str]:
    def entry(entries):
        queue.check_owner(entries, args.name, args.task)
        return runlog.Entry(datetime.now(UTC), args.name, args.event, args.task)

    runlog.append(args.root, entry)
    print(f"task {args.task}: {args.event}")
    return []


def _report(args) -> list[str]:
    print(report.table(runlog.read(args.root)))
    return []
