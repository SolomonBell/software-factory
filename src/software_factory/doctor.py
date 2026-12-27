"""Finds what is wrong with a project's setup, before a night run does.

It only reads: nothing is changed, the test command is not run, and nothing
contacts GitHub.
"""

import json
import os
import re
import shlex
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

from software_factory import git, schedule, settings
from software_factory.install import CHECKS, LIST


@dataclass(frozen=True)
class Result:
    label: str
    passed: bool
    text: str


def run(root: Path) -> list[Result]:
    """Run every check, even after one fails."""
    return [
        Result("git repo", *_repo(root)),
        Result("origin", *_origin(root)),
        Result("main branch", *_main_branch(root)),
        Result("factory.toml", *_settings(root)),
        Result("git name and email", *_identity(root)),
        Result("test command", *_test_command(root)),
        Result("schedule", *_schedule(root)),
        Result("protected files", *_protected(root)),
        Result("factory files", *_pushed(root)),
    ]


def _git(root: Path, *args: str, input: str = "") -> tuple[str | None, str]:
    """Git's output, or None and the first line of what went wrong."""
    try:
        return git.run(root, *args, input=input), ""
    except FileNotFoundError:
        return None, "git is not installed; install git"
    except (git.GitError, OSError) as error:
        return None, next(iter(str(error).splitlines()), "")


def _failure(error: str, fix: str) -> tuple[bool, str]:
    """A missing git is the one problem that the usual fix can't solve."""
    return False, error if error.startswith("git is not installed") else fix


def _repo(root: Path) -> tuple[bool, str]:
    out, error = _git(root, "rev-parse", "--is-inside-work-tree", "--show-prefix")
    if out is not None and out.split("\n")[:2] == ["true", ""]:
        return True, "the folder is the top of a git repo"
    said = f" (git says: {error})" if error else ""
    fix = "not the top folder of a git repo; give that folder, or run git init"
    return _failure(error, fix + said)


def _origin(root: Path) -> tuple[bool, str]:
    # Never show the address, because it can contain a password.
    out, error = _git(root, "remote", "get-url", "origin")
    if out is not None:
        return True, "there is a remote called origin"
    return _failure(
        error, "no remote called origin; run: git remote add origin <address>"
    )


def _main_branch(root: Path) -> tuple[bool, str]:
    ref = "refs/remotes/origin/main"
    out, error = _git(root, "rev-parse", "--verify", "--quiet", ref)
    if out is not None:
        return True, "origin/main is there, as last fetched"
    return _failure(
        error,
        f"no origin/main; run: git fetch origin main:{ref}"
        " (if GitHub has no branch called main, push one)",
    )


def _identity(root: Path) -> tuple[bool, str]:
    for who in ("GIT_AUTHOR_IDENT", "GIT_COMMITTER_IDENT"):
        # Without this option git may guess an address from the computer's name.
        out, error = _git(root, "-c", "user.useConfigOnly=true", "var", who)
        if out is None:
            return _failure(
                error,
                "git has no name or email for commits; run:"
                ' git config --global user.name "Your Name" and'
                ' git config --global user.email "you@example.com"',
            )
    return True, "git has a name and email for commits"


def _settings(root: Path) -> tuple[bool, str]:
    try:
        settings.load(root)
    except settings.SettingsError as error:
        if not (root / settings.FILENAME).exists():
            return False, (
                f'{error}; write one with: factory install path/to/project --test "..."'
            )
        return False, f"fix {settings.FILENAME}: {error}"
    except OSError as error:
        return False, f"can't read {settings.FILENAME}: {error}"
    return True, "the settings are valid"


def _schedule(root: Path) -> tuple[bool, str]:
    try:
        if not (root / schedule.FILENAME).exists():
            return True, f"no {schedule.FILENAME}, so nothing runs on a schedule"
        schedule.load(root)
    except settings.SettingsError as error:
        return False, f"fix {schedule.FILENAME}: {error}"
    except OSError as error:
        return False, f"can't read {schedule.FILENAME}: {error}"
    return True, f"{schedule.FILENAME} is valid"


def _test_command(root: Path) -> tuple[bool, str]:
    try:
        found = settings.load(root)
    except (settings.SettingsError, OSError):
        return False, f"fix {settings.FILENAME} first"
    try:
        missing, checked_all = _missing_programs(root, found.test)
    except (OSError, ValueError) as error:
        return False, f"can't read the test command ({error}); fix commands.test"
    rest = "" if checked_all else "; the rest can't be checked without running it"
    if missing:
        setup = f"run the setup command ({found.setup}) or " if found.setup else ""
        names = ", ".join(missing)
        return False, f"can't find {names}; {setup}install what is missing{rest}"
    return True, f"no program is missing{rest}"


# Each entry that must be protected, with made-up or real paths that it covers.
# A file at the top of .claude/ is not enough, because agents/ is a folder in it.
_RULES = {
    ".claude/**": (".claude/made-up", ".claude/made-up/deeper/made-up"),
    "**/CLAUDE.md": ("CLAUDE.md", "made-up/CLAUDE.md"),
    "**/.mcp.json": (".mcp.json", "made-up/.mcp.json"),
    schedule.FILENAME: (schedule.FILENAME,),
}


_NOT_INSTALLED = "the factory is not installed here, so nothing was checked"


def _installed(root: Path) -> bool:
    # Installs from before the list existed have only the checks.
    return any((root / name).exists() for name in (LIST, CHECKS))


def _protected(root: Path) -> tuple[bool, str]:
    try:
        if not _installed(root):
            return True, _NOT_INSTALLED
        found = settings.load(root)
    except (settings.SettingsError, OSError):
        return False, f"fix {settings.FILENAME} first"
    missing = [
        f'"{entry}"'
        for entry, paths in _RULES.items()
        if not all(found.protects(path) for path in paths)
    ]
    if missing:
        return False, (
            f"agents may change the factory's rules; add {', '.join(missing)}"
            f" to protected_paths in {settings.FILENAME}"
        )
    return True, "the agents' instructions and the schedule are protected"


def _pushed(root: Path) -> tuple[bool, str]:
    """Whether the factory's files in the folder were committed and pushed.

    Only names are compared. So a file that the owner deleted is fine, and so is one
    that was changed, even if the change isn't pushed yet.
    """
    try:
        if not _installed(root):
            return True, _NOT_INSTALLED
        listed = (root / LIST).exists()
        names = _listed_names(root) if listed else [CHECKS]
    except OSError as error:
        return False, f"can't read {LIST}: {error}"
    except (ValueError, LookupError, TypeError, RecursionError):
        return False, f"{LIST} is damaged; restore it from git"
    # -z keeps spaces and accents as they are.
    ref = "refs/remotes/origin/main"
    out, error = _git(root, "ls-tree", "-r", "-z", "--name-only", ref)
    if out is None:
        return _failure(
            error, "can't compare with origin/main; fix the main branch check first"
        )
    there = set(out.split("\0"))
    # Unlike Path's methods, these don't raise on a name that is too long.
    missing = sorted(
        name
        for name in names
        if name not in there
        and (os.path.isfile(root / name) or os.path.islink(root / name))
    )
    if missing:
        return False, _how_to_push(root, missing)
    if not listed:
        return True, (
            f"{CHECKS} is in origin/main, as last fetched; nothing else was checked,"
            f" because there is no {LIST}; run factory install again to add it"
        )
    return True, "the factory's files are in origin/main, as last fetched"


def _listed_names(root: Path) -> list[str]:
    """The list's names and its own. Raises if the list is damaged."""
    files = json.loads((root / LIST).read_bytes().decode("utf-8"))["files"]
    if not isinstance(files, dict):
        raise ValueError("files is not a table")
    for name in files:
        name.encode()  # Raises on a name that git can't be given.
        path = PurePosixPath(name)
        if not path.parts or path.is_absolute() or ".." in path.parts:
            raise ValueError("not a path inside the project")
    return [*files, LIST]


def _how_to_push(root: Path, missing: list[str]) -> str:
    fix = (
        f"{len(missing)} of the factory's files are not in origin/main:"
        f" {_some(missing)}; commit them and push them to main, or run"
        " git fetch origin if that is already done"
    )
    # git check-ignore fails without an error text when nothing is left out.
    out, _ = _git(root, "check-ignore", "-z", "--stdin", input="\0".join(missing))
    ignored = sorted(name for name in (out or "").split("\0") if name)
    if not ignored:
        return fix
    return (
        f".gitignore leaves out {len(ignored)} of them ({_some(ignored)}), so"
        " committing doesn't help until you change it;"
        f' git check-ignore -v "{ignored[0]}" shows the rule. {fix}'
    )


def _some(names: list[str]) -> str:
    """The first three names, and how many more there are."""
    more = f" and {len(names) - 3} more" if len(names) > 3 else ""
    return ", ".join(names[:3]) + more


# Words that can change what a later name means, or that start text which is not
# a plain command.
_UNKNOWABLE = {
    *(".", "source", "export", "eval", "alias"),
    *("function", "case", "[[", "time"),
}
# Words of the shell that a command can follow.
_BEFORE_COMMAND = {"!", "{", "if", "then", "else", "elif", "do", "while", "until"}

# The ordinary parts of a shell command. Substitutions such as $(x) and ${x},
# here documents and (( )) match nothing, which ends the reading.
_TOKEN = re.compile(
    r"""
    (?P<skip> (?: [ \t] | \\\n )+ | \#[^\n]* )
  | (?P<redirect> \d* (?: &>>? | <> | <&? | >> | >[|&]? ) (?![<(]) )
  | (?P<separator> [;&|)\n] | \((?!\() )
  | (?P<word>
      (?: '[^']*'
        | "(?: \\. | [^"\\$`] | \$(?![({]) )*"
        | \\.
        | \$(?![({'])
        | [^ \t\n;&|()<>'"\\$`]
      )+
      (?= [ \t\n;&|()<>] | \Z )
    )
    """,
    re.VERBOSE | re.DOTALL,
)


def _missing_programs(root: Path, command: str) -> tuple[list[str], bool]:
    """The programs that can't be found, and whether all of them were checked."""
    missing = []
    commands, checked_all = _commands(command)
    moved = False
    is_first = True
    for words in commands:
        name = _program(words)
        if name is None:
            continue
        if _is_unknowable(name):
            return missing, False
        if "/" in name and moved:
            checked_all = False  # There is no telling which folder it is in.
        elif name not in missing and not _can_find(root, name):
            if "/" in name and not is_first:
                checked_all = False  # An earlier command may make it or test for it.
            else:
                missing.append(name)
        moved = moved or name == "cd"
        is_first = False
    return missing, checked_all


def _is_unknowable(name: str) -> bool:
    return name in _UNKNOWABLE or name.startswith(("PATH=", "~")) or "$" in name


def _commands(text: str) -> tuple[list[list[str]], bool]:
    """The words of each command, and whether the text was read to its end.

    Reading stops at unusual syntax, because a guess could call a program
    missing when it isn't.
    """
    commands = [[]]
    redirected = False
    position = 0
    while position < len(text):
        token = _TOKEN.match(text, position)
        if token is None:
            _refuse_unclosed_quote(text[position:])
            return commands, False
        position = token.end()
        if token["separator"]:
            if token[0] == "(" and not _BEFORE_COMMAND.issuperset(commands[-1]):
                # The words name a function or a list, not a program.
                return commands[:-1], False
            commands.append([])
        elif token["word"] and not redirected:
            commands[-1] += shlex.split(token[0].replace("\\\n", ""))
        if not token["skip"]:  # The word after a redirect is a file.
            redirected = bool(token["redirect"])
    return commands, True


def _refuse_unclosed_quote(rest: str) -> None:
    """Raise ValueError if that, and not unusual syntax, is what stopped us."""
    if rest[0] not in "<>(" and not re.search(r"[$`]|\\\Z", rest):
        raise ValueError("a quote is not closed")


def _program(words: list[str]) -> str | None:
    """The word that names the program, after any settings such as CI=1."""
    for word in words:
        if word.startswith("PATH="):
            return word
        if word in _BEFORE_COMMAND:
            continue
        if not re.match(r"[A-Za-z_]\w*\+?=", word):
            return word
    return None


def _can_find(root: Path, name: str) -> bool:
    if "/" in name:
        # command -v also accepts files that can't be run.
        return shutil.which(root.resolve() / name) is not None
    # The shell knows its own commands, such as cd. This runs nothing else.
    result = subprocess.run(
        ["/bin/sh", "-c", 'command -v -- "$1"', "sh", name],
        cwd=root,
        capture_output=True,
    )
    return result.returncode == 0
