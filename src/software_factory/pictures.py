"""Puts pictures of an app on GitHub, so a pull request can show them.

GitHub has no way for a program to attach a picture to a pull request. So the
pictures go on their own branch, and the pull request links to them.
"""

import re
from pathlib import Path

from software_factory import git, runlog

BRANCH = "claude/factory-pictures"
REF = f"refs/heads/{BRANCH}"
PNG = b"\x89PNG\r\n\x1a\n"
MAX_BYTES = 5_000_000
TRIES = 5


class PictureError(Exception):
    """The pictures can't be used. Lists every problem found."""

    def __init__(self, problems: list[str]):
        self.problems = problems
        super().__init__("; ".join(problems))


def publish(root: Path, repo: str, number: int, files: list[Path]) -> str:
    """Push the pictures for a task and return the Markdown that shows them.

    They replace the task's earlier pictures. A pull request that shows those
    still works, because every link names one exact version.
    """
    if problems := _problems(repo, files):
        raise PictureError(problems)
    blobs = {
        file.name: git.run(
            root, "hash-object", "-w", "--no-filters", str(file.resolve())
        ).strip()
        for file in files
    }
    offline = runlog.file_line(root, *runlog.OFFLINE).strip()
    folder = _tree(root, [f"100644 blob {b}\t{name}" for name, b in blobs.items()])
    for _ in range(TRIES):
        parent = _newest(root)
        others = _other_folders(root, parent, number) if parent else []
        tree = _tree(root, [offline, *others, f"040000 tree {folder}\t{number}"])
        parents = ["-p", parent] if parent else []
        message = f"Pictures for task {number}"
        commit = git.run(root, "commit-tree", tree, *parents, "-m", message).strip()
        try:
            git.run(root, "push", "--quiet", "origin", f"{commit}:{REF}")
        except git.GitError:
            if _newest(root) == parent:
                raise  # Not another run's push, so trying again won't help.
            continue
        folder_url = f"https://github.com/{repo}/raw/{commit}/{number}"
        return "\n\n".join(_markdown(folder_url, file) for file in files)
    raise PictureError([f"{BRANCH} kept changing, so no picture was added"])


def _problems(repo: str, files: list[Path]) -> list[str]:
    problems = []
    if not re.fullmatch(r"[\w.-]+/[\w.-]+", repo):
        problems.append(f"{repo}: write the repo as OWNER/REPO")
    for file in files:
        if not re.fullmatch(r"[a-z0-9][a-z0-9-]*\.png", file.name):
            problems.append(
                f"{file.name}: use only small letters, digits and dashes, "
                "and end with .png"
            )
        elif not file.is_file():
            problems.append(f"{file}: no such file")
        elif file.stat().st_size > MAX_BYTES:
            problems.append(f"{file}: larger than {MAX_BYTES // 1_000_000} MB")
        elif not file.read_bytes().startswith(PNG):
            problems.append(f"{file}: not a PNG picture")
    names = [file.name for file in files]
    for name in sorted({name for name in names if names.count(name) > 1}):
        problems.append(f"{name}: two pictures have this name")
    return problems


def _newest(root: Path) -> str | None:
    found = git.run(root, "ls-remote", "origin", REF).split()
    if not found:
        return None
    # Another run in this folder may be fetching too, so don't share FETCH_HEAD.
    git.run(root, "fetch", "--quiet", "--no-write-fetch-head", "origin", REF)
    return found[0]


def _other_folders(root: Path, commit: str, number: int) -> list[str]:
    lines = git.run(root, "ls-tree", "--full-tree", commit).splitlines()
    replaced = {str(number), runlog.OFFLINE[0]}
    return [line for line in lines if line.split("\t")[1] not in replaced]


def _tree(root: Path, lines: list[str]) -> str:
    return git.run(root, "mktree", input="".join(f"{x}\n" for x in lines)).strip()


def _markdown(folder_url: str, file: Path) -> str:
    title = file.stem.replace("-", " ").capitalize()
    # The full address, because GitHub shows a short one as a link, not a picture.
    return f"**{title}**\n\n![{title}]({folder_url}/{file.name})"
