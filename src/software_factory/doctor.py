"""Finds what is wrong with a project's setup, before a night run does.

It only reads: nothing is changed, the test command is not run, and nothing
contacts GitHub.
"""

import io
import re
import shlex
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path

from software_factory import git, schedule, settings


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
    ]


def _git(root: Path, *args: str) -> tuple[str | None, str]:
    """Git's output, or None and the first line of what went wrong."""
    try:
        return git.run(root, *args), ""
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
            return False, f'{error}; write one with: factory init --test "..."'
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


# Words that can change what a later name means, or that start text which is not
# a list of commands.
_UNKNOWABLE = {".", "source", "export", "eval", "case"}
# Words of the shell that a command can follow.
_BEFORE_COMMAND = {"!", "{", "if", "then", "else", "elif", "do", "while", "until"}
_SEPARATORS = set(";&|()\n")
_PUNCTUATION = ";&|()<>\n"


def _missing_programs(root: Path, command: str) -> tuple[list[str], bool]:
    """The programs that can't be found, and whether all of them were checked."""
    missing = []
    checked_all = True
    moved = False
    for words in _commands(command):
        name = _program(words)
        if name is None:
            continue
        if _is_unknowable(name):
            return missing, False
        if "/" in name and moved:
            checked_all = False  # There is no telling which folder it is in.
        elif not _can_find(root, name) and name not in missing:
            missing.append(name)
        moved = moved or name == "cd"
    return missing, checked_all


def _is_unknowable(name: str) -> bool:
    return (
        name in _UNKNOWABLE
        or name.startswith(("PATH=", "~", "<<", "(("))
        or "$" in name
        or "`" in name
    )


class _KeepLineEnds(io.StringIO):
    """shlex drops a comment with readline, which must leave the line's end."""

    def readline(self) -> str:
        start = self.tell()
        line = super().readline().removesuffix("\n")
        self.seek(start + len(line))
        return line


def _commands(command: str) -> list[list[str]]:
    """Split a shell command into the words of each command in it."""
    text = _KeepLineEnds(command.replace("\\\n", ""))
    lexer = shlex.shlex(text, posix=True, punctuation_chars=_PUNCTUATION)
    lexer.whitespace = " \t\r"
    lexer.whitespace_split = True
    commands = [[]]
    redirected = False
    for token in lexer:
        if token.startswith(("<<", "((")):
            commands[-1].insert(0, token)  # What follows is not commands.
            break
        if set(token) <= _SEPARATORS:
            commands.append([])
        elif set(token) <= set(_PUNCTUATION):
            redirected = True
            continue
        elif not redirected:  # The word after < or > is a file.
            commands[-1].append(token)
        redirected = False
    return commands


def _program(words: list[str]) -> str | None:
    """The word that names the program, after any settings such as CI=1."""
    for word in words:
        if word.startswith("PATH="):
            return word
        # A number here belongs to a redirect, as in 2>log.
        if word in _BEFORE_COMMAND or word.isdigit():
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
