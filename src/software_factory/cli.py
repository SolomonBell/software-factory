"""The factory command. Every check exits with 1 when it does not pass."""

import argparse
import json
import sys
from pathlib import Path

from software_factory import changes, git, init, secrets, settings, task


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        problems = args.run(args)
    except settings.SettingsError as error:
        problems = error.problems
    except task.NotReady as error:
        problems = error.reasons
    except git.GitError as error:
        problems = [f"nothing was checked: {error}"]
    for problem in problems:
        print(f"error: {problem}", file=sys.stderr)
    return 1 if problems else 0


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="factory")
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
    return parser


def _init(args) -> list[str]:
    created = init.create(args.root, args.test, args.name)
    print(f"{created.name}: wrote {args.root / settings.FILENAME}")
    return []


def _check(args) -> list[str]:
    print(f"{settings.load(args.root).name}: settings are valid")
    return []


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
