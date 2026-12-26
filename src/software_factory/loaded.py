"""Finds the project files that index.html loads. Reads files only, asks no website."""

import re
from dataclasses import dataclass, field
from html.parser import HTMLParser
from pathlib import Path, PurePosixPath
from urllib.parse import unquote, urljoin, urlsplit, urlunsplit

PAGE = "index.html"
PORTS = {"http": 80, "https": 443}
VERCEL = "/_vercel/"  # Files that Vercel adds by itself, so no project has them.

# What a <link> must be for a browser to load its file.
LOADED_LINKS = {
    "stylesheet",
    "icon",
    "apple-touch-icon",
    "mask-icon",
    "manifest",
    "preload",
    "modulepreload",
    "prefetch",
}
# The attributes that load a file, by tag. A link in <a href> is not loaded.
ATTRIBUTES = {
    "script": ("src",),
    "img": ("src",),
    "source": ("src",),
    "video": ("src", "poster"),
    "audio": ("src",),
    "track": ("src",),
    "iframe": ("src",),
    "embed": ("src",),
    "input": ("src",),
    "object": ("data",),
    "image": ("href", "xlink:href"),
    "use": ("href", "xlink:href"),
}
# Such as "small.png 1x, large.png 2x".
SRCSET = re.compile(r"[\s,]*(\S*[^\s,])(?:,+|[^,]*)")

# A comment, a text in quotes with what is before it, or a bare url(...).
CSS = re.compile(
    r"""/\*.*?(?:\*/|\Z)
    |(?P<before>url\(\s*|@import\s*)?
        (?:"(?P<double>(?:\\.|[^"\\\n])*)"|'(?P<single>(?:\\.|[^'\\\n])*)')
    |url\(\s*(?P<bare>(?:\\.|[^\s"')\\])+)""",
    re.IGNORECASE | re.DOTALL | re.VERBOSE,
)
# An import with a fixed address, or else something that could only look like one: a
# comment, a text in quotes or an escaped character.
SCRIPT = re.compile(
    r"""(?<![\w$.])(?:import|export)\b
        (?:(?>//[^\n]*|/\*.*?\*/|[\w$\s{},*])*?\bfrom)?\s*
        (?P<quote>["'])(?P<fixed>\.{0,2}/[^"'\n]*)(?P=quote)
    |(?<![\w$.])import\s*\((?>\s|/\*.*?\*/)*
        (?P<mark>["'`])(?P<called>\.{0,2}/[^"'`$\n]*)(?P=mark)\s*[,)]
    |//[^\n]*
    |/\*.*?(?:\*/|\Z)
    |`(?:\\.|[^`\\])*`
    |"(?:\\.|[^"\\\n])*"
    |'(?:\\.|[^'\\\n])*'
    |\\.""",
    re.DOTALL | re.VERBOSE,
)


@dataclass(frozen=True)
class Loaded:
    address: str  # What a browser asks the website for.
    path: str  # In the project.


@dataclass
class _Found:
    files: dict[str, Loaded] = field(default_factory=dict)  # By address.
    problems: list[str] = field(default_factory=list)


def files(root: Path, base: str) -> tuple[list[Loaded], list[str]]:
    """The files that the page at base loads, without the page, and what is wrong."""
    found = _Found()
    waiting, read = [(base, PAGE)], set()
    for address, path in waiting:  # Grows while more files are found.
        if path in read:
            continue
        read.add(path)
        try:
            links = _links(root / path, address)
        except OSError as error:
            found.problems.append(f"{path} can't be read: {error.strerror}")
            continue
        for link, document in links:
            target = _address(link, document, base)
            if target and target not in found.files:
                waiting += _add(found, root, base, target, path)
    return list(found.files.values()), list(dict.fromkeys(found.problems))


def find(root: Path, name: str) -> Path | None:
    """The file with this name, unless it is missing or outside the folder."""
    try:
        path = (root / name).resolve()
        inside = path.is_relative_to(root.resolve())
        return path if inside and path.is_file() else None
    except (OSError, ValueError):  # Such as a name that is too long.
        return None


def title(text: str) -> str | None:
    """The title of an HTML page."""
    return _read_page(text).title


def origin(address: str) -> tuple[str, str | None, int | None]:
    """What tells two websites apart, or ValueError if the address is broken."""
    parts = urlsplit(address)
    return parts.scheme, parts.hostname, parts.port or PORTS.get(parts.scheme)


def _add(
    found: _Found, root: Path, base: str, target: str, source: str
) -> list[tuple[str, str]]:
    """Note a loaded file or its problem, and return it if it must be read too."""
    asked, folder = unquote(urlsplit(target).path), unquote(urlsplit(base).path)
    name = asked.removeprefix(folder)
    if not asked.startswith(folder) or not _is_inside(root, name):
        problem = f"{source} loads {asked}, which is outside the website's folder"
        found.problems.append(problem)
        return []
    path, address = PurePosixPath(name).as_posix(), target
    if name.endswith("/") or not name or _is_folder(root / name):
        path, address = (PurePosixPath(name) / PAGE).as_posix(), _as_folder(target)
    if path == PAGE:
        return []
    if not find(root, path):
        found.problems.append(f"{source} loads {path}, which isn't in the project")
        return []
    found.files[target] = Loaded(target, path)
    return [(address, path)]


def _is_inside(root: Path, name: str) -> bool:
    try:
        return (root / name).resolve().is_relative_to(root.resolve())
    except (OSError, ValueError):
        return True  # It can't exist, so it is missing and not outside.


def _is_folder(path: Path) -> bool:
    try:
        return path.is_dir()
    except (OSError, ValueError):
        return False


def _as_folder(address: str) -> str:
    """The address with a / at the end, where the links of its page start."""
    parts = urlsplit(address)
    return urlunsplit(parts._replace(path=parts.path.rstrip("/") + "/"))


def _address(link: str, document: str, base: str) -> str | None:
    """The full address of a link, or None if it isn't a file of this website."""
    link = link.strip()
    if not link or link.startswith("#"):
        return None
    try:
        address = urlunsplit(
            urlsplit(urljoin(document, _as_browser(link)))._replace(fragment="")
        )
        if origin(address) != origin(base):
            return None
    except ValueError:
        return None
    return None if urlsplit(address).path.startswith(VERCEL) else address


def _as_browser(link: str) -> str:
    r"""Browsers read \ as / and %2e as a dot, but not after a ? or #."""
    path = re.match(r"[^?#]*", link)[0]
    clean = re.sub("%2e", ".", path.replace("\\", "/"), flags=re.IGNORECASE)
    return clean + link[len(path) :]


def _links(path: Path, address: str) -> list[tuple[str, str]]:
    """Each link in a file, with the address that it starts from."""
    kind = path.suffix.lower()
    if kind not in (".html", ".htm", ".css", ".js", ".mjs"):
        return []
    text = path.read_bytes().decode(errors="replace")
    if kind == ".css":
        links = _links_in_css(text)
    elif kind in (".js", ".mjs"):
        links = _links_in_script(text)
    else:
        page = _read_page(text)
        links = page.links
        address = _start(page.base, address)
    return [(link, address) for link in links]


def _start(base: str | None, address: str) -> str:
    try:
        return urljoin(address, _as_browser(base.strip())) if base else address
    except ValueError:
        return address


def _links_in_css(text: str) -> list[str]:
    links = []
    for match in CSS.finditer(text):
        quoted = match["double"] or match["single"]
        link = quoted if match["before"] else match["bare"]
        if link:
            links.append(re.sub(r"\\(.)", r"\1", link))  # "\ " means a space.
    return links


def _links_in_script(text: str) -> list[str]:
    links = [match["fixed"] or match["called"] for match in SCRIPT.finditer(text)]
    return [link for link in links if link]


def _read_page(text: str) -> "_Page":
    page = _Page()
    page.feed(text)
    page.close()
    page.finish()
    return page


class _Page(HTMLParser):
    """Collects the links that a browser loads, the title and the <base>."""

    def __init__(self) -> None:
        super().__init__()
        self.links: list[str] = []
        self.base: str | None = None
        self.title: str | None = None
        self._inside = ""  # script, style or title.
        self._text: list[str] = []

    def handle_starttag(self, tag, attrs):
        values = {}
        for name, value in attrs:
            values.setdefault(name, value or "")
        if tag == "base" and self.base is None:
            self.base = values.get("href")
        self.links += _links_in_tag(tag, values)
        if tag in ("style", "title") or tag == "script" and _is_code(values):
            self._inside, self._text = tag, []

    def handle_data(self, data):
        if self._inside:
            self._text.append(data)

    def handle_endtag(self, tag):
        if tag == self._inside:
            self.finish()

    def finish(self) -> None:
        text, inside = "".join(self._text), self._inside
        self._inside = ""
        if inside == "style":
            self.links += _links_in_css(text)
        elif inside == "script":
            self.links += _links_in_script(text)
        elif inside == "title" and self.title is None:
            self.title = " ".join(text.split())


def _is_code(values: dict[str, str]) -> bool:
    """Whether a script tag holds a script, and not data such as JSON."""
    kind = values.get("type", "").strip().lower()
    return kind in ("", "module") or kind.endswith(("javascript", "ecmascript"))


def _links_in_tag(tag: str, values: dict[str, str]) -> list[str]:
    links = [values.get(name, "") for name in ATTRIBUTES.get(tag, ())]
    links += _links_in_css(values.get("style", ""))
    if tag in ("img", "source"):
        links += SRCSET.findall(values.get("srcset", ""))
    if tag == "link" and LOADED_LINKS & set(values.get("rel", "").lower().split()):
        links.append(values.get("href", ""))
        links += SRCSET.findall(values.get("imagesrcset", ""))
    return links
