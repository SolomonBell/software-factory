"""The factory command."""

import argparse
import sys
from pathlib import Path

from software_factory import settings


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="factory")
    commands = parser.add_subparsers(dest="command", required=True)

    check = commands.add_parser("check", help="validate a project's factory.toml")
    check.add_argument("root", nargs="?", type=Path, default=Path("."))

    protects = commands.add_parser("protects", help="say if a path is off limits")
    protects.add_argument("path")
    protects.add_argument("root", nargs="?", type=Path, default=Path("."))

    args = parser.parse_args(argv)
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
