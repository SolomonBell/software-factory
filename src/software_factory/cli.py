"""The factory command."""

import argparse
import sys
from pathlib import Path

from software_factory import secrets, settings


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="factory")
    commands = parser.add_subparsers(dest="command", required=True)

    check = commands.add_parser("check", help="validate a project's factory.toml")
    check.add_argument("root", nargs="?", type=Path, default=Path("."))

    protects = commands.add_parser("protects", help="say if a path is off limits")
    protects.add_argument("path")
    protects.add_argument("root", nargs="?", type=Path, default=Path("."))

    scan = commands.add_parser("secrets", help="find passwords and keys in new commits")
    scan.add_argument("root", nargs="?", type=Path, default=Path("."))
    scan.add_argument("--base", default="origin/main", help="what is already public")

    args = parser.parse_args(argv)
    if args.command == "secrets":
        return _secrets(args.root, args.base)
    try:
        project = settings.load(args.root)
    except settings.SettingsError as error:
        for problem in error.problems:
            print(f"error: {problem}", file=sys.stderr)
        return 1

    if args.command == "check":
        print(f"{project.name}: settings are valid")
    else:
        verdict = "protected" if project.protects(args.path) else "not protected"
        print(f"{args.path}: {verdict}")
    return 0


def _secrets(root: Path, base: str) -> int:
    try:
        findings = secrets.scan(root, base)
    except secrets.GitError as error:
        print(f"error: nothing was checked: {error}", file=sys.stderr)
        return 1
    for found in findings:
        where = f"{found.path}:{found.line} in commit {found.commit}"
        print(f"error: {found.kind} at {where}", file=sys.stderr)
    if findings:
        return 1
    print("no passwords or keys found")
    return 0
