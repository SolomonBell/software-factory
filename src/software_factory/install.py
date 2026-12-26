"""Puts the factory's agents, skills, forms and checks in another repo."""

import hashlib
import json
import os
import shutil
import stat
import tempfile
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath, PureWindowsPath

from software_factory import init, schedule, settings

PACKAGE = Path(__file__).parent
CHECKS = ".github/workflows/factory.yml"
FORMS = ".github/ISSUE_TEMPLATE"
LIST = ".claude/factory-files.json"
ABOUT = (
    "factory install wrote this list of its files, to tell later which ones you "
    "changed. Commit it, and don't edit it."
)
SOURCE = "https://github.com/SolomonBell/software-factory"
# The recipes speak about the factory's own repo. In a copy, these texts must say where
# the factory command comes from instead: for each file, the old text and the new one.
REWORDED = {
    ".claude/skills/find-work/SKILL.md": (
        "the `factory` command from the main branch, as `/run-task`\n   describes.",
        f"the `factory` command from the main branch of\n"
        f"   {SOURCE}, cloned into a new\n"
        "   folder outside the project, as `/run-task`\n   describes.",
    ),
    ".claude/skills/run-benchmark/SKILL.md": (
        "Work from this repo's main branch and use the `factory`\n"
        "   command installed from it.",
        f"Work from the main branch of\n   {SOURCE}, cloned into a new\n"
        "   folder outside the project, and use the `factory`\n"
        "   command installed from it.",
    ),
    ".claude/skills/run-queue/SKILL.md": (
        "use the `factory` command\n     from this repo's main branch for every check.",
        "use the `factory` command\n"
        f"     from the main branch of {SOURCE},\n"
        "     cloned into a new folder outside the project, for every check.",
    ),
    ".claude/skills/run-task/SKILL.md": (
        "Install the `factory` command from this repo's main branch before any\n"
        "work starts, with `pip install .` and not `-e`, so that",
        "Install the `factory` command before any work starts, from the\n"
        f"main branch of {SOURCE} and not from\n"
        "this repo. Clone that branch into a new folder outside the project and run\n"
        "`pip install .` there, not `pip install -e .`, so that",
    ),
}

TO_DO = """\
What you still have to do (docs/install.md in the factory's repo explains each step):
  1. On GitHub, add the secret FACTORY_TOKEN while the factory's repo is private.
  2. Look through the new files, then commit them and push them to main.
  3. On GitHub, add the labels ready, needs-owner, pause, idea, suggestion.
  4. On GitHub, require pull requests and the check called factory for main.
  5. Add a schedule.toml with the hours when the factory may work.
  6. On claude.ai, create the scheduled task, and keep usage credits off."""

LEFT_TO_DO = """\
What you still have to do on GitHub and claude.ai, because this command can't do it
(docs/install.md in the factory's repo explains each step):
  1. On claude.ai, delete the scheduled task. If it also works on other projects, only
     take this project out of it.
  2. On GitHub, take the required check called factory out of the rule for main, or
     delete the rule. Otherwise no pull request can be merged anymore.
  3. Look through the deletions, then commit them and get them into main.
  4. On GitHub, delete the secret FACTORY_TOKEN.
  5. On GitHub, delete the labels ready, needs-owner, pause, idea, suggestion if you
     don't use them."""


@dataclass(frozen=True)
class Update:
    """What an update did with each file that wasn't up to date."""

    replaced: list[str] = field(default_factory=list)
    added: list[str] = field(default_factory=list)
    kept: list[str] = field(default_factory=list)
    deleted: list[str] = field(default_factory=list)
    gone: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class Removal:
    """What taking the factory out did with each file."""

    deleted: list[str] = field(default_factory=list)
    folders: list[str] = field(default_factory=list)
    changed: list[str] = field(default_factory=list)
    blocked: list[str] = field(default_factory=list)
    # The temporary folder, if it couldn't be deleted at the end.
    leftover: Path | None = None


def install(root: Path, test: str | None = None, name: str | None = None) -> list[str]:
    """Write the files that are missing, and return their paths.

    A factory.toml that is there stays as it is, if it is valid. Without one, test
    says what to write in a new one. If factory.toml isn't valid, or another file
    is there with other content, nothing is written at all.
    """
    _check_repo(root)
    try:
        files = _new_settings(root, test, name) | _originals()
        missing = _missing(root, files)
    except OSError as error:
        raise _unreadable(error) from None
    old = _read_list(root)
    # Every file that isn't missing is the same as the factory's.
    sums = (old or {}) | {name: _checksum(files[name]) for name in files}
    if old is None:
        _write(root, missing | {LIST: _render_list(sums)}, {})
    else:
        _write(root, missing, {} if sums == old else {LIST: _render_list(sums)})
    return [*missing, *([] if sums == old else [LIST])]


def update(root: Path) -> Update:
    """Replace the files that are still as the factory wrote them, and add new ones.

    A file that the owner changed or deleted stays that way, and so does factory.toml.
    """
    _check_repo(root)
    old = _read_list(root)
    if old is None:
        problem = (
            f"there is no {LIST} in {root}, so the factory can't tell which files you "
            "changed. Nothing was changed. docs/install.md in the factory's repo "
            "explains what to do"
        )
        raise settings.SettingsError([problem])
    files = _originals()
    try:
        done, sums = _compare(root, files, old)
    except OSError as error:
        raise _unreadable(error) from None
    replacements = {name: files[name] for name in done.replaced}
    if sums != old:
        replacements[LIST] = _render_list(sums)
        done.replaced.append(LIST)
    _write(root, {name: files[name] for name in done.added}, replacements)
    return done


def _compare(
    root: Path, files: dict[str, bytes], old: dict[str, str]
) -> tuple[Update, dict[str, str]]:
    """Decide what to do with each file, and what the new list must say."""
    done, sums = Update(), dict(old)
    for name, content in files.items():
        path, new = root / name, _checksum(content)
        if _blocked_parent(root, name) or path.is_symlink():
            done.kept.append(name)
        elif not path.exists():
            if name in old:
                done.deleted.append(name)
            else:
                done.added.append(name)
                sums[name] = new
        elif not path.is_file():
            done.kept.append(name)
        else:
            found = _checksum(path.read_bytes())
            if found == new:
                sums[name] = new
            elif found == old.get(name):
                done.replaced.append(name)
                sums[name] = new
            else:
                done.kept.append(name)
    for name in sorted(old.keys() - files.keys() - {settings.FILENAME}):
        if not _blocked_parent(root, name) and os.path.lexists(root / name):
            done.gone.append(name)
        else:
            del sums[name]
    return done, sums


def remove(root: Path) -> Removal:
    """Delete the files that are still as the factory wrote them, and their list.

    This doesn't look at the factory's newest files or at what factory.toml says, so
    it also works for an old install or with broken settings.
    """
    _check_repo(root)
    old = _read_list(root)
    if old is None:
        problem = (
            f"there is no {LIST} in {root}, so the factory can't tell which files are "
            "its own. Nothing was deleted. If the factory is still installed there, "
            "restore the list from git, or run factory install again without --test "
            "and --name to write a new one. Then use --remove again. docs/install.md "
            "in the factory's repo explains it"
        )
        raise settings.SettingsError([problem])
    if not all(_is_plain(name) for name in old):
        raise _damaged()
    try:
        deleted, changed, blocked = _sort_out(root, old)
    except OSError as error:
        raise _unreadable(error) from None
    # The list goes last, so that a run cut off by a power cut can be repeated.
    deleted.append(LIST)
    folders, leftover = _delete(root, deleted)
    return Removal(deleted, folders, changed, blocked, leftover)


def _is_plain(name: str) -> bool:
    """Whether a name on the list can be one of the factory's files in the project."""
    try:
        name.encode()
    except UnicodeEncodeError:
        return False
    path = PurePosixPath(name)
    return (
        bool(path.parts)
        and path.as_posix() == name
        and not path.is_absolute()
        and ".." not in path.parts
        and not any(character in name for character in "\\\0")
        and not PureWindowsPath(name).drive
        # Some systems see no difference between upper and lower case.
        and path.parts[0].lower() != ".git"
        and name.lower() != LIST
    )


def _sort_out(
    root: Path, old: dict[str, str]
) -> tuple[list[str], list[str], list[str]]:
    """Which files to delete, which the owner changed, and which are links or such."""
    untouched, changed, blocked = [], [], []
    for name in sorted(old):
        if name.lower() in (settings.FILENAME, schedule.FILENAME):
            continue
        path = root / name
        if _blocked_parent(root, name):
            blocked.append(name)
            continue
        try:
            # Unlike exists(), this raises if the file is there but out of reach.
            mode = path.lstat().st_mode
        except FileNotFoundError:
            continue  # The owner already deleted it.
        if not stat.S_ISREG(mode):
            blocked.append(name)
        elif _checksum(path.read_bytes()) == old[name]:
            untouched.append(name)
        else:
            changed.append(name)
    return untouched, changed, blocked


def _delete(root: Path, names: list[str]) -> tuple[list[str], Path | None]:
    """Delete every file and the folders this empties, or put everything back.

    Returns those folders, and the temporary folder if it couldn't be deleted.
    """
    moved: list[tuple[Path, Path]] = []
    emptied: list[tuple[Path, int]] = []
    parents = {parent for name in names for parent in PurePosixPath(name).parents[:-1]}
    folder = None
    action = "create a temporary folder"
    try:
        folder = Path(tempfile.mkdtemp(prefix=".factory-remove-", dir=root))
        for number, name in enumerate(names):
            action = f"delete {name}"
            backup = folder / f"{number}.old"
            # Noted first, so that Ctrl+C can't come between the move and the note.
            moved.append((root / name, backup))
            os.replace(root / name, backup)
        for parent in sorted(parents, key=lambda each: len(each.parts), reverse=True):
            action, path = f"delete {parent}", root / parent
            if path.is_dir() and not any(path.iterdir()):
                emptied.append((path, stat.S_IMODE(path.stat().st_mode)))
                path.rmdir()
    except BaseException as error:
        problems = _move_back(moved, emptied)
        if folder and not problems:
            shutil.rmtree(folder, ignore_errors=True)
        if not isinstance(error, OSError) and not problems:
            raise
        raise _failed(action, error, problems) from None
    shutil.rmtree(folder, ignore_errors=True)
    folders = sorted(path.relative_to(root).as_posix() for path, _ in emptied)
    return folders, folder if folder.exists() else None


def _move_back(
    moved: list[tuple[Path, Path]], emptied: list[tuple[Path, int]]
) -> list[str]:
    """Undo a removal, and say what could not be put back."""
    problems = []
    for path, mode in reversed(emptied):
        try:
            if not path.is_dir():
                path.mkdir()
                path.chmod(mode)
        except OSError:
            problems.append(f"can't create the folder {path} again")
    for path, backup in reversed(moved):
        try:
            # Without a backup, the move never happened.
            if os.path.lexists(backup):
                os.replace(backup, path)
        except OSError:
            problems.append(f"can't put back {path}, but the file is saved as {backup}")
    return problems


def _check_repo(root: Path) -> None:
    if not root.is_dir():
        raise settings.SettingsError([f"no folder at {root}"])
    if not (root / ".git").exists():
        problem = f"{root} is not the main folder of a git repo, so nothing was changed"
        raise settings.SettingsError([problem])


def _new_settings(root: Path, test: str | None, name: str | None) -> dict[str, bytes]:
    """The factory.toml to install, or nothing if the one that is there stays."""
    path = root / settings.FILENAME
    if path.is_file():
        _check_kept(root, test, name)
        return {}
    if test is not None:
        return {settings.FILENAME: init.render(root, test, name)}
    if path.exists() or path.is_symlink():
        # Never written: _missing refuses what is there but isn't a file.
        return {settings.FILENAME: b""}
    problem = (
        f"there is no {settings.FILENAME} in {root}, so add --test with the command "
        "that runs the tests. Nothing was changed"
    )
    raise settings.SettingsError([problem])


def _check_kept(root: Path, test: str | None, name: str | None) -> None:
    """Refuse options that the file already answers, and a file that isn't valid."""
    given = [
        (option, setting)
        for option, setting, value in (
            ("--test", "test command", test),
            ("--name", "project name", name),
        )
        if value is not None
    ]
    if given:
        options, what = (" and ".join(part) for part in zip(*given, strict=True))
        problem = (
            f"{settings.FILENAME} is already there, and the {what} must come from it. "
            f"Leave out {options}, or edit that file instead. Nothing was changed"
        )
        raise settings.SettingsError([problem])
    try:
        settings.load(root)
    except settings.SettingsError as error:
        problem = f"{settings.FILENAME} is already there, but it isn't valid"
        problems = [problem, *error.problems, "nothing was changed"]
        raise settings.SettingsError(problems) from None


def _unreadable(error: OSError) -> settings.SettingsError:
    problem = f"can't read {error.filename}: {error.strerror}, so nothing was changed"
    return settings.SettingsError([problem])


def _read_list(root: Path) -> dict[str, str] | None:
    """The checksum of each file that the factory wrote, or None without a list."""
    path = root / LIST
    try:
        if blocked := _blocked_parent(root, LIST):
            problem = f"{blocked} is in the way, because it is not a folder"
            raise settings.SettingsError([problem, "nothing was changed"])
        if not path.exists() and not path.is_symlink():
            return None
        if path.is_symlink() or not path.is_file():
            problem = f"{LIST} is not a normal file, so nothing was changed"
            raise settings.SettingsError([problem])
        sums = json.loads(path.read_bytes().decode("utf-8"))["files"]
        valid = isinstance(sums, dict) and all(
            isinstance(checksum, str) for checksum in sums.values()
        )
    except OSError as error:
        raise _unreadable(error) from None
    except (ValueError, LookupError, TypeError, RecursionError):
        valid = False
    if not valid:
        raise _damaged()
    return sums


def _damaged() -> settings.SettingsError:
    problem = f"{LIST} is damaged. Restore it from git. Nothing was changed"
    return settings.SettingsError([problem])


def _render_list(sums: dict[str, str]) -> bytes:
    content = {"about": ABOUT, "files": sums}
    return (json.dumps(content, indent=2, sort_keys=True) + "\n").encode()


def _checksum(content: bytes) -> str:
    return hashlib.sha256(_lines(content)).hexdigest()


def _originals() -> dict[str, bytes]:
    """The files to copy, by their path in the other repo."""
    claude, forms = PACKAGE / "claude", PACKAGE / "forms"
    if not claude.is_dir():
        # With `pip install -e`, the files are only where this repo uses them.
        repo = PACKAGE.parents[1]
        claude, forms = repo / ".claude", repo / ".github" / "ISSUE_TEMPLATE"
    paths = [
        path
        for folder in ("agents", "skills")
        for path in sorted((claude / folder).rglob("*"))
        if path.is_file() and "__pycache__" not in path.parts
    ]
    copies = {f".claude/{path.relative_to(claude).as_posix()}": path for path in paths}
    names = ("idea.yml", "pause.yml", "task.yml")
    copies |= {f"{FORMS}/{name}": forms / name for name in names}
    copies[CHECKS] = PACKAGE / "checks.yml"
    return _name_source({name: path.read_bytes() for name, path in copies.items()})


def _name_source(files: dict[str, bytes]) -> dict[str, bytes]:
    """Say in the copies where the factory command comes from."""
    changed, problems = {}, []
    for name, (old, new) in REWORDED.items():
        # Git on Windows can give the originals other line endings.
        content = _lines(files.get(name, b""))
        if content.count(old.encode()) == 1:
            changed[name] = content.replace(old.encode(), new.encode())
        else:
            problems.append(
                f"the factory's own {name} doesn't have the text about where the "
                "factory command comes from exactly once, so install.py must be "
                "changed to fit it"
            )
    if problems:
        raise settings.SettingsError([*problems, "nothing was changed"])
    return files | changed


def _missing(root: Path, files: dict[str, bytes]) -> dict[str, bytes]:
    """The files that aren't there yet, if nothing is in the way of any file."""
    missing = {}
    clashes = []
    for name, content in files.items():
        path = root / name
        blocked = _blocked_parent(root, name)
        if blocked:
            clashes.append(f"{blocked} is in the way, because it is not a folder")
        elif path.is_file():
            if _lines(path.read_bytes()) != _lines(content):
                clashes.append(f"{name} is already there with other content")
        elif path.exists() or path.is_symlink():
            clashes.append(f"{name} is already there, but is not a file")
        else:
            missing[name] = content
    if clashes:
        problems = list(dict.fromkeys(clashes))
        raise settings.SettingsError([*problems, "nothing was changed"])
    return missing


def _blocked_parent(root: Path, name: str) -> str | None:
    """The first parent folder of a file that is really a file or a link."""
    for parent in reversed(Path(name).parents[:-1]):
        path = root / parent
        # A link could lead to a folder outside the repo.
        if path.is_symlink() or (path.exists() and not path.is_dir()):
            return parent.as_posix()
    return None


def _lines(content: bytes) -> bytes:
    """Git can change line endings, which doesn't make it a different file."""
    return content.replace(b"\r\n", b"\n")


def _write(root: Path, new: dict[str, bytes], replacements: dict[str, bytes]) -> None:
    """Create and replace every file, or leave all as it was if one of them fails."""
    created: list[Path] = []
    swapped: list[tuple[Path, Path]] = []
    folder = None
    name = "a temporary folder"
    try:
        prepared = []
        if replacements:
            folder = Path(tempfile.mkdtemp(prefix=".factory-update-", dir=root))
        for number, (name, content) in enumerate(replacements.items()):
            backup, fresh = folder / f"{number}.old", folder / f"{number}.new"
            shutil.copy2(root / name, backup)
            fresh.write_bytes(content)
            shutil.copymode(root / name, fresh)
            prepared.append((name, backup, fresh))
        for name, content in new.items():
            _create(root, name, content, created)
        for name, backup, fresh in prepared:
            # Noted first, so that Ctrl+C can't come between the swap and the note.
            swapped.append((root / name, backup))
            os.replace(fresh, root / name)
    except BaseException as error:
        lost = _put_back(swapped)
        problems = [
            f"can't put back {path}, but the old file is saved as {backup}"
            for path, backup in lost
        ]
        problems += [f"can't remove {path} again" for path in _remove(created)]
        if folder and not lost:
            shutil.rmtree(folder, ignore_errors=True)
        if not isinstance(error, OSError) and not problems:
            raise
        raise _failed(f"write {name}", error, problems) from None
    if folder:
        shutil.rmtree(folder, ignore_errors=True)


def _failed(
    action: str, error: BaseException, problems: list[str]
) -> settings.SettingsError:
    """Say what failed, and what could not be undone."""
    reason = getattr(error, "strerror", None) or type(error).__name__
    end = "" if problems else ", so nothing was changed"
    problem = f"can't {action}: {reason}{end}"
    return settings.SettingsError([problem, *problems])


def _create(root: Path, name: str, content: bytes, created: list[Path]) -> None:
    """Write a new file, and note it and each new folder in created."""
    for parent in reversed(Path(name).parents[:-1]):
        if not (root / parent).is_dir():
            (root / parent).mkdir()
            created.append(root / parent)
    # Mode x never overwrites, even if the file appeared a moment ago.
    with (root / name).open("xb") as file:
        created.append(root / name)
        file.write(content)


def _put_back(swapped: list[tuple[Path, Path]]) -> list[tuple[Path, Path]]:
    """Undo the swaps, and return the files that still have the new content."""
    lost = []
    for path, backup in reversed(swapped):
        try:
            os.replace(backup, path)
        except OSError:
            if not _same(path, backup):
                lost.append((path, backup))
    return lost


def _same(path: Path, backup: Path) -> bool:
    """If the swap itself failed, the old file is still there."""
    try:
        return path.read_bytes() == backup.read_bytes()
    except OSError:
        return False


def _remove(created: list[Path]) -> list[Path]:
    """Take back what this run created, and return what could not be removed."""
    left = []
    for path in reversed(created):
        try:
            path.rmdir() if path.is_dir() else path.unlink()
        except OSError:
            left.append(path)
    return left
