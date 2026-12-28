"""Compares a website with the project's files, and only ever asks for addresses."""

import os
import re
import socket
import string
import threading
import urllib.error
import urllib.request
import uuid
from dataclasses import dataclass, field
from http.client import HTTPException
from itertools import chain, zip_longest
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import quote, urljoin, urlsplit

from software_factory import git, install, loaded, projects, schedule, settings
from software_factory.errors import FactoryError

SECONDS = 10  # How long the website may stay silent.
TOTAL = 30  # The most for one answer, also if it keeps sending a little.
LARGEST = 100_000_000  # Bytes that are read of one answer.
REDIRECTS = 5
MOST = 300  # Files that must stay off the website, because node_modules/ is large.

EXAMPLE = "https://my-app.vercel.app"
IGNORE = ".vercelignore"
OWN_FILES = (
    ".git",  # Also of a repo inside the project.
    "/.claude/",
    "/.specialists/",
    f"/{settings.FILENAME}",
    f"/{schedule.FILENAME}",
    f"/{projects.FILENAME}",
    f"/{install.CHECKS}",
    *(f"/{install.FORMS}/{name}" for name in ("idea.yml", "pause.yml", "task.yml")),
)
# What is asked for in the .git folder of a repo, because it can hold very many files.
GIT_FILES = ("HEAD", "config", "index", "logs/HEAD")
# These are always asked for, also if the folder doesn't have them.
ALWAYS = (
    ".git/",
    *(f".git/{name}" for name in GIT_FILES),
    settings.FILENAME,
    schedule.FILENAME,
    install.LIST,
)


class OnlineError(FactoryError):
    """The website can't be compared with the project at all. Says why."""


class _NoAnswer(Exception):
    """An address gave no complete answer. Says why, and at which address."""

    def __init__(self, reason: str, address: str) -> None:
        super().__init__(reason)
        self.address = address


@dataclass(frozen=True)
class _Answer:
    status: int
    body: bytes | None = b""  # None if it is too large to read.
    elsewhere: str | None = None  # The other website that a redirect leads to.

    def is_hidden(self) -> bool:
        """Whether the website says that visitors can't open this."""
        refused = 400 <= self.status < 500 and self.status != 429
        return refused or self.elsewhere is not None

    def problem(self) -> str:
        """Why an answer that isn't a normal page can't be used."""
        if self.elsewhere:
            return f"it leads to {self.elsewhere}"
        if self.body is None:
            return f"it is larger than {LARGEST // 1_000_000} MB"
        if 300 <= self.status < 400:
            return f"it keeps leading to other addresses (status {self.status})"
        return f"the website answered with status {self.status}"


@dataclass(frozen=True)
class _CatchAll:
    """What the website answers for an address that doesn't exist."""

    body: bytes | None = None
    varies: bool = False


@dataclass
class _Hidden:
    """The files that must stay off the website, and how many there are in all."""

    names: list[str]
    count: int


@dataclass
class _Results:
    same: dict[str, bool] = field(default_factory=dict)  # By the file's path.
    lines: list[str] = field(default_factory=list)
    problems: list[str] = field(default_factory=list)


def check(address: str, root: Path) -> tuple[list[str], list[str]]:
    """What is right about the website, and what is wrong."""
    local = _local_page(root)
    base = _base(address)
    hidden = _hidden(root)
    results = _Results()
    _check_page(base, local, results)
    files, missing = loaded.files(root, base)
    results.problems += missing
    try:
        catch_all = _catch_all(base)
        for file in files:
            _check_loaded(file, root, catch_all, results)
        _check_hidden(base, root, hidden, catch_all, results)
    except _NoAnswer as error:
        results.problems.append(
            f"stopped at {error.address}: {error}. The rest wasn't checked"
        )
    lines = ["the page opens without a login"]
    same = [path for path, is_same in results.same.items() if is_same]
    if same:
        lines.append(f"online and the same as in the project: {', '.join(same)}")
    return lines + results.lines, results.problems


def _local_page(root: Path) -> bytes:
    if not root.is_dir():
        raise OnlineError(f"no folder at {root}")
    path = loaded.find(root, loaded.PAGE)
    if not path:
        raise OnlineError(
            f"no {loaded.PAGE} in {root}. This command is only for projects whose "
            "files are put online as they are, without a build step"
        )
    try:
        return path.read_bytes()
    except OSError as error:
        raise OnlineError(f"can't read {path}: {error.strerror}") from None


def _base(address: str) -> str:
    """The address of the website's folder.

    No message repeats what was given, because it can hold a password.
    """
    if "://" not in address:
        raise OnlineError(f"start the address with https://, such as {EXAMPLE}")
    try:
        parts = urlsplit(address)
        host = (parts.hostname or "").encode("idna").decode()
        port = f":{parts.port}" if parts.port is not None else ""
    except ValueError:
        host = port = ""
    if problem := _address_problem(address, host):
        raise OnlineError(problem)
    path = parts.path.removesuffix(f"/{loaded.PAGE}").rstrip("/") + "/"
    host = f"[{host}]" if ":" in host else host
    return _quoted(f"{parts.scheme}://{host}{port}{path}")


def _address_problem(address: str, host: str) -> str | None:
    if not address.lower().startswith(("https://", "http://")):
        return f"the address must start with https:// or http://, such as {EXAMPLE}"
    if "@" in address:
        return "the address must not have a name or password in it"
    if "?" in address or "#" in address:
        return "leave out the ? or # in the address and everything after it"
    if not host or " " in host or not address.isprintable():
        return f"the address can't be read. It should look like {EXAMPLE}"
    return None


def _quoted(address: str) -> str:
    """Encode spaces and letters such as ü, but keep what is encoded already."""
    return quote(address, safe=string.punctuation)


# Asking the website.


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """Leaves redirects to _ask, which never follows one to another website."""

    def http_error_302(self, *_):
        return None

    http_error_301 = http_error_303 = http_error_307 = http_error_308 = http_error_302


def _ask(address: str) -> _Answer:
    """Get an address, also through redirects that stay on the same website."""
    asked = _quoted(address)
    for _ in range(REDIRECTS + 1):
        answer, target = _within(TOTAL, asked)
        if not target:
            return answer
        try:
            target = _quoted(urljoin(asked, target).partition("#")[0])
            if loaded.origin(target) != loaded.origin(asked):
                return _Answer(answer.status, elsewhere=_website(target))
        except ValueError:
            return _Answer(answer.status, elsewhere="an address that can't be read")
        asked = target
    return answer


def _website(address: str) -> str:
    """Only the start of an address, because the rest can hold a token."""
    scheme, host, port = loaded.origin(address)
    if scheme not in loaded.PORTS or not re.fullmatch(r"[\w.:-]+", host or ""):
        return "another website"
    host = f"[{host}]" if ":" in host else host
    return f"{scheme}://{host}{'' if port == loaded.PORTS[scheme] else f':{port}'}"


def _within(seconds: float, address: str) -> tuple[_Answer, str | None]:
    """Get an address, but give up after some seconds, whatever the website does.

    The timeout of urlopen starts again with each piece that arrives, and doesn't
    count the search for the website's name.
    """
    done, failed = [], []

    def run() -> None:
        try:
            done.append(_get(address))
        except (OSError, HTTPException, ValueError) as error:
            failed.append(_reason(error))

    thread = threading.Thread(target=run, daemon=True)
    thread.start()
    thread.join(seconds)
    if done:
        return done[0]
    reason = failed[0] if failed else f"no complete answer within {seconds} seconds"
    raise _NoAnswer(reason, address)


def _get(address: str) -> tuple[_Answer, str | None]:
    """One request without cookies or headers of our own, and where it redirects to."""
    opener = urllib.request.build_opener(_NoRedirect)
    try:
        with opener.open(address, timeout=SECONDS) as answer:
            body = answer.read(LARGEST + 1)
            if len(body) > LARGEST:
                return _Answer(answer.status, None), None
            if answer.length:
                raise HTTPException("cut off")
            return _Answer(answer.status, body), None
    except urllib.error.HTTPError as error:
        with error:
            is_redirect = error.code in (301, 302, 303, 307, 308)
            target = error.headers.get("Location") if is_redirect else None
            return _Answer(error.code), target


def _reason(error: Exception) -> str:
    """What went wrong, without repeating the website's answer."""
    if isinstance(error, urllib.error.URLError):
        error = error.reason
    if isinstance(error, TimeoutError):
        return f"no answer for {SECONDS} seconds"
    if isinstance(error, socket.gaierror):
        return "no website with this name was found"
    if isinstance(error, OSError):
        return error.strerror or str(error) or "the connection failed"
    return "the answer can't be read"


# Comparing.


def _check_page(base: str, local: bytes, results: _Results) -> None:
    """Compare the page itself, or stop if it isn't the app."""
    try:
        answer = _ask(base)
    except _NoAnswer as error:
        raise OnlineError(
            f"{base} could not be reached: {error}. Check the address and your "
            "internet connection"
        ) from None
    if problem := _page_problem(base, answer):
        raise OnlineError(problem)
    results.same[loaded.PAGE] = _is_same(answer.body, local)
    if results.same[loaded.PAGE]:
        return
    if _title(answer.body) != _title(local):
        raise OnlineError(
            f"the page at {base} isn't this project's {loaded.PAGE}, and has another "
            "title. It may be a login page, or the address may be wrong"
        )
    results.problems.append(
        f"{loaded.PAGE} differs from the one in the project, so another version may "
        "be online"
    )


def _page_problem(base: str, answer: _Answer) -> str | None:
    if answer.elsewhere:
        there, here = urlsplit(answer.elsewhere), urlsplit(base)
        if there.hostname == here.hostname and there.scheme == "https":
            return f"{base} leads to https, so use {answer.elsewhere}{here.path}"
        return (
            f"{base} leads to {answer.elsewhere}, which may be a login page or the "
            "website's new address"
        )
    if answer.status in (401, 403):
        return (
            f"{base} asks for a login or refuses visitors (status {answer.status}), "
            "so not everyone can open it"
        )
    if answer.status == 404:
        return f"there is no page at {base} (status 404). Check the address"
    if answer.status != 200 or answer.body is None:
        return f"{base} can't be checked: {answer.problem()}"
    return None


def _title(page: bytes) -> str | None:
    return loaded.title(page.decode(errors="replace"))


def _is_same(one: bytes, other: bytes) -> bool:
    """Git can change line endings, which doesn't make it a different file."""
    return one.replace(b"\r\n", b"\n") == other.replace(b"\r\n", b"\n")


def _catch_all(base: str) -> _CatchAll:
    """Ask for two addresses that can't exist, because some websites answer any."""
    first, second = (_ask(f"{base}factory-check-{uuid.uuid4().hex}") for _ in "12")
    for answer in (first, second):
        if answer.status != 200 or answer.body is None:
            return _CatchAll()
    if first.body == second.body:
        return _CatchAll(first.body)
    return _CatchAll(varies=True)


def _check_loaded(
    file: loaded.Loaded, root: Path, catch_all: _CatchAll, results: _Results
) -> None:
    try:
        local = (root / file.path).read_bytes()
    except OSError as error:
        problem = f"{file.path} can't be read: {error.strerror}"
    else:
        problem = _loaded_problem(file.path, _ask(file.address), local, catch_all)
    results.same[file.path] = results.same.get(file.path, True) and not problem
    if problem and problem not in results.problems:
        results.problems.append(problem)


def _loaded_problem(
    path: str, answer: _Answer, local: bytes, catch_all: _CatchAll
) -> str | None:
    if answer.status == 200 and answer.body is not None:
        if _is_same(answer.body, local):
            return None
        if answer.body != catch_all.body:
            return f"{path} differs from the one in the project"
    elif answer.elsewhere or not answer.is_hidden():
        return f"{path} can't be compared: {answer.problem()}"
    return f"{path} is not online, but the page needs it"


def _check_hidden(
    base: str, root: Path, hidden: _Hidden, catch_all: _CatchAll, results: _Results
) -> None:
    before = len(results.problems)
    for name in hidden.names:
        answer = _ask(base + quote(name))
        problem = _hidden_problem(root, name, answer, catch_all)
        if problem:
            results.problems.append(problem)
    asked = f"{len(hidden.names)}"
    if hidden.count > len(hidden.names):
        asked = f"only {asked} of {hidden.count}"
    line = f"asked for {asked} files and folders that must stay off the website"
    if len(results.problems) == before:
        found = "shows what the project has" if catch_all.varies else "can be opened"
        line += f", and none {found}"
    results.lines.append(line)
    if catch_all.varies:
        results.lines.append(
            "this website answers every address, each time with something else, so "
            "other versions of files that must stay off it can't be recognized"
        )


def _hidden_problem(
    root: Path, name: str, answer: _Answer, catch_all: _CatchAll
) -> str | None:
    if answer.is_hidden():
        return None
    if not 200 <= answer.status < 300 or answer.body is None:
        return f"{name} must stay off the website, but can't be checked: " + (
            answer.problem()
        )
    if catch_all.varies:
        is_shown = _is_local(root, name, answer.body)
    else:
        is_shown = answer.body != catch_all.body
    if not is_shown:
        return None
    return f"{name} can be opened by anyone, but must stay off the website"


def _is_local(root: Path, name: str, body: bytes) -> bool:
    path = loaded.find(root, name)
    try:
        return path is not None and _is_same(body, path.read_bytes())
    except OSError:
        return False


# Finding the files that must stay off the website.


def _hidden(root: Path) -> _Hidden:
    files = _files(root)
    names = _matching(files, "\n".join(OWN_FILES).encode())
    if (root / IGNORE).is_file():
        names += _matching(files, _ignore(root))
        names += _gone(root)
    others = _spread([name for name in dict.fromkeys(names) if name not in ALWAYS])
    every = [*ALWAYS, *others]
    return _Hidden(every[:MOST], len(every))


def _files(root: Path) -> list[str]:
    """Every file in the project, also in a repo inside it, which git would skip."""
    found = []
    for folder, folders, names in os.walk(root):
        here = Path(folder)
        links = [name for name in folders if (here / name).is_symlink()]
        paths = [here / name for name in names + links]
        if ".git" in folders:
            folders.remove(".git")
            paths += [here / ".git" / name for name in GIT_FILES]
        found += [path for path in paths if path.is_symlink() or path.exists()]
    names = [os.fsencode(path.relative_to(root).as_posix()) for path in found]
    return sorted(name.decode(errors="replace") for name in names)


def _matching(files: list[str], patterns: bytes) -> list[str]:
    """The files that these patterns name. Git reads them like a .gitignore.

    Git gets only the names, in an empty repo in a temporary folder. So it never looks
    into the project, where a repo's own settings and rules would count too.
    """
    always = f"factory-check-{uuid.uuid4().hex}"  # Git fails if it finds no match.
    asked = "".join(f"./{name}\0" for name in [*files, always])
    try:
        with TemporaryDirectory() as temporary:
            empty, rules = Path(temporary, "empty"), Path(temporary, "rules")
            empty.mkdir()
            rules.write_bytes(patterns + f"\n{always}\n".encode())
            folder = f"--git-dir={temporary}/git"
            git.run(empty, folder, "init", "--quiet", "--bare", "--template=")
            options = (folder, "--work-tree=.", "-c", f"core.excludesFile={rules}")
            command = ("check-ignore", "--no-index", "-z", "--stdin")
            found = git.run(empty, *options, *command, input=asked)
    except FileNotFoundError:
        raise OnlineError("this command needs git, so install it first") from None
    names = [name.removeprefix("./") for name in found.split("\0")]
    return [name for name in names if name and name != always]


def _ignore(root: Path) -> bytes:
    try:
        return (root / IGNORE).read_bytes()
    except OSError as error:
        raise OnlineError(f"can't read {root / IGNORE}: {error.strerror}") from None


def _gone(root: Path) -> list[str]:
    """What .vercelignore names but the folder lacks, as it may still be online."""
    text = _ignore(root).decode(errors="replace")
    lines = [line.strip().lstrip("/") for line in text.splitlines()]
    plain = [line for line in lines if line and not re.search(r"^[#!]|[*?\[\\]", line)]
    return [name for name in plain if not os.path.exists(root / name)]


def _spread(names: list[str]) -> list[str]:
    """The first file of each folder, then the second of each, and so on.

    Folders near the top come first, so a large one can't push out the others.
    """
    folders: dict[str, list[str]] = {}
    for name in names:
        folders.setdefault(name.rpartition("/")[0], []).append(name)
    groups = sorted(folders.values(), key=lambda group: group[0].count("/"))
    return [name for name in chain(*zip_longest(*groups)) if name]
