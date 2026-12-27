"""The two checks that GitHub runs on every pull request, apart from the rest.

Agents may change cli.py and commands.py for a task. If GitHub started the checks
through them, such a change could switch them off for every later pull request. This
file and all that it uses are protected.
"""

import argparse
import sys
from pathlib import Path

from software_factory import changes, git, secrets, settings


def found_secrets(root: Path, base: str) -> list[str]:
    return [
        f"{one.kind} at {one.path}:{one.line} in commit {one.commit}"
        for one in secrets.scan(root, base)
    ]


def changed_rules(root: Path, base: str) -> list[str]:
    paths = changes.protected_changes(root, base)
    return [f"protected file changed: {path}" for path in paths]


# What to do, and what to say if nothing is wrong.
CHECKS = {
    "secrets": (found_secrets, "no passwords or keys found"),
    "changes": (changed_rules, "no protected files changed"),
}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m software_factory.guard")
    parser.add_argument("check", choices=CHECKS)
    parser.add_argument("--base", required=True, help="the commit to compare with")
    args = parser.parse_args(argv)
    check, all_well = CHECKS[args.check]
    try:
        problems = check(Path("."), args.base)
    except settings.SettingsError as error:
        problems = error.problems
    except git.GitError as error:
        problems = [f"git failed, so nothing was checked: {error}"]
    for problem in problems:
        print(f"error: {problem}", file=sys.stderr)
    if not problems:
        print(all_well)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
