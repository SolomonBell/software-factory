"""Puts the factory's agents, skills, task form and checks in another repo."""

from pathlib import Path

from software_factory import init, settings

PACKAGE = Path(__file__).parent
CHECKS = ".github/workflows/factory.yml"
TASK_FORM = ".github/ISSUE_TEMPLATE/task.yml"

TO_DO = """\
What you still have to do (docs/install.md in the factory's repo explains each step):
  1. On GitHub, add the secret FACTORY_TOKEN while the factory's repo is private.
  2. Look through the new files, then commit them and push them to main.
  3. On GitHub, add the labels ready, needs-owner, pause and idea.
  4. On GitHub, require pull requests and the check called factory for main.
  5. Add a schedule.toml with the hours when the factory may work.
  6. On claude.ai, create the scheduled task, and keep usage credits off."""


def install(root: Path, test: str, name: str | None = None) -> list[str]:
    """Write the files that are missing, and return their paths.

    If any file is there with other content, nothing is written at all.
    """
    if not root.is_dir():
        raise settings.SettingsError([f"no folder at {root}"])
    if not (root / ".git").exists():
        problem = f"{root} is not the main folder of a git repo, so nothing was changed"
        raise settings.SettingsError([problem])
    files = {settings.FILENAME: init.render(root, test, name), **_originals()}
    try:
        missing = _missing(root, files)
    except OSError as error:
        problem = f"can't read {error.filename}: {error.strerror}"
        raise settings.SettingsError([f"{problem}, so nothing was changed"]) from None
    _write(root, missing)
    return list(missing)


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
    copies |= {TASK_FORM: forms / "task.yml", CHECKS: PACKAGE / "checks.yml"}
    return {name: path.read_bytes() for name, path in copies.items()}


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


def _write(root: Path, files: dict[str, bytes]) -> None:
    """Write every file, or none if one of them fails."""
    created = []
    try:
        for name, content in files.items():
            for parent in reversed(Path(name).parents[:-1]):
                if not (root / parent).is_dir():
                    (root / parent).mkdir()
                    created.append(root / parent)
            # Mode x never overwrites, even if the file appeared a moment ago.
            with (root / name).open("xb") as file:
                created.append(root / name)
                file.write(content)
    except BaseException as error:
        problems = [f"can't remove {path} again" for path in _remove(created)]
        if not isinstance(error, OSError):
            raise
        problem = f"can't write {name}: {error.strerror}, so nothing was installed"
        raise settings.SettingsError([problem, *problems]) from None


def _remove(created: list[Path]) -> list[Path]:
    """Take back what this run created, and return what could not be removed."""
    left = []
    for path in reversed(created):
        try:
            path.rmdir() if path.is_dir() else path.unlink()
        except OSError:
            left.append(path)
    return left
